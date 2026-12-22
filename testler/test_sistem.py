# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Dışa aktarma kuyruğu, çalışma alanları, şablonlar ve eklentiler. Çalıştır: python testler/test_sistem.py [görüntü klasörü]"""
import json
import sys
import tempfile
import threading
from pathlib import Path

import numpy as np
from PIL import Image
from PyQt5.QtCore import Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QDialog, QFileDialog, QInputDialog, QMessageBox

import ortam  # noqa: F401  tayf/ yolunu ekler, ilk sırada kalmalı
import eklenti
import katman as K
import sablon
import uygulama
from cizim import Cizim
from sayfa import Sayfa
from test_uygulama import bekle


def gizli(w):
    w.setAttribute(Qt.WA_DontShowOnScreen)
    w.show()
    return w


def test_kuyruk(d, cek):
    w = gizli(uygulama.Pencere())
    kapi, basladi, biten = threading.Event(), threading.Event(), []

    def is_(i):
        def f():
            basladi.set()
            kapi.wait(20)
            if i == 3:
                raise OSError("disk dolu")
            biten.append(i)
        return f
    w.kuyruk_ac()
    k = w.kuyruk_pencere
    hatalar, uyari = [], QMessageBox.warning
    QMessageBox.warning = lambda *a: hatalar.append(a[-1])
    try:
        for i in range(6):
            w._aktar_ekle(d / f"{i}.jpg", is_(i))
        assert basladi.wait(10)
        assert [k.liste.item(i).text().split("·")[1].strip() for i in range(3)] == ["Yazılıyor", "Bekliyor", "Bekliyor"]
        k.liste.setCurrentRow(0)
        assert not k.b_iptal.isEnabled(), "yazılan iş iptal edilemez"
        k.liste.setCurrentRow(1)
        k.b_iptal.click()
        assert [s["durum"] for s in w.kuyruk[:3]] == ["Bekliyor", "İptal edildi", "Bekliyor"] and w.aktar["kalan"] == 5
        cek(k, "60_kuyruk")
        kapi.set()
        bekle(lambda: not w.aktar["kalan"])
    finally:
        QMessageBox.warning = uyari
    assert biten == [0, 2, 4, 5] and len(hatalar) == 1 and "disk dolu" in hatalar[0]
    assert [s["durum"] for s in w.kuyruk] == ["Tamam", "İptal edildi", "Tamam", "Olmadı: disk dolu", "Tamam", "Tamam"]
    kapi.clear()
    basladi.clear()
    for i in (10, 11, 12):
        w._aktar_ekle(d / f"{i}.jpg", is_(i))
    assert basladi.wait(10)
    w._aktarmayi_durdur()  # süren tamamlanır, kalanlar iptal
    kapi.set()
    bekle(lambda: not w.aktar["kalan"])
    assert biten[-1] == 10 and [s["durum"] for s in w.kuyruk[-3:]] == ["Tamam", "İptal edildi", "İptal edildi"]
    k.b_temizle.click()
    assert not w.kuyruk and not k.liste.count()
    w.close()


def test_alan(cek):
    w = gizli(uygulama.Pencere())
    ilk = w._alan_oku()
    assert ilk["panel"] and ilk["serit"] and "Işık" in ilk["acik"]
    adlar = {b.text() for b, _ in w.bolumler}
    for ad, a in uygulama.ALANLAR.items():
        assert set(a["acik"]) <= adlar, (ad, "panelde olmayan bölüm")
        w._alan_sec(ad)
        assert sorted(w._alan_oku()["acik"]) == sorted(a["acik"]) and w._alan_oku()["panel"] == a["panel"]
    w._alan_sec("Renk")
    w.bolumler[0][0].setChecked(True)
    benim, metin = w._alan_oku(), QInputDialog.getText
    try:
        QInputDialog.getText = lambda *a, **k: ("Benim", True)
        w._alan_kaydet()
    finally:
        QInputDialog.getText = metin
    w.close()
    w = gizli(uygulama.Pencere())  # yeniden açılınca aynı düzen gelir
    assert w._alan_oku() == benim
    w.alan_menu.aboutToShow.emit()
    assert [e.text() for e in w.alan_menu.actions() if e.isChecked()] == ["Benim"]
    w._egitim_baslat(lambda p: None)  # tur, gösterdiği yerleri açık bulmalı
    assert w._alan_oku() == ilk
    bekle(lambda: w.foto)
    w._alan_sec("")
    assert w._alan_oku() == ilk
    cek(w, "61_alan")
    w.close()
    (uygulama.VERI / "alanlar.json").write_text(json.dumps({"Benim": {"acik": 3}, "x": [], "y": {"acik": [], "panel": 1, "serit": True}}), encoding="utf-8")
    w._alan_sec("Benim")  # bozuk dosya: varsayılana döner
    assert w._alan_oku() == ilk and w._alanlar().keys() == uygulama.ALANLAR.keys()


