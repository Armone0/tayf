# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Ülgen'in aç / koyulaştır fırçası. Tek vuruşta aynı yerden kaç kez geçilirse geçilsin Güç'ten fazlası olmaz: her yer vuruşun başındaki
resimden hesaplanır. Işık eğriyle değişir; siyah ve beyaz patlamaz, renk kirlenmez. Görüntüler önceden çarpılmış BGRA, uint8."""
import math
from functools import lru_cache

import cv2
import numpy as np

YERLER = (("Her yer", "her"), ("Koyu yerler", "koyu"), ("Açık yerler", "acik"))


@lru_cache(None)
def _tablo(koyult, yer):
    """[etki * 256 + değer] -> yeni değer."""
    s, v = np.arange(256)[:, None] / 255, np.arange(256)[None] / 255
    if yer == "acik":  # eğri beyaza yakın yerleri oynatmaz, burada çarpılır
        a = v * (1 - 0.5 * s if koyult else 1 + 0.5 * s)
    else:
        a = v ** (2.0 ** (1.5 * s if koyult else -1.5 * s))
    return np.uint8(np.clip(a, 0, 1) * 255 + 0.5).ravel()


@lru_cache(None)
def _agirlik(yer):
    y = np.arange(256) / 255
    return {"her": np.ones(256), "koyu": (1 - y) ** 2, "acik": y ** 2}[yer].astype(np.float32)


class Vurus:
    """Basıp bırakana kadar süren tek vuruş; a yerinde değişir."""

    def __init__(self, a, koyult, yer, guc, yumusak, secim=None):
        self.a, self.once, self.maske = a, a.copy(), np.zeros(a.shape[:2], np.uint8)
        self.tablo, self.agirlik = _tablo(koyult, yer), _agirlik(yer)
        self.guc, self.yumusak, self.secim = guc, yumusak, secim

    def cizgi(self, p, q, r0, r1, g0=1.0, g1=1.0):
        """p'den q'ya: yarıçap r0'dan r1'e, basınç g0'dan g1'e değişir."""
        r, (h, w) = max(r0, r1) + 1, self.maske.shape
        x0, x1 = max(0, math.floor(min(p[0], q[0]) - r)), min(w, math.ceil(max(p[0], q[0]) + r))
        y0, y1 = max(0, math.floor(min(p[1], q[1]) - r)), min(h, math.ceil(max(p[1], q[1]) + r))
        if x0 >= x1 or y0 >= y1:
            return
        x, y = np.arange(x0, x1, dtype=np.float32)[None] + 0.5 - p[0], np.arange(y0, y1, dtype=np.float32)[:, None] + 0.5 - p[1]
        dx, dy = q[0] - p[0], q[1] - p[1]
        t = np.clip((x * dx + y * dy) / max(dx * dx + dy * dy, 1e-9), 0, 1)
        uz = np.sqrt((x - t * dx) ** 2 + (y - t * dy) ** 2)
        yaricap = r0 + (r1 - r0) * t
        ic = yaricap * min(0.98, 1 - self.yumusak * 0.98)
        m = np.clip((yaricap - uz) / np.maximum(yaricap - ic, 1.0), 0, 1)
        m = m * m * (3 - 2 * m) * (g0 + (g1 - g0) * t)
        yer = slice(y0, y1), slice(x0, x1)
        eski = self.maske[yer]
        yeni = np.maximum(eski, np.uint8(m * 255 + 0.5))
        satir = np.flatnonzero((yeni != eski).any(1))
        if not len(satir):
            return
        self.maske[yer] = yeni
        self._hesapla(slice(y0 + satir[0], y0 + satir[-1] + 1), yer[1])

    def _hesapla(self, ys, xs):
        o, m = self.once[ys, xs], self.maske[ys, xs].astype(np.float32) * self.guc
        if self.secim is not None:
            m *= self.secim[ys, xs] / np.float32(255)
        alfa, renk = o[..., 3], o[..., :3]
        dolu = alfa.min() == 255
        if not dolu:
            bol = 255 / np.maximum(alfa, 1).astype(np.float32)[..., None]
            renk = np.uint8(np.minimum(renk * bol + 0.5, 255))
        m *= self.agirlik[cv2.cvtColor(np.ascontiguousarray(renk), cv2.COLOR_BGR2GRAY)]
        yeni = self.tablo[(np.uint16(m + 0.5)[..., None] << 8) | renk]
        if not dolu:
            yeni = np.uint8(yeni / bol + 0.5)
            yeni = np.where(m[..., None] < 0.5, o[..., :3], np.minimum(yeni, alfa[..., None]))
        self.a[ys, xs, :3] = yeni
