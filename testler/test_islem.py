# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Çalıştır: python testler/test_islem.py [test adı...]   Hız ölçümü: python test_islem.py hiz"""
import copy
import io
import json
import math
import struct
import sys
import tempfile
import time
import zlib
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageCms

import ortam  # noqa: F401  tayf/ yolunu ekler, ilk sırada kalmalı
import dosya
import islem as I


def ornek(w=1200, h=800):
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    im = np.dstack([x / w, y / h, 0.5 + 0.4 * np.sin(x / 37) * np.cos(y / 29)])
    return (im * 255).astype(np.uint8)


def ayarli(**k):
    p = I.varsayilan()
    p.update(k)
    return p


IM = ornek()
F = IM.astype(np.float32) / 255
GRI = np.full((300, 400, 3), 128, np.uint8)


def test_notr():
    assert np.array_equal(I.sekiz_bit(I.isle(IM, I.varsayilan())), IM)


def test_yonler():
    ort = F.mean()
    for k in ("pozlama", "golge", "parlak", "beyaz", "siyah"):
        d = 1 if k == "pozlama" else 60
        assert I.isle(IM, ayarli(**{k: d})).mean() > ort + 0.005, k
        assert I.isle(IM, ayarli(**{k: -d})).mean() < ort - 0.005, k
    for k in ("kontrast", "sis"):
        assert I.isle(IM, ayarli(**{k: 60})).std() > F.std(), k
    c = I.isle(GRI, ayarli(sicaklik=50))
    assert c[..., 0].mean() > c[..., 2].mean()
    c = I.isle(GRI, ayarli(ton=50))
    assert c[..., 1].mean() < c[..., 0].mean()
    c = I.isle(IM, ayarli(doygunluk=-100))
    assert np.ptp(c, axis=2).max() < 0.01
    c = I.isle(GRI, ayarli(vinyet=-80))
    assert c[0, 0, 0] < c[150, 200, 0] - 0.1
    for k in ("doku", "netlik", "keskinlik"):
        assert cv2.Laplacian(I.isle(IM, ayarli(**{k: 80})), cv2.CV_32F).std() > cv2.Laplacian(F, cv2.CV_32F).std(), k
    gurultulu = np.clip(GRI + np.random.default_rng(0).normal(0, 12, GRI.shape), 0, 255).astype(np.uint8)
    assert I.isle(gurultulu, ayarli(gren_azalt=80)).std() < 0.5 * (gurultulu / 255).std()
    assert I.isle(GRI, ayarli(gren=50)).std() > 0.01


def test_tekduze_tonlar():
    """Uç ayarlarda bile daha açık giriş daha koyu çıkmamalı."""
    rampa = np.repeat(np.repeat(np.arange(256, dtype=np.uint8), 4)[None, :, None], 3, 2).repeat(50, 0)
    for k in ("kontrast", "beyaz", "siyah"):
        for d in (-100, 100):
            c = I.isle(rampa, ayarli(**{k: d}))[25, :, 0]
            assert (np.diff(c) >= -1e-4).all(), (k, d)


def test_hsl_yalniz_kendi_rengi():
    im = np.zeros((40, 80, 3), np.uint8)
    im[:, :40], im[:, 40:] = (200, 30, 30), (30, 30, 200)
    c = I.sekiz_bit(I.isle(im, ayarli(hsl_d0=-100)))
    assert np.ptp(c[20, 10].astype(int)) < 5 and np.abs(c[20, 60].astype(int) - im[20, 60]).max() <= 1


def test_egri():
    p = I.varsayilan()
    p["egri"]["rgb"] = [[0, 0], [0.5, 0.8], [1, 1]]
    assert abs(I.isle(GRI, p)[0, 0, 0] - 0.8) < 0.01


def test_egri_tasma_yapmaz():
    n = [[0, 0.1], [0.3, 0.9], [0.5, 0.9], [0.7, 0.2], [1, 1]]
    x = np.linspace(0, 1, 501)
    y = I.egri_deger(n, x)
    assert np.allclose(I.egri_deger(n, np.array([q[0] for q in n])), [q[1] for q in n])
    assert y.max() <= 1 + 1e-9 and y.min() >= 0.1 - 1e-9 and (np.diff(y[:151]) >= -1e-9).all()
    assert np.allclose(I.egri_deger(I.DUZ_EGRI, x), x)


def test_maskeler():
    for tur in ("firca", "dogrusal", "dairesel"):
        p = I.varsayilan()
        m = I.yeni_maske(tur, (0.25, 0.33))
        if tur == "firca":
            m["vuruslar"] = [{"n": [[0.25, 0.33], [0.3, 0.33]], "r": 0.05, "y": 0.5, "sil": False}]
        if tur == "dogrusal":
            m["a"], m["b"] = [0.2, 0.33], [0.6, 0.33]
        m["ayar"]["pozlama"] = 1
        p["maskeler"] = [m]
        fark = np.abs(I.isle(IM, p) - F).max(2)
        assert fark[396, 220:300].max() > 0.05 and fark[:, 1000:].max() < 0.003, tur
        m["ters"] = True
        fark = np.abs(I.isle(IM, p) - F).max(2)
        assert fark[396, 1100] > 0.05, tur
    m = I.yeni_maske("firca")
    v = {"n": [[0.3, 0.3]], "r": 0.05, "y": 0.3, "sil": False}
    m["vuruslar"] = [v, {**v, "sil": True, "r": 0.1}]
    M, b = I.donusum(1200, 800, I.varsayilan())
    assert I.maske_ciz(m, M, b, (1200, 800)).max() < 0.1


def test_duz_maske_egrisi():
    """Eğrisi elle düz çizgiye getirilmiş maske, eğrisiz maskeyle aynıdır."""
    p = ayarli()
    p["maskeler"] = [I.yeni_maske("dairesel")]
    p["maskeler"][0]["ayar"]["pozlama"] = 1
    a = I.isle(ornek(60, 40), p)
    p["maskeler"][0]["egri"] = {k: [[0, 0], [1, 1]] for k in ("rgb", "r", "g", "b")}
    assert np.array_equal(a, I.isle(ornek(60, 40), p))


def test_maske_fotografla_doner():
    p = I.varsayilan()
    p["maskeler"] = [I.yeni_maske("dairesel", (0.2, 0.2))]
    p["maskeler"][0]["ayar"]["pozlama"] = 2
    once = I.isle(IM, p)
    I.dondur(p, 1)
    assert np.abs(I.isle(IM, p) - np.rot90(once, -1)).max() < 0.01


def test_geometri():
    p = I.varsayilan()
    p["kirp"]["kutu"] = [0.1, 0.2, 0.6, 0.9]
    beklenen = I.isle(IM, p)
    islemler = [("d", 1), ("yatay", 0), ("d", 1), ("dikey", 0), ("d", -1), ("yatay", 0), ("d", -1)]
    for ad, yon in islemler:
        if ad == "d":
            I.dondur(p, yon)
            beklenen = np.rot90(beklenen, -yon)
        else:
            I.cevir(p, ad)
            beklenen = beklenen[:, ::-1] if ad == "yatay" else beklenen[::-1]
        assert np.abs(I.isle(IM, p) - beklenen).max() < 0.01, ad
    # Ufuk düzeltmede köşelerde boşluk kalmamalı
    p = I.varsayilan()
    p["kirp"]["aci"] = 17
    M, (W, H) = I.donusum(1200, 800, p)
    k = np.linalg.inv(M) @ np.array([[0, W - 1, 0, W - 1], [0, 0, H - 1, H - 1], [1, 1, 1, 1]])
    assert k[0].min() > -1 and k[0].max() < 1200 and k[1].min() > -1 and k[1].max() < 800


def test_perspektif():
    p = I.varsayilan()
    p["kirp"].update(dikey_p=70.0, yatay_p=-45.0, aci=6.0)
    M, (W, H) = I.donusum(1200, 800, p)
    for x, y in ((0, 0), (W - 1, 0), (0, H - 1), (W - 1, H - 1), (W / 2, 0), (0, H / 2)):  # boş köşe kalmamalı
        q = I.tasi(np.linalg.inv(M), x, y)
        assert -1 < q[0] < 1200 and -1 < q[1] < 800
    # dikey artı: yukarı doğru daralan bina düzelir, üst taraf genişler
    p2 = I.varsayilan()
    p2["kirp"]["dikey_p"] = 50.0
    M = I.donusum(1200, 800, p2)[0]
    gen = [I.tasi(M, 700, y)[0] - I.tasi(M, 500, y)[0] for y in (100, 700)]
    assert gen[0] > gen[1] * 1.2
    # bölge hesabı, maske ve döndürme perspektifte de tutmalı
    for tur in ("firca", "dogrusal", "dairesel"):
        m = I.yeni_maske(tur, (0.4, 0.3))
        if tur == "firca":
            m["vuruslar"] = [{"n": [[0.35, 0.3], [0.45, 0.3]], "r": 0.05, "y": 0.5, "sil": False}]
        m["ayar"]["pozlama"] = 1.5
        p["maskeler"] = [m]
        tam = I.isle(IM, p)
        assert np.abs(I.isle(IM, p, (300, 200, 700, 500)) - tam[200:500, 300:700]).max() < 0.01, tur
        fark = np.abs(tam - I.isle(IM, {**p, "maskeler": []})).max(2)
        x, y = I.tasi(I.donusum(1200, 800, p)[0], 0.4 * 1200, 0.3 * 1200)
        assert fark[round(y), round(x)] > 0.05, tur
        for ad, yon in (("d", 1), ("yatay", 0), ("d", -1), ("dikey", 0)):
            if ad == "d":
                I.dondur(p, yon)
                tam = np.rot90(tam, -yon)
            else:
                I.cevir(p, ad)
                tam = tam[:, ::-1] if ad == "yatay" else tam[::-1]
            assert np.abs(I.isle(IM, p) - tam).max() < 0.02, (tur, ad)


