# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Başka programlarda yapılmış tasarımı (PPTX, PDF) Umay'ın katmanlarına çevirir. Pencereyi bilmez, açılan dosyaya yazmaz.

ac() belgenin yanında bir rapor döndürür: birebir çevrilemeyen her şey orada yazar ki eksik gizli kalmasın."""
import ctypes
import itertools
import math
import posixpath
import re
import zipfile
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree

import cv2
import numpy as np
import pypdfium2.raw as ham
from PyQt5.QtCore import QBuffer, QByteArray, QIODevice, QPointF, QRectF, QSize, Qt
from PyQt5.QtGui import QColor, QFontDatabase, QFontMetricsF, QImage, QImageReader, QPainterPath, QTransform

import ikon
import pdf
import tasarim as T
from duzen import cerceveye_koy
from katman import BICIM, Katman, dizi, vektor_katmani, yoldan
from sayfa import EN_COK, KUTU, Metin

UZANTILAR = (".pptx", ".pdf")
A, P = "{http://schemas.openxmlformats.org/drawingml/2006/main}", "{http://schemas.openxmlformats.org/presentationml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
MC = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"
EMU = 12700  # 1 punto
EN_COK_XML, EN_COK_RESIM, EN_COK_KENAR = 60 << 20, 200 << 20, 8000
EN_COK_YOL = 150  # bir PDF sayfasında bundan çok şekil varsa art arda gelenler tek görsel olur
AGIRLIK = re.compile(r"[\s-]+((?:semi|ultra|extra|demi)?[\s-]*(?:bold|light)|bold|black|heavy|thin|medium|regular|italics?)$", re.I)


_UC = {"none": "", "arrow": "acik", "oval": "daire"}  # PowerPoint'in çizgi uçları; geri kalanı dolu ok


class Vazgecildi(Exception):
    pass


class Rapor:
    """Neyin geldiği ve neyin eksik ya da farklı geldiği."""

    def __init__(self):
        self.tur, self.notlar, self.tipler = Counter(), {}, {}

    def yaz(self, ne, sayfa):
        self.notlar.setdefault(ne, Counter())[sayfa] += 1

    @staticmethod
    def metin(belge):
        n = Counter("yazı" if k.yazi else "görsel" if k.im else "şekil" for s in belge["sayfalar"] for k in s if k.ad != T.ZEMIN)
        return ", ".join([f"{len(belge['sayfalar'])} sayfa", *(f"{n[t]} {t}" for t in ("yazı", "görsel", "şekil") if n[t])])

    def eksikler(self):
        L = [f"Yazı tipi yok: {a}. Yerine {b} kullanıldı; {a} kurulup dosya yeniden alınırsa düzelir." for a, b in sorted(self.tipler.items())]
        for ne, s in self.notlar.items():
            yer = ", ".join(map(str, sorted(s)[:8])) + ("..." if len(s) > 8 else "")
            L.append(f"{ne} ({sum(s.values())} yerde, sayfa {yer})")
        return L


def ac(yol, ilerle=lambda i, n: True):
    """(belge, rapor). ilerle(i, n) her sayfadan önce çağrılır; False dönerse Vazgecildi."""
    yol, rapor = Path(yol), Rapor()

    def sayfa_basi(i, n):
        if not ilerle(i, n):
            raise Vazgecildi
    if yol.suffix.lower() == ".pdf":
        return _pdf(yol, rapor, sayfa_basi), rapor
    try:
        return _Pptx(yol, rapor).belge(sayfa_basi), rapor
    except (zipfile.BadZipFile, KeyError, ElementTree.ParseError, IndexError, NotImplementedError, RuntimeError, AttributeError, TypeError) as e:
        raise ValueError("PowerPoint dosyası okunamadı: bozuk, parolalı ya da eski biçimde (.ppt).") from e


def _bilgi(w, h):
    """Punto ölçüsünden belge ayarı ve punto başına piksel. Piksel karşılığı yuvarlaksa ekran tasarımıdır, değilse baskı."""
    ekran = [x * 4 / 3 for x in (w, h)]

    def yakin(*b):  # PDF'ler sayfa boyunu tam puntoya yuvarlayabilir
        return all(abs(a - x) < 1.4 for a, x in zip(ekran, b))
    hazir = next((b for b in [x[2:4] for x in T.BOYUTLAR if x[4] == 96] + [[round(x / 10) * 10 for x in ekran]] if yakin(*b)), None)
    if hazir:
        return T.bilgi(*(max(50, x) for x in hazir)), min(hazir[0] / w, hazir[1] / h)
    dpi = 96 if max(ekran) > 3000 else 300
    o = dpi / 72
    o *= min(1, 12000 / max(w * o, h * o))
    return T.bilgi(max(50, round(w * o)), max(50, round(h * o)), dpi), o


# ---------- yazı ----------

def _aile(ad, rapor):
    """(bilgisayardaki aile, adında kalınlık yazıyor mu). Canva kalınlığı ada yazar: "Montserrat Bold"."""
    aileler = {a.lower(): a for a in QFontDatabase().families()}
    kok, kalin = ad.strip(), False
    while kok.lower() not in aileler and (m := AGIRLIK.search(kok)):
        kalin |= bool(re.search("bold|black|heavy", m[1], re.I))
        kok = kok[:m.start()]
    if kok.lower() in aileler:
        return aileler[kok.lower()], kalin
    yerine = pdf.yazi_tipi_bul(kok)
    rapor.tipler[kok] = yerine
    return yerine, kalin


def _metin(metin, font, boy, renk, kalin, italik, en, hiza="sol", aralik=100, harf=0.0):
    k = Metin(metin.strip().split("\n")[0][:24] or "Yazı", 0, 0, yazi={
        **KUTU, "metin": metin, "font": font, "boy": max(4, round(boy)), "renk": renk, "kalin": kalin, "italik": italik,
        "en": max(4, en), "yuk": 30000, "hiza": hiza, "aralik": min(max(round(aralik), 40), 300), **({"harf": round(harf, 2)} if harf else {})})
    _boy_yaz(k, k.yazi["boy"])
    return k


def _boy_yaz(k, boy):
    k.yazi.update(boy=boy, yuk=30000)
    k.degisti()
    k.yazi["yuk"] = min(math.ceil(k.duzen()[1]), 30000)
    k.degisti()


def _sigdir(L, yuk, en_az):
    """Başka yazı tipi daha geniş olabilir: satır sayısı kutunun aldığını aşıyorsa yazılar biraz küçülür. Kendi satır sonları sayılmaz."""
    ilk, o = [k.yazi["boy"] for k in L], 1.0
    satir = [len(k.duzen()[0]) for k in L]
    alan = yuk / (sum(k.yazi["yuk"] for k in L) / max(sum(satir), 1))
    sinir = max(sum(k.yazi["metin"].count("\n") + 1 for k in L), math.floor(alan + 0.35))
    while sum(len(k.duzen()[0]) for k in L) > sinir and o > en_az:
        o -= 0.03
        for k, b in zip(L, ilk):
            _boy_yaz(k, max(4, round(b * o)))


# ---------- görsel ----------

def _qresim(veri):
    """Ham dosyadan görüntü; çok büyükse küçülterek. Tanınmazsa None."""
    t = QBuffer()
    t.setData(QByteArray(veri))
    t.open(QIODevice.ReadOnly)
    o = QImageReader(t)
    o.setAutoTransform(True)
    b = o.size()
    if b.isValid() and max(b.width(), b.height()) > EN_COK_KENAR:
        o.setScaledSize(b.scaled(EN_COK_KENAR, EN_COK_KENAR, Qt.KeepAspectRatio))
    im = o.read()
    return None if im.isNull() else im.convertToFormat(BICIM)


def _orana_getir(im, w, h):
    """Katman tek ölçekle büyür; en-boy oranı değişmişse görüntünün kendisi esnetilir."""
    ox, oy = w / im.width(), h / im.height()
    if abs(ox / oy - 1) < 0.01:
        return im
    b = QSize(max(1, round(im.width() * ox / oy)), im.height()) if ox > oy else QSize(im.width(), max(1, round(im.height() * oy / ox)))
    return im.scaled(b.boundedTo(QSize(EN_COK_KENAR, EN_COK_KENAR)), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)


def _gorsel(ad, im, orta, w, h):
    im = _orana_getir(im, w, h)
    k = Katman(ad, orta.x(), orta.y(), im)
    k.olcek = min(max(w / im.width(), 0.001), 100)
    return k


def _zemin_yap(k):
    k.ad, k.kilit = T.ZEMIN, True
    return k


# ---------- PPTX ----------

class _Yer:
    """Nesnenin sayfadaki kutusu: ortası, boyu, dönüşü ve aynası (piksel)."""

    def __init__(self, x, y, w, h, aci=0.0, yatay=False, dikey=False):
        self.orta, self.w, self.h, self.aci, self.yatay, self.dikey = QPointF(x + w / 2, y + h / 2), w, h, aci, yatay, dikey

    def dondur(self, q):
        """Dönmemiş hâldeki q noktasının, kutu ortası çevresinde dönünce geldiği yer."""
        return self.orta + QTransform().rotate(self.aci).map(q - self.orta)


def _hazir_yol(ad, w, h, ayar):
    """PowerPoint'in hazır şekilleri. Tanınmayan None."""
    yol, k = QPainterPath(), min(w, h)

    def cok(*n):
        yol.moveTo(n[0][0] * w, n[0][1] * h)
        for x, y in n[1:]:
            yol.lineTo(x * w, y * h)
        yol.closeSubpath()

    def adj(i, ilk):
        return ayar.get(f"adj{i}", ayar.get("adj", ilk) if i == 1 else ilk) / 100000
    if ad in ("rect", "flowChartProcess", "actionButtonBlank"):
        yol.addRect(0, 0, w, h)
    elif ad in ("roundRect", "flowChartAlternateProcess", "round2SameRect", "round1Rect", "round2DiagRect"):
        r = min(max(adj(1, 16667), 0), 0.5) * k
        yol.addRoundedRect(QRectF(0, 0, w, h), r, r)
    elif ad in ("ellipse", "flowChartConnector"):
        yol.addEllipse(QRectF(0, 0, w, h))
    elif ad == "flowChartTerminator":
        yol.addRoundedRect(QRectF(0, 0, w, h), k / 2, k / 2)
    elif ad in ("line", "straightConnector1"):
        yol.moveTo(0, 0)
        yol.lineTo(w, h)
    elif ad == "triangle":
        cok((adj(1, 50000), 0), (1, 1), (0, 1))
    elif ad == "rtTriangle":
        cok((0, 0), (1, 1), (0, 1))
    elif ad in ("diamond", "flowChartDecision"):
        cok((0.5, 0), (1, 0.5), (0.5, 1), (0, 0.5))
    elif ad in ("parallelogram", "trapezoid", "hexagon", "homePlate", "chevron"):
        a = adj(1, 50000 if ad in ("homePlate", "chevron") else 25000) * k / w
        cok(*{"parallelogram": ((a, 0), (1, 0), (1 - a, 1), (0, 1)), "trapezoid": ((a, 0), (1 - a, 0), (1, 1), (0, 1)),
              "hexagon": ((a, 0), (1 - a, 0), (1, 0.5), (1 - a, 1), (a, 1), (0, 0.5)), "homePlate": ((0, 0), (1 - a, 0), (1, 0.5), (1 - a, 1), (0, 1)),
              "chevron": ((0, 0), (1 - a, 0), (1, 0.5), (1 - a, 1), (0, 1), (a, 0.5))}[ad])
    elif ad in ("rightArrow", "leftArrow", "upArrow", "downArrow"):
        dik, g = ad in ("upArrow", "downArrow"), (1 - adj(1, 50000)) / 2
        u = min(adj(2, 50000) * k / (h if dik else w), 1)
        n = ((0, g), (1 - u, g), (1 - u, 0), (1, 0.5), (1 - u, 1), (1 - u, 1 - g), (0, 1 - g))
        cok(*(((y, x) if ad == "downArrow" else (y, 1 - x) if dik else (1 - x, y) if ad == "leftArrow" else (x, y)) for x, y in n))
    elif ad in ("pentagon", "octagon", "plus", "heart", "star4", "star5", "star6", "star8"):
        b = {"pentagon": lambda: ikon.tanimdan("+g 5 50"), "octagon": lambda: ikon.tanimdan("+g 8 50"), "plus": T.SEKILLER["Artı"],
             "heart": lambda: ikon.tanimdan(ikon.IKONLAR["Kalp"]), "star4": lambda: ikon.tanimdan("+s 4 50 19"), "star5": lambda: ikon.tanimdan("+s 5 50 19.1"),
             "star6": lambda: ikon.tanimdan("+s 6 50 29"), "star8": lambda: ikon.tanimdan("+s 8 50 37")}[ad]
        y = b()
        r = y.boundingRect()
        yol = QTransform.fromScale(w / r.width(), h / r.height()).map(y.translated(-r.x(), -r.y()))
    else:
        return None
    return yol


