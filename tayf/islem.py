# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Görüntü işleme. Arayüzden bağımsız; önizleme ve dışa aktarma aynı isle() fonksiyonunu kullanır."""
import base64
import binascii
import copy
import math
import weakref
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np

# (anahtar, etiket, en az, en çok, adım)
ISIK = [
    ("pozlama", "Pozlama", -5, 5, 0.05),
    ("kontrast", "Kontrast", -100, 100, 1),
    ("parlak", "Parlak alanlar", -100, 100, 1),
    ("golge", "Gölgeler", -100, 100, 1),
    ("beyaz", "Beyazlar", -100, 100, 1),
    ("siyah", "Siyahlar", -100, 100, 1),
]
RENK = [
    ("sicaklik", "Sıcaklık", -100, 100, 1),
    ("ton", "Renk tonu", -100, 100, 1),
    ("canlilik", "Canlılık", -100, 100, 1),
    ("doygunluk", "Doygunluk", -100, 100, 1),
]
DETAY = [
    ("doku", "Doku", -100, 100, 1),
    ("netlik", "Netlik", -100, 100, 1),
    ("sis", "Sis giderme", -100, 100, 1),
    ("keskinlik", "Keskinlik", 0, 100, 1),
    ("kes_yari", "Keskinlik genişliği", -100, 100, 1),
    ("kes_maske", "Yalnız kenarlar", 0, 100, 1),
    ("gren_azalt", "Gren azaltma", 0, 100, 1),
    ("renk_gren", "Renk greni azaltma", 0, 100, 1),
    ("cilt", "Cilt yumuşatma", 0, 100, 1),
    ("parilti", "Yumuşak parıltı", 0, 100, 1),
    ("vinyet", "Vinyet", -100, 100, 1),
    ("vinyet_gen", "Vinyet genişliği", -100, 100, 1),
    ("gren", "Film greni", 0, 100, 1),
    ("gren_boy", "Gren boyutu", -100, 100, 1),
]
BAGLI = {"kes_yari": "keskinlik", "kes_maske": "keskinlik", "vinyet_gen": "vinyet", "gren_boy": "gren"}  # öteki 0 iken etkisiz
RENKLER = [("Kırmızı", 0), ("Turuncu", 30), ("Sarı", 60), ("Yeşil", 120),
           ("Camgöbeği", 180), ("Mavi", 240), ("Mor", 270), ("Macenta", 300)]
HSL = {tur: [(f"hsl_{tur}{i}", ad, -100, 100, 1) for i, (ad, _) in enumerate(RENKLER)] for tur in "tdp"}
KALIBRASYON = [("kal_golge", "Gölgenin tonu", -100, 100, 1)] + [k for i, ad in enumerate(("Kırmızı", "Yeşil", "Mavi")) for k in (
    (f"kal_t{i}", f"{ad}: ton", -100, 100, 1), (f"kal_d{i}", f"{ad}: doygunluk", -100, 100, 1))]
BOLGELER = [("golge", "Gölgeler"), ("orta", "Orta tonlar"), ("parlak", "Parlak alanlar"), ("genel", "Genel")]
RENKLENDIRME = [k for b, _ in BOLGELER for k in (
    (f"rb_{b}_t", "Renk", 0, 360, 1), (f"rb_{b}_d", "Miktar", 0, 100, 1), (f"rb_{b}_p", "Parlaklık", -100, 100, 1))
                ] + [("rb_denge", "Denge", -100, 100, 1)]
OBJEKTIF = [
    ("bozulma", "Fıçı düzeltme", -100, 100, 1),
    ("sac_k", "Kırmızı saçılma", -100, 100, 1),
    ("sac_m", "Mavi saçılma", -100, 100, 1),
]
SACAK = [("sacak_mor", "Mor saçak", 0, 100, 1), ("sacak_yesil", "Yeşil saçak", 0, 100, 1)]
LUT = [("lut_guc", "LUT gücü", 0, 100, 1)]
LUT_KLASOR = None  # uygulama açılırken verir
MASKE_AD = {"firca": "Fırça", "dogrusal": "Doğrusal degrade", "dairesel": "Dairesel degrade", "renk": "Renk", "parlaklik": "Parlaklık", "resim": "Resim"}
MASKE_AYAR = [ISIK[0], ISIK[1], ISIK[2], ISIK[3], RENK[0], RENK[3], DETAY[1],
              ("ton_kay", "Rengi kaydır", -180, 180, 1)]  # yalnız maskede
MASKE_TEMEL = len(MASKE_AYAR)  # sonrakiler arayüzde "Daha fazla ayar" altında durur
MASKE_AYAR += [ISIK[4], ISIK[5], RENK[1], RENK[2], DETAY[0], DETAY[2],
               ("keskinlik", "Keskinlik", -100, 100, 1), ("gren_azalt", "Gren azaltma", 0, 100, 1),
               ("bulanik", "Bulanıklık", 0, 100, 1)]  # mercek bulanıklığı; yalnız maskede
MASKE_RENK = [k for k in RENKLENDIRME if k[0][-2:] in ("_t", "_d")]  # maskede tekerler; parlaklığı pozlama, gölge ve parlak verir
NOKTA_RENK = [("ton", "Ton", -180, 180, 1), ("doygunluk", "Doygunluk", -100, 100, 1),  # tek renk ayarı: p["renkler"]'in her biri
              ("parlaklik", "Parlaklık", -100, 100, 1), ("yayilim", "Yayılım", 0, 100, 1)]
NOKTA_COK = 8
BIRLES = ("ekle", "cikar", "kesis")  # maskenin parçası: listede kendinden önceki asıl maskeyi değiştirir
GORUNTULU = ("renk", "parlaklik")    # yeri fotoğrafın kendisine bakılarak bulunan maskeler

KAYDIRICILAR = ISIK + RENK + DETAY + sum(HSL.values(), []) + KALIBRASYON + RENKLENDIRME + OBJEKTIF + SACAK + LUT
DUZ_EGRI = [[0.0, 0.0], [1.0, 1.0]]
TAM_KARE = [0.0, 0.0, 1.0, 1.0]
ISARET = {"yildiz": (0, 5), "bayrak": (-1, 1), "renk_etiketi": (0, 5)}  # bayrak: -1 reddedildi, 1 seçildi; renk: ETIKET_RENK sırası
ETIKET_RENK = [("Kırmızı", "#e5484d"), ("Sarı", "#e8c13a"), ("Yeşil", "#46a758"), ("Mavi", "#3e82f7"), ("Mor", "#9a5cd0")]
KUNYE = (*ISARET, "etiket", "baslik", "not", "kopyalar", "kopya")  # görüntüyü değiştirmez
CEKIM_ISIGI = {"gun": ("Gün ışığı", 5500), "bulut": ("Bulutlu", 6500), "ampul": ("Ampul", 2850)}  # adı, Kelvin; yalnız RAW
KOPYA_COK = 12  # bir fotoğrafın en çok kopyası, aslı dahil
YEREL = ("kirp", "maskeler", "lekeler", "cekim_isigi", *KUNYE)  # yalnız o fotoğrafa ait; kopyalanmaz, hazır ayara girmez
KOPYA = [(ad, [k[0] for k in t]) for ad, t in (("Işık", ISIK), ("Renk", RENK))] + [  # seçerek kopyalamanın kutuları
    ("Ton eğrisi", ["egri"]), ("Renk karışımı (HSL)", [k[0] for t in (*HSL.values(), KALIBRASYON) for k in t] + ["renkler"]),
    ("Renklendirme", [k[0] for k in RENKLENDIRME]), ("Detay ve efekt", [k[0] for k in DETAY]),
    ("Objektif düzeltme", [k[0] for k in OBJEKTIF + SACAK]), ("LUT", ["lut", "lut_guc"]),
    ("Kırpma ve döndürme", ["kirp"]), ("Maskeler", ["maskeler"]), ("Leke düzeltmeleri", ["lekeler"]),
    ("Çekim ışığı (yalnız RAW)", ["cekim_isigi"])]
TUVAL = 1600  # yarıçaplar bu uzun kenara göre tanımlı; fırça maskesi de bu boyda çizilir

HAZIR = {
    "Siyah beyaz": {"doygunluk": -100, "kontrast": 25, "netlik": 15},
    "Sıcak akşam": {"sicaklik": 28, "golge": 20, "canlilik": 15, "rb_parlak_t": 42, "rb_parlak_d": 25},
    "Soğuk sabah": {"sicaklik": -25, "kontrast": 8, "rb_golge_t": 215, "rb_golge_d": 25},
    "Sinematik": {"kontrast": 18, "parlak": -25, "doygunluk": -12, "rb_golge_t": 195, "rb_golge_d": 35,
                  "rb_parlak_t": 35, "rb_parlak_d": 30, "vinyet": -20},
    "Soluk film": {"kontrast": -18, "siyah": 45, "doygunluk": -15, "gren": 25, "rb_golge_t": 160, "rb_golge_d": 12},
    "Canlı manzara": {"canlilik": 40, "sis": 18, "netlik": 18, "golge": 25, "parlak": -30, "hsl_d5": 15},
}

_havuz = ThreadPoolExecutor(6)


def varsayilan():
    p = {k[0]: 0.0 for k in KAYDIRICILAR}
    p["egri"] = {k: copy.deepcopy(DUZ_EGRI) for k in ("rgb", "r", "g", "b")}
    p["kirp"] = {"don": 0, "yatay": False, "dikey": False, "aci": 0.0, "dikey_p": 0.0, "yatay_p": 0.0,
                 "kutu": list(TAM_KARE)}
    p["maskeler"], p["lekeler"] = [], []
    p["renkler"] = []  # yeni_nokta_renk() sözlükleri
    p.update(dict.fromkeys(ISARET, 0))
    p["etiket"], p["baslik"], p["not"] = [], "", ""
    p["lut"] = None  # LUT_KLASOR'deki dosyanın adı
    p["cekim_isigi"] = None  # {"ad": CEKIM_ISIGI anahtarı, "m": 3x3}: matris o dosyanın kamerasına göredir (dosya.isik_matrisi)
    p["kopyalar"], p["kopya"] = [], 0  # [{"ad", "ayar"}], açık olanın sırası; açık olanın güncel ayarı p'nin kendisidir
    return p


# ---------- sanal kopyalar ve geçmiş ----------

def _gorunum(p):
    return copy.deepcopy({k: v for k, v in p.items() if k not in KUNYE})


def kopyalar(p):
    """Bütün kopyalar, açık olanın güncel ayarıyla. Kopya yoksa boş."""
    return [{**k, "ayar": _gorunum(p)} if i == p["kopya"] else k for i, k in enumerate(p["kopyalar"])]


def yeni_kopya(p):
    """Şimdiki hâlin kopyasını ekleyip açar; ilkinde bugünkü hâl "Asıl" olarak kalır. Yer kalmadıysa None."""
    liste = kopyalar(p) or [{"ad": "Asıl", "ayar": _gorunum(p)}]
    if len(liste) >= KOPYA_COK:
        return None
    adlar = {k["ad"] for k in liste}
    ad = next(f"Kopya {n}" for n in range(1, KOPYA_COK + 1) if f"Kopya {n}" not in adlar)
    return {**p, "kopyalar": liste + [{"ad": ad, "ayar": _gorunum(p)}], "kopya": len(liste)}


def kopyaya_gec(p, i):
    liste = kopyalar(p)
    return {**p, **copy.deepcopy(liste[i]["ayar"]), "kopyalar": liste, "kopya": i}


def kopya_sil(p, i):
    """Açık olan silinirse bir öncekine geçer; tek kopya kalınca liste boşalır."""
    if i == p["kopya"]:
        p = kopyaya_gec(p, i - 1 if i else 1)
    liste = kopyalar(p)
    del liste[i]
    return {**p, "kopyalar": liste if len(liste) > 1 else [], "kopya": p["kopya"] - (p["kopya"] > i) if len(liste) > 1 else 0}


