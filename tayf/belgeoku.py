# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Word (DOCX), HTML, Markdown ve düz yazı belgelerini açar. Word gerekmez, ağa çıkılmaz, açılan dosyaya yazılmaz.

ac() bir Belge döndürür: bölümler (her biri bir QTextDocument) ve birebir çevrilemeyenlerin listesi.
kagit=True sayfa düzeni içindir: ölçüler Word'dekiyle aynı kalır, sıra numaraları yazı olarak dizilir.
kagit=False başka bir yazı biçimine çevirmek içindir: liste liste, başlık başlık olarak kalır."""
import base64
import io
import json
import posixpath
import re
import zipfile
from collections import Counter
from functools import lru_cache
from pathlib import Path
from urllib.parse import unquote, unquote_to_bytes, urlsplit
from xml.etree import ElementTree

import numpy as np
from PIL import Image, ImageOps
from PyQt5.QtCore import QSizeF, Qt, QUrl
from PyQt5.QtGui import (QBrush, QColor, QFont, QFontDatabase, QImage, QTextBlockFormat, QTextCharFormat, QTextCursor, QTextDocument, QTextFormat, QTextFrameFormat,
                         QTextImageFormat, QTextLength, QTextListFormat, QTextOption, QTextTableCellFormat, QTextTableFormat)

import pdf

UZANTILAR = (".docx", ".html", ".htm", ".md", ".markdown", ".txt")
W, R = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}", "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
A, WP = "{http://schemas.openxmlformats.org/drawingml/2006/main}", "{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}"
MC, M, V = "{http://schemas.openxmlformats.org/markup-compatibility/2006}", "{http://schemas.openxmlformats.org/officeDocument/2006/math}", "{urn:schemas-microsoft-com:vml}"
WPS = "{http://schemas.microsoft.com/office/word/2010/wordprocessingShape}"
KAT = 10.0  # kâğıt düzeninde 1 punto kaç birim: yazı ölçüsü tam sayıya yuvarlanınca satırlar kaymasın
EN_COK_XML, EN_COK_RESIM, EN_COK_METIN = 80 << 20, 200 << 20, 40 << 20
SAYFA_NO, SAYFA_SAYISI = "\ue000", "\ue001"  # üst ve alt bilgide, basılırken yerine sayı yazılır
CERCEVE, YUZEN = QTextFormat.UserProperty + 1, QTextFormat.UserProperty + 2  # paragrafın kenar çizgileri; sayfada serbest duran resimler
SONRAKIYLE, TABLO_USTU = QTextFormat.UserProperty + 3, QTextFormat.UserProperty + 4
SAYFA_PAYI = 6.0  # dizerken sayfaların arasında bırakılan boşluk, punto: komşu sayfanın ilk satırı bu sayfaya görünmeden yazılmasın
# Wingdings ve Symbol yazı tiplerinin sık kullanılan işaretleri
ISARET = {0xA7: "▪", 0xB7: "•", 0xFC: "✓", 0xFB: "✗", 0xFE: "☑", 0xFD: "☒", 0xA8: "◻", 0x6F: "□", 0x71: "❑", 0xD8: "➢", 0x76: "❖", 0xE0: "→", 0xDF: "←", 0x6E: "■", 0x6C: "●", 0x4A: "☺", 0x28: "☎", 0x2A: "✉"}
HIZA = {"center": Qt.AlignHCenter, "right": Qt.AlignRight, "end": Qt.AlignRight, "both": Qt.AlignJustify, "distribute": Qt.AlignJustify}
VURGU = {"yellow": "#ffff00", "green": "#00ff00", "cyan": "#00ffff", "magenta": "#ff00ff", "blue": "#0000ff", "red": "#ff0000", "darkBlue": "#000080", "darkCyan": "#008080",
         "darkGreen": "#008000", "darkMagenta": "#800080", "darkRed": "#800000", "darkYellow": "#808000", "darkGray": "#808080", "lightGray": "#c0c0c0", "black": "#000000", "white": "#ffffff"}


class Bolum:
    """Aynı sayfa düzenini kullanan parça. Ölçüler punto; belge birimi k katıdır."""

    def __init__(self, doc, k, en=595.3, boy=841.9, kenar=(72, 72, 72, 72)):
        self.doc, self.k, self.en, self.boy, self.kenar = doc, k, en, boy, list(kenar)  # kenar: sol, üst, sağ, alt
        self.sutun, self.sutun_ara, self.ust, self.alt, self.ust_uzak, self.alt_uzak = 1, 36.0, {}, {}, 36.0, 36.0
        self.ilk_farkli, self.no_bas, self.no_bicim, self.yuzenler = False, None, "decimal", []

    def ic(self):
        """Yazının dizildiği sütunun eni ve boyu."""
        sol, ust, sag, alt = self.kenar
        return max(40.0, (self.en - sol - sag - (self.sutun - 1) * self.sutun_ara) / self.sutun), max(40.0, self.boy - ust - alt)


class Belge:
    def __init__(self):
        self.bolumler, self.sayac, self.tipler, self.tek_cift = [], Counter(), {}, False

    def not_al(self, ne, n=1):
        self.sayac[ne] += n

    def notlar(self):
        return [f"{ne}{f' ({n} yerde)' if n > 1 else ''}." for ne, n in self.sayac.items()] + [f"Yazı tipi yok: {a}, yerine {b} kullanıldı." for a, b in sorted(self.tipler.items())]


@lru_cache(1)
def _aileler():
    return {a.lower(): a for a in QFontDatabase().families()}


ES = {"calibri": ("Carlito",), "cambria": ("Caladea",), "arial": ("Liberation Sans",), "times new roman": ("Liberation Serif",), "courier new": ("Liberation Mono",), "consolas": ("Courier New", "Liberation Mono"),
      "aptos": ("Calibri", "Carlito"), "aptos display": ("Calibri", "Carlito")}


def aile(ad, belge):
    """Bilgisayardaki yazı tipi; yoksa en yakını."""
    a = _aileler()
    if ad.lower() in a:
        return a[ad.lower()]
    if ad not in belge.tipler:
        belge.tipler[ad] = next((a[e.lower()] for e in ES.get(ad.lower(), ()) if e.lower() in a), None) or pdf.yazi_tipi_bul(ad)
    return belge.tipler[ad]


def qresim(veri, en_cok=0):
    """Resim baytları -> RGB ya da saydam QImage; açılamazsa None. en_cok: uzun kenarın sınırı."""
    try:
        with Image.open(io.BytesIO(veri)) as im:
            if im.format in ("WMF", "EMF"):
                im.load(200)  # yalnız Windows'ta açılır
            if im.width * im.height > 150e6:
                return None
            im = ImageOps.exif_transpose(im)
            saydam = im.mode in ("RGBA", "LA", "PA") or "transparency" in im.info
            im = im.convert("RGBA" if saydam else "RGB")
            if saydam and im.getextrema()[3][0] == 255:
                im, saydam = im.convert("RGB"), False
            if en_cok and max(im.size) > en_cok:
                im.thumbnail((en_cok, en_cok), Image.LANCZOS)
            return QImage(im.tobytes(), im.width, im.height, im.width * (4 if saydam else 3), QImage.Format_RGBA8888 if saydam else QImage.Format_RGB888).copy()
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        return None


def metin_coz(veri):
    """Baytlardan yazı: imzası olan, UTF-8 ya da eski Türkçe Windows."""
    if veri[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return veri.decode("utf-16", "replace")
    try:
        return veri.decode("utf-8-sig")
    except UnicodeDecodeError:
        return veri.decode("cp1254", "replace")


def ac(yol, kagit=True):
    yol = Path(yol)
    if yol.suffix.lower() != ".docx":
        return _yazi_ac(yol)
    try:
        return _Docx(yol, kagit).belge()
    except (zipfile.BadZipFile, KeyError, ElementTree.ParseError, IndexError, NotImplementedError, RuntimeError, AttributeError, TypeError) as e:
        raise ValueError("Word belgesi okunamadı: bozuk, parolalı ya da eski biçimde (.doc).") from e


# ---------- HTML, Markdown, düz yazı ----------

class _Yerel(QTextDocument):
    """Resimleri yalnız dosyanın içinden ve kendi klasöründen alır; ağa ve başka klasöre bakmaz."""

    def __init__(self, klasor, belge):
        super().__init__()
        self.klasor, self.belge = klasor.resolve(), belge

    def loadResource(self, tur, url):
        if tur != QTextDocument.ImageResource:
            return None
        ad, veri = url.toString(QUrl.FullyEncoded), None
        if ad.startswith("data:"):
            bas, _, govde = ad[5:].partition(",")
            try:
                veri = base64.b64decode(unquote(govde)) if bas.endswith(";base64") else unquote_to_bytes(govde)
            except ValueError:
                pass
        elif url.scheme() in ("", "file"):
            y = Path(url.toLocalFile() if url.scheme() else unquote(urlsplit(ad).path))
            try:
                y = (self.klasor / y).resolve()
                if y.is_relative_to(self.klasor) and y.is_file() and y.stat().st_size < EN_COK_RESIM:
                    veri = y.read_bytes()
            except (OSError, ValueError):
                pass
        im = veri and qresim(veri, 3000)
        if not im:
            self.belge.not_al("İnternetteki ya da bulunamayan görsel alınmadı")
            im = QImage(1, 1, QImage.Format_RGB888)
            im.fill(Qt.white)
        self.addResource(tur, url, im)
        return im


def _md_etiketleri(metin):
    """Qt, Markdown'ın içindeki kapanmayan HTML etiketinden (<br> gibi) sonraki bütün yazıyı yutar: etiketler kapatılır ya da atılır."""
    kod = r"(?ms)^(?: {4}|\t).*?$|^ {0,3}(`{3,}|~{3,}).*?(?:^ {0,3}\1[`~]*\s*?$|\Z)|(`+)(?!`).+?(?<!`)\2(?!`)"
    ara = re.compile(kod + r"|!\[\](?=\()|<!--.*?-->|<(/?)([a-zA-Z][a-zA-Z0-9]*)((?:\s[^<>]*?)?)\s*(/?)>|^ {0,3}\|?(?: *:?-+:? *\|)+(?: *:?-+:?)?[ \r]*$")
    say = Counter()
    for m in ara.finditer(metin):
        if m[4] and not m[6]:
            say[m[4].lower()] += -1 if m[3] else 1

    def degis(m):
        if m[4] is None:
            if re.fullmatch(r"[ |:\r-]+", m[0]) and "|" in m[0]:
                return re.sub("-+", "---", m[0])  # Qt 5.15.2 tablonun üç çizgiden kısa ayırıcısını tanımaz
            return "![görsel]" if m[0] == "![]" else "" if m[0].startswith("<!--") else m[0]  # Qt adsız görseli atlar
        ad = m[4].lower()
        if ad in ("br", "img", "hr", "input", "wbr"):
            return "" if m[3] or ad in ("input", "wbr") else f"<{ad}{m[5]} />"  # boşluksuz <br/> Qt 5.15.2'de yutulur
        return "" if say[ad] and not m[6] else m[0]
    return ara.sub(degis, metin)


