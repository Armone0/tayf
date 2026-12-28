# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Ana menü: modül seçme, tek pencere, açık işlerin kartları, dosyayla açılış, kapanış. Çalıştır: python testler/test_menu.py [görüntü klasörü]"""
import json
import os
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

import cv2
import numpy as np
from PyQt5.QtCore import QEvent, QEventLoop, QObject, QPointF, Qt, QTimer
from PyQt5.QtGui import QColor
from PyQt5.QtNetwork import QLocalSocket
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QMessageBox, QWidget

import ortam  # noqa: F401  tayf/ yolunu ekler, ilk sırada kalmalı
import ayarpencere
import gecis
import guncelle
import guncellepencere
import katman as K
import mockuppencere
import piksel
import tema
import tepsi
import uygulama
from menu import DALLAR, MODULLER
from mockuppencere import MockupPenceresi
from test_uygulama import bekle

CIKTI = Path(sys.argv[1]) if len(sys.argv) > 1 else None


def cek(w, ad):
    if CIKTI:
        QTest.qWait(300)
        w.grab().save(str(CIKTI / f"{ad}.png"))


def gorunen(w):
    return [ad for ad, p in (("menu", w.menu), ("ayzit", w), ("ulgen", w.studyo), ("tulpar", w.cizim), ("ulukayin", w.sayfa), ("korkut", w.muzik), ("mergen", w.piksel)) if p and p.isVisible()]


def kare():
    return K.sekil_katmani("Kare", "dikdortgen", QPointF(300, 300), QPointF(900, 800), 6, True, QColor("#e8a33d"))


