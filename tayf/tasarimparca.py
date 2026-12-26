# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Umay'ın sol panelinin parçaları: tıklanan ya da tuvale sürüklenen kutucuk ve kutucuk ızgarası."""
from PyQt5.QtCore import QMimeData, QPointF, QRectF, Qt
from PyQt5.QtGui import QColor, QDrag, QPainter, QPainterPath, QPen, QPixmap, QTransform
from PyQt5.QtWidgets import QAbstractButton, QApplication, QGridLayout, QLabel, QVBoxLayout, QWidget

import tema
from katman import bos, katmanlari_ciz
from parcalar import VURGU

TASI = "application/x-tayf-malzeme"  # soldan tuvale sürüklenen; ne olduğu Kutucuk.tasinan'da


def ciz(katmanlar, w, h, en, boy, oran=2, zemin=None):
    """Katmanların en x boy yere sığan küçük resmi; oran: ekranın piksel yoğunluğu."""
    o = min(en / w, boy / h) * oran
    im = bos(max(1, round(w * o)), max(1, round(h * o)))
    if zemin:
        im.fill(QColor(zemin))
    katmanlari_ciz(im, katmanlar, QTransform.fromScale(o, o), None, lambda k: o)
    r = QPixmap.fromImage(im)
    r.setDevicePixelRatio(oran)
    return r


class Kutucuk(QAbstractButton):
    """Tıklanan ya da tuvale sürüklenen malzeme. resim() ilk çizilişte istenir."""
    tasinan = None
    secili = False

    def __init__(self, ad, resim, islev, en, boy, adi_gorunsun=False, pay=6, birak=True):
        super().__init__()
        self.ad, self.resim, self.islev, self.birak, self.pay, self.adi = ad, resim, islev, birak, pay, adi_gorunsun
        self.hazir = self.basilan = None
        self.setFixedSize(en, boy + (18 if adi_gorunsun else 0))
        self.setAccessibleName(ad)
        self.setToolTip(ad)
        self.setCursor(Qt.PointingHandCursor)
        self.clicked.connect(lambda: islev(None))

    def paintEvent(self, _):
        if self.hazir is None or self.koyu != tema.KOYU:  # kimi resmin zemini temaya uyar
            self.hazir, self.koyu = self.resim(), tema.KOYU
        c = QPainter(self)
        c.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        alan = QRectF(0, 0, self.width(), self.height() - (18 if self.adi else 0)).adjusted(0.5, 0.5, -0.5, -0.5)
        ustunde = self.underMouse() or self.hasFocus()
        if self.pay:
            c.setPen(Qt.NoPen)
            c.setBrush(QColor(tema.SECILI if ustunde else tema.CUBUK))
            c.drawRoundedRect(alan, 6, 6)
        w, h = (x / self.hazir.devicePixelRatio() for x in (self.hazir.width(), self.hazir.height()))
        r = QRectF(alan.center().x() - w / 2, alan.center().y() - h / 2, w, h)
        yol = QPainterPath()
        yol.addRoundedRect(r, 4, 4)
        c.save()
        c.setClipPath(yol)
        c.drawPixmap(r, self.hazir, QRectF(self.hazir.rect()))
        c.restore()
        c.setBrush(Qt.NoBrush)
        if not self.pay:  # koyu renk panele karışmasın
            c.setPen(QPen(QColor(255, 255, 255, 40) if tema.KOYU else QColor(0, 0, 0, 40), 1))
            c.drawRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), 4, 4)
        if ustunde or self.secili:
            c.setPen(QPen(VURGU, 1.5))
            c.drawRoundedRect(alan.adjusted(0.5, 0.5, -0.5, -0.5), 6, 6)
        if self.adi:
            c.setPen(QColor(tema.YAZI if ustunde or self.secili else tema.YAZI2))
            c.drawText(QRectF(0, self.height() - 18, self.width(), 18), Qt.AlignCenter, self.fontMetrics().elidedText(self.ad, Qt.ElideRight, self.width()))

    def enterEvent(self, e):
        self.update()

    leaveEvent = enterEvent

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.click()
        else:
            super().keyPressEvent(e)

    def mousePressEvent(self, e):
        self.basilan = e.pos()
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if not (self.birak and self.basilan and e.buttons() & Qt.LeftButton) or (e.pos() - self.basilan).manhattanLength() < QApplication.startDragDistance():
            super().mouseMoveEvent(e)
            return
        self.basilan = None
        self.setDown(False)
        Kutucuk.tasinan = self.islev
        s, m = QDrag(self), QMimeData()
        m.setData(TASI, b"1")
        s.setMimeData(m)
        s.setPixmap(self.hazir)
        s.setHotSpot(QPointF(self.hazir.width() / 2, self.hazir.height() / 2).toPoint() / self.hazir.devicePixelRatio())
        s.exec_(Qt.CopyAction)
        Kutucuk.tasinan = None
        self.update()


class Izgara(QWidget):
    """Başlığı ve sütunlu kutucukları olan bölüm; suz() adı uymayanları gizler ve kalanları toplar."""

    def __init__(self, baslik, sutun, kutucuklar=(), aralik=6):
        super().__init__()
        d = QVBoxLayout(self)
        d.setContentsMargins(0, 0, 0, 10)
        d.setSpacing(6)
        self.sutun, self.kutucuklar = sutun, []
        if baslik:
            d.addWidget(QLabel(baslik, objectName="grup"))
        self.g = QGridLayout()
        self.g.setSpacing(aralik)
        self.g.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        d.addLayout(self.g)
        self.doldur(kutucuklar)

    def doldur(self, kutucuklar):
        for k in self.kutucuklar:
            k.hide()
            k.deleteLater()
        self.kutucuklar = list(kutucuklar)
        self.suz()

    def suz(self, uyar=lambda k: True):
        for k in self.kutucuklar:
            self.g.removeWidget(k)
        kalan = [k for k in self.kutucuklar if uyar(k)]
        for i, k in enumerate(kalan):
            self.g.addWidget(k, i // self.sutun, i % self.sutun)
        for k in self.kutucuklar:
            k.setVisible(k in kalan)
        if self.parent() or not kalan:  # düzene girmeden gösterilen parça ayrı pencere olarak açılır
            self.setVisible(bool(kalan))
        return len(kalan)
