# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""SVG dosyasını Tulpar'ın düzenlenebilen katmanlarına çevirir. Dosyanın dışına, ağa ya da başka dosyaya hiç bakmaz."""
import base64
import gzip
import io
import math
import re
import xml.etree.ElementTree as ET
from collections import namedtuple

import numpy as np
from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import QColor, QFontDatabase, QFontMetricsF, QImage, QPainter, QPainterPath, QPainterPathStroker, QTransform

from katman import BICIM, CSS_KARISIM, Katman, bos, maske_resmi, vektor_katmani, yoldan

EN_COK_BAYT, EN_COK_OGE, EN_COK_KATMAN, EN_BUYUK = 60_000_000, 20000, 600, 8000
SAYI = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"
BIRIM = {"": 1, "px": 1, "pt": 4 / 3, "pc": 16, "mm": 96 / 25.4, "cm": 96 / 2.54, "in": 96, "q": 96 / 101.6}
KARISIM_AD = {v: k for k, v in CSS_KARISIM.items()}
MIRAS = {"fill": "#000000", "stroke": "none", "stroke-width": "1", "fill-rule": "nonzero", "clip-rule": "nonzero", "fill-opacity": "1", "stroke-opacity": "1",
         "stroke-linecap": "butt", "stroke-linejoin": "miter", "stroke-dasharray": "none", "color": "#000000", "visibility": "visible", "font-family": "",
         "font-size": "16", "font-weight": "400", "font-style": "normal", "text-anchor": "start", "letter-spacing": "0", "marker-start": "none", "marker-end": "none"}
OZEL = ("opacity", "display", "clip-path", "mix-blend-mode", "filter", "mask", "stop-color", "stop-opacity")  # çocuğa geçmez
ADLAR = {"path": "Yol", "rect": "Dikdörtgen", "circle": "Daire", "ellipse": "Elips", "line": "Çizgi", "polyline": "Çizgi", "polygon": "Çokgen", "image": "Resim"}
GENEL_YAZI = {"serif": "Times New Roman", "sans-serif": "Segoe UI", "monospace": "Consolas", "cursive": "Segoe Script", "system-ui": "Segoe UI"}
KAP, KOSE = {"butt": "duz", "square": "kare"}, {"round": "yuvarlak", "bevel": "kesik"}

Ortam = namedtuple("Ortam", "s T opaklik karisim kirpma grup")  # s: miras kalan biçim, T: tuvale dönüşüm, kirpma: tuvaldeki yol


def _ad(e):
    return e.tag.rsplit("}", 1)[-1] if isinstance(e.tag, str) else ""


def _bag(e):
    return (e.get("href") or e.get("{http://www.w3.org/1999/xlink}href") or "").strip()


def _sayilar(s):
    return [float(x) for x in re.findall(SAYI, s or "")]


def boy(s, tam=0.0, yazi=16.0, yoksa=0.0):
    """"12mm", "50%", "1.5em" -> piksel."""
    m = re.fullmatch(rf"\s*({SAYI})\s*([a-zA-Z%]*)\s*", s or "")
    if not m:
        return yoksa
    x, b = float(m[1]), m[2].lower()
    x = x * tam / 100 if b == "%" else x * yazi if b in ("em", "rem") else x * yazi / 2 if b == "ex" else x * BIRIM.get(b, 1)
    return x if math.isfinite(x) and abs(x) < 1e7 else yoksa


def renk(s, simdiki="#000000"):
    """CSS rengi -> ("#rrggbb", saydamlık) ya da None."""
    s = (s or "").strip().lower()
    if s in ("none", "transparent", ""):
        return None
    if s == "currentcolor":
        return renk(simdiki) if simdiki != "currentcolor" else ("#000000", 1.0)
    m = re.fullmatch(r"(rgb|hsl)a?\((.*)\)", s)
    if m:
        p = re.findall(rf"({SAYI})(%|deg)?", m[2])
        if len(p) < 3:
            return "#000000", 1.0
        a = float(p[3][0]) / (100 if p[3][1] == "%" else 1) if len(p) > 3 else 1.0
        d = [float(x) for x, _ in p[:3]]
        if m[1] == "rgb":
            q = QColor(*(int(min(max(x * (2.55 if b == "%" else 1), 0), 255) + 0.5) for x, (_, b) in zip(d, p)))
        else:
            q = QColor.fromHslF(d[0] % 360 / 360, min(max(d[1] / 100, 0), 1), min(max(d[2] / 100, 0), 1))
        return q.name(), min(max(a, 0.0), 1.0)
    if re.fullmatch(r"#[0-9a-f]{8}|#[0-9a-f]{4}", s):  # Qt sekizli rengi saydamlık önde okur
        h = s[1:] if len(s) == 9 else "".join(c * 2 for c in s[1:])
        return "#" + h[:6], int(h[6:], 16) / 255
    q = QColor(s)
    return (q.name(), 1.0) if q.isValid() else ("#000000", 1.0)


def donusum(s):
    T = QTransform()
    for ad, ic in re.findall(r"(\w+)\s*\(([^)]*)\)", s or ""):
        n, t = _sayilar(ic), QTransform()
        if ad == "matrix" and len(n) == 6:
            t = QTransform(*n)
        elif ad == "translate" and n:
            t.translate(n[0], n[1] if len(n) > 1 else 0)
        elif ad == "scale" and n:
            t.scale(n[0], n[1] if len(n) > 1 else n[0])
        elif ad == "rotate" and n:
            x, y = n[1:3] if len(n) > 2 else (0, 0)
            t.translate(x, y).rotate(n[0]).translate(-x, -y)
        elif ad == "skewX" and n:
            t = QTransform(1, 0, math.tan(math.radians(n[0])), 1, 0, 0)
        elif ad == "skewY" and n:
            t = QTransform(1, math.tan(math.radians(n[0])), 0, 1, 0, 0)
        T = t * T
    return T


