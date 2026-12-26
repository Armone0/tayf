# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Otomasyon: ayarları zamanla değiştiren eğriler ve denetçiler (dalga, tepe, zarf, formül, X-Y).

Hedef: [tür, no, ayar]; tür kanal, iz, efekt ya da denetim. Eğriler desende durur: desen["oto"] = [{"hedef", "nokta"}];
nokta [vuruş, değer 0-1, bükülme -100..100], bükülme noktadan sonraki parçanındır.
Denetçiler v["denetim"] içindedir; çıkışları 0-1'dir, bağın en az ve en çok yüzdesiyle hedefe uygulanır.
"""
import ast
import math
import random
from bisect import bisect_right

import sesefekt
from ses import BLOK, HIZ

PPQ = 96
SURELER = {**sesefekt.NOTALAR, "2 ölçü": 8, "4 ölçü": 16, "8 ölçü": 32}
SESLER = {"duzey": ("Düzey", 0, 125), "pan": ("Yön", -100, 100)}
AYARLAR = {
    "lfo": [("bicim", "Biçim", ("Sinüs", "Üçgen", "Testere", "Ters testere", "Kare", "Rastgele"), "Sinüs"), ("sure", "Süre", tuple(SURELER), "1/1"), ("faz", "Başlangıç", 0, 100, 0)],
    "tepe": [("guc", "Duyarlık", 0, 400, 100), ("a", "Yükseliş (ms)", 0, 500, 5), ("r", "İniş (ms)", 5, 2000, 150)],
    "zarf": [("a", "Giriş (ms)", 0, 2000, 10), ("d", "Düşüş (ms)", 5, 4000, 300), ("s", "Tutma", 0, 100, 40), ("r", "Bırakış (ms)", 5, 4000, 300)],
    "formul": [("a", "A düğmesi", 0, 100, 50), ("b", "B düğmesi", 0, 100, 50), ("c", "C düğmesi", 0, 100, 50)],
    "xy": [("x", "X", 0, 100, 50), ("y", "Y", 0, 100, 50)],
}
ADLAR = {"lfo": "Dalga", "tepe": "Tepe izleyici", "zarf": "Zarf", "formul": "Formül", "xy": "X-Y"}
CIKIS = {"xy": ("X", "Y")}  # öbürlerinin tek çıkışı var


# --- hedefler ---

def _bul(v, h):
    """(ayarların sözlüğü, tanımları) ya da None."""
    tur, no, _ = h
    if tur == "iz":
        return (v["mikser"][no], SESLER) if 0 <= no < len(v["mikser"]) else None
    if tur in ("efekt", "kanal"):  # VST3 eklentisinde yalnız bağlanmış denetimler, eklentinin ayarının adıyla
        e = next((e for e in (v["kanallar"] if tur == "kanal" else (e for _, e in sesefekt.efektler(v))) if e["id"] == no and e["tur"] == "eklenti"), None)
        if e and (tur == "efekt" or h[2] not in SESLER):
            return e["ayar"], {f"p{i}": [ad.replace("_", " ").capitalize(), 0, 1000] for i, ad in enumerate(e["ayar"].get("bag") or (), 1) if ad}
    if tur == "efekt":
        e = next((e for _, e in sesefekt.efektler(v) if e["id"] == no), None)
        return e and (e["ayar"], {a: x for a, *x in sesefekt.EFEKTLER[e["tur"]].AYARLAR if not isinstance(x[1], tuple) and a not in sesefekt.EFEKTLER[e["tur"]].OTOSUZ})
    k = next((k for k in v["kanallar" if tur == "kanal" else "denetim"] if k["id"] == no), None) if tur == "kanal" or v.get("denetim") else None
    return k and ((k, SESLER) if tur == "kanal" else (k["ayar"], {a: x for a, *x in AYARLAR[k["tur"]] if not isinstance(x[1], tuple)}))


def aralik(v, h):
    """(etiket, en az, en çok); hedef silinmişse ya da otomasyona uygun değilse None."""
    b = _bul(v, h)
    return tuple(b[1][h[2]][:3]) if b and h[2] in b[1] else None


def ad(v, h):
    """Hedefin okunan adı: "Piyano: Düzey"."""
    a, (tur, no, _) = aralik(v, h), h
    if not a:
        return "Silinmiş hedef"
    if tur == "iz":
        kim = f"Mikser, {v['mikser'][no]['ad']}"
    elif tur == "efekt":
        i, e = next((i, e) for i, e in sesefekt.efektler(v) if e["id"] == no)
        kim = f"{v['mikser'][i]['ad']}, {sesefekt.adi(e)}"
    else:
        kim = next(k["ad"] for k in v["kanallar" if tur == "kanal" else "denetim"] if k["id"] == no)
    return f"{kim}: {a[0]}"


def oku(v, h):
    """Ayarın şimdiki değeri, 0-1."""
    _, az, cok = aralik(v, h)
    return min(max((_bul(v, h)[0][h[2]] - az) / (cok - az), 0), 1)


def yaz(v, h, oran):
    """Ayarı 0-1 değerine getirir, yazılan sayıyı döndürür."""
    _, az, cok = aralik(v, h)
    x = _bul(v, h)[0][h[2]] = round(az + (cok - az) * min(max(oran, 0), 1))
    return x


# --- eğriler ---

def bukul(x, b):
    """0-1 arasında yolu büker: b artıysa geç, eksiyse erken yükselir."""
    return x ** (8 ** (b / 100)) if b and x > 0 else x


def egri(nokta, t):
    if not nokta:
        return None
    i = bisect_right(nokta, t, key=lambda n: n[0])
    if not i:
        return nokta[0][1]
    if i == len(nokta):
        return nokta[-1][1]
    (t0, y0, b), (t1, y1, _) = nokta[i - 1], nokta[i]
    return y0 + (y1 - y0) * bukul((t - t0) / (t1 - t0), b)


def isle(nokta, t, y, onceki=None):
    """Elle oynatılan değeri eğriye yazar. onceki: aynı hareketin bir önceki vuruşu; yeni harekette None, eğri t'ye kadar eski yolunda kalır."""
    ek = [[t, y, 0]]
    if onceki is None:
        eski, onceki = egri(nokta, t), t
        if eski is not None and eski != y:
            ek.insert(0, [t, eski, 0])
    nokta[:] = sorted([n for n in nokta if not onceki <= n[0] <= t or n[0] == onceki != t] + ek, key=lambda n: n[0])


