# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Saç kenarı inceltme: katman maskesinin kenarında her pikselin ne kadarının konu olduğunu renginden bulur.

Kenarın iki yanındaki kesin konu ve kesin arka plan renkleri çevreye yayılır; aradaki pikselin saydamlığı iki renk arasındaki yeridir.
İki renk birbirine benziyorsa ya da pikselin rengi ikisine de uymuyorsa maskenin kendi değeri korunur. Model kullanmaz."""
import cv2
import numpy as np
from PyQt5.QtCore import QTimer
from PyQt5.QtWidgets import QCheckBox, QDialog, QLabel, QVBoxLayout

import islem
from parcalar import Kaydirici


def genislik(w, h):
    """Fotoğrafın boyuna göre başlangıç genişliği."""
    return min(max(round(max(w, h) / 70), 4), 100)


def _yay(p, kesin, r):
    """Kesin yerlerin rengini çevresine yayar; yakında kesin yer yoksa uzaktakine bakar."""
    k = kesin.astype(np.float32)
    renk = agirlik = None
    for carpan in (1, 2, 4, 12):
        n = 2 * max(1, round(r * carpan)) + 1
        a = cv2.blur(cv2.blur(k, (n, n)), (n, n)) + 1e-9
        c = cv2.blur(cv2.blur(p * k[..., None], (n, n)), (n, n)) / a[..., None]
        if renk is None:
            renk, agirlik = c, np.clip(a / 0.02, 0, 1)
        else:
            renk += (c - renk) * ((1 - agirlik) * np.clip(a / 1e-4, 0, 1))[..., None]
            agirlik = np.maximum(agirlik, np.clip(a / 0.02, 0, 1))
    return renk


def incelt(renk, m, r, guc=100, temizle=False):
    """renk: BGR, m: maske (0..255), r: kenarın iki yanında bakılan yer. (yeni maske, temizlenmiş renk ya da None); kenar yoksa (m, None)."""
    r = max(1, int(r))
    d = np.ones((3, 3), np.uint8)
    genis = cv2.dilate((m > 8).astype(np.uint8), d, iterations=r)
    dar = cv2.erode((m > 247).astype(np.uint8), d, iterations=r, borderType=cv2.BORDER_REPLICATE)
    serit = (genis > 0) & (dar == 0)
    x, y, w, h = cv2.boundingRect(serit.astype(np.uint8))
    if not w or not dar.any() or genis.all():
        return m, None
    pay = 6 * r
    y0, y1, x0, x1 = max(y - pay, 0), min(y + h + pay, m.shape[0]), max(x - pay, 0), min(x + w + pay, m.shape[1])
    kes = slice(y0, y1), slice(x0, x1)
    p, m0, dar, genis, serit = renk[kes], m[kes], dar[kes], genis[kes], serit[kes]
    H, W = m0.shape
    o = min(1.0, 6 / r)  # yayılan renk yumuşaktır, küçükte hesaplanır
    boy = max(1, round(W * o)), max(1, round(H * o))
    k = cv2.resize(p, boy, interpolation=cv2.INTER_AREA).astype(np.float32)
    on = _yay(k, cv2.resize(dar, boy, interpolation=cv2.INTER_NEAREST), r * o)
    arka = _yay(k, cv2.resize(1 - genis, boy, interpolation=cv2.INTER_NEAREST), r * o)
    on, arka = (cv2.resize(v, (W, H), interpolation=cv2.INTER_LINEAR)[serit] for v in (on, arka))
    i = p[serit].astype(np.float32)
    fark = on - arka
    boyu = (fark ** 2).sum(1)
    a = ((i - arka) * fark).sum(1) / (boyu + 1)
    sapma = np.sqrt(((i - arka - fark * np.clip(a, 0, 1)[:, None]) ** 2).sum(1)) / (np.sqrt(boyu) + 1)
    guven = np.clip((np.sqrt(boyu) - 25) / 45, 0, 1) * np.exp(-(sapma / 0.7) ** 2)
    a = np.clip((a - 0.08) / 0.84, 0, 1)
    # Konudan uzaklaştıkça arka plandaki benzer renkler saç sanılmasın
    uzak = cv2.distanceTransform((m0 < 128).astype(np.uint8), cv2.DIST_L2, 3)[serit]
    a *= np.clip((r - uzak) / (0.35 * r), 0, 1)
    ic = cv2.distanceTransform((m0 >= 128).astype(np.uint8), cv2.DIST_L2, 3)[serit]
    a = np.maximum(a, np.clip((ic - 0.65 * r) / (0.35 * r), 0, 1))
    eski = m0[serit].astype(np.float32) / 255
    gri = cv2.cvtColor(p, cv2.COLOR_BGR2GRAY).astype(np.float32)
    yedek = islem.kenara_uydur(m0, gri, 2 * max(2, r // 3) + 1)[serit].astype(np.float32) / 255
    a = eski + (yedek + (a - yedek) * guven - eski) * (guc / 100)
    sonuc = m.copy()
    parca = sonuc[kes]
    parca[serit] = np.clip(a * 255 + 0.5, 0, 255)
    if not temizle:
        return sonuc, None
    # Saydam yerdeki arka plan rengi çıkarılır; çok saydam yerde hesap güvenilmez, konunun rengi kullanılır
    a = np.clip(a, 0, 1)[:, None]
    oz = np.clip((i - (1 - a) * arka) / np.maximum(a, 0.05), 0, 255)
    t = np.clip((a - 0.1) / 0.5, 0, 1)
    oz = on + (oz - on) * t
    temiz = renk.copy()
    temiz[kes][serit] = np.clip(i + (oz - i) * np.clip((1 - a) * 4, 0, 1) * (guc / 100) + 0.5, 0, 255)
    return sonuc, temiz


class SacPenceresi(QDialog):
    """Her değişiklikte dene(genişlik, güç, temizle) çağrılır; tuval arkada canlı güncellenir."""

    def __init__(self, ebeveyn, r, temizle, bagli, dene):
        super().__init__(ebeveyn)
        from katman import _dugmeler  # katman bu modülü kullanıyor
        self.setWindowTitle("Saç kenarını incelt")
        self.setFixedWidth(400)
        self.dene = dene
        self.bekle = QTimer(self, singleShot=True, interval=120, timeout=self.uygula)
        f = QVBoxLayout(self)
        self.genis = Kaydirici("Genişlik", 1, 200, 1, r, arac=True)
        self.genis.setToolTip("Maskenin kenarının iki yanında bakılan yer, piksel. Dışarı taşan saç tellerini içine alacak kadar büyüt")
        self.guc = Kaydirici("Güç", 0, 100, 1, 100, arac=True)
        for k in (self.genis, self.guc):
            k.degisti.connect(lambda _: self.bekle.start())
            f.addWidget(k)
        self.temizle = QCheckBox("Kenara sızan arka plan rengini temizle", checked=temizle)
        self.temizle.toggled.connect(lambda _: self.bekle.start())
        f.addWidget(self.temizle)
        yazi = "Saç, tüy ve kumaş kenarında işe yarar; arka plan düz ve konudan farklı renkteyse en iyi sonucu verir."
        if bagli:
            yazi += "\nRenk temizlenirse katmanın fotoğrafla bağı kopar."
        f.addWidget(QLabel(yazi, objectName="ipucu", wordWrap=True))
        f.addWidget(_dugmeler(self))

    def uygula(self):
        self.bekle.stop()
        self.dene(self.genis.deger(), self.guc.deger(), self.temizle.isChecked())
