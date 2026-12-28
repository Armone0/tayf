# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Toplu iş: adımların hesabı, kayıtlı işler ve penceresi. Çalıştır: python testler/test_toplu.py [ekran görüntüsü klasörü]"""
import json
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
from PIL import Image
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QInputDialog, QMessageBox

import ortam  # noqa: F401  tayf/ yolunu ekler, ilk sırada kalmalı
import arkaplan
import dosya
import islem
import toplu
from parcalar import Isci
from toplupencere import TopluPenceresi

MAVI, KIRMIZI = (20, 40, 200), (200, 30, 30)


def ornek(w=600, h=400, kutu=(100, 100, 300, 200)):
    """Mavi zeminde kırmızı kutu ve kutunun maskesi; kenarında yarı saydam, rengi karışmış bir şerit var."""
    c, m = np.full((h, w, 3), MAVI, np.uint8), np.zeros((h, w), np.uint8)
    x0, y0, x1, y1 = kutu
    c[y0 - 2:y1 + 2, x0 - 2:x1 + 2] = np.add(MAVI, KIRMIZI) // 2
    m[y0 - 2:y1 + 2, x0 - 2:x1 + 2] = 128
    c[y0:y1, x0:x1], m[y0:y1, x0:x1] = KIRMIZI, 255
    return c, m


def yakin(a, b, pay=3):
    return np.abs(np.asarray(a, int) - b).max() <= pay


def is_(**k):
    return toplu.temizle(k)


def test_olustur():
    c, m = ornek()
    once = c.copy()
    assert toplu.olustur(c, is_()) is c, "yapılacak iş yoksa resim aynen kalır"
    # arka plan: zemin beyaz, konu yerinde, kenara karışan mavi temizlenmiş
    s = toplu.olustur(c, is_(sil=True), m)
    assert s.shape == c.shape and yakin(s[0, 0], 255) and yakin(s[150, 200], KIRMIZI)
    assert yakin(s[150, 99], (np.array(KIRMIZI) + 255) / 2, 6), s[150, 99]
    # saydam: PNG'de alfa, JPEG'de beyaz
    s = toplu.olustur(c, is_(sil=True, zemin="saydam", bicim=".png"), m)
    assert s.shape == (400, 600, 4) and s[0, 0, 3] == 0 and s[150, 200, 3] == 255
    assert yakin(toplu.olustur(c, is_(sil=True, zemin="saydam"), m)[0, 0], 255)
    # konuyu ortala: 200x100'lük kutu (ve 2 piksellik kenarı) ölçünün ortasına, boşluklu gelir
    s = toplu.olustur(c, is_(sil=True, ortala=True, boyut="kutu", en=500, boy=500, pay=10, renk="#00ff00"), m)
    dolu = np.abs(s.astype(int) - (0, 255, 0)).max(2) > 60
    xs, ys = np.flatnonzero(dolu.any(0)), np.flatnonzero(dolu.any(1))
    assert s.shape == (500, 500, 3) and abs(xs[0] - 50) <= 2 and abs(xs[-1] - 449) <= 2 and abs(ys[0] + ys[-1] - 499) <= 2, (xs[[0, -1]], ys[[0, -1]])
    s = toplu.olustur(c, is_(sil=True, ortala=True, pay=10), m)
    assert s.shape == (104 + 2 * 26, 204 + 2 * 26, 3), s.shape
    # ölçü: sığdırınca zemin görünür, doldurunca görünmez, uzun kenar yalnız küçültür
    s = toplu.olustur(c, is_(boyut="kutu", en=300, boy=300))
    assert s.shape == (300, 300, 3) and yakin(s[5, 150], 255) and yakin(s[150, 5], MAVI)
    s = toplu.olustur(c, is_(boyut="kutu", en=300, boy=300, yerlesim="doldur", pay=20))
    assert s.shape == (300, 300, 3) and yakin(s[5, 5], MAVI)
    s = toplu.olustur(c, is_(boyut="kutu", en=300, boy=300, zemin="bulanik"))
    assert yakin(s[2, 280], MAVI, 12)
    assert toplu.olustur(c, is_(boyut="uzun", uzun=300)).shape == (200, 300, 3)
    assert toplu.olustur(c, is_(boyut="uzun", uzun=5000)).shape == c.shape
    for w, h, t in ((1, 1, {}), (3000, 7, {}), (7, 3000, {"yerlesim": "doldur"}), (333, 777, {"pay": 40})):  # uç oranlar
        assert toplu.olustur(np.zeros((h, w, 3), np.uint8), is_(boyut="kutu", en=123, boy=457, **t)).shape == (457, 123, 3)
    assert (c == once).all(), "girdi değişmez"
    # filigran saydam yerde de görünür
    s = dosya.susle(toplu.olustur(c, is_(sil=True, zemin="saydam", bicim=".png"), m), {**dosya.SUS, "filigran": "yazi", "yazi": "Deneme", "saydam": 100})
    assert s.shape[2] == 4 and s[350:, 400:, 3].max() == 255 and s[:50, :50, 3].max() == 0
    print("tamam: hesap")