def test_sablon(d, cek):
    for sinif in (K.Studyo, Cizim, Sayfa):
        w = gizli(sinif())
        w.VERI = d / "veri"
        w.resize(1280, 800)
        ac, kaydet, metin = sablon.SablonPenceresi.exec_, QFileDialog.getSaveFileName, QInputDialog.getText
        gorulen = []

        def sec(p, i):
            gorulen.append([p.liste.item(j).text() for j in range(p.liste.count())])
            p.liste.setCurrentRow(i % p.liste.count())
            assert p.sil_dugme.isEnabled() == isinstance(p.liste.currentItem().data(Qt.UserRole), Path)
            if i == 0:
                cek(gizli(p), f"62_sablon_{w.BOLUM}")
            p.sec()
            return QDialog.Accepted
        try:
            for i in range(len(sablon.HAZIR[w.BOLUM])):
                sablon.SablonPenceresi.exec_ = lambda p, i=i: sec(p, i)
                w.sablondan()
                assert w.s.w and w.proje is None and w.sira == w.kayitli
                if w.BOLUM == 3:  # hiçbir şablonda metin kutusundan taşmasın
                    assert not [k.ad for s in (w.ana, *w.sayfalar) for k in s if k.yazi and k.tasti()]
                for k in w.s.katmanlar:  # yazılar sayfanın dışına çıkmasın
                    if k.yazi:
                        r = k.matris().mapRect(K.QRectF(0, 0, *k.boyut()))
                        assert r.left() >= 0 and r.right() <= w.s.w, (gorulen[-1][i], k.ad)
                cek(w, f"63_{w.BOLUM}_{i}")
            w.s.katmanlar[0].opaklik = 0.5
            w.adim()
            QInputDialog.getText = lambda *a, **k: ('Benim: "şablon".', True)
            w.sablon_kaydet()
            yol = w._sablon_klasoru() / f"Benim_ _şablon_{w.UZANTI}"
            assert yol.exists() and yol.with_suffix(".png").exists(), list(yol.parent.iterdir())
            once = yol.read_bytes()
            w.kayitli = w.sira
            sablon.SablonPenceresi.exec_ = lambda p: sec(p, -1)
            w.sablondan()
            assert gorulen[-1][-1] == yol.stem and w.s.katmanlar[0].opaklik == 0.5 and w.proje is None
            QFileDialog.getSaveFileName = lambda *a: (str(d / f"is{w.UZANTI}"), "")
            assert w.proje_kaydet() and yol.read_bytes() == once, "Kaydet şablonun üstüne yazmaz"
        finally:
            sablon.SablonPenceresi.exec_, QFileDialog.getSaveFileName, QInputDialog.getText = ac, kaydet, metin
        p = sablon.SablonPenceresi(w, w.BOLUM, w._sablon_klasoru(), w.UZANTI)
        p.liste.setCurrentRow(p.liste.count() - 1)
        soru, QMessageBox.question = QMessageBox.question, lambda *a, **k: QMessageBox.Yes
        try:
            p.sil()
        finally:
            QMessageBox.question = soru
        assert not list(yol.parent.iterdir())
        w.kayitli = w.sira
        w.close()


def test_eklenti_kodu():
    im = np.random.default_rng(1).integers(0, 255, (20, 30, 3), np.uint8)
    once = im.copy()
    assert (eklenti.calistir(b"def uygula(rgb):\n    rgb[:] = 0\n    return rgb", "a.py", im) == 0).all() and (im == once).all()
    for kod, beklenen in ((b"x = (", "SyntaxError"), (b"def uygula(rgb):\n    x = 1\n    return rgb[99]", "satır 3"), (b"import sys\nsys.exit(0)", "SystemExit"),
                          (b"y = 1", "uygula(rgb)"), (b"def uygula(rgb): pass", "uint8"), (b"def uygula(rgb): return rgb[:5]", "uint8"),
                          (b"def uygula(rgb): return rgb / 2", "uint8"), (b"import olmayan_modul", "olmayan_modul"), (b"\xff\xfe\x00", "a.py")):
        try:
            eklenti.calistir(kod, "a.py", im)
        except ValueError as e:
            assert beklenen in str(e), (kod, e)
        else:
            raise SystemExit(f"hatalı eklenti kabul edildi: {kod}")


