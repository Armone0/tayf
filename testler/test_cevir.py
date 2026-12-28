# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Alaz, dosya çevirici: görsel ve PDF çevirme, tek PDF, penceresi. Çalıştır: python testler/test_cevir.py [görüntü klasörü]"""
import hashlib
import io
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
from PIL import Image
from PyQt5.QtCore import Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QMessageBox

import ortam  # noqa: F401  tayf/ yolunu ekler, ilk sırada kalmalı
import cevir as C
import cevirpencere as P
import pdf
import uygulama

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
    assert not p.kartlar["gorsel"].isHidden() and p.ozet()["durum"] == "Bekliyor"

    def sec(t, h):
        o = p.hedefler[t]
        o.setCurrentIndex(o.findData(h))
        o.activated.emit(o.currentIndex())
    sec("gorsel", ".webp")
    sec("pdf", ".txt")
    assert p.satirlar["dpi"].isHidden() and p.satirlar["sayfa"].isHidden() and p.birlestir.isHidden()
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
    p.liste.clearSelection()
    p.liste.topLevelItem(2).setSelected(True)
    p.e_yukari.trigger()
    p.e_yukari.trigger()
    assert [i.yol.name for i in p.isler][:3] == ["foto.jpg", "belge.pdf", "derin.tif"] and p.liste.topLevelItem(0).text(1) == "Tek PDF"
    p.baslat()
    bekle(lambda: not p.suren)
    assert [i.durum for i in p.isler] == [P.HAZIR] * 4 + [P.OLMADI] and len(pdf.Kaynak((d / C.KLASOR / "foto (birleşik).pdf").read_bytes()).boyutlar) == 5
    if CIKTI:
        QTest.qWait(200)
        p.bildirim.hide()
        p.grab().save(str(CIKTI / "cevir_tek.png"))
    p.liste.topLevelItem(4).setSelected(True)
    p.liste.topLevelItem(0).setSelected(False)
    p.e_cikar.trigger()
    assert len(p.isler) == 4 and p.e_baslat.isEnabled(), "liste değişince tek PDF baştan kurulur"
    # süren çevirme kapatırken sorulur, durdurulunca kalanlar bekler
    sec("gorsel", ".png")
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
        for ad, f in (("ayar", test_ayar), ("görsel", lambda: test_gorsel(gecici)), ("pdf", lambda: test_pdf(gecici)), ("pencere", lambda: test_pencere(gecici))):
            f()
            print("tamam", ad)
