# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Derin ses tasarımı çalgıları: dalga tablosu, toplamalı, dört işlemcili FM, tanecikli, yaylı tel. calgi.py bunları öbür çalgılarla birlikte sunar.

Üretici işlevler calgi.py'dekiler gibidir: (ayar, perde, tut, ornekler) alır, (2, n) döndürür.
"""
from functools import lru_cache

import math

import numpy as np

import ses
from ses import HIZ, bantla, gurultu, hz, siklik, sure, zarf

SUZGECLER = ("Alçak geçiren", "Yüksek geçiren", "Bant geçiren", "Çentik")
UNLULER = {"A": (750, 1200, 2600, 3500), "E": (480, 1900, 2550, 3500), "I": (290, 2250, 3000, 3700), "İnce O": (420, 1500, 2300, 3300), "O": (450, 850, 2500, 3400), "U": (320, 750, 2300, 3300)}


def _unlu(ad, f):
    """Ünlünün f sıklıklarını ne kadar güçlendirdiği."""
    f = np.asarray(f, np.float64)[..., None]
    b = np.array(UNLULER[ad])
    return (np.array([1, 0.6, 0.3, 0.2]) / (1 + ((f - b) / (60 + 0.06 * b)) ** 2)).sum(-1) + 0.02


# --- dalga tablosu ---

HARMONIK = 512
TABLOLAR = ("Temel dalgalar", "Darbe genişliği", "Eşzamanlı testere", "Ünlüler", "Tarak", "Cam", "Titreştirilmiş sinüs", "Basamak", "Kendi sesim")


def _donustur(kareler):
    """Bir dönemlik dalgalar (kare, 4096) -> harmonikler; tonlu() sinüs toplamı beklediği için çeyrek tur döndürülür."""
    return np.fft.rfft(kareler)[:, 1:HARMONIK + 1] * 1j / (kareler.shape[1] / 2)


@lru_cache(None)
def tablo(ad):
    """Tablonun kareleri: (kare, harmonik). Kareler arasında gezilir."""
    k = np.arange(1, HARMONIK + 1)
    t = np.arange(4096) / 4096
    if ad == "Temel dalgalar":
        c = np.stack([ses.harmonikler(d, HARMONIK) for d in ("Sinüs", "Üçgen", "Testere", "Kare", "Dar darbe")])
    elif ad == "Darbe genişliği":
        c = np.stack([np.sin(np.pi * k * g) / k for g in np.linspace(0.5, 0.03, 16)])
    elif ad == "Eşzamanlı testere":
        c = _donustur(np.stack([1 - 2 * (t * o % 1) for o in np.linspace(1, 6, 24)]))
    elif ad == "Ünlüler":
        c = np.stack([_unlu(u, k * 130.0) / k ** 0.7 for u in UNLULER])
    elif ad == "Tarak":
        c = np.stack([(0.5 + 0.5 * np.cos(2 * np.pi * k / b)) ** 2 / k ** 0.8 for b in np.geomspace(14, 2, 16)])
    elif ad == "Cam":
        c = np.stack([np.isin(k, l) / k ** 0.35 for l in ((1, 2), (1, 3, 8), (1, 4, 9, 14), (2, 5, 11, 17), (1, 6, 13, 23, 31), (3, 7, 16, 29, 41))])
    elif ad == "Titreştirilmiş sinüs":
        c = _donustur(np.stack([np.sin(2 * np.pi * t + i * np.sin(2 * np.pi * o * t)) for i, o in zip(np.linspace(0, 7, 20), np.repeat((1, 2), 10))]))
    else:  # Basamak
        c = _donustur(np.stack([np.round(np.sin(2 * np.pi * t) * b) / b for b in (32, 12, 8, 6, 4, 3, 2, 1)]))
    c = c.astype(np.complex64)
    c /= np.sqrt((np.abs(c) ** 2).sum(1, keepdims=True)) * 1.6
    c.flags.writeable = False
    return c


_kayit_tablosu = {}  # kaydın kimliği -> (kayıt, tablo)


def kayit_tablosu(x, kare=32):
    """Kaydın içinden eşit aralıklı alınan kareler; her biri o andaki harmoniklerdir."""
    if id(x) in _kayit_tablosu and _kayit_tablosu[id(x)][0] is x:
        return _kayit_tablosu[id(x)][1]
    y = x.mean(0)
    dolu = np.flatnonzero(np.abs(y) > 0.02 * max(float(np.abs(y).max()), 1e-6))
    y = y[dolu[0]:dolu[-1] + 1] if len(dolu) else y
    W = 4096
    if len(y) < W:
        y = np.pad(y, (0, W - len(y)))
    orta = len(y) // 2
    f = ses.perde(y[max(0, orta - W // 2):][:W]) or ses.perde(y[:W]) or 110.0
    yer = np.linspace(0, len(y) - W, kare).astype(int)
    T = np.abs(np.fft.rfft(y[yer[:, None] + np.arange(W)] * np.hanning(W), axis=1))
    i = np.round(np.arange(1, HARMONIK + 1) * f * W / HIZ).astype(int)
    c = np.where(i < W // 2 - 1, np.maximum(np.maximum(T[:, np.minimum(i, W // 2 - 1) - 1], T[:, np.minimum(i, W // 2)]), T[:, np.minimum(i, W // 2 - 1) + 1]), 0)
    c = (c / np.maximum(np.sqrt((c ** 2).sum(1, keepdims=True)), 1e-6) / 1.6).astype(np.complex64)
    if len(_kayit_tablosu) > 8:
        _kayit_tablosu.clear()
    _kayit_tablosu[id(x)] = x, c
    return c


def tablo_sec(ad, a, ornekler):
    if ad != "Kendi sesim":
        return tablo(ad)
    x = (ornekler or {}).get(a.get("ses"))
    return tablo("Temel dalgalar") if x is None else kayit_tablosu(x)


def _ayar_osc(no, ad, duz, okt=0):
    return [(f"t{no}", "Tablo", TABLOLAR, ad), (f"t{no}yer", "Yer", 0, 100, 40), (f"t{no}okt", "Oktav", -3, 3, okt), (f"t{no}ince", "İnce ayar", -100, 100, 0), (f"t{no}duz", "Düzey", 0, 100, duz)]


_ZARF = [("a", "Giriş", 0, 100, 6), ("d", "Düşüş", 0, 100, 45), ("s", "Tutma", 0, 100, 70), ("r", "Bırakış", 0, 100, 30)]
TABLO = (_ayar_osc(1, "Temel dalgalar", 80) + _ayar_osc(2, "Ünlüler", 0)
         + [("gezz", "Zarfla gez", -100, 100, 30), ("gezd", "Gezme süresi", 0, 100, 55), ("gezl", "Salınımla gez", 0, 100, 0), ("gezhz", "Salınım hızı", 1, 200, 15)]
         + [("birlik", "Kopya sayısı", 1, 7, 1), ("acik", "Kopya açıklığı", 0, 100, 25), ("gen", "Genişlik", 0, 100, 60)]
         + [("suz", "Süzgeç", SUZGECLER, "Alçak geçiren"), ("kesim", "Kesim", 0, 100, 90), ("rez", "Rezonans", 0, 100, 10), ("fm", "Zarf miktarı", -100, 100, 0), ("fd", "Süzgeç düşüş", 0, 100, 40)]
         + _ZARF)


def dalga_tablosu(a, perde, tut, ornekler=None):
    ADIM = 512
    z = zarf(tut, sure(a["a"]), sure(a["d"]), a["s"] / 100, sure(a["r"]))
    n = len(z)
    t = np.arange(0, n + ADIM, ADIM) / HIZ
    gez = a["gezz"] * np.exp(-3 * t / max(sure(a["gezd"]), 0.01)) + a["gezl"] / 2 * np.sin(2 * np.pi * a["gezhz"] / 10 * t)
    kesim = siklik(np.clip(a["kesim"] + a["fm"] * np.exp(-3 * t / max(sure(a["fd"]), 0.01)), 0, 100))
    c = np.zeros((2, n), np.float32)
    birlik = int(a["birlik"])
    yer = np.linspace(-1, 1, birlik) if birlik > 1 else np.zeros(1)
    evre = np.random.default_rng(5).random((2, 7))
    for o in (1, 2):
        duz = a[f"t{o}duz"] / 100
        if not duz:
            continue
        T = tablo_sec(a[f"t{o}"], a, ornekler)
        f0 = hz(perde + 12 * a[f"t{o}okt"] + a[f"t{o}ince"] / 100)
        k = max(1, min(HARMONIK, int(18500 / f0)))
        p = np.clip((a[f"t{o}yer"] + gez) / 100, 0, 1) * (len(T) - 1)
        i = np.minimum(p.astype(int), len(T) - 2)
        g = (p - i)[:, None].astype(np.float32)
        H = T[i, :k] * (1 - g) + T[i + 1, :k] * g
        H = H * np.abs(ses.suzgec_yanit(a["suz"], np.arange(1, k + 1) * f0, kesim[:, None], a["rez"] / 100 * 0.95))
        for b in range(birlik):
            x = ses.tonlu(H, f0 * 2 ** (yer[b] * a["acik"] / 100 / 12), n, evre[o - 1, b] if birlik > 1 else 0.0, ADIM)
            s = ses.yay(duz / birlik ** 0.5, yer[b] * a["gen"] / 100)
            c[0] += x * s[0]
            c[1] += x * s[1]
    return c * z * 0.6


# --- toplamalı ---

CUBUK = 32
TOPLA = [("adet", "Üst ses sayısı", 1, 64, 32), ("egim", "Koyuluk", 0, 100, 30), ("tek", "Tek ve çift", -100, 100, 0), ("uyumsuz", "Uyumsuzluk", 0, 100, 0), ("sikis", "Aralık", 50, 200, 100),
         ("unlu", "Ünlü", ("Yok", *UNLULER), "Yok"), ("unlug", "Ünlü gücü", 0, 100, 70),
         ("tizd", "Tizlerin sönümü", 0, 100, 25), ("tizg", "Tizlerin gecikmesi", 0, 100, 0), ("oynak", "Kıpırtı", 0, 100, 15), ("oynakhz", "Kıpırtı hızı", 1, 100, 12), ("gen", "Genişlik", 0, 100, 40)] + _ZARF


def kismiler(genlik, sik, n, evre, adim=512):
    """Sıklığı sabit sinüslerin toplamı. genlik: (kare + 1, sinüs) ya da kanal başına (2, kare + 1, sinüs); kareler arasında düz geçilir."""
    ic = np.exp(2j * np.pi * np.outer(sik, np.arange(adim)) / HIZ).astype(np.complex64)
    kare = genlik.shape[-2] - 1
    don = np.exp(1j * (2 * np.pi * np.outer(np.arange(kare) * adim / HIZ, sik) + evre)).astype(np.complex64)
    r = np.arange(adim, dtype=np.float32) / adim
    x = ((genlik[..., :-1, :] * don) @ ic).imag * (1 - r) + ((genlik[..., 1:, :] * don) @ ic).imag * r
    return x.reshape(*genlik.shape[:-2], -1)[..., :n].astype(np.float32)


def toplamali(a, perde, tut, ornekler=None):
    ADIM = 512
    z = zarf(tut, sure(a["a"]), sure(a["d"]), a["s"] / 100, sure(a["r"]))
    n, f0 = len(z), hz(perde)
    k = np.arange(1, int(a["adet"]) + 1)
    e = np.random.default_rng(11)
    kay, evre, yon, hizi = e.uniform(-1, 1, 64), e.uniform(0, 2 * np.pi, 64), e.uniform(-1, 1, 64), e.uniform(0.5, 1.5, 64)
    kay[0] = yon[0] = 0
    sik = f0 * (1 + (k - 1) * a["sikis"] / 100) * np.sqrt(1 + (a["uyumsuz"] / 100) ** 2 * 0.02 * (k * k - 1)) * (1 + kay[k - 1] * a["uyumsuz"] / 100 * 0.04)
    cubuk = np.zeros(64)
    cubuk[:CUBUK] = np.array(a.get("cubuk") or [100] * CUBUK) / 100
    cubuk[CUBUK:] = cubuk[CUBUK - 1]
    g = cubuk[k - 1] ** 1.5 * k ** -(0.4 + 1.8 * a["egim"] / 100)
    g = g * np.where(k % 2 == 1, 1, min(1, 1 + a["tek"] / 100)) * np.where((k % 2 == 0) | (k == 1), 1, min(1, 1 - a["tek"] / 100))
    if a["unlu"] != "Yok":
        g = g * (1 - a["unlug"] / 100 + a["unlug"] / 100 * 1.6 * _unlu(a["unlu"], sik))
    var = (sik < 18000) & (g > 1e-5)
    if not var.any():
        return np.zeros((2, n), np.float32)
    k, sik, g = k[var], sik[var], g[var] / np.sqrt((g[var] ** 2).sum()) * 0.4
    t = np.arange(0, n + 2 * ADIM, ADIM)[:-(-n // ADIM) + 1, None] / HIZ
    G = g * np.exp(-t * (a["tizd"] / 100) ** 2 * 1.6 * (k - 1))
    if a["tizg"]:
        G = G * np.clip(t / (0.004 + (a["tizg"] / 100) ** 2 * 0.16 * (k - 1)), 0, 1)
    G = G * (1 + a["oynak"] / 100 * 0.9 * np.sin(2 * np.pi * a["oynakhz"] / 10 * hizi[k - 1] * t + evre[k - 1]))
    p = ses.yay(1, yon[k - 1] * a["gen"] / 100)
    return kismiler((G[None] * p[:, None]).astype(np.float32), sik, n, evre[k - 1], ADIM) * z


# --- dört işlemcili FM ---

# bağlantı: (işlemci -> onu titreştirenler, duyulanlar); numaralar 1-4, hesap 4'ten 1'e
BAGLANTI = {"4 > 3 > 2 > 1": ({1: (2,), 2: (3,), 3: (4,)}, (1,)), "4 + 3 > 2 > 1": ({1: (2,), 2: (3, 4)}, (1,)), "4 > 3, 3 + 2 > 1": ({1: (2, 3), 3: (4,)}, (1,)),
            "4 + 3 + 2 > 1": ({1: (2, 3, 4)}, (1,)), "4 > 3 ve 2 > 1": ({1: (2,), 3: (4,)}, (1, 3)), "4 > 3, 2 ve 1": ({1: (4,), 2: (4,), 3: (4,)}, (1, 2, 3)),
            "4 > 3, yalın 2 ve 1": ({3: (4,)}, (1, 2, 3)), "Dördü de duyulur": ({}, (1, 2, 3, 4))}
FM4 = ([("bag", "Bağlantı", tuple(BAGLANTI), "4 > 3 ve 2 > 1"), ("geri", "Geri besleme", 0, 100, 20), ("acik", "Açıklık", 0, 100, 15)]
       + [x for i, (oran, duz, d, s) in enumerate(((100, 90, 70, 40), (100, 45, 50, 20), (100, 60, 65, 30), (1400, 30, 35, 0)), 1) for x in (
           (f"o{i}", "Oran", 25, 1600, oran), (f"g{i}", "Düzey", 0, 100, duz), (f"a{i}", "Giriş", 0, 100, 0), (f"d{i}", "Düşüş", 0, 100, d), (f"s{i}", "Tutma", 0, 100, s))]
       + [("r", "Bırakış", 0, 100, 30)])


@lru_cache(32)
def _beslemeli(b):
    """Kendini b kadar titreştiren sinüsün bir dönemi: y = sin(w + b*y)."""
    w = np.linspace(0, 2 * np.pi, 2049)
    y = np.sin(w)
    for _ in range(60):
        y = 0.5 * y + 0.5 * np.sin(w + b * y)
    return y.astype(np.float32)


def fm4(a, perde, tut, ornekler=None):
    z = zarf(tut, 0, 1, 1, sure(a["r"]))
    n, f0 = len(z), hz(perde)
    KAT = 2 if perde > 47 else 1  # tizde üst sesler katlanmasın diye iki kat sık hesaplanır
    t = np.arange(n * KAT, dtype=np.float64) / (HIZ * KAT)
    kim, duyulan = BAGLANTI[a["bag"]]
    tiz = min(1, 1500 / f0) ** 0.5

    def guc(j):
        """j'nin titreştirme gücü, tur."""
        return (a[f"g{j}"] / 100) ** 1.7 * 1.5 * tiz

    def yayilim(i):
        """i'nin en tiz üst sesi, yaklaşık (Hz)."""
        b = f0 * a[f"o{i}"] / 100 * (1 + a["geri"] / 100 * 6 * tiz if i == 4 else 1)
        return b + sum((2 * np.pi * guc(j) + 1.5 * (guc(j) > 0.01)) * yayilim(j) for j in kim.get(i, ()))
    while tiz > 0.02 and max(map(yayilim, duyulan)) > 0.62 * HIZ * KAT:  # tiz notada parlaklık katlanmayacak kadar azalır
        tiz *= 0.85
    zarflar = {}
    for i in (1, 2, 3, 4):
        if a[f"g{i}"]:
            e = zarf(n, sure(a[f"a{i}"]), sure(a[f"d{i}"]), a[f"s{i}"] / 100, 0)[:n]
            zarflar[i] = np.repeat(e, KAT) if KAT > 1 else e
    c = []
    for yon in ((0,) if not a["acik"] else (-1, 1)):
        cikan = {}
        for i in (4, 3, 2, 1):
            if i not in zarflar:
                continue
            f = f0 * a[f"o{i}"] / 100 * 2 ** (yon * a["acik"] / 100 * 0.12 * (1 + i % 2) / 12)
            if f > 17000:
                continue
            faz = (f * t % 1).astype(np.float32)
            for j in kim.get(i, ()):
                if j in cikan:
                    faz = faz + cikan[j] * guc(j)
            if i == 4 and a["geri"]:
                y = np.interp(faz % 1, np.linspace(0, 1, 2049, dtype=np.float32), _beslemeli(a["geri"] / 100 * 0.95 * tiz)).astype(np.float32)
            else:
                y = np.sin(2 * np.pi * faz)
            cikan[i] = y * zarflar[i]
        c.append(sum((cikan[i] * (a[f"g{i}"] / 100) ** 1.5 for i in duyulan if i in cikan), np.zeros(n * KAT, np.float32)))
    x = np.stack(c * (2 // len(c)))
    if KAT > 1:
        m = ses._hizli(n * KAT + 512)
        X = np.fft.rfft(x, m)[:, :m // 4 + 1]
        X[:, int(20500 / HIZ * m / 2):] = 0
        x = np.fft.irfft(X, m // 2)[:, :n] / 2
    x = x - _kayma(x, max(1, round(HIZ / f0 * 2 * math.ceil(0.02 * f0))))
    return (x * z * 0.4 / len(duyulan) ** 0.5).astype(np.float32)


def _kayma(x, en):
    """Dalganın sıfırdan ne kadar kaydığı: çevresindeki en örneğin ortalaması. Titreştirici sesle aynı sıklıktaysa FM dalgayı yukarı ya da aşağı iter."""
    n = x.shape[1]
    t = np.concatenate((np.zeros((2, 1)), np.cumsum(x, 1, dtype=np.float64)), 1)
    a, b = np.maximum(np.arange(n) - en // 2, 0), np.minimum(np.arange(n) - en // 2 + en, n)
    return (t[:, b] - t[:, a]) / (b - a)


# --- tanecikli ---

KAYNAKLAR = ("Koro", "Cam", "Nefes", "Yaylı", "Kendi sesim")
TANE = [("kay", "Kaynak", KAYNAKLAR, "Koro"), ("temel", "Kaynaktaki perde", 0, 127, 60), ("yer", "Yer", 0, 100, 20), ("hiz", "İlerleme hızı (%)", -200, 200, 30), ("dagil", "Yer dağınıklığı", 0, 100, 15),
        ("boy", "Tane boyu (ms)", 5, 400, 110), ("sik", "Saniyedeki tane", 2, 120, 35), ("duzen", "Zaman dağınıklığı", 0, 100, 50), ("bicim", "Tane biçimi", ("Yumuşak", "Vurmalı", "Ters"), "Yumuşak"),
        ("perde", "Perde", -24, 24, 0), ("pdag", "Perde dağınıklığı", 0, 100, 5), ("okt", "Oktav sıçraması", 0, 100, 0), ("ters", "Ters çalan taneler", 0, 100, 0), ("gen", "Genişlik", 0, 100, 60)] + [
        ("a", "Giriş", 0, 100, 25), ("d", "Düşüş", 0, 100, 60), ("s", "Tutma", 0, 100, 90), ("r", "Bırakış", 0, 100, 50)]


@lru_cache(None)
def kaynak(ad):
    """Tanelerin alındığı hazır ses: Do 4, üç saniye."""
    n = 3 * HIZ
    if ad == "Yaylı":
        c = yayli({**{x[0]: x[-1] for x in YAYLI}, "kisi": 5}, 60, n)[:, :n]
    elif ad == "Cam":
        e, t = np.random.default_rng(2), np.arange(n) / HIZ
        c = sum(np.stack([np.sin(2 * np.pi * hz(60) * o * t + e.uniform(0, 6)) for _ in range(2)]) * (0.6 + 0.4 * np.sin(2 * np.pi * e.uniform(0.2, 0.9) * t + e.uniform(0, 6))) / (1 + i * 0.5)
                for i, o in enumerate((1, 2, 2.99, 4.03, 5.98, 8.05)))
    elif ad == "Nefes":
        c = np.stack([bantla(gurultu(n, 71 + i), lambda f: ses.suzgec_yanit("Bant geçiren", f, hz(60) * 2, 0.75) + 0.4 * ses.suzgec_yanit("Bant geçiren", f, hz(60) * 5, 0.6)) for i in (0, 1)])
    else:
        t, c = np.arange(0, n + 512, 512) / n * 512 / 512, np.zeros((2, n), np.float32)
        k = np.arange(1, 60)
        u = [_unlu(x, k * hz(60)) / k ** 0.6 for x in ("A", "O", "U", "E", "A")]
        p = np.clip(np.arange(len(t)) * 512 / n, 0, 1) * 3.999
        G = np.stack([u[int(q)] * (1 - q % 1) + u[int(q) + 1] * (q % 1) for q in p])
        zaman = np.arange(n) / HIZ
        for i in range(6):
            f = hz(60) * 2 ** ((np.linspace(-0.14, 0.14, 6)[i] + 0.12 * np.sin(2 * np.pi * (4.6 + 0.25 * i) * zaman + i)) / 12)
            c += ses.tonlu(G, f, n, i / 6, 512) * ses.yay(1, (-1, 1, -0.5, 0.5, 0, 0.2)[i])[:, None]
    c = (c / np.abs(c).max() * 0.8).astype(np.float32)
    c.flags.writeable = False
    return c


@lru_cache(32)
def _tane_zarfi(bicim, n):
    t = (np.arange(n, dtype=np.float32) + 0.5) / n
    if bicim == "Yumuşak":
        return np.sin(np.pi * t) ** 2
    z = np.minimum(t / 0.03, 1) * np.exp(-4 * t) * np.minimum((1 - t) / 0.1, 1)
    return z if bicim == "Vurmalı" else z[::-1]


def tanecikli(a, perde, tut, ornekler=None):
    x = (ornekler or {}).get(a.get("ses")) if a["kay"] == "Kendi sesim" else kaynak(a["kay"])
    if x is None:
        return np.zeros((2, 64), np.float32)
    z = zarf(tut, sure(a["a"]), sure(a["d"]), a["s"] / 100, sure(a["r"]))
    n, m = len(z), x.shape[1]
    e = np.random.default_rng(1000 + int(perde))
    L = max(64, int(a["boy"] * HIZ / 1000))
    adet = int(np.ceil(n * a["sik"] / HIZ)) + 1
    r = e.uniform(-1, 1, (6, adet))
    ara = HIZ / a["sik"]
    bas = np.clip((np.arange(adet) + r[0] * a["duzen"] / 200) * ara, 0, None).astype(int)
    oran = 2 ** ((perde - (a["temel"] if a["kay"] == "Kendi sesim" else 60) + a["perde"] + r[1] * a["pdag"] / 100 * 2 + 12 * np.sign(r[2]) * (np.abs(r[2]) < a["okt"] / 100)) / 12)
    yer = (a["yer"] / 100 * m + bas * a["hiz"] / 100 + r[3] * a["dagil"] / 100 * m / 2) % m
    tersi = np.abs(r[4]) < a["ters"] / 100
    pan = ses.yay(1, r[5] * a["gen"] / 100)
    w = _tane_zarfi(a["bicim"], L)
    c = np.zeros((2, n + L), np.float32)
    y = np.arange(L)
    for i in range(adet):
        if bas[i] >= n:
            break
        t = yer[i] + (y[::-1] if tersi[i] else y) * oran[i]
        t = np.abs((t + m - 1) % max(2 * m - 2, 1) - (m - 1))  # kaydın ucunda geri döner
        j = np.minimum(t.astype(np.int64), max(m - 2, 0))
        f = (t - j).astype(np.float32)
        u, s = x.take(j, 1), x.take(np.minimum(j + 1, m - 1), 1)
        c[:, bas[i]:bas[i] + L] += (u + (s - u) * f) * (w * pan[:, i, None])
    return c[:, :n] * z / max(1.0, L / ara * 0.5) ** 0.5 * 0.7


# --- yaylı tel ---

# en pes tel, gövde titreşimleri (Hz, keskinlik, güç), parlaklık (Hz)
YAYLILAR = {
    "Keman": (55, ((280, 12, 1.0), (460, 14, 1.3), (560, 14, 1.1), (900, 6, 0.6), (1300, 5, 0.6), (2600, 2.2, 1.3), (4200, 3, 0.5)), 5200),
    "Viyola": (48, ((220, 11, 1.1), (360, 13, 1.2), (480, 13, 1.0), (780, 6, 0.7), (1150, 5, 0.6), (2000, 2.4, 1.0), (3300, 3, 0.4)), 4000),
    "Viyolonsel": (36, ((100, 9, 1.1), (185, 11, 1.3), (230, 11, 1.0), (420, 5, 0.8), (700, 5, 0.7), (1400, 2.4, 0.9), (2300, 3, 0.4)), 3000),
    "Kontrbas": (28, ((62, 8, 1.1), (110, 10, 1.3), (180, 8, 1.0), (330, 5, 0.7), (600, 4, 0.6), (1100, 2.5, 0.6)), 1900),
    "Kabak kemane": (50, ((330, 7, 1.5), (640, 6, 1.4), (1050, 5, 1.0), (1700, 4, 0.9), (2900, 3, 0.5)), 3600),
    "Klasik kemençe": (57, ((420, 9, 1.4), (760, 8, 1.3), (1180, 6, 0.9), (2100, 4, 0.9), (3300, 3, 0.6)), 4600),
}
CALIS = ("Yay", "Titrek yay", "Parmakla çekme")
YAYLI = [("calgi", "Çalgı", tuple(YAYLILAR), "Keman"), ("calis", "Çalış", CALIS, "Yay"), ("baski", "Yay baskısı", 0, 100, 50), ("yer", "Yay yeri", 4, 40, 12), ("hisir", "Yay hışırtısı", 0, 100, 30),
         ("govde", "Gövde", 0, 100, 70), ("sur", "Sürdin", 0, 100, 0), ("vib", "Vibrato", 0, 100, 45), ("vibhz", "Vibrato hızı", 30, 80, 56), ("vibgec", "Vibrato gecikmesi", 0, 100, 25),
         ("kisi", "Çalan kişi", 1, 8, 1), ("acik", "Kişiler arası fark", 0, 100, 40), ("gen", "Genişlik", 0, 100, 50), ("a", "Giriş", 0, 100, 20), ("kab", "Kabarma", 0, 100, 20), ("r", "Bırakış", 0, 100, 27)]


def _govde(f, ad, g):
    f = np.asarray(f, np.float32)
    y = 0
    for s, q, k in YAYLILAR[ad][1]:
        w = f / s
        y = y + k * (w / q) / np.sqrt((1 - w * w) ** 2 + (w / q) ** 2)
    return 1 - g + g * (0.18 + 1.5 * y)


def _dolas(n, tohum, hiz=5.0):
    """-1 ile 1 arasında yavaş, düzensiz yürüyen değer; hiz: saniyedeki dönüm."""
    ara = HIZ / hiz
    m = int(n / ara) + 3
    return np.interp(np.arange(n), np.arange(m) * ara, np.random.default_rng(tohum).uniform(-1, 1, m)).astype(np.float32)


def yayli(a, perde, tut, ornekler=None):
    ad, f0 = a["calgi"], hz(perde)
    if a["calis"] == "Parmakla çekme":
        return _pizzicato(a, perde, tut)
    ADIM = 256
    z = zarf(tut, max(sure(a["a"]), 0.004), 1, 1, sure(a["r"]))
    n = len(z)
    t = np.arange(n, dtype=np.float32) / HIZ
    baski, tiz = a["baski"] / 100, YAYLILAR[ad][2] * (1 - 0.65 * a["sur"] / 100)
    kare = np.minimum(np.arange(0, n + ADIM, ADIM), n - 1)
    kisi, c = int(a["kisi"]), np.zeros((2, n), np.float32)
    if a["calis"] == "Titrek yay":
        q = 13 * t + 0.35 * _dolas(n, 9)
        yay = 0.35 + 0.65 * np.abs(np.sin(np.pi * q)) ** 0.6
    else:
        yay = 1 - a["kab"] / 100 * 0.6 * np.exp(-t / 0.25) + 0.06 * _dolas(n, 8)
    guc = z * yay
    k = np.arange(1, max(2, min(80, int(17000 / f0))) + 1)
    for i in range(kisi):
        e = np.random.default_rng(100 + i)
        fark = a["acik"] / 100 if kisi > 1 else 0
        gec = a["vibgec"] / 50 * e.uniform(1 - fark * 0.5, 1 + fark * 0.5)
        vhz = a["vibhz"] / 10 * e.uniform(1 - 0.12 * fark, 1 + 0.12 * fark)
        v = np.sin(2 * np.pi * vhz * t + 0.5 * _dolas(n, 20 + i, 1.5) + (e.uniform(0, 6) if i else 0)) * np.clip((t - gec) / 0.35, 0, 1) * a["vib"] / 100
        yarim = 0.32 * v + 0.035 * _dolas(n, 40 + i, 9) + fark * 0.13 * (2 * i / max(kisi - 1, 1) - 1) - 0.25 * np.exp(-t / 0.035) * (0.3 + baski)
        f = f0 * 2 ** (yarim / 12)
        # telin titreşimi testere gibidir; yayın durduğu yerdeki üst sesler zayıflar, gövde sıklığa göre süzer. Vibratoda üst sesler gövdenin tepelerinden geçtikçe parlayıp söner
        ks = k * f[kare, None]
        parlak = tiz * (0.45 + 0.9 * baski) * (0.45 + 0.55 * guc[kare, None])
        H = np.abs(np.sin(np.pi * k * a["yer"] / 100)) ** 0.6 / k ** 0.92 * np.exp(-ks / parlak) * _govde(ks, ad, a["govde"] / 100)
        x = ses.tonlu(H, f, n, e.random() if i else 0.0, ADIM)
        s = ses.yay(1 / kisi ** 0.6, (2 * i / max(kisi - 1, 1) - 1) * a["gen"] / 100 if kisi > 1 else 0)
        c += x * s[:, None]
    if a["hisir"]:
        h = bantla(gurultu(n, 33), lambda q: _govde(q, ad, 1.0) * (q / (q + 500)) / (1 + (q / (tiz * 1.2)) ** 2) ** 0.5)
        faz = np.cumsum(np.full(n, f0 / HIZ, np.float32)) % 1  # hışırtı, telin yaydan kurtulduğu anlarda yoğunlaşır
        c += h * a["hisir"] / 100 * (0.10 + 0.05 * baski + 0.5 * np.exp(-t / 0.03) * (0.3 + baski)) * (0.4 + 1.2 * (1 - faz))
    olcek = 0.33 / max(float(np.sqrt((H.max(0) ** 2).sum())), 1e-6)
    return (c * guc * olcek).astype(np.float32)


def _pizzicato(a, perde, tut):
    from calgi import _tel
    n = max(int(min(1.6, 0.5 + 60 / hz(perde)) * HIZ), 4000)
    n = min(n, tut + max(int(sure(a["r"]) * HIZ), 4000))
    f0 = hz(perde)
    x = _tel(f0, n, 16 + (64 - min(perde, 64)) * 0.25, 28 + a["baski"] * 0.25 - a["sur"] * 0.2, max(a["yer"], 14), 7)
    x = bantla(x, lambda q: _govde(q, a["calgi"], a["govde"] / 100))
    x = x / max(float(np.abs(x).max()), 1e-6) * 0.5
    m = min(n, 2500)
    x[-m:] *= np.linspace(1, 0, m, dtype=np.float32)
    return ses.ikili(x).copy()


AYARLAR = {"tablo": TABLO, "topla": TOPLA, "fm4": FM4, "tane": TANE, "yayli": YAYLI}
ADLAR = {"tablo": "Dalga tablosu", "topla": "Toplamalı", "fm4": "Dörtlü FM", "tane": "Tanecikli", "yayli": "Yaylı tel"}
BOLEN = {"fm4": {f"o{i}": 100 for i in (1, 2, 3, 4)}}
URETICI = {"tablo": dalga_tablosu, "topla": toplamali, "fm4": fm4, "tane": tanecikli, "yayli": yayli}
SESLI = {"tablo": ("t1", "t2"), "tane": ("kay",)}  # "Kendi sesim" seçilebilen ayarlar


def kayitli_mi(tur, ayar):
    """Çalgı şu an bir ses dosyasından mı besleniyor."""
    return any(ayar.get(k) == "Kendi sesim" for k in SESLI.get(tur, ()))


HAZIR = {
    "Dalga tablosu": {
        "Gezen zemin": ("tablo", {"t1": "Ünlüler", "t1yer": 30, "t2": "Temel dalgalar", "t2yer": 45, "t2okt": -1, "t2duz": 40, "gezz": 0, "gezl": 60, "gezhz": 3, "birlik": 5, "gen": 100, "a": 45, "s": 90, "r": 60, "kesim": 80}),
        "Yırtıcı bas": ("tablo", {"t1": "Eşzamanlı testere", "t1yer": 15, "t1okt": -2, "t2": "Temel dalgalar", "t2yer": 0, "t2okt": -2, "t2duz": 60, "gezz": 0, "gezl": 70, "gezhz": 40, "a": 2, "s": 85, "r": 18, "kesim": 70, "rez": 25}),
        "Konuşan solo": ("tablo", {"t1": "Ünlüler", "t1yer": 0, "gezz": 100, "gezd": 60, "birlik": 3, "acik": 15, "a": 6, "s": 80, "r": 30}),
        "Cam telli": ("tablo", {"t1": "Cam", "t1yer": 70, "gezz": -60, "gezd": 40, "birlik": 3, "acik": 12, "gen": 90, "a": 0, "d": 62, "s": 0, "r": 55}),
        "Dijital orgcuk": ("tablo", {"t1": "Basamak", "t1yer": 45, "t2": "Darbe genişliği", "t2yer": 30, "t2okt": 1, "t2duz": 25, "gezz": 20, "a": 2, "s": 80, "r": 20, "kesim": 82})},
    "Derin sentez": {
        "Ayaz": ("topla", {"adet": 24, "uyumsuz": 35, "egim": 25, "tizd": 45, "oynak": 40, "gen": 90, "a": 0, "d": 78, "s": 0, "r": 65}),
        "Uzak koro": ("topla", {"unlu": "O", "unlug": 95, "adet": 40, "egim": 15, "oynak": 50, "gen": 80, "tizd": 0, "a": 48, "s": 90, "r": 60}),
        "Ağaç tokmak": ("topla", {"adet": 6, "tek": 100, "uyumsuz": 55, "egim": 45, "tizd": 85, "gen": 20, "oynak": 0, "a": 0, "d": 48, "s": 0, "r": 40}),
        "Açılan güneş": ("topla", {"adet": 64, "egim": 20, "tizd": 0, "tizg": 55, "oynak": 35, "gen": 100, "a": 30, "s": 95, "r": 58}),
        "Buzlu piyano": ("fm4", {"g2": 42, "o4": 1400, "g4": 38, "d4": 28, "g3": 55, "d1": 74, "s1": 0, "d3": 66, "s3": 0, "s2": 0, "r": 38}),
        "Metal bas": ("fm4", {"bag": "4 > 3 > 2 > 1", "o1": 50, "o2": 100, "o3": 100, "o4": 200, "g2": 60, "g3": 45, "g4": 40, "geri": 60, "s1": 60, "d2": 42, "s2": 15, "d3": 38, "acik": 0, "r": 18}),
        "Tapınak çanı": ("fm4", {"bag": "4 > 3 ve 2 > 1", "o1": 100, "o2": 350, "g2": 58, "d2": 72, "s2": 0, "o3": 200, "o4": 707, "g3": 45, "g4": 48, "d4": 66, "d1": 88, "s1": 0, "d3": 76, "s3": 0, "geri": 0, "r": 72}),
        "Pirinç üfleme": ("fm4", {"bag": "4 + 3 > 2 > 1", "g1": 85, "a1": 14, "s1": 85, "o2": 100, "g2": 52, "a2": 20, "d2": 50, "s2": 60, "g3": 25, "a3": 16, "s3": 40, "o4": 100, "g4": 20, "geri": 40, "s4": 30, "r": 24})},
    "Tanecikli": {
        "Koro bulutu": ("tane", {}), "Cam yağmuru": ("tane", {"kay": "Cam", "boy": 60, "sik": 18, "duzen": 100, "bicim": "Vurmalı", "okt": 45, "gen": 100, "a": 5, "r": 60}),
        "Rüzgâr": ("tane", {"kay": "Nefes", "boy": 260, "sik": 24, "dagil": 60, "pdag": 25, "gen": 100, "a": 45, "r": 65}),
        "Donmuş yaylı": ("tane", {"kay": "Yaylı", "yer": 45, "hiz": 0, "dagil": 8, "boy": 200, "sik": 30, "okt": 12, "gen": 85, "a": 35, "r": 58})},
    "Yaylı": {
        "Keman": ("yayli", {}), "Viyola": ("yayli", {"calgi": "Viyola"}), "Viyolonsel": ("yayli", {"calgi": "Viyolonsel", "yer": 10, "a": 24}), "Kontrbas": ("yayli", {"calgi": "Kontrbas", "a": 25, "vib": 20}),
        "Kabak kemane": ("yayli", {"calgi": "Kabak kemane", "hisir": 55, "vib": 60, "baski": 60, "vibgec": 10}),
        "Klasik kemençe": ("yayli", {"calgi": "Klasik kemençe", "hisir": 45, "vib": 55, "yer": 9, "vibgec": 12}),
        "Yaylı topluluğu": ("yayli", {"kisi": 7, "acik": 70, "gen": 90, "a": 30, "r": 40, "hisir": 20}),
        "Titrek yaylılar": ("yayli", {"calis": "Titrek yay", "kisi": 5, "acik": 80, "gen": 85, "vib": 15, "r": 32}),
        "Parmakla keman": ("yayli", {"calis": "Parmakla çekme"}), "Parmakla kontrbas": ("yayli", {"calgi": "Kontrbas", "calis": "Parmakla çekme"})}}