def _serbest_yol(cg, w, h):
    """a:custGeom. Noktalar sayı ya da gdLst'te tanımlı ad olabilir; yollar kendi w x h ölçüsündedir."""
    sonuc = QPainterPath()
    for p in cg.iterfind(f"{A}pathLst/{A}path"):
        pw, ph = float(p.get("w") or 0) or w * EMU, float(p.get("h") or 0) or h * EMU
        ad = {"l": 0, "t": 0, "r": pw, "b": ph, "w": pw, "h": ph, "hc": pw / 2, "vc": ph / 2, "wd2": pw / 2, "hd2": ph / 2, "ss": min(pw, ph), "ls": max(pw, ph),
              "cd2": 10800000, "cd4": 5400000, "3cd4": 16200000}

        def sayi(x):
            return ad[x] if x in ad else float(x)
        for g in itertools.chain(cg.iterfind(f"{A}avLst/{A}gd"), cg.iterfind(f"{A}gdLst/{A}gd")):
            f, *b = g.get("fmla").split()
            b = [sayi(x) for x in b]
            islem = {"val": lambda a: a, "*/": lambda a, c, d: a * c / d, "+-": lambda a, c, d: a + c - d, "+/": lambda a, c, d: (a + c) / d,
                     "min": min, "max": max, "abs": abs, "sqrt": math.sqrt, "pin": lambda a, c, d: min(max(a, c), d), "?:": lambda a, c, d: c if a > 0 else d,
                     "sin": lambda a, c: a * math.sin(math.radians(c / 60000)), "cos": lambda a, c: a * math.cos(math.radians(c / 60000))}
            ad[g.get("name")] = islem[f](*b)
        yol = QPainterPath()
        for k in p:
            n = [QPointF(sayi(x.get("x")), sayi(x.get("y"))) for x in k.iterfind(f"{A}pt")]
            tur = k.tag[len(A):]
            if tur == "moveTo":
                yol.moveTo(n[0])
            elif tur == "lnTo":
                yol.lineTo(n[0])
            elif tur == "cubicBezTo":
                yol.cubicTo(*n)
            elif tur == "quadBezTo":
                yol.quadTo(*n)
            elif tur == "close":
                yol.closeSubpath()
            elif tur == "arcTo":
                rx, ry, bas, tara = (sayi(k.get(x)) for x in ("wR", "hR", "stAng", "swAng"))
                bas, tara, q = bas / 60000, tara / 60000, yol.currentPosition()
                a = math.radians(bas)
                yol.arcTo(QRectF(q.x() - rx * math.cos(a) - rx, q.y() - ry * math.sin(a) - ry, 2 * rx, 2 * ry), -bas, -tara)
        sonuc.addPath(QTransform.fromScale(w / pw, h / ph).map(yol))
    return sonuc


def _dikdortgen_mi(yol, w, h):
    r = yol.boundingRect()
    return abs(r.x()) < 0.5 and abs(r.y()) < 0.5 and abs(r.width() - w) < 1 and abs(r.height() - h) < 1 and \
        all(yol.contains(QPointF(x * w, y * h)) for x in (0.01, 0.5, 0.99) for y in (0.01, 0.5, 0.99))


