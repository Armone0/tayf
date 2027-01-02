# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Telefondaki Umay'ın malzemesi: bilgisayardaki Umay'ın öğeleri, çıkartmaları, çerçeveleri, renkleri ve hazır tasarımları (mobil_yap.py çağırır).

Yazıların yüksekliği telefonda hesaplanır: burada yazılsa Windows ile Linux'un yazı ölçüsü ayrılır, dosya iki yerde iki türlü çıkardı.
"""
import re
from types import SimpleNamespace

from PyQt5.QtCore import QRectF
from PyQt5.QtGui import QPainterPath, QTransform

import tasarim
import tasarimsablon

FOTO = "foto"  # fotoğrafın geleceği parça
BOS = "yok"  # içi boş şekil
TURLER = ("Gönderi", "Hikâye", "Video kapağı", "Kapak")
TELEFONA = {"Yavaşla", "Renkli yaylar", "Doğum günü", "Düğün davetiyesi", "Bebek kutlaması", "Teşekkür kartı"}  # öbür türlerden


def _sayi(v):
    return f"{round(v, 2) + 0.0:g}" if abs(v) < 10000 else str(round(v))


class Yollar:
    """Aynı çizim bir kez yazılır, öğeler sırasını söyler."""

    def __init__(self):
        self.liste, self.sira = [], {}

    def ekle(self, yol, sol=0.0, ust=0.0):
        L, i = [], 0
        while i < yol.elementCount():
            e = yol.elementAt(i)
            n = [e] if e.type != QPainterPath.CurveToElement else [yol.elementAt(i + j) for j in range(3)]
            L.append({QPainterPath.MoveToElement: "M", QPainterPath.LineToElement: "L", QPainterPath.CurveToElement: "C"}[e.type] + " ".join(f"{_sayi(p.x - sol)} {_sayi(p.y - ust)}" for p in n))
            i += len(n)
        s = "".join(L)
        if s not in self.sira:
            self.sira[s] = len(self.liste)
            self.liste.append(s)
        return self.sira[s]


def _parcala(yollar, parcalar):
    """Parçaların ortak kutusu (sol, üst, en, boy) ve o kutunun köşesinden ölçülen parçalar."""
    kutu = QRectF()
    for p in parcalar:
        if isinstance(p, tuple):
            kutu = kutu.united(p[0].boundingRect())
    x, y, w, h = kutu.x(), kutu.y(), kutu.width(), kutu.height()
    L = []
    for p in parcalar:
        if isinstance(p, tuple):
            L.append([yollar.ekle(p[0], x, y), FOTO if p[1] == tasarim.FOTO_YERI else p[1]])
        else:
            L.append({**p, "x": p["x"] - x, "y": p["y"] - y})
    return [round(w, 2), round(h, 2), L]


def ogeler(yollar):
    sonuc = []
    for tur, S in tasarim.OGELER.items():
        L = []
        for ad, f in S.items():
            p = f()
            p = p if tur == "Çıkartmalar" else [(p, tasarim.FOTO_YERI if tur == "Fotoğraf çerçeveleri" else "")]
            L.append([ad, *_parcala(yollar, p)])
        sonuc.append([tur, L])
    hepsi = dict(sonuc)
    fotolu = [o for o in hepsi["Çıkartmalar"] if any(isinstance(p, list) and p[1] == FOTO for p in o[3])]
    hepsi["Çıkartmalar"][:] = [o for o in hepsi["Çıkartmalar"] if o not in fotolu]
    hepsi["Fotoğraf çerçeveleri"][:0] = fotolu
    return sonuc


def _sablon(yollar, kur):
    """Tasarımı kuran işlevi çalıştırır, katman yerine ne istediğini yazar."""
    def sekil(yol, x, y, en, renk, ad, boy=None):
        r = yol.boundingRect()
        return SimpleNamespace(t="oge", ad=ad, p=[(yol, renk)], x=x, y=y, en=en, boy=boy or en * r.height() / r.width(), aci=0, opaklik=1.0, grup=0,
                               vektor={"dolgu": renk, "cizgi": None, "kalinlik": 0}, oturt=lambda: None)

    def yazi(metin, x, y, en, boy, renk, font="Montserrat", kalin=False, hiza="orta", **ek):
        return SimpleNamespace(t="yazi", ilk=y, metin=metin, x=x, y=y, en=en, punto=boy, renk=renk, font=font, kalin=kalin, hiza=hiza, ek=ek, aci=0, opaklik=1.0, grup=0)

    def zemin(w, h, renk, gecis=None, aci=45):
        return SimpleNamespace(t="zemin", v=[renk, gecis, aci] if gecis else [renk], grup=0)

    def desen(ad, w, h, renk):
        if ad in tasarim.DOKULAR:  # resim olan dokular telefonda yok
            return SimpleNamespace(t="", grup=0)
        yol = tasarim._desen_yolu(ad, w, h)
        r = yol.boundingRect()
        k = sekil(QTransform.fromScale(0.1, 0.1).map(yol), r.x(), r.y(), r.width(), renk, "Desen")
        k.t, k.opaklik = "desen", 0.22
        return k

    def foto(ad, x, y, en, boy, no=0, aci=0):
        k = tasarimsablon._s(ad, x, y, en, tasarim.FOTO_YERI, boy, aci)
        k.t, k.no = "foto", no
        return [k]

    def oge(tur, ad, x, y, boy, renk):
        p = tasarim.OGELER[tur][ad]()
        p = p if tur == "Çıkartmalar" else [(p, renk)]
        w, h, _ = _parcala(Yollar(), p)
        o = boy / max(w, h)
        k = SimpleNamespace(t="foto" if any(isinstance(q, tuple) and q[1] == tasarim.FOTO_YERI for q in p) else "oge", no=1, ad=ad, p=p, x=x - w * o / 2, y=y - h * o / 2, en=w * o, boy=h * o,
                            aci=0, opaklik=1.0, grup=0)
        return [k]
    yerine = {"sekil": sekil, "yazi": yazi, "zemin": zemin, "desen": desen, "_foto": foto, "oge": oge}
    eski = {ad: getattr(tasarimsablon, ad) for ad in yerine}
    for ad, f in yerine.items():
        setattr(tasarimsablon, ad, f)
    try:
        b = kur()
    finally:
        for ad, f in eski.items():
            setattr(tasarimsablon, ad, f)
    z, L = ["#ffffff"], []
    for k in b["sayfalar"][0]:
        if k.t == "zemin":
            z = k.v
            continue
        if not k.t:
            continue
        d = {"t": k.t, "x": round(k.x, 1), "y": round(k.y, 1), "en": round(k.en, 1)}
        if k.t == "yazi":
            if k.y != k.ilk:
                d["orta"] = True  # y, yazının ortası
            d.update(metin=k.metin, punto=k.punto, renk=k.renk, font=k.font, kalin=k.kalin, hiza=k.hiza, **k.ek)
        else:
            d.update(boy=round(k.boy, 1), ad=k.ad)
            d["k"] = _parcala(yollar, k.p)
            if k.t == "foto":
                d["no"] = k.no
            elif (v := getattr(k, "vektor", None)) and v["cizgi"]:
                d["k"][2][0][1] = v["dolgu"] or BOS
                d["cizgi"] = [v["cizgi"], v["kalinlik"]]
        d.update({a: v for a, v, bos in (("aci", round(k.aci, 1), 0), ("op", k.opaklik, 1.0), ("grup", k.grup, 0)) if v != bos})
        L.append(d)
    return [b["bilgi"]["w"], b["bilgi"]["h"], z, L]


def uret():
    y = Yollar()
    sonuc = {"boyutlar": [[ad, tur, w, h] for ad, tur, w, h, _ in tasarim.BOYUTLAR if tur in TURLER or ad == "Telefon duvar kâğıdı"],
             "renkler": list(tasarim.DUZ_RENKLER), "gecisler": [list(g) for g in tasarim.GECISLER], "ogeler": ogeler(y),
             "sablonlar": [[ad, "Kutlama" if tur == "Baskı" else tur, *_sablon(y, f)] for ad, tur, f in tasarimsablon.SABLONLAR if (tur in TURLER and "sayfa" not in ad) or ad in TELEFONA]}
    return {**sonuc, "yollar": y.liste}


def yazilar(d):
    """Telefonda görünen adlar ve yazılar."""
    s = {x for b in d["boyutlar"] for x in b[:2]} | {x for b in d["sablonlar"] for x in b[:2]} | {t for t, _ in d["ogeler"]} | {o[0] for _, L in d["ogeler"] for o in L}
    parca = [p for _, L in d["ogeler"] for o in L for p in o[3]] + [p for b in d["sablonlar"] for k in b[5] for p in (k["k"][2] if "k" in k else [k])]
    return s | {p["metin"] for p in parca if isinstance(p, dict) and re.search(r"[^\W\d]", p["metin"])}


def ayni(a, b):
    """İki sistemin sinüsü son basamakta ayrılır: çizimlerdeki sayılar küçük bir payla karşılaştırılır."""
    if isinstance(a, str) and isinstance(b, str) and a[:1] == "M" and len(a) > 20:
        s = re.compile(r"-?\d[\d.]*(?:e-?\d+)?")
        x, y = s.findall(a), s.findall(b)
        return s.sub("", a) == s.sub("", b) and len(x) == len(y) and all(abs(float(p) - float(q)) < 0.1 for p, q in zip(x, y))
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(ayni(a[k], b[k]) for k in a)
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(map(ayni, a, b))
    return abs(a - b) < 0.11 if isinstance(a, float) and isinstance(b, (int, float)) else a == b
