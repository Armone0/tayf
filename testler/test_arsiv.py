# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Kütüphane düzeni: önbellek, koleksiyon, benzerler, toplu adlandırma. Çalıştır: python testler/test_arsiv.py [ekran görüntüsü klasörü]"""
import json
import os
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
from PIL import Image
from PyQt5.QtCore import Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QInputDialog, QMessageBox

import ortam  # noqa: F401  tayf/ yolunu ekler, ilk sırada kalmalı
import arsiv
import dosya
import islem
import kutuphane
import uygulama
from test_uygulama import bekle


def foto(yol, tohum=0, exif=b"", boy=(240, 160), kalite=92):
    """Her tohum başka bir manzara; aynı tohum başka boyda da aynı görünür."""
    r = np.random.default_rng(tohum).integers(20, 235, (6, 8, 3), np.uint8)
    yol.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(r).resize(boy, Image.BICUBIC).save(yol, **({"quality": kalite} if yol.suffix == ".jpg" else {}), **({"exif": exif} if exif else {}))
    return yol


def exif(tarih="2024:05:17 10:20:30", makine=("Canon", "EOS R5"), yon=1, lens="RF50mm"):
    e = Image.Exif()
    e[271], e[272], e[274] = *makine, yon
    e.get_ifd(0x8769).update({34855: 400, 37386: 50.0, 33437: 2.8, 33434: 1 / 200, 42036: lens, 36867: tarih})
    e.get_ifd(0x8825).update({1: "N", 2: (41.0, 0.0, 29.628), 3: "W", 4: (28.0, 58.0, 42.096)})
    return e.tobytes()


def icerik(d):
    return {f.name: f.read_bytes() for f in d.iterdir() if f.is_file()}


def test_cekim_onbellek(d):
    assert arsiv._ay({"tarih": "2024-99-01", "degisme": "2023-02-01 00:00:00"}).endswith("2023"), "bozuk tarih dosyanınkine döner"
    a, b, c, r = foto(d / "a.jpg", 1, exif(yon=6)), foto(d / "alt" / "b.png", 2, exif("2023:01:02 03:04:05", ("Nikon", "Z6"))), d / "bozuk.jpg", d / "ham.dng"
    c.write_bytes(b"degil")
    foto(d / "g.tif", 3, exif()).rename(r)
    kayit = d / "onbellek.json"
    ham = icerik(d)
    k = arsiv.tara([str(d)], kayit)
    assert set(k) == {a, b, c, r} and all(x["bilgi"] is None for x in k.values())
    okunan, gercek = [], arsiv.cekim_oku
    arsiv.cekim_oku = lambda y: okunan.append(y) or gercek(y)
    try:
        s = arsiv.cekimleri_oku(list(k), kayit)
        assert s[a]["tarih"] == "2024-05-17 10:20:30" and s[a]["makine"] == "Canon EOS R5"
        for parca in ("Canon EOS R5", "RF50mm", "ISO 400 · 50 mm · f/2.8 · 1/200 sn", "Çekim: 2024-05-17 10:20", "160 x 240", "KB", "Konum: 41.00823, -28.97836"):
            assert parca in s[a]["bilgi"], (parca, s[a]["bilgi"])
        assert s[b]["makine"] == "Nikon Z6" and s[c]["tarih"] == s[c]["makine"] == "" and s[r]["makine"] == "Canon EOS R5"
        assert s[a]["lens"] == s[r]["lens"] == "RF50mm" and s[c]["lens"] == "" and all(x["lens"] is None for x in k.values())
        assert "ISO 400 · 50 mm" in s[r]["bilgi"] and "RF50mm" in s[r]["bilgi"] and s[r]["tarih"] == s[a]["tarih"], s[r]
        assert len(okunan) == 4
        # ikinci tarama hiçbir fotoğrafı açmaz; yalnız değişen yeniden okunur
        k = arsiv.tara([str(d)], kayit)
        assert k[a]["tarih"] == s[a]["tarih"] and all(x["bilgi"] is not None for x in k.values())
        arsiv.cekimleri_oku(list(k), kayit)
        assert len(okunan) == 4
        foto(a, 1, exif("2025:01:01 00:00:00"))
        os.utime(a, ns=(1, 1))
        assert arsiv.tara([str(d)], kayit)[a]["tarih"] is None
        assert arsiv.cekimleri_oku(list(k), kayit)[a]["tarih"] == "2025-01-01 00:00:00" and okunan[4:] == [a]
        # yarıda kesilen okuma eldekini saklar
        kayit.unlink()
        n = len(okunan)
        assert len(arsiv.cekimleri_oku(list(k), kayit, lambda: len(okunan) >= n + 2)) == 2 and len(arsiv.onbellek_oku(kayit)) == 2
    finally:
        arsiv.cekim_oku = gercek
    eski = {str(a): [a.stat().st_size, a.stat().st_mtime_ns, "", "Canon EOS R5", "eski"]}  # lens eklenmeden önceki kayıt
    kayit.write_text(json.dumps(eski), encoding="utf-8")
    assert arsiv.tara([str(d)], kayit)[a]["bilgi"] is None and arsiv.cekimleri_oku([a], kayit)[a]["lens"] == "RF50mm"
    for bozuk in ("[]", "{", '{"a": 3, "b": [1, 2, 3, 4, 5]}'):
        kayit.write_text(bozuk)
        assert arsiv.onbellek_oku(kayit) == {}
    assert {k: v for k, v in icerik(d).items() if k not in ("a.jpg", "onbellek.json")} == {k: v for k, v in ham.items() if k != "a.jpg"}
    assert not arsiv._gps({1: "N", 2: (float("nan"), 0, 0), 3: "E", 4: (1, 1, 1)}) and not arsiv._gps({})


