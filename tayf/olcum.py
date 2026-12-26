# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Ses ölçümleri: yüksekliği (ITU-R BS.1770, LUFS), gerçek tepesi, sağ sol uyumu, perdesi. Arayüzü bilmez."""
import numpy as np

import sesefekt
from ses import BLOK, HIZ

DILIM = HIZ // 10  # 100 ms: yüksekliğin adımı


def _agirlik():
    """BS.1770'in kulağa göre ağırlığı: tizleri kaldıran raf ve alçakları kesen süzgeç, bizim örnekleme hızımız için."""
    raf, kes = sesefekt.Biquad(), sesefekt.Biquad()
    K, q = np.tan(np.pi * 1681.974450955533 / HIZ), 0.7071752369554196
    v = 10 ** (3.999843853973347 / 20)
    b = v ** 0.4996667741545416
    raf.koy((v + b * K / q + K * K, 2 * (K * K - v), v - b * K / q + K * K), (1 + K / q + K * K, 2 * (K * K - 1), 1 - K / q + K * K))
    K, q = np.tan(np.pi * 38.13547087602444 / HIZ), 0.5003270373238773
    a0 = 1 + K / q + K * K
    kes.koy((a0, -2 * a0, a0), (a0, 2 * (K * K - 1), 1 - K / q + K * K))
    return raf, kes


def _lufs(e):
    return -0.691 + 10 * np.log10(np.maximum(e, 1e-12))


def _dort_kat():
    """Örneklerin arasındaki üç değeri de veren süzgeç: (4, 12)."""
    n = np.arange(48) - 23.5
    h = np.sinc(n / 4) * np.kaiser(48, 6)
    h = h.reshape(12, 4).T[:, ::-1]
    return h / h.sum(1, keepdims=True)


DORT = _dort_kat()


class Yukseklik:
    """Parça parça verilen sesin yüksekliği: anlik (0,4 sn), kisa (3 sn), butun ve aralik; tepe: gerçek tepe (dB)."""

    def __init__(self):
        self.q, self.artan = _agirlik(), np.zeros((2, 0), np.float32)
        self.bekle = np.zeros((2, 0))
        self.e, self.son, self.en = [], np.zeros((2, 11), np.float32), 0.0

    def ver(self, x):
        """x: (2, n), her uzunlukta."""
        x = np.concatenate([self.artan, x], 1)
        n = x.shape[1] // BLOK * BLOK
        self.artan = x[:, n:].copy()
        l = [self.bekle]
        for i in range(0, n, BLOK):
            p = x[:, i:i + BLOK]
            t = np.concatenate([self.son, p], 1)
            self.son = p[:, -11:]
            if np.abs(t).max() * 1.6 > self.en:  # ara değerler örneklerden ancak bu kadar büyük olabilir
                ara = np.lib.stride_tricks.sliding_window_view(t, 12, 1) @ DORT.T
                self.en = max(self.en, float(np.abs(ara).max()), float(np.abs(p).max()))
            l.append(self.q[1].isle(self.q[0].isle(p)))
        y = np.concatenate(l, 1)
        m = y.shape[1] // DILIM
        if m:
            self.e += (y[:, :m * DILIM].astype(np.float64).reshape(2, m, DILIM) ** 2).mean(2).sum(0).tolist()
        self.bekle = y[:, m * DILIM:]

    def _son(self, n):
        return float(_lufs(np.mean(self.e[-n:]))) if len(self.e) >= n else -np.inf

    def _kayan(self, n):
        t = np.concatenate([[0], np.cumsum(self.e)])
        return (t[n:] - t[:-n]) / n if len(self.e) >= n else np.zeros(0)

    @property
    def anlik(self):
        return self._son(4)

    @property
    def kisa(self):
        return self._son(30)

    @property
    def butun(self):
        """Sessiz yerler sayılmadan bütün sesin yüksekliği."""
        e = self._kayan(4)
        e = e[_lufs(e) > -70]
        if not len(e):
            return -np.inf
        return float(_lufs(e[_lufs(e) > _lufs(e.mean()) - 10].mean()))

    @property
    def aralik(self):
        """Yüksek ve alçak bölümlerin farkı, LU."""
        e = self._kayan(30)
        e = e[_lufs(e) > -70]
        if len(e) < 2:
            return 0.0
        l = _lufs(e[_lufs(e) > _lufs(e.mean()) - 20])
        return float(np.percentile(l, 95) - np.percentile(l, 10))

    @property
    def tepe(self):
        return float(20 * np.log10(self.en)) if self.en > 1e-6 else -np.inf


