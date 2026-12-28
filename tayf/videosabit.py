# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Tepegöz'de titreme giderme: elde çekilmiş videonun kamera hareketini ölçer, yumuşatır, aradaki farkı görüntüyü kaydırarak alır.

Ölçüm videonun kendisine bağlıdır ve pahalıdır: PARCA saniyelik parçalar hâlinde arka planda bir kez yapılır, bellekte durur.
Klip kısalınca ya da ayarın gücü değişince yeniden ölçülmez."""
import math
from functools import lru_cache

import cv2
import numpy as np

PARCA = 10  # saniye
EN = 480    # ölçülen görüntünün uzun kenarı
EN_COK = 1.3  # kenarları gizlemek için en çok bu kadar yakınlaşılır
OLCULEN = {}  # {video: {parça: (kareler, 5): zaman ve önceki kareye göre x, y (görüntünün oranı), açı (radyan), büyüme (ln)}}


def parcalar(t0, t1, sure):
    """Klibin gösterdiği yer için gereken parçalar; iki yandan yumuşatmaya yetecek kadar fazlası."""
    return range(int(max(0, t0 - 2) // PARCA), int(min(sure - 1e-3, t1 + 2) // PARCA) + 1)


def _hareket(once, simdi):
    """İki gri kare arasında kameranın hareketi."""
    n = cv2.goodFeaturesToTrack(once, 200, 0.01, 12)
    if n is None or len(n) < 8:
        return 0.0, 0.0, 0.0, 0.0
    y, var, _ = cv2.calcOpticalFlowPyrLK(once, simdi, n, None, winSize=(21, 21), maxLevel=3)
    iyi = var.ravel() == 1
    m = cv2.estimateAffinePartial2D(n[iyi], y[iyi], ransacReprojThreshold=2)[0] if iyi.sum() >= 8 else None
    if m is None:
        return 0.0, 0.0, 0.0, 0.0
    h, w = once.shape
    o, aci = math.hypot(m[0, 0], m[1, 0]), math.atan2(m[1, 0], m[0, 0])
    x, y = m @ (w / 2, h / 2, 1) - (w / 2, h / 2)
    if abs(x) > w * 0.2 or abs(y) > h * 0.2 or abs(aci) > 0.2 or not 0.85 < o < 1.18:  # kesme ya da yanlış eşleşme
        return 0.0, 0.0, 0.0, 0.0
    return x / w, y / h, aci, math.log(o)


def olc(yol, b, parca, dur=lambda: False):
    """Videonun bir parçasını ölçüp saklar. Durdurulursa False."""
    if parca in OLCULEN.get(yol, ()):
        return True
    from video import Okuyucu, sigdir
    o = Okuyucu(yol, b, *sigdir(b["en"], b["boy"], EN, EN))
    try:
        bas, L, once = parca * PARCA, [], None
        o.k.sar(max(0.0, bas - 0.5))
        while (x := o.k.ileri()) and x[0] < bas + PARCA - 1e-4:
            if dur():
                return False
            if x[0] < bas - 2.5 / b["fps"]:
                continue
            simdi = cv2.cvtColor(x[1], cv2.COLOR_BGRA2GRAY)
            if x[0] >= bas - 1e-4:
                L.append((x[0], *(_hareket(once, simdi) if once is not None else (0.0,) * 4)))
            once = simdi
        OLCULEN[yol] = {**OLCULEN.get(yol, {}), parca: np.array(L, float).reshape(-1, 5)}
        return True
    finally:
        o.kapat()


def hazir(yol, t0, t1, sure):
    return all(i in OLCULEN.get(yol, ()) for i in parcalar(t0, t1, sure))


@lru_cache(16)
def _duzeltme(yol, t0, t1, parca, guc):
    """(kare zamanları, her karenin düzeltmesi: x, y, açı, büyüme; hepsine yeten yakınlaşma)"""
    L = np.concatenate([OLCULEN[yol][i] for i in parca])
    if len(L) < 3:
        return None
    yol_ = np.cumsum(L[:, 1:], 0)
    s = (0.1 + guc / 100 * 1.4) * (len(L) - 1) / max(1e-3, L[-1, 0] - L[0, 0])  # yumuşatma, kare sayısıyla
    n = max(1, int(s * 3))
    p = np.exp(-0.5 * (np.arange(-n, n + 1) / s) ** 2)
    k = np.pad(yol_, ((n, n), (0, 0)), "reflect", reflect_type="odd") if n < len(L) else np.concatenate([np.repeat(yol_[:1], n, 0), yol_, np.repeat(yol_[-1:], n, 0)])
    fark = np.stack([np.convolve(k[:, i], p / p.sum(), "valid") for i in range(4)], 1) - yol_
    ic = (L[:, 0] >= t0 - 0.1) & (L[:, 0] <= t1 + 0.1)
    if not ic.any():
        return None
    zaman, fark = L[ic, 0], fark[ic]
    gereken = 2 * np.abs(fark[:, :2]).max(1) + 1.8 * np.abs(fark[:, 2]) + np.abs(fark[:, 3])  # kenarda boşluk kalmaması için
    fark *= np.minimum(1, (EN_COK - 1) / np.maximum(gereken, 1e-9))[:, None]
    return zaman, fark, 1 + min(EN_COK - 1, float(gereken.max()))


def duzelt(im, yol, t, t0, t1, sure, guc):
    """Videonun t anındaki karesi, titremesi alınmış; daha ölçülmediyse kendisi."""
    if not hazir(yol, t0, t1, sure):
        return im
    x = _duzeltme(yol, round(t0, 3), round(t1, 3), tuple(parcalar(t0, t1, sure)), guc)
    if x is None:
        return im
    zaman, fark, yakin = x
    dx, dy, aci, buyu = fark[max(0, int(np.searchsorted(zaman, t + 0.0005)) - 1)]
    h, w = im.shape[:2]
    o = yakin * math.exp(buyu)
    c, s = math.cos(aci) * o, math.sin(aci) * o
    m = np.array([[c, -s, w / 2 - c * w / 2 + s * h / 2 + dx * w * yakin], [s, c, h / 2 - s * w / 2 - c * h / 2 + dy * h * yakin]])
    return cv2.warpAffine(im, m, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
