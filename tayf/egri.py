# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Eğri hesabı: yolun üzerinde yürüme, yola oturan yazı, kalınlığı değişen çizgi, noktalardan eğri. Arayüzü bilmez."""
import math
import unicodedata

import numpy as np
from PyQt5.QtCore import QPointF, Qt
from PyQt5.QtGui import QFontMetricsF, QPainterPath, QPolygonF, QTransform


class Iz:
    """Kırık çizgiye inmiş yol; uzunluğuna göre yer ve yön verir. Kapalıysa başa döner, açıksa ucundan aynı yönde sürer."""

    def __init__(self, n, kapali=False):
        n = np.asarray(n, float).reshape(-1, 2)
        if kapali and len(n) > 1 and np.hypot(*(n[0] - n[-1])) > 1e-6:
            n = np.vstack([n, n[:1]])
        uz = np.hypot(*np.diff(n, axis=0).T) if len(n) > 1 else np.zeros(0)
        kalan = np.r_[True, uz > 1e-9]
        self.n, self.kapali = n[kalan], kapali
        self.yer = np.r_[0.0, np.cumsum(uz[kalan[1:]])]
        self.boy = float(self.yer[-1])

    def nokta(self, s):
        s = np.asarray(s, float)
        if self.boy <= 0:
            return np.broadcast_to(self.n[0], (*s.shape, 2)) + np.stack([s, 0 * s], -1)
        if self.kapali:
            s = s % self.boy
        ic = np.stack([np.interp(s, self.yer, self.n[:, i]) for i in (0, 1)], -1)
        for tasan, a, b in ((np.minimum(s, 0), 0, 1), (np.maximum(s - self.boy, 0), -2, -1)):
            d = self.n[b] - self.n[a]
            ic = ic + tasan[..., None] * d / np.hypot(*d)
        return ic


def izler(yol, sik=8):
    """QPainterPath'in parçaları, Iz olarak. sik büyüdükçe eğri daha çok noktaya iner."""
    sonuc = []
    for p in yol.toSubpathPolygons(QTransform.fromScale(sik, sik)):
        n = np.array([[q.x(), q.y()] for q in p]) / sik
        if len(n) > 1:
            sonuc.append(Iz(n, len(n) > 2 and np.hypot(*(n[0] - n[-1])) < 1e-3))
    return sonuc


def tasi(yollar, T):
    """Yolların noktaları ve tutamaçları, T ile taşınmış yeni listede."""
    def yon(x, y):
        return T.m11() * x + T.m21() * y, T.m12() * x + T.m22() * y
    return [{"kapali": y["kapali"], "n": [[*((q := T.map(QPointF(*n[:2]))).x(), q.y()), *yon(*n[2:4]), *yon(*n[4:])] for n in y["n"]]} for y in yollar]


def uzun_iz(yol):
    """Yazının oturacağı parça: en uzunu; yoksa None."""
    return max(izler(yol), key=lambda z: z.boy, default=None)


def yazi_yeri(yol):
    """Yazının yoldaki ilk yeri: (ortasının yolun yüzde kaçında olduğu, ters mi). Kapalı şekilde en üstte durur; iki durumda da düz okunur."""
    z = uzun_iz(yol)
    if not z or z.boy <= 0:
        return 50.0, False
    s = np.linspace(0, z.boy, 721)
    orta = s[z.nokta(s)[:, 1].argmin()] if z.kapali else z.boy / 2
    a, b = z.nokta(np.array([orta - z.boy * 0.02, orta + z.boy * 0.02]))
    ters = bool(b[0] < a[0])
    oran = orta / z.boy * 100
    return float(100 - oran if ters else oran) % 100, ters


def yola_yaz(metin, font, yol, bas, ters, uzak):
    """Harfleri yola dizer; harfler bükülmez, tek tek döner. bas: yazının ortası, yolun yüzdesi; uzak: yoldan uzaklık, piksel. Son satır yola en yakındır."""
    sonuc, z = QPainterPath(), uzun_iz(yol)
    sonuc.setFillRule(Qt.WindingFill)
    if not z:
        return sonuc
    if ters:
        z = Iz(z.n[::-1], z.kapali)
    olcu, satirlar = QFontMetricsF(font), unicodedata.normalize("NFC", metin).split("\n")
    for i, satir in enumerate(satirlar):
        ilk, ust = z.boy * bas / 100 - olcu.horizontalAdvance(satir) / 2, uzak + (len(satirlar) - 1 - i) * olcu.lineSpacing()
        for j, harf in enumerate(satir):
            sol, sag = (olcu.horizontalAdvance(satir[:n]) for n in (j, j + 1))
            if harf.isspace() or sag <= sol:
                continue
            a, orta, b = z.nokta(ilk + np.array([sol, (sol + sag) / 2, sag]))
            d = b - a if np.hypot(*(b - a)) > 1e-6 else np.array([1.0, 0.0])
            T, h = QTransform().translate(*orta).rotate(math.degrees(math.atan2(d[1], d[0]))), QPainterPath()
            h.addText(-(sag - sol) / 2, -ust, font, harf)
            sonuc.addPath(T.map(h))
    return sonuc