BICIMLER = {
    "Yükselen": [(0, 0, 0), (1, 1, 0)], "Alçalan": [(0, 1, 0), (1, 0, 0)], "Yavaş yükselen": [(0, 0, 60), (1, 1, 0)],
    "Üçgen": [(0, 0, 0), (0.5, 1, 0), (1, 0, 0)], "Dalga": [(0, 0.5, -45), (0.25, 1, 45), (0.5, 0.5, -45), (0.75, 0, 45), (1, 0.5, 0)],
    "Kesik": [(0, 1, 0), (0.5, 1, 0), (0.5, 0, 0), (1, 0, 0)], "Pompa": [(0, 0, -50), (0.7, 1, 0), (1, 1, 0)],
}


def bicim(ad, uzun, bolum):
    """Hazır biçimi desene `bolum` boyunca yineleyerek dizer."""
    c, t = [], 0
    while t < uzun:
        c += [[round(t + x * bolum), y, b] for x, y, b in BICIMLER[ad] if t + x * bolum <= uzun]
        t += bolum
    return c


def noktalar(c):
    """Çizilecek (vuruş, değer) kırıkları; bükülen yerler sık örneklenir."""
    for i, (t, y, b) in enumerate(c):
        yield t, y
        if b and i + 1 < len(c):
            t1, y1, _ = c[i + 1]
            for j in range(1, 16):
                yield t + (t1 - t) * j / 16, y + (y1 - y) * bukul(j / 16, b)


# --- formül ---

ISLEVLER = {
    "sin": lambda x: math.sin(2 * math.pi * x), "cos": lambda x: math.cos(2 * math.pi * x), "tri": lambda x: 1 - abs((x % 1) * 2 - 1), "kare": lambda x, g=0.5: float(x % 1 < g),
    "rast": lambda x: random.Random(math.floor(x)).random(), "min": min, "max": max, "abs": abs, "kok": lambda x: max(x, 0) ** 0.5, "taban": lambda x: float(math.floor(x)),
    "sinirla": lambda x, a=0.0, b=1.0: min(max(x, a), b)}
DEGISKENLER = ("v", "s", "a", "b", "c", "t")
_IZIN = (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Call, ast.Name, ast.Constant, ast.Compare, ast.IfExp, ast.Load, ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Mod, ast.Pow, ast.USub, ast.UAdd,
         ast.Lt, ast.LtE, ast.Gt, ast.GtE, ast.Eq, ast.NotEq)


