# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""SVG dosyasını Akana'nın öğelerine çevirir: kutu, elips, çizgi, ok, yazı ve resim. Tahtada karşılığı olmayan parça resim olur."""
import math

from PyQt5.QtCore import QBuffer, QPointF, QRectF, Qt
from PyQt5.QtGui import QTransform

import svgal
import tahta as T
from katman import bos, katmanlari_ciz

UC = {"ok": "ucgen", "acik": "ok", "daire": "daire"}
KITAP = "times", "georgia", "garamond", "serif", "lora", "playfair", "merriweather"


def _noktalar(y, M):
    """Yolun tahtadaki noktaları; eğriler sık noktalarla."""
    n, L = y["n"], [M.map(QPointF(*y["n"][0][:2]))]
    for a, b in zip(n, n[1:] + (n[:1] if y["kapali"] else [])):
        if any(a[4:]) or any(b[2:4]):
            p = [M.map(QPointF(x, z)) for x, z in ((a[0], a[1]), (a[0] + a[4], a[1] + a[5]), (b[0] + b[2], b[1] + b[3]), (b[0], b[1]))]
            uz = sum(math.hypot((s - r).x(), (s - r).y()) for r, s in zip(p, p[1:]))
            adim = min(max(round(math.sqrt(uz) * 1.2), 4), 40)
            for i in range(1, adim + 1):
                t = i / adim
                L.append(p[0] * (1 - t) ** 3 + p[1] * (3 * t * (1 - t) ** 2) + p[2] * (3 * t * t * (1 - t)) + p[3] * t ** 3)
        else:
            L.append(M.map(QPointF(b[0], b[1])))
    return [(q.x(), q.y()) for q in L]


def _sekil(y, M):
    """Yol dikdörtgen ya da elipsse tahtadaki (tür, orta, w, h, açı); değilse None."""
    n = y["n"]
    if not y["kapali"] or len(n) != 4:
        return None
    P = [M.map(QPointF(*p[:2])) for p in n]
    a, b = P[2] - P[0], P[3] - P[1]  # köşegenler; elipste eksenler
    u, v, m = math.hypot(a.x(), a.y()), math.hypot(b.x(), b.y()), (P[0] + P[2]) / 2
    pay = 0.01 * max(u, v)
    if not pay or (m - (P[1] + P[3]) / 2).manhattanLength() > pay:
        return None
    if not any(any(p[2:]) for p in n):
        if abs(u - v) > pay:
            return None
        k, z = P[1] - P[0], P[2] - P[1]
        tur, w, h = "kutu", math.hypot(k.x(), k.y()), math.hypot(z.x(), z.y())
    else:
        if abs(QPointF.dotProduct(a, b)) > 0.02 * u * v:
            return None
        for i, p in enumerate(n):  # çeyrek dairenin kolu, komşu eksene koşut ve yarısının 0,55'i
            kol, eksen = M.map(QPointF(p[0] + p[4], p[1] + p[5])) - P[i], P[(i + 1) % 4] - m
            if (kol - eksen * 0.5523).manhattanLength() > 2 * pay:
                return None
        k, tur, w, h = a, "elips", u, v
    aci = math.degrees(math.atan2(k.y(), k.x())) % 180
    if 45 < aci <= 135:
        aci, w, h = aci - 90, h, w
    elif aci > 135:
        aci -= 180
    return tur, m, w, h, round(aci, 3) % 360


def _resim(L):
    """Katmanları tek resim öğesi yapar."""
    r = QRectF()
    for k in L:
        r = r.united(k.matris().mapRect(QRectF(0, 0, *k.boyut())))
    r.adjust(-1, -1, 1, 1)
    kat = min(2.0, 2400 / max(r.width(), r.height(), 1))
    im = bos(max(1, math.ceil(r.width() * kat)), max(1, math.ceil(r.height() * kat)))
    katmanlari_ciz(im, L, QTransform.fromScale(kat, kat).translate(-r.x(), -r.y()))
    t = QBuffer()
    t.open(QBuffer.WriteOnly)
    im.save(t, "PNG")
    return T.Oge(0, "resim", x=r.x(), y=r.y(), w=im.width() / kat, h=im.height() / kat, resim=bytes(t.data()))


