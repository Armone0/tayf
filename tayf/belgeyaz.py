# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Açılmış belgeyi (belgeoku.Belge) sayfaya dizip PDF yapar; HTML, Markdown, düz yazı ve Word (DOCX) olarak yazar."""
import base64
import ctypes
import io
import json
import math
import re
import zipfile
from xml.sax.saxutils import escape

import numpy as np
import pypdfium2 as pdfium
import pypdfium2.raw as ham
from PyQt5.QtCore import QBuffer, QIODevice, QMarginsF, QPointF, QRectF, QSizeF, Qt, QUrl
from PyQt5.QtGui import (QAbstractTextDocumentLayout, QColor, QFont, QFontInfo, QImage, QPageLayout, QPageSize, QPainter, QPalette, QPdfWriter, QPen, QTextCharFormat, QTextCursor,
                         QTextDocument, QTextFormat, QTextListFormat, QTextTable)

import belgeoku as B
import pdf

EN_COK_SAYFA = 3000


# ---------- sayfa düzeni ----------

def _hazirla(s):
    """Üst ve alt bilgi uzunsa kenar boşluğunu büyütür, başlığı sayfa sonunda yalnız bırakmaz."""
    ust = [d.size().height() / s.k for d in s.ust.values()]
    alt = [d.size().height() / s.k for d in s.alt.values()]
    if ust:
        s.kenar[1] = min(s.boy * 0.45, max(s.kenar[1], s.ust_uzak + max(ust)))
    if alt:
        s.kenar[3] = min(s.boy * 0.45, max(s.kenar[3], s.alt_uzak + max(alt)))
    B.sayfa_olcusu(s)
    _tablo_ustleri(s)
    L, H = s.doc.documentLayout(), s.doc.pageSize().height()
    bas, n = None, 0
    for b in B.bloklar(s.doc):
        f = b.blockFormat()
        kal = f.hasProperty(B.SONRAKIYLE) or f.headingLevel()
        if bas is not None and n < 100:
            y0, y1 = L.blockBoundingRect(bas).top(), L.blockBoundingRect(b)
            ilk = y1.top() + (b.layout().lineAt(0).rect().bottom() if b.layout().lineCount() else 0)
            if int(y0 / H) != int(max(y0, ilk - 1) / H) and y1.top() - y0 < H * 0.5 and y0 % H > H * 0.05:
                g = bas.blockFormat()
                g.setPageBreakPolicy(QTextFormat.PageBreak_AlwaysBefore)
                QTextCursor(bas).setBlockFormat(g)
                s.doc.setPageSize(QSizeF())  # Qt değişikliğin altını yarım diziyor: baştan dizdir
                B.sayfa_olcusu(s)
                bas, n = None, n + 1
        if not kal or QTextCursor(b).currentTable():
            bas = None
        elif bas is None:
            bas = b


def _tablo_ustleri(s):
    """Tek sayfaya sığan tabloyu üstündeki paragraftan ayırır; bölünen tabloda bu boşluk her sayfada yinelenirdi."""
    L, H, degisti = s.doc.documentLayout(), s.doc.pageSize().height(), False
    for t in s.doc.rootFrame().childFrames():
        f = t.frameFormat()
        ust = f.property(B.TABLO_USTU) or 0
        q = L.frameBoundingRect(t) if ust > f.topMargin() else None
        if q is not None and int(q.top() / H) == int((q.bottom() + ust) / H):
            f.setTopMargin(ust)
            t.setFrameFormat(f)
            degisti = True
    if degisti:
        s.doc.setPageSize(QSizeF())
        B.sayfa_olcusu(s)


def _sutun_sayisi(s):
    n = s.doc.pageCount()
    H = s.doc.pageSize().height()
    # sondaki boş paragraflar yüzünden açılan boş sayfa basılmaz
    b = s.doc.lastBlock()
    while n > 1 and b.isValid() and not b.text().strip("\u2028 ") and not b.blockFormat().hasProperty(B.YUZEN) and QTextCursor(b).currentTable() is None:
        b = b.previous()
    r = s.doc.documentLayout().blockBoundingRect(b) if b.isValid() else None
    return max(1, min(n, math.ceil((r.bottom() - 1) / H))) if r is not None else n


def _bilgi_sec(s, tur, sira, no, tek_cift):
    if s.ilk_farkli and sira == 0:
        return tur.get("first")
    return tur.get("even") if tek_cift and no % 2 == 0 else tur.get("default")


def _bilgi_ciz(c, doc, no, toplam, bicim):
    d = doc.clone()
    d.setUseDesignMetrics(True)
    for isaret, metin in ((B.SAYFA_NO, B.sayi_yaz(no, bicim)), (B.SAYFA_SAYISI, str(toplam))):
        while not (i := d.find(isaret)).isNull():
            i.insertText(metin, i.charFormat())
    d.setTextWidth(doc.textWidth())
    _doc_ciz(c, d, QRectF(0, 0, doc.textWidth(), d.size().height()))


