# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Umay'ın hazır malzemesi ve hesabı: boyutlar, şablonlar, öğeler, yazı kombinasyonları, zeminler, paletler, boyuta uyarlama.
Pencereyi bilmez. Şablonlar ve öğeler Tayf için çizildi; dışarıdan görsel alınmaz."""
import math
import random

import cv2
import numpy as np
from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import QColor, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPainterPathStroker, QRadialGradient, QTransform

import ikon
import yaziefekt
from duzen import cerceveye_koy, kutusu
from katman import Katman, bos, dizi, taban, vektor_katmani, yoldan
from sayfa import BILGI, KUTU, Metin

EKRAN = {"dpi": 96, "kenar": 0.0, "sutun": 1, "aralik": 0.0, "tasma": 0.0}
# (ad, tür, en, boy, dpi). 96: ekran için, 300: baskı
BOYUTLAR = [("Dikey gönderi", "Gönderi", 1080, 1350, 96), ("Kare gönderi", "Gönderi", 1080, 1080, 96),
            ("Hikâye, kısa video kapağı", "Hikâye", 1080, 1920, 96), ("Video kapağı", "Video kapağı", 1280, 720, 96),
            ("Yatay gönderi", "Gönderi", 1600, 900, 96), ("Kanal kapağı", "Kapak", 2560, 1440, 96), ("Profil kapağı", "Kapak", 1584, 396, 96),
            ("Sunum (16:9)", "Sunum", 1920, 1080, 96), ("Albüm kapağı", "Kapak", 1600, 1600, 96), ("Kitap kapağı", "Kapak", 1600, 2560, 96),
            ("Masaüstü duvar kâğıdı", "Duvar kâğıdı", 2560, 1440, 96), ("Telefon duvar kâğıdı", "Duvar kâğıdı", 1440, 3120, 96),
            ("Davetiye (127 x 178 mm)", "Baskı", 1500, 2102, 300), ("Kartvizit (85 x 55 mm)", "Baskı", 1004, 650, 300),
            ("A4 dikey", "Baskı", 2480, 3508, 300), ("A4 yatay", "Baskı", 3508, 2480, 300), ("A3 afiş", "Baskı", 3508, 4961, 300),
            ("Bağlantı görseli", "Gönderi", 1200, 627, 96), ("İnce kapak", "Kapak", 1500, 500, 96), ("A5 el ilanı", "Baskı", 1748, 2480, 300),
            ("Kare çıkartma (50 mm)", "Baskı", 591, 591, 300)]
FOTO_YERI = "Fotoğraf yeri"
ZEMIN, DESEN = "Zemin", "Desen"


def bilgi(w, h, dpi=96):
    return {**BILGI, **EKRAN, "w": w, "h": h, "dpi": dpi}


# ---------- renk ----------

PALETLER = {
    "Gün batımı": ("#2d1e2f", "#a63d57", "#f25c54", "#f7b267", "#fff3e2"), "Deniz": ("#0b2545", "#13517a", "#2a9db0", "#8fd3d1", "#f2fbfa"),
    "Orman": ("#1b3022", "#356b45", "#7a9e5b", "#cfd99b", "#f7f6e7"), "Kahve": ("#2f1d14", "#6f4630", "#b07d53", "#e2c29a", "#fbf4ea"),
    "Lavanta": ("#2a1f4a", "#5b4a94", "#9a83cf", "#d3c4ee", "#f8f5fd"), "Nar": ("#2b0f1a", "#7d1535", "#d02f4b", "#f29ca0", "#fdf1ef"),
    "Limon": ("#24261d", "#5a6124", "#b7ab21", "#f6dd4a", "#fffbe3"), "Gece": ("#0e1020", "#2b2f63", "#5961c9", "#a3a9f2", "#f1f2ff"),
    "Şeker": ("#3b2350", "#b0428f", "#f06fa4", "#ffc0cf", "#fff5f7"), "Toprak": ("#33251c", "#7a4a2f", "#c0693c", "#dfae79", "#f8efe2"),
    "Neon": ("#111118", "#4326c9", "#ff2e93", "#2ee6c8", "#f6fffd"), "Siyah beyaz": ("#111111", "#4a4a4a", "#8c8c8c", "#cfcfcf", "#ffffff")}
DUZ_RENKLER = ("#ffffff", "#f4ede4", "#ffe8d6", "#fde2e4", "#e2ece9", "#dfe7fd", "#ffd166", "#f7b267", "#f25c54", "#d02f4b", "#f06fa4", "#9a83cf",
               "#5961c9", "#2a9db0", "#2a9d8f", "#7a9e5b", "#356b45", "#b07d53", "#6f4630", "#cfcfcf", "#6b7280", "#2b2f63", "#14213d", "#111111")
GECISLER = (("#ff5f6d", "#ffc371"), ("#f25c54", "#a63d57"), ("#ffd166", "#f06fa4"), ("#f06fa4", "#5b4a94"), ("#4776e6", "#8e54e9"), ("#0b2545", "#2a9db0"),
            ("#2a9db0", "#cfd99b"), ("#1b3022", "#7a9e5b"), ("#fbf4ea", "#e2c29a"), ("#f8f5fd", "#d3c4ee"), ("#2b2f63", "#0e1020"), ("#4a4a4a", "#111111"))


def parlaklik(r):
    """0 siyah, 1 beyaz; gözün algıladığı parlaklık (WCAG)."""
    return sum(o * (v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4) for o, v in zip((0.2126, 0.7152, 0.0722), QColor(r).getRgbF()))


def karsitlik(a, b):
    a, b = sorted((parlaklik(a), parlaklik(b)))
    return (b + 0.05) / (a + 0.05)


def _yerleri(k):
    """Katmandaki renklerin durduğu (sözlük, anahtar) yerler."""
    if k.vektor:
        v = k.vektor
        yer = [(v, a) for a in ("dolgu", "cizgi") if v[a]]
        return yer + ([(v["gecis"], "renk")] if v["dolgu"] and v.get("gecis") else [])
    if not k.yazi:
        return []
    e = k.yazi.get("efekt") or {}
    return [(k.yazi, "renk"), *([(k.yazi, "kenar_renk")] if k.yazi.get("kenar") else []), *((e, a) for a in ("renk", "renk2") if a in e)]


def renkler(sayfalar):
    """Tasarımdaki ayrı renkler, kapladığı yere göre büyükten küçüğe."""
    d = {}
    for k in (k for s in sayfalar for k in s):
        w, h = k.boyut()
        for x, a in _yerleri(k):
            r = QColor(x[a]).name()
            d[r] = d.get(r, 0) + w * h * k.olcek ** 2 * (0.2 if k.yazi else 1)
    return sorted(d, key=d.get, reverse=True)


def renk_degistir(sayfalar, esleme):
    """Renkleri {eski: yeni} sözlüğüne göre değiştirilmiş yeni sayfalar; verilenler değişmez."""
    sonuc = [[k.kopya() for k in s] for s in sayfalar]
    for k in (k for s in sonuc for k in s):
        for x, a in _yerleri(k):
            x[a] = esleme.get(QColor(x[a]).name(), x[a])
        k.degisti()
    return sonuc


def palet_esle(var, palet):
    """Tasarımın renklerini koyudan açığa sırasını bozmadan palete yayar; paletten çok renk varsa aradakiler karışımdır."""
    var, p = sorted(var, key=parlaklik), sorted(palet, key=parlaklik)
    if len(var) == 1:
        return {var[0]: p[len(p) // 2]}
    d = {}
    if len(p) == 1:  # tek renkten açıklı koyulu palet
        r = QColor(p[0])
        p = [r.darker(320).name(), p[0], QColor.fromHslF(max(r.hslHueF(), 0), r.hslSaturationF() * 0.5, 0.95).name()]
    son, n = len(p) - 1, len(var) - 1
    yerler = [round(i * son / n) for i in range(n + 1)]
    if n > son:  # paletin her rengi en az bir yerde olduğu gibi geçer, kalanlar aradadır
        yerler = np.interp(range(n + 1), [round(j * n / son) for j in range(son + 1)], range(son + 1)).tolist()
    for r, yer in zip(var, yerler):
        a, b = QColor(p[int(yer)]), QColor(p[min(int(yer) + 1, len(p) - 1)])
        d[r] = QColor(*(round(x + (y - x) * (yer % 1)) for x, y in zip(a.getRgb()[:3], b.getRgb()[:3]))).name()
    return d


def foto_paletleri(im):
    """Fotoğraftan çıkan beşer renklik paletler, koyudan açığa: {ad: renkler}."""
    a = dizi(im.scaled(120, 120, Qt.KeepAspectRatio, Qt.SmoothTransformation))
    a = a.reshape(-1, 4) if a.shape[1] * 4 == a.strides[0] else a.reshape(-1, 4).copy()
    a = a[a[:, 3] > 200][:, 2::-1]  # saydam yer renk sayılmaz
    if len(a) < 5:
        a = np.full((5, 3), 128, np.uint8)
    lab = cv2.cvtColor((a[None] / 255).astype(np.float32), cv2.COLOR_RGB2LAB)[0]
    cv2.setRNGSeed(1)  # aynı fotoğraf hep aynı paleti versin
    _, yer, orta = cv2.kmeans(lab, min(12, len(np.unique(lab, axis=0))), None, (3, 30, 0.5), 3, cv2.KMEANS_PP_CENTERS)
    sayi = np.bincount(yer.ravel(), minlength=len(orta)) / len(lab)
    secilen = [int(sayi.argmax())]  # en çok olan, sonra ötekilere en uzak ve en canlı olanlar
    while len(secilen) < 5:
        uzak = np.min([np.linalg.norm(orta - orta[i], axis=1) for i in secilen], 0)
        i = int((uzak * (0.35 + np.sqrt(sayi)) * (1 + np.hypot(orta[:, 1], orta[:, 2]) / 60)).argmax())
        if uzak[i] < 1:
            break
        secilen.append(i)
    L = sorted(orta[secilen].tolist())
    while len(L) < 5:  # tek renkli fotoğraf
        L = sorted([*L, [min(max(L[-1][0] + (18 if L[-1][0] < 80 else -18 * len(L)), 5), 97), *L[-1][1:]]])

    def palet(isik, renk):
        lab = np.float32([[min(max(i + (h - i) * isik, 0), 100), x * renk, y * renk] for (i, x, y), h in zip(L, (14, 34, 56, 78, 96))])
        rgb = cv2.cvtColor(lab[None], cv2.COLOR_LAB2RGB)[0]
        return tuple("#%02x%02x%02x" % tuple(int(v) for v in np.clip(x * 255 + 0.5, 0, 255)) for x in rgb)
    # Tasarımda yazı okunsun diye açıklı koyulu olanlar da önerilir.
    return {"Fotoğraftaki gibi": palet(0, 1), "Dengeli": palet(0.75, 1), "Canlı": palet(0.6, 1.5), "Yumuşak": palet(0.6, 0.55)}


def zemin_rengi(katmanlar):
    k = next((k for k in katmanlar if k.vektor and k.kilit and k.ad == ZEMIN), None)
    return k.vektor["dolgu"] or "#ffffff" if k else "#ffffff"


def yazi_rengi(katmanlar):
    """Zeminde rahat okunan renk: önce tasarımın kendi renkleri."""
    z = zemin_rengi(katmanlar)
    return max((*(r for r in renkler([katmanlar]) if karsitlik(r, z) >= 7), "#1d1d1d", "#ffffff"),
               key=lambda r: (karsitlik(r, z) >= 7, r not in ("#1d1d1d", "#ffffff"), karsitlik(r, z)))


def vurgu_rengi(katmanlar):
    """Yeni öğenin rengi: tasarımda zeminden ayrılan en canlı renk."""
    z = zemin_rengi(katmanlar)
    var = [r for r in renkler([katmanlar]) if karsitlik(r, z) >= 1.6 and QColor(r).hsvSaturation() > 60]
    return max(var, key=lambda r: QColor(r).hsvSaturation()) if var else "#f25c54" if karsitlik("#f25c54", z) >= 1.6 else "#ffd166"


# ---------- öğeler ----------

def _cicek(uc, ic, dis):
    """Yumuşak girintili kapalı şekil."""
    y, n = QPainterPath(), uc * 24
    for i in range(n):
        a = 2 * math.pi * i / n
        r = ic + (dis - ic) * (0.5 + 0.5 * math.cos(a * uc))
        q = QPointF(50 + r * math.sin(a), 50 - r * math.cos(a))
        y.lineTo(q) if i else y.moveTo(q)
    y.closeSubpath()
    return y


def _leke(tohum):
    """Rastgele ama her seferinde aynı çıkan, yumuşak leke."""
    r = random.Random(tohum)
    n = 7
    q = [QPointF(50 + u * math.sin(2 * math.pi * i / n), 50 - u * math.cos(2 * math.pi * i / n)) for i, u in enumerate(r.uniform(30, 50) for _ in range(n))]
    y = QPainterPath(q[0])
    for i in range(n):  # noktalardan geçen düzgün eğri (Catmull-Rom)
        a, b, c, d = (q[(i + j) % n] for j in (-1, 0, 1, 2))
        y.cubicTo(b + (c - a) / 6, c - (d - b) / 6, c)
    y.closeSubpath()
    return y


def _tekrar(parca, *yerler):
    y = QPainterPath()
    for x0, y0 in yerler:
        y.addPath(parca.translated(x0, y0))
    return y


def _daire(r):
    y = QPainterPath()
    y.addEllipse(QPointF(0, 0), r, r)
    return y


def _kalin(yol, kalinlik):
    c = QPainterPathStroker()
    c.setWidth(kalinlik)
    c.setCapStyle(Qt.RoundCap)
    c.setJoinStyle(Qt.RoundJoin)
    return c.createStroke(yol).simplified()


def _dalga(uc, boy, kalinlik=5):
    y = QPainterPath(QPointF(0, 50))
    for i in range(uc):
        x, o = i * 100 / uc, 100 / uc
        y.cubicTo(x + o * 0.36, 50 - boy, x + o * 0.64, 50 + boy, x + o, 50)
    return _kalin(y, kalinlik)


def _isin(n):
    y = QPainterPath()
    for i in range(n):
        T = QTransform().translate(50, 50).rotate(360 * i / n)
        p = QPainterPath(QPointF(-2.5, -24))
        for q in ((2.5, -24), (1.2, -50), (-1.2, -50)):
            p.lineTo(*q)
        p.closeSubpath()
        y.addPath(T.map(p))
    return y


def _dal():
    """Karşılıklı yaprakları olan dal."""
    y = _kalin(_yol("M50 98 C50 70 50 40 50 10"), 1.6)
    yaprak = _yol("M0 0 C8 -14 24 -16 32 -12 C26 0 12 6 0 0")
    for i in range(5):
        for yon in (1, -1):
            o = 1 - i * 0.12
            y = y.united(QTransform().translate(50, 84 - i * 16).scale(yon * o, o).map(yaprak))
    return y.united(_yol("M50 16 C44 8 46 2 50 0 C54 2 56 8 50 16"))


def _yol(d):
    return ikon._parca(f"d{d}")


def _konfeti():
    r, y = random.Random(4), QPainterPath()
    for i in range(34):
        p = QPainterPath()
        if i % 3:
            p.addRoundedRect(QRectF(-2.6, -1.1, 5.2, 2.2), 0.6, 0.6)
        else:
            p.addEllipse(QPointF(0, 0), 1.5, 1.5)
        y.addPath(QTransform().translate(r.uniform(4, 96), r.uniform(4, 96)).rotate(r.uniform(0, 180)).map(p))
    return y


_T = ikon.tanimdan
def _yirtik():
    r, y = random.Random(2), QPainterPath(QPointF(2, 14))
    y.lineTo(98, 14)
    for i in range(25):
        y.lineTo(98 - i * 4, 82 + r.uniform(-4, 4))
    y.closeSubpath()
    return y


def _spiral():
    y = QPainterPath(QPointF(50, 50))
    for i in range(1, 181):
        a = i / 180 * 2 * math.pi * 3.5
        y.lineTo(50 + i / 4 * math.cos(a), 50 + i / 4 * math.sin(a))
    return _kalin(y, 4)


def _serpme(parca, tohum, n):
    """Üst üste binmeden, farklı boy ve eğimde dağılmış parçalar."""
    r, y, konan = random.Random(tohum), QPainterPath(), []
    for _ in range(4000):
        if len(konan) == n:
            break
        u = r.uniform(5, 14)
        x, z = r.uniform(u, 100 - u), r.uniform(u, 100 - u)
        if all(math.hypot(x - a, z - b) > u + c + 1 for a, b, c in konan):
            konan.append((x, z, u))
            y.addPath(QTransform().translate(x, z).rotate(r.uniform(-25, 25)).scale(u / 48, u / 48).translate(-50, -50).map(parca))
    return y


def _defne():
    yaprak, y = _yol("M0 0 C5 -9 15 -11 21 -6 C16 2 7 5 0 0"), QPainterPath()
    for yon in (1, -1):
        for i in range(1, 8):
            a = math.radians(100 - i * 19)
            for don in (-62, 18):
                T_ = QTransform().translate(50 + yon * 38 * math.cos(a), 52 + 38 * math.sin(a)).scale(yon, 1).rotate(-i * 19 + don)
                y.addPath(T_.scale(0.72, 0.72).map(yaprak))
    return y.simplified()


def _dal_ince():
    y, yaprak = _kalin(_yol("M12 96 C30 70 50 44 90 8"), 1.6), _yol("M0 0 C2 -12 12 -20 24 -22 C24 -10 14 -1 0 0")
    for i, (x, z) in enumerate(((24, 79), (37, 62), (51, 46), (65, 32))):
        o = 1 - i * 0.1
        y = y.united(QTransform().translate(x, z).rotate(-38).scale(o, o).map(yaprak)).united(QTransform().translate(x, z).rotate(48).scale(o, o).map(yaprak))
    return y


def _nokta_gecisi():
    y = QPainterPath()
    for j in range(9):
        for i in range(9):
            y.addEllipse(QPointF(6 + i * 11, 6 + j * 11), 0.8 + j * 0.55, 0.8 + j * 0.55)
    return y


def _gun():
    y = _yol("M26 78 C26 46 74 46 74 78 Z")
    for i in range(7):
        t = QTransform().translate(50, 78).rotate(-75 + i * 25)
        y.addPath(t.map(_T("+l 5 0 -34 0 -48")))
    y.addPath(_T("+l 4 4 86 96 86"))
    return y


SEKILLER = {
    "Kare": lambda: _T("+r 2 2 96 96 0"), "Yuvarlak kare": lambda: _T("+r 2 2 96 96 16"), "Daire": lambda: _T("+c 50 50 48"),
    "Düğme": lambda: _T("+r 2 34 96 32 16"), "Üçgen": lambda: _T("+p 50 6 96 90 4 90"), "Eşkenar dörtgen": lambda: _T("+p 50 2 98 50 50 98 2 50"),
    "Beşgen": lambda: _T("+g 5 48"), "Altıgen": lambda: _T("+g 6 48"), "Yıldız": lambda: _T("+s 5 48 20"), "Çok köşeli rozet": lambda: _T("+s 16 48 40"),
    "Yarım daire": lambda: _yol("M2 74 C2 10 98 10 98 74 Z"), "Çeyrek daire": lambda: _yol("M4 96 L4 4 C55 4 96 45 96 96 Z"),
    "Kemer": lambda: _yol("M12 98 L12 44 C12 -10 88 -10 88 44 L88 98 Z"), "Konuşma balonu": lambda: _T(ikon.IKONLAR["Konuşma balonu"]),
    "Şerit": lambda: _T(ikon.IKONLAR["Şerit"]), "Artı": lambda: _T(ikon.IKONLAR["Artı"]),
    "Elips": lambda: _yol("M2 50 C2 14 98 14 98 50 C98 86 2 86 2 50 Z"), "Sekizgen": lambda: _T("+g 8 48"), "Paralelkenar": lambda: _T("+p 26 22 98 22 74 78 2 78"),
    "Yamuk": lambda: _T("+p 24 22 76 22 98 78 2 78"), "Hilal": lambda: _T(ikon.IKONLAR["Ay"]), "Dört uçlu yıldız": lambda: _T("+s 4 48 18"),
    "Patlama": lambda: _T("+s 12 48 30"), "Ok bloğu": lambda: _T("+p 2 24 72 24 98 50 72 76 2 76 24 50"),
    "Düşünce balonu": lambda: _T("+c 28 36 20;+c 52 28 24;+c 74 38 20;+r 26 30 50 28 10;+c 30 74 7;+c 18 88 4"),
    "Yırtık kâğıt": lambda: _yirtik(), "Bilet": lambda: _T("+r 2 24 96 52 6;-c 2 50 9;-c 98 50 9")}
CIZGILER = {
    "Düz çizgi": lambda: _T("+r 0 48 100 3 0"), "Yuvarlak uçlu": lambda: _T("+r 0 46 100 7 3.5"),
    "Kesik çizgi": lambda: _tekrar(_T("+r 0 48 10 3.5 1.5"), *((i * 15, 0) for i in range(7))),
    "Noktalı çizgi": lambda: _tekrar(_daire(2.6), *((3 + i * 10.4, 50) for i in range(10))),
    "Dalgalı çizgi": lambda: _dalga(4, 20), "Çift çizgi": lambda: _T("+r 0 44 100 2.5 0;+r 0 52 100 2.5 0"),
    "Ortası yıldızlı": lambda: _tekrar(_T("+r 0 48.500 40 3 1.5"), (0, 0), (60, 0)).united(QTransform().translate(43, 43).scale(0.14, 0.14).map(_T("+s 5 48 20"))),
    "İnce ok": lambda: _kalin(_yol("M3 50 L96 50 M80 36 L96 50 L80 64"), 4), "Kalın ok": lambda: _T("+p 2 40 62 40 62 22 98 50 62 78 62 60 2 60"),
    "Zikzak": lambda: _kalin(_yol("M3 60 L15 40 L27 60 L39 40 L51 60 L63 40 L75 60 L87 40 L97 57"), 4),
    "Çift uçlu ok": lambda: _kalin(_yol("M4 50 L96 50 M80 36 L96 50 L80 64 M20 36 L4 50 L20 64"), 4),
    "Dönen ok": lambda: _kalin(_yol("M20 74 C2 40 26 12 54 14 C84 18 96 54 74 76 C68 82 60 86 50 86 M66 70 L50 86 L68 98"), 4.5),
    "Kalpli çizgi": lambda: _tekrar(_T("+r 0 48.500 40 3 1.5"), (0, 0), (60, 0)).united(QTransform().translate(43, 43).scale(0.14, 0.14).map(_T(ikon.IKONLAR["Kalp"]))),
    "Fırça çizgisi": lambda: _yol("M2 54 C10 44 22 46 34 45 C56 43 76 42 98 46 C92 50 96 52 88 54 C70 54 50 58 36 57 C24 57 12 62 2 54 Z"),
    "Kıvrık ok": lambda: _kalin(_yol("M6 78 C16 30 58 14 92 34 M74 20 L92 34 L76 50"), 4.5)}
SUSLER = {
    "Leke 1": lambda: _leke(3), "Leke 2": lambda: _leke(11), "Leke 3": lambda: _leke(28), "Çiçek": lambda: _cicek(6, 28, 49), "Papatya": lambda: _cicek(10, 34, 49),
    "Işınlar": lambda: _isin(16), "Halka": lambda: _T("+c 50 50 48;-c 50 50 38"), "Halkalar": lambda: _T("+c 50 50 48;-c 50 50 45;+c 50 50 36;-c 50 50 33;+c 50 50 24;-c 50 50 21"),
    "Noktalar": lambda: _tekrar(_daire(3), *((8 + x * 16.8, 8 + y * 16.8) for x in range(6) for y in range(6))),
    "Eğik çizgiler": lambda: _tekrar(_yol("M0 100 L8 100 L36 0 L28 0 Z"), *((x * 16, 0) for x in range(5))), "Konfeti": _konfeti, "Dal": _dal,
    "Tırnak": lambda: _tekrar(_yol("M22 84 C8 84 2 72 2 58 C2 36 18 20 40 16 L42 24 C30 30 24 38 24 46 C36 44 44 52 44 64 C44 76 34 84 22 84 Z"), (0, 0), (54, 0)),
    "Parıltı": lambda: _yol("M50 2 C54 36 64 46 98 50 C64 54 54 64 50 98 C46 64 36 54 2 50 C36 46 46 36 50 2 Z"),
    "Karalama": lambda: _kalin(_yol("M4 60 C20 20 34 20 30 56 C28 84 50 20 58 34 C66 50 50 80 64 70 C80 58 84 40 96 48"), 4),
    "Fırça izi": lambda: _yol("M4 40 C18 24 48 30 94 26 C90 32 98 36 95 44 C99 52 92 58 96 66 C70 70 40 66 10 74 C14 66 2 62 6 54 C0 50 8 46 4 40 Z"),
    "Spiral": lambda: _spiral(), "Defne": lambda: _defne(), "Kalpler": lambda: _serpme(_T(ikon.IKONLAR["Kalp"]), 8, 12), "Yıldızlar": lambda: _serpme(_T("+s 5 48 20"), 5, 14),
    "Kabarcıklar": lambda: _serpme(_T("+c 50 50 48;-c 50 50 40"), 9, 12), "Üçgenler": lambda: _tekrar(QTransform.fromScale(0.13, 0.13).map(_T("+p 50 6 96 90 4 90")),
                                                                                                       *((x * 21 + 1, y * 21 + 1) for x in range(5) for y in range(5))),
    "Taç": lambda: _T("+p 8 78 4 26 28 48 50 14 72 48 96 26 92 78;+r 8 82 84 9 3"), "Vurgu çizgileri": lambda: _T("+l 7 50 34 50 8;+l 7 28 42 14 20;+l 7 72 42 86 20;+l 7 16 62 2 54;+l 7 84 62 98 54"),
    "Köşe süsü": lambda: _kalin(_yol("M4 96 L4 24 C4 10 10 4 24 4 L96 4 M14 96 L14 34 C14 20 20 14 34 14 L96 14"), 2.5),
    "Çizgili çerçeve": lambda: _T("+r 2 2 96 96 4;-r 4 4 92 92 3;+r 7 7 86 86 2;-r 8 8 84 84 1"),
    "Nokta geçişi": lambda: _nokta_gecisi(), "Dağlar": lambda: _T("+p 2 86 34 26 50 52 62 34 98 86;-p 34 20 18 37 28 42 33 37 38 42 54 37"),
    "Dalgalar": lambda: _tekrar(_dalga(3, 26, 4), (0, -30), (0, -10), (0, 10), (0, 30)), "Güneş doğuşu": lambda: _gun(),
    "Yapraklar": lambda: _dal_ince(), "Altı çizili": lambda: _yol("M2 52 C30 42 70 40 98 46 C74 48 52 52 30 60 C24 62 12 62 2 52 Z")}
CERCEVELER = {ad: f for ad, f in (
    ("Kare çerçeve", SEKILLER["Kare"]), ("Yuvarlak kare çerçeve", SEKILLER["Yuvarlak kare"]), ("Daire çerçeve", SEKILLER["Daire"]),
    ("Kemer çerçeve", SEKILLER["Kemer"]), ("Dikey çerçeve", lambda: _T("+r 14 2 72 96 5")), ("Yatay çerçeve", lambda: _T("+r 2 20 96 60 5")),
    ("Leke çerçeve", SUSLER["Leke 2"]), ("Çiçek çerçeve", SUSLER["Çiçek"]), ("Altıgen çerçeve", SEKILLER["Altıgen"]),
    ("Kalp çerçeve", lambda: _T(ikon.IKONLAR["Kalp"])), ("Elips çerçeve", SEKILLER["Elips"]), ("Yıldız çerçeve", lambda: _T("+s 5 48 26")),
    ("Bulut çerçeve", lambda: _T(ikon.IKONLAR["Bulut"])), ("Damla çerçeve", lambda: _T(ikon.IKONLAR["Damla"])), ("Yarım daire çerçeve", SEKILLER["Yarım daire"]),
    ("Yaprak çerçeve", lambda: _yol("M4 4 L62 4 C84 4 96 16 96 38 L96 96 L38 96 C16 96 4 84 4 62 Z")), ("Fırça izi çerçeve", SUSLER["Fırça izi"]))}
EK_IKONLAR = {
    "Takvim": "+r 8 14 84 80 9;-r 16 38 68 48 3;+r 26 4 9 20 4;+r 65 4 9 20 4;+r 25 47 13 11 2;+r 44 47 13 11 2;+r 63 47 13 11 2;+r 25 65 13 11 2;+r 44 65 13 11 2",
    "Kilit": "+c 50 34 24;-c 50 34 15;-r 20 44 60 20 0;+r 16 44 68 50 9;-c 50 64 7;-r 46.500 66 7 15 2", "Kitap": "+p 4 16 46 24 46 92 4 82;+p 96 16 54 24 54 92 96 82",
    "Büyüteç": "+c 40 40 34;-c 40 40 24;+l 14 65 65 90 90", "Kulaklık": "+c 50 50 44;-c 50 50 35;-r 0 54 100 46 0;+r 6 50 20 38 8;+r 74 50 20 38 8",
    "Mikrofon": "+r 35 4 30 54 15;+d M20 40 L28 40 C28 80 72 80 72 40 L80 40 C80 66 68 76 54 78 L54 90 L68 90 L68 97 L32 97 L32 90 L46 90 L46 78 C32 76 20 66 20 40 Z",
    "Kupa": "+c 24 28 16;-c 24 28 9;+c 76 28 16;-c 76 28 9;+d M26 8 L74 8 L74 34 C74 54 64 64 50 64 C36 64 26 54 26 34 Z;+r 45 60 10 20 0;+r 30 80 40 12 3",
    "Bayrak": "+r 14 4 8 92 4;+d M22 10 C44 0 58 24 90 12 L90 56 C58 68 44 44 22 54 Z", "Araba": "+d M4 62 C4 52 8 48 18 46 L28 28 C30 24 34 22 38 22 L64 22 C68 22 72 24 74 28 L84 46 C92 48 96 52 96 60 L96 72 L4 72 Z;-p 32 45 40 30 48 30 48 45;-p 53 45 53 30 63 30 71 45;+c 27 73 12;-c 27 73 5;+c 73 73 12;-c 73 73 5",
    "Uçak": "+d M50 3 C56 3 58 12 58 20 L58 36 L96 60 L96 70 L58 58 L57 78 L70 88 L70 95 L50 90 L30 95 L30 88 L43 78 L42 58 L4 70 L4 60 L42 36 L42 20 C42 12 44 3 50 3 Z",
    "Paylaş": "+c 76 18 15;+c 22 50 15;+c 76 82 15;+l 7 22 50 76 18;+l 7 22 50 76 82", "Grafik": "+r 8 56 18 36 3;+r 32 36 18 56 3;+r 56 46 18 46 3;+r 80 12 18 80 3",
    "Bisiklet": "+c 22 66 20;-c 22 66 15;+c 78 66 20;-c 78 66 15;+l 5 22 66 40 36 66 36 50 66 22 66;+l 5 50 66 40 36;+l 5 78 66 62 24 74 24;+l 5 32 34 46 34",
    "Pati": "+c 20 42 11;+c 40 22 12;+c 62 22 12;+c 81 42 11;+d M50 46 C66 46 80 66 78 80 C76 94 60 88 50 88 C40 88 24 94 22 80 C20 66 34 46 50 46 Z",
    "Kar tanesi": "+l 6 50 4 50 96;+l 6 10 27 90 73;+l 6 10 73 90 27;+l 5 38 10 50 22 62 10;+l 5 38 90 50 78 62 90;+l 5 12 44 26 37 24 20;+l 5 88 56 74 63 76 80;+l 5 12 56 26 63 24 80;+l 5 88 44 74 37 76 20",
    "Mezuniyet": "+p 50 14 98 38 50 62 2 38;+d M22 54 L50 68 L78 54 L78 74 C68 86 32 86 22 74 Z;+l 5 90 42 90 72;+c 90 76 5"}
IKON_OGE = {ad: (lambda t=t: _T(t)) for ad, t in {**ikon.IKONLAR, **EK_IKONLAR}.items()}

# Çok renkli, birlikte seçilen öğeler: (100'lük karede yol, renk) ya da {yazi: metin...}. İlk sıradaki en altta durur.
def _cikartma(*parcalar, kenar=4.0):
    """Çevresine beyaz kesim payı konmuş çıkartma."""
    dis = QPainterPath()
    dis.setFillRule(Qt.WindingFill)
    for yol, _ in (p for p in parcalar if isinstance(p, tuple)):
        dis = dis.united(yol)
    return [(_kalin(dis, 2 * kenar).united(dis), "#ffffff"), *parcalar]


def _yaz(metin, y, boy, renk, font="Montserrat", x=5, en=90, **ek):
    return {"metin": metin, "x": x, "y": y, "en": en, "boy": boy, "renk": renk, "font": font, **ek}


def _yuz(y=50, renk="#2d1e2f"):
    """Gülen yüz."""
    return [(_T(f"+c 38 {y - 4} 4;+c 62 {y - 4} 4"), renk), (_kalin(_yol(f"M36 {y + 9} C42 {y + 19} 58 {y + 19} 64 {y + 9}"), 3.5), renk),
            (_T(f"+c 28 {y + 7} 5;+c 72 {y + 7} 5"), "#f29ca0")]


def _kup(renk, ust):
    return [(_T("+c 72 56 15;-c 72 56 8"), renk), (_T("+r 16 36 54 48 14"), renk), (_T("+r 16 36 54 12 6"), ust)]


CIKARTMALAR = {
    "Gülen güneş": lambda: _cikartma((_isin(12).united(_T("+c 50 50 30")), "#f7b267"), (_T("+c 50 50 28"), "#ffd166"), *_yuz()),
    "Gülen yıldız": lambda: _cikartma((_kalin(_T("+s 5 44 24"), 6).united(_T("+s 5 44 24")), "#ffd166"), *_yuz(50)),
    "Gülen kalp": lambda: _cikartma((_T(ikon.IKONLAR["Kalp"]), "#f06fa4"), *_yuz(40)),
    "Gülen bulut": lambda: _cikartma((_T(ikon.IKONLAR["Bulut"]), "#a9d6ee"), *_yuz(58)),
    "Gökkuşağı": lambda: _cikartma(*((_T(f"+c 50 74 {r};-r 0 74 100 60 0"), c) for r, c in ((46, "#d02f4b"), (38, "#f7b267"), (30, "#ffd166"), (22, "#7a9e5b"), (14, "#5961c9"))),
                                   (_T("+c 50 74 6;-r 0 74 100 60 0"), "#ffffff"), (_T("+c 12 76 9;+c 24 72 11;+c 32 78 8"), "#dff0fa"), (_T("+c 88 76 9;+c 76 72 11;+c 68 78 8"), "#dff0fa")),
    "Sıcak içecek": lambda: _cikartma(*_kup("#c0693c", "#8a4a2a"), (_kalin(_yol("M32 28 C26 20 38 16 32 6 M46 28 C40 20 52 16 46 6 M60 28 C54 20 66 16 60 6"), 3), "#b9b2aa"),
                                      (QTransform().translate(33, 50).scale(0.2, 0.2).map(_T(ikon.IKONLAR["Kalp"])), "#fff3e2")),
    "Pasta": lambda: _cikartma((_T("+r 12 50 76 40 6"), "#f29ca0"), (_yol("M12 56 C12 48 16 46 24 46 L76 46 C84 46 88 48 88 56 C88 66 78 66 76 58 C74 70 62 70 60 60 C58 68 46 68 44 60 C42 72 28 70 26 60 C24 66 12 66 12 56 Z"), "#fff3e2"),
                               (_T("+r 12 74 76 5 0"), "#d02f4b"), (_T("+r 47 24 6 22 2"), "#5961c9"), (_yol("M50 6 C58 15 56 23 50 23 C44 23 42 15 50 6 Z"), "#ffb703")),
    "Balonlar": lambda: _cikartma((_kalin(_yol("M30 46 C32 66 46 74 50 96 M70 46 C68 66 54 74 50 96 M50 40 C52 60 48 76 50 96"), 1.2), "#6b7280"), (_yol("M30 8 C48 8 48 34 30 48 C12 34 12 8 30 8 Z"), "#2a9db0"),
                                  (_yol("M70 8 C88 8 88 34 70 48 C52 34 52 8 70 8 Z"), "#f7b267"), (_yol("M50 2 C70 2 70 30 50 44 C30 30 30 2 50 2 Z"), "#f25c54"), (_yol("M42 10 C38 14 38 20 40 24 C42 18 44 14 42 10 Z"), "#ffd9d6")),
    "Hediye": lambda: _cikartma((_T("+r 14 44 72 48 4"), "#5961c9"), (_T("+r 9 32 82 15 3"), "#4a51ad"), (_T("+r 43 32 14 60 0"), "#ffd166"),
                                (_yol("M50 32 C40 6 14 10 22 26 C26 32 40 32 50 32 C60 32 74 32 78 26 C86 10 60 6 50 32 Z").subtracted(_yol("M46 28 C40 14 26 16 30 24 C32 28 40 28 46 28 Z M54 28 C60 14 74 16 70 24 C68 28 60 28 54 28 Z")), "#ffd166")),
    "Kaktüs": lambda: _cikartma((_T("+r 37 14 26 56 13;+r 16 32 12 26 6;+r 16 48 26 10 5;+r 72 24 12 28 6;+r 58 42 26 10 5").simplified(), "#5a9367"), (_kalin(_yol("M46 24 L46 60 M54 24 L54 60"), 1.6), "#86bb91"),
                                (_T("+p 28 66 72 66 66 95 34 95"), "#c0693c"), (_T("+r 24 62 52 9 3"), "#a95530"), (_cicek(5, 4, 9).translated(0, -38), "#f06fa4")),
    "Kedi": lambda: _cikartma((_T("+p 18 14 44 32 20 50;+p 82 14 56 32 80 50;+c 50 54 34").simplified(), "#f7b267"), (_T("+p 24 24 34 32 25 40;+p 76 24 66 32 75 40"), "#f29ca0"), (_T("+c 37 50 4.5;+c 63 50 4.5"), "#2d1e2f"),
                              (_T("+p 45 58 55 58 50 64"), "#d02f4b"), (_kalin(_yol("M50 64 C50 72 40 72 38 67 M50 64 C50 72 60 72 62 67 M8 54 L26 57 M8 66 L26 63 M92 54 L74 57 M92 66 L74 63"), 2), "#2d1e2f")),
    "Işık": lambda: _cikartma((_yol("M50 8 C76 8 86 28 78 46 C72 58 66 62 65 72 L35 72 C34 62 28 58 22 46 C14 28 24 8 50 8 Z"), "#ffd166"), (_T("+r 36 74 28 7 3;+r 39 84 22 7 3"), "#6b7280"),
                              (_kalin(_yol("M42 70 L42 48 L50 54 L58 48 L58 70"), 2.5), "#c0693c")),
    "Ateş": lambda: _cikartma((_yol("M52 3 C58 24 84 34 84 64 C84 84 68 97 50 97 C32 97 16 84 16 64 C16 48 26 40 30 28 C36 34 38 38 40 42 C48 34 52 20 52 3 Z"), "#f25c54"), (_yol("M52 44 C56 56 68 62 68 76 C68 88 60 95 50 95 C40 95 32 88 32 76 C32 66 38 62 42 56 C44 60 46 62 47 64 C51 58 52 52 52 44 Z"), "#ffd166")),
    "Yeni": lambda: _cikartma((_T("+s 16 46 38"), "#f25c54"), _yaz("YENİ", 34, 26, "#ffffff", "Bebas Neue", harf=4)),
    "İndirim": lambda: _cikartma((_T("+c 50 50 45"), "#d02f4b"), (_T("+c 50 50 41;-c 50 50 40"), "#ffffff"), _yaz("%20", 24, 34, "#ffffff", "Bebas Neue"), _yaz("indirim", 58, 13, "#ffd166", kalin=True)),
    "Teşekkürler": lambda: _cikartma((_yol("M50 16 C82 16 97 30 97 50 C97 70 82 84 50 84 C18 84 3 70 3 50 C3 30 18 16 50 16 Z"), "#5b4a94"), _yaz("teşekkürler", 37, 15, "#ffffff", "Pacifico")),
    "Vay": lambda: _cikartma((_T("+s 14 47 32"), "#ffd166"), _yaz("VAY!", 33, 25, "#d02f4b", "Bebas Neue")),
    "Son gün": lambda: _cikartma((_T("+r 6 32 88 36 6"), "#14213d"), _yaz("SON GÜN", 38, 18, "#fca311", "Oswald", kalin=True)),
    "Fiyat etiketi": lambda: _cikartma((_T("+p 4 50 26 24 96 24 96 76 26 76;-c 23 50 5"), "#2a9d8f"), _yaz("99 TL", 38, 19, "#ffffff", x=28, en=66, kalin=True)),
    "El yapımı": lambda: _cikartma((_T("+c 50 50 46"), "#f4ede4"), (_T("+c 50 50 42;-c 50 50 41"), "#7a4a2f"), _yaz("el yapımı", 32, 19, "#7a4a2f", "Caveat", kalin=True),
                                   (QTransform().translate(41, 58).scale(0.18, 0.18).map(_T(ikon.IKONLAR["Kalp"])), "#c0693c")),
    "Yapışkan not": lambda: [(_yol("M6 6 L94 6 L94 72 L72 94 L6 94 Z"), "#ffe27a"), (_yol("M94 72 L72 94 L72 72 Z"), "#e6bf45"), _yaz("Notunu\nburaya yaz", 28, 17, "#33251c", "Caveat", x=12, en=76, kalin=True)],
    "Bant": lambda: [(_yol("M4 38 L96 34 L94 40 L97 45 L94 50 L97 55 L95 62 L4 66 L7 60 L3 55 L6 50 L3 44 Z"), "#f2d6a2"), (_kalin(_yol("M12 60 L22 40 M28 60 L38 40 M44 59 L54 39 M60 58 L70 38 M76 58 L86 38"), 2.4), "#e6bd74")],
    "Raptiye": lambda: [(_T("+p 48 56 52 56 50 97"), "#8c8c8c"), (_T("+r 38 26 24 24 4"), "#b4263e"), (_T("+r 28 48 44 10 5;+r 32 18 36 12 6"), "#d02f4b")],
    "Polaroid": lambda: [(_T("+r 11 2 78 96 2"), "#ffffff"), (_T("+r 17 8 66 68 1"), FOTO_YERI)],
    "Telefon ekranı": lambda: [(_T("+r 25 1 50 98 8"), "#1b1d24"), (_T("+r 27.500 3.500 45 93 6"), FOTO_YERI), (_T("+r 43 6 14 3 1.5"), "#1b1d24")],
    "Pencere": lambda: [(_T("+r 2 12 96 76 4"), "#e9ecf2"), (_T("+c 8 19 1.8"), "#f25c54"), (_T("+c 13.500 19 1.8"), "#ffd166"), (_T("+c 19 19 1.8"), "#7a9e5b"), (_T("+r 4 26 92 60 2"), FOTO_YERI)],
    "Film karesi": lambda: [(_T("+r 2 14 96 72 2").subtracted(_tekrar(_T("+r 0 0 6 6 1"), *((5 + i * 10.4, y) for i in range(9) for y in (17.5, 76.5)))), "#1b1d24"), (_T("+r 8 28 84 44 2"), FOTO_YERI)]}
OGELER = {"Şekiller": SEKILLER, "Fotoğraf çerçeveleri": CERCEVELER, "Çıkartmalar": CIKARTMALAR, "Çizgiler": CIZGILER, "Süsler": SUSLER, "İkonlar": IKON_OGE}


def sekil(yol, x, y, en, renk, ad, boy=None):
    """100'lük karede çizilmiş yolu, sol üst köşesi (x, y) olan en x boy yere oturtur; boy verilmezse oran korunur."""
    r = yol.boundingRect()
    ox = en / r.width()
    oy = boy / r.height() if boy else ox
    yollar = yoldan(QTransform().translate(x, y).scale(ox, oy).translate(-r.x(), -r.y()).map(yol))
    for a in yollar:
        a["kapali"] = True
    return vektor_katmani(ad, yollar, renk, None, 6)


