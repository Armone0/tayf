# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Desen dolgusunun yerleşimi, hazır desenler ve kullanıcının desen ile sembol kitaplığı.

Parça: {"ad", "yer": [x, y, ölçek, açı], "vektor", "opaklik", "karisim", "stil"}; yer, karonun ya da sembolün ortasına göredir.
Desen: {"ad", "w", "h": karo, "parcalar", "olcek", "bosluk": yüzde, "aci", "tugla"}. Sembol: {"ad", "parcalar"}."""
import json
import math

from PyQt5.QtCore import QPointF, QRectF
from PyQt5.QtGui import QTransform

import ikon

EN_COK = 2500  # bir şekilde çizilecek en çok karo; daha sık istenirse desen büyür

# Hazır desenler: karo eni, boyu, tuğla mı, (ikon.tanimdan tanımları). Karodan taşan kenarlar komşusuyla birleşir.
HAZIR = {
    "Nokta": (40, 40, True, "+c 20 20 6"), "Halka": (44, 44, True, "+c 22 22 13;-c 22 22 9"),
    "Çizgi": (24, 24, False, "+r -0.5 8 25 8 0"), "Kareli": (40, 40, False, "+r -0.5 17 41 6 0;+r 17 -0.5 6 41 0"),
    "Dama": (40, 40, False, "+r 0 0 20 20 0;+r 20 20 20 20 0"), "Artı": (44, 44, True, "+r 19 10 6 24 1;+r 10 19 24 6 1"),
    "Zikzak": (40, 24, False, "+p -1 16.7 20 2 41 16.7 41 23.7 20 9 -1 23.7"), "Dalga": (60, 24, False, "+d M-1 9.8 L0 9 C15 -3 15 -3 30 9 C45 21 45 21 60 9 L61 8.2 L61 14.2 L60 15 C45 27 45 27 30 15 C15 3 15 3 0 15 L-1 15.8 Z"),
    "Üçgen": (44, 40, True, "+p 22 8 36 32 8 32"), "Baklava": (40, 56, False, "+p 20 4 38 28 20 52 2 28"),
    "Yıldız": (60, 60, True, "+p 30 12 34.7 23.5 47 24.5 37.6 32.5 40.6 44.6 30 38 19.4 44.6 22.4 32.5 13 24.5 25.3 23.5"),
    "Pul": (48, 24, True, "+d M0 0 C0 32 48 32 48 0 L44 0 C44 27 4 27 4 0 Z"),
}


def hazir(ad, renk):
    """Hazır desen, verilen renkte."""
    from katman import vektor_katmani, yoldan  # katman bu modülü kullanıyor
    w, h, tugla, tanim = HAZIR[ad]
    yollar = yoldan(QTransform.fromTranslate(-w / 2, -h / 2).map(ikon.tanimdan(tanim)))
    for y in yollar:
        y["kapali"] = True
    k = vektor_katmani(ad, yollar, renk, None, 1)
    return yeni(ad, w, h, [parca(k)], tugla=tugla)


def parca(k, orta=QPointF(0, 0)):
    return {"ad": k.ad, "yer": [k.x - orta.x(), k.y - orta.y(), k.olcek, k.aci], "vektor": k.vektor, "opaklik": k.opaklik, "karisim": k.karisim, "stil": None}


def yeni(ad, w, h, parcalar, olcek=100, bosluk=0, aci=0, tugla=False):
    return {"ad": ad, "w": w, "h": h, "parcalar": parcalar, "olcek": olcek, "bosluk": bosluk, "aci": aci, "tugla": tugla}


def yerler(d, w, h):
    """w x h kutuyu kaplayan karoların ortasını yerine taşıyan dönüşümler. Desen kutunun ortasından başlar."""
    sx, sy = (max(d[a] * (1 + d["bosluk"] / 100), 0.5) for a in "wh")
    s = max(d["olcek"] / 100, math.sqrt(w * h / (sx * sy * EN_COK)))
    T = QTransform().translate(w / 2, h / 2).rotate(d["aci"]).scale(s, s)
    r = T.inverted()[0].mapRect(QRectF(0, 0, w, h)).adjusted(-d["w"] / 2, -d["h"] / 2, d["w"] / 2, d["h"] / 2)
    kutu, sonuc = QRectF(0, 0, w, h), []
    for j in range(math.floor(r.top() / sy), math.ceil(r.bottom() / sy) + 1):
        kay = sx / 2 if d["tugla"] and j % 2 else 0
        for i in range(math.floor((r.left() - kay) / sx), math.ceil((r.right() - kay) / sx) + 1):
            M = QTransform.fromTranslate(i * sx + kay, j * sy) * T
            if M.mapRect(QRectF(-d["w"] / 2, -d["h"] / 2, d["w"], d["h"])).intersects(kutu):
                sonuc.append(M)
    return sonuc


class Kitaplik:
    """Kullanıcının kaydettikleri, tek JSON dosyasında: {ad: desen ya da sembol}. Bozuk kayıt atlanır."""

    def __init__(self, yol, oku):
        self.yol, self.ogeler = yol, {}
        try:
            for ad, d in json.loads(yol.read_text(encoding="utf-8")).items():
                try:
                    self.ogeler[ad] = oku(d)
                except (ValueError, KeyError, TypeError, AttributeError):
                    continue
        except (OSError, ValueError, AttributeError):
            pass

    def yaz(self, ad, d=None):
        """d verilmezse siler."""
        self.ogeler.pop(ad, None)
        if d:
            self.ogeler[ad] = d
        self.yol.parent.mkdir(parents=True, exist_ok=True)
        ara = self.yol.with_suffix(".yeni")
        ara.write_text(json.dumps(self.ogeler, ensure_ascii=False), encoding="utf-8")
        ara.replace(self.yol)
