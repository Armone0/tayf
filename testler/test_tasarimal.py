# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Tasarım içe aktarmanın (PPTX, PDF) kontrolleri. Çalıştır: python testler/test_tasarimal.py"""
import io
import tempfile
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image
from PyQt5.QtCore import QMimeData, Qt, QUrl
from PyQt5.QtWidgets import QApplication, QMessageBox

import ortam  # noqa: F401  tayf/ yolunu ekler, ilk sırada kalmalı
import tasarim as T
import tasarimal as I
import tasarimciz as Z
import uygulama
from katman import dizi
from sayfa import belge_oku, belge_yaz, pdf_yaz
from tasarimsablon import SABLONLAR
from test_tasarim import kapat, pencere

NS = ('xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
      'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"')
BAG = 'xmlns="http://schemas.openxmlformats.org/package/2006/relationships"'
TUR = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/"


def emu(v):
    return round(v * 9525)


def xfrm(x, y, w, h, ek="", ic=""):
    return f'<a:xfrm {ek}><a:off x="{emu(x)}" y="{emu(y)}"/><a:ext cx="{emu(w)}" cy="{emu(h)}"/>{ic}</a:xfrm>'


def sp(ad, pr, govde=""):
    return f'<p:sp><p:nvSpPr><p:cNvPr id="2" name="{ad}"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr><p:spPr>{pr}</p:spPr>{govde}</p:sp>'


def renk(r, alfa=100):
    return f'<a:solidFill><a:srgbClr val="{r}"><a:alpha val="{alfa * 1000}"/></a:srgbClr></a:solidFill>'


def yazi(*paragraflar, ek=""):
    """paragraflar: (hiza, [(metin, punto, renk, yazı tipi, ek özellik)])"""
    p = "".join(f'<a:p><a:pPr algn="{h}"/>' + "".join(f'<a:r><a:rPr sz="{round(b * 100)}" {o}>{renk(r)}<a:latin typeface="{f}"/></a:rPr><a:t>{m}</a:t></a:r>'
                                                      for m, b, r, f, o in L) + "</a:p>" for h, L in paragraflar)
    return f'<p:txBody><a:bodyPr lIns="0" tIns="0" rIns="0" bIns="0" {ek}/>{p}</p:txBody>'


KARE = '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
SERBEST = ('<a:custGeom><a:pathLst><a:path w="100" h="100"><a:moveTo><a:pt x="{0}" y="0"/></a:moveTo><a:lnTo><a:pt x="100" y="{1}"/></a:lnTo>'
           '<a:lnTo><a:pt x="{2}" y="100"/></a:lnTo><a:lnTo><a:pt x="0" y="{3}"/></a:lnTo><a:close/></a:path></a:pathLst></a:custGeom>')
RESIM = '<a:blipFill><a:blip r:embed="rId9">{0}</a:blip><a:srcRect {1}/><a:stretch><a:fillRect {2}/></a:stretch></a:blipFill>'


def pptx(yol, *sayfalar, resim=True, zemin="F4EDE4"):
    t = io.BytesIO()
    im = np.zeros((100, 200, 3), np.uint8)
    im[:, :100], im[:, 100:] = (255, 0, 0), (0, 0, 255)  # sol yarısı kırmızı, sağ yarısı mavi
    Image.fromarray(im).save(t, "PNG")
    with zipfile.ZipFile(yol, "w") as z:
        z.writestr("ppt/presentation.xml", f'<p:presentation {NS}><p:sldIdLst>' + "".join(f'<p:sldId id="{256 + i}" r:id="rId{i}"/>' for i in range(len(sayfalar))) +
                   f'</p:sldIdLst><p:sldSz cx="{emu(1000)}" cy="{emu(800)}"/></p:presentation>')
        z.writestr("ppt/_rels/presentation.xml.rels", f"<Relationships {BAG}>" + "".join(
            f'<Relationship Id="rId{i}" Type="{TUR}slide" Target="slides/slide{i}.xml"/>' for i in range(len(sayfalar))) + "</Relationships>")
        for i, s in enumerate(sayfalar):
            z.writestr(f"ppt/slides/slide{i}.xml", f'<p:sld {NS}><p:cSld><p:bg><p:bgPr>{renk(zemin)}</p:bgPr></p:bg><p:spTree><p:nvGrpSpPr/><p:grpSpPr/>{s}</p:spTree></p:cSld></p:sld>')
            z.writestr(f"ppt/slides/_rels/slide{i}.xml.rels", f'<Relationships {BAG}><Relationship Id="rId9" Type="{TUR}image" Target="../media/a.png"/></Relationships>')
        if resim:
            z.writestr("ppt/media/a.png", t.getvalue())
    return yol