def oge(tur, ad, x, y, boy, renk):
    """Ortası (x, y), uzun kenarı boy olan öğenin katmanları. Çıkartmalar kendi renkleriyle gelir."""
    if tur == "Çıkartmalar":
        return _cok_renkli(CIKARTMALAR[ad](), ad, x, y, boy)
    yol = OGELER[tur][ad]()
    r = yol.boundingRect()
    o = boy / max(r.width(), r.height())
    k = sekil(yol, x - r.width() * o / 2, y - r.height() * o / 2, r.width() * o, renk, FOTO_YERI if tur == "Fotoğraf çerçeveleri" else ad)
    if tur != "Fotoğraf çerçeveleri":
        return [k]
    L = [k]
    cerceveye_koy(L, k, Katman("Örnek görsel", 0, 0, ornek_resim(0)))
    return L


def _cok_renkli(parcalar, ad, x, y, boy):
    kutu = QRectF()
    for p in parcalar:
        if isinstance(p, tuple):
            kutu = kutu.united(p[0].boundingRect())
    o, L = boy / max(kutu.width(), kutu.height()), []
    sol, ust = x - kutu.center().x() * o, y - kutu.center().y() * o
    for p in parcalar:
        if isinstance(p, dict):
            ek = {a: v for a, v in p.items() if a not in ("metin", "x", "y", "en", "boy", "renk", "font")}
            L.append(yazi(p["metin"], sol + p["x"] * o, ust + p["y"] * o, p["en"] * o, max(4, round(p["boy"] * o)), p["renk"], p["font"], **{"aralik": 100, **ek}))
            continue
        r = p[0].boundingRect()
        foto = p[1] == FOTO_YERI
        k = sekil(p[0], sol + r.x() * o, ust + r.y() * o, r.width() * o, "#d9d9d9" if foto else p[1], FOTO_YERI if foto else ad)
        L.append(k)
        if foto:
            cerceveye_koy(L, k, Katman("Örnek görsel", 0, 0, ornek_resim(1, *((960, 1200) if r.height() >= r.width() else (1280, 800)))))
    for k in L:
        k.grup = 1
    return L