def test_eklenti(d, cek):
    w = gizli(K.Studyo())
    w.VERI = d / "veri2"
    im = np.random.default_rng(2).integers(0, 255, (120, 161, 3), np.uint8)
    Image.fromarray(im).save(d / "e.png")
    w.resimden_ac(K.resim_oku(d / "e.png"), "e", str(d / "e.png"))
    w.eklenti_menu.aboutToShow.emit()
    assert [e.text() for e in w.eklenti_menu.actions()][0] == "Eklenti ekle..."
    w.eklenti_ornek()
    yol = w._eklenti_klasoru() / "ters.py"
    yol.write_text("def uygula(rgb):\n    return 255 - rgb\n", encoding="utf-8")
    w.eklenti_menu.aboutToShow.emit()
    assert {"ters", "sıcak siyah beyaz"} <= {e.text() for e in w.eklenti_menu.actions()}

    def piksel():
        return K.dizi(w.s.katmanlar[0].im)[:, :161, 2::-1].copy()
    sorulan, cevap, exec_, basilan = [], [False], QMessageBox.exec_, QMessageBox.clickedButton
    QMessageBox.exec_ = lambda k: sorulan.append(k.text()) or 0
    QMessageBox.clickedButton = lambda k: k.buttons()[0] if (k.buttonRole(k.buttons()[0]) == QMessageBox.AcceptRole) == cevap[0] else k.buttons()[1]
    try:
        w.eklenti_calistir(yol)
        assert len(sorulan) == 1 and (piksel() == im).all(), "onaysız çalışmaz"
        cevap[0] = True
        w.eklenti_calistir(yol)
        assert len(sorulan) == 2 and (piksel() == 255 - im).all()
        w.git(-1)
        assert (piksel() == im).all(), "geri alınabilir"
        secim = np.zeros((120, 161), np.uint8)
        secim[10:50, 20:60] = 255
        w.s.sec(secim)
        w.eklenti_calistir(yol)
        beklenen = im.copy()
        beklenen[10:50, 20:60] = 255 - im[10:50, 20:60]
        assert len(sorulan) == 2 and (piksel() == beklenen).all(), "onaylanan bir daha sorulmaz, seçimin dışı değişmez"
        w.s.sec(None)
        yol.write_text("def uygula(rgb):\n    return rgb * 0\n", encoding="utf-8")
        cevap[0] = False
        w.eklenti_calistir(yol)
        assert len(sorulan) == 3 and (piksel() == beklenen).all(), "içeriği değişen eklenti yeniden sorulur"
        a = K.dizi(w.s.katmanlar[0].im)  # yarı saydam ve boş piksel: renk alfayı aşmaz
        a[:40] = 0
        a[40:80] = 60, 30, 10, 100
        yol.write_text("def uygula(rgb):\n    return 255 - rgb\n", encoding="utf-8")
        w.eklenti_calistir(yol)
        a = K.dizi(w.s.katmanlar[0].im)[:, :161]
        assert (a[..., :3] <= a[..., 3:]).all() and (a[:40] == 0).all() and abs(int(a[60, 5, 0]) - 40) <= 1 and a[60, 5, 3] == 100
        w.ayar_ekle("renk")
        w.eklenti_calistir(yol)  # ayar katmanında yalnızca ileti
        assert len(sorulan) == 3
    finally:
        QMessageBox.exec_, QMessageBox.clickedButton = exec_, basilan
    w.kayitli = w.sira
    w.close()


if __name__ == "__main__":
    cikti = Path(sys.argv[1]) if len(sys.argv) > 1 else None

    def cek(w, ad):
        if cikti:
            QTest.qWait(300)
            w.grab().save(str(cikti / f"{ad}.png"))
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        uygulama.VERI = d / "veri"
        a = uygulama.uygulama()
        for ad, f in (("kuyruk", lambda: test_kuyruk(d, cek)), ("alan", lambda: test_alan(cek)), ("sablon", lambda: test_sablon(d, cek)),
                      ("eklenti kodu", test_eklenti_kodu), ("eklenti", lambda: test_eklenti(d, cek))):
            f()
            print("tamam", ad)
