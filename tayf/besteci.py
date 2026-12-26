# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Piyano araçları: akor, arpej, strum, doğrama, insanlaştırma, ezgi üretme... Arayüzü bilmez.

Her araç (notalar, ayar, ortam) alır, yeni nota listesi döndürür; verilen notaları değiştirmez. Nota biçimi beste.py'dedir.
ortam: {"uzun": desenin uzunluğu, "bas": yazılacak yer, "kok": 0-11, "gam": gamın aralıkları ya da None};
makam seçiliyse ayrıca "makam" (makam.bul), "koma" (gerçek perdeler) ve "olcu" (ölçünün boyu).
Ayar tanımları calgi.AYARLAR biçimindedir.
"""
import math
import random

import makam
from beste import ADIM, OLCU, PPQ, nota_yaz

AKORLAR = {"Majör": (0, 4, 7), "Minör": (0, 3, 7), "Eksik": (0, 3, 6), "Artık": (0, 4, 8), "Sus2": (0, 2, 7), "Sus4": (0, 5, 7), "Beşli": (0, 7), "6": (0, 4, 7, 9), "Minör 6": (0, 3, 7, 9),
           "7": (0, 4, 7, 10), "Majör 7": (0, 4, 7, 11), "Minör 7": (0, 3, 7, 10), "Yarı eksik 7": (0, 3, 6, 10), "9": (0, 4, 7, 10, 14), "Majör 9": (0, 4, 7, 11, 14), "Minör 9": (0, 3, 7, 10, 14)}
YURUYUS = {"I V vi IV (pop)": (0, 4, 5, 3), "vi IV I V": (5, 3, 0, 4), "I vi IV V": (0, 5, 3, 4), "ii V I": (1, 4, 0, 0), "I IV V I": (0, 3, 4, 0), "i VII VI V (Endülüs)": (0, 6, 5, 4),
           "i VI III VII": (0, 5, 2, 6), "i iv v i": (0, 3, 4, 0), "Kanon": (0, 4, 5, 2, 3, 0, 3, 4), "12 ölçü blues": (0, 0, 0, 0, 3, 3, 0, 0, 4, 3, 0, 4)}
ARALIK = {"1/32": ADIM // 2, "1/16 üçleme": PPQ // 6, "1/16": ADIM, "1/8 üçleme": PPQ // 3, "1/8": 2 * ADIM, "1/4": PPQ, "1/2": 2 * PPQ}
MAJOR = (0, 2, 4, 5, 7, 9, 11)


def _nota(b, u, p, g=100, y=0, *kalan):
    return [int(round(max(b, 0))), max(1, int(round(u))), min(max(int(p), 0), 127), min(max(int(round(g)), 1), 127), min(max(int(round(y)), -100), 100), *kalan]


def _ince(p, o):
    """Makamın koma farkı; koma sesleri kapalıysa ya da makam seçili değilse boş."""
    m = o.get("makam")
    x = makam.ince(m, o["kok"], p) if m and o.get("koma") else 0
    return (x,) if x else ()


def _uz(n):
    return n[1] or ADIM


def _kopya(l):
    return [list(n) for n in l]


def gruplar(l):
    """Aynı anda başlayan notalar: akorlar, zaman sırasıyla; içindekiler pesten tize."""
    c = {}
    for n in sorted(l, key=lambda n: (n[0], n[2])):
        c.setdefault(n[0], []).append(n)
    return list(c.values())


def gama_oturt(p, o):
    """Perdeye en yakın gam sesi; eşitse alttaki."""
    if not o["gam"]:
        return p
    return next((q for d in range(7) for q in (p - d, p + d) if (q - o["kok"]) % 12 in o["gam"] and 0 <= q <= 127), p)


def basamak(i, o, oktav=5):
    """Gamın i. sesi (0 = kök), istenen oktavdan sayarak."""
    g = o["gam"] or MAJOR
    return 12 * oktav + o["kok"] + 12 * (i // len(g)) + g[i % len(g)]


def _ustunu_doldur(akor, kac, cevir):
    """Akoru istenen ses sayısına tamamlar, çevirir."""
    c = sorted(akor)
    c = [c[i % len(c)] + 12 * (i // len(c)) for i in range(kac)] if kac > len(c) else c[:kac]
    for _ in range(cevir):
        c = sorted([*c[1:], c[0] + 12])
    return c


# --- araçlar ---

def akor(l, a, o):
    """Her notanın üstüne akor kurar."""
    c = []
    for n in l:
        if a["tur"] == "Gamdan üçlü" or a["tur"] == "Gamdan yedili":
            g = o["gam"] or MAJOR
            kok = gama_oturt(n[2], {**o, "gam": g})
            i = g.index((kok - o["kok"]) % 12)
            sesler = [basamak(i + 2 * k, {**o, "gam": g}, 0) - basamak(i, {**o, "gam": g}, 0) for k in range(4 if "yedili" in a["tur"] else 3)]
        else:
            kok, sesler = n[2], AKORLAR[a["tur"]]
        for p in _ustunu_doldur(sesler, max(a["ses"], 1) if a["ses"] else len(sesler), a["cevir"]):
            if kok + p <= 127:
                c.append(_nota(n[0], _uz(n), kok + p, n[3], n[4], *n[5:]))
    return c


def yuruyus(l, a, o):
    """Gamın akorlarından ilerleyiş yazar; var olan notalar kalır."""
    c, u = _kopya(l), {"Yarım ölçü": OLCU // 2, "1 ölçü": OLCU, "2 ölçü": 2 * OLCU}[a["uzun"]]
    onceki = None
    for k, d in enumerate(YURUYUS[a["yol"]] * a["tekrar"]):
        s = [basamak(d + 2 * i, o, a["oktav"]) for i in range(4 if a["tur"] == "Yedili" else 3)]
        if a["yakin"] == "Evet" and onceki:  # öncekine en az oynayan çevrim
            s = min(([*s[i:], *(x + 12 for x in s[:i])] if not alt else [*(x - 12 for x in s[i:]), *s[:i]] for i in range(len(s)) for alt in (0, 1)),
                    key=lambda c: abs(sum(c) / len(c) - onceki))
        onceki = sum(s) / len(s)
        c += [_nota(o["bas"] + k * u, u, p, 90) for p in s]
        if a["bas"] == "Evet":
            c.append(_nota(o["bas"] + k * u, u, basamak(d, o, a["oktav"] - 2), 95))
    return c


def arpej(l, a, o):
    """Akorların seslerini sırayla çalar."""
    c, adim, z = [], ARALIK[a["hiz"]], random.Random(a["tohum"])
    for g in gruplar(l):
        s = [(n[2] + 12 * k, n) for k in range(a["oktav"]) for n in g if n[2] + 12 * k <= 127]
        if a["yon"] == "Dıştan içe":
            s = [s[k] for i in range((len(s) + 1) // 2) for k in dict.fromkeys((i, len(s) - 1 - i))]
        else:
            s = {"Aşağı": s[::-1], "Yukarı aşağı": s + s[-2:0:-1], "Aşağı yukarı": s[::-1] + s[1:-1]}.get(a["yon"], s)
        b, uz = g[0][0], max(_uz(n) for n in g)
        for i in range(max(1, int(uz / adim + 0.999))):
            if i * adim >= uz:
                break
            p, n = z.choice(s) if a["yon"] == "Rastgele" else s[i % len(s)]
            c.append(_nota(b + i * adim, min(adim, uz - i * adim) * a["doluluk"] / 100, p, n[3] * (1 if i % 4 == 0 else 1 - a["vurgu"] / 200), n[4], *n[5:]))
    return c


def strum(l, a, o):
    """Akorun seslerini kısa arayla başlatır; tezene ya da pena gibi."""
    c = []
    for i, g in enumerate(gruplar(l)):
        asagi = a["yon"] == "Tizden pese" or a["yon"] == "Bir öyle bir böyle" and i % 2
        n_ = len(g)
        for k, n in enumerate(g[::-1] if asagi else g):
            kay = min(a["sure"] * k / max(n_ - 1, 1), _uz(n) - 1)
            c.append(_nota(n[0] + kay, _uz(n) - kay, n[2], n[3] * (1 - a["azal"] / 100 * k / max(n_ - 1, 1)), n[4], *n[5:]))
    return c


def dogra(l, a, o):
    """Uzun notaları eşit parçalara böler."""
    c, g = [], ARALIK[a["aralik"]]
    for n in l:
        t, son = n[0], n[0] + _uz(n)
        while t < son:
            v = min(son, (t // g + 1) * g if a["izgara"] == "Evet" else t + g)
            c.append(_nota(t, (v - t) * a["doluluk"] / 100, n[2], n[3], n[4], *n[5:]))
            t = v
    return c


def birlestir(l, a=None, o=None):
    """Aynı perdede bitişik ya da üst üste binen notaları tek nota yapar."""
    c = {}
    for n in sorted(_kopya(l), key=lambda n: n[0]):
        s = c.setdefault(n[2], [])
        if s and n[0] <= s[-1][0] + _uz(s[-1]) + 1:
            s[-1][1] = max(_uz(s[-1]), n[0] + _uz(n) - s[-1][0])
        else:
            s.append(n)
    return sorted(n for s in c.values() for n in s)


def flam(l, a, o):
    """Vuruşun önüne (ya da arkasına) küçük vuruşlar ekler."""
    c = _kopya(l)
    for n in l:
        for k in range(1, a["kac"] + 1):
            t = n[0] + (-k if a["yer"] == "Önce" else k) * a["ara"]
            if t >= 0:
                c.append(_nota(t, a["ara"], n[2], n[3] * (a["guc"] / 100) ** k, n[4], *n[5:]))
    return sorted(c)


def insan(l, a, o):
    """Zamanı, gücü, uzunluğu, yönü ve perdeyi biraz oynatır."""
    z, c = random.Random(a["tohum"]), []
    for n in l:
        r = [z.gauss(0, 0.5) for _ in range(5)]
        ince = (n[5] if len(n) > 5 else 0) + r[4] * a["ince"]
        c.append([*_nota(n[0] + r[0] * a["zaman"], _uz(n) * (1 + r[1] * a["uzunluk"] / 100) if n[1] else 1, n[2], n[3] + r[2] * a["guc"], n[4] + r[3] * a["yon"]),
                  round(min(max(ince, -100), 100)), *(n[6:] or [0])])
        if not n[1]:
            c[-1][1] = 0
    return c


def ezgi(l, a, o):
    """Gamdan rastgele ezgi yazar: motif kurar, çeşitleyerek tekrarlar. Var olan notalar kalır."""
    z, c = random.Random(a["tohum"]), _kopya(l)
    ritimler = {"Sakin": ((4, 4, 8), (8, 8), (6, 2, 8), (4, 4, 4, 4)), "Orta": ((4, 2, 2, 4, 4), (3, 3, 2, 4, 4), (2, 2, 4, 6, 2), (6, 2, 4, 4)),
                "Hareketli": ((2, 2, 2, 2, 4, 2, 2), (3, 3, 2, 2, 2, 4), (1, 1, 2, 2, 2, 2, 2, 4), (2, 1, 1, 4, 2, 2, 4))}[a["ritim"]]

    def motif(i):
        m = []
        for u in z.choice(ritimler):
            m.append((u, None if z.random() < a["sus"] / 100 else i))
            i += z.choice((-2, -1, -1, 1, 1, 2)) if z.random() > a["atla"] / 100 else z.choice((-5, -4, 3, 4, 5))
            i = max(-a["genis"] // 2, min(a["genis"], i))
        return m
    ana = [motif(z.choice((0, 2, 4))), motif(z.choice((0, 2, 4)))]
    for olcu in range(a["olcu"]):
        m = ana[olcu % 2] if olcu % 4 < 3 else motif(z.choice((0, 2, 4)))
        if olcu % 4 == 2:
            m = [(u, i if i is None else i + z.choice((0, 0, 1, -1))) for u, i in m]
        t = o["bas"] + olcu * OLCU
        for j, (u, i) in enumerate(m):
            if olcu == a["olcu"] - 1 and j == len(m) - 1:
                i = 0  # kararda biter
            if i is not None:
                p = basamak(i, o, a["oktav"])
                c.append(_nota(t, u * ADIM * 0.95, p, 104 if t % PPQ == 0 else 86, 0, *_ince(p, o)))
            t += u * ADIM
    return c


def seyir(l, a, o):
    """Makamın seyrine göre ezgi: nereden başlayacağını, nerede kalacağını makam söyler; hep kararda biter. Var olan notalar kalır."""
    m, z, c = o.get("makam"), random.Random(a["tohum"]), _kopya(l)
    n, guclu, yol = (len(m["gam"]), m["guclu"], m["seyir"]) if m else (len(o["gam"] or MAJOR), 4, "Çıkıcı")
    olcu = o.get("olcu", OLCU)
    # her cümlenin gideceği ses: çıkıcı makam karar yöresinden, inici makam tiz karardan, çıkıcı-inici güçlüden açılır
    ilk, duraklar = {"Çıkıcı": (0, (0, guclu, guclu, n)), "İnici": (n, (n, n, guclu, guclu)), "Çıkıcı-inici": (guclu, (guclu, guclu, n, guclu))}[yol]
    i, ol = ilk, a["olcu"]
    for k in range(ol):
        son = k == ol - 1
        hedef = 0 if son else duraklar[k * 4 // ol]
        ritim, kalan = [], olcu // ADIM
        while kalan:
            u = min(kalan, z.choice({"Sakin": (4, 4, 6, 8), "Orta": (2, 2, 4, 4, 3), "Hareketli": (1, 2, 2, 2, 3)}[a["ritim"]]))
            ritim.append(u)
            kalan -= u
        if len(ritim) > 1:  # cümle sonu dinlensin
            ritim.append(ritim.pop(ritim.index(max(ritim))))
        t = o["bas"] + k * olcu
        for j, u in enumerate(ritim):
            sonda = len(ritim) - 1 - j
            if not sonda:
                i = hedef
            elif sonda == 1 and son and z.random() * 100 < a["yeden"]:
                i = -1  # karardan önce yeden
            elif j or k:
                fark = hedef - i
                i += (fark > 0) - (fark < 0) if abs(fark) >= sonda else z.choice((-1, -1, 1, 1, 2 if yol == "Çıkıcı" else -2, 0))
                i = max(-1, min(n + 2, i))
            p = basamak(i, o, a["oktav"])
            c.append(_nota(t, u * ADIM * 0.97, p, 104 if not j else 88 + z.randrange(8), 0, *_ince(p, o)))
            t += u * ADIM
    return c


def komala(l, a=None, o=None):
    """Makamın seslerini gerçek perdelerine çeker; makam seçili değilse notaları on iki perdeye geri alır."""
    c = _kopya(l)
    for n in c:
        x = makam.ince(o["makam"], o["kok"], n[2]) if o.get("makam") else 0
        nota_yaz(n, 5, x)
    return c


def tezene(l, a, o):
    """Tellere vuruş yönü yazar; uzun notaları tarar."""
    c, sira = _kopya(l), 0
    kalip = {"Bir aşağı bir yukarı": (1, 2), "Hep aşağı": (1,), "Aşağı aşağı yukarı": (1, 1, 2), "Aşağı yukarı yukarı": (1, 2, 2), "Parmakla (şelpe)": (5,)}.get(a["yon"])
    for g in gruplar(c):
        y = kalip[sira % len(kalip)] if kalip else 1 if round(g[0][0] / ADIM) % 2 == 0 else 2
        sira += 1
        for n in g:
            nota_yaz(n, 9, 4 if a["tara"] and _uz(n) >= a["tara"] * ADIM else y)
    return c


def susle(l, a, o):
    """Çarpma ve kayma ekler: çarpma, notanın önüne komşu sesten kısacık bir ses koyar; kayma, önceki notadan süzülerek gelir."""
    z, c, onceki = random.Random(a["tohum"]), [], None
    for g in gruplar(_kopya(l)):
        n = g[-1]
        if len(g) == 1 and _uz(n) >= 2 * a["sure"]:
            if z.random() * 100 < a["carp"]:
                q = next((q for d in range(1, 5) for q in ((n[2] + d,) if a["yon"] == "Üst ses" else (n[2] - d,)) if not o["gam"] or (q - o["kok"]) % 12 in o["gam"]), n[2])
                c.append(_nota(n[0], a["sure"], q, n[3] * 0.85, n[4], *_ince(q, o)))
                n[0], n[1] = n[0] + a["sure"], _uz(n) - a["sure"]
                nota_yaz(n, 9, 3)  # süsten sonra yeniden vurulmaz
            elif onceki and 0 < abs(n[2] - onceki[2]) <= 5 and z.random() * 100 < a["kay"]:
                nota_yaz(n, 8, min(a["kaysure"], int(_uz(n)) // 2))
        c += g
        onceki = n
    return sorted(c)


def velvele(l, a, o):
    """Ritmin aralarını doldurur: asıl vuruşlar kalır, boş adımlara hafif vuruşlar girer."""
    z, c = random.Random(a["tohum"]), _kopya(l)
    dolu = {round(n[0] / ADIM) for n in l}
    for i in range(o["uzun"] // ADIM):
        yakin = i - 1 in dolu or i + 1 in dolu
        if i not in dolu and z.random() * 100 < a["yogun"] * (1.2 if yakin else 0.7):
            c.append([i * ADIM, 0, l[0][2], max(1, min(127, round(a["guc"] + z.uniform(-12, 12)))), 0])
        elif i in dolu and z.random() * 100 < a["bol"]:
            c.append([i * ADIM + ADIM // 2, 0, l[0][2], max(1, round(a["guc"] * 0.8)), 0])
    return [n for n in sorted(c) if not (z.random() * 100 < a["sil"] and n[0] % PPQ)]


def oturt(l, a, o):
    """Başlangıcı (ve istenirse bitişi) ızgaraya çeker."""
    c, g = [], ARALIK[a["aralik"]]
    for n in _kopya(l):
        def cek(t):
            i = round(t / g)
            return t + (i * g + (g * a["salla"] / 150 if i % 2 else 0) - t) * a["guc"] / 100
        son = n[0] + _uz(n)
        n[0] = int(round(cek(n[0])))
        if n[1]:
            n[1] = max(1, int(round(cek(son))) - n[0]) if a["uzunluk"] == "Bitişi de oturt" and cek(son) > n[0] else max(1, son - n[0]) if a["uzunluk"] == "Bitişi yerinde bırak" else n[1]
        c.append(n)
    return c


def bicim(l, a, o):
    """Notaların kapladığı süreyi değiştirir: kesik ya da bağlı çalış."""
    c, sira = [], sorted({n[0] for n in l} | {o["uzun"]})
    for n in _kopya(l):
        ara = next((t for t in sira if t > n[0]), n[0] + _uz(n)) - n[0]
        n[1] = max(1, int((ara if a["olcut"] == "Sonraki notaya kadar" else _uz(n)) * a["oran"] / 100))
        c.append(n)
    return c


def aynala(l, a, o):
    """Zamanda ya da perdede ters çevirir."""
    c = _kopya(l)
    if not c:
        return c
    if a["yon"] != "Yalnız perde":
        b, s = min(n[0] for n in c), max(n[0] + _uz(n) for n in c)
        for n in c:
            n[0] = b + s - n[0] - _uz(n)
    if a["yon"] != "Yalnız zaman":
        t = min(n[2] for n in c) + max(n[2] for n in c)
        for n in c:
            n[2] = gama_oturt(t - n[2], o)
    return c


def sinirla(l, a, o):
    """Aralığın dışındaki notaları oktav oktav içeri alır."""
    c, alt, ust = _kopya(l), min(a["alt"], a["ust"] - 11), max(a["ust"], a["alt"] + 11)
    for n in c:
        while n[2] < alt:
            n[2] += 12
        while n[2] > ust:
            n[2] -= 12
    return c


def guc(l, a, o):
    """Güçleri ölçekler ya da baştan sona yükseltir, dalgalandırır."""
    c = _kopya(l)
    if not c:
        return c
    b, s = min(n[0] for n in c), max(n[0] for n in c)
    for n in c:
        t = (n[0] - b) / max(s - b, 1)
        k = {"Düz": 0, "Yüksel": t * 2 - 1, "Alçal": 1 - t * 2, "Dalga": math.sin(2 * math.pi * (n[0] - b) / (a["periyot"] * PPQ))}[a["egri"]]
        n[3] = int(min(max(64 + (n[3] - 64) * a["oran"] / 100 + a["ekle"] + k * a["derin"], 1), 127))
    return c


def gama(l, a=None, o=None):
    """Gamın dışındaki notaları en yakın gam sesine çeker."""
    c = _kopya(l)
    for n in c:
        p = gama_oturt(n[2], o)
        if p != n[2]:
            n[2] = p
            if _ince(p, o) or len(n) > 5:
                nota_yaz(n, 5, (_ince(p, o) or (0,))[0])
    return c


def seyrelt(l, a, o):
    """Notaları rastgele kaldırır ya da ritmini bozar."""
    z, c = random.Random(a["tohum"]), []
    for n in _kopya(l):
        if z.random() * 100 < a["sil"]:
            continue
        if z.random() * 100 < a["oktav"]:
            n[2] = min(127, max(0, n[2] + z.choice((-12, 12))))
        c.append(n)
        if z.random() * 100 < a["bol"] and _uz(n) >= ADIM:
            u = _uz(n) // 2
            n[1] = u
            c.append([n[0] + u, u, *n[2:]])
    return c


_TOHUM = ("tohum", "Çeşit", 1, 99, 1)
_HIZ = tuple(ARALIK)
# ad: (işlev, ayarlar, notasız da çalışır mı)
ARACLAR = {
    "Akor kur": (akor, [("tur", "Akor", ("Gamdan üçlü", "Gamdan yedili", *AKORLAR), "Gamdan üçlü"), ("cevir", "Çevrim", 0, 3, 0), ("ses", "Ses sayısı (0: akorun kendisi)", 0, 6, 0)], False),
    "Akor ilerleyişi": (yuruyus, [("yol", "İlerleyiş", tuple(YURUYUS), "I V vi IV (pop)"), ("uzun", "Akor süresi", ("Yarım ölçü", "1 ölçü", "2 ölçü"), "1 ölçü"), ("tur", "Akorlar", ("Üçlü", "Yedili"), "Üçlü"),
                                  ("yakin", "Yakın çevrim", ("Evet", "Hayır"), "Evet"), ("bas", "Bas sesi", ("Hayır", "Evet"), "Hayır"), ("oktav", "Oktav", 3, 7, 5), ("tekrar", "Tekrar", 1, 4, 1)], True),
    "Ezgi üret": (ezgi, [("ritim", "Ritim", ("Sakin", "Orta", "Hareketli"), "Orta"), ("olcu", "Ölçü", 1, 16, 4), ("oktav", "Oktav", 3, 7, 6), ("genis", "Genişlik (basamak)", 3, 14, 7), ("atla", "Atlama", 0, 100, 15),
                         ("sus", "Es", 0, 60, 10), _TOHUM], True),
    "Makam ezgisi": (seyir, [("ritim", "Ritim", ("Sakin", "Orta", "Hareketli"), "Orta"), ("olcu", "Ölçü", 1, 16, 4), ("oktav", "Oktav", 3, 7, 5), ("yeden", "Yedenle karar (%)", 0, 100, 60), _TOHUM], True),
    "Tezene vuruşu": (tezene, [("yon", "Vuruş", ("Vuruşa göre", "Bir aşağı bir yukarı", "Hep aşağı", "Aşağı aşağı yukarı", "Aşağı yukarı yukarı", "Parmakla (şelpe)"), "Vuruşa göre"),
                               ("tara", "Şu kadar adımdan uzunu tara (0: tarama)", 0, 32, 0)], False),
    "Süsle": (susle, [("carp", "Çarpma (%)", 0, 100, 35), ("yon", "Çarpma sesi", ("Üst ses", "Alt ses"), "Üst ses"), ("sure", "Çarpma süresi", 3, 24, 8), ("kay", "Kayma (%)", 0, 100, 25), ("kaysure", "Kayma süresi", 4, 96, 20), _TOHUM], False),
    "Arpej": (arpej, [("yon", "Sıra", ("Yukarı", "Aşağı", "Yukarı aşağı", "Aşağı yukarı", "Dıştan içe", "Rastgele"), "Yukarı"), ("hiz", "Hız", _HIZ, "1/16"), ("oktav", "Oktav sayısı", 1, 4, 1),
                      ("doluluk", "Nota boyu (%)", 10, 100, 90), ("vurgu", "Vurgu", 0, 100, 30), _TOHUM], False),
    "Strum": (strum, [("yon", "Yön", ("Pesten tize", "Tizden pese", "Bir öyle bir böyle"), "Pesten tize"), ("sure", "Süre", 1, 48, 12), ("azal", "Güç azalması (%)", 0, 90, 15)], False),
    "Doğra": (dogra, [("aralik", "Parça", _HIZ, "1/16"), ("izgara", "Izgaraya göre", ("Evet", "Hayır"), "Evet"), ("doluluk", "Nota boyu (%)", 10, 100, 95)], False),
    "Flam": (flam, [("yer", "Yer", ("Önce", "Sonra"), "Önce"), ("kac", "Ek vuruş", 1, 6, 1), ("ara", "Aralık", 1, 24, 5), ("guc", "Ek vuruşun gücü (%)", 10, 100, 60)], False),
    "İnsanlaştır": (insan, [("zaman", "Zaman", 0, 24, 4), ("guc", "Güç", 0, 60, 14), ("uzunluk", "Uzunluk (%)", 0, 60, 8), ("yon", "Yön", 0, 100, 0), ("ince", "Perde (sent)", 0, 50, 0), _TOHUM], False),
    "Oturt": (oturt, [("aralik", "Izgara", _HIZ, "1/16"), ("guc", "Kuvvet (%)", 0, 100, 100), ("salla", "Salınım (%)", 0, 100, 0), ("uzunluk", "Uzunluk", ("Koru", "Bitişi yerinde bırak", "Bitişi de oturt"), "Koru")], False),
    "Kesik ya da bağlı": (bicim, [("olcut", "Neye göre", ("Notanın kendisi", "Sonraki notaya kadar"), "Sonraki notaya kadar"), ("oran", "Oran (%)", 5, 200, 50)], False),
    "Ters çevir": (aynala, [("yon", "Yön", ("Yalnız zaman", "Yalnız perde", "İkisi"), "Yalnız zaman")], False),
    "Aralığa sığdır": (sinirla, [("alt", "En pes (60: Do5)", 0, 115, 48), ("ust", "En tiz", 12, 127, 72)], False),
    "Gücü biçimle": (guc, [("oran", "Fark (%)", 0, 200, 100), ("ekle", "Ekle", -100, 100, 0), ("egri", "Eğri", ("Düz", "Yüksel", "Alçal", "Dalga"), "Düz"), ("derin", "Eğri derinliği", 0, 63, 30), ("periyot", "Dalga boyu (vuruş)", 1, 32, 4)], False),
    "Rastgele boz": (seyrelt, [("sil", "Nota sil (%)", 0, 90, 20), ("oktav", "Oktav atlat (%)", 0, 90, 10), ("bol", "İkiye böl (%)", 0, 90, 15), _TOHUM], False),
}



def oklid(l, a, o):
    """Vuruşları adımlara olabildiğince eşit aralıkla dağıtır; adımlar desen boyunca tekrarlanır."""
    n, v = a["adim"], min(a["vurus"], a["adim"])
    return [[i * ADIM, 0, 60, 100 if (i % n - a["kay"]) % n == 0 else a["guc"], 0] for i in range(o["uzun"] // ADIM) if (i % n - a["kay"]) % n * v % n < v]


def kaydir(l, adim, uzun):
    """Notaları desenin içinde döndürür: sondan çıkan başa gelir."""
    return [[(n[0] + adim * ADIM) % uzun, *n[1:]] if n[0] < uzun else list(n) for n in l]


OKLID, VELVELE = "Öklid ritmi", "Ritmi doldur"
ADIM_ARACLARI = {OKLID: (oklid, [("vurus", "Vuruş", 1, 32, 5), ("adim", "Adım", 2, 32, 16), ("kay", "Kaydır", 0, 31, 0), ("guc", "Ara vuruşların gücü", 1, 127, 90)], True),
                 VELVELE: (velvele, [("yogun", "Yoğunluk (%)", 0, 100, 35), ("guc", "Ara vuruşların gücü", 1, 127, 55), ("bol", "İkiye böl (%)", 0, 100, 0), ("sil", "Vuruş eksilt (%)", 0, 90, 0), _TOHUM], False)}


def tanim(ad):
    return ARACLAR.get(ad) or ADIM_ARACLARI[ad]


def ilk_ayar(ad):
    return {t[0]: t[-1] for t in tanim(ad)[1]}


def uygula(ad, notalar, ayar, ortam):
    c = tanim(ad)[0](notalar, {**ilk_ayar(ad), **ayar}, ortam)
    return [n for n in c if n[0] < 1e7]


# --- hazır ritimler ---
# x: vuruş, o: hafif vuruş; her harf bir adım. Sesler calgi.HAZIR'daki adlardır.
RITIMLER = {
    "Batı": {
        "Rock": {"Kick": "x.......x.x.....", "Trampet": "....x.......x...", "Kapalı zil": "x.o.x.o.x.o.x.o."},
        "Pop": {"Kick": "x.....x.x.......", "Trampet": "....x.......x...", "Kapalı zil": "x.x.x.x.x.x.x.x."},
        "Disko": {"Kick": "x...x...x...x...", "Alkış": "....x.......x...", "Açık zil": "..x...x...x...x."},
        "House": {"Kick": "x...x...x...x...", "Alkış": "....x.......x...", "Açık zil": "..x...x...x...x.", "Kapalı zil": "o.oxo.oxo.oxo.ox"},
        "Hip hop": {"Kick": "x..x....x.x.....", "Trampet": "....x.......x..o", "Kapalı zil": "x.x.x.x.x.x.x.x."},
        "Trap": {"Kick": "x......x..x.....", "Alkış": "........x.......", "Kapalı zil": "x.x.x.xxx.x.xxxx"},
        "Reggaeton": {"Kick": "x...x...x...x...", "Trampet": "...x..x....x..x."},
        "Bossa nova": {"Kick": "x..xx..xx..xx..x", "Kenar": "x..x..x...x..x..", "Kapalı zil": "xoxoxoxoxoxoxoxo"},
        "Drum and bass": {"Kick": "x.........x.....", "Trampet": "....x..o.o..x..o", "Kapalı zil": "x.x.x.x.x.x.x.x."},
        "Vals (3/4)": {"Kick": "x...........", "Kapalı zil": "....x...x..."},
    }}
# usul: (bir zamanın adım sayısı, vuruşlar ve kaç zaman sürdükleri). D: düm, T: tek, t: hafif tek (te, ke)
USULLER = {
    "Nim sofyan (2/4)": (4, "D1 T1"), "Semai (3/4)": (4, "D1 T1 T1"), "Sofyan (4/4)": (4, "D2 t1 t1"), "Türk aksağı (5/8)": (2, "D2 T2 T1"), "Yürük semai (6/8)": (2, "D1 T1 T1 D1 T2"),
    "Devr-i hindî (7/8)": (2, "D1 T1 T1 D2 T2"), "Devr-i turan (7/8)": (2, "D2 T2 T3"), "Düyek (8/8)": (2, "D1 T2 T1 D2 T2"), "Müsemmen (8/8)": (2, "D3 T2 T3"),
    "Aksak (9/8)": (2, "D2 t1 t1 D2 T2 T1"), "Raks aksağı (9/8)": (2, "D2 T3 D2 T2"), "Oynak (9/8)": (2, "D1 T1 T1 D2 T2 T2"), "Curcuna (10/8)": (2, "D2 t1 t2 D2 T2 T1")}


def _usul(zaman, vuruslar):
    s, t = {}, 0
    for v in vuruslar.split():
        s.setdefault("Darbuka düm" if v[0] == "D" else "Darbuka tek", []).append((t, v[0] != "t"))
        t += int(v[1:]) * zaman
    return {ad: "".join(next(("x" if g else "o" for y, g in l if y == i), ".") for i in range(t)) for ad, l in s.items()}


RITIMLER["Usul"] = {ad: _usul(*u) for ad, u in USULLER.items()}


def ritim(grup, ad):
    """(uzunluk, {hazır sesin adı: notalar})"""
    s = RITIMLER[grup][ad]
    return len(next(iter(s.values()))) * ADIM, {ses: [[i * ADIM, 0, 60, 100 if c == "x" else 62, 0] for i, c in enumerate(d) if c != "."] for ses, d in s.items()}
