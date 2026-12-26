# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Fotoğraftan öğe çıkarma: tıklanan nesne zemini saydam, kırpılmış ayrı bir resim olur. Modeller zeka.py ve arkaplan.py'dedir, internetsiz çalışır."""
import cv2
import numpy as np
from PyQt5.QtCore import QPointF, QRectF, QSize, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QImage, QPainter, QPolygonF
from PyQt5.QtWidgets import QApplication, QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QMessageBox, QPushButton, QVBoxLayout, QWidget

import arkaplan
import tema
import zeka
from katman import BICIM, bos, carp, dizi

UZUN = 1024  # maske modellerinin çalıştığı uzun kenar


def kucult(im):
    """Görüntü -> modele verilen RGB dizi (uzun kenar 1024)."""
    a = dizi(im)[:, :im.width()]
    o = UZUN / max(im.width(), im.height())
    a = cv2.resize(a, (max(1, round(im.width() * o)), max(1, round(im.height() * o))), interpolation=cv2.INTER_AREA if o < 1 else cv2.INTER_LINEAR)
    return cv2.cvtColor(a, cv2.COLOR_BGRA2RGB)


def kes(im, maske):
    """Maskenin gösterdiği yer: kenarı kırpılmış, zemini saydam görüntü; maske boşsa None."""
    w, h = im.width(), im.height()
    o = max(w, h) / max(maske.shape)
    m = cv2.resize(maske, (w, h), interpolation=cv2.INTER_CUBIC if o > 1 else cv2.INTER_AREA)
    if o > 1:  # büyüyen maskenin yumuşayan kenarı yeniden keskinleşir
        m = np.clip((m.astype(np.float32) - 127.5) * min(o, 4) + 127.5, 0, 255).astype(np.uint8)
    x, y, gw, gh = cv2.boundingRect((m > 8).astype(np.uint8))
    if not gw:
        return None
    m, a = m[y:y + gh, x:x + gw], dizi(im)[y:y + gh, x:x + gw].copy()
    # Yarı saydam kenarda eski zeminin rengi kalıp hale yapmasın: renk, nesnenin yanındaki dolu yerinden alınır.
    dolu = (m > 250).astype(np.float32)
    n = 2 * max(2, round(3 * max(o, 1))) + 1
    agirlik = cv2.blur(dolu, (n, n))
    kenar = (m <= 250) & (m > 0) & (agirlik > 0.01)
    if kenar.any():
        renk = cv2.blur(a.astype(np.float32) * dolu[..., None], (n, n))
        a[kenar] = np.clip(renk[kenar] / agirlik[kenar][:, None] + 0.5, 0, 255)
    sonuc = bos(gw, gh)
    dizi(sonuc)[:, :gw] = carp(a, m)
    return sonuc


class Foto(QWidget):
    """Fotoğrafı sığdırır; seçilmeyen yer karanlık durur."""
    tiklandi = pyqtSignal(float, float, bool)  # x ve y uzun kenara bölünmüş, eklenecek mi

    def __init__(self, kucuk):
        super().__init__()
        self.kucuk = kucuk
        self.setMinimumSize(420, 320)
        self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName("Fotoğraf")
        self.goster(None)

    def sizeHint(self):
        return QSize(760, 560)

    def goster(self, maske):
        a = self.kucuk
        if maske is not None:
            g = 0.22 + 0.78 * maske[..., None].astype(np.float32) / 255
            a = (a * g).astype(np.uint8)
        h, w = a.shape[:2]
        self.resim = QImage(a.tobytes(), w, h, w * 3, QImage.Format_RGB888).copy()
        self.cizgi = []
        if maske is not None:
            self.cizgi = cv2.findContours((maske > 127).astype(np.uint8), cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)[0]
        self.update()

    def alan(self):
        b = self.resim.size().scaled(self.size(), Qt.KeepAspectRatio)
        return QRectF((self.width() - b.width()) / 2, (self.height() - b.height()) / 2, b.width(), b.height())

    def paintEvent(self, _):
        c = QPainter(self)
        c.setRenderHints(QPainter.SmoothPixmapTransform | QPainter.Antialiasing)
        r = self.alan()
        c.drawImage(r, self.resim)
        o = r.width() / self.resim.width()
        c.translate(r.topLeft())
        c.setPen(QColor(tema.VURGU))  # nesnenin sınırı
        for k in self.cizgi:
            c.drawPolygon(QPolygonF([QPointF(x * o, y * o) for x, y in k[:, 0]]))
        c.end()

    def mousePressEvent(self, e):
        r = self.alan()
        if e.button() == Qt.LeftButton and r.contains(QPointF(e.pos())):
            u = max(r.width(), r.height())
            self.tiklandi.emit((e.x() - r.x()) / u, (e.y() - r.y()) / u, not e.modifiers() & Qt.AltModifier)


