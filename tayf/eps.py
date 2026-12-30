# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Çizimi EPS (PostScript 3) olarak yazma. Şekiller ve yazılar vektör kalır. PostScript'te saydamlık yoktur: yarı saydam, karışımlı ya da
gölgeli katmanın kapladığı yer, altındakilerle birlikte tek resim olarak yazılır."""
import base64
import math
import zlib

import numpy as np
from PyQt5.QtCore import QRectF, Qt
from PyQt5.QtGui import QColor, QTransform

import agrenk
import desen
from katman import (bos, cizgi_kalemi, cizgi_seridi, cizgi_ve_uclar, degisken, desen_boyalari, dizi, gecis_yeri, katmanlari_ciz,
                    kesik_boylari, kirpma_gizli, parcadan, yazidan_sekil, yol_kirpmasi, yol_kur)

PUNTO = 0.75  # bir piksel, 96 dpi'da


def _s(*x):
    return " ".join(f"{v:.3f}".rstrip("0").rstrip(".") if v else "0" for v in x)


def _renk(r):
    r = QColor(r)
    return f"{r.redF():.4g} {r.greenF():.4g} {r.blueF():.4g}"


def _yol(yol, kapali=False):
    d, i = ["n"], 0
    while i < yol.elementCount():
        e = yol.elementAt(i)
        if e.isMoveTo():
            if kapali and i:
                d.append("h")
            d.append(_s(e.x, e.y) + " m")
        elif e.isCurveTo():
            d.append(_s(*(z for j in range(i, i + 3) for z in (yol.elementAt(j).x, yol.elementAt(j).y))) + " c")
            i += 2
        else:
            d.append(_s(e.x, e.y) + " l")
        i += 1
    return " ".join(d + ["h"] * kapali)


def _sar(yol):
    return yol.fillRule() == Qt.WindingFill


def _doldur(yol, renk):
    return f"{_yol(yol)} {_renk(renk)} rg {'fill' if _sar(yol) else 'eofill'}"


def _matris(T):
    return f"[{T.m11():.6f} {T.m12():.6f} {T.m21():.6f} {T.m22():.6f} {T.dx():.4f} {T.dy():.4f}] concat"


def _gecis(yol, a, b, renkler, daire=False):
    yer = _s(a.x(), a.y(), 0, a.x(), a.y(), max((b - a).x(), 0.01)) if daire else _s(a.x(), a.y(), b.x(), b.y())
    r1, r2 = (_renk(r) for r in renkler)
    return (f"q {_yol(yol)} {'clip' if _sar(yol) else 'eoclip'} n <</ShadingType {3 if daire else 2} /ColorSpace /DeviceRGB /Coords [{yer}] /Extend [true true] "
            f"/Function <</FunctionType 2 /Domain [0 1] /C0 [{r1}] /C1 [{r2}] /N 1>>>> shfill Q")


def _sekil(v):
    """Şeklin PostScript satırları, kendi koordinatında."""
    if v.get("sembol"):
        return [x for k in parcadan(v["sembol"]["parcalar"], QTransform.fromTranslate(v["w"] / 2, v["h"] / 2)) for x in ("q", _matris(k.matris()), *_sekil(k.vektor), "Q")]
    s, yol = [], yol_kur(v)
    if v["dolgu"]:
        if v.get("ag"):
            im, r = agrenk.resim(v["ag"], v["w"], v["h"])
            s += [f"q {_yol(yol)} {'clip' if _sar(yol) else 'eoclip'} n", *_resim(im, r), "Q"]
        elif v.get("gecis"):
            s.append(_gecis(yol, *gecis_yeri(v), (v["dolgu"], v["gecis"]["renk"]), v["gecis"]["daire"]))
        else:
            s.append(_doldur(yol, v["dolgu"]))
    if v.get("desen"):
        s.append(f"q {_yol(yol)} {'clip' if _sar(yol) else 'eoclip'} n /karo {{")
        s += [_doldur(y, b.color()) for y, b, _ in desen_boyalari(v["desen"])] + ["} bind def"]
        s += [f"q {_matris(T)} karo Q" for T in desen.yerler(v["desen"], v["w"], v["h"])] + ["Q"]
    if v["cizgi"]:
        cizgi, uclar = cizgi_ve_uclar(v)
        if degisken(v):
            s.append(_doldur(cizgi_seridi(v, cizgi), v["cizgi"]))
        else:
            kesik = _s(*(x * v["kalinlik"] for x in kesik_boylari(v))) if v.get("kesik") else ""
            k = cizgi_kalemi(v)
            uc = {Qt.FlatCap: 0, Qt.RoundCap: 1, Qt.SquareCap: 2}[k.capStyle()]
            kose = {Qt.MiterJoin: 0, Qt.SvgMiterJoin: 0, Qt.RoundJoin: 1, Qt.BevelJoin: 2}[k.joinStyle()]
            yollar = [_yol(cizgi)] if any(v.get("uc") or ()) else [_yol(yol_kur({"yollar": [y]}), y["kapali"]) for y in v["yollar"]]
            s.append(f"{_renk(v['cizgi'])} rg {_s(v['kalinlik'])} setlinewidth {uc} setlinecap {kose} setlinejoin {2 * k.miterLimit():g} setmiterlimit [{kesik}] 0 setdash")
            s += [y + " stroke" for y in yollar]
        if not uclar.isEmpty():
            s.append(_doldur(uclar, v["cizgi"]))
    return s


def _resim(im, r):
    """Opak resim, r dikdörtgenine."""
    a = dizi(im)[:, :im.width(), 2::-1]
    veri = base64.a85encode(zlib.compress(np.ascontiguousarray(a).tobytes(), 9), wrapcol=100).decode()
    w, h = im.width(), im.height()
    return ["q", f"{_s(r.x(), r.y())} translate {_s(r.width(), r.height())} scale /DeviceRGB setcolorspace",
            f"<</ImageType 1 /Width {w} /Height {h} /BitsPerComponent 8 /Decode [0 1 0 1 0 1] /Interpolate true /ImageMatrix [{w} 0 0 {h} 0 0]",
            "/DataSource currentfile /ASCII85Decode filter /FlateDecode filter>> image", veri + "~>", "Q"]


def _duz(v):
    """Şeklin parçalarında da saydamlık ve karışım yok mu?"""
    return all(p["opaklik"] == 1 and p["karisim"] == "Normal" and _duz(p["vektor"]) for ad in ("sembol", "desen") if v.get(ad) for p in v[ad]["parcalar"]) \
        and not (v.get("desen") and any(p["vektor"].get("gecis") or p["vektor"].get("ag") for p in v["desen"]["parcalar"]))


def _vektorleri(k):
    """Katmanın şekil karşılığı; yoksa None."""
    if k.opaklik < 1 or k.karisim != "Normal" or k.pers or k.stil or k.sinir or k.ayar or k.im:
        return None
    if k.vektor:
        return [k] if _duz(k.vektor) else None
    e = k.yazi.get("efekt")
    if k.yazi.get("golge") or e and e["tur"] != "gecis":
        return None
    L = yazidan_sekil(k)
    return L if all(x.opaklik == 1 for x in L) else None


def yaz(katmanlar, w, h):
    s = ["%!PS-Adobe-3.0 EPSF-3.0", f"%%BoundingBox: 0 0 {math.ceil(w * PUNTO)} {math.ceil(h * PUNTO)}", f"%%HiResBoundingBox: 0 0 {w * PUNTO:g} {h * PUNTO:g}",
         "%%LanguageLevel: 3", "%%Creator: Tayf", "%%Pages: 1", "%%EndComments", "%%Page: 1 1",
         "20 dict begin /m {moveto} bind def /l {lineto} bind def /c {curveto} bind def /h {closepath} bind def /n {newpath} bind def",
         "/q {gsave} bind def /Q {grestore} bind def /rg {setrgbcolor} bind def",
         f"q 0 {h * PUNTO:g} translate {PUNTO} -{PUNTO} scale 0 0 {w} {h} rectclip"]
    for i, k in enumerate(katmanlar):
        if not k.gorunuyor() or k.opaklik <= 0 or kirpma_gizli(katmanlar, i):
            continue
        kirpma = yol_kirpmasi(katmanlar, i)
        a = dizi(k.im)[:, :k.im.width()] if k.im else None
        if k.im and not (k.maske or k.stil or k.sinir or k.suzgec or k.pers) and k.opaklik == 1 and k.karisim == "Normal" and (a[..., 3] == 255).all():
            boya = [_renk(QColor(*(int(x) for x in a[0, 0, 2::-1]))) + f" rg 0 0 {k.im.width()} {k.im.height()} rectfill"] if (a == a[0, 0]).all() \
                else _resim(k.im, QRectF(0, 0, k.im.width(), k.im.height()))
            L = [(k, boya)]
        else:
            L = [(x, _sekil(x.vektor)) for x in V] if (V := _vektorleri(k)) is not None else None
        if L is None or k.kirp and kirpma is None:
            r = _kapladigi(k, w, h)
            if r is None:
                continue
            o = min(3.0, math.sqrt(30e6 / (r.width() * r.height())))
            im = bos(max(1, round(r.width() * o)), max(1, round(r.height() * o)))
            im.fill(Qt.white)
            katmanlari_ciz(im, katmanlar[:i + 1], QTransform.fromTranslate(-r.x(), -r.y()) * QTransform.fromScale(im.width() / r.width(), im.height() / r.height()))
            s += _resim(im, r)
            continue
        s.append("q")
        if kirpma is not None:
            s.append(f"{_yol(kirpma)} {'clip' if _sar(kirpma) else 'eoclip'} n")
        for x, satirlar in L:
            s += ["q", _matris(x.matris()), *satirlar, "Q"]
        s.append("Q")
    return ("\n".join(s + ["Q end", "showpage", "%%EOF", ""])).encode("ascii")


def _kapladigi(k, w, h):
    r = QRectF(0, 0, w, h)
    if not (k.ayar or k.stil):  # efekt katmanın dışına taşar
        r &= k.matris().mapRect(QRectF(0, 0, *k.boyut())).adjusted(-1, -1, 1, 1)
    r = QRectF(r.toAlignedRect()) & QRectF(0, 0, w, h)
    return None if r.isEmpty() else r