def _yazi(k, sigdir):
    y = k.yazi
    font = str(y["font"]).lower()
    o = sigdir(T.Oge(0, "yazi", metin=y["metin"], tip="kitap" if any(a in font for a in KITAP) else "duz", boy=min(max(y["boy"] * k.olcek, 1), 5000), cizgi=T._renk(y["renk"]), puruz=0))
    return o._replace(x=k.x - o.w / 2, y=k.y - o.h / 2, aci=k.aci % 360, opaklik=k.opaklik)


def _vektor(k):
    """Vektör katmanın öğeleri; tahtanın çizemeyeceği bir şeyse None."""
    v = k.vektor
    if any(v.get(a) for a in ("gecis", "ag", "desen", "sembol", "profil")) or v.get("yassi") is not None or len(v["yollar"]) > 1 and v["dolgu"] and _ic_ice(v["yollar"]):
        return None  # renk geçişi, desen, sembol, değişken kalınlık ve ortası delik şekil tahtada yok
    M, L = k.matris(), []
    kesik = v.get("kesik")
    stil = "duz" if not kesik or not v["cizgi"] else kesik if isinstance(kesik, str) else "nokta" if kesik[0] < 0.6 else "kesik"
    ortak = dict(cizgi=T._renk(v["cizgi"] or v["dolgu"]), kalinlik=min(max(v["kalinlik"] * k.olcek, 0.5), 100) if v["cizgi"] else 0.5, stil=stil, puruz=0, yuvarlak=False, doku="duz", opaklik=k.opaklik)
    for y in v["yollar"]:
        dolgu, s = T._renk(v["dolgu"], "") if v["dolgu"] else "", _sekil(y, M)
        if s:
            tur, m, w, h, aci = s
            L.append(T.Oge(0, tur, m.x() - w / 2, m.y() - h / 2, max(w, 1), max(h, 1), aci=aci, dolgu=dolgu, **ortak))
            continue
        P = _noktalar(y, M)
        if len(P) > T.EN_COK_NOKTA:
            return None
        if dolgu and not y["kapali"]:  # açık yolun içi de dolar; kenarı ayrı kalır
            L.append(T.noktali(T.Oge(0, "cizgi", dolgu=dolgu, **{**ortak, "cizgi": dolgu, "kalinlik": 0.5, "stil": "duz"}), [*P, P[0]]))
            if not v["cizgi"]:
                continue
            dolgu = ""
        uc = [UC.get(u, "") for u in v.get("uc") or ("", "")] if not y["kapali"] else ["", ""]
        L.append(T.noktali(T.Oge(0, "ok" if any(uc) else "cizgi", dolgu=dolgu, uc_bas=uc[0], uc_son=uc[1], **ortak), P))
    return L


def _ic_ice(yollar):
    R = []
    for y in yollar:
        x, z = [n[0] for n in y["n"]], [n[1] for n in y["n"]]
        R.append(QRectF(min(x), min(z), max(x) - min(x) or 0.01, max(z) - min(z) or 0.01))
    return any(a.intersects(b) for i, a in enumerate(R) for b in R[i + 1:])


def oku(bayt, sigdir):
    """(öğeler alttan üste, resme dönen parça sayısı). sigdir: yazı öğesini ölçen işlev."""
    _, _, katmanlar, _ = svgal.oku(bayt)
    sonuc, gruplar, resim, i = [], {}, 0, 0
    while i < len(katmanlar):
        k, son = katmanlar[i], i + 1
        while son < len(katmanlar) and katmanlar[son].kirp:  # alttakinin biçimine kırpılanlar onunla tek resim olur
            son += 1
        ozel = son > i + 1 or k.maske is not None or k.stil or k.sinir or k.karisim != "Normal" or k.ayar
        L = None if ozel else [_yazi(k, sigdir)] if k.yazi and k.yazi["metin"].strip() and not k.yazi.get("kavis") else _vektor(k) if k.vektor else None
        if L is None:
            L = [_resim(katmanlar[i:son])]
            resim += bool(k.im is None or ozel)
        g = ("g", k.grup) if k.grup else ("k", i) if len(L) > 1 else None
        no = gruplar.setdefault(g, len(gruplar) + 1) if g else 0
        sonuc += [o._replace(grup=no) for o in L]
        i = son
    if len(sonuc) > T.EN_COK_OGE:
        raise ValueError("Bu SVG tahta için çok kalabalık.")
    return [o._replace(id=n, tohum=n) for n, o in enumerate(sonuc, 1)], resim
