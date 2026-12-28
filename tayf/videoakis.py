# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Tepegöz'de ağır çekim için ara kare: iki kare arasındaki hareket ölçülür, nesneler yolun o anki yerine taşınıp yeni kare çizilir."""
from functools import lru_cache

import cv2
import numpy as np

EN = 640       # hareketin ölçüldüğü görüntünün uzun kenarı
KESIM = 22.0   # taşınan iki kare ortalama bu kadar ayrıysa sahne değişmiştir, ara kare üretilmez


def _olcer():
    d = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_FAST)
    d.setUseSpatialPropagation(True)
    return d


def hareket(a, b):
    """İki kare arasındaki hareketin iki yönü (küçük boyda, float32) ya da kesim varsa None."""
    h, w = a.shape[:2]
    o = min(1.0, EN / max(h, w))
    boy = max(16, round(w * o)), max(16, round(h * o))
    a, b = (cv2.cvtColor(cv2.resize(x, boy, interpolation=cv2.INTER_AREA), cv2.COLOR_BGRA2GRAY) for x in (a, b))
    ileri, geri = _olcer().calc(a, b, None), _olcer().calc(b, a, None)
    y = cv2.remap(b, *cv2.split(_izgara(*boy) + ileri), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    if cv2.absdiff(a, y).mean() > KESIM:
        return None
    return ileri, geri


@lru_cache(4)
def _izgara(w, h):
    return np.dstack(np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32)))


def ara(a, b, F, o):
    """a ile b'nin arasındaki karenin o (0 ile 1 arası) anı. F: hareket()'in verdiği."""
    if F is None:
        return a if o < 0.5 else b
    ileri, geri = F
    h, w = a.shape[:2]
    kh, kw = ileri.shape[:2]
    ab = cv2.addWeighted(ileri, -(1 - o) * o, geri, o * o, 0)          # aradaki kareden a'ya
    ba = cv2.addWeighted(ileri, (1 - o) ** 2, geri, -o * (1 - o), 0)   # aradaki kareden b'ye
    izgara = _izgara(kw, kh)
    # iki yön birbirini tutmuyorsa orası örtülüyor ya da açılıyordur: yakın olan kareye güvenilir
    donen = cv2.remap(geri, *cv2.split(izgara + ileri), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    kopuk = cv2.GaussianBlur(np.clip((np.abs(ileri + donen).max(2) - 1.5) / 3, 0, 1), (0, 0), 2)
    yakin = 0.0 if o < 0.5 else 1.0
    agirlik = o + (yakin - o) * kopuk
    if (kw, kh) != (w, h):
        boyut, olcek = (w, h), (w / kw, h / kh)
        ab, ba, agirlik = (cv2.resize(x, boyut, interpolation=cv2.INTER_LINEAR) for x in (ab, ba, agirlik.astype(np.float32)))
        ab, ba = cv2.multiply(ab, (*olcek, 0, 0)), cv2.multiply(ba, (*olcek, 0, 0))
        izgara = _izgara(w, h)
    x, y = (cv2.remap(im, cv2.add(izgara, f), None, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE) for im, f in ((a, ab), (b, ba)))
    agirlik = agirlik.astype(np.float32)
    return cv2.blendLinear(x, y, 1 - agirlik, agirlik)