def formul(metin):
    """Yazıyı güvenle derler: yalnız sayı, değişken ve ISLEVLER. Yanlışsa ValueError."""
    try:
        agac = ast.parse(metin.strip()[:300], mode="eval")
    except (SyntaxError, ValueError, RecursionError):
        raise ValueError("Formül okunamadı.") from None
    islev = {id(n.func) for n in ast.walk(agac) if isinstance(n, ast.Call)}
    for n in ast.walk(agac):
        if not isinstance(n, _IZIN) or isinstance(n, ast.Call) and (n.keywords or not isinstance(n.func, ast.Name)):
            raise ValueError("Formülde yalnız sayı, işlem ve listedeki işlevler olabilir.")
        if isinstance(n, ast.Name) and n.id not in (ISLEVLER if id(n) in islev else DEGISKENLER):
            raise ValueError(f"Bilinmeyen ad: {n.id}")
        if isinstance(n, ast.Constant):
            if type(n.value) not in (int, float):
                raise ValueError("Formülde yalnız sayı olabilir.")
            n.value = float(n.value)  # tam sayı üssü sınırsız büyüyemesin
    k = compile(agac, "formul", "eval")

    def hesapla(**d):
        try:
            x = float(eval(k, {"__builtins__": {}, **ISLEVLER}, d))  # noqa: S307  ağaç yukarıda süzüldü
            return x if x == x else 0.0
        except (ArithmeticError, TypeError, ValueError):
            return 0.0
    return hesapla


# --- çalarken ---

def oran(ms):
    return math.exp(-BLOK / HIZ / (max(ms, 0.05) / 1000))


def dalga(a, vurus, no):
    """Dalga denetçisinin 0-1 arası değeri. no: rastgele biçimin tohumu."""
    x = vurus / SURELER[a["sure"]] + a["faz"] / 100
    i, x = math.floor(x), x % 1
    return {"Sinüs": 0.5 + 0.5 * math.sin(2 * math.pi * x), "Üçgen": 1 - abs(2 * x - 1), "Testere": x, "Ters testere": 1 - x, "Kare": float(x < 0.5),
            "Rastgele": random.Random(i * 7919 + no).random()}[a["bicim"]]


def _duyulanlar(v, desenler):
    """Düzende susturulmamış desen parçaları, sırayla."""
    solo = [i for i, z in enumerate(v["izler"]) if z.get("solo")]
    return sorted((p for p in v["parcalar"] if p.get("desen") in desenler and not p.get("sessiz") and not v["izler"][p["iz"]]["sessiz"] and (not solo or p["iz"] in solo)),
                  key=lambda p: p["bas"])


def parcasi(v, h, t):
    """Şarkının t vuruşunda h'nin değerini veren parça (bitmiş olabilir) ya da None."""
    oynatan = {d["id"] for d in v["desenler"] if any(e["hedef"] == h and e["nokta"] for e in d.get("oto", ()))}
    return next((p for p in reversed(_duyulanlar(v, oynatan)) if p["bas"] <= t), None)


class Harita:
    """Projedeki eğrilerin ve bağların çalmaya hazır hâli."""

    def __init__(self, v, sarki, desen, parcalar=None):
        self.egriler, desenler = {}, {d["id"]: d for d in v["desenler"]}
        if parcalar is not None:
            pass  # sahnede çalan kutular
        elif sarki:
            parcalar = _duyulanlar(v, desenler)
        else:
            parcalar = [{"desen": desen, "bas": 0, "uzun": desenler[desen]["uzun"], "ofset": 0}]
        for p in parcalar:
            d = desenler[p["desen"]]
            for e in d.get("oto", ()):
                a = aralik(v, e["hedef"])
                if a and e["nokta"]:
                    self.egriler.setdefault(tuple(e["hedef"]), (a[1], a[2], []))[2].append((p["bas"], p["uzun"], p["ofset"], d["uzun"], e["nokta"]))
        self.denetim = []
        for d in v.get("denetim", ()):
            baglar = [(tuple(h), i, x[1] + (x[2] - x[1]) * az / 100, x[1] + (x[2] - x[1]) * cok / 100) for h, i, az, cok in d["hedef"] if (x := aralik(v, h))]
            if baglar:
                f = None
                if d["tur"] == "formul":
                    try:
                        f = formul(d["metin"])
                    except ValueError:
                        continue
                self.denetim.append((d, baglar, f))
        self.hedefler = {*self.egriler, *(b[0] for _, l, _ in self.denetim for b in l)}

    def __bool__(self):
        return bool(self.hedefler)

    def degerler(self, t):
        """t anındaki eğri değerleri. Parça bitince son değer kalır, ilk parçadan önce ayarın kendisi geçerlidir."""
        c = {}
        for h, (az, cok, l) in self.egriler.items():
            i = bisect_right(l, t, key=lambda x: x[0])
            if i:
                bas, uzun, ofset, boy, nokta = l[i - 1]
                c[h] = az + (cok - az) * egri(nokta, (ofset + min(t - bas, uzun - 1e-3)) % boy)
        return c