def test_uygula(d):
    c, m = ornek()
    yol = d / "ürün.jpg"
    e = Image.Exif()
    e[271] = "Kamera"
    e.get_ifd(0x8825)[1] = "N"
    Image.fromarray(c).save(yol, quality=95, exif=e)
    ham, p, asil = yol.read_bytes(), islem.varsayilan(), arkaplan.konu_maskesi
    try:
        arkaplan.konu_maskesi = lambda im: m
        t = is_(sil=True, zemin="saydam", bicim=".png")
        toplu.uygula(yol, toplu.hedef(yol, t), p, t)
        assert toplu.hedef(yol, t) == d / "Toplu" / "ürün_duzenli.png"
        with Image.open(d / "Toplu" / "ürün_duzenli.png") as r:
            assert r.mode == "RGBA" and r.getpixel((0, 0))[3] == 0 and r.getexif()[271] == "Kamera"
        # Ayzıt ayarı işlenir, konum istenirse silinir, zemin fotoğrafı bütün ölçüyü kaplar
        Image.fromarray(np.full((50, 90, 3), (0, 200, 0), np.uint8)).save(d / "zemin.png")
        t = is_(sil=True, zemin="foto", zemin_foto=str(d / "zemin.png"), boyut="kutu", en=200, boy=300, bilgi="konumsuz", klasor=str(d / "çıktı"))
        toplu.uygula(yol, toplu.hedef(yol, t), {**p, "doygunluk": -100.0}, t)
        with Image.open(d / "çıktı" / "ürün_duzenli.jpg") as r:
            assert r.size == (200, 300) and yakin(r.getpixel((3, 3)), (0, 200, 0), 8) and 0x8825 not in r.getexif() and r.getexif()[271] == "Kamera"
            x = r.getpixel((66, 142))
            assert max(x) - min(x) < 12, x
        # konu yoksa dosya yazılmaz; aslın üstüne hiçbir yoldan yazılmaz
        arkaplan.konu_maskesi = lambda im: None
        for hedef, hata, u in ((d / "yok.jpg", "konu bulunamadı", is_(sil=True)), (yol, "Orijinal", is_())):
            try:
                toplu.uygula(yol, hedef, p, u)
                raise AssertionError("hata vermeliydi")
            except ValueError as h:
                assert hata in str(h)
        assert not (d / "yok.jpg").exists() and yol.read_bytes() == ham
    finally:
        arkaplan.konu_maskesi = asil
    if arkaplan.MODEL.exists():
        y, x = np.mgrid[:400, :600]
        im = np.full((400, 600, 3), 225, np.uint8)
        im[(x - 300) ** 2 + (y - 200) ** 2 < 110 ** 2] = (190, 40, 30)
        s = toplu.olustur(im, is_(sil=True, renk="#0000ff"), toplu.konu(im))
        assert yakin(s[10, 10], (0, 0, 255), 12) and yakin(s[200, 300], (190, 40, 30), 12)
    else:
        print("atlandı: arka plan modeli yok")
    print("tamam: dosya")


def test_kayit(d):
    yol = d / "toplu.json"
    assert toplu.oku(yol) == (toplu.temizle({}), {})
    t = is_(sil=True, en=777, sus={**dosya.SUS, "filigran": "yazi", "yazi": "© Ş"})
    toplu.yaz(yol, t, {"İşim": t})
    assert toplu.oku(yol) == (t, {"İşim": t})
    b = toplu.temizle({"sil": 1, "zemin": "uçan", "en": 10 ** 9, "renk": "mavi gibi", "pay": -4, "sus": {"filigran": 3, "cerceve": "1:1"}, "boyut": []})
    assert (b["sil"], b["zemin"], b["en"], b["renk"], b["pay"], b["boyut"]) == (False, "renk", 10000, "#ffffff", 0, "yok")
    assert b["sus"] == dosya.SUS, "çerçeve bu işte yok"
    for bozuk in ("{", "[]", '{"son": 3, "isler": [1]}', '{"isler": {"a": null}}'):
        yol.write_text(bozuk, encoding="utf-8")
        assert toplu.oku(yol)[0] == toplu.temizle({})
    for ad, h in toplu.HAZIR.items():
        assert {k: toplu.temizle(h)[k] for k in h} == h, ad
    print("tamam: kayıt")


