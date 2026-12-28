# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Tablo ve grafik. Çalıştır: python testler/test_cizelge.py [görüntü klasörü]"""
import sys
import tempfile
from pathlib import Path

from PyQt5.QtCore import QEvent, QPointF, Qt
from PyQt5.QtGui import QMouseEvent, QTransform
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QDialog

import ortam  # noqa: F401  tayf/ yolunu ekler, ilk sırada kalmalı
import cizelge as C
import katman as K
import sayfa as S
import uygulama

TEMEL = {"tur": "tablo", "veri": C.ORNEK["tablo"], "ad": "", "baslik": True, "deger": True, "renk": C.RENKLER[0], "en": 800, "yuk": 480, "boy": 20}


def hesap():
    for s, v in (("1.234,5", 1234.5), ("1,234.5", 1234.5), ("12.500", 12500), ("12.5", 12.5), ("0.125", 0.125), ("-3", -3), ("%12", 12), ("45,00 TL", 45),
                 ("₺1.000", 1000), ("on", None), ("", None), ("1e5", None), ("12/3", None)):
        assert C.sayi(s) == v, (s, C.sayi(s))
    assert C.yazi(1234567.5) == "1.234.567,5" and C.yazi(-20.0) == "−20"
    assert C.eksen(0, 180) == [0, 50, 100, 150, 200] and C.eksen(-30, 70)[0] <= -30 and C.eksen(0, 0.3)[-1] == 0.3 and len(C.eksen(5, 5)) > 1
    assert C.panodan("a\tb\n1\t2\n") == [["a", "b"], ["1", "2"]] and C.panodan("a;1,5\nb;2") == [["a", "1,5"], ["b", "2"]]
    for bozuk in (None, {}, {**TEMEL, "tur": "x"}, {**TEMEL, "veri": []}, {**TEMEL, "veri": [[]]}, {**TEMEL, "en": float("nan")}, {**TEMEL, "boy": "x"}):
        assert C.oku(bozuk) is None, bozuk
    assert C.oku({**TEMEL, "veri": [["a"], ["b", "c"]]})["veri"] == [["a", ""], ["b", "c"]]
    print("tamam hesap")


def sutun(L, ad):
    k = next(k for k in L if k.ad == ad)
    w, h = k.boyut()
    return k.x - w / 2, k.y - h / 2, w, h


def cizim(cek):
    ay = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
    uzun = [["Ürün", "Açıklama", "Tutar"], ["Defter", "Çizgili, yüz yapraklı, sert kapaklı ve yanında kalemiyle birlikte gelen okul defteri", "1.250,50"], ["Kalem", "Kırmızı", "12"]]
    ornekler = {
        "tablo": {**TEMEL, "ad": "Fiyat listesi"}, "tablo-uzun": {**TEMEL, "veri": uzun, "renk": "#f2a600"},
        "cubuk": {**TEMEL, "tur": "cubuk", "veri": C.ORNEK[""], "ad": "Aylık satış"},
        "cubuk-eksi": {**TEMEL, "tur": "cubuk", "veri": [["", "Kâr"], *([a, str((i - 4) * 13)] for i, a in enumerate(ay))]},
        "yatay": {**TEMEL, "tur": "yatay", "veri": [["", "Puan"], ["Kırmızı mercimek çorbası", "82"], ["Mantı", "95"], ["Zeytinyağlı yaprak sarma", "71"]]},
        "cizgi": {**TEMEL, "tur": "cizgi", "veri": [["", "2024", "2025", "2026"], *([a, str(100 + i * 7), str(90 + (i * 37) % 60), "" if i == 5 else str(200 - i * 3)] for i, a in enumerate(ay))]},
        "pasta": {**TEMEL, "tur": "pasta", "veri": [["", "Oy"], *([a, str((i + 1) ** 2)] for i, a in enumerate(ay))], "ad": "Dağılım"}}
    for ad, c in ornekler.items():
        L = C.katmanlar(C.oku(c), 500, 400)
        assert "veri" in L[0].vektor["cizelge"] and all(k.vektor["cizelge"] == {"parca": k.ad} for k in L[1:]) and {k.grup for k in L} == {1}
        z = L[0].matris().mapRect(S.QRectF(0, 0, *L[0].boyut())).adjusted(-1, -1, 1, 1)
        for k in L[1:]:  # hiçbir parça zeminin dışına taşmaz
            assert z.contains(k.matris().mapRect(S.QRectF(0, 0, *k.boyut()))), (ad, k.ad)
        if cek:
            w, h = L[0].boyut()
            im = K.bos(round(w), round(h))
            K.katmanlari_ciz(im, L, QTransform().translate(w / 2 - 500, h / 2 - 400))
            cek(im, f"cizelge-{ad}")
    # çubukların boyu değerle orantılı, tabanı sıfırda
    L = C.katmanlar(C.oku({**TEMEL, "tur": "cubuk", "veri": [["", "a", "b"], ["x", "50", "100"]], "deger": False, "baslik": True}))
    a, b = (max(y["n"], key=lambda n: n[1])[1] - min(y["n"], key=lambda n: n[1])[1] for y in (next(k for k in L if k.ad == f"Dizi {i}").vektor["yollar"][-1] for i in (1, 2)))
    assert abs(b / a - 2) < 0.02, (a, b)
    for veri, tur in (([["a"], ["b"]], "cubuk"), ([["", "a"], ["x", "çok"]], "cizgi"), ([["", "a"], ["x", "-1"]], "pasta"), ([["", "a"]], "cubuk"),
                      ([[""]], "tablo"), ([["x" * 300] * 20], "tablo"), ([["", "a"], *[["x", "1"]] * 61], "cubuk"), ([["", *"abcdefghi"], ["x", *"123456789"]], "cizgi")):
        try:
            C.katmanlar(C.oku({**TEMEL, "veri": veri, "tur": tur}))
            raise AssertionError(veri)
        except ValueError:
            pass
    print("tamam cizim")