def main(d):
    uygulama.VERI = d / "veri"
    gecis.animasyon_acik = lambda: True  # CI'ın Windows'unda animasyonlar kapalı
    uyg = uygulama.uygulama()
    yol = d / "deneme.png"
    im = np.full((400, 600, 3), (70, 110, 160), np.uint8)
    im[120:300, 200:420] = (60, 180, 230)
    cv2.imwrite(str(yol), im)
    w = uygulama.Pencere()
    w.menu_goster()
    m = w.menu
    assert not m.findChildren(gecis.Gecis), "açılışta animasyon yok"
    assert gorunen(w) == ["menu"] and w.studyo is w.cizim is w.sayfa is None, "seçilmeyen modül açılmaz"
    assert [k.ad for k in m.kartlar] == [*(x[0] for x in MODULLER), "Mockup"] and not any(k.is_ for k in m.kartlar)
    isik(w, m)
    for en, boy in ((900, 620), (1366, 700), (1920, 1040)):  # kartlar pencerede kalır, birbirine ve alttaki düğmelere binmez
        m.resize(en, boy)
        for isler in ([None] * len(MODULLER), [{"ad": "uzun bir dosya adı " * 5, "durum": "Kaydedilmedi", "uyari": True}] * len(MODULLER)):
            m.isler(isler)
            QTest.qWait(30)
            r = [d[0] for d in m.yerler]
            assert all(m.kart[k].geometry() == y for (_, dal), yerler in zip(DALLAR, m.yerler) for k, y in zip(dal, yerler) if k in m.kart)
            assert min(k.height() for k in m.kartlar) >= 70 and max(y.bottom() for d in m.yerler for y in d) < m.alt.y(), (en, boy)  # bütün satırlar sığar
            assert all(m.rect().contains(x) and not x.intersects(m.alt.geometry()) for x in r), (en, boy)
            assert all(a.right() < b.left() for a, b in zip(r, r[1:])) and m.ust > 50, (en, boy)
            cek(m, f"menu_{en}_{'dolu' if isler[0] else 'bos'}")
    m.isler([None] * len(MODULLER))
    # dallar: Ayzıt, Ülgen'in altında ve onun renginde; her modül bir kez
    assert sorted(k for _, dal in DALLAR for k in dal if isinstance(k, int)) == list(range(len(MODULLER)))
    a, u = m.kartlar[0], m.kartlar[1]
    assert a.x() == u.x() and a.y() > u.geometry().bottom() and a.renk == u.renk and u.ust and not a.ust
    QTest.mouseClick(m, Qt.LeftButton, pos=m.yerler[3][1].center())
    assert gorunen(w) == ["menu"], "yapılmamış modül tıklanmaz"
    # klavye: Sekme soldan sağa gezer, Enter seçer
    u.setFocus()
    QTest.keyClick(u, Qt.Key_Tab)
    assert a.hasFocus() or not m.isActiveWindow()
    m.kartlar[3].setFocus()
    QTest.keyClick(m.kartlar[3], Qt.Key_Return)
    s = w.sayfa
    assert gorunen(w) == ["ulukayin"] and s.s.w and w.studyo is w.cizim is None
    assert not s.bildirim.isHidden() and s.bildirim.goster.text() == "Eğitimi başlat", "ilk girişte eğitim önerilir"
    s.bildirim.goster.click()
    assert s.acik_egitim and s.bildirim.isHidden()
    s.acik_egitim.kapat()
    s.katman_ekle(kare())
    s.menu_d.click()
    assert gorunen(w) == ["menu"] and m.kartlar[3].is_["durum"] == "Kaydedilmedi" and "Kaydedilmedi" in m.kartlar[3].toolTip() and not any(k.hasFocus() for k in m.kartlar)
    m.kartlar[3].click()
    assert gorunen(w) == ["ulukayin"] and s.bildirim.isHidden(), "eğitim bir kez önerilir"
    g, = s.findChildren(gecis.Gecis)  # karttan açılır, tıklamaları tutmaz, kendiliğinden kalkar
    assert g.kart == m.kartlar[3].geometry() and g.acilis and s.childAt(s.rect().center()) is not g
    bekle(lambda: not s.findChildren(gecis.Gecis), 3)
    # boş Ülgen, Ayzıt'ta fotoğraf açıkken de boş gelir
    m.birakildi.emit(yol)
    bekle(lambda: w.foto and w.tuval.resim)
    assert gorunen(w) == ["ayzit"] and w.windowTitle() == "deneme.png - Ayzıt"
    w.bolume_git(-1)
    assert m.kartlar[0].is_["ad"] == "deneme.png" and not m.kartlar[0].is_["uyari"]
    cek(m, "menu_isler")
    m.kartlar[1].click()
    if CIKTI:  # animasyonun ortası
        for n in range(6):
            QTest.qWait(35)
            w.studyo.grab().save(str(CIKTI / f"gecis_{n}.png"))
    QTest.qWait(400)
    assert gorunen(w) == ["ulgen"] and not w.studyo.s.w
    # projeler kendi modülünde açılır; kapatılan belge kartından silinir
    K.proje_yaz(d / "is.fdk", 200, 100, [K.Katman("a", 100, 50, K.qimage(im))])
    s._yazici(0, 0, None)(str(d / "belge.tsf"))
    w.menu_goster()
    w.dosya_ac(d / "is.fdk")
    assert gorunen(w) == ["ulgen"] and w.studyo.s.w == 200 and w.studyo.proje
    w.studyo.belgeyi_kapat()
    assert gorunen(w) == ["menu"] and m.kartlar[1].is_ is None
    s.kayitli = s.sira
    w.dosya_ac(d / "belge.tsf")
    assert gorunen(w) == ["ulukayin"] and s.ad == "belge.tsf" and len(s.s.katmanlar) == 1
    # her modülden kapanır; kaydedilmemiş iş ekrana gelip sorulur, Vazgeç Tayf'ı açık tutar
    s.katman_ekle(kare())
    w.bolume_git(2)
    sorulan, eski = [], QMessageBox.exec_
    try:
        def yanit(ad):
            QMessageBox.exec_ = lambda k: (sorulan.append((k.windowTitle(), gorunen(w))), next(b for b in k.buttons() if b.text() == ad).click())
        yanit("Vazgeç")
        assert not w.cizim.close() and gorunen(w) == ["ulukayin"] and s.s.w
        assert sorulan == [("Ulukayın", ["ulukayin"])]
        w.menu_goster()
        yanit("Kaydetme")
        assert m.close() and gorunen(w) == [] and w.kapandi and not s.s.w
    finally:
        QMessageBox.exec_ = eski
    print("tamam menü")
    gonder(d, yol, im)
    print("tamam gönder")
    mockup_karti(d, yol)
    print("tamam mockup kartı")
    projeler(d)
    print("tamam projeler")
    kapatma(d)
    print("tamam kapatma")
    paneller(d)
    ekran(d)
    print("tamam ekran")
    del uyg


def akis(m, boy):
    """Işık bu boydaki pencerede iki saniye kendi hâline bırakılır: saniyedeki kare, bir karenin süresi, işlemci payı."""
    eski, sayi = m.size(), []
    m.resize(*boy)
    dongu = QEventLoop()
    QTimer.singleShot(300, dongu.quit)
    dongu.exec_()
    m.isik.ciz, asil = lambda *a: sayi.append(0) or asil(*a), m.isik.ciz
    bas, islem = time.perf_counter(), time.process_time()
    QTimer.singleShot(2000, dongu.quit)
    dongu.exec_()
    sn, islem = time.perf_counter() - bas, time.process_time() - islem
    del m.isik.ciz
    s = [time.perf_counter()]
    for _ in range(30):
        m._isik_ilerle()
        s.append(time.perf_counter())
    boy = m.width(), m.height()
    m.resize(eski)
    return boy, f"kare/sn {len(sayi) / sn:.0f}", f"kare (ms) {sorted(b - a for a, b in zip(s, s[1:]))[15] * 1000:.1f}", f"işlemci %{100 * islem / sn:.0f}"


