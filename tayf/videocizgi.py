# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Tepegöz'ün ekrandaki parçaları: önizleme, zaman çizgisi ve kareleri arka planda hazırlayan iş parçacığı."""
import json
import math
import threading
from bisect import bisect_right
from collections import deque, namedtuple
from pathlib import Path

import numpy as np
from PyQt5.QtCore import QPointF, QRect, QRectF, QSizeF, Qt, QThread, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QGuiApplication, QImage, QPainter, QPainterPath, QPen, QPixmap, QPolygonF
from PyQt5.QtWidgets import QSizePolicy, QWidget

import anahtar
import dil
import gecis
import tema
import video
import videoyazi

ONDEN = 8  # çalarken önceden hazırlanan kare
KUCUK_BOY = 46
TEPE_HIZI = 50  # saniyede kaç ses tepesi saklanır
CETVEL, SERIT, DALGA = 26, KUCUK_BOY, 34
YAZI_BOY, SES_BOY, UST_BOY, EN_COK_SIRA = 22, 34, 34, 4
KENAR_PAYI = 8  # klibin ucundan tutulan genişlik
ADIMLAR = (1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 1800, 3600)


def qresim(im):
    im = im.copy()
    im[..., 3] = 255  # geçiş ve bulanık zemin dördüncü kanalı da değiştirir; 255 olmayan yer ekranda saydam çizilir
    return QImage(im.data, im.shape[1], im.shape[0], im.strides[0], QImage.Format_RGB32).copy()


def sure_yazi(kare, fps):
    """dakika:saniye:kare"""
    s = int(kare / fps + 1e-6)
    k = int(round(kare - s * fps))
    return f"{s // 3600}:{s // 60 % 60:02d}:{s % 60:02d}:{k:02d}" if s >= 3600 else f"{s // 60:02d}:{s % 60:02d}:{k:02d}"


class KareIsci(QThread):
    """Önizleme karelerini üretir. Dururken yalnız istenen son kareyi, çalarken sıradaki kareleri önden hazırlar."""
    hazir = pyqtSignal(int, QImage)

    def __init__(self, ebeveyn):
        super().__init__(ebeveyn)
        self.kosul, self.hafif = threading.Condition(), {}
        self.p, self.boyut, self.istenen, self.caliyor, self.kapan = None, (960, 540), None, False, False
        self.simdi, self.sira, self.surum = 0, deque(), 0  # sira: (kare, resim)
        self.start()

    def iste(self, p, boyut, i, caliyor=False):
        """p değişmeyen bir kopyadır."""
        with self.kosul:
            self.p, self.boyut, self.istenen, self.caliyor, self.simdi = p, boyut, i, caliyor, i
            self.surum += 1
            self.sira.clear()
            self.kosul.notify()

    def al(self, i):
        """Çalarken i anında ekranda olması gereken resim; daha hazır değilse None."""
        with self.kosul:
            self.simdi, im = i, None
            while self.sira and self.sira[0][0] <= i:
                im = self.sira.popleft()[1]
            self.kosul.notify()
            return im

    def _siradaki(self, son, c):
        """(kare, yalnız klibi açılacak mı); beklemek gerekiyorsa None. Kilit altında çağrılır."""
        if self.p is None:
            return None
        if self.istenen is not None:
            return self.istenen, False
        if self.caliyor:
            n = video.toplam(self.p)
            i = max(son + 1, self.simdi)
            if len(self.sira) < ONDEN and i < n:
                return i, False
            i = min(son + round(self.p["fps"]), n - 1)
            if c and not c.hazir_mi(video.bul(self.p, i)[0]):  # sıradaki klip geçişte beklenmesin
                return i, True
        return None

    def run(self):
        c, L, son, surum = None, {}, -1, -1  # L: ikinci ekran açıkken duran görüntü büyük, oynayan küçük hazırlanır
        while True:
            with self.kosul:
                while not self.kapan and (x := self._siradaki(son, c)) is None:
                    self.kosul.wait()
                if self.kapan:
                    break
                i, yalniz_ac = x
                p, surum, ilk = self.p, self.surum, self.istenen is not None
                self.istenen = None
                yeni = self.boyut
            if yalniz_ac:
                c.hazirla(p, i)
                continue
            c = L.pop(yeni, None)
            if c is None:
                while len(L) > 1:
                    L.pop(next(iter(L))).kapat()
                c = video.Cizer(*yeni)
                c.hafif = self.hafif
            L[yeni] = c
            im = qresim(c.kare(p, i))
            with self.kosul:
                if surum == self.surum:
                    son = i
                    if not ilk:
                        self.sira.append((i, im))
            if ilk:
                self.hazir.emit(i, im)
        for c in L.values():
            c.kapat()

    def kapat(self):
        with self.kosul:
            self.kapan = True
            self.kosul.notify()
        self.wait(5000)


