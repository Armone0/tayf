# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Yapay zekânın açık pencerede çalışması: gerçek MCP sunucusu gizli bir Tayf penceresine bağlanır. Çalıştır: python testler/test_canli.py [görüntü klasörü]"""
import copy
import json
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from PyQt5.QtCore import QPointF, Qt
from PyQt5.QtGui import QColor
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QMenu, QMessageBox

import ortam  # noqa: F401  tayf/ yolunu ekler, ilk sırada kalmalı
import canli
import islem
import katman as K
import sayfa
import uygulama
from cizim import Cizim
from test_uygulama import bekle

CIKTI = Path(sys.argv[1]) if len(sys.argv) > 1 else None


def main(d):
    veri = uygulama.VERI = d / ".foto_duzenleyici"  # MCP işlemi kanalı aynı sahte ev klasöründen bulur
    im = np.full((1000, 1500, 3), (70, 90, 110), np.uint8)
    im[300:700, 500:1000] = (180, 60, 40)
    for ad in "ab":
        Image.fromarray(im).save(d / f"{ad}.jpg", quality=95)
    uyg = uygulama.uygulama()
    w = uygulama.Pencere()
    w.setAttribute(Qt.WA_DontShowOnScreen)
    w.show()
    w.konum_ac(d / "a.jpg")
    bekle(lambda: w.foto and w.tuval.resim)

    izinli = d / "izinli"
    izinli.mkdir()
    mcp = subprocess.Popen([*([os.environ["TAYF_EXE"]] if os.environ.get("TAYF_EXE") else [sys.executable, str(ortam.KOK / "uygulama.py")]), "--mcp", str(izinli)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                           env={**os.environ, "USERPROFILE": str(d), "HOME": str(d)})
    havuz = ThreadPoolExecutor(1)

    def arac(ad, hata=False, resimsiz=False, **girdi):
        def f():
            mcp.stdin.write(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": ad, "arguments": girdi}}).encode() + b"\n")
            mcp.stdin.flush()
            return json.loads(mcp.stdout.readline())["result"]
        i = havuz.submit(f)
        bekle(i.done, 30)  # pencere bu sırada olay döngüsünde çalışır
        r = i.result()
        metin = r["content"][0]["text"]
        assert r["isError"] == hata and (hata or resimsiz or r["content"][1]["type"] == "image"), metin
        return metin

    def surum(metin):
        return re.search(r"surum: (\w{8})", metin)[1]

    assert w.canli  # program açılırken menüden hemen sonra kurulur (Pencere.isin)
    assert "açık ama izin verilmemiş" in arac("pencere_bak", True), "izin varsayılan olarak kapalı"
    w.e_yapay.trigger()
    assert w.e_yapay.isChecked() and w.yapay_bilgi.isVisibleTo(w)
    uyari, QMessageBox.warning = QMessageBox.warning, lambda *a: uyarilar.append(a[-1])
    uyarilar = []
    ikinci = canli.Canli(w, veri)
    assert "başka bir Tayf" in ikinci.ac()
    ikinci.bitir()
    print("tamam izin")

    w._ayarla({**w.p, "doygunluk": 20.0, "yildiz": 4})  # adımı daha yazılmamış kullanıcı değişikliği
    m = arac("pencere_bak")
    assert "a.jpg" in m and str(d) not in m and '"doygunluk": 20.0' in m
    n, v = len(w.gecmis), surum(m)
    m = arac("pencere_duzenle", surum=v, ayar={"pozlama": 1}, maskeler=[{"yer": "konu", "ayar": {"kontrast": 20}}])
    assert w.p["pozlama"] == 1 and w.p["doygunluk"] == 20 and w.p["yildiz"] == 4 and len(w.p["maskeler"]) == 1, "kullanıcının ayarı kalır"
    assert "Yapay zekâ" in w.bildirim.yazi.text() and w.bildirim.isVisibleTo(w)
    if CIKTI:
        QTest.qWait(700)
        w.grab().save(str(CIKTI / "90_canli_foto.png"))
    w._gecmise_git(-1)
    assert w.p["pozlama"] == 0 and not w.p["maskeler"] and w.p["doygunluk"] == 20, "tek Ctrl+Z yeter"
    assert "senin değil" in arac("pencere_geri_al", True, bolum="fotograf")
    w._gecmise_git(1)
    arac("pencere_geri_al", bolum="fotograf")
    assert w.p["pozlama"] == 0 and w.p["doygunluk"] == 20
    maske = [{"yer": "konu", "ayar": {"kontrast": 20}}]
    w._ayarla({**w.p, "maskeler": [islem.resim_maskesi("Konu", np.full((10, 10), 255, np.uint8))], "kirp": {**w.p["kirp"], "kutu": [0.2, 0.2, 0.8, 1.0]}})
    ilk = v
    assert "kırpmayı değiştirmiş" in arac("pencere_duzenle", True, surum=v, maskeler=maske), "eski kareden okunan konum kullanılmaz"
    v = surum(arac("pencere_bak"))
    for _ in range(2):
        arac("pencere_duzenle", surum=v, maskeler=maske)
    assert [x["ad"] for x in w.p["maskeler"]] == ["Konu", "YZ konu"], "kullanıcının maskesi kalır, kendi maskesi üst üste binmez"
    onceki = islem.isle(w.foto["orta"], w.p)
    v = surum(arac("pencere_duzenle", surum=v, kirp={"don": 1, "yatay": True, "kutu": [0, 0, 0.5, 0.5]}))
    beklenen = np.rot90(onceki, -1)[:, ::-1]
    beklenen = beklenen[:beklenen.shape[0] // 2, :beklenen.shape[1] // 2]
    sonuc = islem.isle(w.foto["orta"], w.p)
    assert sonuc.shape == beklenen.shape and np.abs(sonuc - beklenen).mean() < 0.01, "görünen kare döner, aynalanır, kırpılır"
    # Bölge maskeleri kırpılmış, döndürülmüş ve aynalanmış karede gördüğü yere oturur
    once = islem.isle(w.foto["orta"], {**w.p, "maskeler": []})
    H, W = once.shape[:2]
    elle = [{"yer": "elips", "ad": "lamba", "kutu": [0.1, 0.5, 0.3, 0.9], "yumusak": 0, "ayar": {"pozlama": 2}},
            {"yer": "cokgen", "ad": "bayrak", "noktalar": [[0.6, 0.1], [0.9, 0.1], [0.9, 0.3], [0.6, 0.3]], "yumusak": 0, "ayar": {"pozlama": 2}},
            {"yer": "gecis", "ad": "zemin", "bas": [0.5, 1], "son": [0.5, 0.95], "ayar": {"pozlama": -2}}]
    m = arac("pencere_duzenle", surum=v, maskeler=elle, maske_sil=["konu"])
    fark = (islem.isle(w.foto["orta"], {**w.p, "maskeler": w.p["maskeler"][1:]}) - once).mean(-1)
    n = lambda x, y: fark[int(y * H), int(x * W)]
    assert n(0.2, 0.7) > 0.05 and n(0.12, 0.7) > 0.05 and n(0.2, 0.52) > 0.05 and abs(n(0.11, 0.52)) < 0.01, "elips"
    assert n(0.75, 0.2) > 0.05 and n(0.62, 0.12) > 0.05 and abs(n(0.55, 0.2)) < 0.01 and abs(n(0.75, 0.35)) < 0.01, "cokgen"
    assert n(0.5, 0.995) < -0.05 and abs(n(0.5, 0.9)) < 0.01, "gecis"
    assert [x["ad"] for x in w.p["maskeler"]] == ["Konu", "YZ lamba", "YZ bayrak", "YZ zemin"] and '"ad": "bayrak", "kimin": "senin", "kapladigi_yuzde": 6.' in m, m
    arac("pencere_duzenle", surum=v, maskeler=[{"ad": "lamba", "ayar": {"kontrast": 9}}])
    assert w.p["maskeler"][1]["ayar"]["pozlama"] == 2 and w.p["maskeler"][1]["ayar"]["kontrast"] == 9
    for kotu in ({"maske_sil": ["Konu"]}, {"maskeler": [{"yer": "elips", "ayar": {}}]}, {"maskeler": [{"ad": "yok", "ayar": {}}]}, {"maskeler": [{"yer": "konu", "kutu": [0, 0, 1, 1], "ayar": {}}]}, {"maskeler": elle[:1] * 2}):
        arac("pencere_duzenle", True, surum=v, **kotu)
    assert "kırmızı" in arac("pencere_bak", maske=2) and "1500 x 1000" in arac("pencere_bak", bolge=[0.4, 0.4, 0.6, 0.6], karsilastir=True)
    arac("pencere_bak", True, maske=9)
    for _ in range(2):
        arac("pencere_geri_al", bolum="fotograf")
    arac("pencere_duzenle", surum=v, kirp={"sifirla": True})
    assert w.p["kirp"] == islem.varsayilan()["kirp"]
    for _ in range(3):  # aynı isteğin ikincisi adım bırakmaz
        arac("pencere_geri_al", bolum="fotograf")
    w._gecmise_git(-1)
    v = ilk
    once = copy.deepcopy(w.p)
    arac("pencere_duzenle", True, surum=v, ayar={"pozlamaa": 1})
    arac("pencere_duzenle", True, surum="yanlis00", ayar={"pozlama": 1})
    menu = QMenu(w)
    menu.setAttribute(Qt.WA_DontShowOnScreen)  # başka pencere öne geçince Windows kapatmasın
    menu.popup(w.pos())
    assert "menü" in arac("pencere_duzenle", True, surum=v, ayar={"pozlama": 1})
    menu.close()
    w._ayarla({**w.p, "kirp": {**w.p["kirp"], "kutu": [0.0, 0.0, 0.2, 0.2]}})
    v = surum(arac("pencere_bak"))
    assert "Başladı" in arac("pencere_buyut", surum=v, kat=2)
    assert "süren" in arac("pencere_buyut", True, surum=v, kat=2)
    bekle(lambda: w.yol.name == "a_2x.jpg" and w.foto, 60)
    m = arac("pencere_bak")
    assert "a_2x.jpg, 600 x 400" in m and surum(m) != v, m
    w.konum_ac(d / "b.jpg")
    bekle(lambda: w.yol.name == "b.jpg")
    assert "başka bir fotoğrafa" in arac("pencere_duzenle", True, surum=v, ayar={"pozlama": 1})
    assert once["pozlama"] == 0 and w.p["pozlama"] == 0
    print("tamam foto")

    assert "açık belge yok" in arac("pencere_bak", True, bolum="sayfa")
    goster = sayfa.Sayfa.show
    sayfa.Sayfa.show = lambda s: (s.setAttribute(Qt.WA_DontShowOnScreen), goster(s))
    w._sayfa_goster()
    del sayfa.Sayfa.show
    p = w.sayfa
    p.katman_ekle(K.sekil_katmani("Çerçeve", "dikdortgen", QPointF(200, 200), QPointF(1200, 1200), 6, True, QColor("#336699")))
    p.katman_ekle(K.sekil_katmani("Kilitli", "elips", QPointF(1500, 200), QPointF(2200, 900), 6, True, QColor("#993333")))
    p.s.katmanlar[1].kilit = True
    p.adim()
    m = arac("pencere_bak", bolum="sayfa")
    assert '"ad": "Çerçeve"' in m
    n, v = len(p.gecmis), surum(m)
    assert "kilitli" in arac("pencere_degistir", True, surum=v, islemler=[{"is": "sil", "oge": 0}, {"is": "sil", "oge": 1}])
    assert "izin yok" in arac("pencere_degistir", True, surum=v, islemler=[{"is": "sekle_foto", "oge": 0, "yol": str(d / "a.jpg")}])
    assert len(p.gecmis) == n and len(p.s.katmanlar) == 2, "hatalı istek hiçbir şey değiştirmez"
    m = arac("pencere_degistir", surum=v, islemler=[
        {"is": "degistir", "oge": 0, "x": 300, "en": 700, "yuk": 200}, {"is": "degistir", "oge": 1, "renk": "#00ff00"},
        {"is": "yazi_ekle", "metin": "Merhaba", "x": 300, "y": 1500, "en": 1600, "yuk": 400, "boy": 250}])
    assert len(p.gecmis) == n + 1 and len(p.sayfalar[0]) == 3 and p.s.katmanlar[1].vektor["dolgu"] == "#00ff00"
    if CIKTI:
        QTest.qWait(300)
        p.grab().save(str(CIKTI / "91_canli_sayfa.png"))
    r = canli.yapay.cerceve(p.s.katmanlar[0])
    assert max(abs(r.x() - 300), abs(r.y() - 199), abs(r.width() - 700), abs(r.height() - 200)) <= 1.5, "şekil iki yönde ayrı esner"
    assert "değişmiş" in arac("pencere_degistir", True, surum=v, islemler=[{"is": "sil", "oge": 0}])
    assert surum(arac("pencere_bak", bolum="sayfa")) == surum(m), "kimse dokunmadıysa sürüm aynı kalır"
    arac("pencere_geri_al", bolum="sayfa")
    assert len(p.s.katmanlar) == 2 and p.s.katmanlar[1].vektor["dolgu"] == "#993333"
    p.s.tut = "tasi"
    assert "çizim yapıyor" in arac("pencere_degistir", True, surum=v, islemler=[{"is": "sil", "oge": 0}])
    p.s.tut = None
    p.sayfaya_git(-1)
    assert "ana sayfa" in arac("pencere_bak", True, bolum="sayfa")
    p.sayfaya_git(0)
    v = surum(arac("pencere_bak", bolum="sayfa"))
    w.menu_goster()
    assert surum(arac("pencere_bak")) == v, "ana menüdeyken en son modüle bakılabilir"
    assert "ana menüsünden Ulukayın" in arac("pencere_degistir", True, surum=v, islemler=[{"is": "sil", "oge": 0}]), "görünmeyen iş değiştirilmez"
    assert "ana menüsünden Ayzıt" in arac("pencere_duzenle", True, surum=canli.foto_surumu(w), ayar={"pozlama": 1})
    w.bolume_git(3)
    print("tamam sayfa")

    # Umay: şablon, palet, hareket tek adımda; öteki araçlar da tanır
    from tasarimciz import Tasarim
    Tasarim.show, goster = lambda s, g=Tasarim.show: (s.setAttribute(Qt.WA_DontShowOnScreen), g(s)), Tasarim.show
    w.bolume_git(7)
    Tasarim.show = goster
    u = w.tasarim
    v = surum(arac("pencere_bak", bolum="tasarim"))
    n = len(u.gecmis)
    m = arac("pencere_tasarim", True, surum=v, islemler=[{"is": "sablon", "ad": "İndirim"}, {"is": "marka", "ad": "yok"}])
    assert "marka yok" in m and len(u.gecmis) == n and not u.s.katmanlar, "hatalı istek hiçbir şey değiştirmez"
    m = arac("pencere_tasarim", surum=v, islemler=[{"is": "sablon", "ad": "Yolculuk"}, {"is": "palet", "ad": "Deniz"}, {"is": "oge", "ad": "Kedi", "x": 300, "y": 1300, "boy": 200},
                                                   {"is": "yazi_takimi", "ad": "Not", "x": 540, "y": 900, "en": 600}, {"is": "yazi_tipleri", "baslik": "Oswald", "metin": "Lora"},
                                                   {"is": "hareket", "giris": "Yükselme", "sayfa_suresi": 3, "gecis": "Solma"}, {"is": "sayfa", "ne": "cogalt"}, {"is": "zemin", "renk": "#112233"},
                                                   {"is": "desen", "ad": "Keten"}, {"is": "boyut", "en": 1080, "yuk": 1080}])
    assert len(u.gecmis) == n + 1 and len(u.sayfalar) == 2 and u.yer == 1 and (u.s.w, u.s.h, u.bilgi["sure"], u.bilgi["gecis"]) == (1080, 1080, 3.0, 1)
    assert '"hareket"' in m and "Sayfa 2/2" in m and {k.yazi["font"] for k in u.s.katmanlar if k.yazi} == {"Oswald", "Lora"}
    i = next(i for i, k in enumerate(u.s.katmanlar) if k.yazi)
    arac("pencere_degistir", surum=surum(m), islemler=[{"is": "degistir", "oge": i, "metin": "Yeni söz"}])
    assert u.s.katmanlar[i].yazi["metin"] == "Yeni söz" and u.s.katmanlar[i].hareket
    arac("pencere_geri_al", bolum="tasarim")
    arac("pencere_geri_al", bolum="tasarim")
    assert not u.s.katmanlar and len(u.sayfalar) == 1 and (u.s.w, u.s.h) == (1080, 1350)
    print("tamam tasarim")

    # Akana: çizer, bağlar, dizer; kullanıcının tahtası, seçimi ve kilidi korunur
    from tahtaciz import TahtaPenceresi
    assert "açık tahta yok" in arac("pencere_bak", True, bolum="tahta")
    TahtaPenceresi.show, goster = lambda s, g=TahtaPenceresi.show: (s.setAttribute(Qt.WA_DontShowOnScreen), g(s)), TahtaPenceresi.show
    w.bolume_git(8)
    TahtaPenceresi.show = goster
    q = w.tahta
    assert w.e_yapay in q.arac_menu.actions()
    if not q.b:
        q.yeni()

    def tahta(hata=False, islemler=(), resimsiz=False):
        return arac("pencere_tahta", hata, resimsiz, surum=surum(arac("pencere_bak", resimsiz=True)), islemler=list(islemler))
    bul = lambda metin: next(o for o in q.b.ogeler if o.metin == metin)
    m = arac("pencere_bak", resimsiz=True)  # en son bu modül açıldı
    assert "Açık Akana tahtası" in m and "Tahta boş" in m
    n, v = len(q.gecmis), surum(m)
    m = tahta(islemler=[
        {"is": "sekil", "ad": "bas", "x": 0, "y": 0, "en": 200, "yuk": 80, "metin": "Sipariş geldi", "dolgu": "#bfe3c8"},
        {"is": "sekil", "ad": "karar", "tur": "baklava", "x": 900, "y": 40, "en": 240, "yuk": 150, "metin": "Stokta var mı?"},
        {"is": "sekil", "ad": "evet", "x": 30, "y": 500, "en": 200, "yuk": 80, "metin": "Kargola"}, {"is": "sekil", "ad": "hayir", "x": 60, "y": 520, "en": 200, "yuk": 80, "metin": "Tedarik et"},
        {"is": "ok", "bas": "bas", "son": "karar", "dik": True}, {"is": "ok", "bas": "karar", "son": "evet", "metin": "Evet", "dik": True}, {"is": "ok", "bas": "karar", "son": "hayir", "metin": "Hayır", "dik": True},
        {"is": "ok", "bas": "hayir", "son": "karar"}])
    assert len(q.gecmis) == n + 1 and len(q.b.ogeler) == 8 and '"ad": "karar"' in m and "kısmen üst üste" in m, m
    assert "Yapay zekâ" in q.bildirim.yazi.text() and "değişmiş" in arac("pencere_tahta", True, surum=v, islemler=[{"is": "zemin", "renk": "#ffffff"}])
    m = tahta(islemler=[{"is": "diz", "bicim": "akis"}, {"is": "cerceve", "metin": "Sipariş", "icine": [str(o.id) for o in q.b.ogeler]}])
    a, k, e, h = map(bul, ("Sipariş geldi", "Stokta var mı?", "Kargola", "Tedarik et"))
    assert a.y + a.h < k.y and k.y + k.h < min(e.y, h.y) and abs(e.y - h.y) < 1 and (e.x + e.w < h.x or h.x + h.w < e.x), "geri dönen ok olsa da basamak basamak"
    assert "üst üste" not in m and all(o.bas and o.son for o in q.b.ogeler if o.tur == "ok")
    if CIKTI:
        QTest.qWait(300)
        q.grab().save(str(CIKTI / "93_canli_tahta.png"))
    c = bul("Sipariş")
    m = tahta(islemler=[{"is": "degistir", "no": str(c.id), "x": c.x + 500}, {"is": "degistir", "no": str(a.id), "metin": "Yeni sipariş", "dolgu": "", "boy": 30, "baglanti": f"oge:{e.id}"},
                        {"is": "not", "ad": "n1", "x": -600, "y": 0, "metin": "Uzun bir not " * 30}, {"is": "not", "x": -650, "y": 900, "metin": "İkinci"}, {"is": "yazi", "ad": "y", "x": -600, "y": -200, "metin": "Notlar", "boy": 44, "hiza": "orta"},
                        {"is": "hazir_sekil", "sekil": "Ampul", "ad": "ampul", "x": -900, "y": 0, "en": 180}, {"is": "cizgi", "kapali": True, "noktalar": [[-900, 500], [-700, 500], [-800, 350]], "dolgu": "#f8dd9e"},
                        {"is": "ok", "bas": "ampul", "son": "n1"}, {"is": "ok", "noktalar": [[-900, 800], [-700, 700], [-680, 900]], "uc_bas": "daire"}])
    a2, not1, yazi = bul("Yeni sipariş"), next(o for o in q.b.ogeler if o.metin.startswith("Uzun")), bul("Notlar")
    assert abs(a2.x - a.x - 500) < 1 and not a2.dolgu and a2.adres == f"oge:{e.id}" and not1.h > 200 and abs(yazi.x + 600) < 0.01 and yazi.hiza == "orta", "çerçevenin içindekiler de gelir"
    m = tahta(islemler=[{"is": "hizala", "nolar": [str(not1.id), str(bul("İkinci").id)], "kenar": "sol"}, {"is": "sirala", "nolar": [str(yazi.id)], "yer": "on"}])
    assert bul("İkinci").x == bul(not1.metin).x and q.b.ogeler[-1].metin == "Notlar"
    q.s.sec((a2.id,))
    m = arac("pencere_bak", bolum="tahta", bolge=[0.4, 0, 1, 1])
    assert '"secili": true' in m and "Yeni sipariş" in m and "Notlar" not in m and "Kullanıcının ekranında görünen yer" in m
    q.kilitle()
    q.s.sec(())
    n, once, no = len(q.gecmis), q.b, str(a2.id)
    for kotu, soz in (({"is": "sil", "nolar": [no]}, "kilitlemiş"), ({"is": "tasi", "nolar": [str(c.id)], "dx": 5, "dy": 0}, "kilitlemiş"), ({"is": "degistir", "no": no, "metin": "x"}, "kilitlemiş"), ({"is": "sil", "nolar": ["9999"]}, "Öğe yok"),
                      ({"is": "ok", "bas": no}, "iki ucu"), ({"is": "ok", "bas": no, "son": no}, "aynı şekilden"), ({"is": "cerceve", "metin": "A", "x": 1}, "icine"), ({"is": "degistir", "no": str(c.id), "dolgu": "#ffffff"}, "işe yaramaz"),
                      ({"is": "sekil", "x": 0, "y": 0, "en": 50, "yuk": 50, "dolgu": "yeşil"}, "rrggbb"), ({"is": "degistir", "no": str(e.id), "baglanti": "dosya:C:\\a.exe"}, "https"), ({"is": "degistir", "no": str(e.id), "baglanti": "javascript:1"}, "https"),
                      ({"is": "resim", "yol": str(d / "a.jpg"), "x": 0, "y": 0, "en": 100}, "izin yok"), ({"is": "yok"}, "şunlardan biri")):
        assert soz in tahta(True, [{"is": "zemin", "renk": "#22252b"}, kotu]), kotu
    assert len(q.gecmis) == n and q.b == once, "biri hatalıysa hiçbiri uygulanmaz"
    assert "Akana'nın" in arac("pencere_degistir", True, surum=surum(arac("pencere_bak")), islemler=[{"is": "sil", "oge": 0}])
    Image.fromarray(im).save(izinli / "c.jpg")
    q.s.yazmaya_basla(q.s.oge(e.id))
    assert "yazıyor" in tahta(True, [{"is": "zemin", "renk": "#22252b"}])
    q.s.yazmayi_bitir()
    m = tahta(islemler=[{"is": "resim", "yol": "c.jpg", "x": 3000, "y": 0, "en": 300}, {"is": "hazir_tahta", "tahta": "Zihin haritası"}, {"is": "zemin", "renk": "#22252b"}])
    assert next(o for o in q.b.ogeler if o.resim).h == 200 and bul("Dal 1").x > 3300 and bul("Kargola").cizgi != e.cizgi
    if CIKTI:
        q.s.sigdir()
        q.grab().save(str(CIKTI / "94_canli_tahta.png"))
    arac("pencere_geri_al", bolum="tahta")
    assert q.b == once
    assert "senin değil" in arac("pencere_geri_al", True, bolum="tahta"), "kilitleme kullanıcınındı"
    # Tahta boş değilken dağınık notlar: kalemle çizilen iz yerinde kalır
    import tahta as T
    q._baslat(T.Belge((*(T.Oge(i, "kutu", (i * 137) % 700, (i * 211) % 600, 200, 200, metin=f"N{i}", kagit=True, dolgu="#f8dd9e") for i in range(1, 9)),
                       T.noktali(T.Oge(20, "kalem"), [(0, 0), (50, 80), (90, 20)]))), "Dağınık")
    m = tahta(islemler=[{"is": "diz", "bicim": "izgara", "sutun": 4}])
    N = [o for o in q.b.ogeler if o.kagit]
    assert len({o.x for o in N}) == 4 and len({o.y for o in N}) == 2 and q.b.ogeler[-1].x == 0 and "ile" not in m.split("Denetle:")[-1].replace("20 ile", "").replace("ile 20", "")
    q.kayitli = q.b
    print("tamam tahta")

    # Ülgen ve Tulpar: kullanıcının düz yazısı, resmi ve ayar katmanı dururken
    assert "Ülgen boş" in arac("pencere_bak", True, bolum="studyo")
    for bolum in ("studyo", "cizim"):
        sinif = {"studyo": K.Studyo, "cizim": Cizim}[bolum]
        goster = sinif.show
        sinif.show = lambda s, g=goster: (s.setAttribute(Qt.WA_DontShowOnScreen), g(s))
        w.bolume_git(("studyo", "cizim").index(bolum) + 1)
        del sinif.show
        q = getattr(w, bolum)
        q.belge_ac(1000, 800, [K.Katman("Fotoğraf", 500, 400, K.qimage(np.full((800, 1000, 3), (90, 120, 160), np.uint8)))], "deneme")
        q.yazi_ekle({"metin": "Benim yazım", "font": "Segoe UI", "boy": 60, "renk": "#ffffff", "kalin": True, "italik": False}, QPointF(500, 100))
        if bolum == "studyo":
            q.ayar_ekle("isik")
        n, m = len(q.gecmis), arac("pencere_bak", bolum=bolum)
        assert "Benim yazım" in m and (bolum == "cizim" or '"tur": "ayar"' in m), m
        v, taban_ = surum(m), len(q.s.katmanlar)
        islemler = [{"is": "yazi_ekle", "metin": "Uzunca bir başlık satırı", "x": 100, "y": 300, "en": 400, "yuk": 300, "boy": 80, "renk": "#ffcc00", "hiza": "orta"},
                    {"is": "sekil_ekle", "x": 50, "y": 650, "en": 200, "yuk": 100, "renk": "#ff0000", "gecis": "#0000ff"},
                    {"is": "yol_ekle", "d": "M 700 500 L 900 500 V 700 H 700 Z M 750 550 L 750 650 L 850 650 L 850 550 Z", "dolgu": "#00ff00", "katman_adi": "Halka", "opaklik": 100},
                    {"is": "yol_ekle", "d": "M600,300 C650,200 750,200 800,300 Q 850 400 900,300", "cizgi": "#ffffff", "kalinlik": 8},
                    {"is": "qr_ekle", "metin": "https://ornek.com/ş", "x": 20, "y": 20, "boy": 200}]
        if bolum == "studyo":
            islemler += [{"is": "degistir", "oge": 1, "efekt": {"golge": {"guc": 90}}, "karisim": "Ekran (aç)"}, {"is": "degistir", "oge": 2, "ayar": {"parlaklik": -30}},
                         {"is": "ayar_ekle", "tur": "renk", "ayar": {"doygunluk": -100}, "oge": 0}]
        arac("pencere_degistir", surum=v, islemler=islemler)
        L = q.s.katmanlar
        assert len(q.gecmis) == n + 1 and len(L) == taban_ + len(islemler) + 1 - 2 * (bolum == "studyo")
        y = next(k for k in L if k.yazi and "Uzunca" in k.yazi["metin"])
        r = canli.yapay.cerceve(y)
        assert type(y) is K.Katman and "\n" in y.yazi["metin"] and "en" not in y.yazi and r.x() >= 60 and r.right() <= 540 and abs(r.center().x() - 300) < 2 and abs(r.y() - 300) < 2
        assert "Halka" in [k.ad for k in L]
        im = K.birlestir(L, 1000, 800)
        assert cv2.QRCodeDetector().detectAndDecode(K.dizi(im)[:240, :240, :3].copy())[0] == "https://ornek.com/ş"
        assert len({k.grup for k in L if k.ad.startswith("QR")}) == 1 and any(k.grup for k in L) == (bolum == "cizim")
        assert im.pixelColor(720, 520).name() == "#00ff00" and im.pixelColor(800, 600).name() != "#00ff00", "içteki kare deliktir"
        if bolum == "studyo":
            assert L[1].ayar["doygunluk"] == -100 and L[1].kirp and L[2].stil["golge"]["guc"] == 90 and L[2].karisim == "Ekran (aç)" and L[3].ayar["parlaklik"] == -30
            c = im.pixelColor(20, 20)
            assert max(c.red(), c.green(), c.blue()) - min(c.red(), c.green(), c.blue()) <= 2, "alttaki fotoğraf renksiz"
        geri = K.proje_oku(__import__("io").BytesIO(K.proje_bayt(1000, 800, L)), q.METIN if bolum == "cizim" else K.Katman)[2]
        assert canli.yapay.cerceve(next(k for k in geri if k.yazi and "Uzunca" in k.yazi["metin"])) == r, "kaydedip açınca yerinde"
        if CIKTI:
            QTest.qWait(300)
            q.grab().save(str(CIKTI / f"92_canli_{bolum}.png"))
        assert "değişmiş" in arac("pencere_degistir", True, surum=v, islemler=[{"is": "sil", "oge": 0}])
        v = surum(arac("pencere_bak"))  # en son bu pencere kullanıldı
        n = len(q.gecmis)
        yazi = next(i for i, k in enumerate(L) if k is y)
        for kotu in ([{"is": "sil", "oge": i} for i in range(len(L)) if not L[i].kirp], [{"is": "yol_ekle", "d": "M 0 0 l 5 5", "dolgu": "#ffffff"}],
                     [{"is": "yol_ekle", "d": "M 0 0 L 5", "dolgu": "#ffffff"}], [{"is": "yol_ekle", "d": "M 0 0 L 5 5"}], [{"is": "degistir", "oge": yazi, "en": 900}],
                     [{"is": "degistir", "oge": yazi, "hiza": "sol"}], [{"is": "degistir", "oge": 0, "ayar": {"kontrast": 5}}], [{"is": "degistir", "oge": 0, "renk": "#ffffff"}],
                     [{"is": "ayar_ekle", "tur": "isik", "ayar": {"ton": 5}}], [{"is": "arka_plan_gizle", "oge": yazi}],
                     *([[{"is": "degistir", "oge": 0, "karisim": "Fark"}]] if bolum == "cizim" else [[{"is": "degistir", "oge": 1, "x": 5}]])):
            arac("pencere_degistir", True, surum=v, islemler=kotu)
        assert len(q.gecmis) == n and len(q.s.katmanlar) == len(L)
        arac("pencere_geri_al", bolum=bolum)
        assert len(q.s.katmanlar) == taban_ and "senin değil" in arac("pencere_geri_al", True, bolum=bolum)
        q.kayitli = q.sira
        print("tamam", bolum)

    # Korkut
    def muzik(ad, hata=False, **girdi):
        return arac(ad, hata, resimsiz=True, **girdi)
    assert "açık müzik yok" in muzik("pencere_muzik_bak", True)
    w.ayar.setValue("ornek_sarki", 1)
    w._muzik_goster()
    q = w.muzik
    bekle(q.isVisible)
    v = surum(muzik("pencere_muzik_bak"))
    assert "Darbuka düm" in muzik("pencere_muzik_bak", liste="sesler") and "Sofyan" in muzik("pencere_muzik_bak", liste="ritimler") and "oda, Oda" in muzik("pencere_muzik_bak", liste="efektler")
    islemler = [{"is": "proje", "tempo": 92, "gam": "Hicaz", "kok": 2}, {"is": "desen_ekle", "ad": "Usulüm", "olcu": 2}, {"is": "ritim", "desen": "Usulüm", "grup": "Usul", "ad": "Sofyan (4/4)"},
                {"is": "kanal_ekle", "ses": "Ney", "ad": "Neyim", "duzey": 70}, {"is": "desen_ekle", "ad": "Ezgim", "olcu": 2}, {"is": "notalar", "desen": "Ezgim", "kanal": "Neyim", "notalar": [[0, 1, 74], [1, 1, 75, 90], [2, 2, 78]]},
                {"is": "parca", "desen": "Usulüm", "iz": 1, "bas": 1, "olcu": 8}, {"is": "parca", "desen": "Ezgim", "iz": 2, "bas": 3, "olcu": 4}, {"is": "efekt_ekle", "iz": 0, "tur": "oda", "ayar": {"sure": 40}},
                {"is": "sahne_kutu", "satir": 1, "sutun": 1, "desen": "Usulüm"}]
    m = muzik("pencere_muzik_degistir", surum=v, islemler=islemler)
    assert q.v["tempo"] == 92 and q.v["gam"] == [2, "Hicaz"] and len(q.v["parcalar"]) == 2 and [e["tur"] for e in q.v["mikser"][0]["efekt"]] == ["oda", "sinir"] and "Neyim" in m
    assert "[1,1,75,90]" in muzik("pencere_muzik_bak", desen="Ezgim")
    assert "değişmiş" in muzik("pencere_muzik_degistir", True, surum=v, islemler=islemler[:1])
    # makam, otomasyon, denetçi, sahne
    v = surum(muzik("pencere_muzik_bak"))
    assert "Hicaz: karar La" in muzik("pencere_muzik_bak", liste="makamlar") and "tur=efekt iz=0 sira=1 (Oda)" in muzik("pencere_muzik_bak", liste="hedefler")
    n, d = len(q.v["parcalar"]), {"tur": "kanal", "kim": "Neyim", "ayar": "duzey"}
    m = muzik("pencere_muzik_degistir", surum=v, islemler=[
        {"is": "makam", "ad": "Uşşak", "uyarla": True}, {"is": "notalar", "desen": "Ezgim", "kanal": "Neyim", "notalar": [[3, 1, 71]], "ekle": True},
        {"is": "otomasyon", "hedef": d, "noktalar": [[0, 0], [8, 100]]}, {"is": "otomasyon", "hedef": {**d, "ayar": "pan"}, "desen": "Ezgim", "bicim": "Dalga", "yinele": 4, "en_az": -50, "en_cok": 50},
        {"is": "denetci_ekle", "tur": "lfo", "ad": "Salla", "ayar": {"bicim": "Kare"}}, {"is": "denetci_bagla", "denetci": "Salla", "hedef": {"tur": "iz", "iz": 0, "ayar": "duzey"}, "en_az": 40, "en_cok": 60},
        {"is": "sahne_kutu", "satir": 2, "sutun": 2, "desen": "Ezgim", "bitince": "Dur"}, {"is": "sahne", "sutun": 2, "ad": "Nakarat", "baslama": "Vuruş başında"}])
    ezgi, oto = next(x for x in q.v["desenler"] if x["ad"] == "Ezgim"), q.v["desenler"][-1]
    assert q.v["gam"] == [9, "Uşşak makamı"] and "Nakarat" in m and "Salla, lfo" in m
    assert ezgi["nota"][str(q.v["kanallar"][-1]["id"])][-1][5] < 0, "Uşşakta si tuşu koma kadar pestir"
    assert oto["oto"][0]["nokta"] == [[0, 0, 0], [768, 0.8, 0]] and len(q.v["parcalar"]) == n + 1 and min(y for _, y, _ in ezgi["oto"][0]["nokta"]) == 0.25
    dizi = [{"is": "sahne_duzene", "sira": [[1, 2], [2, 4]], "ad": "Sahneden"}, {"is": "otomasyon_sil", "hedef": d}, {"is": "denetci_sil", "denetci": "Salla"}]
    muzik("pencere_muzik_degistir", surum=surum(m), islemler=dizi)
    assert q.v["duzenler"][q.v["duzen"]]["ad"] == "Sahneden" and [(p["iz"], p["uzun"]) for p in q.v["parcalar"]] == [(0, 768), (1, 1536)] and not q.v["denetim"] and oto["id"] not in [x["id"] for x in q.v["desenler"]]
    muzik("pencere_geri_al", bolum="muzik")
    muzik("pencere_geri_al", bolum="muzik")
    v, n = surum(muzik("pencere_muzik_bak")), len(q.gecmis)
    for kotu in ({"is": "makam", "ad": "Yok böyle"}, {"is": "makam", "ad": "Benim", "aralik": [9, 9, 9]}, {"is": "otomasyon", "hedef": {**d, "ayar": "yok"}, "bicim": "Dalga"}, {"is": "otomasyon", "hedef": d, "noktalar": [[0, 900]]},
                 {"is": "denetci_ekle", "tur": "formul", "formul": "__import__('os')"}, {"is": "sahne_duzene", "sira": [[7, 1]]}, {"is": "kanal_ekle", "ses": "Yok böyle ses"}, {"is": "notalar", "desen": "Ezgim", "kanal": "Neyim", "notalar": [[99, 1, 60]]}, {"is": "parca", "desen": "Ezgim", "iz": 2, "bas": 4},
                 {"is": "efekt_ekle", "iz": 1, "tur": "oda", "ayar": {"yok": 1}}, {"is": "desen", "desen": "Yok"}, {"is": "adimlar", "desen": "Usulüm", "kanal": "Neyim", "adimlar": "xyz"}, {"is": "ne"}):
        muzik("pencere_muzik_degistir", True, surum=v, islemler=[{"is": "proje", "tempo": 60}, kotu])
    assert len(q.gecmis) == n and q.v["tempo"] == 92, "biri hatalıysa hiçbiri uygulanmaz"
    muzik("pencere_geri_al", bolum="muzik")
    assert q.v["tempo"] == 120 and "senin değil" in muzik("pencere_geri_al", True, bolum="muzik")
    q.kayitli = q.gecmis[q.sira]
    print("tamam muzik")

    w.e_yapay.trigger()
    assert "izin verilmemiş" in arac("pencere_bak", True) and w.yapay_bilgi.isHidden(), "izin kapanınca ulaşılamaz"
    w.e_yapay.trigger()
    p.kayitli = p.sira
    w.close()
    assert "Tayf açık değil" in arac("pencere_bak", True)
    QMessageBox.warning = uyari
    assert not uyarilar, uyarilar
    mcp.stdin.close()
    assert mcp.wait(20) == 0
    print("tamam kapanış")
    del uyg


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as gecici:
        main(Path(gecici).resolve())