def test_sira_koleksiyon():
    def k(tarih, yildiz):
        return {"tarih": tarih, "yildiz": yildiz, "degisme": "2020-02-01 00:00:00"}
    A, B, C = (Path("k", a) for a in ("B.jpg", "a.jpg", "Işık.jpg"))
    d = {A: k("2024-05-01 10:00:00", 0), B: k("", 5), C: k("2024-05-30 10:00:00", 5)}
    assert arsiv.sirala(d, 0) == [("A", [B]), ("B", [A]), ("I", [C])]
    assert arsiv.sirala(d, 1) == [("Mayıs 2024", [C, A]), ("Şubat 2020", [B])]
    assert arsiv.sirala(d, 2) == [("★★★★★", [B, C]), ("Yıldızsız", [A])]
    iyi = {"ad": "Yaz", "ara": "deniz", "yildiz": 3, "klasor": None, "makine": "X", "lens": None}
    bozuk = [5, {}, {**iyi, "ad": " "}, {**iyi, "yildiz": 9}, {**iyi, "yildiz": True}, {**iyi, "klasor": 3}, {**iyi, "lens": 3}, {**iyi, "ara": None}, {**iyi, "isaret": 9}, {**iyi, "isaret": "x"}]
    assert arsiv.koleksiyonlar({"koleksiyonlar": [*bozuk, iyi]}) == [{**iyi, "isaret": 0}]
    assert arsiv.koleksiyonlar({"koleksiyonlar": [{**iyi, "isaret": 4}]}) == [{**iyi, "isaret": 4}]
    assert arsiv.koleksiyonlar({"koleksiyonlar": [{a: v for a, v in iyi.items() if a != "lens"}]}) == [{**iyi, "isaret": 0}], "eski kayıt"
    assert arsiv.koleksiyonlar({}) == arsiv.koleksiyonlar({"koleksiyonlar": 3}) == []


def test_kunye(d):
    p = islem.temizle({"baslik": "Boğaz", "not": 5, "yildiz": 2})
    assert p["baslik"] == "Boğaz" and p["not"] == "" and {"baslik", "not"} <= set(islem.YEREL)
    y = foto(d / "a.jpg")
    assert dosya.kunye_oku(y) == {"yildiz": 0, "bayrak": 0, "renk_etiketi": 0, "etiket": [], "baslik": "", "not": ""}
    dosya.ayar_yolu(y).write_text("[1]")
    assert dosya.ozet_oku(y) == (0, []) and dosya.ayar_yolu(y).exists()


