# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Önizleme: dört bölümün de çıktısını panelsiz, kılavuzsuz, tam ekran gösterir. Resim, dışa aktarmadakiyle aynı yoldan üretilir;
aktarma penceresinde seçilen çerçeve, filigran ve boy burada yoktur."""
import math

import cv2
import numpy as np
from PIL import Image
from PyQt5.QtCore import QRectF, Qt, QTimer
from PyQt5.QtGui import QColor, QImage, QKeySequence, QPainter, QPixmap
from PyQt5.QtWidgets import QApplication, QButtonGroup, QDialog, QHBoxLayout, QLabel, QPushButton, QScrollArea, QShortcut, QVBoxLayout, QWidget

import tema

ZEMINLER = (("Koyu", "#1b1b1b"), ("Gri", "#8a8a8a"), ("Beyaz", "#ffffff"))


def kure_bak(a, w, h, yon, egim, aci):
    """360° fotoğrafın (eni boyunun iki katı, RGB) içinden w x h görünüş. yon, egim: bakılan yer (derece); aci: yatay görüş açısı."""
    H, W = a.shape[:2]
    f = w / 2 / math.tan(math.radians(aci) / 2)
    x, y = np.arange(w, dtype=np.float32)[None] + 0.5 - w / 2, np.arange(h, dtype=np.float32)[:, None] + 0.5 - h / 2
    c, s = math.cos(math.radians(egim)), math.sin(math.radians(egim))  # artı eğim yukarı bakar
    asagi, ileri = y * c - f * s, y * s + f * c
    boylam = np.arctan2(x, ileri) + math.radians(yon)
    enlem = np.arctan2(asagi, np.hypot(x, ileri))
    mx = (boylam / (2 * math.pi) + 0.5) % 1 * W - 0.5
    my = np.clip((enlem / math.pi + 0.5) * H - 0.5, 0, H - 1)
    mx, my = np.broadcast_arrays(mx, my)
    return cv2.remap(a, mx.astype(np.float32), my.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)


class Kure(QWidget):
    """360° fotoğrafın içinde sürükleyerek gezme."""
    def __init__(self):
        super().__init__(cursor=Qt.OpenHandCursor)
        self.a = self.son = None
        self.yon, self.egim, self.aci = 0.0, 0.0, 90.0
        self.netles = QTimer(self, singleShot=True, interval=120, timeout=self.update)

    def yaz(self, im):
        """im: QImage ya da None. Büyük fotoğraf küçültülür: ekranda fazlası görünmez."""
        if im is not None:
            if im.width() > 8192:
                im = im.scaled(8192, 4096, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
            im = im.convertToFormat(QImage.Format_RGB888)
            im = np.frombuffer(im.constBits().asarray(im.sizeInBytes()), np.uint8).reshape(im.height(), im.bytesPerLine())[:, :im.width() * 3].reshape(im.height(), -1, 3).copy()  # QImage silinince belleği de gider
        self.a = im
        self.update()

    def paintEvent(self, _):
        if self.a is None:
            return
        k = self.devicePixelRatioF() * (0.5 if self.netles.isActive() else 1)  # gezerken yarım boyda çizilir, durunca netleşir
        r = kure_bak(self.a, max(1, round(self.width() * k)), max(1, round(self.height() * k)), self.yon, self.egim, self.aci)
        c = QPainter(self)
        c.setRenderHint(QPainter.SmoothPixmapTransform)
        c.drawImage(QRectF(self.rect()), QImage(r.tobytes(), r.shape[1], r.shape[0], 3 * r.shape[1], QImage.Format_RGB888))

    def _bak(self, yon, egim, aci):
        self.yon, self.egim, self.aci = (yon + 180) % 360 - 180, min(max(egim, -90), 90), min(max(aci, 30), 120)
        self.netles.start()
        self.update()

    def mousePressEvent(self, e):
        self.son = e.localPos()
        self.setCursor(Qt.ClosedHandCursor)

    def mouseMoveEvent(self, e):
        if self.son is not None:
            d, self.son, k = e.localPos() - self.son, e.localPos(), self.aci / max(1, self.width())
            self._bak(self.yon - d.x() * k, self.egim + d.y() * k, self.aci)

    def mouseReleaseEvent(self, _):
        self.son = None
        self.setCursor(Qt.OpenHandCursor)

    def wheelEvent(self, e):
        self._bak(self.yon, self.egim, self.aci * 0.9 ** (e.angleDelta().y() / 120))


class Onizleme(QDialog):
    def __init__(self, ebeveyn, ad, ciz, adet=1, no=0, dpi=None, prova=None):
        """ciz(sıra) -> tam boy QImage. dpi verilirse kâğıttaki gerçek boyu da gösterilir. prova: (matbaa profili ya da None, adı); verilirse baskı rengi de görülür."""
        super().__init__(ebeveyn)
        self.setWindowTitle(f"Önizleme - {ad}")
        self.ciz, self.adet, self.no, self.dpi, self.im, self.olcu, self.zemin = ciz, adet, no, dpi, None, "sigdir", ZEMINLER[0][1]
        self.prova, self.baskida, self.oran = prova, False, 0.0
        self.resim = QLabel(alignment=Qt.AlignCenter)
        self.alan = QScrollArea(alignment=Qt.AlignCenter)
        self.alan.setFrameShape(QScrollArea.NoFrame)
        self.alan.setWidget(self.resim)
        self.kure = Kure()
        self.kure.hide()
        self.bilgi = QLabel()
        d = QVBoxLayout(self)
        d.setContentsMargins(0, 0, 0, 0)
        d.setSpacing(0)
        s = QHBoxLayout()
        s.setContentsMargins(16, 10, 16, 10)
        s.setSpacing(6)
        d.addLayout(s)
        d.addWidget(self.alan, 1)
        d.addWidget(self.kure, 1)
        s.addWidget(self.bilgi)
        s.addStretch(1)
        if adet > 1:
            for yon, yazi, tuslar in ((-1, "Önceki sayfa", ("Left", "PgUp")), (1, "Sonraki sayfa", ("Right", "PgDown"))):
                self._dugme(s, yazi, lambda _, y=yon: self.sayfa(y))
                for t in tuslar:
                    QShortcut(QKeySequence(t), self, lambda y=yon: self.sayfa(y))
            s.addSpacing(16)
        self.olculer = self._grup(s, [("Sığdır", "sigdir", "Ekrana sığdır"), ("%100", "tam", "Her piksel ekranda bir nokta: netliği böyle denetle")]
                                  + ([("Baskı boyu", "baski", "Kâğıttaki gerçek boyu. Ekranın kendi ölçüsünü yanlış bildiriyorsa yaklaşık olur")] if dpi else [])
                                  + [("360°", "kure", "Telefonun ya da 360° kameranın küre fotoğrafının içinde gez: sürükle, tekerlekle yaklaş")], self.olcu_sec)
        self.kure_d = self.olculer.buttons()[-1]
        if prova:
            s.addSpacing(16)
            self.baski_d = self._dugme(s, "Baskı rengi", self.baski_sec, checkable=True, enabled=bool(prova[0]), toolTip=(
                f"Renkler kâğıtta böyle görünür: {prova[1]}. Parlak mavi, yeşil ve turuncu baskıda solar." if prova[0] else
                "Önce Dosya > Matbaa renk profili ile matbaanın verdiği profili seç."))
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
        self.kure.yaz(None)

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

    def baski_sec(self, acik):
        self.baskida, self.im = acik, None
        self.goster()

    def _baski_rengi(self, im):
        import matbaa
        im = im.convertToFormat(QImage.Format_RGB888)
        w, h, satir = im.width(), im.height(), im.bytesPerLine()
        yeni, self.oran = matbaa.prova(Image.frombuffer("RGB", (w, h), im.constBits().asstring(im.sizeInBytes()), "raw", "RGB", satir, 1), self.prova[0])
        return QImage(yeni.tobytes(), w, h, 3 * w, QImage.Format_RGB888).copy()

    def goster(self):
        if self.im is None:
            QApplication.setOverrideCursor(Qt.WaitCursor)
            try:
                self.im = self.ciz(self.no)
                if self.baskida:
                    self.im = self._baski_rengi(self.im)
            finally:
                QApplication.restoreOverrideCursor()
        kure = abs(self.im.width() / self.im.height() - 2) < 0.02 and self.im.width() >= 1000  # tam küre fotoğrafının eni boyunun iki katıdır
        self.kure_d.setVisible(kure)
        if self.olcu == "kure" and not kure:  # öteki sayfaya geçildi
            self.olculer.buttons()[0].click()
            return
        self.alan.setVisible(self.olcu != "kure")
        self.kure.setVisible(self.olcu == "kure")
        if self.olcu == "kure":
            self.kure.yaz(self.im)
            self.bilgi.setText("Gezmek için sürükle, yaklaşmak için tekerleği çevir")
            return
        self.kure.yaz(None)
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
                           + (f" · {w / self.dpi * 2.54:.1f} x {h / self.dpi * 2.54:.1f} cm" if self.dpi else "")
                           + (f" · Sayfanın %{math.ceil(self.oran * 100)} kadarı baskıda belirgin değişir" if self.baskida and self.oran >= 0.005 else ""))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.goster()