class _Pptx:
    def __init__(self, yol, rapor):
        self.z, self.rapor, self.resimler, self.agac, self.no = zipfile.ZipFile(yol), rapor, {}, {}, 0

    # --- dosya ---

    def xml(self, ad):
        if ad not in self.agac:
            if self.z.getinfo(ad).file_size > EN_COK_XML:
                raise ValueError("Dosyanın bir sayfası okunamayacak kadar büyük.")
            veri = self.z.read(ad)
            if b"<!DOCTYPE" in veri:  # PowerPoint yazmaz; iç içe varlıklarla belleği şişiren dosya
                raise ValueError("PowerPoint dosyası geçersiz.")
            self.agac[ad] = ElementTree.fromstring(veri)
        return self.agac[ad]

    def baglar(self, ad):
        """Parçanın ilişkileri: {kimlik: (tür, hedef)}."""
        kl, d = posixpath.split(ad)
        yol = posixpath.join(kl, "_rels", f"{d}.rels")
        if yol not in self.z.namelist():
            return {}
        return {r.get("Id"): (r.get("Type").rsplit("/", 1)[-1], posixpath.normpath(posixpath.join(kl, r.get("Target"))).lstrip("/")
                              if r.get("TargetMode") != "External" else None) for r in self.xml(yol)}

    def bagli(self, ad, tur):
        return next((h for t, h in self.baglar(ad).values() if t == tur), None)

    def resim(self, kimlik, bag):
        ad = bag.get(kimlik, (None, None))[1]
        if ad not in self.resimler:
            veri = self.z.read(ad) if ad in self.z.namelist() and self.z.getinfo(ad).file_size < EN_COK_RESIM else None
            self.resimler[ad] = _qresim(veri) if veri else None
        return self.resimler[ad]

    # --- belge ---

    def belge(self, ilerle):
        ana = self.bagli("", "officeDocument") or "ppt/presentation.xml"
        p = self.xml(ana)
        b = p.find(f"{P}sldSz")
        bilgi, self.o = _bilgi(int(b.get("cx")) / EMU, int(b.get("cy")) / EMU)
        self.w, self.h, bag = bilgi["w"], bilgi["h"], self.baglar(ana)
        self.varsayilan = p.find(f"{P}defaultTextStyle")
        adlar = [bag[s.get(f"{R}id")][1] for s in p.iterfind(f"{P}sldIdLst/{P}sldId")]
        if not adlar:
            raise ValueError("Bu dosyada sayfa yok.")
        if len(adlar) > EN_COK:
            raise ValueError(f"Dosyada {len(adlar)} sayfa var; en çok {EN_COK} sayfa alınabilir.")
        sayfalar = []
        for i, ad in enumerate(adlar):
            ilerle(i, len(adlar))
            self.no = i + 1
            sayfalar.append(self.sayfa(ad))
        return {"bilgi": bilgi, "ana": [], "sayfalar": sayfalar}

    def sayfa(self, ad):
        yerlesim = self.bagli(ad, "slideLayout")
        ana = yerlesim and self.bagli(yerlesim, "slideMaster")
        tema = ana and self.bagli(ana, "theme")
        self.zincir = [x for x in (ad, yerlesim, ana) if x]  # yakından uzağa
        self.renkler, self.tipler = {}, {}
        if tema:
            t = self.xml(tema)
            for r in t.find(f".//{A}clrScheme"):
                self.renkler[r.tag[len(A):]] = r[0].get("lastClr") or r[0].get("val")
            for tur, k in (("mj", "majorFont"), ("mn", "minorFont")):
                f = t.find(f".//{A}{k}/{A}latin")
                self.tipler[tur] = f.get("typeface") if f is not None else ""
        harita = self.xml(ana).find(f"{P}clrMap") if ana else None
        for a, b in (harita.attrib.items() if harita is not None else (("bg1", "lt1"), ("tx1", "dk1"), ("bg2", "lt2"), ("tx2", "dk2"))):
            if b in self.renkler:
                self.renkler[a] = self.renkler[b]
        L, self.grup = [], 0
        L += self.zemin()
        goster = self.xml(ad).get("showMasterSp") != "0"
        for parca in reversed(self.zincir):
            if parca != ad and (not goster or parca == ana and yerlesim and self.xml(yerlesim).get("showMasterSp") == "0"):
                continue
            self.bag = self.baglar(parca)
            self.agaci(self.xml(parca).find(f"{P}cSld/{P}spTree"), L, lambda y: y, parca == ad)
        k = self.xml(ad)
        if k.find(f"{P}timing") is not None and k.find(f".//{P}timing//{P}anim") is not None or k.find(f".//{P}timing//{P}animEffect") is not None:
            self.rapor.yaz("Animasyon alınmadı", self.no)
        return L

    def zemin(self):
        for ad in self.zincir:
            bg = self.xml(ad).find(f"{P}cSld/{P}bg")
            if bg is None:
                continue
            self.bag = self.baglar(ad)
            pr = bg.find(f"{P}bgPr")
            if pr is None:
                d = {"renk": self.renk(bg.find(f"{P}bgRef"))}
            else:
                d = self.dolgu(pr) or {}
            if d.get("resim"):
                return [_zemin_yap(self.resim_katmani(d, _Yer(0, 0, self.w, self.h), T.ZEMIN))]
            r = d.get("renk")
            if r:
                g = d.get("gecis")
                return [T.zemin(self.w, self.h, r[0], g and g["renk"], g["aci"] if g else 45)]
            break
        return [T.zemin(self.w, self.h, "#ffffff")]

    # --- renk ve dolgu ---

    def renk(self, e):
        """e'nin içindeki rengin (#rrggbb, saydamlık)'ı; yoksa None."""
        r = None if e is None else next((x for x in e if x.tag[len(A):] in ("srgbClr", "schemeClr", "sysClr", "prstClr", "scrgbClr", "hslClr")), None)
        if r is None:
            return None
        tur, v = r.tag[len(A):], r.get("val")
        if tur == "schemeClr":
            c = QColor("#" + self.renkler.get(v, "000000"))
        elif tur == "scrgbClr":
            c = QColor.fromRgbF(*(min(max(int(r.get(x)) / 100000, 0), 1) for x in "rgb"))
        elif tur == "hslClr":
            c = QColor.fromHslF(int(r.get("hue")) / 21600000 % 1, int(r.get("sat")) / 100000, int(r.get("lum")) / 100000)
        else:
            v = r.get("lastClr") or v
            c = QColor("#" + v) if re.fullmatch("[0-9a-fA-F]{6}", v) else QColor(v.lower())
        alfa = 1.0
        for x in r:
            t, m = x.tag[len(A):], int(x.get("val") or 0) / 100000
            if t == "alpha":
                alfa = m
            elif t in ("lumMod", "lumOff"):
                h, s, l, _ = c.getHslF()
                c = QColor.fromHslF(max(h, 0), s, min(max(l * m if t == "lumMod" else l + m, 0), 1))
            elif t in ("shade", "tint"):
                c = QColor.fromRgbF(*((y * m if t == "shade" else 1 - (1 - y) * m) for y in c.getRgbF()[:3]))
        return c.name(), alfa

    def dolgu(self, pr, stil=None):
        """spPr'deki dolgu: {"renk", "gecis"} ya da {"resim", ...}. Dolgusuz None; hiç yazılmamışsa stildeki renk."""
        for e in pr if pr is not None else ():
            t = e.tag[len(A):]
            if t == "noFill":
                return None
            if t == "solidFill":
                return {"renk": self.renk(e)}
            if t == "pattFill":
                self.rapor.yaz("Desenli dolgu düz renge döndü", self.no)
                return {"renk": self.renk(e.find(f"{A}fgClr"))}
            if t == "gradFill":
                d = sorted(((int(g.get("pos")), self.renk(g)) for g in e.iterfind(f"{A}gsLst/{A}gs")), key=lambda x: x[0])
                d = [r for _, r in d if r]
                if not d:
                    return None
                if len(d) > 2:
                    self.rapor.yaz("Çok renkli geçişin ilk ve son rengi alındı", self.no)
                if len({a for _, a in d}) > 1:
                    self.rapor.yaz("Saydamlaşan renk geçişi tek saydamlıkla geldi", self.no)
                lin = e.find(f"{A}lin")
                return {"renk": (d[0][0], sum(a for _, a in d) / len(d)), "gecis": {"renk": d[-1][0], "aci": int(lin.get("ang") or 0) / 60000 % 360 if lin is not None else 0.0,
                                                                                  "daire": e.find(f"{A}path") is not None}}
            if t == "blipFill":
                return self.resim_dolgu(e)
            if t == "grpFill":
                return getattr(self, "grup_dolgu", None)
        r = self.renk(stil.find(f"{A}fillRef")) if stil is not None and stil.find(f"{A}fillRef") is not None and stil.find(f"{A}fillRef").get("idx") != "0" else None
        return {"renk": r} if r else None

    def resim_dolgu(self, e):
        blip, d = e.find(f"{A}blip"), {"resim": None, "kes": (0, 0, 0, 0), "opaklik": 1.0}
        if blip is not None:
            d["resim"] = self.resim(blip.get(f"{R}embed"), self.bag)
            a = blip.find(f"{A}alphaModFix")
            if a is not None:
                d["opaklik"] = int(a.get("amt") or 100000) / 100000
            if any(blip.find(f"{A}{t}") is not None for t in ("duotone", "grayscl", "lum", "clrChange", "biLevel")):
                self.rapor.yaz("Görselin renk efekti alınmadı", self.no)
        if d["resim"] is None:
            self.rapor.yaz("Görsel okunamadı (EMF, WMF ya da SVG olabilir)", self.no)
            return None

        def kenar(ad):
            x = e.find(ad)
            return [int(x.get(k) or 0) / 100000 for k in "ltrb"] if x is not None else [0, 0, 0, 0]
        d["kes"], d["ic"] = kenar(f"{A}srcRect"), kenar(f"{A}stretch/{A}fillRect")
        if e.find(f"{A}tile") is not None:
            self.rapor.yaz("Döşenen görsel tek parça yayıldı", self.no)
        return d

    def resim_katmani(self, d, yer, ad):
        """Kırpması ve aynası uygulanmış görsel, yer kutusunu tam doldurur."""
        im = d["resim"]
        sol, ust, sag, alt = d["kes"]
        # fillRect eksiyse görsel kutudan taşar: taşan kısım kaynaktan kesilir
        s2, u2, r2, a2 = d.get("ic", (0, 0, 0, 0))
        en, boy = (1 - sol - sag) / max(1 - s2 - r2, 0.01), (1 - ust - alt) / max(1 - u2 - a2, 0.01)
        k = QRectF((sol - s2 * en) * im.width(), (ust - u2 * boy) * im.height(), en * im.width(), boy * im.height()).toRect()
        if k != im.rect() and k.width() > 0 and k.height() > 0 and max(k.width(), k.height()) <= 2 * EN_COK_KENAR:
            im = im.copy(k)  # dışarıda kalan yer saydam olur
        if yer.yatay or yer.dikey:
            im = im.mirrored(yer.yatay, yer.dikey)
        k = _gorsel(ad, im, yer.orta, yer.w, yer.h)
        k.aci, k.opaklik = yer.aci % 360, d["opaklik"]
        return k

    # --- nesneler ---

    def agaci(self, agac, L, donusum, kendi):
        for e in agac:
            if e.tag == f"{MC}AlternateContent":
                f = e.find(f"{MC}Fallback")
                if f is not None and len(f):
                    self.agaci(f, L, donusum, kendi)
                else:
                    self.rapor.yaz("PowerPoint'e özgü bir nesne alınmadı", self.no)
                continue
            t = e.tag[len(P):] if e.tag.startswith(P) else ""
            if t not in ("sp", "pic", "cxnSp", "grpSp", "graphicFrame"):
                continue
            nv = e[0]
            c = nv.find(f"{P}cNvPr")
            ph = nv.find(f"{P}nvPr/{P}ph")
            if c is not None and c.get("hidden") in ("1", "true") or ph is not None and not kendi:  # yerleşimdeki "başlık ekleyin" yerleri çizilmez
                continue
            ad = (c.get("name") if c is not None else "") or ""
            try:
                if t == "grpSp":
                    self.grubu(e, L, donusum, kendi)
                elif t == "graphicFrame":
                    self.cerceve(e, L, donusum)
                else:
                    self.sekil(e, ph, ad, L, donusum)
            except (AttributeError, IndexError, KeyError, TypeError, ValueError, ZeroDivisionError):  # bir nesne yüzünden dosyanın kalanı kaybolmasın
                self.rapor.yaz("Okunamayan bir nesne alınmadı", self.no)

    def yeri(self, x, donusum):
        """a:xfrm -> _Yer"""
        o, b = x.find(f"{A}off"), x.find(f"{A}ext")
        n = [int(v) / EMU * self.o for v in (o.get("x"), o.get("y"), b.get("cx"), b.get("cy"))]
        return donusum(_Yer(*n, int(x.get("rot") or 0) / 60000, x.get("flipH") in ("1", "true"), x.get("flipV") in ("1", "true")))

    def grubu(self, e, L, donusum, kendi):
        pr = e.find(f"{P}grpSpPr")
        x = pr.find(f"{A}xfrm") if pr is not None else None
        ic, eski = donusum, getattr(self, "grup_dolgu", None)
        if x is not None and x.find(f"{A}chExt") is not None:
            g = self.yeri(x, donusum)
            c, ce = x.find(f"{A}chOff"), x.find(f"{A}chExt")
            cx, cy, cw, ch = (int(v) / EMU * self.o for v in (c.get("x"), c.get("y"), ce.get("cx"), ce.get("cy")))
            ox, oy = g.w / cw if cw else 1, g.h / ch if ch else 1

            def ic(y):
                yan = abs(y.aci % 180 - 90) < 45  # yan duran çocuğun eni, grubun boyuyla ölçeklenir
                q = QPointF((y.orta.x() - cx) * ox - g.w / 2, (y.orta.y() - cy) * oy - g.h / 2)
                if g.yatay:
                    q.setX(-q.x())
                if g.dikey:
                    q.setY(-q.y())
                y.orta = g.orta + QTransform().rotate(g.aci).map(q)
                y.w, y.h = y.w * (oy if yan else ox), y.h * (ox if yan else oy)
                y.aci = g.aci + (-y.aci if g.yatay != g.dikey else y.aci)
                y.yatay, y.dikey = y.yatay != g.yatay, y.dikey != g.dikey
                return y
        self.grup_dolgu = self.dolgu(pr) if pr is not None else None
        n = len(L)
        self.agaci(e, L, ic, kendi)
        self.grup_dolgu = eski
        if len(L) - n > 1:
            self.grup += 1
            for k in L[n:]:
                k.grup = self.grup

    def ph_kaynaklari(self, ph):
        """Yer tutucunun yerleşimdeki ve ana slayttaki karşılıkları."""
        tur, sira, bulunan = ph.get("type") or "body", ph.get("idx"), []
        es = {"ctrTitle": "title", "subTitle": "body", "obj": "body"}
        for ad in self.zincir[1:]:
            adaylar = [(s, s.find(f"{P}nvSpPr/{P}nvPr/{P}ph")) for s in self.xml(ad).iterfind(f".//{P}sp")]
            adaylar = [(s, q) for s, q in adaylar if q is not None]
            s = next((s for s, q in adaylar if sira and q.get("idx") == sira), None) if ad == self.zincir[1] else None
            if s is None:
                s = next((s for s, q in adaylar if (q.get("type") or "body") == tur), None)
            if s is None:
                s = next((s for s, q in adaylar if es.get(q.get("type") or "body", q.get("type") or "body") == es.get(tur, tur)), None)
            if s is not None:
                bulunan.append(s)
        return bulunan

    def sekil(self, e, ph, ad, L, donusum):
        pr, stil = e.find(f"{P}spPr"), e.find(f"{P}style")
        ust = self.ph_kaynaklari(ph) if ph is not None else []
        x = next((x for s in (e, *ust) if (x := s.find(f"{P}spPr/{A}xfrm")) is not None and x.find(f"{A}ext") is not None), None)
        if x is None:
            return
        yer = self.yeri(x, donusum)
        cizgi_mi = e.tag == f"{P}cxnSp"
        if yer.w <= 0 and yer.h <= 0:
            return
        geo = next((g for s in (e, *ust) for t in ("prstGeom", "custGeom") if (g := s.find(f"{P}spPr/{A}{t}")) is not None), None)
        yol, w, h = None, max(yer.w, 0.01), max(yer.h, 0.01)
        if geo is not None and geo.tag == f"{A}custGeom":
            try:
                yol = _serbest_yol(geo, w, h)
            except (KeyError, ValueError, TypeError, IndexError, ZeroDivisionError):  # tanınmayan formül
                self.rapor.yaz("Serbest çizilmiş şekil dikdörtgene döndü", self.no)
        elif geo is not None:
            ayar = {g.get("name"): float(g.get("fmla").split()[1]) for g in geo.iterfind(f"{A}avLst/{A}gd") if g.get("fmla", "").startswith("val ")}
            yol = _hazir_yol(geo.get("prst"), w, h, ayar)
            cizgi_mi |= geo.get("prst") == "line"
            if yol is None:
                self.rapor.yaz(f"Şekil dikdörtgene döndü: {geo.get('prst')}", self.no)
        if yol is None or yol.isEmpty():
            yol = QPainterPath()
            yol.addRect(0, 0, w, h)
        if any(pr is not None and pr.find(f"{A}{t}") is not None and len(pr.find(f"{A}{t}")) for t in ("effectLst", "effectDag", "scene3d", "sp3d")):
            self.rapor.yaz("Gölge, parıltı ya da 3B efekt alınmadı", self.no)
        d = self.resim_dolgu(e.find(f"{P}blipFill")) if e.tag == f"{P}pic" and e.find(f"{P}blipFill") is not None else self.dolgu(pr, stil)
        for s in ust:
            if d is None and pr is not None and pr.find(f"{A}noFill") is None:
                d = self.dolgu(s.find(f"{P}spPr"))
        if e.find(f"{P}nvPicPr/{P}nvPr/{A}videoFile") is not None:
            self.rapor.yaz("Videonun yalnız kapak görseli geldi", self.no)
        ln = pr.find(f"{A}ln") if pr is not None else None
        kalem = self.dolgu(ln) if ln is not None else None
        if stil is not None and (ln is None or not any(ln.find(f"{A}{t}") is not None for t in ("noFill", "solidFill", "gradFill"))):
            r = stil.find(f"{A}lnRef")
            if r is not None and r.get("idx") != "0" and self.renk(r):
                kalem = {"renk": self.renk(r)}
        kesik, uc = None, ["", ""]
        kalinlik = max(int((ln.get("w") if ln is not None else None) or 9525) / EMU * self.o, 0.5)
        if ln is not None and kalem and ln.find(f"{A}prstDash") is not None and ln.find(f"{A}prstDash").get("val") != "solid":
            kesik = "nokta" if ln.find(f"{A}prstDash").get("val") in ("dot", "sysDot") else "kesik"
        if ln is not None and kalem and any(ln.find(f"{A}{t}") is not None and ln.find(f"{A}{t}").get("type") not in (None, "none") for t in ("headEnd", "tailEnd")):
            uc = [_UC.get((x.get("type") if (x := ln.find(f"{A}{t}")) is not None else None) or "none", "ok") for t in ("headEnd", "tailEnd")]
        ad = re.sub(r"\s*\d+$", "", ad)[:40] or "Şekil"
        kirpik = kalem and kalem.get("renk")
        if d and d.get("resim"):
            if _dikdortgen_mi(yol, w, h) and not kirpik:
                L.append(self.resim_katmani(d, yer, "Fotoğraf"))
            else:
                c = self.yol_katmani(T.FOTO_YERI, yol, yer, ("#d9d9d9", 1.0), None, kirpik, kalinlik)
                f, parca = self.resim_katmani(d, yer, "Fotoğraf"), [c]
                c.opaklik = f.opaklik
                cerceveye_koy(parca, c, f)
                f.x, f.y, f.olcek = yer.orta.x(), yer.orta.y(), min(max(yer.w / f.im.width(), 0.01), 100)
                self.grup += 1
                for k in parca:
                    k.grup = self.grup
                L += parca
        elif (d and d.get("renk") and not cizgi_mi) or kirpik:
            renk = d["renk"] if d and not cizgi_mi else None
            k = self.yol_katmani(ad, yol, yer, renk, d.get("gecis") if renk else None, kirpik, kalinlik)
            if kesik and kirpik:
                k.vektor["kesik"] = kesik
            if any(uc) and kirpik and not any(y["kapali"] for y in k.vektor["yollar"]):
                k.vektor["uc"] = uc
                k.oturt()
            L.append(k)
        govde = e.find(f"{P}txBody")
        if govde is not None:
            L += self.yazi(govde, yer, ph, ust, stil, geo is not None and geo.get("prst") == "ellipse")

    @staticmethod
    def yol_katmani(ad, yol, yer, dolgu, gecis, kalem, kalinlik):
        M = QTransform().translate(yer.orta.x(), yer.orta.y()).scale(-1 if yer.yatay else 1, -1 if yer.dikey else 1).translate(-max(yer.w, 0.01) / 2, -max(yer.h, 0.01) / 2)
        yollar = yoldan(M.map(yol))
        if dolgu:
            for y in yollar:
                y["kapali"] = True
        k = vektor_katmani(ad, yollar, dolgu and dolgu[0], kalem and kalem[0], kalinlik if kalem else 1)
        if gecis:
            k.vektor["gecis"] = dict(gecis)
        k.opaklik = (dolgu or kalem)[1]
        q = yer.dondur(QPointF(k.x, k.y))
        k.x, k.y, k.aci = q.x(), q.y(), yer.aci % 360
        return k

    def cerceve(self, e, L, donusum):
        tablo, x = e.find(f".//{A}tbl"), e.find(f"{P}xfrm")
        if tablo is None or x is None:
            self.rapor.yaz("Grafik ya da gömülü nesne alınmadı", self.no)
            return
        yer = self.yeri(x, donusum)
        enler = [int(c.get("w")) / EMU * self.o for c in tablo.iterfind(f"{A}tblGrid/{A}gridCol")]
        boylar = [int(tr.get("h")) / EMU * self.o for tr in tablo.iterfind(f"{A}tr")]
        n, y = len(L), yer.orta.y() - yer.h / 2
        for satir, tr in enumerate(tablo.iterfind(f"{A}tr")):
            sol = yer.orta.x() - yer.w / 2
            for i, tc in enumerate(tr.iterfind(f"{A}tc")):
                en = sum(enler[i:i + int(tc.get("gridSpan") or 1)])
                if tc.get("hMerge") not in ("1", "true") and tc.get("vMerge") not in ("1", "true"):
                    boy = sum(boylar[satir:satir + int(tc.get("rowSpan") or 1)])  # aşağı birleşik hücre
                    hucre, pr = _Yer(sol, y, en, boy), tc.find(f"{A}tcPr")
                    d, yol = self.dolgu(pr), QPainterPath()
                    yol.addRect(0, 0, en, boy)
                    L.append(self.yol_katmani("Hücre", yol, hucre, d.get("renk") if d else None, None, ("#bfbfbf", 1.0), 1))
                    if tc.find(f"{A}txBody") is not None:
                        L += self.yazi(tc.find(f"{A}txBody"), hucre, None, [], None)
                sol += enler[i]
            y += boylar[satir]
        self.grup += 1
        for k in L[n:]:
            k.grup = self.grup
        self.rapor.yaz("Tablo, ayrı kutu ve yazılara döndü; hazır tablo stili alınmadı", self.no)

    # --- yazı ---

    def yazi(self, govde, yer, ph, ust, stil, daire=False):
        """Biçimi aynı olan art arda paragraflar tek yazı olur; hepsi kutunun içinde alt alta dizilir."""
        gp = [g for g in (govde.find(f"{A}bodyPr"), *(s.find(f"{P}txBody/{A}bodyPr") for s in ust)) if g is not None]

        def g_oku(ad, ilk):
            return next((g.get(ad) for g in gp if g.get(ad) is not None), ilk)
        listeler = [govde.find(f"{A}lstStyle"), *(s.find(f"{P}txBody/{A}lstStyle") for s in ust)]
        tur = (ph.get("type") or "body") if ph is not None else None
        ana = self.xml(self.zincir[-1]).find(f"{P}txStyles")
        if ana is not None:
            listeler.append(ana.find(P + ("titleStyle" if tur in ("title", "ctrTitle") else "bodyStyle" if tur in ("body", "subTitle", "obj") else "otherStyle")))
        listeler = [x for x in (*listeler, self.varsayilan) if x is not None]
        kucult = next((int(f.get("fontScale") or 100000) / 100000 for g in gp if (f := g.find(f"{A}normAutofit")) is not None), 1.0)
        if g_oku("vert", "horz") != "horz":
            self.rapor.yaz("Dikey yazı yatay geldi", self.no)
        yazi_rengi = self.renk(stil.find(f"{A}fontRef")) if stil is not None and stil.find(f"{A}fontRef") is not None else None
        parcalar, sira = [], Counter()
        for p in govde.iterfind(f"{A}p"):
            pp = p.find(f"{A}pPr")
            duzey = int(pp.get("lvl") or 0) if pp is not None else 0
            pler = [x for x in (pp, *(s.find(f"{A}lvl{duzey + 1}pPr") for s in listeler)) if x is not None]
            rler = [r for x in pler[pp is not None:] if (r := x.find(f"{A}defRPr")) is not None]
            metin, bicimler = "", Counter()
            for r in p:
                if r.tag == f"{A}br":
                    metin += "\n"
                elif r.tag in (f"{A}r", f"{A}fld"):
                    t = "".join(x.text or "" for x in r.iterfind(f"{A}t")).replace("\v", "\n").replace("\t", "    ")
                    b = self.bicim([x for x in (r.find(f"{A}rPr"), *rler) if x is not None], yazi_rengi)
                    if b.pop():
                        t = t.replace("i", "İ").upper()
                    metin += t
                    bicimler[tuple(b)] += len(t.strip())
            if not bicimler:
                bos = p.find(f"{A}endParaRPr")
                bicimler[tuple(self.bicim([x for x in (bos, *rler) if x is not None], yazi_rengi)[:-1])] = 1
            elif sum(v > 0 for v in bicimler.values()) > 1:
                self.rapor.yaz("Bir satırın içindeki farklı renk ya da kalınlık tek biçim oldu", self.no)
            b = bicimler.most_common(1)[0][0]

            def p_oku(ad, ilk=None):
                return next((x.get(ad) for x in pler if x.get(ad) is not None), ilk)

            def p_bul(*adlar):
                return next((y for x in pler for t in adlar if (y := x.find(A + t)) is not None), None)
            im, girinti = p_bul("buNone", "buChar", "buAutoNum", "buBlip"), max(int(p_oku("marL", 0)), 0) / EMU * self.o
            if metin.strip() and im is not None and im.tag != f"{A}buNone":
                sira[duzey] += 1
                metin = (f"{sira[duzey]}. " if im.tag == f"{A}buAutoNum" else (im.get("char") or "•") + " " if (im.get("char") or "•").isprintable() and
                         ord((im.get("char") or "•")[0]) < 0xE000 else "• ") + metin
                girinti = max(girinti + int(p_oku("indent", 0)) / EMU * self.o, 0)
            boy = b[1] * kucult

            def aralik(ad, ilk):
                x = p_bul(ad)
                y = x[0] if x is not None and len(x) else None
                if y is None:
                    return ilk
                return (int(y.get("val").rstrip("%")) / 100000 * boy * 1.2) if y.tag == f"{A}spcPct" else int(y.get("val")) / 100 * self.o
            ls = p_bul("lnSpc")
            parcalar.append({"metin": metin, "bicim": b, "boy": boy, "hiza": {"ctr": "orta", "r": "sag", "just": "iki"}.get(p_oku("algn"), "sol"), "girinti": girinti,
                             "once": aralik("spcBef", 0), "sonra": aralik("spcAft", 0),
                             "satir": ("nokta", int(ls[0].get("val")) / 100 * self.o) if ls is not None and len(ls) and ls[0].tag == f"{A}spcPts" else
                             ("oran", int(ls[0].get("val").rstrip("%")) / 1000 if ls is not None and len(ls) else 100)})
        while parcalar and not parcalar[-1]["metin"].strip():
            parcalar.pop()
        if not parcalar:
            return []
        gruplar = []
        for q in parcalar:
            s = gruplar[-1] if gruplar else None
            ayni = ("bicim", "hiza", "girinti", "satir")
            if s and all(s[a] == q[a] for a in ayni) and s["sonra"] + q["once"] < 1:
                s["metin"] += "\n" + q["metin"]
                s["sonra"] = q["sonra"]
            else:
                gruplar.append(dict(q))
        sol, sag, us, alt = (int(g_oku(a, i)) / EMU * self.o for a, i in (("lIns", 91440), ("rIns", 91440), ("tIns", 45720), ("bIns", 45720)))
        if daire:  # yazı, elipsin içine sığan dikdörtgende durur
            pay = (1 - math.sqrt(0.5)) / 2
            sol, sag, us, alt = sol + pay * yer.w, sag + pay * yer.w, us + pay * yer.h, alt + pay * yer.h
        en, sar = yer.w - sol - sag, g_oku("wrap", "square") != "none"
        L, yok = [], False
        for q in gruplar:
            font, _, renk, kalin, italik, harf = q["bicim"]
            aile, ad_kalin = _aile(font or "Arial", self.rapor)
            yok |= aile.lower() not in (font or "").lower()
            k = _metin(q["metin"], aile, q["boy"], renk[0], kalin or ad_kalin, italik, en - q["girinti"], q["hiza"], 100, harf / max(q["bicim"][1], 1) * 100)
            tur, v = q["satir"]
            k.yazi["aralik"] = min(max(round(100 * v / QFontMetricsF(k._font()).height() if tur == "nokta" else v), 40), 300)
            if not sar:  # satır yalnız kendi satır sonlarında biter
                k.yazi["en"] = max(QFontMetricsF(k._font()).horizontalAdvance(s) for s in q["metin"].split("\n")) + 4
            k.opaklik = renk[1]
            _boy_yaz(k, k.yazi["boy"])
            L.append(k)
        bosluk = sum(q["once"] + q["sonra"] for q in gruplar) - gruplar[0]["once"] - gruplar[-1]["sonra"]
        ic = yer.h - us - alt
        if sar:
            _sigdir(L, max(ic - bosluk, L[0].yazi["boy"]), 0.7 if yok else 0.9)
        toplam = sum(k.yazi["yuk"] for k in L) + bosluk
        x0, y = yer.orta.x() - yer.w / 2 + sol, yer.orta.y() - yer.h / 2 + us
        y += {"ctr": (ic - toplam) / 2, "b": ic - toplam}.get(g_oku("anchor", "t"), 0)
        for i, (k, q) in enumerate(zip(L, gruplar)):
            y += q["once"] if i else 0
            kay = 0 if sar else (en - q["girinti"] - k.yazi["en"]) * {"orta": 0.5, "sag": 1}.get(q["hiza"], 0)
            p = yer.dondur(QPointF(x0 + q["girinti"] + kay + k.yazi["en"] / 2, y + k.yazi["yuk"] / 2))
            k.x, k.y, k.aci = p.x(), p.y(), (yer.aci + (180 if yer.dikey else 0)) % 360
            y += k.yazi["yuk"] + q["sonra"]
        L = [k for k in L if k.yazi["metin"].strip()]
        if len(L) > 1:
            self.grup += 1
            for k in L:
                k.grup = self.grup
        return L

    def bicim(self, rler, yazi_rengi):
        """[yazı tipi, boy (piksel), (renk, saydamlık), kalın, italik, harf aralığı (piksel), hepsi büyük mü]"""
        def oku(ad, ilk=None):
            return next((r.get(ad) for r in rler if r.get(ad) is not None), ilk)
        f = next((x.get("typeface") for r in rler if (x := r.find(f"{A}latin")) is not None), "+mn-lt")
        if f.startswith("+"):
            f = self.tipler.get(f[1:3], "")
        renk = None
        for i, r in enumerate(rler):
            d = self.dolgu([x for x in r if x.tag in (f"{A}solidFill", f"{A}gradFill")])
            if d and d.get("renk"):
                if d.get("gecis"):
                    self.rapor.yaz("Renk geçişli yazı tek renk oldu", self.no)
                renk = d["renk"]
                break
            if i == 0 and yazi_rengi:
                break
        if oku("u", "none") != "none" or oku("strike", "noStrike") != "noStrike":
            self.rapor.yaz("Altı ya da üstü çizili yazının çizgisi alınmadı", self.no)
        boy = int(oku("sz", 1800)) / 100 * self.o
        return [f, boy * (0.6 if int(oku("baseline", "0").rstrip("%")) else 1), renk or yazi_rengi or ("#" + self.renkler.get("tx1", "000000"), 1.0),
                oku("b") in ("1", "true"), oku("i") in ("1", "true"), int(oku("spc", 0)) / 100 * self.o, oku("cap") == "all"]