def foto_cercevesi(k):
    """Fotoğraf koymak için çizilmiş çerçeve mi? Öbür şekillere fotoğraf yalnız istenince konur."""
    return bool(k and k.vektor and k.ad == FOTO_YERI)


# ---------- örnek görseller ----------

MANZARA = ((("#f9c784", "#f2706b", "#7a3b69"), "#fff1cf", ("#a24a6f", "#6b2f5e", "#3c1d44")), (("#8fd3e8", "#d6f0ef", "#fdf6e3"), "#fff7d6", ("#7fb7a4", "#3f8577", "#1f5651")),
           (("#1a1c4b", "#4b3f8f", "#d67ba8"), "#fdf3ff", ("#4a3a80", "#2b2560", "#15153a")), (("#f3e3cf", "#ecc9a5", "#dba47c"), "#fff8ea", ("#c58a63", "#97603f", "#5e3926")))


def ornek_resim(no=0, w=960, h=1200):
    """Fotoğraf gelene kadar çerçevede duran, çizilmiş manzara."""
    gok, gunes, tepe = MANZARA[no % len(MANZARA)]
    im = bos(w, h)
    c = QPainter(im)
    c.setRenderHint(QPainter.Antialiasing)
    g = QLinearGradient(0, 0, 0, h * 0.75)
    for i, r in enumerate(gok):
        g.setColorAt(i / 2, QColor(r))
    c.fillRect(0, 0, w, h, g)
    o, isik = QPointF(w * 0.64, h * 0.36), QColor(gunes)
    g = QRadialGradient(o, w * 0.5)
    isik.setAlpha(130)
    g.setColorAt(0, isik)
    isik.setAlpha(0)
    g.setColorAt(1, isik)
    c.fillRect(0, 0, w, h, g)
    c.setPen(Qt.NoPen)
    c.setBrush(QColor(gunes))
    c.drawEllipse(o, w * 0.1, w * 0.1)
    for i, r in enumerate(tepe):
        ust = h * (0.56 + i * 0.13)
        y = QPainterPath(QPointF(0, h))
        for j in range(41):
            x = j / 40
            y.lineTo(x * w, ust - h * (0.055 * math.sin(x * (5 + 2 * i) + i * 2 + no) + 0.022 * math.sin(x * (13 - i) + no * 3)))
        y.lineTo(w, h)
        c.fillPath(y, QColor(r))
    c.end()
    return im


