# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""İç içe zaman çizgisi: grup, kendi klipleri, yazıları ve sesleri olan küçük bir projedir ve dışarıda tek klip gibi durur.

Grup p["medya"] içinde bir dosya gibi yer tutar; "dizi" alanında içeriği vardır. Adı içeriğinden üretilir: içi değişince adı da değişir,
böylece eski içeriğin küçük resmi, sesi ya da açık okuyucusu yanlışlıkla kullanılmaz. Medya listesi iç içe bütün gruplar için ortaktır."""
import hashlib
import json

import video

ON = "dizi:"
LISTELER = "klipler", "ustler", "sesler"


def icerik(p):
    """Projenin gruba giren kısmı: medya listesi dışında her şey."""
    return {a: p[a] for a in video.bos() if a not in ("surum", "medya")}


def ac(medya, yol):
    """Grubun düzenlenebilen, ayrı kopya projesi; yalnız medya listesi ortaktır."""
    return {**video.bos(), **json.loads(json.dumps(medya[yol]["dizi"])), "medya": medya}


def kayit(medya, ic, ad):
    """(grubun adı, medya kaydı)"""
    ic = json.loads(json.dumps(ic))
    q = {**ic, "medya": medya}
    yol = ON + hashlib.sha1(json.dumps([ad, ic], sort_keys=True).encode()).hexdigest()[:20]
    sesli = any(medya[k["yol"]]["ses"] and video.sesli(k) for a in LISTELER for k in ic[a])
    return yol, {"en": ic["en"], "boy": ic["boy"], "fps": ic["fps"], "sure": max(1, video.toplam(q)) / ic["fps"], "ses": sesli, "donus": 0, "ad": ad, "dizi": ic}


def yollari(ic):
    """İçerikte kullanılan dosyalar ve gruplar."""
    return {k["yol"] for a in LISTELER for k in ic[a]} | {k["yol"] for t in ic.get("kameralar", ()) for k in t["L"]}


def hepsi(medya, yollar):
    """Verilenlerle birlikte, iç içe grupların kullandığı bütün dosyalar."""
    L, sira = set(), list(yollar)
    while sira:
        y = sira.pop()
        if y not in L:
            L.add(y)
            if medya[y].get("dizi"):
                sira += yollari(medya[y]["dizi"])
    return L


def yeni_ad(medya):
    adlar = {b.get("ad") for b in medya.values()}
    return next(ad for i in range(1, len(medya) + 2) if (ad := f"Grup {i}") not in adlar)


def grupla(p, nolar):
    """Seçili klipleri, aradakileri ve bütünüyle onların üstünde duran seçili öğeleri tek klip yapar. Yeni klip; seçimde klip yoksa None."""
    L = video.baslangiclar(p)
    sira = [j for j, (k, _) in enumerate(L) if k["no"] in nolar]
    if not sira:
        return None
    ilk, son = sira[0], sira[-1]
    n0, n1 = L[ilk][1], L[son][1] + L[son][0]["kare"]
    icteki = [k for k, _ in L[ilk:son + 1]]
    bas = icteki[0]
    gecis = {"gecis": bas["gecis"], "gecis_sure": max(1, video.ortusme(p, L[ilk - 1][0], bas)) / p["fps"] if ilk and bas["gecis"] != "yok" else bas["gecis_sure"]}
    if son + 1 < len(L) and L[son + 1][0]["gecis"] != "yok":  # grup son klibinden uzun: geçişin süresi büyümesin
        L[son + 1][0]["gecis_sure"] = max(1, video.ortusme(p, icteki[-1], L[son + 1][0])) / p["fps"]
    bas["gecis"] = "yok"
    v = p["karisim"]["video"] or 1.0  # grubun sesi dışarıda videonun düzeyiyle çalar; içindekilerin duyulan sesi değişmesin
    ic = {**icerik(video.bos()), "karisim": {a: min(2.0, x / v) if a != "video" else 1.0 for a, x in p["karisim"].items()}, **{a: p[a] for a in ("oran", "en", "boy", "fps")}, "klipler": icteki,
          "kameralar": [t for t in p["kameralar"] if t["no"] in {k["kamera"] for k in icteki}]}
    for a in ("ustler", "yazilar", "sesler"):
        alinan = [y for y in p[a] if y["no"] in nolar and n0 <= y["yer"] and y["yer"] + y["kare"] <= n1]
        p[a] = [y for y in p[a] if y not in alinan]
        ic[a] = [{**y, "yer": y["yer"] - n0} for y in alinan]
    no = video.yeni_no({**p, "yazilar": p["yazilar"] + ic["yazilar"], "sesler": p["sesler"] + ic["sesler"], "ustler": p["ustler"] + ic["ustler"]})
    yol, b = kayit(p["medya"], ic, yeni_ad(p["medya"]))
    p["medya"][yol] = b
    k = {"no": no, "yol": yol, "bas": 0.0, "kare": n1 - n0, **video.KLIP, **gecis}
    p["klipler"][ilk:son + 1] = [k]
    return k


def coz(p, no):
    """Grubu dağıtır: içindekiler zaman çizgisine çıkar. Yeni öğelerin numaraları; grup kısaltılmış ya da hızı değişmişse None."""
    j, (k, n) = next((j, x) for j, x in enumerate(video.baslangiclar(p)) if x[0]["no"] == no)
    q = ac(p["medya"], k["yol"])
    if k["bas"] > 0.5 / p["fps"] or k["kare"] != video.toplam(q) or k["hiz"] != 1 or video.ozel_hiz(k) or q["fps"] != p["fps"]:
        return None
    q, ilk = icerik(q), video.yeni_no(p)
    L = [y for a in ("klipler", "ustler", "yazilar", "sesler") for y in q[a]]
    for i, y in enumerate(L):
        y["no"] = ilk + i
        if "yer" in y:
            y["yer"] += n
    son = max((t["no"] for t in p["kameralar"]), default=0)
    for t in q["kameralar"]:
        for y in q["klipler"]:
            y["kamera"] = -(son + t["no"]) if y["kamera"] == t["no"] else y["kamera"]  # eksi: yeni numarası başka takımla karışmasın
    for y in q["klipler"]:
        y["kamera"] = abs(y["kamera"])
    p["kameralar"] = [*p["kameralar"], *({**t, "no": son + t["no"]} for t in q["kameralar"])]
    q["klipler"][0].update(gecis=k["gecis"], gecis_sure=k["gecis_sure"])
    p["klipler"][j:j + 1] = q["klipler"]
    for a in ("ustler", "yazilar", "sesler"):
        p[a] = q[a] + p[a]
    return [y["no"] for y in L]


def degistir(kok, eski, ic):
    """eski adlı grubun içeriğini kok projesinin her yerinde ic yapar; grubu baştan sona gösteren kliplerin süresi yeni süreye uyar. Yeni adını döndürür."""
    medya, yeni = kok["medya"], {}

    def cevir(yol):
        if yol in yeni or not medya[yol].get("dizi"):
            return yeni.get(yol, yol)
        b = medya[yol]
        q = ic if yol == eski else tazele(b["dizi"])
        yeni[yol] = yol
        if q is not b["dizi"]:
            yeni[yol], kayitlar[yol] = (x := kayit({**medya, **eklenen}, q, b["ad"]))[0], x
            eklenen[x[0]] = x[1]
        return yeni[yol]

    def tazele(q):
        """İçinde değişen grup varsa yeni içerik, yoksa q'nun kendisi."""
        if not any(cevir(y) != y for y in yollari(q)):
            return q
        once, sonra = (json.loads(json.dumps(icerik(q))) for _ in range(2))
        for a in LISTELER:
            for k0, k in zip(once[a], sonra[a]):
                y = k["yol"]
                k0["yol"] = k["yol"] = yeni.get(y, y)  # esle klibi tanısın
                if k["yol"] != y and a != "sesler" and k["bas"] == 0 and k["hiz"] and abs(video.mesafe(k, k["kare"]) / q["fps"] - medya[y]["sure"]) < 1.5 / q["fps"]:
                    video.suresini_bul(q, k, eklenen[k["yol"]]["sure"])
        tum = {**medya, **eklenen}
        if video.dizilis(once) != video.dizilis(sonra):
            y = {**sonra, "medya": tum}
            video.esle({**once, "medya": tum}, y)
            sonra["yazilar"] = y["yazilar"]
        return sonra
    kayitlar, eklenen = {}, {}
    kok.update(tazele(kok))
    cevir(eski)
    sira = list(medya.items())
    medya.clear()
    medya.update(kayitlar.get(yol, (yol, b)) for yol, b in sira)  # listedeki yeri değişmez
    return yeni[eski]


class Okuyucu:
    """Grubun karelerini video dosyası gibi verir."""

    def __init__(self, yol, medya, en, boy, hafif):
        self.p, self.c = ac(medya, yol), video.Cizer(en, boy)
        self.n, self.c.hafif = video.toplam(self.p), hafif

    def kare(self, t):
        im = self.c.kare(self.p, max(0, min(self.n - 1, int(t * self.p["fps"] + 0.01))))
        video._bozuk_mu(self.c)
        return im

    def kapat(self):
        self.c.kapat()