# ---------- PDF ----------

def _pdf(yol, rapor, ilerle):
    k = pdf.Kaynak(yol.read_bytes(), yol.stem)
    if len(k.boyutlar) > EN_COK:
        raise ValueError(f"PDF'te {len(k.boyutlar)} sayfa var; en çok {EN_COK} sayfa alınabilir.")
    (w, h), sayfalar = k.boyutlar[0], []
    bilgi, o = _bilgi(w, h)
    if any(abs(a - w) > 1 or abs(b - h) > 1 for a, b in k.boyutlar):
        rapor.notlar["Boyutu farklı sayfalar ilk sayfanın boyutuna sığdırıldı"] = Counter(i + 1 for i, (a, b) in enumerate(k.boyutlar) if abs(a - w) > 1 or abs(b - h) > 1)
    for i, (a, b) in enumerate(k.boyutlar):
        ilerle(i, len(k.boyutlar))
        s = min(bilgi["w"] / a, bilgi["h"] / b)
        M = QTransform(s, 0, 0, s, (bilgi["w"] - a * s) / 2, (bilgi["h"] - b * s) / 2)
        sayfalar.append(_pdf_sayfasi(k, i, M, bilgi, rapor))
    return {"bilgi": bilgi, "ana": [], "sayfalar": sayfalar}


