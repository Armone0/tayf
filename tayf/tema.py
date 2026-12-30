# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Figma'daki tasarımın renkleri, simgeleri ve Qt stil sayfası."""
import hashlib
from functools import lru_cache
from pathlib import Path

from PyQt5.QtCore import QByteArray, QPointF, QRectF, QSize, Qt
from PyQt5.QtGui import QColor, QFontDatabase, QIcon, QIconEngine, QPainter, QPainterPath, QPen, QPixmap, QPixmapCache, QPolygonF
from PyQt5.QtSvg import QSvgRenderer


YAZI_TIPI = Path(__file__).parent / "yazi_tipi"
HAZIR_YAZI = ("Bebas Neue", "Caveat", "Lora", "Montserrat", "Oswald", "Pacifico", "Playfair Display", "Poppins")  # YAZI_TIPI'nde duranlar



class Renk(str):
    """Temanın rengi; adını da bilir. Simgeler rengi adından okur: tema değişince yeniden kurulmadan yeni renkle çizilir."""
    ad = ""


def _renk(ad, deger):
    r = Renk(deger)
    r.ad = ad
    return r


def karis(a, b, o):
    """a ile b renklerinin arası (#rrggbb); o 0'da a, 1'de b."""
    a, b = QColor(a), QColor(b)
    return QColor(*(round(x + (y - x) * o) for x, y in zip(a.getRgb()[:3], b.getRgb()[:3]))).name()


# KART: panellerdeki yuvarlak bölümler. CUKUR: tuş takımı, dalga resmi gibi gömük yüzeyler. LOGO: dört dal, soldan sağa; yazıda da okunur.
# DAL: aynı dalların ana menüdeki kolu ve ışığı; açık temada LOGO yazı için koyulaştığından burada canlısı durur. KART_ISIK: menü kartına dökülen ışık, üstüne gelince.
TEMALAR = {
    "obsidyen": {
        "ad": "Obsidyen", "koyu": True, "TUVAL": "#1c1c1c", "PANEL": "#232323", "CUBUK": "#2a2a2a", "GIRDI": "#161616", "CIZGI": "#383838", "KENAR": "#4d4d4d",
        "RAY": "#525252", "SIFIR": "#737373", "UZERI": "#333333", "SECILI": "#3d3d3d", "DUGME": "#343434", "DUGME_UZERI": "#404040",
        "KART": "#2b2b2b", "KART_KENAR": "#383838", "CUKUR": "#181818", "YAZI": "#ebebeb", "YAZI2": "#b8b8b8", "YAZI3": "#9c9c9c", "KAPALI": "#787878",
        "TUTAMAC": "#dcdcdc", "HATA": "#ff7b7b", "LOGO": ("#e8a33d", "#35a66f", "#9ba3a1", "#3a9fa8"),
        "DAL": ("#f0a23a", "#35a66f", "#9ba3a1", "#3a9fa8"), "KART_ISIK": (0.36, 0.54)},
    "gece": {
        "ad": "Gece Kayası", "koyu": True, "TUVAL": "#181b20", "PANEL": "#1f232a", "CUBUK": "#262b34", "GIRDI": "#14171c", "CIZGI": "#343b47", "KENAR": "#495262", "RAY": "#4f596b",
        "SIFIR": "#727e93", "UZERI": "#2e3440", "SECILI": "#38404f", "DUGME": "#2f3542", "DUGME_UZERI": "#3b4353", "KART": "#262b33", "KART_KENAR": "#343b47", "CUKUR": "#15181d",
        "YAZI": "#e8ecf2", "YAZI2": "#b3bcc9", "YAZI3": "#97a2b3", "KAPALI": "#768194", "TUTAMAC": "#d8dee9", "HATA": "#ff7b7b",
        "LOGO": ("#e8a33d", "#3ab077", "#9ba7b8", "#3da6b0"),
        "DAL": ("#f0a23a", "#3ab077", "#91a5c4", "#3da6b0"), "KART_ISIK": (0.34, 0.52)},
    "kagit": {
        "ad": "Sıcak Kâğıt", "koyu": False, "TUVAL": "#e8e3d9", "PANEL": "#f4f0e8", "CUBUK": "#ebe6dc", "GIRDI": "#fbf9f4", "CIZGI": "#d5cec0", "KENAR": "#b8afa0", "RAY": "#b0a797",
        "SIFIR": "#7d7567", "UZERI": "#e2dcd0", "SECILI": "#d8d0c1", "DUGME": "#e5dfd3", "DUGME_UZERI": "#dad2c3", "KART": "#faf7f0", "KART_KENAR": "#ddd6c8", "CUKUR": "#e4ded2",
        "YAZI": "#24211c", "YAZI2": "#4f4940", "YAZI3": "#615a4f", "KAPALI": "#827a6d", "TUTAMAC": "#3b362e", "HATA": "#b3261e",
        "LOGO": ("#8f5406", "#167046", "#545d5c", "#146870"),
        "DAL": ("#e9a03c", "#4bae7c", "#9aa3a8", "#45a5ae"), "KART_ISIK": (0.22, 0.36)},
    "studyo": {
        "ad": "Saf Stüdyo", "amber": ("#945600", "#7d4800", "#663a00", "#ffffff"), "koyu": False, "TUVAL": "#e6e7ea", "PANEL": "#f5f6f8", "CUBUK": "#eceef1", "GIRDI": "#ffffff", "CIZGI": "#d4d7dd", "KENAR": "#b5bac4", "RAY": "#aeb4bf",
        "SIFIR": "#767c87", "UZERI": "#e2e5ea", "SECILI": "#d7dbe3", "DUGME": "#e7e9ee", "DUGME_UZERI": "#dce0e7", "KART": "#fcfcfd", "KART_KENAR": "#dcdfe5", "CUKUR": "#e1e4e9",
        "YAZI": "#1b1d21", "YAZI2": "#4a4e57", "YAZI3": "#5c616c", "KAPALI": "#7c828e", "TUTAMAC": "#343840", "HATA": "#b3261e",
        "LOGO": ("#945600", "#167046", "#4c5666", "#146870"),
        "DAL": ("#f0a136", "#3fb27c", "#8f9db5", "#3aa6b3"), "KART_ISIK": (0.2, 0.34)},
    "kontrast": {
        "ad": "Yüksek Kontrast", "amber": ("#ffbe42", "#ffd070", "#e5a224", "#000000"), "koyu": True, "TUVAL": "#080808", "PANEL": "#101010", "CUBUK": "#181818", "GIRDI": "#050505", "CIZGI": "#6e6e6e", "KENAR": "#969696", "RAY": "#8a8a8a",
        "SIFIR": "#b5b5b5", "UZERI": "#242424", "SECILI": "#303030", "DUGME": "#1f1f1f", "DUGME_UZERI": "#2e2e2e", "KART": "#161616", "KART_KENAR": "#6e6e6e", "CUKUR": "#000000",
        "YAZI": "#ffffff", "YAZI2": "#dcdcdc", "YAZI3": "#c4c4c4", "KAPALI": "#969696", "TUTAMAC": "#ffffff", "HATA": "#ff8f8f",
        "LOGO": ("#ffbe42", "#4ce095", "#cbd4d2", "#52d4e0"),
        "DAL": ("#ffbe42", "#4ce095", "#cbd4d2", "#52d4e0"), "KART_ISIK": (0.26, 0.46)}}
VURGULAR = {  # vurgu, üzerinde, basılı, üstündeki yazı
    "amber": {"ad": "Amber", "koyu": ("#e8a33d", "#f2b65c", "#cc8c2c", "#181818"), "acik": ("#8f5406", "#784604", "#613803", "#fdfbf7")},
    "zumrut": {"ad": "Zümrüt", "koyu": ("#35a66f", "#48bc84", "#2c9260", "#08120d"), "acik": ("#167046", "#115c39", "#0c472b", "#ffffff")},
    "turkuaz": {"ad": "Turkuaz", "koyu": ("#3a9fa8", "#51b4bd", "#308d96", "#081112"), "acik": ("#146870", "#0f555c", "#0b4349", "#ffffff")},
    "bakir": {"ad": "Bakır", "koyu": ("#e87a5d", "#f29177", "#cc6247", "#1a1210"), "acik": ("#ab3d22", "#91321b", "#782815", "#ffffff")},
    "kobalt": {"ad": "Kobalt", "koyu": ("#639bff", "#7dadff", "#4982e8", "#0f1521"), "acik": ("#2458b8", "#1c4899", "#15387a", "#ffffff")},
    "tas": {"ad": "Taş", "koyu": ("#8aa4b8", "#9eb7ca", "#738da1", "#11161a"), "acik": ("#475c6e", "#3a4c5c", "#2d3c4a", "#ffffff")}}
SABIT_VURGULAR = [v for v in VURGULAR if v != "tas"]  # taş yalnız "Modül rengine uy" açıkken, Yazı dalında

AKTIF, AKTIF_VURGU = "obsidyen", "amber"  # uygula() yazar
VURGU_QT = QColor()  # çizen parçalar bunu tutar; tema değişince aynı nesnenin rengi değişir