def fark_adi(a, b):
    """Geçmişte bir adımın adı: a'dan b'ye ne değişti?"""
    if a["kopyalar"] != b["kopyalar"] or a["kopya"] != b["kopya"]:
        fark = len(b["kopyalar"]) - len(a["kopyalar"])
        if fark < 0:
            return "Kopya silindi"
        ad = b["kopyalar"][b["kopya"]]["ad"] if b["kopyalar"] else ""
        return f"Yeni kopya: {ad}" if fark else f"Açılan: {ad}" if a["kopya"] != b["kopya"] else "Kopyanın adı"
    degisen = [k for k in b if a[k] != b[k]]
    gruplar = [ad for ad, k in KOPYA if set(k) & set(degisen)]
    if not gruplar:
        adlar = {"yildiz": "Yıldız", "bayrak": "Bayrak", "renk_etiketi": "Renk etiketi"}
        return adlar.get(degisen[0], "Künye") if degisen else ""
    if len(gruplar) > 1:
        return "Birkaç ayar: " + ", ".join(gruplar[:2]) + ("..." if len(gruplar) > 2 else "")
    if "cekim_isigi" in degisen and set(degisen) <= {"cekim_isigi", "sicaklik", "ton"}:
        return f"Çekim ışığı: {CEKIM_ISIGI[b['cekim_isigi']['ad']][0] if b['cekim_isigi'] else 'çekildiği gibi'}"
    if len(degisen) == 1:
        k = degisen[0]
        if k in ("maskeler", "lekeler", "renkler"):
            ad, fark = {"maskeler": "Maske", "lekeler": "Leke düzeltmesi", "renkler": "Nokta rengi"}[k], len(b[k]) - len(a[k])
            if k == "maskeler" and fark > 0:
                m = next((m for m in b[k] if m not in a[k]), b[k][-1])
                return f"Maske eklendi: {m.get('ad') or MASKE_AD[m['tur']]}"
            return f"{ad} eklendi" if fark > 0 else f"{ad} silindi" if fark < 0 else f"{ad} değişti"
        tanim = next((t for t in KAYDIRICILAR if t[0] == k), None)
        if tanim:
            on = {"t": "Ton, ", "d": "Doygunluk, ", "p": "Parlaklık, "}[k[4]] if k.startswith("hsl_") else (
                next((f"{ad}, " for bolge, ad in BOLGELER if k.startswith(f"rb_{bolge}_")), ""))
            deger = f"{b[k]:+.2f}" if tanim[4] < 1 else f"{b[k]:+.0f}"
            return f"{on}{tanim[1].lower() if on else tanim[1]} {deger if b[k] else 0}"
    return gruplar[0]


def hafiflet(p, g):
    """Hazır ayarı g oranında (0..1) uygular; renk açısı aynı kalır, yoksa renk değişirdi."""
    y = copy.deepcopy(p)
    if g < 1:
        for k, *_ in KAYDIRICILAR:
            if not (k.startswith("rb_") and k.endswith("_t")):
                y[k] = p[k] * g
        y["egri"] = {k: [[a, a + (b - a) * g] for a, b in e] for k, e in p["egri"].items()}
        for r in y["renkler"]:
            r.update({k: r[k] * g for k in ("ton", "doygunluk", "parlaklik")})
    return y


def yeni_nokta_renk(renk):
    """renk: seçilen yerin kaynaktaki rengi (0..1)."""
    return {"renk": renk, "ton": 0.0, "doygunluk": 0.0, "parlaklik": 0.0, "yayilim": 30.0}


def _nokta_maskeleri(p):
    """Seçilen renkler, hesapta renk maskesi olarak: kaynağın rengine bakar, ışık ayarı değişince seçim kaymaz."""
    y = []
    for r in p["renkler"]:
        if r["ton"] or r["doygunluk"] or r["parlaklik"]:
            m = yeni_maske("renk")
            m.update(renk=r["renk"], tolerans=r["yayilim"] / 100)
            m["ayar"].update(ton_kay=r["ton"], doygunluk=r["doygunluk"], pozlama=r["parlaklik"] / 100 * 1.5)
            y.append(m)
    return y


def yeni_maske(tur, merkez=(0.5, 0.35)):
    """Konumlar kaynak fotoğrafın uzun kenarına bölünmüş koordinatlardır."""
    x, y = merkez
    m = {"tur": tur, "ters": False, "birles": "", "gizli": False, "guc": 1.0, "ayar": {k[0]: 0.0 for k in MASKE_AYAR + MASKE_RENK},
         "egri": None}  # düzse None, değilse p["egri"] gibi
    if tur == "firca":
        m["vuruslar"] = []
    elif tur == "renk":
        m.update(renk=None, tolerans=0.3)
    elif tur == "parlaklik":
        m.update(alt=0.6, ust=1.0, yumusak=0.4)
    elif tur == "resim":
        m.update(ad="", png="")
    elif tur == "dogrusal":
        m.update(a=[x, y - 0.12], b=[x, y + 0.12])
    else:
        m.update(m=[x, y], rx=0.18, ry=0.18, yumusak=0.6)
    return m


def minyatur(w, h, p):
    """Tilt-shift: ortada yatay bir kuşak net kalır, üstü ve altı bulanıklaşır, renkler canlanır. Tek maskenin iki parçası."""
    M, (W, H) = donusum(w, h, p)

    def yer(y):
        x, y, z = np.linalg.inv(M) @ (W / 2, H * y, 1)
        return [float((x / z + 0.5) / max(w, h)), float((y / z + 0.5) / max(w, h))]
    ust, alt = yeni_maske("dogrusal"), yeni_maske("dogrusal")
    ust.update(a=yer(0.1), b=yer(0.45))
    alt.update(a=yer(0.95), b=yer(0.65), birles="ekle")
    ust["ayar"].update(bulanik=60.0, doygunluk=20.0)
    ust["ad"] = "Minyatür"
    return [ust, alt]


# ---------- dosyadan gelen ayarı doğrulama ----------

def _sayi(v, az, cok, yedek=0.0):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        return yedek
    return float(min(max(v, az), cok))


def _nokta(v, yedek=(0.0, 0.0)):
    if not isinstance(v, (list, tuple)) or len(v) != 2:
        return list(yedek)
    return [_sayi(v[0], -5, 5), _sayi(v[1], -5, 5)]


def etiketler(d):
    e = d.get("etiket")
    return list(dict.fromkeys(x.strip()[:40] for x in e if isinstance(x, str) and x.strip()))[:30] if isinstance(e, list) else []


def isaretler(d):
    return {k: int(_sayi(d.get(k), az, cok)) for k, (az, cok) in ISARET.items()}


def yazi(d, k):
    return d[k] if isinstance(d.get(k), str) else ""


def _egri_temizle(egri):
    y = varsayilan()["egri"]
    for k in y:
        n = egri.get(k) if isinstance(egri, dict) else None
        if isinstance(n, list):
            sozluk = {round(_sayi(q[0], 0, 1), 4): _sayi(q[1], 0, 1)
                      for q in n if isinstance(q, list) and len(q) == 2}
            if len(sozluk) >= 2:
                y[k] = [[x, sozluk[x]] for x in sorted(sozluk)]
    return y


def temizle(d):
    """Dosyadan okunan ayarı bilinen anahtar ve aralıklara indirger."""
    p = varsayilan()
    if not isinstance(d, dict):
        return p
    for k, _, az, cok, _ in KAYDIRICILAR:
        p[k] = _sayi(d.get(k), az, cok)
    lut = d.get("lut")
    if isinstance(lut, str) and lut.endswith(".cube") and not set(lut) & set('/\\:'):
        p["lut"] = lut
    isik = d.get("cekim_isigi")
    if isinstance(isik, dict) and isinstance(isik.get("ad"), str) and isik["ad"] in CEKIM_ISIGI:
        m = isik.get("m")
        if isinstance(m, list) and len(m) == 3 and all(isinstance(s, list) and len(s) == 3 for s in m):
            p["cekim_isigi"] = {"ad": isik["ad"], "m": [[_sayi(v, -50, 50) for v in s] for s in m]}
    p["egri"] = _egri_temizle(d.get("egri"))
    renkler = d.get("renkler")
    for r in renkler[:NOKTA_COK] if isinstance(renkler, list) else []:
        if isinstance(r, dict) and isinstance(r.get("renk"), list) and len(r["renk"]) == 3:
            y = yeni_nokta_renk([_sayi(v, 0, 1) for v in r["renk"]])
            p["renkler"].append({**y, **{k: _sayi(r.get(k), az, cok, y[k]) for k, _, az, cok, _ in NOKTA_RENK}})
    k = d.get("kirp")
    if isinstance(k, dict):
        h = p["kirp"]
        h["don"] = int(_sayi(k.get("don"), 0, 3))
        h["yatay"], h["dikey"] = k.get("yatay") is True, k.get("dikey") is True
        h["aci"] = _sayi(k.get("aci"), -45, 45)
        h["dikey_p"], h["yatay_p"] = (_sayi(k.get(a), -100, 100) for a in ("dikey_p", "yatay_p"))
        kutu = k.get("kutu")
        if isinstance(kutu, list) and len(kutu) == 4:
            kutu = [_sayi(v, 0, 1) for v in kutu]
            if kutu[2] - kutu[0] > 0.01 and kutu[3] - kutu[1] > 0.01:
                h["kutu"] = kutu
    maskeler, atla = d.get("maskeler"), True
    for m in maskeler if isinstance(maskeler, list) else []:
        if not isinstance(m, dict):
            continue
        parca = m.get("birles") in BIRLES
        if parca and atla:  # asıl maskesi okunamadı: parça başka maskeye yapışmasın
            continue
        atla = atla or not parca
        if m.get("tur") not in ("firca", "dogrusal", "dairesel", "renk", "parlaklik", "resim"):
            continue
        y = yeni_maske(m["tur"])
        y["ters"], y["gizli"] = m.get("ters") is True, m.get("gizli") is True
        y["birles"], y["guc"] = m["birles"] if parca else "", _sayi(m.get("guc"), 0, 1, 1.0)
        if isinstance(m.get("ad"), str):
            y["ad"] = m["ad"][:40]
        if m["tur"] == "resim":
            y.update(ad=str(m.get("ad"))[:40], png=m.get("png"))
            if not isinstance(y["png"], str) or _maske_resmi(y["png"]) is None:
                continue
            if isinstance(m.get("noktalar"), list):  # tıklanan nesne: sonradan yeni tıklamayla düzeltilebilsin
                y["noktalar"] = [[*_nokta(n[:2]), n[2] is True] for n in m["noktalar"][:200] if isinstance(n, list) and len(n) == 3]
        ayar = m.get("ayar") if isinstance(m.get("ayar"), dict) else {}
        for a, _, az, cok, _ in MASKE_AYAR + MASKE_RENK:
            y["ayar"][a] = _sayi(ayar.get(a), az, cok)
        egri = _egri_temizle(m.get("egri"))
        y["egri"] = None if egri == varsayilan()["egri"] else egri
        if m["tur"] == "firca":
            for v in m.get("vuruslar") if isinstance(m.get("vuruslar"), list) else []:
                if isinstance(v, dict) and isinstance(v.get("n"), list) and v["n"]:
                    y["vuruslar"].append({"n": [_nokta(q) for q in v["n"]],
                                          "r": _sayi(v.get("r"), 0.001, 1, 0.03),
                                          "y": _sayi(v.get("y"), 0, 1, 0.5),
                                          "sil": v.get("sil") is True})
        elif m["tur"] == "renk":
            y["tolerans"] = _sayi(m.get("tolerans"), 0, 1, 0.3)
            if isinstance(m.get("renk"), list) and len(m["renk"]) == 3:
                y["renk"] = [_sayi(v, 0, 1) for v in m["renk"]]
        elif m["tur"] == "parlaklik" or (m["tur"] == "resim" and "alt" in m):  # alt'ı olan resim: derinlik
            y = {"alt": 0.0, "ust": 1.0, "yumusak": 0.2, **y}
            y["alt"], y["ust"], y["yumusak"] = (_sayi(m.get(a), 0, 1, y[a]) for a in ("alt", "ust", "yumusak"))
            y["ust"] = max(y["alt"], y["ust"])
        elif m["tur"] == "resim":
            pass
        elif m["tur"] == "dogrusal":
            y["a"], y["b"] = _nokta(m.get("a"), y["a"]), _nokta(m.get("b"), y["b"])
        else:
            y["m"] = _nokta(m.get("m"), y["m"])
            for a in ("rx", "ry"):
                y[a] = _sayi(m.get(a), 0.005, 5, y[a])
            y["yumusak"] = _sayi(m.get("yumusak"), 0, 1, 0.6)
        p["maskeler"].append(y)
        atla = False
    p.update(isaretler(d))
    p["etiket"] = etiketler(d)
    p["baslik"], p["not"] = yazi(d, "baslik"), yazi(d, "not")
    liste = d.get("kopyalar")
    for k in liste[:KOPYA_COK] if isinstance(liste, list) else []:
        if not isinstance(k, dict) or not isinstance(k.get("ayar"), dict):  # biri bozuksa sıra kayar: hiçbiri alınmaz
            p["kopyalar"] = []
            break
        p["kopyalar"].append({"ad": yazi(k, "ad").strip()[:40] or "Kopya", "ayar": _gorunum(temizle({**k["ayar"], "kopyalar": []}))})
    if len(p["kopyalar"]) < 2:
        p["kopyalar"] = []
    p["kopya"] = int(_sayi(d.get("kopya"), 0, max(0, len(p["kopyalar"]) - 1)))
    lekeler = d.get("lekeler")
    for l in lekeler if isinstance(lekeler, list) else []:
        if isinstance(l, dict) and isinstance(l.get("n"), list) and l["n"]:
            k = l.get("k")
            p["lekeler"].append({"n": [_nokta(q) for q in l["n"]], "r": _sayi(l.get("r"), 0.001, 0.2, 0.012),
                                 "k": _nokta(k) if isinstance(k, list) and len(k) == 2 else None})
    return p