def ciz(belge, i=0):
    b = belge["bilgi"]
    return dizi(Z.ciz(belge["sayfalar"][i], b["w"], b["h"], b["w"], b["h"], 1).toImage().convertToFormat(Z.tasarimal.BICIM))[..., 2::-1]


def nokta(a, x, y, beklenen, ad=""):
    assert np.abs(a[y, x].astype(int) - beklenen).max() <= 6, (ad, x, y, a[y, x], beklenen)


KIRMIZI, MAVI, YESIL, KREM = (255, 0, 0), (0, 0, 255), (0, 128, 0), (0xF4, 0xED, 0xE4)


def test_pptx_sekil(d):
    """Şekil, görsel, kırpma, ayna, dönüş, saydamlık ve grup doğru yere, doğru renkte gelir."""
    grup = ('<p:grpSp><p:nvGrpSpPr><p:cNvPr id="5" name="g"/></p:nvGrpSpPr><p:grpSpPr>' +
            xfrm(600, 100, 200, 100, 'rot="5400000"', f'<a:chOff x="0" y="0"/><a:chExt cx="{emu(100)}" cy="{emu(50)}"/>') + "</p:grpSpPr>" +
            sp("a", xfrm(0, 0, 50, 50) + KARE + renk("FF0000")) + sp("b", xfrm(50, 0, 50, 50) + KARE + renk("0000FF")) + "</p:grpSp>")
    s = (sp("Kare 1", xfrm(100, 100, 200, 100) + KARE + renk("008000")) + sp("Yarı", xfrm(100, 300, 100, 100) + KARE + renk("000000", 50)) +
         sp("Resim", xfrm(300, 300, 200, 100) + SERBEST.format(0, 0, 100, 100) + RESIM.format("", "", "")) +  # dikdörtgen serbest şekil: Canva görselleri böyle yazar
         sp("Ayna", xfrm(300, 450, 200, 100, 'flipH="1"') + KARE + RESIM.format("", "", "")) +
         sp("Kırp", xfrm(300, 600, 100, 100) + KARE + RESIM.format("", 'l="50000"', "")) +
         sp("Tas", xfrm(450, 600, 100, 100) + KARE + RESIM.format('<a:alphaModFix amt="50000"/>', "", 'l="-100000"')) +
         sp("Çerçeve", xfrm(700, 500, 200, 200) + SERBEST.format(50, 50, 50, 50) + RESIM.format("", "", "")) + grup)
    b, r = I.ac(pptx(d / "a.pptx", s, s.replace("Kare 1", "x")))
    assert (b["bilgi"]["w"], b["bilgi"]["h"], b["bilgi"]["dpi"]) == (1000, 800, 96) and len(b["sayfalar"]) == 2 and not r.eksikler(), r.eksikler()
    L, a = b["sayfalar"][0], ciz(b)
    assert L[0].ad == T.ZEMIN and L[0].kilit and L[1].ad == "Kare"
    for x, y, c, ad in ((20, 20, KREM, "zemin"), (200, 150, YESIL, "kare"), (90, 150, KREM, "kare dışı"), (150, 350, tuple(v // 2 for v in KREM), "yarı saydam"),
                        (320, 350, KIRMIZI, "resim"), (480, 350, MAVI, "resim"), (320, 500, MAVI, "ayna"), (480, 500, KIRMIZI, "ayna"),
                        (310, 650, MAVI, "kırpma"), (390, 650, MAVI, "kırpma"), (500, 650, tuple((u + v) // 2 for u, v in zip(MAVI, KREM)), "fillRect"),
                        (710, 510, KREM, "çerçevenin dışı"), (760, 600, KIRMIZI, "çerçeve"), (840, 600, MAVI, "çerçeve"),
                        (700, 80, KIRMIZI, "dönen grup"), (700, 230, MAVI, "dönen grup"), (620, 150, KREM, "dönen grubun dışı")):
        nokta(a, x, y, c, ad)
    cerceve = next(k for k in L if k.ad == T.FOTO_YERI)
    assert T.foto_cercevesi(cerceve) and L[L.index(cerceve) + 1].kirp and cerceve.grup == L[L.index(cerceve) + 1].grup != 0
    # Umay'ın kendi dosyasına yazılıp geri okununca aynı kalır
    belge_yaz(d / "a.tds", b)
    assert np.abs(ciz(belge_oku(d / "a.tds")).astype(int) - a).max() <= 3
    # görseli eksik dosya da açılır, eksiği söyler
    b, r = I.ac(pptx(d / "b.pptx", s, resim=False))
    assert any("Görsel okunamadı" in x for x in r.eksikler()) and any(k.ad == "Kare" for k in b["sayfalar"][0])

    # tek bozuk nesne ya da tanınmayan formül, dosyanın kalanını kaybettirmez
    kotu = SERBEST.format(0, 0, 100, 100).replace("<a:pathLst>", '<a:gdLst><a:gd name="q" fmla="bilinmez 1 2"/></a:gdLst><a:pathLst>')
    b, r = I.ac(pptx(d / "c.pptx", sp("Formül", xfrm(10, 10, 50, 50) + kotu + renk("FF0000")) + sp("Bozuk", xfrm(10, 10, 50, 50).replace("ext cx", "ext yok")) + s))
    assert {"Formül", "Kare"} <= {k.ad for k in b["sayfalar"][0]} and len(r.eksikler()) == 2, r.eksikler()


def test_pptx_tablo(d):
    """Birleşik hücreler: yana ve aşağı birleşen kutu bütün satır ve sütunlarını kaplar. Kesikli ve oklu çizgi öyle kalır."""
    def tc(ek="", ic=""):
        return f"<a:tc {ek}>{yazi(('l', [(ic, 12, '000000', 'Arial', '')])) .replace('p:txBody', 'a:txBody') if ic else ''}<a:tcPr>{renk('FF0000') if ic else ''}</a:tcPr></a:tc>"
    satirlar = [tc('rowSpan="2" gridSpan="2"', "Birleşik") + tc('rowSpan="2" hMerge="1"') + tc(ic="A"), tc('gridSpan="2" vMerge="1"') + tc('hMerge="1" vMerge="1"') + tc(ic="B"), tc(ic="C") * 3]
    tablo = (f'<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="3" name="Tablo"/></p:nvGraphicFramePr><p:xfrm><a:off x="{emu(100)}" y="{emu(100)}"/><a:ext cx="{emu(300)}" cy="{emu(150)}"/></p:xfrm>'
             f'<a:graphic><a:graphicData><a:tbl><a:tblGrid>{f"""<a:gridCol w="{emu(100)}"/>""" * 3}</a:tblGrid>' + "".join(f'<a:tr h="{emu(50)}">{s}</a:tr>' for s in satirlar) + "</a:tbl></a:graphicData></a:graphic></p:graphicFrame>")
    cizgi = sp("Ok", xfrm(500, 500, 200, 0) + '<a:prstGeom prst="line"><a:avLst/></a:prstGeom>' + f'<a:ln w="{emu(4)}">{renk("0000FF")}<a:prstDash val="dash"/><a:tailEnd type="triangle"/></a:ln>')
    L = I.ac(pptx(d / "t.pptx", tablo + cizgi))[0]["sayfalar"][0]
    hucreler = [k for k in L if k.ad == "Hücre"]
    assert len(hucreler) == 6
    k = hucreler[0]
    assert abs(k.x - 200) < 2 and abs(k.y - 150) < 2 and abs(k.boyut()[0] - 200) < 5 and abs(k.boyut()[1] - 100) < 5, (k.x, k.y, k.boyut())
    ok = next(k for k in L if k.ad == "Ok")
    assert ok.vektor["kesik"] == "kesik" and ok.vektor["uc"] == ["", "ok"]


def test_pptx_yazi(d):
    """Yazı düzenlenebilir gelir: metin, tip, kalınlık, renk, hiza; olmayan yazı tipi ve çevrilemeyen biçim raporda yazar."""
    m = [("Yaz ", 30, "13517A", "Montserrat Bold", 'b="1"'), ("indirimi", 30, "13517A", "Montserrat Bold", 'b="1"')]
    iki = (("l", [("Küçük", 12, "000000", "Poppins", "")]), ("l", [("ikinci", 12, "000000", "Poppins", "")]), ("r", [("Büyük", 24, "FF0000", "Olmayan Tip", 'i="1" u="sng"')]))
    s = (sp("a", xfrm(100, 100, 800, 60) + KARE, yazi(("ctr", m))) + sp("b", xfrm(100, 300, 400, 300) + KARE, yazi(*iki, ek='anchor="b"')) +
         sp("c", xfrm(600, 300, 200, 40, 'rot="2700000"') + KARE, yazi(("ctr", [("istanbul", 15, "000000", "Poppins", 'cap="all"')]))) +
         sp("d", xfrm(600, 600, 200, 40) + KARE, yazi(("l", [("Bir ", 15, "000000", "Poppins", ""), ("renk", 15, "FF0000", "Poppins", "")]))) +
         sp("e", xfrm(600, 700, 200, 40) + KARE, yazi(("l", [(" ", 15, "000000", "Poppins", "")]))))
    b, r = I.ac(pptx(d / "y.pptx", s))
    L = {k.yazi["metin"]: k for k in b["sayfalar"][0] if k.yazi}
    assert set(L) == {"Yaz indirimi", "Küçük\nikinci", "Büyük", "İSTANBUL", "Bir renk"}
    k = L["Yaz indirimi"]
    assert (k.yazi["font"], k.yazi["boy"], k.yazi["kalin"], k.yazi["hiza"], k.yazi["renk"]) == ("Montserrat", 40, True, "orta", "#13517a") and abs(k.x - 500) < 1 and k.yazi["en"] == 800
    assert abs(L["Büyük"].y + L["Büyük"].yazi["yuk"] / 2 - 600) < 1 and L["Büyük"].yazi["italik"] and L["Büyük"].grup == L["Küçük\nikinci"].grup != 0
    assert L["Küçük\nikinci"].y < L["Büyük"].y and L["İSTANBUL"].aci == 45 and not any(x.tasti() for x in L.values())
    n = "\n".join(r.eksikler())
    assert "Olmayan Tip" in n and "çizgisi alınmadı" in n and "tek biçim oldu" in n and "Montserrat" not in n and "Poppins" not in n


def test_pdf(d):
    """Umay'ın PDF'i geri alınınca yazılar düzenlenebilir gelir ve sayfa aynı görünür."""
    for ad, _, uret in SABLONLAR[:18]:
        b = uret()
        pdf_yaz(d / "s.pdf", b)
        y, r = I.ac(d / "s.pdf")
        assert (y["bilgi"]["w"], y["bilgi"]["h"]) == (b["bilgi"]["w"], b["bilgi"]["h"]) or b["bilgi"]["dpi"] != 96, (ad, y["bilgi"])
        assert len(y["sayfalar"]) == len(b["sayfalar"]) and any(k.yazi for k in y["sayfalar"][0]), ad
        for i in range(len(b["sayfalar"])):
            u, v = (np.asarray(Image.fromarray(np.ascontiguousarray(ciz(x, i))).resize((100, 100), Image.BOX)).astype(int) for x in (b, y))
            assert np.abs(u - v).mean() < 6, (ad, i, np.abs(u - v).mean(), r.eksikler())


def test_bozuk(d):
    """Bozuk, parolalı ya da kötü niyetli dosya anlaşılır hata verir."""
    (d / "x.pptx").write_bytes(b"PK degil")
    (d / "x.pdf").write_bytes(b"degil")
    with zipfile.ZipFile(d / "bos.pptx", "w") as z:
        z.writestr("a.txt", "a")
    with zipfile.ZipFile(d / "dtd.pptx", "w") as z:
        z.writestr("ppt/presentation.xml", '<!DOCTYPE a [<!ENTITY b "c">]><a>&b;</a>')
    with zipfile.ZipFile(d / "boysuz.pptx", "w") as z:
        z.writestr("ppt/presentation.xml", "<a/>")
    for ad in ("x.pptx", "x.pdf", "bos.pptx", "dtd.pptx", "boysuz.pptx"):
        try:
            I.ac(d / ad)
        except ValueError as e:
            assert str(e), ad
        else:
            raise AssertionError(ad)
    try:
        I.ac(pptx(d / "v.pptx", "", ""), lambda i, n: i < 1)
    except I.Vazgecildi:
        pass
    else:
        raise AssertionError("vazgeçilmedi")


def test_pencere(d):
    """Dosya yeni tasarım olarak açılır, kendisine yazılmaz; eksikler listelenir ve kopyalanır; sürükleyince de açılır."""
    p, gorulen = pencere(), []

    def goster(w):
        w.kopya.click()
        gorulen.append(w.liste.toPlainText())
    Z.RaporPenceresi.exec_ = goster
    yol = pptx(d / "is.pptx", sp("a", xfrm(100, 100, 800, 60) + KARE, yazi(("l", [("Merhaba", 20, "000000", "Olmayan Tip", "")]))))
    once = yol.read_bytes()
    p.proje_yukle(str(yol))
    assert p.s.w == 1000 and len(p.s.katmanlar) == 2 and p.proje is None and p.ad == "is" and yol.read_bytes() == once
    assert len(gorulen) == 1 and "Olmayan Tip" in gorulen[0] and "is.pptx" in QApplication.clipboard().text()
    m = QMimeData()
    m.setUrls([QUrl.fromLocalFile(str(pptx(d / "iki.pptx", "", "")))])

    class Birakma:
        mimeData, pos = (lambda _: m), (lambda _: p.s.geometry().center())
    p.dropEvent(Birakma())
    assert len(p.sayfalar) == 2 and len(gorulen) == 1, "eksik yoksa liste açılmaz"
    uyari, QMessageBox.warning = [], staticmethod(lambda *a: uyari.append(a))
    p.proje_yukle(str(d / "x.pptx"))
    assert len(uyari) == 1 and len(p.sayfalar) == 2, "açılamayan dosya eldeki işi bozmaz"
    kapat(p)
    w = uygulama.Pencere()
    w.setAttribute(Qt.WA_DontShowOnScreen)
    w.dosya_ac(d / "iki.pptx")
    assert w.ekrandaki() is w.tasarim and len(w.tasarim.sayfalar) == 2
    kapat(w.tasarim)
    w.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as gecici:
        gecici = Path(gecici)
        uygulama.VERI = gecici / "veri"  # kullanıcının gerçek ayarlarına dokunma
        a = uygulama.uygulama()
        QMessageBox.question = staticmethod(lambda *_, **__: QMessageBox.Yes)
        for f in (test_pptx_sekil, test_pptx_tablo, test_pptx_yazi, test_pdf, test_bozuk, test_pencere):
            f(gecici)
            print("tamam", f.__name__)