class IkinciEkran(QWidget):
    """Yalnız videonun göründüğü pencere: ikinci ekran varsa onu kaplar, yoksa taşınıp büyütülebilir."""
    tus = pyqtSignal(object)
    kapandi = pyqtSignal()

    def __init__(self, ebeveyn):
        super().__init__(ebeveyn, Qt.Window)
        self.setWindowTitle("Önizleme")
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_OpaquePaintEvent)
        self.setToolTip("Tam ekran: çift tıkla. Kapat: Esc")
        self.resim = None

    def ac(self):
        burasi = self.parentWidget().windowHandle().screen()
        L = [e for e in QGuiApplication.screens() if e is not burasi]
        if L:
            self.setGeometry(L[0].geometry())
            self.showFullScreen()
        else:
            self.resize(960, 540)
            self.show()

    def goster(self, im):
        self.resim = im
        self.update()

    def paintEvent(self, _):
        c = QPainter(self)
        c.fillRect(self.rect(), Qt.black)
        if self.resim:
            c.setRenderHint(QPainter.SmoothPixmapTransform)
            b = QSizeF(self.resim.size()).scaled(QSizeF(self.size()), Qt.KeepAspectRatio)
            c.drawImage(QRectF((self.width() - b.width()) / 2, (self.height() - b.height()) / 2, b.width(), b.height()), self.resim)

    def mouseDoubleClickEvent(self, _):
        self.showNormal() if self.isFullScreen() else self.showFullScreen()

    def keyPressEvent(self, e):
        self.close() if e.key() == Qt.Key_Escape else self.tus.emit(e)

    def closeEvent(self, e):
        super().closeEvent(e)
        self.kapandi.emit()


class Ekran(QWidget):
    """Önizleme: kareyi sığdırıp ortalar. Üstündeki yazı fareyle taşınır; yerler görüntünün oranıdır."""
    basildi = pyqtSignal(QPointF)
    suruklendi = pyqtSignal(QPointF)     # basılan yerden bu yana
    birakildi = pyqtSignal()
    cift = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.resim, self.cerceve, self.kilavuz, self.bas = None, None, (False, False), None
        self.ikinci = None  # açıksa aynı kareyi gösteren IkinciEkran
        self.yan = None  # yanda duran örnek kare: (resim, yazısı)
        self.tutamaclar, self.cizilen = [], []  # çerçeveyi büyüten köşeler; kalemle çizilmekte olan noktalar
        self.setMinimumSize(240, 160)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def goster(self, im):
        self.resim = im
        self.update()
        if self.ikinci:
            self.ikinci.goster(im)

    def kare_yeri(self):
        return self._yerler()[0]

    def _yerler(self):
        """Karenin ve varsa solundaki ya da üstündeki örneğin yeri; ikisinden hangisi büyük gösterirse."""
        w, h = self.resim.width(), self.resim.height()
        W, H = self.width() - 24, self.height() - 24
        if not self.yan:
            o = min(W / w, H / h)
            return [QRectF((self.width() - w * o) / 2, (self.height() - h * o) / 2, w * o, h * o)]
        yana, alta = min((W - 8) / 2 / w, H / h), min(W / w, (H - 8) / 2 / h)
        o, dx, dy = (yana, w * yana + 8, 0) if yana >= alta else (alta, 0, h * alta + 8)
        x, y = (self.width() - w * o - dx) / 2, (self.height() - h * o - dy) / 2
        return [QRectF(x + dx, y + dy, w * o, h * o), QRectF(x, y, w * o, h * o)]

    def paintEvent(self, _):
        c = QPainter(self)
        c.fillRect(self.rect(), QColor(tema.FOTO_ZEMIN))
        if self.resim:
            c.setRenderHint(QPainter.SmoothPixmapTransform)
            r = self.kare_yeri()
            c.drawImage(r, self.resim)
            if self.yan:
                y, im = self._yerler()[1], self.yan[0]
                o = min(y.width() / im.width(), y.height() / im.height())
                c.drawImage(QRectF(y.center().x() - im.width() * o / 2, y.center().y() - im.height() * o / 2, im.width() * o, im.height() * o), im)
                for yer, yazi in ((y, self.yan[1]), (r, "Şimdiki")):
                    yazi = dil.c(yazi)
                    k = QRectF(c.fontMetrics().boundingRect(yazi)).adjusted(-7, -3, 7, 3)
                    k.moveTopLeft(yer.topLeft() + QPointF(8, 8))
                    c.fillRect(k, QColor(0, 0, 0, 170))
                    c.setPen(QColor("white"))
                    c.drawText(k, Qt.AlignCenter, yazi)
            c.setPen(QPen(QColor(tema.VURGU), 1, Qt.DashLine))
            if self.cerceve:
                c.setRenderHint(QPainter.Antialiasing)
                c.drawPolygon(QPolygonF([QPointF(r.x() + x * r.width(), r.y() + y * r.height()) for x, y in self.cerceve]))
            c.setPen(QPen(QColor(tema.VURGU), 1.5))
            c.setRenderHint(QPainter.Antialiasing)
            L = [QPointF(r.x() + x * r.width(), r.y() + y * r.height()) for x, y in self.cizilen]
            c.drawPolyline(QPolygonF(L))
            c.setBrush(QColor("white"))
            for x, y in self.tutamaclar:
                c.drawRect(QRectF(r.x() + x * r.width() - 4, r.y() + y * r.height() - 4, 8, 8))
            if L:
                c.drawEllipse(L[0], 5, 5)
            c.setBrush(Qt.NoBrush)
            c.setPen(QPen(QColor(tema.VURGU), 1, Qt.DashLine))
            if self.kilavuz[0]:
                c.drawLine(QPointF(r.center().x(), r.top()), QPointF(r.center().x(), r.bottom()))
            if self.kilavuz[1]:
                c.drawLine(QPointF(r.left(), r.center().y()), QPointF(r.right(), r.center().y()))

    def uzaklik(self, a, b):
        """Oranla verilen iki yerin ekrandaki uzaklığı, piksel."""
        r = self.kare_yeri()
        return math.hypot((a[0] - b[0]) * r.width(), (a[1] - b[1]) * r.height())

    def _oran(self, yer):
        r = self.kare_yeri()
        return QPointF((yer.x() - r.x()) / r.width(), (yer.y() - r.y()) / r.height())

    def mousePressEvent(self, e):
        if self.resim and e.button() == Qt.LeftButton:
            self.bas = self._oran(e.pos())
            self.basildi.emit(self.bas)

    def mouseMoveEvent(self, e):
        if self.bas is not None and self.resim:
            self.suruklendi.emit(self._oran(e.pos()) - self.bas)

    def mouseReleaseEvent(self, e):
        if self.bas is not None:
            self.bas, self.kilavuz = None, (False, False)
            self.birakildi.emit()
            self.update()

    def mouseDoubleClickEvent(self, e):
        self.cift.emit()


