# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Anahtar kareler: Tepegöz'de bir ayarın zamanla değişen değerleri.

Öğenin "anahtar" sözlüğünde durur: {ayar: [[kare, değer, geçiş], ...]}, kareye göre sıralı; kare öğenin başından sayılır.
Öğenin dışında kalan (kırpılan) anahtarlar silinmez, klip geri uzatılınca yerindedir.
Listeler hiç yerinde değişmez, yenisi konur: çoğaltılan öğeler aynı listeyi paylaşabilir."""
from bisect import bisect_right

import numpy as np

GECISLER = {"yumusak": "Yumuşak", "duz": "Düz", "dur": "Birden"}  # bu anahtardan sonrakine nasıl gidilir


def deger(L, t):
    """Anahtar listesinin t anındaki değeri; t dizi de olabilir."""
    if isinstance(t, np.ndarray):
        x, y = np.array([a[0] for a in L], float), np.array([a[1] for a in L], float)
        i = np.clip(np.searchsorted(x, t, "right") - 1, 0, max(0, len(L) - 2))
        if len(L) == 1:
            return np.full(len(t), y[0])
        o = np.clip((t - x[i]) / (x[i + 1] - x[i]), 0, 1)
        tur = np.array([list(GECISLER).index(a[2]) for a in L])[i]
        o = np.where(tur == 0, o * o * (3 - 2 * o), np.where(tur == 1, o, o >= 1))
        return y[i] + (y[i + 1] - y[i]) * o
    i = bisect_right(L, t, key=lambda a: a[0]) - 1
    if i < 0 or i == len(L) - 1:
        return L[max(0, i)][1]
    (a, x, tur), (b, y, _) = L[i], L[i + 1]
    o = 0 if tur == "dur" else (t - a) / (b - a)
    return x + (y - x) * (o * o * (3 - 2 * o) if tur == "yumusak" else o)


def oku(o, ad, t):
    L = o["anahtar"].get(ad)
    return deger(L, t) if L else o[ad]


def coz(o, t):
    """Öğenin t. karesindeki hâli: değişen ayarlar o anki değerinde."""
    return {**o, **{ad: deger(L, t) for ad, L in o["anahtar"].items()}} if o["anahtar"] else o


def bul(o, ad, t):
    """Ayarın t. karedeki anahtarı ya da None."""
    return next((a for a in o["anahtar"].get(ad, ()) if round(a[0]) == t), None)


def yaz(o, ad, t, v):
    """t. kareye anahtar koyar; varsa değerini değiştirir."""
    eski = bul(o, ad, t)
    onceki = [a for a in o["anahtar"].get(ad, ()) if a[0] < t]
    yeni = [eski[0] if eski else t, v, eski[2] if eski else onceki[-1][2] if onceki else "yumusak"]
    o["anahtar"] = {**o["anahtar"], ad: sorted([a for a in o["anahtar"].get(ad, ()) if a is not eski] + [yeni])}


def sil(o, ad, t):
    """t. karedeki anahtarı kaldırır; sonuncusuysa ayar onun değerinde kalır."""
    a = bul(o, ad, t)
    if a:
        L = [x for x in o["anahtar"][ad] if x is not a]
        o["anahtar"] = {b: x for b, x in {**o["anahtar"], ad: L}.items() if x}
        if not L:
            o[ad] = a[1]


def sabitle(o, t, adlar=None):
    """Anahtarları kaldırır, ayarlar t. karedeki değerinde kalır. adlar: yalnız bu ayarlar."""
    kalan = {ad: L for ad, L in o["anahtar"].items() if adlar and ad not in adlar}
    o.update({ad: v for ad, v in coz(o, t).items() if ad not in kalan}, anahtar=kalan)


def _her(o, f):
    o["anahtar"] = {ad: f(L) for ad, L in o["anahtar"].items()}


def kaydir(o, fark):
    _her(o, lambda L: [[a[0] + fark, *a[1:]] for a in L])


def olcekle(o, oran):
    _her(o, lambda L: [[a[0] * oran, *a[1:]] for a in L])


def anlar(o, adlar=None):
    """Öğenin içinde kalan anahtar kareleri, sıralı."""
    return sorted({n for ad, L in o["anahtar"].items() if not adlar or ad in adlar for a in L if 0 <= (n := round(a[0])) < o["kare"]})


def tasi(o, eski, yeni):
    """eski karedeki bütün anahtarları yeni kareye götürür; oradaki aynı ayarın anahtarının yerine geçer."""
    def f(L):
        a = next((a for a in L if round(a[0]) == eski), None)
        return sorted([x for x in L if x is not a and round(x[0]) != yeni] + [[yeni, *a[1:]]]) if a else L
    if eski != yeni:
        _her(o, f)


def gecis_yaz(o, t, tur, adlar=None):
    o["anahtar"] = {ad: [[*a[:2], tur] if round(a[0]) == t and (not adlar or ad in adlar) else a for a in L] for ad, L in o["anahtar"].items()}


def dosyadan(d, sinirlar):
    """Proje dosyasındaki anahtarlar; bilinmeyen ayar atlanır, değerler sınırlarına çekilir."""
    x = {}
    for ad, (az, cok) in sinirlar.items():
        L = {round(float(t), 3): [float(t), min(cok, max(az, float(v))), tur if tur in GECISLER else "yumusak"] for t, v, tur in d.get(ad, ())}
        if L:
            x[ad] = [L[t] for t in sorted(L)]
    return x
