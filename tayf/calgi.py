# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Çalgılar: her nota baştan sona hesaplanır, motor sonucu saklar. Ses dosyası, kayıtlı çalgı ve kit dışındakiler hesapla üretilir. Arayüzü bilmez.

Her çalgının ayarları AYARLAR'dadır: (anahtar, etiket, en az, en çok, varsayılan) ya da (anahtar, etiket, seçenekler, varsayılan).
Üretici işlev (ayar, perde, tut, ornekler) alır; tut tuşun basılı kaldığı örnek sayısıdır; (2, n) döndürür.
"""
import copy
import json
from functools import lru_cache

import numpy as np

import derin
import gercek
import vst
import kayitli
import ses
from ses import HIZ, bantla, gurultu, hz, siklik, sure, zarf

VURMALI = ("Kick", "Trampet", "Alkış", "Kapalı zil", "Açık zil", "Tom", "Kenar", "Çıngırak", "Zil (ride)", "Çarpma zili", "Marakas", "Darbuka düm", "Darbuka tek", "Def")
SUZGECLER = ("Alçak geçiren", "Yüksek geçiren", "Bant geçiren", "Çentik")

# boş tellerin (alt, orta, üst grup) alt tele göre perdesi
DUZENLER = {"Bağlama düzeni (La Re Mi)": (0, -7, -5), "Bozuk düzen (La Re Sol)": (0, -7, -2), "Misket düzeni (La Re Fa#)": (0, -7, -3), "Fidayda düzeni (La Re Re)": (0, -7, -7),
            "Do müstezat (La Do Sol)": (0, -9, -2), "Abdal düzeni (La La Sol)": (0, 0, -2)}
NEYLER = {"Bolahenk nısfiye": -7, "Süpürde": -5, "Yıldız": -3, "Kız": -2, "Mansur": 0, "Şah": 2, "Davud": 3, "Bolahenk": 5}  # Mansurdan kaç yarım ses pes olduğu: uzun ney daha koyu
_ZARF = [("a", "Giriş", 0, 100, 6), ("d", "Düşüş", 0, 100, 45), ("s", "Tutma", 0, 100, 70), ("r", "Bırakış", 0, 100, 30)]
AYARLAR = {
    "davul": [("tur", "Ses", VURMALI, "Kick"), ("perde", "Perde", -24, 24, 0), ("sonum", "Sönüm", 10, 300, 100), ("parlak", "Parlaklık", 0, 100, 50),
              ("vurus", "Vuruş", 0, 100, 50), ("surus", "Doygunluk", 0, 100, 10)],
    "sentez": [x for i, (dalga, okt, ince, duz) in enumerate((("Testere", 0, 0, 80), ("Testere", 0, 8, 60), ("Kare", -1, 0, 0)), 1) for x in (
        (f"o{i}", f"{i}. dalga", ses.DALGALAR, dalga), (f"o{i}okt", f"{i}. oktav", -3, 3, okt), (f"o{i}yarim", f"{i}. yarım ses", -12, 12, 0),
        (f"o{i}ince", f"{i}. ince ayar", -100, 100, ince), (f"o{i}duz", f"{i}. düzey", 0, 100, duz))]
        + [("gur", "Gürültü", 0, 100, 0), ("birlik", "Kopya sayısı", 1, 7, 1), ("acik", "Kopya açıklığı", 0, 100, 25), ("gen", "Genişlik", 0, 100, 60)]
        + _ZARF
        + [("suz", "Süzgeç", SUZGECLER, "Alçak geçiren"), ("kesim", "Kesim", 0, 100, 75), ("rez", "Rezonans", 0, 100, 10), ("izle", "Perdeyi izle", 0, 100, 30),
           ("fm", "Zarf miktarı", -100, 100, 20), ("fa", "Süzgeç giriş", 0, 100, 0), ("fd", "Süzgeç düşüş", 0, 100, 40), ("fs", "Süzgeç tutma", 0, 100, 30),
           ("lh", "Dalgalanma yeri", ("Kapalı", "Perde", "Kesim", "Düzey"), "Kapalı"), ("lhz", "Dalgalanma hızı", 1, 200, 50), ("lm", "Dalgalanma gücü", 0, 100, 20),
           ("kay", "Perde düşüşü", -24, 24, 0), ("kays", "Düşüş süresi", 0, 100, 15)],
    "fm": [("oran", "1. oran", 1, 160, 10), ("ind", "1. parlaklık", 0, 100, 35), ("inds", "1. sönüm", 0, 100, 45), ("oran2", "2. oran", 1, 160, 140),
           ("ind2", "2. parlaklık", 0, 100, 15), ("ind2s", "2. sönüm", 0, 100, 25), ("kar", "Karışım", 0, 100, 35), ("acik", "Açıklık", 0, 100, 10)]
        + [("a", "Giriş", 0, 100, 0), ("d", "Düşüş", 0, 100, 70), ("s", "Tutma", 0, 100, 0), ("r", "Bırakış", 0, 100, 35)],
    "tel": [("sonum", "Sönüm", 0, 100, 60), ("parlak", "Parlaklık", 0, 100, 60), ("yer", "Vuruş yeri", 2, 50, 15), ("cift", "Çift tel", 0, 100, 0),
            ("govde", "Gövde", 0, 100, 60), ("gboy", "Gövde boyu", 50, 200, 100), ("tirnak", "Tırnak sesi", 0, 100, 30), ("r", "Bırakış", 0, 100, 25)],
    "baglama": [("duzen", "Düzen", tuple(DUZENLER), "Bağlama düzeni (La Re Mi)"), ("akort", "Akort (yarım ses)", -12, 12, 0), ("sert", "Tezene sertliği", 0, 100, 50), ("yer", "Vuruş yeri", 2, 50, 11),
                ("cift", "Çift tel", 0, 100, 60), ("bam", "Bam teli", 0, 100, 45), ("dem", "Boş teller (dem)", 0, 100, 35), ("tara", "Tarama hızı", 6, 20, 12),
                ("sonum", "Sönüm", 0, 100, 48), ("parlak", "Parlaklık", 0, 100, 78), ("govde", "Gövde", 0, 100, 35), ("r", "Bırakış", 0, 100, 30)],
    "ney": [("boy", "Ney", tuple(NEYLER), "Mansur"), ("nefes", "Nefes yoğunluğu", 0, 100, 50), ("hava", "Hava sesi", 0, 100, 35), ("tutun", "Nefes başlangıcı", 0, 100, 40), ("dus", "Nefes bitişi", 0, 100, 25),
            ("vib", "Vibrato", 0, 100, 35), ("vibhz", "Vibrato hızı", 20, 90, 50), ("vibgec", "Vibrato gecikmesi", 0, 100, 20), ("bag", "Bitişik notaları bağla", ("Evet", "Hayır"), "Evet"),
            ("a", "Giriş", 0, 100, 24), ("r", "Bırakış", 0, 100, 28)],
    "piyano": [("parlak", "Parlaklık", 0, 100, 50), ("sonum", "Sönüm", 10, 200, 100), ("cekic", "Çekiç", 0, 100, 30), ("acik", "Açıklık", 0, 100, 20),
               ("r", "Bırakış", 0, 100, 25)],
    "org": [(f"c{i}", ad, 0, 8, v) for i, (ad, v) in enumerate((("16'", 6), ("5⅓'", 4), ("8'", 8), ("4'", 5), ("2⅔'", 0), ("2'", 3), ("1⅗'", 0), ("1⅓'", 0), ("1'", 2)))]
        + [("tik", "Tuş sesi", 0, 100, 20), ("don", "Dönen hoparlör", 0, 100, 40), ("donhz", "Dönüş hızı", 5, 90, 60)],
    "ornek": [("temel", "Kayıttaki perde", 0, 127, 60), ("perde", "Perde", -24, 24, 0), ("ince", "İnce ayar", -100, 100, 0), ("bas", "Başlangıç", 0, 99, 0),
              ("son", "Bitiş", 1, 100, 100), ("ters", "Ters çal", ("Hayır", "Evet"), "Hayır"), ("don", "Döngü", ("Hayır", "Evet"), "Hayır"),
              ("tam", "Bırakınca sus", ("Hayır", "Evet"), "Hayır"), ("a", "Giriş", 0, 100, 0), ("d", "Düşüş", 0, 100, 50), ("s", "Tutma", 0, 100, 100), ("r", "Bırakış", 0, 100, 10)],
    "kayit": [("perde", "Perde", -24, 24, 0), ("ince", "İnce ayar", -100, 100, 0), ("parlak", "Parlaklık", 0, 100, 100), ("a", "Giriş", 0, 100, 0), ("birak", "Bırakış (%)", 10, 400, 100)],
    "gercek": [("calgi", "Çalgı", gercek.CALGILAR, gercek.CALGILAR[0]), ("perde", "Perde", -24, 24, 0), ("ince", "İnce ayar", -100, 100, 0), ("parlak", "Parlaklık", 0, 100, 100),
               ("a", "Giriş", 0, 100, 0), ("birak", "Bırakış (%)", 10, 400, 100)],
    "vurma": [("calgi", "Çalgı", gercek.DAVULLAR, gercek.DAVULLAR[0]), ("perde", "Perde", -24, 24, 0), ("sonum", "Uzunluk (%)", 5, 100, 100), ("parlak", "Parlaklık", 0, 100, 100)],
    "kit": [],
    **derin.AYARLAR,
    "eklenti": vst.AYARLAR,
}
BOLEN = {**derin.BOLEN, "eklenti": {ad: 10 for ad, *_ in vst.AYARLAR}}  # ekranda bölünerek yazılan ayarlar
PEDLER = 16
PED_ILK = 60  # ilk pedin perdesi: adımların ve klavyenin Z tuşunun perdesi. MIDI pedlerinin gönderdiği 36-51 de aynı pedleri çalar
PED = {"ad": "", "tur": "", "ayar": {}, "perde": 0, "duzey": 100, "pan": 0, "grup": 0}  # tur boşsa ped boştur
ADLAR = {"davul": "Davul", "sentez": "Sentezleyici", "fm": "FM", "tel": "Telli çalgı", "baglama": "Bağlama", "ney": "Ney", "piyano": "Piyano", "org": "Org", "ornek": "Ses dosyası", "kayit": "Kayıtlı çalgı", "gercek": "Gerçek çalgı", "vurma": "Gerçek davul", "kit": "Davul kiti", **derin.ADLAR, "eklenti": "VST3 çalgısı"}
BICEMLI = ("baglama", "ney")  # notanın vuruş biçimini bilenler
GERCEK = ("gercek", "vurma")  # sesi programla gelen kayıtlardan alanlar
KISA = ("davul", "vurma", "kit")  # tuşun ne kadar basılı kaldığına bakmayanlar


def varsayilan(tur):
    return {a[0]: a[-1] for a in AYARLAR[tur]}


def sesleri(tur, ayar):
    """Çalgının kullandığı kayıtların adları."""
    if tur == "kit":
        return {s for p in ayar.get("pedler", ()) if p["tur"] for s in sesleri(p["tur"], p["ayar"])}
    return {ayar["ses"]} if ayar.get("ses") and (tur in ("ornek", "kayit") or derin.kayitli_mi(tur, ayar)) else set()


def kayitlari(v):
    """Projenin kullandığı gerçek çalgılar."""
    return {a["calgi"] for k in v["kanallar"] for t, a in ((k["tur"], k["ayar"]), *((p["tur"], p["ayar"]) for p in k["ayar"].get("pedler", ()))) if t in GERCEK}


def sesleri_degistir(tur, ayar, yeni):
    """Ayarların kullandığı kayıt adlarını değiştirir. yeni: {eski ad: yeni ad}."""
    if tur == "kit":
        return {**ayar, "pedler": [{**p, "ayar": sesleri_degistir(p["tur"], p["ayar"], yeni)} for p in ayar.get("pedler", ())]}
    return {**ayar, "ses": yeni.get(ayar["ses"], ayar["ses"])} if (tur in ("ornek", "kayit") or tur in derin.SESLI) and "ses" in ayar else ayar


def anahtar(tur, ayar, ornekler):
    """Aynı sesi verecek ayarların ortak anahtarı."""
    a = tuple(x for x in ayar.items() if type(x[1]) is not list)
    ek = json.dumps([x for x in ayar.values() if type(x) is list]) if len(a) < len(ayar) else ""
    return tur, a, ek, tuple(id(ornekler.get(s)) for s in sorted(sesleri(tur, ayar)))


def katman(tur, ayar, perde, guc, no):
    """Güce ve sıraya göre değişen seslerde hangi kayıtların çalacağı; öbürlerinde hep aynı."""
    if tur == "kayit":
        return kayitli.sec(ayar.get("bolge"), perde + ayar["perde"], guc, no)
    if tur in GERCEK:
        return kayitli.sec(gercek.bolgeler(ayar["calgi"]), perde + ayar["perde"], guc, no)
    if tur == "kit":
        p = ped(ayar, perde)
        return katman(p["tur"], {**varsayilan(p["tur"]), **p["ayar"]}, 60 + p["perde"], guc, no) if p else ()
    return ()


def ped(ayar, perde):
    i, l = ped_no(perde), ayar.get("pedler", ())
    return l[i] if i is not None and i < len(l) and l[i]["tur"] else None


def ped_no(perde):
    perde = round(perde)
    return next((perde - b for b in (PED_ILK, 36) if 0 <= perde - b < PEDLER), None)


def kesenler(tur, ayar, perde):
    """Kitte bu pedle aynı kesme grubundaki perdeler."""
    p = ped(ayar, perde) if tur == "kit" else None
    return [b + i for b in (PED_ILK, 36) for i, q in enumerate(ayar["pedler"]) if q["grup"] == p["grup"]] if p and p["grup"] else ()


def birakis(tur, ayar):
    """Canlı çalınan tuş bırakılınca kaç saniyede susacağı."""
    if tur in ("kayit", "gercek"):
        r = [b[kayitli.A["r"]] for b in (gercek.bolgeler(ayar["calgi"]) if tur == "gercek" else ayar.get("bolge", ()))]
        return (sum(r) / len(r) if r else 0.1) * ayar["birak"] / 100
    return sure(ayar.get("r", 20))



# --- davullar ---

def _dusen(bas, son, hizi, t):
    """bas Hz'den son Hz'e inen sinüs."""
    return np.sin(2 * np.pi * (son * t + (bas - son) / hizi * (1 - np.exp(-hizi * t))))


def _metal(t, temel):
    """Zillerin uyumsuz tınısı: altı kare dalga."""
    return sum(np.sign(np.sin(2 * np.pi * temel * o * t)) for o in (1, 1.342, 1.2312, 1.6532, 1.9523, 2.1523)) / 6


def _bant(x, alt, ust):
    return bantla(x, lambda f: ses.suzgec_yanit("Yüksek geçiren", f, alt, 0) * ses.suzgec_yanit("Alçak geçiren", f, ust, 0))


def davul(a, perde, tut, ornekler=None):
    tur, p = a["tur"], 2 ** ((a["perde"] + perde - 60) / 12)
    s, par, vur = 100 / a["sonum"], a["parlak"] / 100, a["vurus"] / 50
    boy = {"Kick": 0.55, "Trampet": 0.35, "Alkış": 0.4, "Kapalı zil": 0.12, "Açık zil": 0.7, "Tom": 0.6, "Kenar": 0.09, "Çıngırak": 0.5, "Zil (ride)": 1.6,
           "Çarpma zili": 2.4, "Marakas": 0.13, "Darbuka düm": 0.5, "Darbuka tek": 0.22, "Def": 0.45}[tur] / s
    n = int(boy * HIZ)
    t = np.arange(n) / HIZ
    sn = lambda k: np.exp(-k * s * t)  # noqa: E731
    g = gurultu(n)
    tik = gurultu(n, 11) * np.exp(-420 * t)
    if tur == "Kick":
        x = _dusen(190 * p, 47 * p, 30, t) * sn(8.5) + 1.4 * vur * _bant(tik, 1200, 3000 + 9000 * par) + 0.3 * vur * np.sin(2 * np.pi * 400 * p * t) * np.exp(-140 * t)
    elif tur == "Trampet":
        x = (0.7 * _dusen(260 * p, 182 * p, 60, t) * sn(20) + 0.3 * np.sin(2 * np.pi * 330 * p * t) * sn(30)
             + (0.7 + par) * _bant(g, 1100, 5000 + 11000 * par) * sn(15) * 1.6 + vur * _bant(tik, 2500, 12000))
    elif tur == "Alkış":
        z = sum(np.where(t >= b, np.exp(-k * np.maximum(t - b, 0)), 0) for b, k in ((0, 260), (0.011, 260), (0.021, 240), (0.031, 15 * s)))
        x = _bant(g, 750 * p, 2500 + 5000 * par) * z * 2.2
    elif tur in ("Kapalı zil", "Açık zil"):
        x = _bant(_metal(t, 540 * p) + g * 0.8, 6500, 9000 + 9000 * par) * sn(42 if tur == "Kapalı zil" else 6.5) * 2.4
    elif tur in ("Zil (ride)", "Çarpma zili"):
        ride = tur == "Zil (ride)"
        x = (_bant(_metal(t, 420 * p) * (1.2 if ride else 0.7) + g * (0.3 if ride else 1.3), 3500 if ride else 2200, 8000 + 9000 * par) * sn(2.8 if ride else 1.8) * 1.6
             + (0.25 * vur * np.sin(2 * np.pi * 3180 * p * t) * sn(9) if ride else 0) + vur * _bant(tik, 4000, 15000) * 0.6)
    elif tur == "Tom":
        x = _dusen(210 * p, 118 * p, 16, t) * sn(7) + 0.5 * vur * _bant(tik, 800, 6000) + 0.12 * _bant(g, 300, 2500) * sn(18)
    elif tur == "Kenar":
        x = (np.sin(2 * np.pi * 1720 * p * t) + 0.6 * np.sin(2 * np.pi * 820 * p * t)) * sn(75) + vur * _bant(tik, 2000, 14000)
    elif tur == "Çıngırak":
        x = _bant(np.sign(np.sin(2 * np.pi * 562 * p * t)) + np.sign(np.sin(2 * np.pi * 845 * p * t)), 480, 3000 + 5000 * par) * (0.6 * sn(9) + 0.6 * sn(50))
    elif tur == "Marakas":
        x = _bant(g, 5200 * p, 11000 + 7000 * par) * np.minimum(t / 0.025, 1) * sn(38) * 2.4
    elif tur == "Darbuka düm":
        x = _dusen(150 * p, 88 * p, 45, t) * sn(9) + 0.45 * np.sin(2 * np.pi * 178 * p * t) * sn(16) + 0.6 * vur * _bant(tik, 500, 4000)
    elif tur == "Darbuka tek":
        x = (sum(np.sin(2 * np.pi * f * p * t) * k * sn(z) for f, k, z in ((412, 0.8, 26), (873, 0.55, 32), (1385, 0.4 + par * 0.4, 42), (2140, 0.5 * par, 55)))
             + 1.3 * vur * _bant(tik, 1800, 13000))
    else:  # Def: deri ve zilleri
        x = (_dusen(330 * p, 245 * p, 50, t) * sn(17) * 0.7 + _bant(_metal(t, 930 * p) + 0.5 * g, 6000, 9000 + 8000 * par) * (sn(11) * 0.9 + 0.5 * np.sin(2 * np.pi * 24 * t) ** 2 * sn(9))
             + 0.6 * vur * _bant(tik, 1200, 9000))
    x = x[:n] * np.minimum(1, (n - np.arange(n)) / min(1500, n))  # sonda çıtırtı kalmasın
    x[:16] *= np.linspace(0, 1, 16)
    k = 1 + a["surus"] / 12
    x = np.tanh(x / max(np.abs(x).max(), 1e-6) * k) / np.tanh(k) * 0.8
    return ses.ikili(x.astype(np.float32))


# --- sentezleyici ---

def sentez(a, perde, tut, ornekler=None):
    ADIM = 256 if tut < 2 * HIZ else 512
    z = zarf(tut, sure(a["a"]), sure(a["d"]), a["s"] / 100, sure(a["r"]))
    n = len(z)
    t = np.arange(n, dtype=np.float32) / HIZ
    lfo = np.sin(2 * np.pi * a["lhz"] / 10 * t) * (a["lm"] / 100) if a["lh"] != "Kapalı" else None
    yarim = None  # perdenin zamanla değişimi
    if a["lh"] == "Perde":
        yarim = lfo * 2
    if a["kay"]:
        yarim = (0 if yarim is None else yarim) + a["kay"] * np.exp(-t / max(sure(a["kays"]) / 4, 0.002))
    kare = np.arange(0, n + ADIM, ADIM)
    f_zarf = zarf(tut, sure(a["fa"]), sure(a["fd"]), a["fs"] / 100, sure(a["r"]))
    kes = a["kesim"] + a["fm"] * f_zarf[np.minimum(kare, n - 1)] + (perde - 60) / 12 * 10 * a["izle"] / 100
    if a["lh"] == "Kesim":
        kes = kes + lfo[np.minimum(kare, n - 1)] * 40
    kesim = siklik(np.clip(kes, 0, 100))
    if np.ptp(kesim) < 1e-3 * kesim[0]:
        kesim = kesim[:1]
    rez = a["rez"] / 100 * 0.95
    c = np.zeros((2, n), np.float32)
    birlik = int(a["birlik"])
    yer = np.linspace(-1, 1, birlik) if birlik > 1 else np.zeros(1)
    evreler = np.random.default_rng(3).random((3, 7))
    for o in (1, 2, 3):
        duz = a[f"o{o}duz"] / 100
        if not duz:
            continue
        f0 = hz(perde + 12 * a[f"o{o}okt"] + a[f"o{o}yarim"] + a[f"o{o}ince"] / 100)
        en_tiz = f0 * (2 ** (max(0, float(yarim.max())) / 12) if yarim is not None else 1) * 1.02
        k = np.arange(1, max(1, min(512, int(19000 / en_tiz))) + 1)
        genlik = ses.harmonikler(a[f"o{o}"], len(k)) * np.abs(ses.suzgec_yanit(a["suz"], k * f0, kesim[:, None], rez))
        for b in range(birlik):
            f = f0 * 2 ** (yer[b] * a["acik"] / 100 / 12)
            f = f if yarim is None else f * 2 ** (yarim / 12)
            x = ses.tonlu(genlik, f, n, evreler[o - 1, b] if birlik > 1 or o > 1 else 0.0, ADIM)
            g = ses.yay(duz / birlik ** 0.5, yer[b] * a["gen"] / 100)
            c[0] += x * g[0]
            c[1] += x * g[1]
    if a["gur"]:
        W = ADIM * 4
        y = np.abs(ses.suzgec_yanit(a["suz"], np.fft.rfftfreq(W, 1 / HIZ), kesim[:, None], rez)).astype(np.float32)
        c += ses.kare_suz(gurultu(n), y, ADIM) * (a["gur"] / 100)
    if a["lh"] == "Düzey":
        z = z * (1 - a["lm"] / 100 * 0.5 + lfo * 0.5)
    return c * z * 0.4


# --- öbür çalgılar ---

def fm(a, perde, tut, ornekler=None):
    z = zarf(tut, sure(a["a"]), sure(a["d"]), a["s"] / 100, sure(a["r"]))
    n, f0 = len(z), hz(perde)
    t = np.arange(n) / HIZ
    c = np.zeros((2, n), np.float32)
    tiz = min(1, 2500 / f0) ** 0.5  # tiz notalarda parlaklık azalsın, yoksa katlanır
    for yon, ince in ((0, -1), (1, 1)):
        f = f0 * 2 ** (ince * a["acik"] / 100 * 0.12 / 12)
        for oran, ind, son, k in ((a["oran"] / 10, a["ind"], a["inds"], 1 - a["kar"] / 100), (a["oran2"] / 10, a["ind2"], a["ind2s"], a["kar"] / 100)):
            i = (ind / 100) ** 1.5 * 9 * tiz * np.exp(-t * 4 / max(sure(son), 0.01))
            if f * oran > 16000:
                i = 0
            c[yon] += (np.sin(2 * np.pi * f * t + i * np.sin(2 * np.pi * f * oran * t)) * k).astype(np.float32)
    return c * z * 0.45


def _modlar(sik, sonme, genlik, n, evre=0.0):
    """Her biri kendi hızında sönen sinüslerin toplamı. sik Hz, sonme 1/sn. Parçalara bölünüp matris çarpımıyla hesaplanır."""
    H = 128
    s = (-np.asarray(sonme, float) + 2j * np.pi * np.asarray(sik)) / HIZ
    sol = genlik * np.exp(1j * evre) * np.exp(s * H * np.arange(n // H + 1)[:, None])
    sag = np.exp(s[:, None] * np.arange(H))
    x = sol.real.astype(np.float32) @ sag.imag.astype(np.float32) + sol.imag.astype(np.float32) @ sag.real.astype(np.float32)
    return x.ravel()[:n]


# telli çalgı gövdesinin titreşimleri: Hz (gitar boyunda), keskinlik, güç
_GOVDE = np.float32([(102, 14, 0.9), (205, 18, 1.2), (252, 20, 0.7), (392, 22, 0.7), (447, 24, 0.5), (563, 25, 0.6), (724, 25, 0.5), (951, 22, 0.5), (1260, 20, 0.45),
                     (1710, 15, 0.4), (2320, 12, 0.4), (3150, 8, 0.4)])


def _govde_yanit(f, g, boy):
    """Gövdenin f sıklıklarını ne kadar güçlendirdiği."""
    w = np.asarray(f)[..., None] / (_GOVDE[:, 0] * boy)
    i = 1j * w / _GOVDE[:, 1]
    y = np.abs((i / (1 - w * w + i) * _GOVDE[:, 2]).sum(-1))
    return 1 - 0.55 * g + 1.9 * g * y


@lru_cache(48)
def _tel(f, n, sonum, parlak, yer, tohum, sert=1.0, govde=0.0, boy=1.0):
    """Çekilen tek tel. Üst sesler telin sertliğiyle hafifçe tizleşir, tizler çabuk söner; tel iki yönde titrediği için önce hızlı sonra yavaş söner.
    sert: vuruşun tizleri, 0-1. Dönen dizi saklanır, değiştirilmez."""
    par = parlak / 100
    k = np.arange(1, max(1, min(90, int(15500 / f))) + 1)
    sik = f * k * np.sqrt(1 + 5e-5 * (f / 130) ** 0.9 * k * k)
    k, sik = k[sik < 18000], sik[sik < 18000]
    e = np.random.default_rng(tohum)
    g = np.abs(np.sin(np.pi * k * yer / 100)) / k ** (0.95 - 0.5 * par) * np.exp(-sik / (900 + 11000 * par ** 1.5 * sert)) * e.uniform(0.8, 1.2, len(k))
    if govde:
        g = g * _govde_yanit(sik, govde, boy)
    sure60 = 0.25 + 9 * (sonum / 100) ** 2 * (220 / f) ** 0.4
    sonme = 6.9 / sure60 + 6.9 / (0.12 + 2.2 * par ** 2) * (sik / 3000) ** 1.3
    evre = e.uniform(-0.35, 0.35, len(k))
    x = _modlar(np.concatenate([sik, sik * 1.00035 + 0.11]), np.concatenate([sonme * 1.7, sonme * 0.6]), np.concatenate([g, g * 0.45]), n, np.concatenate([evre, evre + 0.4]))
    return x * np.float32(0.78 / max(float(np.abs(x[:4000]).max()), 1e-6))


def _vurma(n, tirnak, govde, boy, merkez=2800):
    """Tırnağın ya da tezenenin tele değmesi ve gövdenin tok sesi."""
    m = min(n, 7000)
    c = _modlar(_GOVDE[:, 0] * boy, 22 + _GOVDE[:, 0] * boy * 0.06, _GOVDE[:, 2] * 0.05 * govde, m)
    if tirnak:
        j = min(m, 900)
        c[:j] += bantla(gurultu(900, 17)[:j] * np.exp(-np.arange(j) / 110), lambda q: ses.suzgec_yanit("Bant geçiren", q, merkez, 0.2)) * tirnak * 0.45
    return c


def tel(a, perde, tut, ornekler=None):
    n = tut + max(int(sure(a["r"]) * HIZ), 400)
    g, boy, f = a["govde"] / 100, 100 / a["gboy"], hz(perde)

    def bir(f, tohum):
        return _tel(f, n, a["sonum"], a["parlak"], a["yer"], tohum, 1.0, g, boy)
    if a["cift"]:
        x, y = bir(f, 5), bir(f * 2 ** (0.07 * a["cift"] / 100), 9)
        d = min(150, n // 4)  # ikinci tele biraz sonra değer
        y = np.concatenate([np.zeros(d, np.float32), y[:n - d]])
        c = np.stack([x + 0.6 * y, 0.6 * x + y]) * 0.7
    else:
        c = ses.ikili(bir(f, 5)).copy()
    v = _vurma(n, a["tirnak"] / 100, g, boy)
    c[:, :len(v)] += v
    return (c * _birakis(n, tut) * 0.75).astype(np.float32)


def _birakis(n, tut):
    z = np.ones(n, np.float32)
    z[tut:] = np.exp(-5 * np.linspace(0, 1, n - tut)) * np.linspace(1, 0, n - tut)
    z[:32] = np.linspace(0, 1, 32)
    return z


def baglama(a, perde, tut, ornekler=None, vurus=1):
    """Üç tel grubu. Nota, düzene göre en yakın telde basılır; vuruş öbür telleri de boş olarak hafifçe öttürür. vurus: beste.VURUSLAR."""
    r = max(int(sure(a["r"]) * HIZ), 400)
    if vurus == 4:  # tarama: kısa vuruşlar bir aşağı bir yukarı
        ara = int(HIZ / a["tara"])
        iki = [baglama(a, perde, ara * 3, None, y) for y in (1, 2)]
        c = np.zeros((2, tut + r), np.float32)
        z = np.exp(-np.arange(iki[0].shape[1], dtype=np.float32) / ara / 1.2)
        for i, t in enumerate(range(0, max(tut - ara // 2, 1), ara)):
            x = (iki[i % 2] * z)[:, :c.shape[1] - t] * (0.8 if i else 1)
            c[:, t:t + x.shape[1]] += x
        return c * _birakis(c.shape[1], tut)
    n, govde = tut + r, a["govde"] / 100
    c = np.zeros((2, n), np.float32)
    duzen = DUZENLER[a["duzen"]]
    acik = [62 + a["akort"] + x for x in duzen]  # alt, orta, üst grubun boş telleri
    basilan = min((i for i in range(3) if acik[i] <= perde + 0.5), key=lambda i: perde - acik[i], default=int(np.argmin(acik)))
    sert = {3: 0.12, 5: 0.35}.get(vurus, 0.5 + a["sert"] / 100)
    yer = a["yer"] + (12 if vurus == 5 else 0)
    teller = [(0.0, 1.0, 5), (0.07 * a["cift"] / 100, 0.75, 9)]
    if a["bam"]:
        teller.append((-12.0, a["bam"] / 100, 13))
    if vurus == 2:
        teller = teller[::-1]
    for i, (ince, g, tohum) in enumerate(teller):  # tezene tellere sırayla değer
        d = 0 if vurus in (3, 5) else min(int(i * (0.0045 if vurus == 1 else 0.003) * HIZ), n // 4)
        x = _tel(hz(perde + ince), n - d, a["sonum"], a["parlak"], yer, tohum, sert, govde, 1.45) * g
        yon = ((i + 0.5) / len(teller) - 0.5) * 0.5
        c[0, d:] += x * (1 - yon)
        c[1, d:] += x * (1 + yon)
    dem = a["dem"] / 100 * (0 if vurus in (3, 5) else 1 if vurus == 1 else 0.6)
    if dem:
        for j, i in enumerate(k for k in range(3) if k != basilan):
            d = min(int((0.011 + 0.008 * j) * HIZ), n // 4)
            c[:, d:] += _tel(hz(acik[i]), n - d, a["sonum"], a["parlak"] * 0.8, yer, 21 + i, sert, govde, 1.45) * dem * 0.45
    v = _vurma(n, a["sert"] / 100 if vurus in (1, 2) else 0, govde * (1 if vurus in (1, 2) else 0.4), 1.45, 2600 if vurus == 1 else 3400)
    c[:, :len(v)] += v
    return c * _birakis(n, tut) * {3: 0.24, 5: 0.32}.get(vurus, 0.5)


@lru_cache(64)
def _salin(n, tohum):
    """-1 ile 1 arasında yavaş, düzensiz salınım (saniyede birkaç kez)."""
    e = np.random.default_rng(tohum)
    x = np.interp(np.arange(n), np.arange(n // 7000 + 3) * 7000 + e.uniform(-1500, 1500, n // 7000 + 3), e.uniform(-1, 1, n // 7000 + 3)).astype(np.float32)
    x.flags.writeable = False
    return x


def ney(a, perde, tut, ornekler=None, vurus=0, fark=0.0, kay=0):
    """Üflenen kamış: az harmonik, nefes sesi, geç başlayan titreme. Önceki notaya bağlıysa yeniden üflenmez, perde oradan kayar."""
    bagli = vurus == 3 or bool(fark) and a["bag"] == "Evet"
    z = zarf(tut, 0.012 if bagli else sure(a["a"]), 0.4, 0.92, sure(a["r"]))
    n, KARE = len(z), 256
    t = np.arange(n, dtype=np.float32) / HIZ
    boy = NEYLER[a["boy"]]
    f0 = hz(perde)
    nefes = a["nefes"] / 100
    vib = np.sin(2 * np.pi * a["vibhz"] / 10 * t + 0.6 * np.sin(2 * np.pi * 0.7 * t)) * np.clip((t - a["vibgec"] / 50) / 0.5, 0, 1)
    yarim = vib * a["vib"] / 100 * 0.45 + 0.06 * _salin(n, 3)
    if fark:  # parmak bir perdeden öbürüne geçer
        m = max(kay, 1500 if bagli else 1)
        yarim = yarim + fark * (0.5 + 0.5 * np.cos(np.pi * np.minimum(np.arange(n) / m, 1)))
    if not bagli:  # nefes tutunurken perde biraz alttan gelir
        yarim = yarim - a["tutun"] / 100 * 0.7 * np.exp(-t / 0.05)
    yarim[tut:] -= a["dus"] / 100 * np.linspace(0, 1.5, n - tut)
    uzak = np.clip((perde - (69 - boy)) / 12, -1.2, 2.5)  # dügâhına göre: alttaki dem sesleri nefesli, üsttekiler parlak ve yalın
    k = np.arange(1, max(2, min(24, int(15000 / f0))) + 1)
    koyu = 1.15 + 0.045 * boy - 0.9 * nefes + 0.25 * max(uzak, 0)
    genlik = k ** -koyu * np.exp(-k * f0 / (2600 + 3800 * nefes - 90 * boy))
    genlik[0] *= 1 - 0.55 * max(-uzak, 0) * (0.4 + 0.6 * nefes)
    genlik[1] *= 1 + 0.6 * max(-uzak, 0)
    genlik *= 0.8 / np.sqrt((genlik ** 2).sum())
    kare = np.minimum(np.arange(0, n + KARE, KARE), n - 1)
    ac = np.exp(-(k - 1) * 0.35 * (1 - np.clip(z[kare], 0, 1))[:, None])  # az nefeste üst sesler susar
    oynak = np.stack([_salin(n, 60 + j)[kare] for j in k], 1) * np.minimum(0.12 * k, 0.45)  # üst sesler ayrı ayrı kabarıp söner
    x = ses.tonlu(genlik * ac * (1 + 0.12 * vib[kare, None] * (k > 1) + oynak), f0 * 2 ** (yarim / 12), n, 0.0, KARE)
    x *= 1 + vib * a["vib"] / 100 * 0.18 + 0.1 * _salin(n, 5)  # hiçbir nefes dümdüz değildir
    hava = gurultu(n, 41)
    y = bantla(hava, lambda q: ses.suzgec_yanit("Bant geçiren", q, f0 * 2, 0.35) + 0.5 * ses.suzgec_yanit("Bant geçiren", q, 3200 - 60 * boy, 0.05))
    guc = np.full(n, a["hava"] / 100 * (0.35 + 0.35 * max(-uzak, 0)), np.float32)
    if not bagli:
        guc += a["tutun"] / 100 * 0.9 * np.exp(-t / 0.045)
    guc = guc * (0.75 + 0.5 * np.abs(np.sin(np.pi * np.cumsum(f0 * 2 ** (yarim / 12)) / HIZ)))  # hava, sesin titreşimiyle birlikte geçer
    x = (x + y * guc) * z
    return ses.ikili(x * 0.42)


def piyano(a, perde, tut, ornekler=None):
    n = tut + max(int(sure(a["r"]) * HIZ), 800)
    f0, par = hz(perde), a["parlak"] / 100
    son = 10 * (a["sonum"] / 100) * 2 ** (-(perde - 48) / 18)  # tiz teller çabuk söner
    n_ses = min(n, int(max(son, 0.4) * HIZ * 1.3))
    t = np.arange(n_ses, dtype=np.float32) / HIZ
    uyumsuz = 0.00025 * 2 ** ((perde - 48) / 14)
    c = np.zeros((2, n), np.float32)
    e = np.random.default_rng(int(perde))
    for k in range(1, 29):
        f = f0 * k * (1 + uyumsuz * k * k) ** 0.5
        if f > 15000:
            break
        g = np.exp(-(k - 1) * (0.62 - 0.42 * par) * (0.7 + perde / 180)) * (0.35 if k % 8 == 0 else 1)
        if g < 0.0015:
            break
        s = (np.exp(-t * (2.2 + 0.5 * k) / son) * 0.75 + np.exp(-t * (9 + 3 * k) / son) * 0.45) * g
        ev, dt = e.random(2) * 6.28, 0.0004 + 0.0009 * a["acik"] / 100
        for yon, isaret in ((0, 1), (1, -1)):
            c[yon, :n_ses] += np.sin(np.float32(2 * np.pi * f * (1 + isaret * dt * 0.5)) * t + ev[yon] * a["acik"] / 100) * s
    m = min(n, 3000)
    c[:, :m] += _bant(gurultu(3000, 21), 250, 2500 + 3000 * par)[:m] * np.exp(-np.arange(m) / 420) * a["cekic"] / 100 * 1.2
    z = np.ones(n, np.float32)
    z[tut:] = np.exp(-5 * np.linspace(0, 1, n - tut)) * np.linspace(1, 0, n - tut)
    z[:40] = np.linspace(0, 1, 40)
    return c * z * 0.33


def org(a, perde, tut, ornekler=None):
    z = zarf(tut, 0.004, 0.001, 1, 0.03)
    n = len(z)
    t = np.arange(n) / HIZ
    f0, d = hz(perde), a["don"] / 100
    don = np.sin(2 * np.pi * a["donhz"] / 10 * t)
    c = np.zeros((2, n), np.float32)
    for i, o in enumerate((0.5, 1.5, 1, 2, 3, 4, 5, 6, 8)):
        g = a[f"c{i}"] / 8
        if g and f0 * o < 16000:
            for yon, isaret in ((0, 1), (1, -1)):  # uzaklaşıp yaklaşan hoparlör: perde ve düzey birlikte oynar
                c[yon] += (np.sin(2 * np.pi * f0 * o * t + isaret * don * d * 0.35 * o) * g * (1 + 0.3 * d * isaret * don)).astype(np.float32)
    c[:, :600] += gurultu(600, 31)[:min(600, n)] * np.exp(-np.arange(min(600, n)) / 90) * a["tik"] / 100 * 1.5
    return c * z * 0.2


def ornek(a, perde, tut, ornekler=None):
    x = (ornekler or {}).get(a.get("ses"))
    if x is None:
        return np.zeros((2, 64), np.float32)
    m = x.shape[1]
    bas, son = int(m * a["bas"] / 100), int(m * a["son"] / 100)
    x = x[:, min(bas, m - 1):max(son, min(bas, m - 1) + 1)]
    if a["ters"] == "Evet":
        x = x[:, ::-1]
    oran = 2 ** ((perde - a["temel"] + a["perde"] + a["ince"] / 100) / 12)
    boy = int((x.shape[1] - 1) / oran) + 1
    if a["don"] == "Evet":
        n = tut + max(int(sure(a["r"]) * HIZ), 220)
        kat = int(np.ceil(n / max(boy, 1))) + 1
        x = np.tile(x, kat) if kat < 20000 else x
        boy = n
    elif a["tam"] == "Hayır":  # vurmalı kayıtlar sonuna kadar çalar
        tut = max(boy - max(int(sure(a["r"]) * HIZ), 220), 1)
    z = zarf(tut, sure(a["a"]), sure(a["d"]), a["s"] / 100, sure(a["r"]))
    n = min(len(z), boy)
    if a["a"] == 0:
        z[:24] = np.maximum(z[:24], np.linspace(0.5, 1, 24)[:len(z[:24])])
    if n == boy:  # kayıt zarf bitmeden biterse çıtlamasın
        z[max(0, n - 64):n] *= np.linspace(1, 0, min(64, n))
    return ses.hizlandir(x, oran, n) * z[:n]


def kayit(a, perde, tut, ornekler=None, secili=None):
    x, b = (ornekler or {}).get(a.get("ses")), a.get("bolge")
    if x is None or not b:
        return np.zeros((2, 64), np.float32)
    return _kayittan(a, x, b, perde, tut, secili)


def _kayittan(a, x, b, perde, tut, secili):
    secili = kayitli.sec(b, perde + a["perde"]) if secili is None else secili
    c = kayitli.cal(x, b, secili, perde + a["perde"], tut, a["ince"] / 100, a["birak"] / 100)
    if a["parlak"] < 100:
        c = bantla(c, lambda f: ses.suzgec_yanit("Alçak geçiren", f, 400 * 45 ** (a["parlak"] / 100), 0, 1))
    if a["a"]:
        m = min(max(int(sure(a["a"]) * HIZ), 24), c.shape[1])
        c[:, :m] *= np.linspace(0, 1, m, dtype=np.float32) ** 2
    return c


def gercek_calgi(a, perde, tut, ornekler=None, secili=None):
    x, b = gercek.al(a["calgi"]), gercek.bolgeler(a["calgi"])
    if x is None:
        return uret(*hazir(gercek.YEDEK[a["calgi"]]), perde + a["perde"], tut)
    return _kayittan(a, x, b, perde, tut, secili)


def vurma(a, perde, tut, ornekler=None, secili=None):
    """Gerçek vurmalı çalgı; tuşa bakmadan sonuna kadar çalar."""
    c = gercek_calgi({**a, "ince": 0, "a": 0, "birak": 100}, perde, 10 * HIZ, None, secili)
    if a["sonum"] < 100:
        n = max(int(c.shape[1] * a["sonum"] / 100), 64)
        c = c[:, :n] * np.linspace(1, 0, n, dtype=np.float32)
    return c


def kit(a, perde, tut, ornekler=None, secili=None):
    """Her perdede ayrı bir çalgı; sesler tuşa bakmadan sonuna kadar çalar."""
    p = ped(a, perde)
    if not p:
        return np.zeros((2, 64), np.float32)
    x = uret(p["tur"], p["ayar"], 60 + p["perde"], (10 if p["tur"] == "kayit" else 0.5) * HIZ, ornekler, katman=secili)
    return x * ses.yay((p["duzey"] / 100) ** 2, p["pan"] / 100)[:, None]


URETICI = {"davul": davul, "sentez": sentez, "fm": fm, "tel": tel, "baglama": baglama, "ney": ney, "piyano": piyano, "org": org, "ornek": ornek, "kayit": kayit, "kit": kit, "gercek": gercek_calgi, "vurma": vurma, **derin.URETICI, "eklenti": lambda *a: np.zeros((2, 64), np.float32)}  # eklentinin sesi motorda, canlı üretilir


def uret(tur, ayar, perde, tut, ornekler=None, bicem=(), katman=None):
    """bicem: (vuruş, önceki notanın perde farkı, kayma süresi (örnek)); beste.desen_olaylari verir. katman: katman()'ın seçtikleri."""
    vurus, fark, kay = bicem or (0, 0, 0)
    ek = {"baglama": (vurus or 1,), "ney": (vurus, fark, kay), "kayit": (katman,), "gercek": (katman,), "vurma": (katman,), "kit": (katman,)}.get(tur, ())
    x = URETICI[tur]({**varsayilan(tur), **ayar}, perde, max(int(tut), 64), ornekler, *ek)
    if fark and kay and tur != "ney":
        x = kaydir(x, fark, kay)
    return np.ascontiguousarray(x, np.float32)


