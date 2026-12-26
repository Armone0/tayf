# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Mergen'in büyük araçlarının hesabı: eğri, sprey, renk geçişi, ışık ve gölge, resimli fırça, serbest dönüştürme. Arayüzü bilmez."""
import math

import cv2
import numpy as np

import piksel as P

FIRCA_COK = 128  # resimli fırçanın bir kenarı


def lab(r):
    """(n, 3) RGB -> Lab: renk farkı gözün gördüğüne yakın ölçülür."""
    return cv2.cvtColor((np.asarray(r, np.float32) / 255).reshape(-1, 1, 3), cv2.COLOR_RGB2LAB).reshape(-1, 3)


def rgbler(renkler):
    return np.array([P.renk(r)[:3] for r in renkler], np.uint8).reshape(-1, 3)


def en_yakin(r, palet):
    """Her piksele (n, 3) en yakın palet renginin sırası. palet: (m, 3)."""
    tek, yer = np.unique(np.rint(r).astype(np.uint8), axis=0, return_inverse=True)
    a, b = lab(tek), lab(palet)
    s = np.empty(len(a), np.int64)
    for i in range(0, len(a), 16384):
        x = a[i:i + 16384]
        s[i:i + 16384] = ((x ** 2).sum(1)[:, None] - 2 * x @ b.T + (b ** 2).sum(1)).argmin(1)
    return s[yer.reshape(-1)]


def yakin_renk(r, palet):
    """Paletteki en yakın renk."""
    return r if r in palet or not palet else palet[int(en_yakin(rgbler([r]), rgbler(palet))[0])]


def bayer(n):
    """n x n düzenli titretme eşikleri, 0 ile 1 arasında; n ikinin kuvveti."""
    m = np.zeros((1, 1))
    while len(m) < n:
        m = np.block([[4 * m, 4 * m + 2], [4 * m + 3, 4 * m + 1]])
    return (m + 0.5) / m.size


# ---------- eğri ve sprey ----------

def egri(a, b, orta):
    """a'dan b'ye giden, tam ortasında orta'dan geçen eğrinin pikselleri."""
    a, b, o = (np.array(p, float) for p in (a, b, orta))
    k = 2 * o - (a + b) / 2
    n = int(np.abs(k - a).max() + np.abs(b - k).max()) + 2
    t = np.linspace(0, 1, n)[:, None]
    L = np.rint((1 - t) ** 2 * a + 2 * t * (1 - t) * k + t ** 2 * b).astype(int).tolist()
    s = [tuple(L[0])]
    for p in L[1:]:
        s += P.cizgi(s[-1], tuple(p))[1:]
    return s


def sprey(p, cap, n, rng):
    """p'nin çevresindeki daireye serpilmiş n nokta."""
    r, a = cap / 2 * np.sqrt(rng.random(n)), 2 * np.pi * rng.random(n)
    return [(p[0] + x, p[1] + y) for x, y in np.rint(np.stack([r * np.cos(a), r * np.sin(a)], 1)).astype(int).tolist()]


# ---------- renk geçişi ----------

def ara_renkler(r1, r2, n):
    """r1'den r2'ye n renk, ikisi de içinde."""
    a, b = lab(rgbler([r1])), lab(rgbler([r2]))
    t = np.linspace(0, 1, n, dtype=np.float32)[:, None]
    r = cv2.cvtColor((a + (b - a) * t).reshape(-1, 1, 3), cv2.COLOR_LAB2RGB).reshape(-1, 3)
    L = [P.onalti(x) for x in np.clip(np.rint(r * 255), 0, 255)]
    return (r1, *L[1:-1], r2)


def gecis(im, m, a, b, renkler, desen=4, daire=False):
    """m alanını a'dan b'ye renkler sırasıyla boyar. desen: titretme karesinin kenarı, 0 ise düz şeritler."""
    y, x = np.nonzero(m)
    dx, dy = b[0] - a[0], b[1] - a[1]
    u = math.hypot(dx, dy)
    if not u:
        t = np.zeros(len(x))
    elif daire:
        t = np.hypot(x - a[0], y - a[1]) / u
    else:
        t = ((x - a[0]) * dx + (y - a[1]) * dy) / (u * u)
    f = np.clip(t, 0, 1) * (len(renkler) - 1)
    i = np.floor(f + (bayer(desen)[y % desen, x % desen] if desen else 0.5)).astype(int)
    p = np.array([P.renk(r) for r in renkler], np.uint8)
    s = im.copy()
    s[y, x] = p[np.clip(i, 0, len(renkler) - 1)]
    return P.dondur(s)


# ---------- ışık ve gölge ----------

