# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Ses klipleri: şarkı düzenine konan kayıtların hesabı. Hız, perde, ters çalma, vuruş ve tempo bulma, dalga düzenleme. Arayüzü bilmez.

Klip, parçanın "klip" alanıdır; böyle parçada desen yoktur. "bas": kaydın kaçıncı saniyesinden başlar (tersse ters hâlinin).
"tempo" kaydın kendi temposudur; "uy" açıksa kayıt projenin temposuna uzatılır ya da kısaltılır.
"""
import numpy as np

import calisma
import ses
from ses import HIZ

AYARLAR = {"duzey": (0, 125, 80), "pan": (-100, 100, 0), "perde": (-24, 24, 0), "hiz": (25, 400, 100), "giris": (0, 20000, 4), "cikis": (0, 20000, 8),
           "tempo": (20, 400, 120), "uy": (0, 1, 0), "koru": (0, 1, 1), "ters": (0, 1, 0), "iz": (0, 200, 0)}  # en az, en çok, ilk; giris ve cikis ms


def yeni(ad, **ayar):
    return {"ses": ad, "bas": 0.0, **{a: x[2] for a, x in AYARLAR.items()}, **ayar}


def denetle(k):
    c = {"ses": str(k["ses"]), "bas": float(k.get("bas", 0))}
    if not 0 <= c["bas"] <= 1e5:
        raise ValueError(c["bas"])
    for ad, (az, cok, ilk) in AYARLAR.items():
        x = k.get(ad, ilk)
        c[ad] = min(max(x, az), cok) if type(x) in (int, float) and x == x else ilk
    return c


def oran(k, tempo):
    """Kaydın kaç kat hızlı çalındığı."""
    return (tempo / k["tempo"] if k["uy"] else 1.0) * k["hiz"] / 100


def anahtar(k, tempo):
    """Aynı sesi veren ayarlar aynı anahtarı verir."""
    return k["ses"], k["ters"], round(oran(k, tempo), 5), k["perde"], k["koru"]


def cevir(x, ters, r, perde, koru):
    """Bütün kaydın çalınacak hâli. r: hız; koru: hız değişince perde değişmez."""
    if ters:
        x = x[:, ::-1]
    p = perde if koru else perde + 12 * np.log2(r)
    if abs(r - 1) < 1e-4 and not perde:
        return x
    n = max(1, round(x.shape[1] / r))
    if not koru and not perde or not calisma.HAZIR:
        return ses.hizlandir(x, r, n)
    from pedalboard import time_stretch
    y = time_stretch(np.ascontiguousarray(x), HIZ, stretch_factor=float(r), pitch_shift_in_semitones=float(p), high_quality=x.shape[1] < 90 * HIZ)
    c = np.zeros((2, n), np.float32)
    m = min(n, y.shape[1])
    c[:, :m] = y[:, :m]
    return c


# --- çözümleme ---

ADIM = 256


def _degisim(x):
    """Sesin birden arttığı yerler: her ADIM örnekte bir değer."""
    m = x.mean(0)
    n = len(m) // ADIM - 3
    if n < 4:
        return np.zeros(0, np.float32)
    p = np.hanning(ADIM * 4).astype(np.float32)
    c, once = [], None
    k = np.lib.stride_tricks.sliding_window_view(m, ADIM * 4)[::ADIM][:n]
    for i in range(0, n, 2048):  # uzun kayıtta bellek şişmesin
        s = np.log1p(np.abs(np.fft.rfft(k[i:i + 2048] * p, axis=1)).astype(np.float32) * 20)
        s = np.add.reduceat(s, [1, 3, 6, 12, 24, 48, 96, 192, 320], axis=1)
        s = np.concatenate([s[:1] * 0 if once is None else once, s])
        c.append(np.maximum(np.diff(s, axis=0), 0).sum(1))
        once = s[-1:]
    return np.concatenate(c)


def vuruslar(x, duyarlik=50):
    """Kayıttaki vuruşların başladığı örnekler. duyarlik 0-100: büyüdükçe hafif vuruşlar da bulunur."""
    d = _degisim(x)
    if not len(d) or d.max() < 1e-3:
        return []
    d = d / np.percentile(d, 99.5)
    esik = 0.75 - 0.68 * duyarlik / 100
    en = 9
    pencere = np.lib.stride_tricks.sliding_window_view(np.pad(d, en, constant_values=0), 2 * en + 1)
    tepe = np.flatnonzero((d == pencere.max(1)) & (d > esik + pencere.mean(1) * 0.8))
    m, c = np.abs(x).max(0), []
    for i in tepe:
        b = max(0, i * ADIM - ADIM)  # değişimin görüldüğü pencere; vuruş onun içinde bir yerde başlar
        g = m[b:b + ADIM * 5]
        t = b + int(np.argmax(g > g.max() * 0.15))
        t = max(0, t - 32)
        if not c or t - c[-1] > HIZ // 25:
            c.append(t)
    return c


def tempo_bul(x):
    """Kaydın temposu; belli bir vuruş yoksa None."""
    d = _degisim(x[:, :90 * HIZ])
    kare = HIZ / ADIM
    if len(d) < 3 * kare or d.max() < 1e-3:
        return None
    d = np.convolve(d - d.mean(), [0.25, 0.5, 0.25], "same")
    n = 2 * len(d)
    o = np.fft.irfft(np.abs(np.fft.rfft(d, n)) ** 2)[:len(d)]
    o = o / o[0] / np.maximum(1 - np.arange(len(o)) / len(o), 0.2)
    t = np.arange(60, 190, 0.1)

    def al(k):
        return np.interp(60 / t * kare * k, np.arange(len(o)), o, right=0)
    puan = (al(1) + 0.7 * al(2) + 0.5 * al(4) + 0.3 * al(0.5)) * np.exp(-0.5 * (np.log2(t / 115) / 0.75) ** 2)
    i = int(puan.argmax())
    if puan[i] < 0.25:
        return None
    b, sure = float(t[i]), x.shape[1] / HIZ
    vurus = round(sure * b / 60)  # kırpılmış döngüyse uzunluğu tam vuruştur: tempoyu ondan bul
    if vurus in (4, 8, 12, 16, 24, 32, 64) and abs(vurus * 60 / sure / b - 1) < 0.02:
        return round(vurus * 60 / sure, 2)
    return round(b, 1)


# --- dalga düzenleme; hepsi yeni dizi verir, b ve s örnek sayısıdır ---

def sil(x, b, s):
    return np.concatenate([x[:, :b], x[:, s:]], 1)


def yapistir(x, b, y):
    return np.concatenate([x[:, :b], y, x[:, b:]], 1)


def carp(x, b, s, g0, g1=None):
    """Aralığın düzeyini g0'dan g1'e değiştirir."""
    c = x.copy()
    c[:, b:s] *= np.linspace(g0, g0 if g1 is None else g1, s - b, dtype=np.float32)
    return c


def tersle(x, b, s):
    c = x.copy()
    c[:, b:s] = x[:, b:s][:, ::-1]
    return c


def duzeyle(x, b, s, tavan=0.97):
    """En yüksek yeri tavana çıkarır."""
    return carp(x, b, s, tavan / max(float(np.abs(x[:, b:s]).max(initial=0)), 1e-6))


def sifira(x, n, en=300):
    """n'ye en yakın sıfır geçişi; oradan kesilen ses çıtlamaz."""
    b = max(0, n - en)
    m = x[:, b:n + en].mean(0)
    g = np.flatnonzero(np.signbit(m[1:]) != np.signbit(m[:-1]))
    return n if not len(g) else b + 1 + int(g[np.abs(g + 1 + b - n).argmin()])


def ozet(x):
    """Çizim için her ADIM örneğin en altı ve en üstü: (2, n)."""
    n = -(-x.shape[1] // ADIM)
    if not n:
        return np.zeros((2, 1), np.float32)
    y = np.pad(x, ((0, 0), (0, n * ADIM - x.shape[1]))).reshape(2, n, ADIM)
    return np.stack([y.min((0, 2)), y.max((0, 2))])