def _yazi_ac(yol):
    veri, b, uz = yol.read_bytes(), Belge(), yol.suffix.lower()
    if len(veri) > EN_COK_METIN:
        raise ValueError("Dosya bu çevirici için çok büyük.")
    doc, k = _Yerel(yol.parent, b), QImage(1, 1, QImage.Format_RGB32).logicalDpiY() / 72
    doc.setDocumentMargin(0)
    f = QFont(aile("Consolas" if uz == ".txt" and "consolas" in _aileler() else "Arial", b))
    f.setPointSizeF(10 if uz == ".txt" else 11)
    doc.setDefaultFont(f)
    if uz in (".html", ".htm"):
        m = re.search(rb"charset\s*=\s*[\"']?([\w-]+)", veri[:4096], re.I)
        try:
            metin = veri.decode(m[1].decode()) if m else metin_coz(veri)
        except (LookupError, UnicodeDecodeError):
            metin = metin_coz(veri)
        doc.setHtml(metin)
    elif uz == ".txt":
        doc.setPlainText(metin_coz(veri).replace("\f", "\n"))
    else:
        doc.setMarkdown(_md_etiketleri(metin_coz(veri)))
    s = Bolum(doc, k)
    en = s.ic()[0] * k
    # sayfadan geniş resim küçülür; koyu temadan kalan açık renkli yazı kâğıtta görünmezdi, zemini de alınmaz
    for bas, son, bicim in [(p.position(), p.position() + p.length(), p.charFormat()) for p in parcalar(doc)]:
        if bicim.isImageFormat():
            r = bicim.toImageFormat()
            im = doc.resource(QTextDocument.ImageResource, QUrl(r.name()))
            w, h = (im.width(), im.height()) if im is not None and hasattr(im, "width") else (1, 1)
            gw = r.width() or (r.height() * w / max(h, 1) if r.height() else w)
            gh = r.height() or gw * h / max(w, 1)
            o = min(1, en / max(gw, 1), s.ic()[1] * k * 0.95 / max(gh, 1))
            r.setWidth(gw * o)
            r.setHeight(gh * o)
            c = QTextCursor(doc)
            c.setPosition(bas)
            c.setPosition(son, QTextCursor.KeepAnchor)
            c.setCharFormat(r)
    if uz in (".md", ".markdown"):  # Qt'nin Markdown'ı paragrafların arasını açmaz
        p = doc.begin()
        while p.isValid():
            f = p.blockFormat()
            if not p.textList() and not QTextCursor(p).currentTable():
                f.setBottomMargin(8 * k)
                if f.headingLevel():
                    f.setTopMargin(10 * k)
                QTextCursor(p).setBlockFormat(f)
            p = p.next()
    b.bolumler = [s]
    return b


def bloklar(doc):
    p = doc.begin()
    while p.isValid():
        yield p
        p = p.next()


def parcalar(blok_ya_doc):
    """Belgedeki ya da paragraftaki aynı biçimli yazı parçaları."""
    for b in bloklar(blok_ya_doc) if isinstance(blok_ya_doc, QTextDocument) else (blok_ya_doc,):
        i = b.begin()
        while not i.atEnd():
            if i.fragment().isValid():
                yield i.fragment()
            i += 1


# ---------- Word ----------

def _acik(e):
    """<w:b/> gibi aç/kapa ayar."""
    return e.get(f"{W}val") not in ("0", "false", "off", "none")


def _s(e, ad, yoksa=None):
    """1/20 puntoluk ölçü -> punto."""
    v = e.get(f"{W}{ad}") if e is not None else None
    try:
        return float(v) / 20
    except (TypeError, ValueError):
        return yoksa


def _renk(v):
    return f"#{v.lower()}" if v and re.fullmatch("[0-9A-Fa-f]{6}", v) else None


def _kenar(e):
    """Kenar çizgisi: (kalınlık punto, renk, stil) ya da None (yok)."""
    if e is None or e.get(f"{W}val") in (None, "nil", "none"):
        return None
    v = e.get(f"{W}val")
    return min(6.0, max(0.25, float(e.get(f"{W}sz") or 4) / 8)), _renk(e.get(f"{W}color")) or "#000000", v