OLCEK = """
import sys
sys.path.insert(0, sys.argv[1])
import numpy as np
from PyQt5.QtGui import QImage
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication
import gecis, menu, menuisik, tema
uyg = QApplication([])
gecis.animasyon_acik = lambda: False  # kareleri test ilerletir
m = menu.AnaMenu(lambda: True)
m.resize(1100, 700)
m.show()
QTest.qWait(50)
m.girdi = None
def bak():
    r = m.grab().toImage().convertToFormat(QImage.Format_RGB32)
    a = np.frombuffer(r.constBits().asstring(r.sizeInBytes()), np.uint8).reshape(r.height(), -1, 4)
    n = a.shape[1] * 2 // 3  # üstte sağdaki düğmelere kadar yalnız ışık vardır
    return a[:20, :n].copy(), m.isik.nokta[:20, :n].copy()
ilk, _ = bak()
for _ in range(20):
    m.isik.ilerle(0.1)
    m.isik.ciz(*m._noktalar())
son, isik = bak()
print(m.devicePixelRatioF(), bool((ilk != son).any()), bool((son[..., :3] == isik[..., :3]).all()))
for ad in tema.TEMALAR:  # tema değişince zemin de değişir, eski temanınki kalmaz
    tema.uygula(ad)
    m.update()
    son, isik = bak()
    z = tema.QColor(menuisik.zemin()).getRgb()[2::-1]
    print(bool((son[..., :3] == isik[..., :3]).all() and abs(np.median(son[..., :3], (0, 1)) - z).max() < 60))
"""


def olcek():
    """Windows'un ölçeği ne olursa olsun ışığın yeni karesi ekrana gelir, noktası noktasına aynıdır ve temayla değişir."""
    for o in ("1", "1.25", "1.5", "2"):
        r = subprocess.run([sys.executable, "-c", OLCEK, str(ortam.KOK / "tayf")], env={**os.environ, "QT_SCALE_FACTOR": o}, capture_output=True, text=True, timeout=60)
        assert r.stdout.split() == [str(float(o)), "True", "True"] + ["True"] * len(tema.TEMALAR), (o, r.stdout, r.stderr)


def isik(w, m):
    """Açılışta kartlar sırayla gelir; ışık yalnız menü ekrandayken akar, ayarı ya da animasyonlar kapanınca durur."""
    bekle(lambda: m.girdi is None, 5)
    assert all(k.geometry() == k.yer and k.giris == 1 for k in m.kartlar)
    k = m.kartlar[2]  # üstüne gelinen kart kalkar, alt kenarı yerinde kalır
    m.vurgula(k)
    assert k.dal in m.akan
    bekle(lambda: not m.adimla.isActive(), 5)
    assert k.geometry().top() < k.yer.top() and k.geometry().bottom() == k.yer.bottom() and not m.akan
    m._gec(None)
    bekle(lambda: not m.adimla.isActive(), 5)
    assert k.geometry() == k.yer
    t = m.isik.t
    bekle(lambda: m.isik.t > t, 5)
    print("ışık", *akis(m, (1920, 1040)))
    olcek()
    w.bolume_git(8)
    assert not m.isik_adim.isActive(), "modüldeyken çalışmaz"
    w.menu_goster()
    assert m.isik_adim.isActive()
    bekle(lambda: not m.findChildren(gecis.Gecis), 5)
    w.ayar.setValue("menu_isigi", False)
    w.ayarlari_uygula()
    zemin = QColor(m.grab().toImage().pixel(3, 3)).name()
    assert not m.isik_adim.isActive() and zemin == tema.TUVAL
    w.ayar.remove("menu_isigi")
    acik, gecis.animasyon_acik = gecis.animasyon_acik, lambda: False
    w.ayarlari_uygula()
    assert not m.isik_adim.isActive(), "animasyonlar kapalıyken kıpırdamaz"
    gecis.animasyon_acik = acik
    w.ayarlari_uygula()
    assert m.isik_adim.isActive()


def carpi(p):
    """Pencerenin çarpısına basılmış gibi; p.close() ise menüdeki Çıkış gibidir."""
    p.windowHandle().close()
    QApplication.processEvents()