def test_pencere(d, cikti):
    a = QApplication.instance()
    c, m = ornek()
    yollar = [d / f"foto {i}.jpg" for i in range(4)]
    acilan, asil = [], arkaplan.konu_maskesi
    isci, kayit = Isci(None, True), d / "toplu.json"
    kayit.unlink(missing_ok=True)

    def bekle(kosul):
        son = time.time() + 15
        while not kosul():
            assert time.time() < son, "zaman aşımı"
            QTest.qWait(10)

    def ac(yol):
        acilan.append(yol)
        return c
    try:
        arkaplan.konu_maskesi = lambda im: m
        p = TopluPenceresi(None, isci, kayit, yollar[:2], yollar, yollar[1], ac)
        p.show()

        def renk(x, y):
            r = p.onizleme.pixmap()  # hazırlanırken yazı durur
            return r.toImage().pixelColor(x, y).getRgb()[:3] if r else (-99,) * 3
        bekle(lambda: p.onizleme.pixmap())
        assert acilan == [yollar[1]] and p.yollar() == yollar[:2] and "foto 1" in p.ad.text()
        assert yakin(renk(3, 3), MAVI) and p.satirlar["zemin"].isHidden() and not p.zemin_yok.isHidden() and p.satirlar["kutu"].isHidden()
        # hazır iş bütün adımları kurar, önizleme değişir; bir ayar oynayınca adı düşer
        p.kayitli.setCurrentIndex(p.kayitli.findText("Ürün fotoğrafı: beyaz zemin, kare"))
        p.kayitli.activated.emit(p.kayitli.currentIndex())
        assert p.sil.isChecked() and p.en.value() == 1600 and not p.satirlar["zemin"].isHidden() and p.satirlar["yerlesim"].isHidden() and not p.sil_d.isEnabled()
        bekle(lambda: yakin(renk(3, 3), 255))
        assert acilan == [yollar[1]], "fotoğraf bir kez açılır"
        if cikti:
            p.grab().save(str(cikti / "toplu.png"))
        assert p.kayitli.currentData()
        p.pay.setValue(20)
        assert p.kayitli.currentData() is None
        # saydam zemin ve JPEG: uyarı çıkar, PNG seçince kaybolur ve kalite gizlenir
        p.zemin.setCurrentIndex(p.zemin.findData("saydam"))
        assert not p.uyari.isHidden()
        p.bicim.setCurrentIndex(p.bicim.findData(".png"))
        assert p.uyari.isHidden() and p.satirlar["kalite"].isHidden()
        bekle(lambda: yakin(renk(3, 3), 205))
        # adla sakla, sil
        QInputDialog.getText = lambda *x, **k: ("Benim işim", True)
        QMessageBox.question = lambda *x: QMessageBox.Yes
        p.kaydet_d.click()
        assert p.kayitli.currentData() == "Benim işim" and p.sil_d.isEnabled()
        assert json.loads(kayit.read_text(encoding="utf-8"))["isler"]["Benim işim"]["pay"] == 20
        p.sil_d.click()
        assert p.kayitli.findData("Benim işim") < 0 and not p.isler
        p.kaydet_d.click()
        # öbür fotoğrafta dene, hepsini seç
        p.ileri.click()
        bekle(lambda: len(acilan) == 2)
        assert acilan[-1] == yollar[0]
        p.hangi.setCurrentIndex(1)
        assert p.yollar() == yollar
        # konu yoksa önizleme nedenini söyler
        arkaplan.konu_maskesi = lambda im: None
        p.geri.click()
        bekle(lambda: "konu bulunamadı" in p.onizleme.text())
        # seçilmemiş zemin fotoğrafı sorulur, vazgeçince iş başlamaz
        p.zemin.setCurrentIndex(p.zemin.findData("foto"))
        sorulan = []
        p._resim_sec = lambda baslik, yol: sorulan.append(baslik) or ""
        p.accept()
        assert sorulan and p.isVisible()
        p.sil.setChecked(False)
        p.boyut.setCurrentIndex(p.boyut.findData("uzun"))
        p.accept()
        assert not p.isVisible() and p.son["boyut"] == "uzun"
        # yeniden açınca son ayarlar ve kayıtlı iş durur; tek seçimde önce şeridin hepsi gelir
        p = TopluPenceresi(None, isci, kayit, yollar[:1], yollar, yollar[0], ac)
        assert p.boyut.currentData() == "uzun" and p.kayitli.findData("Benim işim") > 0 and p.yollar() == yollar and p.hangi.count() == 2
        p.reject()
        p = TopluPenceresi(None, isci, kayit, yollar[:1], yollar[:1], yollar[0], ac)
        p._onizle()
        assert p.yollar() == yollar[:1] and not p.hangi.isEnabled() and not p.ileri.isEnabled()
        p.reject()
    finally:
        arkaplan.konu_maskesi = asil
        isci.kapat()
    a.processEvents()
    print("tamam: pencere")


if __name__ == "__main__":
    a = QApplication([])
    cikti = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    with tempfile.TemporaryDirectory() as d:
        test_olustur()
        test_uygula(Path(d))
        test_kayit(Path(d))
        test_pencere(Path(d), cikti)
