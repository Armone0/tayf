# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Tablo ve grafik. Her biri birkaç vektör katmanından oluşan bir gruptur; veri en alttaki zeminde durur ("cizelge"), öbür parçalar
yalnız adını taşır. Değişince parçalar baştan üretilir, elle verilen renkler ve grubun yeri kalır. Uzunluklar tuval pikselidir."""
import io
import math
import re
from functools import lru_cache

from PyQt5.QtCore import QPointF, QRectF, Qt, QTimer
from PyQt5.QtGui import QColor, QFont, QFontMetricsF, QKeySequence, QPainter, QPainterPath, QPainterPathStroker, QPixmap, QTransform
from PyQt5.QtWidgets import (QApplication, QCheckBox, QColorDialog, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QGridLayout,
                             QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QShortcut, QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout)

import dil
import tema
from katman import bos, katmanlari_ciz, vektor_katmani, yoldan
from yaziefekt import _acik

TURLER = {"tablo": "Tablo", "cubuk": "Sütun grafiği", "yatay": "Çubuk grafiği (yatay)", "cizgi": "Çizgi grafiği", "pasta": "Pasta grafiği"}
# Renk körlüğünde de ayrılan sıra; ilki seçilen ana renktir
RENKLER = ("#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647")
YAZI, SOLUK, CIZGI, ZEBRA = "#222222", "#666666", "#d9d9d9", "#f4f5f7"
EN_COK = 200, 20  # satır, sütun
EN_COK_HARF = 4000  # yazı vektördür, fazlası tuvali yavaşlatır
EN_COK_GRUP = 60  # grafikte
ORNEK = {"tablo": [["Ürün", "Adet", "Fiyat"], ["Defter", "12", "45,00"], ["Kalem", "30", "12,50"], ["Silgi", "8", "7,00"]],
         "": [["Ay", "2025", "2026"], ["Ocak", "120", "150"], ["Şubat", "90", "135"], ["Mart", "140", "180"]]}


def ornek(tur):
    """Yeni tablo ve grafik bununla açılır; yazıları arayüzün dilindedir."""
    return [[dil.c(x) for x in s] for s in ORNEK[tur]]


def sayi(s):
    """Türkçe ve İngilizce yazılmış sayı; değilse None. 12.500 on iki bin beş yüzdür, 12.5 on iki buçuk."""
    s = re.sub(r"[\s\u00a0₺$€£%]|TL$", "", str(s).strip()).replace("−", "-")
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".") if s.count(",") == 1 else s.replace(",", "")
    elif re.fullmatch(r"[+-]?[1-9]\d{0,2}(\.\d{3})+", s):
        s = s.replace(".", "")
    return float(s) if re.fullmatch(r"[+-]?(\d{1,15}(\.\d*)?|\.\d+)", s) else None


def yazi(v):
    """Sayı -> Türkçe yazılışı."""
    s = f"{v:,.6f}".rstrip("0").rstrip(".") if v != int(v) else f"{int(v):,}"
    return s.translate(str.maketrans(",.", ".,")).replace("-", "−")


def oku(c):
    """Dosyadan ya da pencereden gelen bilgi; bozuksa None. {"parca": ad}: grubun öbür katmanları."""
    if not isinstance(c, dict):
        return None
    if isinstance(c.get("parca"), str):
        return {"parca": c["parca"][:60]}
    v = c.get("veri")
    if c.get("tur") not in TURLER or not isinstance(v, list) or not v or not all(isinstance(s, list) for s in v):
        return None
    n = min(max(len(s) for s in v), EN_COK[1])
    if not n:
        return None
    try:
        en, yuk, boy = (min(max(float(c[a]), az), 30000) for a, az in (("en", 10), ("yuk", 10), ("boy", 2)))
    except (KeyError, TypeError, ValueError, OverflowError):
        return None
    if not all(map(math.isfinite, (en, yuk, boy))):
        return None
    renk = QColor(str(c.get("renk")))
    return {"tur": c["tur"], "veri": [[str(h)[:300] for h in [*s, *[""] * n][:n]] for s in v[:EN_COK[0]]], "ad": str(c.get("ad") or "")[:200],
            "baslik": bool(c.get("baslik", True)), "deger": bool(c.get("deger", True)), "renk": renk.name() if renk.isValid() else RENKLER[0],
            "en": en, "yuk": yuk, "boy": boy}


# ---------- yazı ----------

@lru_cache(16)
def _font(boy, kalin):
    f = QFont("Segoe UI")
    f.setPixelSize(max(1, round(boy)))
    f.setBold(kalin)
    return f, QFontMetricsF(f)


def _sar(metin, olcu, en):
    """Yazıyı verilen ene satırlara böler; sığmayan sözcük ortasından bölünür."""
    sonuc = []
    for parca in metin.split("\n"):
        satir = ""
        for soz in parca.split():
            aday = f"{satir} {soz}" if satir else soz
            if olcu.horizontalAdvance(aday) <= en:
                satir = aday
                continue
            if satir:
                sonuc.append(satir)
            while len(soz) > 1 and olcu.horizontalAdvance(soz) > en:
                n = next((i for i in range(len(soz) - 1, 0, -1) if olcu.horizontalAdvance(soz[:i]) <= en), 1)
                sonuc.append(soz[:n])
                soz = soz[n:]
            satir = soz
        sonuc.append(satir)
    return sonuc


def _yaz(yol, metin, x, y, boy, hiza=0.0, kalin=False):
    """y: satırın dikey ortası. hiza: 0 soldan, 0.5 ortadan, 1 sağdan."""
    f, olcu = _font(boy, kalin)
    yol.addText(x - olcu.horizontalAdvance(metin) * hiza, y + (olcu.ascent() - olcu.descent()) / 2, f, metin)


# ---------- tablo ----------

def _tablo(c, L):
    veri, boy = c["veri"], c["boy"]
    n, pay, dik = len(veri[0]), boy * 0.7, boy * 0.45
    satir_boyu = _font(boy, False)[1].height()
    kalin = [i == 0 and c["baslik"] for i in range(len(veri))]
    govde = veri[1:] if c["baslik"] else veri
    sagda = [any(s[j].strip() for s in govde) and all(sayi(s[j]) is not None for s in govde if s[j].strip()) for j in range(n)]
    dogal = [max(max(_font(boy, k)[1].horizontalAdvance(p) for p in s[j].split("\n")) for s, k in zip(veri, kalin)) + 2 * pay + 1 for j in range(n)]
    esit = c["en"] / n
    if sum(dogal) <= c["en"]:
        enler = [d * c["en"] / sum(dogal) for d in dogal]
    else:  # dar sütunlar olduğu gibi kalır, genişler kalanı paylaşır
        genis = [j for j in range(n) if dogal[j] > esit]
        kalan = c["en"] - sum(dogal[j] for j in range(n) if j not in genis)
        enler = [kalan * dogal[j] / sum(dogal[i] for i in genis) if j in genis else dogal[j] for j in range(n)]
    ust = 0.0
    if c["ad"]:
        ust = _ad_yaz(c, L)
    bas, zebra, cizgi, koyu, duz, y = QPainterPath(), QPainterPath(), QPainterPath(), QPainterPath(), QPainterPath(), ust
    for i, s in enumerate(veri):
        parcalar = [_sar(h, _font(boy, kalin[i])[1], max(e - 2 * pay, boy)) for h, e in zip(s, enler)]
        yuk = max(map(len, parcalar)) * satir_boyu + 2 * dik
        if kalin[i]:
            bas.addRect(QRectF(0, y, c["en"], yuk))
        elif (i - c["baslik"]) % 2:
            zebra.addRect(QRectF(0, y, c["en"], yuk))
        x = 0.0
        for j, satirlar in enumerate(parcalar):
            for t, m in enumerate(satirlar):
                _yaz(koyu if kalin[i] else duz, m, x + (enler[j] - pay if sagda[j] else pay), y + dik + (t + 0.5) * satir_boyu, boy, float(sagda[j]), kalin[i])
            x += enler[j]
        y += yuk
        cizgi.addRect(QRectF(0, y - boy * 0.03, c["en"], boy * 0.06))
    L += [("Zebra", zebra, ZEBRA), ("Başlık zemini", bas, c["renk"]), ("Çizgiler", cizgi, CIZGI),
          ("Başlık yazısı", koyu, YAZI if _acik(c["renk"]) else "#ffffff"), ("Yazılar", duz, YAZI)]
    return y


def _ad_yaz(c, L):
    """Tablonun ya da grafiğin adı en üste. Altındaki içeriğin başladığı yeri döndürür."""
    yol, boy = QPainterPath(), c["boy"] * 1.35
    olcu = _font(boy, True)[1]
    satirlar = _sar(c["ad"], olcu, c["en"])
    for i, m in enumerate(satirlar):
        _yaz(yol, m, 0, (i + 0.5) * olcu.height(), boy, 0, True)
    L.append(("Ad", yol, YAZI))
    return len(satirlar) * olcu.height() + c["boy"] * 0.6


# ---------- grafik ----------

def diziler(c):
    """(gruplar, [(ad, değerler)]). İlk sütun grupların adıdır; ilk satırda sayı olmayan bir ad varsa diziler oradan adlanır."""
    v = [s for s in c["veri"] if any(h.strip() for h in s)]
    if not v or len(v[0]) < 2:
        raise ValueError("Grafik için en az iki sütun gerekir: ilki adlar, öbürleri sayılar.")
    adli = c["baslik"]
    govde = v[1:] if adli else v
    if not govde:
        raise ValueError("Adların altına en az bir satır sayı yaz.")
    if len(govde) > EN_COK_GRUP:
        raise ValueError(f"Grafik en çok {EN_COK_GRUP} satırdan çizilir; {len(govde)} satır var.")
    D = []
    for j in range(1, len(v[0])):
        d = []
        for s in govde:
            x = sayi(s[j]) if s[j].strip() else None
            if x is None and s[j].strip():
                raise ValueError(f"“{s[j].strip()[:30]}” sayı değil. İlk sütun dışındaki yerlere yalnız sayı yaz.")
            d.append(x)
        if any(x is not None for x in d):
            D.append(((v[0][j].strip() if adli else "") or f"{j}. dizi", d))
    if not D:
        raise ValueError("İkinci sütuna sayı yaz.")
    if len(D) > len(RENKLER):
        raise ValueError(f"Bir grafikte en çok {len(RENKLER)} dizi okunur; {len(D)} sayı sütunu var.")
    return [s[0].strip() for s in govde], D


def eksen(az, cok, n=5):
    """Eksendeki yuvarlak sayılar, az ile cok arasını kaplar."""
    if cok <= az:
        cok = az + (abs(az) or 1)
    ham = (cok - az) / n
    us = 10 ** math.floor(math.log10(ham))
    adim = next(k * us for k in (1, 2, 2.5, 5, 10) if k * us >= ham * 0.999)
    a = math.floor(az / adim + 1e-9)
    return [float(f"{i * adim:.10g}") for i in range(a, math.ceil(cok / adim - 1e-9) + 1)]


def _renkler(c):
    return [c["renk"], *[r for r in RENKLER if r != c["renk"]]]


def _lejant(c, adlar, parcalar, yazilar, ust):
    """Dizilerin renk karesi ve adı, sığmayan alt satıra geçer. Kareler dizinin kendi parçasına girer."""
    boy = c["boy"]
    olcu, x, y = _font(boy, False)[1], 0.0, ust + boy * 0.7
    for ad, p in zip(adlar, parcalar):
        ad = _sar(ad, olcu, c["en"] - boy * 2)[0]
        w = boy * 1.1 + olcu.horizontalAdvance(ad)
        if x and x + w > c["en"]:
            x, y = 0.0, y + boy * 1.6
        p.addRoundedRect(QRectF(x, y - boy * 0.35, boy * 0.7, boy * 0.7), boy * 0.12, boy * 0.12)
        _yaz(yazilar, ad, x + boy * 1.1, y, boy)
        x += w + boy * 1.4
    return y + boy * 1.3


def _uclu(r, o, yon):
    """Taban çizgisine düz oturan, ucu yuvarlak çubuk. yon: ucun baktığı yer."""
    yol, o = QPainterPath(), min(o, r.width() / 2, r.height() / 2)
    yol.addRoundedRect(r, o, o)
    d = QRectF(r)
    {"ust": lambda: d.setTop(r.center().y()), "alt": lambda: d.setBottom(r.center().y()),
     "sag": lambda: d.setRight(r.center().x()), "sol": lambda: d.setLeft(r.center().x())}[yon]()
    k = QPainterPath()
    k.addRect(d)
    return yol.united(k)


def _grafik(c, L):
    gruplar, D = diziler(c)
    boy, ust = c["boy"], _ad_yaz(c, L) if c["ad"] else 0.0
    soluk, koyu, izgara, tabanlar = QPainterPath(), QPainterPath(), QPainterPath(), QPainterPath()
    parcalar = [QPainterPath() for _ in D]
    if len(D) > 1:
        ust = _lejant(c, [a for a, _ in D], parcalar, koyu, ust)
    ust += boy * (0.9 if c["deger"] else 0.4)
    olcu, hepsi = _font(boy, False)[1], [x for _, d in D for x in d if x is not None]
    az, cok = min(hepsi), max(hepsi)
    if c["tur"] != "cizgi" or az < 0 <= cok or 0 <= az < cok * 0.5 or az == cok:
        az, cok = min(az, 0), max(cok, 0)
    E = eksen(az, cok)
    az, cok, ince = E[0], E[-1], boy * 0.06
    if c["tur"] == "yatay":
        ad_en = min(max(olcu.horizontalAdvance(g) for g in gruplar), c["en"] * 0.35)
        sol, sag, alt = ad_en + boy * 0.8, c["en"] - boy * 1.2, c["yuk"] - boy * 1.5
        if c["deger"]:
            sag -= max(olcu.horizontalAdvance(yazi(x)) for x in hepsi) * 0.6
        yer = lambda v: sol + (v - az) / (cok - az) * (sag - sol)  # noqa: E731
    else:
        sol, sag = max(olcu.horizontalAdvance(yazi(x)) for x in E) + boy * 0.6, c["en"]
        dilim = (sag - sol) / len(gruplar)
        adlar = [_sar(g, olcu, dilim * 0.94) for g in gruplar]
        kirik = any(len(s) > 3 or any(m not in g.split() and " " not in m for m in s) for s, g in zip(adlar, gruplar))  # sözcük bölündüyse ad seyreltilir
        atla = max(1, math.ceil(max(olcu.horizontalAdvance(g) for g in gruplar) * 1.15 / dilim)) if kirik else 1
        if atla > 1:
            adlar = [[g] for g in gruplar]
        alt = c["yuk"] - max(map(len, adlar)) * olcu.height() - boy * 0.4
        yer = lambda v: alt - (v - az) / (cok - az) * (alt - ust)  # noqa: E731
    if alt - ust < boy * 3 or sag - sol < boy * 3:
        raise ValueError("Grafik bu boya sığmıyor. Genişliği ve yüksekliği artır ya da yazıyı küçült.")
    for v in E:
        p = yer(v)
        if c["tur"] == "yatay":
            (tabanlar if v == 0 else izgara).addRect(QRectF(p - ince / 2, ust, ince, alt - ust))
            _yaz(soluk, yazi(v), p, alt + boy * 0.9, boy * 0.9, 0.5)
        else:
            (tabanlar if v == 0 else izgara).addRect(QRectF(sol, p - ince / 2, sag - sol, ince))
            _yaz(soluk, yazi(v), sol - boy * 0.5, p, boy * 0.9, 1)
    n, dilim = len(D), ((alt - ust) if c["tur"] == "yatay" else (sag - sol)) / len(gruplar)
    kalin = min(dilim * 0.72 / n, boy * 4)
    ara = min(kalin * 0.12, boy * 0.2) if n > 1 else 0
    for i, g in enumerate(gruplar):
        orta = (ust if c["tur"] == "yatay" else sol) + (i + 0.5) * dilim
        if c["tur"] == "yatay":
            m = _sar(g, olcu, ad_en + 1)
            m = m[:max(1, int(dilim / olcu.height()))]
            for t, s in enumerate(m):
                _yaz(koyu, s, sol - boy * 0.6, orta + (t - (len(m) - 1) / 2) * olcu.height(), boy, 1)
        elif i % atla == 0:
            for t, s in enumerate(adlar[i]):
                _yaz(koyu, s, orta, alt + boy * 0.3 + (t + 0.5) * olcu.height(), boy, 0.5)
        if c["tur"] == "cizgi":
            continue
        for j, (_, d) in enumerate(D):
            if d[i] is None:
                continue
            a, u = orta + (j - n / 2) * kalin + ara / 2, yer(d[i])
            s, m, arti = yer(0), yazi(d[i]), d[i] >= 0
            w = olcu.horizontalAdvance(m)
            if c["tur"] == "yatay":
                parcalar[j].addPath(_uclu(QRectF(QPointF(s, a), QPointF(u, a + kalin - ara)).normalized(), boy * 0.25, "sag" if arti else "sol"))
                if c["deger"] and kalin >= boy * 0.95:
                    _yaz(soluk, m, u + boy * (0.35 if arti else -0.35), a + (kalin - ara) / 2, boy * 0.9, 0 if arti else 1)
            else:
                parcalar[j].addPath(_uclu(QRectF(QPointF(a, u), QPointF(a + kalin - ara, s)).normalized(), boy * 0.25, "ust" if arti else "alt"))
                if c["deger"] and w * 0.9 <= (dilim * 0.95 if n == 1 else kalin * 1.02):
                    _yaz(soluk, m, a + (kalin - ara) / 2, u + boy * (-0.6 if arti else 0.6), boy * 0.9, 0.5)
    if c["tur"] == "cizgi":
        son_yer = []
        for (_, d), p in zip(D, parcalar):
            Q = [(QPointF(sol + (i + 0.5) * dilim, yer(x)), x) if x is not None else None for i, x in enumerate(d)]
            iz, s = QPainterPath(), QPainterPathStroker()
            for a, b in zip([None, *Q], Q):
                if b:
                    iz.lineTo(b[0]) if a else iz.moveTo(b[0])
            s.setWidth(boy * 0.2)
            s.setCapStyle(Qt.RoundCap)
            s.setJoinStyle(Qt.RoundJoin)
            p.addPath(s.createStroke(iz))
            for i, q in enumerate(Q):
                if q and (len(Q) <= 24 or not (i and Q[i - 1])):  # sık noktada yalnız çizgi; tek başına kalan nokta yine görünür
                    p.addEllipse(q[0], boy * 0.28, boy * 0.28)
            q, x = [q for q in Q if q][-1]
            if c["deger"] and all(abs(q.y() - y) > boy for y in son_yer):  # yalnız son değer; üst üste binen yazılmaz
                son_yer.append(q.y())
                _yaz(soluk, yazi(x), min(q.x(), sag - olcu.horizontalAdvance(yazi(x)) / 2), q.y() - boy * 0.85, boy * 0.9, 0.5)
    L += [("Izgara", izgara, "#e6e6e6"), *((f"Dizi {j + 1}", p, r) for j, (p, r) in enumerate(zip(parcalar, _renkler(c)))),
          ("Taban çizgisi", tabanlar, "#9a9a9a"), ("Sayılar", soluk, SOLUK), ("Yazılar", koyu, YAZI)]
    return c["yuk"]


def _pasta(c, L):
    gruplar, D = diziler(c)
    dilimler = [(g, x) for g, x in zip(gruplar, D[0][1]) if x]
    if not dilimler:
        raise ValueError("Pasta için sıfırdan büyük sayılar gerekir.")
    if any(x < 0 for _, x in dilimler):
        raise ValueError("Pasta grafiğinde eksi sayı gösterilemez. Sütun grafiğini seç.")
    if len(dilimler) > len(RENKLER):  # küçükler toplanır, büyüklerin sırası kalır
        buyuk = sorted(dilimler, key=lambda d: -d[1])[:len(RENKLER) - 1]
        dilimler = [d for d in dilimler if any(d is b for b in buyuk)] + [("Diğer", sum(x for _, x in dilimler) - sum(x for _, x in buyuk))]
    boy, ust = c["boy"], _ad_yaz(c, L) if c["ad"] else 0.0
    toplam, koyu = sum(x for _, x in dilimler), QPainterPath()
    olcu = _font(boy, False)[1]
    adlar = [f"{g or i + 1}" + (f"  %{yazi(round(x / toplam * 100, 1 if x / toplam < 0.1 else 0))}" if c["deger"] else "") for i, (g, x) in enumerate(dilimler)]
    ad_en = min(max(olcu.horizontalAdvance(a) for a in adlar) + boy * 1.3, c["en"] * 0.5)
    r = min(c["yuk"] - ust, c["en"] - ad_en - boy * 1.5) / 2
    satirlar = [_sar(a, olcu, ad_en - boy * 1.1) for a in adlar]
    lejant = sum(len(s) * olcu.height() + boy * 0.5 for s in satirlar)
    if r < boy * 1.5 or lejant > c["yuk"] - ust + boy:
        raise ValueError("Grafik bu boya sığmıyor. Genişliği ve yüksekliği artır ya da yazıyı küçült.")
    orta, aci = QPointF(r, ust + (c["yuk"] - ust) / 2), 90.0
    kutu, y = QRectF(orta.x() - r, orta.y() - r, 2 * r, 2 * r), orta.y() - lejant / 2 + boy * 0.25
    ayrac = QPainterPath()
    if len(dilimler) > 1:
        a = 90.0
        for _, x in dilimler:
            ayrac.moveTo(orta)
            ayrac.lineTo(orta + QPointF(math.cos(math.radians(a)), -math.sin(math.radians(a))) * r * 1.1)
            a -= 360 * x / toplam
        s = QPainterPathStroker()
        s.setWidth(boy * 0.16)
        ayrac = s.createStroke(ayrac)
        ayrac.setFillRule(Qt.WindingFill)
    for i, ((_, x), satir, renk) in enumerate(zip(dilimler, satirlar, _renkler(c))):
        p = QPainterPath()
        if len(dilimler) == 1:
            p.addEllipse(kutu)
        else:
            p.moveTo(orta)
            p.arcTo(kutu, aci, -360 * x / toplam)
            p.closeSubpath()
            p = p.subtracted(ayrac)  # dilimlerin arasından zemin görünür
        aci -= 360 * x / toplam
        x0 = 2 * r + boy * 1.5
        p.addRoundedRect(QRectF(x0, y + olcu.height() / 2 - boy * 0.35, boy * 0.7, boy * 0.7), boy * 0.12, boy * 0.12)
        for m in satir:
            _yaz(koyu, m, x0 + boy * 1.1, y + olcu.height() / 2, boy)
            y += olcu.height()
        y += boy * 0.5
        L.append((f"Dizi {i + 1}", p, renk))
    L.append(("Yazılar", koyu, YAZI))
    return c["yuk"]


# ---------- katmanlar ----------

def katmanlar(c, x=0.0, y=0.0, grup=1):
    """[zemin (veriyi taşır), parçalar...], ortası x, y. Çizilemeyen veride ValueError."""
    if c["tur"] == "tablo" and not any(h.strip() for s in c["veri"] for h in s):
        raise ValueError("Tabloya bir şey yaz.")
    if (n := sum(len(h) for s in c["veri"] for h in s)) > EN_COK_HARF:
        raise ValueError(f"Bu kadar yazı bir seferde çizilmez ({n} harf, en çok {EN_COK_HARF}). İkiye böl.")
    L = []
    yuk = (_tablo if c["tur"] == "tablo" else _pasta if c["tur"] == "pasta" else _grafik)(c, L)
    pay, zemin = 0 if c["tur"] == "tablo" and not c["ad"] else c["boy"] * 0.8, QPainterPath()
    zemin.addRect(QRectF(-pay, -pay, c["en"] + 2 * pay, yuk + 2 * pay))
    sonuc, T = [], QTransform().translate(x - c["en"] / 2, y - yuk / 2)
    for ad, yol, renk in [("Tablo" if c["tur"] == "tablo" else "Grafik", zemin, "#ffffff"), *L]:
        yollar = yoldan(T.map(yol))
        if not yollar:
            continue
        for t in yollar:
            t["kapali"] = True
        k = vektor_katmani(ad, yollar, renk, None, 1)
        k.vektor.update(cizelge={"parca": ad} if sonuc else c, kural="sar")
        k.grup = grup
        sonuc.append(k)
    return sonuc


def tasiyan(katmanlar, k):
    """k'nin grubundaki, veriyi taşıyan katman; yoksa None."""
    if not k or not k.vektor or not k.vektor.get("cizelge"):
        return None
    return next((z for z in katmanlar if (z is k or k.grup and z.grup == k.grup) and z.vektor and "veri" in z.vektor.get("cizelge", ())), None)


