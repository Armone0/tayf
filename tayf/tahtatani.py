# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Akana'da elle çizilen izi düzgün şekle çevirir: çizgi, ok, kutu, elips, eşkenar dörtgen ve üçgen. Arayüzü bilmez."""
import math
from itertools import combinations

import tahta as T

EN_KISA = 60  # bundan kısa iz noktadır, harftir; şekil aranmaz


def _uzunluk(L):
    return sum(math.dist(a, b) for a, b in zip(L, L[1:]))


def _sirala(L, n):
    """Yol boyunca eşit aralıklı n + 1 nokta."""
    adim, S, a, kalan = _uzunluk(L) / n, [L[0]], L[0], 0.0
    for b in L[1:]:
        d = math.dist(a, b)
        while d and kalan + d >= adim and len(S) < n:
            t = (adim - kalan) / d
            a = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
            S.append(a)
            d, kalan = math.dist(a, b), 0.0
        kalan, a = kalan + d, b
    return [*S, L[-1]]


def _yan(p, a, b):
    """p'nin a'dan b'ye giden doğrunun soluna ya da sağına işaretli uzaklığı."""
    return ((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])) / (math.dist(a, b) or 1)


def _duz(L, pay):
    """Yol uçlarının arasında düz gidiyor mu; ileri geri giden iz düz değildir."""
    uz = math.dist(L[0], L[-1])
    return uz > 0 and max(abs(_yan(p, L[0], L[-1])) for p in L) <= pay * uz and _uzunluk(L) <= uz * 1.15


def _dogrult(a, b):
    """Az eğik çizilen çizginin ucunu yatay ya da dikey getirir."""
    x, y = abs(b[0] - a[0]), abs(b[1] - a[1])
    return (b[0], a[1]) if y < 0.06 * x else (a[0], b[1]) if x < 0.06 * y else b


def _acik(L):
    if _duz(L, 0.07):
        return "cizgi", (L[0], L[-1])
    D = [math.dist(L[0], p) for p in L]
    uc = next(i for i, d in enumerate(D) if d >= 0.92 * max(D))
    while uc + 1 < len(D) and D[uc + 1] > D[uc]:  # başı çizerken uca yeniden dönülür: ilk varış aranır
        uc += 1
    govde, bas = L[:uc + 1], L[uc:]
    uz = math.dist(L[0], L[uc])
    if len(govde) > 4 and len(bas) > 3 and _duz(govde, 0.09) and max(math.dist(p, L[uc]) for p in bas) < 0.5 * uz:
        Y = [_yan(p, L[0], L[uc]) for p in bas]
        if max(Y) > 0.04 * uz and min(Y) < -0.04 * uz:  # iki kanadı da çizilmiş
            return "ok", (L[0], L[uc])
    return None


def _kapali(L):
    aday = []
    for derece in range(-40, 45, 5):
        P = [T.dondur(p, (0, 0), -derece) for p in L]
        x0, y0, x1, y1 = min(p[0] for p in P), min(p[1] for p in P), max(p[0] for p in P), max(p[1] for p in P)
        w, h = x1 - x0, y1 - y0
        if min(w, h) < 0.12 * max(w, h):
            continue
        N = [(abs(2 * (x - x0) / w - 1), abs(2 * (y - y0) / h - 1)) for x, y in P]
        ort = lambda f: sum(abs(f(x, y) - 1) for x, y in N) / len(N)
        eksi = 0.035 if derece else 0  # biraz eğik çizilen düz sayılır
        m = T.dondur(((x0 + x1) / 2, (y0 + y1) / 2), (0, 0), derece)
        aday += [(ort(math.hypot) + eksi, "elips", (*m, w, h, derece)), (ort(max) + eksi, "kutu", (*m, w, h, derece))]
        if not derece:
            aday.append((ort(lambda x, y: x + y) / 1.2, "baklava", (*m, w, h, 0)))
    U = max(combinations(L[::2], 3), key=lambda u: abs(_yan(u[2], u[0], u[1])) * math.dist(u[0], u[1]))
    k = max(p[0] for p in L) - min(p[0] for p in L), max(p[1] for p in L) - min(p[1] for p in L)
    uzak = [min(T._uzaklik(p, a, b) for a, b in zip(U, U[1:] + U[:1])) for p in L]
    aday.append((sum(uzak) / len(L) / (math.hypot(*k) / 3.2) + 0.01, "ucgen", U))
    hata, tur, yer = min(aday, key=lambda x: x[0])
    if hata > 0.12:
        return None
    if tur != "ucgen":
        x, y, w, h, aci = yer
        if abs(w - h) < 0.15 * max(w, h):  # daireye, kareye benzeyen öyledir
            w = h = (w + h) / 2
            aci = 0 if tur == "elips" else aci
        yer = x, y, w, h, aci
    return tur, yer