def kapatma(d):
    """Çarpı yalnız o modülü kapatır, arkadaki işe ya da menüye döner. Seçilirse ana menü saatin yanında bekler."""
    w = uygulama.Pencere()
    w.menu_goster()
    for i in (0, 2, 6):  # fotoğrafsız Ayzıt arkada açık iş sayılmaz
        w.bolume_git(i)
    w.piksel._baslat(piksel.zeminli(16, 16, next(iter(piksel.PALETLER.values()))), "çizim")
    w.cizim.katman_ekle(kare())
    w._modul(4)
    w.bolume_git(4)
    carpi(w.muzik)
    assert gorunen(w) == ["mergen"] and not w.kapandi
    carpi(w.piksel)
    assert gorunen(w) == ["tulpar"] and not w.piksel.b
    sor, eski = [], QMessageBox.exec_
    try:
        QMessageBox.exec_ = lambda k: (sor.append(k.windowTitle()), next(b for b in k.buttons() if b.text() == ("Vazgeç" if len(sor) == 1 else "Kaydetme")).click())
        carpi(w.cizim)
        assert gorunen(w) == ["tulpar"] and w.cizim.s.w, "Vazgeç modülü açık tutar"
        carpi(w.cizim)
        assert gorunen(w) == ["menu"] and not w.cizim.s.w and len(sor) == 2
    finally:
        QMessageBox.exec_ = eski
    w.bolume_git(0)
    carpi(w)
    assert gorunen(w) == ["menu"] and not w.kapandi
    # saatin yanında bekleme
    var, tepsi.QSystemTrayIcon.isSystemTrayAvailable = tepsi.QSystemTrayIcon.isSystemTrayAvailable, staticmethod(lambda: True)
    try:
        w.ayar.setValue("tepside", True)
        carpi(w.menu)
        assert gorunen(w) == [] and w.tepsi.bekliyor and not w.kapandi and not QApplication.quitOnLastWindowClosed()
        s = QLocalSocket()  # Tayf yeniden başlatılınca bekleyen öne gelir ve dosyayı açar
        s.connectToServer(w.tepsi.kanal)
        assert s.waitForConnected(1000)
        s.write(str(d / "logo.fdk").encode() + b"\n")
        bekle(lambda: gorunen(w) == ["tulpar"], 5)
        assert w.cizim.ad == "logo.fdk" and not w.tepsi.bekliyor and QApplication.quitOnLastWindowClosed()
        assert not tepsi.uyandir(uygulama.VERI), "beklemeyen Tayf uyandırılmaz"
        w.menu_goster()
        carpi(w.menu)
        w.tepsi.cik()
        assert w.kapandi and gorunen(w) == []
    finally:
        tepsi.QSystemTrayIcon.isSystemTrayAvailable = var
        w.ayar.setValue("tepside", False)


def projeler(d):
    """.fdk kaydedildiği modülde açılır; modülü yazmayan eski dosya Ülgen'de, Tulpar'dan istenirse Tulpar'da."""
    w = uygulama.Pencere()
    w._cizim_goster()
    c = w.cizim
    c.katman_ekle(kare())
    c._yazici(c.s.w, c.s.h, c.s.katmanlar)(str(d / "logo.fdk"))
    c.kayitli = c.sira
    w.menu_goster()
    w.dosya_ac(d / "logo.fdk")
    assert gorunen(w) == ["tulpar"] and c.ad == "logo.fdk" and c.proje and c.s.katman().vektor and w.studyo is None
    with zipfile.ZipFile(d / "logo.fdk") as z, zipfile.ZipFile(d / "eski.fdk", "w") as y:
        for ad in z.namelist():
            v = z.read(ad)
            y.writestr(ad, v.replace(b'"modul": 2, ', b"") if ad == "katmanlar.json" else v)
    w.dosya_ac(d / "eski.fdk")
    st = w.studyo
    assert gorunen(w) == ["ulgen"] and st.ad == "eski.fdk" and len(st.s.katmanlar) == 2
    st._yazici(st.s.w, st.s.h, st.s.katmanlar)(str(d / "ulgen.fdk"))
    assert K.proje_modulu(d / "ulgen.fdk") == 1 and K.proje_modulu(d / "eski.fdk") == 1 and K.proje_modulu(d / "deneme.png") == 1
    c.proje_yukle(str(d / "eski.fdk"))
    assert c.ad == "eski.fdk"
    w.close()


# Ayrı süreç, ekranı durmadan çeker: arkadaki eflatunun ve beyazın payını, başlık çubuğunun parlaklığını yazar.
CEKIM = """
import json, sys, time
from pathlib import Path
from PIL import Image, ImageGrab
import numpy as np
cikti, dur, kareler = Path(sys.argv[1]), Path(sys.argv[2]), []
while not dur.exists():
    im = ImageGrab.grab()
    a = np.asarray(im.convert("RGB")).astype(int)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    k = [time.time(), float(((r > 180) & (g < 90) & (b > 180)).mean()), float((a.min(2) > 235).mean()), float(np.median(a[8:20, 300:600]))]
    kareler.append(k)
    cikti.write_text(json.dumps(kareler))
"""


