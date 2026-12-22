# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Önizleme: dört bölümün de çıktısını panelsiz, kılavuzsuz, tam ekran gösterir. Resim, dışa aktarmadakiyle aynı yoldan üretilir;
aktarma penceresinde seçilen çerçeve, filigran ve boy burada yoktur."""
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor, QKeySequence, QPixmap
from PyQt5.QtWidgets import QApplication, QButtonGroup, QDialog, QHBoxLayout, QLabel, QPushButton, QScrollArea, QShortcut, QVBoxLayout

import tema

ZEMINLER = (("Koyu", "#1b1b1b"), ("Gri", "#8a8a8a"), ("Beyaz", "#ffffff"))


class Onizleme(QDialog):
    def __init__(self, ebeveyn, ad, ciz, adet=1, no=0, dpi=None):
        """ciz(sıra) -> tam boy QImage. dpi verilirse kâğıttaki gerçek boyu da gösterilir."""
        super().__init__(ebeveyn)
        self.setWindowTitle(f"Önizleme - {ad}")
        self.ciz, self.adet, self.no, self.dpi, self.im, self.olcu, self.zemin = ciz, adet, no, dpi, None, "sigdir", ZEMINLER[0][1]
        self.resim = QLabel(alignment=Qt.AlignCenter)
        self.alan = QScrollArea(alignment=Qt.AlignCenter)
        self.alan.setFrameShape(QScrollArea.NoFrame)
        self.alan.setWidget(self.resim)
        self.bilgi = QLabel()
        d = QVBoxLayout(self)
        d.setContentsMargins(0, 0, 0, 0)
        d.setSpacing(0)
        s = QHBoxLayout()
        s.setContentsMargins(16, 10, 16, 10)
        s.setSpacing(6)
        d.addLayout(s)
        d.addWidget(self.alan, 1)
        s.addWidget(self.bilgi)
        s.addStretch(1)
        if adet > 1:
            for yon, yazi, tuslar in ((-1, "Önceki sayfa", ("Left", "PgUp")), (1, "Sonraki sayfa", ("Right", "PgDown"))):
                self._dugme(s, yazi, lambda _, y=yon: self.sayfa(y))
                for t in tuslar:
                    QShortcut(QKeySequence(t), self, lambda y=yon: self.sayfa(y))
            s.addSpacing(16)
        self.olculer = self._grup(s, [("Sığdır", "sigdir", "Ekrana sığdır"), ("%100", "tam", "Her piksel ekranda bir nokta: netliği böyle denetle")]
                                  + ([("Baskı boyu", "baski", "Kâğıttaki gerçek boyu. Ekranın kendi ölçüsünü yanlış bildiriyorsa yaklaşık olur")] if dpi else []), self.olcu_sec)
        s.addSpacing(16)
        self.zeminler = self._grup(s, [(a, r, "Arkadaki renk; saydam yerler de bu renkte görünür") for a, r in ZEMINLER], self.zemin_sec)
        s.addSpacing(16)
        self._dugme(s, "✕  Kapat (Esc)", lambda _: self.reject(), objectName="ana")
        QShortcut(QKeySequence("F5"), self, self.reject).setAutoRepeat(False)
        self.finished.connect(self._birak)
        self.setWindowState(Qt.WindowFullScreen)

    def _birak(self):
        """Pencere, sahibi kapanana dek yaşar; tam boy resim bellekte kalmasın."""
        self.ciz = self.im = None
        self.resim.clear()

    def _dugme(self, s, ad, f, **ek):
        b = QPushButton(ad, autoDefault=False, **ek)
        b.clicked.connect(f)
        s.addWidget(b)
        return b

    def _grup(self, s, secenekler, f):
        g = QButtonGroup(self)
        for i, (ad, deger, ipucu) in enumerate(secenekler):
            g.addButton(self._dugme(s, ad, lambda _, d=deger: f(d), checkable=True, checked=not i, toolTip=ipucu))
        return g

    def sayfa(self, yon):
        if 0 <= self.no + yon < self.adet:
            self.no, self.im = self.no + yon, None
            self.goster()

    def olcu_sec(self, olcu):
        self.olcu = olcu
        self.goster()

    def zemin_sec(self, renk):
        self.zemin = renk
        self.goster()

    def goster(self):
        if self.im is None:
            QApplication.setOverrideCursor(Qt.WaitCursor)
            try:
                self.im = self.ciz(self.no)
            finally:
                QApplication.restoreOverrideCursor()
        w, h, o, ekran = self.im.width(), self.im.height(), self.devicePixelRatioF(), self.alan.maximumViewportSize()
        k = {"sigdir": min(1, (ekran.width() - 48) * o / w, (ekran.height() - 48) * o / h), "tam": 1,
             "baski": self.physicalDpiX() * o / (self.dpi or 1)}[self.olcu]
        im = self.im if k == 1 else self.im.scaled(max(1, round(w * k)), max(1, round(h * k)), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        r = QPixmap.fromImage(im)
        r.setDevicePixelRatio(o)
        self.resim.setPixmap(r)
        self.resim.resize(r.size() / o)
        self.alan.setStyleSheet(f"QScrollArea, QScrollArea > QWidget > QWidget {{ background: {self.zemin}; }}")
        self.bilgi.setText((f"Sayfa {self.no + 1}/{self.adet} · " if self.adet > 1 else "") + f"{w} x {h} piksel"
                           + (f" · {w / self.dpi * 2.54:.1f} x {h / self.dpi * 2.54:.1f} cm" if self.dpi else ""))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.goster()
