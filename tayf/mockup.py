# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Mockup: tasarımı ürün görselinin üstüne oturtur. Arayüzü bilmez.

Görseller mockuplar/ klasöründe, her ürün için: isik.jpg (beyaz boyalı hâlinin ışığı ve gölgesi), parlak.jpg (üstündeki yansıma),
urun.png (kırmızı: rengi değişen gövde, yeşil: ışıklı ekran, mavi: siyah parça) ve yer.npz (her pikselin tasarımın neresine düştüğü).
Yer haritası kumaşın kırışığını, kupanın kıvrımını da taşır. Nasıl çizildikleri: docs/mockup/."""
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np

KLASOR = Path(__file__).parent / "mockuplar"
TAVAN = 1.6  # isik.jpg'deki 255: beyaz kâğıdın bu katı kadar aydınlık yer
# oran: tasarım alanının eni / boyu; renk ve fon: açılıştaki renkler
URUNLER = {"telefon": {"ad": "Telefon", "oran": 0.706 / 1.556, "renk": "#33363b", "fon": "#dfe6ee"},
           "tabela": {"ad": "Tabela", "oran": 3.0, "renk": "#2b2b2b", "fon": "#c9b8a4"},
           "kupa": {"ad": "Kupa", "oran": 1.0734 / 0.73, "renk": "#ffffff", "fon": "#e9e4dc", "yerlesim": "sigdir", "beyaz": True},
           "tisort": {"ad": "Tişört", "oran": 0.75, "renk": "#ffffff", "fon": "#d8d2c8", "yerlesim": "sigdir", "beyaz": True},
           "kutu": {"ad": "Kutu", "oran": 0.892 / 1.192, "renk": "#f3f1ec", "fon": "#dfe3df"}}
AYAR = {"boyut": 100, "x": 0.0, "y": 0.0, "aci": 0, "beyaz": False, "yerlesim": "doldur"}  # x, y: tasarım alanının eni ve boyu birimiyle kayma


def ayar(ad):
    """Ürünün açılış ayarları."""
    return {**AYAR, **{a: v for a, v in URUNLER[ad].items() if a not in ("ad", "oran")}}


_DOGRUSAL = np.array([x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in np.arange(256) / 255], np.float32)
_x = np.arange(4097) / 4096
_EKRAN = np.round(np.where(_x <= 0.0031308, _x * 12.92, 1.055 * _x ** (1 / 2.4) - 0.055) * 255).astype(np.uint8)
del _x


def _ekrana(a):
    """Doğrusal ışık (0..1) -> ekranda görünen 0..255."""
    return _EKRAN[(np.clip(a, 0, 1) * 4096 + 0.5).astype(np.int32)]


def _renk(r):
    return _DOGRUSAL[[int(r[i:i + 2], 16) for i in (5, 3, 1)]]  # BGR


def yer_yaz(yol, u, v, alan):
    """u, v (0..1) ve alan (0..255) haritasını küçük dosyaya yazar: ikinci fark neredeyse hep sıfırdır, iyi sıkışır."""
    y, x = np.nonzero(alan.any(1))[0], np.nonzero(alan.any(0))[0]
    d = slice(y[0], y[-1] + 1), slice(x[0], x[-1] + 1)
    fark = []
    for a in (u, v):
        a = np.where(alan[d] > 0, np.round(np.clip(a[d], 0, 1) * 32767), 0).astype(np.int32)
        fark.append(np.diff(np.diff(a, axis=1, prepend=0), axis=1, prepend=0))
    np.savez_compressed(yol, u=fark[0], v=fark[1], alan=alan[d], boy=np.array([*alan.shape, y[0], x[0]]))


def _yer_oku(yol):
    z = np.load(yol)
    h, w, y, x = z["boy"].tolist()
    return *((np.cumsum(np.cumsum(z[a], axis=1), axis=1) / 32767).astype(np.float32) for a in "uv"), z["alan"], (h, w, y, x)


def _yukle(ad, kucult):
    return (_yukle_kucuk if kucult > 2 else _yukle_buyuk)(ad, kucult)


@lru_cache(2)  # tam boyu 100 MB'a yakın
def _yukle_buyuk(ad, kucult):
    return _oku(ad, kucult)


@lru_cache(8)
def _yukle_kucuk(ad, kucult):
    return _oku(ad, kucult)


def _oku(ad, kucult):
    """(ışık, yansıma, ürün maskeleri, u, v, tasarım alanı, alanın yeri, bir piksele düşen alan boyu)"""
    def oku(tur, kip):
        a = cv2.imdecode(np.fromfile(KLASOR / f"{ad}-{tur}", np.uint8), kip)  # imread Türkçe harfli yolu açamaz
        if a is None:
            raise OSError(f"Mockup görseli bozuk: {ad}-{tur}")
        return cv2.resize(a, (a.shape[1] // kucult, a.shape[0] // kucult), interpolation=cv2.INTER_AREA) if kucult > 1 else a
    isik, parlak = (_DOGRUSAL[oku(t, cv2.IMREAD_GRAYSCALE)] for t in ("isik.jpg", "parlak.jpg"))
    urun = oku("urun.png", cv2.IMREAD_COLOR)[..., ::-1].astype(np.float32) / 255
    u, v, alan, (h, w, y, x) = _yer_oku(KLASOR / f"{ad}-yer.npz")
    k = kucult
    y1, x1 = -(-y // k), -(-x // k)
    ilk = y1 * k - y + k // 2, x1 * k - x + k // 2  # küçük pikselin ortası; u, v kenarda ortalanamaz
    u, v = (a[ilk[0]::k, ilk[1]::k] for a in (u, v))
    if k > 1:
        tam = np.zeros((h, w), np.uint8)
        tam[y:y + alan.shape[0], x:x + alan.shape[1]] = alan
        alan = cv2.resize(tam, (w // k, h // k), interpolation=cv2.INTER_AREA)[y1:y1 + u.shape[0], x1:x1 + u.shape[1]]
        alan = np.where((u > 0) | (v > 0), alan, 0).astype(np.uint8)
    u, v = u[:alan.shape[0], :alan.shape[1]], v[:alan.shape[0], :alan.shape[1]]
    ic = cv2.erode((alan == 255).astype(np.uint8), np.ones((3, 3), np.uint8))[1:, 1:] > 0
    A = URUNLER[ad]["oran"]
    ux, uy, vx, vy = np.diff(u, axis=1)[1:] * A, np.diff(u, axis=0)[:, 1:] * A, np.diff(v, axis=1)[1:], np.diff(v, axis=0)[:, 1:]
    yogun = float(np.sqrt(np.median(np.abs(ux * vy - uy * vx)[ic])))
    return isik * TAVAN, parlak, urun, u, v, alan, (y1, x1), yogun


def beyazi_sil(a):
    """Düz beyaz yerleri saydam yapar, çevresindeki yumuşak kenarı da ona göre çözer; açık renkler olduğu gibi kalır. a: RGBA."""
    beyaz = (a[..., :3].min(2) >= 253).astype(np.uint8)
    yer = cv2.dilate(beyaz, np.ones((5, 5), np.uint8)) > 0
    r = a[yer].astype(np.float32)
    s = 255 - r[:, :3].min(1, keepdims=True)
    renk = np.where(s > 0, (r[:, :3] - (255 - s)) * 255 / np.maximum(s, 1), 0)
    a = a.copy()
    a[yer] = np.hstack([renk, s * (r[:, 3:] / 255)]).round().astype(np.uint8)
    return a


def alan_noktasi(ad, kucult, x, y):
    """Resmin (x, y) pikselindeki tasarım alanı yeri (0..1, soldan ve üstten); alanın dışındaysa None."""
    *_, u, v, alan, (y0, x0), _ = _yukle(ad, kucult)
    i, j = int(y) - y0, int(x) - x0
    if 0 <= i < alan.shape[0] and 0 <= j < alan.shape[1] and alan[i, j]:
        return float(u[i, j]), 1 - float(v[i, j])


def oturt(ad, tasarim, d, kucult=1):
    """tasarim: RGBA uint8 ya da None. d: ayar(). kucult: önizlemede resim bu kadar küçük hesaplanır.
    -> (ürün, BGR; tasarım, saydamlığıyla çarpılmış BGRA), ikisi de resim boyunda. Tasarım ışığı, gölgeyi ve yansımayı kendi üstünde taşır."""
    isik, parlak, urun, u, v, alan, (y0, x0), yogun = _yukle(ad, kucult)
    govde, ekran, koyu = (urun[..., i:i + 1] for i in range(3))
    renk = np.maximum(1 - govde - ekran - koyu, 0) * _renk(d["fon"]) + govde * _renk(d["renk"]) + koyu + ekran * 0.01
    taban = _ekrana(isik[..., None] * renk + parlak[..., None])
    ust = np.zeros((*isik.shape, 4), np.uint8)
    if tasarim is None:
        return taban, ust
    if d["beyaz"]:
        tasarim = beyazi_sil(tasarim)
    th, tw = tasarim.shape[:2]
    A, a = URUNLER[ad]["oran"], tw / th
    boy = (max if d["yerlesim"] == "doldur" else min)(A / a, 1) * d["boyut"] / 100  # tasarımın boyu, alanın boyu birimiyle
    sik = yogun * th / boy  # bir piksele düşen tasarım pikseli
    if sik > 1:  # küçülürken titrek kenar çıkmasın
        tasarim = cv2.resize(tasarim, (max(1, round(tw / sik)), max(1, round(th / sik))), interpolation=cv2.INTER_AREA)
        th, tw = tasarim.shape[:2]
    t = tasarim.astype(np.float32) / 255
    t = np.dstack([_DOGRUSAL[tasarim[..., 2::-1]] * t[..., 3:], t[..., 3]])  # doğrusal BGRA, saydamlıkla çarpılı
    X, Y, r = (u - 0.5 - d["x"]) * A, 0.5 - v - d["y"], np.radians(d["aci"])
    X, Y = X * np.cos(r) + Y * np.sin(r), Y * np.cos(r) - X * np.sin(r)
    o = cv2.remap(t, ((X / (boy * a) + 0.5) * tw - 0.5).astype(np.float32), ((Y / boy + 0.5) * th - 0.5).astype(np.float32), cv2.INTER_LINEAR)
    yer = slice(y0, y0 + alan.shape[0]), slice(x0, x0 + alan.shape[1])
    s, e = o[..., 3:], ekran[yer]
    renk = o[..., :3] / np.maximum(s, 1e-4)
    renk = _ekrana(renk * (isik[yer][..., None] * (1 - e) + e) + parlak[yer][..., None])
    s = s * (alan[..., None] / np.float32(255))
    ust[yer] = np.dstack([renk * s, s * 255]).round().astype(np.uint8)
    return taban, ust


class Yuzey:
    """Kendi fotoğrafındaki yüzey: üstüne konan tasarımı kırışığa göre kaydırır, gölgeyi ve ışığı ona da düşürür."""

    def __init__(self, ust, alt):
        """ust: tasarım, alt: altındaki görüntü; ikisi de tuval boyunda, saydamlıkla çarpılmış BGRA."""
        self.ust, h, w = ust, *ust.shape[:2]
        y, x = np.nonzero((ust[..., 3] > 0).any(1))[0], np.nonzero((ust[..., 3] > 0).any(0))[0]
        self.boy = max(h, w)
        if not len(y):
            raise ValueError("Bu katman tuvalde boş.")
        pay = self.boy // 20 + 8
        self.yer = slice(max(0, y[0] - pay), y[-1] + pay), slice(max(0, x[0] - pay), x[-1] + pay)
        self.ust = np.ascontiguousarray(ust[self.yer])
        g = cv2.cvtColor(np.ascontiguousarray(alt[self.yer][..., :3]), cv2.COLOR_BGR2GRAY).astype(np.float32) / 255
        self.isik = cv2.GaussianBlur(g, (0, 0), max(0.6, self.boy / 1500))
        self.kabarik = cv2.GaussianBlur(g, (0, 0), max(1.0, self.boy / 250))
        self.ref = max(float(np.percentile(self.isik[self.ust[..., 3] > 127], 75)) if (self.ust[..., 3] > 127).any() else 1.0, 0.02)

    def uydur(self, kirisik, golge):
        """kirisik, golge: 0..100 -> tuval boyunda değil, self.yer kadar BGRA."""
        a, (h, w) = self.ust, self.ust.shape[:2]
        if kirisik:
            k, sinir = kirisik / 100 * self.boy ** 2 / 4000, self.boy / 60
            dx, dy = (np.clip(cv2.Sobel(self.kabarik, cv2.CV_32F, *e, scale=0.125) * k, -sinir, sinir) for e in ((1, 0), (0, 1)))
            a = cv2.remap(a, np.arange(w, dtype=np.float32)[None] + dx, np.arange(h, dtype=np.float32)[:, None] + dy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
        if golge:
            kat = np.clip((self.isik + 0.03) / (self.ref + 0.03), 0.1, 1.8) ** (golge / 100)
            a = np.dstack([np.minimum(a[..., :3] * kat[..., None], a[..., 3:]).round().astype(np.uint8), a[..., 3]])
        return a


def birlestir(taban, ust):
    """Ürün ile tasarımın tek resmi, BGR."""
    return (ust[..., :3] + (taban.astype(np.uint16) * (255 - ust[..., 3:].astype(np.uint16)) + 127) // 255).astype(np.uint8)