# ---------- geometri ----------

def donusum(w, h, p):
    """Kaynak piksel merkezi -> çıktı piksel merkezi matrisi ve çıktı boyutu."""
    k = p["kirp"]
    A, W, H = np.eye(3), w, h
    for _ in range(k["don"]):
        A = np.array([[0, -1, H], [1, 0, 0], [0, 0, 1.0]]) @ A
        W, H = H, W
    if k["yatay"]:
        A = np.array([[-1, 0, W], [0, 1, 0], [0, 0, 1.0]]) @ A
    if k["dikey"]:
        A = np.array([[1, 0, 0], [0, -1, H], [0, 0, 1.0]]) @ A
    if k["aci"]:
        c, s = math.cos(math.radians(k["aci"])), math.sin(math.radians(k["aci"]))
        z = c + max(W / H, H / W) * abs(s)  # köşelerde boşluk kalmayacak kadar büyüt
        c, s, x, y = c * z, s * z, W / 2, H / 2
        A = np.array([[c, -s, x - c * x + s * y], [s, c, y - s * x - c * y], [0, 0, 1.0]]) @ A
    if k["dikey_p"] or k["yatay_p"]:
        a, b = 0.0035 * k["yatay_p"], 0.0035 * k["dikey_p"]
        z = 1 + abs(a) + abs(b)  # en çok küçülen köşe tam yerinde kalır: kenarda boşluk olmaz
        N = np.diag([2 / W, 2 / H, 1]) @ _kaydir(-W / 2, -H / 2)
        A = np.linalg.inv(N) @ np.array([[z, 0, 0], [0, z, 0], [a, b, 1.0]]) @ N @ A
    x0, y0, x1, y1 = k["kutu"]
    A = _kaydir(-round(x0 * W), -round(y0 * H)) @ A
    boyut = max(1, round((x1 - x0) * W)), max(1, round((y1 - y0) * H))
    return _kaydir(-0.5, -0.5) @ A @ _kaydir(0.5, 0.5), boyut


def tasi(M, x, y):
    """M ile noktayı taşır; perspektifte üçüncü bileşene bölünür."""
    x, y, z = M @ (x, y, 1)
    return x / z, y / z


def tasi_hepsi(M, n):
    """[n, 2] noktaları M ile taşır: (x, y) dizileri."""
    x, y = n[:, 0], n[:, 1]
    z = M[2, 0] * x + M[2, 1] * y + M[2, 2]
    return (M[0, 0] * x + M[0, 1] * y + M[0, 2]) / z, (M[1, 0] * x + M[1, 1] * y + M[1, 2]) / z


def _bukul(im, M, boyut, ara, **ek):
    if M[2, 0] or M[2, 1]:
        return cv2.warpPerspective(im, M, boyut, flags=ara, **ek)
    return cv2.warpAffine(im, M[:2], boyut, flags=ara, **ek)


def _kaydir(x, y):
    return np.array([[1, 0, x], [0, 1, y], [0, 0, 1.0]])


def dondur(p, yon):
    """yon=1 saat yönü, -1 tersi. Kırpma kutusu fotoğrafla birlikte döner."""
    k = p["kirp"]
    x0, y0, x1, y1 = k["kutu"]
    k["kutu"] = [1 - y1, x0, 1 - y0, x1] if yon > 0 else [y0, 1 - x1, y1, 1 - x0]
    a, b = k["yatay_p"], k["dikey_p"]
    k["yatay_p"], k["dikey_p"] = (-b, a) if yon > 0 else (b, -a)
    # Çevirme döndürmeden sonra uygulandığı için tek eksen çevriliyken yön tersine döner.
    k["don"] = (k["don"] + (-yon if k["yatay"] != k["dikey"] else yon)) % 4


def cevir(p, eksen):
    k = p["kirp"]
    x0, y0, x1, y1 = k["kutu"]
    k["kutu"] = [1 - x1, y0, 1 - x0, y1] if eksen == "yatay" else [x0, 1 - y1, x1, 1 - y0]
    k[eksen] = not k[eksen]
    k["aci"] = -k["aci"]
    k[eksen + "_p"] = -k[eksen + "_p"]


# ---------- leke silme ----------