def _doc_ciz(c, doc, r):
    L = doc.documentLayout()
    _kenarlar(c, doc, r)
    b = QAbstractTextDocumentLayout.PaintContext()
    b.palette.setColor(QPalette.Text, Qt.black)
    b.clip = r
    L.draw(c, b)
    for t in doc.rootFrame().childFrames():  # Qt, sayfada bölünen tablonun o sayfadaki alt çizgisini çizmez
        if isinstance(t, QTextTable):
            q, h = L.frameBoundingRect(t), t.cellAt(t.rows() - 1, 0).format().toTableCellFormat()
            if q.top() < r.bottom() - 1 < q.bottom() - 2 and h.bottomBorder() > 0:
                c.setPen(QPen(h.bottomBorderBrush(), h.bottomBorder()))
                x, y = q.left() + t.format().leftMargin(), r.bottom() - B.SAYFA_PAYI * B.KAT / 2 - t.format().topMargin()
                c.drawLine(QPointF(x, y), QPointF(x + sum(g.rawValue() for g in t.format().columnWidthConstraints()), y))


def _kenarlar(c, doc, r):
    """Paragrafların kenar çizgileri; aynı çizgili komşular tek kutu olur."""
    L, once = doc.documentLayout(), None
    kutular = []
    for b in B.bloklar(doc):
        v = b.blockFormat().property(B.CERCEVE)
        if v:
            f, q = b.blockFormat(), L.blockBoundingRect(b)
            q = QRectF(q.x() + min(f.leftMargin(), f.leftMargin() + f.textIndent()) if q.x() < f.leftMargin() - 1 else q.x(), q.y(), q.width(), q.height())
            if once == (v, f.leftMargin(), f.rightMargin()) and kutular[-1][0].bottom() <= q.top() + 1:
                kutular[-1][0] = kutular[-1][0].united(q)
            else:
                kutular.append([q, json.loads(v), doc.textWidth() if doc.pageSize().width() <= 0 else doc.pageSize().width(), f])
            once = v, f.leftMargin(), f.rightMargin()
        else:
            once = None
    for q, k, _, f in kutular:
        pay = {yan: (k[yan][3] + k[yan][0] / 2) * B.KAT if yan in k else 0 for yan in ("left", "top", "right", "bottom")}
        q = q.adjusted(-pay["left"], -pay["top"], pay["right"], pay["bottom"])
        if not q.intersects(r):
            continue
        if f.background().style() != Qt.NoBrush:
            c.fillRect(q, f.background())
        for yan, (kalin, renk, stil, _) in k.items():
            c.setPen(QPen(QColor(renk), kalin * B.KAT, {"dashed": Qt.DashLine, "dotted": Qt.DotLine}.get(stil, Qt.SolidLine), Qt.SquareCap))
            c.drawLine(*{"top": (q.topLeft(), q.topRight()), "bottom": (q.bottomLeft(), q.bottomRight()), "left": (q.topLeft(), q.bottomLeft()), "right": (q.topRight(), q.bottomRight())}[yan])


def _yuzen_yeri(s, y, sutun_x, blok_y):
    """Serbest duran resmin sayfadaki kutusu, punto."""
    _, w, h, (yx, ox, hx), (yy, oy, hy), _ = y
    sol, ust, sag, alt = s.kenar
    x0, x1 = {"page": (0, s.en), "leftMargin": (0, sol), "rightMargin": (s.en - sag, s.en), "margin": (sol, s.en - sag)}.get(yx, (sutun_x, sutun_x + s.ic()[0]))
    y0, y1 = {"page": (0, s.boy), "margin": (ust, s.boy - alt), "topMargin": (0, ust), "bottomMargin": (s.boy - alt, s.boy)}.get(yy, (blok_y, blok_y))
    x = {"center": (x0 + x1 - w) / 2, "right": x1 - w, "outside": x1 - w}.get(hx, x0) if hx else x0 + ox
    yk = {"center": (y0 + y1 - h) / 2, "bottom": y1 - h, "outside": y1 - h}.get(hy, y0) if hy else y0 + oy
    return QRectF(x, yk, w, h)