def ekran(d):
    """Yalnız Windows'ta: modül değişirken arkadaki masaüstü ya da boş beyaz pencere görünmez, başlık çubuğu koyudur."""
    if QApplication.platformName() != "windows":
        return
    arka = QWidget()
    arka.setStyleSheet("background: #ff00ff")
    arka.showFullScreen()
    w = uygulama.Pencere()
    w.setWindowState(Qt.WindowMaximized)
    w.menu_goster()
    QTest.qWait(1500)
    cikti, dur, anlar = d / "kareler.json", d / "dur", []
    cekim = subprocess.Popen([sys.executable, "-c", CEKIM, str(cikti), str(dur)])
    bekle(lambda: cikti.exists())
    for i in (0, -1, 1, -1, 2, -1, 0, -1, 1, 2, -1, 0, -1):
        anlar.append((i, time.time()))
        w.bolume_git(i)
        QTest.qWait(700)
    dur.touch()
    cekim.wait(30)
    kareler = json.loads(cikti.read_text())
    arka.close()
    w.close()
    print(len(kareler), "kare; başlık", {round(k[3]) for k in kareler})
    for (i, t), (_, son) in zip(anlar, [*anlar[1:], (0, 1e12)]):
        k = [x for x in kareler if t <= x[0] < son]
        print(i, len(k), "kare; arka plan en çok %.3f, beyaz en çok %.3f" % (max(x[1] for x in k), max(x[2] for x in k)))
    gorev = float(np.median([k[1] for k in kareler]))  # görev çubuğunun şeridi pencerenin dışında kalır
    assert max(k[1] for k in kareler) < gorev + 0.02, "modül değişirken arkadaki masaüstü göründü"
    assert max(k[3] for k in kareler) < 90, "başlık çubuğu koyu değil"


def eylem(p, bas):
    return next(e for e in p.gonder_menu.actions() if e.text().startswith(bas))


def gonder(d, yol, im):
    """Her modülün Gönder menüsü: iş öbür modüle gider, gönderilen yerde değişmez."""
    ilk = yol.read_bytes()
    w = uygulama.Pencere()
    w.show()
    assert not w.gonder_d.isEnabled()
    w.konum_ac(yol)
    bekle(lambda: w.foto and w.tuval.resim)
    assert w.menu_d.text() .strip() == "Ana menü" and w.menu_d.toolButtonStyle() == w.ust_cubuk.toolButtonStyle(), "dar değilse yazısı görünür"
    assert w.gonder_d.isVisible() and w.gonder_d.isEnabled() and w.gonder_d.defaultAction().menu() is w.gonder_menu
    w.gonder_menu.aboutToShow.emit()
    assert not w.e_katmana.isEnabled(), "Ülgen boşken katman olarak eklenmez"
    # Ayzıt: Tulpar'a, Ülgen'e, Ülgen'deki işe
    eylem(w, "Tulpar").trigger()
    bekle(lambda: w.cizim and len(w.cizim.s.katmanlar) == 2)
    c = w.cizim
    assert gorunen(w) == ["tulpar"] and c.s.katman().ad == "deneme" and c.s.katman().bagli is None and not c.bildirim.isHidden()
    w.bolume_git(0)
    w.e_studyo.trigger()
    bekle(lambda: w.studyo and w.studyo.s.w)
    st = w.studyo
    w.bolume_git(0)
    w.gonder_menu.aboutToShow.emit()
    assert w.e_katmana.isEnabled()
    w.e_katmana.trigger()
    bekle(lambda: len(st.s.katmanlar) == 2)
    assert gorunen(w) == ["ulgen"] and st.s.katman().bagli["yol"] == str(yol) and st.s.katman().olcek == 0.8
    # Ülgen: Ayzıt'a yeni dosya, Ulukayın'a ve Tulpar'a tek resim
    st.s.katmanlar[0].gorunur = False  # saydam yerler beyaz olur
    st.s.katman().degisti()
    st.adim()
    n = len(st.gecmis)
    cek(st, "gonder_ulgen")
    for _ in range(2):  # ikincisi öncekinin üstüne yazmaz
        w.bolume_git(1)
        eylem(st, "Ayzıt").trigger()
    bekle(lambda: w.yol and w.yol.name == "deneme_ulgen (1).png" and w.foto)
    yeni = cv2.imread(str(d / "deneme_ulgen.png"), cv2.IMREAD_UNCHANGED)
    assert gorunen(w) == ["ayzit"] and yeni.shape[:2] == im.shape[:2] and (yeni[5, 5, :3] == 255).all() and yol.read_bytes() == ilk
    w.bolume_git(1)
    eylem(st, "Ulukayın").trigger()
    s = w.sayfa
    assert gorunen(w) == ["ulukayin"] and len(s.s.katmanlar) == 1 and s.s.katman().im.width() == 600
    w.bolume_git(1)
    eylem(st, "Tulpar").trigger()
    assert gorunen(w) == ["tulpar"] and len(c.s.katmanlar) == 3 and len(st.gecmis) == n and len(st.s.katmanlar) == 2
    # Tulpar: şekil ve yazılar Ulukayın'a, düzenlenebilir kalarak
    c.katman_ekle(kare())
    c.yazi_ekle({"metin": "Tayf", "font": "Poppins", "boy": 80, "renk": "#000000", "kalin": False, "italik": False}, QPointF(900, 500))
    eylem(c, "Şekil ve yazılar Ulukayın").trigger()
    L = s.s.katmanlar[1:]
    assert gorunen(w) == ["ulukayin"] and [bool(k.vektor) for k in L] == [True, False] and L[1].yazi["metin"] == "Tayf" and L[0].grup == L[1].grup > 0
    assert len(s.s.secililer()) == 2 and all(0 < k.x < s.s.w and 0 < k.y < s.s.h for k in L)
    # Ulukayın: sayfa Ülgen'deki işe katman, sonra yeni tuval; ana sayfa gitmez
    cek(s, "gonder_ulukayin")
    s.sayfaya_git(-1)
    eylem(s, "Ülgen'deki").trigger()
    assert gorunen(w) == ["ulukayin"] and len(st.s.katmanlar) == 2
    s.sayfaya_git(0)
    s.gonder_menu.aboutToShow.emit()
    eylem(s, "Ülgen'deki").trigger()
    assert gorunen(w) == ["ulgen"] and len(st.s.katmanlar) == 3 and st.s.katman().im.width() == s.s.w
    st.kayitli = st.sira
    w.bolume_git(3)
    eylem(s, "Ülgen'e").trigger()
    assert gorunen(w) == ["ulgen"] and len(st.s.katmanlar) == 1 and st.s.w == s.s.w and st.kaynak is None
    # hepsinden Akana'daki tahtaya
    w.bolume_git(0)
    eylem(w, "Akana").trigger()
    bekle(lambda: w.tahta and w.tahta.b and len(w.tahta.b.ogeler) == 1)
    for i, p in enumerate((st, c, s), 2):
        w.bolume_git(p.BOLUM)
        eylem(p, "Akana").trigger()
        assert w.tahta.isVisible() and gorunen(w) == [] and len(w.tahta.b.ogeler) == i and all(o.tur == "resim" for o in w.tahta.b.ogeler), p.AD
    # Tulpar ve Ulukayın'dan Mockup'a: pencere Ülgen'in üstünde, işin bütünüyle açılır; Ülgen'deki iş yerinde kalır
    gelen, sakla = [], MockupPenceresi.exec_
    MockupPenceresi.exec_ = lambda m: gelen.append((m.tasarim, m.ad)) or m.reject()
    for p in (c, s):
        w.bolume_git(p.BOLUM)
        eylem(p, "Mockup").trigger()
        t, ad = gelen.pop()
        assert gorunen(w) == ["ulgen"] and len(st.s.katmanlar) == 1 and ad == Path(p.ad).stem and not gelen, p.AD
        assert abs(t.shape[1] / t.shape[0] - p.s.w / p.s.h) < 0.01 and (t[2, 2] == 255).all(), "kâğıdıyla, bütün sayfa"
    MockupPenceresi.exec_ = sakla
    w.tahta.kayitli = w.tahta.b
    for p in (st, c, s):
        p.kayitli = p.sira
    w.close()