def kucukler(yol, b, medya=None):
    """(aralık saniye, [QImage]): zaman çizgisinde klibin içinde görünen küçük resimler."""
    aralik = max(0.5, b["sure"] / 60)
    o = video.okuyucu_ac(yol, b, *video.sigdir(b["en"], b["boy"], KUCUK_BOY * 4, KUCUK_BOY * 2), medya=medya)
    try:
        L = []
        for i in range(1 if b.get("resim") else max(1, int(b["sure"] / aralik))):
            im = o.kare(i * aralik)
            if im is not None:
                L.append(qresim(im).scaledToHeight(KUCUK_BOY, Qt.SmoothTransformation))
        return aralik, L
    finally:
        o.kapat()


def tepeler(ses):
    """Sesin saniyede TEPE_HIZI tepesi, 0 ile 1 arası."""
    n = video.HIZ // TEPE_HIZI
    L = []
    for i in range(0, len(ses), n * 2000):  # uzun ses belleğe bütünüyle alınmasın
        x = np.abs(np.asarray(ses[i:i + n * 2000]).astype(np.int32)).max(1)
        x = np.pad(x, (0, -len(x) % n))
        L.append(x.reshape(-1, n).max(1))
    return (np.concatenate(L) / 32768).astype(np.float32) if L else np.zeros(0, np.float32)


def elmas(c, x, y, r, dolu):
    """Anahtar karenin işareti."""
    c.setPen(QPen(QColor("#101010") if dolu else QColor(tema.YAZI2), 1.2))
    c.setBrush(QColor(tema.VURGU) if dolu else Qt.NoBrush)
    c.drawPolygon(QPolygonF([QPointF(x, y - r), QPointF(x + r, y), QPointF(x, y + r), QPointF(x - r, y)]))


Yer = namedtuple("Yer", "tur no oge bas kare ust boy")


def yerlestir(p):
    """Zaman çizgisindeki öğelerin yerleri: üstte yazılar (üst üste binenler ayrı sırada), altında üst katmanlar, klipler, en altta müzikler."""
    L, ust = [], CETVEL + 6

    def sirala(tur, ogeler, ust, boy):
        siralar = []
        for y in ogeler:
            i = next((i for i, son in enumerate(siralar) if son <= y["yer"]), None)
            if i is None:
                i = min(len(siralar), EN_COK_SIRA - 1)
                siralar[i:] = [0]
            siralar[i] = max(siralar[i], y["yer"] + y["kare"])
            L.append(Yer(tur, y["no"], y, y["yer"], y["kare"], ust + i * (boy + 3), boy))
        return ust + len(siralar) * (boy + 3)
    ust = sirala("yazi", sorted(p["yazilar"], key=lambda y: (y["altyazi"], y["yer"])), ust, YAZI_BOY)
    kat, siralar = [], 0  # üst katmanlar: önde duran, üst üste bindiklerinin yukarısındaki sırada
    for u in p["ustler"]:
        n = 1 + max((m for v, m in kat if v["yer"] < u["yer"] + u["kare"] and u["yer"] < v["yer"] + v["kare"]), default=-1)
        kat.append((u, n))
        siralar = max(siralar, n + 1)
    L += [Yer("ust", u["no"], u, u["yer"], u["kare"], ust + (siralar - 1 - n) * (UST_BOY + 3), UST_BOY) for u, n in kat]
    ust += siralar * (UST_BOY + 3)
    L += [Yer("klip", k["no"], k, n, k["kare"], ust, SERIT + DALGA) for k, n in video.baslangiclar(p)]
    sirala("ses", sorted(p["sesler"], key=lambda s: s["yer"]), ust + SERIT + DALGA + 4, SES_BOY)
    return L