def _yay(yol, rx, ry, egik, buyuk, supur, x, y):
    """SVG'nin A komutu: uçları verilen elips yayı, eğri parçalarıyla."""
    p = yol.currentPosition()
    x0, y0, rx, ry, a = p.x(), p.y(), abs(rx), abs(ry), math.radians(egik)
    if not rx or not ry or (x0, y0) == (x, y):
        yol.lineTo(x, y)
        return
    c, s = math.cos(a), math.sin(a)
    u, v = (c * (x0 - x) + s * (y0 - y)) / 2, (-s * (x0 - x) + c * (y0 - y)) / 2
    b = math.sqrt(u * u / rx / rx + v * v / ry / ry)
    if b > 1:
        rx, ry = rx * b, ry * b
    payda = rx * rx * v * v + ry * ry * u * u
    k = math.sqrt(max(0, rx * rx * ry * ry / payda - 1)) * (-1 if bool(buyuk) == bool(supur) else 1)
    mx, my = k * rx * v / ry, -k * ry * u / rx
    ox, oy = c * mx - s * my + (x0 + x) / 2, s * mx + c * my + (y0 + y) / 2
    t0 = math.atan2((v - my) / ry, (u - mx) / rx)
    dt = math.atan2((-v - my) / ry, (-u - mx) / rx) - t0
    dt += 2 * math.pi if supur and dt < 0 else -2 * math.pi if not supur and dt > 0 else 0
    n = max(1, math.ceil(abs(dt) / (math.pi / 2) - 1e-9))
    h = dt / n
    kol = 4 / 3 * math.tan(h / 4)

    def yer(e, f):
        return ox + c * rx * e - s * ry * f, oy + s * rx * e + c * ry * f
    for i in range(n):
        t, z = t0 + i * h, t0 + (i + 1) * h
        son = (x, y) if i == n - 1 else yer(math.cos(z), math.sin(z))
        yol.cubicTo(*yer(math.cos(t) - kol * math.sin(t), math.sin(t) + kol * math.cos(t)), *yer(math.cos(z) + kol * math.sin(z), math.sin(z) - kol * math.cos(z)), *son)


KOMUT = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "S": 4, "Q": 4, "T": 2, "A": 7, "Z": 0}


def yol_oku(d):
    """path'in d alanı. Bozuk yerde durur, oraya kadar okunanı verir."""
    yol, i, k, onceki, kol = QPainterPath(), 0, "", "", None
    d = d or ""
    ara, sayi, bayrak = re.compile(r"[\s,]*"), re.compile(SAYI), re.compile(r"[01]")
    while True:
        i = ara.match(d, i).end()
        if i >= len(d):
            break
        if d[i].isalpha():
            k = d[i]
            i += 1
            if k.upper() not in KOMUT:
                break
        elif not k or k in "Zz":
            break
        B, n = k.upper(), []
        for j in range(KOMUT[B]):
            i = ara.match(d, i).end()
            m = (bayrak if B == "A" and j in (3, 4) else sayi).match(d, i)  # yayın bayrakları bitişik yazılabilir: a1 1 0 01.5 2
            if not m:
                return yol
            n.append(float(m[0]))
            i = m.end()
        if any(not math.isfinite(x) or abs(x) > 1e7 for x in n):
            return yol
        p = yol.currentPosition()
        x0, y0 = (p.x(), p.y()) if k.islower() else (0, 0)
        if B == "M":
            yol.moveTo(x0 + n[0], y0 + n[1])
            k = "l" if k == "m" else "L"
        elif not yol.elementCount():
            return yol
        elif B == "L":
            yol.lineTo(x0 + n[0], y0 + n[1])
        elif B == "H":
            yol.lineTo(x0 + n[0], p.y())
        elif B == "V":
            yol.lineTo(p.x(), y0 + n[0])
        elif B == "A":
            _yay(yol, *n[:5], x0 + n[5], y0 + n[6])
        elif B == "Z":
            yol.closeSubpath()
        else:
            q = [QPointF(x0 + a, y0 + b) for a, b in zip(n[::2], n[1::2])]
            if B in "ST":  # önceki eğrinin kolunun aynası
                q.insert(0, p * 2 - kol if kol is not None and onceki in ("CS" if B == "S" else "QT") else p)
            kol = q[-2]
            yol.cubicTo(*q) if B in "CS" else yol.cubicTo(p + (q[0] - p) * (2 / 3), q[1] + (q[0] - q[1]) * (2 / 3), q[1])
        onceki = B
    return yol


def _kural_ayni(yol):
    """İki doldurma kuralı bu yolda aynı sonucu mu verir? Küçük resimde bakılır."""
    r = yol.boundingRect()
    if r.isEmpty():
        return True
    o, a = 160 / max(r.width(), r.height()), []
    for kural in (Qt.WindingFill, Qt.OddEvenFill):
        im = bos(162, 162)
        c = QPainter(im)
        c.translate(1, 1)
        c.scale(o, o)
        c.translate(-r.topLeft())
        y = QPainterPath(yol)
        y.setFillRule(kural)
        c.fillPath(y, Qt.black)
        c.end()
        a.append(im)
    return a[0] == a[1]


