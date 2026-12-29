# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Pencereyi ekrana çıkarmadan gerçek fare olaylarıyla dener.

Çalıştır: python testler/test_uygulama.py [ekran görüntüsü klasörü]
"""
import copy
import faulthandler
import json
import sys
import tempfile
import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from PyQt5.QtCore import QEvent, QPoint, QPointF, Qt
from PyQt5.QtGui import QMouseEvent
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QAction, QApplication, QMessageBox

import ortam  # noqa: F401  tayf/ yolunu ekler, ilk sırada kalmalı
import coklu
import dosya
import islem
import parcalar
import pencereler
import toplu
import toplupencere
import uygulama
from test_islem import ornek

faulthandler.dump_traceback_later(600, exit=True)  # takılırsa yeri görünsün
sys.excepthook = lambda *a: (sys.__excepthook__(*a), __import__("os")._exit(1))


def bekle(kosul, sure=15):
    son = time.time() + sure
    while not kosul():
        assert time.time() < son, "zaman aşımı"
        QTest.qWait(10)


def suruk(w, pos, tus=Qt.NoModifier):
    """QTest.mouseMove basılı tuşu bildirmiyor ve gizli pencerede olay üretmiyor; olayı doğrudan gönder."""
    QApplication.sendEvent(w, QMouseEvent(QEvent.MouseMove, QPointF(pos), Qt.NoButton, Qt.LeftButton, tus))


def main(cikti):
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        uygulama.VERI = d / "veri"  # kullanıcının gerçek ayarlarına dokunma
        for i, (w, h) in enumerate(((3000, 2000), (1500, 2000))):
            Image.fromarray(ornek(w, h)).save(d / f"foto {i}.jpg", quality=92)
        ham = (d / "foto 0.jpg").read_bytes()
        (d / "bozuk.jpg").write_bytes(b"degil")

        a = uygulama.uygulama()
        w = uygulama.Pencere()
        w.setAttribute(Qt.WA_DontShowOnScreen)
        w.setWindowState(Qt.WindowNoState)
        w.show()

        def cek(ad):
            QTest.qWait(700)
            if cikti:
                w.grab().save(str(cikti / f"{ad}.png"))
        cek("0_bos")
        t = w.tuval
        w.konum_ac(d / "foto 0.jpg")
        bekle(lambda: w.foto and t.resim)
        assert w.serit.count() == 3

        # kaydırıcı: tuval güncellenir, ayar kaydedilir, geri alınır
        sureler = []
        for v in range(5, 45, 5):
            t.resim, bas = None, time.perf_counter()
            w.kaydiricilar["golge"].cubuk.setValue(v)
            bekle(lambda: t.resim)
            sureler.append((time.perf_counter() - bas) * 1000)
        print(f"kaydırıcı -> ekran: ortanca {np.median(sureler):.0f} ms")
        QTest.qWait(400)
        w.kaydiricilar["pozlama"].cubuk.setValue(20)
        QTest.qWait(400)
        assert dosya.ayar_oku(d / "foto 0.jpg")[0]["pozlama"] == 1.0
        w.e_geri.trigger()
        assert w.p["pozlama"] == 0 and w.p["golge"] == 40 and w.kaydiricilar["pozlama"].deger() == 0
        w.e_ileri.trigger()
        assert w.p["pozlama"] == 1.0
        QTest.mouseDClick(w.kaydiricilar["pozlama"].cubuk, Qt.LeftButton)
        assert w.p["pozlama"] == 0
        cek("1_ana")

        # fırça maskesi: fareyle boya, ayar ver
        w.maske_ekle("firca")
        o = t.rect().center()
        QTest.mousePress(t, Qt.LeftButton, pos=o)
        for i in range(12):
            suruk(t, o + QPoint(12 * i, 5 * i))
            QTest.qWait(5)
        QTest.mouseRelease(t, Qt.LeftButton, pos=o + QPoint(132, 55))
        assert len(w.p["maskeler"][0]["vuruslar"][0]["n"]) > 4
        cek("2_firca")
        w.maske_kaydirici["pozlama"].cubuk.setValue(30)
        assert w.p["maskeler"][0]["ayar"]["pozlama"] == 1.5 and not w.e_kirmizi.isChecked()

        # dairesel ve doğrusal: ortadaki tutamacı taşı
        for tur in ("dairesel", "dogrusal"):
            w.maske_ekle(tur)
            onceki = t._tutamaclar()["m"]
            QTest.mousePress(t, Qt.LeftButton, pos=onceki.toPoint())
            suruk(t, onceki.toPoint() + QPoint(60, 30))
            QTest.mouseRelease(t, Qt.LeftButton, pos=onceki.toPoint() + QPoint(60, 30))
            fark = t._tutamaclar()["m"] - onceki
            assert abs(fark.x() - 60) < 2 and abs(fark.y() - 30) < 2, tur
            cek("3_" + tur)
        m = t._tutamaclar()["m"].toPoint()
        QTest.mousePress(t, Qt.LeftButton, pos=m)
        w.maske_sil()  # sürüklerken silmek hata vermemeli, kalan maskeyi oynatmamalı
        kalan = copy.deepcopy(w.p["maskeler"])
        suruk(t, m + QPoint(40, 40))
        QTest.mouseRelease(t, Qt.LeftButton, pos=m + QPoint(40, 40))
        assert len(kalan) == 2 and w.p["maskeler"] == kalan

        # parça: ikinci maskeye eklenir, ayarı asıl maskede durur; güç, gizleme, çoğaltma, silme
        w.maske_liste.setCurrentRow(1)
        w.maske_kaydirici["pozlama"]._yeni(-1)
        w.maske_ekle("dogrusal", "cikar")
        w.maske_ekle("parlaklik", "kesis")
        assert [m["birles"] for m in w.p["maskeler"]] == ["", "", "cikar", "kesis"] and w._ana_maske() is w.p["maskeler"][1]
        w.isik_alt._yeni(100)
        w.isik_ust._yeni(30)
        assert (w._maske()["alt"], w._maske()["ust"]) == (0.3, 0.3) and w.isik_alt.deger() == 30
        QTest.mouseClick(t, Qt.LeftButton, pos=o)
        assert w._maske()["ust"] - w._maske()["alt"] > 0.05, "tıklanan yerin ışığı seçilir"
        assert w.maske_kaydirici["pozlama"].deger() == -1 and not w.maske_kaydirici["sis"].isVisible()
        w.maske_fazla.setChecked(True)
        w.maske_kaydirici["sis"]._yeni(40)
        w.maske_guc._yeni(50)
        assert w.p["maskeler"][1]["ayar"]["sis"] == 40 and w.p["maskeler"][1]["guc"] == 0.5 and not w._maske()["ayar"]["sis"]
        # maskede eğri ve renklendirme: asıl maskeye yazılır, düğmedeki nokta ayarı gösterir, sıfırlanınca iz kalmaz
        egri_d, renk_d = (w.maske_ek[a][0] for a in ("Ton eğrisi", "Renklendirme"))
        assert not w.maske_egri.isVisible() and not w.maske_teker["genel"].isVisible()
        egri_d.click()
        renk_d.click()
        assert w.maske_egri.isVisible() and w.maske_teker["genel"].isVisible()
        genel = copy.deepcopy(w.p["egri"])
        QTest.mouseClick(w.maske_egri, Qt.LeftButton, pos=QPoint(w.maske_egri.width() // 2, w.maske_egri.height() // 4))
        egri = w._ana_maske()["egri"]
        assert len(egri["rgb"]) == 3 and egri["rgb"][1][1] > 0.7 and w.p["egri"] == genel and egri_d.text().endswith("●")
        w._maske_goster()
        assert w.maske_egri.n == egri["rgb"]
        QTest.mouseClick(w.maske_teker["golge"], Qt.LeftButton, pos=QPoint(60, 42))
        assert w._ana_maske()["ayar"]["rb_golge_d"] > 0 and renk_d.text().endswith("●") and not w.p["rb_golge_d"]
        cek("3_parca")
        w._maske_cogalt(True)
        assert w._maske()["egri"] is None and egri_d.text() == "Ton eğrisi" and renk_d.text() == "Renklendirme"
        w.maske_sil()
        w.maske_liste.setCurrentRow(3)
        w._maske_egri_sifirla()
        QTest.mouseDClick(w.maske_teker["golge"], Qt.LeftButton)
        assert w._ana_maske()["egri"] is None and not w._ana_maske()["ayar"]["rb_golge_d"] and egri_d.text() == "Ton eğrisi"
        egri_d.click()
        renk_d.click()
        satir = w.maske_liste.currentItem()
        assert satir.text() == "Ortak yer: Parlaklık" and not satir.icon().isNull() and w.maske_ad.text() == "Seçili: Parlaklık"
        for gizli in (True, False):  # listedeki göz
            w.maske_liste.currentItem().setCheckState(Qt.Unchecked if gizli else Qt.Checked)
            QTest.qWait(50)
            assert w._maske()["gizli"] == gizli and w.maske_liste.currentRow() == 3
        w.e_kirmizi.setChecked(True)
        assert w._cizilecek()[1]
        for satir in (w._ana_maske(), w._maske()):  # asıl maske gizlenince kırmızı kalkar, parça gizlenince kalanı görünür
            satir["gizli"] = True
            assert bool(w._cizilecek()[1]) == bool(satir["birles"])
            satir["gizli"] = False
        w.e_maske_gizle.trigger()
        assert w._maske()["gizli"] and "gizli" in w.maske_liste.currentItem().text()
        w._maske_cogalt()
        assert len(w.p["maskeler"]) == 7 and w.p["maskeler"][4]["ayar"]["sis"] == 40 and w.maske_liste.currentItem().text().startswith("3. ")
        w._maske_cogalt(True)
        assert w._maske()["ters"] and not any(w._maske()["ayar"].values()) and w.p["maskeler"][8]["birles"] == "ekle"
        w.maske_sil()  # asıl maske parçalarıyla gider
        w.maske_liste.setCurrentRow(4)
        w.maske_sil()
        assert len(w.p["maskeler"]) == 4
        w.maske_liste.setCurrentRow(3)
        w.maske_sil()
        w.maske_sil()
        assert len(w.p["maskeler"]) == 2 and w.maske_liste.currentRow() == 1
        w.maske_fazla.setChecked(False)
        w._gecmise_git(-1)
        w._ayarla({**w.p, "maskeler": kalan})

        # eğikliği kendisi düzeltir: tek adımda geri alınır, çizgi yoksa dokunmaz
        w._durdu()
        eski, egik = w.foto["orta"], np.full((1000, 1500, 3), 220, np.uint8)
        for y in (300, 500, 700):
            cv2.line(egik, (100, y), (1400, y + 113), (30, 30, 30), 5)  # 5 derece
        w.foto["orta"], once = egik, copy.deepcopy(w.p)
        w.duzelt_menu.actions()[0].trigger()
        assert abs(w.p["kirp"]["aci"] + 5) < 0.3 and w.aci.deger() == w.p["kirp"]["aci"]
        w._gecmise_git(-1)
        assert w.p == once
        w.foto["orta"] = np.full((1000, 1500, 3), 128, np.uint8)
        w.duzelt("tam")
        assert w.p == once and "bulunamadı" in w.statusBar().currentMessage()
        w.foto["orta"] = eski

        # yalnız başka ayarla işe yarayan çubuklar o ayar açılınca görünür
        w.panel_alan.widget().show()
        assert w.kaydiricilar["vinyet_gen"].isHidden()
        w.kaydiricilar["vinyet"]._yeni(-40)
        assert not w.kaydiricilar["vinyet_gen"].isHidden()
        w.kaydiricilar["vinyet"]._yeni(0)
        assert w.kaydiricilar["vinyet_gen"].isHidden()

        # kırpma: oran seç, köşeden sürükle, oran korunsun
        w._arac("kirp")
        w.oran.setCurrentIndex(2)
        w._oran_sec()
        c, k = t.cerceve(), w.p["kirp"]["kutu"]
        kose = QPoint(round(c.left() + k[2] * c.width()), round(c.top() + k[3] * c.height()))
        QTest.mousePress(t, Qt.LeftButton, pos=kose)
        suruk(t, kose - QPoint(80, 80))
        QTest.mouseRelease(t, Qt.LeftButton, pos=kose - QPoint(80, 80))
        W, H = islem.donusum(3000, 2000, w.p)[1]
        assert abs(W - H) <= 2 and W < 1950, (W, H)
        w.aci.cubuk.setValue(30)
        cek("4_kirp")
        w._arac("el")

        # her kaydırıcının sıfırlama düğmesi: yalnız değişince görünür, yalnız kendi ayarını sıfırlar
        x = w.kaydiricilar["golge"]
        assert x.sifirla.isVisible() and not w.kaydiricilar["siyah"].sifirla.isVisible()
        w.kaydiricilar["siyah"].cubuk.setValue(10)
        genislik = x.cubuk.width()
        QTest.mouseClick(x.sifirla, Qt.LeftButton)
        assert w.p["golge"] == 0 and x.deger() == 0 and w.p["siyah"] == 10 and not x.sifirla.isVisible()
        assert x.cubuk.width() == genislik
        w._gecmise_git(-1)
        assert w.p["golge"] != 0, "sıfırlama geri alınabilmeli"
        cek("4a_sifirla")

        # menüler: gruplar, tek kullanılan kısayollar, kısayolla yazı arasındaki boşluk
        menuler = {e.text().replace("&", ""): e.menu() for e in w.menuBar().actions()}
        assert [e.text() for e in menuler["Fotoğraf"].actions() if e.menu()] == [
            "Değerlendir", "Çekim ışığı (RAW)", "Eğikliği düzelt", "Birleştir", "Döndür ve çevir"]
        assert w.e_kirmizi in menuler["Görünüm"].actions() and "Yeni maske" in [e.text() for e in menuler["Araçlar"].actions()]
        tuslar = [e.shortcut().toString() for e in w.findChildren(QAction) if not e.shortcut().isEmpty()]
        assert len(tuslar) == len(set(tuslar)) and {"B", "Shift+C", "Ctrl+E", "3", "X", "9", "O"} <= set(tuslar)
        for m in (menuler["Düzen"], menuler["Görünüm"]):
            dar = m.sizeHint().width()
            m.aboutToShow.emit()
            m.aboutToShow.emit()  # her açılışta büyümesin
            assert 20 <= m.sizeHint().width() - dar <= 30
        w.e_aktar.setEnabled(False)
        assert not w.ust_ana.isEnabled()
        w.e_aktar.setEnabled(True)
        assert w.ust_ana.isEnabled() and w.ust_ana.text().strip() == "Dışa aktar"

        # leke silme: tıkla kapat, alt + tıkla kaldır
        w._kirp_sifirla()
        w.e_arac["leke"].trigger()
        n = [0.4, 0.3]
        QTest.mousePress(t, Qt.LeftButton, pos=t.ekrana(n).toPoint())
        suruk(t, t.ekrana([0.45, 0.3]).toPoint())
        QTest.mouseRelease(t, Qt.LeftButton, pos=t.ekrana([0.45, 0.3]).toPoint())
        assert len(w.p["lekeler"]) == 1 and len(w.p["lekeler"][0]["n"]) == 2 and w.p["lekeler"][0]["k"]
        bekle(lambda: not w.leke_kutu.isHidden())
        cek("4b_leke")
        w.toz.setChecked(True)  # arama görüntüsü: gri, ayar ve dosya değişmez, araçtan çıkınca kapanır
        ilk = copy.deepcopy(w.p)

        def gri():
            r = t.resim.toImage() if hasattr(t.resim, "toImage") else t.resim
            return all((c := r.pixelColor(x, x // 2)).red() == c.green() == c.blue() for x in range(10, 200, 7))
        bekle(gri)
        assert w._toz_acik() and w.p == ilk
        cek("4c_toz")
        w.e_arac["el"].trigger()
        bekle(lambda: not gri())
        w.e_arac["leke"].trigger()
        bekle(gri)
        w.toz.setChecked(False)
        bekle(lambda: not gri())
        assert dosya.ayar_oku(d / "foto 0.jpg")[0]["lekeler"] == w.p["lekeler"]
        QTest.mouseClick(t, Qt.LeftButton, Qt.AltModifier, t.ekrana([0.8, 0.5]).toPoint())
        assert len(w.p["lekeler"]) == 1
        QTest.mouseClick(t, Qt.LeftButton, Qt.AltModifier, t.ekrana(n).toPoint())
        assert not w.p["lekeler"]
        bekle(lambda: w.leke_kutu.isHidden())
        w._gecmise_git(-1)
        assert len(w.p["lekeler"]) == 1

        # beyaz ayarı damlalığı ve otomatik ışık
        w.e_arac["beyaz"].trigger()
        nokta = t.ekrana([0.7, 0.4]).toPoint()
        n = t.kaynaga(QPointF(nokta))
        QTest.mouseClick(t, Qt.LeftButton, pos=nokta)
        v = islem.beyaz_ayari(w.foto["orta"], n)
        assert (w.p["sicaklik"], w.p["ton"]) == v and t.arac == "el", (v, w.p["sicaklik"], w.p["ton"])
        w.otomatik_beyaz()
        v = islem.otomatik_beyaz(islem.objektif(w.foto["kucuk"], w.p), w.p["kirp"])
        assert v and (w.p["sicaklik"], w.p["ton"]) == v and w.kaydiricilar["sicaklik"].cubuk.value() == v[0]
        w.otomatik()
        assert w.kaydiricilar["pozlama"].cubuk.value() == round(w.p["pozlama"] / 0.05)
        assert len(w.p["lekeler"]) == 1 and len(w.p["maskeler"]) == 2

        # fotoğrafın üstünde sürükleyerek renk ve ton eğrisi
        w._durdu()
        eski, nokta = copy.deepcopy(w.p), t.ekrana([0.7, 0.4]).toPoint()
        for k in ("ust_d", "ust_egri"):
            w.e_arac[k].trigger()
            assert t.arac == k and (w.egri_bolum if k == "ust_egri" else w.hsl_bolum).baslik.isChecked()
            w._ustunde([0.7, 0.4], 0.0)
            is_ = w.ust_is
            QTest.mouseClick(t, Qt.LeftButton, pos=nokta)
            assert w.p == eski, "sürüklemeden basmak bir şey değiştirmemeli"
            QTest.mousePress(t, Qt.LeftButton, pos=nokta)
            suruk(t, nokta - QPoint(0, 20))
            suruk(t, nokta - QPoint(0, 40))
            QTest.mouseRelease(t, Qt.LeftButton, pos=nokta - QPoint(0, 40))
            if k == "ust_d":
                i = max(is_, key=is_.get)
                assert w.p[f"hsl_d{i}"] == 20 and w.kaydiricilar[f"hsl_d{i}"].cubuk.value() == 20 and w.hsl_sekme.currentIndex() == 1
            else:
                assert len(w.p["egri"]["rgb"]) == 3 and w.egri.n is w.p["egri"]["rgb"]
                cek("4b_ustunde")
            assert islem.temizle(json.loads(json.dumps(w.p))) == w.p
            w._durdu()
            w._gecmise_git(-1)
            assert w.p == eski, "tek geri alma yetmeli"
        w.e_arac["el"].trigger()
        assert not w.egri_bolum.baslik.isChecked()

        # tek renk ayarı: iki renk seç, birini değiştir, kaldır, geri al
        w.nokta_renk.click()
        assert t.arac == "nokta" and w.nokta_kutu.isHidden()
        QTest.mouseClick(t, Qt.LeftButton, pos=nokta)
        assert t.arac == "el" and not w.nokta_renk.isChecked() and len(w.p["renkler"]) == 1 and not w.nokta_kutu.isHidden()
        w.nokta_renk.click()
        QTest.mouseClick(t, Qt.LeftButton, pos=t.ekrana([0.2, 0.1]).toPoint())
        w.nokta_kaydirici["ton"].cubuk.setValue(60)
        assert [r["ton"] for r in w.p["renkler"]] == [0, 60] and w.nokta_d[1].isChecked()
        cek("4c_nokta")
        w.nokta_d[0].click()
        assert w.nokta_kaydirici["ton"].cubuk.value() == 0
        w._durdu()
        w.nokta_sil.click()
        assert [r["ton"] for r in w.p["renkler"]] == [60] and w.nokta_kaydirici["ton"].cubuk.value() == 60
        w._durdu()
        w._gecmise_git(-1)
        assert len(w.p["renkler"]) == 2
        w._ayarla(copy.deepcopy(eski))
        w._durdu()
        w.hsl_bolum.baslik.setChecked(False)

        # kırpma önerisi: basıldıkça sıradaki, sonunda başa döner
        oner, uygulama.islem.kirpma_onerileri = islem.kirpma_onerileri, lambda *a: [[0.1, 0.1, 0.6, 0.6], [0.2, 0.2, 0.9, 0.9]]
        konu, uygulama.arkaplan.konu_maskesi = uygulama.arkaplan.konu_maskesi, lambda im: None
        try:
            gorulen = []
            for _ in range(3):
                w.kirp_oner_d.click()
                gorulen.append(w.p["kirp"]["kutu"][0])
            assert gorulen == [0.1, 0.2, 0.1] and t.arac == "kirp"
            cek("4e_kirpma_oner")
        finally:
            uygulama.islem.kirpma_onerileri, uygulama.arkaplan.konu_maskesi = oner, konu
        w._ayarla(copy.deepcopy(eski))
        w._durdu()
        w._arac("el")

        # minyatür: tek maske, iki parça; tek geri alma
        w.minyatur()
        assert [m["birles"] for m in w.p["maskeler"][-2:]] == ["", "ekle"] and w._maske() is w.p["maskeler"][-2] and w.maske_kaydirici["bulanik"].deger() == 60
        cek("4d_minyatur")
        w._ayarla(copy.deepcopy(eski))
        w._durdu()
        w._arac("el")

        # başka fotoğrafın renklerini alma
        renkli, kutu = d / "ornek.png", uygulama.QFileDialog.getOpenFileName
        Image.new("RGB", (40, 30), (200, 120, 40)).save(renkli)
        uygulama.QFileDialog.getOpenFileName = lambda *a: (str(renkli), "")
        try:
            w.renk_aktar()
            # gökyüzü değiştirme: özgün dosyaya dokunmaz, yanına yazar
            ekle, degistir, isler = w.coklu_isci.ekle, coklu.gokyuzu_degistir, []
            w.coklu_isci.ekle, coklu.gokyuzu_degistir = lambda *a: isler.append(a), lambda a, b: a if b.shape == (30, 40, 3) else None
            try:
                w.gokyuzu_degistir()
                (_, hedef), is_ = isler[0]
                is_()
            finally:
                w.coklu_isci.ekle, coklu.gokyuzu_degistir = ekle, degistir
            assert hedef.parent == w.yol.parent and hedef != w.yol and hedef.stat().st_size
            hedef.unlink()
            w.bildirim.hide()
        finally:
            uygulama.QFileDialog.getOpenFileName = kutu
        assert w.p["egri"]["b"] != islem.DUZ_EGRI and not w.hazir_guc.isHidden() and w.hazir_guc.deger() == 70
        renkli.unlink()
        w._ayarla(copy.deepcopy(eski))
        w._durdu()
        w.hazir_bolum.baslik.setChecked(False)

        # yakınlaştır: tam çözünürlüklü bölge gelsin
        t.yakinlas(1)
        bekle(lambda: t.parca)
        cek("5_yuzde100")
        t.yakinlas(None)

        # eğri, hazır ayar, döndürme, kopyala / yapıştır
        QTest.mouseClick(w.egri, Qt.LeftButton, pos=QPoint(100, 60))
        assert len(w.p["egri"]["rgb"]) == 3
        w._geometri(islem.dondur, 1)
        w._hazir_uygula({**islem.varsayilan(), **uygulama.HAZIR["Sinematik"]})
        assert w.p["kontrast"] == 18 and len(w.p["maskeler"]) == 2 and w.p["kirp"]["don"] == 1
        w.kopyala()
        cek("6_hazir")
        kayit = w.p
        w._gez(1)
        bekle(lambda: w.yol.name == "foto 1.jpg")
        assert w.p == islem.varsayilan() and t.kirp_oran is None and w.oran.currentIndex() == 0
        w.yapistir()
        assert w.p["kontrast"] == 18 and not w.p["maskeler"]
        w._gez(-1)
        bekle(lambda: w.yol.name == "foto 0.jpg")
        assert w.p == kayit, "ayarlar fotoğrafa dönünce geri gelmeli"

        # toplu yapıştır, geri al, dışa aktar
        Image.fromarray(ornek(600, 400)).save(d / "foto 1.png")  # aynı ada iki kaynak
        w.konum_ac(d / "foto 0.jpg")
        bekle(lambda: w.istenen == w.yol and w.foto)
        w.p["pozlama"] = 1.0
        w._ekrani_yenile()
        w.kopyala()
        w.serit.selectAll()
        assert w.serit.count() == 4 and w.yol.name == "foto 0.jpg"
        w.serit.item(0).setSelected(False)  # bozuk.jpg
        assert [y.name for y in w._secili()] == ["foto 0.jpg", "foto 1.jpg", "foto 1.png"]
        soru = []
        QMessageBox.question = lambda *x: soru.append(x[2]) or QMessageBox.No
        once = dosya.ayar_oku(d / "foto 1.jpg")[0]
        w.yapistir()
        assert soru and dosya.ayar_oku(d / "foto 1.jpg")[0] == once, "hayır deyince dokunma"
        QMessageBox.question = lambda *x: QMessageBox.Yes
        w.yapistir()
        q = dosya.ayar_oku(d / "foto 1.jpg")[0]
        assert q["pozlama"] == 1 and q["kontrast"] == w.p["kontrast"] and not q["lekeler"] and not q["maskeler"]
        cek("7_secili")
        assert w.p["pozlama"] == 1, "aynı fotoğraf yeniden yüklenirken değişiklik kaybolmamalı"
        w._toplu_geri_al()
        assert dosya.ayar_oku(d / "foto 1.jpg")[0] == once and not w.toplu_geri

        # seçerek kopyala: yalnız işaretli kutular, istenince kırpma ve maske de gider; topluca geri alınır
        w._ayarla({**w.p, "kontrast": 33.0, "golge": 12.0, "vinyet": -20.0, "maskeler": [islem.yeni_maske("dairesel")]})
        w.p["kirp"]["kutu"] = [0.1, 0.1, 0.9, 0.9]
        gercek, acilan = pencereler.KopyaPenceresi.exec_, []

        def sec(*adlar, tamam=True):
            def exec_(pen):
                acilan.append((pen.secilen(), pen.degisen))
                pen.isaretle([])
                assert not pen.tamam.isEnabled()
                pen.isaretle(adlar)
                if cikti:
                    pen.grab().save(str(cikti / "7_kopya.png"))
                return uygulama.QDialog.Accepted if tamam else uygulama.QDialog.Rejected
            pencereler.KopyaPenceresi.exec_ = exec_
            w.secerek_kopyala()
        w.pano = None
        sec("Işık", tamam=False)
        assert w.pano is None and "Işık" in acilan[0][0] and "Maskeler" not in acilan[0][0] and {"Işık", "Maskeler"} <= set(acilan[0][1])
        sec("Işık", "Maskeler", "Kırpma ve döndürme")
        sorular = []
        QMessageBox.question = lambda *x: sorular.append(x[2]) or QMessageBox.Yes
        w.yapistir()
        q = dosya.ayar_oku(d / "foto 1.jpg")[0]
        assert (q["kontrast"], q["vinyet"], q["kirp"]["kutu"], len(q["maskeler"])) == (33, once["vinyet"], [0.1, 0.1, 0.9, 0.9], 1)
        assert "maskeler" in sorular[0] and "dokunulmaz" not in sorular[0]
        w._toplu_geri_al()
        assert dosya.ayar_oku(d / "foto 1.jpg")[0] == once
        sec("Işık")
        assert set(acilan[-1][0]) == {"Işık", "Maskeler", "Kırpma ve döndürme"}, "son seçim hatırlanır"
        # çekim ışığı: yalnız RAW'da açılır; yapıştırılınca matris her dosyanın kendi kamerasına göre kurulur
        assert not w.isik_menu.isEnabled()
        raw, matris = dosya.RAW, dosya.isik_matrisi
        try:
            dosya.RAW = {".jpg"}
            dosya.isik_matrisi = lambda y, ad: [[2.0, 0, 0], [0, 1.0, 0], [0, 0, 0.5 if y == w.yol else 0.7]]
            w._eylemleri_ayarla()
            assert w.isik_menu.isEnabled() and w.e_isik[None].isChecked()
            w._ayarla({**w.p, "sicaklik": 20.0})
            w._durdu()
            w.e_isik["gun"].trigger()
            assert w.p["cekim_isigi"]["m"][2][2] == 0.5 and w.p["sicaklik"] == 0 and w.e_isik["gun"].isChecked()
            w._durdu()
            assert w.gecmis_liste.count() == 0 or w.gecmis_liste.item(0).text() == "Çekim ışığı: Gün ışığı"
            sec("Çekim ışığı (yalnız RAW)")
            w.yapistir()
            assert dosya.ayar_oku(d / "foto 1.jpg")[0]["cekim_isigi"] == {"ad": "gun", "m": [[2, 0, 0], [0, 1, 0], [0, 0, 0.7]]}
            w._toplu_geri_al()
            assert dosya.ayar_oku(d / "foto 1.jpg")[0] == once and w.p["cekim_isigi"]["m"][2][2] == 0.5
            dosya.isik_matrisi = lambda y, ad: None  # renk bilgisi olmayan dosya: ayar ve menüdeki işaret değişmez
            w.e_isik["ampul"].trigger()
            assert w.p["cekim_isigi"]["ad"] == "gun" and w.e_isik["gun"].isChecked()
            w.e_isik[None].trigger()
            assert w.p["cekim_isigi"] is None
        finally:
            dosya.RAW, dosya.isik_matrisi = raw, matris
        w._ayarla({**w.p})
        assert not w.isik_menu.isEnabled()
        pencereler.KopyaPenceresi.exec_ = gercek

        # önceki fotoğrafın ayarı: kırpma ve maske gelmez, Ctrl+Z geri alır
        w.serit.setCurrentRow(2)
        bekle(lambda: w.yol.name == "foto 1.jpg")
        w.e_onceki.trigger()
        assert w.p["vinyet"] == -20 and not w.p["maskeler"] and w.p["kirp"] == once["kirp"]
        w._gecmise_git(-1)
        assert w.p == once
        w._durdu()
        w.serit.setCurrentRow(1)
        bekle(lambda: w.yol.name == "foto 0.jpg")
        w._ayarla({**w.p, "maskeler": [], "vinyet": 0.0, "kirp": islem.varsayilan()["kirp"]})
        w._durdu()
        w.serit.selectAll()
        w.serit.item(0).setSelected(False)
        cik = d / "çıktı"
        cik.mkdir()
        (cik / "foto 1_duzenli.jpg").write_bytes(b"eski")
        w._toplu_aktar(w._secili(), cik, ".jpg", 90, 300, ("hepsi",))
        assert w.aktar["toplam"] == 3
        bekle(lambda: not w.aktar["kalan"])
        assert (cik / "foto 1_duzenli.jpg").read_bytes() == b"eski", "var olanın üstüne yazmamalı"
        assert sorted(f.name for f in cik.iterdir()) == [
            "foto 0_duzenli.jpg", "foto 1_duzenli (1).jpg", "foto 1_duzenli (2).jpg", "foto 1_duzenli.jpg"]
        assert max(Image.open(cik / "foto 0_duzenli.jpg").size) == 300
        assert w.bildirim.isVisible() and w.bildirim.yazi.text() == "✓ 3 fotoğraf aktarıldı" and w.bildirim.yol.exists()
        assert w.bildirim_sure.isActive()
        cek("20_aktarildi")
        # biri bozuksa diğerleri yine kaydedilir, tek uyarı çıkar; durdurunca kalanlar iptal olur
        uyari = []
        QMessageBox.warning = lambda *x: uyari.append(x[2])
        w._toplu_aktar([d / "bozuk.jpg", d / "foto 1.png"], cik, ".png", 90, 200, ("yok",))
        bekle(lambda: not w.aktar["kalan"])
        assert w.bildirim.yazi.text() == "✓ 1 fotoğraf aktarıldı"
        assert len(uyari) == 1 and "bozuk" in uyari[0] and (cik / "foto 1_duzenli.png").exists()
        w._toplu_aktar([d / "bozuk.jpg"], cik, ".png", 90, 200, ("yok",))
        assert w.bildirim.yazi.text() == "Dışa aktarılıyor: 1 / 1" and w.bildirim.goster.isHidden()
        bekle(lambda: not w.aktar["kalan"])
        assert w.bildirim.isHidden(), "başarısız aktarmada aktarıldı denmemeli"
        w._toplu_aktar([d / "foto 0.jpg"] * 6, cik, ".tif", 90, 0, ("yok",))
        w._aktarmayi_durdur()
        bekle(lambda: not w.aktar["kalan"])
        assert len(list(cik.glob("*.tif"))) <= 2 and not list(cik.glob("*.tmp"))
        # toplu iş: adımlar seçili bütün fotoğraflara, her birinin kendi Ayzıt ayarıyla uygulanır; asıllar değişmez
        gercek, acilan = toplupencere.TopluPenceresi.exec_, []

        def exec_(pen):
            acilan.append(pen.yollar())
            pen.ayarla(toplu.temizle({"boyut": "kutu", "en": 320, "boy": 200, "klasor": str(cik)}))
            pen.accept()
            return uygulama.QDialog.Accepted
        toplupencere.TopluPenceresi.exec_ = exec_
        asil = {y: y.read_bytes() for y in w._secili()}
        w.e_toplu.trigger()
        bekle(lambda: not w.aktar["kalan"])
        toplupencere.TopluPenceresi.exec_ = gercek
        yeni = sorted(f.name for f in cik.glob("*(*).jpg") if Image.open(f).size == (320, 200))
        assert acilan == [list(asil)] and yeni == ["foto 0_duzenli (1).jpg", "foto 1_duzenli (3).jpg", "foto 1_duzenli (4).jpg"], (acilan, yeni)
        assert all(y.read_bytes() == b for y, b in asil.items()) and json.loads((uygulama.VERI / "toplu.json").read_text(encoding="utf-8"))["son"]["en"] == 320
        pencere = pencereler.DisaAktarPenceresi(w, w.ayar, False, 3)
        assert pencere.hepsi.isChecked() and "3" in pencere.hepsi.text()
        for uz, acik in ((".webp", True), (".png", False), (".jpg", True)):
            pencere.bicim.setCurrentIndex(pencere.bicim.findData(uz))
            assert pencere.bicim.currentData() == uz and pencere.kalite.isEnabled() == pencere.en_cok.isEnabled() == acik, uz
            if cikti and uz == ".webp":
                pencere.show()
                pencere.grab().save(str(cikti / "22_disa_aktar_webp.png"))
                pencere.hide()
        w.serit.clearSelection()
        w.serit.setCurrentRow(1)
        bekle(lambda: w.istenen == w.yol and t.resim)

        # dışa aktarma penceresi: önizleme süsü gösterir, seçimler hatırlanır
        class Sahte(pencereler.DisaAktarPenceresi):
            def exec_(self):
                self.cerceve.setCurrentIndex(self.cerceve.findData("1:1"))
                self.filigran.setCurrentIndex(self.filigran.findData("yazi"))
                self.yazi.setText("© Deneme")
                self.en_cok.setValue(0.3)
                self.keskin.setCurrentIndex(self.keskin.findData("baski"))
                self.show()
                if cikti:
                    self.grab().save(str(cikti / "22_disa_aktar.png"))
                return self.Accepted
        gercek, pencereler.DisaAktarPenceresi = pencereler.DisaAktarPenceresi, Sahte
        uygulama.QFileDialog.getSaveFileName = lambda *x: (str(cik / "suslu.jpg"), "")
        verilen, asil = [], dosya.disa_aktar
        dosya.disa_aktar = lambda *a: verilen.append(a[-1]) or asil(*a)
        w.disa_aktar()
        bekle(lambda: not w.aktar["kalan"])
        dosya.disa_aktar = asil
        assert verilen == ["baski"] and pencereler.DisaAktarPenceresi(w, w.ayar, False, 1).keskin.currentData() == "baski"
        r = Image.open(cik / "suslu.jpg")
        assert r.width == r.height and (cik / "suslu.jpg").stat().st_size <= 300_000
        pencereler.DisaAktarPenceresi = gercek
        assert pencereler.DisaAktarPenceresi(w, w.ayar, False, 1).sus()["yazi"] == "© Deneme"

        # hazır ayarlar küçük resimle: tıklayınca uygulanır, kırpmaya dokunmaz
        w.p["kirp"]["kutu"] = [0.1, 0.1, 0.8, 0.9]
        w.hazir_bolum.baslik.setChecked(True)
        bekle(lambda: w.hazir_liste.count() == len(uygulama.HAZIR) + 1 + len(w.hazirlar))
        cek("23_hazir")
        r = [w.hazir_liste.visualItemRect(w.hazir_liste.item(i)) for i in range(4)]
        assert r[0].y() == r[2].y() < r[3].y(), "üç sütun"
        assert abs(r[0].left() - (w.hazir_liste.viewport().width() - r[2].right())) < 6, "iki yanda eşit boşluk"
        w.hazir_liste.itemClicked.emit(w.hazir_liste.item(1))
        assert w.p["doygunluk"] == -100 and w.p["kirp"]["kutu"][0] == 0.1
        w.hazir_liste.itemClicked.emit(w.hazir_liste.item(0))
        assert w.p["doygunluk"] == 0 and w.p["kirp"]["kutu"][0] == 0.1
        w._kirp_sifirla()

        # kendi hazır ayarı: kaydet, gücünü ayarla, güncelle, adını değiştir, sil
        def tikla(ad):
            w.hazir_liste.setCurrentItem(w.hazir_liste.findItems(ad, Qt.MatchExactly)[0])
            w.hazir_liste.itemClicked.emit(w.hazir_liste.currentItem())
            w.hazir_duzen.menu().aboutToShow.emit()
            return [e for e in w.hazir_duzen.menu().actions() if e.isEnabled()]

        def diskte():
            return json.loads((uygulama.VERI / "hazir.json").read_text(encoding="utf-8"))
        sor, soru, ilk = uygulama.QInputDialog.getText, QMessageBox.question, list(w.hazirlar)
        assert not w.hazir_guc.isVisible()
        w._ayarla({**islem.varsayilan(), "kontrast": 40.0, "rb_golge_t": 200.0, "rb_golge_d": 50.0, "egri": {**islem.varsayilan()["egri"], "rgb": [[0.0, 0.2], [1.0, 1.0]]}})
        uygulama.QInputDialog.getText = lambda *x, **k: ("Benim", True)
        w._hazir_kaydet()
        assert diskte()["Benim"]["kontrast"] == 40
        bekle(lambda: w.hazir_liste.findItems("Benim", Qt.MatchExactly))
        assert len([e for e in tikla("Siyah beyaz") if e.text()]) == 2  # Tayf'ın kendi ayarı düzenlenmez
        assert len([e for e in tikla("Benim") if e.text()]) == 5 and w.hazir_guc.isVisible() and w.p["kontrast"] == 40
        w.hazir_guc.cubuk.setValue(50)
        assert (w.p["kontrast"], w.p["rb_golge_t"], w.p["rb_golge_d"], w.p["egri"]["rgb"][0][1]) == (20, 200, 25, 0.1)
        cek("23b_guc")
        w.hazir_guc.cubuk.setValue(100)
        assert w.p["kontrast"] == 40 and diskte()["Benim"]["kontrast"] == 40
        w._durdu()
        w.kaydiricilar["kontrast"].cubuk.setValue(10)
        w._durdu()
        assert not w.hazir_guc.isVisible(), "elle değişince güç çubuğu gizlenir"
        w._hazir_guncelle("Benim")
        assert diskte()["Benim"]["kontrast"] == 10
        w._hazir_adlandir("Benim")  # aynı ad: değişmez
        QMessageBox.information = lambda *x: None
        uygulama.QInputDialog.getText = lambda *x, **k: ("Sinematik", True)
        w._hazir_adlandir("Benim")
        assert "Benim" in w.hazirlar and "Sinematik" not in w.hazirlar
        uygulama.QInputDialog.getText = lambda *x, **k: ("Yeni ad", True)
        w._hazir_adlandir("Benim")
        assert list(diskte()) == [*ilk, "Yeni ad"]
        QMessageBox.question = lambda *x: QMessageBox.Yes
        w._hazir_sil("Yeni ad")
        assert list(diskte()) == ilk
        uygulama.QInputDialog.getText, QMessageBox.question = sor, soru
        w.sifirla()
        w.hazir_bolum.baslik.setChecked(False)

        # renk maskesi: renge tıkla, aralığı ayarla
        w.maske_dugme["renk"].click()
        assert w._maske()["renk"] is None and w.tolerans.isVisible() and not w.yumusak.isVisible()
        QTest.mouseClick(t, Qt.LeftButton, pos=t.ekrana([0.3, 0.3]).toPoint())
        assert w._maske()["renk"] and w.e_kirmizi.isChecked() and t.arac == "maske"
        w.tolerans.cubuk.setValue(45)
        assert w._maske()["tolerans"] == 0.45
        cek("24_renk_maskesi")
        w.maske_kaydirici["pozlama"].cubuk.setValue(20)
        assert not w.e_kirmizi.isChecked()
        w.maske_sil()
        w._arac("el")

        # kolaj ve HDR
        haber = []
        QMessageBox.information = lambda *x: haber.append(x[2])
        w.kolaj()
        assert len(haber) == 1 and w.bildirim.yazi.text().startswith("✓")
        for i in range(w.serit.count()):
            w.serit.item(i).setSelected(w.serit.item(i).data(Qt.UserRole).name in ("foto 0.jpg", "foto 1.jpg", "foto 1.png"))

        def sor(k):
            k._karistir()
            if cikti:
                k.show()
                k.grab().save(str(cikti / "25_kolaj.png"))
            return k.Accepted
        pencereler.KolajPenceresi.exec_ = sor
        uygulama.QFileDialog.getSaveFileName = lambda *x: (str(cik / "kolaj.png"), "")
        w.kolaj()
        bekle(lambda: (cik / "kolaj.png").exists() and not w.aktar["kalan"])
        assert Image.open(cik / "kolaj.png").size == (3000, 3000)

        # 16:9 boy; kaydedilen kolajın seçimleri sonraki açılışta gelir, vazgeçilenler gelmez, bozuk kayıt çökertmez
        gelen, yeni = [], {"sayfa": "16:9 yatay", "bosluk": 4, "renk": "#204060"}

        def sec(k):
            gelen.append(k.secimler())
            k.sayfa.setCurrentIndex(k.sayfa.findData(yeni["sayfa"]))
            k.bosluk.setValue(yeni["bosluk"])
            k.renk.ayarla(yeni["renk"])
            if cikti:
                k._ciz()
                k.show()
                k.grab().save(str(cikti / "25_kolaj_16_9.png"))
            return k.Accepted
        pencereler.KolajPenceresi.exec_ = sec
        varsayilan = {"sayfa": "Kare", "bosluk": 1, "renk": "#ffffff"}
        kaydet, uygulama.QFileDialog.getSaveFileName = uygulama.QFileDialog.getSaveFileName, lambda *x: ("", "")
        w.kolaj()
        bekle(lambda: len(gelen) == 1)
        uygulama.QFileDialog.getSaveFileName = lambda *x: (str(cik / "genis.png"), "")
        w.kolaj()
        bekle(lambda: (cik / "genis.png").exists() and not w.aktar["kalan"])
        assert gelen == [varsayilan, varsayilan]
        im = Image.open(cik / "genis.png")
        assert im.width * 9 == im.height * 16 and im.convert("RGB").getpixel((0, 0)) == (32, 64, 96)
        pencereler.KolajPenceresi.exec_ = lambda k: gelen.append(k.secimler()) or k.Rejected
        w.kolaj()
        bekle(lambda: len(gelen) == 3)
        assert gelen[-1] == yeni
        for kotu in ("{", "[]", "null", '{"sayfa": "yok", "bosluk": 99, "renk": "renk"}', '{"sayfa": [], "bosluk": "4", "renk": 5}'):
            w.ayar.setValue("kolaj", kotu)
            w.kolaj()
            bekle(lambda n=len(gelen): len(gelen) > n)
            assert gelen[-1] == varsayilan, kotu
        w.ayar.remove("kolaj")
        uygulama.QFileDialog.getSaveFileName = kaydet
        uyari.clear()
        QMessageBox.warning = lambda *x: uyari.append(x[2])
        w.hdr()  # boyları farklı
        bekle(lambda: uyari)
        assert "aynı boyda" in uyari[0] and not list(d.glob("*_HDR*")) and w.bildirim.isHidden()
        hk = d / "hdr"
        hk.mkdir()
        for i, kat in enumerate((0.4, 1, 2.2)):
            Image.fromarray(np.clip(ornek(900, 600) * kat, 0, 255).astype(np.uint8)).save(hk / f"h{i}.jpg", quality=95)
        w.konum_ac(hk)
        bekle(lambda: w.yol and w.yol.name == "h0.jpg")
        w.serit.selectAll()
        w.hdr()
        bekle(lambda: w.yol.name == "h0_HDR.tif")
        assert w.foto["tam"].dtype == np.uint16 and w.serit.count() == 4 and "h0_HDR" in w.bildirim.yazi.text()
        w.konum_ac(d / "foto 0.jpg")
        bekle(lambda: w.yol.name == "foto 0.jpg" and w.istenen == w.yol and t.resim)

        # yan yana: solda öncesi, sağda sonrası; çizgi sürüklenince yalnız çizim değişir
        bekle(lambda: w.istenen == w.yol and t.resim)
        w._arac("el")
        w._ayarla({**islem.varsayilan(), "pozlama": -2.0})
        w.ust_cubuk.widgetForAction(w.e_bolme).click()  # üst çubuktaki düğme
        bekle(lambda: t.once and not w.bekle.isActive())
        QTest.qWait(300)

        def parlak(im, x):
            return im.pixelColor(round(x * im.devicePixelRatio()), round((t.cerceve().top() + 60) * im.devicePixelRatio())).lightness()
        k, x = t.cerceve(), t._bolme_x()
        im = t.grab().toImage()
        once_im = t.once.pixelColor(round((x - 90 - k.left()) / k.width() * t.once.width()), round(60 / k.height() * t.once.height()))
        assert abs(parlak(im, x - 90) - once_im.lightness()) < 25
        nesil = w.nesil
        QTest.mousePress(t, Qt.LeftButton, pos=QPoint(round(x), t.height() // 2))
        suruk(t, QPoint(round(x) + 120, t.height() // 2))
        QTest.mouseRelease(t, Qt.LeftButton, pos=QPoint(round(x) + 120, t.height() // 2))
        assert abs(t._bolme_x() - x - 120) < 2 and w.nesil == nesil
        assert parlak(t.grab().toImage(), x + 60) > parlak(im, x + 60) + 15
        cek("12_yanyana")
        t.yakinlas(1)
        bekle(lambda: t.parca and t.parca_once)
        cek("13_yanyana_yakin")
        t.yakinlas(None)
        w.e_once.trigger()
        assert not w.e_bolme.isChecked() and t._bolme_x() is None
        w.e_once.trigger()

        # patlama: ekranda boyanır, histograma ve temiz görüntüye girmez
        w._ayarla({**islem.varsayilan(), "pozlama": 4.0})
        w.e_patlama.trigger()
        cek("14_patlama")
        temiz, son = w._uret(w.foto["kucuk"], w.p, None, True)
        beyaz = temiz.min(2) >= 254
        assert beyaz.any() and (son[beyaz] == (235, 40, 40)).all() and np.array_equal(son[~beyaz & (temiz.max(2) > 1)], temiz[~beyaz & (temiz.max(2) > 1)])
        w.e_patlama.trigger()

        # vektörskop: renk kendi yönünde, gri merkezde; histogramın yerine geçer ve seçim saklanır
        def merkez(renk):
            s = parcalar.vektorskop(np.full((300, 400, 3), renk, np.uint8)).max(2)
            y, x = np.nonzero(s)
            assert len(y) == 1
            return x[0] - 80, 80 - y[0]
        assert max(map(abs, merkez((128, 128, 128)))) <= 1
        assert merkez((200, 40, 40))[1] > 25 and merkez((40, 40, 200))[0] > 25 and max(merkez((40, 200, 40))) < -10
        x, y = merkez((224, 172, 138))
        assert abs(np.degrees(np.arctan2(y, x)) - 123) < 12, "ten çizgisi"
        w.e_vektor.trigger()
        assert w.histogram.height() > 150 and w.histogram.skop is not None and w.ayar.value("vektorskop", False, bool)
        cek("14_vektorskop")
        w.e_vektor.trigger()
        assert w.histogram.height() == 60 and w.histogram.h is not None and not w.ayar.value("vektorskop", False, bool)

        # perspektifte ekran <-> fotoğraf koordinatı birbirini tutmalı
        w._ayarla(islem.varsayilan())
        w.perspektif["dikey_p"].cubuk.setValue(60)
        w.perspektif["yatay_p"].cubuk.setValue(-40)
        assert w.p["kirp"]["dikey_p"] == 60 and w.p["kirp"]["yatay_p"] == -40
        for q in (QPointF(t.width() * 0.4, t.height() * 0.2), QPointF(t.width() * 0.55, t.height() * 0.8)):
            r = t.ekrana(t.kaynaga(q)) - q
            assert abs(r.x()) + abs(r.y()) < 0.01
        cek("15_perspektif")
        w._kirp_sifirla()
        assert w.p["kirp"] == islem.varsayilan()["kirp"]

        # HSL: üç sekmenin çubukları ayrı ayrı renkli, yoksa hangisi ne yapıyor anlaşılmıyor
        for i in range(len(islem.RENKLER)):
            renkler = [w.kaydiricilar[f"hsl_{tur}{i}"].cubuk.renkler for tur in "tdp"]
            assert all(renkler) and len({tuple(r) for r in renkler}) == 3

        # yıldız: tuşla, menüden, birden çok fotoğrafa; sıfırlama dokunmaz
        def oge(ad):
            return next(i for i in map(w.serit.item, range(w.serit.count())) if i.data(Qt.UserRole).name == ad)
        w.serit.clearSelection()
        w.serit.setCurrentItem(oge("foto 0.jpg"))
        bekle(lambda: w.yol and w.yol.name == "foto 0.jpg" and w.istenen == w.yol)
        w._isaret_ver("yildiz", 4)
        assert w.p["yildiz"] == 4 and dosya.kunye_oku(w.yol)["yildiz"] == 4 and oge("foto 0.jpg").text().startswith("★★★★ ")
        w.sifirla()
        w._durdu()
        assert w.p["yildiz"] == 4
        w._gecmise_git(-1)
        w._gecmise_git(-1)
        assert w.p["yildiz"] == 0 and oge("foto 0.jpg").text() == "foto 0.jpg"
        w._gecmise_git(1)
        w._durdu()
        oge("foto 1.png").setSelected(True)
        w._isaret_ver("yildiz", 3)
        assert dosya.kunye_oku(d / "foto 1.png")["yildiz"] == 3 and w.p["yildiz"] == 3
        w.e_en_az[3].trigger()
        w.serit.selectAll()
        assert sorted(y.name for y in w._secili()) == ["foto 0.jpg", "foto 1.png"], "gizlenen fotoğraf toplu işleme girmemeli"
        n = w.serit.count()
        assert w.suz_sayi.text() == f"2 / {n}" and w.e_suz_yok.isEnabled(), "şeritteki huni kaç fotoğrafın göründüğünü söylemeli"
        cek("16_yildiz")
        w.serit.clearSelection()
        w._gez(1)
        bekle(lambda: w.yol.name == "foto 1.png")
        w.e_suz_yok.trigger()
        assert w.suz_sayi.text() == str(n) and w.e_en_az[0].isChecked() and not w.e_suz_yok.isEnabled()
        # iki fotoğrafı karşılaştırma
        import karsilastir
        w.serit.clearSelection()
        exec_ = karsilastir.Karsilastirma.exec_
        karsilastir.Karsilastirma.exec_ = lambda self: self
        try:
            k = w.karsilastir_ac()
        finally:
            karsilastir.Karsilastirma.exec_ = exec_
        k.setAttribute(Qt.WA_DontShowOnScreen)
        k.setWindowState(Qt.WindowNoState)
        k.show()
        adlar = [y.name for y in k.yollar]
        assert k.yollar[k.sira[0]] == w.yol and k.sira[0] != k.sira[1]
        while k.yollar[k.sira[1]].name != "foto 0.jpg":
            k.gez(-1)
        bekle(lambda: all(g.tam for g in k.gozler))
        g0, g1 = k.gozler
        g1.yakinlas(1, QPointF(g1.width() * 0.3, g1.height() * 0.6))
        assert g0.gorus is g1.gorus and abs(g1._cerceve().width() * g1.devicePixelRatioF() - g1.tam.width()) < 0.01 and g0.gorus["oran"] == 1
        if cikti:
            k.grab().save(str(cikti / "18_karsilastir.png"))
        g1.yakinlas(None, QPointF(0, 0))
        yildiz = dosya.kunye_oku(d / "foto 0.jpg")["yildiz"]
        k._isaret_ver("bayrak", 1)  # sağdaki, diskten; soldaki açık fotoğraf
        k.etkinles(0)
        k._isaret_ver("bayrak", -1)
        assert dosya.kunye_oku(d / "foto 0.jpg")["bayrak"] == 1 and dosya.kunye_oku(d / "foto 0.jpg")["yildiz"] == yildiz and w.p["bayrak"] == -1
        assert k.adlar[1].text().startswith("✓") and k.adlar[0].text().startswith("✕")
        sag = k.sira[1]
        k.sola_al()
        assert k.sira[0] == sag and k.sira[1] != sag
        while k._komsu(-1) is not None:
            k.gez(-1)
        k.gez(-1)
        assert k.yollar[k.sira[1]].name == adlar[0]
        bekle(lambda: "açılamadı" in k.gozler[1].yazi)  # bozuk.jpg
        k.reject()
        assert not k.resimler and not k.gozler[0].tam
        w._isaretle([d / "foto 0.jpg", w.yol], "bayrak", 0)

        # kopyalar ve geçmiş
        w._durdu()
        ilk = copy.deepcopy(w.p)
        for b in (w.kopya_bolum, w.gecmis_bolum):
            b.baslik.setChecked(True)
        w.yeni_kopya()
        w.kaydiricilar["pozlama"].cubuk.setValue(20)
        w._durdu()
        assert w.p["kopya"] == 1 and w.p["pozlama"] == 1 and dosya.ayar_oku(w.yol)[0] == w.p
        assert [w.gecmis_liste.item(i).text() for i in range(2)] == ["Pozlama +1.00", "Yeni kopya: Kopya 1"] and w.gecmis_liste.currentRow() == 0
        bekle(lambda: w.kopya_liste.count() == 2 and w.kopya_liste.currentRow() == 1)
        w._kopya_kiyasla(0)
        assert w._once_ayar(w.p)["pozlama"] == ilk["pozlama"] and t.bolme == 0.5
        bekle(lambda: t.once)
        cek("17_kopyalar")
        w.panel_alan.verticalScrollBar().setValue(9999)
        cek("17b_kopyalar")
        w.e_bolme.trigger()
        assert w.kiyas is None and w._kopya_eki() == "Kopya 1"
        w.kopya_liste.itemClicked.emit(w.kopya_liste.item(0))
        assert w.p["kopya"] == 0 and w.p["pozlama"] == ilk["pozlama"] and w.kaydiricilar["pozlama"].deger() == ilk["pozlama"]
        assert w.gecmis_liste.item(0).text() == "Açılan: Asıl"
        w._gecmis_ac(len(w.gecmis) - 2)
        assert w.p["kopya"] == 1 and w.p["pozlama"] == 1 and w.gecmis_liste.currentRow() == 1
        w._gecmis_ac(len(w.gecmis) - 4)
        assert w.p == ilk
        w._durdu()
        for b in (w.kopya_bolum, w.gecmis_bolum):
            b.baslik.setChecked(False)

        # bayrak ve renk etiketi: birden çok fotoğrafa verilir, süzülür, yıldıza dokunmaz
        oge("foto 0.jpg").setSelected(True)
        w._isaret_ver("bayrak", -1)
        w._isaret_ver("renk_etiketi", 4)
        for ad in ("foto 0.jpg", "foto 1.png"):
            k = dosya.kunye_oku(d / ad)
            assert (k["yildiz"], k["bayrak"], k["renk_etiketi"]) == (3, -1, 4) and oge(ad).text() == "✕★★★ " + ad
            c = oge(ad).icon().pixmap(96, 64).toImage()
            assert c.pixelColor(c.width() // 2, c.height() - 2).name() == islem.ETIKET_RENK[3][1]
        cek("16b_bayrak")
        w.serit.clearSelection()
        w._isaret_ver("bayrak", 1)
        w._isaret_ver("renk_etiketi", 4)
        assert w.p["renk_etiketi"] == 0 and w.p["bayrak"] == 1, "aynı renge yeniden basınca kalkmalı"

        def gorunen():
            return {i.data(Qt.UserRole).name for i in map(w.serit.item, range(w.serit.count())) if not i.isHidden()}
        hepsi = gorunen()
        for k, n, beklenen in (("bayrak", 1, {"foto 1.png"}), ("bayrak", 2, hepsi - {"foto 0.jpg"}), ("bayrak", 3, {"foto 0.jpg"}),
                               ("renk_etiketi", 4, {"foto 0.jpg"}), ("renk_etiketi", 1, set())):
            w.e_suz[k][n].trigger()
            assert gorunen() == beklenen, (k, n)
            w.e_suz[k][0].trigger()
        assert gorunen() == hepsi
        w._gez(-2 + 1)
        bekle(lambda: w.yol.name == "foto 1.jpg")
        # sayı kutusuna yazarken rakamlar yıldız vermez
        # Hazır ayarlar menüsündeki "Ayarsız" hepsini sıfırlar; tekerleğe basınca sekmesi açılır
        w.kaydiricilar["kontrast"]._yeni(30)
        w._hazir_menu_doldur()
        next(e for e in w.hazir_menu.actions() if e.text() == "Ayarsız").trigger()
        assert w.p["kontrast"] == 0
        w.tekerler["parlak"].basildi.emit()
        assert w.tekerler["parlak"].secili and not w.tekerler["golge"].secili
        x = w.kaydiricilar["kontrast"].kutu
        x.setFocus()
        x.selectAll()
        QTest.keyClicks(x, "25")
        QTest.keyClick(x, Qt.Key_Return)
        assert w.p["kontrast"] == 25 and w.p["yildiz"] == 0
        w.serit.setCurrentItem(oge("foto 0.jpg"))
        bekle(lambda: w.yol.name == "foto 0.jpg")

        # renk tekeri: sağ kenar kırmızı (0), üst 90 derece; kaydırıcılarla iki yönlü bağlı
        te = w.tekerler["golge"]
        QTest.mouseClick(te, Qt.LeftButton, pos=QPoint(42, 12))
        assert w.p["rb_golge_t"] == 90 and 70 <= w.p["rb_golge_d"] <= 80 and w.kaydiricilar["rb_golge_t"].deger() == 90
        w.kaydiricilar["rb_golge_d"]._yeni(10)
        assert te.miktar == 10
        w.renk_bolum.baslik.setChecked(True)
        w.panel_alan.ensureWidgetVisible(te, 0, 200)
        cek("19_tekerler")
        QTest.mouseDClick(te, Qt.LeftButton)
        assert w.p["rb_golge_d"] == 0

        # LUT, tarif dosyası, gökyüzü maskesi
        from test_islem import cube
        (d / "ters.cube").write_text(cube(lambda v: 1 - v, 9))
        w._lut_al(d / "ters.cube")
        assert w.p["lut"].startswith("ters-") and w.kaydiricilar["lut_guc"].deger() == 100 and w.lut_ad.text() == "Seçili: ters"
        assert not w.lut_kaldir.isHidden() and w.lut_ipucu.isHidden()
        w._tarif_yaz(d / "benim.tayf")
        (d / "ters.cube").unlink()
        for f in islem.LUT_KLASOR.iterdir():
            f.unlink()  # başka bilgisayar: LUT dosyası yalnız tarifin içinde
        w.sifirla()
        w._tarif_oku(d / "benim.tayf")
        assert "benim" in w.hazirlar and islem.lut_tablosu(w.p["lut"]) is not None and w.p["lut_guc"] == 100
        w._tarif_oku(d / "benim.tayf")
        assert "benim (2)" in w.hazirlar
        w.lut_bolum.baslik.setChecked(True)
        w.panel_alan.verticalScrollBar().setValue(9999)
        cek("17_lut")
        w.sifirla()
        gok = np.full((1000, 1500, 3), (90, 150, 230), np.uint8)
        gok[600:] = np.random.default_rng(0).integers(20, 120, (400, 1500, 3))
        eski, w.foto["orta"] = w.foto["orta"], gok
        n = len(w.p["maskeler"])
        w.maske_bul("Gökyüzü")
        w.foto["orta"] = eski
        assert w.p["maskeler"][n]["ad"] == "Gökyüzü" and "Gökyüzü" in w.maske_liste.currentItem().text()
        cek("18_gokyuzu")
        QTest.mouseClick(t, Qt.LeftButton, pos=t.rect().center())
        w.maske_sil()

        # kişi: düğme yerleri listeler, seçilen yer kendi adıyla maske olur
        bulan, bilgi, istenen = uygulama.arkaplan.kisi_maskesi, QMessageBox.information, []
        uygulama.arkaplan.kisi_maskesi = lambda im, yer: istenen.append(yer) or (None if yer == "Saç" else np.full(im.shape[:2], 200, np.uint8))
        QMessageBox.information = lambda *x: istenen.append(x[2])
        w.maske_dugme["Kişi"].click()
        menu = QApplication.activePopupWidget()
        assert [e.text() for e in menu.actions()] == list(uygulama.arkaplan.KISI_YERI)
        menu.actions()[1].trigger()
        menu.close()
        assert istenen == ["Yüz"] and w.p["maskeler"][-1]["ad"] == "Yüz" and w._maske_simgesi(w.p["maskeler"][-1]) == "kisi"
        w.maske_bul("Kıyafet", "cikar")
        assert w.p["maskeler"][-1]["birles"] == "cikar"
        n = len(w.p["maskeler"])
        w.maske_bul("Saç")
        assert "saç bulunamadı" in istenen[-1] and len(w.p["maskeler"]) == n
        uygulama.arkaplan.kisi_maskesi, QMessageBox.information = bulan, bilgi

        # manzara menüsü; derinlikte tıklanan uzaklık seçilir
        a_, uygulama.arkaplan.manzara_maskesi = uygulama.arkaplan.manzara_maskesi, lambda im, yer: np.full(im.shape[:2], 200, np.uint8)
        b_, uygulama.arkaplan.derinlik = uygulama.arkaplan.derinlik, lambda im: np.repeat(np.linspace(0, 255, im.shape[1]).astype(np.uint8)[None], im.shape[0], 0)
        try:
            w.maske_dugme["Manzara"].click()
            menu = QApplication.activePopupWidget()
            assert [e.text() for e in menu.actions()] == list(uygulama.arkaplan.MANZARA_YERI)
            menu.actions()[2].trigger()
            menu.close()
            assert w.p["maskeler"][-1]["ad"] == "Dağ ve kaya" and w._maske_simgesi(w.p["maskeler"][-1]) == "manzara" and w.uzak_alt.isHidden()
            w.maske_dugme["Derinlik"].click()
        finally:
            uygulama.arkaplan.manzara_maskesi, uygulama.arkaplan.derinlik = a_, b_
        m = w._maske()
        assert m["ad"] == "Derinlik" and not w.uzak_alt.isHidden() and w.isik_alt.isHidden() and w._maske_simgesi(m) == "derinlik"
        QTest.mouseClick(t, Qt.LeftButton, pos=t.rect().center())
        assert 0.35 < (m["alt"] + m["ust"]) / 2 < 0.65 and m["ust"] - m["alt"] < 0.25, m
        w.uzak_ust._yeni(90)
        assert m["ust"] == 0.9
        cek("19_derinlik")

        # açılamayan dosya uygulamayı kapatmaz
        uyarilar = []
        QMessageBox.warning = lambda *x: uyarilar.append(x[2])
        w._gez(-1)
        bekle(lambda: uyarilar)
        assert w.yol.name == "foto 0.jpg" and w.foto

        w.sifirla()
        QTest.qWait(500)
        assert (d / "foto 0.jpg").read_bytes() == ham
        w.close()
        a.processEvents()
        print("tamam: arayüz")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
