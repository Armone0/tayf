# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Yapay zekânın açık pencerede çalışması: gerçek MCP sunucusu gizli bir Tayf penceresine bağlanır. Çalıştır: python test_canli.py [görüntü klasörü]"""
import copy
import json
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image
from PyQt5.QtCore import QPointF, Qt
from PyQt5.QtGui import QColor
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QMenu, QMessageBox

import canli
import islem
import katman as K
import uygulama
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
    mcp = subprocess.Popen([*([os.environ["TAYF_EXE"]] if os.environ.get("TAYF_EXE") else [sys.executable, "uygulama.py"]), "--mcp", str(izinli)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                           env={**os.environ, "USERPROFILE": str(d)})
    havuz = ThreadPoolExecutor(1)

    def arac(ad, hata=False, **girdi):
        def f():
            mcp.stdin.write(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": ad, "arguments": girdi}}).encode() + b"\n")
            mcp.stdin.flush()
            return json.loads(mcp.stdout.readline())["result"]
        i = havuz.submit(f)
        bekle(i.done, 30)  # pencere bu sırada olay döngüsünde çalışır
        r = i.result()
        metin = r["content"][0]["text"]
        assert r["isError"] == hata and (hata or r["content"][1]["type"] == "image"), metin
        return metin

    def surum(metin):
        return re.search(r"surum: (\w{8})", metin)[1]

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
    goster = uygulama.Sayfa.show
    uygulama.Sayfa.show = lambda s: (s.setAttribute(Qt.WA_DontShowOnScreen), goster(s))
    w._sayfa_goster()
    uygulama.Sayfa.show = goster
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
        {"is": "degistir", "oge": 0, "x": 300}, {"is": "degistir", "oge": 1, "renk": "#00ff00"},
        {"is": "yazi_ekle", "metin": "Merhaba", "x": 300, "y": 1500, "en": 1600, "yuk": 400, "boy": 250}])
    assert len(p.gecmis) == n + 1 and len(p.sayfalar[0]) == 3 and p.s.katmanlar[1].vektor["dolgu"] == "#00ff00"
    if CIKTI:
        QTest.qWait(300)
        p.grab().save(str(CIKTI / "91_canli_sayfa.png"))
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
    print("tamam sayfa")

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
