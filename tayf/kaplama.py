# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Katman efektlerinden geçiş ve desen kaplamanın resmi: katmanın üstüne aynı yerinde boyanan renkler."""
import math
from functools import lru_cache

import cv2
import numpy as np
from PyQt5.QtCore import QRectF
from PyQt5.QtGui import QBrush, QPainter, QTransform

import desen


def gecis(w, h, kutu, renk, renk2, aci, daire):
    """w x h BGR float; kutu (x, y, en, boy) içinde renk'ten renk2'ye. aci: 0 soldan sağa, 90 aşağıdan yukarı."""
    x0, y0, en, boy = kutu
    x = (np.arange(w, dtype=np.float32) + 0.5 - x0 - en / 2)[None]
    y = (np.arange(h, dtype=np.float32) + 0.5 - y0 - boy / 2)[:, None]
    if daire:
        t = np.sqrt(x * x + y * y) / max(math.hypot(en, boy) / 2, 1e-3)
    else:
        c, s = math.cos(math.radians(aci)), -math.sin(math.radians(aci))
        t = (x * np.float32(c) + y * np.float32(s)) / max(abs(en * c) + abs(boy * s), 1e-3) + np.float32(0.5)
    t = np.clip(t, 0, 1, dtype=np.float32)
    return cv2.merge([a + (b - a) * t for a, b in zip(np.float32(renk), np.float32(renk2))])


@lru_cache(32)
def _karo(ad, renk, olcek):
    """Döşenince boşluksuz tekrar eden resim ve gerçek boyu; tuğla dizilişte iki sıradır. olcek: çözünürlük."""
    from katman import bos, desen_boyalari  # katman efekti, efekt bunu kullanıyor
    d = desen.hazir(ad, renk)
    en, boy = d["w"], d["h"] * (2 if d["tugla"] else 1)
    im = bos(max(1, math.ceil(en * olcek)), max(1, math.ceil(boy * olcek)))
    c = QPainter(im)
    c.setRenderHint(QPainter.Antialiasing)
    c.scale(im.width() / en, im.height() / boy)
    for j in range(-1, 4):
        kay = d["w"] / 2 if d["tugla"] and j % 2 else 0
        for i in range(-1, 3):
            T = QTransform.fromTranslate((i + 0.5) * d["w"] - kay, (j + 0.5) * d["h"])
            for yol, firca, o in desen_boyalari(d):
                c.setOpacity(o)
                c.fillPath(T.map(yol), firca)
    c.end()
    return im, en, boy


def doseme(w, h, kutu, ad, renk, s):
    """w x h, önceden çarpılmış BGRA; desen kutunun köşesinden başlar. s: desenin bir birimi kaç piksel."""
    from katman import bos, dizi
    s = max(s, 0.02)
    cozunurluk = 2.0 ** math.ceil(math.log2(min(max(s, 0.125), 8)))  # yakınlaştırırken her adımda yeniden çizilmesin
    im, en, boy = _karo(ad, renk, cozunurluk)
    n = 0
    while cozunurluk / s > 2 and min(im.width(), im.height()) > 2 and n < 6:  # çok küçültülen desen karıncalanmasın
        im, cozunurluk, n = im.scaled(max(1, im.width() // 2), max(1, im.height() // 2), 0, 1), cozunurluk / 2, n + 1
    sonuc = bos(w, h)
    b = QBrush(im)
    b.setTransform(QTransform.fromTranslate(kutu[0], kutu[1]).scale(en * s / im.width(), boy * s / im.height()))
    c = QPainter(sonuc)
    c.setRenderHint(QPainter.SmoothPixmapTransform)
    c.fillRect(QRectF(0, 0, w, h), b)
    c.end()
    return dizi(sonuc)[:, :w]
