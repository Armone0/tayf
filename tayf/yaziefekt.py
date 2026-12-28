# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Hazır yazı efektleri: tek tıkla gelen, birkaç kaydırıcısı olan görünüşler. Uzunluklar yazı boyunun yüzdesidir, yazı büyüyünce efekt de büyür."""
import math

import cv2
import numpy as np
from PyQt5.QtCore import QPointF, Qt
from PyQt5.QtGui import QBrush, QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPainterPathStroker, QPen

# tur: (ad, [(renk alanı, adı, başlangıç)], [(alan, ad, en az, en çok, başlangıç)])
TURLER = {
    "golge": ("Gölge", [("renk", "Gölge rengi", "#000000")], [("uzaklik", "Uzaklık", 0, 40, 9), ("yumusak", "Yumuşaklık", 0, 50, 8), ("guc", "Koyuluk", 0, 100, 60)]),
    "kalkik": ("Kaldırılmış", [], [("guc", "Güç", 0, 100, 70)]),
    "bos": ("İçi boş", [], [("kalin", "Kalınlık", 1, 15, 3)]),
    "kayik": ("Kayık", [("renk", "Dolgu rengi", "#ffb3a7")], [("uzaklik", "Uzaklık", 0, 25, 7), ("kalin", "Kalınlık", 1, 15, 3)]),
    "yanki": ("Yankı", [], [("uzaklik", "Uzaklık", 2, 30, 9)]),
    "cift": ("Çift renk", [("renk", "İlk renk", "#00c8f0"), ("renk2", "İkinci renk", "#ff2e63")], [("uzaklik", "Uzaklık", 1, 20, 5)]),
    "neon": ("Neon", [("renk", "Işık rengi", "#ff2bd6")], [("guc", "Güç", 10, 100, 70)]),
    "zemin": ("Zemin", [("renk", "Zemin rengi", "#ffd84d")], [("yuvarlak", "Yuvarlaklık", 0, 100, 40), ("yayil", "Genişlik", 0, 60, 20), ("guc", "Koyuluk", 5, 100, 100)]),
    "gecis": ("Geçiş", [("renk", "İkinci renk", "#ff7a59")], [("aci", "Açı", 0, 359, 0)]),
}


def oku(d):
    """Dosyadan ya da panelden gelen efekt; tanınmayan tür None, bozuk değer başlangıcına döner."""
    if not isinstance(d, dict) or d.get("tur") not in TURLER:
        return None
    _, renkler, alanlar = TURLER[d["tur"]]
    y = {"tur": d["tur"]}
    for a, _, ilk in renkler:
        y[a] = QColor(d[a]).name() if isinstance(d.get(a), str) and QColor(d[a]).isValid() else ilk
    for a, _, az, cok, ilk in alanlar:
        v = d.get(a)
        y[a] = min(max(v, az), cok) if type(v) in (int, float) and math.isfinite(v) else ilk
    return y


def _acik(renk):
    r = QColor(renk)
    return 0.299 * r.redF() + 0.587 * r.greenF() + 0.114 * r.blueF() > 0.55


def yeni(tur, yazi_rengi):
    """Türün başlangıcı. Işık yazının kendi renginden gelir; zemin yazı okunacak renkte olur."""
    e = oku({"tur": tur})
    if tur == "zemin" and _acik(yazi_rengi):
        e["renk"] = "#1f2a44"
    elif tur == "neon" and QColor(yazi_rengi).hsvSaturationF() > 0.4 and QColor(yazi_rengi).valueF() > 0.5:
        e["renk"] = QColor(yazi_rengi).name()
    return e


def pay(y):
    """Efektin yazının çevresinde istediği boşluk, piksel."""
    e = y.get("efekt")
    if not e:
        return 0
    t, k = e["tur"], math.sqrt(0.5)
    yuzde = {"golge": lambda: e["uzaklik"] * k + e["yumusak"] * 1.2, "kalkik": lambda: 34, "bos": lambda: e["kalin"] / 2,
             "kayik": lambda: max(e["kalin"] / 2, e["uzaklik"] * k), "yanki": lambda: e["uzaklik"] * 2 * k, "cift": lambda: e["uzaklik"],
             "neon": lambda: 55, "zemin": lambda: max(e["yayil"], 12), "gecis": lambda: 0}[t]()
    return y["boy"] * yuzde / 100 + 1


