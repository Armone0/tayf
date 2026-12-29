# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Ağ geçişi (gradient mesh): şeklin üstüne serilen noktaların renkleri birbirine yumuşak karışır.

Ağ: {"en": sütun, "boy": satır, "n": [[x, y, "#renk"], ...]}; noktalar soldan sağa, yukarıdan aşağı, şeklin kendi koordinatında."""
import json
from functools import lru_cache

import cv2
import numpy as np
from PyQt5.QtCore import QRectF
from PyQt5.QtGui import QColor, QImage

EN_COK = 12     # bir yöndeki en çok nokta
BOY = 400       # renk resminin uzun kenarı; geçiş yumuşak olduğu için büyütülünce bozulmaz
PAY = 6         # resmin çevresindeki boşluk, piksel


def _rgb(r):
    r = QColor(r)
    return r.red(), r.green(), r.blue()


def _dizi(ag):
    return np.array([[*n[:2], *_rgb(n[2])] for n in ag["n"]], float).reshape(ag["boy"], ag["en"], 5)


def _ara(P, t):
    """P'nin ilk boyutunda yerler (son boyutun ilk ikisi) Catmull-Rom, renkler taşma yapmayan yumuşak geçişle; t: 0 ile len(P) - 1 arası."""
    P = np.concatenate([2 * P[:1] - P[1:2], P, 2 * P[-1:] - P[-2:-1]])
    i = np.minimum(t.astype(int), len(P) - 4)
    u = (t - i).reshape(-1, *[1] * (P.ndim - 1))
    a, b, c, d = P[i], P[i + 1], P[i + 2], P[i + 3]
    s = b + 0.5 * u * (c - a + u * (2 * a - 5 * b + 4 * c - d + u * (3 * (b - c) + d - a)))
    s[..., 2:] = (b + (c - b) * (u + u * u * (3 - 2 * u)) / 2)[..., 2:]
    return s


def deger(ag, u, v):
    """Ağın (v, u) yerlerindeki [x, y, r, g, b]. u: 0..en-1, v: 0..boy-1."""
    return _ara(_ara(_dizi(ag), np.asarray(v, float)).swapaxes(0, 1), np.asarray(u, float)).swapaxes(0, 1)


def yeni(w, h, renkler, en=4, boy=4):
    """renkler(x, y) -> QColor; w x h kutuya eşit aralıklı ağ."""
    return {"en": en, "boy": boy, "n": [[x := w * i / (en - 1), y := h * j / (boy - 1), renkler(x, y).name()] for j in range(boy) for i in range(en)]}


def boyutla(ag, en, boy):
    """Görünüşü elden geldiğince koruyarak satır ve sütun sayısını değiştirir."""
    s = deger(ag, np.linspace(0, ag["en"] - 1, en), np.linspace(0, ag["boy"] - 1, boy))
    return {"en": en, "boy": boy, "n": [[float(q[0]), float(q[1]), "#%02x%02x%02x" % tuple(int(round(x)) for x in q[2:])] for q in s.reshape(-1, 5)]}


@lru_cache(48)
def _resim(metin, w, h):
    ag = json.loads(metin)
    o = BOY / max(w, h, 1e-3)
    W, H = max(1, round(w * o)) + 2 * PAY, max(1, round(h * o)) + 2 * PAY
    sik = max(8, round(100 / max(ag["en"], ag["boy"])))
    s = deger(ag, np.linspace(0, ag["en"] - 1, (ag["en"] - 1) * sik + 1), np.linspace(0, ag["boy"] - 1, (ag["boy"] - 1) * sik + 1))
    yer = np.round((s[..., :2] * o + PAY) * 16).clip(-2 ** 20, 2 ** 20).astype(np.int32)
    renk = (s[:-1, :-1, 2:] + s[1:, :-1, 2:] + s[:-1, 1:, 2:] + s[1:, 1:, 2:]) / 4
    im = np.zeros((H, W, 4), np.uint8)
    dortgen = np.stack([yer[:-1, :-1], yer[:-1, 1:], yer[1:, 1:], yer[1:, :-1]], 2).reshape(-1, 4, 2)
    for q, r in zip(dortgen, renk.reshape(-1, 3).tolist()):
        cv2.fillConvexPoly(im, q, (*r, 255), cv2.LINE_8, 4)
    bos = im[..., 3] == 0
    if bos.all():
        im[:] = (*renk.reshape(-1, 3).mean(0), 255)
    elif bos.any():  # ağın örtmediği yer en yakın rengi alır
        _, et = cv2.distanceTransformWithLabels(bos.astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
        tablo = np.zeros((et.max() + 1, 4), np.uint8)
        tablo[et[~bos]] = im[~bos]
        im = tablo[et]
    im = cv2.GaussianBlur(im, (0, 0), BOY / 90)
    im[..., 3] = 255
    return QImage(im.data, W, H, 4 * W, QImage.Format_RGBA8888).convertToFormat(QImage.Format_RGB32), QRectF(-PAY / o, -PAY / o, W / o, H / o)


def resim(ag, w, h):
    """(renk resmi, şeklin koordinatında kapladığı yer); şekilden biraz taşar."""
    return _resim(json.dumps(ag), round(w, 3), round(h, 3))


def oku(d, sayi, renk):
    en, boy = int(d["en"]), int(d["boy"])
    if not (2 <= en <= EN_COK and 2 <= boy <= EN_COK) or len(d["n"]) != en * boy:
        raise ValueError("ağın noktaları eksik")
    return {"en": en, "boy": boy, "n": [[sayi(x), sayi(y), renk(str(r))] for x, y, r in d["n"]]}
