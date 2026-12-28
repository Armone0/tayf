# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Mergen'in animasyon bölümü: alttaki kare şeridi, oynatma, soğan zarı. Hesabı piksel.py'dedir."""
import numpy as np
from PyQt5.QtCore import QElapsedTimer, QPoint, QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QImage, QPainter, QPen
from PyQt5.QtWidgets import (QComboBox, QDialog, QDockWidget, QFormLayout, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QMenu, QScrollArea,
                             QSizePolicy, QSpinBox, QToolButton, QVBoxLayout, QWidget)

import gecis
import piksel as P
import tema
from katman import _dugmeler
from parcalar import VURGU, YerliMenu

ONCE, SONRA = (214, 70, 60), (60, 120, 220)  # soğan zarında önceki ve sonraki karelerin rengi
ETIKET_RENK = ("#c4483f", "#3f7fbf", "#35a66f", "#b83b7e", "#a0703f", "#6b5fb0")
CAL_BELLEK = 200_000_000


def _qresim(a):
    a = np.ascontiguousarray(a)
    return QImage(a.data, a.shape[1], a.shape[0], a.shape[1] * 4, QImage.Format_RGBA8888).copy()


def _gorunen(b, j):
    """Karenin görünüşünü belirleyen her şey. Resimleri kendisi tuttuğu için kimlikleri başkasına geçmez."""
    return tuple((im, (k.opaklik, k.karisim)) for k in b.katmanlar if P.gorunur(b, k) and k.opaklik > 0 for im in (k.im if j == b.kare else k.imler[j],))


class Ambar:
    """Kare resimleri; aynı görünen kareler bir kez hesaplanır. En eski kullanılan önce atılır."""

    def __init__(self, en_cok, yap):
        self.en_cok, self.yap, self.d, self.bayt = en_cok, yap, {}, 0

    def al(self, b, j, *ek):
        g = _gorunen(b, j)
        k = (b.en, b.boy, *((id(im), o) for im, o in g), *ek)
        x = self.d.pop(k, None)
        if not x:
            im = self.yap(b, j, *ek)
            x = g, im
            self.bayt += im.byteCount()
        self.d[k] = x
        while self.bayt > self.en_cok and len(self.d) > 1:
            self.bayt -= self.d.pop(next(iter(self.d)))[1].byteCount()
        return x[1]


def kare_resmi(b, j):
    return _qresim(P.birlestir(P.kareye(b, j)))