class Cizgi(QWidget):
    """Zaman çizgisi: cetvel, art arda duran klipler ve oynatma çubuğu."""
    git = pyqtSignal(int)
    secildi = pyqtSignal(object)         # klip numarası ya da None
    tasindi = pyqtSignal(int, int)       # klip numarası, yeni sırası; yazıda yeni karesi
    kirpiliyor = pyqtSignal(object, int) # kenarı çekilirken: geçici proje, gösterilecek kare
    kirpildi = pyqtSignal(int, int, int) # klip numarası, kenar (-1 baş, 1 son), kaç kare
    kaydi = pyqtSignal()                 # görünen yer ya da ölçek değişti
    menu_istendi = pyqtSignal(object)
    cift = pyqtSignal(int)
    eklendi = pyqtSignal(int)            # Ctrl ile tıklanan öğe: seçime katılır ya da çıkar
    sinir_kaydi = pyqtSignal(int, int)   # klip numarası, öncekiyle sınırının kaydığı kare
    icerik_kaydi = pyqtSignal(int, int)  # klip numarası, içindeki görüntünün kaydığı kare
    anahtar_tasindi = pyqtSignal(int, int, int)  # öğe numarası, öğenin başından eski ve yeni kare

    def __init__(self, P):
        super().__init__()
        self.tekerlek = gecis.Akici(self, lambda adim, yer: self.yakinlas(1.25 ** adim, yer))
        self.kaydirma = gecis.Akici(self, lambda adim, _: self.kaydir(self.sol - adim / self.olcek), 0.5)
        self.P = P
        self.p, self.olcek, self.sol, self.kare, self.secili = video.bos(), 4.0, 0.0, 0, None  # olcek: bir karenin pikseli
        self.grup = set()  # secili ile birlikte seçilen öbür öğeler
        self.duran, self.tut, self.hedef, self.kirpma, self.yerler = None, None, None, None, []
        self.yaz(self.p)
        self.setMouseTracking(True)
        self.setAccessibleName("Zaman çizgisi")
        self.setToolTip("Cetvele tıkla ya da sürükle: o ana git   Klibi sürükle: sırasını değiştir   Kenarından çek: kısalt   Alt ile kenar: iki klibin sınırını kaydır   Alt ile klip: içindeki görüntüyü kaydır   Ctrl + tık: birlikte seç   Ctrl + tekerlek: yakınlaş")

    def yaz(self, p, sol=None):
        self.p, self.yerler, self.sol = p, yerlestir(p), self.sol if sol is None else sol
        self.klip_ust = next((y.ust for y in self.yerler if y.tur == "klip"), CETVEL + 6)
        self.setFixedHeight(max([self.klip_ust + SERIT + DALGA, *(y.ust + y.boy for y in self.yerler)]) + 8)
        self.tazele()

    def tazele(self):
        self.duran = None
        self.update()

    tema_degisti = tazele

    def x(self, kare):
        return 10 + (kare - self.sol) * self.olcek

    def kareye(self, x):
        return (x - 10) / self.olcek + self.sol

    def sigan(self):
        """Görünen genişliğe kaç kare sığıyor."""
        return max(1.0, (self.width() - 20) / self.olcek)

    def en_kucuk(self):
        return min(4.0, (self.width() - 60) / max(1, video.toplam(self.p)))

    def yakinlas(self, oran, x=None):
        """x noktasındaki an yerinde kalır; oran 0 ise tamamı sığar."""
        self.tekerlek.kes()
        x = self.x(self.kare) if x is None else x
        t = self.kareye(x)
        self.olcek = max(self.en_kucuk(), min(24.0, self.olcek * oran)) if oran else self.en_kucuk()
        self.kaydir(t - (x - 10) / self.olcek if oran else 0)

    def kaydir(self, sol):
        self.sol = max(0.0, min(sol, video.toplam(self.p) + 60 / self.olcek - self.sigan()))
        self.tazele()
        self.kaydi.emit()

    def kareyi_yaz(self, i, izle=False):
        eski, self.kare = self.x(self.kare), i
        x = self.x(i)
        if izle and not 10 <= x <= self.width() - 30:
            self.kaydir(i - self.sigan() * 0.1)
        for a in (eski, x):
            self.update(QRect(int(a) - 8, 0, 17, self.height()))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.kaydir(self.sol)

    # ---------- çizim ----------

    def paintEvent(self, _):
        c = QPainter(self)
        o = self.devicePixelRatioF()
        if self.duran is None or self.duran.size() != self.size() * o:
            self.duran = QPixmap(self.size() * o)
            self.duran.setDevicePixelRatio(o)
            d = QPainter(self.duran)
            self._ciz(d)
            d.end()
        c.drawPixmap(0, 0, self.duran)
        c.setRenderHint(QPainter.Antialiasing)
        if self.hedef is not None:
            x = self.x(self.hedef)
            c.fillRect(QRectF(x - 2, self.klip_ust - 4, 4, SERIT + DALGA + 8), QColor(tema.YAZI))
        x = self.x(self.kare)
        c.setPen(QPen(QColor(tema.VURGU), 1.5))
        c.drawLine(QPointF(x, 10), QPointF(x, self.height()))
        c.setBrush(QColor(tema.VURGU))
        c.drawPolygon(QPolygonF([QPointF(x - 6, 2), QPointF(x + 6, 2), QPointF(x + 6, 9), QPointF(x, 15), QPointF(x - 6, 9)]))

    def _ciz(self, c):
        c.fillRect(self.rect(), QColor(tema.CUKUR))
        c.fillRect(0, 0, self.width(), CETVEL, QColor(tema.PANEL))
        f = QFont("Segoe UI")
        f.setPixelSize(11)
        c.setFont(f)
        fps = self.p["fps"]
        adim = next((a for a in ADIMLAR if a * fps * self.olcek >= 72), ADIMLAR[-1])
        s = int(self.sol / fps // adim) * adim
        while (x := self.x(s * fps)) < self.width():
            c.setPen(QColor(tema.KENAR))
            c.drawLine(QPointF(x, CETVEL - 8), QPointF(x, CETVEL - 1))
            for j in range(1, 5):
                y = x + j * adim * fps * self.olcek / 5
                c.drawLine(QPointF(y, CETVEL - 4), QPointF(y, CETVEL - 1))
            c.setPen(QColor(tema.YAZI2))
            c.drawText(QPointF(x + 4, CETVEL - 9), f"{s // 3600}:{s // 60 % 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60:02d}:{s % 60:02d}")
            s += adim
        if ara := video.aralik(self.p):  # dışa aktarılacak bölüm
            x0, x1 = (self.x(n) for n in ara)
            renk = QColor(tema.VURGU)
            c.fillRect(QRectF(x0, CETVEL - 3, x1 - x0, 3), renk)
            renk.setAlpha(26)
            c.fillRect(QRectF(x0, 0, x1 - x0, self.height()), renk)
        c.setRenderHint(QPainter.Antialiasing)
        for i in self.p["isaretler"]:
            x = self.x(i["kare"])
            c.setPen(QPen(QColor(tema.LOGO[1]), 1))
            c.drawLine(QPointF(x, CETVEL - 10), QPointF(x, self.height()))
            c.setPen(Qt.NoPen)
            c.setBrush(QColor(tema.LOGO[1]))
            en = c.fontMetrics().horizontalAdvance(i["ad"]) + 8 if i["ad"] else 0
            if en:
                c.drawRoundedRect(QRectF(x, CETVEL - 16, en, 15), 3, 3)
                c.setPen(QColor("#101010"))
                c.drawText(QPointF(x + 4, CETVEL - 5), i["ad"])
            else:
                c.drawPolygon(QPolygonF([QPointF(x - 5, CETVEL - 12), QPointF(x + 5, CETVEL - 12), QPointF(x + 5, CETVEL - 6), QPointF(x, CETVEL - 1), QPointF(x - 5, CETVEL - 6)]))
        for y in self.yerler:
            r = QRectF(self.x(y.bas), y.ust, y.kare * self.olcek, y.boy)
            if r.right() > 0 and r.left() < self.width():
                {"klip": self._klip_ciz, "ust": self._klip_ciz, "yazi": self._yazi_ciz, "ses": self._ses_ciz}[y.tur](c, y.oge, r)
                self._hal_ciz(c, y.oge, r)

        for x, y in self._elmaslar():
            elmas(c, x, y, 5, True)
        c.setClipping(False)
        L = [y for y in self.yerler if y.tur == "klip"]
        for a, b in zip([None, *L], L):  # geçişler: iki klibin üst üste bindiği yer
            if b.oge["gecis"] != "yok":
                x0 = self.x(b.bas)
                en = (a.bas + a.kare - b.bas if a else min(b.kare, b.oge["gecis_sure"] * fps)) * self.olcek
                r = QRectF(x0, b.ust, max(3, en), SERIT)
                c.setPen(QPen(QColor(tema.VURGU), 1.5))
                c.setBrush(QColor(0, 0, 0, 70))
                c.drawRoundedRect(r, 4, 4)
                if en > 10:
                    c.drawLine(r.bottomLeft(), r.topRight())

    def _dalga(self, c, k, r, boy, hiz=1.0):
        """Öğenin sesinin dalgası, r'nin tabanında."""
        tepe = self.P.tepeler.get(k["yol"])
        if tepe is None or not len(tepe) or not hiz:
            return
        alt = r.bottom()
        xs = np.arange(int(max(r.left(), 0)), int(min(r.right(), self.width())) + 1)
        t = video.an(self.P.p, k, (np.append(xs, xs[-1] + 1) - r.left()) / self.olcek) * TEPE_HIZI
        a = np.minimum(t[:-1], t[1:]).astype(int).clip(0)
        b = np.maximum(a + 1, np.ceil(np.maximum(t[:-1], t[1:])).astype(int))
        v = [float(tepe[i:j].max()) if i < len(tepe) else 0.0 for i, j in zip(a, b)]
        L = k["anahtar"].get("ses")
        guc = anahtar.deger(L, (xs - r.left()) / self.olcek) if L else np.full(len(xs), k["ses"])
        ust = [QPointF(x, alt - 1 - min(1.0, y * g) * boy) for x, y, g in zip(xs, v, guc)]
        c.setPen(Qt.NoPen)
        c.setBrush(QColor(tema.LOGO[3]))
        c.drawPolygon(QPolygonF([QPointF(xs[0], alt), *ust, QPointF(xs[-1], alt)]))
        if L:  # ses düzeyi: tavanı %200
            c.setPen(QPen(QColor(tema.YAZI), 1.3))
            c.drawPolyline(QPolygonF([QPointF(x, alt - 1 - g / 2 * boy) for x, g in zip(xs, guc)]))

    def _ses_ciz(self, c, s, r):
        ic = r.adjusted(0.5, 0, -0.5, 0)
        yol = QPainterPath()
        yol.addRoundedRect(ic, 5, 5)
        c.save()
        c.setClipPath(yol)
        c.fillRect(ic, QColor(tema.KART))
        self._dalga(c, s, r, SES_BOY - 4)
        bas = max(r.left(), 0) + 7
        ad = c.fontMetrics().elidedText(video.adi(self.p["medya"], s["yol"]), Qt.ElideMiddle, int(min(r.right(), self.width()) - bas - 5))
        c.setPen(QColor(tema.YAZI))
        c.drawText(QPointF(bas, r.top() + 13), ad)
        c.restore()
        c.setBrush(Qt.NoBrush)
        secili, bozuk = s["no"] in {self.secili, *self.grup}, s["yol"] in self.P.bozuk
        c.setPen(QPen(QColor(tema.HATA if bozuk else tema.VURGU if secili else tema.KENAR), 2 if secili or bozuk else 1))
        c.drawRoundedRect(ic.adjusted(1, 1, -1, -1), 5, 5)

    def _hal_ciz(self, c, k, r):
        """Gizli öğe soluk durur; gizlinin ve kilitlinin sağ üstünde işareti vardır."""
        if k.get("gizli"):
            renk = QColor(tema.CUKUR)
            renk.setAlpha(165)
            c.fillRect(r, renk)
        x = min(r.right(), self.width()) - 20
        for ad, simge in (("kilit", "kilit"), ("gizli", "gozkapali")):
            if k.get(ad) and x > r.left() + 2:
                c.setPen(Qt.NoPen)
                c.setBrush(QColor(0, 0, 0, 170))
                c.drawRoundedRect(QRectF(x, r.top() + 2, 17, 17), 4, 4)
                tema.simge(simge, "#ffffff").paint(c, int(x) + 2, int(r.top()) + 4, 13, 13)
                x -= 20

    def _yazi_ciz(self, c, y, r):
        r, secili = r.adjusted(0.5, 0, -0.5, 0), y["no"] in {self.secili, *self.grup}
        c.setPen(QPen(QColor(tema.VURGU), 2) if secili else Qt.NoPen)
        c.setBrush(QColor(tema.LOGO[2 if y["altyazi"] else 1]))
        c.drawRoundedRect(r.adjusted(1, 1, -1, -1) if secili else r, 4, 4)
        bas = max(r.left(), 0) + 7
        ad = c.fontMetrics().elidedText(" ".join(y["yazi"].split()) or dil.c(videoyazi.SEKILLER.get(y["sekil"], "Boş yazı")), Qt.ElideRight, int(min(r.right(), self.width()) - bas - 5))
        c.setPen(QColor("#101010"))
        c.drawText(QPointF(bas, r.top() + 15), ad)

    def _klip_ciz(self, c, k, r):
        ic = r.adjusted(0.5, 0, -0.5, 0)
        yol = QPainterPath()
        yol.addRoundedRect(ic, 5, 5)
        c.save()
        c.setClipPath(yol)
        c.fillRect(ic, QColor(tema.KART))
        sn = self.olcek * self.p["fps"]  # bir saniyenin pikseli
        gor0, gor1 = max(r.left(), 0), min(r.right(), self.width())
        kucuk = self.P.kucukler.get(k["yol"])
        if kucuk and kucuk[1]:
            aralik, L = kucuk
            en = L[0].width()
            x = r.left() + int((gor0 - r.left()) / en) * en
            while x < gor1:
                t = video.an(self.P.p, k, (x - r.left()) / self.olcek)
                c.drawImage(QPointF(x, r.top()), L[min(len(L) - 1, max(0, int(t / aralik)))])
                x += en
        if r.height() > UST_BOY:
            self._dalga(c, k, r, DALGA - 5, k["hiz"])
        if r.width() > 60:
            ad = c.fontMetrics().elidedText(dil.c("Donuk  " if not k["hiz"] else "Değişen hız  " if "hiz" in k["anahtar"] else "" if k["hiz"] == 1 else f"{k['hiz']:.4g}x  ") + dil.c("Geriye  " if k["ters"] else "") + video.adi(self.p["medya"], k["yol"]), Qt.ElideMiddle, int(min(240, gor1 - max(gor0, r.left()) - 18))) if k["yol"] != video.AYAR else dil.c("Ayar katmanı")
            en = c.fontMetrics().horizontalAdvance(ad)
            if ad:
                c.setPen(Qt.NoPen)
                c.setBrush(QColor(0, 0, 0, 170))
                c.drawRoundedRect(QRectF(max(gor0, r.left()) + 6, r.top() + 5, en + 10, 16), 4, 4)
                c.setPen(QColor("#f2f2f2"))
                c.drawText(QPointF(max(gor0, r.left()) + 11, r.top() + 17), ad)
        c.restore()
        c.setBrush(Qt.NoBrush)
        secili, bozuk = k["no"] in {self.secili, *self.grup}, k["yol"] in self.P.bozuk
        c.setPen(QPen(QColor(tema.HATA if bozuk else tema.VURGU if secili else tema.KENAR), 2 if secili or bozuk else 1))
        c.drawRoundedRect(ic.adjusted(1, 1, -1, -1), 5, 5)

    # ---------- fare ----------

    def _elmaslar(self):
        """Seçili öğenin anahtar karelerinin ekrandaki yerleri."""
        y = next((y for y in self.yerler if y.no == self.secili), None)
        return [(self.x(y.bas + n), y.ust + (SERIT if y.tur == "klip" else y.boy) - 7) for n in anahtar.anlar(y.oge)] if y else []

    def elmas_bul(self, yer):
        """Farenin altındaki anahtarın öğe başından karesi ya da None."""
        L = [(abs(x - yer.x()), i) for i, (x, y) in enumerate(self._elmaslar()) if abs(x - yer.x()) <= 6 and abs(y - yer.y()) <= 7]
        return anahtar.anlar(video.oge_bul(self.p, self.secili)[1])[min(L)[1]] if L else None

    def _anahtar_tasi(self, x):
        no, eski, p = self.tut[1:]
        q = json.loads(json.dumps(p))
        k, n = video.oge_bul(q, no)[1:]
        self.kirpma = max(0, min(k["kare"] - 1, self._yapis(self.kareye(x), p, no) - n))
        anahtar.tasi(k, eski, self.kirpma)
        self.yaz(q)

    def oge(self, yer):
        """Farenin altındaki öğenin yeri (Yer) ya da None; üst üste binenlerde sonra çizilen."""
        t = self.kareye(yer.x())
        return next((y for y in reversed(self.yerler) if y.ust <= yer.y() <= y.ust + y.boy and y.bas <= t < y.bas + y.kare), None)

    def kenar_bul(self, yer):
        """(öğe numarası, kenar -1 ya da 1); fare bir öğenin ucunda değilse None."""
        y = self.oge(yer)
        if y:
            a, b = self.x(y.bas), self.x(y.bas + y.kare)
            pay = min(KENAR_PAYI, (b - a) / 4)
            if yer.x() < a + pay:
                return y.no, -1
            if yer.x() > b - pay:
                return y.no, 1
        return None

    def _yapis(self, t, p, no, uzunluk=0):
        """t karesini oynatma çubuğuna, klip ve öbür öğelerin sınırlarına yapıştırır. uzunluk verilirse öğenin sonu da yapışır."""
        L = {self.kare, 0, *(i["kare"] for i in p["isaretler"]), *(n for y in yerlestir(p) if y.no != no for n in (y.bas, y.bas + y.kare))}
        n, y = min(((n, u) for n in L for u in (0, uzunluk)), key=lambda x: abs(x[0] - x[1] - t))
        return max(0, n - y) if abs(n - y - t) * self.olcek < 7 else max(0, round(t))

    def _kirp(self, x):
        no, kenar, n, p, sol = self.tut[1:]
        q = json.loads(json.dumps(p))
        self.kirpma = fark = video.kisalt(q, no, kenar, self._yapis((x - 10) / self.olcek + sol, p, no) - n)
        tur, k, bas = video.oge_bul(q, no)
        self.yaz(q, sol - fark if kenar < 0 and tur == "klip" else sol)  # klibin başı çekilirken sonu yerinde dursun
        self.kirpiliyor.emit(q, bas if kenar < 0 else bas + k["kare"] - 1)

    def _sinir(self, x):
        no, n, p, sol = self.tut[1:]
        q = json.loads(json.dumps(p))
        self.kirpma = video.sinir_kaydir(q, no, self._yapis((x - 10) / self.olcek + sol, p, no) - n)
        self.yaz(q)
        self.kirpiliyor.emit(q, n + self.kirpma)

    def _icerik(self, x):
        no, bas_x, p = self.tut[1:]
        q = json.loads(json.dumps(p))
        self.kirpma = video.icerik_kaydir(q, no, round((x - bas_x) / self.olcek))
        self.yaz(q)
        self.kirpiliyor.emit(q, self.kare)

    def _tasi(self, x):
        no, bas_x, p = self.tut[1:]
        q = json.loads(json.dumps(p))
        k = video.oge_bul(q, no)[1]
        k["yer"] = self._yapis(k["yer"] + (x - bas_x) / self.olcek, p, no, k["kare"])
        self.kirpma = k["yer"]
        video.birlikte_kaydir(q, self.grup, k["yer"] - video.oge_bul(p, no)[2])
        self.yaz(q)

    def _git(self, x):
        i = next((i["kare"] for i in self.p["isaretler"] if abs(self.x(i["kare"]) - x) < 5), round(self.kareye(x)))  # işarete yapışır
        self.git.emit(max(0, min(i, max(0, video.toplam(self.p) - 1))))

    def mousePressEvent(self, e):
        if e.button() not in (Qt.LeftButton, Qt.RightButton):
            return
        n = self.elmas_bul(e.pos())
        if n is not None and e.button() == Qt.LeftButton:
            self.kirpma, self.tut = None, ("anahtar", self.secili, n, self.p)
            self.git.emit(video.oge_bul(self.p, self.secili)[2] + n)
            return
        k, uc = self.oge(e.pos()), self.kenar_bul(e.pos())
        if k and e.modifiers() & Qt.ControlModifier and e.button() == Qt.LeftButton:
            self.eklendi.emit(k.no)
            return
        self.secildi.emit(k and k.no)
        self.kirpma = None
        if k and k.oge.get("kilit") and e.button() == Qt.LeftButton:  # seçilir ama çekilmez
            self.tut = "cubuk",
            self._git(e.x())
            return
        if e.button() == Qt.RightButton:
            if k:
                self.menu_istendi.emit(e.globalPos())
        elif k and e.modifiers() & Qt.AltModifier and k.tur in ("klip", "ust"):
            sira = [y.no for y in self.yerler if y.tur == "klip"]
            j = sira.index(k.no) + (uc[1] > 0) if uc and k.tur == "klip" else 0
            if 0 < j < len(sira):
                self.tut = "sinir", sira[j], video.oge_bul(self.p, sira[j])[2], self.p, self.sol
            else:
                self.tut = "icerik", k.no, e.x(), self.p
        elif uc:
            self.tut = "kenar", *uc, k.bas + (k.kare if uc[1] > 0 else 0), self.p, self.sol
        elif k and k.tur != "klip":
            self.tut = "oge", k.no, e.x(), self.p
        else:
            self.tut = ("klip", k.no, e.x()) if k else ("cubuk",)
            self._git(e.x())

    def mouseMoveEvent(self, e):
        if not self.tut:
            self.setCursor(Qt.PointingHandCursor if self.elmas_bul(e.pos()) is not None else Qt.SizeHorCursor if self.kenar_bul(e.pos()) else Qt.ArrowCursor)
            return
        tur = self.tut[0]
        if tur == "kenar":
            self._kirp(e.x())
        elif tur == "cubuk":
            self._git(e.x())
        elif tur == "anahtar":
            if self.kirpma is not None or abs(self.x(video.oge_bul(self.p, self.tut[1])[2] + self.tut[2]) - e.x()) > 4:
                self._anahtar_tasi(e.x())
        elif tur == "sinir":
            self._sinir(e.x())
        elif tur == "icerik":
            self.setCursor(Qt.SizeAllCursor)
            self._icerik(e.x())
        elif tur == "oge":
            if self.kirpma is not None or abs(e.x() - self.tut[2]) > 4:
                self._tasi(e.x())
        elif self.hedef is not None or abs(e.x() - self.tut[2]) > 8:
            L = [n for _, n in video.baslangiclar(self.p)] + [video.toplam(self.p)]
            t = self.kareye(e.x())
            self.hedef = min(L, key=lambda n: abs(n - t))
            self.setCursor(Qt.ClosedHandCursor)
            self.update()

    def mouseReleaseEvent(self, e):
        tut, hedef, self.tut, self.hedef = self.tut, self.hedef, None, None
        self.unsetCursor()
        self.update()
        if not tut:
            return
        if tut[0] in ("kenar", "oge"):
            self.yaz(tut[4 if tut[0] == "kenar" else 3])  # asıl değişikliği pencere yapar
            if self.kirpma is not None:
                self.kirpildi.emit(*tut[1:3], self.kirpma) if tut[0] == "kenar" else self.tasindi.emit(tut[1], self.kirpma)
            elif tut[0] == "oge":
                self._git(e.x())
            self.kaydir(self.sol)
        elif tut[0] in ("sinir", "icerik"):
            self.yaz(tut[3])
            if self.kirpma:
                (self.sinir_kaydi if tut[0] == "sinir" else self.icerik_kaydi).emit(tut[1], self.kirpma)
            else:
                self.git.emit(self.kare)  # önizleme eski hâline
        elif tut[0] == "anahtar":
            self.yaz(tut[3])
            if self.kirpma not in (None, tut[2]):
                self.anahtar_tasindi.emit(*tut[1:3], self.kirpma)
        elif tut[0] == "klip" and hedef is not None:
            L = [n for _, n in video.baslangiclar(self.p)]
            eski = next(i for i, k in enumerate(self.p["klipler"]) if k["no"] == tut[1])
            yeni = bisect_right(L, hedef - 1)  # hedefin solunda kalan klip sayısı
            yeni -= yeni > eski
            if yeni != eski:
                self.tasindi.emit(tut[1], yeni)

    def mouseDoubleClickEvent(self, e):
        k = self.oge(e.pos())
        self.cift.emit(k.no) if k and e.button() == Qt.LeftButton else super().mouseDoubleClickEvent(e)

    def wheelEvent(self, e):
        d = e.angleDelta().y() or e.angleDelta().x()
        if e.modifiers() & Qt.ControlModifier:
            self.tekerlek.ekle(d / 120, e.pos().x(), abs(d) < 60)
        else:
            self.kaydirma.ekle(d * 0.6, None, abs(d) < 60)