def kaydir(x, fark, kay):
    """Sesi `fark` yarım ses öteden başlatıp `kay` örnekte kendi perdesine getirir."""
    n = x.shape[1]
    s = 0.5 + 0.5 * np.cos(np.pi * np.minimum(np.arange(n) / kay, 1))
    t = np.cumsum(2 ** (fark * s / 12)) - 1
    return ses.yerden(x, t[t < n - 1])


# --- hazır sesler: ad -> (tür, ayarlar) ---

def _d(tur, **a):
    return "davul", {"tur": tur, **a}


def _s(**a):
    return "sentez", a


def _v(calgi, **a):
    return "vurma", {"calgi": calgi, **a}


def _k(*pedler, **a):
    """Kit: (ad, tür, ayarlar[, kesme grubu]) ya da hazır davulun adı."""
    l = []
    for p in pedler:
        ad, (tur, ayar), grup = p if type(p) is tuple else (p, _d(p), 0)
        l.append({**PED, "ad": ad, "tur": tur, "ayar": {**varsayilan(tur), **ayar}, "grup": grup})
    return "kit", {"pedler": l + [{**PED, "ayar": {}} for _ in range(PEDLER - len(l))]}


HAZIR = {
    "Kit": {"Stüdyo kiti": _k("Kick", "Kenar", "Trampet", "Alkış", ("Kapalı zil", _d("Kapalı zil"), 1), ("Açık zil", _d("Açık zil"), 1), ("Alt tom", _d("Tom", perde=-5), 0), ("Orta tom", _d("Tom"), 0),
                              ("Üst tom", _d("Tom", perde=5), 0), ("Ride", _d("Zil (ride)"), 0), "Çarpma zili", "Marakas", "Çıngırak"),
            "Elektronik kit": _k(("Derin kick", _d("Kick", perde=-5, sonum=190, vurus=30, surus=35), 0), ("Sert kick", _d("Kick", perde=2, sonum=70, vurus=95, surus=55), 0),
                                 ("Kısa trampet", _d("Trampet", perde=3, sonum=55, parlak=80), 0), "Alkış", ("Kısa zil", _d("Kapalı zil", sonum=60, parlak=80), 1), ("Açık zil", _d("Açık zil", sonum=70), 1),
                                 "Kenar", "Çıngırak", ("Pes tom", _d("Tom", perde=-9, sonum=150), 0), ("Tiz tom", _d("Tom", perde=4, sonum=130), 0), "Marakas", "Çarpma zili"),
            "Yöresel kit": _k("Darbuka düm", "Darbuka tek", "Def", ("Tiz tek", _d("Darbuka tek", perde=4), 0), ("Kısa düm", _d("Darbuka düm", sonum=60), 0), ("Pes düm", _d("Darbuka düm", perde=-5, sonum=140), 0),
                              ("Kısa def", _d("Def", sonum=50), 0), "Alkış", "Marakas", "Çıngırak"),
            "Gerçek kit": _k(("Bas davul", _v("Bas davul"), 0), ("Kenar", _v("Trampet kenarı"), 0), ("Trampet", _v("Telli trampet"), 0), ("Telsiz trampet", _v("Telsiz trampet"), 0),
                             ("Kapalı hi-hat", _v("Kapalı hi-hat"), 1), ("Açık hi-hat", _v("Açık hi-hat"), 1), ("Pes tom", _v("Pes tom"), 0), ("Orta tom", _v("Pes tom", perde=4), 0),
                             ("Tiz tom", _v("Tiz tom"), 0), ("Ride", _v("Çubukla zil"), 0), ("Zil çanı", _v("Zil çanı"), 0), ("Asma zil", _v("Asma zil"), 0), ("Tef", _v("Tef"), 0),
                             ("Tef sallama", _v("Tef sallama"), 0)),
            "Gerçek yöresel kit": _k(("Düm", _v("Gerçek düm"), 0), ("Tek", _v("Gerçek tek"), 0), ("Ke", _v("Gerçek ke"), 0), ("Kapalı", _v("Kapalı darbuka"), 0), ("Def", _v("Gerçek def"), 0),
                                     ("Küçük def", _v("Küçük def"), 0), ("Kısık def", _v("Kısık def"), 0), ("Tef", _v("Tef"), 0), ("Tef sallama", _v("Tef sallama"), 0), ("Parmak zili", _v("Parmak zili"), 0),
                                     ("Davul", _v("Orkestra davulu"), 0))},
    **{grup: {ad: ("gercek", {"calgi": ad}) for ad in l} for grup, l in gercek.GRUPLAR.items()},
    "Gerçek davullar": {ad: _v(ad) for ad in gercek.DAVULLAR},
    "Davul": {"Kick": _d("Kick"), "Derin kick": _d("Kick", perde=-5, sonum=190, vurus=30, surus=35), "Sert kick": _d("Kick", perde=2, sonum=70, vurus=95, surus=55),
              "Trampet": _d("Trampet"), "Kısa trampet": _d("Trampet", perde=3, sonum=55, parlak=80), "Alkış": _d("Alkış"), "Kapalı zil": _d("Kapalı zil"),
              "Açık zil": _d("Açık zil"), "Tom": _d("Tom"), "Kenar": _d("Kenar"), "Çıngırak": _d("Çıngırak"), "Ride": _d("Zil (ride)"),
              "Çarpma zili": _d("Çarpma zili"), "Marakas": _d("Marakas")},
    "Yöresel": {"Darbuka düm": _d("Darbuka düm"), "Darbuka tek": _d("Darbuka tek"), "Def": _d("Def"),
                "Bağlama": ("baglama", {}), "Cura": ("baglama", {"akort": 12, "parlak": 88, "govde": 15, "sonum": 40, "bam": 20}),
                "Divan sazı": ("baglama", {"akort": -7, "parlak": 60, "govde": 60, "sonum": 58, "dem": 45, "duzen": "Bozuk düzen (La Re Sol)"}),
                "Şelpe bağlama": ("baglama", {"sert": 10, "parlak": 60, "yer": 24, "dem": 15}),
                "Kopuz": ("tel", {"sonum": 38, "parlak": 45, "yer": 18, "cift": 35, "govde": 75, "r": 28}),
                "Ut": ("tel", {"sonum": 32, "parlak": 35, "yer": 25, "cift": 60, "govde": 90, "gboy": 110, "tirnak": 45, "r": 25}),
                "Ney": ("ney", {}), "Kız neyi": ("ney", {"boy": "Kız", "nefes": 60, "vib": 45}), "Şah neyi": ("ney", {"boy": "Şah", "nefes": 40, "hava": 50, "a": 30}),
                "Nefesli ney": ("ney", {"boy": "Davud", "nefes": 30, "hava": 80, "tutun": 70, "vib": 50, "a": 34, "r": 36})},
    "Bas": {"Alt bas": _s(o1="Sinüs", o1okt=-2, o2="Üçgen", o2okt=-2, o2ince=0, o2duz=30, a=4, d=60, s=80, r=22, kesim=45, fm=0),
            "Testere bas": _s(o1okt=-2, o2okt=-2, o3="Kare", o3okt=-3, o3duz=50, a=3, d=45, s=55, r=18, kesim=42, rez=25, fm=25, fd=34, fs=10),
            "Asit bas": _s(o1okt=-1, o2duz=0, a=2, d=42, s=40, r=12, kesim=32, rez=78, fm=38, fd=32, fs=0),
            "808 bas": _s(o1="Sinüs", o1okt=-2, o2duz=0, a=3, d=68, s=0, r=35, kesim=60, fm=0, kay=14, kays=16),
            "Parmak bas": ("tel", {"sonum": 42, "parlak": 25, "yer": 22, "govde": 60, "r": 22})},
    "Solo": {"Süper testere": _s(birlik=7, acik=22, gen=90, o2okt=1, o2duz=35, a=5, d=50, s=80, r=34, kesim=88, fm=0),
             "Kare solo": _s(o1="Kare", o2="Kare", o2ince=7, a=5, d=45, s=70, r=22, kesim=72, lh="Perde", lhz=55, lm=6),
             "Yumuşak solo": _s(o1="Üçgen", o2="Sinüs", o2okt=1, o2duz=30, a=10, d=50, s=80, r=30, kesim=70, lh="Perde", lhz=50, lm=6),
             "Kısa vuruş": _s(birlik=5, acik=18, gen=80, a=2, d=30, s=0, r=25, kesim=60, rez=20, fm=30, fd=28, fs=0)},
    "Akor ve zemin": {"Sıcak zemin": _s(birlik=5, acik=16, gen=100, o2okt=-1, a=48, d=60, s=85, r=62, kesim=55, fm=8, fa=45, fd=60, fs=70),
                      "Cam zemin": _s(o1="Üçgen", o2="Sinüs", o2okt=1, o2duz=50, o3="Sinüs", o3okt=2, o3duz=20, birlik=5, acik=12, gen=100, a=44, d=60, s=80, r=64, kesim=80),
                      "Yaylılar": _s(birlik=7, acik=14, gen=80, a=34, d=60, s=90, r=48, kesim=68, fm=6, lh="Perde", lhz=48, lm=4),
                      "Üflemeliler": _s(birlik=3, acik=10, gen=50, a=16, d=45, s=75, r=26, kesim=48, rez=12, fm=28, fa=22, fd=45, fs=55)},
    "Tuşlu": {"Piyano": ("piyano", {}), "Yumuşak piyano": ("piyano", {"parlak": 18, "cekic": 15, "acik": 30}), "Elektrikli piyano": ("fm", {}),
              "Çan": ("fm", {"oran": 35, "ind": 55, "inds": 62, "oran2": 70, "ind2": 30, "ind2s": 45, "kar": 30, "d": 80, "r": 60}),
              "FM bas": ("fm", {"oran": 10, "ind": 55, "inds": 32, "oran2": 5, "ind2": 40, "ind2s": 30, "kar": 40, "d": 55, "s": 30, "r": 18}),
              "Org": ("org", {}), "Kilise orgu": ("org", {"c0": 8, "c1": 0, "c2": 8, "c3": 8, "c4": 3, "c5": 7, "c7": 3, "c8": 5, "tik": 0, "don": 5})},
    "Telli": {"Gitar": ("tel", {}), "Çelik telli gitar": ("tel", {"sonum": 66, "parlak": 80, "yer": 12, "govde": 55, "tirnak": 50}), "Arp": ("tel", {"sonum": 80, "parlak": 40, "yer": 35, "govde": 25, "r": 60}),
              "Klavsen": ("tel", {"sonum": 50, "parlak": 100, "yer": 6, "cift": 40, "govde": 10, "r": 20})},
    **derin.HAZIR,
}