def _kucuk(b, j, boy):
    """Şeritteki küçük resim: önce seyreltilir ki büyük tuvalde de beklenmesin."""
    b = P.kareye(b, j)
    a = max(1, max(b.en, b.boy) // (boy * 2))
    if a > 1:
        L = tuple(k._replace(im=k.im[::a, ::a]) for k in b.katmanlar)
        b = b._replace(katmanlar=L, en=L[0].im.shape[1], boy=L[0].im.shape[0])
    im = _qresim(P.birlestir(b))
    o = boy / max(b.en, b.boy)
    return im.scaled(max(1, round(b.en * o)), max(1, round(b.boy * o)), Qt.IgnoreAspectRatio, Qt.SmoothTransformation if o < 1 else Qt.FastTransformation)


def _zar(b, j, renk):
    """Kare, kendi çizgileri seçilecek kadar tek renge boyanmış."""
    b = P.kareye(b, j)
    a = P.birlestir(b._replace(katmanlar=tuple(k for k in b.katmanlar if not P.duz_zemin(k))))  # düz zemin boyanıp öbür kareyi örtmesin
    a[..., :3] = (a[..., :3].astype(np.uint16) * 2 + np.array(renk, np.uint16) * 3) // 5
    return _qresim(a)


class KareSeridi(QWidget):
    """Karelerin küçük resimleri. Sürükleyince sıra, Shift ile tıklayınca seçim değişir."""
    secildi = pyqtSignal(int, bool)     # kare, Shift
    tasindi = pyqtSignal(int)           # seçilenler hangi karenin önüne
    menu = pyqtSignal(QPoint)
    cift = pyqtSignal()
    etiket = pyqtSignal(int, bool)      # etiketin sırası, sağ tuş mu
    boylandi = pyqtSignal(int)
    EN, RESIM, UST = 52, 42, 16

    def __init__(self):
        super().__init__()
        self.b, self.secim, self.calan = None, (0, 0), None
        self.basili = self.hedef = None
        self.zemin = None
        self.kucukler = Ambar(24_000_000, _kucuk)
        self.bagli = ()  # seçili katmanda açık kareye bağlı olanlar
        self.setAccessibleName("Kareler")
        self.setFocusPolicy(Qt.NoFocus)
        self.setFixedHeight(self.UST + self.RESIM + 24)

    def yaz(self, b, secim):
        self.b, self.secim = b, secim
        self.setFixedWidth((len(b.kareler) if b else 0) * self.EN + 4)
        self.boylandi.emit(self.width())
        self.update()

    def yeri(self, i):
        return QRectF(2 + i * self.EN, self.UST, self.EN, self.height() - self.UST)

    def _kare(self, x):
        return min(max(int((x - 2) // self.EN), 0), len(self.b.kareler) - 1)

    def _etiket(self, pos):
        """Etiketler üst satırda; iç içe olanlarda kısası üstte çizilir ve tıklanır."""
        if pos.y() >= self.UST:
            return None
        i = (pos.x() - 2) / self.EN
        L = [(e.son - e.ilk, k) for k, e in enumerate(self.b.etiketler) if e.ilk <= i < e.son + 1]
        return min(L)[1] if L else None

    def paintEvent(self, e):
        if not self.b:
            return
        c, d = QPainter(self), self.devicePixelRatioF()
        yazi = self.font()
        yazi.setPixelSize(11)
        c.setFont(yazi)
        for k in sorted(range(len(self.b.etiketler)), key=lambda k: self.b.etiketler[k].ilk - self.b.etiketler[k].son):
            x = self.b.etiketler[k]
            r = QRectF(3 + x.ilk * self.EN, 1, (x.son - x.ilk + 1) * self.EN - 2, self.UST - 3)
            c.fillRect(r, QColor(ETIKET_RENK[k % len(ETIKET_RENK)]))
            c.setPen(QColor("#ffffff"))
            c.drawText(r.adjusted(5, 0, -3, 0), Qt.AlignVCenter | Qt.AlignLeft, c.fontMetrics().elidedText(x.ad, Qt.ElideRight, int(r.width()) - 8))
        ayni = len(set(self.b.kareler)) == 1
        acik = self.b.kare if self.calan is None else self.calan
        for i in range(self._kare(e.rect().left()), self._kare(e.rect().right()) + 1):
            r = self.yeri(i)
            if self.secim[0] <= i <= self.secim[1]:
                c.fillRect(r.adjusted(1, 0, -1, 0), QColor(tema.SECILI))
            q = self.kucukler.al(self.b, i, round(self.RESIM * d))
            w, h = q.width() / d, q.height() / d
            k = QRectF(round(r.center().x() - w / 2), round(r.y() + 3 + (self.RESIM - h) / 2), w, h)
            if self.zemin:
                c.fillRect(k, self.zemin)
            c.drawImage(k, q)
            c.setPen(QColor(tema.VURGU if i == acik else tema.YAZI2))
            c.drawText(QRectF(r.x(), r.bottom() - 19, r.width(), 16), Qt.AlignCenter, str(i + 1) if ayni else f"{i + 1} · {self.b.kareler[i]}")
            if i in self.bagli:
                c.fillRect(QRectF(r.center().x() - 12, r.bottom() - 4, 24, 2), VURGU)
            if i == acik:
                c.setPen(QPen(VURGU, 1.5))
                c.drawRect(r.adjusted(1.5, 1, -1.5, -1))
        if self.hedef is not None:
            c.fillRect(QRectF(self.hedef * self.EN + 0.5, self.UST, 3, self.height() - self.UST), VURGU)

    def mousePressEvent(self, e):
        if not self.b:
            return
        k = self._etiket(e.localPos())
        if k is not None:
            self.etiket.emit(k, e.button() == Qt.RightButton)
            return
        i = self._kare(e.localPos().x())
        icinde = self.secim[0] <= i <= self.secim[1]
        if e.button() == Qt.RightButton:
            if not icinde:
                self.secildi.emit(i, False)
            self.menu.emit(e.globalPos())
        elif e.button() == Qt.LeftButton:
            shift = bool(e.modifiers() & Qt.ShiftModifier)
            self.basili = e.localPos().x(), i, icinde and not shift and self.secim[0] < self.secim[1]
            if not self.basili[2]:  # seçilenler sürüklenebilsin: içine basınca seçim bırakınca değişir
                self.secildi.emit(i, shift)

    def mouseMoveEvent(self, e):
        x = e.localPos().x()
        if self.basili and self.b and (self.hedef is not None or abs(x - self.basili[0]) > 8):
            self.hedef = min(max(round((x - 2) / self.EN), 0), len(self.b.kareler))
            self.update()

    def mouseReleaseEvent(self, e):
        basili, hedef, self.basili, self.hedef = self.basili, self.hedef, None, None
        if hedef is not None:
            self.tasindi.emit(hedef)
        elif basili and basili[2]:
            self.secildi.emit(basili[1], False)
        self.update()

    def mouseDoubleClickEvent(self, e):
        if self.b and e.button() == Qt.LeftButton and self._etiket(e.localPos()) is None:
            self.cift.emit()


class _Alan(QScrollArea):
    """Tekerlek şeridi yana kaydırır."""

    def wheelEvent(self, e):
        c = self.horizontalScrollBar()
        d = e.angleDelta().y() or e.angleDelta().x()
        gecis.kaydir(c, -d, abs(d) < 60)


class EtiketPenceresi(QDialog):
    def __init__(self, ebeveyn, e, n):
        super().__init__(ebeveyn)
        self.setWindowTitle("Etiket")
        f = QFormLayout(self)
        self.ad, self.ilk, self.son, self.yon = QLineEdit(e.ad), QSpinBox(), QSpinBox(), QComboBox()
        self.ad.setMaxLength(60)
        self.ad.setPlaceholderText("yürüme, zıplama...")
        for k, v in ((self.ilk, e.ilk), (self.son, e.son)):
            k.setRange(1, n)
            k.setValue(v + 1)
        for k, ad in P.YONLER.items():
            self.yon.addItem(ad, k)
        self.yon.setCurrentIndex(self.yon.findData(e.yon))
        f.addRow("Ad", self.ad)
        f.addRow("İlk kare", self.ilk)
        f.addRow("Son kare", self.son)
        f.addRow("Oynatma", self.yon)
        f.addRow(_dugmeler(self))

    def deger(self):
        a, z = sorted((self.ilk.value() - 1, self.son.value() - 1))
        return P.Etiket(self.ad.text().strip() or "Etiket", a, z, self.yon.currentData())


class Kareler:
    """Pencerenin animasyon yarısı: PikselPenceresi bundan da türer."""

    def _kare_kur(self):
        """Tuvalin altındaki şerit: solda oynatma, yanında kareler, son karenin yanında kare düğmeleri."""
        self.kare_secim, self.calan, self.cal_sira, self.cal_yer = (0, 0), None, [], 0
        self.cal_saat, self.cal_sure = QElapsedTimer(), 0
        self.cal_zaman = QTimer(self, singleShot=True, timerType=Qt.PreciseTimer, timeout=self._sonraki_an)
        self.cal_ambar = Ambar(CAL_BELLEK, kare_resmi)
        self.s.kare_adimi.connect(self.kare_adimi)
        self.s.oynat.connect(self.oynat)
        self.s.dur.connect(self.dur)
        kap = self.kare_kap = QWidget(objectName="kareler")
        kap.setAttribute(Qt.WA_StyledBackground)
        d = QHBoxLayout(kap)
        d.setContentsMargins(10, 4, 10, 4)
        d.setSpacing(8)

        def dugme(simge, ipucu, f, yazi=""):
            b = QToolButton(text=yazi, objectName="anahtar" if yazi else "")
            if simge:
                b.setIcon(tema.simge(simge))
                b.setToolButtonStyle(Qt.ToolButtonTextBesideIcon if yazi else Qt.ToolButtonIconOnly)
            b.setIconSize(QSize(18, 18))
            b.setToolTip(ipucu)
            b.setAccessibleName(ipucu.split("\n")[0])
            b.setFocusPolicy(Qt.TabFocus)
            b.clicked.connect(lambda _: f())
            return b
        sol = QVBoxLayout()
        sol.setSpacing(4)
        s = QHBoxLayout()
        s.setSpacing(6)
        self.cal_d = dugme("cal", "Oynat ya da durdur (Enter)", self.oynat)
        s.addWidget(self.cal_d)
        s.addWidget(QLabel("FPS", objectName="ad"))
        self.fps = QSpinBox(minimum=0, maximum=60, specialValueText="Karışık")
        self.fps.setButtonSymbols(QSpinBox.NoButtons)
        self.fps.setAlignment(Qt.AlignCenter)
        self.fps.setFixedWidth(62)
        self.fps.setKeyboardTracking(False)
        self.fps.setAccessibleName("Saniyedeki kare sayısı")
        self.fps.setToolTip("Saniyede kaç kare. Bütün karelerin süresini değiştirir;\ntek bir kareninki için o kareye çift tıkla.")
        self.fps.valueChanged.connect(self._fps)
        s.addWidget(self.fps)
        s.addStretch(1)
        sol.addLayout(s)
        s = QHBoxLayout()
        s.setSpacing(6)
        self.sogan_d = QToolButton(text="Önceki ve sonraki kare", checkable=True, objectName="anahtar")
        self.sogan_d.setFocusPolicy(Qt.TabFocus)
        self.sogan_d.setToolTip("Çizerken önceki kareleri kırmızı, sonrakileri mavi ve soluk gösterir (F3)\nKaç kare görüneceği Kareler menüsünde")
        self.sogan_d.toggled.connect(self._sogan)
        s.addWidget(self.sogan_d)
        self.aralik = QComboBox()
        self.aralik.setAccessibleName("Oynatılacak bölüm")
        self.aralik.setToolTip("Hangi etiket oynasın")
        self.aralik.setFixedWidth(104)
        self.aralik.activated.connect(self._aralik_degisti)
        s.addWidget(self.aralik)
        s.addStretch(1)
        sol.addLayout(s)
        d.addLayout(sol)
        self.serit = KareSeridi()
        self.serit.zemin = self.s.zemin
        self.serit.secildi.connect(self._kare_tikla)
        self.serit.tasindi.connect(self.kare_tasi)
        self.serit.cift.connect(self.kare_sure_sor)
        self.serit.menu.connect(lambda p: self.kare_menu.exec_(p))
        self.serit.etiket.connect(self._etiket_tikla)
        self.kare_alan = a = _Alan()
        a.setFrameShape(QScrollArea.NoFrame)
        a.setFocusPolicy(Qt.NoFocus)
        a.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        a.setWidget(self.serit)
        a.setFixedHeight(self.serit.height() + 12)
        a.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.serit.boylandi.connect(a.setMaximumWidth)
        d.addWidget(a, 1000)  # kare az iken düğmeler son karenin yanında durur
        self.yeni_d = b = dugme("yeni", "Yeni kare (Alt+N)\nSeçili karenin kopyası olur; üstünde küçük bir değişiklik yap.\nBomboş kare yandaki okta (Alt+B)", self.kare_ekle, "Yeni kare")
        b.setPopupMode(QToolButton.MenuButtonPopup)
        m = YerliMenu(b, "ust")
        m.addAction("Boş kare\tAlt+B", lambda: self.kare_ekle(False))
        b.setMenu(m)
        d.addWidget(b)
        d.addWidget(dugme("sil", "Seçili kareleri sil (Alt+Delete)", self.kare_sil))
        d.addStretch(1)
        dok = self.kare_dok = QDockWidget("Kareler", self)
        dok.setTitleBarWidget(QWidget())
        dok.setWidget(kap)
        self.setCorner(Qt.BottomLeftCorner, Qt.LeftDockWidgetArea)
        self.setCorner(Qt.BottomRightCorner, Qt.RightDockWidgetArea)
        self.addDockWidget(Qt.BottomDockWidgetArea, dok)

    def _kare_menusu(self, cubuk):
        E = self._eylem
        m = self.kare_menu = cubuk.addMenu("Ka&reler")
        E(m, "Oynat ya da durdur\tEnter", self.oynat)
        E(m, "Önceki kare\tSol ok", lambda: self.kare_adimi(-1))
        E(m, "Sonraki kare\tSağ ok", lambda: self.kare_adimi(1))
        m.addSeparator()
        E(m, "Yeni kare, seçilinin kopyası", self.kare_ekle, "Alt+N")
        E(m, "Boş kare", lambda: self.kare_ekle(False), "Alt+B")
        self.e_kare_sil = E(m, "Seçili kareleri sil", self.kare_sil, "Alt+Delete")
        self.e_kare_ters = E(m, "Seçili karelerin sırasını ters çevir", self.kare_ters)
        E(m, "Kare süresi...", self.kare_sure_sor)
        E(m, "Hazır hareketler...", self.hareket_sor)
        m.addSeparator()
        self.e_bagla = E(m, "Seçili kareleri bu katmanda bağla", self.kare_bagla)
        self.e_bagla.setToolTip("Hepsi açık karedeki resmi alır; sonra birine çizmek hepsini değiştirir")
        self.e_coz = E(m, "Karelerin bağını çöz", lambda: self.kare_bagla(False))
        m.addSeparator()
        E(m, "Seçili karelere etiket ver...", self.etiket_ekle, "F2")
        self.etiket_menu = m.addMenu("Etiketler")
        m.addSeparator()
        self.e_sogan = E(m, "Önceki ve sonraki kare", lambda v: self.sogan_d.setChecked(v), "F3", True)
        g = m.addMenu("Kaç kare görünsün")
        self.e_zar = {}
        for ad, k in (("1 önceki", (1, 0)), ("1 önceki, 1 sonraki", (1, 1)), ("2 önceki, 1 sonraki", (2, 1)), ("3 önceki, 3 sonraki", (3, 3))):
            e = self.e_zar[k] = E(g, ad, lambda _, k=k: self._zar_sayisi(k), None, True)
            e.setChecked(k == self.s.zar_sayisi)

    # --- kareler ---

    def _kare_yenile(self):
        b = self.b
        n = len(b.kareler) if b else 1
        i = b.kare if b else 0
        if not self.kare_secim[0] <= i <= self.kare_secim[1] or self.kare_secim[1] >= n:
            self.kare_secim = i, i
        self.kare_kap.setEnabled(bool(b))
        self._bag_yenile()
        self.serit.yaz(b, self.kare_secim)
        self.fps.blockSignals(True)
        ayni = b and len(set(b.kareler)) == 1
        if not (ayni and self.fps.value() and round(1000 / self.fps.value()) == b.kareler[0]):  # 60 da 59 da 17 ms'dir: yazılan sayı değişmesin
            self.fps.setValue(round(1000 / b.kareler[0]) if ayni else 0)
        self.fps.blockSignals(False)
        self.fps.setSpecialValueText("Karışık" if b else " ")
        self.e_kare_sil.setEnabled(n > 1)
        self.e_kare_ters.setEnabled(self.kare_secim[0] < self.kare_secim[1])
        etiketler = b.etiketler if b else ()
        if [self.aralik.itemData(k) for k in range(1, self.aralik.count())] != list(etiketler) or not self.aralik.count():
            eski = self.aralik.currentIndex() if len(etiketler) == self.aralik.count() - 1 else 0
            self.aralik.clear()
            self.aralik.addItem("Hepsi")
            for e in etiketler:
                self.aralik.addItem(e.ad, e)
            self.aralik.setCurrentIndex(max(eski, 0))
            self.etiket_menu.clear()
            for k, e in enumerate(etiketler):
                self.etiket_menu.addAction(f"{e.ad}: {e.ilk + 1}-{e.son + 1}...", lambda k=k: self.etiket_duzenle(k))
        self.aralik.setVisible(bool(etiketler))
        self.etiket_menu.setEnabled(bool(etiketler))
        self._kare_goster(i)

    def _bag_yenile(self):
        b = self.b
        bag = b.katmanlar[self.s.i].bag if b else ()
        self.serit.bagli = tuple(j for j, n in enumerate(bag) if n and n == bag[b.kare])
        self.e_bagla.setEnabled(self.kare_secim[0] < self.kare_secim[1])
        self.e_coz.setEnabled(any(bag[self.kare_secim[0]:self.kare_secim[1] + 1]))
        self.serit.update()

    def kare_bagla(self, bagla=True):
        """Seçili kareler bu katmanda aynı resmi paylaşır."""
        secim, i = self.kare_secim, self.s.i
        self._kare_isi(lambda b: (P.kare_bagla if bagla else P.kare_coz)(b, i, *secim), lambda _: secim)

    def _kare_goster(self, i):
        self.kare_alan.ensureVisible(round(self.serit.yeri(i).center().x()), 0, KareSeridi.EN, 0)

    def kare_git(self, j, genislet=False):
        """j. kareyi açar. Geçmişe adım yazılmaz; geri alma çizimi geri alır, gezinmeyi değil."""
        self.dur()
        if not self.b:
            return
        a, z = self.kare_secim
        self.s.bitir()
        self.s.vazgec()
        b = P.kareye(self.b, min(max(j, 0), len(self.b.kareler) - 1))
        self.kare_secim = (min(a, b.kare), max(z, b.kare)) if genislet else (b.kare, b.kare)
        self._belge_yerine(b)

    def _kare_tikla(self, i, shift):
        if shift:
            self.dur()
            a = self.b.kare
            self.kare_secim = min(a, i), max(a, i)  # açık kare seçimin bir ucunda kalır
            self._kare_yenile()
        else:
            self.kare_git(i)

    def kare_adimi(self, yon):
        """Sondan başa, baştan sona döner."""
        if self.b:
            self.kare_git(((self.b.kare if self.calan is None else self.calan) + yon) % len(self.b.kareler))

    def _kare_isi(self, f, secim=None, anahtar=""):
        """f(belge) yeni belge verir; sığmazsa ya da olmazsa nedeni durum çubuğunda yazar."""
        self.dur()
        self.s.bitir()
        self.s.vazgec()
        try:
            b = f(self.b)
        except ValueError as e:
            self.statusBar().showMessage(str(e), 8000)
            return
        if b is not self.b:
            self.kare_secim = secim(b) if secim else (b.kare, b.kare)
            self.adim(b, anahtar)

    def kare_ekle(self, kopya=True):
        a, z = self.kare_secim
        self._kare_isi(lambda b: P.kare_ekle(b, a, z, kopya), lambda b: (b.kare, b.kare + (z - a if kopya else 0)))

    def kare_sil(self):
        self._kare_isi(lambda b: P.kare_sil(b, *self.kare_secim))

    def kare_tasi(self, hedef):
        a, z = self.kare_secim
        y = hedef if hedef <= a else hedef - (z - a + 1)
        self._kare_isi(lambda b: P.kare_tasi(b, a, z, hedef), lambda b: (y, y + z - a))

    def kare_ters(self):
        a, z = self.kare_secim
        n = len(self.b.kareler)
        self._kare_isi(lambda b: P.kare_sirala(b, [*range(a), *range(z, a - 1, -1), *range(z + 1, n)]), lambda _: (a, z))

    def kare_sure_sor(self):
        a, z = self.kare_secim
        ms, tamam = QInputDialog.getInt(self, "Kare süresi", f"{a + 1}. kare" + (f" ile {z + 1}. kare arası" if z > a else "") + " kaç milisaniye görünsün?\n1000 milisaniye bir saniyedir.",
                                        self.b.kareler[self.b.kare], 10, 60000, 10)
        if tamam:
            self._kare_isi(lambda b: P.kare_sure(b, a, z, ms), lambda _: (a, z))

    def _fps(self, v):
        if v and self.b:
            secim = self.kare_secim
            self._kare_isi(lambda b: P.kare_sure(b, 0, len(b.kareler) - 1, round(1000 / v)), lambda _: secim, "fps")
        else:
            self._kare_yenile()

    # --- etiketler ---

    def _etiket_sor(self, e):
        d = EtiketPenceresi(self, e, len(self.b.kareler))
        return d.deger() if d.exec_() == QDialog.Accepted else None

    def etiket_ekle(self):
        e, secim = self._etiket_sor(P.Etiket("", *self.kare_secim)), self.kare_secim
        if e:
            self._kare_isi(lambda b: b._replace(etiketler=(*b.etiketler, e)), lambda _: secim)

    def etiket_duzenle(self, k):
        e, secim = self._etiket_sor(self.b.etiketler[k]), self.kare_secim
        if e:
            self._kare_isi(lambda b: b._replace(etiketler=(*b.etiketler[:k], e, *b.etiketler[k + 1:])), lambda _: secim)

    def etiket_sil(self, k):
        secim = self.kare_secim
        self._kare_isi(lambda b: b._replace(etiketler=b.etiketler[:k] + b.etiketler[k + 1:]), lambda _: secim)

    def _etiket_tikla(self, k, sag):
        """Sol tık bölümü seçer: oynatma yalnız onu döndürür."""
        if sag:
            m = QMenu(self)
            m.addAction("Etiketi düzenle...", lambda: self.etiket_duzenle(k))
            m.addAction("Etiketi sil", lambda: self.etiket_sil(k))
            m.exec_(self.cursor().pos())
            return
        e = self.b.etiketler[k]
        self.aralik.setCurrentIndex(k + 1)
        self.kare_git(e.ilk)
        self.kare_secim = e.ilk, e.son
        self._kare_yenile()

    def _aralik_degisti(self, _):
        if self.calan is not None:
            self.dur()
            self.oynat()

    # --- oynatma ---

    def oynat(self):
        if self.calan is not None:
            self.dur()
            return
        if not self.b:
            return
        self.s.bitir()
        self.s.vazgec()
        self.cal_sira = P.oynatma(self.b, self.aralik.currentData())
        if len(self.cal_sira) < 2:
            self.statusBar().showMessage("Oynatmak için en az iki kare gerek. Alt+N yeni kare ekler.", 6000)
            return
        self.cal_yer = self.cal_sira.index(self.b.kare) if self.b.kare in self.cal_sira else 0
        self.cal_d.setIcon(tema.simge("duraklat"))
        self.cal_saat.start()
        self.cal_sure = 0
        self._ani_goster()

    def _ani_goster(self):
        self.calan = self.serit.calan = self.cal_sira[self.cal_yer]
        self.s.oynayan = self.cal_ambar.al(self.b, self.calan)
        self.s.update()
        self.kucuk.update()
        self.serit.update()
        self._kare_goster(self.calan)
        self.cal_sure += self.b.kareler[self.calan]
        kalan = self.cal_sure - self.cal_saat.elapsed()
        if kalan < -500:  # bilgisayar yetişemedi ya da uyudu: arayı kapatmaya çalışma
            self.cal_sure, kalan = self.cal_saat.elapsed(), 0
        self.cal_zaman.start(max(0, kalan))

    def _sonraki_an(self):
        if self.calan is not None:
            self.cal_yer = (self.cal_yer + 1) % len(self.cal_sira)
            self._ani_goster()

    def dur(self):
        """Durduğu kare açık kalır."""
        if self.calan is None:
            return
        j, self.calan, self.serit.calan, self.s.oynayan = self.calan, None, None, None
        self.cal_zaman.stop()
        self.cal_d.setIcon(tema.simge("cal"))
        if self.b:
            self.kare_secim = j, j
            self._belge_yerine(P.kareye(self.b, j))

    # --- soğan zarı ---

    def _sogan(self, v):
        self.e_sogan.setChecked(v)
        self.s.sogan = v
        self.s.update()

    def _zar_sayisi(self, k):
        for x, e in self.e_zar.items():
            e.setChecked(x == k)
        self.s.zar_sayisi = k
        self.sogan_d.setChecked(True)
        self.s.update()