def test_renk_maskesi():
    im = np.full((600, 900, 3), (60, 120, 210), np.uint8)
    im[:, :, 2] = np.linspace(230, 160, 600)[:, None]  # gökyüzü: yukarıdan aşağı koyulaşır
    cv2.circle(im, (300, 400), 120, (210, 60, 40), -1)
    im[500:] = (70, 130, 60)
    m = I.yeni_maske("renk")
    p = I.varsayilan()
    p["maskeler"] = [m]
    m["ayar"]["pozlama"] = -1.5
    ilk = I.isle(im, {**p, "maskeler": []})
    assert np.abs(I.isle(im, p) - ilk).max() < 0.004, "renk seçilmeden hiçbir yer değişmemeli"
    m["renk"] = I.renk_al(im, [], (600 / 900, 200 / 900))
    fark = np.abs(I.isle(im, p) - ilk).max(2)
    assert fark[20:480, 500:].min() > 0.1 and fark[330:470, 250:350].max() < 0.01 and fark[515:].max() < 0.01
    m["ters"] = True
    fark = np.abs(I.isle(im, p) - ilk).max(2)
    assert fark[100, 700] < 0.01 and fark[400, 300] > 0.1
    m["ters"] = False
    p["kirp"].update(aci=8.0, dikey_p=40.0)
    assert np.abs(I.isle(im, p, (200, 150, 600, 450)) - I.isle(im, p)[150:450, 200:600]).max() < 0.01
    # seçim, genel ayarlardan ve bit derinliğinden etkilenmez
    def secilen(im, **genel):
        q = {**p, **genel}
        return np.abs(I.isle(im, q) - I.isle(im, {**q, "maskeler": []})).max(2) > 0.02
    temel = secilen(im)
    for genel in ({"pozlama": 0.7}, {"sicaklik": -60}, {"gren_azalt": 80}):
        assert (secilen(im, **genel) != temel).mean() < 0.02, genel
    assert (secilen(im.astype(np.uint16) * 257) != temel).mean() < 0.001
    assert np.allclose(I.renk_al(im.astype(np.uint16) * 257, [], (0.5, 0.2)), I.renk_al(im, [], (0.5, 0.2)))
    assert I.renk_al(im, [], (2, 2)) is None
    assert I.temizle(json.loads(json.dumps(p))) == p
    p["maskeler"][0]["renk"] = [1, "x"]
    assert I.temizle(p)["maskeler"][0]["renk"] is None


def test_parlaklik_maskesi():
    rampa = np.repeat(np.arange(256, dtype=np.uint8)[None, :, None], 3, 2).repeat(40, 0)
    m = {**I.yeni_maske("parlaklik"), "alt": 0.4, "ust": 0.6, "yumusak": 0.2}
    M, b = I.donusum(256, 40, I.varsayilan())
    s = I.maske_ciz(m, M, b, (256, 40), rampa.astype(np.float32) / 255)[20]
    assert s[102:153].min() > 0.98 and s[:70].max() == 0 and s[185:].max() == 0 and 0.1 < s[90] < 0.9
    assert I.temizle({"maskeler": [{**m, "alt": 0.9, "ust": 0.2}]})["maskeler"][0]["ust"] == 0.9


def test_derinlik_maskesi():
    d = np.repeat(np.arange(256, dtype=np.uint8)[None], 40, 0)
    m = I.derinlik_maskesi(d)
    assert 0.4 < m["alt"] < 0.65 and m["ust"] == 1
    m.update(alt=0.4, ust=0.6)
    p = I.temizle({"maskeler": [m]})
    assert p["maskeler"][0] == m, "projeye yazılıp okununca aralık durur"
    M, b = I.donusum(256, 40, I.varsayilan())
    s = I.maske_ciz(m, M, b, (256, 40))[20]
    assert s[104:151].min() > 0.97 and s[:70].max() < 0.02 and s[185:].max() < 0.02
    assert abs(I.maske_degeri(m, (0.5, 0.05), (40, 256)) - 0.5) < 0.02


def test_maske_birlestirme():
    def daire(x, birles="", **k):
        return {**I.yeni_maske("dairesel", (x, 0.3)), "rx": 0.2, "ry": 0.2, "yumusak": 0.3, "birles": birles, **k}
    M, b = I.donusum(1200, 800, I.varsayilan())

    def ciz(*g):
        return I.grup_ciz(list(g), M, b, (1200, 800))
    a, c = ciz(daire(0.3)), ciz(daire(0.5))
    sol, orta, sag = (360, 200), (360, 480), (360, 760)  # yalnız a, ortak yer, yalnız c
    for birles, beklenen in (("ekle", (1, 1, 1)), ("cikar", (1, 0, 0)), ("kesis", (0, 1, 0))):
        g = [daire(0.3), daire(0.5, birles)]
        s = ciz(*g)
        assert np.allclose([s[q] for q in (sol, orta, sag)], beklenen, atol=0.02), birles
        assert np.abs(ciz(*I.grup_tersi(g)) - (1 - s)).max() < 1e-5, "tersi tam tersi olur: " + birles
        assert np.array_equal(ciz(g[0], {**g[1], "gizli": True}), a), "gizli parça hesaba girmez"
    ucu = [daire(0.3), daire(0.5, "cikar"), daire(0.4, "kesis"), daire(0.7, "ekle")]
    assert np.abs(ciz(*I.grup_tersi(ucu)) - (1 - ciz(*ucu))).max() < 1e-5
    for bos in (I.yeni_maske("firca"), I.yeni_maske("renk")):
        assert np.array_equal(ciz(daire(0.3), {**bos, "birles": "kesis"}), a), "çizilmemiş parça maskeyi silmez"
    assert c[sag] == 1

    # parça kendinden önceki maskenindir; ayarı asıl maske verir, gizleme ve güç bütün gruba işler
    p = I.varsayilan()
    p["maskeler"] = [daire(0.3), daire(0.5, "cikar")]
    p["maskeler"][0]["ayar"]["pozlama"] = 1.0
    p["maskeler"][1]["ayar"]["pozlama"] = -3.0
    ham, tam = I.isle(IM, {**p, "maskeler": []}), I.isle(IM, p)
    assert tam[sol].sum() > ham[sol].sum() + 0.1 and np.allclose(tam[orta], ham[orta], atol=1e-3)
    p["maskeler"][0]["guc"] = 0.5
    yarim = I.isle(IM, p)
    assert ham[sol].sum() < yarim[sol].sum() < tam[sol].sum()
    assert I.temizle(json.loads(json.dumps(p))) == p
    p["maskeler"][0]["gizli"] = True
    assert np.array_equal(I.isle(IM, p), ham)

    # eski dosyada bu anahtarlar yoktur; asıl maskesi okunamayan parça başka maskeye yapışmaz
    eski = {k: v for k, v in daire(0.3).items() if k not in ("birles", "gizli", "guc")}
    assert I.temizle({"maskeler": [eski]})["maskeler"] == [daire(0.3)]
    q = I.temizle({"maskeler": [daire(0.1, "ekle"), eski, {"tur": "gelecekten"}, daire(0.5, "cikar"), daire(0.7), daire(0.2, "ekle")]})
    assert [m["birles"] for m in q["maskeler"]] == ["", "", "ekle"]


def test_maske_ayarlari_genelle_ayni():
    """Bütün fotoğrafı kaplayan maskedeki ayar, genel ayarla aynı sonucu verir."""
    tam = {**I.yeni_maske("dairesel"), "rx": 5.0, "ry": 5.0, "yumusak": 0.1}
    im = np.clip(IM + np.random.default_rng(0).normal(0, 6, IM.shape), 0, 255).astype(np.uint8)
    f = im.astype(np.float32) / 255
    for k in ("beyaz", "siyah", "ton", "canlilik", "doku", "sis", "keskinlik", "gren_azalt"):
        for d in (60, -60) if k not in ("keskinlik", "gren_azalt") else (60,):
            m = {**tam, "ayar": {**tam["ayar"], k: float(d)}}
            fark = np.abs(I.isle(im, ayarli(maskeler=[m])) - I.isle(im, ayarli(**{k: d}))).max()
            assert fark < 0.004, (k, d, fark)
            assert np.abs(I.isle(im, ayarli(**{k: d})) - f).max() > 0.004, k
    m = {**tam, "ayar": {**tam["ayar"], "keskinlik": -100.0}}
    assert cv2.Laplacian(I.isle(im, ayarli(maskeler=[m])), cv2.CV_32F).std() < cv2.Laplacian(f, cv2.CV_32F).std(), "eksi keskinlik yumuşatır"


