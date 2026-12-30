# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Ülgen'in karışım kipleri. Qt'nin bildikleri çizerken, bilmedikleri (HESAP) burada piksel piksel hesaplanır. Görüntüler önceden çarpılmış BGRA, uint8."""
from functools import lru_cache

import cv2
import numpy as np
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QPainter
from PyQt5.QtWidgets import QComboBox

import dil
from islem import _havuz

KARE = 256
QT = {"Renk yakma": QPainter.CompositionMode_ColorBurn, "Işık ekle": QPainter.CompositionMode_Plus, "Dışlama": QPainter.CompositionMode_Exclusion}
OBEKLER = (  # listedeki sırası
    ("", ("Normal",)),
    ("Koyulaştırır", ("Koyu olan", "Çarp (koyulaştır)", "Renk yakma", "Doğrusal yakma", "Koyu renk")),
    ("Açar", ("Açık olan", "Ekran (aç)", "Renk soldurma", "Işık ekle", "Açık renk")),
    ("Kontrastı değiştirir", ("Kaplama", "Yumuşak ışık", "Sert ışık", "Canlı ışık", "Doğrusal ışık", "Nokta ışık", "Sert karışım")),
    ("Farkını alır", ("Fark", "Dışlama", "Çıkar", "Böl")),
    ("Yalnız bir özelliğini verir", ("Yalnız ton", "Yalnız doygunluk", "Yalnız renk", "Yalnız parlaklık")))


def _yak(b, s):
    return np.where(b >= 1, 1, np.where(s <= 0, 0, 1 - np.minimum(1, (1 - b) / np.maximum(s, 1e-6))))


def _soldur(b, s):
    return np.where(b <= 0, 0, np.where(s >= 1, 1, np.minimum(1, b / np.maximum(1 - s, 1e-6))))


KANAL = {  # her kanal kendi başına: (alttaki, üstteki) 0..1
    "Doğrusal yakma": lambda b, s: b + s - 1,
    "Canlı ışık": lambda b, s: np.where(s <= 0.5, _yak(b, 2 * s), _soldur(b, 2 * s - 1)),
    "Doğrusal ışık": lambda b, s: b + 2 * s - 1,
    "Nokta ışık": lambda b, s: np.where(s <= 0.5, np.minimum(b, 2 * s), np.maximum(b, 2 * s - 1)),
    "Sert karışım": lambda b, s: (b + s >= 1).astype(float),
    "Çıkar": lambda b, s: b - s,
    "Böl": lambda b, s: np.where(s <= 0, np.where(b <= 0, 0, 1), b / np.maximum(s, 1e-6))}


@lru_cache(None)
def _tablo(ad):
    """65536 girişlik tablo: alttaki * 256 + üstteki -> sonuç."""
    x = np.arange(256) / 255
    return (np.clip(KANAL[ad](x[:, None], x[None]), 0, 1) * 255).round().astype(np.uint8).ravel()


def _parlaklik(a):
    return a @ np.float32([0.11, 0.59, 0.3])  # BGR


def _parlaklik_ver(a, l):
    """Rengi bu parlaklığa getirir; taşan renk griye doğru çekilir."""
    a = a + (l - _parlaklik(a))[..., None]
    l, az, cok = l[..., None], a.min(-1, keepdims=True), a.max(-1, keepdims=True)
    a = np.where(az < 0, l + (a - l) * l / np.maximum(l - az, 1e-6), a)
    return np.where(cok > 255, l + (a - l) * (255 - l) / np.maximum(cok - l, 1e-6), a)


def _doygunluk(a):
    return a.max(-1) - a.min(-1)


def _doygunluk_ver(a, s):
    az, fark = a.min(-1, keepdims=True), _doygunluk(a)[..., None]
    return np.where(fark > 0, (a - az) * s[..., None] / np.maximum(fark, 1e-6), 0)


RENK = {  # üç kanal birlikte: (alttaki, üstteki) BGR float32, 0..255
    "Koyu renk": lambda b, s: np.where((_parlaklik(s) < _parlaklik(b))[..., None], s, b),
    "Açık renk": lambda b, s: np.where((_parlaklik(s) > _parlaklik(b))[..., None], s, b),
    "Yalnız ton": lambda b, s: _parlaklik_ver(_doygunluk_ver(s, _doygunluk(b)), _parlaklik(b)),
    "Yalnız doygunluk": lambda b, s: _parlaklik_ver(_doygunluk_ver(b, _doygunluk(s)), _parlaklik(b)),
    "Yalnız renk": lambda b, s: _parlaklik_ver(s, _parlaklik(b)),
    "Yalnız parlaklık": lambda b, s: _parlaklik_ver(b, _parlaklik(s))}
HESAP = {*KANAL, *RENK}


def _duz(a):
    """Önceden çarpılmış BGRA'nın gerçek rengi."""
    alfa = a[..., 3:]
    return a[..., :3] if alfa.min() == 255 else np.minimum(a[..., :3] * (255 / np.maximum(alfa, 1).astype(np.float32)), 255).round().astype(np.uint8)


def _kare(alt, ust, ad, opaklik):
    if not ust[..., 3].any():
        return
    b, s = _duz(alt), _duz(ust)
    r = np.take(_tablo(ad), (b.astype(np.uint16) << 8) | s) if ad in KANAL else np.clip(RENK[ad](b.astype(np.float32), s.astype(np.float32)), 0, 255)
    ust = ust * np.float32(opaklik)
    ab, au = alt[..., 3:] * np.float32(1 / 255), ust[..., 3:] * np.float32(1 / 255)
    y = alt * (1 - au)
    if ab.min() < 1:
        y += ust * (1 - ab)
    y[..., :3] += au * ab * r
    y[..., 3:] += 255 * au * ab
    alt[:] = np.minimum(y + 0.5, 255).astype(np.uint8)


def uygula(alt, ust, ad, opaklik=1.0):
    """ust'ü alt'ın üstüne HESAP'taki kiple karıştırır; aynı boydalar, alt yerinde değişir."""
    h, w = alt.shape[:2]
    yerler = [(slice(j, j + KARE), slice(i, i + KARE)) for j in range(0, h, KARE) for i in range(0, w, KARE)]
    list(_havuz.map(lambda y: _kare(alt[y], ust[y], ad, opaklik), yerler))


class Secici(QComboBox):
    """Kipler öbek öbek; üstünde gezilen kip tuvalde denenir, liste kapanınca eskisi döner."""
    acildi, kapandi, denendi = pyqtSignal(), pyqtSignal(), pyqtSignal(str)

    def doldur(self, aciklama):
        for baslik, adlar in OBEKLER:
            if baslik:
                self.addItem(baslik)
                self.model().item(self.count() - 1).setFlags(Qt.NoItemFlags)
            for ad in adlar:
                self.addItem(ad)
                self.setItemData(self.count() - 1, dil.c(aciklama[ad]), Qt.ToolTipRole)
        self.highlighted[int].connect(self._gezildi)
        self.acik = False

    def _gezildi(self, i):
        if self.acik:
            self.denendi.emit(self.itemText(i))

    def showPopup(self):
        self.acildi.emit()
        self.acik = True
        super().showPopup()

    def hidePopup(self):
        if self.acik:
            self.acik = False
            self.kapandi.emit()
        super().hidePopup()
