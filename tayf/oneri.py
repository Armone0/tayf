# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Korkut'un yardımcıları: hazır şablonlar, desenlerden şarkı düzeni kurma, geçmişteki adımın okunan adı. Arayüzü bilmez."""
import json

import beste
import besteci
import calgi
from beste import OLCU

# Şablon: tempo, salınım, (ritim grubu, ritim), kanallar (hazır ses, düzey, odaya gönderme)
SABLONLAR = {
    "Halk müziği": (96, 8, ("Usul", "Sofyan (4/4)"), (("Parmakla bas", 72, 0), ("Bağlama", 76, 35), ("Kabak kemane", 68, 45), ("Ney", 68, 55), ("Sıcak zemin", 54, 30))),
    "Türk sanat müziği": (84, 0, ("Usul", "Düyek (8/8)"), (("Ut", 74, 35), ("Klasik kemençe", 70, 50), ("Ney", 70, 55), ("Viyolonsel", 66, 40))),
    "Pop": (112, 0, ("Batı", "Pop"), (("Parmakla bas", 74, 0), ("Kuyruklu piyano", 70, 25), ("Sıcak zemin", 58, 30), ("Yumuşak solo", 66, 35))),
    "Rock grubu": (128, 0, ("Batı", "Rock"), (("Penayla bas", 76, 0), ("Distorsiyonlu gitar", 72, 20), ("Temiz elektro gitar", 68, 25), ("Org", 60, 20))),
    "Hip hop": (90, 20, ("Batı", "Hip hop"), (("808 bas", 78, 0), ("Elektrikli piyano", 68, 25), ("Kısa vuruş", 62, 30))),
    "House": (124, 0, ("Batı", "House"), (("Testere bas", 72, 0), ("Kısa vuruş", 66, 25), ("Gezen zemin", 58, 35), ("Süper testere", 62, 30))),
    "Film müziği": (76, 0, None, (("Solo kontrbas", 74, 40), ("Viyolonsel grubu", 72, 45), ("Keman grubu", 70, 50), ("Korno", 64, 45), ("Uzak koro", 60, 55), ("Kuyruklu piyano", 68, 40))),
}

ROLLER = ("davul", "bas", "akor", "ezgi")
ROL_ADI = {"davul": "Ritim", "bas": "Bas", "akor": "Akorlar", "ezgi": "Ezgi"}
VURMALI = {"Darbuka düm", "Darbuka tek", "Def", *calgi.HAZIR["Davul"]}
HEPSI = "davul bas akor ezgi"
# Bölüm: ad, ölçü sayısı, çalan roller, (varsa) o rolün ikinci deseni çalsın
BICIMLER = {
    "Şarkı": (("Giriş", 4, "akor", 0), ("Kıta", 8, "davul bas akor", 0), ("Nakarat", 8, HEPSI, 1), ("Kıta", 8, "davul bas akor", 0), ("Nakarat", 8, HEPSI, 1), ("Köprü", 4, "akor ezgi", 0),
              ("Nakarat", 8, HEPSI, 1), ("Bitiş", 4, "akor", 0)),
    "Türkü": (("Saz girişi", 4, "ezgi akor", 0), ("Söz", 8, "davul bas akor", 0), ("Ara saz", 4, HEPSI, 1), ("Söz", 8, "davul bas akor", 0), ("Ara saz", 4, HEPSI, 1), ("Bitiş", 2, "ezgi akor", 0)),
    "Dans": (("Giriş", 8, "davul", 0), ("Yükseliş", 8, "davul akor", 0), ("Doruk", 16, HEPSI, 1), ("Ara", 8, "akor ezgi", 0), ("Yükseliş", 8, "davul akor", 0), ("Doruk", 16, HEPSI, 1), ("Bitiş", 8, "davul bas", 0)),
    "Kat kat": (("Bir", 4, "akor", 0), ("İki", 4, "akor bas", 0), ("Üç", 8, "akor bas ezgi", 0), ("Dört", 8, HEPSI, 1), ("Bitiş", 4, "akor", 0)),
    "Kısa tanıtım": (("Giriş", 1, "akor davul", 0), ("Ana bölüm", 4, HEPSI, 1), ("Bitiş", 1, "akor", 0)),
}


