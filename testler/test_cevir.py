# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Alaz, dosya çevirici: görsel, PDF, belge, ses ve video çevirme, tek PDF, penceresi. Çalıştır: python testler/test_cevir.py [görüntü klasörü]"""
import hashlib
import io
import sys
import tempfile
import time
import zipfile
from pathlib import Path
from xml.etree import ElementTree

import ortam  # noqa: F401  tayf/ yolunu ekler, ilk sırada kalmalı
import calisma  # noqa: F401  PyQt5'ten önce kalmalı

import numpy as np
from PIL import Image
from PyQt5.QtCore import Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QMessageBox

import cevir as C
import cevirpencere as P
import pdf
import ses
import uygulama
import video

CIKTI = Path(sys.argv[1]) if len(sys.argv) > 1 else None
SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="40" height="20"><rect width="20" height="20" fill="#ff0000"/></svg>'


def bekle(kosul, sn=30):
    son = time.monotonic() + sn
    while not kosul():
        assert time.monotonic() < son, "süre doldu"
        QApplication.processEvents()
        time.sleep(0.01)


def ayar(**d):
    hedef = {**C.AYAR["hedef"], **{k: d.pop(k) for k in list(d) if k in C.TURLER}}
    return C.temizle({**C.AYAR, **d, "hedef": hedef})


def ornekler(d):
    """Küçük dosyalar: saydam PNG, EXIF'li JPEG, 16 bit TIFF, SVG, iki sayfalık PDF."""
    d.mkdir(exist_ok=True)
    a = np.zeros((60, 90, 4), np.uint8)
    a[:, :45] = 200, 30, 30, 255
    Image.fromarray(a).save(d / "saydam.png")
    e = Image.Exif()
    e[0x0112], e[0x010F] = 6, "Deneme"
    Image.new("RGB", (120, 80), (10, 90, 200)).save(d / "foto.jpg", exif=e, quality=95, dpi=(300, 300))
    import cv2
    (d / "derin.tif").write_bytes(cv2.imencode(".tif", np.full((50, 70, 3), 40000, np.uint16))[1])
    (d / "logo.svg").write_text(SVG, encoding="utf-8")
    s = pdf.Sayfa(None, 0, *pdf.A4)

    def yazi(m):
        return pdf.yazi_olc(pdf.ek("yazi", 60, 60, metin=m, font="Poppins", punto=20, kalin=False, italik=False, renk="#000000", hiza="sol", genis=0))
    (d / "belge.pdf").write_bytes(pdf.yaz([s._replace(ekler=(yazi("Işıklı çığ, şöyle"),)), s._replace(ekler=(yazi("İkinci sayfa"),))]))
    return d


def ozetler(d):
    return {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in d.iterdir() if f.is_file()}