def test_benzer(d):
    a = foto(d / "a.jpg", 1, boy=(1200, 800))
    kopya = d / "kopya.jpg"
    kopya.write_bytes(a.read_bytes())
    kucuk = foto(d / "kucuk.jpg", 1, boy=(300, 200), kalite=40)
    im = np.asarray(Image.open(a)).astype(np.float32)
    acik = d / "acik.png"
    Image.fromarray(np.clip(im * 0.8 + 30, 0, 255).astype(np.uint8)).save(acik)
    baska = [foto(d / f"baska{i}.jpg", 10 + i) for i in range(30)]
    ikiz = d / "ikiz.jpg"
    ikiz.write_bytes(baska[0].read_bytes())
    for i, renk in enumerate((0, 255)):  # düz renkler birbirine benzer sayılmaz
        Image.new("RGB", (90, 60 + i), (renk,) * 3).save(d / f"duz{i}.png")
    (d / "bozuk.jpg").write_bytes(b"degil")
    ham, adimlar = icerik(d), []
    sonuc = arsiv.benzerler(sorted(d.iterdir()) + [d / "yok.jpg"], ilerle=lambda n, t: adimlar.append((n, t)))
    assert [(ayni, {y.name for y in ys}) for ayni, ys in sonuc] == [(True, {"baska0.jpg", "ikiz.jpg"}),
                                                                  (False, {"a.jpg", "kopya.jpg", "kucuk.jpg", "acik.png"})], sonuc
    assert adimlar and icerik(d) == ham
    assert arsiv.benzerler([a, kucuk], lambda: True) is None
    # 5000 iz: rastgele olanlar gruplanmaz, hepsi aynı olsa bile hızlı
    iz = np.random.default_rng(0).integers(0, 2 ** 63, (5000, 2), np.uint64)
    iz[4000] = iz[7] ^ np.uint64(5)
    t = time.perf_counter()
    assert arsiv.grupla(iz) == [[7, 4000]]
    sure = time.perf_counter() - t
    print(f"5000 fotoğrafı karşılaştırma: {sure:.2f} sn")
    assert sure < 5 and len(arsiv.grupla(np.zeros((5000, 2), np.uint64))[0]) == 5000 and arsiv.grupla([]) == []


def test_ad_plani(d):
    a, b, c = (foto(d / ad, i) for i, ad in enumerate(("a.jpg", "b {no}.JPG", "dolu 003.png")))
    t = "2024-05-17 10:20:30"

    def adlar(desen, *yollar):
        return [y.name for _, y in arsiv.ad_plani([(y, t) for y in yollar], desen)]
    assert adlar("{tarih} {ad} {no}", a, b) == ["2024-05-17 a 001.jpg", "2024-05-17 b {no} 002.JPG"]
    assert adlar("x", a, b) == ["x.jpg", "x (2).JPG"]  # büyük küçük harf Windows'ta aynı ad
    assert adlar("dolu 003", foto(d / "k.png")) == ["dolu 003 (2).png"]
    assert adlar("{ad}", a) == ["a.jpg"] and adlar(" {ad} ", a) == ["a.jpg"]
    dosya.json_yaz(dosya.ayar_yolu(d / "sahipsiz.jpg"), {"yildiz": 5})
    assert adlar("sahipsiz", a) == ["sahipsiz (2).jpg"]  # başkasının ayarı fotoğrafa geçmesin
    for kotu in ("", "  ", "a/b", "a\\b", "a:b", "a?", "a*", 'a"', "<a>", "a|b", "a\tb", "CON", "nul", "com1", "LPT9.x", "{tarh}", "{ad", "ad}", "{{ad}}", "x" * 250):
        try:
            adlar(kotu, a)
        except ValueError:
            continue
        raise AssertionError(kotu)