def pencere(d, cek):
    p = S.Sayfa()
    p.resize(1320, 800)
    p.setAttribute(Qt.WA_DontShowOnScreen)
    p.show()
    p.bos_belge(dict(S.BILGI, w=1000, h=1400, dpi=96))
    s, eski, acilan = p.s, C.CizelgePenceresi.exec_, []

    def yap(f, sonuc=QDialog.Accepted):
        def exec_(o):
            acilan.append(o)
            f(o)
            assert o.goster() or sonuc != QDialog.Accepted, o.durum.text()
            return sonuc
        C.CizelgePenceresi.exec_ = exec_
    try:
        yap(lambda o: None, QDialog.Rejected)
        p.cizelge_sec()
        assert not s.katmanlar
        yap(lambda o: None)
        p.cizelge_sec()
        n = len(s.katmanlar)
        assert n > 4 and len(s.secililer()) == n
        # taşı, döndür, büyüt; rengi değiştir; çift tıkla ve grafiğe çevir
        for k in s.katmanlar:
            k.x += 40
        next(k for k in s.katmanlar if k.ad == "Çizgiler").vektor["dolgu"] = "#123456"
        p.adim()
        kose = s.katmanlar[0].matris().map(QPointF(0, 0))
        yap(lambda o: (o.hucre.item(1, 1).setText("999"), o.yapistir()))
        QApplication.clipboard().setText("Silgi\t5\nUç\t7")
        q = s.gorunus().map(QPointF(s.katmanlar[0].x, s.katmanlar[0].y))
        s.mouseDoubleClickEvent(QMouseEvent(QEvent.MouseButtonDblClick, q, Qt.LeftButton, Qt.LeftButton, Qt.NoModifier))
        assert len(acilan) == 3 and len(s.katmanlar) == n
        v = s.katmanlar[0].vektor["cizelge"]["veri"]
        assert v[1][1] == "7" and v[0][:2] == ["Silgi", "5"], v
        yeni = s.katmanlar[0].matris().map(QPointF(0, 0))
        assert (yeni - kose).manhattanLength() < 1e-6 and next(k for k in s.katmanlar if k.ad == "Çizgiler").vektor["dolgu"] == "#123456"

        def cevir(o):
            o._doldur(C.ORNEK[""])
            o.elle = True
            o.tur.setCurrentIndex(o.tur.findData("cubuk"))
            if cek:
                o.setAttribute(Qt.WA_DontShowOnScreen)
                o.show()
                cek(o, "cizelge-pencere")
                o.hide()
        yap(cevir)
        p.cizelge_sec()
        assert [k.ad for k in s.katmanlar if k.ad.startswith("Dizi")] == ["Dizi 1", "Dizi 2"] and len({k.grup for k in s.katmanlar}) == 1
        if cek:
            cek(p, "cizelge-sayfa")
        p.git(-1)
        assert s.katmanlar[0].vektor["cizelge"]["tur"] == "tablo"
        p.git(1)
        # kaydet, aç, yine değiştir
        S.belge_yaz(d / "c.tsf", p._belge())
        b = S.belge_oku(d / "c.tsf")
        assert [k.vektor for k in b["sayfalar"][0]] == [k.vektor for k in s.katmanlar]
        S.pdf_yaz(d / "c.pdf", b)
        assert b"/Subtype /Image" not in (d / "c.pdf").read_bytes()  # vektör kalır
        # grubu çözülünce değişmez, nedenini söyler
        p.grubu_ayir()
        s.ek = []
        n = len(acilan)
        p.cizelge_sec()
        assert len(acilan) == n and "Ctrl+G" in p.statusBar().currentMessage()
    finally:
        C.CizelgePenceresi.exec_ = eski
    p.kayitli = p.sira
    p.close()
    print("tamam pencere")


if __name__ == "__main__":
    cikti = Path(sys.argv[1]) if len(sys.argv) > 1 else None

    def cek(w, ad):
        if isinstance(w, K.QImage):
            w.save(str(cikti / f"{ad}.png"))
        else:
            QTest.qWait(300)
            w.grab().save(str(cikti / f"{ad}.png"))
    with tempfile.TemporaryDirectory() as g:
        uygulama.VERI = Path(g) / "veri"
        a = uygulama.uygulama()
        hesap()
        cizim(cikti and cek)
        pencere(Path(g), cikti and cek)