class _Okuyucu:
    def __init__(self, kok):
        self.kok, self.katmanlar, self.uyari, self.sayi, self.grup, self.boylar = kok, [], [], 0, 0, (100.0, 100.0)
        self.idler = {}
        for e in kok.iter():
            if e.get("id"):
                self.idler.setdefault(e.get("id"), e)
        self.kurallar = self._css("\n".join(e.text or "" for e in kok.iter() if _ad(e) == "style"))
        self.aileler = {x.lower(): x for x in QFontDatabase().families()}

    def uyar(self, m):
        if m not in self.uyari:
            self.uyari.append(m)

    # --- biçim ---

    @staticmethod
    def _alanlar(s):
        d = {}
        for p in re.sub(r"/\*.*?\*/", "", s or "", flags=re.S).split(";"):
            a, iki, v = p.partition(":")
            if iki:
                d[a.strip().lower()] = re.sub(r"\s*!important\s*$", "", v.strip())
        return d

    def _css(self, s):
        """Basit seçiciler: etiket, .sınıf, #ad ve birleşimleri. Sonuç: (ağırlık, etiket, id, sınıflar, alanlar)."""
        s = re.sub(r"/\*.*?\*/|<!--|-->", "", s, flags=re.S)
        s = re.sub(r"@[\w-]+[^{;]*(?:;|\{(?:[^{}]|\{[^{}]*\})*\})", "", s)
        L = []
        for secici, ic in re.findall(r"([^{}]+)\{([^{}]*)\}", s):
            for t in secici.split(","):
                m = re.fullmatch(r"(\*|[\w-]+)?((?:[.#][\w-]+)*)", t.strip())
                if m and t.strip():
                    idler, sinif = re.findall(r"#([\w-]+)", m[2]), re.findall(r"\.([\w-]+)", m[2])
                    L.append(((len(idler), len(sinif), bool(m[1])), m[1] if m[1] != "*" else None, idler, sinif, self._alanlar(ic)))
        return sorted(L, key=lambda x: x[0])

    def bicim(self, e, ust):
        """(miras kalanlar, yalnız bu öğenin olanlar)"""
        d = {a: v for a, v in e.attrib.items() if a in MIRAS or a in OZEL}
        siniflar = (e.get("class") or "").split()
        for _, etiket, idler, sinif, alan in self.kurallar:
            if (not etiket or etiket == _ad(e)) and all(x == e.get("id") for x in idler) and all(x in siniflar for x in sinif):
                d.update(alan)
        d.update(self._alanlar(e.get("style")))
        s = dict(ust)
        for a in MIRAS:
            if d.get(a, "inherit") != "inherit":
                s[a] = d[a]
        s["font-size"] = str(boy(s["font-size"], float(ust["font-size"]), float(ust["font-size"]), float(ust["font-size"]))) if s["font-size"] != ust["font-size"] else ust["font-size"]
        return s, {a: d.get(a) for a in OZEL}

    @staticmethod
    def oran(v, yoksa=1.0):
        x = boy(v, 1.0, yoksa=yoksa)
        return min(max(x, 0.0), 1.0)

    # --- gezinme ---

    def gez(self, e, o, derin=0):
        ad = _ad(e)
        self.sayi += 1
        if self.sayi > EN_COK_OGE or derin > 60:
            raise ValueError("SVG çok kalabalık ya da iç içe; açılamadı.")
        if ad in ("defs", "symbol", "clipPath", "mask", "marker", "pattern", "linearGradient", "radialGradient", "filter", "style", "title", "desc", "metadata", "script", "") and not (ad == "symbol" and o.grup == -1):
            return
        s, z = self.bicim(e, o.s)
        if z["display"] == "none":
            return
        if z["filter"] not in (None, "none"):
            self.uyar("bulanıklık ve gölge gibi süzgeçler")
        if z["mask"] not in (None, "none"):
            self.uyar("maskeler")
        T = donusum(e.get("transform")) * o.T
        kirpma = o.kirpma
        if z["clip-path"] not in (None, "none"):
            yeni = self.kirpma_oku(z["clip-path"], T, s)
            if yeni is not None:
                kirpma = yeni if kirpma is None else kirpma.intersected(yeni)
        o = Ortam(s, T, o.opaklik * self.oran(z["opacity"]), KARISIM_AD.get(z["mix-blend-mode"], o.karisim), kirpma, o.grup)
        if ad in ("svg", "g", "a", "switch", "symbol"):
            if ad in ("svg", "symbol") and e is not self.kok:
                x, y = boy(e.get("x"), self.boylar[0]), boy(e.get("y"), self.boylar[1])
                o = o._replace(T=self.pencere(e, boy(e.get("width"), self.boylar[0], yoksa=0), boy(e.get("height"), self.boylar[1], yoksa=0), x, y) * T, grup=max(o.grup, 0))
            cocuk = list(e)
            if ad == "switch":
                cocuk = [c for c in cocuk if _ad(c) and _ad(c) != "foreignObject"][:1]
            for c in cocuk:
                self.gez(c, o, derin + 1)
        elif ad == "use":
            hedef = self.idler.get(_bag(e)[1:]) if _bag(e).startswith("#") else None
            if hedef is None:
                self.uyar("dosyanın dışındaki parçalar")
                return
            t = QTransform.fromTranslate(boy(e.get("x"), self.boylar[0]), boy(e.get("y"), self.boylar[1])) * T
            if _ad(hedef) == "symbol" and hedef.get("viewBox"):
                hedef = ET.Element(hedef.tag, {"width": "100%", "height": "100%", **hedef.attrib, **{a: e.get(a) for a in ("width", "height") if e.get(a)}})
                hedef.extend(list(self.idler[_bag(e)[1:]]))
            self.gez(hedef, o._replace(T=t, grup=-1 if _ad(hedef) == "symbol" else o.grup), derin + 1)
        elif ad == "text":
            if s["visibility"] == "visible":
                self.yazi(e, o)
        elif ad == "image":
            if s["visibility"] == "visible":
                self.resim(e, o)
        elif ad in ADLAR:
            if s["visibility"] == "visible":
                yol = self.sekil(e, s)
                if yol is not None and yol.elementCount() > 1:
                    self.ciz(self.adi(e, ADLAR[ad]), yol, o, z)
        elif ad == "foreignObject":
            self.uyar("içine gömülü HTML yazıları")

    @staticmethod
    def adi(e, yoksa):
        baslik = next(((c.text or "").strip() for c in e if _ad(c) == "title"), "")
        return (e.get("{http://www.inkscape.org/namespaces/inkscape}label") or baslik or e.get("id") or yoksa)[:40]

    def pencere(self, e, w, h, x=0.0, y=0.0):
        """viewBox'ın w x h'lik yere oturması."""
        T, v = QTransform.fromTranslate(x, y), _sayilar(e.get("viewBox"))
        if len(v) == 4 and v[2] > 0 and v[3] > 0 and w > 0 and h > 0:
            hiza = e.get("preserveAspectRatio") or ""
            ox, oy = w / v[2], h / v[3]
            if "none" not in hiza:
                o = max(ox, oy) if "slice" in hiza else min(ox, oy)
                kx, ky = (0 if a + "Min" in hiza else 1 if a + "Max" in hiza else 0.5 for a in "xY")
                T.translate((w - v[2] * o) * kx, (h - v[3] * o) * ky)
                ox = oy = o
            T.scale(ox, oy)
            T.translate(-v[0], -v[1])
        return T

    # --- şekiller ---

    def sekil(self, e, s):
        """Öğenin kendi koordinatındaki yolu."""
        ad, yol, (W, H), f = _ad(e), QPainterPath(), self.boylar, float(s["font-size"])
        kosegen = math.hypot(W, H) / math.sqrt(2)

        def al(a, tam, yoksa=0.0):
            return boy(e.get(a), tam, f, yoksa)
        if ad == "path":
            return yol_oku(e.get("d"))
        if ad == "rect":
            w, h = al("width", W), al("height", H)
            if w <= 0 or h <= 0:
                return None
            rx, ry = al("rx", W, -1), al("ry", H, -1)
            rx, ry = (max(ry, 0) if rx < 0 else rx), (max(rx, 0) if ry < 0 else ry)
            yol.addRoundedRect(QRectF(al("x", W), al("y", H), w, h), min(rx, w / 2), min(ry, h / 2)) if rx and ry else yol.addRect(QRectF(al("x", W), al("y", H), w, h))
        elif ad in ("circle", "ellipse"):
            rx, ry = (al("r", kosegen),) * 2 if ad == "circle" else (al("rx", W), al("ry", H))
            if rx <= 0 or ry <= 0:
                return None
            yol.addEllipse(QPointF(al("cx", W), al("cy", H)), rx, ry)
        elif ad == "line":
            yol.moveTo(al("x1", W), al("y1", H))
            yol.lineTo(al("x2", W), al("y2", H))
        else:
            n = _sayilar(e.get("points"))
            for i, (x, y) in enumerate(zip(n[::2], n[1::2])):
                yol.lineTo(x, y) if i else yol.moveTo(x, y)
            if ad == "polygon" and len(n) > 3:
                yol.closeSubpath()
        return yol

    def kirpma_oku(self, deger, T, s):
        m = re.match(r"url\(\s*['\"]?#([^'\")]+)", deger)
        e = self.idler.get(m[1]) if m else None
        if e is None or _ad(e) != "clipPath":
            self.uyar("bazı kırpmalar")
            return None
        if e.get("clipPathUnits") == "objectBoundingBox":
            self.uyar("bazı kırpmalar")
            return None
        sonuc, T = QPainterPath(), donusum(e.get("transform")) * T
        for c in e:
            t = donusum(c.get("transform")) * T
            if _ad(c) == "use":
                t = QTransform.fromTranslate(boy(c.get("x")), boy(c.get("y"))) * t
                c = self.idler.get(_bag(c)[1:])
                if c is None:
                    continue
                t = donusum(c.get("transform")) * t
            if _ad(c) in ADLAR and _ad(c) != "image":
                bicim, _ = self.bicim(c, s)
                y = self.sekil(c, bicim)
                if y is not None:
                    y.setFillRule(Qt.OddEvenFill if bicim["clip-rule"] == "evenodd" else Qt.WindingFill)
                    sonuc = sonuc.united(t.map(y)) if not sonuc.isEmpty() else t.map(y)
            elif _ad(c) == "text":
                self.uyar("bazı kırpmalar")
        return sonuc

    def boya(self, deger, saydam, s, yol, T):
        """fill ya da stroke -> (renk, saydamlık, geçiş) ya da None."""
        saydam = self.oran(saydam)
        m = re.match(r"url\(\s*['\"]?#([^'\")]+)['\"]?\s*\)\s*(.*)", deger.strip())
        if not m:
            r = renk(deger, s["color"])
            return r and (r[0], r[1] * saydam, None)
        e = self.idler.get(m[1])
        if e is not None and _ad(e) in ("linearGradient", "radialGradient"):
            g = self.gecis(e, yol, T)
            return g and (g[0], g[1] * saydam, g[2])
        self.uyar("desen dolguları")
        r = renk(m[2], s["color"]) if m[2] else ("#888888", 1.0)
        return r and (r[0], r[1] * saydam, None)

    def gecis(self, e, yol, T):
        """Renk geçişi. Tayf'ın geçişi iki renklidir ve şekli boydan boya geçer: uçlardaki renk, geçişin orada verdiği renktir."""
        alan, duraklar, x, gorulen = {}, None, e, set()
        while x is not None and id(x) not in gorulen:
            gorulen.add(id(x))
            for a, v in x.attrib.items():
                alan.setdefault(a, v)
            duraklar = duraklar or [c for c in x if _ad(c) == "stop"]
            x = self.idler.get(_bag(x)[1:]) if _bag(x) else None
        L = []
        for c in duraklar or []:
            s, z = self.bicim(c, MIRAS)
            r = renk(z["stop-color"] or "#000000", s["color"]) or ("#000000", 0.0)
            L.append((max(self.oran(c.get("offset"), 0.0), L[-1][0] if L else 0.0), QColor(r[0]), r[1] * self.oran(z["stop-opacity"])))
        if not L:
            return None
        saydam = max(a for *_, a in L)
        if saydam - min(a for *_, a in L) > 0.02:
            self.uyar("saydama dönen renk geçişleri")
            L = [d for d in L if d[2] > 0] or L
        if len(L) == 1 or len({c.name() for _, c, _ in L}) == 1:
            return L[-1][1].name(), saydam, None
        if len({c.name() for _, c, _ in L}) > 2:
            self.uyar("üç ve daha çok renkli geçişler (iki renge iner)")

        def rengi(t):
            for (a, x, _), (b, y, _) in zip(L, L[1:]):
                if t <= b:
                    t = min(max((t - a) / (b - a), 0), 1) if b > a else 1
                    return QColor(*(round(p + (q - p) * t) for p, q in zip(x.getRgb()[:3], y.getRgb()[:3]))).name() if t < 1 else y.name()
            return L[-1][1].name()
        daire, kutuya = _ad(e) == "radialGradient", alan.get("gradientUnits") != "userSpaceOnUse"
        r, (W, H) = yol.boundingRect(), (1, 1) if kutuya else self.boylar
        G = donusum(alan.get("gradientTransform"))
        if kutuya:
            G = G * QTransform(max(r.width(), 1e-6), 0, 0, max(r.height(), 1e-6), r.x(), r.y())
        G = G * T
        k = T.map(yol).boundingRect()
        if daire:
            yari = boy(alan.get("r"), math.hypot(W, H) / math.sqrt(2), yoksa=0.5 * W)
            m, u = QPointF(boy(alan.get("cx"), W, yoksa=0.5 * W), boy(alan.get("cy"), H, yoksa=0.5 * H)), max(k.width(), k.height()) / 2
            buyuk = max(yari * math.sqrt(abs(G.determinant())), 1e-6)
            fark = G.map(m) - k.center()
            if math.hypot(fark.x(), fark.y()) > 0.15 * u:
                self.uyar("ortası kaymış dairesel geçişler")
            return rengi(0), saydam, {"renk": rengi(u / buyuk), "aci": 90, "daire": True}
        a = QPointF(boy(alan.get("x1"), W), boy(alan.get("y1"), H))
        b = QPointF(boy(alan.get("x2"), W, yoksa=W), boy(alan.get("y2"), H))
        ters, olur = G.inverted()
        dx, dy = b.x() - a.x(), b.y() - a.y()
        uz = dx * dx + dy * dy
        if not olur or not uz:
            return L[-1][1].name(), saydam, None
        # eğilmiş geçişte de renk çizgilerine dik yön doğru kalsın diye t'nin tuvaldeki artış yönü alınır
        o = ters.map(QPointF(0, 0))
        ex, ey = ters.map(QPointF(1, 0)) - o, ters.map(QPointF(0, 1)) - o
        gx, gy = (ex.x() * dx + ex.y() * dy) / uz, (ey.x() * dx + ey.y() * dy) / uz
        n = math.hypot(gx, gy) or 1e-9
        yon = QPointF(gx / n, gy / n)
        yari = (abs(k.width() * yon.x()) + abs(k.height() * yon.y())) / 2
        t = [QPointF.dotProduct(ters.map(k.center() + yon * i) - a, b - a) / uz for i in (-yari, yari)]
        return rengi(t[0]), saydam, {"renk": rengi(t[1]), "aci": round(math.degrees(math.atan2(yon.y(), yon.x())) % 360, 3), "daire": False}

    def ekle(self, k, o, saydam=1.0):
        k.opaklik, k.karisim, k.grup = min(max(o.opaklik * saydam, 0.0), 1.0), o.karisim, max(o.grup, 0)
        self.katmanlar.append(k)

    def ciz(self, ad, yol, o, z=None):
        s, T = o.s, o.T
        olcek = math.sqrt(abs(T.determinant()))
        if not olcek:
            return
        dolgu, cizgi = self.boya(s["fill"], s["fill-opacity"], s, yol, T), self.boya(s["stroke"], s["stroke-opacity"], s, yol, T)
        kalin = boy(s["stroke-width"], math.hypot(*self.boylar) / math.sqrt(2), float(s["font-size"]), 1.0) * olcek
        if kalin <= 0:
            cizgi = None
        if cizgi and cizgi[2]:
            self.uyar("çizgideki renk geçişleri (tek renge iner)")
        dolgu, cizgi = dolgu if dolgu and dolgu[1] > 0 else None, cizgi if cizgi and cizgi[1] > 0 else None
        tuval, ek = T.map(yol), {}
        if cizgi:
            kalin = min(max(kalin, 0.01), 5000)
            if s["stroke-linecap"] in KAP:
                ek["kap"] = KAP[s["stroke-linecap"]]
            if s["stroke-linejoin"] in KOSE:
                ek["kose"] = KOSE[s["stroke-linejoin"]]
            kesik = [max(x, 0) * olcek / kalin for x in _sayilar(s["stroke-dasharray"])][:8]
            if sum(kesik) > 0.05:
                ek["kesik"] = kesik * (1 + len(kesik) % 2)
            uc = ["ok" if s[a].startswith("url(") else "" for a in ("marker-start", "marker-end")]
            if any(uc):
                ek["uc"] = uc
        if o.kirpma is not None and not self._icinde(tuval, kalin if cizgi else 0, o.kirpma):
            self._kirpik(ad, tuval, dolgu, cizgi, kalin, ek, o)
            return
        ayri = dolgu and cizgi and abs(dolgu[1] - cizgi[1]) > 0.004
        ici = tuval
        if dolgu and s["fill-rule"] != "evenodd" and not _kural_ayni(tuval):
            ici = QPainterPath(tuval)
            ici.setFillRule(Qt.WindingFill)
            ici, ayri = ici.simplified(), bool(cizgi)
        if dolgu:
            self._vektor(ad, ici, dolgu, None if ayri else cizgi, kalin, {} if ayri else ek, o)
        if cizgi and (ayri or not dolgu):
            self._vektor(ad, tuval, None, cizgi, kalin, ek, o)

    def _vektor(self, ad, yol, dolgu, cizgi, kalin, ek, o):
        yollar = yoldan(yol)
        if not yollar:
            return
        k = vektor_katmani(ad, yollar, dolgu and dolgu[0], cizgi and cizgi[0], kalin if cizgi else 1)
        k.vektor.update(ek if cizgi else {})
        if dolgu and dolgu[2]:
            k.vektor["gecis"] = dolgu[2]
        if "uc" in ek:
            k.oturt()
        self.ekle(k, o, (dolgu or cizgi)[1])

    @staticmethod
    def _icinde(yol, kalin, kirpma):
        r = yol.boundingRect().adjusted(-kalin / 2, -kalin / 2, kalin / 2, kalin / 2)
        return kirpma.contains(r.adjusted(0.01, 0.01, -0.01, -0.01))

    def _kirpik(self, ad, yol, dolgu, cizgi, kalin, ek, o):
        """Kırpılan şekil kesilmiş yola döner; çizgisi de dolu yol olur."""
        if dolgu:
            y = QPainterPath(yol)
            y.setFillRule(Qt.OddEvenFill if o.s["fill-rule"] == "evenodd" else Qt.WindingFill)
            y = y.intersected(o.kirpma)
            if not y.isEmpty():
                self._vektor(ad, y, dolgu, None, 1, {}, o)
        if cizgi:
            c = QPainterPathStroker()
            c.setWidth(kalin)
            c.setCapStyle({"duz": Qt.FlatCap, "kare": Qt.SquareCap}.get(ek.get("kap"), Qt.RoundCap))
            c.setJoinStyle({"yuvarlak": Qt.RoundJoin, "kesik": Qt.BevelJoin}.get(ek.get("kose"), Qt.MiterJoin))
            if ek.get("kesik"):
                c.setDashPattern(ek["kesik"])
            y = c.createStroke(yol).intersected(o.kirpma)
            if not y.isEmpty():
                self._vektor(ad, y, (cizgi[0], cizgi[1], None), None, 1, {}, o)

    # --- resim ve yazı ---

    def resim(self, e, o):
        m = re.match(r"data:image/[\w.+-]+;base64,(.*)", _bag(e), re.S)
        if not m:
            self.uyar("dosyanın dışındaki resimler")
            return
        im = QImage()
        try:
            im.loadFromData(base64.b64decode(re.sub(r"\s+", "", m[1])))
        except ValueError:
            pass
        if im.isNull():
            self.uyar("okunamayan resimler")
            return
        im = im.convertToFormat(BICIM)
        w, h = boy(e.get("width"), self.boylar[0], yoksa=im.width()), boy(e.get("height"), self.boylar[1], yoksa=im.height())
        if w <= 0 or h <= 0:
            return
        ox, oy = w / im.width(), h / im.height()
        x, y = boy(e.get("x"), self.boylar[0]), boy(e.get("y"), self.boylar[1])
        if "none" not in (e.get("preserveAspectRatio") or ""):
            n = min(ox, oy)
            x, y, ox, oy = x + (w - im.width() * n) / 2, y + (h - im.height() * n) / 2, n, n
        T = QTransform(ox, 0, 0, oy, x, y) * o.T
        a, b = math.hypot(T.m11(), T.m12()), math.hypot(T.m21(), T.m22())
        if not a or not b:
            return
        orta = T.map(QPointF(im.width() / 2, im.height() / 2))
        if abs(a - b) > 0.002 * a or abs(T.m11() * T.m21() + T.m12() * T.m22()) > 0.002 * a * b or T.determinant() < 0:
            n = max(a, b)  # yamuk, basık ya da aynalı: piksele işlenir
            im = im.transformed(QTransform(T.m11() / n, T.m12() / n, T.m21() / n, T.m22() / n, 0, 0), Qt.SmoothTransformation).convertToFormat(BICIM)
            olcek, aci = n, 0.0
        else:
            olcek, aci = a, math.degrees(math.atan2(T.m12(), T.m11()))
        k = Katman(self.adi(e, "Resim"), orta.x(), orta.y(), im)
        k.olcek, k.aci = olcek, aci
        if o.kirpma is not None and not o.kirpma.contains(k.matris().mapRect(QRectF(im.rect())).adjusted(0.5, 0.5, -0.5, -0.5)):
            q = bos(im.width(), im.height())
            c = QPainter(q)
            c.setRenderHint(QPainter.Antialiasing)
            c.setTransform(k.matris().inverted()[0])
            c.fillPath(o.kirpma, Qt.black)
            c.end()
            k.maske = maske_resmi(np.frombuffer(q.constBits().asarray(q.sizeInBytes()), np.uint8).reshape(q.height(), -1, 4)[:, :, 3].copy())
        self.ekle(k, o)

    def _parcalar(self, e, s, sonuc, kok=True):
        """Yazının aynı biçimli parçaları: [metin, biçim, {x, y, dx, dy}]."""
        if not kok:
            s, z = self.bicim(e, s)
            if z["display"] == "none":
                return
        f, yer = float(s["font-size"]), {}
        for a, tam in (("x", self.boylar[0]), ("y", self.boylar[1]), ("dx", self.boylar[0]), ("dy", self.boylar[1])):
            n = (e.get(a) or "").replace(",", " ").split()
            if n:
                yer[a] = boy(n[0], tam, f)
                if len(n) > 1:
                    self.uyar("harf harf yerleştirilmiş yazılar")
        sonuc.append([e.text or "", s, yer])
        for c in e:
            if _ad(c) in ("tspan", "a"):
                self._parcalar(c, s, sonuc, False)
            elif _ad(c) == "textPath":
                self.uyar("eğri boyunca yazılar (düz yazılır)")
                self._parcalar(c, s, sonuc, False)
            sonuc.append([c.tail or "", s, {}])

    def _aile(self, s):
        for a in s["font-family"].split(","):
            a = a.strip().strip("'\"")
            if a.lower() in self.aileler:
                return self.aileler[a.lower()]
            if a.lower() in GENEL_YAZI:
                return GENEL_YAZI[a.lower()]
        ilk = s["font-family"].split(",")[0].strip().strip("'\"")
        if ilk:
            self.uyar(f"“{ilk[:40]}” yazı tipi (bu bilgisayarda yok)")
        return "Segoe UI"

    def yazi(self, e, o):
        L, x, y = [], 0.0, 0.0
        self._parcalar(e, o.s, L)
        a, b = math.hypot(o.T.m11(), o.T.m12()), math.hypot(o.T.m21(), o.T.m22())
        if not a or not b:
            return
        yamuk = abs(a - b) > 0.01 * a or o.T.determinant() < 0 or abs(o.T.m11() * o.T.m21() + o.T.m12() * o.T.m22()) > 0.01 * a * b
        olcek, aci, satirlar, bosluk = a, math.degrees(math.atan2(o.T.m12(), o.T.m11())), [], True
        for metin, s, yer in L:
            metin = re.sub(r"\s+", " ", metin)
            if bosluk or "x" in yer or "y" in yer:
                metin = metin.lstrip()
            if "x" in yer or "y" in yer or not satirlar:  # yeni yer: satır yeniden hizalanır
                satirlar.append([yer.get("x", None), yer.get("y", None), []])
            if metin or "dx" in yer or "dy" in yer:
                satirlar[-1][2].append((metin, s, yer.get("dx", 0.0), yer.get("dy", 0.0)))
                bosluk = metin.endswith(" ") if metin else bosluk
        for x_, y_, parcalar in satirlar:
            x, y = x if x_ is None else x_, y if y_ is None else y_
            while parcalar and not parcalar[-1][0].strip():
                parcalar.pop()
            dizi = []
            for i, (metin, s, dx, dy) in enumerate(parcalar):
                f = max(float(s["font-size"]), 0.01)
                px = min(max(1, round(f * olcek)), 5000)
                yz = {"metin": metin.rstrip() if i == len(parcalar) - 1 else metin, "font": self._aile(s), "boy": px, "renk": "#000000",
                      "kalin": s["font-weight"] in ("bold", "bolder") or (_sayilar(s["font-weight"]) or [400])[0] >= 600, "italik": s["font-style"] in ("italic", "oblique")}
                harf = boy(s["letter-spacing"], f, f) / f * 100
                if abs(harf) > 0.05:
                    yz["harf"] = harf
                k = Katman(metin.strip()[:24] or "Yazı", 0, 0, yazi=yz)
                k.olcek, k.aci = f * olcek / px, aci
                en = QFontMetricsF(k._font()).horizontalAdvance(yz["metin"]) * f / px
                dizi.append((k, s, dx, dy, en))
            toplam = sum(dx + en for _, _, dx, _, en in dizi)
            if dizi:
                x -= {"middle": toplam / 2, "end": toplam}.get(dizi[0][1]["text-anchor"], 0)
            for k, s, dx, dy, en in dizi:
                x, y = x + dx, y + dy
                self._yazi_koy(k, s, x, y, o, yamuk)
                x += en

    def _yazi_koy(self, k, s, x, y, o, yamuk):
        yz = k.yazi
        if not yz["metin"].strip():
            return
        yol = k._yazi_yolu()
        dolgu, cizgi = self.boya(s["fill"], s["fill-opacity"], s, yol, o.T), self.boya(s["stroke"], s["stroke-opacity"], s, yol, o.T)
        if yamuk or o.kirpma is not None or not dolgu or dolgu[2]:  # yazı katmanı bunları gösteremez: harfler yola döner
            f = max(float(s["font-size"]), 0.01) / yz["boy"]
            olcu, duz = QFontMetricsF(k._font()), QPainterPath()
            duz.addText(0, 0, k._font(), yz["metin"])
            if olcu.horizontalAdvance(yz["metin"]):
                self.ciz(k.ad, QTransform(f, 0, 0, f, x, y).map(duz), o._replace(s=s))
            return
        if cizgi:
            yz["kenar"], yz["kenar_renk"] = boy(s["stroke-width"], 0, 16, 1.0) / 2 / max(float(s["font-size"]), 0.01) * yz["boy"], cizgi[0]
        yz["renk"] = dolgu[0]
        olcu, pay = QFontMetricsF(k._font()), k._pay()
        yerel = QPointF(k.boyut()[0] / 2 - olcu.horizontalAdvance(yz["metin"]) / 2, pay + olcu.ascent())
        fark = o.T.map(QPointF(x, y)) - k.matris().map(yerel)
        k.x, k.y = fark.x(), fark.y()
        self.ekle(k, o, dolgu[1])

    # --- bütün ---

    def oku(self):
        kok = self.kok
        v = _sayilar(kok.get("viewBox"))
        v = v if len(v) == 4 and v[2] > 0 and v[3] > 0 else None
        w, h = boy(kok.get("width"), v[2] if v else 0), boy(kok.get("height"), v[3] if v else 0)
        if w <= 0 and h <= 0:
            w, h = v[2:] if v else (300.0, 150.0)
        elif w <= 0 or h <= 0:
            oran = v[2] / v[3] if v else 1
            w, h = (h * oran, h) if w <= 0 else (w, w / oran)
        self.boylar = tuple(v[2:]) if v else (w, h)
        n = EN_BUYUK / max(w, h) if max(w, h) > EN_BUYUK else max(1, 1000 // max(w, h)) if max(w, h) < 200 else 1  # simge boyundaki çizim büyütülür
        w, h = w * n, h * n
        W, H = max(1, math.ceil(w - 0.01)), max(1, math.ceil(h - 0.01))
        s, _ = self.bicim(kok, MIRAS)
        o = Ortam(s, self.pencere(kok, w, h) if v else QTransform.fromScale(n, n), 1.0, "Normal", None, 0)
        govde = kok
        while True:  # bütün çizimi saran tek grup, grup sayılmaz
            c = [x for x in govde if _ad(x) not in ("defs", "style", "title", "desc", "metadata", "namedview", "")]
            if len(c) != 1 or _ad(c[0]) != "g":
                break
            govde = c[0]
        gruplar = {id(x): i + 1 for i, x in enumerate(c) if _ad(x) in ("g", "use", "a", "svg", "text")}
        self._gez_grupla(kok, o, gruplar)
        sayac = {}
        for k in self.katmanlar:
            sayac[k.grup] = sayac.get(k.grup, 0) + 1
        for k in self.katmanlar:
            if k.grup and sayac[k.grup] < 2:
                k.grup = 0
        L = self.katmanlar if len(self.katmanlar) <= EN_COK_KATMAN else _birlestir(self.katmanlar)
        if len(L) > 5 * EN_COK_KATMAN:
            raise ValueError("SVG'de çok fazla ayrı şekil var; açılsa bilgisayar çok yavaşlardı.")
        return W, H, L, self.uyari

    def _gez_grupla(self, kok, o, gruplar):
        asil = self.gez

        def gez(e, o, derin=0):
            asil(e, o._replace(grup=gruplar[id(e)]) if id(e) in gruplar and not o.grup else o, derin)
        self.gez = gez
        try:
            gez(kok, o)
        finally:
            del self.gez


def _birlestir(L):
    """Çok kalabalık çizimde art arda gelen, aynı biçimli ve birbirine değmeyen şekiller tek katman olur."""
    def bicim(k):
        v = k.vektor
        return v and not v.get("gecis") and (v["dolgu"], v["cizgi"], round(v["kalinlik"], 3), str(v.get("kesik")), v.get("kap"), v.get("kose"), str(v.get("uc")), k.opaklik, k.karisim)
    sonuc, kutular, onceki = [], [], None
    for k in L:
        b, r = bicim(k), QRectF(k.x - k.boyut()[0] / 2, k.y - k.boyut()[1] / 2, *k.boyut())
        if b and b == onceki and len(kutular) < 400 and not any(r.intersects(q) for q in kutular):
            a, T, U = sonuc[-1], k.matris(), sonuc[-1].matris().inverted()[0]
            fark = U.map(T.map(QPointF(0, 0)))
            a.vektor["yollar"] += [{**y, "n": [[n[0] + fark.x(), n[1] + fark.y(), *n[2:]] for n in y["n"]]} for y in k.vektor["yollar"]]
            a.oturt()
            kutular.append(r)
        else:
            sonuc.append(k)
            kutular, onceki = [r], b
    return sonuc


def oku(bayt):
    """(en, boy, katmanlar, uyarılar). Katmanlar alttan üste; uyarılar, Tayf'ta karşılığı olmayan şeylerin adları."""
    if bayt[:2] == b"\x1f\x8b":  # .svgz
        bayt = gzip.GzipFile(fileobj=io.BytesIO(bayt)).read(EN_COK_BAYT + 1)
    if len(bayt) > EN_COK_BAYT:
        raise ValueError("SVG dosyası çok büyük.")
    try:
        kok = ET.fromstring(bayt)
    except ET.ParseError as e:
        raise ValueError(f"SVG okunamadı, dosya bozuk: {e}") from None
    if _ad(kok) != "svg":
        raise ValueError("Bu dosya SVG değil.")
    w, h, L, uyari = _Okuyucu(kok).oku()
    if not L:
        raise ValueError("SVG'de açılabilecek bir şekil, yazı ya da resim bulunamadı.")
    return w, h, L, uyari
