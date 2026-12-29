# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Akana'da sunum: çerçeveler sırayla tam ekran gösterilir, fareyle basılı çizince iz bırakıp kaybolan lazer kalem olur. Tahtayı değiştirmez."""
import math
import time

from PyQt5.QtCore import QPointF, QRectF, Qt, QTimer
from PyQt5.QtGui import QColor, QCursor, QFont, QPainter, QPen, QPixmap, QRadialGradient
from PyQt5.QtWidgets import QDialog

import dil

ARKA, LAZER = "#111214", "#ff3b30"
OMUR = 1.1  # lazer izinin saniye olarak ömrü
ILERI = (Qt.Key_Right, Qt.Key_Down, Qt.Key_PageDown, Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter)
GERI = (Qt.Key_Left, Qt.Key_Up, Qt.Key_PageUp, Qt.Key_Backspace)


def _nokta_imleci():
    p = QPixmap(24, 24)
    p.fill(Qt.transparent)
    c = QPainter(p)
    c.setRenderHint(QPainter.Antialiasing)
    r = QRadialGradient(12, 12, 11)
    for yer, saydam in ((0, 255), (0.35, 255), (0.45, 90), (1, 0)):
        k = QColor(LAZER)
        k.setAlpha(saydam)
        r.setColorAt(yer, k)
    c.setPen(Qt.NoPen)
    c.setBrush(r)
    c.drawEllipse(1, 1, 22, 22)
    c.end()
    return QCursor(p, 12, 12)


class Sunum(QDialog):
    IPUCU = "İlerlemek için tıkla, lazer için basılı tutup çiz, çıkmak için Esc"

    def __init__(self, ebeveyn, sayfalar, ciz, no=0):
        """sayfalar: [(öğeler, zemin, tahtadaki alanı)]; ciz(QPainter, öğe)."""
        super().__init__(ebeveyn)
        self.setWindowTitle("Sunum")
        self.setAccessibleName("Sunum")
        self.sayfalar, self.ciz, self.no = sayfalar, ciz, no
        self.iz, self.basili, self._hazir = [], None, (None, None)  # iz: [(yer, zaman, öncekine bağlı mı)]
        self.saat = QTimer(self, interval=16, timeout=self._sil)
        self.bilgi_sure = QTimer(self, singleShot=True, interval=5000, timeout=self.update)
        self.ipucu, self.teker = True, 0
        self.bilgi_sure.start()
        self.setCursor(_nokta_imleci())
        self.setWindowState(Qt.WindowFullScreen)

    def git(self, no):
        no = min(max(no, 0), len(self.sayfalar) - 1)
        self.ipucu = False
        if no != self.no:
            self.no, self.iz = no, []
        self.bilgi_sure.start(1500)
        self.update()

    def _sil(self):
        """Ömrü biten lazer noktalarını atar; iz bitince saat durur."""
        t = time.monotonic() - OMUR
        self.iz = [x for x in self.iz if x[1] > t]
        if not self.iz:
            self.saat.stop()
        self.update()

    def _sayfa(self):
        dpr = self.devicePixelRatioF()
        anahtar = self.no, self.size(), dpr
        if self._hazir[1] != anahtar:
            ogeler, zemin, r = self.sayfalar[self.no]
            p = QPixmap(self.size() * dpr)
            p.setDevicePixelRatio(dpr)
            p.fill(QColor(ARKA))
            c = QPainter(p)
            c.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
            k = min(self.width() / max(r.width(), 1), self.height() / max(r.height(), 1))
            c.translate(self.width() / 2, self.height() / 2)
            c.scale(k, k)
            c.translate(-r.center())
            c.setClipRect(r)
            c.fillRect(r, QColor(zemin))
            for o in ogeler:
                self.ciz(c, o)
            c.end()
            self._hazir = p, anahtar
        return self._hazir[0]

    def paintEvent(self, _):
        c = QPainter(self)
        c.drawPixmap(0, 0, self._sayfa())
        c.setRenderHint(QPainter.Antialiasing)
        simdi = time.monotonic()
        for kalinlik, saydam, uc in ((14, 45, Qt.FlatCap), (5, 600, Qt.RoundCap)):  # hale, üstünde çizgi
            for (a, _, _), (b, t, bagli) in zip(self.iz, self.iz[1:]):
                if bagli:
                    n = max(0.0, 1 - (simdi - t) / OMUR)  # eski yerler hem incelir hem solar
                    r = QColor(LAZER)
                    r.setAlpha(min(255, round(saydam * n)))
                    c.setPen(QPen(r, max(1.0, kalinlik * n), Qt.SolidLine, uc))
                    c.drawLine(a, b)
        if self.bilgi_sure.isActive():
            yazi = f"{self.no + 1} / {len(self.sayfalar)}" + (f"   ·   {dil.c(self.IPUCU)}" if self.ipucu else "")
            f = QFont(self.font())
            f.setPixelSize(15)
            c.setFont(f)
            w = c.fontMetrics().horizontalAdvance(yazi) + 32
            r = QRectF((self.width() - w) / 2, self.height() - 60, w, 34)
            c.setPen(Qt.NoPen)
            c.setBrush(QColor(0, 0, 0, 170))
            c.drawRoundedRect(r, 17, 17)
            c.setPen(QColor("#ffffff"))
            c.drawText(r, int(Qt.AlignCenter), yazi)

    def keyPressEvent(self, e):
        t = e.key()
        if t in ILERI or t in GERI:
            self.git(self.no + (1 if t in ILERI else -1))
        elif t in (Qt.Key_Home, Qt.Key_End):
            self.git(0 if t == Qt.Key_Home else len(self.sayfalar) - 1)
        elif t in (Qt.Key_Escape, Qt.Key_F5):
            self.reject()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.basili = [e.localPos(), False]  # yeri; oynadı mı
        elif e.button() == Qt.RightButton:
            self.git(self.no - 1)

    def mouseMoveEvent(self, e):
        if not self.basili:
            return
        q, ilk = e.localPos(), self.basili[0]
        if not self.basili[1]:
            if math.hypot(q.x() - ilk.x(), q.y() - ilk.y()) < 5:
                return
            self.basili[1] = True
            self.iz.append((QPointF(ilk), time.monotonic(), False))
        self.iz.append((QPointF(q), time.monotonic(), True))
        self.saat.start()
        self.update()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.basili:
            oynadi, self.basili = self.basili[1], None
            if not oynadi:
                self.git(self.no + 1)

    def wheelEvent(self, e):
        self.teker += e.angleDelta().y()  # dokunmatik yüzey küçük küçük gönderir
        if abs(self.teker) >= 120:
            self.git(self.no + (1 if self.teker < 0 else -1))
            self.teker = 0

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.iz = []