# ---------- değişken kalınlık ----------

# Ad: kalınlığın yol boyunca çarpanı, [yer, çarpan] çiftleri (yer 0: baş, 1: son)
PROFILLER = {"Sivri uçlar": [[0, 0], [0.5, 1], [1, 0]], "Başı ince": [[0, 0], [1, 1]], "Sonu ince": [[0, 1], [1, 0]], "Ortası ince": [[0, 1], [0.5, 0.25], [1, 1]]}
YASSI = 45.0  # kaligrafi ucunun ilk açısı


def _carpan(t, profil):
    """Az noktalı profil yumuşak geçer, basınçtan gelen sık noktalı olan düz."""
    x, y = np.array(profil, float).T
    if len(x) <= 3:
        i = np.clip(np.searchsorted(x, t, "right") - 1, 0, len(x) - 2)
        u = np.clip((t - x[i]) / np.maximum(x[i + 1] - x[i], 1e-9), 0, 1)
        ince, kalin = np.where(y[i] < y[i + 1], i, i + 1), np.where(y[i] < y[i + 1], i + 1, i)
        u = np.sin(np.where(y[i] < y[i + 1], u, 1 - u) * np.pi / 2)  # uçta incelen çabuk açılır, ortada incelen iki yandan yumuşak iner
        return y[ince] + (y[kalin] - y[ince]) * np.where((ince == 0) | (ince == len(x) - 1), u, u * u)
    return np.interp(t, x, y)


def serit(yol, kalinlik, profil=None, yassi=None):
    """Kalınlığı değişen çizginin dolu yolu ("sar" kuralıyla doldurulur). profil: PROFILLER'deki gibi; yassi: kaligrafi ucunun açısı."""
    sonuc = QPainterPath()
    sonuc.setFillRule(Qt.WindingFill)

    def ekle(n):
        sonuc.addPolygon(QPolygonF([QPointF(*q) for q in n]))
        sonuc.closeSubpath()
    aci = np.linspace(0, 2 * np.pi, 24, endpoint=False)
    daire = np.stack([np.cos(aci), -np.sin(aci)], 1)  # şeridin parçalarıyla aynı yönde döner; ters dönse delik açardı
    for z in izler(yol, 32):
        s = np.unique(np.r_[z.yer, np.linspace(0, z.boy, 97)])
        s = s[np.r_[True, np.diff(s) > z.boy * 1e-5]]
        p = np.stack([np.interp(s, z.yer, z.n[:, i]) for i in (0, 1)], 1)
        d = np.diff(p, axis=0)
        uz = np.hypot(*d.T)
        d /= uz[:, None]
        r = np.full(len(s), kalinlik / 2)
        if profil:
            r = r * _carpan(s / z.boy, profil)
        if yassi is not None:
            yon = np.arctan2(*np.vstack([d[:1], (d[1:] + d[:-1]) / 2, d[-1:]]).T[::-1])
            r = r * np.maximum(np.abs(np.sin(yon - math.radians(yassi))), 0.12)
        donus = np.abs(np.arctan2(d[:-1, 0] * d[1:, 1] - d[:-1, 1] * d[1:, 0], (d[:-1] * d[1:]).sum(1)))
        keskin = (donus > 0.35) | (r[1:-1] * donus > 0.8 * np.minimum(uz[1:], uz[:-1]))
        kesim = [0, *(np.nonzero(keskin)[0] + 1), len(s) - 1]
        for a, b in zip(kesim, kesim[1:]):  # keskin dönüşlerin arası tek parça; dönüşü yuvarlak kapatır
            e = d[a:b]
            n = np.vstack([e[:1], e[1:] + e[:-1], e[-1:]])
            n /= np.hypot(*n.T)[:, None]
            n = np.stack([-n[:, 1], n[:, 0]], 1) * r[a:b + 1, None]
            ekle(np.vstack([p[a:b + 1] + n, (p[a:b + 1] - n)[::-1]]))
        for i in kesim:
            if r[i] > 0.05:
                ekle(p[i] + daire * r[i])
    return sonuc