# Müzik çizimleri gri tonları doğrudan yazar; gri() bunları öbür temalarda karşılığına çevirir.
_GRI = "GIRDI TUVAL PANEL CUBUK UZERI CIZGI SECILI KENAR SIFIR YAZI3 YAZI2 YAZI".split()
NOTR = ("#1e1e1e", "#595959")  # fotoğrafın arkası: koyu nötr, orta gri (%18)


def renkleri(tema, vurgu):
    """Temanın seçilen vurguyla renk takımı; ana değişkenlere dokunmaz."""
    renkler = {ad: d for ad, d in TEMALAR[tema].items() if ad.isupper()}
    koyu = TEMALAR[tema]["koyu"]
    renkler.update(zip(("VURGU", "VURGU_UZERI", "VURGU_BASILI", "VURGU_YAZI"), TEMALAR[tema].get(vurgu) or VURGULAR[vurgu]["koyu" if koyu else "acik"]))
    renkler["MASKE_SECILI"] = karis(renkler["PANEL"], renkler["VURGU"], 0.18 if koyu else 0.15)
    return renkler


def uygula(tema="obsidyen", vurgu="amber", notr=None):
    """Temanın renklerini bu modülün adlarına yazar. notr: Ayzıt ve Ülgen'de fotoğrafın arkası, None ise temanınki.
    Pencereler stil sayfası yenilenince yeniden çizilir."""
    renkler, koyu = renkleri(tema, vurgu), TEMALAR[tema]["koyu"]
    zemin = QColor(renkler["TUVAL"])  # koyu ve zaten nötr olan zemine dokunulmaz
    renkler["FOTO_ZEMIN"] = notr if notr and (not koyu or zemin.hslSaturation() or notr != NOTR[0]) else renkler["TUVAL"]
    globals().update({ad: _renk(ad, d) if isinstance(d, str) else d for ad, d in renkler.items()}, KOYU=koyu, AKTIF=tema, AKTIF_VURGU=vurgu)
    gri.cache_clear()
    VURGU_QT.setNamedColor(VURGU)
    QPixmapCache.clear()  # stil sayfasının resimleri aynı adla yazılır, eskisi kalmasın


@lru_cache(None)
def gri(renk):
    """Obsidyen için seçilmiş gri tonun geçerli temadaki karşılığı."""
    v, L = QColor(renk).red(), [(QColor(TEMALAR["obsidyen"][ad]).red(), globals()[ad]) for ad in _GRI]
    if v <= L[0][0]:
        return str(L[0][1])
    a, b = next(((a, b) for a, b in zip(L, L[1:]) if v <= b[0]), L[-2:])
    return karis(a[1], b[1], min(1, (v - a[0]) / (b[0] - a[0])))


def isik(saydamlik):
    """Koyu temada açık, açık temada koyu ince çizgi rengi."""
    r = QColor(YAZI)
    r.setAlpha(saydamlik)
    return r


uygula()

