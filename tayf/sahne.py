# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Sahne: canlı çalmak için kutular. Satırda aynı anda bir kutu çalar, sütunun hepsi birden başlatılabilir. Motor ve arayüz bunu kullanır."""
import json

import beste
import klip
import otomasyon

SATIR, SUTUN = 8, 8
BEKLE = ("Hemen", "Vuruş başında", "Ölçü başında", "2 ölçüde bir", "4 ölçüde bir")
BITINCE = ("Yinele", "Dur", "Sıradaki kutuya geç")


def al(v):
    """Projenin sahnesi; yoksa boş (projeye eklenmeden). adlar: sütunların, satirlar: satırların adı."""
    return v.get("sahne") or {"hucre": [], "bekle": 2, "adlar": {}, "satirlar": {}}


def yaz(v):
    """Değiştirilecek sahne; yoksa projeye ekler."""
    return v.setdefault("sahne", {"hucre": [], "bekle": 2, "adlar": {}, "satirlar": {}})


def bul(v, satir, sutun):
    return next((h for h in al(v)["hucre"] if h["yer"] == [satir, sutun]), None)


def koy(v, satir, sutun, icerik):
    """icerik: {"desen": no} ya da {"klip": ..., "uzun": vuruş}. Kutuda bir şey varsa yerine geçer."""
    s = yaz(v)
    s["hucre"] = [h for h in s["hucre"] if h["yer"] != [satir, sutun]]
    h = {"yer": [satir, sutun], "bitince": 0, **json.loads(json.dumps(icerik))}
    s["hucre"].append(h)
    return h


def sil(v, satir, sutun):
    s = yaz(v)
    s["hucre"] = [h for h in s["hucre"] if h["yer"] != [satir, sutun]]


def tasi(v, a, b, kopya=False):
    """Kutuyu a'dan b'ye taşır; b doluysa yer değiştirirler. kopya: a yerinde kalır."""
    x, y = bul(v, *a), bul(v, *b)
    if not x or a == b:
        return
    if kopya:
        koy(v, *b, {k: d for k, d in x.items() if k not in ("yer", "nota")})
        return
    x["yer"] = list(b)
    if y:
        y["yer"] = list(a)


def aralik(v):
    """Başlatılan kutunun beklediği aralık; 0: hemen."""
    vurus, olcu = beste.olcu(v)
    return (0, vurus, olcu, 2 * olcu, 4 * olcu)[al(v)["bekle"]]


def icerik(v, h):
    """(adı, rengi, uzunluğu)"""
    if "klip" in h:
        return h["klip"].get("ad") or h["klip"]["ses"], "#6f8fb5", h["uzun"]
    d = beste.bul(v["desenler"], h["desen"])
    return d["ad"], d["renk"], d["uzun"]


def denetle(v):
    """Dosyadan gelen sahneyi doğrular; silinmiş deseni gösteren kutular kalkar."""
    s = v["sahne"]
    if not 0 <= int(s["bekle"]) < len(BEKLE):
        raise ValueError("sahne")
    for x in ("adlar", "satirlar"):  # eski projede satirlar yok
        s[x] = {str(int(k)): str(a)[:40] for k, a in s.get(x, {}).items()}
    c = {}
    for h in s["hucre"]:
        i, j = map(int, h["yer"])
        if not (0 <= i < SATIR and 0 <= j < SUTUN and 0 <= int(h["bitince"]) < len(BITINCE)):
            raise ValueError("sahne")
        if h.get("nota") is not None:
            h["nota"] = min(max(int(h["nota"]), 0), 127)
        if "klip" in h:
            h["klip"] = klip.denetle(h["klip"])
            if not 1 <= h["uzun"] <= 1e8:
                raise ValueError("sahne")
        elif not beste.bul(v["desenler"], h["desen"]):
            continue
        h["yer"] = [i, j]
        c[i, j] = h
    s["hucre"] = list(c.values())