# ---------- noktalardan eğri ----------

def _bezier(P, t):
    t = np.asarray(t)[:, None]
    return (1 - t) ** 3 * P[0] + 3 * t * (1 - t) ** 2 * P[1] + 3 * t * t * (1 - t) * P[2] + t ** 3 * P[3]


def _birim(v):
    return v / (np.hypot(*v) or 1)


def _parca(n, a, b, pay, sonuc):
    """n noktalarına en az sayıda Bezier parçası uydurur (Schneider). a, b: uçların birim yönleri; içe bakarlar."""
    uz = np.hypot(*np.diff(n, axis=0).T)
    boy = uz.sum()
    P = np.array([n[0], n[0] + a * boy / 3, n[-1] + b * boy / 3, n[-1]])
    if len(n) < 3:
        sonuc.append(P)
        return
    t = np.r_[0, np.cumsum(uz)] / boy
    for tur in range(4):
        b1, b2 = 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t)
        kalan = n - ((1 - t) ** 3 + b1)[:, None] * n[0] - (t ** 3 + b2)[:, None] * n[-1]
        A = np.stack([(b1[:, None] * a).ravel(), (b2[:, None] * b).ravel()], 1)
        k = np.linalg.lstsq(A, kalan.ravel(), rcond=None)[0]
        k = [x if boy * 0.01 < x < boy * 3 else boy / 3 for x in k]
        P = np.array([n[0], n[0] + a * k[0], n[-1] + b * k[1], n[-1]])
        fark = _bezier(P, t) - n
        hata = np.hypot(*fark.T)
        if hata.max() <= pay:
            sonuc.append(P)
            return
        if hata.max() > pay * 5:
            break
        d1 = 3 * _bezier3(np.diff(P, axis=0), t)  # Newton: noktaların eğrideki yeri düzelir
        payda = (d1 ** 2).sum(1)
        t = np.clip(t - (fark * d1).sum(1) / np.maximum(payda, 1e-9), 0, 1)
        t = np.maximum.accumulate(t)
    i = min(max(int(hata.argmax()), 1), len(n) - 2)
    w = max(1, min(3, i, len(n) - 1 - i))
    yon = _birim(n[i - w] - n[i + w])
    _parca(n[:i + 1], a, yon, pay, sonuc)
    _parca(n[i:], -yon, b, pay, sonuc)


def _bezier3(P, t):
    t = np.asarray(t)[:, None]
    return (1 - t) ** 2 * P[0] + 2 * t * (1 - t) * P[1] + t * t * P[2]


def uydur(n, pay, kapali=False, koseler=()):
    """Sık noktalardan az noktalı, düzenlenebilir yol: {"kapali", "n"}. pay: en çok sapma. koseler: keskin kalacak noktaların sıraları."""
    n = np.asarray(n, float).reshape(-1, 2)
    kal = np.r_[True, np.hypot(*np.diff(n, axis=0).T) > 1e-6]
    koseler = sorted({int(kal[:i + 1].sum()) - 1 for i in koseler})
    n = n[kal]
    if kapali and len(n) > 1 and np.hypot(*(n[0] - n[-1])) < 1e-6:
        n = n[:-1]
    if len(n) < 3:
        return {"kapali": False, "n": [[*map(float, q), 0.0, 0.0, 0.0, 0.0] for q in n]}
    if kapali:
        bas = koseler[0] if koseler else 0
        n, koseler = np.vstack([n[bas:], n[:bas + 1]]), [(i - bas) % len(n) for i in koseler]
    kes = sorted({0, len(n) - 1, *koseler})
    parcalar = []
    for i, j in zip(kes, kes[1:]):
        m = n[i:j + 1]
        w = min(3, len(m) - 1)
        a, b = _birim(m[w] - m[0]), _birim(m[-1 - w] - m[-1])
        if kapali and not koseler:  # köşesiz kapalı şeklin başladığı yer de yumuşak
            a = _birim(n[w] - n[-1 - w])
            b = -a
        _parca(m, a, b, pay, parcalar)
    sonuc = [[*P[0], 0, 0, *(P[1] - P[0])] for P in parcalar]
    for s, P in zip([*sonuc[1:], None], parcalar):
        if s is None:
            if kapali:
                sonuc[0][2:4] = P[2] - P[3]
            else:
                sonuc.append([*P[3], *(P[2] - P[3]), 0, 0])
        else:
            s[2:4] = P[2] - P[3]
    return {"kapali": kapali, "n": [[float(x) for x in q] for q in sonuc]}
