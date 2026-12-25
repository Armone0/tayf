# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Pencere geçişleri: Windows'ta koyu başlık çubuğu, titremeden pencere değiştirme ve modül animasyonu."""
import atexit
import ctypes
import sys
from contextlib import contextmanager

from PyQt5.QtCore import QEasingCurve, QEvent, QObject, QRectF, Qt, QTimer, QVariantAnimation
from PyQt5.QtGui import QColor, QPainter, QPainterPath, QPen
from PyQt5.QtWidgets import QApplication, QMenu, QWidget

import tema

SURE = 260  # ms
# DwmSetWindowAttribute numaraları
ANIMASYONSUZ, GIZLI, KOYU, BASLIK_RENGI = 3, 13, 20, 35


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


class KoyuBaslik(QObject):
    """Uygulama süzgeci: açılan her pencerenin başlık çubuğunu daha görünmeden koyu yapar."""

    def eventFilter(self, o, e):
        if e.type() == QEvent.Polish and isinstance(o, QMenu):
            yumusat(o)
        elif e.type() == QEvent.Show and isinstance(o, QWidget) and o.windowType() in (Qt.Window, Qt.Dialog, Qt.Tool):
            _dwm(o, KOYU, 1)
            r = QColor(tema.CUBUK)
            _dwm(o, BASLIK_RENGI, r.red() | r.green() << 8 | r.blue() << 16)
        return False


def _basligi_birak():
    """Python kapandıktan sonra Qt süzgeci çağırırsa süreç çöker; önce çıkarılır."""
    KoyuBaslik.uyg.removeEventFilter(KoyuBaslik.tek)


def koyu_baslik(uyg):
    if _windows():
        KoyuBaslik.uyg, KoyuBaslik.tek = uyg, KoyuBaslik()  # uygulama süzgeçten önce silinirse kapanışta çöker
        uyg.installEventFilter(KoyuBaslik.tek)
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
    """Windows'ta animasyonları kapatmış olan burada da görmez."""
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