def _yol_oku(say, al, G):
    """PDFium yolunun parçaları -> QPainterPath, sayfanın göründüğü ölçüde."""
    yol, egri, x, y = QPainterPath(), [], ctypes.c_float(), ctypes.c_float()
    for i in range(say):
        p = al(i)
        ham.FPDFPathSegment_GetPoint(p, x, y)
        q, tur = G.map(QPointF(x.value, y.value)), ham.FPDFPathSegment_GetType(p)
        if tur == ham.FPDF_SEGMENT_MOVETO:
            yol.moveTo(q)
        elif tur == ham.FPDF_SEGMENT_LINETO:
            yol.lineTo(q)
        elif tur == ham.FPDF_SEGMENT_BEZIERTO:
            egri.append(q)
            if len(egri) == 3:
                yol.cubicTo(*egri)
                egri = []
        if ham.FPDFPathSegment_GetClose(p):
            yol.closeSubpath()
    return yol


def _renk(al, o):
    r = [ctypes.c_uint(255) for _ in range(4)]
    if not al(o, *r):
        return None
    r = [min(x.value, 255) for x in r]
    return QColor(*r[:3]).name(), r[3] / 255


def _kirpilmis(o, M, kutu, sayfa):
    """Nesne, kırpma yolu yüzünden kutusundan küçük mü görünüyor? None: kırpılmıyor; QRectF: düz dikdörtgene; False: başka biçimde."""
    c, alan = ham.FPDFPageObj_GetClipPath(o), QRectF(sayfa)
    n = max(ham.FPDFClipPath_CountPaths(c), 0) if c else 0
    for i in range(n):
        yol = _yol_oku(ham.FPDFClipPath_CountPathSegments(c, i), lambda j, i=i: ham.FPDFClipPath_GetPathSegment(c, i, j), M)
        r = yol.boundingRect()
        if r.adjusted(-0.6, -0.6, 0.6, 0.6).contains(kutu.intersected(alan)) and _dikdortgen_mi(yol.translated(-r.topLeft()), r.width(), r.height()):
            continue
        if not _dikdortgen_mi(yol.translated(-r.topLeft()), r.width(), r.height()):
            return False
        alan = alan.intersected(r)
    return None if alan.adjusted(-0.6, -0.6, 0.6, 0.6).contains(kutu.intersected(sayfa)) else alan