def test_gorsel(d):
    d = ornekler(d / "gorsel")
    once = ozetler(d)

    def yap(ad, **k):
        (y,), notlar = C.cevir(d / ad, ayar(**k))
        return y, notlar
    y, _ = yap("saydam.png", gorsel=".jpg")
    assert y == d / C.KLASOR / "saydam.jpg"
    im = np.array(Image.open(y)).astype(int)
    assert im.shape == (60, 90, 3) and im[30, 80].min() > 245 and abs(im[30, 10] - (200, 30, 30)).max() < 12, "saydam yer beyaz olur"
    assert yap("saydam.png", gorsel=".jpg")[0].name == "saydam (1).jpg", "çevrilenin de üstüne yazılmaz"
    for uz in (".png", ".webp", ".tif", ".ico"):
        im = Image.open(yap("saydam.png", gorsel=uz)[0]).convert("RGBA")
        assert im.getpixel((im.width - 2, im.height // 2))[3] == 0 and im.getpixel((im.width // 4, im.height // 2))[3] == 255, uz
    im = Image.open(yap("foto.jpg", gorsel=".png")[0])
    assert im.size == (80, 120) and im.getexif().get(0x010F) == "Deneme" and im.getexif().get(0x0112, 1) == 1, "yönü düzelir, çekim bilgisi kalır"
    assert Image.open(yap("foto.jpg", gorsel=".webp", uzun=60)[0]).size == (40, 60) and Image.open(yap("foto.jpg", gorsel=".bmp", uzun=4096)[0]).size == (80, 120), "büyütmez"
    import cv2
    assert cv2.imdecode(np.fromfile(yap("derin.tif", gorsel=".tif")[0], np.uint8), cv2.IMREAD_UNCHANGED).dtype == np.uint16 and np.array(Image.open(yap("derin.tif", gorsel=".jpg")[0]))[0, 0, 0] in range(154, 158)
    im = Image.open(yap("logo.svg", gorsel=".png")[0])
    assert im.size == (C.SVG_BOY, C.SVG_BOY // 2) and im.getpixel((100, 100)) == (255, 0, 0, 255) and im.getpixel((2000, 100))[3] == 0
    kareler = [Image.new("RGB", (20, 20), r) for r in ("red", "blue")]
    kareler[0].save(d / "hareketli.gif", save_all=True, append_images=kareler[1:])
    y, notlar = yap("hareketli.gif", gorsel=".png")
    assert "2 kare" in notlar[0]
    # PDF
    k = pdf.Kaynak(yap("foto.jpg", gorsel=".pdf")[0].read_bytes())
    assert [round(x) for x in k.boyutlar[0]] == [595, 842]
    k = pdf.Kaynak(yap("foto.jpg", gorsel=".pdf", sayfa="resim")[0].read_bytes())
    assert abs(k.boyutlar[0][0] - 80 * 72 / 300) < 0.1, "300 dpi resmin baskı boyu"
    k = pdf.Kaynak(yap("logo.svg", gorsel=".pdf", sayfa="resim")[0].read_bytes())
    assert abs(k.boyutlar[0][0] - 30) < 1 and not k.gorseller(0) and k.resim(0, 4).pixelColor(20, 30).name() == "#ff0000", "SVG vektör kalır"
    (d / "bozuk.png").write_bytes(b"resim degil")
    try:
        yap("bozuk.png")
        raise AssertionError("bozuk dosya hata vermeli")
    except ValueError as e:
        assert "bozuk" in str(e)
    (d / "bozuk.png").unlink()
    (d / "hareketli.gif").unlink()
    assert ozetler(d) == once, "asıl dosyalara dokunulmaz"


def test_pdf(d):
    d = ornekler(d / "pdf")
    L, _ = C.cevir(d / "belge.pdf", ayar(pdf=".png", dpi=100))
    assert [y.name for y in L] == ["belge 1.png", "belge 2.png"] and L[0].parent == d / C.KLASOR / "belge" and abs(Image.open(L[0]).width - 827) < 3
    (y,), _ = C.cevir(d / "belge.pdf", ayar(pdf=".txt"))
    m = y.read_text(encoding="utf-8-sig")
    assert "Işıklı çığ, şöyle" in m and m.index("Işıklı") < m.index("İkinci sayfa")

    def dur(o):
        if o > 0:
            raise C.Vazgecildi
    try:
        C.cevir(d / "belge.pdf", ayar(pdf=".jpg", klasor=str(d / "yarim")), dur)
        raise AssertionError
    except C.Vazgecildi:
        assert not list((d / "yarim").iterdir()), "yarım klasör kalmaz"
    C.cevir(d / "foto.jpg", ayar(gorsel=".pdf"))
    try:
        C.cevir(d / C.KLASOR / "foto.pdf", ayar(pdf=".txt"))
        raise AssertionError
    except ValueError as e:
        assert "taranmış" in str(e)
    gurultu = np.random.default_rng(1).integers(0, 255, (900, 900, 3), np.uint8)
    t = io.BytesIO()
    Image.fromarray(gurultu).save(t, "PDF", resolution=600, quality=98)
    (d / "agir.pdf").write_bytes(t.getvalue())
    (y,), notlar = C.cevir(d / "agir.pdf", ayar(pdf=".pdf", dpi=96, kalite=60))
    assert y.stat().st_size < len(t.getvalue()) / 4 and not notlar
    # tek PDF: sıra korunur, açılmayan dosya ötekileri durdurmaz
    (d / "bozuk.pdf").write_bytes(b"%PDF degil")
    y, _, hatalar = C.tek_pdf([d / "foto.jpg", d / "bozuk.pdf", d / "belge.pdf", d / "logo.svg"], ayar(gorsel=".pdf", pdf=".pdf"))
    k = pdf.Kaynak(y.read_bytes())
    assert y.name == "foto (birleşik).pdf" and len(k.boyutlar) == 4 and list(hatalar) == [1] and "İkinci" in k.harfler(2)[0] and "Işıklı" in k.harfler(1)[0]


W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
ILISKI = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


def docx_yap(yol):
    """Başlık, biçimli yazı, liste, birleşik hücreli tablo, bağlantı, dipnot, sayfa numaralı alt bilgi ve yatay bölümü olan küçük Word belgesi."""
    def p(ic, ayar=""):
        return f"<w:p><w:pPr>{ayar}</w:pPr>{ic}</w:p>"

    def r(m, ayar=""):
        return f'<w:r><w:rPr>{ayar}</w:rPr><w:t xml:space="preserve">{m}</w:t></w:r>'

    def h(m, ayar=""):
        return f'<w:tc><w:tcPr><w:tcW w:w="3000" w:type="dxa"/>{ayar}</w:tcPr>{p(r(m))}</w:tc>'
    madde = '<w:numPr><w:ilvl w:val="{}"/><w:numId w:val="1"/></w:numPr>'
    kenar = "".join(f'<w:{k} w:val="single" w:sz="4" w:color="000000"/>' for k in ("top", "left", "bottom", "right", "insideH", "insideV"))
    uzun = "".join(p(r(f"Akan{i} " + "yazı burada sürüyor " * 14)) for i in range(60))
    govde = (p(r("Işıklı Başlık"), '<w:pStyle w:val="Baslik"/>') + p(r("Kalın çığ", "<w:b/>") + r(" ve ") + r("kırmızı", '<w:color w:val="FF0000"/>')
             + f'<w:hyperlink r:id="b1">{r(" bağlantı")}</w:hyperlink><w:r><w:footnoteReference w:id="2"/></w:r>') + p(r("Silinmiş").replace("w:t", "w:delText").join(("<w:del>", "</w:del>")) + r("görünen"))
             + p(r("Birinci"), madde.format(0)) + p(r("Alt"), madde.format(1)) + p(r("İkinci"), madde.format(0))
             + f'<w:tbl><w:tblPr><w:tblBorders>{kenar}</w:tblBorders></w:tblPr><w:tblGrid><w:gridCol w:w="3000"/><w:gridCol w:w="3000"/><w:gridCol w:w="3000"/></w:tblGrid>'
             + f'<w:tr>{h("Yatay", "<w:gridSpan w:val=%s/>" % chr(34) .join(("", "2", "")))}{h("C1", "<w:shd w:val=%sclear%s w:fill=%sFFCC00%s/>" % ((chr(34),) * 4))}</w:tr><w:tr>{h("A2")}{h("B2")}{h("C2")}</w:tr></w:tbl>'
             + uzun + p("", '<w:sectPr><w:footerReference w:type="default" r:id="a1"/><w:pgSz w:w="11906" w:h="16838"/></w:sectPr>')
             + p(r("Yatay bölüm")) + '<w:sectPr><w:pgSz w:w="16838" w:h="11906"/></w:sectPr>')
    alan = "".join(f'<w:r><w:fldChar w:fldCharType="{k}"/></w:r>' if k != "PAGE" else "<w:r><w:instrText>PAGE</w:instrText></w:r>" for k in ("begin", "PAGE", "end"))
    seviye = "".join(f'<w:lvl w:ilvl="{i}"><w:start w:val="1"/><w:numFmt w:val="{b}"/><w:lvlText w:val="%{i + 1}{s}"/><w:pPr><w:ind w:left="{720 * (i + 1)}" w:hanging="360"/></w:pPr></w:lvl>' for i, (b, s) in enumerate((("decimal", "."), ("lowerLetter", ")"))))
    with zipfile.ZipFile(yol, "w") as z:
        z.writestr("_rels/.rels", f'<Relationships><Relationship Id="x" Type="{ILISKI}/officeDocument" Target="word/document.xml"/></Relationships>')
        z.writestr("word/document.xml", f"<w:document {W}><w:body>{govde}</w:body></w:document>")
        z.writestr("word/_rels/document.xml.rels", "<Relationships>" + "".join(f'<Relationship Id="{a}" Type="{ILISKI}/{t}" Target="{y}"{" TargetMode=%sExternal%s" % ((chr(34),) * 2) if a == "b1" else ""}/>' for a, t, y in (
            ("s1", "styles", "styles.xml"), ("n1", "numbering", "numbering.xml"), ("a1", "footer", "footer1.xml"), ("d1", "footnotes", "footnotes.xml"), ("b1", "hyperlink", "https://example.com/"))) + "</Relationships>")
        z.writestr("word/styles.xml", f'<w:styles {W}><w:style w:type="paragraph" w:styleId="Baslik"><w:name w:val="heading 1"/><w:rPr><w:b/><w:sz w:val="40"/></w:rPr></w:style></w:styles>')
        z.writestr("word/numbering.xml", f'<w:numbering {W}><w:abstractNum w:abstractNumId="0">{seviye}</w:abstractNum><w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num></w:numbering>')
        z.writestr("word/footer1.xml", f"<w:ftr {W}>{p(r('Sayfa ') + alan)}</w:ftr>")
        z.writestr("word/footnotes.xml", f'<w:footnotes {W}><w:footnote w:id="2">{p(r("Dipnot yazısı"))}</w:footnote></w:footnotes>')


def test_belge(d):
    d = ornekler(d / "belge")
    docx_yap(d / "rapor.docx")
    Image.new("RGB", (400, 100), (250, 0, 0)).save(d / "kirmizi.png")
    (d / "not.md").write_text("# Başlık\n\nilk satır<br>ikinci `a <br> b`\n\n- madde\n\n![](kirmizi.png)\n\n![](https://example.com/x.png)\n\n| A | B |\n|-|:-:|\n| 1 | 2<br/>3 |\n\nson söz\n", encoding="utf-8")
    (d / "sayfa.html").write_bytes('<meta charset="windows-1254"><h1>Şöyle</h1><p style="color:#0000ff">mavi çığ</p>'.encode("cp1254"))
    once = ozetler(d)

    def yap(ad, h):
        L, notlar = C.cevir(d / ad, ayar(belge=h, pdf=h if h == ".docx" else ".txt", dpi=72))
        return L[0], " ".join(notlar)
    y, notlar = yap("rapor.docx", ".pdf")
    k = pdf.Kaynak(y.read_bytes())
    n = len(k.boyutlar)
    m = [k.harfler(i)[0] for i in range(n)]
    hepsi = " ".join(" ".join(m).split())
    assert n >= 3 and k.boyutlar[-1][0] > k.boyutlar[-1][1] and k.boyutlar[0][0] < k.boyutlar[0][1] and "Yatay bölüm" in m[-1]
    assert all(f"Akan{i} " in hepsi for i in range(60)) and hepsi.count("sürüyor") == 60 * 14, ("hiçbir satır kaybolmaz, yinelenmez", hepsi.count("sürüyor"), [(x[:300], x[-200:]) for x in m])
    for x in ("Işıklı Başlık", "Kalın çığ ve kırmızı bağlantı", "görünen", "1. Birinci", "a) Alt", "2. İkinci", "Dipnot yazısı", "Sayfa 1"):
        assert x in hepsi, x
    assert "Silinmiş" not in hepsi and "Sayfa 2" in m[1] and "Dipnot" in notlar
    s = k.resim(0, 2)
    renkler = {s.pixelColor(x, y).name() for x in range(0, s.width(), 3) for y in range(0, s.height(), 3)}
    assert "#ffcc00" in renkler, "hücrenin zemini"
    with pdf.KILIT:
        sayfa = k.pdf[0]
        assert pdf.ham.FPDFPage_GetAnnotCount(sayfa) == 1, "bağlantı tıklanır"
        sayfa.close()
    # yazı biçimleri ve geri dönüş
    m = yap("rapor.docx", ".md")[0].read_text(encoding="utf-8")
    assert m.startswith("# Işıklı Başlık") and "**Kalın çığ**" in m and "1. Birinci\n    1. Alt\n2. İkinci" in m and "[bağlantı](<https://example.com/>)" in m and "| A2 | B2 | C2 |" in m
    m = yap("rapor.docx", ".html")[0].read_text(encoding="utf-8")
    assert '<meta charset="utf-8">' in m and 'colspan="2"' in m and "Işıklı Başlık" in m
    yap("not.md", ".docx")
    m = C.cevir(d / C.KLASOR / "not.docx", ayar(belge=".txt"))[0][0].read_text(encoding="utf-8-sig")
    assert "ilk satır\nikinci a <br> b" in m and "• madde" in m and "1\t2" in m and "23" not in m and m.rstrip().endswith("son söz"), m
    with zipfile.ZipFile(d / C.KLASOR / "not.docx") as z:
        assert [a for a in z.namelist() if "media" in a] and all(ElementTree.fromstring(z.read(a)) is not None for a in z.namelist() if a.endswith((".xml", ".rels")))
    y, notlar = yap("not.md", ".png")
    a = np.array(Image.open(y))
    assert "İnternetteki" in notlar and (abs(a.astype(int) - (250, 0, 0)) < 8).all(axis=2).any(), "yanındaki resim gelir, internetteki gelmez"
    assert "mavi çığ" in yap("sayfa.html", ".txt")[0].read_text(encoding="utf-8-sig")
    # PDF'ten Word'e
    y, notlar = yap("belge.pdf", ".docx")
    m = C.cevir(y, ayar(belge=".txt"))[0][0].read_text(encoding="utf-8-sig")
    assert "Işıklı çığ, şöyle" in m and "İkinci sayfa" in m and "birebir değil" in notlar
    (d / "bozuk.docx").write_bytes(b"PK bozuk")
    for ad, h, x in (("bozuk.docx", ".pdf", "okunamadı"), ("not.md", ".md", "zaten")):
        try:
            yap(ad, h)
            raise AssertionError
        except ValueError as e:
            assert x in str(e)
    (d / "bozuk.docx").unlink()
    assert ozetler(d) == once


def test_ses_video(d):
    d.mkdir()
    n = ses.HIZ * 2
    x = np.stack([np.sin(np.arange(n) * 2 * np.pi * 440 / ses.HIZ), np.zeros(n)]).astype(np.float32) * 0.5
    ses.wav_yaz(d / "ses.wav", x)
    im = np.zeros((90, 160, 4), np.uint8)
    im[:, :80] = 30, 30, 220, 255
    if sys.platform == "win32":
        from videomf import Yazici
    else:
        Yazici = video._CvYazici
    y = Yazici(d / "film.mp4", 160, 90, 30, True, 1_000_000)
    for i in range(30):
        y.ses_ver((x[:, i * 1470:(i + 1) * 1470].T * 32767).astype("<i2"))
        y.kare(im)
    y.bitir()
    once = ozetler(d)

    def ayni(yol, sure):
        z = ses.oku(yol)
        assert abs(z.shape[1] - sure * ses.HIZ) < 0.15 * ses.HIZ and abs(np.abs(z[0]).max() - 0.5) < 0.08 and np.abs(z[1]).max() < 0.05, yol
    for uz in (".mp3", ".flac", ".ogg"):
        (y,), _ = C.cevir(d / "ses.wav", ayar(ses=uz))
        ayni(y, 2)
    ayni(C.cevir(d / C.KLASOR / "ses.mp3", ayar(ses=".wav"))[0][0], 2)
    (y,), _ = C.cevir(d / "film.mp4", ayar(video=".gif"))
    with Image.open(y) as g:
        assert g.size == (160, 90) and g.convert("RGB").getpixel((20, 40))[0] > 180
    (y,), _ = C.cevir(d / "film.mp4", ayar(video=".mp4"))
    b = video.bilgi(y)
    assert (b["en"], b["boy"]) == (160, 90) and abs(b["sure"] - 1) < 0.1
    if sys.platform == "win32":  # başka yerde videonun sesi okunamaz
        assert b["ses"]
        ayni(C.cevir(d / "film.mp4", ayar(video=".mp3"))[0][0], 1)

    def dur(o):
        if o > 0.3:
            raise C.Vazgecildi
    for ad in ("ses.wav", "film.mp4"):
        try:
            C.cevir(d / ad, ayar(klasor=str(d / "yarim")), dur)
            raise AssertionError
        except C.Vazgecildi:
            assert not list((d / "yarim").iterdir())
    assert ozetler(d) == once


def test_ayar():
    assert C.temizle(None) == C.AYAR and C.temizle({"hedef": {"gorsel": ".exe", "pdf": ".txt"}, "kalite": 5, "dpi": "x"})["hedef"] == {**C.AYAR["hedef"], "pdf": ".txt"}
    assert C.temizle({"kalite": 5})["kalite"] == 40 and C.turu("A.JPG") == "gorsel" and C.turu("a.heic") is None


def test_pencere(d):
    d = ornekler(d / "pencere")
    w = uygulama.Pencere()
    w.bolume_git(10)
    p = w.cevirici
    p.setWindowState(Qt.WindowNoState)
    p.resize(1280, 800)
    assert p.isVisible() and not p.bos.isHidden() and not p.e_baslat.isEnabled() and p.ozet() is None
    if CIKTI:
        QTest.qWait(300)
        p.bildirim.hide()
        p.grab().save(str(CIKTI / "cevir_bos.png"))
    p.ekle([d, d / "foto.jpg", d / "yok.xyz"])
    assert [i.yol.name for i in p.isler] == ["belge.pdf", "derin.tif", "foto.jpg", "logo.svg", "saydam.png"] and p.bos.isHidden(), "klasörün içi, ikinci kez alınmaz"
    assert not p.raflar["gorsel"].isHidden() and p.raflar["belge"].isHidden() and p.ozet()["durum"] == "Bekliyor"

    def sec(t, h):
        r = p.raflar[t]
        r.dugmeler[h].click()
        assert [x for x, o in r.dugmeler.items() if o.isChecked()] == [h]
    sec("gorsel", ".webp")
    sec("pdf", ".txt")
    assert p.raf_ayarlari("gorsel") == ["kalite", "uzun"] and not p.raf_ayarlari("pdf") and p.birlestir.isHidden()
    p.raf_ayarla("gorsel", "uzun", 800)
    assert C.temizle(p._ini("cevirici"))["raflar"] == {"gorsel": {"uzun": 800}}, "her rafın ayarı ayrı saklanır"
    p.raflar["gorsel"]._menu_kur()
    assert [e.text() for e in p.raflar["gorsel"].menu.actions()] == ["Kalite: İyi", "Uzun kenar: 800 piksel"] and "800 piksel" in p.raflar["gorsel"].ayar_d.text()
    bekle(lambda: all(i.resim for i in p.isler if i.yol.suffix != ".xyz"))
    assert p.isler[0].bilgi.endswith("sayfa")
    (d / "saydam.png").write_bytes(b"bozuk")
    p.baslat()
    assert p.kaydedilmemis() and not p.e_cikar.isEnabled()
    bekle(lambda: not p.suren)
    assert [i.durum for i in p.isler] == [P.HAZIR] * 4 + [P.OLMADI] and p.ozet()["durum"] == "4 dosya çevrildi"
    assert sorted(f.name for f in (d / C.KLASOR).iterdir()) == ["belge.txt", "derin.webp", "foto.webp", "logo.webp"] and not p.e_baslat.isEnabled()
    if CIKTI:
        QTest.qWait(200)
        p.grab().save(str(CIKTI / "cevir_liste.png"))
    # ayar değişince yalnız ondan etkilenenler yeniden bekler
    sec("pdf", ".pdf")
    assert [i.durum for i in p.isler] == [P.BEKLIYOR] + [P.HAZIR] * 3 + [P.OLMADI]
    sec("gorsel", ".pdf")
    p.birlestir.click()
    assert p.raflar["gorsel"].isHidden() and p.raflar["pdf"].isHidden() and p.raflar["tek"].isler == p.isler
    p.sec([p.isler[2]])
    p.e_yukari.trigger()
    p.e_yukari.trigger()
    assert [i.yol.name for i in p.isler][:3] == ["foto.jpg", "belge.pdf", "derin.tif"] and p._secili() == p.isler[:1]
    p.baslat()
    bekle(lambda: not p.suren)
    assert [i.durum for i in p.isler] == [P.HAZIR] * 4 + [P.OLMADI] and len(pdf.Kaynak((d / C.KLASOR / "foto (birleşik).pdf").read_bytes()).boyutlar) == 5
    if CIKTI:
        QTest.qWait(200)
        p.bildirim.hide()
        p.grab().save(str(CIKTI / "cevir_tek.png"))
    p.sec([p.isler[4]])
    p.e_cikar.trigger()
    assert len(p.isler) == 4 and p.e_baslat.isEnabled(), "liste değişince tek PDF baştan kurulur"
    r = p.raflar["tek"].liste
    n = len(p.isler)
    p.ekle([d / "logo.svg", d / "derin.tif", d / "saydam.png"])
    ek = p.isler[-1]
    k = r.visualItemRect(r.item(r.count() - 2))
    assert len(p.isler) == n + 1 and r.item(r.count() - 1).data(Qt.UserRole) is None, "sonda ekleme karesi durur"
    QTest.mouseClick(r.viewport(), Qt.LeftButton, Qt.NoModifier, r.itemDelegate()._carpi(k).center())
    bekle(lambda: ek not in p.isler)
    assert ek not in p.isler and len(p.isler) == n, "köşedeki çarpı listeden çıkarır"
    # süren çevirme kapatırken sorulur, durdurulunca kalanlar bekler
    p.birlestir.click()
    sec("gorsel", ".png")
    p.hepsini_sec()
    assert len(p._secili()) == 4
    p.baslat()
    p.durdur()
    bekle(lambda: not p.suren)
    assert any(i.durum == P.BEKLIYOR for i in p.isler)
    p.baslat()
    eski, sorulan = QMessageBox.exec_, []
    QMessageBox.exec_ = lambda k: (sorulan.append(k.windowTitle()), k.buttons()[-1].click())
    try:
        p.suren = p.suren or p.isler[:1]
        p.birakilabilir()
        assert sorulan == ["Alaz"]
    finally:
        QMessageBox.exec_ = eski
    p.belge_birak()
    assert not p.isler and not p.kaydedilmemis() and p.ozet() is None
    p.egitim()
    QTest.keyClick(p, Qt.Key_Escape)
    assert w.close() and w.kapandi


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as gecici:
        gecici = Path(gecici).resolve()
        uygulama.VERI = gecici / "veri"
        a = uygulama.uygulama()
        for ad, f in (("ayar", test_ayar), ("görsel", lambda: test_gorsel(gecici)), ("pdf", lambda: test_pdf(gecici)), ("belge", lambda: test_belge(gecici)), ("ses ve video", lambda: test_ses_video(gecici / "sesvideo")), ("pencere", lambda: test_pencere(gecici))):
            f()
            print("tamam", ad)
