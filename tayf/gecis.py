# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Pencere geçişleri: Windows'ta koyu başlık çubuğu, titremeden pencere değiştirme ve modül animasyonu."""
import atexit
import ctypes
import math
import sys
from contextlib import contextmanager

from PyQt5.QtCore import QEasingCurve, QElapsedTimer, QEvent, QObject, QPoint, QPointF, QRect, QRectF, QSize, Qt, QTimer, QVariantAnimation
from PyQt5.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QRegion
from PyQt5.QtWidgets import QAbstractButton, QAbstractScrollArea, QApplication, QCheckBox, QComboBox, QListView, QMenu, QMenuBar, QPushButton, QRadioButton, QScrollBar, QStyle, QStyledItemDelegate, QToolButton, QWidget

import kutucek
import tema

SURE = 260  # ms
ANIMASYON = None  # Ayarlar'daki seçim; None Windows'a uyar
# DwmSetWindowAttribute numaraları
ANIMASYONSUZ, GIZLI, KOYU, BASLIK_RENGI, BASLIK_YAZISI = 3, 13, 20, 35, 36


def _windows():
    return sys.platform == "win32" and QApplication.platformName() == "windows"


def _dwm(p, nitelik, deger):
    """Eski Windows bilmediği niteliği yalnız geri çevirir; pencere eskisi gibi kalır."""
    v = ctypes.c_int(deger)
    ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(int(p.winId())), nitelik, ctypes.byref(v), ctypes.sizeof(v))