# ---------- yazı ----------

def yazi(metin, x, y, en, boy, renk, font="Montserrat", kalin=False, hiza="orta", **ek):
    """Sol üst köşesi (x, y), genişliği en olan, yüksekliği metnine uyan yazı."""
    k = Metin(metin.split("\n")[0][:24], 0, 0, yazi={**KUTU, "metin": metin, "font": font, "boy": boy, "renk": renk, "kalin": kalin, "italik": False,
                                                    "en": en, "yuk": 30000, "hiza": hiza, **ek})
    k.yazi["yuk"] = math.ceil(k.duzen()[1])
    k.degisti()
    k.x, k.y = x + en / 2, y + k.yazi["yuk"] / 2
    return k


def _satirlar(x, y, en, *satirlar):
    """Alt alta yazılar: (metin, boy, renk, üst boşluk, ayarlar). (katmanlar, bittiği yer)"""
    L = []
    for metin, boy, renk, bosluk, ek in satirlar:
        L.append(yazi(metin, x, y + bosluk, en, boy, renk, **ek))
        y += bosluk + L[-1].yazi["yuk"]
    return L, y


# Ad: w genişliğinde, (renk, vurgu) ile kurulan satırlar. boy ve boşluk genişliğin binde biridir.
KOMBINLER = {
    "Büyük ve ince": lambda r, v: (("BÜYÜK\nBAŞLIK", 190, r, 0, {"font": "Bebas Neue", "aralik": 88}), ("kısa bir açıklama satırı", 48, r, 6, {"font": "Poppins"})),
    "El yazısı": lambda r, v: (("Merhaba", 190, v, 0, {"font": "Pacifico"}), ("BURAYA BİR ŞEY YAZ", 44, r, 0, {"kalin": True, "harf": 20})),
    "Zarif": lambda r, v: (("Özel gün", 150, r, 0, {"font": "Playfair Display", "italik": True}), ("12 OCAK CUMARTESİ", 42, v, 14, {"harf": 25})),
    "Haber": lambda r, v: (("SON DAKİKA", 54, v, 0, {"font": "Oswald", "kalin": True, "harf": 15, "hiza": "sol"}),
                            ("Dikkat çeken başlığı buraya yaz", 112, r, 8, {"font": "Oswald", "kalin": True, "hiza": "sol", "aralik": 100})),
    "Not": lambda r, v: (("unutma!", 170, v, 0, {"font": "Caveat", "kalin": True}), ("küçük bir not düş", 78, r, 0, {"font": "Caveat"})),
    "Dergi": lambda r, v: (("Hikâyenin\nbaşlığı", 140, r, 0, {"font": "Playfair Display", "kalin": True, "hiza": "sol", "aralik": 95}),
                            ("Yazının kısa özeti burada durur, iki satıra kadar uzar.", 46, r, 20, {"font": "Lora", "hiza": "sol"})),
    "İndirim": lambda r, v: (("%50", 330, v, 0, {"font": "Bebas Neue", "aralik": 85}), ("BÜYÜK İNDİRİM", 72, r, 0, {"kalin": True, "harf": 5})),
    "Dış çizgili": lambda r, v: (("YENİ", 230, zit(r), 0, {"kalin": True, "kenar": 5, "kenar_renk": r}), ("sezon başladı", 66, r, 0, {"font": "Poppins"}))}