YOLLAR = {  # 20 x 20 ızgara, 1.5 çizgi
    "ac": "M3 4h14v12H3z M3 13.5l4-4 3.5 3.5 2-2 4.5 4.5 M13 7.5h.01",
    "klasor": "M2.5 4.5h5l2 2h8v9.5h-15z",
    "geri": "M7 4L3 8l4 4 M3 8h9.5a4.5 4.5 0 0 1 0 9H9",
    "ileri": "M13 4l4 4-4 4 M17 8H7.5a4.5 4.5 0 0 0 0 9H11",
    "el": "M6 11.5V5.5a1.25 1.25 0 0 1 2.5 0V10 M8.5 10V3.8a1.25 1.25 0 0 1 2.5 0V10 M11 10V4.8a1.25 1.25 0 0 1 2.5 0"
          "V10.5 M13.5 10.5V7a1.25 1.25 0 0 1 2.5 0v5.5c0 3.2-2 5.5-5 5.5-2.5 0-3.6-1-5-3.2L3.8 11.4a1.3 1.3 0 0 1 2.2"
          "-1.3L7 11.8",
    "kirp": "M5 2v13h13 M2 5h13v13",
    "maske": "M10 2.5a7.5 7.5 0 1 0 0 15a7.5 7.5 0 1 0 0-15z M10 6.5a3.5 3.5 0 1 0 0 7a3.5 3.5 0 1 0 0-7z",
    "konu": "M10 3a3.2 3.2 0 1 0 0 6.4a3.2 3.2 0 1 0 0-6.4z M3.5 17c.4-3.600 3-5.200 6.500-5.200s6.100 1.600 6.500 5.200",
    "kisi": "M10 2.500a7.500 7.500 0 1 0 0 15a7.500 7.500 0 1 0 0-15z M7.500 8v1 M12.500 8v1 M6.800 12c1.700 2.300 4.700 2.300 6.400 0",
    "gokyuzu": "M6 15.500a3.500 3.500 0 0 1-.3-7A4.800 4.800 0 0 1 15 9.300a3.200 3.200 0 0 1-.5 6.200z",
    "manzara": "M2.500 16L8 6.500l3.600 6 M10.300 10.300l2.200-3.300 5 9z M2.500 16h15",
    "derinlik": "M3 8.500h8.500V17H3z M6 8.500V5.700h8.500v8.500h-3 M9 5.700V3h8v8.500h-2.500",
    "tikla": "M8 8l8.500 3.200-3.700 1.600-1.600 3.700z M8 2.500v2 M2.500 8h2 M4.100 4.100l1.400 1.400 M11.900 4.100l-1.400 1.400 M4.100 11.900l1.400-1.400",
    "ay": "M16.500 11.800A6.800 6.800 0 1 1 8.200 3.500a5.300 5.300 0 0 0 8.300 8.300z",
    "dogrusal": "M3 3h14v14H3z M3 7h14 M3 10h14 M3 12h14",
    "parlaklik": "M10 6.800a3.200 3.200 0 1 0 0 6.400a3.200 3.200 0 1 0 0-6.400z M10 2v1.800 M10 16.200V18 M2 10h1.800 M16.200 10H18 M4.300 4.300l1.300 1.300 "
                 "M14.400 14.400l1.300 1.300 M4.300 15.700l1.300-1.300 M14.400 5.600l1.300-1.300",
    "otomatik": "M3 17L11.5 8.500 M14 2.500v4 M12 4.500h4 M17 8.500v3 M15.500 10h3",
    "ters": "M10 2.500a7.500 7.500 0 1 0 0 15a7.500 7.500 0 1 0 0-15z M10 2.500v15 M12.500 5v10 M15 7v6",
    "birlestir": "M3 3h9.500v4.500H17V17H7.500v-4.500H3z",
    "grup": "M3 3h8v8H3z M9 14v3h8V9h-3",
    "alta_kat": "M10 2.500v7.500 M6.500 7L10 10.500 13.500 7 M3 14l7 3.500 7-3.500",
    "cikar": "M9 12.500H3V3h9.500v6 M9 9h8v8H9z M11 13h4",
    "kesistir": "M3 3h9.500v9.500H3z M7.500 7.500H17V17H7.500z M9 11l2-2 M9.500 12l2.500-2.500",
    "diger": "M4 9.200a.8.8 0 1 0 0 1.600a.8.8 0 1 0 0-1.600z M10 9.200a.8.8 0 1 0 0 1.600a.8.8 0 1 0 0-1.600z M16 9.200a.8.8 0 1 0 0 1.600a.8.8 0 1 0 0-1.600z",
    "sola": "M4 8a6.5 6.5 0 1 1-.3 4 M3.5 3.5V8H8",
    "saga": "M16 8a6.5 6.5 0 1 0 .3 4 M16.5 3.5V8H12",
    "sigdir": "M3 7V3h4 M13 3h4v4 M17 13v4h-4 M7 17H3v-4",
    "oncesi": "M3 4h14v12H3z M10 2v16",
    "aktar": "M10 12.5V3 M6.5 6.5L10 3l3.5 3.5 M4 11.5V17h12v-5.5",
    "tara": "M3 7V3h4 M13 3h4v4 M17 13v4h-4 M7 17H3v-4 M6 10h8 M7 7h6 M7 13h6",
    "yazici": "M6 7V3h8v4 M6 14H3.5V7h13v7H14 M6 11.5h8V17H6z M14 9.300h.01",
    "acik": "M5 7.5l5 5 5-5",
    "ust": "M5 12.5l5-5 5 5",
    "kapali": "M7.5 5l5 5-5 5",
    "ayarlar": "M3 6h5 M11 6h6 M9.5 4v4 M3 14h9 M15 14h2 M13.5 12v4",
    "katmanlar": "M10 3l7.5 4-7.5 4-7.5-4z M2.5 10.5l7.5 4 7.5-4 M2.5 14l7.5 4 7.5-4",
    "tasi": "M10 2v16 M2 10h16 M7.5 4.5L10 2l2.5 2.5 M7.5 15.5L10 18l2.5-2.5 M4.5 7.5L2 10l2.5 2.5 M15.5 7.5L18 10l-2.5 2.5",
    "vfirca": "M17 3l-6 6 M11 9l2 2 M11 9c-3-1-5 1-5 3.500 0 2-1.500 3-3.500 3.500 3.500 1.500 8.500 1 9.500-2.500.5-2-.2-3.500-1-4.500z",
    "firca": "M17 3l-7.5 7.5 M8 11c-2.5 0-3 2-3 3.5 0 1-1 2-2 2.5 3 .5 7 0 7-4z",
    "silgi": "M3 13l8.5-8.5 5 5L11 15H5z M8 8l5 5 M9 17h8",
    "leke": "M13 3.3a2.6 2.6 0 0 1 3.7 3.7L7 16.7a2.6 2.6 0 0 1-3.7-3.7z M7 9.3l3.7 3.7 M9.3 7l3.7 3.7 M10 10h.01",
    "sivi": "M3 6c3-3 5 3 8 0s4-2 6-1 M3 11c3-3 5 3 8 0s4-2 6-1 M3 16c3-3 5 3 8 0s4-2 6-1",
    "filtre": "M10 3a4.200 4.200 0 1 0 0.010 0 M7 8.500a4.200 4.200 0 1 0 0.010 0 M13 8.500a4.200 4.200 0 1 0 0.010 0",
    "isikfirca": "M10 6.500a3.500 3.500 0 1 0 0.010 0 M10 6.500v7 M10 8.500h2.500 M10 11h3 M10 2v2 M10 16v2 M2 10h2 M16 10h2 M4.300 4.300l1.400 1.400 M14.300 14.300l1.400 1.400 M4.300 15.700l1.400-1.400 M14.300 5.700l1.400-1.400",
    "klon": "M8 11V8.5C6 7 6.5 2.5 10 2.5S14 7 12 8.5V11h4v3H4v-3z M4 17h12",
    "yazi": "M4 5.5V3.5h12v2 M10 3.5v13 M7.5 16.5h5",
    "damlalik": "M12 5l3 3 M13 6l2.2-2.2a1.4 1.4 0 0 0-2-2L11 4 M11.5 6.5L4 14v2h2l7.5-7.5 M10 5l5 5",
    "goz": "M2 10c2-3.5 4.8-5.5 8-5.5s6 2 8 5.5c-2 3.5-4.8 5.5-8 5.5S4 13.5 2 10z M10 7.5a2.5 2.5 0 1 0 0 5a2.5 2.5 0 1 0 0-5z",
    "gozkapali": "M2 10c2-3.5 4.8-5.5 8-5.5s6 2 8 5.5c-2 3.5-4.8 5.5-8 5.5S4 13.5 2 10z M3 17L17 3",
    "yeni": "M10 4v12 M4 10h12",
    "saat": "M10 3a7 7 0 1 0 0.010 0 M10 6v4.200l3 1.800",
    "gonder": "M3 10h13 M11 5l5 5-5 5",
    "kopyala": "M7 7h10v10H7z M13 7V3H3v10h4",
    "yukari": "M10 16V4 M5 9l5-5 5 5",
    "asagi": "M10 4v12 M5 11l5 5 5-5",
    "one": "M3 3h9v9H3z M4.500 4.500h6v6h-6z M6 6h3v3H6z M7.500 7v1 M15 8h2v9H8v-2",
    "arkaya": "M12 5.500V3H3v9h2.500 M3.500 4.500h7 M3.500 6h2.500 M4.500 4v7 M8 8h9v9H8z",
    "guncelle": "M10 3v9.500 M6.500 9L10 12.500 13.500 9 M4 13v4h12v-4",
    "ok_asagi": "M4 7l6 6 6-6",
    "ok_yukari": "M4 13l6-6 6 6",
    "ok_sag": "M7 4l6 6-6 6",
    "sil": "M3.5 5.5h13 M8 5.5v-2h4v2 M5 5.5l1 11.5h8l1-11.5 M8.5 8.5v5.5 M11.5 8.5v5.5",
    "dikdortgen": "M3 6V3h3 M9 3h2 M14 3h3v3 M17 9v2 M17 14v3h-3 M11 17H9 M6 17H3v-3 M3 11V9",
    "elips": "M17.0 10.0A7 7 0 0 1 16.2 13.3 M14.9 14.9A7 7 0 0 1 12.0 16.7 M10.0 17.0A7 7 0 0 1 6.7 16.2 M5.1 14.9A7 7 0 0 1 3.3 12.0 M3.0 10.0A7 7 0 0 1 3.8 6.7 M5.1 5.1A7 7 0 0 1 8.0 3.3 M10.0 3.0A7 7 0 0 1 13.3 3.8 M14.9 5.1A7 7 0 0 1 16.7 8.0",
    "kement": "M10 3.5c4.2 0 7.5 2 7.5 5s-3.3 5-7.5 5-7.5-2-7.5-5 3.3-5 7.5-5z M5.5 12.5c-1.5 1-1.5 3 .5 3 1.5 0 1 2-.5 2",
    "miknatis": "M4 3v6.5a6 6 0 0 0 12 0V3h-3.700v6.500a2.300 2.300 0 0 1-4.600 0V3z M4 6.500h3.700 M12.300 6.500H16",
    "degnek": "M3 17L11.5 8.5 M14 2.500v4 M12 4.500h4 M17 8.500v3 M15.500 10h3 M8.500 2.500v2.500 M7.250 3.750h2.500",
    "hizli": "M16.500 3.500l-6 6 M9 10.500c-2 0-2.500 1.500-2.500 2.700 0 .8-.8 1.500-1.500 1.800 2.300.5 5.500 0 5.500-3z M3 9.500V8 M3 5V3h2 M8 3h2 M13 17h2 M17 15v-2 M17 10V8.500",
    "cerceve": "M6 2.500v15 M14 2.500v15 M2.500 6h15 M2.500 14h15",
    "makas": "M5.500 3a2.300 2.300 0 1 0 0 4.600a2.300 2.300 0 1 0 0-4.600z M5.500 12.400a2.300 2.300 0 1 0 0 4.600a2.300 2.300 0 1 0 0-4.600z M7.400 6.700L17 14.500 M7.400 13.300L17 5.500",
    "bas_at": "M8 3v14 M10.500 5.500H17v9h-6.500 M3 7.500l3 5 M6 7.500l-3 5",
    "son_at": "M12 3v14 M9.500 5.500H3v9h6.500 M14 7.500l3 5 M17 7.500l-3 5",
    "kirpma": "M6 3v9h8 M11 9l3 3-3 3",
    "karsilastir": "M3 4h14v12H3z M10 2v16 M6.8 8L4.8 10l2 2 M13.200 8l2 2-2 2",
    "uyari": "M10 3l7.5 13.5h-15z M10 8v4 M10 14.200h.01",
    "kaydet": "M3 3h11l3 3v11H3z M6.5 3v4.500h6V3 M6 17v-6h8v6",
    "kalem": "M3 17l1.500-6.500L11 4l5 5-6.500 6.500z M3 17l5.500-5.500 M10 3l7 7",
    "sekil": "M3 3h9v9H3z M14.500 7.500A5 5 0 1 1 7.500 14.500",
    "sayfa": "M6 2.500h11v12.500H6z M6 5.500H3v12h11v-2.500 M9 6h5 M9 9h5 M9 12h3",
    "hiza_sol": "M3 3v14 M6 6h11v3H6z M6 12h6v3H6z",
    "hiza_orta": "M10 2v16 M4 6h12v3H4z M7 12h6v3H7z",
    "hiza_sag": "M17 3v14 M3 6h11v3H3z M8 12h6v3H8z",
    "hiza_ust": "M3 3h14 M6 6v11h3V6z M12 6v6h3V6z",
    "hiza_dikey": "M2 10h16 M6 4v12h3V4z M12 7v6h3V7z",
    "hiza_alt": "M3 17h14 M6 3v11h3V3z M12 8v6h3V8z",
    "dagit_x": "M3 3v14 M17 3v14 M8 6h4v8H8z",
    "dagit_y": "M3 3h14 M3 17h14 M6 8h8v4H6z",
    "panel_sol": "M3 4h14v12H3z M8 4v12",
    "panel_sag": "M3 4h14v12H3z M12 4v12",
    "panel_sol_acik": "M3 4h14v12H3z M8 4v12 M4.500 4v12 M5.500 4v12 M6.700 4v12",
    "panel_sag_acik": "M3 4h14v12H3z M12 4v12 M13.300 4v12 M14.500 4v12 M15.500 4v12",
    "menu": "M3 3h5.500v5.500H3z M11.500 3H17v5.500h-5.500z M3 11.500h5.500V17H3z M11.500 11.500H17V17h-5.500z",
    "cevir": "M3 8.500a5 5 0 0 1 5-5h8 M13 .800l3 2.700-3 2.700 M17 11.500a5 5 0 0 1-5 5H4 M7 13.800l-3 2.700 3 2.700",
    "metin_duzenle": "M2.500 5V3h10v2 M7.500 3v9.500 M5.500 12.500h4 M11 17.500l.7-2.900 4.800-4.800 2.200 2.200-4.800 4.800z",
    "metin_sec": "M7 3c1.800 0 3 .6 3 1.800v10.400c0 1.200-1.200 1.800-3 1.800 M13 3c-1.800 0-3 .6-3 1.800 M13 17c-1.800 0-3-.6-3-1.800 M8 10h4",
    "not": "M3.500 3.500h13v8.500l-4.500 4.500h-8.500z M16.500 12h-4.500v4.500",
    "baglanti": "M8.500 11.500l3-3 M9 6.500l1.800-1.800a3.100 3.100 0 0 1 4.500 4.500l-1.800 1.800 M11 13.500l-1.800 1.800a3.100 3.100 0 0 1-4.500-4.500l1.800-1.800",
    "vurgu": "M3 17h14 M5.500 13.500l1.300-4.300 6-6.200 3.600 3.500-6.200 6z M6.800 9.200l3.400 3.300",
    "alti": "M6 3v5.500a4 4 0 0 0 8 0V3 M4 16.500h12",
    "ustu": "M14 6c-.5-1.800-2-3-4-3-2.300 0-4 1.300-4 3.200 0 4.300 8.300 2.700 8.300 7.300 0 2-1.900 3.500-4.300 3.500-2.200 0-3.900-1.200-4.400-3.200 M2.500 10h15",
    "imza": "M2.500 12.500c2.500-5.500 4.500-9 6-8.500 2.300.8-3 9.500-.8 9.500 1.500 0 2-3 3.500-3 1.200 0 .4 2.200 1.800 2.200 1.200 0 1.700-1.700 4.500-1.700 M3 17h14",
    "karart": "M2.500 6h15v8h-15z M6 6l-3.500 4.500 M10.500 6l-6 8 M15 6l-6 8 M17.500 8l-4.500 6",
    "cizgi": "M4 16L16 4",
    "ok": "M4 16L16 4 M9 4h7v7",
    "kutular": "M2.500 4h5v4h-5z M2.500 12h5v4h-5z M12.500 8h5v4h-5z M7.500 6h2.500v4h2.500 M7.500 14H10v-4",
    "kutu": "M3 5h14v10H3z",
    "daire": "M10 4c4.200 0 7.500 2.700 7.500 6s-3.300 6-7.500 6-7.500-2.700-7.500-6 3.300-6 7.500-6z",
    "imlec": "M5 3l11 6.500-5 1.200-2.600 4.600z",
    "ara": "M8.500 3a5.500 5.500 0 1 0 0 11a5.500 5.500 0 1 0 0-11z M12.500 12.500L17 17",
    "yakinlas": "M8.500 3a5.500 5.500 0 1 0 0 11a5.500 5.500 0 1 0 0-11z M12.500 12.500L17 17 M6 8.500h5 M8.500 6v5",
    "uzaklas": "M8.500 3a5.500 5.500 0 1 0 0 11a5.500 5.500 0 1 0 0-11z M12.500 12.500L17 17 M6 8.500h5",
    "huni": "M3 4h14l-5.500 6.500V16l-3-1.800v-3.700z",
    "kova": "M8.500 3.500L15.500 10.500 9.500 16.500 3 10z M8.500 3.500L6.500 1.700 M3.500 10.300h11.800 M17 13c1 1.500 1.300 2.200 1.300 2.800a1.300 1.300 0 0 1-2.600 0c0-.6.3-1.300 1.300-2.800z",
    "pikseller": "M3 3h4.700v4.700H3z M7.700 7.700h4.700v4.700H7.700z M12.300 3H17v4.700h-4.700z M3 12.300h4.700V17H3z M12.300 12.300H17V17h-4.700z",
    "sprey": "M7 8h6v9.500H7z M8.500 8V5.500h3V8 M8.500 5.500V4h2 M13.500 3h.01 M15.500 5h.01 M16 2.500h.01 M17.500 4h.01",
    "cokgen": "M10 2.500l7 5-2.700 8.500H5.700L3 7.500z",
    "golge": "M10 3a7 7 0 1 0 0 14a7 7 0 1 0 0-14z M10 3v14 M12.500 4v12 M15 5.500v9",
    "gecis": "M3 4h14v12H3z M6 7h.01 M6 10h.01 M6 13h.01 M9 8.500h.01 M9 11.500h.01 M12 4v12 M14 4v12 M15.500 4v12",
    "takas": "M3 7h13 M12.500 3.500L16 7l-3.500 3.500 M17 13H4 M7.500 9.500L4 13l3.500 3.500",
    "karo": "M3 3h14v14H3z M3 7.700h14 M3 12.300h14 M7.700 3v14 M12.300 3v14",
    "ayna_x": "M10 2.500v15 M7 6.500L3.500 10 7 13.500 M13 6.500L16.500 10 13 13.500",
    "ayna_y": "M2.500 10h15 M6.500 7L10 3.500 13.500 7 M6.500 13L10 16.500 13.500 13",
    "baklava": "M10 2.500l7.500 7.500-7.500 7.500-7.500-7.500z",
    "mockup": "M6.5 2.500h7a1.500 1.500 0 0 1 1.500 1.500v12a1.500 1.500 0 0 1-1.500 1.500h-7A1.500 1.500 0 0 1 5 16V4a1.500 1.500 0 0 1 1.500-1.500z M8.500 4.800h3 M7.500 13l2-3 1.500 1.800 1-1.300 1.500 2.500z",
    "tahta": "M2.500 4h15v10h-15z M7 17l1.500-3 M13 17l-1.500-3 M5.500 10.500c1.500-3.500 3-3.500 3.500-1.500s2 1.500 2.500-.5 1.500-1.500 3-1",
    "kilitacik": "M4.500 9h11v8h-11z M7 9V5.500a3 3 0 0 1 5.800-1",
    "kilit": "M4.500 9h11v8h-11z M7 9V6.500a3 3 0 0 1 6 0V9",
    "igne": "M7 3h6 M8 3v5l-3 3.500h10L12 8V3 M10 11.500V17.500",
    "tik": "M4 10.5l4 4 8-9",
    "tasarim": "M4 3h12v14H4z M7 6.500h6v4H7z M7 13.500h6",
    "sablon": "M3 3h14v14H3z M3 8h14 M9 8v9",
    "ogeler": "M3 11.500h5.500V17H3z M14.200 11a3 3 0 1 0 0 6a3 3 0 1 0 0-6z M10 2.500l3.800 6h-7.600z",
    "zemin": "M3 3h14v14H3z M3 10l7-7 M3 17L17 3 M10 17l7-7",
    "palet": "M10 2.500a7.500 7.500 0 1 0 0 15c1.500 0 2-1 1.600-2.200-.5-1.500.4-2.800 2-2.800h1.900c1.400 0 2-.9 2-2.500 0-4.200-3.400-7.500-7.500-7.500z M6 9.500h.01 M8.500 6h.01 M12.500 6h.01",
    "don_sol": "M3.500 10a6.500 6.500 0 1 0 2-4.700 M5.200 2v3.800H9",
    "don_sag": "M16.500 10a6.500 6.500 0 1 1-2-4.700 M14.800 2v3.800H11",
    "sola_ok": "M16 10H4 M9 5l-5 5 5 5",
    "saga_ok": "M4 10h12 M11 5l5 5-5 5",
    "metin_sol": "M3 5h14 M3 10h8 M3 15h11",
    "metin_orta": "M3 5h14 M6 10h8 M4.500 15h11",
    "metin_sag": "M3 5h14 M9 10h8 M6 15h11",
    "metin_iki": "M3 5h14 M3 10h14 M3 15h14",
    "nota": "M7.500 15V4.500l9-2V13 M7.500 7.500l9-2 M5.250 12.750a2.250 2.250 0 1 0 0 4.500a2.250 2.250 0 1 0 0-4.500z M14.250 10.750a2.250 2.250 0 1 0 0 4.500a2.250 2.250 0 1 0 0-4.500z",
    "cal": "M5.500 3.500l11 6.500-11 6.500z",
    "duraklat": "M7 4v12 M13 4v12",
    "basa": "M5 4v12 M15.500 4.500L8 10l7.500 5.500z",
    "sona": "M15 4v12 M4.500 4.500L12 10l-7.500 5.500z",
    "video": "M4 5.500h7.500a1.500 1.500 0 0 1 1.500 1.500v6a1.500 1.500 0 0 1-1.500 1.500H4a1.500 1.500 0 0 1-1.500-1.500V7a1.500 1.500 0 0 1 1.500-1.500z M13 9l4.500-2.500v7L13 11z M7.750 8.250a1.750 1.750 0 1 0 0 3.500a1.750 1.750 0 1 0 0-3.500z",
    "kayit": "M10 5a5 5 0 1 0 0 10a5 5 0 1 0 0-10z M10 7.500a2.500 2.500 0 1 0 0 5a2.500 2.500 0 1 0 0-5z",
    "makas": "M5.500 11.500a2.300 2.300 0 1 0 0 4.600a2.300 2.300 0 1 0 0-4.600z M5.500 3.900a2.300 2.300 0 1 0 0 4.600a2.300 2.300 0 1 0 0-4.600z M7.400 7.500L17 14.500 M7.400 12.500L17 5.500",
    "bayrak": "M5 17.500V3 M5 3.500h10.500l-2.500 3.500 2.500 3.500H5",
    "miknatis": "M4 3h4v7a2 2 0 0 0 4 0V3h4v7a6 6 0 0 1-12 0z M4 6.500h4 M12 6.500h4",
    "kareler": "M3 3h6v6H3z M11 3h6v6h-6z M3 11h6v6H3z M11 11h6v6h-6z",
    "adimlar": "M2.500 4h4v4h-4z M8 4h4v4H8z M13.500 4h4v4h-4z M2.500 12h4v4h-4z M8 12h4v4H8z M13.500 12h4v4h-4z",
    "olcer": "M3 16.500v-5 M6.500 16.500v-9 M10 16.500v-13 M13.500 16.500v-7 M17 16.500v-3",
    "faderler": "M4.500 3v14 M10 3v14 M15.500 3v14 M2.500 12h4 M8 6.500h4 M13.500 10h4",
    "egri": "M3 15c4 0 4-9 7.500-9S13.500 12 17 12 M3 15h.01 M10.500 6h.01 M17 12h.01",
    "topuz": "M10 4a6.500 6.500 0 1 0 0 13a6.500 6.500 0 1 0 0-13z M10 10.500L13.500 6.500",
    "dongu": "M5 6.500h8.500a3 3 0 0 1 3 3v1 M15 13.500H6.500a3 3 0 0 1-3-3v-1 M7.500 4L5 6.500 7.500 9 M12.500 11l2.500 2.500-2.500 2.500",
    "zaman": "M2.500 4h7v3h-7z M7 8.500h7v3H7z M12 13h5.500v3H12z",
    "ney": "M3.500 16.500l12-12 1.500 1.500-12 12z M8 12h.01 M10 10h.01 M12 8h.01 M14.500 3.500l2 2",
    "dalga": "M2.500 10c1.700-7 3.500-7 5 0s3.300 7 5 0 3.300-7 5 0",
    "kitap": "M10 5C8 3.500 5.500 3.500 3 4v11.500c2.500-.5 5-.5 7 1 2-1.500 4.500-1.500 7-1V4c-2.500-.5-5-.5-7 1z M10 5v11.500",
    "sustur": "M3 8h3l4-3.500v11L6 12H3z M13 8l4 4 M17 8l-4 4",
    "ic_kaydir": "M3 4h14v12H3z M6 10h8 M8 8l-2 2 2 2 M12 8l2 2-2 2",
    "akor": "M3 4h9v3H3z M3 8.500h9v3H3z M3 13h9v3H3z M15.500 6v8 M13.500 10h4",
    "akor_yol": "M2.500 11h3.500v5H2.500z M8.200 6h3.500v5H8.200z M14 9h3.500v5H14z M2.500 4c2-1.500 3.500-1.500 5 0",
    "ezgi": "M3 14c2-9 4-9 6-4s4 4 5-3 M15.500 12v4 M13.500 14h4",
    "arpej": "M3 14h3v3H3z M7 10.500h3v3H7z M11 7h3v3h-3z M15 3.500h3v3h-3z",
    "strum": "M6 3v14 M10 3v14 M14 3v14 M3 5.500l14 7 M13.500 13.500l3.500-1-1-3.500",
    "flam": "M6 16V9 M6 9l2.500 2 M4.500 12.500l3-1.500 M13 16V4 M13 4l4 3",
    "dogra": "M2.500 8h3.500v4H2.500z M8.200 8h3.500v4H8.200z M14 8h3.500v4H14z M7.100 4v12 M12.900 4v12",
    "oturt": "M4 3v14 M10 3v14 M16 3v14 M4 6h4v2.500H4z M10 11h4v2.500h-4z",
    "kesik": "M3 6h3 M8.500 6h3 M14 6h3 M3 13c4 4 10 4 14 0",
    "bitistir": "M2.500 8h6v4h-6z M11.500 8h6v4h-6z M8.500 10h3",
    "aralik": "M3 3.500h14 M3 16.500h14 M10 6v8 M8 8l2-2 2 2 M8 12l2 2 2-2",
    "gam": "M3 16h3v-3h3v-3h3V7h3V4h2.500",
    "acma": "M10 3v6.500 M6.200 5.200a6.200 6.200 0 1 0 7.600 0",
    "koma": "M3 15.500V8 M6.500 15.500v-4 M10 15.500V6 M13.500 15.500v-4 M17 15.500V8 M10 3v.01",
    "resim": "M3 4h14v12H3z M3 13.500l4-4 3.500 3.500 2.500-2.500 4 4 M12.800 7.500h.01",
    "belge": "M5 2.500h6.500L15.500 6.500v11H5z M11.500 2.500v4h4 M7.500 10.500h5 M7.500 13.500h5",
    "guc": "M4 17v-4 M8 17V9 M12 17V5 M16 17v-7",
    "zar": "M4 4h12v12H4z M7.500 7.500h.01 M12.500 12.500h.01 M12.500 7.500h.01 M7.500 12.500h.01 M10 10h.01",
    "davul": "M10 4c4 0 7 1.300 7 3s-3 3-7 3-7-1.300-7-3 3-3 7-3z M3 7v6.500c0 1.700 3 3 7 3s7-1.300 7-3V7",
    "tel": "M11 9L17 3 M9 8.500c-1.500-1-3.500-.5-4.500 1-2 1-2.500 4-.5 6s5 1.500 6-.5c1.500-1 2-3 1-4.500z",
    "metronom": "M7.500 3h5l3 14h-11z M10 13L15.500 5 M5.500 13h9",
    "piyano": "M3 3.500h14v13H3z M7.700 9.500v7 M12.300 9.500v7 M6.500 3.500v6h2.500v-6 M11 3.500v6h2.500v-6",
}