def _pdf_ogeleri(s):
    """pdf._gez gibi, ama saydam formu da tek parça olarak verir: (yol, nesne, dönüşüm, tür)."""
    def ic(kap, onek, T_):
        for yol, o in pdf._nesneler(kap, onek):
            tur = ham.FPDFPageObj_GetType(o)
            if tur == ham.FPDF_PAGEOBJ_FORM and len(yol) < 4 and not ham.FPDFPageObj_HasTransparency(o):
                yield from ic(o, yol, pdf._matris(o) * T_)
            else:
                yield yol, o, T_, tur
    yield from ic(s, (), QTransform())


def _pdf_sayfasi(kaynak, no, M, bilgi, rapor):
    sayfa, satirlar = QRectF(0, 0, bilgi["w"], bilgi["h"]), kaynak.yazilar(no)
    satir_yeri = {y: i for i, q in enumerate(satirlar) for y in q["yollar"]}
    duz_resim = dict(kaynak.gorseller(no))
    ogeler, hepsi, konan, siyah = [], [], set(), {}  # ogeler: ("yazi", satır) / ("resim", ...) / ("yol", katman) / ("ham", yol)
    with pdf.KILIT:
        s = kaynak.pdf[no]
        G, t = pdf._gorunus(s), s.get_textpage()
        liste = list(_pdf_ogeleri(s))
        cok = sum(t == ham.FPDF_PAGEOBJ_PATH for *_, t in liste) > EN_COK_YOL
        for yol, o, T_, tur in liste:
            hepsi.append(yol)
            D = (T_ * G) * M
            if tur == ham.FPDF_PAGEOBJ_TEXT:
                if yol in satir_yeri:
                    i = satir_yeri[yol]
                    if not satirlar[i]["metin"].isprintable() or re.search("[\ue000-\uf8ff\ufffd]", satirlar[i]["metin"]):
                        ogeler.append(("ham", yol, "Harfleri dosyada tanımlı olmayan yazı görsel olarak geldi"))
                    elif i not in konan:
                        konan.add(i)
                        ogeler.append(("yazi", satirlar[i]))
                elif ham.FPDFTextObj_GetTextRenderMode(o) not in (3, 7) and pdf._metin_al(ham.FPDFTextObj_GetText, o, t).decode("utf-16-le", "replace").strip("\0 \r\n"):
                    ogeler.append(("ham", yol, "Eğik ya da özel yazı görsel olarak geldi, yazısı değişmez"))
                continue
            if tur == ham.FPDF_PAGEOBJ_IMAGE:
                kutu = M.mapRect(duz_resim[yol]) if yol in duz_resim else None
                alan = _kirpilmis(o, D, kutu, sayfa) if kutu else False
                if kutu and kutu.intersects(sayfa) and alan is not False:
                    ogeler.append(("resim", yol, kutu, alan))
                elif alan is False:
                    ogeler.append(("ham", yol, None))
                continue
            if tur == ham.FPDF_PAGEOBJ_PATH:
                k = _pdf_yolu(o, pdf._matris(o) * D, D, sayfa) if not cok else False
                if k is not None:
                    if k and k.vektor["dolgu"] == "#000000":
                        siyah[yol] = len(ogeler)
                    ogeler.append(("yol", k) if k else ("ham", yol, "Çok parçalı çizim tek görsel oldu" if cok else None))
                continue
            ogeler.append(("ham", yol, "Renk geçişi ya da saydam bölüm görsel olarak geldi"))
        t.close()
        s.close()
    # PDFium renk geçişli ve desenli dolguyu siyah bildirir: gerçekten siyah mı, çizdirip bakılır
    for yol in siyah if _renkli(kaynak, no, hepsi, list(siyah), M, bilgi) else ():
        if len(siyah) == 1 or _renkli(kaynak, no, hepsi, [yol], M, bilgi):
            ogeler[siyah[yol]] = ("ham", yol, "Renk geçişi ya da saydam bölüm görsel olarak geldi")
    L = []
    for tur, g in itertools.groupby(ogeler, key=lambda x: x[0]):
        g = list(g)
        if tur == "yazi":
            L += _paragraflar([q for _, q in g], M, rapor)
        elif tur == "yol":
            L += [k for _, k in g]
        elif tur == "resim":
            for _, yol, kutu, alan in g:
                try:
                    im = kaynak.gorsel(no, yol).convertToFormat(BICIM)
                except ValueError:
                    L += _ham_gorsel(kaynak, no, hepsi, [yol], M, bilgi)
                    continue
                if max(im.width(), im.height()) > EN_COK_KENAR:
                    im = im.scaled(EN_COK_KENAR, EN_COK_KENAR, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                if alan is not None:
                    k = kutu.intersected(alan)
                    if k.width() < 1 or k.height() < 1:
                        continue
                    ox, oy = im.width() / kutu.width(), im.height() / kutu.height()
                    im = im.copy(QRectF((k.x() - kutu.x()) * ox, (k.y() - kutu.y()) * oy, k.width() * ox, k.height() * oy).toAlignedRect().intersected(im.rect()))
                    kutu = k
                if not im.isNull():
                    L.append(_gorsel("Fotoğraf", im, kutu.center(), kutu.width(), kutu.height()))
        else:
            for ne in {n for *_, n in g if n}:
                rapor.yaz(ne, no + 1)
            L += _ham_gorsel(kaynak, no, hepsi, [y for _, y, _ in g], M, bilgi)
    ilk = L[0] if L else None
    if ilk and not ilk.yazi and ilk.opaklik == 1 and not (ilk.im and ilk.im.hasAlphaChannel() and ilk.im.pixelColor(0, 0).alpha() < 255):
        w, h = ilk.boyut()
        if ilk.matris().mapRect(QRectF(0, 0, w, h)).adjusted(-3, -3, 3, 3).contains(sayfa) and (ilk.im or _dolu(ilk, sayfa)):
            _zemin_yap(ilk)
            return L
    return [T.zemin(bilgi["w"], bilgi["h"], "#ffffff"), *L]


def _dolu(k, sayfa):
    return bool(k.vektor["dolgu"]) and all(k.isabet(q, 0) for q in (sayfa.center(), sayfa.topLeft() + QPointF(3, 3), sayfa.bottomRight() - QPointF(3, 3)))


def _pdf_yolu(o, M, D, sayfa):
    """Şekil katmanı; görünmüyorsa None, vektör olarak alınamıyorsa False. M: nesnenin, D: kırpma yolunun ölçüsünden belgeye."""
    mod, cizgi, kalinlik = ctypes.c_int(), ctypes.c_int(), ctypes.c_float()
    ham.FPDFPath_GetDrawMode(o, mod, cizgi)
    if not mod.value and not cizgi.value:
        return None
    yol = _yol_oku(ham.FPDFPath_CountSegments(o), lambda i: ham.FPDFPath_GetPathSegment(o, i), M)
    kutu = yol.boundingRect()
    if not kutu.adjusted(-1, -1, 1, 1).intersects(sayfa):
        return None
    dolgu = _renk(ham.FPDFPageObj_GetFillColor, o) if mod.value else None
    kalem = _renk(ham.FPDFPageObj_GetStrokeColor, o) if cizgi.value else None
    if mod.value and dolgu is None or cizgi.value and kalem is None:
        return False
    alan = _kirpilmis(o, D, kutu, sayfa)
    if alan is not None:
        if alan is False or kalem or not _dikdortgen_mi(yol.translated(-kutu.topLeft()), kutu.width(), kutu.height()):
            return False
        yol = QPainterPath()
        yol.addRect(kutu.intersected(alan))
    ham.FPDFPageObj_GetStrokeWidth(o, kalinlik)
    yollar = yoldan(yol)
    if not yollar or yol.boundingRect().isNull():
        return None
    if dolgu:
        for y in yollar:
            y["kapali"] = True
    k = vektor_katmani("Şekil", yollar, dolgu and dolgu[0], kalem and kalem[0], max(kalinlik.value * math.sqrt(abs(M.determinant())), 0.5) if kalem else 1)
    k.opaklik = (dolgu or kalem)[1]
    return k if k.opaklik > 0 else None


def _renkli(kaynak, no, hepsi, yollar, M, bilgi):
    """Bu nesnelerin çizimi siyahtan başka renk taşıyor mu?"""
    return any(dizi(k.im)[..., :3].max() > 12 for k in (_ham_gorsel(kaynak, no, hepsi, yollar, M, bilgi, 0.25) if yollar else ()))


def _ham_gorsel(kaynak, no, hepsi, yollar, M, bilgi, oran=1):
    """Yalnız verilen nesnelerin saydam zeminli resmi, boş kenarları kesilmiş."""
    olcek = min(M.m11() * (1.5 if max(bilgi["w"], bilgi["h"]) < 2600 else 1), EN_COK_KENAR / max(kaynak.boyutlar[no]))
    olcek, kalan = olcek * oran, set(yollar)
    with pdf.KILIT:
        s = kaynak.pdf[no]
        try:
            pdf._kaldir(s, [y for y in hepsi if y not in kalan])
            bit = s.render(scale=olcek, rev_byteorder=True, fill_color=(0, 0, 0, 0), maybe_alpha=False, force_bitmap_format=ham.FPDFBitmap_BGRA)
            a = bit.to_numpy().copy()
            bit.close()
        finally:
            s.close()
    x, y, w, h = cv2.boundingRect((a[..., 3] > 0).astype(np.uint8))
    if not w or not h:
        return []
    a = a[y:y + h, x:x + w].copy()
    im = QImage(a.data, w, h, a.strides[0], QImage.Format_RGBA8888).copy().convertToFormat(BICIM)
    r = M.mapRect(QRectF(x / olcek, y / olcek, w / olcek, h / olcek))
    return [_gorsel("Görsel", im, r.center(), r.width(), r.height())]


def _paragraflar(satirlar, M, rapor):
    """Alt alta duran, biçimi aynı satırlar tek yazı olur."""
    gruplar = []
    for q in satirlar:
        r = q["kutu"]
        for g in reversed(gruplar[-6:]):
            s = g[-1]
            a = s["kutu"]
            ara = q["taban"] - s["taban"]
            ayni = all(s[x] == q[x] for x in ("ad", "renk", "kalin", "italik")) and abs(s["boy"] - q["boy"]) < 0.05 * q["boy"]
            if ayni and 0.7 * q["boy"] < ara < 2.1 * q["boy"] and (len(g) == 1 or abs(ara - (s["taban"] - g[-2]["taban"])) < 0.12 * q["boy"]) and \
                    min(abs(a.left() - r.left()), abs(a.center().x() - r.center().x()), abs(a.right() - r.right())) < 0.35 * q["boy"]:
                g.append(q)
                break
        else:
            gruplar.append([q])
    L = []
    for g in gruplar:
        q, kutu = g[0], g[0]["kutu"]
        for s in g[1:]:
            kutu = kutu.united(s["kutu"])
        ad = re.sub(r"^[A-Z]{6}\+", "", q["ad"])
        # "PlayfairDisplay-BoldItalic" -> "Playfair Display"
        ad = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", re.split("[-,]", ad)[0])
        aileler = {a.replace(" ", "").lower(): a for a in QFontDatabase().families()}
        aile = aileler.get(ad.replace(" ", "").lower()) or pdf.yazi_tipi_bul(q["ad"], q["bayrak"])
        if aile.replace(" ", "").lower() not in ad.replace(" ", "").lower():
            rapor.tipler[ad or "adı yazmayan yazı tipi"] = aile
        o = M.m11()
        yay = {h: max(f(s["kutu"]) for s in g) - min(f(s["kutu"]) for s in g) for h, f in (("sol", QRectF.left), ("orta", lambda r: r.center().x()), ("sag", QRectF.right))}
        hiza = min(yay, key=lambda h: (yay[h] > 0.35 * q["boy"], ("sol", "orta", "sag").index(h) if yay[h] <= 0.35 * q["boy"] else yay[h])) if len(g) > 1 else "sol"
        k = _metin("\n".join(s["metin"].strip() for s in g), aile, q["boy"] * o, q["renk"], q["kalin"], q["italik"], 30000, hiza)
        olcu, en = QFontMetricsF(k._font()), kutu.width() * o
        gercek = max(olcu.horizontalAdvance(s["metin"].strip()) for s in g)
        oran = en / gercek if gercek else 1
        if 0.7 < oran < 0.97:  # daha geniş yazı tipi: satır aynı genişlikte kalsın
            k.yazi["boy"] = max(4, round(k.yazi["boy"] * oran))
        elif 1.03 < oran < 1.6:  # harf aralığı açılmış yazı
            n = max(len(s["metin"].strip()) for s in g)
            k.yazi["harf"] = round(min((en - gercek) / n / k.yazi["boy"] * 100, 100), 2)
        k.degisti()
        olcu = QFontMetricsF(k._font())
        if len(g) > 1:
            k.yazi["aralik"] = min(max(round((g[-1]["taban"] - q["taban"]) / (len(g) - 1) * o / olcu.height() * 100), 40), 300)
        k.yazi["en"] = max(4, max(olcu.horizontalAdvance(s["metin"].strip()) for s in g) + max(4, 0.1 * k.yazi["boy"]))
        _boy_yaz(k, k.yazi["boy"])
        fark = k.yazi["en"] - en
        sol = M.map(kutu.topLeft()).x() - fark * {"sol": 0, "orta": 0.5, "sag": 1}[hiza]
        k.x, k.y = sol + k.yazi["en"] / 2, M.map(QPointF(0, q["taban"])).y() - olcu.ascent() + k.yazi["yuk"] / 2
        L.append(k)
    return L