class CikarPenceresi(QDialog):
    """Nesnelere tıklanır; Tamam deyince sonuç self.sonuc'tadır."""

    def __init__(self, ebeveyn, im):
        super().__init__(ebeveyn)
        self.setWindowTitle("Görselden öğe çıkar")
        self.im, self.sonuc = im.convertToFormat(BICIM), None
        self.kucuk, self.adimlar = kucult(self.im), []  # her adım o ana kadarki maskenin tamamı
        d = QVBoxLayout(self)
        d.setSpacing(10)
        self.bilgi = QLabel(wordWrap=True)
        d.addWidget(self.bilgi)
        self.foto = Foto(self.kucuk)
        self.foto.tiklandi.connect(self.tikla)
        d.addWidget(self.foto, 1)
        s = QHBoxLayout()
        self.konu_d = QPushButton(tema.simge("konu"), " Konuyu kendisi bulsun")
        self.konu_d.setToolTip("Öne çıkan kişiyi ya da nesneyi seçer")
        self.konu_d.clicked.connect(self.konu)
        self.geri_d = QPushButton(tema.simge("geri"), " Son tıklamayı geri al")
        self.geri_d.setShortcut("Ctrl+Z")
        self.geri_d.clicked.connect(self.geri)
        for b in (self.konu_d, self.geri_d):
            b.setAutoDefault(False)
            s.addWidget(b)
        s.addStretch(1)
        k = QDialogButtonBox()
        self.tamam = k.addButton("Öğe yap", QDialogButtonBox.AcceptRole)
        self.tamam.setObjectName("ana")
        k.addButton("Vazgeç", QDialogButtonBox.RejectRole)
        k.accepted.connect(self._bitir)
        k.rejected.connect(self.reject)
        s.addWidget(k)
        d.addLayout(s)
        self._goster()

    def _goster(self, uyari=None):
        m = self.adimlar[-1] if self.adimlar else None
        self.foto.goster(m)
        self.tamam.setEnabled(m is not None)
        self.geri_d.setEnabled(m is not None)
        self.bilgi.setText(uyari or ("Eksik kalan yere de tıkla. Fazla yeri Alt basılıyken tıklayıp çıkar." if m is not None else
                                     "Fotoğraftan almak istediğin nesneye tıkla. İlk tıklama birkaç saniye sürebilir."))

    def _bul(self, f, birlestir, yok):
        """f() maskeyi bulur; birlestir(eski, yeni) yeni adım olur."""
        QApplication.setOverrideCursor(Qt.WaitCursor)
        hata = m = None
        try:
            m = f()
        except Exception as e:  # model dosyası bozuk ya da bellek yetmedi
            hata = str(e) or type(e).__name__
        finally:
            QApplication.restoreOverrideCursor()
        if hata:
            QMessageBox.warning(self, "Nesne bulunamadı", hata)
            return
        eski = self.adimlar[-1] if self.adimlar else np.zeros(self.kucuk.shape[:2], np.uint8)
        yeni = None if m is None else birlestir(eski, m)
        if yeni is None or not (yeni > 127).any():
            self._goster(yok)
            return
        self.adimlar.append(yeni)
        self._goster()

    def tikla(self, x, y, ekle=True):
        if not ekle and not self.adimlar:
            ekle = True
        self._bul(lambda: zeka.tiklanan(self.kucuk, [[x, y, True]]), np.maximum if ekle else lambda a, b: np.minimum(a, 255 - b),
                  "Burada nesne bulunamadı ya da seçimde bir şey kalmıyor. Başka bir yere tıkla.")

    def konu(self):
        self._bul(lambda: arkaplan.konu_maskesi(self.kucuk), np.maximum, "Öne çıkan bir konu bulunamadı. İstediğin nesneye tıkla.")

    def geri(self):
        del self.adimlar[-1:]
        self._goster()

    def _bitir(self):
        self.sonuc = kes(self.im, self.adimlar[-1])
        if self.sonuc is not None:
            self.accept()
        else:
            self._goster("Seçim çok küçük, öğe çıkmadı. Nesnenin başka yerine de tıkla.")