def _ciz(ad, renk, boy, cizgi=1.5):
    anahtar = f"tayf {ad} {renk} {boy} {cizgi}"
    p = QPixmapCache.find(anahtar)  # katman listesi her adımda yeniden kurulur, simgeler baştan çizilmesin
    if p and not p.isNull():
        return p
    p = QPixmap(boy, boy)
    p.fill(Qt.transparent)
    c = QPainter(p)
    QSvgRenderer(QByteArray(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20"><path d="{YOLLAR[ad]}" fill="none" stroke="{renk}" '
        f'stroke-width="{cizgi}" stroke-linecap="round" stroke-linejoin="round"/></svg>'.encode())).render(c, QRectF(0, 0, boy, boy))
    c.end()
    QPixmapCache.insert(anahtar, p)
    return p


class _Simge(QIconEngine):
    """Çizilirken rengini temadan okuyan simge."""

    def __init__(self, ad, renk, secili):
        super().__init__()
        self.ad, self.renk, self.secili = ad, renk, secili

    def clone(self):
        return _Simge(self.ad, self.renk, self.secili)

    def pixmap(self, boyut, kip, durum):
        r = KAPALI if kip == QIcon.Disabled else self.secili if durum == QIcon.On else self.renk
        ad = self.ad[durum == QIcon.On] if isinstance(self.ad, tuple) else self.ad
        return _ciz(ad, globals()[r.ad] if isinstance(r, Renk) else r, max(1, min(boyut.width(), boyut.height())))

    def paint(self, c, yer, kip, durum):
        boy, oran = min(yer.width(), yer.height()), c.device().devicePixelRatioF()
        r = self.pixmap(QSize(round(boy * oran), round(boy * oran)), kip, durum)
        c.drawPixmap(QRectF(yer.x() + (yer.width() - boy) / 2, yer.y() + (yer.height() - boy) / 2, boy, boy), r, QRectF(r.rect()))


