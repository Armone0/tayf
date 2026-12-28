# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Tepegöz'ün ekrandaki parçaları: önizleme, zaman çizgisi ve kareleri arka planda hazırlayan iş parçacığı."""
import json
import threading
from bisect import bisect_right
from collections import deque
from pathlib import Path

import numpy as np
from PyQt5.QtCore import QPointF, QRect, QRectF, Qt, QThread, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPen, QPixmap, QPolygonF
from PyQt5.QtWidgets import QSizePolicy, QWidget

import tema
import video

ONDEN = 8  # çalarken önceden hazırlanan kare
KUCUK_BOY = 46
TEPE_HIZI = 50  # saniyede kaç ses tepesi saklanır
CETVEL, SERIT, DALGA = 26, KUCUK_BOY, 34
KENAR_PAYI = 8  # klibin ucundan tutulan genişlik
ADIMLAR = (1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 1800, 3600)


def qresim(im):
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
        self.kosul = threading.Condition()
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
        c, boyut, son, surum = None, None, -1, -1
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
            if c is None or yeni != boyut:
                if c:
                    c.kapat()
                c, boyut = video.Cizer(*yeni), yeni
            im = qresim(c.kare(p, i))
            with self.kosul:
                if surum == self.surum:
                    son = i
                    if not ilk:
                        self.sira.append((i, im))
            if ilk:
                self.hazir.emit(i, im)
        if c:
            c.kapat()

    def kapat(self):
        with self.kosul:
            self.kapan = True
            self.kosul.notify()
        self.wait(5000)


class Ekran(QWidget):
    """Önizleme: kareyi sığdırıp ortalar."""

    def __init__(self):
        super().__init__()
        self.resim = None
        self.setMinimumSize(240, 160)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def goster(self, im):
        self.resim = im
        self.update()

    def kare_yeri(self):
        w, h = self.resim.width(), self.resim.height()
        o = min((self.width() - 24) / w, (self.height() - 24) / h)
        return QRectF((self.width() - w * o) / 2, (self.height() - h * o) / 2, w * o, h * o)

    def paintEvent(self, _):
        c = QPainter(self)
        c.fillRect(self.rect(), QColor(tema.FOTO_ZEMIN))
        if self.resim:
            c.setRenderHint(QPainter.SmoothPixmapTransform)
            c.drawImage(self.kare_yeri(), self.resim)


def kucukler(yol, b):
    """(aralık saniye, [QImage]): zaman çizgisinde klibin içinde görünen küçük resimler."""
    aralik = max(0.5, b["sure"] / 60)
    o = video.Okuyucu(yol, b, *video.sigdir(b["en"], b["boy"], KUCUK_BOY * 4, KUCUK_BOY * 2))
    try:
        L = []
        for i in range(max(1, int(b["sure"] / aralik))):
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