def _roma(n):
    s = ""
    for d, h in ((1000, "m"), (900, "cm"), (500, "d"), (400, "cd"), (100, "c"), (90, "xc"), (50, "l"), (40, "xl"), (10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i")):
        s, n = s + h * (n // d), n % d
    return s


def sayi_yaz(n, bicim):
    n = max(0, n)
    if bicim in ("lowerLetter", "upperLetter") and n:
        s = chr(97 + (n - 1) % 26) * min(20, (n - 1) // 26 + 1)
        return s.upper() if bicim[0] == "u" else s
    if bicim in ("lowerRoman", "upperRoman") and n:
        s = _roma(min(n, 4999))
        return s.upper() if bicim[0] == "u" else s
    return f"{n:02d}" if bicim == "decimalZero" else "" if bicim == "none" else str(n)


class _Yer:
    """Yazının eklendiği yer. bos: imleç daha kullanılmamış bir paragrafta duruyor."""

    def __init__(self, imlec, parca, en, tablo=None):
        self.c, self.parca, self.en, self.tablo, self.bos, self.son, self.tablo_sonu = imlec, parca, en, tablo or ({}, {}), True, None, False
        self.hucre = None  # hücrenin biçimi, ilk paragrafının yazı biçiminde durur: o yazılırken korunur


class _Docx:
    def __init__(self, yol, kagit):
        self.z, self.kagit, self.b, self.agac = zipfile.ZipFile(yol), kagit, Belge(), {}
        self.adlar = set(self.z.namelist())
        self.k = KAT if kagit else QImage(1, 1, QImage.Format_RGB32).logicalDpiY() / 72
        self.stiller, self.stil_ara, self.sayaclar, self.listeler, self.dipler, self.resim_no, self.yuzenler = {}, {}, {}, {}, [], 0, []
        self.alanlar, self.bag = [], None  # iç içe alanlar: [komut, sonucu mu, bağlantı]

    # --- dosya ---

    def xml(self, ad):
        if ad not in self.agac:
            if self.z.getinfo(ad).file_size > EN_COK_XML:
                raise ValueError("Belge okunamayacak kadar büyük.")
            veri = self.z.read(ad)
            if b"<!DOCTYPE" in veri:  # Word yazmaz; iç içe varlıklarla belleği şişiren dosya
                raise ValueError("Word belgesi geçersiz.")
            self.agac[ad] = ElementTree.fromstring(veri)
        return self.agac[ad]

    def baglar(self, ad):
        """Parçanın ilişkileri: {kimlik: (tür, hedef, dışarıda mı)}."""
        kl, d = posixpath.split(ad)
        yol = posixpath.join(kl, "_rels", f"{d}.rels")
        if yol not in self.adlar:
            return {}
        return {r.get("Id"): (r.get("Type").rsplit("/", 1)[-1], *((r.get("Target"), True) if r.get("TargetMode") == "External" else
                              (posixpath.normpath(posixpath.join("/" + kl, r.get("Target"))).lstrip("/"), False))) for r in self.xml(yol)}

    def bagli(self, tur):
        ad = next((h for t, h, dis in self.baglar(self.ana).values() if t == tur and not dis), None)
        return ad if ad in self.adlar else None

    # --- belge ---

    def belge(self):
        self.ana = next((h for t, h, _ in self.baglar("").values() if t == "officeDocument"), "word/document.xml")
        self._stilleri_oku()
        self._listeleri_oku()
        ayar = self.bagli("settings")
        ayar = self.xml(ayar) if ayar is not None else ElementTree.Element("bos")
        self.b.tek_cift = ayar.find(f"{W}evenAndOddHeaders") is not None
        # Word iki paragrafın arasına büyük olan boşluğu koyar; eski belgede bu ayar varsa ikisini toplar
        self.topla = ayar.find(f"{W}compat/{W}doNotUseHTMLParagraphAutoSpacing") is not None
        # Word 2013'ten eski düzende tablonun kenarı değil yazısı paragrafla hizalanır
        self.eski = not any(e.get(f"{W}name") == "compatibilityMode" and int(e.get(f"{W}val")) >= 15 for e in ayar.iterfind(f"{W}compat/{W}compatSetting"))
        self.notlar = {}
        for tur, ad in (("footnotes", "footnote"), ("endnotes", "endnote")):
            if yol := self.bagli(tur):
                self.notlar[ad] = yol, {e.get(f"{W}id"): e for e in self.xml(yol).iterfind(f"{W}{ad}") if e.get(f"{W}type") in (None, "normal")}
        govde = self.xml(self.ana).find(f"{W}body")
        parcalar_, L = [], []
        for e in govde:
            if e.tag == f"{W}sectPr":
                parcalar_.append((L, e))
                L = []
                continue
            L.append(e)
            s = e.find(f"{W}pPr/{W}sectPr") if e.tag == f"{W}p" else None
            if s is not None:
                parcalar_.append((L, s))
                L = []
        if L or not parcalar_:
            parcalar_.append((L, ElementTree.Element("bos")))
        gruplar = []
        for L, s in parcalar_:
            d = self._duzen(s)
            tur = s.find(f"{W}type")
            if gruplar and (not self.kagit or tur is not None and tur.get(f"{W}val") == "continuous" and d["kagit"] == gruplar[-1][1]["kagit"]):
                if self.kagit and d["sutun"] != gruplar[-1][1]["sutun"]:
                    gruplar[-1][1]["sutun"] = 1, 0.0
                    self.b.not_al("Sayfa ortasında başlayan sütunlar tek sütun oldu")
                gruplar[-1][0].extend(L)
            else:
                gruplar.append((L, d))
        ust, alt = {}, {}
        for i, (L, d) in enumerate(gruplar):
            doc = self._yeni()
            s = Bolum(doc, self.k, *d["kagit"][:2], d["kagit"][2])
            (s.sutun, s.sutun_ara), s.ust_uzak, s.alt_uzak = d["sutun"], *d["kagit"][3]
            s.ilk_farkli, s.no_bas, s.no_bicim = d["ilk"], d["no"], d["bicim"]
            self.yuzenler = s.yuzenler
            en, boy = s.ic()
            self.sayfa_ic = en, boy
            y = _Yer(QTextCursor(doc), self.ana, en)
            self._govde(L, y)
            if i == len(gruplar) - 1:
                self._dipnotlar(y)
            self._bitir(y)
            if self.kagit:
                ust, alt = {**ust, **d["ust"]}, {**alt, **d["alt"]}
                genis = s.en - s.kenar[0] - s.kenar[2]
                s.ust, s.alt = ({k: self._bilgi(ad, genis) for k, ad in x.items()} for x in (ust, alt))
            self.b.bolumler.append(s)
        if not self.kagit and any(d["ust"] or d["alt"] for _, d in gruplar):
            self.b.not_al("Üst ve alt bilgi alınmadı")
        return self.b

    def _yeni(self):
        doc = QTextDocument()
        doc.setUndoRedoEnabled(False)
        doc.setDocumentMargin(0)
        doc.setUseDesignMetrics(True)
        o = doc.defaultTextOption()
        o.setTabStopDistance(35.4 * self.k)
        doc.setDefaultTextOption(o)
        return doc

    def _duzen(self, s):
        b, k, sut, no = (s.find(f"{W}{ad}") for ad in ("pgSz", "pgMar", "cols", "pgNumType"))
        kenar = tuple(max(0.0, abs(_s(k, ad, 72.0))) for ad in ("left", "top", "right", "bottom"))
        bag = self.baglar(self.ana)
        d = {"kagit": (min(4000.0, max(72.0, _s(b, "w", 595.3))), min(4000.0, max(72.0, _s(b, "h", 841.9))), kenar, (_s(k, "header", 36.0), _s(k, "footer", 36.0))), "sutun": (1, 0.0),
             "ilk": (t := s.find(f"{W}titlePg")) is not None and _acik(t), "no": None, "bicim": "decimal", "ust": {}, "alt": {}}
        if sut is not None and (n := int(sut.get(f"{W}num") or len(sut.findall(f"{W}col")) or 1)) > 1:
            d["sutun"] = min(n, 12), _s(sut, "space", 36.0)
        if no is not None:
            d["no"], d["bicim"] = int(no.get(f"{W}start")) if no.get(f"{W}start") else None, no.get(f"{W}fmt") or "decimal"
        for yer, ad in (("ust", "headerReference"), ("alt", "footerReference")):
            for r in s.iterfind(f"{W}{ad}"):
                _, hedef, dis = bag.get(r.get(f"{R}id"), (None, None, True))
                if not dis and hedef in self.adlar:
                    d[yer][r.get(f"{W}type") or "default"] = hedef
        return d

    def _bilgi(self, ad, en):
        """Üst ya da alt bilginin belgesi. Sayacı ve notları gövdeyi etkilemez."""
        doc, eski = self._yeni(), self.yuzenler
        self.yuzenler = []
        self.bilgide = True
        y = _Yer(QTextCursor(doc), ad, en)
        self._govde(list(self.xml(ad)), y)
        self._bitir(y)
        self.bilgide, self.yuzenler = False, eski
        doc.setTextWidth(en * self.k)
        return doc

    bilgide = False

    def _bitir(self, y):
        if y.bos and y.tablo_sonu:  # tablodan sonra Qt'nin koyduğu boş paragraf yer kaplamasın
            self._kucult(y.c)

    def _kucult(self, c):
        f, h = QTextBlockFormat(), QTextCharFormat()
        f.setLineHeight(1, QTextBlockFormat.FixedHeight)
        t = QFont(aile("Arial", self.b))
        t.setPixelSize(1)
        h.setFont(t)
        c.setBlockFormat(f)
        c.setBlockCharFormat(h)

    # --- stiller ---

    def _stilleri_oku(self):
        self.tema, self.varsayilan, self.temel = {}, {}, ({}, {})
        if t := self.bagli("theme"):
            for ad in ("major", "minor"):
                e = self.xml(t).find(f".//{A}{ad}Font/{A}latin")
                if e is not None and e.get("typeface"):
                    self.tema[ad] = e.get("typeface")
        if not (yol := self.bagli("styles")):
            return
        x = self.xml(yol)
        self.temel = self._p(x.find(f"{W}docDefaults/{W}pPrDefault/{W}pPr")), self._r(x.find(f"{W}docDefaults/{W}rPrDefault/{W}rPr"))
        for e in x.iterfind(f"{W}style"):
            self.stiller[e.get(f"{W}styleId")] = e
            if e.get(f"{W}default") in ("1", "true"):
                self.varsayilan[e.get(f"{W}type")] = e.get(f"{W}styleId")

    def stil(self, ad, _derin=0):
        """(paragraf, yazı) ayarları, dayandığı stillerle birlikte."""
        if ad not in self.stil_ara:
            e = self.stiller.get(ad)
            if e is None or _derin > 20:
                return {}, {}
            t = e.find(f"{W}basedOn")
            p, r = self.stil(t.get(f"{W}val"), _derin + 1) if t is not None else ({}, {})
            yp, yr = self._p(e.find(f"{W}pPr")), self._r(e.find(f"{W}rPr"))
            if "num" in yp and "seviye" not in yp:
                yp["num_stil"] = ad
            p = {**p, **yp, **({"sekme": {**p.get("sekme", {}), **yp["sekme"]}} if "sekme" in yp else {})}
            isim = (e.find(f"{W}name").get(f"{W}val") if e.find(f"{W}name") is not None else "").lower()
            if m := re.fullmatch(r"heading ([1-6])", isim):
                p["baslik"] = int(m[1])
            elif isim == "title":
                p["baslik"] = 1
            self.stil_ara[ad] = p, {**r, **yr}
        return self.stil_ara[ad]

    def _r(self, e):
        """Yazı ayarları."""
        d = {}
        for x in e if e is not None else ():
            t, v = x.tag.removeprefix(W), x.get(f"{W}val")
            if t in ("b", "i", "strike", "dstrike", "caps", "smallCaps", "vanish"):
                d["strike" if t == "dstrike" else t] = _acik(x)
            elif t == "u":
                d["u"] = v or "single"
            elif t == "color":
                d["renk"] = _renk(v)
            elif t == "highlight":
                d["vurgu"] = VURGU.get(v)
            elif t == "shd":
                d["zemin"] = _renk(x.get(f"{W}fill"))
            elif t == "sz":
                d["boy"] = min(400.0, max(1.0, float(v) / 2))
            elif t == "vertAlign":
                d["dik"] = v
            elif t == "spacing":
                d["aralik"] = _s(x, "val", 0.0)
            elif t == "rFonts":
                tm = x.get(f"{W}asciiTheme") or x.get(f"{W}hAnsiTheme") or ""
                ad = self.tema.get(tm[:5]) if tm else x.get(f"{W}ascii") or x.get(f"{W}hAnsi")
                if ad:
                    d["font"] = ad
            elif t == "rStyle":
                d["stil"] = v
        return d

    def _p(self, e):
        """Paragraf ayarları."""
        d = {}
        for x in e if e is not None else ():
            t, v = x.tag.removeprefix(W), x.get(f"{W}val")
            if t == "jc":
                d["hiza"] = v
            elif t == "ind":
                for ad, k in (("left", "sol"), ("start", "sol"), ("right", "sag"), ("end", "sag"), ("firstLine", "ilk")):
                    if (s := _s(x, ad)) is not None:
                        d[k] = s
                if (s := _s(x, "hanging")) is not None:
                    d["ilk"] = -s
            elif t == "spacing":
                for ad, k in (("before", "once"), ("after", "sonra")):
                    if (s := _s(x, ad)) is not None:
                        d[k] = s
                    if x.get(f"{W}{ad}Autospacing") in ("1", "true"):
                        d[k] = 14.0
                if x.get(f"{W}line"):
                    d["satir"] = float(x.get(f"{W}line")), x.get(f"{W}lineRule") or "auto"
            elif t in ("contextualSpacing", "pageBreakBefore", "keepNext"):
                d[t] = _acik(x)
            elif t == "shd":
                d["zemin"] = _renk(x.get(f"{W}fill"))
            elif t == "pBdr":
                d["kenar"] = {k: (*c, float(y.get(f"{W}space") or 1)) for k in ("top", "left", "bottom", "right") if (y := x.find(f"{W}{k}")) is not None and (c := _kenar(y))}
            elif t == "tabs":
                d["sekme"] = {_s(y, "pos", 0.0): (y.get(f"{W}val"), y.get(f"{W}leader")) for y in x}
            elif t == "numPr":
                n, l = x.find(f"{W}numId"), x.find(f"{W}ilvl")
                if n is not None:
                    d["num"] = n.get(f"{W}val")
                if l is not None:
                    d["seviye"] = min(8, int(l.get(f"{W}val")))
            elif t == "outlineLvl" and int(v) < 6:
                d["baslik"] = int(v) + 1
            elif t == "pStyle":
                d["stil"] = v
        return d

    # --- listeler ---

    def _listeleri_oku(self):
        """numId -> 9 seviye: {bas, bicim, metin, p, r, stil}."""
        self.liste_tanim = {}
        if not (yol := self.bagli("numbering")):
            return
        x = self.xml(yol)

        def seviye(e):
            def al(ad, yoksa=None):
                y = e.find(f"{W}{ad}")
                return y.get(f"{W}val") if y is not None else yoksa
            return {"bas": int(al("start", "1")), "bicim": al("numFmt", "decimal"), "metin": al("lvlText", "") or "", "p": self._p(e.find(f"{W}pPr")), "r": self._r(e.find(f"{W}rPr")),
                    "stil": al("pStyle"), "ara": al("suff", "tab"), "hiza": al("lvlJc", "left")}
        soyut = {e.get(f"{W}abstractNumId"): {int(l.get(f"{W}ilvl")): seviye(l) for l in e.iterfind(f"{W}lvl")} for e in x.iterfind(f"{W}abstractNum")}
        self.soyutu = {}
        for e in x.iterfind(f"{W}num"):
            no, ad = e.get(f"{W}numId"), e.find(f"{W}abstractNumId").get(f"{W}val")
            L = {k: dict(v) for k, v in soyut.get(ad, {}).items()}
            for o in e.iterfind(f"{W}lvlOverride"):
                i = int(o.get(f"{W}ilvl"))
                if (l := o.find(f"{W}lvl")) is not None:
                    L[i] = seviye(l)
                if (b := o.find(f"{W}startOverride")) is not None and i in L:
                    L[i]["bas"], L[i]["yeniden"] = int(b.get(f"{W}val")), True
            self.liste_tanim[no] = L
            self.soyutu[no] = ad

    def _sira(self, num, i):
        """Sayacı ilerletir: maddenin başına yazılacak yazı."""
        L, ad = self.liste_tanim[num], self.soyutu[num]
        s = self.sayaclar.setdefault(ad, {})  # aynı soyut listeyi kullananlar sayıyı sürdürür
        if any(l.get("yeniden") for l in L.values()) and num not in self.listeler:
            for j, l in L.items():
                if l.get("yeniden"):
                    s.pop(j, None)
            s["bas"] = {j: l["bas"] for j, l in L.items()}
        self.listeler.setdefault(num, {})
        bas = s.get("bas", {})
        s[i] = s[i] + 1 if i in s else bas.get(i, L[i]["bas"])
        for j in [j for j in s if isinstance(j, int) and j > i]:
            del s[j]
            for d in self.listeler.values():
                d.pop(j, None)
        l = L[i]
        if l["bicim"] == "bullet":
            return self._isaret(l["metin"], l["r"].get("font", ""))
        return re.sub("%([1-9])", lambda m: sayi_yaz(s.get(int(m[1]) - 1, L.get(int(m[1]) - 1, l)["bas"]), L.get(int(m[1]) - 1, l)["bicim"]), l["metin"])

    @staticmethod
    def _isaret(metin, font):
        if any(a in font.lower() for a in ("wingdings", "symbol", "webdings")) or any(0xF000 <= ord(h) <= 0xF0FF for h in metin):
            return "".join(ISARET.get(ord(h) & 0xFF, "•") if h.strip() else h for h in metin)
        return metin

    # --- gövde ---

    def _govde(self, L, y):
        for e in L:
            t = e.tag
            if t == f"{W}p":
                self._paragraf(e, y)
            elif t == f"{W}tbl":
                self._tablo(e, y)
            elif t == f"{W}sdt":
                self._govde(list(e.find(f"{W}sdtContent") if e.find(f"{W}sdtContent") is not None else ()), y)
            elif t in (f"{W}customXml", f"{W}ins", f"{W}moveTo"):
                self._govde(list(e), y)
            elif t == f"{MC}AlternateContent":
                for s in e:
                    self._govde(list(s), y)
                    break

    def _paragraf(self, e, y, ek_yazi=""):
        dogrudan = self._p(e.find(f"{W}pPr"))
        ad = dogrudan.get("stil", self.varsayilan.get("paragraph"))
        sp, sr = self.stil(ad)
        p = {**self.temel[0], **y.tablo[0], **sp}
        num = dogrudan.get("num", sp.get("num"))
        seviye = dogrudan.get("seviye", sp.get("seviye", 0))
        L = self.liste_tanim.get(num)
        if L and "num" not in dogrudan and "seviye" not in sp:
            seviye = next((i for i, l in L.items() if l["stil"] and l["stil"] in (ad, sp.get("num_stil"))), 0)
        madde = L[seviye] if L and seviye in L else None
        if madde:
            stilden = "num" not in dogrudan and "sol" in sp
            p.update({k: v for k, v in madde["p"].items() if not (stilden and k in ("sol", "ilk"))})
        sekme = {**p.get("sekme", {}), **dogrudan.get("sekme", {})}
        p.update(dogrudan)
        r = {**self.temel[1], **y.tablo[1], **sr}
        bicim, k = QTextBlockFormat(), self.k
        once, sonra = p.get("once", 0.0), p.get("sonra", 0.0)
        if p.get("contextualSpacing") and y.son and y.son[1] == ad:
            once = 0.0
        onceki = 0.0 if y.son is None or y.son[2] and y.son[1] == ad else y.son[0]
        ust = once + onceki if self.topla else max(once, onceki)
        bicim.setTopMargin(ust * k)
        y.son = sonra, ad, p.get("contextualSpacing", False)
        sol, ilk = p.get("sol", 0.0), p.get("ilk", 0.0)
        liste, metin = None, ""
        if madde:
            metin = self._sira(num, seviye)
            if not self.kagit and metin:
                liste = self._qliste(num, seviye, madde, metin)
        bicim.setLeftMargin(sol * k)
        bicim.setRightMargin(p.get("sag", 0.0) * k)
        if liste is None:
            bicim.setTextIndent(ilk * k)
        bicim.setAlignment(HIZA.get(p.get("hiza"), Qt.AlignLeft))
        if "satir" in p:
            v, kural = p["satir"]
            if kural == "auto":
                bicim.setLineHeight(v / 2.4, QTextBlockFormat.ProportionalHeight)
            else:
                bicim.setLineHeight(v / 20 * k, QTextBlockFormat.FixedHeight if kural == "exact" else QTextBlockFormat.MinimumHeight)
        if p.get("zemin"):
            bicim.setBackground(QColor(p["zemin"]))
        if p.get("kenar"):
            bicim.setProperty(CERCEVE, json.dumps(p["kenar"]))
        if p.get("baslik"):
            bicim.setHeadingLevel(p["baslik"])
        if self.kagit:
            bas = sol + ilk
            durak = [(konum - bas, tur, dolgu) for konum, (tur, dolgu) in sorted(sekme.items()) if tur not in ("clear", "bar") and konum > bas + 0.5]
            if ilk < 0 and not any(abs(d[0] + ilk) < 1 for d in durak):
                durak = sorted([*durak, (-ilk, "left", None)])
            T = {"right": QTextOption.RightTab, "end": QTextOption.RightTab, "center": QTextOption.CenterTab, "decimal": QTextOption.RightTab}
            bicim.setTabPositions([QTextOption.Tab(d * k, T.get(tur, QTextOption.LeftTab)) for d, tur, _ in durak])
            self.dolgular = [x for *_, x in durak]
        else:
            self.dolgular = []
        if p.get("pageBreakBefore") and self.kagit and not self.bilgide:
            bicim.setPageBreakPolicy(QTextFormat.PageBreak_AlwaysBefore)
        if p.get("keepNext"):
            bicim.setProperty(SONRAKIYLE, True)
        if y.bos:
            y.c.setBlockFormat(bicim)
        else:
            y.c.insertBlock(bicim)
        y.bos = y.tablo_sonu = False
        yazi = self._bicim({**r, **self._r(e.find(f"{W}pPr/{W}rPr"))})
        if y.hucre is not None:
            yazi.merge(y.hucre)
            y.hucre = None
        y.c.setBlockCharFormat(yazi)
        if liste is not None:
            liste.add(y.c.block()) if hasattr(liste, "add") else self._liste_ac(num, seviye, liste, y)
        self.sekme_no, self.kutular = 0, []
        if ek_yazi:
            y.c.insertText(ek_yazi, self._bicim({**r, "dik": "superscript"}))
        if metin and liste is None:
            f = {**r, **self._r(e.find(f"{W}pPr/{W}rPr")), **{a: b for a, b in madde["r"].items() if a != "font" or madde["bicim"] != "bullet"}}
            f.pop("u", None)
            y.c.insertText(metin + {"tab": "\t", "space": " "}.get(madde["ara"], ""), self._bicim(f))
            self.sekme_no += madde["ara"] == "tab"
        self._satir_ici(e, r, y)
        kutular, self.kutular = self.kutular, []
        for icerik in kutular:
            self._kutu(icerik, y)

    def _qliste(self, num, i, l, metin):
        """Başka biçime çevirirken madde: süren QTextList ya da yenisinin biçimi. Qt'nin yazamadığı numara (1.1 gibi) yazı olarak kalır (None)."""
        acik = self.listeler[num].get(i)
        if acik is not None:
            return acik
        f = QTextListFormat()
        f.setIndent(i + 1)
        if l["bicim"] == "bullet":
            f.setStyle((QTextListFormat.ListDisc, QTextListFormat.ListCircle, QTextListFormat.ListSquare)[i % 3])
            return f
        T = {"decimal": QTextListFormat.ListDecimal, "lowerLetter": QTextListFormat.ListLowerAlpha, "upperLetter": QTextListFormat.ListUpperAlpha,
             "lowerRoman": QTextListFormat.ListLowerRoman, "upperRoman": QTextListFormat.ListUpperRoman}
        m = re.fullmatch(rf"([^%]*)%{i + 1}([^%]*)", l["metin"])
        if not m or l["bicim"] not in T or self.sayaclar[self.soyutu[num]][i] != 1:
            return None
        f.setStyle(T[l["bicim"]])
        f.setNumberPrefix(m[1])
        f.setNumberSuffix(m[2])
        return f

    def _liste_ac(self, num, i, f, y):
        b = y.c.blockFormat()
        b.setLeftMargin(0)
        y.c.setBlockFormat(b)
        self.listeler[num][i] = y.c.createList(f)

    def _kutu(self, icerik, y):
        """Metin kutusu: yazının akışında çerçeveli tek hücre."""
        self.b.not_al("Metin kutusu yazının akışına alındı")
        f = QTextTableFormat()
        f.setBorder(0.75 * self.k)
        f.setBorderBrush(QBrush(QColor("#808080")))
        f.setBorderStyle(QTextFrameFormat.BorderStyle_Solid)
        f.setCellSpacing(0)
        f.setCellPadding(5 * self.k)
        t = y.c.insertTable(1, 1, f)
        ic = _Yer(t.cellAt(0, 0).firstCursorPosition(), y.parca, y.en - 10)
        eski, self.kutular = self.kutular, []
        self._govde(icerik, ic)
        self._bitir(ic)
        self.kutular = eski
        y.c = QTextCursor(y.c.document())
        y.c.setPosition(t.lastPosition() + 1)
        y.bos = y.tablo_sonu = True

    def _bicim(self, r):
        f = QTextCharFormat()
        if r.get("stil"):
            r = {**r, **self.stil(r["stil"])[1], **r.get("_dogrudan", {})}
        t = QFont(aile(r.get("font", "Times New Roman"), self.b))
        boy = r.get("boy", 10.0)
        if r.get("smallCaps"):
            t.setCapitalization(QFont.SmallCaps)
        if r.get("caps"):
            t.setCapitalization(QFont.AllUppercase)
        t.setPixelSize(max(1, round(boy * self.k))) if self.kagit else t.setPointSizeF(boy)
        t.setBold(bool(r.get("b")))
        t.setItalic(bool(r.get("i")))
        t.setStrikeOut(bool(r.get("strike")))
        if r.get("aralik"):
            t.setLetterSpacing(QFont.AbsoluteSpacing, r["aralik"] * self.k)
        f.setFont(t, QTextCharFormat.FontPropertiesSpecifiedOnly)
        if not self.kagit:  # sonradan yazılacak biçimde yalnız gerekenler dursun
            f = QTextCharFormat()
            f.setFontFamily(t.family())
            f.setFontPointSize(boy)
            if t.bold():
                f.setFontWeight(QFont.Bold)
            if t.italic():
                f.setFontItalic(True)
            if t.strikeOut():
                f.setFontStrikeOut(True)
            if t.capitalization() != QFont.MixedCase:
                f.setFontCapitalization(t.capitalization())
        u = r.get("u", "none")
        if u != "none":
            f.setUnderlineStyle({"dotted": QTextCharFormat.DotLine, "dash": QTextCharFormat.DashUnderline, "wave": QTextCharFormat.WaveUnderline}.get(u, QTextCharFormat.SingleUnderline))
        if r.get("renk"):
            f.setForeground(QColor(r["renk"]))
        if r.get("vurgu") or r.get("zemin"):
            f.setBackground(QColor(r.get("vurgu") or r["zemin"]))
        if r.get("dik") in ("superscript", "subscript"):
            f.setVerticalAlignment(QTextCharFormat.AlignSuperScript if r["dik"] == "superscript" else QTextCharFormat.AlignSubScript)
        return f

    def _satir_ici(self, e, r, y):
        for x in e:
            t = x.tag
            if t == f"{W}r":
                self._run(x, r, y)
            elif t == f"{W}hyperlink":
                eski, b = self.bag, self.baglar(y.parca).get(x.get(f"{R}id"))
                self.bag = b[1] if b and b[2] and re.match("(https?|mailto):", b[1], re.I) else None
                self._satir_ici(x, r, y)
                self.bag = eski
            elif t == f"{W}fldSimple":
                if not self._sayfa_alani(x.get(f"{W}instr") or "", r, y):
                    self._satir_ici(x, r, y)
            elif t in (f"{W}ins", f"{W}moveTo", f"{W}smartTag", f"{W}customXml", f"{W}dir", f"{W}bdo"):
                self._satir_ici(x, r, y)
            elif t == f"{W}sdt":
                if (ic := x.find(f"{W}sdtContent")) is not None:
                    self._satir_ici(ic, r, y)
            elif t in (f"{M}oMath", f"{M}oMathPara"):
                self.b.not_al("Denklem düz yazı oldu")
                y.c.insertText("".join(z.text or "" for z in x.iter(f"{M}t")), self._bicim({**r, "i": True, "font": "Cambria Math" if "cambria math" in _aileler() else r.get("font", "Arial")}))
            elif t == f"{MC}AlternateContent":
                self._secenek(x, r, y)

    def _sayfa_alani(self, komut, r, y):
        """Üst ve alt bilgideki sayfa numarası; yerine basılırken sayı gelir."""
        k = (komut.split() or [""])[0].upper()
        if not self.bilgide or k not in ("PAGE", "NUMPAGES", "SECTIONPAGES"):
            return False
        y.c.insertText(SAYFA_NO if k == "PAGE" else SAYFA_SAYISI, self._bicim(r))
        return True

    def _run(self, e, ust, y):
        rp = self._r(e.find(f"{W}rPr"))
        r = {**ust, **(self.stil(rp["stil"])[1] if "stil" in rp else {}), **rp}
        r.pop("stil", None)
        if r.get("vanish"):
            return
        bicim = None

        def yaz(metin, b=None):
            nonlocal bicim
            if b is None:
                if bicim is None:
                    bicim = self._bicim(r)
                    adres = self.bag or next((a[2] for a in reversed(self.alanlar) if a[2]), None)
                    if adres:
                        bicim.setAnchor(True)
                        bicim.setAnchorHref(adres)
                b = bicim
            y.c.insertText(metin, b)
        for x in e:
            t = x.tag.removeprefix(W)
            if t == "fldChar":
                k = x.get(f"{W}fldCharType")
                if k == "begin":
                    self.alanlar.append(["", False, None])
                elif k == "separate" and self.alanlar:
                    a = self.alanlar[-1]
                    a[1] = True
                    if m := re.search(r'HYPERLINK\s+"((?:https?|mailto):[^"]+)"', a[0], re.I):
                        a[2] = m[1]
                    a.append(self._sayfa_alani(a[0], r, y))
                elif k == "end" and self.alanlar:
                    a = self.alanlar.pop()
                    if not a[1]:
                        self._sayfa_alani(a[0], r, y)
                    if "FORMCHECKBOX" in a[0]:
                        yaz("☐")
                bicim = None
                continue
            if t == "instrText":
                if self.alanlar:
                    self.alanlar[-1][0] += x.text or ""
                continue
            if any(not a[1] or len(a) > 3 and a[3] for a in self.alanlar):
                continue  # alanın komutu ya da yerine sayı konan eski sonucu
            if t == "t":
                m = x.text or ""
                yaz(self._isaret(m, r.get("font", "")) if any(0xF000 <= ord(h) <= 0xF0FF for h in m) else m.replace("\n", " "))
            elif t in ("tab", "ptab"):
                b = None
                if self.sekme_no < len(self.dolgular) and self.dolgular[self.sekme_no] in ("dot", "middleDot", "hyphen", "underscore"):
                    b = self._bicim(r)
                    b.setUnderlineStyle(QTextCharFormat.SingleUnderline if self.dolgular[self.sekme_no] == "underscore" else QTextCharFormat.DotLine)
                self.sekme_no += 1
                yaz("\t", b)
            elif t in ("br", "cr"):
                if x.get(f"{W}type") in ("page", "column") and not self.bilgide:
                    if self.kagit and not y.c.currentTable():
                        b = QTextBlockFormat(y.c.blockFormat())
                        b.setPageBreakPolicy(QTextFormat.PageBreak_AlwaysBefore)
                        b.setTopMargin(0)
                        b.setTextIndent(0)
                        y.c.insertBlock(b)
                else:
                    yaz("\u2028")
                    self.sekme_no = 0
            elif t == "noBreakHyphen":
                yaz("\u2011")
            elif t == "softHyphen":
                yaz("\xad")
            elif t == "sym":
                kod = int(x.get(f"{W}char") or "0", 16)
                yaz(ISARET.get(kod & 0xFF, "•") if kod >= 0xF000 or "ingdings" in (x.get(f"{W}font") or "") else chr(kod) if kod else "")
            elif t in ("footnoteReference", "endnoteReference"):
                tur = t.removesuffix("Reference")
                yol, L = self.notlar.get(tur, ("", {}))
                if (n := L.get(x.get(f"{W}id"))) is not None:
                    self.dipler.append((yol, n))
                    yaz(str(len(self.dipler)), self._bicim({**r, "dik": "superscript"}))
            elif t in ("drawing", "pict", "object"):
                self._cizim(x, y)
            elif x.tag == f"{MC}AlternateContent":
                self._secenek(x, r, y)

    def _secenek(self, e, r, y):
        """Aynı çizimin yeni ve eski yazılışı; yalnız ilki alınır."""
        s = e.find(f"{MC}Choice")
        for x in s if s is not None else ():
            if x.tag == f"{W}drawing":
                self._cizim(x, y)
            elif x.tag == f"{W}r":
                self._run(x, r, y)

    # --- resim ---

    def _cizim(self, e, y):
        icerik = list(e.iter(f"{W}txbxContent"))
        if icerik:
            self.kutular += [list(k) for k in icerik]
        disi = [x for x in e.iter() if x.tag in (f"{A}blip", f"{V}imagedata")]
        if not disi:
            if not icerik:
                g = e.find(f".//{A}graphicData")
                self.b.not_al("Grafik alınmadı" if g is not None and "chart" in g.get("uri", "") else "Şema alınmadı" if g is not None and "diagram" in g.get("uri", "") else "Çizilmiş şekil alınmadı")
            return
        bag, yer = self.baglar(y.parca), e.find(f"{WP}anchor")
        kutu = yer if yer is not None else e.find(f"{WP}inline")
        for x in disi[:50]:
            _, hedef, dis = bag.get(x.get(f"{R}embed") or x.get(f"{R}id") or x.get(f"{R}link"), (None, None, True))
            im = None if dis or hedef not in self.adlar or self.z.getinfo(hedef).file_size > EN_COK_RESIM else qresim(self.z.read(hedef))
            if im is None:
                self.b.not_al("Açılamayan görsel alınmadı")
                continue
            w, h = im.width() * 0.75, im.height() * 0.75
            olcu = kutu.find(f"{WP}extent") if kutu is not None and len(disi) == 1 else None
            if olcu is not None:
                w, h = int(olcu.get("cx")) / 12700, int(olcu.get("cy")) / 12700
            elif x.tag == f"{V}imagedata" and (s := next((s for s in e.iter(f"{V}shape") if x in list(s)), None)) is not None:
                m = {k.strip(): v for k, _, v in (o.partition(":") for o in s.get("style", "").split(";"))}
                w, h = (float(q[1]) * {"pt": 1, "in": 72, "cm": 28.35, "mm": 2.835, "px": 0.75}[q[2]] if (q := re.fullmatch(r"([\d.]+)(pt|in|cm|mm|px)", m.get(ad, ""))) else z for ad, z in (("width", w), ("height", h)))
            if w <= 0 or h <= 0:
                continue
            kirp = e.find(f".//{A}srcRect") if len(disi) == 1 else None
            if kirp is not None and kirp.attrib:
                l, u, s, a = (min(0.95, max(0.0, int(kirp.get(k, "0").rstrip("%") or 0) / 1e5)) for k in "ltrb")
                if l + s < 0.98 and u + a < 0.98:
                    im = im.copy(round(l * im.width()), round(u * im.height()), max(1, round((1 - l - s) * im.width())), max(1, round((1 - u - a) * im.height())))
            o = 300 / 72 * max(w / im.width(), h / im.height())  # kâğıtta 300 dpi'den ayrıntılısı dosyayı şişirir
            if o < 0.8:
                im = im.scaled(max(1, round(im.width() * o)), max(1, round(im.height() * o)), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
            self._resim_koy(im, w, h, yer if len(disi) == 1 else None, y)

    def _resim_koy(self, im, w, h, yer, y):
        ad = f"resim-{self.resim_no}.png"
        self.resim_no += 1
        serbest = yer is not None and (yer.find(f"{WP}wrapNone") is not None or yer.get("behindDoc") == "1")
        if serbest and self.kagit and not self.bilgide:
            def konum(eksen):
                p = yer.find(f"{WP}position{eksen}")
                o, h_ = p.find(f"{WP}posOffset"), p.find(f"{WP}align")
                return p.get("relativeFrom"), int(o.text) / 12700 if o is not None else 0.0, h_.text if h_ is not None else None
            f = y.c.blockFormat()
            f.setProperty(YUZEN, json.dumps([*json.loads(f.property(YUZEN) or "[]"), len(self.yuzenler)]))
            y.c.setBlockFormat(f)
            self.yuzenler.append((im, w, h, konum("H"), konum("V"), yer.get("behindDoc") == "1"))
            return
        o = min(1.0, y.en / w, self.sayfa_ic[1] * 0.98 / h)
        w, h = w * o, h * o
        yasla = None
        if self.kagit and yer is not None and not serbest and yer.find(f"{WP}wrapTopAndBottom") is None and w < y.en * 0.8 and y.c.currentTable() is None:
            p = yer.find(f"{WP}positionH")
            k, a = p.find(f"{WP}posOffset"), p.find(f"{WP}align")
            sagda = a.text in ("right", "outside") if a is not None else int(k.text) / 12700 + w / 2 > y.en / 2
            yasla = QTextFrameFormat.FloatRight if sagda else QTextFrameFormat.FloatLeft
            if not im.hasAlphaChannel():  # yazı resme değmesin
                b = round(im.width() * 9 / w)
                g = QImage(im.width() + b, im.height(), im.format())
                g.fill(Qt.white)
                _kopyala(im, g, b if sagda else 0)
                im, w = g, w + 9
        f = QTextImageFormat()
        f.setName(ad)
        f.setWidth(w * self.k)
        f.setHeight(h * self.k)
        y.c.document().addResource(QTextDocument.ImageResource, QUrl(ad), im)
        y.c.insertImage(f, yasla) if yasla is not None else y.c.insertImage(f)

    # --- tablo ---

    def _tablo(self, e, y):
        if y.bos and y.tablo_sonu:  # art arda iki tablo
            self._kucult(y.c)
        tp, k = e.find(f"{W}tblPr"), self.k
        satirlar = [s for s in self._satirlari(e, "tr")]
        izgara = [max(3.0, _s(g, "w", 0.0) or 0.0) for g in e.iterfind(f"{W}tblGrid/{W}gridCol")]
        hucreler, n = [], len(izgara)
        for i, s in enumerate(satirlar):
            pr, sutun, L = s.find(f"{W}trPr"), 0, []
            if pr is not None and (g := pr.find(f"{W}gridBefore")) is not None:
                sutun = int(g.get(f"{W}val"))
            for h in self._satirlari(s, "tc"):
                hp = h.find(f"{W}tcPr")
                gen = hp.find(f"{W}gridSpan") if hp is not None else None
                gen = max(1, int(gen.get(f"{W}val"))) if gen is not None else 1
                dik = hp.find(f"{W}vMerge") if hp is not None else None
                L.append([h, hp, sutun, gen, None if dik is None else dik.get(f"{W}val") or "continue"])
                sutun += gen
            n = max(n, sutun)
            hucreler.append(L)
        if not satirlar or not n or n > 200:
            return
        izgara += [0.0] * (n - len(izgara))
        if not any(izgara):
            izgara = [y.en / n] * n
        izgara = [g or sum(izgara) / n for g in izgara]
        # hücrelerin kendi enleri ızgaradan farklıysa Word onları kullanır
        for L in hucreler:
            if len(L) == n and all(h[3] == 1 for h in L):
                enler = [_s(h[1].find(f"{W}tcW"), "w") if h[1] is not None and h[1].find(f"{W}tcW") is not None and h[1].find(f"{W}tcW").get(f"{W}type") == "dxa" else None for h in L]
                if all(enler):
                    izgara = enler
                break
        toplam = sum(izgara)
        gen = tp.find(f"{W}tblW") if tp is not None else None
        if gen is not None and gen.get(f"{W}type") == "pct" and (v := (gen.get(f"{W}w") or "0")).rstrip("%").replace(".", "").isdigit():
            hedef = y.en * (float(v[:-1]) / 100 if v.endswith("%") else float(v) / 5000)
            izgara = [g * hedef / toplam for g in izgara] if hedef else izgara
        if sum(izgara) > y.en + 20:
            izgara = [g * (y.en + (11 if y.c.currentTable() is None else 0)) / sum(izgara) for g in izgara]
        # stil: tablo stilinin tamamı, ilk satırı, bantları
        ad = tp.find(f"{W}tblStyle") if tp is not None else None
        ad = ad.get(f"{W}val") if ad is not None else self.varsayilan.get("table")
        zincir, x = [], ad
        while x in self.stiller and len(zincir) < 20:
            zincir.insert(0, self.stiller[x])
            t = self.stiller[x].find(f"{W}basedOn")
            x = t.get(f"{W}val") if t is not None else None
        kosullu = {}
        for st in zincir:
            kosullu.setdefault("", []).append(st)
            for q in st.iterfind(f"{W}tblStylePr"):
                kosullu.setdefault(q.get(f"{W}type"), []).append(q)
        bak = tp.find(f"{W}tblLook") if tp is not None else None
        bit = int(bak.get(f"{W}val") or "0", 16) if bak is not None and bak.get(f"{W}val") else 0

        def gorunur(ad_, b, ters=False):
            v = bak.get(f"{W}{ad_}") if bak is not None else None
            v = v in ("1", "true") if v is not None else bool(bit & b)
            return not v if ters else v
        ilk_s, son_s, ilk_k, son_k = gorunur("firstRow", 0x20), gorunur("lastRow", 0x40), gorunur("firstColumn", 0x80), gorunur("lastColumn", 0x100)
        yatay, dikey = gorunur("noHBand", 0x200, True), gorunur("noVBand", 0x400, True)

        def pay(kap, yoksa):
            d = dict(yoksa)
            for q in kap if kap is not None else ():
                t = {"start": "left", "end": "right"}.get(q.tag.removeprefix(W), q.tag.removeprefix(W))
                if q.get(f"{W}type") in (None, "dxa"):
                    d[t] = _s(q, "w", 0.0)
            return d
        paylar, sinir = {"left": 5.4, "right": 5.4, "top": 0.0, "bottom": 0.0}, {}
        for kap in [*(st.find(f"{W}tblPr") for st in zincir), tp]:
            if kap is not None:
                paylar = pay(kap.find(f"{W}tblCellMar"), paylar)
                for q in kap.find(f"{W}tblBorders") if kap.find(f"{W}tblBorders") is not None else ():
                    sinir[{"start": "left", "end": "right"}.get(q.tag.removeprefix(W), q.tag.removeprefix(W))] = _kenar(q)
        f = QTextTableFormat()
        f.setCellSpacing(0)
        f.setCellPadding(0)
        f.setBorder(0)
        f.setBorderCollapse(True)
        f.setColumnWidthConstraints([QTextLength(QTextLength.FixedLength, g * k) for g in izgara])
        jc = tp.find(f"{W}jc") if tp is not None else None
        if jc is not None and jc.get(f"{W}val") in ("center", "right", "end"):
            f.setAlignment(HIZA[jc.get(f"{W}val")])
        else:
            sol = _s(tp.find(f"{W}tblInd"), "w", 0.0) if tp is not None else 0.0
            f.setLeftMargin((sol - (paylar["left"] if self.eski and self.kagit else 0.0)) * k)
        baslik = 0
        for s in satirlar:
            if (q := s.find(f"{W}trPr/{W}tblHeader")) is None or not _acik(q):
                break
            baslik += 1
        f.setHeaderRowCount(min(baslik, len(satirlar) - 1))
        f.setTopMargin(k)  # bölündüğü sayfaların başındaki çizgi görünsün; Qt bu boşluğu her sayfada bırakır, paragraf arası bu yüzden ayrı tutulur
        if y.son:
            f.setProperty(TABLO_USTU, y.son[0] * k)
        m = len(satirlar)
        t = y.c.insertTable(m, n, f)
        for i, L in enumerate(hucreler):
            for h, hp, j, gen, dik in L:
                if dik == "continue" and i:
                    continue
                boy = 1
                while dik == "restart" and i + boy < m and any(q[2] == j and q[4] == "continue" for q in hucreler[i + boy]):
                    boy += 1
                if gen > 1 or boy > 1:
                    t.mergeCells(i, j, boy, gen)
                gecerli = [""]
                if yatay and not (ilk_s and i == 0):
                    gecerli.append("band1Horz" if (i - ilk_s) % 2 == 0 else "band2Horz")
                if dikey and not (ilk_k and j == 0):
                    gecerli.append("band1Vert" if (j - ilk_k) % 2 == 0 else "band2Vert")
                gecerli += [a for a, v in (("firstCol", ilk_k and j == 0), ("lastCol", son_k and j + gen == n), ("firstRow", ilk_s and i == 0), ("lastRow", son_s and i == m - 1)) if v]
                pp, rr, zemin, kenarlar, dikey_yer = {}, {}, None, {}, None
                for a in gecerli:
                    for st in kosullu.get(a, ()):
                        pp.update(self._p(st.find(f"{W}pPr")))
                        rr.update(self._r(st.find(f"{W}rPr")))
                        kp = st.find(f"{W}tcPr")
                        if kp is not None:
                            if (q := kp.find(f"{W}shd")) is not None:
                                zemin = _renk(q.get(f"{W}fill"))
                            for q in kp.find(f"{W}tcBorders") if kp.find(f"{W}tcBorders") is not None else ():
                                kenarlar[q.tag.removeprefix(W)] = _kenar(q)
                kf, hpay = QTextTableCellFormat(), paylar
                if hp is not None:
                    if (q := hp.find(f"{W}shd")) is not None:
                        zemin = _renk(q.get(f"{W}fill"))
                    for q in hp.find(f"{W}tcBorders") if hp.find(f"{W}tcBorders") is not None else ():
                        kenarlar[{"start": "left", "end": "right"}.get(q.tag.removeprefix(W), q.tag.removeprefix(W))] = _kenar(q)
                    hpay = pay(hp.find(f"{W}tcMar"), paylar)
                    dikey_yer = hp.find(f"{W}vAlign")
                if zemin:
                    kf.setBackground(QColor(zemin))
                if dikey_yer is not None:
                    kf.setVerticalAlignment({"center": QTextCharFormat.AlignMiddle, "bottom": QTextCharFormat.AlignBottom}.get(dikey_yer.get(f"{W}val"), QTextCharFormat.AlignTop))
                for yan, dista, ic, kur, stil_, firca in (
                        ("top", i == 0, "insideH", kf.setTopBorder, kf.setTopBorderStyle, kf.setTopBorderBrush),
                        ("bottom", i + boy == m, "insideH", kf.setBottomBorder, kf.setBottomBorderStyle, kf.setBottomBorderBrush),
                        ("left", j == 0, "insideV", kf.setLeftBorder, kf.setLeftBorderStyle, kf.setLeftBorderBrush),
                        ("right", j + gen == n, "insideV", kf.setRightBorder, kf.setRightBorderStyle, kf.setRightBorderBrush)):
                    q = kenarlar[yan] if yan in kenarlar else sinir.get(yan if dista else ic)
                    if q:
                        kur(q[0] * k)
                        stil_({"dashed": QTextFrameFormat.BorderStyle_Dashed, "dotted": QTextFrameFormat.BorderStyle_Dotted}.get(q[2], QTextFrameFormat.BorderStyle_Solid))
                        firca(QBrush(QColor(q[1])))
                ek = self._yukseklik(satirlar[i], h, pp, rr, L, boy)
                orta = dikey_yer is not None and dikey_yer.get(f"{W}val") == "center"
                kf.setLeftPadding(hpay["left"] * k)
                kf.setRightPadding(hpay["right"] * k)
                kf.setTopPadding((hpay["top"] + ek * orta / 2) * k)
                kf.setBottomPadding((hpay["bottom"] + ek * (1 - orta / 2)) * k)
                hucre = t.cellAt(i, j)
                kf.setTableCellRowSpan(boy)
                kf.setTableCellColumnSpan(gen)
                hucre.setFormat(kf)
                ic = _Yer(hucre.firstCursorPosition(), y.parca, max(10.0, sum(izgara[j:j + gen]) - hpay["left"] - hpay["right"]), (pp, rr))
                ic.hucre = kf
                self._govde(list(h), ic)
                self._bitir(ic)
        y.c = QTextCursor(y.c.document())
        y.c.setPosition(t.lastPosition() + 1)
        y.bos, y.tablo_sonu, y.son = True, True, (0.0, None, False)

    def _yukseklik(self, satir, h, pp, rr, L, boy):
        """Qt'de satırın en az yüksekliği verilemez: tek satırlık hücrelere eksik kalan boşluk eklenir."""
        q = satir.find(f"{W}trPr/{W}trHeight")
        if q is None or boy > 1:
            return 0.0
        def tahmin(x):
            s = 0.0
            for p in x.iterfind(f"{W}p"):
                d = self._p(p.find(f"{W}pPr"))
                sp, sr = self.stil(d.get("stil", self.varsayilan.get("paragraph")))
                d = {**self.temel[0], **pp, **sp, **d}
                r = {**self.temel[1], **rr, **sr, **self._r(p.find(f"{W}pPr/{W}rPr")), **self._r(p.find(f"{W}r/{W}rPr"))}
                v, kural = d.get("satir", (240, "auto"))
                s += r.get("boy", 10.0) * 1.2 * (v / 240 if kural == "auto" else 1) + d.get("once", 0) + d.get("sonra", 0)
                if len("".join(t.text or "" for t in p.iter(f"{W}t"))) > 60 or p.find(f".//{W}drawing") is not None:
                    return 1e9
            return s
        return max(0.0, min(800.0, _s(q, "val", 0.0)) - max(tahmin(x[0]) for x in L))

    @staticmethod
    def _satirlari(e, ad):
        """tr ya da tc'ler; içerik denetimlerinin (sdt) içindekiler de."""
        for x in e:
            if x.tag == f"{W}{ad}":
                yield x
            elif x.tag in (f"{W}sdt", f"{W}ins", f"{W}customXml"):
                yield from _Docx._satirlari(x.find(f"{W}sdtContent") if x.tag == f"{W}sdt" else x, ad)

    # --- dipnot ---

    def _dipnotlar(self, y):
        if not self.dipler:
            return
        self.b.not_al("Dipnotlar belgenin sonuna alındı")
        bas = ElementTree.fromstring(f'<w:p xmlns:w="{W[1:-1]}"><w:pPr><w:pBdr><w:bottom w:val="single" w:sz="4" w:color="808080"/></w:pBdr><w:spacing w:before="240" w:after="80"/></w:pPr></w:p>')
        self._paragraf(bas, y)
        i = 0
        while i < len(self.dipler):  # notun içinde başka not olabilir
            yol, n = self.dipler[i]
            i += 1
            y.parca = yol
            for j, p in enumerate(n.iterfind(f"{W}p")):
                self._paragraf(p, y, "" if j else f"{i} ")


# ---------- PDF ----------

def pdften(k, ilerle=lambda o: None):
    """PDF'in yazıları ve görselleri, sırayla akan bir belge olarak. PDF'te paragraf diye bir şey yoktur: satırların yerinden çıkarılır."""
    b, kat, no, dolu = Belge(), QImage(1, 1, QImage.Format_RGB32).logicalDpiY() / 72, 0, False
    b.not_al("Sayfa düzeni birebir değil: yazılar ve görseller sırayla dizildi")
    s = c = None
    for i, (en, boy) in enumerate(k.boyutlar):
        ilerle(i / len(k.boyutlar))
        satirlar = _pdf_satirlari(_pdf_yazilari(k, i))
        gorseller = [(y, r) for y, r in k.gorseller(i) if r.width() > 8 and r.height() > 8]
        dolu |= bool(satirlar)
        sol = min([l[0]["kutu"].left() for l in satirlar] + [en / 4])
        sag = max([l[-1]["kutu"].right() for l in satirlar] + [en * 3 / 4])
        yeni = s is None or abs(s.en - en) > 2 or abs(s.boy - boy) > 2
        if yeni:
            doc = QTextDocument()
            doc.setDocumentMargin(0)
            s = Bolum(doc, kat, en, boy, (max(20, min(sol, en / 4)), 36, max(20, min(en - sag, en / 4)), 28))
            b.bolumler.append(s)
            c = QTextCursor(doc)
        sayfa_basi, onceki = not yeni, None
        icerik = sorted([(_pdf_y(l), 0, l) for l in _pdf_paragraflari(satirlar, sag)] + [(r.top(), 1, (y, r)) for y, r in gorseller], key=lambda x: x[0]) if gorseller else [(0, 0, l) for l in _pdf_paragraflari(satirlar, sag)]
        for _, resim, x in icerik:
            f = QTextBlockFormat()
            if sayfa_basi:
                f.setPageBreakPolicy(QTextFormat.PageBreak_AlwaysBefore)
                sayfa_basi = False
            if resim:
                f.setAlignment(Qt.AlignHCenter if abs(x[1].center().x() - en / 2) < en * 0.05 else Qt.AlignLeft)
            else:
                ust = x[0][0]["kutu"].top()
                if onceki is not None and ust > onceki:
                    f.setTopMargin(min(24.0, 0.8 * (ust - onceki)) * kat)
                onceki = x[-1][-1]["kutu"].bottom()
                orta = all(abs(l[0]["kutu"].left() + l[-1]["kutu"].right() - en) < 8 and l[0]["kutu"].left() > sol + 12 for l in x)
                f.setAlignment(Qt.AlignHCenter if orta else Qt.AlignLeft)
                if not orta:
                    girinti = min(l[0]["kutu"].left() for l in x) - s.kenar[0]
                    f.setLeftMargin(girinti * kat if 0 < girinti < en * 0.3 else 0)  # daha sağdaki yazı girinti değil ikinci sütundur
                if _pdf_sekmeli(x[0]):
                    f.setTabPositions([QTextOption.Tab((q["kutu"].left() - x[0][0]["kutu"].left()) * kat, QTextOption.LeftTab) for o, q in zip(x[0], x[0][1:]) if q["kutu"].left() - o["kutu"].right() > 1.5 * q["boy"]])
            if s.doc.isEmpty() and c.position() == 0:
                c.setBlockFormat(f)
                c.setBlockCharFormat(QTextCharFormat())
            else:
                c.insertBlock(f, QTextCharFormat())
            if resim:
                try:
                    im = k.gorsel(i, x[0])
                except (ValueError, OSError, StopIteration, RuntimeError):
                    im = None
                if im is None or im.isNull():
                    b.not_al("Açılamayan görsel alınmadı")
                    continue
                ad, no = f"resim-{no}.png", no + 1
                s.doc.addResource(QTextDocument.ImageResource, QUrl(ad), im.convertToFormat(QImage.Format_RGBA8888 if im.hasAlphaChannel() else QImage.Format_RGB888))
                g, o = QTextImageFormat(), min(1.0, s.ic()[0] / x[1].width())
                g.setName(ad)
                g.setWidth(x[1].width() * o * kat)
                g.setHeight(x[1].height() * o * kat)
                c.insertImage(g)
                continue
            for n, l in enumerate(x):
                for j, p in enumerate(l):
                    metin = _Docx._isaret(p["metin"], "")
                    if j:
                        ara = p["kutu"].left() - l[j - 1]["kutu"].right()
                        metin = ("\t" if ara > 1.5 * p["boy"] else " " if ara > 0.12 * p["boy"] and not l[j - 1]["metin"].endswith(" ") and not metin.startswith(" ") else "") + metin
                    elif n:
                        son = x[n - 1][-1]["metin"]
                        if son.endswith(("\xad", "\x02")) or son.endswith("-") and son[-2:-1].isalpha() and metin[:1].islower():
                            c.deletePreviousChar()  # satır sonunda bölünen sözcük birleşir
                        elif not son.endswith(" "):
                            metin = " " + metin
                    c.insertText(metin, _pdf_bicimi(p))
    if not dolu:
        raise ValueError("Bu PDF'te yazı yok: sayfaları resim ya da taranmış olabilir.")
    return b


def _pdf_y(paragraf):
    return paragraf[0][0]["kutu"].top()


def _pdf_yazilari(k, i):
    """Sayfanın yazı parçaları. Harf harf yazılmış PDF'te sözcük araları, sayfanın harf sırasından alınır."""
    harfler, kutular = k.harfler(i)
    yer = np.array([(q.center().x(), q.center().y()) if q else (np.nan, np.nan) for q in kutular]).reshape(-1, 2)
    L = []
    for p in k.yazilar(i):
        q = p["kutu"].adjusted(-1, -0.2 * p["boy"], 1, 0.2 * p["boy"])
        n = np.flatnonzero((yer[:, 0] > q.left()) & (yer[:, 0] < q.right()) & (yer[:, 1] > q.top()) & (yer[:, 1] < q.bottom()))
        m = " ".join(harfler[n[0]:n[-1] + 1].split()) if len(n) else ""
        ayni = m and m.replace(" ", "") == p["metin"].replace(" ", "")
        L.append({**p, "metin": m + " " * p["metin"].endswith(" ")} if ayni else p)
    return L


def _pdf_satirlari(parcalar):
    """Art arda gelen aynı taban çizgisindeki parçalar bir satırdır."""
    L = []
    for p in parcalar:
        q = L[-1][-1] if L else None
        if q and abs(p["taban"] - q["taban"]) < 0.35 * max(p["boy"], q["boy"]) and p["kutu"].left() > q["kutu"].left():
            L[-1].append(p)
        elif q and p["boy"] < 0.8 * L[-1][0]["boy"] and L[-1][0]["kutu"].left() < p["kutu"].left() < q["kutu"].right() + 2 and abs(p["taban"] - L[-1][0]["taban"]) < 0.6 * L[-1][0]["boy"]:
            L[-1].append(p)  # sonradan yazılmış üst ya da alt simge
        else:
            L.append([p])
    return L


def _pdf_sekmeli(l):
    """Tablo satırı gibi, parçalarının arası açık satır."""
    return any(b["kutu"].left() - a["kutu"].right() > 1.5 * b["boy"] for a, b in zip(l, l[1:]))


def _pdf_paragraflari(satirlar, sag):
    """Altı üstüne aynı boyda gelen ve bir öncekini sağa dek doldurmuş satırlar aynı paragraftır."""
    L = []
    for l in satirlar:
        q, p = L[-1][-1] if L else None, l[0]
        if q and 0 < p["taban"] - q[0]["taban"] < 1.75 * p["boy"] and abs(p["boy"] - q[0]["boy"]) < 0.08 * p["boy"] and p["kalin"] == q[-1]["kalin"] \
                and p["kutu"].left() < L[-1][0][0]["kutu"].left() + 40 and max(m[-1]["kutu"].right() for m in L[-1]) - q[-1]["kutu"].right() < 6 * p["boy"] \
                and q[-1]["kutu"].right() > sag - (sag - p["kutu"].left()) * 0.55 and not re.match(r"([•▪◦‣●○■□–-]|\d{1,3}[.)]|[a-zçğıöşü][.)])\s", p["metin"]) and not _pdf_sekmeli(l) and not _pdf_sekmeli(q):
            L[-1].append(l)
        else:
            L.append([l])
    return L


def _pdf_bicimi(p):
    f = QTextCharFormat()
    f.setFontFamily(pdf.yazi_tipi_bul(p["ad"], p["bayrak"]))
    f.setFontPointSize(max(1.0, round(p["boy"] * 2) / 2))
    if p["kalin"]:
        f.setFontWeight(QFont.Bold)
    if p["italik"]:
        f.setFontItalic(True)
    if p["renk"] != "#000000":
        f.setForeground(QColor(p["renk"]))
    return f


def _kopyala(kaynak, hedef, x):
    """Aynı biçimli resmi satır satır yan boşluklu resmin içine koyar."""
    n = kaynak.depth() // 8
    a = np.frombuffer(kaynak.constBits().asarray(kaynak.sizeInBytes()), np.uint8).reshape(kaynak.height(), kaynak.bytesPerLine())[:, :kaynak.width() * n]
    p = hedef.bits()
    p.setsize(hedef.sizeInBytes())
    b = np.frombuffer(p, np.uint8).reshape(hedef.height(), hedef.bytesPerLine())
    b[:, x * n:(x + kaynak.width()) * n] = a


def sayfa_olcusu(s):
    """Bölümün belgesini sütun boyunda sayfalara dizer."""
    en, boy = s.ic()
    f, pay = s.doc.rootFrame().frameFormat(), SAYFA_PAYI * s.k
    if f.topMargin() != pay:
        f.setTopMargin(pay)
        f.setBottomMargin(pay)
        s.doc.rootFrame().setFrameFormat(f)
    s.doc.setPageSize(QSizeF(en * s.k, boy * s.k + 2 * pay))