def olc(x):
    """Bütün bir sesin Yukseklik'i."""
    y = Yukseklik()
    for i in range(0, x.shape[1], 100 * BLOK):
        y.ver(x[:, i:i + 100 * BLOK])
    return y


def uyum(x):
    """Sağ ile solun uyumu: 1 aynı, 0 ilgisiz, -1 ters fazlı. Sessizse None."""
    a, b = (x.astype(np.float64) ** 2).sum(1)
    return float((x[0].astype(np.float64) * x[1]).sum() / np.sqrt(a * b)) if min(a, b) > 1e-6 else None


def perde(x, az=30.0, cok=2200.0):
    """Tek sesin sıklığı (Hz); belirgin bir perde yoksa None. x: tek kanal, en az 4096 örnek."""
    x = x.astype(np.float64) - x.mean()
    n = len(x)
    if np.sqrt((x ** 2).mean()) < 1e-3:
        return None
    W = 2 ** int(np.ceil(np.log2(2 * n)))
    r = np.fft.irfft(np.abs(np.fft.rfft(x, W)) ** 2)[:n // 2]
    k = np.concatenate([[0], np.cumsum(x ** 2)])
    j = np.arange(n // 2)
    m = k[n - j] + k[n] - k[j]
    d = 2 * r / np.maximum(m, 1e-12)  # 1: o kadar kayınca kendisiyle aynı
    ilk = np.flatnonzero(d < 0)
    if not len(ilk):
        return None
    d[:max(ilk[0], int(HIZ / cok))] = 0
    d[int(HIZ / az):] = 0
    tepe = np.flatnonzero((d[1:-1] > d[:-2]) & (d[1:-1] >= d[2:]) & (d[1:-1] > 0)) + 1
    if not len(tepe) or d[tepe].max() < 0.8:
        return None
    i = tepe[d[tepe] > 0.93 * d[tepe].max()][0]  # en yükseğe yakın ilk tepe: bir oktav altına düşmesin
    a, b, c = d[i - 1:i + 2]
    return float(HIZ / (i + 0.5 * (a - c) / (a - 2 * b + c)))


def nota(f, la=440.0):
    """(MIDI perdesi, sent olarak sapma)"""
    p = 69 + 12 * np.log2(f / la)
    return int(round(p)), float((p - round(p)) * 100)


SIKLIK = 20 * 1000 ** (np.arange(240) / 239)  # tayfın yatay eksendeki yerleri


class Tayf:
    """Son n örneğin SIKLIK yerlerindeki düzeyi, dB."""

    def __init__(self, n=8192):
        self.n, self.p = n, np.hanning(n)
        s = np.concatenate([SIKLIK, [SIKLIK[-1] * 1.03]]) * n / HIZ
        self.i = np.minimum(np.round(s[:-1]).astype(int), n // 2)
        self.s, self.genis = s[:-1], np.diff(s) >= 1.5

    def isle(self, x):
        g = np.abs(np.fft.rfft(x * self.p)) * 2 / self.p.sum()
        ara = np.interp(self.s, np.arange(len(g)), g)
        genis = np.maximum.reduceat(g, np.maximum.accumulate(self.i))
        return 20 * np.log10(np.where(self.genis, genis, ara) + 1e-6)