class Cizgi(QWidget):
    """Zaman çizgisi: cetvel, art arda duran klipler ve oynatma çubuğu."""
    git = pyqtSignal(int)
    secildi = pyqtSignal(object)         # klip numarası ya da None
    tasindi = pyqtSignal(int, int)       # klip numarası, yeni sırası
    kirpiliyor = pyqtSignal(object, int) # kenarı çekilirken: geçici proje, gösterilecek kare
    kirpildi = pyqtSignal(int, int, int) # klip numarası, kenar (-1 baş, 1 son), kaç kare
    kaydi = pyqtSignal()                 # görünen yer ya da ölçek değişti
    menu_istendi = pyqtSignal(object)

    def __init__(self, P):
        super().__init__()
        self.P = P
        self.p, self.olcek, self.sol, self.kare, self.secili = video.bos(), 4.0, 0.0, 0, None  # olcek: bir karenin pikseli
        self.duran, self.tut, self.hedef, self.kirpma = None, None, None, 0
        self.setFixedHeight(CETVEL + SERIT + DALGA + 14)
        self.setMouseTracking(True)
        self.setAccessibleName("Zaman çizgisi")
        self.setToolTip("Cetvele tıkla ya da sürükle: o ana git   Klibi sürükle: sırasını değiştir   Kenarından çek: kısalt   Ctrl + tekerlek: yakınlaş")

    def yaz(self, p):
        self.p = p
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
            c.fillRect(QRectF(x - 2, CETVEL, 4, SERIT + DALGA + 8), QColor(tema.YAZI))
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
        c.setRenderHint(QPainter.Antialiasing)
        for k, n in video.baslangiclar(self.p):
            r = QRectF(self.x(n), CETVEL + 6, k["kare"] * self.olcek, SERIT + DALGA)
            if r.right() > 0 and r.left() < self.width():
                self._klip_ciz(c, k, r)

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
                t = k["bas"] + (x - r.left()) / sn
                c.drawImage(QPointF(x, r.top()), L[min(len(L) - 1, int(t / aralik))])
                x += en
        tepe = self.P.tepeler.get(k["yol"])
        alt = r.bottom()
        if tepe is not None and len(tepe):
            xs = np.arange(int(gor0), int(gor1) + 1)
            a = ((k["bas"] + (xs - r.left()) / sn) * TEPE_HIZI).astype(int).clip(0)
            b = np.maximum(a + 1, a + int(np.ceil(TEPE_HIZI / sn)))
            v = [float(tepe[i:j].max()) if i < len(tepe) else 0.0 for i, j in zip(a, b)]
            ust = [QPointF(x, alt - 1 - min(1.0, y * k["ses"]) * (DALGA - 5)) for x, y in zip(xs, v)]
            c.setPen(Qt.NoPen)
            c.setBrush(QColor(tema.LOGO[3]))
            c.drawPolygon(QPolygonF([QPointF(xs[0], alt), *ust, QPointF(xs[-1], alt)]))
        if r.width() > 60:
            ad = c.fontMetrics().elidedText(Path(k["yol"]).name, Qt.ElideMiddle, int(min(240, gor1 - max(gor0, r.left()) - 18)))
            en = c.fontMetrics().horizontalAdvance(ad)
            if ad:
                c.setPen(Qt.NoPen)
                c.setBrush(QColor(0, 0, 0, 170))
                c.drawRoundedRect(QRectF(max(gor0, r.left()) + 6, r.top() + 5, en + 10, 16), 4, 4)
                c.setPen(QColor("#f2f2f2"))
                c.drawText(QPointF(max(gor0, r.left()) + 11, r.top() + 17), ad)
        c.restore()
        c.setBrush(Qt.NoBrush)
        secili, bozuk = k["no"] == self.secili, k["yol"] in self.P.bozuk
        c.setPen(QPen(QColor(tema.HATA if bozuk else tema.VURGU if secili else tema.KENAR), 2 if secili or bozuk else 1))
        c.drawRoundedRect(ic.adjusted(1, 1, -1, -1), 5, 5)

    # ---------- fare ----------

    def klip_bul(self, yer):
        if CETVEL + 6 <= yer.y() <= CETVEL + 6 + SERIT + DALGA:
            x = video.bul(self.p, int(np.floor(self.kareye(yer.x()))))
            return x and x[0]
        return None

    def kenar_bul(self, yer):
        """(klip numarası, kenar -1 ya da 1); fare bir klibin ucunda değilse None."""
        k = self.klip_bul(yer)
        if k:
            n = video.klip_bul(self.p, k["no"])[1]
            a, b = self.x(n), self.x(n + k["kare"])
            pay = min(KENAR_PAYI, (b - a) / 4)
            if yer.x() < a + pay:
                return k["no"], -1
            if yer.x() > b - pay:
                return k["no"], 1
        return None

    def _yapis(self, t, p):
        """t karesini oynatma çubuğuna ve klip sınırlarına yapıştırır."""
        L = [self.kare, *(n for _, n in video.baslangiclar(p)), video.toplam(p)]
        y = min(L, key=lambda n: abs(n - t))
        return y if abs(y - t) * self.olcek < 7 else round(t)

    def _kirp(self, x):
        no, kenar, n, p, sol = self.tut[1:]
        q = json.loads(json.dumps(p))
        fark = video.kisalt(q, no, kenar, self._yapis((x - 10) / self.olcek + sol, p) - n)
        self.p, self.kirpma = q, fark
        k, bas = video.klip_bul(q, no)
        self.sol = sol - fark if kenar < 0 else sol  # başı çekilirken klibin sonu yerinde dursun
        self.tazele()
        self.kirpiliyor.emit(q, bas if kenar < 0 else bas + k["kare"] - 1)

    def _git(self, x):
        self.git.emit(max(0, min(round(self.kareye(x)), max(0, video.toplam(self.p) - 1))))

    def mousePressEvent(self, e):
        if e.button() not in (Qt.LeftButton, Qt.RightButton):
            return
        k, uc = self.klip_bul(e.pos()), self.kenar_bul(e.pos())
        self.secildi.emit(k and k["no"])
        if e.button() == Qt.RightButton:
            if k:
                self.menu_istendi.emit(e.globalPos())
        elif uc:
            n = video.klip_bul(self.p, uc[0])[1] + (k["kare"] if uc[1] > 0 else 0)
            self.tut, self.kirpma = ("kenar", *uc, n, self.p, self.sol), 0
        else:
            self.tut = ("klip", k["no"], e.x()) if k else ("cubuk",)
            self._git(e.x())

    def mouseMoveEvent(self, e):
        if not self.tut:
            self.setCursor(Qt.SizeHorCursor) if self.kenar_bul(e.pos()) else self.unsetCursor()
            return
        if self.tut[0] == "kenar":
            self._kirp(e.x())
        elif self.tut[0] == "cubuk":
            self._git(e.x())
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
        if tut and tut[0] == "kenar":
            self.p = tut[4]
            if self.kirpma:
                self.kirpildi.emit(*tut[1:3], self.kirpma)
            self.kaydir(self.sol)
        elif tut and tut[0] == "klip" and hedef is not None:
            L = [n for _, n in video.baslangiclar(self.p)]
            eski = next(i for i, k in enumerate(self.p["klipler"]) if k["no"] == tut[1])
            yeni = bisect_right(L, hedef - 1)  # hedefin solunda kalan klip sayısı
            yeni -= yeni > eski
            if yeni != eski:
                self.tasindi.emit(tut[1], yeni)

    def wheelEvent(self, e):
        d = e.angleDelta().y() or e.angleDelta().x()
        if e.modifiers() & Qt.ControlModifier:
            self.yakinlas(1.25 ** (d / 120), e.pos().x())
        else:
            self.kaydir(self.sol - d * 0.6 / self.olcek)