def duzenden(v):
    """Kutuları düzenden doldurur: sütunlar bölümler (yoksa dörder ölçü), satırlar izler. Konan kutu sayısını döndürür."""
    son, olcu = beste.sarki_sonu(v), beste.olcu(v)[1]
    isaret = [(t, ad) for t, ad in v.get("isaretler", ()) if t < son]
    if not isaret:
        isaret = [(t, "") for t in range(0, int(son), 4 * olcu)]
    elif isaret[0][0] > 0:
        isaret.insert(0, (0, ""))
    izler = sorted({p["iz"] for p in v["parcalar"]})[:SATIR]
    bolumler, gorulen = [], set()
    for (t, ad), (bit, _) in zip(isaret, [*isaret[1:], (son, "")]):
        l = []
        for i, iz in enumerate(izler):
            p = max((p for p in v["parcalar"] if p["iz"] == iz and p["bas"] < bit and p["bas"] + p["uzun"] > t), key=lambda p: min(p["bas"] + p["uzun"], bit) - max(p["bas"], t), default=None)
            if p:
                l.append((i, {"klip": p["klip"], "uzun": p["uzun"]} if "klip" in p else {"desen": p["desen"]}))
        kimlik = json.dumps(l, sort_keys=True)
        if l and kimlik not in gorulen:  # yinelenen bölüm bir kez
            gorulen.add(kimlik)
            bolumler.append((ad, l))
    s = yaz(v)
    s["hucre"], s["adlar"], s["satirlar"] = [], {}, {str(i): v["izler"][iz]["ad"] for i, iz in enumerate(izler)}
    for j, (ad, l) in enumerate(bolumler[:SUTUN]):
        if ad:
            s["adlar"][str(j)] = ad
        for i, x in l:
            koy(v, i, j, x)
    return len(s["hucre"])


def duzene(v, olaylar, son, oto=()):
    """Çalınanı yeni bir düzene yazar. olaylar: [(tik, satır, sütun ya da None)], son: durulan tik, oto: [(tik, hedef, 0-1)] çalarken oynatılan ayarlar.
    Konan parça sayısını döndürür."""
    basla = min((t for t, _, j in olaylar if j is not None), default=0)
    acik, parcalar = {}, []

    def bitir(i, t):
        j, bas = acik.pop(i)
        h = bul(v, i, j)
        if not h or t - bas < 1:
            return
        uzun = icerik(v, h)[2]
        if "klip" in h:
            while bas < t:
                parcalar.append((i, bas, min(uzun, t - bas), {"klip": json.loads(json.dumps(h["klip"]))}))
                bas += uzun
        else:
            parcalar.append((i, bas, t - bas, {"desen": h["desen"]}))
    for t, i, j in sorted(olaylar, key=lambda x: x[0]):
        t = int(round(t))
        if i in acik:
            bitir(i, t)
        if j is not None:
            acik[i] = j, t
    for i in list(acik):
        bitir(i, int(round(son)))
    if not parcalar:
        return 0
    beste.duzen_ekle(v)
    v["duzenler"][v["duzen"]]["ad"] = "Canlı çalış"
    v.update(parcalar=[], isaretler=[], dongu=None)
    while len(v["izler"]) <= max(i for i, *_ in parcalar):
        v["izler"].append({**json.loads(json.dumps(v["izler"][0])), "ad": f"İz {len(v['izler']) + 1}"})
    v["parcalar"] = [{"id": beste.yeni_no(v), "iz": i, "bas": bas - int(basla), "uzun": uzun, "ofset": 0, **x} for i, bas, uzun, x in parcalar]
    egriler = {}
    for t, h, y in oto:
        if not otomasyon.aralik(v, h):
            continue
        t, e = max(int(t - basla), 0), egriler.setdefault(tuple(h), {"hedef": list(h), "nokta": [], "son": None})
        ayni = e["son"] is not None and 0 <= t - e["son"] < beste.PPQ
        otomasyon.isle(e["nokta"], t, y, e["son"] if ayni else None)
        e["son"] = t
    if egriler:
        iz = max(p["iz"] for p in v["parcalar"]) + 1
        if iz == len(v["izler"]):
            v["izler"].append({"ad": f"İz {iz + 1}", "sessiz": False})
        boy, sinir = max(int(round(son - basla)), 1), beste.OLCU * 256
        for bas in range(0, boy, sinir):  # desen en çok 256 ölçü; uzun çalış birkaç parça olur
            d = beste.desen_ekle(v)
            d.update(ad="Canlı otomasyon", uzun=max(min(boy - bas, sinir), beste.ADIM), oto=[
                {"hedef": e["hedef"], "nokta": [[0, otomasyon.egri(e["nokta"], bas), 0]] + [[t - bas, y, b] for t, y, b in e["nokta"] if bas < t < bas + sinir]} for e in egriler.values()])
            v["parcalar"].append({"id": beste.yeni_no(v), "iz": iz, "bas": bas, "uzun": d["uzun"], "ofset": 0, "desen": d["id"]})
    return len(parcalar)