# Birbirine yakışan (başlık, metin) yazı tipleri; hepsi Tayf'la gelir.
ESLER = (("Montserrat", "Poppins"), ("Playfair Display", "Lora"), ("Bebas Neue", "Montserrat"), ("Oswald", "Poppins"), ("Pacifico", "Poppins"),
         ("Caveat", "Montserrat"), ("Playfair Display", "Poppins"), ("Lora", "Montserrat"), ("Bebas Neue", "Lora"), ("Oswald", "Lora"))


def _en_uzun(k):
    return max((QFontMetricsF(k._font()).horizontalAdvance(x) for x in k.yazi["metin"].split()), default=0)


def _tip_ver(k, font):
    """Yazı tipini değiştirir; kutusu uzamasın ve kelime bölünmesin diye gerekirse yazıyı küçültür, ortası yerinde kalır."""
    if k.yazi["font"] == font:
        return
    orta, yuk = (k.x, k.y), k.duzen()[1] if k.kutulu() else 0
    k.yazi = {**k.yazi, "font": font}
    k.degisti()
    if k.kutulu():
        ilk = k.yazi["boy"]
        while k.yazi["boy"] > max(4, ilk * 0.4) and (k.duzen()[1] > yuk * 1.08 or _en_uzun(k) > k.yazi["en"]):
            k.yazi["boy"] = max(4, int(k.yazi["boy"] * 0.95))
            k.degisti()
        k.yazi["yuk"] = max(1, math.ceil(k.duzen()[1]))
        k.degisti()
    k.x, k.y = orta