def golge_haritasi(renkler, palet, isik):
    """Her rengin paletteki bir ton koyusu (isik: açığı). Tonu en az değişen, en yakın basamak seçilir; yoksa renk aynı kalır.
    renkler, palet: (n, 3)."""
    a, b = lab(renkler), lab(palet)
    d = (b[None, :, 0] - a[:, None, 0]) * (1 if isik else -1)
    uzak = np.hypot(b[None, :, 1] - a[:, None, 1], b[None, :, 2] - a[:, None, 2])
    bedel = np.where(d > 2, d + 1.2 * uzak, np.inf)
    i = bedel.argmin(1)
    return np.where(np.isfinite(bedel.min(1))[:, None], np.asarray(palet)[i], renkler).astype(np.uint8)


def golgele(im, m, palet, isik):
    m = m & (im[..., 3] > 0)
    s = im.copy()
    if m.any() and palet:
        tek, yer = np.unique(im[m][:, :3], axis=0, return_inverse=True)
        s[..., :3][m] = golge_haritasi(tek, rgbler(palet), isik)[yer.reshape(-1)]
    return P.dondur(s)


# ---------- resimli fırça ----------

def damga(a, f, x, y, karo=(False, False)):
    """Fırçanın dolu piksellerini, sol üstü (x, y) olacak biçimde a'nın üstüne basar. Değişen kutu, bir şey değişmediyse None."""
    H, W = a.shape[:2]
    h, w = f.shape[:2]
    X, Y = np.arange(x, x + w), np.arange(y, y + h)
    X, Y = X % W if karo[0] else X, Y % H if karo[1] else Y
    kx, ky = np.flatnonzero((X >= 0) & (X < W)), np.flatnonzero((Y >= 0) & (Y < H))
    if not len(kx) or not len(ky):
        return None
    p = f[np.ix_(ky, kx)]
    yy, xx = np.nonzero(p[..., 3])
    a[Y[ky][yy], X[kx][xx]] = p[yy, xx]
    return int(X[kx].min()), int(Y[ky].min()), int(X[kx].max()) + 1, int(Y[ky].max()) + 1


# ---------- serbest dönüştürme ----------

def iki_kat(p):
    """Pikselleri köşeleri yumuşatarak ikiye katlar (Scale2x): dönen çizgi tırtıklanmasın."""
    q = np.pad(p, 1, "edge")
    u, a, s, d = q[:-2, 1:-1], q[2:, 1:-1], q[1:-1, :-2], q[1:-1, 2:]
    r = p.repeat(2, 0).repeat(2, 1)
    r[::2, ::2] = np.where((s == u) & (s != a) & (u != d), u, p)
    r[::2, 1::2] = np.where((u == d) & (u != s) & (d != a), d, p)
    r[1::2, ::2] = np.where((a == s) & (a != d) & (s != u), s, p)
    r[1::2, 1::2] = np.where((d == a) & (d != u) & (a != s), a, p)
    return r


def donustur(y, cx, cy, w, h, aci=0.0):
    """Yüzen parça; ortası (cx, cy), boyu w x h (eksi: ters çevrilmiş), aci derece sağa dönmüş. Renk karışmaz."""
    H, W = y.maske.shape
    p = np.ascontiguousarray(y.im).view(np.uint32)[..., 0].astype(np.int64) | y.maske.astype(np.int64) << 32
    if aci % 90:
        while max(p.shape) <= 512 and max(p.shape) < 8 * max(H, W):
            p = iki_kat(p)
    r = math.radians(aci)
    c, s = math.cos(r), math.sin(r)
    ex, ey = (abs(w * c) + abs(h * s)) / 2, (abs(w * s) + abs(h * c)) / 2
    boy, en = y.taban.shape[:2]
    x0, y0 = max(math.floor(cx - ex + 1e-6), -en), max(math.floor(cy - ey + 1e-6), -boy)  # tuvalin çok dışı hesaplanmaz
    x1, y1 = max(min(math.ceil(cx + ex - 1e-6), 2 * en), x0 + 1), max(min(math.ceil(cy + ey - 1e-6), 2 * boy), y0 + 1)
    X, Y = np.arange(x0, x1)[None] + 0.5 - cx, np.arange(y0, y1)[:, None] + 0.5 - cy
    u = np.floor(((X * c + Y * s) / w + 0.5) * p.shape[1] + 1e-6).astype(np.int64)
    v = np.floor(((Y * c - X * s) / h + 0.5) * p.shape[0] + 1e-6).astype(np.int64)
    ic = (u >= 0) & (u < p.shape[1]) & (v >= 0) & (v < p.shape[0])
    q = np.where(ic, p[np.clip(v, 0, p.shape[0] - 1), np.clip(u, 0, p.shape[1] - 1)], 0)
    im = np.ascontiguousarray((q & 0xffffffff).astype(np.uint32)).view(np.uint8).reshape(*q.shape, 4)
    return P.Yuzen(y.taban, im, q >> 32 > 0, x0, y0)
