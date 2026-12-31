# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Müzik penceresi: adımlar, piyano, şarkı düzeni, mikser, geri alma, dosyalar, kayıt, kurtarma. Çalıştır: python testler/test_muzik.py [görüntü klasörü]"""
import json
import sys
import tempfile
import threading
from pathlib import Path

import ortam  # noqa: F401  tayf/ yolunu ekler, ilk sırada kalmalı
import calisma  # noqa: F401  PyQt5'ten önce kalmalı
import numpy as np
from PyQt5.QtCore import QMimeData, QPoint, Qt, QTimer, QUrl
from PyQt5.QtGui import QDropEvent
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QMenu, QMessageBox, QToolButton

import beste
import besteci
import gecis
import kisayol
import makam
import motor
import oneri
import muzik
import sahne
import muzikkit
import muzikmakam
import muziktab
import muzikolcum
import muziksahne
import otomasyon
import muzikses
import muzikyardim
import ses
import uygulama
from beste import ADIM, OLCU, PPQ
import test_ses
from test_uygulama import bekle

CIKTI = Path(sys.argv[1]) if len(sys.argv) > 1 else None


def cek(w, ad):
    if CIKTI:
        QTest.qWait(300)
        w.grab().save(str(CIKTI / f"{ad}.png"))


def suruk(o, a, b, dugme=Qt.LeftButton, tus=Qt.NoModifier):
    QTest.mousePress(o, dugme, tus, a)
    from PyQt5.QtCore import QEvent, QPointF
    from PyQt5.QtGui import QMouseEvent
    from PyQt5.QtWidgets import QApplication
    for i in (1, 2, 3):
        p = QPointF(a) + QPointF(b - a) * i / 3
        QApplication.sendEvent(o, QMouseEvent(QEvent.MouseMove, p, Qt.NoButton, dugme, tus))
    QTest.mouseRelease(o, dugme, tus, b)


def dar_pencere(w):
    """En dar pencerede Dışa aktar görünür, sekmeler yanındaki kutuların altına girmez; genişleyince adlar geri gelir."""
    for en in (1080, 1500, 1080):
        w.resize(en, 700)
        QTest.qWait(50)
        ana = next(b for b in w.cubuk.findChildren(QToolButton) if b.objectName() == "ana")
        assert ana.isVisible() and ana.geometry().right() <= w.cubuk.width(), en
        cubuk, kose = w.sekme.tabBar(), w.sekme.cornerWidget()
        assert cubuk.tabRect(cubuk.count() - 1).right() + cubuk.x() <= kose.x(), en
        assert w.sekme.tabText(w.sekme.currentIndex()) and (en < 1500 or all(w.sekme.tabText(i) == ad for i, ad in enumerate(w.sekme.adlar)))
    w.resize(1366, 700)
    QTest.qWait(50)


def raf(w):
    r = w.raf

    def yer(kanal, adim):
        return QPoint(int(r.ax(adim) + r.adim / 2), int(r.UST + (kanal + 0.5) * r.SATIR))
    for a in (0, 4, 8, 12):
        QTest.mouseClick(r, Qt.LeftButton, pos=yer(0, a))
    n = w.desen()["nota"]["1"]
    assert [x[:3] for x in n] == [[a * ADIM, 0, 60] for a in (0, 4, 8, 12)]
    QTest.mouseClick(r, Qt.LeftButton, pos=yer(0, 4))  # dolu adıma tıklamak siler
    assert len(n) == 3
    suruk(r, yer(2, 0), yer(2, 3))
    assert len(w.desen()["nota"]["3"]) == 4
    QTest.mousePress(r, Qt.RightButton, pos=yer(2, 1))
    QTest.mouseRelease(r, Qt.RightButton, pos=yer(2, 1))
    assert len(w.desen()["nota"]["3"]) == 3
    suruk(r, yer(0, 0), yer(0, 0) + QPoint(0, 40), tus=Qt.AltModifier)
    assert n[0][3] < 100, "Alt ile sürüklemek adımın gücünü değiştirir"
    for _ in range(3):
        w.gecmise_git(-1)
    assert len(w.desen()["nota"].get("3", [])) == 0 and w.desen()["nota"]["1"][0][3] == 100, "bir sürükleme tek adımda geri alınır"
    w.gecmise_git(1)
    assert len(w.desen()["nota"]["3"]) == 4
    y = r.UST + r.SATIR // 2
    QTest.mouseClick(r, Qt.LeftButton, pos=QPoint(15, y))
    assert w.v["kanallar"][0]["sessiz"]
    QTest.mouseClick(r, Qt.LeftButton, pos=QPoint(15, y))
    suruk(r, QPoint(65, y), QPoint(65, y + 20))
    assert w.v["kanallar"][0]["duzey"] == 58
    w.kanal_doldur(4)
    w.kanal_sec(6)
    assert w.k_ad.text() == "Piyano" and w.piyano.notalar() == []