def test_adlandir(d):
    def kur(ad):
        k = d / ad
        for i, harf in enumerate("abcd"):
            foto(k / f"{harf}.jpg", i)
            if harf != "c":
                dosya.json_yaz(dosya.ayar_yolu(k / f"{harf}.jpg"), {"baslik": harf})
        return k

    def esler(k):
        """{ad: (resim, ayarı)}: resim hangi harfse ayarı da o harf olmalı"""
        return {f.name: (f.read_bytes(), dosya.kunye_oku(f)["baslik"]) for f in k.glob("*.jpg")}
    planlar = {"duz": "a>x", "zincir": "a>b b>c c>d d>e", "ters": "d>e c>d b>c a>b", "takas": "a>b b>a", "dongu": "a>b b>c c>a d>D", "karisik": "a>c c>a b>z d>b"}
    for ad, metin in planlar.items():
        k = kur(ad)
        once, ham = esler(k), icerik(k)
        plan = [(k / f"{e}.jpg", k / f"{y}.jpg") for e, y in (p.split(">") for p in metin.split())]
        beklenen = {**once}
        for e, _ in plan:
            del beklenen[e.name]
        beklenen.update({y.name: once[e.name] for e, y in plan})
        yer, hata = arsiv.adlandir(plan)
        assert not hata and yer == dict(plan) and esler(k) == beklenen, (ad, hata, yer)
        assert len(icerik(k)) == len(ham) and {f.name for f in k.glob("*.jpg")} == set(beklenen)
        geri, hata = arsiv.adlandir([(y, e) for e, y in yer.items()])
        assert not hata and icerik(k) == ham, ad
    # hangi adımda hata olursa olsun her şey eski yerine döner
    gercek = os.rename
    for ad, metin in planlar.items():
        for bozuk in range(12):
            k = kur(f"{ad}{bozuk}")
            ham, sayac = icerik(k), []

            def sahte(e, y):
                sayac.append(1)
                if len(sayac) == bozuk + 1:
                    raise OSError("disk doldu")
                gercek(e, y)
            os.rename = sahte
            try:
                yer, hata = arsiv.adlandir([(k / f"{e}.jpg", k / f"{y}.jpg") for e, y in (p.split(">") for p in metin.split())])
            finally:
                os.rename = gercek
            assert (yer == {} and "disk doldu" in hata and icerik(k) == ham) if len(sayac) > bozuk else not hata, (ad, bozuk, yer, hata)
    # dolu adın üstüne yazılmaz; açık tutulan dosyada da geri dönülür
    k = kur("dolu")
    ham = icerik(k)
    yer, hata = arsiv.adlandir([(k / "a.jpg", k / "y.jpg"), (k / "b.jpg", k / "c.jpg")])
    assert not yer and "c.jpg zaten var" in hata and icerik(k) == ham
    if sys.platform == "win32":
        for kilitli in ("b.jpg", "b.jpg.duzen.json"):
            with open(k / kilitli, "rb"):
                yer, hata = arsiv.adlandir([(k / "a.jpg", k / "y.jpg"), (k / "b.jpg", k / "z.jpg")])
            assert not yer and hata and icerik(k) == ham
    # geri dönüş de başarısızsa gerçek durum bildirilir, dosya kaybolmaz
    sayac = []

    def inatci(e, y):
        sayac.append(1)
        if len(sayac) > 2:  # a ve ayarı taşındı, sonrası hep hata
            raise OSError("takıldı")
        gercek(e, y)
    os.rename = inatci
    try:
        yer, hata = arsiv.adlandir([(k / "a.jpg", k / "y.jpg"), (k / "b.jpg", k / "z.jpg")])
    finally:
        os.rename = gercek
    assert yer == {k / "a.jpg": k / "y.jpg"} and "y.jpg" in hata and sorted(icerik(k).values()) == sorted(ham.values())
    assert dosya.kunye_oku(k / "y.jpg")["baslik"] == "a"


def test_okunurken_yazma(d):
    """Başka iş parçacığının o an okuduğu ayar dosyası da yazılır; dosya bırakılmazsa hata gizlenmez."""
    gercek, sayac = os.replace, []

    def mesgul(a, b):
        sayac.append(1)
        if len(sayac) < 3:
            raise PermissionError("okunuyor")
        gercek(a, b)
    os.replace = mesgul
    try:
        dosya.json_yaz(d / "ayar.json", {"a": 1})
    finally:
        os.replace = gercek
    assert len(sayac) == 3 and json.loads((d / "ayar.json").read_text(encoding="utf-8")) == {"a": 1}


