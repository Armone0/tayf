# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Modül: bir mikser yuvasında kutu kutu bağlanan efektler, kanallar ve denetçiler. Arayüzü bilmez.

Efektin ayarında "graf" durur: {"kutu": [...], "bag": [...], "kon": [...], "makro": [8 ad]}.
Kutu: {"id", "tur", "x", "y", "ayar"}; efekt kutusunda ayrıca izdeki efektlerin alanları ve "cik" (çıkış düzeyi) ile
"yalniz" (yankının yalnız eklediği ses verilir) vardır.
bag: [kaynak, hedef, düzey 0-100, yan girişe mi]. kon: [denetçi kutusu, hedef kutu, ayar, en az %, en çok %].
Kanal kutusu, bu ize gelen bir kanalın sesini izin girişinden ayırıp modülün içine alır.
"""

import numpy as np

import otomasyon
import sesefekt
from ses import BLOK, HIZ

MAKRO, EN_COK, EN, BOY = 8, 40, 148, 46  # makro sayısı, en çok kutu, ekrandaki boyları
TURLER = {"giris": ("Giriş", []), "yangiris": ("Yan giriş", []), "cikis": ("Çıkış", []), "kanal": ("Kanal", []),
          "makro": ("Makro", [("no", "Makro no", 1, MAKRO, 1)]), "lfo": ("Dalga", otomasyon.AYARLAR["lfo"]), "takip": ("Tepe izleyici", otomasyon.AYARLAR["tepe"])}
DENETCI = ("makro", "lfo", "takip")
KAYNAK = ("giris", "yangiris", "kanal")
ORTAK = {"kar": ("Yuva karışımı", 0, 100), "cik": ("Çıkış düzeyi", 0, 100)}  # her efekt kutusunda olan, denetçiye bağlanabilen ayarlar


def efekt_mi(k):
    return k["tur"] in sesefekt.EFEKTLER


def kutu(no, tur, x, y, ayar=None):
    if tur in sesefekt.EFEKTLER:
        return {"id": no, "tur": tur, "x": x, "y": y, "acik": True, "yan": 0, "kar": 100, "cik": 100, "yalniz": False, "ayar": {**sesefekt.varsayilan(tur), **(ayar or {})}}
    return {"id": no, "tur": tur, "x": x, "y": y, "ayar": {**{a[0]: a[-1] for a in TURLER[tur][1]}, **(ayar or {})}}


def bos(yeni_no):
    """Girişi doğrudan çıkışa bağlı modül. yeni_no(): sıradaki boş numara."""
    a, b = kutu(yeni_no(), "giris", 30, 90), kutu(yeni_no(), "cikis", 480, 90)
    return {"kutu": [a, b], "bag": [[a["id"], b["id"], 100, False]], "kon": [], "makro": [f"Makro {i}" for i in range(1, MAKRO + 1)]}


def bul(g, no):
    return next((k for k in g["kutu"] if k["id"] == no), None)


def alir(k, yan=False):
    """Kutunun ses girişi (yan: ikinci girişi) var mı."""
    if yan:
        return efekt_mi(k) and sesefekt.EFEKTLER[k["tur"]].YAN
    return efekt_mi(k) or k["tur"] in ("cikis", "takip")


def verir(k):
    return efekt_mi(k) or k["tur"] in KAYNAK


def ayarlar(k):
    """Kutunun denetçiye bağlanabilen ayarları: {ad: (etiket, en az, en çok)}."""
    if not efekt_mi(k):
        return {a: (e, *g[:2]) for a, e, *g in TURLER[k["tur"]][1] if not isinstance(g[0], tuple)} if k["tur"] in ("lfo", "takip") else {}
    s = sesefekt.EFEKTLER[k["tur"]]
    if k["tur"] == "eklenti":
        l = {f"p{i}": (ad.replace("_", " ").capitalize(), 0, 1000) for i, ad in enumerate(k["ayar"].get("bag") or (), 1) if ad}
    else:
        l = {a: (e, *g[:2]) for a, e, *g in s.AYARLAR if not isinstance(g[0], tuple) and a not in s.OTOSUZ}
    return {**l, **({"cik": ORTAK["cik"]} if "kar" in l else ORTAK)}


def sira(g):
    """Kutuların hesaplanma sırası. Halka oluştuysa ValueError."""
    once = {k["id"]: set() for k in g["kutu"]}
    for a, b, *_ in (*g["bag"], *g["kon"]):
        once[b].add(a)
    c, var = [], set()
    while len(c) < len(once):
        hazir = [i for i in once if i not in var and not once[i] - var]
        if not hazir:
            raise ValueError("Kutular birbirine halka biçiminde bağlanamaz.")
        c += hazir
        var.update(hazir)
    return c


def gereken(g):
    """Çıkışa bir yoldan varan kutular; öbürleri hesaplanmaz."""
    var = {k["id"] for k in g["kutu"] if k["tur"] == "cikis"}
    while yeni := {a for a, b, *_ in (*g["bag"], *g["kon"]) if b in var} - var:
        var |= yeni
    return var


def bagla(g, a, b, yan=False, duzey=100):
    """Ses kablosu çeker; olmayacaksa ValueError."""
    x, y = bul(g, a), bul(g, b)
    if a == b or not verir(x) or not alir(y, yan):
        raise ValueError("Bu iki kutu birbirine bağlanamaz.")
    if any(c[0] == a and c[1] == b and c[3] == yan for c in g["bag"]):
        raise ValueError("Bu bağ zaten var.")
    return _dene(g, "bag", [a, b, duzey, yan])


def denetle_bagla(g, a, b, ad, az=0, cok=100):
    """Denetçi kutusunu b kutusunun ayarına bağlar. Bir ayarı tek denetçi oynatır: eskisi çözülür."""
    if a == b or bul(g, a)["tur"] not in DENETCI or ad not in ayarlar(bul(g, b)):
        raise ValueError("Bu ayar denetçiye bağlanamaz.")
    eski = g["kon"]
    g["kon"] = [c for c in eski if c[1:3] != [b, ad]]
    try:
        return _dene(g, "kon", [a, b, ad, az, cok])
    except ValueError:
        g["kon"] = eski
        raise


def _dene(g, ne, c):
    g[ne].append(c)
    try:
        sira(g)
    except ValueError:
        g[ne].remove(c)
        raise
    return c


def sil(g, no):
    k = bul(g, no)
    if k and k["tur"] not in ("giris", "cikis"):
        g["kutu"].remove(k)
        gel, git = [c for c in g["bag"] if c[1] == no and not c[3]], [c for c in g["bag"] if c[0] == no]
        if len(gel) == len(git) == 1 and not any(c[0] == gel[0][0] and c[1] == git[0][1] and c[3] == git[0][3] for c in g["bag"]):  # aradan çıkınca yol kopmasın
            g["bag"].append([gel[0][0], *git[0][1:]])
        g["bag"] = [c for c in g["bag"] if no not in c[:2]]
        g["kon"] = [c for c in g["kon"] if no not in c[:2]]


def yerlestir(g):
    """Kutuları soldan sağa sıraya dizer; denetçiler altta durur."""
    kat, k = {}, {x["id"]: x for x in g["kutu"]}
    for no in sira(g):
        if k[no]["tur"] not in DENETCI:
            kat[no] = max((kat[a] + 1 for a, b, *_ in g["bag"] if b == no and a in kat), default=0)
    son = max(1, *kat.values())
    kat.update({no: son for no in kat if k[no]["tur"] == "cikis"})
    sutun, once = [[] for _ in range(son + 1)], {}
    for no, i in kat.items():
        sutun[i].append(no)
    for a, b, *_ in g["bag"]:  # sütun atlayan kablo geçtiği yerde sıra tutar: kutuların altında kalmasın
        if b in kat:
            for i in range(kat[a] + 1, kat[b]):
                sutun[i].append((a, b, i))
                once.setdefault((a, b, i), []).append((a, b, i - 1) if i - 1 > kat[a] else a)
            once.setdefault(b, []).append((a, b, kat[b] - 1) if kat[b] - 1 > kat[a] else a)
    en, y = max(map(len, sutun)), {}
    for i, l in enumerate(sutun):
        l.sort(key=lambda x: (sum(y[o] for o in once[x]) / len(once[x]) if x in once else k[x]["y"] / 80, type(x) is tuple))
        for j, x in enumerate(l):
            y[x] = j + (en - len(l)) / 2
            if type(x) is int:
                k[x]["x"], k[x]["y"] = 30 + i * (EN + 62), round(24 + y[x] * (BOY + 30))
    def hedef(x):  # kabloları kesişmesin
        l = [k[b]["x"] for a, b, *_ in g["kon"] if a == x["id"] and k[b]["tur"] not in DENETCI]
        return sum(l) / len(l) if l else 9999
    for j, x in enumerate(sorted((x for x in g["kutu"] if x["tur"] in DENETCI), key=hedef)):
        x["x"], x["y"] = 30 + j * (EN + 32), 24 + en * (BOY + 30) + 34


def denetle(g, efekt_denetle):
    """Dosyadan gelen bağlama, güvenilir hâliyle. Yanlışsa ValueError, TypeError ya da KeyError."""
    kutular = []
    for k in g["kutu"][:EN_COK]:
        yer = {"id": k["id"], "x": min(max(int(k["x"]), 0), 4000), "y": min(max(int(k["y"]), 0), 3000)}
        if type(k["id"]) is not int:
            raise ValueError(k["id"])
        if k["tur"] in TURLER:
            a = k["ayar"]
            t = {ad: a[ad] if ad in a and (a[ad] in x[0] if isinstance(x[0], tuple) else type(a[ad]) in (int, float) and x[0] <= a[ad] <= x[1]) else x[-1] for ad, _, *x in TURLER[k["tur"]][1]}
            if k["tur"] == "kanal":
                t["kanal"] = int(a["kanal"])
            kutular.append({**yer, "tur": k["tur"], "ayar": t})
        elif k["tur"] != "modul" and (e := efekt_denetle(k)):
            cik = k.get("cik", 100)
            if type(cik) not in (int, float) or not 0 <= cik <= 100:
                raise ValueError(cik)
            kutular.append({**e, **yer, "yan": 0, "cik": cik, "yalniz": bool(k.get("yalniz"))})
    tur = [k["tur"] for k in kutular]
    if len({k["id"] for k in kutular}) != len(kutular) or tur.count("giris") != 1 or tur.count("cikis") != 1 or tur.count("yangiris") > 1:
        raise ValueError("modülün kutuları")
    ad = [str(x)[:30] for x in g.get("makro", ())][:MAKRO]
    y = {"kutu": kutular, "bag": [], "kon": [], "makro": ad + [f"Makro {i}" for i in range(len(ad) + 1, MAKRO + 1)]}
    var = {k["id"] for k in kutular}
    for a, b, d, yan in g["bag"]:
        if type(d) not in (int, float) or not 0 <= d <= 100:
            raise ValueError(d)
        if a in var and b in var:
            bagla(y, a, b, bool(yan), d)
    for a, b, ayar, az, cok in g["kon"]:
        if any(type(x) not in (int, float) or not 0 <= x <= 100 for x in (az, cok)):
            raise ValueError(az, cok)
        if a in var and b in var and ayar in ayarlar(bul(y, b)):
            denetle_bagla(y, a, b, ayar, az, cok)
    return y


def yenile(g, yeni_no):
    """Başka projeden gelen modülün kutularına yeni numara verir; {eski: yeni}."""
    y = {k["id"]: yeni_no() for k in g["kutu"]}
    for k in g["kutu"]:
        k["id"] = y[k["id"]]
    for c in (*g["bag"], *g["kon"]):
        c[0], c[1] = y[c[0]], y[c[1]]
    return y


def kanallari(g):
    """Çıkışa bağlı kanal kutularının kanalları."""
    var = gereken(g)
    return {k["ayar"]["kanal"] for k in g["kutu"] if k["tur"] == "kanal" and k["id"] in var}


class Modul(sesefekt.Efekt):
    AD, YAN, BOSLUK = "Modül", True, True
    AYARLAR = [(f"m{i}", f"Makro {i}", 0, 100, 50) for i in range(1, MAKRO + 1)]

    def kur(self):
        self.m, self.g, self.yer, self.ekler, self.kanal, self.bek, self.hal = None, None, 0.0, {}, {}, {}, {}

    def _duzen(self):
        """Bağların hesapta kullanılan özeti; modül değişince yenilenir."""
        g = self.a.get("graf")
        if g is not self.g:
            var = gereken(g)
            self.liste = [(k, [(a, d, y) for a, b, d, y in g["bag"] if b == no], [(a, ad, *ayarlar(k)[ad][1:], az, cok) for a, b, ad, az, cok in g["kon"] if b == no and ad in ayarlar(k)])
                          for no in sira(g) if no in var for k in (bul(g, no),)]
            self.bek = {b: x for b, x in self.bek.items() if b[0] in var and b[1] in var}
            self.g = g

    def gecikme(self):
        """En geç yolun gecikmesi; kısa yollar onu bekler."""
        if self.m is None:
            return 0
        self._duzen()
        self.gir, self.cik = {}, {}
        for k, bag, _ in self.liste:
            no = k["id"]
            self.gir[no] = max((self.cik[a] for a, *_ in bag), default=0)
            self.cik[no] = self.gir[no] + (self.m._efekt(k).gecikme() if efekt_mi(k) and k["acik"] else 0)
        n = self.cik[self.liste[-1][0]["id"]] if self.liste else 0
        if n != self.GECIK:
            self.GECIK, self.kuru = n, np.zeros((2, n), np.float32)
        return n

    def _denetci(self, k, a, x):
        """Denetçi kutusunun 0-1 arası çıkışı."""
        if k["tur"] == "makro":
            return self.a[f"m{int(a['no'])}"] / 100
        if k["tur"] == "lfo":
            return otomasyon.dalga(a, self.yer, k["id"])
        t, son = float(np.abs(x).max()) * a["guc"] / 100, self.hal.get(k["id"], 0.0)
        y = self.hal[k["id"]] = t + (son - t) * otomasyon.oran(a["a"] if t > son else a["r"])
        return min(y, 1.0)

    def isle(self, x, yan=None):
        if self.m is None:  # daha motora bağlanmadı
            return x
        self.gecikme()
        ses, deger, bosluk, son = {}, {}, np.zeros((2, BLOK), np.float32), None
        for k, bag, kon in self.liste:
            no, tur = k["id"], k["tur"]
            gel = {False: None, True: None}
            for a, d, y in bag:
                s, n = ses[a], self.gir[no] - self.cik[a]
                if n or (a, no, y) in self.bek:
                    s = sesefekt.beklet(self.bek, (a, no, y), s, n)
                d = self.yumusak((a, no, y), (d / 100) ** 2)
                s = s if np.ndim(d) == 0 and d == 1 else s * np.float32(d)
                gel[y] = s if gel[y] is None else gel[y] + s
            g = bosluk if gel[False] is None else gel[False]
            ek = {ad: az + (cok - az) * (e0 + (e1 - e0) * deger[a]) / 100 for a, ad, az, cok, e0, e1 in kon}
            if tur == "giris":
                ses[no] = x
            elif tur == "yangiris":
                ses[no] = bosluk if yan is None else yan
            elif tur == "kanal":
                ses[no] = self.kanal.get(k["ayar"]["kanal"], bosluk)
            elif tur == "cikis":
                son = g
            elif tur in DENETCI:
                deger[no] = self._denetci(k, {**k["ayar"], **ek}, g)
            else:
                ses[no] = self._kutu(k, g, gel[True], ek)
        self.kanal = {}
        if not self.m.caliyor:  # çalarken yeri motor yazar
            self.yer += BLOK / HIZ * self.tempo / 60
        return son

    def _kutu(self, k, x, yan, ek):
        if not k["acik"]:
            return x
        ef, no = self.m._efekt(k), k["id"]
        ek = {**self.ekler.get(("efekt", no), {}), **ek}
        kar, cik = ek.pop("kar", k["kar"]) if "kar" not in k["ayar"] else k["kar"], ek.pop("cik", k["cik"])
        ef.a, ef.tempo = {**k["ayar"], **ek} if ek else k["ayar"], self.tempo
        if self.m.caliyor and hasattr(ef, "yer"):
            ef.yer = self.yer
        y = ef.calistir(x, yan, kar)
        if k.get("yalniz") and ef.KATAR:
            y = y - x
        if no == self.m.izle:
            self.m.izlenen.append(y.mean(0))
        d = self.yumusak(no, (cik / 100) ** 2)
        return y if np.ndim(d) == 0 and d == 1 else y * np.float32(d)


sesefekt.EFEKTLER["modul"] = Modul


# Hazır modüller: kutular {ad: (tür, ayarlar, sütun, satır)}, ses bağları (kaynak, hedef[, düzey, yan]), denetçi bağları, makrolar {no: (ad, değer)}
HAZIR = {
    "Paralel sıkıştırma": ({"s": ("komp", {"esik": -38, "oran": 10, "a": 2, "r": 140, "kaz": 14}, 1, 1), "m": ("makro", {"no": 1}, 1, 2)},
                           (("giris", "cikis", 68), ("giris", "s"), ("s", "cikis", 68)), (("m", "s", "cik", 0, 100),), {1: ("Sıkışık ses", 60)}),
    "Kirli bas, temiz alt": ({"alt": ("suzgec", {"tur": "Alçak geçiren", "kesim": 28, "rez": 0}, 1, 0), "ust": ("suzgec", {"tur": "Yüksek geçiren", "kesim": 28, "rez": 0}, 1, 1),
                              "kir": ("bozma", {"tur": "Lamba", "guc": 45}, 2, 1), "m": ("makro", {"no": 1}, 1, 2), "n": ("makro", {"no": 2}, 2, 2)},
                             (("giris", "alt"), ("giris", "ust"), ("alt", "cikis"), ("ust", "kir"), ("kir", "cikis")), (("m", "kir", "guc", 0, 90), ("n", "kir", "cik", 0, 100)), {1: ("Kir", 50), 2: ("Üst düzeyi", 80)}),
    "Çekilen yankı": ({"oda": ("oda", {"sure": 35, "kar": 100}, 1, 1), "t": ("takip", {"guc": 200, "a": 5, "r": 350}, 1, 2)},
                      (("giris", "cikis", 82), ("giris", "oda"), ("giris", "t"), ("oda", "cikis", 53)), (("t", "oda", "cik", 100, 15),), {}),
    "Dolaşan süzgeç": ({"s": ("suzgec", {"tur": "Alçak geçiren", "rez": 35}, 1, 0), "l": ("lfo", {"bicim": "Sinüs", "sure": "1/1"}, 0, 2), "m": ("makro", {"no": 1}, 1, 2)},
                       (("giris", "s"), ("s", "cikis", 82)), (("l", "s", "kesim", 35, 90), ("m", "s", "rez", 0, 80)), {1: ("Tını", 45)}),
    "Yankının yankısı": ({"y": ("yanki", {"nota": "1/8 noktalı", "geri": 45, "kar": 100}, 1, 1), "o": ("oda", {"sure": 40, "kar": 60}, 2, 1), "m": ("makro", {"no": 1}, 1, 2), "n": ("makro", {"no": 2}, 2, 2)},
                         (("giris", "cikis", 82), ("giris", "y"), ("y", "o"), ("o", "cikis", 82)), (("m", "y", "geri", 0, 90), ("n", "o", "cik", 0, 100)), {1: ("Tekrar", 50), 2: ("Yankı düzeyi", 60)}),
}


def hazir(ad, yeni_no):
    """Hazır modülün ayarları."""
    kutular, baglar, kon, makro = HAZIR[ad]
    g = bos(yeni_no)
    g["bag"] = []
    no = {k["tur"]: k["id"] for k in g["kutu"]}
    for k, (tur, a, x, y) in kutular.items():
        no[k] = yeni_no()
        y = kutu(no[k], tur, 30 + x * (EN + 62), 30 + y * (BOY + 34), a)
        if efekt_mi(y):
            y["yalniz"] = sesefekt.EFEKTLER[tur].KATAR
        g["kutu"].append(y)
    for a, b, *d in baglar:
        bagla(g, no[a], no[b], duzey=d[0] if d else 100)
    for a, b, *c in kon:
        denetle_bagla(g, no[a], no[b], *c)
    for i, (x, _) in makro.items():
        g["makro"][i - 1] = x
    yerlestir(g)
    return {"ad": ad, "graf": g, **{f"m{i}": x for i, (_, x) in makro.items()}}


def kare(g):
    """Kutuların kapladığı boy (en, boy)."""
    return max(k["x"] for k in g["kutu"]) + EN, max(k["y"] for k in g["kutu"]) + BOY