def sayfalar(belge):
    """Her sayfa için (bölüm, ciz(c)); ciz puntoyla çalışan boyacıya çizer."""
    for s in belge.bolumler:
        _hazirla(s)
    sayilar = [math.ceil(_sutun_sayisi(s) / s.sutun) for s in belge.bolumler]
    toplam, no, L = sum(sayilar), 0, []
    if toplam > EN_COK_SAYFA:
        raise ValueError(f"Belge {toplam} sayfa tutuyor; en çok {EN_COK_SAYFA} sayfa çevrilir.")
    for s, n in zip(belge.bolumler, sayilar):
        no = s.no_bas - 1 if s.no_bas is not None else no
        en, _ = s.ic()
        W, H = s.doc.pageSize().width(), s.doc.pageSize().height()
        yuzen, yer = {}, s.doc.documentLayout()
        for b in B.bloklar(s.doc) if s.yuzenler else ():
            for i in json.loads(b.blockFormat().property(B.YUZEN) or "[]"):
                y = yer.blockBoundingRect(b).top()
                yuzen.setdefault(int(y / H), []).append((s.yuzenler[i], y % H / s.k - B.SAYFA_PAYI))
        def sutun_x(j, s=s, en=en):
            return s.kenar[0] + j * (en + s.sutun_ara)
        for i in range(n):
            no += 1

            def ciz(c, s=s, i=i, no=no, W=W, H=H, yuzen=yuzen, sutun_x=sutun_x):
                bilgi = [(_bilgi_sec(s, t, i, no, belge.tek_cift), t is s.ust) for t in (s.ust, s.alt)]
                resimler = [(y, _yuzen_yeri(s, y, sutun_x(j), s.kenar[1] + by)) for j in range(s.sutun) for y, by in yuzen.get(i * s.sutun + j, ())]
                for y, r in resimler:
                    if y[5]:
                        c.drawImage(r, y[0])
                for doc, ustte in bilgi:
                    if doc is not None:
                        c.save()
                        c.translate(s.kenar[0], s.ust_uzak if ustte else s.boy - s.alt_uzak - doc.size().height() / s.k)
                        c.scale(1 / s.k, 1 / s.k)
                        _bilgi_ciz(c, doc, no, toplam, s.no_bicim)
                        c.restore()
                for j in range(s.sutun):
                    p = i * s.sutun + j
                    if p >= s.doc.pageCount():
                        break
                    c.save()
                    c.translate(sutun_x(j), s.kenar[1])
                    c.scale(1 / s.k, 1 / s.k)
                    pay = B.SAYFA_PAYI * s.k
                    c.translate(0, -p * H - pay)
                    r = QRectF(-20 * s.k, p * H + pay / 2, W + 40 * s.k, H - pay)
                    c.setClipRect(r.adjusted(-s.kenar[0] * s.k, 0, s.kenar[2] * s.k, 0))
                    _doc_ciz(c, s.doc, r)
                    c.restore()
                for y, r in resimler:
                    if not y[5]:
                        c.drawImage(r, y[0])
            L.append((s, ciz))
    return L


def pdf_bayt(belge, baslik="", ilerle=lambda o: None):
    L, t = sayfalar(belge), QBuffer()
    t.open(QIODevice.WriteOnly)
    w = QPdfWriter(t)
    w.setResolution(1200)
    w.setTitle(baslik)
    w.setCreator("Tayf")

    def kagit(s):
        w.setPageLayout(QPageLayout(QPageSize(QSizeF(s.en, s.boy), QPageSize.Point, "", QPageSize.ExactMatch), QPageLayout.Portrait, QMarginsF()))
    kagit(L[0][0])
    c = QPainter(w)
    try:
        for i, (s, ciz) in enumerate(L):
            ilerle(i / len(L))
            if i:
                kagit(s)
                w.newPage()
            c.save()
            c.scale(1200 / 72, 1200 / 72)
            ciz(c)
            c.restore()
    finally:
        c.end()
    return _gizlileri_at(bytes(t.data()))  # bağlantıları Qt kendisi tıklanır yapar


def _kirpma(o):
    """Nesnenin göründüğü dikey aralık (alt, üst), PDF ölçüsüyle; kırpılmıyorsa None."""
    k, x, y, son = ham.FPDFPageObj_GetClipPath(o), ctypes.c_float(), ctypes.c_float(), None
    for i in range(max(0, ham.FPDFClipPath_CountPaths(k))):
        Y = []
        for j in range(ham.FPDFClipPath_CountPathSegments(k, i)):
            ham.FPDFPathSegment_GetPoint(ham.FPDFClipPath_GetPathSegment(k, i, j), x, y)
            Y.append(y.value)
        if Y:
            son = (min(Y), max(Y)) if son is None else (max(son[0], min(Y)), min(son[1], max(Y)))
    return son


def _gizlileri_at(veri):
    """Qt, bölünen paragrafın komşu sayfadaki satırını da kırpıp yazar: görünmez ama kopyalayınca iki kez çıkar. Tamamı kırpılmış yazılar atılır."""
    with pdf.KILIT:
        d = pdfium.PdfDocument(veri)
        try:
            degisti = False
            for i in range(len(d)):
                s, L = d[i], []
                for n in range(ham.FPDFPage_CountObjects(s)):
                    o = ham.FPDFPage_GetObject(s, n)
                    if ham.FPDFPageObj_GetType(o) == ham.FPDF_PAGEOBJ_TEXT and (k := _kirpma(o)):
                        l, a, r, u = (ctypes.c_float() for _ in range(4))
                        ham.FPDFPageObj_GetBounds(o, l, a, r, u)
                        if a.value >= k[1] - 0.5 or u.value <= k[0] + 0.5:
                            L.append(o)
                if L:
                    once = s.render(scale=1).to_numpy().copy()
                    for o in L:
                        ham.FPDFPage_RemoveObject(s, o)
                        ham.FPDFPageObj_Destroy(o)
                    ham.FPDFPage_GenerateContent(s)
                    s.close()
                    s = d[i]
                    if np.abs(once.astype(np.int16) - s.render(scale=1).to_numpy()).max() > 8:
                        return veri  # görünüş korunmadı: iki kez çıkan satır daha zararsız
                    degisti = True
                s.close()
            if not degisti:
                return veri
            t = io.BytesIO()
            d.save(t)
            return t.getvalue()
        finally:
            d.close()


