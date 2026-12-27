# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Pencere geçişleri: Windows'ta koyu başlık çubuğu, titremeden pencere değiştirme ve modül animasyonu."""
import atexit
import ctypes
import sys
from contextlib import contextmanager

from PyQt5.QtCore import QEasingCurve, QEvent, QObject, QPoint, QRect, QRectF, QSize, Qt, QTimer, QVariantAnimation
from PyQt5.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPen
from PyQt5.QtWidgets import QAbstractButton, QApplication, QComboBox, QListView, QMenu, QMenuBar, QStyle, QStyledItemDelegate, QWidget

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
    pencerenin başlık çubuğunu daha görünmeden temanın rengine boyar. Sayı kutularının fareyle çekilmesi de buradan geçer (kutucek).
    Ctrl + sağ tık, altındaki parça ne olursa olsun modül halkasını açar."""
    halka_acti = False  # bu sağ tıkın menüsü açılmayacak

    def eventFilter(self, o, e):
        t = e.type()
        if t == QEvent.Polish:
            if isinstance(o, QMenu):
                yumusat(o)
            elif isinstance(o, QComboBox):
                _listeyi_bicimle(o)
        elif t == QEvent.Show and isinstance(o, QWidget):
            if isinstance(o, QMenu):
                menuyu_sigdir(o)
            elif _windows() and o.windowType() in (Qt.Window, Qt.Dialog, Qt.Tool):
                basligi_boya(o)
        elif t == QEvent.MouseButtonPress and isinstance(o, QWidget):
            self.halka_acti = False
            if e.button() == e.buttons() == Qt.RightButton and e.modifiers() == Qt.ControlModifier and (ac := getattr(o.window(), "modul_halkasi", None)):
                self.halka_acti = True
                ac(e.globalPos(), True)
                return True
        elif t == QEvent.ContextMenu and self.halka_acti:
            return True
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