def _dizi(im):
    p = im.bits()
    p.setsize(im.sizeInBytes())
    return np.frombuffer(p, np.uint8).reshape(im.height(), im.bytesPerLine() // 4, 4)


def _yay(a, r):
    """Bulanıklık; geniş olanı küçük boyda yapılır."""
    if r < 0.4:
        return a
    n = max(1, int(r / 4))
    if n == 1:
        return cv2.GaussianBlur(a, (0, 0), r)
    h, w = a.shape[:2]
    k = cv2.resize(a, (max(1, w // n), max(1, h // n)), interpolation=cv2.INTER_AREA)
    return cv2.resize(cv2.GaussianBlur(k, (0, 0), r / n), (w, h), interpolation=cv2.INTER_LINEAR)


def gecis_ucu(yol, e):
    """Renk geçişinin başladığı ve bittiği nokta: harflerin kapladığı yer kadar."""
    r, a = yol.boundingRect(), math.radians(e["aci"])
    u = (abs(r.width() * math.cos(a)) + abs(r.height() * math.sin(a))) / 2
    d = QPointF(u * math.cos(a), u * math.sin(a))
    return r.center() - d, r.center() + d


def dolgu(yol, y):
    """Harflerin içi: düz renk ya da renk geçişi."""
    e = y.get("efekt")
    if not e or e["tur"] != "gecis":
        return QBrush(QColor(y["renk"]))
    g = QLinearGradient(*gecis_ucu(yol, e))
    g.setColorAt(0, QColor(y["renk"]))
    g.setColorAt(1, QColor(e["renk"]))
    return QBrush(g)


def sekiller(yol, y, satirlar):
    """Yazının bulanık olmayan parçaları, alttan üste: (yol, iç rengi, çizgi rengi, çizgi kalınlığı, saydamlık). Üstteki, yazının kendisidir."""
    e, b, kenar = y.get("efekt") or {"tur": None}, y["boy"], y.get("kenar", 0)
    t, k, renk, L = e["tur"], math.sqrt(0.5), QColor(y["renk"]).name(), []
    if t == "yanki":
        for n, opak in ((2, 0.25), (1, 0.5)):
            kay = b * e["uzaklik"] / 100 * k * n
            L.append((yol.translated(kay, kay), renk, None, 0, opak))
    elif t == "cift":
        kay = b * e["uzaklik"] / 100
        L += (yol.translated(-kay, -kay * 0.4), e["renk"], None, 0, 1), (yol.translated(kay, kay * 0.4), e["renk2"], None, 0, 1)
    elif t == "kayik":
        kay = b * e["uzaklik"] / 100 * k
        L.append((yol.translated(kay, kay), e["renk"], None, 0, 1))
    elif t == "neon":
        renk = QColor(*(round(x + (255 - x) * 0.82) for x in QColor(e["renk"]).getRgb()[:3])).name()
    elif t == "zemin":
        L.append((_zemin_yolu(yol, satirlar, b, e), e["renk"], None, 0, e["guc"] / 100))
    if t in ("bos", "kayik"):
        return [*L, (yol.simplified(), None, renk, b * e["kalin"] / 100, 1)]  # üst üste binen harf parçalarının iç çizgileri görünmesin
    if kenar:
        L.append((yol, None, y.get("kenar_renk", "#000000"), 2 * kenar, 1))
    return [*L, (yol, renk, None, 0, 1)]


def _zemin_yolu(yol, satirlar, boy, e):
    z, en = QPainterPath(), boy * e["yayil"] / 100
    z.setFillRule(Qt.WindingFill)
    if satirlar is None:  # kavisli yazıda şerit harfleri izler
        s = QPainterPathStroker()
        s.setWidth(2 * en)
        s.setJoinStyle(Qt.RoundJoin)
        z.addPath(s.createStroke(yol))
        z.addPath(yol)
        return z
    ara = max((b.top() - a.bottom() for a, b in zip(satirlar, satirlar[1:]) if b.top() - a.bottom() < boy * 0.5), default=0)
    dik = max(en * 0.35, ara / 2 + 0.5)  # satırların zemini birleşir
    for r in satirlar:
        r = r.adjusted(-en, -dik, en, dik)
        o = min(r.width(), r.height()) / 2 * e["yuvarlak"] / 100
        z.addRoundedRect(r, o, o)
    return z


def ciz(im, yol, y, s, satirlar):
    """Yazıyı efektiyle boş im'e çizer. yol: harflerin yolu, s: im'in ölçeği, satirlar: satırların dikdörtgenleri (kavislide None)."""
    e, b, kenar = y["efekt"], y["boy"], y.get("kenar", 0)
    t = e["tur"]

    def bas(hedef, yol, dolgu, cizgi=None, kalin=0.0, opak=1.0):
        c = QPainter(hedef)
        c.setRenderHint(QPainter.Antialiasing)
        c.setOpacity(opak)
        c.scale(s, s)
        if cizgi and kalin:
            c.strokePath(yol, QPen(QColor(cizgi), kalin, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        if dolgu:
            c.fillPath(yol, QBrush(QColor(dolgu)) if isinstance(dolgu, str) else dolgu)
        c.end()

    def isik(renk, kay, r, guc, kalin=0.0):
        """Yazının bulanık lekesi, im'in üstüne."""
        ara = QImage(im.size(), im.format())
        ara.fill(Qt.transparent)
        bas(ara, yol.translated(kay, kay), renk, renk, 2 * kenar + kalin)
        a = _dizi(ara)
        a[:] = np.minimum(_yay(a, r * s).astype(np.float32) * guc, 255)
        a[..., :3] = np.minimum(a[..., :3], a[..., 3:])
        c = QPainter(im)
        c.drawImage(0, 0, ara)
        c.end()
    if t == "golge":
        isik(e["renk"], b * e["uzaklik"] / 100 * math.sqrt(0.5), b * e["yumusak"] / 250, e["guc"] / 100)
    elif t == "kalkik":
        isik("#000000", b * 0.03, b * 0.1, 0.9 * e["guc"] / 100)
    elif t == "neon":
        g = e["guc"] / 100
        isik(e["renk"], 0, b * 0.17, 1.3 * g)
        isik(e["renk"], 0, b * 0.05, 1.2 * g, b * 0.03)
    elif t == "gecis" and y.get("golge"):  # öbür efektlerin düz gölgesi yok
        isik("#000000", b * 0.05, b * 0.04, 0.75)
    L = sekiller(yol, y, satirlar)
    if t == "gecis":
        L[-1] = yol, dolgu(yol, y), None, 0, 1
    for p, ic, cizgi, kalin, opak in L:
        bas(im, p, ic, cizgi, kalin, opak)


def stil(y, olcek):
    """Bulanık gölgenin ve ışığın katman efekti karşılığı: {tür: alanlar}. Yazı şekle çevrilince Ülgen'de kaybolmasın diye."""
    e, b = y.get("efekt") or {"tur": None}, y["boy"] * olcek
    t = e["tur"]
    if t == "neon":
        return {"parilti": {"renk": e["renk"], "yumusak": b * 0.34, "guc": e["guc"]}}
    g = ((e["renk"], b * e["uzaklik"] / 100, b * e["yumusak"] / 125, e["guc"]) if t == "golge" else ("#000000", b * 0.042, b * 0.2, 0.9 * e["guc"]) if t == "kalkik" else
         ("#000000", b * 0.07, b * 0.08, 75) if y.get("golge") and t in (None, "gecis") else None)
    return {"golge": dict(zip(("renk", "uzaklik", "yumusak", "guc"), g))} if g else {}
