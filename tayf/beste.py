# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Müzik projesi: kanallar, desenler, şarkı düzeni ve mikser. Dosyaya yazma, okuma, MIDI. Arayüzü bilmez.

Proje düz bir sözlüktür (v); geri alma onun kopyalarını saklar. Zaman birimi vuruş: bir dörtlük PPQ vuruş, bir adım ADIM vuruştur.
Nota: [başlangıç, uzunluk, perde, güç 1-127, pan -100..100, ince perde -100..100 sent, susturulmuş 0/1,
atlanma olasılığı 0-99, kayma süresi (vuruş; önceki notadan süzülerek gelir), VURUSLAR'daki yeri]; son beşi yoksa 0'dır.
Uzunluk 0 ise adım dizicinin adımıdır.
"""
import io
import json
import struct
import zipfile
from pathlib import Path

import numpy as np

import calgi
import derin
import dosya
import vst
import kayitli
import klip
import makam
import otomasyon
import ses
import modul
import sesefekt

PPQ, ADIM, OLCU = 96, 24, 384
SURUM, UZANTI = 9, ".tmz"
RENKLER = ("#e8a33d", "#35a66f", "#4f9fd8", "#d8695f", "#a77bd1", "#2e8c94", "#c9b458", "#d17ba8", "#7f9e5b", "#9ba3a1")
IZ_SAYISI, PARCA_IZI, EN_COK_EFEKT = 16, 20, 25
YENI_EFEKT = ("kayitoda", "cokbant", "parlat", "cizgi", "amfi", "oyun")  # 6. biçimle gelenler
DERIN_EFEKT = ("vokoder", "perdekay", "akort", "siklikkay", "eklenti")  # 7. biçimle gelenler
VURUSLAR = ("Kendiliğinden", "Aşağı", "Yukarı", "Bağlı", "Tarama", "Parmak")  # notanın 9. değeri
KES_GRUBU = 8  # kesme grubu sayısı; aynı gruptaki kanallar birbirini susturur


def kanal(no, ad, tur, ayar, iz=0):
    return {"id": no, "ad": ad, "renk": RENKLER[(no - 1) % len(RENKLER)], "tur": tur, "ayar": {**calgi.varsayilan(tur), **ayar},
            "duzey": 78, "pan": 0, "perde": 0, "sessiz": False, "solo": False, "iz": iz, "kes": tur == "davul"}


IZ_EK = {"gen": 100, "degis": False, "faz": False}  # genişlik (%), sağ sol yer değiştirir, faz ters


def iz(ad):
    return {"ad": ad, "duzey": 80, "pan": 0, "sessiz": False, "solo": False, "cikis": 0, "gonder": [], "efekt": [], **IZ_EK}


def bos():
    """Dört davul, bir bas ve bir piyano kanalı olan boş proje. 0. iz ana çıkıştır."""
    v = {"surum": 1, "tempo": 120, "salinim": 0, "sayac": 6, "gam": [0, "Yok"],
         "kanallar": [], "desenler": [{"id": 1, "ad": "Desen 1", "renk": RENKLER[0], "uzun": OLCU, "nota": {}}],
         "izler": [{"ad": f"İz {i + 1}", "sessiz": False} for i in range(PARCA_IZI)], "parcalar": [], "dongu": None,
         "mikser": [iz("Ana çıkış")] + [iz(f"İz {i}") for i in range(1, IZ_SAYISI + 1)]}
    for i, ad in enumerate(("Kick", "Trampet", "Kapalı zil", "Alkış", "Testere bas", "Piyano"), 1):
        tur, ayar = calgi.hazir(ad)
        v["kanallar"].append(kanal(i, ad, tur, ayar, i))
        v["mikser"][i]["ad"] = ad
    v["mikser"][0]["efekt"].append(efekt(v, "sinir"))
    return v


def ornek():
    """Açılışta duyulacak sekiz ölçülük örnek şarkı."""
    v = bos()
    v["tempo"], v["salinim"], v["gam"] = 104, 12, [9, "Minör"]
    for ad, kaynak in (("Bağlama", "Bağlama"), ("Sıcak zemin", "Sıcak zemin"), ("Darbuka düm", "Darbuka düm"), ("Darbuka tek", "Darbuka tek")):
        kanal_ekle(v, *calgi.hazir(kaynak), ad)
    ad_no = {k["ad"]: str(k["id"]) for k in v["kanallar"]}
    for ad, d in (("Trampet", 62), ("Kapalı zil", 42), ("Testere bas", 70), ("Piyano", 58), ("Bağlama", 74), ("Sıcak zemin", 60), ("Darbuka tek", 62), ("Darbuka düm", 72)):
        next(k for k in v["kanallar"] if k["ad"] == ad)["duzey"] = d

    def adimlar(s, guc=100):
        return [[i * ADIM, 0, 60, guc if c == "x" else 60, 0] for i, c in enumerate(s) if c != "."]
    akor = ((57, 60, 64), (53, 57, 60), (48, 55, 64), (55, 59, 62))  # la minör, fa, do, sol
    ritim, bas_, akorlar, ezgi = v["desenler"][0], desen_ekle(v), desen_ekle(v), desen_ekle(v)
    ritim.update(ad="Ritim", nota={ad_no["Kick"]: adimlar("x.....x.x......."), ad_no["Trampet"]: adimlar("....x.......x..o"), ad_no["Kapalı zil"]: adimlar("x.o.x.o.x.o.x.oo"),
                                   ad_no["Darbuka düm"]: adimlar("x.....x...x....."), ad_no["Darbuka tek"]: adimlar("..o.x..o..o.x.o.")})
    bas_.update(ad="Bas", uzun=4 * OLCU, nota={ad_no["Testere bas"]: [[o * OLCU + a * ADIM, 2 * ADIM if a != 6 else ADIM, akor[o][0] - 12 * (akor[o][0] > 50) + p, 100, 0]
                                                                   for o in range(4) for a, p in ((0, 0), (3, 0), (6, 0), (8, 0), (11, 7), (14, 0))]})
    akorlar.update(ad="Akorlar", uzun=4 * OLCU, nota={ad_no["Sıcak zemin"]: [[o * OLCU, OLCU - 6, p, 84, 0] for o in range(4) for p in akor[o]],
                                                     ad_no["Piyano"]: [[o * OLCU + a * ADIM, 3 * ADIM, p + 12, 78 - 6 * (a > 0), 0] for o in range(4) for a in (0, 6, 12) for p in akor[o]]})
    ezgi.update(ad="Ezgi", uzun=4 * OLCU, nota={ad_no["Bağlama"]: [[b * ADIM, u * ADIM, p, 104, 0] for b, u, p in (
        (0, 3, 69), (3, 1, 71), (4, 2, 72), (6, 2, 71), (8, 4, 69), (12, 2, 67), (14, 2, 69), (16, 4, 65), (20, 2, 67), (22, 2, 69), (24, 6, 72), (30, 2, 71),
        (32, 3, 67), (35, 1, 69), (36, 2, 71), (38, 2, 72), (40, 4, 74), (44, 4, 72), (48, 2, 71), (50, 2, 69), (52, 4, 67), (56, 2, 69), (58, 2, 71), (60, 4, 67))]})
    for i, (d, olculer) in enumerate(((ritim, range(8)), (bas_, (0, 4)), (akorlar, (0, 4)), (ezgi, (4,)))):
        for o in olculer:
            v["parcalar"].append({"id": yeni_no(v), "iz": i, "bas": o * OLCU, "uzun": d["uzun"], "ofset": 0, "desen": d["id"]})
        v["izler"][i]["ad"] = d["ad"]
    for i, k in enumerate(v["kanallar"][6:], 7):
        k["iz"] = i
        v["mikser"][i]["ad"] = k["ad"]
    M = {m["ad"]: m for m in v["mikser"]}
    oda = next(m for m in v["mikser"][1:] if not any(k["iz"] == v["mikser"].index(m) for k in v["kanallar"]))
    oda["ad"] = "Oda"
    oda["efekt"].append(efekt(v, "oda", kar=100, sure=24))
    for ad, g in (("Bağlama", 45), ("Piyano", 35), ("Sıcak zemin", 40), ("Trampet", 18), ("Darbuka tek", 25)):
        M[ad]["gonder"] = [[v["mikser"].index(oda), g]]
    M["Bağlama"]["efekt"].append(efekt(v, "yanki", kar=22, geri=30))
    M["Sıcak zemin"]["efekt"].append(efekt(v, "komp", esik=-34, oran=6, a=2, r=160, yan=1))
    M["Testere bas"]["efekt"].append(efekt(v, "komp", esik=-30, oran=4, a=2, r=120, yan=1))
    M["Piyano"]["efekt"].append(efekt(v, "eko", ak=180))
    return v


# --- düzenleme yardımcıları ---

def nota_al(n, i):
    """Notanın i. değeri; sonradan eklenen değerler eski notalarda yoktur."""
    return n[i] if i < len(n) else 0


def nota_yaz(n, i, x):
    if x or i < len(n):
        n.extend([0] * (i + 1 - len(n)))
        n[i] = x


def yeni_no(v):
    v["sayac"] += 1
    return v["sayac"]


def efekt(v, tur, /, yan=0, **ayar):
    """yan: yan zincirin dinlediği mikser izi; 0 kendisi."""
    if tur == "modul" and "graf" not in ayar:
        ayar["graf"] = modul.bos(lambda: yeni_no(v))
    return {"id": yeni_no(v), "tur": tur, "acik": True, "yan": yan, "kar": 100, "ayar": {**sesefekt.varsayilan(tur), **ayar}}


def efekt_sesleri(efektler):
    """Efektlerin kullandığı kayıtların adları."""
    return {e["ayar"]["ses"] for _, e in sesefekt.efektler({"mikser": [{"efekt": efektler}]}) if e["ayar"].get("ses")}


def efekt_denetle(e):
    """Dosyadan gelen efekt, güvenilir hâliyle; bilinmeyen türse None."""
    if e["tur"] not in sesefekt.EFEKTLER:
        return None
    a = _sinirla(e["ayar"], sesefekt.EFEKTLER[e["tur"]].AYARLAR)
    if e["tur"] == "eklenti":
        a.update(eklenti_denetle(e["ayar"]))
    if e["tur"] == "kayitoda" and e["ayar"].get("ses"):
        a["ses"] = str(e["ayar"]["ses"])
    if e["tur"] == "modul":
        a["graf"] = modul.denetle(e["ayar"]["graf"], efekt_denetle)
        if e["ayar"].get("ad"):
            a["ad"] = str(e["ayar"]["ad"])[:60]
    k = e.get("kar", 100)
    _sayi(k, 0, 100)
    return {**e, "acik": bool(e["acik"]), "kar": k, "ayar": a}


def _derin(v):
    """7. biçimle gelen çalgı ya da efekt var mı."""
    return (any(t in derin.AYARLAR or t == "eklenti" for k in v["kanallar"] for t in (k["tur"], *(p["tur"] for p in k["ayar"].get("pedler", ()))))
            or any(e["tur"] in DERIN_EFEKT for _, e in sesefekt.efektler(v)))


def _gercek(v):
    """9. biçimle gelen gerçek çalgı var mı."""
    return any(t in calgi.GERCEK for k in v["kanallar"] for t in (k["tur"], *(p["tur"] for p in k["ayar"].get("pedler", ()))))


def _yeni_mikser(v):
    """Mikserde 5. biçimi okuyan Tayf'ın bilmediği bir şey var mı."""
    return any(any(m.get(k, x) != x for k, x in IZ_EK.items()) or len(m["efekt"]) > 10
               or any(e["tur"] in YENI_EFEKT or e.get("kar", 100) != 100 or e["ayar"].get("b4") or e["ayar"].get("b5") for e in m["efekt"]) for m in v["mikser"])


def bos_iz(v):
    """Hiçbir kanalın kullanmadığı ilk mikser izi; yoksa ana çıkış."""
    dolu = {k["iz"] for k in v["kanallar"]} | {g[0] for m in v["mikser"] for g in m["gonder"]}
    return next((i for i in range(1, len(v["mikser"])) if i not in dolu and not v["mikser"][i]["efekt"]), 0)


def kanal_ekle(v, tur, ayar, ad):
    i = bos_iz(v)
    k = kanal(yeni_no(v), ad, tur, ayar, i)
    if i:
        v["mikser"][i]["ad"] = ad
    v["kanallar"].append(k)
    return k


def kanal_sil(v, no):
    v["kanallar"] = [k for k in v["kanallar"] if k["id"] != no]
    for k in v["kanallar"]:
        if no in k.get("katman", ()):
            k["katman"].remove(no)
    for d in v["desenler"]:
        d["nota"].pop(str(no), None)


def desen_ekle(v, kopya=None):
    no = yeni_no(v)
    d = json.loads(json.dumps(kopya)) if kopya else {"uzun": OLCU, "nota": {}}
    d.update(id=no, ad=f"{kopya['ad']} kopya" if kopya else f"Desen {len(v['desenler']) + 1}", renk=RENKLER[len(v["desenler"]) % len(RENKLER)])
    v["desenler"].append(d)
    return d


def oto_deseni(v, h, bas, uzun):
    """h hedefinin otomasyonu için boş bir desen ve düzende boş bir ize konan parçası."""
    d = desen_ekle(v)
    d.update(ad=otomasyon.ad(v, h)[:40], uzun=uzun)
    iz = next((i for i in range(len(v["izler"])) if not any(p["iz"] == i for p in v["parcalar"])), None)
    if iz is None:
        v["izler"].append({"ad": f"İz {len(v['izler']) + 1}", "sessiz": False})
        iz = len(v["izler"]) - 1
    v["parcalar"].append({"id": yeni_no(v), "iz": iz, "bas": bas, "uzun": uzun, "ofset": 0, "desen": d["id"]})
    return d


def desen_sil(v, no):
    if len(v["desenler"]) > 1:
        v["desenler"] = [d for d in v["desenler"] if d["id"] != no]
        for x in (v, *v.get("duzenler", ())):
            x["parcalar"] = [p for p in x.get("parcalar", ()) if p.get("desen") != no]
        if v.get("sahne"):
            v["sahne"]["hucre"] = [h for h in v["sahne"]["hucre"] if h.get("desen") != no]


def parca_bol(p, t, v=None):
    """Parçayı t vuruşunda ikiye böler, sağda kalanı (no'suz) döndürür; t içinde değilse None. Ses klibi için v gerekir."""
    n = t - p["bas"]
    if 0 < n < p["uzun"]:
        yeni = {**p, "bas": t, "uzun": p["uzun"] - n, "ofset": p["ofset"] + n}
        if "klip" in p:
            yeni["ofset"], yeni["klip"] = 0, {**p["klip"], "bas": klip_yeri(v, p, t), "giris": 0}
            p["klip"] = {**p["klip"], "cikis": 0}
        p["uzun"] = n
        return yeni


def klip_yeri(v, p, t):
    """Şarkının t vuruşunda klibin kaydının kaçıncı saniyesi çalar."""
    return p["klip"]["bas"] + (saniye(v, t) - saniye(v, p["bas"])) * klip.oran(p["klip"], tempo(v, p["bas"]))


def vurus_bul(v, sn):
    """saniye()'nin tersi."""
    if not v.get("tempolar"):
        return sn * v["tempo"] * PPQ / 60
    az, cok = 0.0, sn * 400 * PPQ / 60
    for _ in range(50):
        o = (az + cok) / 2
        az, cok = (o, cok) if saniye(v, o) < sn else (az, o)
    return cok


def klip_boyu(v, p, sn):
    """Kaydın sn saniyesi p'nin yerinde kaç vuruş sürer."""
    return max(1, round(vurus_bul(v, saniye(v, p["bas"]) + sn / klip.oran(p["klip"], tempo(v, p["bas"]))) - p["bas"]))


def klip_ekle(v, k, iz, bas, sn):
    """Kaydın sn saniyelik yerini düzene koyar; parçayı döndürür."""
    p = {"id": yeni_no(v), "iz": iz, "bas": int(bas), "uzun": 1, "ofset": 0, "klip": k}
    p["uzun"] = klip_boyu(v, p, sn)
    v["parcalar"].append(p)
    return p


def klip_yaz(v, p, sure, **ayar):
    """Klibin ayarlarını değiştirir. Hız değişince parça, kaydın aynı yerini kaplayacak kadar uzar ya da kısalır. sure: kaydın saniyesi."""
    k, son = p["klip"], klip_yeri(v, p, p["bas"] + p["uzun"])
    if ayar.get("ters", k["ters"]) != k["ters"]:
        k["bas"] = max(0.0, sure - son)
    r = klip.oran(k, 120), klip.oran({**k, "uy": 0}, 120)
    boy = son - klip_yeri(v, p, p["bas"])
    k.update(ayar)
    if r != (klip.oran(k, 120), klip.oran({**k, "uy": 0}, 120)):
        p["uzun"] = klip_boyu(v, p, boy)


def calinanlar(v):
    """Düzende susturulmamış parçalar."""
    solo = [i for i, z in enumerate(v["izler"]) if z.get("solo")]
    return [p for p in v["parcalar"] if not (p.get("sessiz") or v["izler"][p["iz"]]["sessiz"] or solo and p["iz"] not in solo)]


def parca_ayir(v, p):
    """Parçaya desenin kendi kopyasını verir; artık öbür parçaları değiştirmeden düzenlenir."""
    d = desen_ekle(v, bul(v["desenler"], p["desen"]))
    p["desen"] = d["id"]
    return d


def olcu(v, d=None):
    """(bir vuruşun, bir ölçünün boyu): desenin kendi ölçüsü yoksa şarkınınki. 7/8'de vuruş sekizliktir."""
    pay, payda = d and d.get("olcu") or v.get("olcu") or (4, 4)
    return OLCU // payda, pay * OLCU // payda


def tempo(v, t):
    """Şarkının t vuruşundaki temposu. v["tempolar"]: [[vuruş, tempo, geçiş]]; geçiş 1 ise tempo o değere yavaş yavaş varır."""
    b0, x0 = 0, v["tempo"]
    for b, x, gecis in v.get("tempolar", ()):
        if t < b:
            return x0 + (x - x0) * (t - b0) / (b - b0) if gecis else x0
        b0, x0 = b, x
    return x0


def saniye(v, t):
    """Şarkının başından t vuruşuna kadar geçen süre."""
    s, b0, x0 = 0.0, 0, v["tempo"]
    for b, x, gecis in [*v.get("tempolar", ()), [t, None, 0]]:
        son = min(b, t)
        if son > b0:
            x1 = tempo(v, son) if gecis else x0
            s += (son - b0) / PPQ * 60 * (np.log(x1 / x0) / (x1 - x0) if abs(x1 - x0) > 1e-6 else 1 / x0)
        if b >= t:
            break
        b0, x0 = b, x
    return float(s)


# --- düzenler: aynı desenlerle birkaç ayrı şarkı dizilişi ---

DUZEN = {"parcalar": [], "izler": None, "dongu": None, "isaretler": [], "tempolar": []}


def _duzen_al(v):
    return json.loads(json.dumps({a: v.get(a, x) for a, x in DUZEN.items()}))


def duzen_sec(v, i):
    """i. düzeni açar. Açık düzen projenin kendisinde durur, öbürleri v["duzenler"]de bekler."""
    l = v.setdefault("duzenler", [{"ad": "Düzen 1"}])
    l[v.get("duzen", 0)].update(_duzen_al(v))
    v.update(json.loads(json.dumps({a: l[i][a] for a in DUZEN})), duzen=i)


def duzen_ekle(v, kopya=False):
    l = v.setdefault("duzenler", [{"ad": "Düzen 1"}])
    y = {**_duzen_al(v), "ad": f"Düzen {len(l) + 1}"}
    if not kopya:
        y.update({a: x for a, x in _duzen_al({}).items() if a != "izler"})
    l.append(y)
    duzen_sec(v, len(l) - 1)


def duzen_sil(v):
    """Açık düzeni siler; sonuncusu silinmez."""
    l, i = v.get("duzenler", []), v.get("duzen", 0)
    if len(l) > 1:
        yeni = i - 1 if i else 1
        duzen_sec(v, yeni)
        del l[i]
        v["duzen"] = max(0, i - 1)


def bul(liste, no):
    return next((x for x in liste if x["id"] == no), None)


def sarki_sonu(v):
    """Son parçanın bittiği vuruş, ölçüye yuvarlanmış."""
    son = max((p["bas"] + p["uzun"] for p in v["parcalar"]), default=0)
    o = olcu(v)[1]
    return -(-son // o) * o


def baglar(v, i):
    """i. izin sesinin gittiği izler."""
    m = v["mikser"][i]
    return ([m["cikis"]] if i else []) + [g[0] for g in m["gonder"]]


def yan_kaynaklar(v, i):
    return [e["yan"] for e in v["mikser"][i]["efekt"] if e["yan"] and sesefekt.EFEKTLER[e["tur"]].YAN]


def sira(v):
    """Mikser izlerinin işlenme sırası: her iz, sesini aldığı izlerden sonra gelir. Halka oluştuysa ValueError."""
    n = len(v["mikser"])
    once = [set() for _ in range(n)]
    for i in range(n):
        for h in baglar(v, i):
            once[h].add(i)
        for y in yan_kaynaklar(v, i):
            if y != i:
                once[i].add(y)
    c = []
    while len(c) < n:
        hazir = [i for i in range(n - 1, -1, -1) if i not in c and not once[i] - set(c)]
        if not hazir:
            raise ValueError("İzler birbirine halka biçiminde bağlanamaz.")
        c += hazir
    return c


# --- çalınacak notalar ---

def _salla(t, s):
    return t + ADIM * min(s, 140) / 100 * 2 / 3 if s and t % (2 * ADIM) == ADIM else t


def _bicem(n, onceki, tur):
    """Notanın çalınışı: (vuruş, önceki notanın perde farkı, kayma süresi) ya da (). Neyde öncekine bitişik nota da bağlıdır."""
    vurus, kay, fark = nota_al(n, 9) if tur in calgi.BICEMLI else 0, nota_al(n, 8), 0
    if onceki and (kay or tur == "ney" and onceki[0] + (onceki[1] or ADIM) >= n[0] - 6):
        fark = round(onceki[2] + nota_al(onceki, 5) / 100 - n[2] - nota_al(n, 5) / 100, 2)
    if tur == "baglama" and not vurus:  # el kendiliğinden vuruşta aşağı, arada yukarı gider
        vurus = 1 + round(n[0] / ADIM) % 2
    return (vurus, fark, kay if fark else 0) if vurus or fark else ()


def desen_olaylari(v, d):
    """Desenin notaları: (başlangıç, uzunluk, kanal no, perde, güç, pan, atlanma olasılığı, çalınış). Kanalın notaları katmanındaki kanallarda da çalar.
    Çalınış, yalnız kayan notada ve vuruş biçimini bilen çalgıda doludur."""
    c, kanallar = [], {str(k["id"]): k for k in v["kanallar"]}
    for no, l in d["nota"].items():
        k = kanallar.get(no, {})
        s = v["salinim"] * k.get("salinim", 100) / 100
        hedef = [(h, kanallar.get(str(h), {}).get("tur")) for h in (int(no), *k.get("katman", ()))]
        bicemli, onceki, simdi = any(tur in calgi.BICEMLI for _, tur in hedef), None, None
        for n in sorted(l, key=lambda n: n[0]) if bicemli or any(len(n) > 8 for n in l) else l:
            if n[0] < d["uzun"] and not nota_al(n, 6):
                o = n[2] + nota_al(n, 5) / 100 if nota_al(n, 5) else n[2], n[3], n[4], nota_al(n, 7)
                if simdi and simdi[0] < n[0]:
                    onceki = simdi
                simdi, bic = n, bicemli or nota_al(n, 8)
                c += [(_salla(n[0], s), n[1] or ADIM, h, *o, _bicem(n, onceki, tur) if bic else ()) for h, tur in hedef]
    return c


def sarki_olaylari(v):
    """Düzendeki bütün parçaların notaları. Parça desenden uzunsa desen tekrarlanır; parçanın sonunu aşan nota kesilir."""
    c = []
    hazir = {d["id"]: (d["uzun"], desen_olaylari(v, d)) for d in v["desenler"]}
    for p in calinanlar(v):
        if p.get("desen") not in hazir:
            continue
        uzun, olaylar = hazir[p["desen"]]
        for tur in range(p["ofset"] // uzun, (p["ofset"] + p["uzun"] - 1) // uzun + 1):
            kay = tur * uzun - p["ofset"]
            for b, u, *g in olaylar:
                if 0 <= b + kay < p["uzun"]:
                    c.append((p["bas"] + b + kay, min(u, p["uzun"] - b - kay), *g))
    return c


# --- dosya ---

def klipler(v):
    """Projedeki bütün ses klipleri: açık düzende, öbür düzenlerde ve sahnede."""
    return [p["klip"] for x in (v, *v.get("duzenler", ())) for p in x.get("parcalar") or () if "klip" in p] + [h["klip"] for h in (v.get("sahne") or {}).get("hucre", ()) if "klip" in h]


def kullanilan(v):
    """Projenin kullandığı kayıtların adları."""
    return {s for k in v["kanallar"] for s in calgi.sesleri(k["tur"], k["ayar"])} | {s for m in v["mikser"] for s in efekt_sesleri(m["efekt"])} | {k["ses"] for k in klipler(v)}


def kayit_adlandir(v, eski, yeni):
    """Kaydı kullanan her yere yeni adını yazar."""
    for k in v["kanallar"]:
        k["ayar"] = calgi.sesleri_degistir(k["tur"], k["ayar"], {eski: yeni})
    for a in (*(e["ayar"] for _, e in sesefekt.efektler(v)), *klipler(v)):
        if a.get("ses") == eski:
            a["ses"] = yeni


def kaydet(v, ornekler, yol):
    """Proje ve kullandığı ses dosyaları tek dosyada durur; taşınınca bozulmaz."""
    b = io.BytesIO()
    sesler = kullanilan(v)
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        boy = max((len(n) for d in v["desenler"] for l in d["nota"].values() for n in l), default=5)  # eski Tayf bunları okuyamaz, "daha yeni" desin
        surum = 9 if _gercek(v) else 8 if any(e["tur"] == "modul" for _, e in sesefekt.efektler(v)) else 7 if _derin(v) else 6 if _yeni_mikser(v) else 5 if any(k["tur"] in ("kayit", "kit") for k in v["kanallar"]) else 4 if klipler(v) else 3 if boy > 8 or any(k["tur"] in calgi.BICEMLI for k in v["kanallar"]) else 2 if boy > 5 else 1
        z.writestr("beste.json", json.dumps({**v, "surum": surum}, ensure_ascii=False))
        for ad, x in ornekler.items():
            if ad in sesler:
                z.writestr(f"ses/{ad}.wav", ses.wav_bayt(x, 32), zipfile.ZIP_STORED)
    dosya.bayt_yaz(yol, b.getvalue())


def _sinirla(ayar, tanim):
    """Bilinmeyen anahtarı atar, eksik ya da sınır dışı değeri düzeltir."""
    c = {}
    for ad, _, *g in tanim:
        x = ayar.get(ad, g[-1])
        if isinstance(g[0], tuple):
            c[ad] = x if x in g[0] else g[-1]
        else:
            c[ad] = min(max(x, g[0]), g[1]) if type(x) in (int, float) and x == x else g[-1]
    return c


def eklenti_denetle(a):
    """Eklentinin yeri, adı, saklanan durumu ve denetimlerin bağlandığı ayarlar."""
    bag = a.get("bag") or []
    return {"yol": str(a.get("yol", "")), "ad": str(a.get("ad", ""))[:200], "durum": str(a.get("durum", "")), "bag": [str(x) for x in bag[:vst.DENETIM]] + [""] * (vst.DENETIM - len(bag))}


def calgi_denetle(tur, ayar):
    """Dosyadan gelen çalgı ayarları, güvenilir hâliyle."""
    a = _sinirla(ayar, calgi.AYARLAR[tur])
    if tur in ("ornek", "kayit"):
        a["ses"] = str(ayar.get("ses", ""))
    if tur == "eklenti":
        a.update(eklenti_denetle(ayar))
    if tur in derin.SESLI and ayar.get("ses"):
        a["ses"] = str(ayar["ses"])
    if tur == "topla" and ayar.get("cubuk"):
        a["cubuk"] = [_sayi(x, 0, 100) for x in ayar["cubuk"][:derin.CUBUK]] + [0] * (derin.CUBUK - len(ayar["cubuk"]))
    if tur == "kayit":
        a["bolge"] = kayitli.denetle(ayar.get("bolge", []))
    if tur == "kit":
        a["pedler"] = []
        for p in ayar["pedler"][:calgi.PEDLER]:
            if p["tur"] == "kit" or p["tur"] and p["tur"] not in calgi.AYARLAR:
                raise ValueError("ped")
            a["pedler"].append({"ad": str(p["ad"])[:40], "tur": p["tur"], "ayar": calgi_denetle(p["tur"], p["ayar"]) if p["tur"] else {}, "perde": _sayi(p["perde"], -48, 48),
                                "duzey": _sayi(p["duzey"], 0, 125), "pan": _sayi(p["pan"], -100, 100), "grup": _sayi(p["grup"], 0, KES_GRUBU)})
    return a


def _sayi(x, az, cok):
    if type(x) not in (int, float) or not az <= x <= cok:
        raise ValueError(x)
    return x


def _tam(d, anahtar, az, cok):
    """Sıra numarası ve süre gibi tam sayı olması gereken alan; 4.0 gibi yazılmışsa 4 olur."""
    d[anahtar] = round(_sayi(d[anahtar], az, cok))


def _olcu_denetle(x):
    if x.get("olcu"):
        pay, payda = x["olcu"]
        if payda not in (2, 4, 8, 16) or type(pay) is not int:
            raise ValueError(x["olcu"])
        _sayi(pay, 1, 32)


def _duzen_denetle(x):
    if not x["izler"]:
        raise ValueError("iz yok")
    for p in x["parcalar"]:
        _tam(p, "bas", 0, 1e8), _tam(p, "uzun", 1, 1e8), _tam(p, "ofset", 0, 1e8), _tam(p, "iz", 0, len(x["izler"]) - 1)
        if "klip" in p:
            p["klip"] = klip.denetle(p["klip"])
    for t, ad in x.get("isaretler", ()):
        _sayi(t, 0, 1e8), ad[:0]
    for t, b, g in x.get("tempolar", ()):
        _sayi(t, 1, 1e8), _sayi(b, 20, 400), _sayi(g, 0, 1)
    if x.get("tempolar"):
        x["tempolar"].sort()
    if x["dongu"]:
        _sayi(x["dongu"][0], 0, 1e8), _sayi(x["dongu"][1], x["dongu"][0] + 1, 1e8)


def kanal_denetle(k):
    """Dosyadan gelen kanalın kendi alanları; iz ve katman projeye göre ayrıca sınanır."""
    if k["tur"] not in calgi.AYARLAR:
        raise ValueError("bilinmeyen çalgı")
    k["ayar"] = calgi_denetle(k["tur"], k["ayar"])
    _sayi(k["duzey"], 0, 125), _sayi(k["pan"], -100, 100), _sayi(k["perde"], -48, 48)
    _sayi(k.get("salinim", 100), 0, 200), _sayi(k.get("kesgrup", 0), 0, KES_GRUBU)
    k.update(grup=str(k["grup"])[:30]) if "grup" in k else None


def denetle(v):
    """Dosyadan gelen projeyi doğrular; motorun güvenebileceği hâle getirir. Yanlışsa hata verir."""
    if v["surum"] > SURUM:
        raise ValueError("Bu proje daha yeni bir Tayf ile yapılmış.")
    _sayi(v["tempo"], 20, 400), _sayi(v["salinim"], 0, 100), _sayi(v["sayac"], 0, 1e9)
    n = len(v["mikser"])
    if not 1 <= n <= 200 or not v["desenler"] or not v["izler"]:
        raise ValueError("eksik bölüm")
    for k in v["kanallar"]:
        kanal_denetle(k)
        _tam(k, "iz", 0, n - 1)
        if k.get("katman"):
            k["katman"] = [x for x in k["katman"] if x != k["id"] and bul(v["kanallar"], x)]
    _olcu_denetle(v)
    for d in v["desenler"]:
        _olcu_denetle(d)
        _tam(d, "uzun", ADIM, OLCU * 256)
        for l in d["nota"].values():
            for b, u, p, g, y, *ek in l:
                if len(ek) > 5 or len(ek) > 4 and ek[4] not in range(len(VURUSLAR)) or len(ek) > 1 and ek[1] not in (0, 1):
                    raise ValueError(ek)
                _sayi(ek[3] if len(ek) > 3 else 0, 0, OLCU), _sayi(ek[2] if len(ek) > 2 else 0, 0, 99), _sayi(ek[0] if ek else 0, -100, 100), _sayi(b, 0, 1e7), _sayi(u, 0, 1e7), _sayi(p, 0, 127), _sayi(g, 1, 127), _sayi(y, -100, 100)
    if "makamlar" in v:
        v["makamlar"] = [makam.denetle(m) for m in v["makamlar"]][:100]
    otomasyon.denetle(v)
    if v.get("sahne"):
        import sahne
        sahne.denetle(v)
    if "not" in v:
        v["not"] = str(v["not"])[:20000]
    _duzen_denetle(v)
    if v.get("duzenler"):
        _tam(v, "duzen", 0, len(v["duzenler"]) - 1)
        for i, x in enumerate(v["duzenler"]):
            x["ad"] = str(x["ad"])[:40]
            if i != v["duzen"]:
                _duzen_denetle(x)
    for i, m in enumerate(v["mikser"]):
        _sayi(m["duzey"], 0, 125), _sayi(m["pan"], -100, 100), _tam(m, "cikis", 0, n - 1)
        for g in m["gonder"]:
            _tam(g, 0, 0, n - 1), _sayi(g[1], 0, 100)
        for k, x in IZ_EK.items():
            m.setdefault(k, x)
        _sayi(m["gen"], 0, 200)
        m["degis"], m["faz"] = bool(m["degis"]), bool(m["faz"])
        m["efekt"] = [e for e in map(efekt_denetle, m["efekt"]) if e][:EN_COK_EFEKT]
        for e in m["efekt"]:
            _tam(e, "yan", 0, n - 1)
    sira(v)
    return v


def ac(yol):
    """(proje, ses dosyaları)"""
    try:
        with zipfile.ZipFile(yol) as z:
            v = denetle(json.loads(z.read("beste.json")))
            o = {}
            for ad in z.namelist():
                if ad.startswith("ses/"):
                    o[ad[4:-4]] = ses.wav_oku(io.BytesIO(z.read(ad)))
    except (KeyError, TypeError, IndexError, zipfile.BadZipFile, json.JSONDecodeError, AttributeError) as e:
        raise ValueError("Bu dosya bozuk ya da Tayf'ın müzik projesi değil.") from e
    return v, o


# --- MIDI ---

def _degisken(n):
    b = [n & 127]
    while n := n >> 7:
        b.append(n & 127 | 128)
    return bytes(b[::-1])


def midi_yaz(yol, v, sarki=True, desen=None):
    """Notaları standart MIDI dosyasına yazar; her kanal ayrı izdir. Davul kanalları 10. MIDI kanalına gider."""
    olay = sarki_olaylari(v) if sarki else desen_olaylari(v, desen)
    pay, payda = (desen or {}).get("olcu") or v.get("olcu") or (4, 4)
    bas, son = b"\x00\xff\x58\x04" + bytes([pay, payda.bit_length() - 1, 24, 8]), 0
    degisim = {0: v["tempo"]}
    for i, (t, x, gecis) in enumerate(v.get("tempolar", ()) if sarki else ()):  # MIDI'de geçiş yok: vuruş vuruş yazılır
        once = v["tempolar"][i - 1][0] if i else 0
        degisim.update({y: tempo(v, y) for y in range(once + PPQ, t, PPQ)} if gecis else {})
        degisim[t] = x
    for t, x in sorted(degisim.items()):
        bas += _degisken(t - son) + b"\xff\x51\x03" + round(6e7 / x).to_bytes(3, "big")
        son = t
    izler = [bas + b"\x00\xff\x2f\x00"]
    davul = {"Kick": 36, "Trampet": 38, "Alkış": 39, "Kapalı zil": 42, "Açık zil": 46, "Tom": 45, "Kenar": 37, "Çıngırak": 56, "Zil (ride)": 51, "Çarpma zili": 49, "Marakas": 70}
    for i, k in enumerate(v["kanallar"]):
        s = []
        for b, u, no, p, g, *_ in olay:
            if no == k["id"]:
                ped = calgi.ped(k["ayar"], p + k["perde"]) if k["tur"] == "kit" else k
                p = davul.get(ped["ayar"].get("tur"), 60) if ped and ped["tur"] == "davul" else min(127, max(0, round(p) + k["perde"]))
                s += [(round(b), 1, p, g), (max(round(b + u), round(b) + 1), 0, p, 0)]
        if not s:
            continue
        kan, son = 9 if k["tur"] in calgi.KISA else [x for x in range(16) if x != 9][i % 15], 0
        ad = k["ad"].encode()
        veri = b"\x00\xff\x03" + _degisken(len(ad)) + ad
        for t, ac_, p, g in sorted(s):
            veri += _degisken(t - son) + bytes([(0x90 if ac_ else 0x80) | kan, p, g])
            son = t
        izler.append(veri + b"\x00\xff\x2f\x00")
    dosya.bayt_yaz(yol, b"MThd" + struct.pack(">IHHH", 6, 1, len(izler), PPQ) + b"".join(b"MTrk" + struct.pack(">I", len(x)) + x for x in izler))


def midi_oku(yol):
    """(tempo ya da None, [(ad, davul mu, notalar)]). Vuruşlar PPQ'ya çevrilir."""
    b = Path(yol).read_bytes()
    if b[:4] != b"MThd":
        raise ValueError("Bu dosya MIDI değil.")
    bol = struct.unpack(">H", b[12:14])[0]
    if bol & 0x8000 or not bol:
        raise ValueError("Bu MIDI dosyasının zaman biçimi desteklenmiyor.")
    i, tempo, c = 8 + struct.unpack(">I", b[4:8])[0], None, []
    try:
        while i + 8 <= len(b):
            tur, n = b[i:i + 4], struct.unpack(">I", b[i + 4:i + 8])[0]
            i += 8
            son = min(i + n, len(b))
            if tur == b"MTrk":
                j, t, durum, ad, acik, kanallar = i, 0, 0, "", {}, {}

                def sayi(j):
                    x = 0
                    while True:
                        x = x << 7 | b[j] & 127
                        j += 1
                        if b[j - 1] < 128:
                            return x, j
                while j < son:
                    d, j = sayi(j)
                    t += d
                    if b[j] >= 128:
                        durum = b[j]
                        j += 1
                    if durum == 0xFF:
                        m = b[j]
                        n2, j = sayi(j + 1)
                        if m == 3:
                            ad = b[j:j + n2].decode("utf-8", "replace").strip("\0 ")
                        elif m == 0x51 and tempo is None:
                            tempo = 6e7 / max(1, int.from_bytes(b[j:j + n2], "big"))
                        j += n2
                    elif durum in (0xF0, 0xF7):
                        n2, j = sayi(j)
                        j += n2
                    else:
                        ust, kan = durum & 0xF0, durum & 15
                        p, g = b[j], b[j + 1] if ust not in (0xC0, 0xD0) else 0
                        j += 1 if ust in (0xC0, 0xD0) else 2
                        if ust in (0x80, 0x90):
                            if (kan, p) in acik:
                                bas, guc = acik.pop((kan, p))
                                x = round(bas * PPQ / bol)
                                kanallar.setdefault(kan, []).append([x, max(1, round(t * PPQ / bol) - x), p, guc, 0])
                            if ust == 0x90 and g:
                                acik[kan, p] = t, g
                c += [(ad, kan == 9, sorted(l)) for kan, l in sorted(kanallar.items())]
            i = son
    except IndexError as e:
        raise ValueError("MIDI dosyası bozuk.") from e
    if not c:
        raise ValueError("Bu MIDI dosyasında nota yok.")
    return tempo, c


GM_DAVUL = {35: "Kick", 36: "Kick", 37: "Kenar", 38: "Trampet", 39: "Alkış", 40: "Trampet", 41: "Tom", 42: "Kapalı zil", 43: "Tom", 44: "Kapalı zil", 45: "Tom", 46: "Açık zil",
            47: "Tom", 48: "Tom", 49: "Çarpma zili", 50: "Tom", 51: "Ride", 52: "Çarpma zili", 53: "Ride", 54: "Def", 55: "Çarpma zili", 56: "Çıngırak", 57: "Çarpma zili",
            59: "Ride", 69: "Marakas", 70: "Marakas", 82: "Marakas"}


def midi_ekle(v, yol):
    """MIDI dosyasını yeni kanallara ve yeni bir desene alır; deseni döndürür."""
    tempo, izler = midi_oku(yol)
    return _izler_ekle(v, Path(yol).stem, tempo, [(ad or "MIDI", davul, "Testere bas" if np.mean([n[2] for n in l]) < 46 else "Piyano", l) for ad, davul, l in izler])


def _izler_ekle(v, ad, tempo, izler):
    """izler: [(ad, davul mu, hazır ses ya da kanal no, notalar)]. Davul izi, her vurmalı için ayrı kanala bölünür."""
    d = desen_ekle(v)
    d["ad"] = ad[:40]
    for ad, davul, h, notalar in izler[:40]:
        if davul:
            for p in sorted({n[2] for n in notalar}):
                h = GM_DAVUL.get(p, "Kenar")
                k = kanal_ekle(v, *calgi.hazir(h), h)
                d["nota"][str(k["id"])] = [[n[0], n[1], 60, n[3], 0] for n in notalar if n[2] == p]
        else:
            no = h if isinstance(h, int) else kanal_ekle(v, *calgi.hazir(h), ad[:40])["id"]
            d["nota"][str(no)] = notalar
    son = max(n[0] + n[1] for l in d["nota"].values() for n in l)
    d["uzun"] = min(max(1, -(-son // OLCU)), 256) * OLCU
    if tempo and len(v["parcalar"]) == 0:
        v["tempo"] = round(min(max(tempo, 20), 400), 2)
    return d


# General MIDI çalgı numarasının üst sınırı -> hazır ses
_GM_SES = ((7, "Kuyruklu piyano"), (8, "Glockenspiel"), (10, "Kalimba"), (11, "Vibrafon"), (12, "Marimba"), (13, "Ksilofon"), (15, "Boru çanlar"), (20, "Boru orgu"), (23, "Akordeon"), (24, "Naylon gitar"),
           (25, "Çelik gitar"), (28, "Temiz elektro gitar"), (29, "Distorsiyonlu gitar"), (31, "Sert distorsiyonlu gitar"), (33, "Parmakla bas"), (37, "Penayla bas"), (39, "Testere bas"),
           (40, "Solo keman"), (41, "Viyola grubu"), (42, "Viyolonsel grubu"), (43, "Solo kontrbas"), (45, "Çekme keman"), (46, "Konser arpı"), (47, "Timpani"), (51, "Keman grubu"), (55, "Sıcak zemin"),
           (56, "Trompet"), (57, "Trombon"), (58, "Tuba"), (59, "Trompet"), (61, "Korno"), (63, "Üflemeliler"), (67, "Tenor saksafon"), (69, "Obua"), (70, "Fagot"), (71, "Klarnet"), (73, "Flüt"), (79, "Blok flüt"),
           (87, "Kare solo"), (103, "Sıcak zemin"), (104, "Bağlama"), (106, "Kopuz"), (108, "Kalimba"), (111, "Solo keman"), (127, "Kuyruklu piyano"))


def gm_sesi(no):
    return next((ad for son, ad in _GM_SES if no <= son), "Kuyruklu piyano")


def nota_ekle(v, s, ad, ses=""):
    """tabnota'nın okuduğu parçayı yeni bir desene alır; deseni döndürür. ses: hazır sesin adı ya da var olan kanalın numarası, boşsa çalgısına göre seçilir."""
    d = _izler_ekle(v, ad, s["tempo"], [(z["ad"] or ad, z["davul"], ses or gm_sesi(z["program"] or 0), z["nota"]) for z in s["izler"]])
    d["uzun"] = s["uzun"]
    if s["olcu"]:
        d["olcu"] = list(s["olcu"])
    return d
