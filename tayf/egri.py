# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Eğri hesabı: yolun üzerinde yürüme ve yola oturan yazı. Arayüzü bilmez."""
import math
import unicodedata

import numpy as np
from PyQt5.QtCore import QPointF, Qt
from PyQt5.QtGui import QFontMetricsF, QPainterPath, QTransform


class Iz:
    """Kırık çizgiye inmiş yol; uzunluğuna göre yer ve yön verir. Kapalıysa başa döner, açıksa ucundan aynı yönde sürer."""

    def __init__(self, n, kapali=False):
        n = np.asarray(n, float).reshape(-1, 2)
        if kapali and len(n) > 1 and np.hypot(*(n[0] - n[-1])) > 1e-6:
            n = np.vstack([n, n[:1]])
        uz = np.hypot(*np.diff(n, axis=0).T) if len(n) > 1 else np.zeros(0)
        kalan = np.r_[True, uz > 1e-9]
        self.n, self.kapali = n[kalan], kapali
        self.yer = np.r_[0.0, np.cumsum(uz[kalan[1:]])]
        self.boy = float(self.yer[-1])

    def nokta(self, s):
        s = np.asarray(s, float)
        if self.boy <= 0:
            return np.broadcast_to(self.n[0], (*s.shape, 2)) + np.stack([s, 0 * s], -1)
        if self.kapali:
            s = s % self.boy
        ic = np.stack([np.interp(s, self.yer, self.n[:, i]) for i in (0, 1)], -1)
        for tasan, a, b in ((np.minimum(s, 0), 0, 1), (np.maximum(s - self.boy, 0), -2, -1)):
            d = self.n[b] - self.n[a]
            ic = ic + tasan[..., None] * d / np.hypot(*d)
        return ic


def izler(yol):
    """QPainterPath'in parçaları, Iz olarak."""
    sonuc = []
    for p in yol.toSubpathPolygons(QTransform.fromScale(8, 8)):
        n = np.array([[q.x(), q.y()] for q in p]) / 8
        if len(n) > 1:
            sonuc.append(Iz(n, len(n) > 2 and np.hypot(*(n[0] - n[-1])) < 1e-3))
    return sonuc


def tasi(yollar, T):
    """Yolların noktaları ve tutamaçları, T ile taşınmış yeni listede."""
    def yon(x, y):
        return T.m11() * x + T.m21() * y, T.m12() * x + T.m22() * y
    return [{"kapali": y["kapali"], "n": [[*((q := T.map(QPointF(*n[:2]))).x(), q.y()), *yon(*n[2:4]), *yon(*n[4:])] for n in y["n"]]} for y in yollar]


def uzun_iz(yol):
    """Yazının oturacağı parça: en uzunu; yoksa None."""
    return max(izler(yol), key=lambda z: z.boy, default=None)


def yazi_yeri(yol):
    """Yazının yoldaki ilk yeri: (ortasının yolun yüzde kaçında olduğu, ters mi). Kapalı şekilde en üstte durur; iki durumda da düz okunur."""
    z = uzun_iz(yol)
    if not z or z.boy <= 0:
        return 50.0, False
    s = np.linspace(0, z.boy, 721)
    orta = s[z.nokta(s)[:, 1].argmin()] if z.kapali else z.boy / 2
    a, b = z.nokta(np.array([orta - z.boy * 0.02, orta + z.boy * 0.02]))
    ters = bool(b[0] < a[0])
    oran = orta / z.boy * 100
    return float(100 - oran if ters else oran) % 100, ters


def yola_yaz(metin, font, yol, bas, ters, uzak):
    """Harfleri yola dizer; harfler bükülmez, tek tek döner. bas: yazının ortası, yolun yüzdesi; uzak: yoldan uzaklık, piksel. Son satır yola en yakındır."""
    sonuc, z = QPainterPath(), uzun_iz(yol)
    sonuc.setFillRule(Qt.WindingFill)
    if not z:
        return sonuc
    if ters:
        z = Iz(z.n[::-1], z.kapali)
    olcu, satirlar = QFontMetricsF(font), unicodedata.normalize("NFC", metin).split("\n")
    for i, satir in enumerate(satirlar):
        ilk, ust = z.boy * bas / 100 - olcu.horizontalAdvance(satir) / 2, uzak + (len(satirlar) - 1 - i) * olcu.lineSpacing()
        for j, harf in enumerate(satir):
            sol, sag = (olcu.horizontalAdvance(satir[:n]) for n in (j, j + 1))
            if harf.isspace() or sag <= sol:
                continue
            a, orta, b = z.nokta(ilk + np.array([sol, (sol + sag) / 2, sag]))
            d = b - a if np.hypot(*(b - a)) > 1e-6 else np.array([1.0, 0.0])
            T, h = QTransform().translate(*orta).rotate(math.degrees(math.atan2(d[1], d[0]))), QPainterPath()
            h.addText(-(sag - sol) / 2, -ust, font, harf)
            sonuc.addPath(T.map(h))
    return sonuc