def ritim(w):
    """Adım değerleri, gruplar, katman, Öklid, kaydırma, hazır ritim."""
    r, desen, n0 = w.raf, w.desen_no, len(w.v["kanallar"])

    def yer(kanal, adim):
        return QPoint(int(r.ax(adim) + r.adim / 2), int(r.UST + (kanal + 0.5) * r.SATIR))
    w.kanal_sec(1)
    n = w.desen()["nota"]["1"]
    for ad, i in (("Olasılık", 7), ("Yön", 4), ("Perde", 2)):
        r.deger = ad
        once = beste.nota_al(n[0], i)
        suruk(r, yer(0, n[0][0] // ADIM), yer(0, n[0][0] // ADIM) + QPoint(0, 30), tus=Qt.AltModifier)
        assert beste.nota_al(n[0], i) != once and r.adimli(n), ad
    assert n[0][7] == 30 and n[0][2] == 52, n[0]
    cek(w, "ritim")
    r.deger = "Güç"
    ilk = [x[0] for x in n]
    w.adim_kaydir(1)
    assert [x[0] for x in w.desen()["nota"]["1"]] == [(x + ADIM) % OLCU for x in ilk]
    w.gruba_koy(w.v["kanallar"][1], "Zil")
    assert w.r_grup.isVisible() and w.r_grup.count() == 2
    w._grup_goster(1)
    assert [k["id"] for k in r.kanallar()] == [2]
    QTest.mouseClick(r, Qt.LeftButton, pos=QPoint(15, r.UST + r.SATIR // 2))
    assert w.v["kanallar"][1]["sessiz"] and not w.v["kanallar"][0]["sessiz"], "süzülmüş rafta doğru kanal"
    w.v["kanallar"][1]["sessiz"] = False
    w.gruba_koy(w.v["kanallar"][1], "")
    assert r.grup is None and len(r.kanallar()) == n0
    w.katman_degistir(w.kanal(), 3)
    assert w.kanal()["katman"] == [3] and w.k_katman.text() == "Kapalı zil"
    w.katman_degistir(w.kanal(), 3)
    eski = muzik.AracPenceresi.exec_
    try:
        muzik.AracPenceresi.exec_ = lambda x: x.accept()
        w.arac_ac(muzik.besteci.OKLID, 0)
    finally:
        muzik.AracPenceresi.exec_ = eski
    assert len(w.desen()["nota"]["1"]) == 5 and w.sekme.currentIndex() == 0
    sira = w.sira
    w.ritim_koy("Usul", "Aksak (9/8)")
    assert w.desen()["uzun"] == 18 * ADIM and w.desen_no != desen and len(w.v["kanallar"]) == n0 + 2 and w.sira == sira + 1
    cek(w, "usul")
    w.gecmise_git(-1)
    assert len(w.v["kanallar"]) == n0 and w.desen_no == desen
    w.kanal_sec(6)


def piyano(w):
    w.piyano_ac(6)
    p = w.piyano
    p.dikey.setValue((127 - 72) * p.satir)
    g = p.izgara()

    def yer(t, perde):
        return QPoint(int(p.x(t)) + 2, int(p.y(127 - perde)) + p.satir // 2)
    p.son_uzun = 2 * ADIM
    QTest.mouseClick(p, Qt.LeftButton, pos=yer(0, 69))
    QTest.mouseClick(p, Qt.LeftButton, pos=yer(PPQ, 67))
    n = p.notalar()
    assert n == [[0, 2 * ADIM, 69, 100, 0], [PPQ, 2 * ADIM, 67, 100, 0]], n
    r = p.kutu(n[0])
    suruk(p, QPoint(int(r.right()) - 2, int(r.center().y())), QPoint(int(p.x(3 * ADIM)), int(r.center().y())))
    assert n[0][1] == 3 * ADIM
    suruk(p, yer(PPQ + 4, 67), yer(2 * PPQ + 4, 70))
    assert n[1][0] == 2 * PPQ and n[1][2] == 70, "sürüklenen nota ızgaraya oturur"
    suruk(p, yer(3 * PPQ, 72), yer(0, 66) - QPoint(1, 0), tus=Qt.ControlModifier)
    assert len(p.secim) == 2, "Ctrl ile sürüklemek seçer"
    QTest.keyClick(p, Qt.Key_Up)
    assert sorted(x[2] for x in n) == [70, 71]
    w.kopyala()
    w.tik = 3.0 * PPQ
    w.kip(False)
    w.yapistir()
    assert len(n) == 4 and min(x[0] for x in p.secim) == 3 * PPQ
    w.gecmise_git(-1)
    n = p.notalar()
    assert len(n) == 2 and not p.secim
    suruk(p, yer(0, 70), yer(PPQ, 60), tus=Qt.ShiftModifier)
    assert len(n) == 3 and any(x[2] == 60 for x in n), "Shift ile sürüklemek kopyalar"
    QTest.mouseClick(p, Qt.RightButton, pos=yer(PPQ, 60))
    assert len(n) == 2
    QTest.mouseClick(p, Qt.LeftButton, pos=QPoint(int(p.x(0)) + 3, p.height() - 14))
    assert n[0][3] < 20, "güç şeridi"
    n[0][0] = 5
    w.degisti()
    w.oturt()
    assert n[0][0] % g == 0
    w.uzat()
    assert n[0][1] == 2 * PPQ - n[0][0]
    w.gam.setCurrentText("Hicaz")
    w._gam_yaz()
    assert w.v["gam"][1] == "Hicaz"
    cek(w, "piyano")


def tanitim(w):
    """Çalgı menüsünde üstünde durulan ses çalar, hızla geçilen çalmaz, menü kapanınca susar."""
    olan, m = [], w.motor
    m.tanit, m.dinle = olan.append, olan.append
    ust = w._hazir_menusu(QMenu(w), lambda ad: None)
    alt = next(a.menu() for a in ust.actions() if a.text() == "Yöresel")
    try:
        for a in alt.actions()[:4]:
            alt.hovered.emit(a)
        assert olan == [], olan
        QTest.qWait(400)
        assert olan == ["Bağlama"], olan
        alt.aboutToHide.emit()
        assert olan == ["Bağlama", None], olan
        alt.hovered.emit(alt.actions()[0])
        alt.aboutToHide.emit()
        QTest.qWait(300)
        assert olan == ["Bağlama", None], olan
    finally:
        del m.tanit, m.dinle


def makamlar(w):
    """Makam seçimi, koma, işaretler, makam penceresi, kendi makamın, kendi ritmin."""
    w.piyano_ac(6)
    w.desen()["nota"].clear()
    w.makam_sec("Uşşak makamı")
    assert w.v["gam"] == [9, "Uşşak makamı"] and w.koma_k.isVisible() and w.ince(71) == -19
    n = w.piyano.yeni(0, 127 - 71)
    assert n[5] == -19
    w.piyano.koy(n, 0, 24, 127 - 72)
    assert beste.nota_al(n, 5) == makam.ince(w.makam(), 9, 72)
    w.koma_k.setChecked(False)
    assert len(w.piyano.yeni(96, 127 - 71)) == 5
    w.koma_k.setChecked(True)
    w.piyano.yeni(192, 127 - 73)[8:] = []  # makam dışı nota: kırmızı çerçeve
    n = w.piyano.yeni(288, 127 - 74)
    beste.nota_yaz(n, 8, 24)
    beste.nota_yaz(n, 9, 2)
    cek(w, "makam")
    p = muzikmakam.MakamPenceresi(w)
    p.show()
    assert "Dügâh" in p.bilgi.text()
    p.araliklar.setText("9 9 9")
    p.ad.setText("Deneme")
    p.sakla()
    assert "53" in p.uyari.text() and not w.makamlarim()
    p._cesni()
    p.sakla()
    assert p.liste.currentText() == "Deneme makamı"
    cek(p, "makam-penceresi")
    p.kullan()
    assert w.gam.currentText() == "Deneme makamı" and w.v["makamlar"][0]["ad"] == "Deneme" and w.gam_ortami()["gam"] == (0, 1, 4, 5, 7, 8, 10)
    w._makamlarim = None
    assert w.makamlarim()[0]["ad"] == "Deneme", "ayarlarda durur"
    w.makam_sil("Deneme")
    assert w.gam.currentText() == "Yok" and not w.makamlarim() and not w.koma_k.isVisible()
    k, once = str(w.v["kanallar"][0]["id"]), len(w.v["desenler"])
    w.desen()["nota"][k] = [[0, 0, 60, 100, 0], [48, 0, 60, 80, 0]]
    w.ritim_sakla(ad="Benim ritmim")
    w.ritmimi_koy(w._sakli("ritimler")[0])
    assert len(w.v["desenler"]) == once + 1 and w.desen()["ad"] == "Benim ritmim" and [n[0] for n in w.desen()["nota"][k]] == [0, 48]
    m = QMenu(w)
    w._ritim_menusu(m)
    assert next(a.menu() for a in m.actions() if a.text() == "Benim ritimlerim").actions()[0].text() == "Benim ritmim"


def araclar(w):
    """Fırça, bıçak, susturma, gamda kal, alt şerit, Araçlar penceresi, tempo vurma."""
    assert set(besteci.ARACLAR) <= {x[0] for _, l in muzik.ARAC_KAROLARI for x in l}, "Araçlar panelinde olmayan araç"
    m = muzik.karo_paneli(QMenu(w), muzik.ARAC_KAROLARI, (tik := []).append)
    gecis.yumusat(m)
    m.popup(w.mapToGlobal(QPoint(50, 50)))
    next(b for b in m.findChildren(QToolButton) if b.text() == "Arpej").click()
    assert tik == ["Arpej"] and not m.isVisible()
    w.activateWindow()
    w.piyano_ac(6)
    p = w.piyano
    p.sil(list(p.notalar()))
    w.degisti()
    w.izgaralar[p].setCurrentText("Vuruş")

    def yer(t, perde):
        return QPoint(int(p.x(t)) + 2, int(p.y(127 - perde)) + p.satir // 2)
    p.dikey.setValue((127 - 72) * p.satir)
    w.arac_d["firca"].click()
    suruk(p, yer(0, 69), yer(3 * PPQ, 69))
    n = p.notalar()
    assert [x[:3] for x in n] == [[i * PPQ, PPQ, 69] for i in range(4)], n
    w.izgaralar[p].setCurrentText("1/2 vuruş")
    w.arac_d["bicak"].click()
    QTest.mouseClick(p, Qt.LeftButton, pos=yer(PPQ // 2, 69))
    assert sorted(x[:2] for x in n)[:3] == [[0, 48], [48, 48], [PPQ, PPQ]]
    w.arac_d["sustur"].click()
    suruk(p, yer(0, 69), yer(2 * PPQ, 69))
    assert sum(beste.nota_al(x, 6) for x in n) >= 3
    QTest.mouseClick(p, Qt.LeftButton, pos=yer(0, 69))
    assert not beste.nota_al(n[0], 6)
    p.serit_sec("İnce")
    QTest.mouseClick(p, Qt.LeftButton, pos=QPoint(int(p.x(0)) + 3, p.height() - 14))
    assert n[0][5] < -80
    cek(w, "araclar")
    QTest.mouseClick(p, Qt.RightButton, pos=QPoint(int(p.x(0)) + 3, p.height() - 14))
    assert n[0][5] == 0
    p.serit_sec("Güç")
    w.arac_d["ciz"].click()
    w.kok.setCurrentIndex(0)
    w.gam.setCurrentText("Majör")
    w._gam_yaz()
    w.gama_yapis.setChecked(True)
    QTest.mouseClick(p, Qt.LeftButton, pos=yer(3 * PPQ, 66))
    assert n[-1][2] == 65, "Fa# yerine Fa"
    w.gama_yapis.setChecked(False)
    # pencere: vazgeçince eski hâl, uygulayınca tek adımda geri alınır
    p.sil(list(n))
    p.ekle([0, OLCU, 60, 100, 0])
    w.degisti()
    ilk, sira, eski = json.dumps(p.notalar()), w.sira, muzik.AracPenceresi.exec_

    def vazgec(x):
        x.panel.o["tur"].activated[str].emit("Minör")
        assert [y[2] for y in p.notalar()] == [60, 63, 67], "önizleme"
        x.reject()

    def uygula(x):
        x.cesit()
        cek(x, "arac_penceresi")
        x.accept()
    try:
        muzik.AracPenceresi.exec_ = vazgec
        w.arac_ac("Akor kur")
        assert json.dumps(p.notalar()) == ilk and w.sira == sira
        muzik.AracPenceresi.exec_ = uygula
        w.arac_ac("Ezgi üret")
    finally:
        muzik.AracPenceresi.exec_ = eski
    assert len(p.notalar()) > 10 and w.desen()["uzun"] == 4 * OLCU == w.desen_olcusu() * OLCU and w.uzun.text() == "4 ölçü" and w.sira == sira + 1
    w.gecmise_git(-1)
    assert json.dumps(p.notalar()) == ilk and w.desen()["uzun"] == OLCU
    tempo, asil = w.tempo.value(), muzik.time.monotonic
    try:
        for i in range(5):
            muzik.time.monotonic = lambda i=i: 100 + i * 0.4
            w.tempo_vur()
    finally:
        muzik.time.monotonic = asil
    assert w.tempo.value() == 150
    w.tempo.setValue(tempo)
    w.izgaralar[p].setCurrentText("Yakınlığa göre")


def duzen(w):
    d = w.duzen
    yer = lambda t, iz: QPoint(int(d.x(t)) + 3, int(d.y(iz)) + d.satir // 2)  # noqa: E731
    QTest.mouseClick(d, Qt.LeftButton, pos=yer(0, 0))
    QTest.mouseClick(d, Qt.LeftButton, pos=yer(OLCU, 1))
    p = w.v["parcalar"]
    assert [(x["bas"], x["iz"], x["uzun"], x["desen"]) for x in p] == [(0, 0, OLCU, 1), (OLCU, 1, OLCU, 1)] and p[0]["id"] != p[1]["id"]
    r = d.kutu(p[0])
    suruk(d, QPoint(int(r.right()) - 2, int(r.center().y())), QPoint(int(d.x(3 * OLCU)), int(r.center().y())))
    assert p[0]["uzun"] == 3 * OLCU
    suruk(d, QPoint(int(d.x(OLCU)), 8), QPoint(int(d.x(3 * OLCU)), 8), tus=Qt.ControlModifier)
    assert w.v["dongu"] == [OLCU, 3 * OLCU]
    QTest.mouseClick(d, Qt.LeftButton, pos=QPoint(int(d.x(2 * OLCU)), 8))
    assert w.sarki and w.tik == 2 * OLCU
    QTest.mouseClick(d, Qt.RightButton, pos=QPoint(int(d.x(OLCU)), 8))
    assert w.v["dongu"] is None
    w.desen_ekle(True)
    assert len(w.v["desenler"]) == 2 and w.desen()["nota"] and w.desen_no != 1
    QTest.mouseClick(d, Qt.LeftButton, pos=yer(4 * OLCU, 2))
    assert p[-1]["desen"] == w.desen_no
    w.desen_sil()
    assert len(w.v["parcalar"]) == 2 and w.desen_no == 1
    cek(w, "duzen")


def zaman(w):
    """Ölçü, bölme, susturma, içini kaydırma, ayrı desen, düzenler, işaretler, tempo, küçük harita, yerleşim."""
    d, p = w.duzen, w.v["parcalar"]
    yer = lambda t, iz: QPoint(int(d.x(t)) + 1, int(d.y(iz)) + d.satir // 2)  # noqa: E731
    w.olcu_yaz(w.desen(), (7, 8))
    assert w.desen()["uzun"] == 7 * PPQ // 2 and w.olcu(False) == (PPQ // 2, 336) and w.olcu(True) == (PPQ, OLCU) and w.olcu_d.text() == "7/8"
    w.uzunluk_yaz(3)
    w._uzunluk_menusu()
    m = w.uzun.menu().actions()
    assert [a.text() for a in m if a.text()] == ["1 ölçü", "2 ölçü", "3 ölçü", "4 ölçü", "8 ölçü", "16 ölçü", "Başka..."] and m[2].isChecked()
    m[1].trigger()
    assert w.uzun.text() == "2 ölçü"
    assert w.desen()["uzun"] == 672
    cek(w, "yedi_sekiz")
    w.olcu_yaz(w.v, (3, 4))
    assert w.olcu(True) == (PPQ, 288) == w.olcu(False) and w.desen()["uzun"] == 576 and "olcu" not in w.desen()
    w.git(288 + PPQ, True)
    assert w.konum_yazi.text() == "2:2:1"
    w.uzunluk_yaz(1)
    w.olcu_yaz(w.v, (4, 4))
    w.git(0, True)
    p[0].update(bas=0, uzun=2 * OLCU, ofset=0)
    w.klip_d["bicak"].click()
    QTest.mouseClick(d, Qt.LeftButton, pos=yer(OLCU, 0))
    p = w.v["parcalar"]
    assert (p[0]["uzun"], p[-1]["bas"], p[-1]["uzun"], p[-1]["ofset"]) == (OLCU, OLCU, OLCU, OLCU) and p[-1]["id"] != p[0]["id"]
    w.klip_d["sustur"].click()
    QTest.mouseClick(d, Qt.LeftButton, pos=yer(20, 0))
    assert p[0]["sessiz"]
    QTest.mouseClick(d, Qt.LeftButton, pos=yer(20, 0))
    assert not p[0]["sessiz"]
    w.klip_d["kaydir"].click()
    suruk(d, yer(20, 0), yer(20 + PPQ, 0), tus=Qt.AltModifier)
    assert p[0]["bas"] == 0 and p[0]["uzun"] == OLCU and 0 < p[0]["ofset"] < OLCU
    w.klip_d["ciz"].click()
    d.secim = [p[-1]]
    n = len(w.v["desenler"])
    w.parcalari_ayir()
    assert len(w.v["desenler"]) == n + 1 and p[-1]["desen"] == w.desen_no != p[0]["desen"]
    w.isaret_koy(OLCU, "Nakarat")
    w.tempo_koy(2 * OLCU, 0, 90)
    w.tempo_koy(4 * OLCU, 1, 150)
    m = QMenu()
    w._isaret_menusu(m)
    next(a.menu() for a in m.actions() if a.text() == "Git").actions()[0].trigger()
    assert w.tik == OLCU
    w.v["izler"][0]["renk"] = "#e2574c"
    w.degisti()
    cek(w, "zaman")
    k = json.dumps(w.v["parcalar"])
    w._duzen_isi(lambda: beste.duzen_ekle(w.v))
    assert w.v["parcalar"] == [] == w.v["isaretler"] and w.duzen_d.text() == "Düzen 2" and w.v["izler"][0]["renk"]
    w._duzen_menusu()
    w.duzen_d.menu().actions()[0].trigger()
    assert json.dumps(w.v["parcalar"]) == k and w.v["isaretler"] == [[OLCU, "Nakarat"]] and w.duzen_d.text() == "Düzen 1"
    beste.denetle(json.loads(json.dumps(w.v)))
    QTest.mouseClick(w.mini, Qt.LeftButton, pos=QPoint(w.mini.width() - 5, 8))
    w.git(0, True)
    # yerleşim: yer değişir, gizlenir, kaydedilir, yeni pencerede sürer
    w._isaret_menusu(m)
    for a in list(next(a.menu() for a in m.actions() if a.text() == "Tempo değişimini sil").actions()):
        a.trigger()
    assert w.v["tempolar"] == []
    w.e_ters.trigger()
    w.e_solda.trigger()
    QTest.qWait(30)
    assert w.duzen.mapTo(w, QPoint()).y() > w.sekme.mapTo(w, QPoint()).y() and w.panel.x() < w.bolen.x()
    cek(w, "yerlesim")
    w.e_genis.trigger()
    assert not w.panel.isVisible()
    w2 = muzik.Muzik()
    assert w2.yerlesim()[1:] == [True, True, True] == w.yerlesim()[1:]
    w2.kayitli = w2.gecmis[w2.sira]
    w2.close()
    w.yerles(muzik.ILK_YERLESIM)
    QTest.qWait(30)
    assert w.panel.isVisible() and w.duzen.mapTo(w, QPoint()).y() < w.sekme.mapTo(w, QPoint()).y()


def otomasyonlar(w):
    """Eğri çizme, biçim, düzende otomasyon parçası, denetçiler, sağ tık menüsü, MIDI, kayıtta düğme."""
    w.kip(False)
    k = w.kanal_no
    h = ["kanal", k, "duzey"]
    w.egri_ekle(h)
    g = w.egriler
    assert w.sekme.currentIndex() == 3 and len(w.egri()["nokta"]) == 2 and w.o_sec.currentText().endswith("Düzey")
    QTest.qWait(30)
    p = g._yer(2 * PPQ, 0.25).toPoint()
    QTest.mouseClick(g, Qt.LeftButton, pos=p)
    n = w.egri()["nokta"]
    assert len(n) == 3 and n[1][0] == 2 * PPQ and abs(n[1][1] - 0.25) < 0.02
    suruk(g, p, g._yer(PPQ, 0.9).toPoint())
    assert n[1][0] == PPQ and abs(n[1][1] - 0.9) < 0.02
    _, q = next(iter(g._halkalar()))
    suruk(g, q.toPoint(), q.toPoint() + QPoint(0, 40))
    assert n[0][2] != 0
    cek(w, "otomasyon")
    QTest.mouseClick(g, Qt.RightButton, pos=g._yer(PPQ, n[1][1]).toPoint())
    assert len(w.egri()["nokta"]) == 2
    w.egri_bicimle("Pompa", 1)
    assert len(w.egri()["nokta"]) >= 12
    w.egri_sil()
    assert w.egri() is None and not w.o_sec.isEnabled()
    # sağ tık menüsü
    o = w.k_kay["pan"]
    o.customContextMenuRequested.emit(QPoint(5, 5))
    assert [a.text() for a in w.ayar_menu.actions()][:2] == ["Açık desende otomasyon eğrisi", "Düzende otomasyon parçası"]
    w.ayar_menu.close()
    w.activateWindow()
    n0, d0, no = len(w.v["parcalar"]), len(w.v["desenler"]), w.desen_no
    w.oto_parcasi(["iz", 0, "duzey"])
    assert (len(w.v["parcalar"]), len(w.v["desenler"])) == (n0 + 1, d0 + 1) and w.egri()["hedef"] == ["iz", 0, "duzey"]
    w.egri_bicimle("Yükselen", 0)
    cek(w, "otomasyon_parcasi")
    w.desen_sil()
    w.desen_sec(no)
    # denetçiler
    for tur in ("lfo", "tepe", "zarf", "formul", "xy"):
        d = w.denetci_ekle(tur)
        w.bagla(d, ["iz", 1, "pan"])
        assert d["hedef"] and w.d_baglar.count() == 1 and w.d_liste.currentRow() == len(w.v["denetim"]) - 1
        if tur == "formul":
            w.d_metin.setText("v +")
            w.d_metin.textEdited.emit("v +")
            assert "okunamadı" in w.d_hata.text()
            w._formul_yaz("0.5")
        cek(w, "denetci_" + tur)
    QTest.mouseClick(w.d_xy, Qt.LeftButton, pos=QPoint(1, 0))
    assert w.denetci()["ayar"] == {"x": 0, "y": 100}, w.denetci()
    assert w.d_paneller["xy"].o["y"].deger() == 100
    w.baglari_kaldir(["iz", 1, "pan"])
    assert not any(d["hedef"] for d in w.v["denetim"])
    for _ in range(5):
        w.denetci_sil()
    assert not w.v["denetim"] and not w.d_govde.isVisible()
    # MIDI: düğme öğrenme, güçlü nota, pedal
    w.midi_ogren(h)
    w.midi.al(0xB0, 21, 127)
    assert w.v["midi"] == [[21, h]] and w.kanal()["duzey"] == 125 == w.k_kay["duzey"].deger()
    w.midi.al(0xB3, 21, 80)
    assert w.kanal()["duzey"] == 79
    w.midi.al(0x90, 60, 90)
    assert 60 in w.basili
    w.midi.al(0xB0, 64, 127)
    w.midi.al(0x80, 60, 0)
    assert 60 in w.basili, "pedal basılıyken nota sürer"
    w.midi.al(0xB0, 64, 0)
    assert 60 not in w.basili
    if sys.platform == "win32":  # Windows'un çağıracağı işlev, başka iş parçacığından
        w.midi.ac()
        threading.Thread(target=w.midi.islev, args=(0, 0x3C3, 0, 0x90 | 62 << 8 | 70 << 16, 0)).start()
        bekle(lambda: 62 in w.basili, 5)
        w.midi.al(0x90, 62, 0)
        assert 62 not in w.basili
    # kayıtta çevrilen düğme eğriye yazılır, çalarken uygulanır
    w.git(0, False)
    w.e_kayit.trigger()
    w.cal()
    for x in (20, 60, 100):
        t = w.motor.tik
        bekle(lambda t=t: w.motor.tik > t + 4, 5)
        w.midi.al(0xB0, 21, x)
    assert w.egri()["hedef"] == h and len(w.egri()["nokta"]) >= 4
    bekle(lambda: tuple(h) in w.motor.oto, 5)
    w.dur()
    w.e_kayit.trigger()
    w.egri_sil()
    w.baglari_kaldir(h)
    assert w.v["midi"] == []
    w._kanal_yaz("duzey", 78)
    # şarkı çalarken: düzene otomasyon parçası konur, önceki yer eski değerinde kalır, ikinci hareket aynı parçaya yazılır
    w.adim()
    n, dn = len(w.v["parcalar"]), len(w.v["desenler"])
    w.git(2 * PPQ, True)
    w.cal()
    w.e_kayit.trigger()
    assert w.sarki and w.kayitta and w.caliyor
    for x in (30, 90, 40):
        t = w.motor.tik
        bekle(lambda t=t: w.motor.tik > t + 4, 5)
        w._kanal_yaz("duzey", x)
    bekle(lambda: tuple(h) in w.motor.oto, 5)
    w.dur()
    w.e_kayit.trigger()
    p = w.v["parcalar"][-1]
    d = beste.bul(w.v["desenler"], p["desen"])
    e = d["oto"][0]
    assert (len(w.v["parcalar"]), len(w.v["desenler"])) == (n + 1, dn + 1) and e["hedef"] == h and not any(z["iz"] == p["iz"] for z in w.v["parcalar"][:-1])
    assert otomasyon.egri(e["nokta"], PPQ) == 78 / 125 and otomasyon.egri(e["nokta"], d["uzun"]) == 40 / 125 and len(e["nokta"]) == 5
    beste.denetle(json.loads(json.dumps(w.v)))
    w.gecmise_git(-1)
    while len(w.v["parcalar"]) > n:
        w.gecmise_git(-1)
    w._kanal_yaz("duzey", 78)
    w.kip(False)


def mikser(w):
    w.sekme.setCurrentIndex(2)
    QTest.qWait(50)
    w.iz_sec(1)
    m = w.mikser
    k = m._parcalar(1)["kol"]
    suruk(m, QPoint(k.center().x(), k.center().y()), QPoint(k.center().x(), k.center().y() + 30))
    assert w.v["mikser"][1]["duzey"] < 80
    QTest.mouseClick(m, Qt.LeftButton, pos=m._parcalar(2)["solo"].center())
    assert w.v["mikser"][2]["solo"]
    w.gecmise_git(-1)
    w.iz_sec(5)
    turler = [t for t in muzik.sesefekt.EFEKTLER if t not in ("eklenti", "modul")]  # ikisinin kendi testi var
    for tur in turler:  # her efektin paneli açılır
        w.efekt_ekle(tur)
    e = w.v["mikser"][5]["efekt"]
    assert len(e) == len(turler) and w.e_liste.count() == len(e)
    for _ in range(9):
        w.efekt_ekle("bit")
    assert len(e) == beste.EN_COK_EFEKT and not w.e_ekle_d.isEnabled()
    w.efekt_tasi(-1)
    assert e[-2]["id"] == w.efekt_no
    w.efekt_sil()
    assert len(e) == beste.EN_COK_EFEKT - 1
    w.e_liste.setCurrentRow(2)
    for tur, ad, kutu, tam in (("oda", "sure", 2.5, 25), ("fazer", "hiz", 1.23, 123)):  # ekranda saniye ve Hz, dosyada tam sayı
        o, gelen = muzik.AyarPaneli(tur, muzik.sesefekt.EFEKTLER[tur].AYARLAR).o[ad], []
        o.degisti.connect(gelen.append)
        o.kutu.setValue(kutu)
        assert gelen == [tam] and o.deger() == tam and abs(o.kutu.value() - kutu) < 1e-6
    w.e_paneller["komp"].o["esik"]._yeni(-33)
    assert e[2]["ayar"]["esik"] == -33 and w.e_yan_satir.isVisible()
    w.e_yan.setCurrentIndex(w.e_yan.findData(1))
    w._yan_yaz(0)
    assert e[2]["yan"] == 1
    w.gonder_ekle(7)
    w.iz_sec(7)
    w.gonder_ekle(5)  # halka olurdu
    assert w.v["mikser"][5]["gonder"] == [[7, 50]] and w.v["mikser"][7]["gonder"] == [] and "halka" in w.bildirim.yazi.text()
    cek(w, "mikser")


def efekt_yani(w, d):
    """Sürüklenen eğriler, iz ayarları, yuva karışımı, zincirler, kayıtlı oda."""
    w.sekme.setCurrentIndex(2)
    w.iz_sec(9)
    m = w.v["mikser"][9]
    w.efekt_ekle("eko")
    QTest.qWait(30)
    a, o = w.efekt()["ayar"], w.e_egri
    p = o.yeri(2).toPoint()
    suruk(o, p, QPoint(p.x() + 30, p.y() - 40))
    assert a["b2"] > 6 and a["b2f"] > 1500 and o.sec == 2
    panel = w.e_paneller["eko"]
    assert panel.o["b2"].isVisible() and panel.o["b2"].deger() == a["b2"] and not panel.o["b1"].isVisible() and panel.o["alt"].isVisible()
    w.gecmise_git(-1)
    m = w.v["mikser"][9]
    assert w.efekt()["ayar"]["b2"] == 0
    o.tayf_yaz(np.full(80, -30.0))
    assert o.tayf.max() == -30
    for _ in range(40):
        o.tayf_yaz(None)
    assert o.tayf is None, "çalma durunca tayf söner"
    w.efekt_ekle("cizgi")
    QTest.qWait(30)
    o = w.e_bozma
    suruk(o, o.yeri(1, 80).toPoint(), o.yeri(10, 80).toPoint())
    assert o.isVisible() and all(abs(w.efekt()["ayar"][f"n{i}"] - 80) < 3 for i in range(1, 11))
    assert "n1" not in w.e_paneller["cizgi"].o and not w.e_kar.isVisible()
    w.efekt_ekle("sinir")
    w.e_kar.degisti.emit(35)
    w.m_gen.degisti.emit(150)
    QTest.mouseClick(w.m_faz, Qt.LeftButton, pos=QPoint(8, w.m_faz.height() // 2))
    assert w.e_kar.isVisible() and w.efekt()["kar"] == 35 and m["gen"] == 150 and m["faz"] and not m["degis"]
    # kayıtlı oda, zincirle birlikte saklanır
    w.efekt_ekle("kayitoda")
    w.ornekler["Kilise"] = np.linspace(0.5, 0, 3000, dtype=np.float32)[None].repeat(2, 0)
    w.oda_sesi("Kilise")
    assert w.e_dosya_satir.isVisible() and w.e_dosya.text() == "Kilise"
    w.zincir_sakla("Benim/zincirim")
    y, = w.sakli_zincirler()
    assert y.stem == "Benim zincirim"
    w._zincir_menusu(w.e_zincirler)
    assert [x.text() for x in w.e_zincirler.actions()] == ["Benim zincirim"]
    w.iz_sec(10)
    w.ornekler["Kilise"] = w.ornekler["Kilise"] * 0.5  # bu adda başka kayıt varsa ayrı adla gelir
    w.zincir_ac(y)
    l = w.v["mikser"][10]["efekt"]
    assert [e["tur"] for e in l] == ["eko", "cizgi", "sinir", "kayitoda"] and l[2]["kar"] == 35 and l[3]["ayar"]["ses"] == "Kilise 2" and len({e["id"] for e in l + m["efekt"]}) == 8
    y.write_bytes(b"bozuk")
    uyari, eski = [], QMessageBox.warning
    QMessageBox.warning = lambda *a: uyari.append(a[-1])
    try:
        w.zincir_ac(y)
    finally:
        QMessageBox.warning = eski
    assert "bozuk" in uyari[0] and len(l) == 4
    # hazır zincir: ana çıkıştaki sınırlayıcı tek ve sonda kalır
    w.iz_sec(0)
    w.zincir_ekle(muzik.sesefekt.ZINCIRLER["Ana çıkış"], "Ana çıkış")
    assert [e["tur"] for e in w.v["mikser"][0]["efekt"]] == ["eko", "cokbant", "parlat", "sinir"]
    cek(w, "efekt")


def calma(w):
    w.kip(False)
    w.sekme.setCurrentIndex(0)
    w.dur()
    QTest.keyClick(w, Qt.Key_Space)
    assert w.caliyor
    bekle(lambda: w.tik > 0 and w.raf.vuran, 10)  # ışıklar sönüp yanar, belli bir ana bakılmaz
    kare = w.raf.resim
    QTest.qWait(300)
    assert kare is not None and kare is w.raf.resim, "çalarken yalnız çizgi ve ışıklar yeniden çizilir"
    w.kanal_sec(6)
    w.e_kayit.trigger()
    n = len(w.piyano.notalar())
    QTest.keyPress(w, Qt.Key_C)
    QTest.qWait(200)
    assert w.basili
    QTest.keyRelease(w, Qt.Key_C)
    yeni = w.piyano.notalar()
    assert len(yeni) == n + 1 and yeni[-1][2] == 64 and yeni[-1][1] > 0 and yeni[-1][0] % w.izgara(w.piyano) == 0
    w.e_kayit.trigger()
    w.cal()
    assert not w.caliyor
    t = w.tik
    QTest.qWait(150)
    assert w.tik == t
    w.kip(True)
    w.git(3 * OLCU - 20, True)
    w.cal()
    bekle(lambda: not w.caliyor, 5)
    assert w.tik == 0, "şarkı bitince başa döner"
    for tur in ("Kick", "Bağlama", "Elektrikli piyano", "Kilise orgu", "Süper testere", "Piyano"):  # her çalgının paneli
        w.calgi_degistir(tur)
    assert w.kanal()["tur"] == "piyano" and w.kanal()["ad"] == "Piyano"


def klipler(w, d):
    """Ses klipleri: bırakma, bölme, panel, dalga düzenleyici, dilimleme, sese çevirme, mikrofon, Sesler sekmesi."""
    w.belge(beste.ornek(), {}, "klipler")
    dongu = motor.dok(beste.ornek(), {}, False, 1)[:, :int(4 * 60 / 104 * ses.HIZ)]
    x = np.concatenate([dongu] * 2, 1)
    ses.wav_yaz(d / "döngü.wav", x)
    s = w.duzen
    w.bolen.setSizes([420, 200])  # küçük ekranda da dördüncü iz görünsün
    QTest.qWait(50)
    s.yatay.setValue(0)
    s.dikey.setValue(0)
    yer = QPoint(int(s.x(OLCU)) + 4, int(s.y(3)) + 9)
    assert s.alan().contains(yer) and s.mapFrom(w, s.mapTo(w, yer)) == yer, (yer, s.size(), w.size(), w.bolen.sizes())
    yer = s.mapTo(w, yer)
    m = QMimeData()
    m.setUrls([QUrl.fromLocalFile(str(d / "döngü.wav"))] * 2)
    w.dropEvent(QDropEvent(yer, Qt.CopyAction, m, Qt.LeftButton, Qt.NoModifier))
    assert len(w.ornekler) == 2 and all("klip" in q for q in w.v["parcalar"][-2:]), (list(w.ornekler), len(w.v["kanallar"]), w.v["parcalar"][-2:], w.bildirim.isVisible())
    a, b = w.v["parcalar"][-2:]
    assert (a["bas"], a["iz"], a["uzun"], a["klip"]["ses"]) == (OLCU, 3, 2 * OLCU, "döngü") and b["bas"] == 3 * OLCU and b["klip"]["ses"] == "döngü 2"
    assert w.sarki and w.panel.currentIndex() == 2 and a["klip"]["tempo"] == 104, "kaydın temposu kendiliğinden bulunur"
    s.sil([b])
    w.klip_sec(a)
    # böl, içini kaydır, geri al
    s.arac = "bicak"
    QTest.mouseClick(s, Qt.LeftButton, pos=QPoint(int(s.x(2 * OLCU)), int(s.y(3)) + 20))
    b = w.v["parcalar"][-1]
    assert (a["uzun"], b["bas"]) == (OLCU, 2 * OLCU) and abs(b["klip"]["bas"] - 240 / 104) < 0.02
    s.arac = "kaydir"
    suruk(s, QPoint(int(s.x(2 * OLCU)) + 20, int(s.y(3)) + 20), QPoint(int(s.x(2 * OLCU)) + 80, int(s.y(3)) + 20))
    assert 0 <= b["klip"]["bas"] < 240 / 104 - 0.1
    s.arac = "ciz"
    w.gecmise_git(-1)
    w.gecmise_git(-1)
    a = w.v["parcalar"][-1]
    assert a["uzun"] == 2 * OLCU
    # panel; seçili birkaç klip birlikte değişir
    w.klip_sec(a)
    w.c_kay["hiz"]._yeni(200)
    assert a["uzun"] == OLCU and w.c_kay["hiz"].kutu.value() == 200
    w.c_kay["hiz"]._yeni(100)
    w.c_isaret["uy"].click()
    w.c_isaret["ters"].click()
    assert a["klip"]["uy"] == a["klip"]["ters"] == 1 and a["uzun"] == 2 * OLCU
    w.c_isaret["ters"].click()
    cek(w, "klip")
    s.secim = [a]
    s.setFocus()
    s.pano_koy(s.pano_al(), 6 * OLCU)
    k = w.v["parcalar"][-1]
    assert k["klip"] == a["klip"] and k["klip"] is not a["klip"]
    s.sil([k])
    # dalga düzenleyici: aslı durur
    p = muzikses.DalgaPenceresi(w, "döngü", w.ornekler["döngü"], a)
    p.alan.secim = 0, ses.HIZ
    p.kes()
    p.yapistir()
    assert np.array_equal(p.x, w.ornekler["döngü"]) and p.yer == 2
    p.git(-1)
    p.islem(muzikses.klip.duzeyle)
    p.dilim.setChecked(True)
    assert len(p.alan.isaretler) > 6
    cek(p, "dalga")
    w._dalga_uygula(p)
    assert a["klip"]["ses"] == "döngü 3" and w.ornekler["döngü"].shape[1] == x.shape[1] and a["uzun"] < 2 * OLCU
    n = len(w.v["parcalar"])
    w.klibi_dilimle(a, None, p.alan.isaretler)
    assert len(w.v["parcalar"]) > n + 5
    w.gecmise_git(-1)
    w.dilimleri_dagit(None, "döngü", muzikses.klip.vuruslar(x))
    assert w.desen()["ad"] == "döngü" and w.desen()["uzun"] == 2 * OLCU and len(w.desen()["nota"]) == 16
    w.gecmise_git(-1)
    # sese çevirme: asılları susar
    w.duzen.secim = [q for q in w.v["parcalar"] if q["iz"] == 0][:2]
    w.parcalari_dok()
    bekle(lambda: "Sese çevrilen" in w.ornekler, 20)
    y = w.v["parcalar"][-1]
    assert y["klip"]["ses"] == "Sese çevrilen" and (y["bas"], y["klip"]["bas"]) == (0, 0) and sum(bool(q.get("sessiz")) for q in w.v["parcalar"]) == 2

    # mikrofon: şarkının başladığı ana göre yerine oturur
    class Sahte:
        hiz, gelen = 22050, 0

        def __init__(self, ad, veri):
            def ver():
                veri(np.full((2, 441), 0.2, np.float32))
                Sahte.gelen += 441
            self.t = QTimer(w, interval=20, timeout=ver)
            self.t.start()

        def kapat(self):
            self.t.stop()

        @staticmethod
        def adlar():
            return ["Deneme mikrofonu"]
    w.mikrofon = Sahte
    w.sekme.setCurrentIndex(5)
    assert w.m_aygit.findData("Deneme mikrofonu") == 1 and w.s_liste.count() == len(w.ornekler)
    w.git(float(OLCU), True)
    w.m_kaydet.click()
    assert w.m_kaydet.isChecked() and w.caliyor
    bekle(lambda: Sahte.gelen >= Sahte.hiz, 20)  # yoğun makinede zamanlayıcı geç çalışır: süre değil, bir saniyelik ses beklenir
    w.m_kaydet.click()
    y = w.v["parcalar"][-1]
    assert not w.caliyor and not w.m_kaydet.isChecked()
    assert y["klip"]["ses"] == "Kayıt" and y["bas"] == OLCU, y
    assert w.ornekler["Kayıt"].shape[1] > ses.HIZ // 2, w.ornekler["Kayıt"].shape
    w.s_liste.setCurrentRow(0)
    n = len(w.v["kanallar"])
    w._kayit_isi("kanal")
    assert len(w.v["kanallar"]) == n + 1
    kayit_isleri(w)
    w._klasor_ac(str(d))
    bekle(lambda: w.s_model.rowCount(w.s_agac.rootIndex()) > 0, 5)
    cek(w, "sesler")
    beste.kaydet(w.v, w.ornekler, d / "klipli.tmz")
    w.kayitli = w.gecmis[w.sira]
    w.proje_yukle(d / "klipli.tmz")
    assert w.klip_no is None and {q["klip"]["ses"] for q in w.v["parcalar"] if "klip" in q} <= set(w.ornekler)
    w.sekme.setCurrentIndex(0)


def kitler(w, d):
    """Ped ekranı, saklanan sesler, seslerde arama, SoundFont alma, kayıtlardan çalgı kurma."""
    w.yeni()
    w.kanal_ekle("Stüdyo kiti")
    k, p = w.kanal(), w.k_paneller["kit"]
    alan, basilan, bas = p.alan, [], w.motor.bas
    w.motor.bas = lambda *a: basilan.append(a[1:3])
    try:
        r = alan.yer(5).toRect()
        QTest.mouseClick(alan, Qt.LeftButton, pos=r.topLeft() + QPoint(5, 5))
        QTest.mouseClick(alan, Qt.LeftButton, pos=r.bottomLeft() + QPoint(5, -5))
        assert [x[0] for x in basilan] == [65, 65] and basilan[1][1] > basilan[0][1] + 40, basilan
    finally:
        del w.motor.bas
    assert alan.sec == 5 and "Açık zil" in p.ses.text() and p.grup.currentIndex() == 1
    p.ses_sec("Darbuka tek")
    assert k["ayar"]["pedler"][5]["ad"] == "Darbuka tek" and k["ayar"]["pedler"][5]["tur"] == "davul"
    ses.wav_yaz(d / "vur.wav", np.ones((2, 3000), np.float32) * 0.3)
    p.dosya_koy(15, d / "vur.wav")
    assert k["ayar"]["pedler"][15]["ayar"]["ses"] == "vur"
    w.gecmise_git(-1)
    assert not w.kanal()["ayar"]["pedler"][15]["tur"]
    w.gecmise_git(1)
    w.sesi_sakla(w.kanal(), "Benim: kitim", "Deneme")
    s = w.sakli_sesler()
    assert [(x["ad"], x["etiket"], x["tur"]) for x in s] == [("Benim  kitim", "Deneme", "kit")], s
    w.kayitli = w.gecmis[w.sira]
    w.yeni()
    w.ornekler = {"vur": np.zeros((2, 10), np.float32)}  # aynı adda başka kayıt varsa karışmasın
    w.kanal_ekle(s[0]["yol"])
    ad = w.kanal()["ayar"]["pedler"][15]["ayar"]["ses"]
    assert ad != "vur" and w.ornekler[ad].shape[1] == 3000
    a = muzikkit.SesPenceresi(w)
    a.ara.setText("deneme KİT")
    assert a.liste.count() == 1
    a.liste.setCurrentRow(0)
    assert a.tamam.isEnabled() and a.sil.isVisibleTo(a)
    a.ara.setText("bağlama")
    assert {a.liste.item(i).data(Qt.UserRole) for i in range(a.liste.count())} == {"Bağlama", "Şelpe bağlama"}
    a.reject()
    assert not any("Kit" == x[1] or x[1] == "Deneme" for x in muzikkit.SesPenceresi(w, False).satirlar)
    cek(w, "kit")

    test_ses.sf2_yaz(d / "a.sf2")

    def sec():
        q = QApplication.activeModalWidget()
        q.liste.setCurrentRow(1)
        q._sec()
    QTimer.singleShot(200, sec)
    w.ses_ekle(d / "a.sf2")
    assert w.kanal()["tur"] == "kayit" and w.kanal()["ad"] == "Pes" and len(w.kanal()["ayar"]["bolge"]) == 3
    for n in ("C3", "C4"):
        ses.wav_yaz(d / f"Arp_{n}.wav", np.ones((2, 3000), np.float32) * 0.3)
    w.calgi_kur([d / "Arp_C3.wav", d / "Arp_C4.wav"])
    assert w.kanal()["ad"] == "Arp" and [b[4] for b in w.kanal()["ayar"]["bolge"]] == [48, 60]
    w.kanal_kopyala(w.kanal())
    w.sekme.setCurrentIndex(1)
    QTest.qWait(50)
    w.kayitli = w.gecmis[w.sira]


def derin_ses(w):
    """Derin çalgıların resimleri: sürükleyince ayar değişir; "Kendi sesim" kayıt seçtirir."""
    w.yeni()
    w.show()
    o = w.k_derin
    for ad, ayar in (("Gezen zemin", "t1yer"), ("Uzak koro", "cubuk"), ("Koro bulutu", "yer")):
        w.calgi_degistir(ad)
        QTest.qWait(50)
        assert o.isVisible() and not o.grab().isNull()
        eski = w.kanal()["ayar"].get(ayar)
        QTest.mousePress(o, Qt.LeftButton, pos=QPoint(o.width() // 2, 30))
        QTest.mouseRelease(o, Qt.LeftButton, pos=QPoint(o.width() // 2, 30))
        yeni = w.kanal()["ayar"][ayar]
        assert yeni != eski and (ayar == "cubuk" or w.k_paneller[w.kanal()["tur"]].o[ayar].deger() == yeni), ad
    assert len(w.kanal()["ayar"]) and not w.k_kaynak_satir.isVisible()
    w.ornekler["la"] = calgi_sesi = np.stack([np.sin(2 * np.pi * 440 * np.arange(2 * ses.HIZ) / ses.HIZ).astype(np.float32) * 0.5] * 2)
    w._calgi_yaz("kay", "Kendi sesim")
    assert w.k_kaynak_satir.isVisible()
    w.kaynak_sec("la")
    assert w.kanal()["ayar"]["ses"] == "la" and w.kanal()["ayar"]["temel"] == 69 and w.k_kaynak.text().strip() == "la" and o.x is calgi_sesi
    w.calgi_degistir("Buzlu piyano")
    assert not o.grab().isNull() and w.k_paneller["fm4"].o["o4"].isEnabled()
    w.calgi_degistir("Keman")
    assert not o.isVisible()
    w.kayitli = w.gecmis[w.sira]


def eklentiler(w, d):
    """VST3: arama, menüler, panel, denetim bağlama, pencerede değişen ayarın projeye yazılması."""
    import base64

    import vst
    betik = str(Path(__file__).with_name("sahte_eklenti.py"))
    vst._komut = lambda *a: [sys.executable, betik, *a]
    vst.klasorler = lambda ek=(): [Path(x) for x in ek]
    w.yeni()
    w.motor.kapat()
    w.motor.ayri = False  # sahte eklentiyi bu işlem başlatsın
    w._sesi_ac()
    k = d / "vst"
    k.mkdir()
    for ad in ("calgi", "gecikmeli", "bozuk"):
        (k / f"{ad}.vst3").write_bytes(b"x")
    w.eklenti_ek = [str(k)]
    w.eklentileri_tara()
    bekle(lambda: len(w.eklentiler) == 3, 60)
    assert (w.VERI / "eklentiler.json").is_file()
    m = QMenu()
    w._eklenti_menusu(m, True, lambda yol, ad: w.kanal_ekle((yol, ad)))
    assert [a.text() for a in m.actions()][0] == "Bir" and any("Açılamayanlar (1)" in a.text() for a in m.actions())
    m.actions()[0].trigger()
    c = w.kanal()
    p = w.k_paneller["eklenti"]
    assert c["tur"] == "eklenti" and c["ad"] == "Bir" and p.isVisible() and not w.k_paneller["sentez"].isVisible() if "sentez" in w.k_paneller else True
    bekle(lambda: p.ac.isEnabled(), 30)
    p.bagla("ton", 0.2)
    assert c["ayar"]["bag"][0] == "ton" and c["ayar"]["p1"] == 200 and p.o["p1"].deger() == 200
    p.o["p1"]._yeni(700)
    assert c["ayar"]["p1"] == 700 and muzik.otomasyon.aralik(w.v, ["kanal", c["id"], "p1"]) == ("Ton", 0, 1000) and not muzik.otomasyon.aralik(w.v, ["kanal", c["id"], "p2"])
    p.ac.click()
    bekle(lambda: "kapat" in p.ac.text(), 10)
    p.ac.click()
    bekle(lambda: c["ayar"]["durum"], 10)
    assert base64.b64decode(w.kanal()["ayar"]["durum"]) == b"0.250"
    p.coz("p1")
    assert not p.o and p.ekle.isEnabled()
    w.iz_sec(1)
    w.sekme.setCurrentIndex(2)
    w.eklenti_efekti(str(k / "gecikmeli.vst3"), "Bir")
    p = w.e_paneller["eklenti"]
    bekle(lambda: p.ac.isEnabled(), 30)
    assert w.e_liste.item(w.e_liste.count() - 1).text() == "Bir" and w.e_ad.text() == "Bir" and not w.grab().isNull()
    w.motor.kapat()
    w.motor.ayri = True
    w._sesi_ac()
    w.kayitli = w.gecmis[w.sira]


def kayit_isleri(w):
    """Kaydı adlandırma ve silme; geri alınca ikisi de döner."""
    x = w.ornekler["Kayıt"]
    eski, muzikses.Sor.metin = muzikses.Sor.metin, lambda *a: ("Şan", True)
    w.kayit_adlandir("Kayıt")
    muzikses.Sor.metin = eski
    assert w.ornekler["Şan"] is x and "Kayıt" not in w.ornekler and w.v["parcalar"][-1]["klip"]["ses"] == "Şan"
    w.gecmise_git(-1)
    assert w.ornekler["Kayıt"] is x and "Şan" not in w.ornekler and w.v["parcalar"][-1]["klip"]["ses"] == "Kayıt"
    n = len(w.ornekler)
    w.kayit_sil("Kayıt")
    assert len(w.ornekler) == n, "kullanılan kayıt silinmez"
    del w.v["parcalar"][-1]
    w.degisti()
    w.kayit_sil("Kayıt")
    assert "Kayıt" not in w.ornekler and w.s_liste.count() == len(w.ornekler) and w.ornek_koy("Kayıt", x + 0) == "Kayıt 2"
    w.kayit_sil("Kayıt 2")
    w.gecmise_git(-1)
    assert w.ornekler["Kayıt"] is x and w.s_liste.count() == len(w.ornekler)


def sahneler(w):
    """Sahne sekmesi: doldurma, kutuya ve başlığa tıklama, tuş atama, taşıma, çalınanı düzene yazma."""
    w.kayitli = w.gecmis[w.sira]
    w.ornek_ac()
    w.sekme.setCurrentIndex(7)
    g = w.sahneler
    w.sahneyi_doldur()
    assert len(w.v["sahne"]["hucre"]) == 7 and w.v["sahne"]["satirlar"]["0"] == w.v["izler"][0]["ad"] and g.yer(QPoint(100, 50)) == (0, -1)
    eski, muziksahne.Sor.metin = muziksahne.Sor.metin, lambda *a: ("Davullar", True)
    w.sahne_adlandir(0, True)
    muziksahne.Sor.metin = eski
    assert w.v["sahne"]["satirlar"]["0"] == "Davullar"
    QTest.qWait(150)

    def tikla(i, j):
        QTest.mouseClick(g, Qt.LeftButton, pos=g.kutu(i, j).center().toPoint() if i >= 0 else QPoint(int(g.kutu(0, j).center().x()), 15))
    tikla(0, 0)
    assert w.sahnede and w.caliyor and w.kip_d.text() == "Sahne"
    bekle(lambda: 0 in w.motor.sahne and w.tik > 30, 8)
    tikla(-1, 1)
    bekle(lambda: len(w.motor.siradaki) == 4 or len(w.motor.sahne) == 4, 8)
    bekle(lambda: {j for j, _ in w.motor.sahne.values()} == {1} and len(w.motor.sahne) == 4, 15)
    QTest.qWait(400)
    cek(w, "14-sahne")
    w.e_kayit.trigger()  # oynatılan düğme de düzene yazılır
    assert w.sahnede and w.caliyor
    k = w.kanal_no
    w._kanal_yaz("duzey", 25)
    w.e_kayit.trigger()
    tikla(0, 1)  # çalana tıklanınca durur
    bekle(lambda: 0 not in w.motor.sahne, 15)
    n = len(w.v.get("duzenler", ())) or 1
    w.sahneyi_yaz()
    assert not w.sahnede and not w.caliyor and len(w.v["duzenler"]) == n + 1 and {p["iz"] for p in w.v["parcalar"]} == {0, 1, 2, 3, 4}
    e = next(d for d in w.v["desenler"] if d["ad"] == "Canlı otomasyon")["oto"][0]
    assert e["hedef"] == ["kanal", k, "duzey"] and e["nokta"][0][1] > 0.3 and e["nokta"][-1][1] == 0.2
    beste.denetle(json.loads(json.dumps(w.v)))
    w.gecmise_git(-1)
    assert len(w.v.get("duzenler", ())) in (0, n)
    # tuş atama
    w.kutuya_tus(1, 0)
    assert w._sahne_notasi(62) and sahne.bul(w.v, 1, 0)["nota"] == 62 and not w._sahne_notasi(63)
    w._midi_nota(62, 100)
    assert w.sahnede and 62 not in w.basili
    bekle(lambda: 1 in w.motor.sahne, 8)
    w.kip(True)
    assert not w.sahnede and w.sarki and not w.caliyor
    # menü, taşıma
    m = QMenu()
    w._kutu_menusu(m, 1, 0)
    assert {"Deseni değiştir", "Bitince", "Tuş ata...", "Kutuyu boşalt"} <= {a.text() for a in m.actions()}
    sahne.tasi(w.v, (1, 0), (6, 6))
    w.degisti()
    w.desen_sec(sahne.bul(w.v, 6, 6)["desen"])
    w.desen_sil()
    assert not sahne.bul(w.v, 6, 6)
    w.gecmise_git(-1)
    assert sahne.bul(w.v, 6, 6)
    w.kayitli = w.gecmis[w.sira]


def yardimcilar(w):
    """Şablonlar, düzen önerisi, notlar, geçmiş listesi, kısayollar, ses ayarları."""
    def temiz():
        w.kayitli = w.gecmis[w.sira]
    m = QMenu()
    for ad in oneri.SABLONLAR:
        temiz()
        w.sablon_ac(ad)
        assert w.v["tempo"] == oneri.SABLONLAR[ad][0] and w.proje is None
    w.sablon_sakla("Benimki")
    w._sablon_menusu(m)
    assert {*oneri.SABLONLAR, "Benimki"} <= {e.text() for e in m.actions()}
    n = len(w.v["kanallar"])
    temiz()
    w.yeni()
    w.sablon_ac(w.sakli_sablonlar()[0])
    assert len(w.v["kanallar"]) == n and w.proje is None, "şablon yeni proje açar; kaydedince şablonun üstüne yazılmaz"
    QTimer.singleShot(200, lambda: next(b for b in QApplication.activeModalWidget().buttons() if b.text() == "Sil").click())
    w.sablon_sil(w.sakli_sablonlar()[0])
    assert not w.sakli_sablonlar()
    # boş projede öneri bir şey bozmaz
    temiz()
    w.yeni()
    once = json.dumps(w.v)
    w.duzen_oner("Şarkı")
    assert json.dumps(w.v) == once
    temiz()
    w.ornek_ac()
    w.duzen_oner("Şarkı")
    w._duzen_menusu()
    assert len(w.v["duzenler"]) == 2 and w.sarki and [x[1] for x in w.v["isaretler"]][:3] == ["Giriş", "Kıta", "Nakarat"]
    cek(w, "14-duzen")
    # geçmiş
    w.v["tempo"] += 5
    w.degisti()
    w.adim()
    w.gecmis_ac()
    p = w.p_gecmis
    assert [p.liste.item(i).text() for i in range(p.liste.count())] == ["Açılış", "Düzen eklendi: Şarkı", "Tempo"]
    w.notlar_ac()
    w.p_not.yazi.setPlainText("Nakarat iki kez")
    p.liste.setCurrentRow(0)
    p._git()
    assert w.sira == 0 and p.liste.count() == 4 and p.liste.item(3).text() == "Proje notları" and w.p_not.yazi.toPlainText() == "", "yazılmayı bekleyen not da adım olur"
    p.liste.setCurrentRow(3)
    p._git()
    assert w.p_not.yazi.toPlainText() == w.v["not"] == "Nakarat iki kez"
    w.p_not.close()
    p.close()
    # kısayollar
    k = kisayol.Kisayollar(w)
    geri, ornek = w.komutlar["Düzen/Geri al"], w.komutlar["Dosya/Örnek şarkıyı aç"]
    k.sec("Dosya/Örnek şarkıyı aç")
    k._yaz("Ctrl+Z")
    assert ornek.shortcut().toString() == "Ctrl+Z" and geri.shortcut().isEmpty() and "Geri al" in k.durum.text()
    k._yaz("Z")
    assert ornek.shortcut().toString() == "Ctrl+Z", "nota çalan tuş kısayol olmaz"
    assert w._ayar("muzik/kisayollar") == {"Dosya/Örnek şarkıyı aç": "Ctrl+Z", "Düzen/Geri al": ""}
    k.ara.setText("geçmiş")
    assert sum(not k.agac.topLevelItem(i).isHidden() for i in range(k.agac.topLevelItemCount())) == 1
    k._sifirla()
    assert geri.shortcut().toString() == "Ctrl+Z" and ornek.shortcut().isEmpty() and not w._ayar("muzik/kisayollar")
    # ses ayarları
    s = muzikyardim.SesAyarlari(w)
    s.tampon.setCurrentIndex(s.tampon.findData("Güvenli"))
    s.tampon.activated.emit(s.tampon.currentIndex())
    assert w.ses_ayari() == {"aygit": "", "tampon": "Güvenli"}
    w.ses_ayari({"aygit": "", "tampon": motor.TAMPON})
    temiz()


def moduller(w):
    """Kutular: ekleme, kablo çekme, seçilenin paneli, makro, kanal kutusu, saklama, geri alma."""
    w.yeni()
    w.sekme.setCurrentIndex(2)
    w.iz_sec(5)
    w.modul_ekle(None)
    k = w.kutular
    g = w.modul()["ayar"]["graf"]
    assert w.mikser_yigin.currentIndex() == 1 and k.isVisible() and w.efekt() is w.modul() and w.e_paneller["modul"].isVisible()
    a, b = g["kutu"][:2]
    w.kutu_ekle("suzgec")
    s = g["kutu"][-1]
    assert [c[:2] for c in g["bag"]] == [[a["id"], s["id"]], [s["id"], b["id"]]] and w.efekt() is s and w.e_paneller["suzgec"].isVisible() and w.e_cik.isVisible()
    w.e_paneller["suzgec"].o["kesim"]._yeni(33)
    w.e_cik._yeni(70)
    assert s["ayar"]["kesim"] == 33 and s["cik"] == 70 and w.e_ad.text() == "Süzgeç"
    # girişten çıkışa kuru yol: kablo fareyle çekilir
    suruk(k, k.uc(a, "cik").toPoint(), k.uc(b, "gir").toPoint())
    assert [a["id"], b["id"], 100, False] in g["bag"]
    suruk(k, k.uc(s, "cik").toPoint(), k.uc(s, "gir").toPoint())
    suruk(k, k.uc(a, "cik").toPoint(), k.uc(b, "gir").toPoint())
    assert len(g["bag"]) == 3, "aynı kablo iki kez çekilmez"
    # kutuyu taşı, kapat, geri al
    y = s["x"], s["y"]
    p = k.kare(s).center().toPoint()
    suruk(k, p, p + QPoint(40, 60))
    assert (s["x"], s["y"]) == (round((y[0] + 40) / 10) * 10, round((y[1] + 60) / 10) * 10)
    QTest.mouseClick(k, Qt.LeftButton, pos=k._dugme(k.kare(s)).center().toPoint())
    assert not s["acik"]
    w.gecmise_git(-1)
    g = w.modul()["ayar"]["graf"]
    a, b, s = g["kutu"]
    assert s["acik"] and w.mikser_yigin.currentIndex() == 1, "geri alınca kutular açık kalır"
    # kablo seçilir, düzeyi değişir, arasına efekt girer
    kablo = next(x for x in k.kablolar() if x[0][1:3] == (a["id"], b["id"]))
    QTest.mouseClick(k, Qt.LeftButton, pos=kablo[1].pointAtPercent(0.5).toPoint())
    assert w.kablo_no == kablo[0] and w.e_kutu.isVisible() and w.e_ad.text() == "Kablo"
    w.kutu_ekle("vokoder")
    x = g["kutu"][-1]
    assert not any(c[:2] == [a["id"], b["id"]] for c in g["bag"]) and not w.e_yan_satir.isVisible()
    suruk(k, k.uc(a, "cik").toPoint(), k.uc(x, "yan").toPoint())
    assert [a["id"], x["id"], 100, True] in g["bag"], "yan uca bırakılan kablo yan girişe bağlanır"
    # makro: bağla, adlandır, modülün panelinde görünür
    w.kutu_ekle("makro")
    m = g["kutu"][-1]
    n = QMenu()
    w.hedef_menusu(n, m["id"])
    assert "Süzgeç" in [z.text() for z in n.actions()]
    w.ayar_bagla(m["id"], s["id"], "kesim")
    assert g["kon"] == [[m["id"], s["id"], "kesim", 0, 100]] and w.e_kutu.isVisible()
    w.makro_adla(1, "Açılma")
    QTest.mouseClick(k, Qt.LeftButton, pos=QPoint(3, 3))
    p = w.e_paneller["modul"]
    assert p.o["m1"].isVisible() and p.o["m1"].ad.text() == "Açılma" and not p.o["m2"].isVisible()
    p.o["m1"]._yeni(80)
    assert w.modul()["ayar"]["m1"] == 80
    # kanal kutusu kanalı bu ize yönlendirir
    w.kutu_ekle("kanal", {"kanal": 6})
    assert beste.bul(w.v["kanallar"], 6)["iz"] == 5
    w.kutulari_diz()
    for z in g["kutu"]:
        w.kutu_sec(z["id"])
        assert not w.panel.grab().isNull()
    assert not k.grab().isNull()
    w._oto_goster()
    # sakla ve başka projede aç: kanalıyla gelir, numaralar çakışmaz
    w.modul_kapat()
    assert w.mikser_yigin.currentIndex() == 0
    w.zincir_sakla("Benimki", [w.efekt()], "moduller")
    y, = w.sakli_zincirler("moduller")
    w._modul_menusu(n)
    assert {"Boş modül", *muzik.beste.modul.HAZIR, "Benim modüllerim"} <= {z.text() for z in n.actions()}
    eski = len(w.v["kanallar"])
    w.iz_sec(7)
    w.zincir_ac(y)
    e = w.efekt()
    no = next(z["ayar"]["kanal"] for z in e["ayar"]["graf"]["kutu"] if z["tur"] == "kanal")
    hepsi = [z["id"] for m in w.v["mikser"] for f in m["efekt"] for z in ((f, *f["ayar"]["graf"]["kutu"]) if f["tur"] == "modul" else (f,))]
    assert len(w.v["kanallar"]) == eski + 1 and beste.bul(w.v["kanallar"], no)["iz"] == 7 and len(set(hepsi)) == len(hepsi)
    # silme: kutu, sonra modül
    w.modul_ac()
    g = w.modul()["ayar"]["graf"]
    n = len(g["kutu"])
    w.kutu_sec(next(z["id"] for z in g["kutu"] if z["tur"] == "vokoder"))
    QTest.keyClick(k, Qt.Key_Delete)
    assert len(g["kutu"]) == n - 1 and w.efekt() is w.modul()
    w.efekt_sil()
    assert w.mikser_yigin.currentIndex() == 0 and not w.modul_no
    beste.denetle(json.loads(json.dumps(w.v)))
    w.kayitli = w.gecmis[w.sira]


def olcerler(w):
    """Ölçerler sekmesi: çalan sesi alır, kapanınca bırakır; mikrofondan akort; bütün şarkının yüksekliği."""
    w.belge(beste.ornek(), {}, "örnek")
    w.sekme.setCurrentIndex(6)
    o = w.olcerler
    assert w.motor.dinlenen == 0 and w.o_kaynak.count() == len(w.v["mikser"]) + 1
    w.kip(True)
    w.cal()
    bekle(lambda: o.yuksek.y.kisa > -40, 60)
    assert o.buyuk.d is not None and o.buyuk.d.max() > -50 and o.uyum.u is not None
    for ad in ("spektrogram", "osiloskop"):
        w.o_dugme[ad].click()
        QTest.qWait(150)
        assert o.buyuk.tur == ad
    assert (o.buyuk.gram != o.buyuk.renkler[0]).any()
    ms = o.buyuk.ms
    o.buyuk.fare = QPoint(100, 50)
    for ad in ("spektrum", "spektrogram", "osiloskop"):
        o.buyuk.sec(ad)
        assert not o.grab().isNull()
    w.cal()
    assert o.buyuk.dalga().shape == (2, int(ms / 1000 * ses.HIZ))
    w.sekme.setCurrentIndex(0)
    bekle(lambda: w.motor.dinlenen is None, 5)
    w.sekme.setCurrentIndex(6)
    acik = []

    class Sahte:
        hiz = 22050

        def __init__(self, ad, veri):
            self.n = 0
            self.t = QTimer(w, interval=20, timeout=lambda: veri(self.ses()))
            self.t.start()
            acik.append(self)

        def ses(self):
            t = (np.arange(441) + self.n) / 22050
            self.n += 441
            return (np.sin(2 * np.pi * 147.5 * t) * 0.3).astype(np.float32)[None].repeat(2, 0)

        def kapat(self):
            self.t.stop()
            acik.remove(self)
    eski, w.mikrofon = w.mikrofon, Sahte
    w.o_kaynak.setCurrentIndex(w.o_kaynak.findData(-1))
    w._olcum_kaynagi()
    bekle(lambda: o.akort.f and abs(o.akort.f - 147.5) < 0.5, 20)
    assert len(acik) == 1 and w.motor.dinlenen is None and muzikolcum.olcum.nota(o.akort.f)[0] == 50
    cek(w, "olcer")
    w.sekme.setCurrentIndex(0)
    bekle(lambda: not acik, 5)
    w.mikrofon = eski
    w.sekme.setCurrentIndex(6)
    w.sarkiyi_olc()
    bekle(lambda: o.yuksek.sarki is not None, 90)
    assert -30 < o.yuksek.sarki.butun < -5 and "LUFS" in w.bildirim.yazi.text() and w.o_sarki.isEnabled() and len(o.yuksek.satirlar()) == 3
    w.o_hedef.setCurrentIndex(2)
    w._hedef_yaz()
    assert "-23 LUFS hedefinin" in w.bildirim.yazi.text() and w._sakli("lufs") == [-23]
    o.sifirla()
    assert o.yuksek.sarki is None and len(o.yuksek.satirlar()) == 5
    w.o_la.setValue(432)
    assert o.akort.la == 432 and w._sakli("la") == [432]
    w.sekme.setCurrentIndex(0)
    w.kayitli = w.gecmis[w.sira]


def dosyalar(w, d):
    x = np.zeros((2, 20000), np.float32)
    x[:, :8000] = 0.4 * np.sin(np.arange(8000) * 0.06)
    ses.yaz(d / "vuruş.flac", x, "FLAC, kayıpsız")
    w.ses_ekle(d / "vuruş.flac")
    k = w.kanal()
    assert k["tur"] == "ornek" and k["ad"] == "vuruş" and "vuruş" in w.k_calgi.text()
    w.kanal_doldur(4)
    assert w.kaydedilmemis() and w._yaz(str(d / "is.tmz")) and not w.kaydedilmemis() and w.ozet()["durum"] == "Kaydedildi"
    v = json.loads(json.dumps(w.v))
    p = muzik.DisaAktar(w, True)
    p.show()
    QTest.keyClick(p, Qt.Key_Return)
    assert p.result() == p.Accepted, "Enter kaydeder, vazgeçmez"
    w.activateWindow()
    w.sese_cevir(d / "cikti.mp3", "MP3, 192 kbit/sn", tavan=True)
    bekle(lambda: "cikti" in w.bildirim.yazi.text(), 60)
    assert abs(np.abs(ses.oku(d / "cikti.mp3")).max() - 0.966) < 0.12  # MP3 tepeyi içeriğe göre biraz değiştirir
    w.sese_cevir(d / "kayipsiz.wav", "WAV, 16 bit", tavan=True)
    bekle(lambda: "kayipsiz" in w.bildirim.yazi.text(), 60)
    assert abs(np.abs(ses.oku(d / "kayipsiz.wav")).max() - 0.966) < 0.001
    w.sese_cevir(d / "izler.wav", "WAV, 16 bit", "Mikser izleri ayrı ayrı")
    bekle(lambda: "ayrı ayrı" in w.bildirim.yazi.text(), 90)
    assert len(list(d.glob("izler *.wav"))) >= 3
    beste.midi_yaz(d / "a.mid", w.v)
    n = len(w.v["desenler"])
    w.midi_al(d / "a.mid")
    assert len(w.v["desenler"]) == n + 1 and w.desen()["ad"] == "a"
    w.kayitli = w.gecmis[w.sira]
    w.proje_yukle(d / "is.tmz")
    assert w.v == {**v, "surum": 7} and "vuruş" in w.ornekler and w.sira == 0
    w.proje_yukle(d / "a.mid")
    assert w.ad == "a" and w.v["parcalar"] and len(w.v["desenler"]) == 1


def tablar(w, d):
    """Tab ve harfli nota yapıştırma penceresi; Guitar Pro ve MusicXML dosyası."""
    w.yeni()
    QApplication.clipboard().setText("e|-0---0-3-|\nB|-1---1-0-|\nG|-0---0-0-|\nD|-2---2-0-|\nA|-3---3-2-|\nE|-------3-|")
    p = muziktab.TabPenceresi(w)
    p.show()
    assert "Gitar tabı bulundu: 16 nota, 1 ölçü." in p.bilgi.text() and p.ekle_d.isEnabled(), "kopyalanan tab kutuya kendiliğinden gelir"
    cek(p, "tab_yapistir")
    p.yazi.setPlainText("merhaba dünya nasılsın")
    p.bekle.timeout.emit()
    assert not p.ekle_d.isEnabled() and "görünmüyor" in p.bilgi.text()
    p.yazi.setPlainText("[tf] h j k | l")
    p.cevir()
    assert "Harfli piyano notası bulundu: 6 nota" in p.bilgi.text() and not p.akort.isEnabled()
    n, k = len(w.v["desenler"]), len(w.v["kanallar"])
    p.ekle_d.click()
    assert p.result() == p.Accepted and len(w.v["desenler"]) == n + 1 and len(w.v["kanallar"]) == k + 1 and w.sekme.currentIndex() == 1 and w.kanal()["ad"] == "Piyano notası"
    assert sorted(x[2] for x in w.desen()["nota"][str(w.kanal_no)])[0] == 60 and not w.sarki
    cek(w, "tab_eklendi")
    w.gecmise_git(-1)
    assert len(w.v["desenler"]) == n and len(w.v["kanallar"]) == k, "tek Ctrl+Z ile geri alınır"
    w.kanal_sec(6)
    p = muziktab.TabPenceresi(w)
    p.ses.setCurrentText("Seçili kanal")
    p.kaydir.setValue(12)
    p.ekle()
    assert len(w.v["kanallar"]) == k and list(w.desen()["nota"]) == ["6"]
    QApplication.clipboard().clear()
    (d / "ezgi.musicxml").write_text(test_ses.MUSICXML, encoding="utf-8")
    assert w.midi_al(d / "ezgi.musicxml") and w.desen()["ad"] == "ezgi" and w.kanal()["ad"] == "Klarnet"
    w.kayitli = w.gecmis[w.sira]
    w.proje_yukle(d / "ezgi.musicxml")
    assert w.ad == "ezgi" and w.v["olcu"] == [2, 4] and len(w.v["desenler"]) == len(w.v["parcalar"]) == 1 and w.v["tempo"] == 96
    w.kayitli = w.gecmis[w.sira]


def uygulamada(d):
    """Ana menüden açılır, işi yerinde kalır, çökünce geri gelir, kapanışta sorar."""
    w = uygulama.Pencere()
    w.menu_goster()
    w.kurtarma_baslat()
    kart = w.menu.kartlar[4]
    assert kart.ad == "Korkut"
    kart.click()
    m = w.muzik
    assert m.isVisible() and m.acik and m.v["parcalar"], "ilk açılışta örnek şarkı"
    m.bildirim.goster.click()
    e = m.acik_egitim
    for i in range(1, len(e.adimlar) + 1):
        e.git(i)
        cek(m, f"egitim_{i}")
    assert m.acik_egitim is None
    m.kanal_ekle("Def")
    m.cal()
    m.menu_d.click()
    assert w.menu.isVisible() and kart.is_["durum"] == "Kaydedilmedi" and not m.motor.acik and not m.caliyor
    m.kurtarma_yaz()
    bekle(lambda: muzik.Muzik.kurtarma.exists(), 5)
    n = len(m.v["kanallar"])
    m.belge_birak()
    m.kurtar_isci.kapat()
    beste.kaydet(beste.ornek(), {}, muzik.Muzik.kurtarma)  # çökmüş gibi
    w.kilit.unlock()
    w2 = uygulama.Pencere()
    eski, sorulan = (QMessageBox.question, QMessageBox.exec_), []
    try:
        QMessageBox.question = lambda *a: QMessageBox.Yes
        w2.menu_goster()
        w2.kurtarma_baslat()
        assert w2.muzik.acik and w2.muzik.kaydedilmemis() and w2.muzik.ad == "Kurtarılan müzik" and n > 10
        QMessageBox.exec_ = lambda k: (sorulan.append(k.windowTitle()), next(b for b in k.buttons() if b.text() == "Kaydetme").click())
        assert w2.menu.close() and sorulan == ["Korkut"] and w2.kapandi and not muzik.Muzik.kurtarma.exists()
    finally:
        QMessageBox.question, QMessageBox.exec_ = eski
    m.kurtar_isci = None
    w.close()
    w3 = uygulama.Pencere()
    beste.kaydet(beste.ornek(), {}, d / "ş.tmz")
    w3.dosya_ac(d / "ş.tmz")
    assert w3.muzik.isVisible() and w3.muzik.ad == "ş.tmz" and not w3.muzik.kaydedilmemis()
    w3.close()
    assert w3.kapandi


def main(d):
    uygulama.VERI = d / "veri"
    uyg = uygulama.uygulama()
    uygulama.VERI.mkdir(exist_ok=True)
    muzik.Muzik.VERI = uygulama.VERI
    w = muzik.Muzik()
    w.resize(1366, 700)
    w.show()
    w.yeni()
    QTest.qWait(100)
    assert w.minimumSizeHint().width() <= 1366 and not w.kaydedilmemis() and not w.sarki
    for f in (dar_pencere, raf, tanitim, ritim, piyano, araclar, duzen, zaman, otomasyonlar, mikser, calma):
        f(w)
        print("tamam", f.__name__)
    efekt_yani(w, d)
    print("tamam efekt_yani")
    dosyalar(w, d)
    print("tamam dosyalar")
    klipler(w, d)
    print("tamam klipler")
    kitler(w, d)
    print("tamam kitler")
    olcerler(w)
    print("tamam olcerler")
    derin_ses(w)
    print("tamam derin_ses")
    eklentiler(w, d)
    print("tamam eklentiler")
    moduller(w)
    print("tamam moduller")
    yardimcilar(w)
    print("tamam yardimcilar")
    sahneler(w)
    print("tamam sahneler")
    w.yeni()
    makamlar(w)
    print("tamam makamlar")
    w.kayitli = w.gecmis[w.sira]
    tablar(w, d)
    print("tamam tablar")
    w.kayitli = w.gecmis[w.sira]
    w.close()
    assert not w.motor.acik
    uygulamada(d)
    print("tamam uygulamada")
    del uyg


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as g:
        main(Path(g))