def hazir(ad):
    return copy.deepcopy(next(h[ad] for h in HAZIR.values() if ad in h))


def hazir_adi(tur, ayar):
    """Ayarları hiç değişmemiş hazır sesin adı, yoksa boş."""
    return next((ad for h in HAZIR.values() for ad, (t, a) in h.items() if t == tur and {**varsayilan(t), **a} == ayar), "")


# çalgı menüsünde gezerken duyulan kısa örnek: (perde, başlangıç, süre), saniye
_EZGI = ((60, 0, 0.3), (64, 0.24, 0.3), (67, 0.48, 0.9))
_TANIT = {"Davul": ((60, 0, 0.1),), "Bas": ((36, 0, 0.28), (36, 0.32, 0.14), (43, 0.48, 0.6)), "Akor ve zemin": ((48, 0, 1.0), (60, 0, 1.0), (64, 0, 1.0)),
          "Tuşlu": ((60, 0, 0.9), (64, 0.12, 0.8), (67, 0.24, 0.7), (72, 0.36, 0.6)),
          "Yaylı": ((60, 0, 0.6), (62, 0.55, 0.3), (64, 0.8, 1.1)), "Tanecikli": ((60, 0, 1.4), (67, 0, 1.4)),
          "Telli": tuple((p, i * 0.09, 1.3 - i * 0.09) for i, p in enumerate((48, 55, 60, 64, 67, 72)))}