def mockup_karti(d, yol):
    """Ana menüdeki Mockup kartı: pencere menünün üstünde açılır, vazgeçince menüde kalınır, sonuç Ülgen'de açılınca oraya geçilir."""
    w = uygulama.Pencere()
    w.menu_goster()
    m, asil, sor = w.menu, MockupPenceresi.exec_, mockuppencere.QFileDialog.getOpenFileName

    def ac(f):
        gelen = []

        def exec_(p):
            gelen.append(p)
            assert p.parent() is m and gorunen(w) == ["menu"]
            p.show()
            f(p)
            return p.result()
        MockupPenceresi.exec_ = exec_
        QTest.mouseClick(m.kart["Mockup"], Qt.LeftButton)
        assert len(gelen) == 1 and not gelen[0].isVisible()

    def bos(p):
        assert p.tasarim is None and not p.ac_d.isEnabled() and "ürüne tıkla" in p.durum.text()
        bekle(lambda: p.on.im)
        cek(p, "mockup_bos")
        p.reject()

    def sec(p):
        QTest.mouseClick(p.on, Qt.LeftButton)
        assert p.ad == yol.stem and p.ac_d.isEnabled() and not p.on.bos
        p.ac_d.click()

    def dolu(p):
        assert p.tasarim.shape[:2] == (w.studyo.s.h, w.studyo.s.w)
        p.reject()
    mockuppencere.QFileDialog.getOpenFileName = lambda *a: (str(yol), "")
    try:
        ac(bos)
        assert gorunen(w) == ["menu"] and not w.studyo.s.w
        ac(sec)
        assert gorunen(w) == ["ulgen"] and [k.ad for k in w.studyo.s.katmanlar][1:] == ["Tasarım"]
        w.menu_goster()
        ac(dolu)  # Ülgen'deki açık işle başlar
        assert gorunen(w) == ["menu"] and len(w.studyo.s.katmanlar) == 2
    finally:
        MockupPenceresi.exec_, mockuppencere.QFileDialog.getOpenFileName = asil, sor
    w.studyo.kayitli = w.studyo.sira
    w.close()