def yazi_tipi_ver(sayfalar, baslik, govde):
    """Her sayfada büyük yazılar baslik, küçükler govde yazı tipini alır; yeni sayfalar döner, verilenler değişmez."""
    sonuc = [[k.kopya() for k in s] for s in sayfalar]
    for s in sonuc:
        yazilar = [k for k in s if k.yazi and not k.kilit]
        cok = max((k.yazi["boy"] * k.olcek for k in yazilar), default=0)
        for k in yazilar:
            _tip_ver(k, baslik if k.yazi["boy"] * k.olcek >= cok * 0.6 else govde)
    return sonuc


STIL = {"font": "Montserrat", "renk": "#1d1d1d", "kalin": False, "italik": False, "kenar": 0, "kenar_renk": "#000000", "golge": False, "kavis": 0, "harf": 0,
        "aralik": 120, "hiza": "orta"}


def stil_al(k, w, h):
    """Yazının metni dışındaki her şeyi; boyu sayfaya göre oranlıdır, başka boydaki tasarımda da aynı durur."""
    y = {**KUTU, **k.yazi}
    return stil_oku({**{a: y.get(a, v) for a, v in STIL.items()}, "efekt": y.get("efekt"), "oran": y["boy"] * k.olcek / min(w, h),
                     "kenar": (y.get("kenar") or 0) / y["boy"]})