def test_klasorle(d):
    """İlk etiketin klasörüne ayarıyla gider, geri alınca boşalan klasör kalkar; taşınmış fotoğrafın ayarı bulunur."""
    a, b, c, dolu = (foto(d / ad, i) for i, ad in enumerate(("a.jpg", "b.jpg", "c.jpg", "Deniz/a.jpg")))
    dosya.json_yaz(dosya.ayar_yolu(a), {"yildiz": 3})
    plan = arsiv.klasor_plani([(a, ["Deniz", "Yaz"]), (b, ["Gün: batımı"]), (c, []), (dolu, ["deniz"])])
    assert plan == [(a, d / "Deniz" / "a (2).jpg"), (b, d / "Gün  batımı" / "b.jpg")], plan
    yeni, hata = arsiv.adlandir(plan)
    assert not hata and yeni == dict(plan) and dosya.kunye_oku(plan[0][1])["yildiz"] == 3 and not a.exists() and dolu.exists()
    geri, hata = arsiv.adlandir([(y, e) for e, y in yeni.items()])
    assert not hata and a.exists() and b.exists() and dosya.kunye_oku(a)["yildiz"] == 3 and not (d / "Gün  batımı").exists() and dolu.exists()
    try:
        arsiv.klasor_plani([(a, ["CON"])])
        raise SystemExit("Windows'un ayırdığı klasör adı geçti")
    except ValueError:
        pass
    # dışarıda taşınan: tek adayı olan bağlanır, iki adaylı ve hiç bulunmayan yalnız söylenir
    for ad in ("tek.jpg", "iki.jpg", "yok.jpg"):
        dosya.json_yaz(dosya.ayar_yolu(d / ad), {"yildiz": 5})
    tek, iki, iki2 = foto(d / "x" / "tek.jpg", 7), foto(d / "x" / "iki.jpg", 8), foto(d / "y" / "iki.jpg", 9)
    liste = dict(arsiv.sahipsizler([str(d), str(d / "x")], [a, b, c, dolu, tek, iki, iki2]))
    assert liste == {d / "tek.jpg": tek, d / "iki.jpg": None, d / "yok.jpg": None}, liste
    arsiv.sahiplendir(d / "tek.jpg", tek)
    assert dosya.kunye_oku(tek)["yildiz"] == 5 and not dosya.ayar_yolu(d / "tek.jpg").exists()