def paneller(d):
    """Korkut ve Alaz dışında her modülün sol ve sağ paneli ayrı ayrı gizlenir; iş ortada kalır, eğitim panelleri geri açar."""
    w = uygulama.Pencere()
    w.menu_goster()
    for i in (0, 1, 2, 3, 5, 7, 8, 9, 6):
        w.bolume_git(i)
        p = w.ekrandaki()
        p.setWindowState(Qt.WindowNoState)
        p.resize(1300, 800)
        QTest.qWait(50)
        s = p.centralWidget()
        yer = lambda: (s.mapTo(p, s.rect().topLeft()).x(), p.width() - s.mapTo(p, s.rect().topRight()).x() - 1)
        sol, sag = yer()
        assert sol >= 30 and sag >= 300, (i, sol, sag)
        for yan, tus, beklenen in (("sol", Qt.Key_F8, (0, sag)), ("sag", Qt.Key_F7, (0, 0)), ("sol", Qt.Key_F8, (sol, 0)), ("sag", Qt.Key_F7, (sol, sag))):
            e = p.e_panel[yan]
            assert e.shortcut().matches(tus) and p.ust_cubuk.widgetForAction(e).isVisible(), i
            acik = e.isChecked()
            e.trigger()
            QTest.qWait(50)
            assert e.isChecked() != acik and all(abs(a - b) <= 6 for a, b in zip(yer(), beklenen)), (i, yan, yer(), beklenen)
            assert ("göster" in e.toolTip()) == acik
    # yakınlaşmışken bakılan yer ortada kalır
    s = p.s  # Mergen
    s.yakinlas(1)
    orta = lambda: ((s._fiziksel()[0] / 2 - s.kay[0]) / s.n, (s._fiziksel()[1] / 2 - s.kay[1]) / s.n)
    once = orta()
    p.e_panel["sag"].trigger()
    QTest.qWait(50)
    assert all(abs(a - b) < 0.2 for a, b in zip(orta(), once))
    p.egitim()
    assert p.e_panel["sag"].isChecked() and not any(o.isHidden() for o in p._yan("sag"))
    p.acik_egitim.kapat()
    p = w.pdf
    w.bolume_git(5)
    p.bos_belge()
    for _ in range(4):
        p.bos_sayfa()
    s = p.s
    for olcek in ("en", 2.5):
        s.yakinlas(olcek)
        s.git(2)
        QTest.qWait(50)

        def bakilan():
            r = s.yerler[2]
            return ((s.horizontalScrollBar().value() + s.viewport().width() / 2 - r.x()) / r.width(), (s.verticalScrollBar().value() - r.y()) / r.height())
        once = bakilan()
        for yan in ("sag", "sol", "sag", "sol"):
            p.e_panel[yan].trigger()
            QTest.qWait(50)
            assert all(abs(a - b) < 0.02 for a, b in zip(bakilan(), once)), (olcek, yan, bakilan(), once)
    p.e_panel["sag"].trigger()
    p.ara_ac()
    assert p.ara_kutu.isVisible(), "gizli panelde arama açılınca panel geri gelir"
    w.bolume_git(4)
    assert not w.muzik.e_panel
    w.bolume_git(10)
    assert not w.cevirici.e_panel
    p.kayitli = p.sira
    ayarlar(w, d)
    guncelleme(w)
    assert w.kapandi


def guncelleme(w):
    """Güncelleme ana menüden açılır, sonucu bildirilir, kurmak için Tayf kapanır. Ağ ve klasör işi test_guncelle.py'de."""
    guncelle.son_surum = lambda: guncelle.Surum("999", "- yeni", "", 0, "")
    w.menu_goster()
    w.menu.guncelle_d.click()
    g = w.guncelleme
    bekle(lambda: g.durum == guncellepencere.DURDU)
    assert g.isVisible() and "999" in g.baslik.text() and "kaynak koddan" in g.yazi.text()
    for sonuc, metin in (((True, ""), "kuruldu"), ((False, "Yeni sürüm açılmadı."), "eski sürüm açıldı")):
        w.guncelleme_sonucu(sonuc)
        k = QApplication.activeModalWidget()
        assert metin in k.text() and k.parent() is w.menu
        k.close()
        QTest.qWait(50)
    soru, sorulan = QMessageBox.question, []
    QMessageBox.question = lambda *a, **k: sorulan.append(a[1]) or QMessageBox.No
    g.durum = guncellepencere.INIYOR
    assert not w.guncelleme_icin_kapat() and sorulan == ["Güncelleme iniyor"]
    QMessageBox.question = soru
    g.durum = guncellepencere.KURULUYOR
    assert w.guncelleme_icin_kapat() and not g.isVisible()