def simge(ad, renk=YAZI, secili=VURGU):
    """ad çift verilirse ikincisi seçili hâlidir."""
    return QIcon(_Simge(ad, renk, secili))


def renk_simgesi(renk, halka=False):
    """halka: çizgi rengi için ortası boş yuvarlak. Düğmedeki renk karesi: koyu renk zeminde kaybolmaz, saydamlık damalı görünür. renk None ise boş kare ("renk yok")."""
    s = QIcon()
    for oran in (1, 2):
        p = QPixmap(16 * oran, 16 * oran)
        p.fill(Qt.transparent)
        c = QPainter(p)
        c.setRenderHint(QPainter.Antialiasing)
        c.scale(oran, oran)
        yol, r = QPainterPath(), QColor(renk or "#00000000")
        yol.addEllipse(QRectF(1.5, 1.5, 13, 13))  # yuvarlak: kare olanı onay kutusuna benziyordu
        if halka:
            yol.addEllipse(QRectF(5, 5, 6, 6))
        c.setClipPath(yol)
        if r.alpha() < 255:
            for i in range(16):
                c.fillRect(QRectF(i % 4 * 4, i // 4 * 4, 4, 4), QColor("#8a8a8a" if (i + i // 4) % 2 else "#d0d0d0"))
        c.fillRect(QRectF(0, 0, 16, 16), r)
        c.setClipping(False)
        c.setPen(QPen(QColor(YAZI3), 1))
        c.drawPath(yol)
        c.end()
        s.addPixmap(p, QIcon.Normal)
        k = QPixmap(p.size())
        k.fill(Qt.transparent)
        c = QPainter(k)
        c.setOpacity(0.35)
        c.drawPixmap(0, 0, p)
        c.end()
        s.addPixmap(k, QIcon.Disabled)
    return s


def renk_noktasi(renk):
    s = QIcon()
    for oran in (1, 2):
        p = QPixmap(16 * oran, 16 * oran)
        p.fill(Qt.transparent)
        c = QPainter(p)
        c.setRenderHint(QPainter.Antialiasing)
        c.setPen(Qt.NoPen)
        c.setBrush(QColor(renk))
        c.drawEllipse(QPointF(8 * oran, 8 * oran), 5 * oran, 5 * oran)
        c.end()
        s.addPixmap(p)
    return s


def menu_tak(dugme, menu):
    """Düğmeye menü verir ve okuna yer açar. Yazı sola yaslanır: ortalıyken Qt simgeli düğmede son harfi kesiyor."""
    dugme.setProperty("menulu", True)
    menu.dugme = dugme  # altta yer yoksa menü düğmenin üstüne açılır (gecis.Bicimci)
    dugme.setMenu(menu)


def maske_simgesi(ad, parca=False):
    """Maske listesindeki simge: seçili satırda amber; parça, bağlı olduğu maskenin altında içeriden başlar."""
    s = QIcon()
    for kip, renk in ((QIcon.Normal, YAZI2), (QIcon.Selected, VURGU)):
        for oran in (1, 2):
            p = QPixmap((34 if parca else 16) * oran, 16 * oran)
            p.fill(Qt.transparent)
            c = QPainter(p)
            if parca:
                c.setPen(QPen(QColor(SIFIR), oran))
                c.drawPolyline(QPointF(7 * oran, 0), QPointF(7 * oran, 8 * oran), QPointF(14 * oran, 8 * oran))
            c.drawPixmap(p.width() - 16 * oran, 0, _ciz(ad, renk, 16 * oran))
            c.end()
            s.addPixmap(p, kip)
    return s


def uygulama_simgesi(boy=256):
    """T harfi: ışık çubuğu gövdede dört renge ayrılır."""
    r = QPixmap(boy, boy)
    r.fill(Qt.transparent)
    c = QPainter(r)
    c.setRenderHint(QPainter.Antialiasing)
    c.scale(boy / 256, boy / 256)
    c.setPen(Qt.NoPen)
    c.setBrush(QColor("#1e1d22"))
    c.drawRoundedRect(QRectF(0, 0, 256, 256), 58, 58)
    for i, renk in enumerate(TEMALAR["obsidyen"]["LOGO"]):  # simge temayla değişmez
        ust, alt = 92 + 18 * i, 35.5 + 49 * i
        y = QPainterPath(QPointF(ust, 70))
        y.lineTo(ust + 18, 70)
        y.lineTo(ust + 18, 98)
        y.cubicTo(ust + 18, 152, alt + 38, 152, alt + 38, 212)
        y.lineTo(alt, 212)
        y.cubicTo(alt, 152, ust, 152, ust, 98)
        c.fillPath(y, QColor(renk))
    c.setBrush(QColor("#f4f1ea"))
    c.drawRoundedRect(QRectF(36, 44, 184, 38), 19, 19)
    c.end()
    return r


OKLAR = {"ustok": "ust", "ustok_kapali": "ust", "altok": "acik", "altok_kapali": "acik",  # sayı kutusunun okları
         "acma_kapali": "acma"}


def stil(klasor):
    """Qt stil sayfası resmi yalnızca dosyadan alabildiği için birkaç simge klasor'e yazılır."""
    for ad, renk, cizgi in (("tik", VURGU_YAZI, 2.5), ("goz", YAZI, 1.5), ("gozkapali", YAZI3, 1.5), ("acik", YAZI2, 1.5), ("ustok", YAZI2, 2.5),
                            ("acma", VURGU, 2.5), ("acma_kapali", SIFIR, 2.5), ("altok", YAZI2, 2.5), ("altok_kapali", SIFIR, 2.5), ("ustok_kapali", SIFIR, 2.5)):
        _ciz(OKLAR.get(ad, ad), renk, 32, cizgi).save(str(klasor / f"{ad}.png"))
    for ad, boy in (("kose", 8), ("kose@2x", 16)):  # altında başka araçlar olan düğmenin köşesi
        r = QPixmap(boy, boy)
        r.fill(Qt.transparent)
        c = QPainter(r)
        c.setRenderHint(QPainter.Antialiasing)
        c.setPen(Qt.NoPen)
        c.setBrush(QColor(YAZI2))
        c.drawPolygon(QPolygonF([QPointF(x * boy, y * boy) for x, y in ((0.65, 0.1), (0.65, 0.65), (0.1, 0.65))]))
        c.end()
        r.save(str(klasor / f"{ad}.png"))
    k = klasor.as_posix()
    return f"""
* {{ font-family: 'Segoe UI'; font-size: 12px; }}
QMainWindow, QDialog, QWidget {{ background: {PANEL}; color: {YAZI}; }}
QLabel, QCheckBox, QRadioButton, QWidget#bosluk {{ background: transparent; }}
QToolTip {{ background: {CUBUK}; color: {YAZI}; border: 1px solid {KENAR}; padding: 4px; }}
QMenuBar {{ background: {CUBUK}; }} QMenuBar::item {{ padding: 5px 10px; background: transparent; }}
QMenuBar::item:selected, QMenu::item:selected {{ background: {SECILI}; }}
QMenu {{ background: {CUBUK}; border: 1px solid {KENAR}; border-radius: 10px; padding: 6px; }}
QMenu::item {{ padding: 5px 28px 5px 24px; border-radius: 6px; }}
QMenu::item:disabled, QLabel:disabled, QCheckBox:disabled, QRadioButton:disabled {{ color: {KAPALI}; }}
QMenu::separator {{ height: 1px; background: {CIZGI}; margin: 4px; }}
QMenu::icon {{ padding-left: 6px; }} QMenu::icon:checked {{ background: {SECILI}; border: 1px solid {VURGU}; border-radius: 4px; padding: 2px; margin-left: 4px; }}
QToolBar {{ background: {CUBUK}; border: none; border-bottom: 1px solid {GIRDI}; spacing: 2px; padding: 5px 6px; }}
QToolBar::separator {{ width: 1px; background: {KENAR}; margin: 4px 6px; }}
QToolBar#genis {{ spacing: 6px; padding: 8px 8px; }} QToolBar#genis::separator {{ margin: 4px 10px; }}
QToolBar#ray {{ border: none; border-right: 1px solid {GIRDI}; padding: 6px 4px; spacing: 4px; }}
QToolBar#ray::separator {{ height: 1px; width: 24px; margin: 6px 6px; }}
QToolButton {{ background: transparent; border: 1px solid transparent; border-radius: 6px; padding: 4px 7px; }}
QToolButton:hover {{ background: {UZERI}; }}
QToolButton:checked {{ background: {SECILI}; border-color: {KENAR}; }}
QToolButton:focus {{ border-color: {VURGU}; }} QToolButton:disabled {{ color: {KAPALI}; }}
QToolBar#ray QToolButton {{ padding: 7px; }}
QToolBar#ray QToolButton[aile="true"], QToolBar#ray QToolButton[aile="true"]:hover, QToolBar#ray QToolButton[aile="true"]:checked {{
    background-image: url("{k}/kose.png"); background-repeat: no-repeat; background-position: bottom right; }}
QToolBar#ray QToolButton[aile="true"]::menu-indicator {{ image: none; width: 0; }}
QToolBar#ray QToolButton#bolum {{ padding: 7px 2px 5px 2px; min-width: 56px; font-size: 11px; color: {YAZI2}; }}
QToolBar#ray QToolButton#bolum:checked {{ color: {VURGU}; }}
QToolBar#ray QToolButton:checked {{ border: 1px solid transparent; border-left: 2px solid {VURGU}; }}
QWidget#kareler {{ background: {PANEL}; border-top: 1px solid {CIZGI}; }}
QToolBar#secenek {{ background: {PANEL}; padding: 3px 8px; spacing: 3px; }}
QToolBar#secenek QToolButton, QToolButton#anahtar {{ padding: 3px 6px; background: {DUGME}; border: 1px solid {KENAR}; border-radius: 6px; }}
QToolBar#secenek QToolButton:hover, QToolButton#anahtar:hover {{ background: {SECILI}; }}
QToolBar#secenek QToolButton:disabled, QToolButton#anahtar:disabled {{ background: transparent; border-color: {SECILI}; }}
QToolBar#secenek QToolButton:checked, QToolButton#anahtar:checked {{ color: {VURGU}; background: {SECILI}; }}
QToolBar#secenek QSpinBox {{ padding: 2px 4px; }}
QToolBar#secenek QToolButton#sifirla {{ padding: 0; background: transparent; border: none; }}
QPushButton {{ background: {DUGME}; border: 1px solid {KENAR}; border-radius: 6px; padding: 5px 10px; }}
QPushButton::menu-indicator, QToolButton::menu-indicator {{ image: url("{k}/acik.png"); width: 12px; height: 12px;
    subcontrol-origin: padding; subcontrol-position: center right; right: 6px; }}
QToolButton::menu-indicator {{ right: 0; }}
QToolButton#anahtar[popupMode="1"] {{ padding-right: 25px; }}
QToolButton#anahtar::menu-button {{ width: 19px; border: none; border-left: 1px solid {KENAR}; }} QToolButton#anahtar::menu-button:hover {{ background: {KENAR}; }}
QToolButton::menu-arrow {{ image: url("{k}/acik.png"); width: 12px; height: 12px; }}
QToolButton#gonder {{ padding: 4px 25px 4px 12px; margin: 0 6px; }} QToolButton#gonder::menu-indicator {{ right: 9px; }}
QPushButton[menulu="true"] {{ padding-right: 18px; text-align: left; }}
QPushButton#secim {{ background: {GIRDI}; padding-left: 6px; }}
QPushButton:hover {{ background: {DUGME_UZERI}; }} QPushButton:pressed {{ background: {UZERI}; }}
QPushButton:checked {{ background: {SECILI}; border-color: {VURGU}; }}
QPushButton:focus {{ border-color: {VURGU}; }}
QPushButton:disabled {{ background: {PANEL}; border-color: {CIZGI}; color: {KAPALI}; }}
QToolButton[karo="true"] {{ border: 1px solid transparent; border-radius: 9px; padding: 6px 2px 4px 2px; font-size: 11px; color: {YAZI2}; }}
QToolButton[karo="true"]:hover, QToolButton[karo="true"]:focus {{ background: {SECILI}; border-color: {KENAR}; color: {YAZI}; }}
QPushButton[dilim="ilk"] {{ border-top-right-radius: 0; border-bottom-right-radius: 0; }}
QPushButton[dilim="orta"] {{ border-radius: 0; border-left: none; }}
QPushButton[dilim="son"] {{ border-top-left-radius: 0; border-bottom-left-radius: 0; border-left: none; }}
QPushButton[dilim]:checked {{ background: {UZERI}; color: {VURGU}; border-color: {KENAR}; border-bottom: 2px solid {VURGU}; padding-bottom: 3px; }}
QPushButton#hap {{ border-radius: 15px; padding: 7px 16px; }} QPushButton#hap[menulu="true"] {{ padding-right: 22px; }}
QPushButton#bicim {{ background: {DUGME}; border: 1px solid {DUGME}; border-radius: 7px; color: {YAZI2}; padding: 5px 11px; }}
QPushButton#bicim:hover {{ background: {DUGME_UZERI}; color: {YAZI}; }} QPushButton#bicim:focus {{ border-color: {VURGU}; }}
QPushButton#bicim:checked {{ background: {VURGU}; border-color: {VURGU}; color: {VURGU_YAZI}; font-weight: 600; }} QPushButton#bicim:checked:focus {{ border: 1px solid {YAZI}; }}
QPushButton#bicim:disabled {{ background: {PANEL}; border-color: {PANEL}; color: {KAPALI}; }} QPushButton#bicim:checked:disabled {{ background: {SECILI}; color: {YAZI2}; }}
QPushButton#rafayar {{ background: transparent; border: 1px solid transparent; color: {YAZI3}; padding: 4px 8px; }} QPushButton#rafayar:hover {{ background: {UZERI}; color: {YAZI}; }}
QPushButton#rafayar:focus {{ border-color: {VURGU}; }} QPushButton#rafayar:disabled {{ color: {KAPALI}; }}
QPushButton#bicim[menulu="true"], QPushButton#yer {{ text-align: center; padding-right: 24px; }}
QListWidget#rafliste {{ background: transparent; border: none; padding: 0; }} QListWidget#rafliste::item {{ padding: 0; border: none; }}
QLabel#rafadi {{ font-size: 14px; font-weight: 600; }} QWidget#altserit {{ background: {CUBUK}; border-top: 1px solid {CIZGI}; }}
QPushButton#ana, QToolButton#ana {{ background: {VURGU}; border: 1px solid {VURGU}; color: {VURGU_YAZI}; font-weight: 600; }}
QPushButton#ana:hover, QToolButton#ana:hover {{ background: {VURGU_UZERI}; border-color: {VURGU_UZERI}; }}
QPushButton#ana:pressed, QToolButton#ana:pressed {{ background: {VURGU_BASILI}; }}
QPushButton#ana:focus, QToolButton#ana:focus {{ border: 2px solid {VURGU_YAZI}; }}
QPushButton#ana:disabled, QToolButton#ana:disabled {{ background: {PANEL}; border-color: {CIZGI}; color: {KAPALI}; }}
QPushButton#sekme {{ background: transparent; color: {YAZI2}; border: none; border-bottom: 2px solid {CIZGI}; border-radius: 0; padding: 6px 4px; }}
QPushButton#sekme:hover {{ color: {YAZI}; background: {UZERI}; }}
QPushButton#sekme:checked {{ color: {VURGU}; border-bottom-color: {VURGU}; }}
QToolButton#panel:checked {{ background: transparent; border-color: transparent; }}
QToolButton#panel:checked:hover {{ background: {UZERI}; }} QToolButton#panel:focus {{ border-color: {VURGU}; }}
QToolButton#sifirla {{ padding: 0; }}
QToolButton#baslik {{ font-weight: 600; text-align: left; background: {CUBUK}; border: 1px solid {CUBUK};
    border-top-color: {CIZGI}; border-radius: 0; padding: 4px 8px; }}
QToolButton#baslik:hover {{ background: {UZERI}; }} QToolButton#baslik:focus {{ border-color: {VURGU}; }}
QLabel#altbaslik {{ font-size: 12px; font-weight: 600; }} QLabel#bolumbaslik {{ font-size: 15px; font-weight: 600; }} QLabel#grup {{ font-size: 11px; font-weight: 600; color: {YAZI2}; }}
QLabel#ad {{ color: {YAZI2}; }} QLabel#ad[degisti="true"] {{ color: {YAZI}; }} QLabel#aciklama {{ color: {YAZI3}; }}
QDoubleSpinBox#deger {{ background: transparent; border: 1px solid transparent; color: {YAZI3}; padding: 0 2px; border-radius: 3px; }}
QDoubleSpinBox#deger[degisti="true"] {{ color: {VURGU}; }}
QDoubleSpinBox#deger:hover {{ background: {GIRDI}; border-color: {KENAR}; }}
QDoubleSpinBox#deger:focus {{ background: {GIRDI}; border-color: {VURGU}; }}
QDoubleSpinBox#deger:disabled {{ color: {KAPALI}; }}
QSpinBox, QDoubleSpinBox, QComboBox, QLineEdit, QPlainTextEdit {{ background: {GIRDI}; border: 1px solid {KENAR}; border-radius: 6px; padding: 4px 6px;
    selection-background-color: {VURGU}; selection-color: {VURGU_YAZI}; }}
QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus, QLineEdit:focus, QPlainTextEdit:focus {{ border-color: {VURGU}; }}
QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {{ subcontrol-origin: border; width: 16px; border: none; background: transparent; }}
QAbstractSpinBox::up-button {{ subcontrol-position: top right; margin: 1px 1px 0 0; }} QAbstractSpinBox::down-button {{ subcontrol-position: bottom right; margin: 0 1px 1px 0; }}
QAbstractSpinBox::up-button:hover, QAbstractSpinBox::down-button:hover {{ background: {UZERI}; }}
QAbstractSpinBox::up-arrow {{ image: url("{k}/ustok.png"); width: 8px; height: 8px; }} QAbstractSpinBox::down-arrow {{ image: url("{k}/altok.png"); width: 8px; height: 8px; }}
QAbstractSpinBox::up-arrow:disabled, QAbstractSpinBox::up-arrow:off {{ image: url("{k}/ustok_kapali.png"); }}
QAbstractSpinBox::down-arrow:disabled, QAbstractSpinBox::down-arrow:off {{ image: url("{k}/altok_kapali.png"); }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox::down-arrow {{ image: url("{k}/acik.png"); width: 12px; height: 12px; }}
QToolButton#yuvarlak {{ background: {DUGME}; border: 1px solid {KENAR}; border-radius: 19px; padding: 0; }}
QToolButton#yuvarlak:hover {{ background: {SECILI}; border-color: {SIFIR}; }} QToolButton#yuvarlak:pressed {{ background: {GIRDI}; }}
QToolButton#yuvarlak:focus {{ border-color: {VURGU}; }}
QComboBox {{ combobox-popup: 0; }}
QComboBox QAbstractItemView {{ background: transparent; border: none; border-radius: 0; outline: 0; }}
QCheckBox::indicator {{ width: 12px; height: 12px; background: {GIRDI}; border: 1px solid {SIFIR}; border-radius: 3px; }}
QCheckBox::indicator:checked {{ background: {VURGU}; border-color: {VURGU}; image: url("{k}/tik.png"); }}
QListWidget::indicator {{ width: 16px; height: 16px; image: url("{k}/gozkapali.png"); }}
QListWidget::indicator:checked {{ image: url("{k}/goz.png"); }}
QListWidget#efektler::indicator:checked {{ image: url("{k}/acma.png"); }} QListWidget#efektler::indicator:unchecked {{ image: url("{k}/acma_kapali.png"); }}
QCheckBox::indicator:focus, QRadioButton::indicator:focus {{ border-color: {VURGU}; }}
QRadioButton::indicator {{ width: 12px; height: 12px; background: {GIRDI}; border: 1px solid {SIFIR}; border-radius: 7px; }}
QRadioButton::indicator:checked {{ width: 6px; height: 6px; border: 4px solid {VURGU}; }}
QListWidget {{ background: {GIRDI}; border: 1px solid {KART_KENAR}; border-radius: 8px; outline: 0; }}
QTreeView#agac {{ background: {GIRDI}; border: 1px solid {KENAR}; border-radius: 6px; outline: 0; }}
QListWidget::item {{ color: {YAZI2}; padding: 5px 6px; border: 1px solid transparent; border-radius: 5px; }}
QHeaderView {{ background: transparent; }} QHeaderView::section {{ background: transparent; color: {YAZI3}; border: none; border-bottom: 1px solid {KENAR}; padding: 6px 4px; font-weight: 600; }}
QTreeWidget::item {{ color: {YAZI2}; padding: 4px 2px; border: 0; }}
QTreeWidget::item:hover {{ background: {CUBUK}; }}
QTreeWidget::item:selected {{ background: {SECILI}; color: {YAZI}; }}
QTreeWidget::branch {{ background: transparent; }}
QTreeWidget::branch:selected {{ background: {SECILI}; }}
QListWidget::item:hover {{ background: {CUBUK}; }}
QListWidget::item:selected {{ background: {SECILI}; color: {YAZI}; border-left: 2px solid {VURGU}; }}
QListWidget#maskeler::item {{ padding: 6px; }}
QListWidget#maskeler::item:selected {{ background: {MASKE_SECILI}; border: 1px solid {VURGU}; color: {YAZI}; }}
QFrame#ayrac {{ background: {KENAR}; border: none; }}
QWidget#seritkutu {{ background: {PANEL}; border-top: 1px solid {CIZGI}; }}
QListWidget#serit {{ background: {PANEL}; border: none; border-radius: 0; }}
QListWidget#serit::item {{ padding: 3px; border-radius: 6px; }}
QListWidget#serit::item:selected {{ border: 1px solid {VURGU}; }}
QTabBar::tab {{ background: {CUBUK}; color: {YAZI2}; padding: 5px 10px; border-bottom: 2px solid transparent; }}
QTabBar::tab:hover {{ background: {UZERI}; color: {YAZI}; }}
QTabBar::tab:selected {{ background: {UZERI}; color: {VURGU}; border-bottom-color: {VURGU}; }}
QTabWidget#konsol QTabBar::tab {{ padding: 5px 4px; }}
QWidget#kapsul {{ background: {CUKUR}; border: 1px solid {KART_KENAR}; border-radius: 6px; }}
QWidget#kapsul QToolButton {{ padding: 4px 6px; }} QWidget#kapsul QPushButton {{ border: none; background: transparent; padding: 4px 6px; }}
QWidget#kapsul QPushButton:hover {{ background: {UZERI}; }} QWidget#kapsul QAbstractSpinBox {{ border-color: {KART_KENAR}; background: {GIRDI}; }}
QLabel#lcd {{ background: {GIRDI}; border: 1px solid {KART_KENAR}; border-radius: 6px; color: {VURGU}; font-family: Consolas, "Cascadia Mono", "DejaVu Sans Mono", monospace; font-size: 15px; font-weight: 600; }}
QWidget#kart {{ background: {KART}; border: 1px solid {KART_KENAR}; border-radius: 10px; }}
QLabel#kartbaslik {{ color: {YAZI3}; font-size: 10px; font-weight: 600; }}
QLabel#hata {{ color: {HATA}; }} QLabel#vurgulu {{ color: {VURGU}; }} QFrame#dikayrac {{ background: {KENAR}; border: none; }}
QTabWidget::pane {{ border: none; }} QTabWidget::tab-bar {{ alignment: center; }} Sekmeler::tab-bar {{ alignment: left; }}
QScrollBar:vertical {{ width: 6px; background: transparent; }} QScrollBar:horizontal {{ height: 6px; background: transparent; }}
QScrollBar::handle {{ background: {RAY}; border-radius: 3px; min-height: 24px; min-width: 24px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QStatusBar {{ background: {CUBUK}; font-size: 11px; }} QStatusBar QLabel {{ color: {YAZI2}; font-size: 11px; }} QStatusBar::item {{ border: none; }}
QToolButton#menudugme {{ color: {YAZI2}; padding: 5px 9px; }} QToolButton#menudugme:hover {{ color: {YAZI}; }}
QWidget#ayarsol {{ background: {CUBUK}; border: none; border-right: 1px solid {CIZGI}; }}
QWidget#ayarsol QListWidget {{ background: transparent; border: none; }} QWidget#ayarsol QListWidget::item {{ padding: 8px 6px; }}
QWidget#ayarsol QListWidget::item:hover {{ background: {UZERI}; }}
QLabel#sayfabaslik {{ font-size: 18px; font-weight: 600; }}
QWidget#satir[bulundu="true"] {{ background: {MASKE_SECILI}; border-radius: 6px; }} QWidget#satir {{ background: transparent; }}
QFrame#serithaber {{ background: {MASKE_SECILI}; border: none; border-radius: 8px; }}
QWidget#bos {{ background: {TUVAL if KOYU else PANEL}; border: 1px dashed {KENAR}; border-radius: 8px; }}
QLabel#bosbaslik {{ font-size: 18px; font-weight: 600; }} QLabel#ipucu {{ font-size: 11px; color: {YAZI3}; }}
QFrame#yuzen {{ background: {CUBUK}; border: 1px solid {KENAR}; border-radius: 12px; }}
QToolButton#hazirtahta {{ background: {DUGME}; border: 1px solid {KENAR}; border-radius: 8px; padding: 5px 2px; font-size: 11px; }}
QToolButton#hazirtahta:hover {{ background: {DUGME_UZERI}; }} QToolButton#ucnokta {{ padding: 1px 4px; }}
QFrame#yuzen QToolButton::menu-indicator, QToolButton#ucnokta::menu-indicator {{ image: none; width: 0; }} QFrame#yuzenayrac {{ background: {KENAR}; border: none; }}
QFrame#komutara {{ background: {CUBUK}; border: 1px solid {KENAR}; border-radius: 12px; }}
QListWidget#komutliste {{ background: transparent; border: none; }} QListWidget#komutliste::item {{ border: none; background: transparent; }}
QFrame#egitim {{ background: {CUBUK}; border: 1px solid {KENAR}; border-radius: 8px; }}
QLabel#sayac {{ color: {VURGU}; font-size: 13px; font-weight: 600; }} QLabel#ebaslik {{ font-size: 19px; font-weight: 600; }}
QLabel#emetin {{ color: {YAZI}; font-size: 14px; }} QFrame#egitim QPushButton {{ font-size: 14px; padding: 7px 16px; }}
QLabel#oldu {{ color: {VURGU}; font-size: 14px; font-weight: 600; }}
QLabel#dersbaslik {{ font-size: 24px; font-weight: 600; }} QLabel#dersozet {{ color: {YAZI2}; font-size: 15px; }}
QLabel#dersara {{ font-size: 16px; font-weight: 600; margin-top: 8px; }} QLabel#dersyazi {{ font-size: 14px; }}
QLabel#dersipucu {{ background: {KART}; border-left: 3px solid {VURGU}; border-radius: 4px; font-size: 14px; padding: 10px 12px; }}
"""


def yazi_tipi_klasoru(veri):
    return veri / "yazi_tipi"


def yazi_tiplerini_yukle(veri):
    """Tayf'la gelen ve kullanıcının eklediği yazı tiplerini tanıtır; QGuiApplication açıldıktan sonra çağrılır."""
    for d in (YAZI_TIPI, yazi_tipi_klasoru(veri)):
        for f in sorted(d.glob("*.[to]tf")):
            QFontDatabase.addApplicationFont(str(f))


def yazi_tipi_ekle(yol, veri):
    """Yazı tipini tanıtır, sonraki açılışlar için kopyalar; ailesinin adını döndürür."""
    import dosya  # görüntü kitaplıklarını da yükler, masaüstü halkası onlarsız açılır
    b = Path(yol).read_bytes()
    no = QFontDatabase.addApplicationFontFromData(b)
    if no < 0:
        raise ValueError(f"{Path(yol).name} bir yazı tipi değil ya da bozuk.")
    d = yazi_tipi_klasoru(veri)
    d.mkdir(parents=True, exist_ok=True)
    # özet: ayrı ailelerin aynı adlı dosyaları (Regular.ttf) birbirini ezmesin
    dosya.bayt_yaz(d / f"{Path(yol).stem}-{hashlib.sha256(b).hexdigest()[:8]}{Path(yol).suffix.lower()}", b)
    return QFontDatabase.applicationFontFamilies(no)[0]
