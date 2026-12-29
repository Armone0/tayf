# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Mergen: piksel çizim penceresi. Hesabı piksel.py'dedir."""
from pathlib import Path

import numpy as np
from PIL import Image
from PyQt5.QtCore import QBuffer, QEvent, QLineF, QMimeData, QPointF, QRect, QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QBrush, QColor, QIcon, QImage, QKeySequence, QPainter, QPen, QPixmap, QRegion, QTransform
from PyQt5.QtWidgets import (QAbstractSpinBox, QAction, QActionGroup, QApplication, QCheckBox, QColorDialog, QComboBox, QDialog, QDockWidget,
                             QFileDialog, QFormLayout, QGridLayout, QHBoxLayout, QInputDialog, QLabel, QListWidget, QListWidgetItem, QMenu,
                             QMessageBox, QPushButton, QScrollArea, QSizePolicy, QSpinBox, QToolBar, QToolButton, QVBoxLayout, QWidget)

import dil
import dosya
import gecis
import halka
import piksel as P
import pikselarac as A
import tema
from katman import BICIM, Studyo, _dugmeler
from onizle import Onizleme
from parcalar import VURGU, AnaPencere, Isci, Kaydirici, _Cubuk, kart
from pikseldonus import Donusturme
from pikselcesit import Cesitler
from pikselfilm import Filmler, film_oku
from pikselfoto import Fotolar, PaletPenceresi, kaynak_oku, palete_uydur, renklere_indir
from pikselhazir import Hazirlar
from pikselkare import ONCE, SONRA, Ambar, Kareler, _zar
from pikselkaro import KaroAraci, Karolar, yay
from pikseltablo import Tablolar
from pikselyazi import YaziPenceresi

ARACLAR = [("kalem", "Kalem", "B", "Sol tuş birinci, sağ tuş ikinci renkle çizer. Shift ile tıkla: son noktadan düz çizgi. Ctrl + sağ tık: araçlar ve renkler."),
           ("golge", "Gölge", "K", "Sol tuş pikseli paletteki bir ton koyusuna, sağ tuş açığına çeker. Üstünden yeniden geçince bir basamak daha."),
           ("sprey", "Sprey", "J", "Basılı tut, renk çevreye serpilir. Sağ tuş ikinci renk."),
           ("silgi", "Silgi", "E", "Pikselleri saydam yapar."),
           ("doldur", "Doldur", "G", "Tıkladığın renkteki alanı boyar."),
           ("gecis", "Geçiş", "Shift+G", "Tıkladığın alanı ya da seçimi, sürüklediğin yönde birinci renkten ikinciye boyar. Sağ tuş ters çevirir."),
           ("cizgi", "Çizgi", "L", "Sürükle; Shift düzgün açılarda tutar."),
           ("egri", "Eğri", "C", "İki ucu için sürükle; bırakınca fareyle bük ve tıkla. Esc vazgeçer."),
           ("dikdortgen", "Dikdörtgen", "U", "Sürükle; Shift kare yapar."),
           ("cokgen", "Çokgen", "P", "Köşelere tek tek tıkla. İlk köşeye tıklamak, çift tıklamak ya da Enter bitirir, Esc vazgeçer."),
           ("elips", "Elips", "O", "Sürükle; Shift daire yapar."),
           ("yazi", "Yazı", "T", "Yazının sol üst köşesi nereye gelsin, oraya tıkla. Yazı ayrı katmana gelir, sürükleyip yerini ayarlarsın."),
           ("karo", "Karo koy", "N", "Karo seti penceresinde seçtiğin karoyu koyar. Sağ tuş hücreyi boşaltır, Alt ile tıklamak karoyu alır."),
           ("damlalik", "Renk al", "I", "Tıkladığın pikselin rengini alır. Çizerken Alt'a basılı tutmak da aynı işi yapar."),
           None,
           ("secim", "Dikdörtgen seç", "M", "Shift ekler, Alt ya da sağ tuş çıkarır. Seçimin içinden sürükleyince pikseller taşınır."),
           ("kement", "Serbest seç", "Q", "Çevresini çizerek seç. Shift ekler, Alt ya da sağ tuş çıkarır."),
           ("degnek", "Aynı rengi seç", "W", "Tıkladığın renkteki alanı seçer. Shift ekler, Alt ya da sağ tuş çıkarır."),
           ("tasi", "Taşı", "V", "Seçili pikselleri, seçim yoksa bütün katmanı taşır. Ctrl ile sürükle: kopyasını taşır."),
           ("el", "Tuvali kaydır", "H", "Orta tuş ya da boşluk tuşu da kaydırır.")]
SIMGE = {"doldur": "kova", "dikdortgen": "kutu", "elips": "daire", "secim": "dikdortgen"}
AILE = ("kalem", "golge", "sprey"), ("doldur", "gecis"), ("cizgi", "egri"), ("dikdortgen", "cokgen")  # raydaki tek düğmeyi paylaşanlar
HALKA_ARACLARI = "kalem", "silgi", "doldur", "cizgi", "dikdortgen", "elips", "golge", "secim", "damlalik"
HALKA_RENK = 20, 40  # bir ve iki sıraya sığan renk
CIZEN = ("kalem", "silgi", "golge", "sprey", "cizgi", "egri", "dikdortgen", "cokgen", "elips")
ELLE = ("kalem", "silgi", "golge")  # fareyi izleyenler
SECEN = ("secim", "kement", "degnek")
OLCEKLER = (1, 2, 3, 4, 6, 8, 12, 16, 24, 32, 48, 64, 96)  # bir pikselin ekrandaki kenarı
KATLAR = (1, 2, 4, 5, 8, 10, 16, 20, 32)
HAZIR_BOY = (("16 x 16, simge", 16, 16), ("32 x 32, karakter", 32, 32), ("48 x 48", 48, 48), ("64 x 64", 64, 64), ("128 x 128, sahne", 128, 128),
             ("320 x 180, oyun ekranı", 320, 180))
RESIMLER = (".png", ".gif", ".webp", ".bmp", ".jpg", ".jpeg")
GECMIS_BELLEK = 300_000_000


def qresim(a):
    """RGBA dizi -> kendi belleği olan görüntü."""
    a = np.ascontiguousarray(a)
    return QImage(a.data, a.shape[1], a.shape[0], a.shape[1] * 4, QImage.Format_RGBA8888).copy()


def dama():
    """Saydam yerlerin arkasındaki kareli zemin."""
    p = QPixmap(16, 16)
    p.fill(QColor("#4a4a4a"))
    c = QPainter(p)
    c.fillRect(0, 0, 8, 8, QColor("#3c3c3c"))
    c.fillRect(8, 8, 8, 8, QColor("#3c3c3c"))
    c.end()
    return QBrush(p)


def cevre(m):
    """Maskenin kenar çizgileri; aynı doğrultudakiler tek parçadır."""
    L = []
    for a, dik in ((m, False), (m.T, True)):
        d = np.diff(np.pad(a.astype(np.int8), ((1, 1), (0, 0))), axis=0) != 0  # satırlar arasındaki sınır
        k = np.diff(np.pad(d.astype(np.int8), ((0, 0), (1, 1))), axis=1)
        for (y, b), (_, s) in zip(np.argwhere(k == 1).tolist(), np.argwhere(k == -1).tolist()):
            L.append(QLineF(y, b, y, s) if dik else QLineF(b, y, s, y))
    return L