class BicimSayaci(QObject):
    n = 0

    def eventFilter(self, o, e):
        self.n += e.type() == QEvent.StyleChange
        return False


def ayarlar(w, d):
    """Ayarlar penceresi: her modülden açılır, tema hemen geçer, arama bulur, kısayol ve yedek saklanır."""
    w.menu_goster()
    w.menu.ayar_d.click()
    a = w.ayar_pencere
    assert a.isVisible() and a.liste.count() == a.yigin.count() == len(ayarpencere.BOLUMLER)
    sayac = BicimSayaci()
    QApplication.instance().installEventFilter(sayac)
    a._tema_sec("kagit")
    QApplication.instance().removeEventFilter(sayac)
    assert sayac.n < 4 * len(QApplication.allWidgets()), "tema değişince her parça bir iki kez biçimlenir, üst parçalarının sayısı kadar değil"
    assert not tema.KOYU and w.ayar.value("tema") == "kagit" and tema.PANEL in QApplication.instance().styleSheet()
    assert tema.FOTO_ZEMIN == tema.NOTR[0] != tema.TUVAL, "açık temada da fotoğrafın arkası nötr gri"
    cek(a, "ayarlar")
    w.menu.tema_d.click()
    assert tema.KOYU and tema.AKTIF == "obsidyen"
    w.menu.tema_d.click()
    assert tema.AKTIF == "kagit"
    a.sec("genel")
    a.ara.setText("NÖTR gri")  # büyük küçük harf ve Türkçe harf farkı aranmaz
    assert a.liste.currentRow() == 0 and a.liste.item(0).text().endswith("(1)")
    a.ara.clear()
    a.sec("ses")
    a.sec("kisayol")
    a.k_modul.setCurrentIndex(1)
    a._kisayol_goster()
    st = w.studyo
    a.k_liste.sec("Düzen/Geri al")
    a.k_liste._yaz("Ctrl+Alt+Z")
    assert st.e_geri.shortcut().toString() == "Ctrl+Alt+Z" and "Ctrl+Alt+Z" in st.e_geri.toolTip()
    a.k_liste._yaz("Ctrl+,")
    assert st.e_geri.shortcut().toString() == "Ctrl+Alt+Z", "Ayarlar'ın kısayolu başka komuta verilmez"
    w.ayar.sync()
    (uygulama.VERI / "sablon").mkdir(exist_ok=True)
    (uygulama.VERI / "sablon" / "benim.txt").write_text("a")
    (uygulama.VERI / "eklenti_izin.json").write_text("[]")
    ayarpencere.yedekle(uygulama.VERI, d / "yedek.zip")
    adlar = zipfile.ZipFile(d / "yedek.zip").namelist()
    assert "ayarlar.ini" in adlar and "sablon/benim.txt" in adlar and "eklenti_izin.json" not in adlar and "tik.png" not in adlar
    hedef = d / "yeni veri"
    ayarpencere.geri_yukle(hedef, d / "yedek.zip")
    assert (hedef / "sablon" / "benim.txt").read_text() == "a" and "kagit" in (hedef / "ayarlar.ini").read_text()
    for icerik in ({"a.txt": "a"}, {"ayarlar.ini": "", "../kacak.txt": "a"}):
        with zipfile.ZipFile(d / "kotu.zip", "w") as z:
            for ad, v in icerik.items():
                z.writestr(ad, v)
        try:
            ayarpencere.geri_yukle(hedef, d / "kotu.zip")
            assert False, "yedek olmayan dosya geri yüklendi"
        except ValueError:
            pass
    assert not (d / "kacak.txt").exists()
    a.k_liste._sifirla()
    assert st.e_geri.shortcut().toString() == "Ctrl+Z"
    a.sec("gorunum")
    a._bolumu_sifirla()
    assert tema.AKTIF == "obsidyen" and w.ayar.value("tema") is None
    w.ayar.setValue("modul_rengi", True)
    a.close()
    QTest.qWait(50)
    assert w.ayar_pencere is None
    w.bolume_git(2)
    assert tema.AKTIF_VURGU == "zumrut", "modül rengine uy"
    for i in range(len(MODULLER)):
        w.bolume_git(i)
        m = next(x.menu() for x in w.ekrandaki().menuBar().actions() if x.text().replace("&", "") == "Düzen")
        assert m.actions()[-1].shortcut().toString() == "Ctrl+,"
        y = next(x.menu() for x in w.ekrandaki().menuBar().actions() if x.text().replace("&", "") == "Yardım")
        assert y.actions()[-1].text() == "Güncellemeleri denetle...", MODULLER[i][0]
    m.actions()[-1].trigger()
    assert w.ayar_pencere.isVisible()
    w.ayar_pencere.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as gecici:
        main(Path(gecici).resolve())
