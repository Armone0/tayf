# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Akana'nın çizimini Tulpar ve Ulukayın'da noktası, rengi ve yazısı düzenlenebilen katmanlara çevirir."""
import math

from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import QPainterPath, QTransform

import tahta as T
from katman import Katman, vektor_katmani, yoldan
from tahtaciz import _alan, _satir_eni, _satirlar, _yol, kirpik, yazi_yeri

ADLAR = {"kutu": "Kutu", "baklava": "Eşkenar dörtgen", "elips": "Elips", "cizgi": "Çizgi", "ok": "Ok", "kalem": "Kalem", "yazi": "Yazı", "resim": "Resim", "cerceve": "Çerçeve"}
EN_COK_KATMAN = 600  # bundan kalabalık tahta oralarda ağır kalır


def _kesik(yol, desen, kalinlik):
    """Kesikli çizgi: her parçası ayrı yol. Tulpar'ın çizgisinde kesik ayarı yoktur."""
    sonuc, dolu, bos = QPainterPath(), desen[0] * kalinlik, desen[1] * kalinlik
    for L in yol.toSubpathPolygons(QTransform()):
        kalan, acik = dolu, True
        sonuc.moveTo(L[0])
        for a, b in zip(list(L), list(L)[1:]):
            uz, git = math.hypot(b.x() - a.x(), b.y() - a.y()), 0.0
            while uz - git > kalan:
                git += kalan
                p = a + (b - a) * (git / uz)
                sonuc.lineTo(p) if acik else sonuc.moveTo(p)
                acik = not acik
                kalan = dolu if acik else bos
            kalan -= uz - git
            if acik:
                sonuc.lineTo(b)
    return sonuc


def _disinda(yol, r):
    """Yolun dikdörtgenin dışında kalan parçaları: okun yazısının altı boş kalır."""
    sonuc = QPainterPath()
    for L in yol.toSubpathPolygons(QTransform()):
        cizili = False
        for a, b in zip(list(L), list(L)[1:]):
            n = max(1, math.ceil(math.hypot(b.x() - a.x(), b.y() - a.y()) / 4)) if QRectF(a, b).normalized().adjusted(-1, -1, 1, 1).intersects(r) else 1
            for i in range(n):
                p, q = a + (b - a) * (i / n), a + (b - a) * ((i + 1) / n)
                if r.contains((p + q) / 2):
                    cizili = False
                    continue
                if not cizili:
                    sonuc.moveTo(p)
                sonuc.lineTo(q)
                cizili = True
    return sonuc


def _sade(yol):
    """Aynı yöndeki ara noktaları atar: kesilen düz çizgi uzun kalsın."""
    sonuc = QPainterPath()
    for L in yol.toSubpathPolygons(QTransform()):
        N = [L[0]]
        for p in list(L)[1:]:
            if len(N) > 1:
                a, b = N[-1] - N[-2], p - N[-1]
                if abs(a.x() * b.y() - a.y() * b.x()) <= 0.004 * math.hypot(a.x(), a.y()) * math.hypot(b.x(), b.y()) and QPointF.dotProduct(a, b) >= 0:
                    N[-1] = p
                    continue
            N.append(p)
        sonuc.moveTo(N[0])
        for p in N[1:]:
            sonuc.lineTo(p)
    return sonuc


def _oge(o):
    """Öğenin katmanları, alttan üste; yerleri tahtadadır."""
    L, yer = [], yazi_yeri(o)
    ad = ADLAR[o.tur]
    if o.tur == "resim":
        im = kirpik(o)
        if not im.isNull():
            boy = max(1, round(im.width() * o.h / o.w))
            if abs(boy - im.height()) > 1:  # tahtada eni boyu ayrı değişmiş
                im = im.scaled(im.width(), boy, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
            k = Katman(ad, o.x + o.w / 2, o.y + o.h / 2, im)
            k.olcek = o.w / im.width()
            L.append(k)
    parcalar = []  # aynı kalemle çizilenler tek katmandır
    for v in T.cizim(o):
        yol = _yol(v.yol)
        if v.kalinlik and yer and T.cizgi_mi(o):
            yol = _sade(_disinda(yol, yer[1].adjusted(-6, -2, 6, 2)))
        if v.kesik:
            yol = _kesik(yol, v.kesik, v.kalinlik)
        if parcalar and v.kalinlik and parcalar[-1][1:] == [v.renk, v.kalinlik]:
            parcalar[-1][0] = parcalar[-1][0] + yoldan(yol)
        else:
            parcalar.append([yoldan(yol), v.renk, v.kalinlik])
    for i, (yollar, renk, kalinlik) in enumerate(parcalar):
        if not yollar:
            continue
        dolgu = o.dolgu and i == 0 and renk == o.dolgu and len(parcalar) > 1
        for y in yollar:
            y["kapali"] = y["kapali"] or not kalinlik
            for n in y["n"]:
                n[0], n[1] = n[0] + o.x, n[1] + o.y
        L.append(vektor_katmani(f"{ad} dolgusu" if dolgu else ad, yollar, None if kalinlik else renk, renk if kalinlik else None, kalinlik or 1))
    if yer:
        r, boy = yer[1], max(1, round(o.boy))
        satirlar = _satirlar(o.metin, o.tip, o.boy, _satir_eni(o))
        if o.hiza == "orta" or len(satirlar) == 1 or T.cizgi_mi(o):
            satirlar = ["\n".join(satirlar)]
        pay = r.height() / len(satirlar)
        for i, s in enumerate(satirlar):  # yazı katmanı satırlarını ortalar: sola dayalı satırlar ayrı ayrı gider
            if not s.strip():
                continue
            k = Katman(s.strip().split("\n")[0][:24], 0, 0, yazi={"metin": s, "font": T.YAZI_TIPLERI[o.tip], "boy": boy, "renk": T.yazi_rengi(o), "kalin": False, "italik": False})
            k.olcek = o.boy / boy
            en = (k.boyut()[0] - boy * 0.4) * k.olcek
            x = r.x() + en / 2 if o.hiza == "sol" else r.right() - en / 2 if o.hiza == "sag" else r.center().x()
            k.x, k.y = o.x + (r.center().x() if len(satirlar) == 1 else x), o.y + r.y() + (i + 0.5) * pay
            L.append(k)
    m = T.orta(o)
    for k in L:
        k.x, k.y = T.dondur((k.x, k.y), m, o.aci)
        k.aci, k.opaklik = o.aci, o.opaklik
    return L


def katmanlar(ogeler, zemin=None):
    """(en, boy, katmanlar). Her öğe kendi içinde gruptur, tahtadaki gruplar tek grup olur. zemin: arkaya konacak renk."""
    r = _alan(ogeler)
    gruplar, sonuc = {}, []
    for o in ogeler:
        L = _oge(o)
        for k in L:
            k.x, k.y = k.x - r.x(), k.y - r.y()
            if len(L) > 1 or o.grup:
                k.grup = gruplar.setdefault(("g", o.grup) if o.grup else ("o", o.id), len(gruplar) + 1)
        sonuc += L
    if zemin:
        y = QPainterPath()
        y.addRect(QRectF(0, 0, r.width(), r.height()))
        sonuc.insert(0, vektor_katmani("Tahta zemini", yoldan(y), zemin, None, 1))
    return r.width(), r.height(), sonuc