def stil_oku(d):
    """Dosyadan gelen stil; bozuk alan başlangıcına döner, stil değilse None."""
    if not isinstance(d, dict) or not isinstance(d.get("font"), str):
        return None

    def sayi(a, az, cok, ilk):
        v = d.get(a)
        return min(max(v, az), cok) if type(v) in (int, float) and math.isfinite(v) else ilk

    def renk(a):
        return QColor(d[a]).name() if isinstance(d.get(a), str) and QColor(d[a]).isValid() else STIL[a]
    return {"font": d["font"], "renk": renk("renk"), "kenar_renk": renk("kenar_renk"), **{a: d.get(a) is True for a in ("kalin", "italik", "golge")},
            "kenar": sayi("kenar", 0, 1, 0), "kavis": round(sayi("kavis", -100, 100, 0)), "harf": round(sayi("harf", -20, 200, 0)), "aralik": sayi("aralik", 10, 1000, 120),
            "hiza": d["hiza"] if d.get("hiza") in ("sol", "orta", "sag", "iki") else "orta", "efekt": yaziefekt.oku(d.get("efekt")), "oran": sayi("oran", 0.005, 2, 0.06)}


def stil_yazisi(stil, w, h, olcek=1.0):
    """Stilin bu sayfadaki yazı alanları."""
    boy = min(max(4, round(stil["oran"] * min(w, h) / olcek)), 5000)
    return {**{a: v for a, v in stil.items() if a != "oran"}, "boy": boy, "kenar": round(stil["kenar"] * boy)}


def zit(r):
    return "#ffffff" if parlaklik(r) < 0.3 else "#1d1d1d"


def kombin(ad, x, y, en, renk, vurgu):
    """Ortası (x, y) olan, birlikte seçilen yazı grubu."""
    satirlar = [(m, max(4, round(b * en / 1000)), r, a * en / 1000, {**ek, **({"kenar": max(1, round(ek["kenar"] * en / 1000))} if ek.get("kenar") else {})})
                for m, b, r, a, ek in KOMBINLER[ad](renk, vurgu)]
    L, alt = _satirlar(x - en / 2, 0, en, *satirlar)
    for k in L:
        k.y, k.grup = k.y + y - alt / 2, 1
    return L


# ---------- zemin ----------

def zemin(w, h, renk, gecis=None, aci=45):
    k = sekil(_T("+r 0 0 100 100 0"), -2, -2, w + 4, renk, ZEMIN, h + 4)
    if gecis:
        k.vektor["gecis"] = {"renk": gecis, "aci": aci, "daire": False}
    k.kilit = True
    return k


def _kareler(w, h, adim):
    """Şaşırtmalı sıralarda, sayfayı dolduran noktalar."""
    for j in range(math.ceil(h / adim) + 1):
        for i in range(math.ceil(w / adim) + 1):
            yield (i + j % 2 / 2) * adim, j * adim


def _desen_yolu(ad, w, h):
    a = min(w, h) / 12
    if ad == "Puantiye":
        return _tekrar(_daire(a * 0.14), *_kareler(w, h, a))
    if ad == "Artılar":
        return _tekrar(QTransform.fromScale(a / 300, a / 300).map(_T("+r 40 10 20 80 0;+r 10 40 80 20 0")), *_kareler(w, h, a))
    if ad == "Yıldızlar":
        return _tekrar(QTransform.fromScale(a / 170, a / 170).map(SUSLER["Parıltı"]()), *_kareler(w, h, a * 1.4))
    if ad in ("Kalpler", "Çiçekler", "Üçgenler"):
        parca = {"Kalpler": lambda: _T(ikon.IKONLAR["Kalp"]), "Çiçekler": SUSLER["Çiçek"], "Üçgenler": SEKILLER["Üçgen"]}[ad]()
        return _tekrar(QTransform.fromScale(a / 230, a / 230).map(parca), *_kareler(w, h, a * 1.1))
    if ad == "Baklava":
        return _tekrar(_yol(f"M0 {-a * 0.5} L{a * 0.36} 0 L0 {a * 0.5} L{-a * 0.36} 0 Z"), *((x * 0.8, y) for x, y in _kareler(w * 1.25, h, a)))
    if ad == "Konfeti":
        return _tekrar(QTransform.fromScale(a / 25, a / 25).map(_konfeti()), *((i * a * 4, j * a * 4) for i in range(math.ceil(w / a / 4)) for j in range(math.ceil(h / a / 4))))
    y = QPainterPath()
    if ad == "Dama":
        for j in range(math.ceil(h / a)):
            for i in range(j % 2, math.ceil(w / a), 2):
                y.addRect(i * a, j * a, min(a, w - i * a), min(a, h - j * a))
        return y
    if ad in ("Balık pulu", "Zikzak"):
        for j in range(math.ceil(h / a * 2) + 1):
            if ad == "Zikzak":
                if j % 2:
                    continue
                d = QPainterPath(QPointF(0, j * a / 2))
                for i in range(1, math.ceil(w / a * 2) + 1):
                    d.lineTo(i * a / 2, j * a / 2 + (a * 0.35 if i % 2 else 0))
                y.addPath(_kalin(d, a * 0.09))
                continue
            for i in range(math.ceil(w / a) + 1):
                d = QPainterPath()
                x = (i + j % 2 / 2) * a
                d.arcMoveTo(x - a / 2, j * a / 2 - a / 2, a, a, 180)
                d.arcTo(x - a / 2, j * a / 2 - a / 2, a, a, 180, 180)
                y.addPath(_kalin(d, a * 0.06))
        return y
    if ad == "Çizgiler":
        for i in range(-math.ceil(h / a), math.ceil(w / a) + 1):
            y.addPolygon(QTransform.fromTranslate(i * a, 0).map(_yol(f"M0 {h} L{a * 0.35} {h} L{h + a * 0.35} 0 L{h} 0 Z")).toFillPolygon())
        return y
    if ad == "Kareler":
        for i in range(1, math.ceil(max(w, h) / a)):
            if i * a < w:
                y.addRect(i * a, 0, a * 0.04, h)
            if i * a < h:
                y.addRect(0, i * a, w, a * 0.04)
        return y
    for j in range(math.ceil(h / a) + 1):  # Dalgalar
        d, ust = QPainterPath(QPointF(0, j * a)), a * 0.45
        for i in range(math.ceil(w / a / 2) + 1):
            x = i * a * 2
            d.cubicTo(x + a * 0.7, j * a - ust, x + a * 1.3, j * a + ust, x + a * 2, j * a)
        y.addPath(_kalin(d, a * 0.1))
    return y


DESENLER = ("Puantiye", "Çizgiler", "Kareler", "Dalgalar", "Artılar", "Yıldızlar", "Kalpler", "Çiçekler", "Üçgenler", "Baklava", "Konfeti", "Dama", "Balık pulu", "Zikzak")
DOKULAR = ("Kâğıt", "Kumlu", "Keten", "Suluboya", "Mermer", "Karatahta")


