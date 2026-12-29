# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Parlaklığa göre karıştırma (Blend If): katmanın yalnız kendi ya da altındakilerin parlaklığı bir aralıktayken görünmesi.

Katman.sinir: {"kanal": KANALLAR'dan, "ust": [koyu, açık, yumuşaklık], "alt": [koyu, açık, yumuşaklık]}; ust katmanın kendisi, alt altındakiler.
koyu'dan karanlık ve açık'tan aydınlık yer gizlenir, yumuşaklık kadar tonda yavaşça kaybolur."""
import cv2
import numpy as np
from PyQt5.QtCore import QTimer
from PyQt5.QtWidgets import QComboBox, QDialog, QFormLayout, QLabel, QVBoxLayout

from parcalar import Kaydirici, kart

KANALLAR = {"gri": "Parlaklık", "k": "Kırmızı", "y": "Yeşil", "m": "Mavi"}
DUZ = [0, 255, 0]


def oku(d):
    """Dosyadan ya da pencereden gelen değer; geçersizse ya da hiçbir şeyi gizlemiyorsa None."""
    if not isinstance(d, dict):
        return None
    y = {"kanal": d.get("kanal") if d.get("kanal") in KANALLAR else "gri"}
    for ad in ("ust", "alt"):
        L = d.get(ad)
        if not (isinstance(L, (list, tuple)) and len(L) == 3 and all(type(v) in (int, float) and v == v for v in L)):
            L = DUZ
        y[ad] = [int(min(max(v, 0), 255)) for v in L]
    return y if any(y[ad][:2] != DUZ[:2] for ad in ("ust", "alt")) else None


def tablo(koyu, acik, yumusak):
    """Ton (0..255) -> görünürlük (0..255)."""
    x, y = np.arange(256, dtype=np.float32), max(yumusak, 1)
    return (np.clip(np.minimum((x - koyu) / y + 1, (acik - x) / y + 1), 0, 1) * 255).round().astype(np.uint8)


def _ton(a, kanal):
    """Önceden çarpılmış BGRA'nın gerçek tonu."""
    g = cv2.cvtColor(a, cv2.COLOR_BGRA2GRAY) if kanal == "gri" else cv2.extractChannel(a, "myk".index(kanal))
    alfa = cv2.extractChannel(a, 3)
    return g if alfa.min() == 255 else cv2.divide(g, alfa, scale=255)  # boş yer 0 olur


def maske(ust, alt, d):
    """Görünürlük (0..255). ust None ise (ayar katmanı) yalnız alttakine bakılır. Altta bir şey yoksa oradaki sınır işlemez."""
    m = np.full(alt.shape[:2], 255, np.uint8)
    if ust is not None and d["ust"][:2] != DUZ[:2]:
        m = cv2.LUT(_ton(ust, d["kanal"]), tablo(*d["ust"]))
    if d["alt"][:2] != DUZ[:2]:
        n = cv2.LUT(_ton(alt, d["kanal"]), tablo(*d["alt"]))
        n[alt[..., 3] == 0] = 255
        m = cv2.multiply(m, n, scale=1 / 255)
    return m


class SinirPenceresi(QDialog):
    """Her değişiklikte dene(sinir ya da None) çağrılır; tuval arkada canlı güncellenir."""

    def __init__(self, ebeveyn, d, ayar, dene):
        super().__init__(ebeveyn)
        from katman import _dugmeler  # katman bu modülü kullanıyor
        self.setWindowTitle("Parlaklığa göre karıştır")
        self.setFixedWidth(400)
        self.dene, self.kaydirici = dene, {}
        d = d or {"kanal": "gri", "ust": [0, 255, 40], "alt": [0, 255, 40]}
        self.bekle = QTimer(self, singleShot=True, interval=30, timeout=lambda: self.dene(self.deger()))
        f = QVBoxLayout(self)
        self.kanal = QComboBox()
        for k, ad in KANALLAR.items():
            self.kanal.addItem(ad, k)
        self.kanal.setCurrentIndex(self.kanal.findData(d["kanal"]))
        self.kanal.activated.connect(lambda _: self.bekle.start())
        s = QFormLayout()
        s.addRow("Bakılacak ton", self.kanal)
        f.addLayout(s)
        for ad, baslik in (("ust", "Bu katman"), ("alt", "Altındaki katmanlar")):
            g = kart(f, baslik)
            self.kaydirici[ad] = []
            for (yazi, ilk), v in zip((("Koyu yerleri gizle", 0), ("Açık yerleri gizle", 0), ("Yumuşak geçiş", 40)), (d[ad][0], 255 - d[ad][1], d[ad][2])):
                k = Kaydirici(yazi, 0, 255, 1, ilk, arac=True)
                k.ad.setFixedWidth(130)
                k.yaz(v)
                k.degisti.connect(lambda _: self.bekle.start())
                g.addWidget(k)
                self.kaydirici[ad].append(k)
            if ad == "ust":
                g.parentWidget().setHidden(ayar)
        f.addWidget(QLabel("Pikseller silinmez; kaydırıcılar sıfırlanınca hepsi geri gelir.", objectName="ipucu"))
        f.addWidget(_dugmeler(self))

    def deger(self):
        return oku({"kanal": self.kanal.currentData(), **{ad: [L[0].deger(), 255 - L[1].deger(), L[2].deger()] for ad, L in self.kaydirici.items()}})