class Tuval(Donusturme, KaroAraci, QWidget):
    """Büyütülmüş çizim. Araç bitince yeni belgeyi degisti ile verir; geçmişi pencere tutar."""
    degisti = pyqtSignal(object, str)  # yeni belge, birleşme anahtarı
    renk_alindi = pyqtSignal(str, bool)  # renk, sağ tuş mu
    mesaj = pyqtSignal(str)
    durum = pyqtSignal()
    ciziliyor = pyqtSignal()
    kare_adimi = pyqtSignal(int)
    yazi_iste = pyqtSignal(int, int)
    karo_alindi = pyqtSignal()
    halka_istendi = pyqtSignal(object)  # Ctrl + sağ tıkın yeri
    oynat, dur = pyqtSignal(), pyqtSignal()

    def __init__(self):
        super().__init__()
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName("Çizim")
        self.b, self.i, self.arac = None, 0, "kalem"
        self.renkler = ["#16141c", "#f6f2ea"]
        self.ayar = {"boy": 1, "yuvarlak": False, "kusursuz": False, "ayna_x": False, "ayna_y": False, "dolu": False, "tolerans": 0,
                     "bitisik": True, "hepsi": False, "yalniz_dolu": False,
                     "alan": 16, "yogunluk": 8, "renk_sayisi": 4, "desen": 4, "daire": False}
        self.karo_no = None  # setten seçili karo
        self._ornek = None, None  # örnek resim ve görüntüsü
        self.buyume = gecis.OlcekGecisi(self)
        self.firca, self._firca_cevre = None, []  # seçimden alınan resimli fırça
        self.rng = np.random.default_rng()
        self.sprey_saat = QTimer(self, interval=30, timeout=self._puskurt)
        self.izgara, self.sigdi, self.bosluk = True, True, False
        self.n, self.kay = 1, (0, 0)  # fiziksel ekran pikseli: ekran %125 ölçekliyken de bütün pikseller eşit görünür
        self.is_ = self.imlec = self.son = self.yuzen = None
        self.zemin, self._secim, self._cevre = dama(), None, []
        self.eksen = [None, None]  # ayna ekseninin yeri (piksel.aynala); None ortadadır
        self.a = self.im = None
        self.karo = False, False  # yana, aşağı döşenen desen
        self.oynayan = None  # animasyon oynarken gösterilen kare
        self._imlec_yeri, self._kareli = QRect(), (None, None)  # fırça izinin ekranda son çizildiği yer; ızgara döşemesi
        self.sogan, self.zar_sayisi, self.zarlar, self.opak = False, (1, 1), Ambar(100_000_000, _zar), False

    # --- görünüm ---

    def yaz(self, b, i):
        """Belgeyi gösterir."""
        yeni = not self.b or not b or (self.b.en, self.b.boy) != (b.en, b.boy)
        self.b, self.i, self.is_ = b, i, None
        if b:
            self.a = P.birlestir(b)
            self.im = QImage(self.a.data, b.en, b.boy, b.en * 4, QImage.Format_RGBA8888)
            self.opak = bool((self.a[..., 3] > 0).mean() > 0.98)
        if yeni:
            self.son, self.eksen = None, [None, None]
            self.sigdir()
        self._imlec_bicimi()
        self.update()

    def _tazele(self, kutu, yerine):
        """Çizim sürerken yalnız değişen bölge yeniden birleştirilir."""
        if kutu:
            x0, y0, x1, y1 = kutu
            self.a[y0:y1, x0:x1] = P.birlestir(self.b, kutu, yerine)
            self.ciziliyor.emit()
        self._yenile(kutu if self.is_ and self.is_["tur"] in CIZEN else None)

    def _yenile(self, kutu):
        """Ekranın yalnız çizimin bu parçasını ve fırça izini yeniler; büyük pencerede hepsini çizmek kalemi geciktirir."""
        if not kutu or any(self.karo):  # döşenen desende her kopya değişir
            self.update()
        else:
            self.update(self._ekran_yeri(*kutu))
            self.update(self._imlec_yeri)

    def _ekran_yeri(self, x0, y0, x1, y1):
        """Çizimdeki kutunun penceredeki yeri; kenar çizgileri için biraz geniş."""
        d, n, (kx, ky) = self.devicePixelRatioF(), self.n, self.kay
        return QRectF((kx + x0 * n) / d, (ky + y0 * n) / d, (x1 - x0) * n / d, (y1 - y0) * n / d).toAlignedRect().adjusted(-4, -4, 4, 4)

    def _iz_boyu(self, a):
        """Fırça izinin eni, boyu."""
        if self.firca is not None and a in ("kalem", "silgi"):
            return self.firca.shape[1::-1]
        return (self.ayar["alan" if a == "sprey" else "boy"],) * 2

    def _iz_yeri(self):
        """İmleçteki fırça izinin ya da karonun penceredeki yeri."""
        a = self._gecerli()
        if not self.imlec or a not in CIZEN and a != "karo":
            return QRect()
        if a == "karo":
            if not self.b.karo:
                return QRect()
            (w, h), (x, y) = self.b.karo, self._hucre(self.imlec)
            return self._ekran_yeri(x * w, y * h, (x + 1) * w, (y + 1) * h)
        w, h = self._iz_boyu(a)
        x, y = self.imlec[0] - w // 2, self.imlec[1] - h // 2
        return self._ekran_yeri(x, y, x + w, y + h)

    def _fiziksel(self):
        d = self.devicePixelRatioF()
        return self.width() * d, self.height() * d, d

    def sigdir(self):
        self.sigdi = True
        if self.b:
            W, H, _ = self._fiziksel()
            x, y = (1.7 if k else 1 for k in self.karo)  # döşerken komşuların da bir kısmı görünsün
            self.n = max(1, min(96, int(min((W - 40) / self.b.en / x, (H - 40) / self.b.boy / y))))
            self.kay = round((W - self.b.en * self.n) / 2), round((H - self.b.boy * self.n) / 2)
        self.durum.emit()
        self.update()

    def yakinlas(self, yon, pos=None):
        """yon: +1 yakınlaş, -1 uzaklaş, 0 gerçek boy. pos'un altındaki piksel yerinde kalır."""
        if not self.b:
            return
        W, H, d = self._fiziksel()
        x, y = (pos.x() * d, pos.y() * d) if pos else (W / 2, H / 2)
        n = (1 if not yon else next((o for o in OLCEKLER if o > self.n), OLCEKLER[-1]) if yon > 0 else
             next((o for o in OLCEKLER[::-1] if o < self.n), 1))
        o = n / self.n
        kay = round(x - (x - self.kay[0]) * o), round(y - (y - self.kay[1]) * o)

        def uygula():
            self.kay, self.n, self.sigdi = kay, n, False
            self.durum.emit()
            self.update()
        self.buyume.gec((self.n, *self.kay), (n, *kay), uygula)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self.sigdi:
            self.sigdir()
        elif e.oldSize().isValid():  # yakınlaşmışken ortadaki yer ortada kalır
            d, f = self.devicePixelRatioF(), e.size() - e.oldSize()
            self.kay = self.kay[0] + round(f.width() * d / 2), self.kay[1] + round(f.height() * d / 2)

    def piksel(self, pos):
        d = self.devicePixelRatioF()
        return int((pos.x() * d - self.kay[0]) // self.n), int((pos.y() * d - self.kay[1]) // self.n)

    def yeri(self, x, y):
        """Pikselin ortasının pencerede durduğu yer."""
        d = self.devicePixelRatioF()
        return QPointF((self.kay[0] + (x + 0.5) * self.n) / d, (self.kay[1] + (y + 0.5) * self.n) / d)

    def icinde(self, p):
        return 0 <= p[0] < self.b.en and 0 <= p[1] < self.b.boy

    # --- karo modu ---

    def karo_yaz(self, x, y):
        self.vazgec()
        self.karo = bool(x), bool(y)
        if self.sigdi:
            self.sigdir()
        self.update()

    def _sar(self, p):
        """Komşu karodaki pikselin tuvaldeki aslı."""
        return p[0] % self.b.en if self.karo[0] else p[0], p[1] % self.b.boy if self.karo[1] else p[1]

    # --- ayna ekseni ---

    def ayna(self, i):
        """0 sağa sola, 1 yukarı aşağı aynanın ekseni; kapalıysa None."""
        if not self.ayar[("ayna_x", "ayna_y")[i]]:
            return None
        return (self.b.en, self.b.boy)[i] - 1 if self.eksen[i] is None else self.eksen[i]

    def tutamac(self, i):
        """Ekseni taşıyan yuvarlağın pencerede durduğu yer; tuval pencereden taşsa da görünür. Ayna kapalıysa None."""
        e, d = self.ayna(i), self.devicePixelRatioF()
        if e is None:
            return None
        yer, kenar = (self.kay[i] + (e + 1) / 2 * self.n) / d, max(self.kay[1 - i] / d - 12, 12)
        return QPointF(kenar, yer) if i else QPointF(yer, kenar)

    def _tutulan(self, pos):
        return next((i for i in (0, 1) if self.b and self.tutamac(i) and QLineF(self.tutamac(i), QPointF(pos)).length() <= 11), None)

    def _eksen_tasi(self, i, pos):
        d, boy = self.devicePixelRatioF(), (self.b.en, self.b.boy)[i]
        e = min(max(round(2 * ((pos.y() if i else pos.x()) * d - self.kay[i]) / self.n - 1), 0), 2 * boy - 2)
        self.eksen[i] = None if e == boy - 1 else e
        self.update()

    def mouseDoubleClickEvent(self, e):
        i = self._tutulan(e.localPos())
        if i is None:
            self.mousePressEvent(e)  # hızlı tıklamalar da çizer
        else:
            self.eksen[i] = None
            self.update()

    def arac_sec(self, k):
        self.bitir()
        self.vazgec()
        self.arac = k
        self._imlec_bicimi()
        self.update()

    def _gecerli(self, tuslar=None):
        """Basılı tuşlara göre o anki araç."""
        if self.bosluk:
            return "el"
        t = QApplication.keyboardModifiers() if tuslar is None else tuslar
        return "damlalik" if t & Qt.AltModifier and self.arac in (*CIZEN, "doldur", "gecis") and not self.is_ else self.arac

    def _imlec_bicimi(self):
        a = self._gecerli()
        self.setCursor(Qt.ArrowCursor if not self.b else (Qt.ClosedHandCursor if self.is_ else Qt.OpenHandCursor) if a == "el" else
                       Qt.SizeAllCursor if a == "tasi" or a in SECEN and self._secimde(self.imlec) else Qt.CrossCursor)

    def _secimde(self, p):
        return p is not None and self.b.secim is not None and self.icinde(p) and bool(self.b.secim[p[1], p[0]])

    def paintEvent(self, e):
        c = QPainter(self)
        c.fillRect(self.rect(), QColor(tema.TUVAL))
        if not self.b:
            return
        kalan = QRect() if QRegion(self._imlec_yeri).subtracted(e.region()).isEmpty() else self._imlec_yeri
        self._imlec_yeri = kalan | (QRect() if self.is_ else self._iz_yeri())
        d, n, b = self.devicePixelRatioF(), self.n, self.b
        c.scale(1 / d, 1 / d)  # buradan sonrası fiziksel piksel
        r = QRectF(self.kay[0], self.kay[1], b.en * n, b.boy * n)
        c.setBrushOrigin(r.topLeft())
        if any(self.karo):
            W, H, _ = self._fiziksel()
            c.setOpacity(0.8)  # asıl tuval seçilsin
            sutun, satir = (range(int(-k // boy), int((son - k) // boy) + 1) if v else (0,)
                            for v, k, boy, son in zip(self.karo, self.kay, (b.en * n, b.boy * n), (W, H)))
            for y in satir:
                for x in sutun:
                    if x or y:
                        q = r.translated(x * r.width(), y * r.height())
                        c.fillRect(q, self.zemin)
                        c.drawImage(q, self.oynayan or self.im, QRectF(0, 0, b.en, b.boy))
            c.setOpacity(1)
        c.fillRect(r, self.zemin)
        zar = self.sogan and self.oynayan is None
        if zar and not self.opak:
            self._zarlari_ciz(c, r, 1)
        c.drawImage(r, self.oynayan or self.im, QRectF(0, 0, b.en, b.boy))
        if zar and self.opak:  # zemini dolu karenin arkası görünmez
            self._zarlari_ciz(c, r, 0.55)
        if b.ornek and b.ornek.gorunur and self.oynayan is None:
            self._ornek_ciz(c, r)
        c.setPen(QPen(QColor(tema.KENAR), 1))
        c.drawRect(r.adjusted(-1, -1, 0, 0))
        c.translate(r.topLeft())
        if self.izgara and n >= 4:
            g = e.rect()  # yalnız yenilenen yerin çizgileri
            x0, x1 = max(0, int(g.left() * d - self.kay[0]) // n), min(b.en, int((g.right() + 1) * d - self.kay[0]) // n + 1)
            y0, y1 = max(0, int(g.top() * d - self.kay[1]) // n), min(b.boy, int((g.bottom() + 1) * d - self.kay[1]) // n + 1)
            if x0 < x1 and y0 < y1:
                self._izgara_ciz(c, x0 * n, y0 * n, x1 * n, y1 * n)
        a = self._gecerli()
        if b.karo and (self.izgara or a == "karo"):
            self._karo_izgarasi(c)
        s = self.is_["secim"] if self.is_ and "secim" in self.is_ else b.secim
        if s is not None:
            if s is not self._secim:
                self._secim, self._cevre = s, cevre(s)
            self._cizgiler(c, self._cevre, 0, 0, True)
        if self.imlec and a == "karo" and b.karo and not self.is_ and self.underMouse():
            self._karo_onizle(c)
        if self.imlec and a in CIZEN and not self.is_ and self.underMouse():
            if self.firca is not None and a in ("kalem", "silgi"):
                h, w = self.firca.shape[:2]
                self._cizgiler(c, self._firca_cevre, self.imlec[0] - w // 2, self.imlec[1] - h // 2, False)
            else:
                boy, yuvarlak = (self.ayar["alan"], True) if a == "sprey" else (self.ayar["boy"], self.ayar["yuvarlak"])
                self._cizgiler(c, cevre(P.firca_kalibi(boy, yuvarlak) > 0), self.imlec[0] - boy // 2, self.imlec[1] - boy // 2, False)
        c.resetTransform()
        c.setRenderHint(QPainter.Antialiasing)
        for i in (0, 1):
            t = self.tutamac(i)
            if t:
                self._eksen_ciz(c, t, i)
        if self.is_ and self.is_["tur"] == "donustur":
            self._donus_ciz(c)

    def _izgara_ciz(self, c, x0, y0, x1, y1):
        n, renk = self.n, QColor(128, 128, 128, 70 if self.n >= 8 else 40)
        if c.deviceTransform().type() > QTransform.TxTranslate:  # kesirli ekran ölçeği: döşeme bulanırdı
            c.setPen(QPen(renk, 1))
            c.drawLines([QLineF(x, y0, x, y1) for x in range(x0, x1 + 1, n)] + [QLineF(x0, y, x1, y) for y in range(y0, y1 + 1, n)])
            return
        if self._kareli[0] != n:  # çizgileri tek tek çekmekten çok daha hızlı
            t = QPixmap(n * 16, n * 16)
            t.fill(Qt.transparent)
            k = QPainter(t)
            for i in range(0, n * 16, n):
                k.fillRect(i, 0, 1, n * 16, renk)
                k.fillRect(0, i, n * 16, 1, renk)
            k.end()
            self._kareli = n, t
        c.drawTiledPixmap(QRectF(x0, y0, x1 - x0 + 1, y1 - y0 + 1), self._kareli[1])

    def _ornek_ciz(self, c, r):
        """Oranı bozulmadan tuvale sığar. Çizimin üstünde soluk durur: dolu zeminin arkası görünmezdi."""
        o = self.b.ornek
        if self._ornek[0] is not o.im:
            self._ornek = o.im, qresim(o.im)
        im = self._ornek[1]
        k = min(r.width() / im.width(), r.height() / im.height())
        q = QRectF(0, 0, im.width() * k, im.height() * k)
        q.moveCenter(r.center())
        c.setOpacity(o.opaklik)
        c.setRenderHint(QPainter.SmoothPixmapTransform)
        c.drawImage(q, im, QRectF(im.rect()))
        c.setRenderHint(QPainter.SmoothPixmapTransform, False)
        c.setOpacity(1)

    def _zarlari_ciz(self, c, r, guc):
        """Uzak kare daha soluk ve altta."""
        b = self.b
        for u in range(max(self.zar_sayisi), 0, -1):
            for j, sayi, renk in ((b.kare - u, self.zar_sayisi[0], ONCE), (b.kare + u, self.zar_sayisi[1], SONRA)):
                if u <= sayi and 0 <= j < len(b.kareler):
                    c.setOpacity(guc * 0.55 / u)
                    c.drawImage(r, self.zarlar.al(b, j, renk), QRectF(0, 0, b.en, b.boy))
        c.setOpacity(1)

    def _eksen_ciz(self, c, t, i):
        renk = QColor(VURGU)
        renk.setAlpha(170)
        c.setPen(QPen(renk, 1.5, Qt.DashLine))
        d = self.devicePixelRatioF()
        son = (self.kay[1 - i] + (self.b.en if i else self.b.boy) * self.n) / d + 12
        c.drawLine(t, QPointF(son, t.y()) if i else QPointF(t.x(), son))
        c.setPen(QPen(QColor(tema.VURGU_YAZI), 1.5))
        c.setBrush(VURGU)
        c.drawEllipse(t, 9, 9)
        for x in (-1, 1):  # iki yana ok
            uc, a, b = QPointF(5.5 * x, 0), QPointF(2.5 * x, -3), QPointF(2.5 * x, 3)
            c.drawPolyline(*(t + (QPointF(q.y(), q.x()) if i else q) for q in (a, uc, b)))
        c.setBrush(Qt.NoBrush)

    def _cizgiler(self, c, L, x, y, kesik):
        """Açık ve koyu zeminde de görünen iki renkli çizgi."""
        n = self.n
        L = [QLineF((q.x1() + x) * n, (q.y1() + y) * n, (q.x2() + x) * n, (q.y2() + y) * n) for q in L]
        for renk, bicim in (("#000000", Qt.SolidLine), ("#ffffff", Qt.DashLine if kesik else Qt.DotLine)):
            c.setPen(QPen(QColor(renk), max(1, round(self.devicePixelRatioF())), bicim, Qt.FlatCap))
            c.drawLines(L)

    # --- fare ---

    def _boyanir(self):
        if not P.gorunur(self.b, self.b.katmanlar[self.i]):
            self.mesaj.emit("Bu katman ya da grubu gizli. Çizmek için sağdaki göz simgesinden aç.")
            return False
        if self.b.katmanlar[self.i].kilit:
            self.mesaj.emit("Bu katman kilitli. Sağda, katmanların altındaki kilit düğmesiyle aç.")
            return False
        return True

    def mousePressEvent(self, e):
        if not self.b:
            return
        if self.is_:
            self._suren_bas(e)
            return
        if self.oynayan is not None:
            self.dur.emit()  # oynarken tıklamak yalnız durdurur: yanlış kareye çizilmesin
            return
        p, sag, t = self.piksel(e.localPos()), e.button() == Qt.RightButton, e.modifiers()
        if sag and t & Qt.ControlModifier:
            self.halka_istendi.emit(e.localPos())
            return
        self.imlec = p
        a = "el" if e.button() == Qt.MiddleButton else self._gecerli(t)
        i = self._tutulan(e.localPos())
        if i is not None and a != "el":
            self.is_ = {"tur": "eksen", "i": i}
            return
        if a in ("damlalik", "doldur", "gecis", "degnek"):
            p = self._sar(p)
        if a == "el":
            self.is_ = {"tur": "el", "pos": e.localPos(), "kay": self.kay}
        elif a == "damlalik":
            self.is_ = {"tur": "damlalik", "sag": sag}
            self._renk_al(p, sag)
        elif a in SECEN:
            kip = "cikar" if sag or t & Qt.AltModifier else "ekle" if t & Qt.ShiftModifier else "yeni"
            if kip == "yeni" and self._secimde(p):
                self._tasi_basla(p, t)
            elif a == "degnek":
                if self.icinde(p):
                    self._sec(self._kat(P.benzer(self._kaynak(), *p, self.ayar["tolerans"], self.ayar["bitisik"], self.karo), kip))
            else:
                self.is_ = {"tur": a, "kip": kip, "a": p, "iz": [p], "secim": self.b.secim, "oynadi": False}
        elif a == "karo":
            self._karo_basla(p, sag, t & Qt.AltModifier)
        elif a == "yazi":
            if not sag:
                self.yazi_iste.emit(*self._sar(p))
        elif not self._boyanir():
            return
        elif a == "tasi":
            self._tasi_basla(p, t)
        elif a == "doldur":
            if self.icinde(p):
                self._doldur(p, sag)
        elif a == "gecis":
            if self.icinde(p):
                im, L = self.b.katmanlar[self.i].im, A.ara_renkler(*self.renkler, self.ayar["renk_sayisi"])
                L = tuple(dict.fromkeys(A.yakin_renk(x, self.b.palet) for x in L)) if self.b.sinirli else L
                m = self.b.secim if self.b.secim is not None else P.benzer(self._kaynak(), *p, self.ayar["tolerans"], self.ayar["bitisik"], self.karo)
                m = m & (im[..., 3] > 0) if self.ayar["yalniz_dolu"] else m
                self.is_ = {"tur": a, "a": p, "m": m, "kutu": P.kutusu(m), "im": im, "renkler": L[::-1] if sag else L}
        else:
            self.is_ = {"tur": a, "a": p, "yol": P.Yol(self.b.en, self.b.boy, self.karo), "renk": None if a == "silgi" else self.renkler[sag], "kutu": None,
                        "im": self.b.katmanlar[self.i].im, "son": p, "sag": sag}
            if a in ("kalem", "silgi") and self.firca is not None:
                self.is_.update(calisma=self.is_["im"].copy(), basildi=None)
            if a in ELLE:
                duz = t & Qt.ShiftModifier and self.son
                self._vur(P.cizgi(self.son, p) if duz else [p])
            elif a == "sprey":
                self._puskurt()
                self.sprey_saat.start()
            elif a == "cokgen":
                self.is_["L"] = [p]
                self._cokgen(p)
            else:
                self._sekil(p, t)
        self._imlec_bicimi()

    def mouseMoveEvent(self, e):
        if not self.b:
            return
        p, s = self.piksel(e.localPos()), self.is_
        oynadi, self.imlec = p != self.imlec, p
        if s and s["tur"] == "el":
            d, f = self.devicePixelRatioF(), e.localPos() - s["pos"]
            self.kay, self.sigdi = (round(s["kay"][0] + f.x() * d), round(s["kay"][1] + f.y() * d)), False
            self.update()
            return
        if s and s["tur"] == "eksen":
            self._eksen_tasi(s["i"], e.localPos())
            return
        if s and s["tur"] == "donustur":
            self._donus_surukle(s, e)
            return
        i = None if s else self._tutulan(e.localPos())
        if i is not None:
            self.setCursor(Qt.SizeVerCursor if i else Qt.SizeHorCursor)
            self.setToolTip("Ayna ekseni: sürükle, ortaya almak için çift tıkla")
        elif self.toolTip():
            self.setToolTip("")
            self._imlec_bicimi()
        if not oynadi:
            return
        self.durum.emit()
        if not s:
            self._imlec_bicimi()
            self.update(self._imlec_yeri)
            self.update(self._iz_yeri())
        elif s["tur"] == "damlalik":
            self._renk_al(self._sar(p), s["sag"])
        elif s["tur"] == "karo":
            self._karo_diz(p)
        elif s["tur"] in ELLE:
            self._vur(P.cizgi(s["son"], p))
        elif s["tur"] == "sprey":
            s["son"] = p
        elif s["tur"] == "cokgen":
            self._cokgen(P.duz_aci(s["L"][-1], p) if e.modifiers() & Qt.ShiftModifier else p)
        elif s["tur"] == "egri" and s.get("bukuluyor"):
            self._buk(p)
        elif s["tur"] == "gecis":
            p = P.duz_aci(s["a"], p) if e.modifiers() & Qt.ShiftModifier else p
            s["im"] = A.gecis(self.b.katmanlar[self.i].im, s["m"], s["a"], p, s["renkler"], self.ayar["desen"], self.ayar["daire"])
            self._tazele(s["kutu"], {self.i: s["im"]})
        elif s["tur"] in CIZEN:
            self._sekil(p, e.modifiers())
        elif s["tur"] == "tasi":
            dx, dy = p[0] - s["a"][0], p[1] - s["a"][1]
            if e.modifiers() & Qt.ShiftModifier:
                dx, dy = (dx, 0) if abs(dx) >= abs(dy) else (0, dy)
            self._tasi(s, s["yuzen"].x + dx, s["yuzen"].y + dy)
        else:
            s["oynadi"] = True
            s["iz"].append(p)
            en, boy = self.b.en, self.b.boy
            m = P.dikdortgen(s["a"], p, en, boy) if s["tur"] == "secim" else P.cokgen(s["iz"], en, boy)
            s["secim"] = self._kat(m, s["kip"])
            self.update()

    def mouseReleaseEvent(self, e):
        s = self.is_
        if not s or s["tur"] == "cokgen":
            return  # çokgenin köşeleri tıklanarak konur
        if s["tur"] == "donustur":
            s["tut"] = None
            return
        if s["tur"] == "egri" and s["b"] != s["a"]:
            s["bukuluyor"] = True
            return
        self.is_ = None
        self.sprey_saat.stop()
        if s["tur"] in CIZEN or s["tur"] == "gecis":
            if s["tur"] in ELLE:
                self.son = s["son"]
            elif s["tur"] == "cizgi":
                self.son = s["b"]
            if not np.array_equal(s["im"], self.b.katmanlar[self.i].im):
                self.degisti.emit(yay(self.b, self.i, s["im"]), "")
        elif s["tur"] == "karo":
            if not np.array_equal(s["im"], self.b.katmanlar[self.i].im):
                self.degisti.emit(self.b.kat(self.i, im=s["im"]), "")
        elif s["tur"] == "tasi":
            self._tasi_bitir(s, "")
        elif s["tur"] in SECEN:
            if not s["oynadi"] and s["kip"] == "yeni" and self.b.secim is not None:
                self._sec(None)  # boşa tıklamak seçimi kaldırır
            elif s["oynadi"] or s["tur"] == "secim":
                self._sec(s["secim"] if s["oynadi"] else self._kat(P.dikdortgen(s["a"], s["a"], self.b.en, self.b.boy), s["kip"]))
        self._imlec_bicimi()
        self.update()

    def leaveEvent(self, e):
        super().leaveEvent(e)
        self.imlec = None
        self.durum.emit()
        self.update()

    def wheelEvent(self, e):
        if e.angleDelta().y() and not (self.is_ and self.is_["tur"] == "el"):
            self.yakinlas(1 if e.angleDelta().y() > 0 else -1, e.posF())

    def vazgec(self):
        """Süren çizimi iptal eder; iptal edilecek bir şey yoksa False."""
        if not self.is_:
            return False
        self.sprey_saat.stop()
        self.yaz(self.b, self.i)
        self.ciziliyor.emit()
        self.durum.emit()
        return True

    # --- araçlar ---

    def _maske(self, yol):
        a = self.ayar
        m = yol.maske(1 if self.is_["tur"] == "sprey" else a["boy"], a["yuvarlak"], self.ayna(0), self.ayna(1), self.b.secim)
        return m & (self.b.katmanlar[self.i].im[..., 3] > 0) if a["yalniz_dolu"] else m

    def _vur(self, L):
        s = self.is_
        if "calisma" in s:
            self._damgala(s, L)
            return
        s["yol"].noktalar(L, self.ayar["kusursuz"] and self.ayar["boy"] == 1)
        s["son"] = L[-1]
        self._boya(s)

    def _sekil(self, p, tuslar):
        s = self.is_
        if tuslar & Qt.ShiftModifier:
            p = (P.duz_aci if s["tur"] in ("cizgi", "egri") else P.kare_yap)(s["a"], p)
        s["b"] = p
        s["yol"].sekil("cizgi" if s["tur"] == "egri" else s["tur"], s["a"], p, self.ayar["dolu"])
        self._boya(s)

    def _puskurt(self):
        s, a = self.is_, self.ayar
        if not s or s["tur"] != "sprey":
            self.sprey_saat.stop()
            return
        s["yol"].noktalar(A.sprey(s["son"], a["alan"], a["yogunluk"], self.rng))
        self._boya(s)

    def firca_yaz(self, f):
        self.firca = f
        self._firca_cevre = [] if f is None else cevre(f[..., 3] > 0)
        self.update()

    def _damgala(self, s, L):
        """Resimli fırçayı yol boyunca basar. Sağ tuş ikinci renge boyar, silgi fırçanın biçimini siler."""
        f, a, im, sil = self.firca, self.ayar, self.b.katmanlar[self.i].im, s["tur"] == "silgi"
        if self.b.sinirli and "firca" not in s:
            s["firca"] = renklere_indir(f, self.b.palet)
        f = s.get("firca", f)
        if sil or s["sag"]:
            f = np.where(f[..., 3:] > 0, np.array(P.renk(self.renkler[1]), np.uint8), 0).astype(np.uint8)
        h, w = f.shape[:2]
        x_e, y_e = self.ayna(0), self.ayna(1)
        hedef = s.setdefault("silinen", np.zeros_like(im)) if sil else s["calisma"]
        kutu = s["kutu"]
        for p in L:
            if p == s["basildi"]:
                continue
            s["basildi"], x, y = p, p[0] - w // 2, p[1] - h // 2
            for ax in (False, True) if x_e is not None else (False,):
                for ay in (False, True) if y_e is not None else (False,):
                    g = f[:, ::-1] if ax else f
                    k = A.damga(hedef, g[::-1] if ay else g, x_e - x - w + 1 if ax else x, y_e - y - h + 1 if ay else y, self.karo)
                    if k and kutu:
                        kutu = min(k[0], kutu[0]), min(k[1], kutu[1]), max(k[2], kutu[2]), max(k[3], kutu[3])
                    kutu = kutu or k
        izin = np.ones(im.shape[:2], bool) if self.b.secim is None else self.b.secim
        if sil:
            s["im"] = P.boya(im, izin & (hedef[..., 3] > 0), (0, 0, 0, 0))
        else:
            izin = izin & (im[..., 3] > 0) if a["yalniz_dolu"] else izin
            s["im"] = P.dondur(np.where(izin[..., None], hedef, im))
        s["kutu"], s["son"] = kutu, L[-1]
        self._tazele(kutu, {self.i: s["im"]})

    def _boya(self, s):
        m, im = self._maske(s["yol"]), self.b.katmanlar[self.i].im
        k, onceki = P.kutusu(m), s["kutu"]
        if s["tur"] == "golge":
            s["im"] = A.golgele(im, m, self.b.palet, s["sag"]) if k else im
        else:
            s["im"] = P.boya(im, m, P.renk(s["renk"])) if k else im
        s["kutu"] = k
        if k and onceki:
            k = min(k[0], onceki[0]), min(k[1], onceki[1]), max(k[2], onceki[2]), max(k[3], onceki[3])
        self._tazele(k or onceki, {self.i: s["im"]})

    def _kaynak(self):
        """Doldurma ve aynı rengi seçme neye baksın: katmana ya da görünen resme."""
        return P.birlestir(self.b) if self.ayar["hepsi"] else self.b.katmanlar[self.i].im

    def _doldur(self, p, sag):
        a, k = self.ayar, self._kaynak()
        m = P.benzer(k, *p, a["tolerans"], a["bitisik"], self.karo)
        x, y = self.ayna(0), self.ayna(1)
        for q in ((None if x is None else x - p[0], p[1]), (p[0], None if y is None else y - p[1]), (None if x is None else x - p[0], None if y is None else y - p[1])):
            if None not in q and self.icinde(q):
                m = m | P.benzer(k, *q, a["tolerans"], a["bitisik"], self.karo)
        im = self.b.katmanlar[self.i].im
        m = P.sinirla(m, self.b.secim)
        if a["yalniz_dolu"]:
            m = m & (im[..., 3] > 0)
        yeni = P.boya(im, m, P.renk(self.renkler[sag]))
        if not np.array_equal(yeni, im):
            self.degisti.emit(yay(self.b, self.i, yeni), "")

    def _renk_al(self, p, sag):
        if self.icinde(p) and self.a[p[1], p[0], 3]:
            self.renk_alindi.emit(P.onalti(self.a[p[1], p[0]]), sag)

    def _kat(self, m, kip):
        s = self.b.secim
        if s is not None and kip != "yeni":
            m = s | m if kip == "ekle" else s & ~m
        elif kip == "cikar":
            m = ~m
        return m

    def _sec(self, m):
        self.yuzen = None
        if m is not None:
            m = P.dondur(m.copy()) if m.any() else None
        if m is not None or self.b.secim is not None:
            self.degisti.emit(self.b._replace(secim=m), "")

    def _yuzen_al(self, kopya=False):
        """Süren taşıma varsa onu sürdürür: önce tuvalin dışına çıkan parça geri gelebilsin."""
        if self.yuzen and self.yuzen[1] is self.b and self.yuzen[2] == self.i and not kopya:
            return self.yuzen[0]
        return P.kaldir(self.b.katmanlar[self.i].im, self.b.secim, kopya)

    def _tasi_basla(self, p, tuslar):
        if self._boyanir():
            y = self._yuzen_al(bool(tuslar & Qt.ControlModifier))
            if y:
                self.is_ = {"tur": "tasi", "a": p, "yuzen": y, "yeni": None, "sonuc": None}

    def _tasi(self, s, x, y):
        s["yeni"] = s["yuzen"]._replace(x=x, y=y)
        s["sonuc"] = s["yeni"].oturt()
        if self.b.secim is not None:
            s["secim"] = s["sonuc"][1]
        self._tazele((0, 0, self.b.en, self.b.boy), {self.i: s["sonuc"][0]})

    def _tasi_bitir(self, s, anahtar):
        if s["yeni"]:
            im, secim = s["sonuc"]
            self.yuzdur(s["yeni"], self.b.kat(self.i, im=im)._replace(secim=secim if self.b.secim is not None else None), anahtar)

    def yuzdur(self, y, b, anahtar=""):
        """Yüzen parçasıyla yeni belge; sonraki taşıma aynı parçayı oynatır."""
        if b.secim is not None and not b.secim.any():  # tuvalin dışına taşındı: boş seçim çizmeyi engellemesin
            b = b._replace(secim=None)
        i = self.i
        self.degisti.emit(b, anahtar)
        self.yuzen = y, b, i

    def it(self, dx, dy):
        """Ok tuşuyla taşıma."""
        if not self.is_ and self._boyanir():
            y = self._yuzen_al()
            if y:
                s = {"yuzen": y, "yeni": None}
                self._tasi(s, y.x + dx, y.y + dy)
                self._tasi_bitir(s, "it")

    # --- klavye ---

    def event(self, e):
        if e.type() == QEvent.ShortcutOverride and e.key() == Qt.Key_Space:
            e.accept()
        return super().event(e)

    def keyPressEvent(self, e):
        yon = {Qt.Key_Left: (-1, 0), Qt.Key_Right: (1, 0), Qt.Key_Up: (0, -1), Qt.Key_Down: (0, 1)}.get(e.key())
        if not self.b:
            super().keyPressEvent(e)
        elif e.key() == Qt.Key_Space:
            self.bosluk = True
            self._imlec_bicimi()
        elif e.key() == Qt.Key_Escape:
            if not self.vazgec():
                self._sec(None)
        elif yon and (self.arac == "tasi" or self.b.secim is not None):
            k = 8 if e.modifiers() & Qt.ShiftModifier else 1
            self.it(yon[0] * k, yon[1] * k)
        elif yon and yon[0]:
            if not self.is_:
                self.kare_adimi.emit(yon[0])
        elif e.key() in (Qt.Key_Return, Qt.Key_Enter):
            if not self.bitir():
                self.oynat.emit()
        else:
            if e.key() == Qt.Key_Alt:
                self._imlec_bicimi()
            super().keyPressEvent(e)

    def keyReleaseEvent(self, e):
        if e.key() == Qt.Key_Space and not e.isAutoRepeat():
            self.bosluk = False
        self._imlec_bicimi()
        super().keyReleaseEvent(e)

    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        self.bosluk = False


class KucukGorunum(QWidget):
    """Çizimin gerçek boyuna yakın hâli: oyunda ya da simge olarak nasıl duracağı."""

    def __init__(self, tuval):
        super().__init__()
        self.t, self.zemin = tuval, dama()
        self.setMinimumHeight(56)
        self.setMaximumHeight(110)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setToolTip("Çizim küçükken böyle görünür")
        tuval.ciziliyor.connect(self.update)

    def paintEvent(self, _):
        c = QPainter(self)
        c.fillRect(self.rect(), QColor(tema.GIRDI))
        b = self.t.b
        if not b:
            return
        W, H = self.width() - 12, self.height() - 12
        o = min(W / b.en, H / b.boy)
        o = min(2, int(o)) if o >= 1 else o
        c.setRenderHint(QPainter.SmoothPixmapTransform, o < 1)
        r = QRectF(round((self.width() - b.en * o) / 2), round((self.height() - b.boy * o) / 2), b.en * o, b.boy * o)
        c.fillRect(r, self.zemin)
        c.drawImage(r, self.t.oynayan or self.t.im, QRectF(0, 0, b.en, b.boy))


class PaletIzgarasi(QWidget):
    """Renk kutuları: sol tık birinci, sağ tık ikinci renk."""
    secildi = pyqtSignal(int, bool)
    degissin = pyqtSignal(int)
    KUTU = 22

    def __init__(self, sutun=8):
        super().__init__()
        self.SUTUN = sutun
        self.renkler, self.birinci, self.ikinci, self.ek = (), None, None, ""
        self.setMouseTracking(True)
        self.setAccessibleName("Palet")
        self.setCursor(Qt.PointingHandCursor)

    def yaz(self, renkler, birinci, ikinci):
        self.renkler, self.birinci, self.ikinci = renkler, birinci, ikinci
        self.setFixedHeight(max(1, -(-len(renkler) // self.SUTUN)) * self.KUTU + 2)
        self.update()

    def _kutu(self, i):
        w = (self.width() - 2) / self.SUTUN
        return QRectF(1 + i % self.SUTUN * w, 1 + i // self.SUTUN * self.KUTU, w - 2, self.KUTU - 2)

    def bul(self, pos):
        return next((i for i in range(len(self.renkler)) if self._kutu(i).adjusted(-1, -1, 1, 1).contains(pos)), None)

    def mousePressEvent(self, e):
        i = self.bul(e.localPos())
        if i is not None:
            self.secildi.emit(i, e.button() == Qt.RightButton)

    def mouseDoubleClickEvent(self, e):
        i = self.bul(e.localPos())
        if i is not None and e.button() == Qt.LeftButton:
            self.degissin.emit(i)

    def event(self, e):
        if e.type() == QEvent.ToolTip:
            i = self.bul(QPointF(e.pos()))
            self.setToolTip(f"{self.renkler[i]}{' · ' + self.ek if self.ek else ''}\nSol tık: birinci renk · Sağ tık: ikinci renk" if i is not None else "")
        return super().event(e)

    def paintEvent(self, _):
        c = QPainter(self)
        for i, r in enumerate(self.renkler):
            k = self._kutu(i)
            c.fillRect(k, QColor(r))
            if r == self.birinci:
                c.setPen(QPen(QColor("#000000"), 1))
                c.drawRect(k.adjusted(2.5, 2.5, -2.5, -2.5))
                c.setPen(QPen(VURGU, 2))
                c.drawRect(k.adjusted(1, 1, -1, -1))
            elif r == self.ikinci:
                c.setPen(QPen(QColor("#000000"), 1))
                c.drawRect(k.adjusted(1.5, 1.5, -1.5, -1.5))
                c.setPen(QPen(QColor("#ffffff"), 1))
                c.drawRect(k.adjusted(0.5, 0.5, -0.5, -0.5))


# ---------- pencereler ----------

class BoyPenceresi(QDialog):
    """Yeni çizim, tuval boyu ya da ölçekleme."""

    def __init__(self, ebeveyn, baslik, en, boy, tur):
        super().__init__(ebeveyn)
        self.setWindowTitle(baslik)
        self.ilk, self.tur = (en, boy), tur
        f = QFormLayout(self)
        self.en, self.boy, self.hazir, self.palet, self.oran = QSpinBox(), QSpinBox(), QComboBox(), QComboBox(), QCheckBox("Oranı koru")
        for k, v in ((self.en, en), (self.boy, boy)):
            k.setRange(1, P.EN_COK)
            k.setSuffix(" piksel")
            k.setValue(v)
        if tur == "yeni":
            self.hazir.addItem("Kendi ölçüm")
            for ad, w, h in HAZIR_BOY:
                self.hazir.addItem(ad, (w, h))
            self.hazir.setCurrentIndex(next((i + 1 for i, x in enumerate(HAZIR_BOY) if x[1:] == (en, boy)), 0))
            self.hazir.activated.connect(self._hazir)
            f.addRow("Boy", self.hazir)
        elif tur == "olcek":
            self.hazir.addItem("Kaç kat?")
            for k in (2, 3, 4, 8):
                if max(en, boy) * k <= P.EN_COK:
                    self.hazir.addItem(f"{k} kat büyüt", (en * k, boy * k))
            if en % 2 == boy % 2 == 0:
                self.hazir.addItem("Yarıya küçült", (en // 2, boy // 2))
            self.hazir.activated.connect(self._hazir)
            f.addRow("Hazır", self.hazir)
        f.addRow("Genişlik", self.en)
        f.addRow("Yükseklik", self.boy)
        if tur == "yeni":
            self.palet.addItems(P.PALETLER)
            f.addRow("Palet", self.palet)
            self.zemin = QComboBox()
            self.zemin.addItems(("Beyaz", "Saydam"))
            self.zemin.setToolTip("Beyaz zemin ayrı bir katmandır; gizleyince arkası saydam olur")
            f.addRow("Zemin", self.zemin)
        elif tur == "olcek":
            self.oran.setChecked(True)
            f.addRow("", self.oran)
            self.en.valueChanged.connect(lambda v: self._oranla(self.boy, v * boy / en))
            self.boy.valueChanged.connect(lambda v: self._oranla(self.en, v * en / boy))
        else:
            self.yer = [QPushButton("", checkable=True, autoExclusive=True) for _ in range(9)]
            w = QWidget()
            g = QGridLayout(w)
            g.setContentsMargins(0, 0, 0, 0)
            g.setSpacing(3)
            for i, b in enumerate(self.yer):
                b.setFixedSize(28, 24)
                b.setAccessibleName(("Üst", "Orta", "Alt")[i // 3] + " " + ("sol", "orta", "sağ")[i % 3])
                b.setToolTip(b.accessibleName())
                g.addWidget(b, i // 3, i % 3)
            self.yer[4].setChecked(True)
            f.addRow("Çizim nerede kalsın", w)
        f.addRow(_dugmeler(self))

    def _hazir(self, _):
        v = self.hazir.currentData()
        if v:
            for k, x in zip((self.en, self.boy), v):
                k.blockSignals(True)
                k.setValue(x)
                k.blockSignals(False)

    def _oranla(self, k, v):
        if self.oran.isChecked():
            k.blockSignals(True)
            k.setValue(max(1, round(v)))
            k.blockSignals(False)

    def deger(self):
        """(en, boy, x, y): x ve y eski çizimin yeni tuvaldeki yeri."""
        en, boy = self.en.value(), self.boy.value()
        i = next((i for i, b in enumerate(self.yer) if b.isChecked()), 4) if self.tur == "tuval" else 0
        return en, boy, (en - self.ilk[0]) * (i % 3) // 2, (boy - self.ilk[1]) * (i // 3) // 2


class AktarPenceresi(QDialog):
    TURLER = (("GIF, hareketli", "gif"), ("WebP, hareketli, renkler ve saydamlık tam", "webp"), ("Hareketli PNG (APNG), renkler ve saydamlık tam", "apng"), ("PNG, açık kare", "png"), ("PNG, her kare ayrı dosya", "kareler"))

    def __init__(self, ebeveyn, b, kat, etiket=None):
        super().__init__(ebeveyn)
        self.setWindowTitle("Dışa aktar")
        f = QFormLayout(self)
        self.tur, self.bolum, self.kat, self.ayri = QComboBox(), QComboBox(), QComboBox(), QCheckBox("Her katmanı ayrı dosyaya yaz")
        for ad, k in self.TURLER if len(b.kareler) > 1 else ():
            self.tur.addItem(ad, k)
        self.bolum.addItem(f"Bütün kareler ({len(b.kareler)})")
        for e in b.etiketler:
            self.bolum.addItem(f"{e.ad} ({e.son - e.ilk + 1})", e)
            if e == etiket:
                self.bolum.setCurrentIndex(self.bolum.count() - 1)
        for k in KATLAR:
            if max(b.en, b.boy) * k <= 16384:
                self.kat.addItem(f"{k} kat: {b.en * k} x {b.boy * k}" if k > 1 else f"Gerçek boy: {b.en} x {b.boy}", k)
        self.kat.setCurrentIndex(max(0, self.kat.findData(kat)))
        if self.tur.count():
            f.addRow("Tür", self.tur)
            if b.etiketler:
                f.addRow("Kareler", self.bolum)
            self.tur.currentIndexChanged.connect(self._tur)
        f.addRow("Boy", self.kat)
        f.addRow("", QLabel("Oyun için gerçek boyu, paylaşmak için büyük boyu seç.\nBüyütünce pikseller keskin kalır.", objectName="ipucu"))
        f.addRow("", self.ayri)
        f.addRow(_dugmeler(self))
        self._tur()

    def secilen(self):
        return self.tur.currentData() or "png"

    def _tur(self, *_):
        self.ayri.setEnabled(self.secilen() == "png")
        self.bolum.setEnabled(self.secilen() != "png")


# ---------- ana pencere ----------

class PikselPenceresi(Kareler, Tablolar, Fotolar, Karolar, Filmler, Cesitler, Hazirlar, AnaPencere):
    """Her iş yeni bir piksel.Belge'dir; geçmiş bunları tutar, değişmeyen katmanlar ortaktır."""
    AD, BOLUM = "Mergen", 6
    bolume_git = pyqtSignal(int)
    resim_gonderildi = pyqtSignal(str, QImage, str)
    GONDER = (("Ayzıt'a, yeni fotoğraf olarak", "foto", "ac"), ("Umay'daki tasarıma", "tasarim", "tasarim"),
              ("Ülgen'e, yeni tuval olarak", "tuval", "katmanlar"),
              ("Ülgen'deki işe katman olarak", "katman", "yeni"), ("Tulpar'daki çizime", "cizim", "kalem"),
              ("Ulukayın'daki sayfaya", "sayfa", "sayfa"), ("Akana'daki tahtaya", "tahta", "tahta"),
              ("Bitig'deki PDF'e, yeni sayfa olarak", "pdf", "metin_duzenle"))
    kurtarma = None  # çökmeye karşı ara kaydın yeri; uygulama açılırken verir
    uygulamayi_kapat = kaynak = None

    SOL_PANEL = "Araç çubuğu", "Araç çubuğunu"
    _dene, closeEvent, belgeyi_kapat, kurtarma_sil = Studyo._dene, Studyo.closeEvent, Studyo.belgeyi_kapat, Studyo.kurtarma_sil

    def __init__(self):
        super().__init__()
        self.setWindowTitle(self.AD)
        self.resize(1280, 820)
        self.setAcceptDrops(True)
        self.ad, self.proje, self.klasor, self.kat_boyu = "Yeni çizim", None, None, 8
        self.gecmis, self.sira, self.kayitli, self.anahtar = [], -1, None, ""
        self._film_kur()
        self.agir = []  # geçmişteki her adımın getirdiği yeni piksellerin baytı
        self.pano, self.e_gonderler, self.kurtarilan, self.kurtar_isci = None, {}, None, None
        if self.kurtarma:
            self.kurtar_isci = Isci(self, True)
            self.kurtar_isci.hata.connect(lambda _, m: self.statusBar().showMessage(f"Ara kayıt yazılamadı: {m}", 8000))
            self._kurtarma_saati()
        self.s = Tuval()
        self.setCentralWidget(self.s)
        self.s.degisti.connect(self.adim)
        self.s.renk_alindi.connect(self.renk_yaz)
        self.s.halka_istendi.connect(lambda q: self.kalem_halkasi(q, True))
        self.s.yazi_iste.connect(lambda x, y: QTimer.singleShot(0, lambda: self.yazi_ekle(x, y)))  # fare olayı bitsin
        self.s.karo_alindi.connect(self._karo_yenile)
        self.s.mesaj.connect(lambda m: self.statusBar().showMessage(m, 6000))
        self.durum, self.ipucu = QLabel(), QLabel()
        for q in (self.durum, self.ipucu):
            q.setContentsMargins(8, 2, 8, 4)
        self.ipucu.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)  # dar pencerede kesilir, pencereyi genişletmez
        self.statusBar().setSizeGripEnabled(False)
        self.statusBar().addWidget(self.ipucu, 1)
        self.statusBar().addPermanentWidget(self.durum)
        self.s.durum.connect(self._durum_yaz)
        self._sag_kur()
        self._kare_kur()
        self._menu_kur()
        self._secenek_kur()
        for o in self.panel.findChildren((QComboBox, QAbstractSpinBox)):
            o.installEventFilter(self)
        self.bos = self._bos_ekran(self.s, "Ne çizeceksin?", "Resim ya da .tpx dosyasını buraya da sürükleyebilirsin.", (("Yeni", "yeni", self.yeni_sor), ("Aç", "klasor", self.ac_sor)))
        self._arac("kalem")
        self._yenile()

    def eventFilter(self, o, e):
        if e.type() == QEvent.Wheel and isinstance(o, (QComboBox, QAbstractSpinBox)):
            e.ignore()  # panel kaydırılırken değer yanlışlıkla değişmesin
            return True
        return super().eventFilter(o, e)

    # --- kuruluş ---

    def _dugme(self, s, r, ad, f):
        b = QPushButton(tema.simge(r), "")
        b.setToolTip(ad)
        b.setAccessibleName(ad)
        b.setFixedWidth(38)
        b.clicked.connect(lambda _: (self.s.bitir(), f()))
        s.addWidget(b)
        return b

    def _sag_kur(self):
        kap = self.panel = QWidget()
        d = QVBoxLayout(kap)
        d.setContentsMargins(8, 8, 8, 8)
        d.setSpacing(8)
        dis, d = d, kart(d, "Önizleme")
        dis.setStretchFactor(d.parentWidget(), 1)
        self.kucuk = KucukGorunum(self.s)
        d.addWidget(self.kucuk, 1)
        d = kart(dis, "Renk")
        d.setSpacing(4)
        # renk
        s = QHBoxLayout()
        s.setSpacing(4)
        self.renk_d = [QPushButton(), QPushButton()]
        for i, (b, ad) in enumerate(zip(self.renk_d, ("Birinci renk: sol tuş", "İkinci renk: sağ tuş"))):
            b.setFixedHeight(32)
            b.setToolTip(f"{ad}\nDeğiştirmek için tıkla")
            b.setAccessibleName(ad)
            b.clicked.connect(lambda _, i=i: self._renk_sor(i))
            s.addWidget(b, 1)
            if not i:
                self._dugme(s, "takas", "Renkleri yer değiştir (X)", self.renk_takas)
        d.addLayout(s)
        self.hsv_ad = QLabel("Sol tuş rengi", objectName="grup")
        d.addWidget(self.hsv_ad)
        self.hsv = []
        for ad, cok, birim in (("Ton", 359, "°"), ("Doygunluk", 100, "%"), ("Parlaklık", 100, "%")):
            k = Kaydirici(ad, 0, cok, 1, 0, ["#000000", "#ffffff"], arac=True, birim=birim)
            k.ad.setFixedWidth(70)
            k.sifirla.setFixedWidth(0)
            k.cubuk.setToolTip("Birinci rengi ayarlar")
            k.cubuk.sifirla.disconnect()  # rengin sıfırı yok
            k.degisti.connect(self._hsv_degisti)
            self.hsv.append(k)
            d.addWidget(k)
        self.ton = PaletIzgarasi(7)
        self.ton.setAccessibleName("Gölge ve ışık tonları")
        self.ton.ek = "Birinci rengin gölgesi ve ışığı"
        self.ton.secildi.connect(lambda i, sag: self.renk_yaz(self.ton.renkler[i], sag))
        d.addWidget(self.ton)
        d = kart(dis, "Palet")
        s = QHBoxLayout()
        s.setSpacing(4)
        self.palet_sec = QPushButton()
        self.palet_sec.setStyleSheet("QPushButton { text-align: left; padding-right: 22px; }")
        self.palet_menu = QMenu(self.palet_sec)
        for ad in P.PALETLER:
            self.palet_menu.addAction(ad, lambda ad=ad: self.palet_yaz(P.PALETLER[ad]))
        self.palet_menu.addSeparator()
        for ad, f in (("Çizimi palete uydur...", self.palete_uydur), ("Çizimdeki renklerden", self.palet_cizimden), ("Dosyadan aç (.gpl, .hex, .pal)...", self.palet_ac), ("Dosyaya kaydet...", self.palet_kaydet)):
            self.palet_menu.addAction(ad, f)
        self.palet_menu.addSeparator()
        self.e_sinirli = self.palet_menu.addAction("Yalnız bu paletle çiz")
        self.e_sinirli.setCheckable(True)
        self.e_sinirli.triggered.connect(self.palet_sinirla)
        tema.menu_tak(self.palet_sec, self.palet_menu)
        self.palet_sec.setToolTip("Palet seç")
        s.addWidget(self.palet_sec, 1)
        self.palet_ekle_d = self._dugme(s, "yeni", "Birinci rengi palete ekle", self.palet_ekle)
        self.palet_sil_d = self._dugme(s, "sil", "Birinci rengi paletten çıkar", self.palet_sil)
        d.addLayout(s)
        self.palet = PaletIzgarasi()
        self.palet.secildi.connect(lambda i, sag: self.renk_yaz(self.b.palet[i], sag))
        self.palet.degissin.connect(self.palet_degistir)
        self.palet.ek = "çift tık: çizimde de değiştir"
        d.addWidget(self.palet)
        d = kart(dis, "Katmanlar")
        dis.setStretchFactor(d.parentWidget(), 2)
        d.setSpacing(4)
        s = QHBoxLayout()
        ad = QLabel("Karışım", objectName="ad")
        ad.setFixedWidth(70)
        s.addWidget(ad)
        self.karisim = QComboBox()
        for k, x in P.KARISIMLAR.items():
            self.karisim.addItem(x, k)
        self.karisim.setAccessibleName("Karışım modu")
        self.karisim.setToolTip("Katmanın rengi alttakilerle nasıl birleşsin")
        self.karisim.activated.connect(self._karisim)
        s.addWidget(self.karisim, 1)
        self.kilit_d = self._dugme(s, "kilitacik", "Katmanı kilitle: çizilmez, silinmez", self.kat_kilitle)
        d.addLayout(s)
        self.opaklik = Kaydirici("Opaklık", 0, 100, 1, 100, arac=True, birim="%")
        self.opaklik.ad.setFixedWidth(70)
        self.opaklik.degisti.connect(lambda v: (self.s.bitir(), self.adim(self.b.kat(self.s.i, opaklik=v / 100), "opaklik")))
        d.addWidget(self.opaklik)
        self.liste = QListWidget(objectName="maskeler")
        self.liste.setIconSize(QSize(28, 28))
        self.liste.setAccessibleName("Katmanlar")
        self.liste.setToolTip("Göz: göster ya da gizle · Çift tık: adını değiştir")
        self.liste.setMinimumHeight(74)
        self.liste.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Ignored)  # sığmayınca panel değil liste kayar
        self.liste.currentRowChanged.connect(self._kat_sec)
        self.liste.itemChanged.connect(self._oge_degisti)
        self.liste.itemClicked.connect(self._grup_tikla)
        self.satirlar, self.kapali, self._isaret = [], set(), None  # listedeki satırlar: ("k", katman) ya da ("g", grup no); kapalı gruplar
        d.addWidget(self.liste, 2)
        s = QHBoxLayout()
        s.setSpacing(4)
        for r, ad, f in (("yeni", "Yeni katman (Shift+N)", self.kat_ekle), ("kopyala", "Katmanı çoğalt (Ctrl+J)", self.kat_cogalt),
                         ("yukari", "Bir üste al", lambda: self.kat_tasi(1)), ("asagi", "Bir alta al", lambda: self.kat_tasi(-1)),
                         ("alta_kat", "Alttakiyle birleştir (Ctrl+Shift+E)", self.kat_birlestir)):
            self._dugme(s, r, ad, f)
        s.addStretch(1)
        self._dugme(s, "sil", "Katmanı sil", self.kat_sil)
        d.addLayout(s)
        alan = QScrollArea(widgetResizable=True)
        alan.setFrameShape(QScrollArea.NoFrame)
        alan.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        alan.setFixedWidth(310)
        alan.setWidget(kap)
        dok = QDockWidget("Özellikler", self)
        dok.setTitleBarWidget(QWidget())
        dok.setWidget(alan)
        self.addDockWidget(Qt.RightDockWidgetArea, dok)

    def _menu_kur(self):
        E, cubuk = self._eylem, self.menuBar()

        def D(m, ad, f, *a):
            """Çizimi değiştiren iş: önce süren çokgen, eğri ya da dönüştürme yerine oturur, yoksa kaybolurdu."""
            return E(m, ad, lambda: (self.s.bitir(), f()), *a)
        m = cubuk.addMenu("&Dosya")
        yeni = E(m, "Yeni çizim...", self.yeni_sor, "Ctrl+N", foto=False)
        ac = E(m, "Aç...", self.ac_sor, "Ctrl+O", foto=False)
        E(m, "Fotoğrafı piksel çizime çevir...", self.foto_sor, "Ctrl+Shift+P", foto=False)
        E(m, "Sprite tablosu aç...", self.tablo_ac_sor, foto=False)
        D(m, "Resmi katman olarak ekle...", self.resim_ekle, "Ctrl+Shift+O")
        m.addSeparator()
        kaydet = E(m, "Kaydet", self.kaydet, "Ctrl+S")
        E(m, "Farklı kaydet...", lambda: self.kaydet(True), "Ctrl+Shift+S")
        aktar = E(m, "Dışa aktar...", self.disa_aktar, "Ctrl+E")
        E(m, "Yazdır...", self.yazdir, "Ctrl+P").setIcon(tema.simge("yazici"))
        D(m, "Sprite tablosu olarak dışa aktar...", self.tablo_sor, "Ctrl+Shift+T")
        E(m, "Karo haritası olarak dışa aktar...", self.harita_sor)
        D(m, "Çizim videosu...", self.video_sor)
        g = self._gonder_menusu(m)
        for ad, hedef, r in self.GONDER:
            self.e_gonderler[hedef] = E(g, ad, lambda h=hedef: self.gonder(h))
            self.e_gonderler[hedef].setIcon(tema.simge(r))
        m.addSeparator()
        E(m, "Kapat ve ana menüye dön", self.belgeyi_kapat, "Ctrl+W", foto=False)
        E(m, "Çıkış", self.close, "Ctrl+Q", foto=False)
        m = cubuk.addMenu("Dü&zen")
        self.e_geri = E(m, "Geri al", lambda: self.git(-1), "Ctrl+Z")
        self.e_ileri = E(m, "İleri al", lambda: self.git(1), "Ctrl+Y")
        m.addSeparator()
        D(m, "Kes", lambda: self.kopyala(True), "Ctrl+X")
        D(m, "Kopyala", self.kopyala, "Ctrl+C")
        D(m, "Yapıştır", self.yapistir, "Ctrl+V")
        D(m, "Seçili pikselleri sil", self.secileni_sil, "Delete")
        D(m, "Seçimi birinci renkle doldur", self.secileni_doldur, "Shift+F5")
        m.addSeparator()
        D(m, "Serbest dönüştür", self.s.donustur, "Ctrl+T")
        D(m, "Seçileni sağa döndür", lambda: self.secileni_dondur(-1))
        D(m, "Seçileni sola döndür", lambda: self.secileni_dondur(1))
        D(m, "Seçileni sağa sola çevir", lambda: self.secileni_cevir(True), "Shift+H")
        D(m, "Seçileni yukarı aşağı çevir", lambda: self.secileni_cevir(False), "Shift+V")
        D(m, "Dış çizgi ekle", self.dis_cizgi)
        D(m, "Birinci rengi ikinciyle değiştir", self.renk_degistir)
        D(m, "Renk çeşitleri...", self.cesit_sor)
        m = cubuk.addMenu("&Seçim")
        D(m, "Hepsini seç", self.hepsini_sec, "Ctrl+A")
        D(m, "Seçimi kaldır", lambda: self.s._sec(None), "Ctrl+D")
        D(m, "Tersini seç", self.tersini_sec, "Ctrl+Shift+I")
        D(m, "Katmandaki çizimi seç", lambda: self.s._sec(self.im[..., 3] > 0))
        m = cubuk.addMenu("&Tuval")
        D(m, "Tuval boyu...", self.tuval_boyu)
        D(m, "Çizimi ölçekle...", self.olcekle)
        D(m, "Seçime göre kırp", self.kirp)
        m.addSeparator()
        k = m.addMenu("Karo modu")
        g = QActionGroup(self)
        self.e_karo = {}
        for ad, x in (("Kapalı", (False, False)), ("Yana döşe", (True, False)), ("Aşağı döşe", (False, True)), ("İki yöne döşe", (True, True))):
            self.e_karo[x] = E(k, ad, lambda _, x=x: self._karo(x), "Ctrl+Alt+K" if all(x) else None, True, grup=g)
        self.e_karo[False, False].setChecked(True)
        D(m, "Karo seti...", self.karo_seti, "Ctrl+Shift+K")
        D(m, "Deseni yarım kaydır", lambda: self.adim(P.dose(self.b, self.b.en // 2, self.b.boy // 2)))
        m.addSeparator()
        for ad, k in (("Sağa sola çevir", "yatay"), ("Yukarı aşağı çevir", "dikey"), ("Sağa döndür", "saga"), ("Sola döndür", "sola")):
            D(m, ad, lambda k=k: self.adim(P.cevir(self.b, k)))
        m = cubuk.addMenu("&Katman")
        D(m, "Yeni katman", self.kat_ekle, "Shift+N")
        D(m, "Katmanı çoğalt", self.kat_cogalt, "Ctrl+J")
        D(m, "Alttakiyle birleştir", self.kat_birlestir, "Ctrl+Shift+E")
        self.e_kilit = D(m, "Katmanı kilitle", self.kat_kilitle, "Ctrl+Alt+L")
        D(m, "Katmanı sil", self.kat_sil)
        m.addSeparator()
        D(m, "Yeni gruba al", self.grupla, "Ctrl+Shift+G")
        self.e_grup = [D(m, "Grubu bir üste al", lambda: self.grup_isi(lambda b, no: P.grup_tasi(b, no, 1))),
                       D(m, "Grubu bir alta al", lambda: self.grup_isi(lambda b, no: P.grup_tasi(b, no, -1))),
                       D(m, "Grubu dağıt, katmanlar kalsın", lambda: self.grup_isi(P.grup_dagit))]
        self._kare_menusu(cubuk)
        m = self.arac_menu = cubuk.addMenu("&Araçlar")
        g = QActionGroup(self)
        ray = self.arac_cubugu = QToolBar("Araçlar")
        ray.setObjectName("ray")
        ray.setMovable(False)
        ray.setIconSize(QSize(20, 20))
        ray.setContextMenuPolicy(Qt.PreventContextMenu)
        self.addToolBar(Qt.LeftToolBarArea, ray)
        self.e_arac = {}
        for x in ARACLAR:
            if not x:
                ray.addSeparator()
                m.addSeparator()
                continue
            k, ad, tus, ipucu = x
            e = self.e_arac[k] = E(m, ad, lambda _, k=k: self._arac(k), tus, True, grup=g)
            e.setToolTip(f"{ad} ({tus})\n{ipucu}")
            e.setIcon(tema.simge(SIMGE.get(k, k)))
            if k != "karo" and not any(k in a[1:] for a in AILE):
                ray.addAction(e)
        self.ray_e = [a[0] for a in AILE]  # her ailenin rayda duranı
        for k in self.ray_e:
            ray.widgetForAction(self.e_arac[k]).setProperty("aile", True)
        m.addSeparator()
        E(m, "Seçimden fırça yap", self.firca_al, "Ctrl+B")
        E(m, "Fırçayı küçült", lambda: self._boy_degistir(-1), ",")
        E(m, "Fırçayı büyüt", lambda: self._boy_degistir(1), ".")
        E(m, "Renkleri yer değiştir", self.renk_takas, "X")
        m = gorunum = cubuk.addMenu("&Görünüm")
        onizle = D(m, "Önizle", self.onizle, "F5")
        self.e_izgara = E(m, "Izgara", self._izgara, "Ctrl+G", True)
        self.e_izgara.setChecked(True)
        self.e_kareler = E(m, "Kare şeridi", self.kare_dok.setVisible, "F6", True)
        self.e_kareler.setChecked(True)
        o = m.addMenu("Örnek resim")
        E(o, "Resim seç...", self.ornek_sor)
        self.e_ornek = [E(o, "Göster", lambda v: self._ornek_yaz(gorunur=v), "F4", True)]
        for ad, v in (("Soluk", 0.25), ("Orta", 0.5), ("Belirgin", 0.75)):
            self.e_ornek.append(E(o, ad, lambda _, v=v: self._ornek_yaz(opaklik=v), None, True))
        self.e_ornek.append(E(o, "Kaldır", self._ornek_yaz))
        E(m, "Tuvali sığdır", self.s.sigdir, "Ctrl+0")
        E(m, "Gerçek boy", lambda: self.s.yakinlas(0), "Ctrl+1")
        E(m, "Yakınlaştır", lambda: self.s.yakinlas(1), "Ctrl++")
        E(m, "Uzaklaştır", lambda: self.s.yakinlas(-1), "Ctrl+-")
        m = cubuk.addMenu("&Yardım")
        E(m, "Piksel çizim eğitimi", self.egitim, "F1", foto=False)
        aktar = self._ust_aktar(aktar)
        t = self.addToolBar("Hızlı düğmeler")
        t.setMovable(False)
        t.setIconSize(QSize(16, 16))
        t.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        t.setContextMenuPolicy(Qt.PreventContextMenu)
        self.menu_dugmesi(t, self.bolume_git.emit)
        for x in ((yeni, "Yeni", "yeni"), (ac, "Aç", "klasor"), (kaydet, "Kaydet", "kaydet"), None, (self.e_geri, "Geri", "geri"), (self.e_ileri, "İleri", "ileri"),
                  "bosluk", (onizle, "Önizle", "goz"), "gonder", (aktar, "Dışa aktar", "aktar")):
            if x == "bosluk":
                b = QWidget(objectName="bosluk")
                b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
                t.addWidget(b)
            elif x is None:
                t.addSeparator()
            elif x == "gonder":
                self._gonder_dugmesi(t)
            else:
                e, ad, r = x
                if e is not aktar:  # onunkiler hazır
                    e.setIcon(tema.simge(r))
                    e.setIconText(f" {ad}")  # boşluk: Qt yazıyı simgeye yapıştırıyor
                    e.setToolTip(f"{e.text().rstrip('.')} ({e.shortcut().toString(QKeySequence.NativeText)})")
                t.addAction(e)
        for e in (kaydet, self.e_geri, self.e_ileri):  # yalnız simge
            e.setPriority(QAction.LowPriority)
        self.ust_cubuk, self.ust_ana = t, t.widgetForAction(aktar)
        self.ust_ana.setObjectName("ana")
        self._panel_dugmeleri(gorunum, t)

    def _secenek_kur(self):
        """Üst çubuğun altındaki şerit: seçili aracın ayarları. Araç değişince yalnız buradakiler değişir, sağ panel yerinde kalır."""
        self.addToolBarBreak()
        t = self.secenek = self.addToolBar("Araç seçenekleri")
        t.setObjectName("secenek")
        t.setMovable(False)
        t.setContextMenuPolicy(Qt.PreventContextMenu)
        t.setIconSize(QSize(18, 18))
        self.a_simge, self.a_ad = QLabel(), QLabel(objectName="altbaslik")
        self.a_ad.setContentsMargins(4, 0, 6, 0)
        self.a_ad.setMinimumWidth(84)  # araç değişince sağındakiler yerinden oynamasın
        self.aile_d = QToolButton(popupMode=QToolButton.InstantPopup)
        self.aile_d.setToolTip("Bu düğmenin öbür araçları")
        self.aile_d.setAccessibleName("Bu düğmenin öbür araçları")
        self.aile_d.setFocusPolicy(Qt.TabFocus)
        self.aile_d.setMenu(QMenu(self.aile_d))
        self.aile_e, self.a_simge_e = t.addWidget(self.aile_d), t.addWidget(self.a_simge)  # ikisi aynı yerde: ailesi olan aracın simgesi menü açar
        t.addWidget(self.a_ad)
        self.sec_e = {}  # ayar -> şeritteki öğeleri

        def koy(grup, w):
            self.sec_e.setdefault(grup, []).append(t.addWidget(w))
            return w

        def dugme(grup, yazi, ipucu, f=None, simge=None):
            b = QToolButton(text=yazi, checkable=f is None)
            if simge:
                b.setIcon(tema.simge(simge))
            b.setToolTip(ipucu)
            b.setAccessibleName(ipucu.split("\n")[0])
            b.setFocusPolicy(Qt.TabFocus)  # tıklayınca kısayollar tuvalde kalsın
            if f:
                b.clicked.connect(lambda _: f())
            return koy(grup, b)

        def ara(grup):
            self.sec_e.setdefault(grup, []).append(t.addSeparator())
        ara("boy")
        koy("boy", QLabel("Boyut ", objectName="ad"))
        self.boylar = {n: dugme("boy", str(n), f"{n} piksel", lambda n=n: self._boy(n)) for n in (1, 2, 3, 4)}
        for b in self.boylar.values():
            b.setCheckable(True)
        self.boy_cubuk = koy("boy", _Cubuk(1, None))
        self.boy_cubuk.setRange(1, P.EN_BUYUK_FIRCA)
        self.boy_cubuk.setFixedWidth(64)
        self.boy_cubuk.setAccessibleName("Fırça boyu")
        self.boy_cubuk.valueChanged.connect(self._boy)
        self.boy_cubuk.sifirla.connect(lambda: self._boy(1))
        dugme("boy", "−", "Küçült (,)", lambda: self._boy_degistir(-1))
        self.boy = koy("boy", QSpinBox(minimum=1, maximum=P.EN_BUYUK_FIRCA, suffix=" px"))
        self.boy.setButtonSymbols(QSpinBox.NoButtons)
        self.boy.setAlignment(Qt.AlignCenter)
        self.boy.setFixedWidth(52)
        self.boy.setKeyboardTracking(False)
        self.boy.setAccessibleName("Fırça boyu")
        self.boy.valueChanged.connect(self._boy)
        dugme("boy", "+", "Büyüt (.)", lambda: self._boy_degistir(1))
        ara("boy")
        koy("boy", QLabel("Uç ", objectName="ad"))
        self.uclar = [dugme("boy", yazi, ipucu, lambda v=v: self._uc(v)) for yazi, ipucu, v in (("■", "Kare uç", False), ("●", "Yuvarlak uç", True))]
        for b in self.uclar:
            b.setCheckable(True)
        ara("alan")
        self.alan_ad = koy("alan", QLabel("Renk payı ", objectName="ad"))
        self.tolerans = koy("alan", QSpinBox(maximum=255))
        self.tolerans.setToolTip("0: yalnız tam aynı renk")
        self.tolerans.setAccessibleName("Renk payı")
        self.tolerans.setButtonSymbols(QSpinBox.NoButtons)
        self.tolerans.setFixedWidth(46)
        self.tolerans.valueChanged.connect(lambda v: self._ayar(tolerans=v))
        ara("sprey")
        koy("sprey", QLabel("Alan ", objectName="ad"))
        self.sayilar = {}

        def sayi(grup, k, ad, a, z, birim=""):
            q = self.sayilar[k] = koy(grup, QSpinBox(minimum=a, maximum=z, suffix=birim, value=self.s.ayar[k]))
            q.setButtonSymbols(QSpinBox.NoButtons)
            q.setAlignment(Qt.AlignCenter)
            q.setFixedWidth(56)
            q.setAccessibleName(ad)
            q.valueChanged.connect(lambda v: self._ayar(**{k: v}))
        sayi("sprey", "alan", "Spreyin genişliği", 2, 128, " px")
        koy("sprey", QLabel(" Yoğunluk ", objectName="ad"))
        sayi("sprey", "yogunluk", "Spreyin yoğunluğu", 1, 100)
        ara("gecis")
        koy("gecis", QLabel("Renk sayısı ", objectName="ad"))
        sayi("gecis", "renk_sayisi", "Geçişteki renk sayısı", 2, 32)
        self.desen = koy("gecis", QComboBox())
        for ad, v in (("Düz şerit", 0), ("Desen 2 x 2", 2), ("Desen 4 x 4", 4), ("Desen 8 x 8", 8)):
            self.desen.addItem(ad, v)
        self.desen.setCurrentIndex(2)
        self.desen.setAccessibleName("Titretme")
        self.desen.setToolTip("Titretme: iki renk nokta nokta karışır")
        self.desen.activated.connect(lambda _: self._ayar(desen=self.desen.currentData()))
        ara("ortak")
        self.kutular = {}
        for k, ad, simge, ipucu in (("kusursuz", "Temiz çizgi", None, "Temiz çizgi\n1 piksellik çizgide dönüşlerdeki köşe pikselini çizerken siler, çizgi incelir"),
                                    ("dolu", "İçini doldur", None, "İçini doldur"),
                                    ("daire", "Daire", None, "Daire geçiş\nTıkladığın yerden çevreye yayılır"),
                                    ("bitisik", "Bitişik", None, "Yalnız bitişik alan\nKapalıyken katmandaki bütün aynı renkler"),
                                    ("hepsi", "Bütün katmanlar", None, "Bütün katmanlara bak\nAlanı görünen resme göre bulur; yine seçili katmanı boyar"),
                                    ("yalniz_dolu", "Saydamı koru", None, "Saydam pikselleri koru\nYalnız dolu pikselleri boyar: gölge ve ışık eklerken dışarı taşmaz"),
                                    ("ayna_x", "", "ayna_x", "Sağa sola ayna\nÇizdiğin öbür yanda da çıkar. Ekseni tuvaldeki yuvarlaktan sürükle"),
                                    ("ayna_y", "", "ayna_y", "Yukarı aşağı ayna\nEkseni tuvaldeki yuvarlaktan sürükle")):
            if k == "ayna_x":
                ara("ayna")
                koy("ayna", QLabel("Ayna ", objectName="ad"))
            b = self.kutular[k] = dugme(k, ad, ipucu, None, simge)
            b.setChecked(self.s.ayar[k])
            b.toggled.connect(lambda v, k=k: self._ayar(**{k: v}))
        t.setFixedHeight(38)  # içi boşalsa da alçalmasın
        ara("ayna")
        self.karo_d = dugme("ayna", "", "Karo modu\nÇizim yan yana döşenir, kenardan çıkan çizgi karşıdan girer: dikişsiz desen", None, "karo")
        self.karo_d.toggled.connect(lambda v: any(self.s.karo) != v and self._karo((v, v)))
        self._boy(1)
        self._uc(False)

    # --- geçmiş ---

    @property
    def b(self):
        return self.gecmis[self.sira][0] if self.gecmis else None

    @property
    def im(self):
        """Seçili katmanın pikselleri."""
        return self.b.katmanlar[self.s.i].im

    def adim(self, b, anahtar="", i=None):
        """Yeni hâli geçmişe yazar. Aynı anahtarla art arda gelenler (ok tuşu, kaydırıcı) tek adım olur. i: seçili katman."""
        self.dur()
        b = P.gruplari_duzelt(b)
        i = min(self.s.i if i is None else i, len(b.katmanlar) - 1)
        if anahtar and anahtar == self.anahtar and self.sira == len(self.gecmis) - 1 and self.b is not self.kayitli:
            self.gecmis[self.sira] = b, i
        else:
            eski = {id(im) for k in self.b.katmanlar for im in P.tum(self.b, k)}
            del self.gecmis[self.sira + 1:], self.agir[self.sira + 1:]
            self.gecmis.append((b, i))
            self.agir.append(sum({id(im): im.nbytes for k in b.katmanlar for im in P.tum(b, k) if id(im) not in eski}.values()))
            while len(self.gecmis) > 500 or len(self.gecmis) > 3 and sum(self.agir) > GECMIS_BELLEK:
                self.film.ekle(self.gecmis[0][0])  # çizim videosunda kalsın
                del self.gecmis[0], self.agir[0]
            self.sira = len(self.gecmis) - 1
        self.anahtar = anahtar
        self.s.yaz(b, i)
        self._yenile()

    def git(self, yon):
        self.dur()
        if self.s.vazgec():
            return  # çizerken Ctrl+Z yalnız o çizgiyi bırakır
        s = self.sira + yon
        if 0 <= s < len(self.gecmis):
            self.sira, self.anahtar = s, ""
            self.s.yaz(*self.gecmis[s])
            self._yenile()

    def _belge_yerine(self, b):
        """Açık kareyi değiştirir; çizim aynı olduğu için geçmişe adım yazılmaz."""
        if b is not self.b:
            self.gecmis[self.sira], self.anahtar = (b, self.s.i), ""
            self.s.yaz(b, self.s.i)
        self._yenile()

    def kaydedilmemis(self):
        """Yalnız seçim ya da açık kare değiştiyse iş değişmiş sayılmaz."""
        return bool(self.b) and not (self.kayitli and P.ayni_is(self.b, self.kayitli))

    def _yenile(self):
        acik = bool(self.b)
        for e in self.foto_araclari:
            e.setEnabled(acik)
        self.e_geri.setEnabled(self.sira > 0)
        self.e_ileri.setEnabled(self.sira < len(self.gecmis) - 1)
        self.panel.setEnabled(acik)
        self.secenek.setEnabled(acik)
        self.bos.setVisible(not acik)
        self.setWindowTitle(f"{self.ad}{' *' if self.kaydedilmemis() else ''} - {self.AD}" if acik else self.AD)
        self._liste_yenile()
        self._renk_yenile()
        self._kare_yenile()
        self._karo_yenile()
        self._durum_yaz()
        self.kucuk.update()

    def _liste_yenile(self):
        L, katlar = self.liste, self.b.katmanlar if self.b else ()
        gruplar, satirlar = {g.no: g for g in self.b.gruplar} if self.b else {}, []
        for i in range(len(katlar) - 1, -1, -1):
            no = katlar[i].grup
            if no and (i == len(katlar) - 1 or katlar[i + 1].grup != no):
                satirlar.append(("g", no))
            if not no or no not in self.kapali or i == self.s.i:  # seçili katman kapalı grupta da görünür
                satirlar.append(("k", i))
        self.satirlar = satirlar
        L.blockSignals(True)
        while L.count() > len(satirlar):
            L.takeItem(L.count() - 1)
        for satir, (tur, i) in enumerate(satirlar):
            o = L.item(satir)
            if not o:
                o = QListWidgetItem()
                L.addItem(o)
            k = katlar[i] if tur == "k" else gruplar[i]
            f = Qt.ItemIsEnabled | Qt.ItemIsUserCheckable | Qt.ItemIsEditable
            o.setFlags(f | Qt.ItemIsSelectable if tur == "k" else f)
            o.setText(k.ad)
            o.setCheckState(Qt.Checked if k.gorunur else Qt.Unchecked)
            yazi = o.font()
            yazi.setBold(tur == "g")
            o.setFont(yazi)
            x = (k.im, bool(k.grup), k.kilit) if tur == "k" else (None, i in self.kapali, False)
            eski = o.data(Qt.UserRole)
            if not eski or eski[0] is not x[0] or eski[1:] != x[1:]:
                o.setData(Qt.UserRole, x)
                o.setIcon(self._simge(k.im, x[1], x[2]) if tur == "k" else tema.simge("kapali" if x[1] else "acik"))
        L.setCurrentRow(satirlar.index(("k", self.s.i)) if katlar else -1)
        L.blockSignals(False)
        for e in self.e_grup:
            e.setEnabled(bool(katlar) and bool(katlar[self.s.i].grup))
        o = self.b.ornek if self.b else None
        for e in self.e_ornek:
            e.setEnabled(bool(o))
        for e, v in zip(self.e_ornek, (o.gorunur, o.opaklik == 0.25, o.opaklik == 0.5, o.opaklik == 0.75) if o else (False,) * 4):
            e.setChecked(v)
        self._kilit_yenile()
        if katlar:
            self.karisim.setCurrentIndex(self.karisim.findData(katlar[self.s.i].karisim))
            self.opaklik.yaz(round(katlar[self.s.i].opaklik * 100))

    def _kilit_yenile(self):
        kilit = bool(self.b) and self.b.katmanlar[self.s.i].kilit
        self.kilit_d.setIcon(tema.simge("kilit" if kilit else "kilitacik"))
        self.kilit_d.setToolTip("Katmanın kilidini aç (Ctrl+Alt+L)" if kilit else "Katmanı kilitle: çizilmez, silinmez (Ctrl+Alt+L)")
        self.e_kilit.setText("Katmanın kilidini aç" if kilit else "Katmanı kilitle")

    def _simge(self, im, icerde=False, kilit=False):
        """icerde: gruptaki katmanın resmi biraz küçük ve sağdadır."""
        p = QPixmap(56, 56)
        p.fill(Qt.transparent)
        c = QPainter(p)
        if icerde:
            c.fillRect(QRectF(5, 0, 2, 56), QColor(tema.SIFIR))  # gruptakileri birleştiren çizgi
            c.translate(16, 8)
            c.scale(40 / 56, 40 / 56)
        o = 56 / max(im.shape[:2])
        c.setRenderHint(QPainter.SmoothPixmapTransform, o < 1)
        r = QRectF((56 - im.shape[1] * o) / 2, (56 - im.shape[0] * o) / 2, im.shape[1] * o, im.shape[0] * o)
        c.fillRect(r, self.s.zemin)
        c.drawImage(r, qresim(im), QRectF(0, 0, im.shape[1], im.shape[0]))
        if kilit:
            c.resetTransform()
            c.setRenderHint(QPainter.Antialiasing)
            c.setPen(Qt.NoPen)
            c.setBrush(QColor("#1b1b1b"))
            c.drawRoundedRect(QRectF(26, 26, 30, 30), 6, 6)
            tema.simge("kilit", tema.VURGU).paint(c, 29, 29, 24, 24)
        c.end()
        s = QIcon(p)
        s.addPixmap(p, QIcon.Selected)  # yoksa Qt seçili satırdakini maviye boyar
        return s

    def _durum_yaz(self):
        s, b, L = self.s, self.b, []
        if not b:
            self.durum.setText("")
            self.ipucu.setText("")
            return
        x = s.is_
        if x and x["tur"] == "donustur":
            self.ipucu.setText(f"{abs(x['w'])} × {abs(x['h'])}   ·   {x['aci']}°   ·   Enter uygular, Esc vazgeçer. "
                               "Kenarından büyüt, dışından döndür, içinden taşı; Shift oranı ve 15 dereceyi tutar.")
            return
        if s.imlec and s.icinde(s._sar(s.imlec)):
            L.append("X: %d, Y: %d" % s._sar(s.imlec))
        secim = s.is_["secim"] if s.is_ and "secim" in s.is_ else b.secim
        k = P.kutusu(secim) if secim is not None else None
        if k:
            L.append(f"Seçim: {k[2] - k[0]} × {k[3] - k[1]}")
        L.append(next(x[3] for x in ARACLAR if x and x[0] == s.arac))
        self.ipucu.setText("   ·   ".join(L))
        kare = f"Kare {b.kare + 1}/{len(b.kareler)}   ·   " if len(b.kareler) > 1 else ""
        self.durum.setText(f"{kare}{b.en} × {b.boy} piksel   ·   %{s.n * 100}")

    # --- araç ve renk ---

    def _arac(self, k):
        self.s.arac_sec(k)
        n = next((n for n, a in enumerate(AILE) if k in a), None)
        if n is not None and self.ray_e[n] != k:  # ray, ailenin son kullanılanını gösterir
            eski = self.e_arac[self.ray_e[n]]
            self.arac_cubugu.insertAction(eski, self.e_arac[k])
            self.arac_cubugu.removeAction(eski)
            self.arac_cubugu.widgetForAction(self.e_arac[k]).setProperty("aile", True)
            self.ray_e[n] = k
        self.aile_e.setVisible(n is not None)
        self.a_simge_e.setVisible(n is None)
        self.aile_d.setIcon(self.e_arac[k].icon())
        self.aile_d.menu().clear()
        for x in AILE[n] if n is not None else ():
            self.aile_d.menu().addAction(self.e_arac[x])
        self.e_arac[k].setChecked(True)
        self.a_ad.setText(next(x[1] for x in ARACLAR if x and x[0] == k))
        self.a_simge.setPixmap(self.e_arac[k].icon().pixmap(18, 18))
        cizer, alan = k in CIZEN, k in ("doldur", "gecis", "degnek")
        gorunur = {"boy": cizer and k != "sprey", "alan": alan, "ortak": cizer or alan, "kusursuz": k in ("kalem", "silgi"), "dolu": k in ("dikdortgen", "cokgen", "elips"),
                   "bitisik": alan, "hepsi": alan, "yalniz_dolu": cizer and k not in ("silgi", "golge") or k in ("doldur", "gecis"),
                   "sprey": k == "sprey", "gecis": k == "gecis", "daire": k == "gecis"}
        for ad, L in self.sec_e.items():
            for e in L:
                e.setVisible(gorunur.get(ad, cizer or k == "doldur"))  # gerisi ayna
        self._durum_yaz()
        self.s.setFocus()

    def _ayar(self, **d):
        self.s.ayar.update(d)
        self.s.update()

    def _boy(self, v):
        self.s.firca_yaz(None)
        for o in (self.boy, self.boy_cubuk):
            o.blockSignals(True)
            o.setValue(v)
            o.blockSignals(False)
        self.boy_cubuk.update()
        for n, b in self.boylar.items():
            b.setChecked(n == v)
        self._ayar(boy=v)

    def _boy_degistir(self, yon):
        self._boy(min(max(self.s.ayar["boy"] + yon, 1), P.EN_BUYUK_FIRCA))

    def firca_al(self):
        """Seçili pikseller kalemin ucu olur."""
        y = P.kaldir(self.im, self.b.secim if self.b.secim is not None else self.im[..., 3] > 0)
        k = P.kutusu(y.im[..., 3] > 0) if y else None
        if not k:
            self.statusBar().showMessage("Fırça yapmak için bu katmanda dolu pikselleri seç.", 6000)
        elif max(k[2] - k[0], k[3] - k[1]) > A.FIRCA_COK:
            self.statusBar().showMessage(f"Fırça en çok {A.FIRCA_COK} x {A.FIRCA_COK} piksel olabilir. Daha küçük bir yer seç.", 6000)
        else:
            self.s._sec(None)
            self.s.firca_yaz(y.im[k[1]:k[3], k[0]:k[2]].copy())
            self._arac("kalem")
            self.statusBar().showMessage("Fırça hazır: kalem bu resmi basar, sağ tuş ikinci renge boyar. Normal uca dönmek için bir boyut seç.", 9000)

    def _uc(self, yuvarlak):
        for b, v in zip(self.uclar, (False, True)):
            b.setChecked(v == yuvarlak)
        self._ayar(yuvarlak=yuvarlak)

    def _karo(self, k):
        self.s.bitir()
        self.s.karo_yaz(*k)
        self.e_karo[k].setChecked(True)
        self.karo_d.setChecked(any(k))

    def _izgara(self, v):
        self.s.izgara = v
        self.s.update()

    def renk_yaz(self, r, sag=False):
        self.s.renkler[bool(sag)] = A.yakin_renk(r, self.b.palet) if self.b and self.b.sinirli else r
        self._renk_yenile()

    def kalem_halkasi(self, q, basili=False):
        """Ctrl + sağ tık (düz sağ tık ikinci renkle çizer): içte araçlar, dışta palet ve fırça boyları. Ortası iki rengi değiştirir."""
        s, araclar, D = self.s, {x[0]: x for x in ARACLAR if x}, halka.Dilim

        def kur():
            A = [D(araclar[a][1], araclar[a][2], lambda a=a: self._arac(a), SIMGE.get(a, a), secili=a == s.arac) for a in HALKA_ARACLARI]
            tek, cok = HALKA_RENK
            palet = tuple(dict.fromkeys(self.b.palet))
            if len(palet) > cok:  # sığmayan paletten eşit aralıklarla
                palet = tuple(palet[i * len(palet) // cok] for i in range(cok))
            L = halka.renk_dilimleri(palet, palet, s.renkler[0], self.renk_yaz, lambda: self._renk_sor(0))
            K = [D(f"{n} piksel", "", lambda n=n: self._boy(n), kalem=2 * n, secili=n == s.ayar["boy"], kal=True) for n in (8, 4, 2, 1)]
            if len(palet) <= tek:
                return [halka.Kusak(46, 88, -180 / len(A), 360, A), halka.Kusak(96, 134, -120, 240, L), halka.Kusak(96, 134, 124, 112, K)]
            n = len(L) // 2
            return [halka.Kusak(46, 88, -180 / len(A), 360, A), halka.Kusak(96, 126, -120, 240, L[:n]), halka.Kusak(132, 162, -120, 240, L[n:]), halka.Kusak(96, 162, 124, 112, K)]

        def renkler(c, r, d):
            """Ortada ikinci rengin üstünde birinci renk."""
            for renk, k in zip(reversed((d.dolu if d and d.dolu else s.renkler[0], s.renkler[1])), (2, -14)):
                c.setPen(QPen(QColor(tema.KENAR), 1))
                c.setBrush(QColor(renk))
                c.drawRoundedRect(QRectF(k, k - 9, 18, 18), 3, 3)
            halka.yazi(c, QRectF(-r, 13, 2 * r, 14), "Renk değiş" if d is takas else d.ad if d else "", 10, tema.YAZI, True)
        takas = D("Renkleri değiştir", "", self.renk_takas, kal=True)
        halka.Halka(s, q, kur, lambda: takas, renkler, basili)

    def renk_takas(self):
        self.s.renkler.reverse()
        self._renk_yenile()

    def _hsv_degisti(self, _):
        h, d, p = (k.deger() for k in self.hsv)
        self.renk_yaz(QColor.fromHsvF(h / 360, d / 100, p / 100).name())

    def _hsv_yaz(self, r):
        """Kaydırıcıları renge getirir. Zaten o rengi gösteriyorlarsa dokunmaz: gri ve siyahta ton kaybolmasın."""
        h, d, p = (k.deger() for k in self.hsv)
        if QColor.fromHsvF(h / 360, d / 100, p / 100).name() != r:
            q = QColor(r)
            h, d, p = q.hsvHueF() * 360 if q.hsvHueF() >= 0 else h, q.hsvSaturationF() * 100, q.valueF() * 100
            for k, v in zip(self.hsv, (h, d, p)):
                k.yaz(min(round(v), k.kutu.maximum()))
        h, d, p = h / 360 % 1, d / 100, p / 100
        for k, L in zip(self.hsv, ([(i / 6 % 1, 1, 1) for i in range(7)], [(h, 0, p), (h, 1, p)], [(h, d, 0), (h, d, 1)])):
            k.cubuk.renkler = [QColor.fromHsvF(*x).name() for x in L]
            k.cubuk.update()

    def tema_degisti(self):
        self._renk_yenile()

    def _renk_yenile(self):
        r = self.s.renkler
        for i, (b, x, ad) in enumerate(zip(self.renk_d, r, (dil.c("Sol", "yan"), "Sağ"))):  # kaydırıcılar çerçeveli olanı ayarlar
            b.setText(f"{ad}  {x}")
            yazi = "#000000" if QColor(x).lightness() > 130 else "#ffffff"
            b.setStyleSheet(f"QPushButton {{ background: {x}; color: {yazi}; border: {1 if i else 2}px solid {tema.KENAR if i else tema.VURGU}; }}")
        self._hsv_yaz(r[0])
        self.ton.yaz(self.ton.renkler if r[0] in self.ton.renkler else P.tonlar(r[0]), *r)
        palet = self.b.palet if self.b else ()
        self.palet.yaz(palet, *r)
        self.palet_sec.setText("  " + next((ad for ad, L in P.PALETLER.items() if L == palet), f"Kendi paletin ({len(palet)} renk)"))
        self.e_sinirli.setChecked(bool(self.b) and self.b.sinirli)
        self.palet_ekle_d.setEnabled(r[0] not in palet and len(palet) < 256)
        self.palet_sil_d.setEnabled(r[0] in palet and len(palet) > 1)

    def _renk_sor(self, i):
        r = QColorDialog.getColor(QColor(self.s.renkler[i]), self, "Renk seç")
        if r.isValid():
            self.renk_yaz(r.name(), i)

    def palet_yaz(self, renkler):
        self.s.bitir()
        self.adim(self.b._replace(palet=tuple(renkler)))
        self._renkleri_cek()

    def _renkleri_cek(self):
        """Sınırlı palette iki renk de paletten olur."""
        for i, r in enumerate(self.s.renkler):
            self.renk_yaz(r, i)

    def palet_sinirla(self, v):
        self.s.bitir()
        self.adim(self.b._replace(sinirli=bool(v)))
        self._renkleri_cek()
        n = len(set(P.resimden_palet(P.birlestir(self.b), 10 ** 6)) - set(self.b.palet)) if v else 0
        if n:
            self.statusBar().showMessage(f"Bu karede palette olmayan {n} renk var. Palet menüsündeki \"Çizimi palete uydur\" onları da çeker.", 9000)

    def palete_uydur(self):
        self.s.bitir()
        d = PaletPenceresi(self, self.b, self.s.zemin)
        if d.exec_() == QDialog.Accepted:
            self.adim(palete_uydur(self.b, *d.deger()))
            self._renkleri_cek()

    def palet_degistir(self, i):
        """Paletteki rengi değiştirir; çizimde o renkteki bütün pikseller de değişir."""
        self.s.bitir()
        eski = self.b.palet[i]
        q = QColorDialog.getColor(QColor(eski), self, "Paletteki rengi değiştir")
        if not q.isValid() or q.name() == eski:
            return
        if q.name() in self.b.palet:
            self.statusBar().showMessage("Bu renk palette zaten var.", 6000)
            return
        self.adim(P.renk_degistir(self.b, eski, q.name())._replace(palet=(*self.b.palet[:i], q.name(), *self.b.palet[i + 1:])))
        self.s.renkler = [q.name() if r == eski else r for r in self.s.renkler]
        self._renk_yenile()

    def palet_ekle(self):
        self.palet_yaz((*self.b.palet, self.s.renkler[0]))

    def palet_sil(self):
        self.palet_yaz(r for r in self.b.palet if r != self.s.renkler[0])

    def palet_cizimden(self):
        r = P.resimden_palet(np.concatenate([P.birlestir(P.kareye(self.b, j)) for j in range(len(self.b.kareler))]), 256)
        if r:
            self.palet_yaz(r)
        else:
            self.statusBar().showMessage("Çizim boş, renk yok.", 6000)

    def palet_ac(self):
        yol = QFileDialog.getOpenFileName(self, "Palet aç", self.klasor or "", "Palet (*.gpl *.hex *.pal)")[0]
        if yol:
            self._dene("Palet açılamadı", lambda: self.palet_yaz(P.palet_oku(yol)))

    def palet_kaydet(self):
        yol = self._hedef_sor("Paleti kaydet", ".gpl", "GIMP paleti (*.gpl);;Renk listesi (*.hex)", (".gpl", ".hex"))
        if yol and self._dene("Kaydedilemedi", lambda: P.palet_yaz(yol, self.b.palet)):
            self.bildir(f"✓ Palet kaydedildi: {yol.name}", yol)

    # --- katmanlar ---

    def _karisim(self, _):
        kip = self.karisim.currentData()  # süren iş bitince kutu eski hâline döner
        self.s.bitir()
        self.adim(self.b.kat(self.s.i, karisim=kip))

    def _kat_sec(self, satir):
        if self.b and satir >= 0 and self.satirlar[satir][0] == "k":
            i = self.satirlar[satir][1]
            if self.s.bitir():
                QTimer.singleShot(0, self._liste_yenile)  # adım yazılırken liste eski katmana döndü
            self.s.vazgec()
            self.s.i = i
            self.gecmis[self.sira] = self.b, self.s.i
            self.anahtar = ""
            self.opaklik.yaz(round(self.b.katmanlar[self.s.i].opaklik * 100))
            self.karisim.setCurrentIndex(self.karisim.findData(self.b.katmanlar[self.s.i].karisim))
            for e in self.e_grup:
                e.setEnabled(bool(self.b.katmanlar[self.s.i].grup))
            self._bag_yenile()
            self._karo_yenile()
            self._kilit_yenile()

    def _grup_tikla(self, o):
        """Grubun satırına tıklamak katmanlarını katlar ya da açar; göz kutusu ayrı iştir."""
        tur, no = self.satirlar[self.liste.row(o)]
        if tur == "g" and self._isaret != no:
            self.kapali ^= {no}
            QTimer.singleShot(0, self._liste_yenile)
        elif tur == "g":
            QTimer.singleShot(0, self._liste_yenile)  # seçili satır yine katman olsun
        self._isaret = None

    def _oge_degisti(self, o):
        tur, i = self.satirlar[self.liste.row(o)]
        if tur == "g":
            g = next(g for g in self.b.gruplar if g.no == i)
            y = g._replace(ad=o.text().strip()[:60] or g.ad, gorunur=o.checkState() == Qt.Checked)
            self._isaret = i if y.gorunur != g.gorunur else None

            def f():
                self.s.bitir()
                if self.b and g in self.b.gruplar and y != g:
                    self.adim(self.b._replace(gruplar=tuple(y if x == g else x for x in self.b.gruplar)))
                else:
                    self._liste_yenile()
            QTimer.singleShot(0, f)
            return
        k, ad, g = self.b.katmanlar[i], o.text().strip()[:60], o.checkState() == Qt.Checked
        if g != k.gorunur or ad and ad != k.ad:
            def f():
                self.s.bitir()
                if self.b and i < len(self.b.katmanlar) and self.b.katmanlar[i].ad == k.ad:
                    self.adim(self.b.kat(i, ad=ad or k.ad, gorunur=g))
            QTimer.singleShot(0, f)  # liste sinyalin içinde yeniden kurulmaz
        elif not ad:
            QTimer.singleShot(0, self._liste_yenile)

    def _araya(self, k, b=None):
        """Katmanı seçilinin üstüne koyar."""
        b, i = b or self.b, self.s.i + 1
        k = P.uydur(b, k)._replace(grup=b.katmanlar[self.s.i].grup)
        self.adim(b._replace(katmanlar=(*b.katmanlar[:i], k, *b.katmanlar[i:])), i=i)

    def kat_ekle(self):
        adlar = {k.ad for k in self.b.katmanlar}
        self._araya(P.Kat(next(a for a in (f"Katman {n}" for n in range(len(adlar) + 1, 10 ** 6)) if a not in adlar), P.bos(self.b.en, self.b.boy)))

    def kat_cogalt(self):
        k = self.b.katmanlar[self.s.i]
        self._araya(k._replace(ad=f"{k.ad} kopya", kilit=False))

    def kat_tasi(self, yon):
        b, i = P.kat_tasi(self.b, self.s.i, yon)
        if b is not self.b:
            self.adim(b, i=i)

    def grupla(self):
        adlar = {g.ad for g in self.b.gruplar}
        b, i = P.grupla(self.b, self.s.i, next(a for a in (f"Grup {n}" for n in range(1, 10 ** 6)) if a not in adlar))
        self.adim(b, i=i)
        self.statusBar().showMessage("Başka bir katmanı gruba almak için onu oklarla grubun kenarına taşı. Grup satırına tıklamak katlar.", 9000)

    def grup_isi(self, f):
        """f(belge, grup no): seçili katmanın grubu üstünde iş; seçili katman aynı kalır."""
        k = self.b.katmanlar[self.s.i]
        n = sum(x.grup == k.grup for x in self.b.katmanlar[:self.s.i])
        b = f(self.b, k.grup)
        if b is not self.b:
            i = [j for j, x in enumerate(b.katmanlar) if x.grup == k.grup]
            self.adim(b, i=i[n] if i else self.s.i)

    def ornek_sor(self):
        yol = QFileDialog.getOpenFileName(self, "Örnek resim", self.klasor or "", f"Resimler ({' '.join('*' + u for u in RESIMLER)})")[0]
        if yol:
            self._dene("Açılamadı", lambda: self.ornek_ac(yol))

    def ornek_ac(self, yol):
        self.s.bitir()
        im = QImage(qresim(kaynak_oku(yol)))
        if max(im.width(), im.height()) > P.EN_COK:
            im = im.scaled(P.EN_COK, P.EN_COK, Qt.KeepAspectRatio, Qt.SmoothTransformation).convertToFormat(QImage.Format_RGBA8888)
        p = im.constBits()
        p.setsize(im.byteCount())
        a = np.frombuffer(p, np.uint8).reshape(im.height(), im.bytesPerLine() // 4, 4)[:, :im.width()].copy()
        self.adim(self.b._replace(ornek=P.Ornek(P.dondur(a))))

    def _ornek_yaz(self, **d):
        """Değer verilmezse örnek kalkar."""
        self.s.bitir()
        self.adim(self.b._replace(ornek=self.b.ornek._replace(**d) if d else None))

    def kat_birlestir(self):
        L, i = self.b.katmanlar, self.s.i
        if not i:
            self.statusBar().showMessage("Altında katman yok.", 6000)
        elif L[i].kilit or L[i - 1].kilit:
            self.statusBar().showMessage("Birleştirmek için iki katmanın da kilidini aç.", 6000)
        elif not (P.gorunur(self.b, L[i]) and P.gorunur(self.b, L[i - 1])):
            self.statusBar().showMessage("Birleştirmek için iki katman da görünür olmalı.", 6000)
        else:
            self.adim(P.katman_birlestir(self.b, i), i=i - 1)

    def kat_kilitle(self):
        self.s.bitir()
        self.adim(self.b.kat(self.s.i, kilit=not self.b.katmanlar[self.s.i].kilit))

    def kat_sil(self):
        L, i = self.b.katmanlar, self.s.i
        if L[i].kilit:
            self.statusBar().showMessage("Bu katman kilitli. Silmek için önce kilidini aç.", 6000)
        elif len(L) > 1:
            self.adim(self.b._replace(katmanlar=L[:i] + L[i + 1:]), i=max(i - 1, 0))
        else:
            self.statusBar().showMessage("Son katman silinmez.", 6000)

    # --- düzen ---

    def _duzenle(self, im):
        """Seçili katmana yeni piksellerini verir; bir şey değişmediyse adım eklenmez."""
        if self.s._boyanir() and not np.array_equal(im, self.im):
            self.adim(yay(self.b, self.s.i, im))

    def hepsini_sec(self):
        self.s._sec(np.ones((self.b.boy, self.b.en), bool))

    def tersini_sec(self):
        self.s._sec(np.ones((self.b.boy, self.b.en), bool) if self.b.secim is None else ~self.b.secim)

    def secileni_sil(self):
        m = self.b.secim if self.b.secim is not None else np.ones((self.b.boy, self.b.en), bool)
        self._duzenle(P.boya(self.im, m, (0, 0, 0, 0)))

    def secileni_doldur(self):
        m = self.b.secim if self.b.secim is not None else np.ones((self.b.boy, self.b.en), bool)
        self._duzenle(P.boya(self.im, m, P.renk(self.s.renkler[0])))

    def secileni_cevir(self, yatay):
        y = self.s._yuzen_al()
        if y and self.s._boyanir():
            t = np.s_[:, ::-1] if yatay else np.s_[::-1]
            y = y._replace(im=np.ascontiguousarray(y.im[t]), maske=np.ascontiguousarray(y.maske[t]))
            im, s = y.oturt()
            self.s.yuzdur(y, self.b.kat(self.s.i, im=im)._replace(secim=s if self.b.secim is not None else None))

    def secileni_dondur(self, yon):
        """90 derece; parça kendi ortasında döner."""
        y = self.s._yuzen_al() if self.b.secim is not None else P.kaldir(self.im, self.im[..., 3] > 0)
        if y and self.s._boyanir():
            h, w = y.maske.shape
            y = y._replace(im=np.ascontiguousarray(np.rot90(y.im, yon)), maske=np.ascontiguousarray(np.rot90(y.maske, yon)), x=y.x + (w - h) // 2, y=y.y + (h - w) // 2)
            im, s = y.oturt()
            self.s.yuzdur(y, self.b.kat(self.s.i, im=im)._replace(secim=s if self.b.secim is not None else None))

    def dis_cizgi(self):
        im = P.dis_cizgi(self.im, P.renk(self.s.renkler[0]))
        if self.b.secim is not None:
            im = np.where(self.b.secim[..., None], im, self.im)
        self._duzenle(im)

    def renk_degistir(self):
        a, y = self.s.renkler
        b = P.renk_degistir(self.b, a, y)
        if all(np.array_equal(x, y) for k, e in zip(b.katmanlar, self.b.katmanlar) for x, y in zip(P.tum(b, k), P.tum(self.b, e))):
            self.statusBar().showMessage(f"Çizimde {a} renginde piksel yok.", 6000)
        else:
            self.adim(b)

    def kopyala(self, kes=False):
        y = P.kaldir(self.im, self.b.secim)
        if not y or not y.im[..., 3].any():
            self.statusBar().showMessage("Kopyalanacak piksel yok.", 6000)
            return
        self.pano = y
        m = QMimeData()
        m.setImageData(qresim(y.im))
        m.setData("image/png", P.png(y.im))  # Windows'un kendi resim biçimi saydamlığı taşımaz
        QApplication.clipboard().setMimeData(m)
        if kes:
            self.secileni_sil()

    def yapistir(self):
        """Yeni katmana gelir; kopyalandığı yere, tuvale sığmıyorsa ya da dışarıdan geldiyse ortaya."""
        m, L = QApplication.clipboard().mimeData(), []
        if not (m.hasFormat("image/png") or m.hasImage()):
            self.statusBar().showMessage("Panoda resim yok.", 6000)
            return

        def f():
            if m.hasFormat("image/png"):
                L.append(P.resim_oku(bytes(m.data("image/png"))))
            else:
                t = QBuffer()
                t.open(QBuffer.WriteOnly)
                QImage(m.imageData()).save(t, "PNG")
                L.append(P.resim_oku(bytes(t.data())))
        if self._dene("Yapıştırılamadı", f):
            im, y = L[0], self.pano
            ayni = y and y.im.shape == im.shape and np.array_equal(y.im, im) and y.x < self.b.en and y.y < self.b.boy
            self._yuzen_koy(im, "Yapıştırılan", (y.x, y.y) if ayni else None)

    def yazi_ekle(self, x, y):
        d = YaziPenceresi(self, self.s.renkler, self.s.zemin)
        if d.exec_() == QDialog.Accepted:
            self._yuzen_koy(d.im, " ".join(d.metin.toPlainText().split())[:30], (x, y))

    def _yuzen_koy(self, im, ad, yer=None):
        h, w = im.shape[:2]
        x, y = yer or ((self.b.en - w) // 2, (self.b.boy - h) // 2)
        im = renklere_indir(im, self.b.palet) if self.b.sinirli else im
        parca = P.Yuzen(P.bos(self.b.en, self.b.boy), im, im[..., 3] > 0, x, y)
        a, s = parca.oturt()
        self._araya(P.Kat(ad, a), self.b._replace(secim=s if s.any() else None))
        self.s.yuzen = parca, self.b, self.s.i
        self._arac("tasi")

    # --- tuval ---

    def tuval_boyu(self):
        d = BoyPenceresi(self, "Tuval boyu", self.b.en, self.b.boy, "tuval")
        if d.exec_() == QDialog.Accepted and d.deger()[:2] != (self.b.en, self.b.boy):
            self.adim(P.tuval_boyu(self.b, *d.deger()))

    def olcekle(self):
        d = BoyPenceresi(self, "Çizimi ölçekle", self.b.en, self.b.boy, "olcek")
        if d.exec_() == QDialog.Accepted and d.deger()[:2] != (self.b.en, self.b.boy):
            self.adim(P.olcekle(self.b, *d.deger()[:2]))

    def kirp(self):
        k = P.kutusu(self.b.secim) if self.b.secim is not None else P.kutusu(P.dolu_alan(self.b))
        if k:
            self.adim(P.tuval_boyu(self.b, k[2] - k[0], k[3] - k[1], -k[0], -k[1]))

    # --- dosya ---

    def _baslat(self, b, ad, proje=None, degisti=False):
        self.kurtarma_sil()
        self.dur()
        self.ad, self.proje, self.anahtar, self.agir, self.kare_secim = ad, proje, "", [0] if b else [], (0, 0)
        self.aralik.setCurrentIndex(0)
        self._film_kur()
        self.kapali = set()  # grup numaraları her çizimde baştan başlar
        self.gecmis, self.sira = [(b, len(b.katmanlar) - 1)] if b else [], 0 if b else -1
        self.kayitli = None if degisti else b
        self.s.b = self.s.yuzen = None  # tuval yeniden sığsın
        self.s.yaz(b, len(b.katmanlar) - 1 if b else 0)
        if b and self.s.renkler[0] not in b.palet:
            self.s.renkler = [b.palet[0], b.palet[-1]] if b.palet else self.s.renkler
        self._yenile()

    def yeni(self, en=32, boy=32, palet="Tayf 32", beyaz=False):
        self._baslat(P.zeminli(en, boy, P.PALETLER[palet]) if beyaz else P.Belge(en, boy, (P.Kat("Katman 1", P.bos(en, boy)),), P.PALETLER[palet]), "Yeni çizim")

    def yeni_sor(self):
        d = BoyPenceresi(self, "Yeni çizim", 32, 32, "yeni")
        if d.exec_() == QDialog.Accepted and self.birakilabilir():
            self.yeni(*d.deger()[:2], d.palet.currentText(), d.zemin.currentIndex() == 0)

    @staticmethod
    def _fotograf_mi(yol):
        """Tuvalden büyük, hareketsiz resim."""
        try:
            with Image.open(yol) as im:
                return max(im.size) > P.EN_COK and getattr(im, "n_frames", 1) == 1
        except (OSError, ValueError, Image.DecompressionBombError):
            return False  # açarken nedeni yazılır

    def proje_yukle(self, yol):
        """.tpx projesini ya da bir resmi açar."""
        yol = Path(yol)
        if yol.suffix.lower() != ".tpx" and self._fotograf_mi(yol):
            self.foto_ac(yol)  # tuvale sığmaz: kaç piksele ineceği sorulur
            return
        if not self.birakilabilir():
            return

        def f():
            if yol.suffix.lower() == ".tpx":
                b, film = P.oku(yol), film_oku(yol)
                self._baslat(b, yol.name, str(yol))
                self._film_kur(*film)
            else:
                L, sureler = P.kareleri_oku(yol)
                palet = P.resimden_palet(np.concatenate(L[::max(1, len(L) // 16)])) or P.PALETLER["Tayf 32"]
                self._baslat(P.kareli(L, sureler, yol.stem[:60], palet), yol.name)
            self.klasor = str(yol.parent)
        self._dene("Açılamadı", f)

    def ac_sor(self):
        yol = QFileDialog.getOpenFileName(self, "Aç", self.klasor or "", f"Piksel çizimi ve resimler (*.tpx {' '.join('*' + u for u in RESIMLER)})")[0]
        if yol:
            self.proje_yukle(yol)

    def resim_ekle(self):
        yol = QFileDialog.getOpenFileName(self, "Resmi katman olarak ekle", self.klasor or "", f"Resimler ({' '.join('*' + u for u in RESIMLER)})")[0]
        if yol:
            self._dene("Eklenemedi", lambda: self._yuzen_koy(P.resim_oku(yol), Path(yol).stem[:60]))

    def dragEnterEvent(self, e):
        L = e.mimeData().urls()
        if len(L) == 1 and L[0].isLocalFile() and Path(L[0].toLocalFile()).suffix.lower() in (".tpx", *RESIMLER):
            e.acceptProposedAction()

    def dropEvent(self, e):
        self.proje_yukle(e.mimeData().urls()[0].toLocalFile())

    def _hedef_sor(self, baslik, uzanti, tur, uzantilar=None):
        ilk = Path(self.klasor or Path.home())
        yol = QFileDialog.getSaveFileName(self, baslik, str(dosya.bos_ad(ilk / f"{Path(self.ad).stem}{uzanti}")), tur)[0]
        if not yol:
            return None
        yol = Path(yol) if yol.lower().endswith(tuple(uzantilar or [uzanti])) else Path(yol + uzanti)
        self.klasor = str(yol.parent)
        return yol

    def kaydet(self, farkli=False):
        self.s.bitir()
        yol = Path(self.proje) if self.proje and not farkli else self._hedef_sor("Kaydet", ".tpx", "Piksel çizimi (*.tpx)")
        if not yol or not self._dene("Kaydedilemedi", lambda: dosya.bayt_yaz(yol, self._dosya_isi()())):
            return False
        self.ad, self.proje, self.kayitli, self.anahtar = yol.name, str(yol), self.b, ""
        self.kurtarma_sil()
        self._yenile()
        self.bildir(f"✓ Kaydedildi: {yol.name}", yol)
        return True

    proje_kaydet = kaydet  # öbür modüllerdeki adı

    def disa_aktar(self):
        self.s.bitir()
        self.dur()
        d = AktarPenceresi(self, self.b, self.kat_boyu, self.aralik.currentData())
        if d.exec_() != QDialog.Accepted:
            return
        self.kat_boyu, tur, etiket = d.kat.currentData(), d.secilen(), d.bolum.currentData()
        yol = self._hedef_sor("GIF olarak dışa aktar", ".gif", "GIF (*.gif)") if tur == "gif" else self._hedef_sor("WebP olarak dışa aktar", ".webp", "WebP (*.webp)") if tur == "webp" else self._hedef_sor("PNG olarak dışa aktar", ".png", "PNG (*.png)")
        if not yol:
            return
        if tur in ("gif", "webp", "apng"):
            self.gif_aktar(yol, self.kat_boyu, etiket)
        elif tur == "kareler":
            self.kareleri_aktar(yol, self.kat_boyu, etiket)
        else:
            self.aktar(yol, self.kat_boyu, d.ayri.isChecked())

    def gif_aktar(self, yol, kat=1, etiket=None):
        """Uzantısına göre hareketli GIF, WebP ya da PNG."""
        L = []

        def f():
            kareler = len(P.oynatma(self.b, etiket))
            if kareler * self.b.en * self.b.boy * kat * kat > 1_500_000_000:
                raise ValueError("Bu boyda hareketli resim belleğe sığmaz. Daha küçük bir kat seç.")
            QApplication.setOverrideCursor(Qt.WaitCursor)
            try:
                veri, azaldi = P.gif(self.b, etiket, kat) if yol.suffix.lower() == ".gif" else (P.hareketli(self.b, yol.suffix.lower(), etiket, kat), False)
            finally:
                QApplication.restoreOverrideCursor()
            dosya.bayt_yaz(yol, veri)
            L.append(azaldi)
        if self._dene("Dışa aktarılamadı", f):
            self.bildir(f"✓ Aktarıldı: {yol.name}" + (". GIF en çok 255 renk taşır, benzer renkler birleştirildi." if L[0] else ""), yol)

    def kareleri_aktar(self, yol, kat=1, etiket=None):
        kareler = range(etiket.ilk, etiket.son + 1) if etiket else range(len(self.b.kareler))
        self._pngler([(yol.with_name(f"{yol.stem}-{i:03d}.png"), P.kareye(self.b, j)) for i, j in enumerate(kareler, 1)], kat)

    def aktar(self, yol, kat=1, ayri=False):
        if ayri:
            self._pngler([(yol.with_name(f"{yol.stem}-{i + 1}.png"), self.b._replace(katmanlar=(k._replace(gorunur=True, grup=0, karisim="normal"),)))
                          for i, k in enumerate(self.b.katmanlar)], kat)
        else:
            self._pngler([(yol, self.b)], kat, False)

    def _pngler(self, isler, kat, denetle=True):
        """isler: (dosya, belge). denetle: var olan dosyaların üstüne sormadan yazmaz."""
        yazilan = []

        def f():
            var = next((y for y, _ in isler if y.exists()), None) if denetle else None
            if var:
                raise OSError(f"{var.name} zaten var. Başka bir ad ver.")
            for y, b in isler:
                dosya.bayt_yaz(y, P.png(P.birlestir(b), kat))
                yazilan.append(y)
        if self._dene("Dışa aktarılamadı", f):
            self.bildir(f"✓ Aktarıldı: {yazilan[0].name}" + (f" ve {len(yazilan) - 1} dosya daha" if len(yazilan) > 1 else ""), yazilan[0])

    def buyuk(self):
        """Çizimin, başka modüllerde bulanmasın diye büyütülmüş hâli."""
        kat = max(1, 1024 // max(self.b.en, self.b.boy))
        return qresim(P.birlestir(self.b).repeat(kat, 0).repeat(kat, 1)).convertToFormat(BICIM)

    def onizle(self):
        Onizleme(self, *self._onizlenen()).exec_()

    def _onizlenen(self):
        return self.ad, lambda _: self.buyuk()

    def gonder(self, hedef):
        self.s.bitir()
        self.resim_gonderildi.emit(hedef, self.buyuk(), Path(self.ad).stem)

    def resim_yaz(self, yol, im):
        if not im.save(yol, "PNG"):
            raise OSError("Resim yazılamadı.")

    def ozet(self):
        if not self.b:
            return None
        d = self.kaydedilmemis()
        return {"ad": self.ad, "uyari": d, "durum": "Kaydedilmedi" if d else "Kaydedildi" if self.proje else "Değişiklik yok"}

    def birakilabilir(self):
        """Kaydedilmemiş değişiklik varsa sorar; devam edilebilirse True."""
        self.s.bitir()
        if not self.kaydedilmemis():
            return True
        k = QMessageBox(QMessageBox.Question, self.AD, "Çizimdeki değişiklikler kaydedilmedi.", parent=self)
        kaydet = k.addButton("Kaydet", QMessageBox.AcceptRole)
        at = k.addButton("Kaydetme", QMessageBox.DestructiveRole)
        k.addButton("Vazgeç", QMessageBox.RejectRole)
        k.exec_()
        return self.kaydet() if k.clickedButton() is kaydet else k.clickedButton() is at

    def belge_birak(self):
        self._baslat(None, "Yeni çizim")

    def kurtarma_yaz(self):
        """Kaydedilmemiş işi arka planda ayrı dosyaya yazar; program çökerse açılışta geri gelir."""
        b = self.b
        if self.kurtar_isci and self.kaydedilmemis() and b is not self.kurtarilan:
            self.kurtarilan = b
            is_ = self._dosya_isi()
            self.kurtar_isci.ekle("", lambda: dosya.bayt_yaz(self.kurtarma, is_()))

    def kurtar(self):
        """Ara kaydı kaydedilmemiş iş olarak açar."""
        b, film = P.oku(self.kurtarma), film_oku(self.kurtarma)
        self._baslat(b, "Kurtarılan çizim", degisti=True)
        self._film_kur(*film)
        self.kurtarma_yaz()

    def egitim(self):
        from egitim import piksel_egitimi
        piksel_egitimi(self)