def doku(ad, w, h):
    """Zeminin rengini bozmadan açıp koyultan, saydam doku. Resimdir; en çok 1400 px üretilir, sayfaya büyütülür."""
    o = max(1, max(w, h) / 1400)
    en, boy = math.ceil(w / o), math.ceil(h / o)
    r = np.random.default_rng(7)

    def bulut(*boylar):
        """Farklı boylarda yumuşak gürültünün toplamı, -1 ile 1 arası."""
        t = np.zeros((boy, en), np.float32)
        for b, guc in boylar:
            kucuk = r.normal(0, 1, (max(2, round(boy / b)) + 2, max(2, round(en / b)) + 2)).astype(np.float32)
            t += guc * cv2.resize(kucuk, (en, boy), interpolation=cv2.INTER_CUBIC)
        return t / max(float(np.abs(t).max()), 1e-6)
    ince = r.normal(0, 1, (boy, en)).astype(np.float32)
    if ad == "Kâğıt":
        t = 0.09 * cv2.GaussianBlur(ince, (0, 0), 1.1) * 2.5 + 0.10 * bulut((180, 1), (30, 0.5))
    elif ad == "Kumlu":
        t = 0.13 * ince
    elif ad == "Keten":
        yatay, dikey = cv2.blur(ince, (41, 1)), cv2.blur(r.normal(0, 1, (boy, en)).astype(np.float32), (1, 41))
        t = 0.55 * (yatay + dikey) + 0.05 * np.where((np.arange(en) // 2 + np.arange(boy)[:, None] // 2) % 2, 1, -1)
    elif ad == "Suluboya":
        b = bulut((260, 1), (110, 0.6), (45, 0.25))
        t = 0.30 * b - 0.35 * np.exp(-((b - 0.2) / 0.012) ** 2) * 0.4 + 0.02 * ince
    elif ad == "Mermer":
        yy, xx = np.mgrid[0:boy, 0:en].astype(np.float32) / max(w, h) * o
        b = bulut((300, 1), (120, 0.55), (50, 0.3), (20, 0.12))
        t = 0.08 * b - 0.42 * np.exp(-np.abs(np.sin((xx + yy * 1.6) * 7 + b * 5)) * 16) * (0.6 + 0.4 * b)
    else:  # Karatahta
        t = 0.22 * bulut((300, 1), (90, 0.8)) + 0.05 * ince + 0.10 * np.clip(cv2.GaussianBlur(ince, (0, 0), 9, sigmaY=2) * 6, 0, None)
    im = bos(en, boy)
    a = dizi(im)
    guc = np.clip(np.abs(t) * 255, 0, 200).astype(np.uint8)
    a[:, :en, 3] = guc
    a[:, :en, :3] = np.where(t > 0, guc, 0)[..., None]  # önceden çarpılmış: beyaz ya da siyah
    k = Katman(DESEN, w / 2, h / 2, im)
    k.olcek, k.kilit = max(w / en, h / boy), True
    return k


def desen(ad, w, h, renk):
    if ad in DOKULAR:
        return doku(ad, w, h)
    yollar = yoldan(_desen_yolu(ad, w, h))
    for y in yollar:
        y["kapali"] = True
    k = vektor_katmani(DESEN, yollar, renk, None, 6)
    k.opaklik, k.kilit = 0.22, True
    return k


def zemin_koy(katmanlar, yeni, yalniz=(ZEMIN, DESEN)):
    """Alttaki eski zemini kaldırıp yenisini koyar; öbür katmanlar yerinde kalır. yalniz: hangileri kalksın."""
    n = next((i for i, k in enumerate(katmanlar) if not (k.kilit and k.ad in (ZEMIN, DESEN))), len(katmanlar))
    alt = [k for k in (*(k for k in katmanlar[:n] if k.ad not in yalniz), *yeni)]
    return sorted(alt, key=lambda k: k.ad == DESEN) + katmanlar[n:]


# ---------- boyuta uyarlama ----------

def _esnet(k, ox, oy):
    """Şeklin noktalarını eksen eksen büyütür; merkez yerinde kalır."""
    for y in k.vektor["yollar"]:
        for n in y["n"]:
            n[0::2], n[1::2] = [v * ox for v in n[0::2]], [v * oy for v in n[1::2]]
    x, y = k.x, k.y
    k.oturt()
    k.degisti()
    k.x, k.y = x, y


def _duz_kutu(k):
    """Düz dikdörtgen: esnetince bozulmaz."""
    y = k.vektor and k.vektor["yollar"]
    return bool(y) and not k.aci % 90 and len(y) == 1 and len(y[0]["n"]) == 4 and not any(v for n in y[0]["n"] for v in n[2:])


def uyarla(katmanlar, w, h, w2, h2):
    """Sayfayı yeni boyuta uydurur. Zemin ve boydan boya kutular esner; kenardan taşan süs kendi kenarında kalır; içerik ortada, oranı
    bozulmadan küçülür, sayfa uzadıysa birbirine değen öğeler birlikte kalarak dikeyde yayılır."""
    L, o, pay = [k.kopya() for k in katmanlar], min(w2 / w, h2 / h), 0.004 * max(w, h)
    b, yay, yakin = max(w2 / w, h2 / h), min(h2 / h / o, 1.5), 0.012 * max(w, h)
    kutular, uyeler, bloklar = [kutusu([k]) for k in L], {}, []  # uyeler: taban -> ona kırpılılar; bloklar: [dikdörtgen, sıralar]

    def tasi(i, x, y, olcek):
        """i. katmanı kırpılılarıyla birlikte, kutusunun ortası (x, y) olacak biçimde koyar."""
        ox, oy = L[i].x, L[i].y
        for j in (i, *uyeler.get(i, ())):
            k = L[j]
            k.x, k.y, k.olcek = x + (k.x - ox) * olcek, y + (k.y - oy) * olcek, k.olcek * olcek

    def kenar(a, uz, eski, yeni):
        """Kenardan taşan ya da kenara değen parçanın yeni ortası."""
        orta = a + uz / 2
        if a <= pay and a + uz >= eski - pay:
            return yeni / 2 + (orta - eski / 2) * o
        return orta * o if a <= pay else yeni - (eski - orta) * o if a + uz >= eski - pay else yeni / 2 + (orta - eski / 2) * o
    for i, (k, r) in enumerate(zip(L, kutular)):
        if k.ayar:
            k.ayar["w"], k.ayar["h"], k.x, k.y = w2, h2, w2 / 2, h2 / 2
            k.degisti()
            continue
        t = taban(L, i) if k.kirp else None
        if t is not None:
            uyeler.setdefault(t, []).append(i)
            continue
        uclar = r.left() <= pay, r.right() >= w - pay, r.top() <= pay, r.bottom() >= h - pay
        if any(uclar) and not k.yazi:
            bloklar.append((r, [i], uclar))
            continue
        yeni = [QRectF(r), [i], None]
        for x in [x for x in bloklar if not x[2] and (x[0].adjusted(-yakin, -yakin, yakin, yakin).intersects(r) or k.grup and any(L[j].grup == k.grup for j in x[1]))]:
            yeni[0], yeni[1] = yeni[0].united(x[0]), x[1] + yeni[1]
            bloklar.remove(x)
        bloklar.append(yeni)
    for r, sira, uclar in bloklar:
        if not uclar:
            orta = h2 / 2 + (r.center().y() - h / 2) * o * yay
            for i in sira:
                tasi(i, w2 / 2 + (L[i].x - w / 2) * o, orta + (L[i].y - r.center().y()) * o, o)
            continue
        i, k = sira[0], L[sira[0]]
        x, y, tam_x, tam_y = k.x, k.y, uclar[0] and uclar[1], uclar[2] and uclar[3]
        if _duz_kutu(k) and (tam_x or tam_y):
            ox, oy = w2 / w if tam_x else o, h2 / h if tam_y else o
            _esnet(k, *((oy, ox) if k.aci % 180 else (ox, oy)))
            k.x, k.y = x * w2 / w if tam_x else kenar(r.x(), r.width(), w, w2), y * h2 / h if tam_y else kenar(r.y(), r.height(), h, h2)
            buyu = max(ox, oy)
            for j in uyeler.get(i, ()):
                c = L[j]
                c.x, c.y, c.olcek = k.x + (c.x - x) * buyu, k.y + (c.y - y) * buyu, c.olcek * buyu
        elif tam_x and tam_y:  # sayfayı kaplayan resim ve desen: boşluk kalmayacak kadar büyür
            tasi(i, w2 / 2 + (x - w / 2) * b, h2 / 2 + (y - h / 2) * b, b)
        else:
            tasi(i, kenar(r.x(), r.width(), w, w2), kenar(r.y(), r.height(), h, h2), o)
    return L


class Itme:
    """Uzayan yazı altındakinin üstüne binmesin: değen parçalar aşağı kayar, yazı kısalınca eski yerlerine döner."""

    def __init__(self, k, katmanlar):
        self.k, self.sayi, self.alt, self.pay = k, len(katmanlar), kutusu([k]), k.yazi["boy"] * k.olcek
        d = {}
        for i, x in enumerate(katmanlar):
            if x is k or x.kilit or x.ayar or not x.gorunur:
                continue
            t = taban(katmanlar, i) if x.kirp else None
            d.setdefault(("g", x.grup) if x.grup and x.grup != k.grup else id(x if t is None else katmanlar[t]), []).append(x)
        self.parcalar = sorted(((kutusu(b), [(x, x.y) for x in b]) for b in d.values()), key=lambda p: p[0].top())
        self._not()

    def _not(self):
        self.son = [(x, x.x, x.y) for _, b in self.parcalar for x, _ in b]
        self.ust = kutusu([self.k]).top()

    def gecerli(self, k, katmanlar):
        """Arada başka bir şey oynadıysa, eklendiyse ya da geri alındıysa yerler yeniden okunur."""
        return (k is self.k and len(katmanlar) == self.sayi and abs(kutusu([k]).top() - self.ust) < 0.5
                and all(any(x is y for y in katmanlar) and (x.x, x.y) == (a, b) for x, a, b in self.son))

    def uygula(self):
        engeller = [(self.alt, kutusu([self.k]))]
        for r, b in self.parcalar:
            kay = 0
            for eski, yeni in engeller:
                bosluk = r.top() - eski.bottom()
                if bosluk >= -0.3 * self.pay and min(r.right(), yeni.right()) > max(r.left(), yeni.left()):
                    kay = max(kay, yeni.bottom() + min(bosluk, 0.25 * self.pay) - r.top())
            for x, y in b:
                x.y = y + kay
            if kay:
                engeller.append((r, r.translated(0, kay)))
        self._not()