def test_pencere(d, cek):
    f = d / "f"
    acik = foto(f / "acik.jpg", 0, exif("2024:06:01 10:00:00"))
    deniz = foto(f / "Tatil" / "deniz.jpg", 1, exif("2024:05:17 10:20:30", ("Nikon", "Z6")))
    kopya = f / "deniz kopya.jpg"
    kopya.write_bytes(deniz.read_bytes())
    dag, gol = foto(f / "dag.jpg", 2, exif("2024:05:20 09:00:00", lens="Canon RF 100-500mm F4.5-7.1 L IS USM")), foto(f / "gol.png", 3)
    dosya.json_yaz(dosya.ayar_yolu(dag), {"yildiz": 4, "pozlama": 1.5})
    ham = {y: y.read_bytes() for y in (acik, deniz, kopya, dag, gol)}
    uygulama.VERI.mkdir(exist_ok=True)
    (uygulama.VERI / "kutuphane.json").write_text(json.dumps({"klasorler": [str(f)]}), encoding="utf-8")  # 1.1'in kaydı
    w = uygulama.Pencere()
    w.setAttribute(Qt.WA_DontShowOnScreen)
    w.show()
    w.konum_ac(acik)
    bekle(lambda: w.foto)
    w.kutuphane_ac()
    k = w.kutuphane

    def hazir():
        return k.kunyeler and all(x["bilgi"] is not None for x in k.kunyeler.values())

    def gorunen():
        return [y.name for y, o in k.ogeler.items() if not o.isHidden()]

    def sec(*yollar):
        k.liste.clearSelection()
        for y in yollar:
            k.ogeler[y].setSelected(True)
    bekle(hazir)
    assert all(o.parentWidget() is k and o.width() > 60 for o in (k.koleksiyon, k.sira, k.benzer_d))
    assert k.koleksiyonlar == [] and gorunen() == ["acik.jpg", "dag.jpg", "deniz kopya.jpg", "deniz.jpg", "gol.png"]
    # sıralama, gruplama, makine
    k.sira.setCurrentIndex(1)
    assert gorunen()[-4:] == ["acik.jpg", "dag.jpg", "deniz kopya.jpg", "deniz.jpg"] and gorunen()[0] == "gol.png" and not k.basliklar
    k.grupla.setChecked(True)
    assert [b.text().split("\n") for b, _, _ in k.basliklar][1:] == [["Haziran 2024", "1 fotoğraf"], ["Mayıs 2024", "3 fotoğraf"]]
    k.liste.itemActivated.emit(k.basliklar[0][0])  # başlığa çift tıklamak bir şey yapmaz
    bekle(lambda: all(o.data(kutuphane.RESIM) for o in k.ogeler.values()))
    sec(dag)
    cek(k, "arsiv_1_tarih")
    k.makine.setCurrentIndex(k.makine.findData("Nikon Z6"))
    assert gorunen() == ["deniz kopya.jpg", "deniz.jpg"] and [b.isHidden() for b, _, _ in k.basliklar] == [True, True, False] and not k._secili()
    # koleksiyon: saklanır, sıfırlanır, geri gelir, yeniden açılışta durur
    # lens: makineyle birlikte süzer, birden çok lens varken görünür, saklanan aramaya girer
    assert not k.lens.isHidden() and [k.lens.itemText(i) for i in range(k.lens.count())] == ["Bütün lensler", "Canon RF 100-500mm F4.5-7.1 L IS USM", "RF50mm"]
    k.lens.setCurrentIndex(1)
    assert gorunen() == [] and k.lens.toolTip() == k.lens.currentText()
    k.makine.setCurrentIndex(0)
    assert gorunen() == ["dag.jpg"]
    cek(k, "arsiv_1b_lens")
    k.koleksiyon_sakla("Uzaktan")
    k._koleksiyon_ac(0)
    assert len(gorunen()) == 5 and k.lens.currentIndex() == 0
    k._koleksiyon_ac(1)
    assert gorunen() == ["dag.jpg"]
    k.koleksiyon.setCurrentIndex(1)
    k._koleksiyon_sil()
    k._koleksiyon_ac(0)
    k.makine.setCurrentIndex(k.makine.findData("Nikon Z6"))
    k.ara.setText("tatil")
    k.koleksiyon_sakla("Tatilim")
    k._koleksiyon_ac(0)
    assert len(gorunen()) == 5 and k.makine.currentIndex() == 0
    k._koleksiyon_ac(1)
    assert gorunen() == ["deniz.jpg"] and k.ara.text() == "tatil"
    yeni = kutuphane.Kutuphane(w, k.kayit)
    assert yeni.koleksiyon.itemText(1) == "Tatilim" and yeni.klasorler == [str(f)]
    yeni.kapat()
    k.koleksiyon.setCurrentIndex(1)
    QInputDialog.getText = lambda *x, **y: ("Tatilim", True)
    QMessageBox.question = lambda *x: QMessageBox.No
    k.ara.setText("başka")
    k._koleksiyon_sor()
    assert k.koleksiyonlar[0]["ara"] == "tatil"
    k._koleksiyon_sil()
    assert k.koleksiyonlar == [] and json.loads(k.kayit.read_text(encoding="utf-8")) == {"klasorler": [str(f)], "koleksiyonlar": []}
    k._koleksiyon_ac(0)
    # bilgi paneli: başlık ve not ayar dosyasına gider, aranır; bakmak dosya oluşturmaz
    sec(gol)
    assert k.baslik.isEnabled() and "KB" in k.cekim.text()
    sec(dag)
    assert "Canon EOS R5" in k.cekim.text() and not dosya.ayar_yolu(gol).exists()
    QTest.keyClicks(k.baslik, "Zirve")
    k.not_.insertPlainText("Sisli sabah\nüşüdük")
    sec(acik)  # beklemeden başka fotoğrafa geçince de yazılır
    assert dosya.kunye_oku(dag) == {"yildiz": 4, "bayrak": 0, "renk_etiketi": 0, "etiket": [], "baslik": "Zirve", "not": "Sisli sabah\nüşüdük"} and dosya.ayar_oku(dag)[0]["pozlama"] == 1.5
    assert k.baslik.text() == "" and k.not_.toPlainText() == ""
    QTest.keyClicks(k.baslik, "Kapak")
    bekle(lambda: w.p["baslik"] == "Kapak" and dosya.kunye_oku(acik)["baslik"] == "Kapak")
    w.sifirla()
    assert w.p["baslik"] == "Kapak" and "baslik" not in w._ayarlar()
    k.ara.setText("sisli")
    assert gorunen() == ["dag.jpg"]
    k.ara.setText("kapak")
    assert gorunen() == ["acik.jpg"]
    k.ara.clear()
    # benzerler
    k.benzer_d.click()
    assert k.benzer_d.text() == "Aramayı durdur"
    bekle(lambda: not k.araniyor)
    assert k.benzer == [(True, [kopya, deniz])] and gorunen() == ["deniz kopya.jpg", "deniz.jpg"] and "1 grup" in k.bilgi.text()
    cek(k, "arsiv_2_benzer")
    k.benzer_d.click()
    assert len(gorunen()) == 5 and k.benzer_d.text() == "Benzerleri bul"
    gercek, arsiv.iz = arsiv.iz, lambda rgb: time.sleep(0.2) or gercek(rgb)
    k.benzer_d.click()
    k.benzer_d.click()
    bekle(lambda: not k.araniyor)
    arsiv.iz = gercek
    assert k.benzer is None and k.bilgi.text() == "Arama durduruldu." and k.benzer_d.isEnabled() and len(gorunen()) == 5
    # toplu adlandırma: açık fotoğraf reddedilir, ayarlar birlikte gider, şerit yeni yolu bilir, geri alınır
    haber = []
    QMessageBox.information = lambda *x: haber.append(x[2])
    QMessageBox.warning = lambda *x: haber.append(x[2])
    sec(acik, dag)
    k._ad_sor()
    assert "acik.jpg şu an açık" in haber.pop() and acik.exists()
    w.aktar["kalan"] = 1
    sec(dag)
    k._ad_sor()
    assert "aktarma" in haber.pop()
    w.aktar["kalan"] = 0
    sec(dag, gol)
    fotolar = [(y, arsiv.an(k.kunyeler[y])) for y in k._secili()]
    p = kutuphane.AdPenceresi(k, fotolar)
    p.desen.setText("a:b")
    assert not p.tamam.isEnabled() and "bulunamaz" in p.durum.text()
    p.desen.setText("{ad}")
    assert not p.tamam.isEnabled()
    p.desen.setText("gezi {tarih} {no}")
    assert p.tamam.isEnabled() and p.liste.count() == 2 and "dag.jpg  →  gezi 2024-05-20 002.jpg" in [p.liste.item(i).text() for i in range(2)]
    cek(p, "arsiv_3_adlandir")
    w.toplu_geri = {dag: {"kontrast": 5.0}}
    kutuphane.AdPenceresi.exec_ = lambda pencere: pencere.desen.setText("gezi {tarih} {no}") or 1
    k._ad_sor()
    yeni_dag = f / "gezi 2024-05-20 002.jpg"
    assert not haber and yeni_dag.exists() and not dag.exists() and not dosya.ayar_yolu(dag).exists() and dosya.kunye_oku(yeni_dag)["baslik"] == "Zirve"
    assert k.ogeler[yeni_dag].isSelected() and list(w.toplu_geri) == [yeni_dag]
    serit = [w.serit.item(i).data(Qt.UserRole) for i in range(w.serit.count())]
    assert yeni_dag in serit and dag not in serit
    n = k.nesil
    k.yenile()  # yeni adlar yeniden taranınca da çekim bilgisi gelir
    bekle(lambda: str(yeni_dag) in arsiv.onbellek_oku(k.onbellek) and hazir() and k.nesil == n + 1)
    # adı değişen fotoğraf açılır; açıkken geri alma reddedilir, bırakınca olur
    k.liste.itemActivated.emit(k.ogeler[yeni_dag])
    bekle(lambda: w.yol == yeni_dag)
    assert w.p["baslik"] == "Zirve"
    k.ad_geri.click()
    assert "şu an açık" in haber[-1] and yeni_dag.exists(), haber
    haber.clear()
    w.konum_ac(acik)
    bekle(lambda: w.yol == acik)
    assert not k.ad_geri.isHidden()
    k.ad_geri.click()
    assert not haber and dag.exists() and not yeni_dag.exists() and dosya.kunye_oku(dag)["baslik"] == "Zirve" and k.ad_geri.isHidden()
    # etikete göre klasörle ve geri al; taşınmış fotoğrafın ayarı yanına gelir
    bekle(lambda: hazir() and dag in k.kunyeler)
    soru, QMessageBox.question = QMessageBox.question, lambda *x: haber.append(x[2]) or QMessageBox.Yes
    k._kunye_degistir({dag: {"etiket": ["Dağ"]}})
    k._klasorle_sor([dag])
    assert len(haber) == 1 and "Dağ" in haber[0], haber
    assert haber.pop() and (f / "Dağ" / "dag.jpg").exists() and k.ad_geri.text() == "Taşımayı geri al"
    bekle(lambda: hazir() and f / "Dağ" / "dag.jpg" in k.kunyeler)
    k.ad_geri.click()
    assert dag.exists() and not (f / "Dağ").exists() and k.ad_geri.isHidden()
    bekle(lambda: hazir() and dag in k.kunyeler)
    (f / "Tatil" / "dag.jpg").write_bytes(ham[dag])

    def sil():  # şerit küçük resmi o anda okuyor olabilir; Windows okunan dosyayı sildirmez
        try:
            dag.unlink()
        except PermissionError:
            return False
        return True
    bekle(sil)
    k.yenile()
    bekle(lambda: hazir() and f / "Tatil" / "dag.jpg" in k.kunyeler)
    k.kayip_bul()
    assert "1 fotoğraf" in haber.pop() and dosya.kunye_oku(f / "Tatil" / "dag.jpg")["baslik"] == "Zirve"
    (f / "Tatil" / "dag.jpg").rename(dag)
    dosya.ayar_yolu(f / "Tatil" / "dag.jpg").rename(dosya.ayar_yolu(dag))
    k.yenile()
    QMessageBox.question = soru
    # seçililerden kontakt baskı ve moodboard
    bekle(lambda: hazir() and dag in k.kunyeler)
    sor, kaydet = uygulama.QInputDialog.getInt, uygulama.QFileDialog.getSaveFileName
    uygulama.QInputDialog.getInt, uygulama.QFileDialog.getSaveFileName = lambda *x: (3, True), lambda *x: (str(d / "kontakt"), "")
    k.istendi.emit("kontakt", [dag, gol])
    bekle(lambda: (d / "kontakt.pdf").exists() and not w.aktar["kalan"])
    uygulama.QInputDialog.getInt, uygulama.QFileDialog.getSaveFileName = sor, kaydet
    k.istendi.emit("moodboard", [dag, gol])
    bekle(lambda: w.tahta and w.tahta.b and w.tahta.b.ogeler)
    turler = [o.tur for o in w.tahta.b.ogeler]
    assert turler.count("resim") == 2 and turler.count("elips") >= 2
    w.tahta.resize(1200, 800)
    cek(w.tahta, "arsiv_4_moodboard")
    w.tahta.yeni()  # kapanırken kaydetmeyi sormasın
    w._goster(w)
    w.kutuphane_ac()
    # klasördeki bir engel hiçbir adı değiştirmez
    bekle(lambda: hazir() and dag in k.kunyeler)
    k.adlandir([(gol, f / "x.png"), (dag, acik)])
    assert "Hiçbir ad değişmedi" in haber.pop() and gol.exists() and dag.exists()
    assert {y: y.read_bytes() for y in ham} == ham  # fotoğrafların hiçbirine yazılmadı
    # stüdyodaki bağlı fotoğrafın adı da değişmez
    w.konum_ac(dag)
    bekle(lambda: w.yol == dag)
    w.studyoya_gonder()
    bekle(lambda: w.studyo and w.studyo.s.w)
    w.konum_ac(acik)
    bekle(lambda: w.yol == acik)
    assert "dag.jpg şu an açık" in w._ad_engeli([dag]) and w._ad_engeli([gol]) == ""
    w.studyo.kaynak = None  # yalnız katmandaki bağ kalsa da
    assert "dag.jpg şu an açık" in w._ad_engeli([dag])
    w.studyo.kayitli = w.studyo.sira
    # yazarken kapanırsa başlık kaybolmaz
    bekle(hazir)
    sec(acik)
    k.baslik.selectAll()
    QTest.keyClicks(k.baslik, "Son")
    w.close()
    assert dosya.kunye_oku(acik)["baslik"] == "Son"


if __name__ == "__main__":
    cikti = Path(sys.argv[1]) if len(sys.argv) > 1 else None

    def cek(w, ad):
        QTest.qWait(500)
        if cikti:
            w.grab().save(str(cikti / f"{ad}.png"))
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        uygulama.VERI = d / "veri"
        a = uygulama.uygulama()
        for f in (test_cekim_onbellek, test_kunye, test_benzer, test_ad_plani, test_adlandir, test_okunurken_yazma, test_klasorle):
            (d / f.__name__).mkdir()
            f(d / f.__name__)
            print("tamam", f.__name__)
        test_sira_koleksiyon()
        test_pencere(d, cek)
        print("tamam: arşiv")