# ---------- yazı biçimleri ----------

def _resim_bayt(doc, ad, kalite=90):
    """(baytlar, uzantı, QImage) ya da None."""
    im = doc.resource(QTextDocument.ImageResource, QUrl(ad))
    if not isinstance(im, QImage):
        im = im.toImage() if hasattr(im, "toImage") else None
    if im is None or im.isNull() or im.width() * im.height() < 4:
        return None
    if im.hasAlphaChannel():
        t = QBuffer()
        t.open(QIODevice.WriteOnly)
        im.save(t, "PNG")
        return bytes(t.data()), "png", im
    return pdf._jpeg(im, kalite).getvalue(), "jpeg", im


def html(belge, baslik):
    """Tek dosya: resimler içine gömülür."""
    L = []
    for s in belge.bolumler:
        m = s.doc.toHtml()
        for ad in {p.charFormat().toImageFormat().name() for p in B.parcalar(s.doc) if p.charFormat().isImageFormat()}:
            r = _resim_bayt(s.doc, ad)
            if r and not ad.startswith("data:"):
                m = m.replace(f'src="{escape(ad, {chr(34): "&quot;"})}"', f'src="data:image/{r[1]};base64,{base64.b64encode(r[0]).decode()}"')
        L.append(re.sub(r"(?s)^.*?<body[^>]*>|</body>.*$", "", m))
    return (f'<!DOCTYPE html>\n<html lang="tr">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width">\n<title>{escape(baslik)}</title>\n'
            '<style>body { max-width: 48em; margin: 2em auto; padding: 0 1em; font-family: Arial, sans-serif; } img { max-width: 100%; height: auto; } table { border-collapse: collapse; }</style>\n'
            f'</head>\n<body>{"".join(L)}</body>\n</html>\n').encode("utf-8")


def _hucre_satiri(t, i, islev):
    """Tablonun satırı; birleşik hücrenin yazısı yalnız ilk yerinde durur."""
    L = []
    for j in range(t.columns()):
        h = t.cellAt(i, j)
        ilk = h.row() == i and h.column() == j
        L.append(" ".join(filter(None, (islev(b) for b in _hucre_bloklari(h)))) if ilk else "")
    return L


def _hucre_bloklari(h):
    b, son = h.firstCursorPosition().block(), h.lastCursorPosition().block().blockNumber()
    while b.isValid() and b.blockNumber() <= son:
        yield b
        b = b.next()


def _sirayla(doc):
    """Belgenin en üst düzeydeki parçaları: paragraf (QTextBlock) ya da tablo (QTextTable)."""
    b = doc.begin()
    while b.isValid():
        t = QTextCursor(b).currentTable()
        if t is None:
            yield b
            b = b.next()
            continue
        while isinstance(t.parentFrame(), QTextTable):
            t = t.parentFrame()
        yield t
        b = t.lastCursorPosition().block().next()


def _duz_metin(b):
    return "".join("" if p.charFormat().isImageFormat() else p.text() for p in B.parcalar(b)).replace("\u2028", "\n").replace("\ufffc", "").replace("\xad", "")


def metin(belge):
    L = []
    for s in belge.bolumler:
        for x in _sirayla(s.doc):
            if isinstance(x, QTextTable):
                L += ["\t".join(m.replace("\n", " ") for m in _hucre_satiri(x, i, _duz_metin)) for i in range(x.rows())] + [""]
            else:
                l = x.textList()
                ad = "" if l is None else ("• " if l.format().style() in (QTextListFormat.ListDisc, QTextListFormat.ListCircle, QTextListFormat.ListSquare) else l.itemText(x).strip() + " ")
                L.append("    " * (l.format().indent() - 1 if l else 0) + ad + _duz_metin(x))
    return re.sub("\n{4,}", "\n\n\n", "\n".join(L)).strip("\n") + "\n"