def yenile(eskiler, c):
    """Eski parçaların yerine geçecek yeni katmanlar: sol üst köşesi, boyu, açısı ve elle değiştirilen renkler kalır."""
    zemin, d = eskiler[0], {k.vektor["cizelge"].get("parca", ""): k for k in eskiler}
    asil = {k.vektor["cizelge"].get("parca", ""): k for k in katmanlar(zemin.vektor["cizelge"])}
    yeni = katmanlar(c, grup=zemin.grup)
    T = QTransform().rotate(zemin.aci).scale(zemin.olcek, zemin.olcek)
    kose = zemin.matris().map(QPointF(0, 0))
    z0 = yeni[0]
    sol = QPointF(z0.x - z0.boyut()[0] / 2, z0.y - z0.boyut()[1] / 2)
    for k in yeni:
        q = kose + T.map(QPointF(k.x, k.y) - sol)
        k.x, k.y, k.olcek, k.aci = q.x(), q.y(), zemin.olcek, zemin.aci
        e = d.get(k.vektor["cizelge"].get("parca", ""))
        if e:
            k.opaklik, k.gorunur, k.karisim = e.opaklik, e.gorunur, e.karisim
            a = asil.get(e.vektor["cizelge"].get("parca", ""))
            if a and (e.vektor["dolgu"] != a.vektor["dolgu"] or e.vektor.get("gecis")):
                k.vektor.update({n: e.vektor[n] for n in ("dolgu", "gecis") if e.vektor.get(n)})
                k.degisti()
    return yeni