class Isleyici:
    """Denetçilerin parçadan parçaya süren hâli."""

    def __init__(self):
        self.vurus, self.saniye, self.hal, self.basilan = 0.0, 0.0, {}, set()

    def isle(self, m, h, t, hiz):
        """m: motor, h: Harita, t: şarkıdaki yer ya da duruyorsa None, hiz: örnek başına vuruş. {hedef: değer}"""
        self.vurus = t / PPQ if t is not None else self.vurus + hiz * BLOK / PPQ
        self.saniye += BLOK / HIZ
        c = h.degerler(t) if t is not None else {}
        for d, baglar, f in h.denetim:
            a = {**d["ayar"], **{k[2]: x for k, x in c.items() if k[0] == "denetim" and k[1] == d["id"]}}
            y = getattr(self, "_" + d["tur"])(m, d, a, f)
            for hedef, i, az, cok in baglar:
                c[hedef] = az + (cok - az) * min(max(y[min(i, len(y) - 1)], 0), 1)
        self.basilan.clear()
        return c

    def _lfo(self, m, d, a, f):
        return dalga(a, self.vurus, d["id"]),

    @staticmethod
    def _iz_tepe(m, i):
        return float(m.son_tepe[i]) if i < len(m.son_tepe) else 0.0

    def _tepe(self, m, d, a, f):
        x, son = self._iz_tepe(m, d["iz"]) * a["guc"] / 100, self.hal.get(d["id"], 0.0)
        x = self.hal[d["id"]] = x + (son - x) * oran(a["a"] if x > son else a["r"])
        return x,

    def _zarf(self, m, d, a, f):
        basili = any(s.kanal == d["kanal"] and s.sus is None for s in m.sesler)
        y, evre = self.hal.get(d["id"], (0.0, "bos"))
        if d["kanal"] in self.basilan:
            evre = "a"
        elif not basili and evre != "bos":
            evre = "r"
        dt = BLOK / HIZ * 1000
        if evre == "a":
            y += dt / max(a["a"], 1)
            if y >= 1:
                y, evre = 1.0, "d"
        elif evre == "d":
            y = a["s"] / 100 + (y - a["s"] / 100) * oran(a["d"] / 3)
        elif evre == "r":
            y *= oran(a["r"] / 3)
            if y < 1e-3:
                y, evre = 0.0, "bos"
        self.hal[d["id"]] = y, evre
        return y,

    def _formul(self, m, d, a, f):
        return f(v=self.vurus, s=self.saniye, a=a["a"] / 100, b=a["b"] / 100, c=a["c"] / 100, t=self._iz_tepe(m, d["iz"])),

    @staticmethod
    def _xy(m, d, a, f):
        return a["x"] / 100, a["y"] / 100


# --- proje ---

def denetci(no, tur, sira):
    return {"id": no, "tur": tur, "ad": f"{ADLAR[tur]} {sira}", "ayar": {x[0]: x[-1] for x in AYARLAR[tur]}, "iz": 0, "kanal": 0, "metin": "0.5 + 0.5 * sin(v / 4)", "hedef": []}


def _hedef(h):
    tur, no, ad_ = h
    if tur not in ("kanal", "iz", "efekt", "denetim") or type(no) is not int or not isinstance(ad_, str):
        raise ValueError(h)


def _sayi(x, az, cok):
    if type(x) not in (int, float) or not az <= x <= cok:
        raise ValueError(x)


def denetle(v):
    """Dosyadan gelen eğrileri, denetçileri ve MIDI bağlarını sınar. Yanlışsa ValueError, TypeError ya da KeyError."""
    for d in v["desenler"]:
        for e in d.get("oto", ()):
            _hedef(e["hedef"])
            for t, y, b in e["nokta"]:
                _sayi(t, 0, 1e8), _sayi(y, 0, 1), _sayi(b, -100, 100)
            e["nokta"].sort(key=lambda n: n[0])
    for d in v.get("denetim", ()):
        tanim = AYARLAR[d["tur"]]
        for ad_, _, *g in tanim:
            x = d["ayar"].setdefault(ad_, g[-1])
            if isinstance(g[0], tuple):
                if x not in g[0]:
                    raise ValueError(x)
            else:
                _sayi(x, g[0], g[1])
        d["ad"], d["metin"] = str(d["ad"])[:40], str(d["metin"])[:300]
        _sayi(d["id"], 0, 1e9), _sayi(d["iz"], 0, 999), _sayi(d["kanal"], 0, 1e9)
        for h, i, az, cok in d["hedef"]:
            _hedef(h), _sayi(i, 0, 1), _sayi(az, 0, 100), _sayi(cok, 0, 100)
    for cc, h in v.get("midi", ()):
        _sayi(cc, 0, 127), _hedef(h)