def sablon(ad):
    """Şablondan yeni proje: kanallar, izler, oda yankısı, düzende duran hazır ritim (ritimsizde akorlar) ve doldurulacak boş desenler."""
    tempo, salinim, ritim, kanallar = SABLONLAR[ad]
    v = beste.bos()
    v.update(kanallar=[], tempo=tempo, salinim=salinim)
    for i, m in enumerate(v["mikser"][1:], 1):
        m["ad"] = f"İz {i}"
    d = v["desenler"][0]
    d["ad"] = ROL_ADI["davul" if ritim else "akor"]
    if ritim:
        uzun, sesler = besteci.ritim(*ritim)
        d["uzun"] = uzun
        if "(" in ritim[1]:
            d["olcu"] = [int(x) for x in ritim[1][ritim[1].index("(") + 1:-1].split("/")]
        for ses, notalar in sesler.items():
            k = beste.kanal_ekle(v, *calgi.hazir(ses), ses)
            d["nota"][str(k["id"])] = notalar
    oda = len(v["mikser"]) - 1
    v["mikser"][oda]["ad"] = "Oda"
    v["mikser"][oda]["efekt"].append(beste.efekt(v, "oda", kar=100, sure=24))
    for ses, duzey, gonder in kanallar:
        k = beste.kanal_ekle(v, *calgi.hazir(ses), ses)
        k["duzey"] = duzey
        if gonder and k["iz"]:
            v["mikser"][k["iz"]]["gonder"] = [[oda, gonder]]
    if not ritim:  # la minör, fa, do, sol
        no = {k["ad"]: str(k["id"]) for k in v["kanallar"]}
        akor = ((57, 60, 64), (53, 57, 60), (55, 60, 64), (55, 59, 62))
        d.update(uzun=4 * OLCU, nota={no["Keman grubu"]: [[i * OLCU, OLCU, p, 80, 0] for i, l in enumerate(akor) for p in l],
                                      no["Solo kontrbas"]: [[i * OLCU, OLCU, p, 84, 0] for i, p in enumerate((33, 29, 36, 31))]})
    for ad_ in (ROL_ADI["bas"], *([ROL_ADI["akor"]] if ritim else []), ROL_ADI["ezgi"]):
        beste.desen_ekle(v).update(ad=ad_, uzun=4 * OLCU)
    tur = max(1, 4 * OLCU // d["uzun"])
    v["parcalar"].append({"id": beste.yeni_no(v), "iz": 0, "bas": 0, "uzun": tur * d["uzun"], "ofset": 0, "desen": d["id"]})
    return v


# --- düzen önerisi ---

def rol(k, notalar):
    """Kanalın bu notalarla şarkıdaki işi: davul, bas, akor ya da ezgi."""
    if k["tur"] in calgi.KISA or k["ad"] in VURMALI:
        return "davul"
    perde = sorted(n[2] + k["perde"] for n in notalar)
    birlikte = len(notalar) / len({n[0] for n in notalar})
    return "akor" if birlikte >= 1.8 else "bas" if perde[len(perde) // 2] < 50 else "ezgi"


def rollere_ayir(v):
    """{rol: [desen no]}. Birkaç işi birden yapan desen, işlerine göre ayrı desenlere kopyalanır; kendisi durur."""
    c = {r: [] for r in ROLLER}
    kanallar = {str(k["id"]): k for k in v["kanallar"]}
    for d in list(v["desenler"]):
        l = {}
        for no, notalar in d["nota"].items():
            if notalar and no in kanallar:
                l.setdefault(rol(kanallar[no], notalar), []).append(no)
        if len(l) == 1:
            c[next(iter(l))].append(d["id"])
            continue
        for r in (r for r in ROLLER if r in l):
            ad = f"{d['ad']}: {ROL_ADI[r]}"
            nota = {no: d["nota"][no] for no in l[r]}
            y = next((x for x in v["desenler"] if x["ad"] == ad and x["nota"] == nota and x["uzun"] == d["uzun"]), None)  # öneri ikinci kez istenince yeniden kopyalama
            if not y:
                y = beste.desen_ekle(v, {**d, "nota": nota, "oto": d.get("oto", []) if r == next(iter(l)) else []})
                y["ad"] = ad
            c[r].append(y["id"])
    return c


def duzen_kur(v, bicim):
    """Desenleri bölüm bölüm yeni bir düzene dizer; eski düzen yerinde kalır. Bölümleri döndürür: [(ad, ölçü)]."""
    if not any(n for d in v["desenler"] for n in d["nota"].values()):
        raise ValueError("Önce bir desene nota ya da ritim yaz; öneri desenlerini dizer.")
    roller = {r: l for r, l in rollere_ayir(v).items() if l}
    olcu = beste.olcu(v)[1]
    beste.duzen_ekle(v)
    v["duzenler"][v["duzen"]]["ad"] = bicim
    v.update(parcalar=[], isaretler=[], dongu=None)
    izler = {r: i for i, r in enumerate(roller)}
    for r, i in izler.items():
        v["izler"][i]["ad"] = ROL_ADI[r]
    t = 0
    for ad, n, calan, ikinci in BICIMLER[bicim]:
        v["isaretler"].append([t, ad])
        for r in [r for r in roller if r in calan.split()] or roller:  # o işi yapan kanal yoksa bölüm boş kalmasın
            l = roller[r]
            v["parcalar"].append({"id": beste.yeni_no(v), "iz": izler[r], "bas": t, "uzun": n * olcu, "ofset": 0, "desen": l[min(ikinci, len(l) - 1)]})
        t += n * olcu
    return [(ad, n) for ad, n, *_ in BICIMLER[bicim]]


# --- geçmiş ---

ALANLAR = {"tempo": "Tempo", "salinim": "Salınım", "gam": "Gam", "dongu": "Döngü", "isaretler": "İşaretler", "tempolar": "Tempo değişimi", "denetim": "Denetçiler", "midi": "MIDI bağları", "olcu": "Ölçü",
           "duzen": "Başka düzen", "izler": "Düzen izleri", "makamlar": "Makamlar", "not": "Proje notları", "duzenler": "Düzenler", "sahne": "Sahne"}
KANAL = {"duzey": "düzey", "pan": "yön", "perde": "perde", "sessiz": "sustur", "solo": "yalnız çal", "iz": "mikser izi", "tur": "çalgı değişti", "ayar": "çalgı ayarı", "ad": "adı", "renk": "rengi", "katman": "katman"}
IZ = {"duzey": "düzey", "pan": "yön", "sessiz": "sustur", "solo": "yalnız çal", "cikis": "çıkış", "gonder": "gönderme", "gen": "genişlik", "ad": "adı"}


def _liste(a, b, ne, ad, ic):
    """Numaralı iki listenin farkı; yoksa None. ic(eski, yeni): aynı numaralı ama değişen öğenin adı."""
    A, B = {x["id"]: x for x in a}, {x["id"]: x for x in b}
    yeni, giden = [x for n, x in B.items() if n not in A], [x for n, x in A.items() if n not in B]
    if yeni or giden:
        l = yeni or giden
        return f"{ne} {'eklendi' if yeni else 'silindi'}: {ad(l[0])}" + (f" (+{len(l) - 1})" if len(l) > 1 else "")
    d = next(((A[n], x) for n, x in B.items() if A[n] != x), None)
    return ic(*d) if d else f"{ne} sırası" if [x["id"] for x in a] != [x["id"] for x in b] else None


def _alan(e, y, adlar):
    return next((adlar[k] for k in adlar if e.get(k) != y.get(k)), "ayar")


def fark(a, b):
    """a'dan b'ye geçen adımın adı."""
    import sesefekt
    kanal = {str(k["id"]): k["ad"] for k in (*a["kanallar"], *b["kanallar"])}

    def desen(e, y):
        for no in {**e["nota"], **y["nota"]}:
            x, z = e["nota"].get(no, []), y["nota"].get(no, [])
            if x != z:
                n = len(z) - len(x)
                return f"{y['ad']}, {kanal.get(no, 'kanal')}: {abs(n)} nota {'eklendi' if n > 0 else 'silindi'}" if n else f"{y['ad']}, {kanal.get(no, 'kanal')}: notalar değişti"
        return f"{y['ad']}: {'otomasyon' if e.get('oto') != y.get('oto') else 'uzunluk' if e['uzun'] != y['uzun'] else 'adı ya da rengi'}"
    if len(b.get("duzenler", ())) > max(len(a.get("duzenler", ())), 1):
        return "Düzen eklendi: " + b["duzenler"][b["duzen"]]["ad"]
    s = _liste(a["kanallar"], b["kanallar"], "Kanal", lambda k: k["ad"], lambda e, y: f"{y['ad']}: {_alan(e, y, KANAL)}")
    s = s or _liste(a["desenler"], b["desenler"], "Desen", lambda d: d["ad"], desen)
    if s:
        return s
    if len(a["mikser"]) != len(b["mikser"]):
        return "Mikser izi eklendi" if len(a["mikser"]) < len(b["mikser"]) else "Mikser izi silindi"
    for e, y in zip(a["mikser"], b["mikser"]):
        if e != y:
            return (e["efekt"] != y["efekt"] and _liste(e["efekt"], y["efekt"], f"{y['ad']}, efekt", sesefekt.adi, lambda p, q: f"{y['ad']}, {sesefekt.adi(q)}: {'açma kapama' if p['acik'] != q['acik'] else 'ayar'}")
                    or f"Mikser, {y['ad']}: {_alan(e, y, IZ)}")
    if a.get("duzen") != b.get("duzen"):
        return "Başka düzen açıldı"
    s = _liste(a["parcalar"], b["parcalar"], "Parça", lambda p: next((d["ad"] for d in (*b["desenler"], *a["desenler"]) if d["id"] == p.get("desen")), "Ses klibi"), lambda e, y: "Parça taşındı ya da boyu değişti")
    return s or next((f"{ad}" for k, ad in ALANLAR.items() if a.get(k) != b.get(k)), "Değişiklik")


def adimlar(gecmis, sakla):
    """Geçmişteki adımların adları. sakla: hesaplananlar {(önceki, sonraki): ad}; her adım bir kez okunur."""
    c, once = ["Açılış"], None
    for i in range(1, len(gecmis)):
        k = hash(gecmis[i - 1]), hash(gecmis[i])
        if k not in sakla:
            a = once[1] if once and once[0] == i - 1 else json.loads(gecmis[i - 1])
            b = json.loads(gecmis[i])
            sakla[k], once = fark(a, b), (i, b)
        c.append(sakla[k])
    return c