def yumusat(m):
    """Menünün köşeleri yuvarlak görünsün: pencerenin kendi zemini ve köşeli gölgesi kalkar. Menü ilk açılmadan çağrılır."""
    if not m.testAttribute(Qt.WA_TranslucentBackground):
        m.setWindowFlags(m.windowFlags() | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        m.setAttribute(Qt.WA_TranslucentBackground)


def menuyu_sigdir(m):
    """Pencerenin altından taşan menüyü düğmesinin üstüne, sağ tık menüsünü pencerenin içine alır."""
    d = getattr(m, "dugme", None) or (m.parentWidget() if isinstance(m.parentWidget(), QAbstractButton) else None)
    p = (d or m.parentWidget()) and (d or m.parentWidget()).window()
    if hasattr(m, "yon") or not p or p is m or any(isinstance(w, (QMenu, QMenuBar)) for w in m.menuAction().associatedWidgets()):
        return
    k, tasan = p.geometry(), m.geometry().bottom() - p.geometry().bottom()
    if tasan <= 0:
        return
    if d:
        ust = d.mapToGlobal(QPoint(0, 0)).y() - m.height() - 4
        if ust >= k.top():
            m.move(m.x(), ust)
    elif m.height() <= k.height():
        m.move(m.x(), m.y() - tasan)


class ListeCizer(QStyledItemDelegate):
    """Açılır listenin satırları menününki gibi: yuvarlak vurgu, seçili olanda tik."""

    def sizeHint(self, o, i):
        if i.data(Qt.AccessibleDescriptionRole) == "separator":
            return QSize(20, 9)
        b = super().sizeHint(o, i)
        return QSize(b.width() + 40, max(27, b.height() + 6))

    def paint(self, c, o, i):
        r = QRectF(o.rect)
        c.save()
        c.setRenderHint(QPainter.Antialiasing)
        if i.data(Qt.AccessibleDescriptionRole) == "separator":
            c.fillRect(QRectF(r.x() + 8, r.center().y(), r.width() - 16, 1), QColor(tema.CIZGI))
            c.restore()
            return
        acik = bool(i.flags() & Qt.ItemIsEnabled)
        if acik and o.state & (QStyle.State_Selected | QStyle.State_MouseOver):
            c.setPen(Qt.NoPen)
            c.setBrush(QColor(tema.SECILI))
            c.drawRoundedRect(r.adjusted(1, 1, -1, -1), 6, 6)
        secili, x = i.row() == self.parent().currentIndex(), r.x() + 26
        if secili:
            tema.simge("tik", tema.VURGU).paint(c, QRect(round(r.x()) + 7, round(r.center().y()) - 6, 13, 13))
        s = i.data(Qt.DecorationRole)
        if isinstance(s, QIcon) and not s.isNull():
            b = o.decorationSize
            s.paint(c, QRect(round(x), round(r.center().y() - b.height() / 2), b.width(), b.height()))
            x += b.width() + 6
        f = i.data(Qt.FontRole)
        c.setFont(QFont(f) if f else o.font)
        c.setPen(QColor(tema.VURGU if secili else tema.YAZI if acik else tema.KAPALI))
        c.drawText(QRectF(x, r.y(), r.right() - x - 8, r.height()), int(Qt.AlignLeft | Qt.AlignVCenter),
                   c.fontMetrics().elidedText(str(i.data(Qt.DisplayRole) or ""), Qt.ElideRight, int(r.right() - x - 8)))
        c.restore()


class ListeZemini(QObject):
    """Açılır listenin kutusunu menününki gibi boyar; Qt kendi kutusunu saydam pencerede boyamıyor."""

    def __init__(self, kap, kutu):
        super().__init__(kap)
        self.kutu = kutu

    def eventFilter(self, o, e):
        if e.type() == QEvent.Show:
            _listeyi_yerlestir(o, self.kutu)
            belir(o)
        if e.type() != QEvent.Paint:
            return False
        c = QPainter(o)
        c.setRenderHint(QPainter.Antialiasing)
        c.setPen(QColor(tema.KENAR))
        c.setBrush(QColor(tema.CUBUK))
        c.drawRoundedRect(QRectF(o.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 10, 10)
        return True


def _listeyi_bicimle(k):
    """Açılır kutunun listesini menüyle aynı görünüşe getirir. Kutu ilk açılmadan çağrılır."""
    kap = k.view().parentWidget()
    if kap.metaObject().className() != "QComboBoxPrivateContainer" or isinstance(k.itemDelegate(), ListeCizer):
        return
    k.setItemDelegate(ListeCizer(k))
    k.setMaxVisibleItems(max(16, k.maxVisibleItems()))
    k.view().setVerticalScrollMode(QListView.ScrollPerPixel)
    kap.setContentsMargins(5, 5, 5, 5)
    kap.setWindowFlags(kap.windowFlags() | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
    kap.setAttribute(Qt.WA_TranslucentBackground)
    k.zemin = ListeZemini(kap, k)  # tutulmazsa Python siler
    kap.installEventFilter(k.zemin)


def _listeyi_yerlestir(kap, k):
    """Uzun adlar kesilmesin diye liste kutudan geniş olabilir; pencerenin sağına taşarsa sola alınır."""
    en, p = max(kap.width(), min(420, k.view().sizeHintForColumn(0) + 12 + 8 * (k.count() > k.maxVisibleItems()))), k.window().geometry()
    if en > kap.width():
        kap.resize(en, kap.height())
    if kap.x() + en > p.right() - 6:
        kap.move(max(p.left(), k.mapToGlobal(QPoint(k.width(), 0)).x() - en), kap.y())


class Bicimci(QObject):
    """Uygulama süzgeci: menüleri ve açılır listeleri aynı görünüşe getirir, taşanı pencereye sığdırır. Windows'ta açılan her
    pencerenin başlık çubuğunu daha görünmeden temanın rengine boyar. Sayı kutularının fareyle çekilmesi de buradan geçer (kutucek)."""

    def eventFilter(self, o, e):
        t = e.type()
        if t == QEvent.Polish:
            if isinstance(o, QMenu):
                yumusat(o)
            elif isinstance(o, QComboBox):
                _listeyi_bicimle(o)
        elif t in (QEvent.Enter, QEvent.Leave, QEvent.MouseButtonRelease) and isinstance(o, (QPushButton, QToolButton, QCheckBox, QRadioButton)):
            soldur(o)
        elif t == QEvent.Wheel and isinstance(o, QScrollBar):
            return cubugu_kaydir(o, e)
        elif t == QEvent.Show and isinstance(o, QWidget):
            if isinstance(o, QMenu):
                menuyu_sigdir(o)
                belir(o)
            elif _windows() and o.windowType() in (Qt.Window, Qt.Dialog, Qt.Tool):
                basligi_boya(o)
        return kutucek.olay(o, e)


def basligi_boya(p):
    _dwm(p, KOYU, int(tema.KOYU))
    for nitelik, renk in ((BASLIK_RENGI, tema.CUBUK), (BASLIK_YAZISI, tema.YAZI)):
        r = QColor(renk)
        _dwm(p, nitelik, r.red() | r.green() << 8 | r.blue() << 16)


def basliklari_boya():
    """Tema değişince açık pencerelerin başlık çubuğu da değişir."""
    if _windows():
        for p in QApplication.topLevelWidgets():
            if p.isVisible() and p.windowType() in (Qt.Window, Qt.Dialog, Qt.Tool):
                basligi_boya(p)


def _basligi_birak():
    """Python kapandıktan sonra Qt süzgeci çağırırsa süreç çöker; önce çıkarılır."""
    Bicimci.uyg.removeEventFilter(Bicimci.tek)


def bicimle(uyg):
    Bicimci.uyg, Bicimci.tek = uyg, Bicimci()  # uygulama süzgeçten önce silinirse kapanışta çöker
    uyg.installEventFilter(Bicimci.tek)
    atexit.register(_basligi_birak)


def simdi_ciz(p):
    """Bekleyen boyut ve çizim olayları sıraya kalmadan biter."""
    if _windows():
        ctypes.windll.user32.UpdateWindow(ctypes.c_void_p(int(p.winId())))


@contextmanager
def perde(p):
    """p içeride açılır ama ekrana, ilk karesi çizilince çıkar; yoksa önce boş pencere ya da arkadaki masaüstü görünür."""
    if not _windows():
        yield
        return
    _dwm(p, ANIMASYONSUZ, 1)
    _dwm(p, GIZLI, 1)
    try:
        yield
        p.repaint()
        ctypes.windll.dwmapi.DwmFlush()
    finally:
        _dwm(p, GIZLI, 0)
        ctypes.windll.dwmapi.DwmFlush()  # öteki pencere bundan sonra gizlenebilir
        _dwm(p, ANIMASYONSUZ, 0)


def sessiz_gizle(p):
    """Windows'un kapanma animasyonu olmadan gizler."""
    if _windows() and p.isVisible():
        _dwm(p, ANIMASYONSUZ, 1)
    p.hide()


def animasyon_acik():
    """Ayarlar'da seçilmediyse Windows'ta animasyonları kapatmış olan burada da görmez."""
    if ANIMASYON is not None:
        return ANIMASYON
    if not _windows():
        return True
    v = ctypes.c_int(1)
    ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(v), 0)  # SPI_GETCLIENTAREAANIMATION
    return bool(v.value)


_yasayan = {}


def _yasat(o):
    """o'yu Qt silene kadar Python'da tutar. Araç çubuğunun düğmesi gibi Qt'nin kurduğu parçaya eklenen geçişin başka sahibi yoktur;
    bırakılırsa Python yanı hemen silinir, ekranda boyanmayan ve kalkmayan boş bir parça kalır."""
    k = id(o)
    _yasayan[k] = o
    o.destroyed.connect(lambda *_: _yasayan.pop(k, None))


class Akici(QObject):
    """Tekerleğin adımlarını zamana yayar: uygula(adım, yer) her karede kalanın bir parçasını alır, toplamı hep çevrilen kadardır.
    Animasyonlar kapalıysa ya da dokunmatik yüzey zaten küçük adımlar gönderiyorsa bekletmeden uygular."""
    YUMUSAMA = 38  # ms; dönüşün onda dokuzu iki katından biraz uzun sürede biter

    def __init__(self, p, uygula, bitti=0.02):
        super().__init__(p)
        self.uygula, self.bitti, self.kalan, self.yer, self.icinde = uygula, bitti, 0.0, None, False
        self.saat = QElapsedTimer()
        self.adimla = QTimer(self, interval=12, timeout=self._ilerle)
        getattr(p, "viewport", lambda: p)().installEventFilter(self)

    def ekle(self, adim, yer=None, kucuk=False):
        self.yer = yer
        if kucuk or not animasyon_acik():
            adim, self.kalan = adim + self.kalan, 0.0
            self.adimla.stop()
            self._uygula(adim)
            return
        self.kalan += adim
        if not self.adimla.isActive():
            self.saat.start()
            self.adimla.start()

    def _uygula(self, adim):
        self.icinde = True
        try:
            self.uygula(adim, self.yer)
        finally:
            self.icinde = False

    def _ilerle(self):
        pay = self.kalan * (1 - math.exp(-self.saat.restart() / self.YUMUSAMA))  # yavaş çizilen işte adım büyür, süre uzamaz
        if abs(self.kalan - pay) < self.bitti:
            pay = self.kalan
            self.adimla.stop()
        self.kalan -= pay
        self._uygula(pay)

    def kes(self):
        """Kalan adımı bırakır: başka bir yakınlık seçildi ya da görünen yere basıldı."""
        if not self.icinde:
            self.kalan = 0.0
            self.adimla.stop()

    def eventFilter(self, o, e):
        if e.type() in (QEvent.MouseButtonPress, QEvent.MouseButtonDblClick, QEvent.Hide):
            self.kes()
        return False


class _Kaydirma(Akici):
    """Bir kaydırma çubuğunun akıcısı. Çubuğu başkası oynatırsa bırakır."""

    def __init__(self, cubuk):
        super().__init__(cubuk, self._kay, 0.5)
        _yasat(self)
        self.konum = self.son = cubuk.value()

    def ekle(self, adim, yer=None, kucuk=False):
        if not self.adimla.isActive():
            self.konum = self.son = self.parent().value()
        super().ekle(adim, yer, kucuk)

    def _kay(self, adim, _):
        c = self.parent()
        if c.value() != self.son:
            self.kalan = 0.0
            return
        self.konum = min(max(self.konum + adim, c.minimum()), c.maximum())
        c.setValue(round(self.konum))
        self.son = c.value()


def kaydir(cubuk, adim, kucuk=False):
    """Kaydırma çubuğunu adım kadar, yumuşakça oynatır."""
    (cubuk.findChild(_Kaydirma) or _Kaydirma(cubuk)).ekle(adim, None, kucuk)


def cubugu_kaydir(c, e):
    """Listelerde ve panellerde tekerlek: Qt'nin gideceği kadar gider ama atlamadan. False: olay Qt'ye kalır."""
    d = e.angleDelta().y()
    if not d or d % 120 or c.orientation() != Qt.Vertical or e.modifiers() or not c.isEnabled() or not animasyon_acik():
        return False
    if c.value() == (c.minimum() if d > 0 else c.maximum()):
        return False  # sonuna gelen liste, tekerleği içinde durduğu panele bırakır
    kaydir(c, -max(-c.pageStep(), min(c.pageStep(), d / 120 * QApplication.wheelScrollLines() * c.singleStep())))
    e.accept()
    return True


class OlcekGecisi(QWidget):
    """Yalnız tam katlarda çizilen tuval (Mergen) için: tuval hemen yeni yakınlığına geçer, üstünde eski ya da yeni görüntüsü
    o yakınlığa doğru büyür, küçülür. Görünüş: (n, kx, ky), fiziksel piksel."""
    SURE = 140

    def __init__(self, p):
        super().__init__(p)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_OpaquePaintEvent)
        self.resim = self.asil = self.bas = self.son = None
        self.akis = QVariantAnimation(self, startValue=0.0, endValue=1.0, duration=self.SURE, easingCurve=QEasingCurve.OutCubic)
        self.akis.valueChanged.connect(self.update)
        self.akis.finished.connect(self.bitir)
        p.installEventFilter(self)
        self.hide()

    def simdi(self):
        t = self.akis.currentValue()
        (n0, *k0), (n1, *k1) = self.bas, self.son
        n = n0 ** (1 - t) * n1 ** t
        return n, *(a + (b - a) * (n - n0) / (n1 - n0) for a, b in zip(k0, k1))

    def gec(self, eski, yeni, uygula):
        """uygula() tuvali eski görünüşten yeniye geçirir."""
        p = self.parent()
        if eski[0] == yeni[0] or not p.isVisible() or not animasyon_acik():
            self.bitir()
            uygula()
            return
        surer = self.isVisible()
        self.bas = self.simdi() if surer else eski
        self.akis.stop()
        self.hide()
        if yeni[0] > self.bas[0]:  # büyürken eski görüntü, küçülürken yenisi bütün pencereyi kaplar
            if not surer:
                self.resim, self.asil = p.grab(), eski
            uygula()
        else:
            uygula()
            self.resim, self.asil = p.grab(), yeni
        self.son = yeni
        if self.bas[0] == yeni[0]:
            return
        self.setGeometry(p.rect())
        self.akis.start()
        self.show()
        self.raise_()

    def bitir(self):
        self.akis.stop()
        self.hide()
        self.resim = None

    def eventFilter(self, o, e):
        if self.isVisible() and e.type() in (QEvent.MouseButtonPress, QEvent.MouseButtonDblClick, QEvent.KeyPress, QEvent.Resize, QEvent.Hide):
            self.bitir()
        return False

    def paintEvent(self, _):
        c, d = QPainter(self), self.devicePixelRatioF()
        (n, *k), (n0, *k0) = self.simdi(), self.asil
        o = n / n0
        c.translate(QPointF(*((a - b * o) / d for a, b in zip(k, k0))))
        c.scale(o, o)
        c.drawPixmap(0, 0, self.resim)


class Belirme(QVariantAnimation):
    """Menü ve açılır liste belirerek açılır. Pencereler Windows'un kendi açılışını kullanır."""

    def __init__(self, m):
        super().__init__(m, startValue=0.0, endValue=1.0, duration=110, easingCurve=QEasingCurve.OutCubic)
        _yasat(self)
        self.valueChanged.connect(m.setWindowOpacity)
        m.installEventFilter(self)

    def eventFilter(self, o, e):
        if e.type() == QEvent.Hide and self.state() == self.Running:
            self.stop()
            o.setWindowOpacity(1)
        return False


def belir(m):
    if animasyon_acik():
        b = m.findChild(Belirme) or Belirme(m)
        b.stop()
        m.setWindowOpacity(0)
        b.start()


class _Ortu(QWidget):
    """Bir parçanın üstünde kısa süre durup eski hâlinden yenisine geçen resim. Tıklamalar alttakine gider."""

    def __init__(self, p, sure):
        super().__init__(p)
        _yasat(self)
        self.t = 0.0
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setGeometry(p.rect())
        self.akis = QVariantAnimation(self, startValue=0.0, endValue=1.0, duration=sure, easingCurve=QEasingCurve.OutCubic)
        self.akis.valueChanged.connect(self._ilerle)
        self.akis.finished.connect(self.bitir)
        p.installEventFilter(self)

    def _ilerle(self, t):
        self.t = t
        self.update()

    def basla(self):
        self.show()
        self.raise_()
        self.akis.start()

    def bitir(self):
        self.akis.stop()
        self.hide()
        self.setParent(None)
        self.deleteLater()

    def eventFilter(self, o, e):
        if e.type() in (QEvent.Resize, QEvent.Hide) and o is self.parent():
            self.bitir()
        return False


class Soluk(_Ortu):
    """Düğmenin önceki görünüşü, yenisinin üstünde söner."""

    def __init__(self, b):
        p = b.window()  # arkasıyla birlikte: yoksa yeni rengin zemini alttan hemen görünür
        self.resim = p.grab(QRect(b.mapTo(p, QPoint(0, 0)), b.size()))
        super().__init__(b, 130)

    def paintEvent(self, _):
        c = QPainter(self)
        c.setOpacity(1 - self.t)
        c.drawPixmap(0, 0, self.resim)


def soldur(b):
    """Düğmenin rengi birden değil, yumuşakça değişir. Olay düğmeye ulaşmadan çağrılır."""
    if not b.isEnabled() or not b.isVisible() or b.width() * b.height() > 60000 or not animasyon_acik():
        return
    s = Soluk(b)
    for eski in b.findChildren(Soluk):
        if eski is not s:
            eski.bitir()
    s.basla()


class Kayma(_Ortu):
    """Yan panel kenardan kayarak gelir, gider; ortadaki iş eski yerinden yenisine karışarak geçer."""

    def __init__(self, p, acik, once, sonra, panel, sag):
        super().__init__(p, 190)
        self.setAttribute(Qt.WA_OpaquePaintEvent)
        self.acik, self.panelli, self.panelsiz = acik, sonra if acik else once, once if acik else sonra
        self.panel, self.sag = panel, sag

    def paintEvent(self, _):
        c, a, r = QPainter(self), self.t if self.acik else 1 - self.t, self.panel
        c.drawPixmap(0, 0, self.panelsiz)
        c.setClipRegion(QRegion(self.rect()) - QRegion(r))
        c.setOpacity(a)
        c.drawPixmap(0, 0, self.panelli)
        c.setOpacity(1)
        c.setClipRect(r)
        c.translate(round(r.width() * (1 - a)) * (1 if self.sag else -1), 0)
        o = self.panelli.devicePixelRatioF()
        c.drawPixmap(r.topLeft(), self.panelli, QRect(r.topLeft() * o, r.size() * o))


def paneli_kaydir(p, paneller, sag, degistir):
    """degistir() kenardaki panelleri açar ya da gizler; yerleşim hemen değişir, üstünde kayması oynar."""
    if not p.isVisible() or not animasyon_acik():
        degistir()
        return
    for k in p.findChildren(Kayma):
        k.bitir()

    def yer():
        r = QRect()
        for o in paneller:
            if o.isVisible():
                r = r.united(QRect(o.mapTo(p, QPoint(0, 0)), o.size()))
        orta = p.centralWidget()
        if r.isValid() and orta and orta.isVisible():  # aradaki ayraç da panelle kayar; yerinde sönerse tahtada iz görünür
            r.setLeft(orta.geometry().right() + 1) if sag else r.setRight(orta.geometry().left() - 1)
        return r
    once, r = p.grab(), yer()
    degistir()
    p.layout().activate()
    acik = r.isEmpty()
    r = yer() if acik else r
    if r.isEmpty():
        return
    r.setRight(p.width() - 1) if sag else r.setLeft(0)
    Kayma(p, acik, once, p.grab(), r, sag).basla()


class Acilma(_Ortu):
    """Açılır bölüm: içi başlığının altından açılır, altındakiler yumuşakça aşağı iner; kapanırken tersi.
    p: bölümün içinde kaydığı alan. Bölüm değişmeden hemen önce kurulur; yeni hâli olay döngüsüne dönünce çekilir."""

    def __init__(self, p, baslik, ic):
        for a in p.findChildren(Acilma):
            a.bitir()
        self.once, self.sonra = p.grab(), None
        self.baslik, self.ic, self.boy = baslik, ic, ic.height()
        super().__init__(p, 170)
        self.setAttribute(Qt.WA_OpaquePaintEvent)
        self.y0 = self._alt()
        self.show()
        self.raise_()
        self.bekle = QTimer(self, singleShot=True, interval=0, timeout=self._cek)
        self.bekle.start()

    def _alt(self):
        return self.baslik.mapTo(self.parent(), QPoint(0, self.baslik.height())).y()

    def _cek(self):
        if not self.parent():  # çekilmeden bölüm yeniden açılıp kapandı: bitir() bu geçişi kaldırdı
            return
        self.acik = not self.ic.isHidden()
        if self.acik:
            self.boy = self.ic.height()
        self.hide()
        self.sonra = self.parent().grab()
        self.kaydi = self._alt() != self.y0  # sondaki bölüm kapanınca panel de kayar; o zaman yalnız karışır
        self.basla()

    def paintEvent(self, _):
        c = QPainter(self)
        if not self.sonra or self.kaydi:
            c.drawPixmap(0, 0, self.once)
            if self.sonra:
                c.setOpacity(self.t)
                c.drawPixmap(0, 0, self.sonra)
            return
        a, w, h = self.t if self.acik else 1 - self.t, self.width(), self.height()
        dolu, bos = (self.sonra, self.once) if self.acik else (self.once, self.sonra)
        c.drawPixmap(0, 0, self.sonra)
        y = self.y0 + round(self.boy * a)
        c.setClipRect(0, self.y0, w, y - self.y0)
        c.drawPixmap(0, 0, dolu)
        c.setClipRect(0, max(y, self.y0), w, h)
        c.translate(0, y - self.y0)
        c.drawPixmap(0, 0, bos)


def bolumu_ac(b, ic, acik):
    """Panel bölümünü açar ya da kapatır; panel ekrandaysa yumuşakça."""
    p = ic.parentWidget()
    while p and not isinstance(p, QAbstractScrollArea):
        p = p.parentWidget()
    if p and b.isVisible() and ic.isHidden() == acik and animasyon_acik():
        Acilma(p.viewport(), b, ic)
    ic.setVisible(acik)


class Gecis(QWidget):
    """Yeni pencerenin üstünde önceki pencerenin son görüntüsüyle başlar, yenisine döner. Tıklamalar alttaki pencereye geçer.
    kart: modülün menüdeki yeri; modül açılırken karttan büyür, menüye dönünce kartına küçülür. Yoksa iki görüntü birbirine karışır."""

    def __init__(self, p, eski, kart=None, renk=None, acilis=True):
        super().__init__(p)
        self.eski, self.yeni, self.kart, self.renk, self.acilis, self.t = eski, None, kart, renk, acilis, 0.0
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_OpaquePaintEvent)  # alttaki pencere her karede yeniden çizilmesin
        self.setGeometry(p.rect())
        self.akis = QVariantAnimation(self, startValue=0.0, endValue=1.0, duration=SURE, easingCurve=QEasingCurve.InOutCubic)
        self.akis.valueChanged.connect(self._ilerle)
        self.akis.finished.connect(self.bitir)
        p.installEventFilter(self)
        self.show()
        self.raise_()
        self.repaint()  # pencerenin repaint'i yeni açılan örtüyü çizmiyor, modül bir an boş görünüyordu
        self.bas = QTimer(self, singleShot=True, interval=0, timeout=self._basla)  # modül boş belgesini kursun, sonra görüntüsü alınsın
        self.bas.start()

    def _cek(self):
        self.hide()
        self.yeni = self.parent().grab()
        self.show()
        self.raise_()

    def _basla(self):
        self._cek()
        self.akis.start()

    def _ilerle(self, t):
        self.t = t
        self.update()

    def bitir(self):
        self.bas.stop()
        self.akis.stop()
        self.parent().removeEventFilter(self)
        self.hide()
        self.deleteLater()

    def eventFilter(self, o, e):
        if e.type() == QEvent.Resize:  # ekranı kaplayan pencere asıl boyutunu açıldıktan sonra alabilir
            self.setGeometry(o.rect())
            if self.yeni:
                self._cek()
        elif e.type() == QEvent.Hide:
            self.bitir()
        return False

    def paintEvent(self, _):
        c = QPainter(self)
        if not self.yeni:
            c.fillRect(self.rect(), QColor(tema.TUVAL))
            c.drawPixmap(0, 0, self.eski)
            return
        if not self.kart:
            c.drawPixmap(0, 0, self.eski)
            c.setOpacity(self.t)
            c.drawPixmap(0, 0, self.yeni)
            return
        menu, modul, a = (self.eski, self.yeni, self.t) if self.acilis else (self.yeni, self.eski, 1 - self.t)
        k, tam = QRectF(self.kart), QRectF(self.rect())
        r = QRectF(k.x() * (1 - a), k.y() * (1 - a), k.width() + (tam.width() - k.width()) * a, k.height() + (tam.height() - k.height()) * a)
        c.drawPixmap(0, 0, menu)
        c.fillRect(tam, QColor(0, 0, 0, int(110 * a)))
        yol = QPainterPath()
        yol.addRoundedRect(r, 14 * (1 - a), 14 * (1 - a))
        gorun = min(1.0, a * 1.5)
        c.setRenderHint(QPainter.Antialiasing)
        c.setOpacity(min(1.0, a * 5))  # menüde kartın kendi yazısından başlar, ona döner
        c.fillPath(yol, QColor(tema.PANEL))
        c.setClipPath(yol)
        c.setOpacity(gorun)
        c.drawPixmap(0, 0, modul)
        c.setClipping(False)
        c.setOpacity(1 - a)
        c.setPen(QPen(QColor(self.renk), 2))
        c.setBrush(Qt.NoBrush)
        c.drawPath(yol)