def _md_satir(b, baslik=False):
    s = ""
    for p in B.parcalar(b):
        f = p.charFormat()
        if f.isImageFormat():
            continue
        m = re.sub(r"([\\`*_\[\]<>|])", r"\\\1", p.text().replace("\xad", "")).replace("\u2028", "  \n")
        ic = m.strip()
        if not ic:
            s += m
            continue
        bas, son = m[:len(m) - len(m.lstrip())], m[len(m.rstrip()):]
        if f.fontFixedPitch():
            ic = f"`{p.text().strip()}`"
        if f.fontStrikeOut():
            ic = f"~~{ic}~~"
        if f.fontItalic():
            ic = f"*{ic}*"
        if f.fontWeight() > QFont.DemiBold - 1 and not baslik:
            ic = f"**{ic}**"
        if f.isAnchor() and f.anchorHref():
            ic = f"[{ic}](<{f.anchorHref()}>)"
        s += bas + ic + son
    return s.replace("****", "").strip()


def markdown(belge):
    L = []
    for s in belge.bolumler:
        onceki = False
        for x in _sirayla(s.doc):
            if isinstance(x, QTextTable):
                for i in range(x.rows()):
                    L.append("| " + " | ".join(m.replace("\n", " ") for m in _hucre_satiri(x, i, _md_satir)) + " |")
                    if i == 0:
                        L.append("|" + " --- |" * x.columns())
                L.append("")
                onceki = False
                continue
            l, d = x.textList(), x.blockFormat().headingLevel()
            m = _md_satir(x, bool(d))
            if not m:
                continue
            if l:
                nokta = l.format().style() in (QTextListFormat.ListDisc, QTextListFormat.ListCircle, QTextListFormat.ListSquare)
                L.append("    " * max(0, l.format().indent() - 1) + ("- " if nokta else f"{l.itemNumber(x) + 1}. ") + m)
            else:
                if onceki:
                    L.append("")
                L += [("#" * d + " " if d else "") + (re.sub(r"^(\d+)([.)])", r"\1\\\2", re.sub(r"^([#+-])", r"\\\1", m)) if not d else m), ""]
            onceki = bool(l)
    return "\n".join(L).strip("\n") + "\n"


# ---------- Word ----------

_AD = {"w": B.W[1:-1], "r": B.R[1:-1], "wp": B.WP[1:-1], "a": B.A[1:-1], "pic": "http://schemas.openxmlformats.org/drawingml/2006/picture"}
_ADLAR = " ".join(f'xmlns:{k}="{v}"' for k, v in _AD.items())
_BAS = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
_ILISKI = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_LISTE = {QTextListFormat.ListDecimal: "decimal", QTextListFormat.ListLowerAlpha: "lowerLetter", QTextListFormat.ListUpperAlpha: "upperLetter",
          QTextListFormat.ListLowerRoman: "lowerRoman", QTextListFormat.ListUpperRoman: "upperRoman"}
_SEKME = {1: "right", 2: "center"}
_XML_DISI = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")


def _x(m):
    return escape(_XML_DISI.sub("", m), {'"': "&quot;"})


