# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Ülgen'in sonradan değiştirilebilen filtreleri: katmanın pikselleri durur, ekrana ve dosyaya süzülmüş hâli gider.
Görüntüler önceden çarpılmış BGRA, uint8. s: verilen kopyanın katmanın aslına oranı; uzunluklar katmanın kendi pikselindedir."""
import math
from functools import lru_cache

import cv2
import numpy as np

from efekt import _sayi

# tür: [(anahtar, ad, en az, en çok, başlangıç)]; adları ulgenpanel.FILTRELER'de
SUZGEC = {
    "bulanik": [("yaricap", "Miktar", 1, 200, 12)],
    "hareket": [("uzunluk", "Uzunluk", 2, 400, 60), ("aci", "Açı", 0, 359, 0)],
    "keskin": [("guc", "Güç", 0, 300, 80), ("yaricap", "Kalınlık", 1, 20, 2)],
    "karakalem": [("incelik", "Çizgi kalınlığı", 1, 40, 8), ("guc", "Koyuluk", 0, 100, 50)],
    "mozaik": [("boyut", "Kare boyu", 2, 300, 24)],
    "kayma": [("uzaklik", "Uzaklık", 1, 200, 10), ("aci", "Açı", 0, 359, 0)],
    "parla": [("yayilma", "Yayılma", 1, 300, 40), ("guc", "Güç", 0, 100, 45), ("esik", "Yalnız parlak yerler", 0, 100, 50)],
    "kose": [("guc", "Koyuluk", 0, 100, 60), ("genislik", "Genişlik", 0, 100, 50)],
    "gren": [("guc", "Güç", 1, 100, 30), ("boyut", "Tane boyu", 1, 12, 2)],
}
EK = {"karakalem": [("renkli", "Renkleri kalsın", "ac", False)]}


UZUNLUK = {"yaricap", "uzunluk", "incelik", "boyut", "uzaklik", "yayilma"}  # başlangıcı 1600 piksellik resme göredir


def oku(d=None, kat=1.0):
    """Eksik ve geçersiz değerler başlangıca döner. kat: resmin uzun kenarı / 1600; büyük fotoğrafta da ilk basışta görünsün."""
    d = d if isinstance(d, dict) else {}
    y = {}
    for tur, alanlar in SUZGEC.items():
        e = d.get(tur) if isinstance(d.get(tur), dict) else {}
        y[tur] = {"ac": e.get("ac") is True, **{k: _sayi(e.get(k), az, cok, min(max(round(s * kat), az), cok) if k in UZUNLUK else s) for k, _, az, cok, s in alanlar},
                  **{k: e.get(k) is True for k, _, _, _ in EK.get(tur, ())}}
    return y


def acik(d):
    """Yalnız açık filtreler; hiçbiri açık değilse None."""
    return {t: e for t, e in d.items() if e["ac"]} or None if d else None


def _bulanik(a, sigma):
    """Büyük bulanıklık küçültülmüş kopyada: gözle aynı, çok daha hızlı."""
    if sigma < 0.2:
        return a
    n = max(1, int(sigma / 4))
    h, w = a.shape[:2]
    if n > 1:
        a = cv2.resize(a, (max(1, round(w / n)), max(1, round(h / n))), interpolation=cv2.INTER_AREA)
    a = cv2.GaussianBlur(a, (0, 0), sigma / n, borderType=cv2.BORDER_REPLICATE)
    return cv2.resize(a, (w, h), interpolation=cv2.INTER_CUBIC if n > 1 else cv2.INTER_LINEAR) if n > 1 else a


def _alfaya_sigdir(a, alfa):
    """Önceden çarpılmış renk alfayı geçemez."""
    a[..., :3] = np.minimum(a[..., :3], alfa[..., None])
    a[..., 3] = alfa
    return a


def _kaydir(a, dx, dy):
    h, w = a.shape[:2]
    return cv2.warpAffine(a, np.float32([[1, 0, dx], [0, 1, dy]]), (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def _hareket(a, e, s):
    uz = e["uzunluk"] * s
    if uz < 1:
        return a
    x, y = math.cos(math.radians(e["aci"])), -math.sin(math.radians(e["aci"]))
    kat = max(1, math.ceil(math.log2(uz)))
    adim = uz / 2 ** kat
    orta = adim * (2 ** kat - 1) / 2
    a = _kaydir(a, -x * orta, -y * orta)
    for i in range(kat):  # her adımda iz ikiye katlanır
        a = cv2.addWeighted(a, 0.5, _kaydir(a, x * adim * 2 ** i, y * adim * 2 ** i), 0.5, 0)
    return a


def _keskin(a, e, s):
    g = e["guc"] / 100
    return _alfaya_sigdir(cv2.addWeighted(a, 1 + g, _bulanik(a, max(e["yaricap"] * s, 0.3)), -g, 0), a[..., 3])


def _karakalem(a, e, s):
    alfa = a[..., 3]
    zemin = 255 - alfa  # saydam yer kâğıt sayılır, nesnenin çevresi kapkara çıkmasın
    y = cv2.add(cv2.cvtColor(a, cv2.COLOR_BGRA2GRAY), zemin)
    b = np.maximum(_bulanik(y, max(e["incelik"] * s, 0.5)), 1)
    v = np.minimum(cv2.divide(y, b, scale=255), 255)
    us = 1 + e["guc"] / 100 * 7
    v = cv2.LUT(v, np.uint8((np.arange(256) / 255) ** us * 255 + 0.5))
    if e["renkli"]:
        acik_ = cv2.addWeighted(a, 0.75, cv2.merge([alfa] * 4), 0.25, 0)
        r = cv2.multiply(acik_, cv2.merge([v] * 4), scale=1 / 255)
    else:
        r = cv2.merge([cv2.multiply(v, alfa, scale=1 / 255)] * 4)
    return _alfaya_sigdir(r, alfa)


def _mozaik(a, e, s):
    h, w = a.shape[:2]
    n = max(e["boyut"] * s, 1)
    k = cv2.resize(a, (max(1, round(w / n)), max(1, round(h / n))), interpolation=cv2.INTER_AREA)
    return cv2.resize(k, (w, h), interpolation=cv2.INTER_NEAREST)


def _kayma(a, e, s):
    uz, aci = e["uzaklik"] * s, math.radians(e["aci"])
    dx, dy = uz * math.cos(aci), -uz * math.sin(aci)
    k, m = _kaydir(a[..., 2:].copy(), dx, dy), _kaydir(np.dstack([a[..., 0], a[..., 3]]), -dx, -dy)
    return cv2.merge([m[..., 0], a[..., 1], k[..., 0], cv2.max(cv2.max(a[..., 3], k[..., 1]), m[..., 1])])


def _parla(a, e, s):
    esik = e["esik"] / 100 * 230
    t = np.clip((np.arange(256) - esik) / max(255 - esik, 1), 0, 1)
    t = np.uint8(t * t * (3 - 2 * t) * 255 + 0.5)
    m = cv2.LUT(cv2.cvtColor(a, cv2.COLOR_BGRA2GRAY), t)
    isik = _bulanik(cv2.multiply(a, cv2.merge([m] * 4), scale=1 / 255), max(e["yayilma"] * s, 0.3))
    isik = cv2.convertScaleAbs(isik, alpha=e["guc"] / 100 * 1.6)
    r = cv2.subtract(cv2.add(a, isik, dtype=cv2.CV_16S), cv2.multiply(a, isik, scale=1 / 255, dtype=cv2.CV_16S), dtype=cv2.CV_8U)
    return _alfaya_sigdir(r, r[..., 3].copy())


def _kose(a, e, s):
    h, w = a.shape[:2]
    x, y = np.linspace(-1, 1, w, dtype=np.float32)[None], np.linspace(-1, 1, h, dtype=np.float32)[:, None]
    ic = 1.25 - e["genislik"] / 100 * 1.15
    n = np.clip((np.sqrt(x * x + y * y) - ic) / (1.45 - ic), 0, 1)
    m = 1 - n * n * (3 - 2 * n) * np.float32(e["guc"] / 100)
    m8 = np.uint8(m * 255 + 0.5)
    return cv2.multiply(a, cv2.merge([m8, m8, m8, np.full_like(m8, 255)]), scale=1 / 255)


@lru_cache(2)
def _taneler():
    return np.random.default_rng(7).normal(0, 1, (1024, 1024)).astype(np.float32)


@lru_cache(4)
def _tane_karosu(boy):
    """boy: tanenin bu kopyadaki piksel boyu. Karo dikişsiz döşenir."""
    t = _taneler()
    if boy > 1.05:
        t = cv2.GaussianBlur(np.pad(t, 32, "wrap"), (0, 0), boy / 2.4)[32:-32, 32:-32]
        t = t / t.std()
    return t * min(boy, 1.0)  # küçük kopyada taneler birbirini götürür


def _gren(a, e, s):
    h, w = a.shape[:2]
    t = _tane_karosu(round(e["boyut"] * s, 3))
    t = np.tile(t, (h // 1024 + 1, w // 1024 + 1))[:h, :w] * np.float32(e["guc"] * 0.55)
    y = cv2.cvtColor(a, cv2.COLOR_BGRA2GRAY).astype(np.float32) / 255
    t *= 0.35 + 2.6 * y * (1 - y)  # filmde tane en çok orta tonda görünür
    t = np.int16(np.rint(t * (a[..., 3] / np.float32(255))))
    r = cv2.add(a, cv2.merge([t, t, t, np.zeros_like(t)]), dtype=cv2.CV_8U)
    return _alfaya_sigdir(r, a[..., 3])


_ISLEV = {  # uygulama sırası
          "bulanik": lambda a, e, s: _bulanik(a, e["yaricap"] * s / 2), "hareket": _hareket, "keskin": _keskin, "karakalem": _karakalem, "mozaik": _mozaik,
          "kayma": _kayma, "parla": _parla, "kose": _kose, "gren": _gren}


def uygula(a, d, s=1.0):
    """a: (h, w, 4). Yeni dizi döner; a değişmez."""
    r = np.ascontiguousarray(a)
    for tur, islev in _ISLEV.items():
        if tur in d and d[tur]["ac"]:
            r = islev(r, d[tur], s)
    return r.copy() if r is a else r