# ---------- pencere ----------

def panodan(metin):
    """Excel'den, web sayfasından ya da CSV'den yapıştırılan satırlar."""
    import csv
    ilk = metin.lstrip().split("\n")[0]
    ayrac = "\t" if "\t" in metin else ";" if ";" in ilk else "," if ilk.count(",") and not re.search(r"\d,\d", ilk) else "\t"
    return [s for s in csv.reader(io.StringIO(metin.rstrip("\r\n"), newline=""), delimiter=ayrac)][:EN_COK[0]]


class CizelgePenceresi(QDialog):
    def __init__(self, ebeveyn, c):
        super().__init__(ebeveyn)
        self.setWindowTitle("Tablo ve grafik")
        self.resize(1040, 640)
        self.eski, self.renk, self.elle = c, c["renk"], False  # elle: veriyi kullanıcı değiştirdi, tür değişince örnek gelmez
        self.tur, self.ad, self.baslik, self.deger_ = QComboBox(), QLineEdit(c["ad"]), QCheckBox("İlk satır başlık"), QCheckBox("Değerleri yaz")
        for a, ad in TURLER.items():
            self.tur.addItem(ad, a)
        self.tur.setCurrentIndex(self.tur.findData(c["tur"]))
        self.ad.setPlaceholderText("İsteğe bağlı")
        self.ad.setMaxLength(200)
        self.baslik.setChecked(c["baslik"])
        self.deger_.setChecked(c["deger"])
        self.renk_d = QPushButton(tema.renk_simgesi(self.renk), " Ana renk")
        self.renk_d.clicked.connect(self._renk_sec)
        self.sayilar = {}
        f = QFormLayout()
        f.addRow("Tür", self.tur)
        f.addRow("Adı", self.ad)
        for a, ad in (("en", "Genişlik (px)"), ("yuk", "Yükseklik (px)"), ("boy", "Yazı boyu (px)")):
            o = self.sayilar[a] = QSpinBox()
            o.setRange(10 if a != "boy" else 4, 30000 if a != "boy" else 1000)
            o.setValue(round(c[a]))
            o.setKeyboardTracking(False)
            f.addRow(ad, o)
        f.addRow("", self.renk_d)
        f.addRow("", self.baslik)
        f.addRow("", self.deger_)
        self.hucre = QTableWidget()
        self.hucre.setAccessibleName("Veri")
        self.hucre.horizontalHeader().setDefaultSectionSize(96)
        self.hucre.verticalHeader().setDefaultSectionSize(28)
        self.gorunus, self.durum = QLabel(alignment=Qt.AlignCenter), QLabel(wordWrap=True)
        self.gorunus.setMinimumSize(420, 300)
        self.durum.setMinimumHeight(40)
        d, sol, sag, g = QVBoxLayout(self), QVBoxLayout(), QVBoxLayout(), QGridLayout()
        s = QHBoxLayout()
        s.addLayout(sol, 1)
        s.addLayout(sag, 1)
        d.addLayout(s, 1)
        sol.addWidget(self.hucre, 1)
        for i, (ad, ipucu, is_) in enumerate((("Satır ekle", "Seçili satırın altına", lambda: self._ekle(True)), ("Satırı sil", "", lambda: self._cikar(True)),
                                              ("Listeden al...", "CSV dosyası", self._dosyadan), ("Sütun ekle", "Seçili sütunun sağına", lambda: self._ekle(False)),
                                              ("Sütunu sil", "", lambda: self._cikar(False)), ("Yapıştır", "Excel'den kopyaladığın hücreler (Ctrl+V)", self.yapistir))):
            b = QPushButton(ad, autoDefault=False, toolTip=ipucu)
            b.clicked.connect(lambda _, x=is_: x())
            g.addWidget(b, i // 3, i % 3)
        sol.addLayout(g)
        sag.addLayout(f)
        sag.addWidget(self.gorunus, 1)
        sag.addWidget(self.durum)
        k = QDialogButtonBox()
        self.tamam = k.addButton("Tamam", QDialogButtonBox.AcceptRole)
        k.addButton("Vazgeç", QDialogButtonBox.RejectRole)
        k.accepted.connect(self._bitir)
        k.rejected.connect(self.reject)
        d.addWidget(k)
        self.bekle = QTimer(self, singleShot=True, interval=150, timeout=self.goster)
        QShortcut(QKeySequence.Paste, self.hucre, self.yapistir, context=Qt.WidgetShortcut)
        self._doldur(c["veri"])
        self.hucre.itemChanged.connect(self._yazildi)
        self.tur.currentIndexChanged.connect(self._tur_degisti)
        self.ad.textChanged.connect(self.bekle.start)
        for o in self.sayilar.values():
            o.valueChanged.connect(self.bekle.start)
        for o in (self.baslik, self.deger_):
            o.toggled.connect(self.bekle.start)
        self._tur_degisti()
        self.goster()

    def _yazildi(self, *_):
        self.elle = True
        self.bekle.start()

    def _tur_degisti(self, *_):
        tablo = self.tur.currentData() == "tablo"
        self.sayilar["yuk"].setEnabled(not tablo)  # tablonun yüksekliği satırlarından gelir
        self.deger_.setEnabled(not tablo)
        if not self.elle and self.veri() in map(ornek, ORNEK):
            self._doldur(ornek("tablo" if tablo else ""))
        self.bekle.start()

    def _doldur(self, veri):
        n = max(1, min(max(map(len, veri), default=1), EN_COK[1]))
        self.hucre.blockSignals(True)
        self.hucre.setRowCount(max(1, min(len(veri), EN_COK[0])))
        self.hucre.setColumnCount(n)
        for i in range(self.hucre.rowCount()):
            for j in range(n):
                self.hucre.setItem(i, j, QTableWidgetItem(veri[i][j] if i < len(veri) and j < len(veri[i]) else ""))
        self.hucre.blockSignals(False)
        self.bekle.start()

    def veri(self):
        return [[(o.text() if (o := self.hucre.item(i, j)) else "") for j in range(self.hucre.columnCount())] for i in range(self.hucre.rowCount())]

    def _ekle(self, satir):
        v, n = self.veri(), (self.hucre.currentRow() if satir else self.hucre.currentColumn())
        n = len(v if satir else v[0]) if n < 0 else n + 1
        if len(v if satir else v[0]) >= EN_COK[not satir]:
            self.durum.setText(f"En çok {EN_COK[0]} satır, {EN_COK[1]} sütun olur.")
            return
        v = [*v[:n], [""] * len(v[0]), *v[n:]] if satir else [[*s[:n], "", *s[n:]] for s in v]
        self._doldur(v)
        self.hucre.setCurrentCell(n if satir else 0, 0 if satir else n)
        self._yazildi()

    def _cikar(self, satir):
        v, n = self.veri(), (self.hucre.currentRow() if satir else self.hucre.currentColumn())
        if n < 0 or len(v if satir else v[0]) < 2:
            self.durum.setText("Önce silinecek yeri seç." if n < 0 else "Son kalan silinmez.")
            return
        self._doldur([s for i, s in enumerate(v) if i != n] if satir else [[h for j, h in enumerate(s) if j != n] for s in v])
        self._yazildi()

    def yapistir(self):
        """Seçili hücreden başlayarak yazar, sığmıyorsa tablo büyür. Örnek duruyorsa yerine geçer."""
        y = panodan(QApplication.clipboard().text())
        if not y:
            self.durum.setText("Panoda yazı yok.")
            return
        if not self.elle and self.veri() in map(ornek, ORNEK) and len(y) > 1:
            self._doldur(y)
        else:
            v, i0, j0 = self.veri(), max(0, self.hucre.currentRow()), max(0, self.hucre.currentColumn())
            en = min(EN_COK[1], max(len(v[0]), j0 + max(map(len, y))))
            v = [[*s, *[""] * (en - len(s))] for s in v] + [[""] * en for _ in range(min(EN_COK[0], i0 + len(y)) - len(v))]
            for i, s in enumerate(y):
                for j, h in enumerate(s):
                    if i0 + i < len(v) and j0 + j < en:
                        v[i0 + i][j0 + j] = h.strip()
            self._doldur(v)
        self._yazildi()

    def _dosyadan(self):
        import liste
        yol, _ = QFileDialog.getOpenFileName(self, "Listeyi seç", "", "Liste (*.csv *.txt *.tsv)")
        if not yol:
            return
        try:
            v = liste.satirlar(yol)
        except (OSError, ValueError) as h:
            QMessageBox.warning(self, "Tablo ve grafik", str(h))
            return
        self._doldur(v)
        self._yazildi()
        if len(v) > EN_COK[0] or max(map(len, v)) > EN_COK[1]:
            QMessageBox.information(self, "Tablo ve grafik", f"Listenin ilk {EN_COK[0]} satırı ve {EN_COK[1]} sütunu alındı.")

    def _renk_sec(self):
        r = QColorDialog.getColor(QColor(self.renk), self, "Ana renk")
        if r.isValid():
            self.renk = r.name()
            self.renk_d.setIcon(tema.renk_simgesi(self.renk))
            self.bekle.start()

    def deger(self):
        return oku({"tur": self.tur.currentData(), "veri": self.veri(), "ad": self.ad.text().strip(), "baslik": self.baslik.isChecked(),
                    "deger": self.deger_.isChecked(), "renk": self.renk, **{a: o.value() for a, o in self.sayilar.items()}})

    def goster(self):
        self.bekle.stop()
        try:
            L = katmanlar(self.deger())
        except ValueError as h:
            self.tamam.setEnabled(False)
            self.gorunus.clear()
            self.durum.setText(str(h))
            return False
        self.tamam.setEnabled(True)
        w, h = L[0].boyut()
        self.durum.setText(f"{w:.0f} x {h:.0f} px")
        o, kutu = self.devicePixelRatioF(), self.gorunus.size()
        k = min((kutu.width() - 8) / w, (kutu.height() - 8) / h, 4) * o
        im = bos(max(1, round(w * k)), max(1, round(h * k)))
        katmanlari_ciz(im, L, QTransform().scale(k, k).translate(w / 2 - L[0].x, h / 2 - L[0].y), None, lambda _: k)
        p = QPixmap(im.size())
        p.fill(Qt.white)
        c = QPainter(p)
        c.drawImage(0, 0, im)
        c.end()
        p.setDevicePixelRatio(o)
        self.gorunus.setPixmap(p)
        return True

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.bekle.start()

    def _bitir(self):
        if self.goster():
            self.accept()
