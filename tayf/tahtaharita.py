# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Akana'nın köşesindeki küçük harita: tahtanın tamamını ve bakılan yeri gösterir, tıklanan ya da sürüklenen yere gider."""
from PyQt5.QtCore import QPointF, QRectF, QSize, Qt, QTimer
from PyQt5.QtGui import QColor, QPainter, QPen, QPixmap
from PyQt5.QtWidgets import QWidget

import tahta as T
import tema

EN, BOY, PAY, KENAR = 200, 140, 8, 14
AYRINTI = 400  # bundan kalabalık tahtada öğeler düz kutu olarak çizilir


class Harita(QWidget):
    def __init__(self, tuval, ciz):
        """ciz(QPainter, öğe)."""
        super().__init__(tuval)
        self.t, self.ciz, self.acik, self._resim, self._anahtar, self._olcek, self.basili = tuval, ciz, True, None, None, None, False
        self.setFixedSize(EN, BOY)
        self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName("Küçük harita")
        self.setToolTip("Tıkladığın yere gider; sürükleyince tahta kayar")
        self.bekle = QTimer(self, singleShot=True, interval=120, timeout=self._yenile)
        tuval.durum.connect(self.uyar)
        tuval.secildi.connect(self.uyar)
        self.hide()

    def ac(self, v):
        self.acik = v
        self._yenile()

    def uyar(self):
        """Tahta kaydıkça çerçeve hemen, öğeler iş bitince yenilenir."""
        if self.isVisible():
            self.update()
        self.bekle.start()

    def _yenile(self):
        self.move(self.t.width() - EN - KENAR, self.t.height() - BOY - KENAR)
        self.setVisible(self.gerek())
        self.update()

    def gorunen(self):
        t = self.t
        return QRectF(t.kay.x(), t.kay.y(), t.width() / t.n, t.height() / t.n)

    def gerek(self):
        """Her şey zaten ekrandaysa ya da tahta küçücükse harita yer kaplamaz."""
        t = self.t
        if self.basili:  # sürüklenirken elin altından kaçmasın
            return True
        if not (self.acik and t.b and t.b.ogeler) or t.width() < 3 * EN or t.height() < 3 * BOY:
            return False
        x0, y0, x1, y1 = T.kapsam(t.b.ogeler)
        return not self.gorunen().adjusted(-1, -1, 1, 1).contains(QRectF(x0, y0, max(x1 - x0, 1), max(y1 - y0, 1)))

    def _olcu(self):
        """(ölçek, haritanın sol üstüne gelen tahta noktası): bütün öğeler sığar, bakılan yer uzaktaysa kenarda kalır."""
        x0, y0, x1, y1 = T.kapsam(self.t.b.ogeler)
        k = min((EN - 2 * PAY) / max(x1 - x0, 1), (BOY - 2 * PAY) / max(y1 - y0, 1))
        return k, QPointF((x0 + x1) / 2 - EN / 2 / k, (y0 + y1) / 2 - BOY / 2 / k)

    def _ogeler(self):
        b, dpr = self.t.b, self.devicePixelRatioF()
        if self._anahtar is None or self._anahtar[0] is not b or self._anahtar[1] != dpr:
            r = self._resim = QPixmap(QSize(EN, BOY) * dpr)
            r.setDevicePixelRatio(dpr)
            r.fill(QColor(b.zemin))
            k, a = self._olcek = self._olcu()
            c = QPainter(r)
            c.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
            c.scale(k, k)
            c.translate(-a)
            for o in b.ogeler:
                if len(b.ogeler) <= AYRINTI:
                    self.ciz(c, o)
                else:
                    x0, y0, x1, y1 = T.kutusu(o)
                    c.fillRect(QRectF(x0, y0, max(x1 - x0, 1 / k), max(y1 - y0, 1 / k)), QColor(o.dolgu or o.cizgi))
            c.end()
            self._anahtar = b, dpr
        return self._resim

    def paintEvent(self, _):
        if not self.t.b or not self.t.b.ogeler:
            return
        c = QPainter(self)
        if self.t.is_ is None or self._resim is None:  # iş sürerken eskisi kalır
            self._ogeler()
        c.drawPixmap(0, 0, self._resim)
        c.setRenderHint(QPainter.Antialiasing)
        k, a = self._olcek
        g = self.gorunen()
        r = QRectF((g.topLeft() - a) * k, g.size() * k) & QRectF(1, 1, EN - 2, BOY - 2)
        if not r.isEmpty():
            renk = QColor(tema.VURGU)
            c.setPen(QPen(renk, 1.6))
            renk.setAlpha(40)
            c.setBrush(renk)
            c.drawRect(r)
        c.setBrush(Qt.NoBrush)
        c.setPen(QPen(QColor(tema.YAZI3), 1))
        c.drawRect(QRectF(0.5, 0.5, EN - 1, BOY - 1))

    def _git(self, q):
        k, a = self._olcek or self._olcu()
        g = self.gorunen()
        self.t.kay = a + q / k - QPointF(g.width() / 2, g.height() / 2)
        self.t._gorunum()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.basili = True
            self._git(e.localPos())

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.basili = False
            self.bekle.start()

    def mouseMoveEvent(self, e):
        if e.buttons() & Qt.LeftButton:
            self._git(e.localPos())

    def mouseDoubleClickEvent(self, e):
        self.mousePressEvent(e)