_TANIT.update({"Gerçek yaylılar": _TANIT["Yaylı"], "Gerçek üflemeliler": _TANIT["Yaylı"], "Gerçek org ve çanlar": _TANIT["Tuşlu"]})
_TANIT_TUR = {"davul": _TANIT["Davul"], "vurma": _TANIT["Davul"], "gercek": _TANIT["Telli"], "kit": tuple((60 + p, i * 0.22, 0.1) for i, p in enumerate((0, 4, 2, 5, 0, 2))), "baglama": ((62, 0, 0.3), (65, 0.26, 0.2), (64, 0.42, 0.2), (62, 0.58, 0.8)), "ney": ((69, 0, 0.55), (72, 0.5, 0.35), (71, 0.8, 0.8))}


@lru_cache(80)
def tanit(ad):
    """Hazır sesin bir iki saniyelik örneği. Dönen dizi saklanır, değiştirilmez."""
    return tanit_ses(*hazir(ad), next(g for g, h in HAZIR.items() if ad in h))


def tanit_ses(tur, ayar, grup="", ornekler=None):
    notalar = _TANIT["Bas"] if "bas" in str(ayar.get("calgi")) and tur == "gercek" else tur == "gercek" and _TANIT.get(grup) or _TANIT_TUR.get(tur) or _TANIT.get(grup, _EZGI)
    sesler = [(int(b * HIZ), uret(tur, ayar, p, int(s * HIZ), ornekler)) for p, b, s in notalar]
    n = min(max(b + x.shape[1] for b, x in sesler), int(2.4 * HIZ))
    c = np.zeros((2, n), np.float32)
    for b, x in sesler:
        x = x[:, :n - b]
        c[:, b:b + x.shape[1]] += x
    m = min(n, 6000)
    c[:, n - m:] *= np.linspace(1, 0, m, dtype=np.float32)
    return c * (0.5 / max(float(np.abs(c).max()), 1e-6))