def leke_sil(a, m, kayma=None):
    """a (RGB ya da önceden çarpılmış BGRA) içinde m maskesini, çevreye en çok benzeyen yakın bölgenin dokusuyla kapatır.

    kayma=(dy, dx): dokunun alınacağı yer; verilmezse aranır. Kullanılanı döndürür (uygun doku yoksa None).
    """
    ys, xs = np.nonzero(m.any(1))[0], np.nonzero(m.any(0))[0]
    if not len(ys):
        return None
    H, W = m.shape
    ust = np.iinfo(a.dtype).max
    kalin = max(3, round(max(np.ptp(ys), np.ptp(xs)) * 0.12))
    pay = kalin * 2 + 2
    y0, y1, x0, x1 = max(0, ys[0] - pay), min(H, ys[-1] + pay + 1), max(0, xs[0] - pay), min(W, xs[-1] + pay + 1)
    ic = (m[y0:y1, x0:x1] > 0).astype(np.uint8)
    genis = cv2.distanceTransform(1 - ic, cv2.DIST_L2, 5) <= kalin
    halka = genis & (ic == 0)
    # Renkler alfayla çarpılı durur: işlem çarpılmamış renkte yapılır, sonda geri çarpılır.
    alfa = a[y0:y1, x0:x1, 3:].astype(np.float32) / ust if a.shape[2] == 4 else np.ones((*ic.shape, 1), np.float32)
    halka &= alfa[..., 0] > 0
    hedef = np.minimum(a[y0:y1, x0:x1, :3] / np.maximum(alfa, 1 / ust), ust).astype(np.float32)
    bh, bw = ic.shape

    def yama(y, x):
        if y < 0 or x < 0 or y + bh > H or x + bw > W or m[y:y + bh, x:x + bw][genis].any():
            return None
        k = a[y:y + bh, x:x + bw]
        return None if k.shape[2] == 4 and (k[..., 3][genis] < ust).any() else k[..., :3].astype(np.float32)

    k = yama(y0 + kayma[0], x0 + kayma[1]) if kayma else None
    n = math.ceil(max(bh, bw) / 500)  # büyük lekede aday aramak ve renk farkını yaymak küçültülmüş kopyada yapılır
    kucuk = max(1, bw // n), max(1, bh // n)

    def kucult(x):
        return cv2.resize(x, kucuk, interpolation=cv2.INTER_AREA)

    if k is None and n > 1 and halka.any():
        hedef_k, halka_k, genis_k = kucult(hedef), halka[::n, ::n][:kucuk[1], :kucuk[0]], genis[::n, ::n][:kucuk[1], :kucuk[0]]
        adaylar = []
        for r in (0.7, 1.05, 1.5, 2.2) if halka_k.any() else ():
            for aci in np.linspace(0, 2 * math.pi, 16, endpoint=False):
                dy, dx = round(math.sin(aci) * r * bh), round(math.cos(aci) * r * bw)
                y, x = y0 + dy, x0 + dx
                if y < 0 or x < 0 or y + bh > H or x + bw > W or m[y:y + bh:n, x:x + bw:n][:kucuk[1], :kucuk[0]][genis_k].any():
                    continue
                aday = kucult(a[y:y + bh, x:x + bw, :3]).astype(np.float32)
                adaylar.append((float(((aday - hedef_k)[halka_k] ** 2).mean()), dy, dx))
        for _, dy, dx in sorted(adaylar):
            k = yama(y0 + dy, x0 + dx)  # saydam ya da lekeli yer tam boyda aranır
            if k is not None:
                kayma = dy, dx
                break
    elif k is None and halka.any():
        en_iyi = None
        for r in (0.7, 1.05, 1.5, 2.2):
            for aci in np.linspace(0, 2 * math.pi, 16, endpoint=False):
                dy, dx = round(math.sin(aci) * r * bh), round(math.cos(aci) * r * bw)
                aday = yama(y0 + dy, x0 + dx)
                if aday is None:
                    continue
                puan = ((aday - hedef)[halka] ** 2).mean()
                if en_iyi is None or puan < en_iyi:
                    en_iyi, k, kayma = puan, aday, (dy, dx)
    if k is None:  # yakında uygun doku yok
        ic |= alfa[..., 0] == 0
        d = (hedef + 0.5).astype(a.dtype)
        a[y0:y1, x0:x1, :3] = np.dstack([cv2.inpaint(d[..., i].copy(), ic, 5, cv2.INPAINT_TELEA) for i in range(3)]) * alfa + 0.5
        return None
    # Kenardaki renk farkını içeri doğru yumuşakça yay: yama çevrenin tonuna oturur.
    s = max(2.0, max(np.ptp(ys), np.ptp(xs)) / 3)
    h = halka.astype(np.float32)
    fark = (hedef - k) * h[..., None]
    if n > 1:
        fark = cv2.GaussianBlur(kucult(fark), (0, 0), s / n) / (cv2.GaussianBlur(kucult(h), (0, 0), s / n) + 1e-6)[..., None]
        fark = cv2.resize(fark, (bw, bh), interpolation=cv2.INTER_LINEAR)
    else:
        fark = cv2.GaussianBlur(fark, (0, 0), s) / (cv2.GaussianBlur(h, (0, 0), s) + 1e-6)[..., None]
    yarim = max(1, kalin // 2)
    gecis = cv2.dilate(ic, np.ones((2 * yarim + 1,) * 2, np.uint8)).astype(np.float32)
    gecis = np.maximum(cv2.GaussianBlur(gecis, (0, 0), max(0.6, yarim / 2)), ic)[..., None]
    a[y0:y1, x0:x1, :3] = np.clip(hedef * (1 - gecis) + (k + fark) * gecis, 0, ust) * alfa + 0.5
    return kayma


def _leke_uygula(a, noktalar, r, k):
    """Tek lekeyi a'nın üstünde kapatır; dokunun kaymasını uzun kenara oranlı döndürür."""
    H, W = a.shape[:2]
    L = max(H, W)
    n, r = np.array(noktalar) * L - 0.5, max(1.0, r * L)
    pay = math.ceil(4 * (np.ptp(n, axis=0).max() + 2 * r) + 80)  # aranan bütün doku adayları bu pencereye sığar
    x0, y0 = np.clip(np.floor(n.min(0) - pay), 0, (W, H)).astype(int)
    x1, y1 = np.clip(np.ceil(n.max(0) + pay), 0, (W, H)).astype(int)
    if x1 <= x0 or y1 <= y0:
        return None
    m = np.zeros((y1 - y0, x1 - x0), np.uint8)
    q = np.round((n - (x0, y0)) * 16).astype(np.int32)
    if len(q) > 1:
        cv2.polylines(m, [q.reshape(-1, 1, 2)], False, 255, max(1, round(2 * r)), cv2.LINE_8, 4)
    cv2.circle(m, tuple(int(v) for v in q[0]), round(r * 16), 255, -1, cv2.LINE_8, 4)
    kayma = leke_sil(a[y0:y1, x0:x1], m, k and (round(k[0] * L), round(k[1] * L)))
    return kayma and [float(kayma[0] / L), float(kayma[1] / L)]


_objektif_onbellek = []  # [(kaynağa zayıf başvuru, ayar, düzeltilmiş görüntü)]


def _ham_egri(ters):
    """LibRaw'ın RAW açarken kullandığı ton eğrisi (BT.709); tersinin girişi kareköktür: koyularda basamak kalmasın."""
    x = np.linspace(0, 1, 65536)
    if ters:
        return np.where(x < 0.081, x / 4.5, ((x + 0.099) / 1.099) ** (1 / 0.45)).astype(np.float32)
    x = x * x
    return np.where(x < 0.018, x * 4.5, 1.099 * x ** 0.45 - 0.099).astype(np.float32)


_HAM_AC, _HAM_KAPA = _ham_egri(True), _ham_egri(False)


def _kalibrasyon(p):
    """Kameranın kırmızı, yeşil ve mavisini kaydıran 3x3 matris (doğrusal ışıkta); griler gri kalır. Ayar yoksa None."""
    if not any(p[f"kal_{t}{i}"] for t in "td" for i in range(3)):
        return None
    ana = np.float32([[[120 * i + 0.3 * p[f"kal_t{i}"], 1, 1] for i in range(3)]])
    ana[..., 0] %= 360
    m = cv2.cvtColor(ana, cv2.COLOR_HSV2RGB)[0].astype(np.float64)
    m = np.where(m > 0, m, 0) ** 2.2
    for i in range(3):
        l = m[i].mean()  # göz parlaklığı alınsa yeşil aşırı, mavi belli belirsiz değişirdi
        m[i] = l + (m[i] - l) * (1 + p[f"kal_d{i}"] / 250)
    m = m.T
    return np.float32(m / m.sum(1, keepdims=True))


def _kalibre(im, m, golge):
    if m is not None:
        c = cv2.transform(_HAM_AC[(np.clip(im, 0, 1) * 65535 + 0.5).astype(np.uint16)], m)
        im = _HAM_KAPA[(np.sqrt(np.clip(c, 0, 1)) * 65535 + 0.5).astype(np.uint16)]
    if golge:  # eksi yeşil, artı macenta; yalnız koyularda
        a = (1 - np.clip(_parlaklik(im), 0, 1)) ** 4 * (0.06 * golge)
        im = np.clip(im + a[..., None] * np.float32([0.5, -1, 0.5]), 0, 1)
    return im


def _isik_cevir(a, m):
    """RAW'ı kameranın seçtiği ışıkla değil başka bir ışıkla açılmış gibi yapar."""
    cok = np.iinfo(a.dtype).max
    c = _HAM_AC[a.astype(np.uint16) * (65535 // cok)]
    beyaz = np.clip((c.min(2, keepdims=True) - 0.8) / 0.2, 0, 1)  # patlamış yer boyanmasın, beyaz kalsın
    d = np.clip(cv2.transform(c, m), 0, 1)
    return _HAM_KAPA[(np.sqrt(d + (1 - d) * beyaz) * 65535 + 0.5).astype(np.uint16)] * cok + 0.5


def objektif(kaynak, p):
    """Çekim ışığını uygular, objektifin eğdiği çizgileri ve kenarlardaki renk saçılmasını düzeltir; diğer bütün işler bunun üstünde yapılır."""
    global _objektif_onbellek
    k, r, b = ayar = tuple(p[a[0]] / 100 for a in OBJEKTIF)
    isik = p["cekim_isigi"] and tuple(map(tuple, p["cekim_isigi"]["m"]))
    anahtar = (*ayar, isik)
    if not any(anahtar):
        return kaynak
    canli = [x for x in _objektif_onbellek if x[0]() is not None]
    for ref, eski, a in canli:
        if ref() is kaynak and eski == anahtar:
            return a
    h, w = kaynak.shape[:2]
    k *= 0.25
    x = (np.arange(w, dtype=np.float32) + 0.5 - w / 2)[None]
    x2, kose, a = x * x, (w * w + h * h) / 4, np.empty_like(kaynak)

    def serit(y0):
        y = (np.arange(y0, min(y0 + 256, h), dtype=np.float32) + 0.5 - h / 2)[:, None]
        z = (1 + k * (x2 + y * y) / kose) / (1 + max(k, 0))  # kenarda boşluk kalmaz

        def al(im, s):
            return cv2.remap(im, x * z * s + (w / 2 - 0.5), y * z * s + (h / 2 - 0.5), cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        s = a[y0:y0 + 256]
        s[:] = al(kaynak, 1) if any(ayar) else kaynak[y0:y0 + 256]
        for i, v in ((0, r), (2, b)):
            if v:
                s[..., i] = al(kanallar[i], 1 + 0.004 * v)
        if isik:
            s[:] = _isik_cevir(s, np.float32(isik))
    kanallar = {i: kaynak[..., i].copy() for i, v in ((0, r), (2, b)) if v}
    list(_havuz.map(serit, range(0, h, 256)))
    _objektif_onbellek = [x for x in canli if x[0]() is not kaynak] + [(weakref.ref(kaynak), anahtar, a)]
    return a


_leke_onbellek = []  # [(kaynağa zayıf başvuru, lekeler, temiz görüntü)]; kaynak kapanınca düşer


def lekesiz(kaynak, lekeler):
    """Lekeleri kapatılmış görüntü. Kaynak değişmez; yeni leke eklenince yalnız o işlenir."""
    global _leke_onbellek
    canli = [x for x in _leke_onbellek if x[0]() is not None]
    if not lekeler:
        _leke_onbellek = canli
        return kaynak
    anahtar = tuple((tuple(map(tuple, l["n"])), l["r"], l["k"] and tuple(l["k"])) for l in lekeler)
    _, eski, a = next((x for x in canli if x[0]() is kaynak), (None, (), None))
    if eski == anahtar:
        return a
    n = len(eski) if anahtar[:len(eski)] == eski else 0
    a = (a if n else kaynak).copy()
    for l in anahtar[n:]:
        _leke_uygula(a, *l)
    _leke_onbellek = [x for x in canli if x[0]() is not kaynak] + [(weakref.ref(kaynak), anahtar, a)]
    return a


def toz_goster(im, olcek):
    """Toz ve leke arama görüntüsü: çevresinden hafifçe koyu ya da açık küçük yerler siyah üstünde beyaz görünür."""
    Y = cv2.cvtColor(im, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255
    d = np.abs(cv2.GaussianBlur(Y, (0, 0), max(0.5, 1.2 * olcek)) - cv2.GaussianBlur(Y, (0, 0), 10 * olcek))
    return cv2.cvtColor(sekiz_bit(np.clip((d - 0.006) / 0.025, 0, 1)), cv2.COLOR_GRAY2RGB)


def yeni_leke(im, lekeler, noktalar, r):
    """Dokunun nereden alınacağını bir kez, önizlemede seçer: dışa aktarılan da ekranda görülenle aynı yeri kullanır."""
    return {"n": noktalar, "r": r, "k": _leke_uygula(lekesiz(im, lekeler).copy(), noktalar, r, None)}


# ---------- LUT ----------

def lut_oku(metin):
    """.cube dosyası -> [mavi, yeşil, kırmızı, 3] tablo."""
    n, az, cok, satirlar = 0, 0.0, 1.0, []
    try:
        for s in metin.splitlines():
            s = s.split("#")[0].split()
            if not s:
                continue
            if s[0] == "LUT_3D_SIZE":
                n = int(s[1])
            elif s[0] == "DOMAIN_MIN":
                az = np.float32(s[1:4])
            elif s[0] == "DOMAIN_MAX":
                cok = np.float32(s[1:4])
            elif s[0][0] in "+-.0123456789":
                satirlar.append([float(v) for v in s])
        t = np.array(satirlar, np.float32)
    except (ValueError, IndexError):
        raise ValueError("LUT dosyası okunamadı") from None
    if not 2 <= n <= 128 or t.shape != (n ** 3, 3) or not np.isfinite(t).all():
        raise ValueError("Bu dosya üç boyutlu bir .cube LUT'u değil ya da eksik")
    if np.any(np.float32(az) != 0) or np.any(np.float32(cok) != 1):
        raise ValueError("Bu LUT 0-1 dışında bir aralık kullanıyor, desteklenmiyor")
    return t.reshape(n, n, n, 3)


@lru_cache(8)
def _lut_yukle(yol):
    return lut_oku(Path(yol).read_text(encoding="utf-8", errors="replace"))


def lut_tablosu(ad):
    """Dosya yoksa ya da bozuksa None: fotoğraf LUT'suz gösterilir."""
    try:
        return _lut_yukle(str(LUT_KLASOR / ad)) if ad and LUT_KLASOR else None
    except (OSError, ValueError):
        return None


def lut_uygula(c, t):
    n = len(t)
    duz = t.transpose(1, 0, 2, 3).reshape(n, n * n, 3)  # satır yeşil, sütun mavi*n + kırmızı
    r, g, b = cv2.split(np.clip(c, 0, 1).astype(np.float32) * (n - 1))
    b0 = np.minimum(np.floor(b), n - 2)
    a, z = (cv2.remap(duz, (b0 + i) * n + r, g, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE) for i in (0, 1))
    return a + (z - a) * (b - b0)[..., None]


# ---------- hazır çizilmiş maskeler (gökyüzü, konu) ----------

@lru_cache(16)
def _maske_resmi(png):
    try:
        m = cv2.imdecode(np.frombuffer(base64.b64decode(png, validate=True), np.uint8), cv2.IMREAD_GRAYSCALE)
    except (binascii.Error, ValueError, cv2.error):
        return None
    return None if m is None or max(m.shape) > 4096 else m.astype(np.float32) / 255


def resim_maskesi(ad, m):
    """m: uint8 maske, fotoğrafın bütünü."""
    return {**yeni_maske("resim"), "ad": ad, "png": base64.b64encode(cv2.imencode(".png", kucult(m, 1024))[1]).decode()}


def maske_degeri(m, nokta, boyut):
    """Resim maskesinin tıklanan yerdeki ham değeri (0..1). boyut: fotoğrafın (h, w)'si."""
    r, (h, w) = _maske_resmi(m["png"]), boyut[:2]
    x, y = nokta[0] * max(h, w) / w * r.shape[1], nokta[1] * max(h, w) / h * r.shape[0]
    return float(r[min(max(int(y), 0), r.shape[0] - 1), min(max(int(x), 0), r.shape[1] - 1)])


def derinlik_maskesi(d):
    """d: arkaplan.derinlik çıktısı. Resim maskesidir ama derinliği taşır; alt ile üst arasında kalan uzaklık seçilir. Başta yakındakiler seçilidir."""
    orta = cv2.threshold(d, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)[0] / 255
    return {**resim_maskesi("Derinlik", d), "alt": round(min(orta + 0.05, 1), 2), "ust": 1.0, "yumusak": 0.2}


def kirpma_onerileri(im, konu=None, yuz=None, oran=None):
    """En çok üç kırpma kutusu [x0, y0, x1, y1] (0..1), iyiden kötüye; kırpmaya değmezse boş. im: kırpılmamış uint8 RGB; konu, yuz: varsa maskeleri (yüz kesilmez); oran: en/boy.

    İyi kırpma: ilgi çeken yer içeride kalır, kenarda kesilmez, üçte bir çizgilerine yakın durur, boş yer azdır.
    """
    im = kucult(im, 240)
    h, w = im.shape[:2]
    lab = cv2.cvtColor(cv2.GaussianBlur(im, (0, 0), 1.5).astype(np.float32) / 255, cv2.COLOR_RGB2LAB)
    ilgi = np.sqrt(((lab - np.median(lab, (0, 1))) ** 2).sum(2))  # fotoğrafın genel renginden ayrılan yer
    Y = cv2.cvtColor(im, cv2.COLOR_RGB2GRAY).astype(np.float32)
    ince = np.abs(Y - cv2.GaussianBlur(Y, (0, 0), 3))
    ilgi = ilgi / max(ilgi.max(), 8) * 0.6 + cv2.GaussianBlur(ince, (0, 0), 3) / max(float(ince.max()), 20)
    ilgi = np.maximum(ilgi - np.percentile(ilgi, 40), 0) ** 1.5
    if konu is not None:
        k = cv2.resize(konu, (w, h), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
        ilgi = 0.15 * ilgi / max(ilgi.sum(), 1e-6) + k / max(k.sum(), 1e-6)
    ilgi = (ilgi / max(ilgi.sum(), 1e-6)).astype(np.float64)
    if ilgi.sum() < 0.5:  # dümdüz: önerilecek bir şey yok
        return []
    top = cv2.integral(ilgi)
    topx = cv2.integral(ilgi * (np.arange(w) + 0.5))
    topy = cv2.integral(ilgi * (np.arange(h)[:, None] + 0.5))
    # Kenarda kesilen: kenar çizgisinin geçtiği yerlerin ilgisi, o çizgideki en ilginç yere göre
    satir, sutun = (np.pad(np.cumsum(cv2.blur(ilgi, b), e), [(0, 0)] * e + [(1, 0)] + [(0, 0)] * (1 - e)) / ilgi.max() for b, e in (((1, 3), 1), ((3, 1), 0)))
    yuz = cv2.boundingRect((cv2.resize(yuz, (w, h), interpolation=cv2.INTER_AREA) > 100).astype(np.uint8)) if yuz is not None else (0, 0, 0, 0)
    pay = round(0.4 * yuz[3])  # yüzün çevresinde saç ve nefes payı
    aday = []
    for buyuk in np.linspace(0.45, 1, 12):
        for n in ((oran * h / w,) if oran else (1, 0.8, 1.25)):  # n: kutunun 0..1 birimindeki oranı
            bw, bh = round(w * buyuk * min(1, n)), round(h * buyuk * min(1, 1 / n))
            for x0 in np.unique(np.linspace(0, w - bw, 13).round().astype(int)):
                for y0 in np.unique(np.linspace(0, h - bh, 13).round().astype(int)):
                    x1, y1 = x0 + bw, y0 + bh
                    if yuz[2] and (x0 > max(0, yuz[0] - pay) or y0 > max(0, yuz[1] - pay) or x1 < min(w, sum(yuz[::2]) + pay) or y1 < min(h, sum(yuz[1::2]) + pay)):
                        continue

                    def ic(t):
                        return t[y1, x1] - t[y0, x1] - t[y1, x0] + t[y0, x0]
                    var = ic(top)
                    if var < 0.5:
                        continue
                    kesik = sum(satir[y, x1] - satir[y, x0] for y, k in ((y0, y0 > 0), (y1 - 1, y1 < h)) if k) / bw
                    kesik += sum(sutun[y1, x] - sutun[y0, x] for x, k in ((x0, x0 > 0), (x1 - 1, x1 < w)) if k) / bh
                    ux, uy = (ic(topx) / var - x0) / bw, (ic(topy) / var - y0) / bh
                    uc = math.exp(-((min(abs(ux - 1 / 3), abs(ux - 2 / 3)) ** 2 + min(abs(uy - 1 / 3), abs(uy - 2 / 3)) ** 2) / 0.02))
                    aday.append((var - 0.45 * bw * bh / (w * h) - 2 * kesik + 0.25 * uc, (x0 / w, y0 / h, x1 / w, y1 / h)))
    secilen = []
    for _, k in sorted(aday, reverse=True):
        def ortak(b):
            a = max(0, min(k[2], b[2]) - max(k[0], b[0])) * max(0, min(k[3], b[3]) - max(k[1], b[1]))
            return a / ((k[2] - k[0]) * (k[3] - k[1]) + (b[2] - b[0]) * (b[3] - b[1]) - a)
        if all(ortak(b) < 0.7 for b in secilen):
            secilen.append([float(v) for v in k])
            if len(secilen) == 3:
                break
    return [k for k in secilen if (k[2] - k[0]) * (k[3] - k[1]) < 0.97]


def gokyuzu_bul(im):
    """uint8/uint16 RGB -> aynı oranda uint8 maske; gökyüzü yoksa None."""
    im = kucult(im, 640)
    if im.dtype == np.uint16:
        im = (im >> 8).astype(np.uint8)
    h, w = im.shape[:2]
    hsv = cv2.cvtColor(cv2.GaussianBlur(im, (0, 0), 1.5), cv2.COLOR_RGB2HSV).astype(np.int32)
    gri = cv2.cvtColor(im, cv2.COLOR_RGB2GRAY).astype(np.float32)
    ort = cv2.blur(gri, (9, 9))
    doku = np.sqrt(np.maximum(cv2.blur(gri * gri, (9, 9)) - ort * ort, 0))
    yesil = (hsv[..., 0] > 30) & (hsv[..., 0] < 82) & (hsv[..., 1] > 50)
    aday = ((hsv[..., 2] > 70) & ~yesil & (doku < 5)).astype(np.uint8)  # rengi ne olursa olsun düz alan: gün batımı da gökyüzü
    n, etiket = cv2.connectedComponents(aday)
    ust = np.unique(etiket[:max(2, h // 50)])
    ust = [i for i in ust if i and (etiket[:max(2, h // 50)] == i).any(0).mean() > 0.08]  # üst kenara gerçekten yaslanan
    aday = np.isin(etiket, ust)
    if aday.mean() < 0.03:
        aday = _gece_gogu(im)
        if aday is None:
            return None
    _, etiket, bilgi, _ = cv2.connectedComponentsWithStats((~aday).astype(np.uint8))
    aday |= (bilgi[:, cv2.CC_STAT_AREA] < 0.004 * h * w)[etiket]  # güneş, kuş, toz lekesi
    # Kenarı renk modeli bulsun: bulunan çekirdek kesin, çevresi belirsiz
    cek = np.ones((5, 5), np.uint8)
    m = np.full((h, w), cv2.GC_BGD, np.uint8)
    m[cv2.dilate(aday.astype(np.uint8), cek, iterations=5) > 0] = cv2.GC_PR_BGD
    m[aday] = cv2.GC_PR_FGD
    m[cv2.erode(aday.astype(np.uint8), cek) > 0] = cv2.GC_FGD
    if (m == cv2.GC_FGD).any() and (m != cv2.GC_FGD).any():
        cv2.grabCut(cv2.cvtColor(im, cv2.COLOR_RGB2BGR), m, None, np.zeros((1, 65)), np.zeros((1, 65)), 3, cv2.GC_INIT_WITH_MASK)
    s = np.isin(m, (cv2.GC_FGD, cv2.GC_PR_FGD)).astype(np.uint8) * 255
    return kenara_uydur(cv2.GaussianBlur(s, (0, 0), 1), gri)


def _gece_gogu(im):
    """Karanlık ve düz, üst kenarın yarısından çoğunu tek parça kaplayan alan; yoksa None."""
    h, w = im.shape[:2]
    # Karekök karanlıktaki ayrıntıyı açar: ağaç, duvar ve bina düz görünmez
    g = cv2.GaussianBlur(np.sqrt(cv2.cvtColor(im, cv2.COLOR_RGB2GRAY) * np.float32(255)), (0, 0), 2)
    ort = cv2.blur(g, (15, 15))
    duz = np.sqrt(np.maximum(cv2.blur(g * g, (15, 15)) - ort * ort, 0)) < 3
    n, etiket = cv2.connectedComponents(duz.astype(np.uint8))
    ust = etiket[:max(2, h // 50)]
    aday = np.isin(etiket, [i for i in np.unique(ust) if i and (ust == i).any(0).mean() > 0.5])
    # shortcut: pürüzsüz karanlık tavan da gökyüzü sanılır; ayırmak için sahneyi tanıyan bir model gerekir
    return aday if 0.03 < aday.mean() < 0.95 and np.median(im.max(2)[aday]) < 90 else None


def kenara_uydur(m, gri, pencere=61):
    """Maskenin kenarını fotoğrafın kenarına oturtur: çatıda keskin kalır, ışık halesinde yavaşça azalır (guided filter)."""
    m, g, k = m.astype(np.float32) / 255, np.sqrt(gri / 255), (pencere, pencere)
    om, og = cv2.blur(m, k), cv2.blur(g, k)
    a = (cv2.blur(m * g, k) - om * og) / (cv2.blur(g * g, k) - og * og + 1e-4)
    s = cv2.blur(a, k) * g + cv2.blur(om - a * og, k)
    return (np.clip((s - 0.1) / 0.8, 0, 1) * 255 + 0.5).astype(np.uint8)


# ---------- otomatik ayarlar ----------

def beyaz_ayari(im, nokta):
    """Tıklanan yeri nötr gri yapan (sıcaklık, ton). Yer çok koyu ya da patlamışsa None."""
    h, w = im.shape[:2]
    x, y = (int(v * max(h, w)) for v in nokta)
    if not (0 <= x < w and 0 <= y < h):
        return None
    r, g, b = im[max(0, y - 2):y + 3, max(0, x - 2):x + 3].reshape(-1, 3).mean(0) / np.iinfo(im.dtype).max
    if min(r, g, b) < 0.04 or max(r, g, b) > 0.985:
        return None
    # _isle'deki çarpanların tersi: r*2^(0.35s) = b*2^(-0.35s) = g*2^(-0.25t)
    s, t = math.log2(b / r) / 0.7, math.log2(g / math.sqrt(r * b)) / 0.25
    return tuple(float(round(min(max(v, -1), 1) * 100)) for v in (s, t))


def otomatik_beyaz(im, kirp):
    """Işığın rengini fotoğrafın bütününden kestirip gideren (sıcaklık, ton); renk yoksa ya da ışık okunmuyorsa None.

    im: objektif düzeltmesi yapılmış kaynak. Yalnız ona bakar: art arda basınca aynı sonucu verir.
    """
    c = isle(kucult(im, 500), {**varsayilan(), "kirp": kirp})
    if (np.ptp(c, 2) < 0.01).mean() > 0.95:  # siyah beyaz: giderilecek renk yok
        return None
    dolu = (c.max(2) < 0.98) & (c.min(2) > 0.03)  # patlamış ve kararmış yer ışığın rengini göstermez
    if dolu.mean() < 0.05:
        return None
    # Kenarlar: tek renk büyük bir yüzey (çim, gök) ışığın rengi sanılmasın.
    y = cv2.GaussianBlur(c, (0, 0), 1)
    kenar = np.sqrt(sum(cv2.Sobel(y, cv2.CV_32F, *yon) ** 2 for yon in ((1, 0), (0, 1))))
    ic = cv2.erode(dolu.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    piksel = np.log2(c[dolu])
    kestirim = [np.log2((c[dolu] ** 6).mean(0)) / 6]
    if ic.any() and kenar[ic].max() > 0.01:
        kestirim.append(np.log2((kenar[ic] ** 6).mean(0)) / 6)
    isik = np.mean([k - k.mean() for k in kestirim], 0)
    for _ in range(8):  # bulunan ışıkta griye yakın duran yerlerle inceltilir
        fark = piksel - isik
        fark = fark - fark.mean(1, keepdims=True)
        agir = np.exp(-(fark ** 2).sum(1) / 0.02)
        if agir.mean() < 0.02:
            break
        gri = (piksel * agir[:, None]).sum(0) / agir.sum()
        isik = gri - gri.mean()
    r, g, b = isik * 0.8  # tam düzeltme akşam ışığını da silerdi
    s, t = (b - r) / 0.7, (g - (r + b) / 2) / 0.25
    # Büyük sapma çoğu zaman ışık değil konunun rengidir (turuncu çiçek, tekir kedi): arttıkça kısılır.
    return tuple(float(round(az * math.tanh(v / az) * 100)) for v, az in ((s, 0.6), (t, 0.4)))


DUZELT = ("ufuk", "dikey", "tam")


def _cizgiler(im):
    """Fotoğraftaki düz çizgilerin uçları [n, 4], kaynak pikselinde."""
    k = kucult(im, 1000)
    g = cv2.cvtColor(k if k.dtype == np.uint8 else (k >> 8).astype(np.uint8), cv2.COLOR_RGB2GRAY)
    s = cv2.createLineSegmentDetector().detect(g)[0]
    if s is None:
        return np.zeros((0, 4))
    s = s.reshape(-1, 4).astype(float)
    boy = np.hypot(s[:, 2] - s[:, 0], s[:, 3] - s[:, 1])
    sira = np.argsort(-boy)[:400]
    s = s[sira[boy[sira] > 0.03 * max(g.shape)]]
    return s * (max(im.shape[:2]) / max(g.shape))


def duzelt(im, kirp, tur):
    """Eğik ufku (ufuk), devrilen dik çizgileri (dikey) ya da ikisini birden (tam) düzelten kırpma ayarları; güvenilir çizgi yoksa None.

    im: objektif düzeltmesi yapılmış kaynak. Yalnız fotoğrafa bakar: art arda çağırınca aynı sonucu verir.
    """
    s, (h, w) = _cizgiler(im), im.shape[:2]
    if not len(s):
        return None
    bos = {"kirp": {**kirp, "kutu": list(TAM_KARE)}}
    agir = np.hypot(s[:, 2] - s[:, 0], s[:, 3] - s[:, 1]) / max(h, w)
    sinir = 15 if tur == "ufuk" else 25

    def sapma(v, s):
        """Çizgilerin (açı, dikey, yatay perspektif) = v ile en yakın eksene derece olarak uzaklığı ve dik olup olmadıkları."""
        bos["kirp"].update(aci=v[0], dikey_p=v[1], yatay_p=v[2])
        M = donusum(w, h, bos)[0]
        (x0, y0), (x1, y1) = tasi_hepsi(M, s[:, :2]), tasi_hepsi(M, s[:, 2:])
        a = np.degrees(np.arctan2(y1 - y0, x1 - x0)) % 180
        dik = np.abs(a - 90) < 45
        return np.where(dik, a - 90, (a + 90) % 180 - 90), dik

    # Hangi çizginin yatay ya da dik olması gerektiği baştan seçilir; merdiven, çatı gibi eğikler dışarıda kalır
    ilk, ilk_dik = sapma((0.0, 0.0, 0.0), s)
    yakin = np.abs(ilk) < sinir

    def ara(sec, adaylar, serbest):
        """Seçili çizgileri en çok düzelten v. Kaba adaylardan başlar, serbest ayarları gittikçe küçülen adımlarla oynatır."""
        c, g, dik = s[sec], agir[sec], ilk_dik[sec]

        def puan(v, genis):
            if abs(v[0]) > sinir or max(abs(v[1]), abs(v[2])) > 80:
                return -1e9
            t, simdi = sapma(v, c)
            return (g * np.exp(-(t / genis) ** 2) * (simdi == dik)).sum() - 1e-3 * abs(v[0]) - 2e-4 * (abs(v[1]) + abs(v[2]))
        v, adim, genis = max(adaylar, key=lambda v: puan(v, 1.5)), [1.0, 6.0, 6.0], 1.5
        while adim[0] > 0.02:
            en, eski = puan(v, genis), v
            for i in serbest:
                for yon in (-1, 1):
                    q = tuple(x + yon * adim[i] * (j == i) for j, x in enumerate(v))
                    if (p := puan(q, genis)) > en:
                        v, en = q, p
            if v == eski:
                adim, genis = [a / 2 for a in adim], max(0.4, genis * 0.8)
        uyan = np.abs(sapma(v, c)[0]) < 0.6
        guven = g[uyan].sum() >= max(0.35, 0.25 * g.sum()) and uyan.sum() >= (1 if tur == "ufuk" else 3)
        return v if guven else None

    acilar = np.arange(-sinir, sinir + 1.0)
    if tur == "ufuk":
        v = ara(yakin, [(a, 0.0, 0.0) for a in acilar], (0,))
    else:  # dik çizgiler açıyı ve dikey perspektifi, yatay çizgiler yatay perspektifi belirler
        v = ara(yakin & ilk_dik, [(a, float(b), 0.0) for a in acilar for b in range(-60, 61, 6)], (0, 1))
        if v and tur == "tam":
            son = ara(yakin & ~ilk_dik, [(*v[:2], float(c)) for c in range(-60, 61, 6)], (2,))
            v = son and ara(yakin, [son], (0, 1, 2)) or v
    return v and {"aci": round(float(v[0]), 1), "dikey_p": float(round(v[1])), "yatay_p": float(round(v[2]))}


def otomatik_isik(im, kirp):
    """Parlaklık dağılımına göre Işık ayarları. Yalnız kaynağa bakar: art arda basınca aynı sonucu verir."""
    Y = cv2.cvtColor(isle(im, {**varsayilan(), "kirp": kirp}), cv2.COLOR_RGB2GRAY)
    koyu, p10, orta, p90, acik = np.percentile(Y, (0.5, 10, 50, 90, 99.5))
    if acik - koyu < 0.02:  # düz renk: düzeltecek bir şey yok
        return {k[0]: 0.0 for k in ISIK}
    ev = 0.6 * 2.2 * math.log2(0.46 / max(orta, 0.05))  # tam düzeltme gece fotoğrafını gündüze çevirirdi
    ev = min(max(ev, -1.5), 2.0)
    if ev > 0:
        ev = min(ev, max(0.0, 2.2 * math.log2(1.12 / max(acik, 0.05))))  # parlak yerler patlamasın
    kat = 2 ** (ev / 2.2)
    koyu, p10, p90, acik = koyu * kat, p10 * kat, p90 * kat, acik * kat

    def sinirla(v, az, cok):
        return float(round(min(max(v, az), cok)))
    return {"pozlama": round(ev / 0.05) * 0.05, "kontrast": sinirla((0.55 - (p90 - p10)) * 60, 0, 25),
            "parlak": sinirla((0.8 - p90) * 250, -60, 0), "golge": sinirla((0.2 - p10) * 250, 0, 50),
            "beyaz": sinirla((0.97 / acik - 1) * 400, -20, 40), "siyah": sinirla((0.02 - koyu) / 0.15 * 100, -50, 0)}


def renk_aktar(im, kirp, ornek):
    """im'in renklerini ve ışığını ornek'e benzeten hazır ayar: üç rengin eğrisi ve doygunluk. ornek: 0..1 RGB, ayarları uygulanmış.

    Eğriler iki fotoğrafın dağılımını birkaç yerden eşler; eğimleri sınırlıdır ki konular çok ayrıysa renkler parçalanmasın.
    """
    p = {**varsayilan(), "kirp": kirp}
    c, yuzde = isle(kucult(im, 500), p), (0.5, 5, 25, 50, 75, 95, 99.5)
    for i, k in enumerate("rgb"):
        x, y = np.percentile(c[..., i], yuzde), np.percentile(ornek[..., i], yuzde)
        n = [[0.0, float(max(0, y[0] - x[0]))]]
        for a, b in zip(x, y):
            if a - n[-1][0] > 0.03 and 1 - a > 0.03:
                adim = a - n[-1][0]
                n.append([round(float(a), 4), round(float(min(max(b, n[-1][1] + 0.5 * adim), n[-1][1] + 1.8 * adim, 1)), 4)])
        p["egri"][k] = n + [[1.0, float(min(1, max(n[-1][1], y[-1] + 1 - x[-1])))]]
    doy = [float(np.ptp(v, 2).mean()) for v in (isle(kucult(im, 500), p), ornek)]
    p["doygunluk"] = float(round(min(max(doy[1] / max(doy[0], 0.01) - 1, -0.6), 0.4) * 100))
    return {**p, "kirp": varsayilan()["kirp"]}


# ---------- maskeler ----------

_firca_onbellek = []  # [((vuruslar, w, h), maske)], en yenisi başta


def _firca(vuruslar, w, h):
    """Bütün vuruşların maskesi. Önbellekteki en uzun ortak baştan sürer: yalnız yeni vuruşlar çizilir."""
    global _firca_onbellek
    eski = _firca_onbellek  # liste değiştirilmez, yenisiyle değişir: iş parçacıkları paylaşabilir
    n, s = max(((len(k[0]), i) for i, (k, _) in enumerate(eski)
                if k[1:] == (w, h) and vuruslar[:len(k[0])] == k[0]), default=(0, -1))
    s = eski[s][1] if n else np.zeros((h, w), np.float32)
    yeni = []
    for i in range(n, len(vuruslar)):
        s = _vurus_ekle(s, vuruslar[i], w, h)
        if i >= len(vuruslar) - 2:  # sondan bir önceki de saklanır: süren vuruş her karede değişir
            yeni.insert(0, ((vuruslar[:i + 1], w, h), s))
    if yeni:
        _firca_onbellek = (yeni + eski)[:8]
    return s


def _vurus_ekle(alt, vurus, w, h):
    noktalar, r, yumusak, sil = vurus
    r *= TUVAL
    n = np.array(noktalar) * TUVAL - 0.5
    pay = r * 2.5 + 3
    x0, y0 = np.clip(np.floor(n.min(0) - pay), 0, (w, h)).astype(int)
    x1, y1 = np.clip(np.ceil(n.max(0) + pay), 0, (w, h)).astype(int)
    if x1 <= x0 or y1 <= y0:
        return alt
    iz = np.zeros((y1 - y0, x1 - x0), np.uint8)
    cizgi = np.round((n - (x0, y0)) * 16).astype(np.int32).reshape(-1, 1, 2)
    sert = max(1.0, r * (1 - 0.5 * yumusak))
    if len(cizgi) == 1:
        cv2.circle(iz, tuple(int(v) for v in cizgi[0, 0]), round(sert * 16), 255, -1, cv2.LINE_AA, 4)
    else:
        cv2.polylines(iz, [cizgi], False, 255, max(1, round(2 * sert)), cv2.LINE_AA, 4)
    iz = iz.astype(np.float32) / 255
    if yumusak > 0:
        iz = cv2.GaussianBlur(iz, (0, 0), max(0.3, r * yumusak * 0.35))
    sonuc = alt.copy()
    bolge = sonuc[y0:y1, x0:x1]
    bolge[:] = bolge * (1 - iz) if sil else np.maximum(bolge, iz)
    return sonuc


def _renk_maskesi(im, m, olcek):
    """Seçilen renge benzerlik (0..1). Açık/koyu farkı renk farkından az sayılır: gökyüzünün tonları birlikte seçilsin."""
    if m["renk"] is None:
        return np.zeros(im.shape[:2], np.float32)
    lab = cv2.cvtColor(cv2.GaussianBlur(np.clip(im, 0, 1), (0, 0), max(0.4, olcek)), cv2.COLOR_RGB2LAB)
    hedef = cv2.cvtColor(np.float32([[m["renk"]]]), cv2.COLOR_RGB2LAB)[0, 0]
    d = (lab - hedef) * np.float32([0.35, 1, 1])
    r = 4 + 60 * m["tolerans"]
    s = np.clip((r * 1.3 - np.sqrt((d * d).sum(2))) / (r * 0.6), 0, 1)
    return s * s * (3 - 2 * s)


def _parlaklik_maskesi(im, m, olcek):
    """Parlaklığı alt ile üst arasında kalan yerler (0..1)."""
    return _aralik(cv2.cvtColor(cv2.GaussianBlur(np.clip(im, 0, 1), (0, 0), max(0.4, olcek)), cv2.COLOR_RGB2GRAY), m)


def _aralik(Y, m):
    """Y'nin alt ile üst arasında kaldığı yerler (0..1); kenarı yumusak kadar dışarı doğru azalır."""
    f = max(0.5 * m["yumusak"], 0.01)
    s = np.clip(np.minimum(Y - m["alt"], m["ust"] - Y) / f + 1, 0, 1)
    return s * s * (3 - 2 * s)


def renk_al(im, lekeler, nokta):
    """Tıklanan yerin ortalama rengi (0..1); fotoğrafın dışıysa None."""
    im = lekesiz(im, lekeler)
    h, w = im.shape[:2]
    x, y = (int(v * max(h, w)) for v in nokta)
    if not (0 <= x < w and 0 <= y < h):
        return None
    return [float(v) for v in im[max(0, y - 2):y + 3, max(0, x - 2):x + 3].reshape(-1, 3).mean(0) / np.iinfo(im.dtype).max]


def renk_paylari(im, p, nokta):
    """Tıklanan yerin HSL çubuklarındaki payı {sıra: 0..1}, en çok etkileyen 1. Fotoğrafın dışıysa None, renksizse {}.

    im: kaynak. Renge HSL'den hemen önceki hâliyle bakılır; çubuklar da ona göre çalışır.
    """
    c = _ara_renk(im, p, nokta, p["egri"])
    if c is None:
        return None
    ton, doy = cv2.cvtColor(np.array([[c]], np.float32), cv2.COLOR_RGB2HSV)[0, 0, :2]
    if doy < 0.06 or max(c) < 0.03:
        return {}
    pay = [float(np.interp(ton, [r[1] for r in RENKLER], np.eye(len(RENKLER))[i], period=360)) for i in range(len(RENKLER))]
    return {i: v / max(pay) for i, v in enumerate(pay) if v > 0.05}


def egri_yeri(im, p, nokta):
    """Tıklanan yerin ton eğrisindeki yatay konumu (0..1); fotoğrafın dışıysa None."""
    c = _ara_renk(im, p, nokta, varsayilan()["egri"])
    return None if c is None else float(_parlaklik(np.array(c)))


def _ara_renk(im, p, nokta, egri):
    """Tıklanan yerin, yalnız ışık ve beyaz ayarı ile verilen eğri uygulanmışken rengi."""
    h, w = im.shape[:2]
    x, y = (int(v * max(h, w)) for v in nokta)
    if not (0 <= x < w and 0 <= y < h):
        return None
    q = {**varsayilan(), **{k: p[k] for k in ("sicaklik", "ton", "lekeler", *(a[0] for a in ISIK + OBJEKTIF))}, "egri": egri}
    return [float(v) for v in isle(im, q, (max(0, x - 2), max(0, y - 2), min(w, x + 3), min(h, y + 3))).reshape(-1, 3).mean(0)]


def maske_ciz(m, M, boyut, kaynak_boyut, im=None):
    """Tek maskeyi çıktı koordinatlarında 0..1 float32 olarak üretir. im: GORUNTULU maskeler için aynı bölgenin görüntüsü."""
    L = max(kaynak_boyut)
    if m["tur"] == "renk":
        s = _renk_maskesi(im, m, L / TUVAL)
    elif m["tur"] == "parlaklik":
        s = _parlaklik_maskesi(im, m, L / TUVAL)
    elif m["tur"] == "resim":
        r = _maske_resmi(m["png"])
        T = M @ _kaydir(-0.5, -0.5) @ np.diag([kaynak_boyut[0] / r.shape[1], kaynak_boyut[1] / r.shape[0], 1.0]) @ _kaydir(0.5, 0.5)
        s = np.clip(_bukul(r, T, boyut, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE), 0, 1)
        if "alt" in m:
            s = _aralik(s, m)
    elif m["tur"] == "firca":
        w, h = (max(1, round(v * TUVAL / L)) for v in kaynak_boyut)
        v = tuple((tuple(map(tuple, x["n"])), x["r"], x["y"], x["sil"]) for x in m["vuruslar"])
        buyut = np.diag([L / TUVAL, L / TUVAL, 1.0])
        T = M @ _kaydir(-0.5, -0.5) @ buyut @ _kaydir(0.5, 0.5)
        s = _bukul(_firca(v, w, h), T, boyut, cv2.INTER_LINEAR)
    else:
        T = np.linalg.inv(M).astype(np.float32)
        x = np.arange(boyut[0], dtype=np.float32)[None]
        y = np.arange(boyut[1], dtype=np.float32)[:, None]
        z = T[2, 0] * x + T[2, 1] * y + T[2, 2] if T[2, 0] or T[2, 1] else 1
        kx = ((T[0, 0] * x + T[0, 1] * y + T[0, 2]) / z + 0.5) / L
        ky = ((T[1, 0] * x + T[1, 1] * y + T[1, 2]) / z + 0.5) / L
        if m["tur"] == "dogrusal":
            (ax, ay), (bx, by) = m["a"], m["b"]
            dx, dy = ax - bx, ay - by
            s = ((kx - bx) * dx + (ky - by) * dy) / max(dx * dx + dy * dy, 1e-9)
        else:
            uzak = np.sqrt(((kx - m["m"][0]) / m["rx"]) ** 2 + ((ky - m["m"][1]) / m["ry"]) ** 2)
            s = (1 - uzak) / max(m["yumusak"], 0.01)
        s = np.clip(s, 0, 1)
        s = (s * s * (3 - 2 * s)).astype(np.float32)
    return 1 - s if m["ters"] else s


def maske_gruplari(maskeler):
    """[[asıl maske, parçaları...], ...]"""
    gruplar = []
    for m in maskeler:
        if m["birles"] and gruplar:
            gruplar[-1].append(m)
        else:
            gruplar.append([m])
    return gruplar


def maske_grubu(maskeler, m):
    """m'nin içinde olduğu grup."""
    return next(g for g in maske_gruplari(maskeler) if any(x is m for x in g))


def grup_tersi(grup):
    """Grubun kapladığı yerin tam tersini kaplayan grup (De Morgan)."""
    y = copy.deepcopy(grup)
    y[0]["ters"] = not y[0]["ters"]
    for m in y[1:]:
        if m["birles"] == "kesis":
            m["ters"] = not m["ters"]
        m["birles"] = "cikar" if m["birles"] == "ekle" else "ekle"
    return y


def grup_ciz(grup, M, boyut, kaynak_boyut, im=None):
    """Asıl maske ile parçalarının birleşik yeri; maske_ciz gibi."""
    s = maske_ciz(grup[0], M, boyut, kaynak_boyut, im)
    for m in grup[1:]:
        if m["gizli"] or m["tur"] == "firca" and not m["vuruslar"] or m["tur"] == "renk" and m["renk"] is None:
            continue  # daha çizilmemiş parça maskeyi silmesin
        t = maske_ciz(m, M, boyut, kaynak_boyut, im)
        s = s + t - s * t if m["birles"] == "ekle" else s * (1 - t) if m["birles"] == "cikar" else s * t
    return s


# ---------- ton ve renk ----------

def _beyaz_siyah(x, beyaz, siyah):
    x = x * (1 + 0.25 * beyaz * np.minimum(x, 1.5))
    return x + 0.15 * siyah * np.clip(1 - x, 0, 1) ** 3


def _kontrast(x, k):
    t = np.clip(x, 0, 1)
    return x + k * 1.8 * (t - 0.5) * t * (1 - t)


def egri_deger(noktalar, x):
    """Noktalardan geçen, aralarda taşma yapmayan kübik eğri (monoton Hermite)."""
    px, py = np.array(noktalar, float).T
    x = np.clip(x, px[0], px[-1])
    h, d = np.diff(px), np.diff(py) / np.diff(px)
    m = np.r_[d[0], np.zeros(len(h) - 1), d[-1]]
    ayni = d[:-1] * d[1:] > 0  # yön değişen noktada eğim 0: tepe noktayı aşmaz
    a, b = d[:-1][ayni], d[1:][ayni]
    m[1:-1][ayni] = 2 * a * b / (a + b)
    i = np.clip(np.searchsorted(px, x, "right") - 1, 0, len(h) - 1)
    t = (x - px[i]) / h[i]
    return (py[i] * (1 + 2 * t) * (1 - t) ** 2 + h[i] * m[i] * t * (1 - t) ** 2
            + py[i + 1] * t * t * (3 - 2 * t) + h[i] * m[i + 1] * t * t * (t - 1))


@lru_cache(maxsize=64)
def _tablo(beyaz, siyah, kontrast, egriler):
    """0..2 aralığını 0..1'e eşleyen 65536 girişli tablo."""
    x = _beyaz_siyah(np.linspace(0, 2, 65536), beyaz, siyah)
    x = np.clip(_kontrast(x, kontrast), 0, 1)
    for e in egriler:
        if e != ((0.0, 0.0), (1.0, 1.0)):
            x = np.clip(egri_deger(e, x), 0, 1)
    return x.astype(np.float32)


def _egri_tablolari(egri, beyaz=0, siyah=0, kontrast=0):
    """Kırmızı, yeşil ve mavinin tablosu; hepsi düzse None."""
    e = {k: tuple(map(tuple, v)) for k, v in egri.items()}
    if not (beyaz or siyah or kontrast or any(v != ((0.0, 0.0), (1.0, 1.0)) for v in e.values())):
        return None
    return [_tablo(beyaz, siyah, kontrast, (e["rgb"], e[k])) for k in "rgb"]


def _tablo_uygula(c, tablo):
    ix, y = (c * 32767.5 + 0.5).astype(np.int32), np.empty_like(c)
    for i in range(3):
        y[..., i] = np.take(tablo[i], ix[..., i], mode="clip")
    return y


def _bolge_hazirla(a):
    """Renklendirme ayarından: [(bölge, eklenecek renk)], [(bölge, parlaklık)]."""
    renk, isik = [], [(b, a[f"rb_{b}_p"] / 100 * (0.33 if b == "orta" else 0.6)) for b, _ in BOLGELER if a.get(f"rb_{b}_p")]
    for b, _ in BOLGELER:
        if a.get(f"rb_{b}_d"):
            v = cv2.cvtColor(np.float32([[[a[f"rb_{b}_t"], 1, 1]]]), cv2.COLOR_HSV2RGB)[0, 0]
            renk.append((b, (v - _parlaklik(v)) * 0.3 * a[f"rb_{b}_d"] / 100))
    return renk, isik


def _bolge_uygula(c, renk, isik, denge=0):
    l = np.clip(_parlaklik(c), 0, 1)
    if denge:  # artı: daha çok yer parlak sayılır
        l = l ** (2 ** (-denge / 100))
    agirlik = {"golge": (1 - l) ** 2, "orta": 4 * l * (1 - l), "parlak": l * l, "genel": np.ones_like(l)}
    if isik:
        c = c * np.exp2(sum(agirlik[ad] * v for ad, v in isik))[..., None]
    for ad, v in renk:
        c = c + agirlik[ad][..., None] * v
    return c


def _ton_tablosu(p, tur):
    """Renk tonuna göre 0..360 arası HSL miktarı; nötrse None."""
    v = [p[k[0]] / 100 for k in HSL[tur]]
    if not any(v):
        return None
    return np.interp(np.arange(361), [r[1] for r in RENKLER], v, period=360).astype(np.float32)


def _duzle(x, r, eps):
    """Kenarları koruyan yumuşatma (guided filter). Geniş yarıçapta katsayılar küçük kopyada hesaplanır."""
    h, w = x.shape
    s = min(16, 2 ** int(math.log2(max(1, r / 6))))
    q = x if s == 1 else cv2.resize(x, (math.ceil(w / s), math.ceil(h / s)), interpolation=cv2.INTER_AREA)
    k = (2 * max(1, round(r / s)) + 1,) * 2
    ort = cv2.blur(q, k)
    var = np.maximum(cv2.blur(q * q, k) - ort * ort, 0)
    a = var / (var + eps)
    b = cv2.blur(ort - a * ort, k)
    a = cv2.blur(a, k)
    if s > 1:
        a, b = (cv2.resize(v, (w, h), interpolation=cv2.INTER_LINEAR) for v in (a, b))
    return cv2.add(cv2.multiply(a, x), b)


@lru_cache(maxsize=1)
def _gurultu():
    return np.random.default_rng(1).standard_normal((1024, 1024)).astype(np.float32)


# vx-canary-2vxztya6k6e2
SERIT = 6_000_000  # tek seferde işlenen en çok piksel


def _parlaklik(c):
    return c[..., 0] * 0.299 + c[..., 1] * 0.587 + c[..., 2] * 0.114


def isle(kaynak, p, roi=None, tur=np.float32):
    """uint8/uint16 RGB kaynağa ayarları uygular; 0..1 float32 ya da istenen tam sayı türünde RGB döndürür.

    roi=(x0, y0, x1, y1): çıktının yalnızca bu piksel bölgesini hesaplar.
    Büyük bölge yatay şeritlerle işlenir; ara diziler bütün fotoğraf boyunda olsa gigabaytlar tutardı.
    """
    kaynak = lekesiz(objektif(kaynak, p), p["lekeler"])
    W, H = donusum(kaynak.shape[1], kaynak.shape[0], p)[1]
    x0, y0, x1, y1 = roi or (0, 0, W, H)
    if tur == np.float32 and (x1 - x0) * (y1 - y0) <= SERIT:
        return _isle(kaynak, p, roi)
    satir = max(256, SERIT // (x1 - x0))
    sonuc = np.empty((y1 - y0, x1 - x0, 3), tur)
    for y in range(y0, y1, satir):
        c = _isle(kaynak, p, (x0, y, x1, min(y + satir, y1)))
        sonuc[y - y0:y - y0 + len(c)] = c if tur == np.float32 else c * np.iinfo(tur).max + 0.5
    return sonuc


def _gren_azalt(im, g, renk, olcek):
    """g: parlaklık ve renk greni, renk: yalnız renk greni; 0..1."""
    y, cr, cb = cv2.split(cv2.cvtColor(im, cv2.COLOR_RGB2YCrCb))
    r, eps = (5 + 7 * renk) * olcek, (0.12 * max(g, renk)) ** 2
    isler = [(cr, r, eps), (cb, r, eps)] + ([(y, 2 * olcek, (0.08 * g) ** 2)] if g else [])
    cr, cb, *y2 = _havuz.map(lambda a: _duzle(*a), isler)
    return cv2.cvtColor(cv2.merge([y2[0] if y2 else y, cr, cb]), cv2.COLOR_YCrCb2RGB)


def _sacak(im, mor, yesil, olcek):
    """Çok parlak bir yerin yanındaki koyu kenarda kalan mor ve yeşil şeridin rengini alır; parlaklığa dokunmaz. mor, yesil: 0..1."""
    Y = _parlaklik(im)
    cevre = np.ones((2 * max(2, round(4 * olcek)) + 1,) * 2, np.uint8)
    acik = cv2.dilate(Y, cevre)
    yer = np.clip((acik - 0.6) / 0.2, 0, 1) * np.clip((acik - cv2.erode(Y, cevre) - 0.25) / 0.2, 0, 1)
    yer = cv2.GaussianBlur(yer, (0, 0), max(0.5, 0.7 * olcek))
    ton = cv2.cvtColor(np.clip(im, 0, 1), cv2.COLOR_RGB2HSV)[..., 0]
    k = sum(guc * np.clip((yari - np.abs(ton - orta)) / 15, 0, 1) for guc, orta, yari in ((mor, 292, 68), (yesil, 125, 60)))
    return im + (Y[..., None] - im) * (k * yer)[..., None].astype(np.float32)


def _kenar_agirligi(Y, guc, olcek):
    """Keskinleştirme düz yerdeki greni büyütmesin: kenarda 1, düz yerde 0."""
    g = cv2.GaussianBlur(Y, (0, 0), max(0.5, olcek))
    e = cv2.magnitude(cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1)) * (olcek / 8)
    esik = 0.03 * guc
    s = np.clip((e - esik / 2) / (esik / 2), 0, 1)
    return s * s * (3 - 2 * s)


def _cilt(im, guc, olcek):
    """Ten rengindeki yerlerin parlaklık pürüzünü giderir; göz, saç ve kenarlar kalır, ince dokunun bir kısmı korunur."""
    # shortcut: teni yalnız renginden tanır, ten rengi duvar ya da kum da yumuşar; ayırmak için yüz bulan bir model gerekir.
    Y, cr, cb = cv2.split(cv2.cvtColor(im, cv2.COLOR_RGB2YCrCb))
    ten = np.clip(1.6 - np.sqrt(((cr - 0.60) / 0.06) ** 2 + ((cb - 0.42) / 0.06) ** 2), 0, 1) * np.clip(Y * 6 - 0.6, 0, 1)
    ten = cv2.GaussianBlur(ten.astype(np.float32), (0, 0), max(0.5, 2 * olcek))
    fark = _duzle(Y, 7 * olcek, 0.004) - Y
    return np.clip(im + (ten * fark * (0.85 * guc))[..., None], 0, 1).astype(np.float32)


def _mercek(im, alan, olcek):
    """Netlik dışı bulanıklık: ışık noktaları yuvarlak büyür. alan: 0..1; yarıçap onunla artar, net yerin rengi bulanığa taşmaz."""
    h, w = im.shape[:2]
    c = np.clip(im, 0, 1) ** 2.2  # ışıkta toplanır: parlak noktalar sönmesin
    t, y = alan * 3, im  # üç yarıçap, aradakiler karışım
    for i, r in enumerate((6, 12, 24)):
        s = min(16, 2 ** int(math.log2(max(1, r * olcek / 6))))
        g = np.maximum(np.clip(t - i, 0, 1), 0.004)
        a = cv2.resize(np.dstack([c * g[..., None], g]).astype(np.float32), (math.ceil(w / s), math.ceil(h / s)), interpolation=cv2.INTER_AREA)
        k = max(1, r * olcek / s)
        n = 2 * math.ceil(k) + 1
        u = np.hypot(*np.mgrid[-(n // 2):n // 2 + 1, -(n // 2):n // 2 + 1])
        daire = np.clip(k + 0.5 - u, 0, 1).astype(np.float32)
        a = cv2.filter2D(a, -1, daire / daire.sum(), borderType=cv2.BORDER_REPLICATE)
        a = cv2.resize(a, (w, h), interpolation=cv2.INTER_LINEAR)
        y = y + ((np.maximum(a[..., :3], 0) / np.maximum(a[..., 3:], 1e-3)) ** (1 / 2.2) - y) * np.clip(t - i, 0, 1)[..., None]
    return y.astype(np.float32)


def _parilti(im, guc, olcek):
    """Parlak yerlerin ışığı çevresine yumuşakça taşar (merceğe takılan yumuşatma süzgeci gibi); ayrıntı altta kalır."""
    isik = np.clip(cv2.cvtColor(im, cv2.COLOR_RGB2GRAY) * 2 - 0.8, 0, 1)  # 0.4'ten koyusu ışık yaymaz
    h, w = im.shape[:2]
    s = min(16, 2 ** int(math.log2(max(1, 4 * olcek))))  # geniş yumuşatma, _duzle'deki gibi küçük kopyada
    kucuk = cv2.resize(im * isik[..., None], (math.ceil(w / s), math.ceil(h / s)), interpolation=cv2.INTER_AREA)
    hale = cv2.resize(cv2.GaussianBlur(kucuk, (0, 0), max(0.3, 18 * olcek / s)), (w, h), interpolation=cv2.INTER_LINEAR)
    return 1 - (1 - np.clip(im, 0, 1)) * (1 - 0.8 * guc * np.clip(hale, 0, 1))


def _isle(kaynak, p, roi):
    h, w = kaynak.shape[:2]
    olcek = max(w, h) / TUVAL
    M, (W, H) = donusum(w, h, p)
    x0, y0, x1, y1 = roi or (0, 0, W, H)
    pay = math.ceil(55 * olcek)  # en geniş yumuşatmanın komşuluğu
    # 16'nın katına hizalı: _duzle'nin küçük kopyası bölge ve tam hesapta aynı ızgaraya düşer
    X0, Y0 = max(0, x0 - pay) // 16 * 16, max(0, y0 - pay) // 16 * 16
    X1, Y1 = min(W, (x1 + pay + 15) // 16 * 16), min(H, (y1 + pay + 15) // 16 * 16)
    M = _kaydir(-X0, -Y0) @ M
    gw, gh = X1 - X0, Y1 - Y0
    if not (np.allclose(M, np.eye(3)) and (gw, gh) == (w, h)):
        kaynak = _bukul(kaynak, M, (gw, gh), cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    im = np.multiply(kaynak, 1 / np.iinfo(kaynak.dtype).max, dtype=np.float32)

    # gren azaltmadan önce: ekrandaki kırmızı gösterimle aynı görüntüye bakar
    maskeler = [(grup_ciz(g, M, (gw, gh), (w, h), im) * np.float32(g[0]["guc"]), g[0]) for g in maske_gruplari(p["maskeler"] + _nokta_maskeleri(p))
                if not g[0]["gizli"] and g[0]["guc"] and (g[0]["egri"] or any(g[0]["ayar"].values()))]
    maske_egri = [(alan, t) for alan, m in maskeler if m["egri"] and (t := _egri_tablolari(m["egri"])) is not None]  # düz çizgi hâlindeki eğri iş yapmaz
    maskeler = [(alan, m["ayar"]) for alan, m in maskeler]
    maske_renk = [(alan, r) for alan, ayar in maskeler if (r := _bolge_hazirla(ayar)[0])]

    if p["sacak_mor"] or p["sacak_yesil"]:
        im = _sacak(im, p["sacak_mor"] / 100, p["sacak_yesil"] / 100, olcek)
    if p["gren_azalt"] or p["renk_gren"]:
        im = _gren_azalt(im, p["gren_azalt"] / 100, p["renk_gren"] / 100, olcek)
    for alan, ayar in maskeler:
        if ayar.get("gren_azalt"):
            im = im + (_gren_azalt(im, ayar["gren_azalt"] / 100, 0, olcek) - im) * alan[..., None]
        if ayar.get("bulanik"):
            im = _mercek(im, alan * (ayar["bulanik"] / 100), olcek)

    if p["cilt"]:
        im = _cilt(im, p["cilt"] / 100, olcek)
    if p["parilti"]:
        im = _parilti(im, p["parilti"] / 100, olcek)
    kal = _kalibrasyon(p)
    if kal is not None or p["kal_golge"]:
        im = _kalibre(im, kal, p["kal_golge"] / 100)

    def var(*adlar):
        return any(p[a] or any(m[1].get(a) for m in maskeler) for a in adlar)

    Y = cv2.cvtColor(im, cv2.COLOR_RGB2GRAY)
    genis = _duzle(Y, 25 * olcek, 0.01) if var("golge", "parlak", "netlik") else None
    ince = _duzle(Y, 4 * olcek, 0.003) if var("doku") else None
    bulanik = cv2.GaussianBlur(Y, (0, 0), max(0.3, 0.6 * olcek * 4 ** (p["kes_yari"] / 100))) if var("keskinlik") else None
    kenar = _kenar_agirligi(Y, p["kes_maske"] / 100, olcek) if bulanik is not None and p["kes_maske"] else None
    sis = None
    if var("sis"):
        k, y, m = cv2.split(im)
        sis = np.clip(_duzle(cv2.min(cv2.min(k, y), m), 25 * olcek, 0.01), 0, 1) * 0.85

    tablo = _egri_tablolari(p["egri"], p["beyaz"] / 100, p["siyah"] / 100, p["kontrast"] / 100)
    ht, hd, hp = (_ton_tablosu(p, t) for t in "tdp")
    bolge_renk, bolge_isik = _bolge_hazirla(p)
    lut = lut_tablosu(p["lut"]) if p["lut_guc"] else None
    cikti = np.empty_like(im)

    def serit(a, b):
        def deger(ad):
            """Genel ayar + o ayarı değiştiren maskeler, -1..1 ölçeğinde (pozlama EV)."""
            bol = 1 if ad == "pozlama" else 100
            v = p[ad] / bol
            for alan, ayar in maskeler:
                if ayar.get(ad):
                    v = v + alan[a:b] * (ayar[ad] / bol)
            return v

        c, y = im[a:b].copy(), Y[a:b]
        if sis is not None:
            d = (sis[a:b] * deger("sis"))[..., None]
            c = (c - d) / np.maximum(1 - d, 0.15)
        ek = np.float32(0)
        if var("netlik"):
            g = np.clip(genis[a:b], 0, 1)
            ek = ek + deger("netlik") * 3.2 * (y - g) * g * (1 - g)
        if ince is not None:
            ek = ek + deger("doku") * 1.2 * (y - ince[a:b])
        if bulanik is not None:
            k = np.asarray(deger("keskinlik"), np.float32)
            k = np.where(k > 0, 2.5 * k * (1 if kenar is None else kenar[a:b]), np.maximum(k, -1))  # eksi: en çok bulanık hâline iner
            ek = ek + k * (y - bulanik[a:b])
        if np.ndim(ek):
            c += ek[..., None]

        # Çarpanlar gama uzayında uygulanır: 2^(EV/2.2), doğrusal ışıkta 2^EV'ye denktir.
        kazanc = None
        if var("pozlama"):
            kazanc = np.exp2(np.asarray(deger("pozlama") / 2.2, np.float32))
        if var("golge", "parlak"):
            t = np.clip(genis[a:b] * (1 if kazanc is None else kazanc), 0, 1)
            k2 = np.exp2(0.8 * deger("golge") * (1 - t) ** 2 + 0.5 * deger("parlak") * t * t)
            kazanc = k2 if kazanc is None else kazanc * k2
        if kazanc is not None:
            c *= kazanc[..., None]
        if var("sicaklik", "ton"):
            s = np.asarray(deger("sicaklik"), np.float32)
            c[..., 0] *= np.exp2(0.35 * s)
            c[..., 2] *= np.exp2(-0.35 * s)
            c[..., 1] *= np.exp2(-0.25 * np.asarray(deger("ton"), np.float32))

        if any(m[1].get("beyaz") or m[1].get("siyah") for m in maskeler):  # genel ayarın payı tabloda
            c = _beyaz_siyah(c, *(np.asarray(deger(k) - p[k] / 100, np.float32)[..., None] for k in ("beyaz", "siyah"))).astype(np.float32)
        if any(m[1].get("kontrast") for m in maskeler):
            c = _kontrast(c, (deger("kontrast") - p["kontrast"] / 100)[..., None]).astype(np.float32)
        if tablo is not None:
            c = _tablo_uygula(c, tablo)
        np.clip(c, 0, 1, out=c)
        for alan, t in maske_egri:
            c += (_tablo_uygula(c, t) - c) * alan[a:b, :, None]

        if ht is not None or hd is not None or hp is not None or var("canlilik", "doygunluk"):
            hsv = cv2.cvtColor(c, cv2.COLOR_RGB2HSV)
            ton, doy = hsv[..., 0].astype(np.int32), hsv[..., 1].copy()
            if ht is not None:
                hsv[..., 0] = (hsv[..., 0] + 30 * ht[ton]) % 360
                c = cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB)
            k = np.maximum(1 + np.asarray(deger("doygunluk"), np.float32), 0)
            if var("canlilik"):
                k = k * (1 + deger("canlilik") * (1 - doy))
            if hd is not None:
                k = k * (1 + hd[ton])
            l = _parlaklik(c)[..., None]
            c = l + (c - l) * k[..., None]
            if hp is not None:
                c *= np.exp2(0.8 * hp[ton] * np.minimum(doy * 2, 1))[..., None]
        for alan, ayar in maskeler:
            if ayar.get("ton_kay"):  # karışım renkte yapılır: tonu ara değerlerden geçirmek kenarda gökkuşağı bırakırdı
                c = np.clip(c, 0, 1).astype(np.float32)
                hsv = cv2.cvtColor(c, cv2.COLOR_RGB2HSV)
                hsv[..., 0] = (hsv[..., 0] + ayar["ton_kay"]) % 360
                c = c + (cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB) - c) * alan[a:b, :, None]
        if bolge_renk or bolge_isik:
            c = _bolge_uygula(c, bolge_renk, bolge_isik, p["rb_denge"])
        for alan, renk in maske_renk:
            c = c + (_bolge_uygula(c, renk, []) - c) * alan[a:b, :, None]
        if lut is not None:
            c = np.clip(c, 0, 1)
            c = c + (lut_uygula(c, lut) - c) * (p["lut_guc"] / 100)
        if p["vinyet"] or p["gren"]:
            sx = np.arange(X0, X1, dtype=np.float32)[None] + 0.5
            sy = np.arange(Y0 + a, Y0 + b, dtype=np.float32)[:, None] + 0.5
            if p["vinyet"]:
                r2 = ((sx / W * 2 - 1) ** 2 + (sy / H * 2 - 1) ** 2) / 2
                c = c * np.exp2(1.4 * p["vinyet"] / 100 * r2 ** (1.5 * 4 ** (-p["vinyet_gen"] / 100)))[..., None]
            if p["gren"]:
                k = 2 / olcek / 3 ** (p["gren_boy"] / 100)
                mx, my = np.broadcast_arrays(sx * k % 1024, sy * k % 1024)
                n = cv2.remap(_gurultu(), mx.copy(), my.copy(), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
                c = c + (n * 0.09 * p["gren"] / 100)[..., None]
        cikti[a:b] = np.clip(c, 0, 1)

    list(_havuz.map(lambda a: serit(a, min(a + 128, gh)), range(0, gh, 128)))
    return cikti[y0 - Y0:y1 - Y0, x0 - X0:x1 - X0]


def kucult(im, uzun):
    h, w = im.shape[:2]
    if max(h, w) <= uzun:
        return im
    k = uzun / max(h, w)
    return cv2.resize(im, (max(1, round(w * k)), max(1, round(h * k))), interpolation=cv2.INTER_AREA)


def sekiz_bit(im):
    return (im * 255 + 0.5).astype(np.uint8)