class _DocxYaz:
    def __init__(self, belge):
        self.belge, self.iliski, self.resimler, self.listeler, self.baglar = belge, [], {}, {}, {}

    def twip(self, v):
        return round(v / self.k * 20)

    def govde(self):
        L = []
        for n, s in enumerate(self.belge.bolumler):
            self.s, self.k, self.doc = s, s.k, s.doc
            self.taban = s.doc.defaultFont()
            for x in _sirayla(s.doc):
                L.append(self.tablo(x) if isinstance(x, QTextTable) else self.paragraf(x))
            sol, ust, sag, alt = (round(v * 20) for v in s.kenar)
            sp = (f'<w:sectPr><w:pgSz w:w="{round(s.en * 20)}" w:h="{round(s.boy * 20)}"{" w:orient=" + chr(34) + "landscape" + chr(34) if s.en > s.boy else ""}/>'
                  f'<w:pgMar w:top="{ust}" w:right="{sag}" w:bottom="{alt}" w:left="{sol}" w:header="708" w:footer="708" w:gutter="0"/></w:sectPr>')
            L.append(sp if n == len(self.belge.bolumler) - 1 else f"<w:p><w:pPr>{sp}</w:pPr></w:p>")
        return f"{_BAS}<w:document {_ADLAR}><w:body>{''.join(L)}</w:body></w:document>"

    def paragraf(self, b):
        f, p = b.blockFormat(), []
        d, l = f.headingLevel(), b.textList()
        if d:
            p.append(f'<w:pStyle w:val="Heading{min(d, 6)}"/>')
        elif l:
            p.append('<w:pStyle w:val="ListParagraph"/>')
        if f.pageBreakPolicy() & QTextFormat.PageBreak_AlwaysBefore:
            p.append("<w:pageBreakBefore/>")
        if l:
            no = self.listeler.setdefault(l.objectIndex(), (len(self.listeler) + 1, l.format()))[0]
            p.append(f'<w:numPr><w:ilvl w:val="{min(8, max(0, l.format().indent() - 1))}"/><w:numId w:val="{no}"/></w:numPr>')
        if f.background().style() != Qt.NoBrush:
            p.append(f'<w:shd w:val="clear" w:color="auto" w:fill="{f.background().color().name()[1:].upper()}"/>')
        if f.tabPositions() and not l:  # Word sekmeyi satırın değil sayfanın başından ölçer
            p.append("<w:tabs>" + "".join(f'<w:tab w:val="{_SEKME.get(int(t.type), "left")}" w:pos="{self.twip(f.leftMargin() + t.position)}"/>' for t in f.tabPositions()) + "</w:tabs>")
        ek = f'w:before="{max(0, self.twip(f.topMargin()))}" w:after="{max(0, self.twip(f.bottomMargin()))}"'
        if f.lineHeightType() == f.ProportionalHeight and f.lineHeight():
            ek += f' w:line="{round(f.lineHeight() * 2.4)}" w:lineRule="auto"'
        p.append(f"<w:spacing {ek}/>")
        sol = self.twip(f.leftMargin() + f.indent() * self.doc.indentWidth()) if not l else 0
        if sol or f.rightMargin() or f.textIndent():
            t = self.twip(f.textIndent())
            p.append(f'<w:ind w:left="{max(0, sol)}" w:right="{max(0, self.twip(f.rightMargin()))}" ' + (f'w:firstLine="{t}"' if t >= 0 else f'w:hanging="{-t}"') + "/>")
        h = f.alignment() & Qt.AlignHorizontal_Mask
        jc = {int(Qt.AlignRight): "right", int(Qt.AlignHCenter): "center", int(Qt.AlignJustify): "both"}.get(int(h))
        if jc:
            p.append(f'<w:jc w:val="{jc}"/>')
        ic = "".join(self.parca(x, d) for x in B.parcalar(b))
        if f.hasProperty(QTextFormat.BlockTrailingHorizontalRulerWidth):
            p.insert(len(p) - (2 if jc else 1), '<w:pBdr><w:bottom w:val="single" w:sz="6" w:space="1" w:color="808080"/></w:pBdr>')
        return f"<w:p><w:pPr>{''.join(p)}</w:pPr>{ic}</w:p>"

    def parca(self, x, baslik):
        f = x.charFormat()
        if f.isImageFormat():
            return self.resim(f.toImageFormat()) * x.length()
        t, r = f.font(), []
        aile = QFontInfo(t).family() if not f.fontFamily() else f.fontFamily().split(",")[0].strip("'\" ")
        if not baslik or f.hasProperty(QTextFormat.FontFamily):
            r.append(f'<w:rFonts w:ascii="{_x(aile)}" w:hAnsi="{_x(aile)}" w:cs="{_x(aile)}"/>')
        if t.bold():
            r.append("<w:b/>")
        if t.italic():
            r.append("<w:i/>")
        if t.capitalization() == QFont.AllUppercase:
            r.append("<w:caps/>")
        if t.capitalization() == QFont.SmallCaps:
            r.append("<w:smallCaps/>")
        if t.strikeOut():
            r.append("<w:strike/>")
        if f.foreground().style() != Qt.NoBrush and not f.isAnchor():
            r.append(f'<w:color w:val="{f.foreground().color().name()[1:].upper()}"/>')
        elif f.isAnchor() and f.anchorHref():
            r.append('<w:color w:val="0563C1"/>')
        boy = f.fontPointSize() or (f.intProperty(QTextFormat.FontPixelSize) * 0.75 if f.hasProperty(QTextFormat.FontPixelSize) else 0)
        ayar = f.intProperty(QTextFormat.FontSizeAdjustment)
        if not boy and not baslik:
            boy = self.taban.pointSizeF() * {-2: 0.67, -1: 0.83, 1: 1.2, 2: 1.5, 3: 2.0}.get(ayar, 1)
        if boy:
            r.append(f'<w:sz w:val="{round(boy * 2)}"/>')
        if t.underline() or f.underlineStyle() != QTextCharFormat.NoUnderline or f.isAnchor() and f.anchorHref():
            r.append('<w:u w:val="single"/>')
        if f.background().style() != Qt.NoBrush:
            r.append(f'<w:shd w:val="clear" w:color="auto" w:fill="{f.background().color().name()[1:].upper()}"/>')
        dik = f.verticalAlignment()
        if dik in (QTextCharFormat.AlignSuperScript, QTextCharFormat.AlignSubScript):
            r.append(f'<w:vertAlign w:val="{"superscript" if dik == QTextCharFormat.AlignSuperScript else "subscript"}"/>')
        ic = ""
        for p in re.split("([\t\u2028\n])", x.text()):
            ic += "<w:tab/>" if p == "\t" else "<w:br/>" if p in ("\u2028", "\n") else f'<w:t xml:space="preserve">{_x(p)}</w:t>' if p else ""
        s = f"<w:r><w:rPr>{''.join(r)}</w:rPr>{ic}</w:r>"
        if f.isAnchor() and re.match("(https?|mailto):", f.anchorHref(), re.I):
            no = self.baglar.get(f.anchorHref())
            if not no:
                no = self.baglar[f.anchorHref()] = self.bagla("hyperlink", f.anchorHref(), True)
            return f'<w:hyperlink r:id="{no}">{s}</w:hyperlink>'
        return s

    def bagla(self, tur, hedef, dis=False):
        self.iliski.append((f"rId{len(self.iliski) + 10}", tur, hedef, dis))
        return self.iliski[-1][0]

    def resim(self, f):
        ad = id(self.doc), f.name()
        if ad not in self.resimler:
            r = _resim_bayt(self.doc, f.name())
            self.resimler[ad] = r and (self.bagla("image", f"media/resim{len(self.resimler) + 1}.{r[1]}"), *r)
        if not self.resimler[ad]:
            return ""
        no, _, _, im = self.resimler[ad]
        w = f.width() or im.width()
        h = f.height() or w * im.height() / im.width()
        w, h = round(w / self.k * 12700), round(h / self.k * 12700)
        self.resim_no = n = getattr(self, "resim_no", 0) + 1
        return (f'<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="{w}" cy="{h}"/><wp:docPr id="{n}" name="Resim {n}"/>'
                f'<a:graphic><a:graphicData uri="{_AD["pic"]}"><pic:pic><pic:nvPicPr><pic:cNvPr id="{n}" name="Resim {n}"/><pic:cNvPicPr/></pic:nvPicPr>'
                f'<pic:blipFill><a:blip r:embed="{no}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill><pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{w}" cy="{h}"/></a:xfrm>'
                '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r>')

    def tablo(self, t):
        n, f = t.columns(), t.format()
        ic, K = self.s.ic()[0], f.columnWidthConstraints()
        enler = [K[j].rawValue() / self.k if j < len(K) and K[j].type() == K[j].FixedLength else K[j].rawValue() / 100 * ic if j < len(K) and K[j].type() == K[j].PercentageLength else 0 for j in range(n)]
        if not all(enler):
            enler = self._enler(t, ic)
        kenarli = f.border() > 0 or not any(t.cellAt(i, j).format().toTableCellFormat().hasProperty(QTextFormat.TableCellTopBorder) for i in range(min(3, t.rows())) for j in range(n))
        kenar = "".join(f'<w:{y} w:val="single" w:sz="4" w:space="0" w:color="808080"/>' for y in ("top", "left", "bottom", "right", "insideH", "insideV")) if kenarli else ""
        s = f'<w:tbl><w:tblPr><w:tblW w:w="0" w:type="auto"/>{f"<w:tblBorders>{kenar}</w:tblBorders>" if kenar else ""}<w:tblLayout w:type="fixed"/></w:tblPr><w:tblGrid>'
        s += "".join(f'<w:gridCol w:w="{round(e * 20)}"/>' for e in enler) + "</w:tblGrid>"
        for i in range(t.rows()):
            s += "<w:tr>" + ("<w:trPr><w:tblHeader/></w:trPr>" if i < f.headerRowCount() else "")
            j = 0
            while j < n:
                h = t.cellAt(i, j)
                gen, hf = h.columnSpan(), h.format().toTableCellFormat()
                p = f'<w:tcW w:w="{round(sum(enler[j:j + gen]) * 20)}" w:type="dxa"/>' + (f'<w:gridSpan w:val="{gen}"/>' if gen > 1 else "")
                if h.rowSpan() > 1:
                    p += '<w:vMerge w:val="restart"/>' if h.row() == i else "<w:vMerge/>"
                if not kenarli:
                    ks = [(y, b, r) for y, b, r in (("top", hf.topBorder(), hf.topBorderBrush()), ("left", hf.leftBorder(), hf.leftBorderBrush()),
                                                    ("bottom", hf.bottomBorder(), hf.bottomBorderBrush()), ("right", hf.rightBorder(), hf.rightBorderBrush())) if b > 0]
                    if ks:
                        p += "<w:tcBorders>" + "".join(f'<w:{y} w:val="single" w:sz="{max(2, round(b / self.k * 8))}" w:space="0" w:color="{r.color().name()[1:].upper()}"/>' for y, b, r in ks) + "</w:tcBorders>"
                if hf.background().style() != Qt.NoBrush:
                    p += f'<w:shd w:val="clear" w:color="auto" w:fill="{hf.background().color().name()[1:].upper()}"/>'
                L = []
                if h.row() == i:
                    atla = -1
                    for b in _hucre_bloklari(h):
                        if b.blockNumber() <= atla:
                            continue
                        ict = QTextCursor(b).currentTable()
                        if ict is not None and ict.objectIndex() != t.objectIndex():
                            while ict.parentFrame() is not None and isinstance(ict.parentFrame(), QTextTable) and ict.parentFrame().objectIndex() != t.objectIndex():
                                ict = ict.parentFrame()
                            L.append(self.tablo(ict))
                            atla = ict.lastCursorPosition().block().blockNumber()
                        else:
                            L.append(self.paragraf(b))
                if not L or L[-1].endswith("</w:tbl>"):
                    L.append("<w:p/>")
                s += f"<w:tc><w:tcPr>{p}</w:tcPr>{''.join(L)}</w:tc>"
                j = max(j + 1, h.column() + gen)
            s += "</w:tr>"
        return s + "</w:tbl>"

    @staticmethod
    def _enler(t, ic):
        """Eni verilmemiş tabloda sütunlar yazılarının uzunluğuna göre paylaşır."""
        n = t.columns()
        u = [4.0] * n
        for i in range(min(200, t.rows())):
            for j in range(n):
                h = t.cellAt(i, j)
                if h.columnSpan() == 1:
                    u[j] = max(u[j], min(60, max(len(b.text()) for b in _hucre_bloklari(h)) + 3))
        o = min(1.0, ic / (sum(u) * 6))
        return [x * 6 * o for x in u]

    def bayt(self):
        govde = self.govde()
        stil = "".join(f'<w:style w:type="paragraph" w:styleId="Heading{i}"><w:name w:val="heading {i}"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:qFormat/>'
                       f'<w:pPr><w:keepNext/><w:outlineLvl w:val="{i - 1}"/></w:pPr><w:rPr><w:b/><w:sz w:val="{b}"/></w:rPr></w:style>' for i, b in enumerate((40, 32, 28, 24, 22, 22), 1))
        d = {"word/styles.xml": f'{_BAS}<w:styles {_ADLAR}><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/><w:sz w:val="22"/><w:lang w:val="tr-TR"/>'
             '</w:rPr></w:rPrDefault><w:pPrDefault/></w:docDefaults><w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/></w:style>'
             f'<w:style w:type="paragraph" w:styleId="ListParagraph"><w:name w:val="List Paragraph"/><w:basedOn w:val="Normal"/></w:style>{stil}</w:styles>'}
        soyut = num = ""
        for no, f in self.listeler.values():
            s = f.style()
            nokta = s not in _LISTE
            soyut += f'<w:abstractNum w:abstractNumId="{no}"><w:multiLevelType w:val="hybridMultilevel"/>' + "".join(
                f'<w:lvl w:ilvl="{i}"><w:start w:val="1"/><w:numFmt w:val="{"bullet" if nokta else _LISTE[s]}"/><w:lvlText w:val="{"•◦▪"[i % 3] if nokta else _x(f.numberPrefix()) + f"%{i + 1}" + _x(f.numberSuffix() or ".")}"/>'
                f'<w:lvlJc w:val="left"/><w:pPr><w:ind w:left="{720 * (i + 1)}" w:hanging="360"/></w:pPr></w:lvl>' for i in range(9)) + "</w:abstractNum>"
            num += f'<w:num w:numId="{no}"><w:abstractNumId w:val="{no}"/></w:num>'
        d["word/numbering.xml"] = f"{_BAS}<w:numbering {_ADLAR}>{soyut}{num}</w:numbering>"
        d["word/document.xml"] = govde
        T = "application/vnd.openxmlformats-officedocument.wordprocessingml."
        d["[Content_Types].xml"] = (f'{_BAS}<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                                    '<Default Extension="xml" ContentType="application/xml"/><Default Extension="jpeg" ContentType="image/jpeg"/><Default Extension="png" ContentType="image/png"/>'
                                    + "".join(f'<Override PartName="/word/{a}.xml" ContentType="{T}{b}+xml"/>' for a, b in (("document", "document.main"), ("styles", "styles"), ("numbering", "numbering"))) + "</Types>")
        R_ = "http://schemas.openxmlformats.org/package/2006/relationships"
        d["_rels/.rels"] = f'{_BAS}<Relationships xmlns="{R_}"><Relationship Id="rId1" Type="{_ILISKI}/officeDocument" Target="word/document.xml"/></Relationships>'
        d["word/_rels/document.xml.rels"] = (f'{_BAS}<Relationships xmlns="{R_}"><Relationship Id="rId1" Type="{_ILISKI}/styles" Target="styles.xml"/><Relationship Id="rId2" Type="{_ILISKI}/numbering" Target="numbering.xml"/>'
                                             + "".join(f'<Relationship Id="{no}" Type="{_ILISKI}/{t}" Target="{_x(h)}"{" TargetMode=" + chr(34) + "External" + chr(34) if dis else ""}/>' for no, t, h, dis in self.iliski) + "</Relationships>")
        t = io.BytesIO()
        with zipfile.ZipFile(t, "w", zipfile.ZIP_DEFLATED) as z:
            for ad in ("[Content_Types].xml", *(a for a in d if a[0] != "[")):
                z.writestr(ad, d[ad])
            for i, r in enumerate(self.resimler.values(), 1):
                if r:
                    z.writestr(f"word/media/resim{i}.{r[2]}", r[1])
        return t.getvalue()


def docx(belge):
    return _DocxYaz(belge).bayt()