def tani(L):
    """İzin benzediği şekil: (tür, yeri) ya da None. Çizgi ve okun yeri iki ucu, üçgenin üç köşesi, ötekilerin orta, en, boy ve açısıdır."""
    if len(L) < 2 or _uzunluk(L) < EN_KISA:
        return None
    S = _sirala(L, 64)
    kosegen = math.hypot(max(p[0] for p in S) - min(p[0] for p in S), max(p[1] for p in S) - min(p[1] for p in S))
    return _kapali(S) if math.dist(S[0], S[-1]) < 0.25 * kosegen and _uzunluk(S) > 1.6 * kosegen else _acik(S)


def _ok_basi(L):
    """Ayrı çizilen ok başının (iki kısa düz parça) köşesi ya da None."""
    S = _sirala(L, 32)
    i = max(range(len(S)), key=lambda i: abs(_yan(S[i], S[0], S[-1])))
    if not 6 <= i <= 26 or not _duz(S[:i + 1], 0.15) or not _duz(S[i:], 0.15):
        return None
    a, b = (math.atan2(p[1] - S[i][1], p[0] - S[i][0]) for p in (S[0], S[-1]))
    return S[i] if 0.4 < abs(math.remainder(a - b, math.tau)) < 2.3 else None


def cevir(b, no, bag=lambda tur, b, p, oteki=None: None):
    """Numaralı kalem izinin yerine düzgün şekil koyar; şekil bulunmazsa None. Bir çizginin ucuna çizilen baş o çizgiyi ok yapar.
    bag(tür, belge, nokta, öteki uç): çizginin ucunun bağlanacağı şekil."""
    o = next(x for x in b.ogeler if x.id == no)
    L, i = T.mutlak(o), b.ogeler.index(o)
    ortak = {"id": o.id, "cizgi": o.cizgi, "kalinlik": o.kalinlik, "opaklik": o.opaklik, "grup": o.grup, "tohum": o.tohum, "puruz": 0}
    bulunan, atilan = tani(L), None
    if (bulunan is None or bulunan[0] in ("ucgen", "baklava")) and (k := _ok_basi(L)):
        boy = max(math.dist(k, L[0]), math.dist(k, L[-1]))
        for x in b.ogeler[max(0, i - 3):i][::-1]:
            N = T.mutlak(x) if x.tur in ("kalem", "cizgi") and not x.kilitli and not T.kapali(x) and len(x.noktalar) > 1 else None
            if not N or x.tur == "cizgi" and len(N) != 2 or x.tur == "kalem" and (tani(N) or ("",))[0] != "cizgi":
                continue
            bas, son = (N[0], N[-1]) if math.dist(N[-1], k) <= math.dist(N[0], k) else (N[-1], N[0])
            if math.dist(son, k) < 0.6 * boy and math.dist(bas, k) > boy:
                bulunan, atilan = ("ok", (bas, k)), x.id
                break
    if not bulunan:
        return None
    tur, yer = bulunan
    if tur in ("cizgi", "ok"):
        c = b._replace(ogeler=tuple(x for x in b.ogeler if x.id not in (o.id, atilan)))
        bas = bag(tur, c, yer[0])
        son = bag(tur, c, yer[1], bas)
        yer = yer if bas or son else (yer[0], _dogrult(*yer))
        yeni = T.noktali(T.Oge(tur=tur, bas=bas, son=son, uc_son="ok" if tur == "ok" else "", **ortak), list(yer))
    elif tur == "ucgen":
        yeni = T.noktali(T.Oge(tur="cizgi", yuvarlak=False, **ortak), [*yer, yer[0]])
    else:
        x, y, w, h, aci = yer
        yeni = T.Oge(tur=tur, x=x - w / 2, y=y - h / 2, w=w, h=h, aci=aci % 360, yuvarlak=False, **ortak)
    return T.oturt(b._replace(ogeler=tuple(yeni if x.id == no else x for x in b.ogeler if x.id != atilan)), {no})