def test_maskede_egri_ve_renk():
    """Eğri ve renklendirme maskede de geneldekiyle aynı sonucu verir; maskenin dışına ve düz maskeye dokunmaz."""
    tam = {**I.yeni_maske("dairesel"), "rx": 5.0, "ry": 5.0, "yumusak": 0.1}
    egri = {**I.varsayilan()["egri"], "rgb": [[0.0, 0.1], [0.5, 0.6], [1.0, 0.9]], "b": [[0.0, 0.0], [0.4, 0.6], [1.0, 1.0]]}
    renk = {"rb_golge_t": 220.0, "rb_golge_d": 60.0, "rb_parlak_t": 40.0, "rb_parlak_d": 50.0}
    ham = I.isle(IM, I.varsayilan())
    for maske, genel in (({"egri": egri}, {"egri": egri}), ({"ayar": {**tam["ayar"], **renk}}, renk)):
        p, q = ayarli(maskeler=[{**tam, **maske}]), ayarli(**genel)
        assert np.abs(I.isle(IM, p) - I.isle(IM, q)).max() < 0.004 and np.abs(I.isle(IM, q) - ham).max() > 0.05
        assert I.temizle(p) == p
        kucuk = {**I.yeni_maske("dairesel", (0.2, 0.2)), "rx": 0.08, "ry": 0.08, **maske}
        c = np.abs(I.isle(IM, ayarli(maskeler=[kucuk])) - ham).max(2)
        assert c.max() > 0.02 and c[:, c.shape[1] // 2:].max() < 0.004, "maskenin dışı değişmez"
        yari = I.isle(IM, ayarli(maskeler=[{**tam, **maske, "guc": 0.5}]))
        son = I.isle(IM, q)
        icte = (son.min(2) > 0) & (son.max(2) < 1)  # sınıra dayanan yerde yarısı tam ortası değildir
        assert icte.mean() > 0.3 and np.abs(yari - (ham + son) / 2)[icte].max() < 0.006, "maskenin gücü"
    eski = {k: v for k, v in tam.items() if k != "egri"}  # eski dosya
    assert I.temizle({"maskeler": [eski, {**tam, "egri": I.varsayilan()["egri"]}, {**tam, "egri": "x"}]})["maskeler"] == [tam] * 3


def test_mercek():
    """Maskenin içi bulanıklaşır, dışı aynı kalır; net yerin rengi bulanığa taşmaz; bölge hesabı ve büyük boy aynı görünür."""
    def kare(k):
        im = np.full((800 * k, 1200 * k, 3), 60, np.uint8)
        im[:, 600 * k:] = 200
        im[380 * k:420 * k, 200 * k:240 * k] = 250
        return im
    im = kare(1)
    p = ayarli()
    m = I.yeni_maske("dogrusal")
    m.update(a=[590 / 1200, 0.3], b=[600 / 1200, 0.3])  # solu bulanık, sağı net
    m["ayar"]["bulanik"] = 100.0
    p["maskeler"] = [m]
    a, b = I.isle(im, ayarli()), I.isle(im, p)
    assert np.abs(b - a)[:, 602:].max() < 0.004 and b[400, 203, 0] < 0.9 and b[400, 190, 0] > a[400, 190, 0] + 0.03
    assert np.abs(b - a)[100:300, 560:580].max() < 0.06, "açık taraf koyuya taşmamalı"
    assert np.abs(I.isle(im, p, (130, 300, 330, 500)) - b[300:500, 130:330]).max() < 0.01
    buyuk = cv2.resize(I.isle(kare(3), p), (1200, 800), interpolation=cv2.INTER_AREA)
    assert np.abs(buyuk - b)[350:450, 150:300].max() < 0.04, "dışa aktarma önizlemeye benzer"
    for k in ({}, {"don": 1}, {"kutu": [0.2, 0.2, 0.8, 0.8]}):
        p = ayarli()
        p["kirp"].update(k)
        ham = I.isle(im, p)
        p["maskeler"] = I.minyatur(1200, 800, p)
        assert I.temizle(json.loads(json.dumps(p)))["maskeler"] == p["maskeler"]
        H = ham.shape[0]
        alan = I.grup_ciz(p["maskeler"], I.donusum(1200, 800, p)[0], ham.shape[1::-1], (1200, 800))
        assert alan[round(H * 0.55)].max() < 0.01 and alan[2].min() > 0.99 and alan[H - 2].min() > 0.99, k


def test_parilti():
    """Işık karanlığa yumuşakça taşar, uzağa ve karanlık fotoğrafa dokunmaz; bölge hesabı ve büyük boy aynı görünür."""
    def kare(k):
        im = np.full((800 * k, 1200 * k, 3), 30, np.uint8)
        im[300 * k:500 * k, 500 * k:700 * k] = 250, 220, 150
        return im
    p = ayarli(parilti=100)
    im = kare(1)
    a, b = I.isle(im, ayarli()), I.isle(im, p)
    fark = (b - a).mean(2)
    assert fark[400, 490] > 0.1 and fark[400, 490] > fark[400, 480] > fark[400, 470] > 0.002 and np.abs(fark[400, :300]).max() < 0.003
    assert b[400, 490, 0] > b[400, 490, 2] + 0.05, "halenin rengi ışığın rengi"
    assert b.max() <= 1 and np.abs(I.isle(np.full_like(im, 60), p) - I.isle(np.full_like(im, 60), ayarli())).max() < 0.004
    assert np.abs(I.isle(im, p, (430, 250, 640, 520)) - b[250:520, 430:640]).max() < 0.01
    buyuk = cv2.resize(I.isle(kare(4), p), (1200, 800), interpolation=cv2.INTER_AREA)
    assert np.abs(buyuk - b)[350:450, 440:495].max() < 0.02, "dışa aktarma önizlemeye benzer"


def test_kalibrasyon():
    """Griler gri kalır; ana renk beklenen yöne döner, doygunluğu artar ya da azalır; gölge tonu parlak yere dokunmaz."""
    gri = np.arange(0, 256, dtype=np.uint8)[None, :, None].repeat(40, 0).repeat(3, 2)
    for i in range(3):
        p = ayarli(**{f"kal_t{i}": 80, f"kal_d{i}": -60, f"kal_d{(i + 1) % 3}": 100})
        assert np.ptp(I.isle(gri, p), 2).max() < 0.004 and np.abs(I.isle(gri, p)[..., 0] - gri[..., 0] / 255).max() < 0.004
        im = np.full((40, 40, 3), 70, np.uint8)
        im[..., i] = 170

        def hsv(**k):
            return cv2.cvtColor(I.isle(im, ayarli(**k)), cv2.COLOR_RGB2HSV)[20, 20]
        ham = hsv()
        for yon in (100, -100):
            fark = (hsv(**{f"kal_t{i}": yon})[0] - ham[0] + 180) % 360 - 180
            assert 5 < fark * np.sign(yon) < 60, (i, yon, fark)
        assert hsv(**{f"kal_d{i}": 100})[1] > ham[1] + 0.03 and hsv(**{f"kal_d{i}": -100})[1] < ham[1] - 0.1, i
    c = I.isle(gri, ayarli(kal_golge=100)) - gri / 255
    assert c[20, 30, 1] < -0.02 and c[20, 30, 0] > 0.01 and np.abs(c[20, 200:]).max() < 0.004


def test_nokta_renk():
    """Yalnız seçilen renk değişir; yayılım benzer rengi de katar; ayar dosyadan aynen döner, bozuğu elenir."""
    im = np.zeros((60, 180, 3), np.uint8)
    im[:, :60], im[:, 60:120], im[:, 120:] = (190, 40, 40), (190, 90, 40), (40, 80, 190)
    ham = I.isle(im, ayarli())

    def fark(**k):
        c = I.isle(im, ayarli(renkler=[{**I.yeni_nokta_renk([190 / 255, 40 / 255, 40 / 255]), "yayilim": 10.0, **k}]))
        return c, [np.abs(c - ham)[30, x].max() for x in (30, 90, 150)]
    c, f = fark(ton=120.0)
    assert c[30, 30].argmax() == 1 and f[0] > 0.3 and max(f[1:]) < 0.004, f
    assert np.ptp(fark(doygunluk=-100.0)[0][30, 30]) < 0.01
    assert fark(parlaklik=60.0)[0][30, 30, 0] > ham[30, 30, 0] + 0.1 and fark(parlaklik=-60.0)[0][30, 30, 0] < ham[30, 30, 0] - 0.1
    f = fark(ton=120.0, yayilim=70.0)[1]
    assert f[1] > 0.1 and f[2] < 0.004, f
    iki = ayarli(renkler=[{**I.yeni_nokta_renk([v / 255 for v in im[30, x]]), "ton": 90.0, "yayilim": 10.0} for x in (30, 150)])
    f = np.abs(I.isle(im, iki) - ham)[30]
    assert f[30].max() > 0.2 and f[150].max() > 0.2 and f[90].max() < 0.004
    assert I.temizle(json.loads(json.dumps(iki))) == iki
    assert I.hafiflet(iki, 0.5)["renkler"][0]["ton"] == 45 and iki["renkler"][0]["ton"] == 90
    assert I.temizle({"renkler": [5, {}, {"renk": [1, 2]}, {"renk": [9, 0, 0], "ton": 999}]})["renkler"] == [
        {**I.yeni_nokta_renk([1.0, 0.0, 0.0]), "ton": 180.0}]
    assert I.fark_adi(ayarli(), iki) == "Nokta rengi eklendi"


def test_renk_aktar():
    """Renk dağılımı örneğe yaklaşır, eğriler yükselir ve geçerlidir; kendi rengini alan fotoğraf değişmez."""
    rng = np.random.default_rng(1)
    im = cv2.GaussianBlur(rng.integers(0, 256, (120, 160, 3), np.uint8), (0, 0), 3)
    im = cv2.normalize(im, None, 20, 230, cv2.NORM_MINMAX)
    kirp = I.varsayilan()["kirp"]
    ornek = np.clip(im[::-1] / 255 * np.float32([1.0, 0.7, 0.45]) + np.float32([0.1, 0, 0]), 0, 1).astype(np.float32)
    p = I.renk_aktar(im, kirp, ornek)
    ort = lambda c: c.reshape(-1, 3).mean(0)
    once, sonra = np.abs(ort(im / 255) - ort(ornek)).max(), np.abs(ort(I.isle(im, p)) - ort(ornek)).max()
    assert sonra < once * 0.4, (once, sonra)
    assert I.temizle(json.loads(json.dumps(p))) == p
    for k in "rgb":
        n = np.array(p["egri"][k])
        assert (np.diff(n[:, 0]) > 0).all() and (np.diff(n[:, 1]) >= 0).all(), n
    p = I.renk_aktar(im, kirp, I.isle(im, ayarli()))
    assert np.abs(I.isle(im, p) - im / 255).max() < 0.02 and p["doygunluk"] == 0
    I.renk_aktar(im * 0, kirp, ornek), I.renk_aktar(im, kirp, ornek * 0)  # düz fotoğraf çökertmez


def test_kirpma_onerileri():
    """Konu ve yüz içeride kalır, kenarda kesilmez; oran tutar; düz fotoğrafta öneri çıkmaz."""
    im = np.full((400, 600, 3), 120, np.uint8)
    cv2.circle(im, (420, 250), 50, (230, 60, 40), -1)
    konu = cv2.circle(np.zeros((400, 600), np.uint8), (420, 250), 50, 255, -1)
    for m in (None, konu):
        k = I.kirpma_onerileri(im, m)
        assert 1 <= len(k) <= 3
        for x0, y0, x1, y1 in k:
            assert 0 <= x0 * 600 <= 372 and 468 <= x1 * 600 <= 600 and 0 <= y0 * 400 <= 202 and 298 <= y1 * 400 <= 400, k
            assert (x1 - x0) * (y1 - y0) < 0.7
    for oran in (1, 9 / 16, 16 / 9):
        for x0, y0, x1, y1 in I.kirpma_onerileri(im, konu, None, oran):
            assert abs((x1 - x0) * 600 / ((y1 - y0) * 400) / oran - 1) < 0.03
    yuz = cv2.circle(np.zeros((400, 600), np.uint8), (100, 100), 40, 255, -1)  # yüz başka yerde: o da kalmalı
    for x0, y0, x1, y1 in I.kirpma_onerileri(im, konu, yuz):
        assert x0 * 600 <= 62 and y0 * 400 <= 62 and x1 * 600 >= 468
    assert I.kirpma_onerileri(np.full((300, 400, 3), 90, np.uint8)) == []


def test_bilgi_yaz():
    """Konumsuz yazınca yalnız konum gider; yazar ve telif Türkçe harfleriyle durur; hiç bilgi yoksa boş kalır."""
    e = Image.Exif()
    e[271] = "Canon"
    e.get_ifd(0x8769)[36867] = "2026:01:02 03:04:05"
    e.get_ifd(0x8825).update({1: "N", 2: (41.0, 1.0, 2.0)})

    def oku(b):
        x = Image.Exif()
        x.load(b)
        return x
    ham = e.tobytes()
    assert oku(dosya.bilgi_yaz(ham)).get_ifd(0x8825)[1] == "N"
    x = oku(dosya.bilgi_yaz(ham, "konumsuz", " Işık Çağrı ", "© 2026 Işık"))
    assert 0x8825 not in x and not x.get_ifd(0x8825) and x[271] == "Canon" and x.get_ifd(0x8769)[36867] == "2026:01:02 03:04:05"
    with tempfile.TemporaryDirectory() as d:
        for uz in (".jpg", ".png", ".webp"):
            y = Path(d) / f"a{uz}"
            dosya.disa_aktar(None, y, ornek(60, 40), ayarli(), exif=dosya.bilgi_yaz(ham, "yok", "Işık Çağrı", "© 2026 Işık"))
            with Image.open(y) as r:
                x = r.getexif()
            assert 271 not in x and [x[t].encode("latin-1").decode() for t in (315, 33432)] == ["Işık Çağrı", "© 2026 Işık"], uz
            assert x[40093].decode("utf-16-le").rstrip("\0") == "Işık Çağrı"
        # 16 bit TIFF: bilgi elle eklenir, pikseller değişmez, bozuk bilgi kaydı engellemez
        y, yazar = Path(d) / "a.tif", dosya.bilgi_yaz(ham, "hepsi", "Işık Çağrı")
        ters = b"MM\0*\0\0\0\x08\0\x02\x01\x0f\0\x02\0\0\0\x06\0\0\0\x26\x87\x69\0\x04\0\0\0\x01\0\0\0\x2c\0\0\0\0Canon\0" \
               b"\0\x01\x88\x27\0\x03\0\0\0\x01\x01\x90\0\0\0\0\0\0"
        sade = None
        for bilgi in (b"", yazar, ters, yazar[:60], b"II*\0\xff\xff\xff\xff"):
            dosya.disa_aktar(None, y, ornek(61, 40), ayarli(), exif=bilgi)
            a = cv2.imread(str(y), cv2.IMREAD_UNCHANGED)
            sade = a if sade is None else sade
            assert a.dtype == np.uint16 and np.array_equal(a, sade)
            geri, x = dosya.ac(y)
            assert np.array_equal(geri, a[..., ::-1])
            with Image.open(y) as r:
                assert r.info["icc_profile"] == dosya.SRGB.tobytes() and r.size == (61, 40)
            if bilgi == yazar:
                x = oku(x)
                assert x[271] == "Canon" and x.get_ifd(0x8769)[36867] == "2026:01:02 03:04:05"
                assert x.get_ifd(0x8825)[1] == "N" and [float(v) for v in x.get_ifd(0x8825)[2]] == [41, 1, 2]
            if bilgi == ters:
                assert oku(x)[271] == "Canon" and oku(x).get_ifd(0x8769)[34855] == 400
    assert dosya.bilgi_yaz(ham, "yok") == b"" == dosya.bilgi_yaz(b"")


def test_toz_goster():
    """Düz göğe konan silik toz görünür, yumuşak geçiş karanlık kalır; bölge ölçekle büyür."""
    for k in (1, 2):
        gok = np.linspace(150, 210, 400 * k)[:, None, None].repeat(600 * k, 1).repeat(3, 2)
        y, x = np.mgrid[0:400 * k, 0:600 * k]
        toz = np.exp(-((x - 300 * k) ** 2 + (y - 200 * k) ** 2) / (2 * (4 * k) ** 2))[..., None]
        c = I.toz_goster(np.uint8(np.round(gok - 8 * toz)), k)
        assert c.shape == gok.shape and c[200 * k, 300 * k, 0] > 60 and c[60 * k:120 * k].max() < 20, k


def test_detay_ekleri():
    n = np.random.default_rng(0).normal(0, 4, (400, 600, 3))
    im = np.full((400, 600, 3), 90, np.uint8)
    im[:, 300:] = 170
    gurultulu = np.clip(im + n, 0, 255).astype(np.uint8)
    f = gurultulu.astype(np.float32) / 255

    def fark(**k):
        return np.abs(I.isle(gurultulu, ayarli(**k)) - f)
    duz, kenar = np.s_[50:350, 50:250], np.s_[50:350, 297:303]
    a, b = fark(keskinlik=80), fark(keskinlik=80, kes_maske=80)
    assert b[duz].mean() < 0.15 * a[duz].mean() and b[kenar].mean() > 0.8 * a[kenar].mean(), "düz yerdeki gren keskinleşmez"
    # renk greni: renk lekesi gider, parlaklık ayrıntısı kalır
    y, y2 = (cv2.cvtColor(v, cv2.COLOR_RGB2YCrCb)[duz] for v in (f, I.isle(gurultulu, ayarli(renk_gren=80))))
    assert y2[..., 1].std() < 0.4 * y[..., 1].std() and np.abs(y2[..., 0] - y[..., 0]).max() < 0.004
    # vinyet genişliği içeri uzanır, köşe aynı kalır; gren boyutu taneyi büyütür
    v = [I.isle(GRI, ayarli(vinyet=-80, vinyet_gen=g))[..., 0] for g in (-80, 0, 80)]
    assert v[0][150, 60] > v[1][150, 60] > v[2][150, 60] and abs(v[0][0, 0] - v[2][0, 0]) < 0.02
    komsu = [np.abs(np.diff(I.isle(np.full((1200, 1600, 3), 128, np.uint8), ayarli(gren=60, gren_boy=g))[..., 0])).mean() for g in (0, 100)]
    assert komsu[1] < 0.7 * komsu[0]


def test_renklendirme_ekleri():
    rampa = np.repeat(np.arange(256, dtype=np.uint8)[None, :, None], 3, 2).repeat(40, 0)
    f = rampa[20].astype(np.float32) / 255
    c = I.isle(rampa, ayarli(rb_genel_t=0, rb_genel_d=50))[20]
    assert (c[40:200, 0] > c[40:200, 2] + 0.05).all()
    for b in ("golge", "orta", "parlak", "genel"):
        for d in (-100, 100):
            c = I.isle(rampa, ayarli(**{f"rb_{b}_p": d}))[20, :, 0]
            assert (np.diff(c) >= -1e-4).all() and (c.mean() - f.mean()) * d > 0, (b, d)
    az, cok = (I.isle(rampa, ayarli(rb_parlak_t=0, rb_parlak_d=80, rb_denge=d))[20, 100] for d in (-80, 80))
    assert np.ptp(cok) > np.ptp(az) + 0.02


HEPSI = dict(pozlama=0.4, kontrast=20, golge=40, parlak=-40, netlik=30, doku=20, keskinlik=40, sis=20,
             gren_azalt=20, vinyet=-30, canlilik=20, hsl_t5=30, rb_golge_t=220, rb_golge_d=20)


def test_kopya_kutulari():
    """Künye dışında her ayar tam bir kutuda durur: yeni eklenen ayar seçerek kopyalamada unutulmasın."""
    k = [a for _, ks in I.KOPYA for a in ks]
    assert len(k) == len(set(k)) and set(k) == set(I.varsayilan()) - set(I.KUNYE)


def test_duzelt():
    """Bilinen eğiklik ve perspektif verilen bina geri düzelir; düz çizgi yoksa dokunulmaz."""
    rng = np.random.default_rng(0)
    bina = np.full((1000, 1500, 3), 200, np.uint8)
    for x in range(200, 1300, 110):
        for y in range(150, 850, 120):
            cv2.rectangle(bina, (x, y), (x + 60, y + 70), (60, 70, 90), -1)
    cv2.line(bina, (0, 900), (1500, 300), (20, 20, 20), 6)  # merdiven gibi gerçekten eğik çizgi sonucu bozmaz
    bina = np.clip(bina + rng.normal(0, 4, bina.shape), 0, 255).astype(np.uint8)
    for tur, bozuk in (("ufuk", (5, 0, 0)), ("ufuk", (-9, 0, 0)), ("dikey", (3, 30, 0)), ("dikey", (-2, -40, 0)), ("tam", (-4, -25, 30)), ("tam", (0, 0, 0))):
        q, p = I.varsayilan(), I.varsayilan()
        q["kirp"].update(zip(("aci", "dikey_p", "yatay_p"), bozuk))
        egik = I.isle(bina, q, tur=np.uint8)
        v = I.duzelt(egik, p["kirp"], tur)
        assert v == I.duzelt(egik, {**p["kirp"], **v, "kutu": [0.1, 0.1, 0.9, 0.9]}, tur), "şimdiki ayara bağlı değil"
        p["kirp"].update(v)
        assert I.temizle(json.loads(json.dumps(p))) == p
        T = I.donusum(1500, 1000, p)[0] @ I.donusum(1500, 1000, q)[0]
        for a, b in ((300, 200), (300, 800)), ((1200, 200), (1200, 800)), ((300, 200), (1200, 200)), ((300, 800), (1200, 800)):
            (x0, y0), (x1, y1) = I.tasi(T, *a), I.tasi(T, *b)
            sapma = np.degrees(math.atan2(x1 - x0, y1 - y0) if a[0] == b[0] else math.atan2(y1 - y0, x1 - x0))
            assert abs(sapma) < 0.35, (tur, bozuk, sapma)
    # yana döndürülmüş fotoğrafta da görünen kareye göre düzeltir
    p = I.varsayilan()
    p["kirp"]["don"] = 1
    q["kirp"].update(aci=5.0, dikey_p=0.0, yatay_p=0.0)
    assert abs(I.duzelt(I.isle(bina, q, tur=np.uint8), p["kirp"], "ufuk")["aci"] + 5) < 0.3
    for im in (rng.integers(0, 255, (800, 1200, 3), dtype=np.uint8), GRI):
        assert all(I.duzelt(im, I.varsayilan()["kirp"], tur) is None for tur in I.DUZELT)


def test_bolge_tam_ile_ayni():
    p = ayarli(**HEPSI, gren=20, kes_yari=60, kes_maske=50, renk_gren=60, vinyet_gen=40, gren_boy=50, rb_genel_p=20, rb_denge=30)
    m = I.yeni_maske("parlaklik")
    m["ayar"].update({k[0]: 25.0 for k in I.MASKE_AYAR if k[0] != "pozlama"})
    p["maskeler"] = [m]
    p["kirp"]["aci"] = 5
    roi = (300, 200, 700, 500)
    assert np.abs(I.isle(IM, p, roi) - I.isle(IM, p)[200:500, 300:700]).max() < 0.01


def test_onizleme_ciktiya_benzer():
    buyuk = ornek(4800, 3200)
    p = ayarli(**HEPSI)
    a = I.kucult(I.isle(buyuk, p), 1600)
    b = I.isle(I.kucult(buyuk, 1600), p)
    assert np.abs(a - b).mean() < 0.01


def test_dosyalar():
    with tempfile.TemporaryDirectory() as d:
        yol = Path(d) / "çiğ ışık.jpg"
        Image.fromarray(IM).save(yol, quality=95)
        ham = yol.read_bytes()
        im, exif = dosya.ac(yol)
        p = ayarli(pozlama=0.5)
        p["maskeler"] = [I.yeni_maske("firca"), I.yeni_maske("dairesel")]
        p["maskeler"][0]["vuruslar"] = [{"n": [[0.1, 0.2]], "r": 0.05, "y": 0.5, "sil": False}]
        dosya.json_yaz(dosya.ayar_yolu(yol), p)
        assert dosya.ayar_oku(yol) == (p, "")
        dosya.ayar_yolu(yol).write_text("{bozuk", encoding="utf-8")
        q, uyari = dosya.ayar_oku(yol)
        assert q == I.varsayilan() and uyari and Path(f"{dosya.ayar_yolu(yol)}.bozuk").exists()
        try:
            dosya.disa_aktar(yol, yol, im, p)
            raise SystemExit("kaynağın üstüne yazdı")
        except ValueError:
            pass
        assert yol.read_bytes() == ham
        for ad in ("a.jpg", "b.png", "ş.tif", "ğ.webp"):
            dosya.disa_aktar(yol, Path(d) / ad, im, p, uzun=600, exif=exif)
            c, _ = dosya.ac(Path(d) / ad)
            assert c.shape == (400, 600, 3) and c.dtype == (np.uint16 if ad == "ş.tif" else np.uint8), ad
        assert dosya.kucuk_resim(yol).shape[1] == 160
        # WebP: gerçekten WebP yazılır, çekim bilgisi yalnız istenince girer, sınırı aşan boyut açıkça söylenir
        e = Image.Exif()
        e[272] = "Deneme"
        for exif, makine in ((e.tobytes(), "Deneme"), (b"", None)):
            dosya.disa_aktar(yol, Path(d) / "c.webp", im, p, exif=exif)
            with Image.open(Path(d) / "c.webp") as r:
                assert r.format == "WEBP" and r.getexif().get(272) == makine and r.info.get("icc_profile")
        try:
            dosya.disa_aktar(None, Path(d) / "uzun.webp", np.zeros((8, 16384, 3), np.uint8), I.varsayilan())
            raise SystemExit("WebP sınırı aşıldı")
        except ValueError as hata:
            assert "16383" in str(hata) and not (Path(d) / "uzun.webp").exists()


def test_seritli_isleme_ayni():
    """Büyük fotoğraf şeritle işlenir; ek yerinde iz kalmamalı, tam sayı çıktı da aynı olmalı."""
    p = ayarli(**HEPSI, gren=20)
    p["maskeler"] = [I.yeni_maske("dairesel")]
    p["maskeler"][0]["ayar"]["pozlama"] = 1
    p["kirp"]["aci"] = 3
    im, eski = ornek(1500, 1000), I.SERIT
    tam = I.isle(im, p)
    try:
        I.SERIT = 400_000
        for tur in (np.float32, np.uint8, np.uint16):
            c = I.isle(im, p, tur=tur)
            n = 1 if tur == np.float32 else np.iinfo(tur).max
            assert c.dtype == tur and c.shape == tam.shape and np.abs(c / n - tam).max() < 0.012, tur
    finally:
        I.SERIT = eski


def test_firca_onbellegi():
    v = tuple((((0.1 + 0.01 * i, 0.2), (0.5, 0.2 + 0.01 * i)), 0.04, 0.5, i % 5 == 4) for i in range(40))
    I._firca_onbellek = []
    tam, asil, say = I._firca(v, 800, 533), I._vurus_ekle, []
    try:
        I._vurus_ekle = lambda *a: say.append(1) or asil(*a)
        assert I._firca(v, 800, 533) is tam and not say
        uzun = v + ((((0.3, 0.3),), 0.05, 0.5, False),)
        for x in (0.31, 0.32, 0.33):  # süren vuruş: her karede yalnız kendisi çizilir
            I._firca(v + ((((0.3, 0.3), (x, 0.3)), 0.05, 0.5, False),), 800, 533)
        assert len(say) == 3
        a = I._firca(uzun, 800, 533)
        I._firca_onbellek = []
        assert np.array_equal(a, I._firca(uzun, 800, 533))
    finally:
        I._vurus_ekle = asil


def cube(f, n=17):
    k = np.linspace(0, 1, n)
    return f"TITLE \"x\"\n# not\nLUT_3D_SIZE {n}\n" + "\n".join(
        "%.6f %.6f %.6f" % tuple(f(np.array([r, g, b]))) for b in k for g in k for r in k)


def test_lut():
    r = np.random.default_rng(1).random((40, 50, 3)).astype(np.float32)
    assert np.abs(I.lut_uygula(r, I.lut_oku(cube(lambda v: v))) - r).max() < 0.003
    assert np.abs(I.lut_uygula(r, I.lut_oku(cube(lambda v: v[[2, 0, 1]]))) - r[..., [2, 0, 1]]).max() < 0.003, "kanal sırası"
    for bozuk in ("", "LUT_3D_SIZE 2\n0 0 0", "LUT_3D_SIZE x", "LUT_1D_SIZE 2\n0 0 0\n1 1 1", cube(lambda v: v * np.nan, 2),
                  cube(lambda v: v, 2) + "\nDOMAIN_MAX 2 2 2"):
        try:
            I.lut_oku(bozuk)
            raise AssertionError(bozuk[:30])
        except ValueError:
            pass
    import tempfile
    from pathlib import Path
    with tempfile.TemporaryDirectory() as d:
        I.LUT_KLASOR = Path(d)
        (Path(d) / "a.cube").write_text(cube(lambda v: 1 - v))
        im = ornek(300, 200)
        p = {**ayarli(), "lut": "a.cube", "lut_guc": 100.0}
        assert I.temizle(json.loads(json.dumps(p))) == p
        duz = I.isle(im, ayarli())
        assert np.abs(I.isle(im, p) - (1 - duz)).max() < 0.004
        assert np.abs(I.isle(im, {**p, "lut_guc": 50.0}) - 0.5).max() < 0.004
        assert np.array_equal(I.isle(im, {**p, "lut": "yok.cube"}), duz)
        assert I.temizle({"lut": "../a.cube"})["lut"] is None and I.temizle({"lut": 5})["lut"] is None
    I.LUT_KLASOR = None


def test_objektif():
    im = np.full((600, 900, 3), 30, np.uint8)
    cv2.line(im, (0, 60), (899, 60), (255, 255, 255), 3)
    assert I.objektif(im, ayarli()) is im

    def satir(a, x, k=1):
        s = a[:200, x, k].astype(float) - 30
        return (s * np.arange(200)).sum() / s.sum()
    p = {**ayarli(), "bozulma": 60.0}
    a = I.objektif(im, p)
    assert a is I.objektif(im, p) and abs(satir(a, 450) - satir(a, 30)) > 5  # düz çizgi eğilir
    b = I.objektif(im, {**p, "bozulma": -60.0})
    assert (satir(b, 450) - satir(b, 30)) * (satir(a, 450) - satir(a, 30)) < 0
    for v in (100.0, -100.0):  # kenarda boş yer kalmaz: dolu fotoğraf dolu kalır
        assert I.objektif(np.full((200, 300, 3), 77, np.uint8), {**p, "bozulma": v}).min() == 77
    # saçılma: yalnız o kanal kayar, ters ayar geri getirir
    c = I.objektif(im, {**ayarli(), "sac_k": 100.0})
    assert abs(satir(c, 450, 0) - 60) > 0.5 and np.array_equal(c[..., 1:], im[..., 1:])
    q = {**p, "pozlama": 0.5}
    assert np.abs(I.isle(im, q, (100, 40, 300, 160)) - I.isle(im, q)[40:160, 100:300]).max() < 0.01


def test_kopyalar():
    p = ayarli(pozlama=0.5, yildiz=3)
    a = I.yeni_kopya(p)
    assert [k["ad"] for k in a["kopyalar"]] == ["Asıl", "Kopya 1"] and a["kopya"] == 1 and p["kopyalar"] == [] and a["yildiz"] == 3
    a["pozlama"] = 2.0
    b = I.kopyaya_gec(a, 0)
    assert b["pozlama"] == 0.5 and I.kopyaya_gec(b, 1)["pozlama"] == 2.0 and I.kopyalar(a)[1]["ayar"]["pozlama"] == 2.0
    assert I.temizle(json.loads(json.dumps(b))) == b
    c = I.yeni_kopya(b)
    assert c["kopyalar"][2]["ad"] == "Kopya 2" and c["kopya"] == 2
    s = I.kopya_sil(c, 0)
    assert [k["ad"] for k in s["kopyalar"]] == ["Kopya 1", "Kopya 2"] and s["kopya"] == 1 and s["pozlama"] == 0.5
    s = I.kopya_sil(I.kopya_sil(c, 2), 0)  # açık olan silinince bir öncekine geçer
    assert s["kopyalar"] == [] and s["kopya"] == 0 and s["pozlama"] == 2.0
    while c:
        son, c = c, I.yeni_kopya(c)
    assert len(son["kopyalar"]) == I.KOPYA_COK
    for cop in ("x", [1, 2], [{"ad": "a", "ayar": {}}], [{"ad": "a", "ayar": {}}, {"ad": "b"}]):
        t = I.temizle({"kopyalar": cop, "kopya": 5})
        assert t["kopyalar"] == [] and t["kopya"] == 0
    # geçmiş adımlarının adı
    bos = ayarli()
    maske = {**bos, "maskeler": [I.yeni_maske("firca")]}
    for x, y, ad in ((bos, ayarli(pozlama=0.5), "Pozlama +0.50"), (bos, ayarli(hsl_d5=-20), "Doygunluk, mavi -20"),
                     (bos, ayarli(rb_golge_p=10), "Gölgeler, parlaklık +10"), (bos, maske, "Maske eklendi: Fırça"), (maske, bos, "Maske silindi"),
                     (bos, ayarli(yildiz=2), "Yıldız"), (p, a, "Yeni kopya: Kopya 1"), (a, b, "Açılan: Asıl"), (b, bos, "Kopya silindi"),
                     (bos, ayarli(kontrast=5, pozlama=1), "Işık"), (bos, ayarli(kontrast=5, sicaklik=1), "Birkaç ayar: Işık, Renk")):
        assert I.fark_adi(x, y) == ad, (I.fark_adi(x, y), ad)


def test_sacak():
    im = np.full((400, 600, 3), 245, np.uint8)
    im[:, 200:400] = 25
    im[:, 200:202], im[:, 398:400] = (150, 60, 190), (60, 170, 70)  # mor ve yeşil saçak
    im[300:, :150] = (150, 60, 190)  # büyük mor nesne

    def renk(a, y, x):
        return float(np.ptp(a[y, x]))
    once, mor = I.isle(im, ayarli()), I.isle(im, ayarli(sacak_mor=100))
    assert renk(mor, 100, 200) < 0.2 * renk(once, 100, 200) and renk(mor, 100, 399) > 0.95 * renk(once, 100, 399)
    pembe = im.copy()
    pembe[:, 200:202] = (190, 60, 130)
    assert renk(I.isle(pembe, ayarli(sacak_mor=100)), 100, 200) < 0.2 * renk(I.isle(pembe, ayarli()), 100, 200)
    yesil = I.isle(im, ayarli(sacak_yesil=100))
    assert renk(yesil, 100, 399) < 0.2 * renk(once, 100, 399) and renk(yesil, 100, 200) > 0.95 * renk(once, 100, 200)
    assert np.abs(mor[340:, :100] - once[340:, :100]).max() < 0.01, "nesnenin içi değişmemeli"
    assert np.abs(I._parlaklik(mor) - I._parlaklik(once)).max() < 0.01
    p = ayarli(sacak_mor=70, sacak_yesil=40)
    assert np.abs(I.isle(im, p, (180, 50, 420, 350)) - I.isle(im, p)[50:350, 180:420]).max() < 0.01
    assert I.temizle(json.loads(json.dumps(p))) == p


def test_nokta_rengi():
    im = np.empty((300, 600, 3), np.uint8)
    im[:, :300], im[:, 300:] = (200, 40, 40), (40, 60, 200)
    p = ayarli()
    m = I.yeni_maske("renk")
    m["renk"], m["ayar"]["ton_kay"] = [v / 255 for v in (200, 40, 40)], 120.0
    p["maskeler"] = [m]
    assert I.temizle(json.loads(json.dumps(p))) == p
    c = I.isle(im, p)
    assert np.abs(c[150, 100] - np.array([40, 200, 40]) / 255).max() < 0.02  # kırmızı yeşile döner
    assert np.abs(c[150, 500] - np.array([40, 60, 200]) / 255).max() < 0.01  # mavi aynı kalır


def test_cilt():
    r = np.random.default_rng(2)
    im = np.empty((500, 700, 3), np.float32)
    im[:, :350], im[:, 350:] = (215, 165, 140), (110, 140, 190)
    im = np.clip(im + r.normal(0, 7, (500, 700, 1)), 0, 255).astype(np.uint8)
    im[200:300, 150:200] = 25  # göz: koyu ve keskin
    a, b = I.isle(im, ayarli()), I.isle(im, {**ayarli(), "cilt": 100.0})
    assert b[50:150, 50:300].std(axis=(0, 1)).max() < 0.65 * a[50:150, 50:300].std(axis=(0, 1)).max()
    assert np.abs(b[:, 400:] - a[:, 400:]).max() < 0.01 and np.abs(b[220:280, 160:190] - a[220:280, 160:190]).max() < 0.03
    assert np.abs(I.isle(im, {**ayarli(), "cilt": 100.0}, (100, 100, 400, 350)) - b[100:350, 100:400]).max() < 0.01


def test_gokyuzu():
    h, w = 800, 1200
    y, x = np.mgrid[0:h, 0:w]
    sirt = 420 + 60 * np.sin(x / 130)
    r = np.random.default_rng(5)
    gok = np.dstack([90 + y * 0.12, 140 + y * 0.12, np.full_like(x, 225.0)])
    yer = np.dstack([70 + 0 * x, 95 + 0 * x, 45 + 0 * x]) + r.normal(0, 22, (h, w, 1))
    im = np.where((y < sirt)[..., None], gok, yer).clip(0, 255).astype(np.uint8)
    m = I.gokyuzu_bul(im)
    tam = cv2.resize(m, (w, h)) > 127
    assert (tam != (y < sirt)).mean() < 0.02
    assert I.gokyuzu_bul(im[500:]) is None and I.gokyuzu_bul(np.zeros((50, 50, 3), np.uint8)) is None
    gece = np.where((y < sirt)[..., None], [9.0, 8.0, 14.0], yer * 0.5) + r.normal(0, 2, (h, w, 1))
    gece[300:306, 200:206] = 255  # yıldız
    m2 = I.gokyuzu_bul(gece.clip(0, 255).astype(np.uint8))
    assert m2 is not None and ((cv2.resize(m2, (w, h)) > 127) != (y < sirt)).mean() < 0.03, "gece göğü de bulunur"
    assert I.gokyuzu_bul(np.zeros((400, 600, 3), np.uint8)) is None
    p = ayarli()
    p["maskeler"] = [I.resim_maskesi("Gökyüzü", m)]
    p["maskeler"][0]["ayar"]["pozlama"] = -2.0
    assert I.temizle(json.loads(json.dumps(p))) == p
    p["maskeler"][0]["noktalar"] = [[0.2, 0.3, True], [0.4, 0.1, False]]  # tıklanan nesne yeniden açılınca düzeltilebilir
    assert I.temizle(json.loads(json.dumps(p))) == p
    bozuk = {**p, "maskeler": [{**p["maskeler"][0], "noktalar": [[1], "x", [0.1, "a", 1]]}]}
    assert I.temizle(bozuk)["maskeler"][0]["noktalar"] == [[0.1, 0.0, False]]
    assert I.temizle({"maskeler": [{"tur": "resim", "png": "bozuk"}, {"tur": "resim"}]})["maskeler"] == []
    a, b = I.isle(im, p), I.isle(im, ayarli())
    assert a[100, 600].mean() < b[100, 600].mean() * 0.7 and np.abs(a[700] - b[700]).max() < 0.02
    assert np.abs(I.isle(im, p, (300, 350, 500, 500)) - a[350:500, 300:500]).max() < 0.01


def test_beyaz_ayari():
    for gri in ((150, 120, 90), (95, 120, 140), (120, 140, 120)):
        im = np.full((80, 120, 3), gri, np.uint8)
        s, t = I.beyaz_ayari(im, (0.5, 0.3))
        c = I.isle(im, ayarli(sicaklik=s, ton=t))[40, 60]
        assert np.ptp(c) < 0.012, (gri, c)
    assert I.beyaz_ayari(np.zeros((80, 120, 3), np.uint8), (0.5, 0.3)) is None
    assert I.beyaz_ayari(im, (0.99, 0.99)) is None and I.beyaz_ayari(im, (-0.1, 0)) is None


def test_ustunde():
    im = np.zeros((80, 120, 3), np.uint8)
    im[:, :60], im[:, 60:] = (200, 60, 40), (120, 120, 120)
    p = ayarli()
    pay = I.renk_paylari(im, p, (0.2, 0.3))
    assert max(pay.values()) == 1 and set(pay) == {0, 1}, pay  # kırmızı ile turuncu arası
    assert I.renk_paylari(im, p, (0.8, 0.3)) == {} and I.renk_paylari(im, p, (0.2, 0.9)) is None and I.egri_yeri(im, p, (-0.1, 0)) is None
    q = ayarli(hsl_t0=80, hsl_d0=-100, vinyet=-50, rb_genel_d=80)  # sonraki adımlar basılan rengi değiştirmez
    assert I.renk_paylari(im, q, (0.2, 0.3)) == pay
    assert 5 in I.renk_paylari(np.full((40, 60, 3), (40, 60, 200), np.uint8), p, (0.5, 0.3))
    # eğrinin o yerine konan nokta basılan yeri değiştirir
    for q in (ayarli(), ayarli(pozlama=0.7, kontrast=30, golge=20)):
        x = I.egri_yeri(im, q, (0.8, 0.3))
        once = I.isle(im, q)[30, 100].mean()
        q["egri"]["rgb"] = [[0.0, 0.0], [x, once + 0.1], [1.0, 1.0]]
        assert abs(I.isle(im, q)[30, 100].mean() - once - 0.1) < 0.01


def test_otomatik_beyaz():
    kirp = I.varsayilan()["kirp"]
    r = np.random.default_rng(5)
    renk = r.integers(60, 200, (8, 12, 1)) + r.integers(-25, 26, (8, 12, 3)) * (r.random((8, 12, 1)) > 0.3)  # üçte biri gri
    renk = np.clip(renk, 0, 255).astype(np.uint8)
    im = cv2.resize(renk, (600, 400), interpolation=cv2.INTER_NEAREST)
    s0, t0 = I.otomatik_beyaz(im, kirp)
    assert abs(s0) < 12 and abs(t0) < 12, "nötr ışığa az dokunmalı"
    for ds, dt in ((40, 0), (-40, 0), (0, 30), (25, -20)):  # ışığı boya, geri getirsin
        boyali = np.clip(im * np.exp2([0.35 * ds / 100, -0.25 * dt / 100, -0.35 * ds / 100]), 0, 255).astype(np.uint8)
        s, t = I.otomatik_beyaz(boyali, kirp)
        assert abs(s - s0 + ds) < 0.5 * abs(ds) + 6 and abs(t - t0 + dt) < 0.5 * abs(dt) + 6, (ds, dt, s, t)
        p = ayarli(sicaklik=s, ton=t)
        assert I.temizle(json.loads(json.dumps(p))) == p
        s16, t16 = I.otomatik_beyaz(boyali.astype(np.uint16) * 257, kirp)
        assert abs(s16 - s) <= 1 and abs(t16 - t) <= 1
    for v in (0, 90, 255):
        assert I.otomatik_beyaz(np.full((40, 60, 3), v, np.uint8), kirp) is None
    s, t = I.otomatik_beyaz(np.full((40, 60, 3), (230, 120, 20), np.uint8), kirp)
    assert -60 <= s < 0 and abs(t) <= 40, "tek renk fotoğrafta düzeltme sınırlı kalmalı"


def test_otomatik_isik():
    kirp = I.varsayilan()["kirp"]

    def orta(im, p):
        return np.median(I.isle(im, p))
    iyi = ornek(600, 400)
    koyu = (iyi * 0.3).astype(np.uint8)
    p = ayarli(**I.otomatik_isik(koyu, kirp))
    assert orta(koyu, p) > orta(koyu, ayarli()) + 0.1
    assert (I.isle(koyu, p) >= 0.999).mean() < 0.02, "parlak yerler patlamamalı"
    parlak = (255 - (255 - iyi) * 0.3).astype(np.uint8)
    assert orta(parlak, ayarli(**I.otomatik_isik(parlak, kirp))) < orta(parlak, ayarli()) - 0.05
    assert abs(I.otomatik_isik(iyi, kirp)["pozlama"]) < 0.5, "iyi pozlanmış fotoğrafa az dokunmalı"
    for v in (0, 90, 255):
        assert not any(I.otomatik_isik(np.full((40, 60, 3), v, np.uint8), kirp).values())
    q = ayarli(**I.otomatik_isik(koyu, kirp))
    assert I.temizle(json.loads(json.dumps(q))) == q


def test_leke():
    gurultu = np.random.default_rng(3).normal(0, 5, (1200, 1800, 1))
    temiz = np.clip(ornek(1800, 1200) * 0.5 + 60 + gurultu, 0, 255).astype(np.uint8)
    for tur in (np.uint8, np.uint16):
        kat = 1 if tur == np.uint8 else 257
        im = temiz.astype(tur) * kat
        cv2.circle(im, (900, 500), 14, (0, 0, 0), -1)
        cv2.line(im, (300, 800), (420, 830), (0, 0, 0), 8)
        ham, orta = im.copy(), I.kucult(im, 900)
        p = ayarli()
        for n, r in (([[900 / 1800, 500 / 1800]], 0.012), ([[300 / 1800, 800 / 1800], [420 / 1800, 830 / 1800]], 0.006)):
            p["lekeler"].append(I.yeni_leke(orta, p["lekeler"], n, r))
        assert all(l["k"] for l in p["lekeler"])
        assert I.temizle(json.loads(json.dumps(p))) == p
        for boy in (im, orta):  # tam boyda da önizlemede de kapanmalı
            k = boy.shape[1] / 1800
            c, t = I.isle(boy, p), I.isle(I.kucult(temiz, boy.shape[1]), ayarli())
            for x, y in ((900, 500), (300, 800), (360, 815), (420, 830)):
                x, y = round(x * k), round(y * k)
                assert np.abs(c[y - 3:y + 4, x - 3:x + 4].mean((0, 1)) - t[y - 3:y + 4, x - 3:x + 4].mean((0, 1))).max() < 0.06
        assert np.array_equal(im, ham), "kaynak değişmemeli"
        d = np.abs(I.isle(im, p) - I.isle(im, ayarli())).max(2)
        assert d[:440].max() == 0 and d[:, 1100:].max() == 0
        assert np.abs(I.isle(im, p, (850, 450, 950, 550)) - I.isle(im, p)[450:550, 850:950]).max() < 0.01
        # önbellek: yeni leke öncekileri yeniden işlemez, kaldırınca baştan hesaplanır
        assert I.lekesiz(im, p["lekeler"]) is I.lekesiz(im, p["lekeler"])
        iki = I.lekesiz(im, p["lekeler"])
        I.lekesiz(im, p["lekeler"][:1])
        assert np.array_equal(I.lekesiz(im, p["lekeler"]), iki) and I.lekesiz(im, []) is im
    del im, orta, boy
    I.lekesiz(IM, [])
    assert not I._leke_onbellek, "kapanan fotoğrafın kopyası bellekte kalmamalı"
    kenar = ornek(200, 150)
    I.isle(kenar, ayarli(lekeler=[{"n": [[0.0, 0.0]], "r": 0.2, "k": None}, {"n": [[4.0, 4.0]], "r": 0.01, "k": None},
                                  {"n": [[0.5, 0.4]], "r": 0.05, "k": [3.0, 3.0]}]))  # kenarda, dışarıda, bozuk kayma


def test_on_alti_bit():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        # Adobe RGB renkli profil: sonuç Pillow'un 8 bit çevirisiyle aynı olmalı
        icc = bytearray(dosya.SRGB.tobytes())
        for i in range(struct.unpack(">I", icc[128:132])[0]):
            ad, y, _ = struct.unpack(">4sII", icc[132 + 12 * i:144 + 12 * i])
            renk = {b"rXYZ": (0.60974, 0.31111, 0.01947), b"gXYZ": (0.20528, 0.62567, 0.06087),
                    b"bXYZ": (0.14919, 0.06322, 0.74457)}.get(ad)
            if renk:
                icc[y + 8:y + 20] = struct.pack(">3i", *(round(v * 65536) for v in renk))
        icc = bytes(icc)
        a8 = np.random.default_rng(2).integers(40, 200, (60, 90, 3), np.uint8)
        a8[:, :, 1:] = a8[:, :, 1:] // 2 + a8[:, :, :1] // 2
        a16 = a8.astype(np.uint16) * 257
        beklenen = np.array(ImageCms.profileToProfile(Image.fromarray(a8), ImageCms.ImageCmsProfile(io.BytesIO(icc)),
                                                      dosya.SRGB, outputMode="RGB")).astype(int)
        assert np.abs(dosya._srgbye(a16, icc) / 257 - beklenen).max() < 2.5
        assert np.abs(beklenen - a8).max() > 8, "profil gerçekten renk değiştirmeli"
        assert np.abs(dosya._srgbye(a16, dosya.SRGB.tobytes()).astype(int) - a16).max() < 80
        assert dosya._srgbye(a16, b"bozuk") is a16
        # dosyadan: PNG içindeki profil ve çekim bilgisi okunur
        yol = d / "a.png"
        cv2.imwrite(str(yol), a16[..., ::-1])
        e = Image.Exif()
        e[272], e[274] = "Kamera X", 6
        b = yol.read_bytes()

        def parca(ad, veri):
            return struct.pack(">I", len(veri)) + ad + veri + struct.pack(">I", zlib.crc32(ad + veri))
        ek = parca(b"iCCP", b"p\0\0" + zlib.compress(icc)) + parca(b"eXIf", e.tobytes()[6:])
        yol.write_bytes(b[:33] + ek + b[33:])
        c, exif = dosya.ac(yol)
        x = Image.Exif()
        x.load(exif)
        assert x.get(272) == "Kamera X" and 274 not in x
        assert c.dtype == np.uint16 and c.shape == (90, 60, 3), c.shape
        assert np.abs(c / 257 - np.rot90(beklenen, -1)).max() < 2.5
        # saydam yer beyaz
        s = np.zeros((20, 30, 4), np.uint16)
        s[:, 15:] = (0, 0, 65535, 65535)
        cv2.imwrite(str(d / "s.png"), s)
        c, _ = dosya.ac(d / "s.png")
        assert c[5, 5].tolist() == [65535] * 3 and c[5, 20].tolist() == [65535, 0, 0]


def test_temizle():
    for cop in (None, [], {"pozlama": "x", "egri": 3, "yildiz": "x", "kirp": {"kutu": [1, 1, 0, 0], "dikey_p": []}, "maskeler": [1, {"tur": "y"}]},
                {"pozlama": float("nan"), "maskeler": 5, "lekeler": [1, {"n": []}, {"n": "x"}]}):
        assert I.temizle(cop) == I.varsayilan()
    assert I.temizle({"pozlama": 99})["pozlama"] == 5
    json.dumps(I.temizle(copy.deepcopy(I.varsayilan())))


def test_cekim():
    e = Image.Exif()
    e[271], e[272], e[274] = "Canon", "EOS R5", 6
    e.get_ifd(0x8769).update({34855: 400, 37386: 50.0, 33437: 2.8, 33434: 1 / 200, 42036: "RF50mm"})
    with tempfile.TemporaryDirectory() as d:
        yol = Path(d) / "a.jpg"
        Image.fromarray(ornek(90, 60)).save(yol, exif=e.tobytes())
        assert dosya.cekim(yol, dosya.ac(yol)[1]) == ("ISO 400 · 50 mm · f/2.8 · 1/200 sn", "Canon EOS R5\nRF50mm")
        Image.fromarray(ornek(90, 60)).save(yol)
        assert dosya.cekim(yol, dosya.ac(yol)[1]) == dosya.cekim(yol, b"bozuk") == ("", "")
        # bozuk ayar dosyası: yıldız okurken yerinden oynamaz
        dosya.ayar_yolu(yol).write_text("{bozuk")
        assert dosya.kunye_oku(yol)["yildiz"] == 0 and dosya.ayar_yolu(yol).exists()
        dosya.json_yaz(dosya.ayar_yolu(yol), {"yildiz": 9, "bayrak": -7, "renk_etiketi": "x"})
        assert I.isaretler(dosya.kunye_oku(yol)) == {"yildiz": 5, "bayrak": -1, "renk_etiketi": 0}
        assert dosya.kunye_oku(yol)["yildiz"] == 5


def test_raw_kucuk_resimsiz():
    """Telefonların DNG'sinde gömülü küçük resim olmayabilir; o zaman fotoğrafın kendisinden yapılır."""
    import rawpy

    class Raw:
        __enter__ = lambda s: s
        __exit__ = lambda s, *a: None

        def extract_thumb(self):
            raise rawpy.LibRawNoThumbnailError()

        def postprocess(self, **_):
            return np.zeros((600, 400, 3), np.uint8)
    gercek, rawpy.imread = rawpy.imread, lambda f: Raw()
    try:
        with tempfile.TemporaryDirectory() as d:
            yol = Path(d) / "a.dng"
            yol.write_bytes(b"x")
            assert dosya.kucuk_resim(yol).shape == (160, 107, 3)
    finally:
        rawpy.imread = gercek


def test_cekim_isigi():
    """Matris, RAW'ın o ışığın çarpanlarıyla açılmış hâlini verir; patlamış yer beyaz, kaynak olduğu gibi kalır."""
    import rawpy
    P = np.array([[1.6, -0.7, 0.1], [-0.2, 1.4, -0.2], [0.0, -0.8, 1.8]])
    kamera, d65 = np.array([1.0, 1.0, 3.1]), np.array([2.0, 1.0, 1.7])

    class Raw:
        __enter__ = lambda s: s
        __exit__ = lambda s, *a: None
        camera_whitebalance, daylight_whitebalance = [*kamera, 0], [*d65, 0]
        color_matrix = np.c_[P, np.zeros(3)]

    def ac(ham, carpan):
        d = np.clip((ham * carpan) @ P.T, 0, 1)
        return (np.where(d < 0.018, d * 4.5, 1.099 * d ** 0.45 - 0.099) * 65535 + 0.5).astype(np.uint16)
    gercek, rawpy.imread = rawpy.imread, lambda f: Raw()
    try:
        with tempfile.TemporaryDirectory() as d:
            yol = Path(d) / "a.dng"
            yol.write_bytes(b"x")
            M = {ad: dosya.isik_matrisi(yol, ad) for ad in I.CEKIM_ISIGI}
            Raw.camera_whitebalance = [0, 0, 0, 0]
            assert dosya.isik_matrisi(yol, "gun") is None
    finally:
        rawpy.imread = gercek
    carpan = {ad: np.diag(np.linalg.inv(P) @ np.array(m) @ P) * kamera for ad, m in M.items()}
    assert np.allclose(carpan["bulut"], d65, rtol=0.03)  # 6500 K, LibRaw'ın D65'iyle aynı ışık
    kb = {ad: c[0] / c[2] for ad, c in carpan.items()}
    assert kb["ampul"] < kb["gun"] < kb["bulut"]  # soğuk ışık fotoğrafı ısıtır
    ham = np.random.default_rng(3).uniform(0.09, 0.11, (300, 40, 3)) / [1.4, 1, 2.2]
    im = ac(ham, kamera)
    for ad, m in M.items():
        p = {**I.varsayilan(), "cekim_isigi": {"ad": ad, "m": m}}
        assert I.temizle(p) == p
        once = im.copy()
        a, b = I.objektif(im, p).astype(int), ac(ham, carpan[ad]).astype(int)
        icte = (im.min(2) > 0) & (b.min(2) > 0)
        assert icte.mean() > 0.5 and np.abs(a - b)[icte].max() < 120, (ad, icte.mean(), np.abs(a - b)[icte].max())
        assert (im == once).all() and (I.objektif(np.full_like(im, 65535), p) == 65535).all()
        assert I.objektif(im, {**p, "bozulma": 20.0}).shape == im.shape
        assert I.fark_adi(I.varsayilan(), p) == f"Çekim ışığı: {I.CEKIM_ISIGI[ad][0]}"
    for bozuk in ("gun", {"ad": "yok", "m": M["gun"]}, {"ad": "gun", "m": [[1, 2]]}, {"ad": ["gun"], "m": M["gun"]}, {"ad": "gun"}):
        assert I.temizle({"cekim_isigi": bozuk})["cekim_isigi"] is None


def hiz():
    p = ayarli(**HEPSI)
    p["maskeler"] = [I.yeni_maske("dairesel")]
    p["maskeler"][0]["ayar"]["pozlama"] = 1
    I.isle(ornek(400, 300), p)
    for boy, tekrar in ((800, 5), (1600, 3), (6000, 1)):
        im = ornek(boy, boy * 2 // 3)
        t = time.perf_counter()
        for _ in range(tekrar):
            I.isle(im, p)
        print(f"{boy} px, 15 ayar birden: {(time.perf_counter() - t) / tekrar * 1000:.0f} ms")


if __name__ == "__main__":
    if sys.argv[1:] == ["hiz"]:
        hiz()
    else:
        for ad, f in list(globals().items()):
            if ad.startswith("test_") and (not sys.argv[1:] or ad in sys.argv[1:]):
                f()
                print("tamam", ad)
