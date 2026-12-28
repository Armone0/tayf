# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Tepegöz'de müziği videonun süresine uydurma: şarkının birbirine benzeyen yerleri bulunur, aralarından atlanır ya da geri dönülür.

Şarkı hızlanmaz ve ortasından kesilmez: kendi başıyla başlar, kendi sonuyla biter."""
import numpy as np

from ses import HIZ

ADIM = HIZ // 20           # benzerlik saniyede 20 noktayla ölçülür
SN = HIZ / ADIM
PENCERE = 4096
BANT = 40
YAN = round(1.5 * SN)      # atlama yerinin iki yanında benzemesi gereken süre
EN_KISA = round(3 * SN)    # iki atlama arasında en az bu kadar çalınır
EN_UZUN = 15 * 60          # saniye; daha uzun şarkının başından bu kadarına bakılır
BINDIR = round(0.04 * HIZ)
KENAR = 90                 # aday atlama


def _izler(s):
    """(an, BANT) her anın ses rengi; yüksekliği az, notası çok etkiler."""
    n = max(1, (len(s) - PENCERE) // ADIM + 1)
    f = np.fft.rfftfreq(PENCERE, 1 / HIZ)
    sinir = np.geomspace(60, 9000, BANT + 1)
    yer = np.searchsorted(f, sinir)
    yer[1:] = np.maximum(yer[1:], yer[:-1] + 1)
    p, L = np.hanning(PENCERE).astype(np.float32), []
    for i in range(0, n, 400):
        x = np.stack([np.asarray(s[a:a + PENCERE], np.float32).mean(1) for a in range(i * ADIM, min(n, i + 400) * ADIM, ADIM)]) / 32768
        g = np.abs(np.fft.rfft(x * p)) ** 2
        L.append(np.log(np.add.reduceat(g, yer[:-1], 1) + 1e-3))
    F = np.concatenate(L).astype(np.float32)
    yuk = F.mean(1, keepdims=True)
    return np.hstack([F - yuk, yuk * 3])


def _adaylar(F, dur, ilerle):
    """Benzer an çiftleri [(ayrılık, i, k)]: i ile i + k aynı gibi duyulur. En benzerleri ve her uzaklıktan birkaçı."""
    n, L = len(F), []
    for k in range(EN_KISA, n - 2 * YAN):
        if k % 50 == 0:
            if dur():
                return None
            ilerle(k / n)
        c = np.concatenate([[0], np.cumsum(((F[k:] - F[:-k]) ** 2).mean(1), dtype=np.float64)])
        d = (c[2 * YAN:] - c[:-2 * YAN]) / (2 * YAN)  # i = YAN + sıra
        for _ in range(2):
            j = int(d.argmin())
            if not np.isfinite(d[j]):
                break
            L.append((float(d[j]), j + YAN, k))
            d[max(0, j - 4 * YAN):j + 4 * YAN] = np.inf
    return L


def _sec(L, fark):
    """Hesaba girecek adaylar: en iyiler, tam gereken uzunlukta atlayanlar ve her uzunluktan birer tane."""
    L.sort()
    sec = []

    def al(M, kac):
        for x in M:
            if kac <= 0:
                return
            if all(abs(x[1] - y[1]) > 3 or abs(x[2] - y[2]) > 3 for y in sec):
                sec.append(x)
                kac -= 1
    al(L, KENAR // 3)
    al([x for x in L if abs(x[2] - abs(fark)) < SN], KENAR // 3)
    kutu = {}
    for x in L:
        kutu.setdefault(x[2] // round(2 * SN), x)
    al(sorted(kutu.values()), KENAR // 3)
    return sec


def _yol(E, n, hedef, birim):
    """En az duyulan atlamalarla n noktalık şarkıyı hedef noktaya getirir: [(nereden, nereye)]. E: [(ayrılık, nereden, nereye)]"""
    c, a, b = np.array([e[0] for e in E]) / birim * 12 + 0.5, np.array([e[1] for e in E]), np.array([e[2] for e in E])
    U = hedef + round(SN)
    en_iyi, tablo = (min(60.0, abs(n - hedef) / SN * 2), None, None), []
    m = np.full((len(E), U + 1), np.inf)  # m[e, u]: e atlaması u. noktada yapılınca o ana dek ödenen
    for e in np.flatnonzero(a <= U):
        m[e, a[e]] = c[e]
    for tur in range(24):
        tablo.append(m)
        for e in range(len(E)):  # buradan sonuna kadar çalarsa
            u = np.arange(U + 1)
            sapma = (u + n - b[e] - hedef) / SN
            p = m[e] + np.where(sapma > 0, 4.0, 2.0) * np.abs(sapma)
            j = int(p.argmin())
            if p[j] < en_iyi[0]:
                en_iyi = float(p[j]), (tur, e), j
        y = np.full_like(m, np.inf)
        for e in range(len(E)):
            if not np.isfinite(m[e]).any():
                continue
            for f in np.flatnonzero(a - b[e] >= EN_KISA):
                g = a[f] - b[e]
                if g <= U:
                    np.minimum(y[f, g:], m[e, :U + 1 - g] + c[f], out=y[f, g:])
        if not np.isfinite(y).any() or y.min() >= en_iyi[0]:
            break
        m = y
    _, son, u = en_iyi
    yol = []
    while son:
        tur, e = son
        yol.append((int(a[e]), int(b[e])))
        son = None
        if tur:
            for f in range(len(E)):
                g = a[e] - b[f]
                if g >= EN_KISA and g <= u and abs(tablo[tur - 1][f, u - g] + c[e] - tablo[tur][e, u]) < 1e-9:
                    son, u = (tur - 1, f), u - g
                    break
    return yol[::-1]


def _oturt(s, a, b):
    """b'nin dalgası a'nınkine otursun diye en çok 40 ms kaydırılmış hâli; a, b: örnek."""
    w, k = HIZ // 5, HIZ // 25
    if min(a, b) < w + k or max(a, b) + w + k > len(s):
        return b
    x, y = (np.asarray(s[i - w - z:i + w + z], np.float64).mean(1) for i, z in ((a, 0), (b, k)))
    n = 1 << (len(x) + len(y)).bit_length()
    c = np.fft.irfft(np.fft.rfft(y, n) * np.conj(np.fft.rfft(x, n)), n)[:2 * k + 1]
    g = np.cumsum(np.concatenate([[0], y ** 2]))
    return b - k + int((c / np.sqrt(g[len(x):len(x) + 2 * k + 1] - g[:2 * k + 1] + 1)).argmax())


def uydur(s, hedef, dur=lambda: False, ilerle=lambda o: None):
    """s şarkısının ((n, 2) int16) hedef saniyeye uyan parçaları: [(başı, sonu)], örnekle. Durdurulursa None."""
    s = s[:EN_UZUN * HIZ]
    F = _izler(s)
    n, h = len(F), max(1, round(hedef * SN))
    if n < 4 * YAN + EN_KISA:
        return [(0, len(s))]
    L = _adaylar(F, dur, ilerle)
    if L is None:
        return None
    birim = np.median([x[0] for x in L]) + 1e-6
    fark = n - h
    E = []
    for d, i, k in _sec(L, fark):
        E += [(d, i, i + k), (d, i + k, i)]
    parca, bas = [], 0
    for a, b in _yol(E, n, h, birim):
        a *= ADIM  # iki an da aynı ölçülür: pencerenin başı
        a += PENCERE // 2
        parca.append((bas, a))
        bas = _oturt(s, a, b * ADIM + PENCERE // 2)
    return [*parca, (bas, len(s))]


def birlestir(s, parcalar):
    """Parçaları kısa çapraz geçişlerle birleştirir; (2, n) float32."""
    n, x, y = sum(b - a for a, b in parcalar), None, 0
    x = np.zeros((2, n), np.float32)
    g = np.sqrt((np.arange(2 * BINDIR, dtype=np.float32) + 0.5) / (2 * BINDIR))
    for i, (a, b) in enumerate(parcalar):
        a0, b1 = a - BINDIR if i else a, b + BINDIR if i < len(parcalar) - 1 else b
        z = np.zeros((2, b1 - a0), np.float32)
        p = np.asarray(s[max(0, a0):max(0, b1)], np.float32).T / 32768
        z[:, max(0, -a0):max(0, -a0) + p.shape[1]] = p
        if i:
            z[:, :2 * BINDIR] *= g
        if i < len(parcalar) - 1:
            z[:, -2 * BINDIR:] *= g[::-1]
        bas = y - (a - a0)
        kes = max(0, -bas)
        z = z[:, kes:n - bas]
        x[:, bas + kes:bas + kes + z.shape[1]] += z
        y += b - a
    return x
