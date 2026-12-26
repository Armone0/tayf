# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Kolaj, HDR, çerçeve, filigran ve boyut sınırı kontrolleri. Çalıştır: python testler/test_coklu.py"""
import tempfile
import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

import ortam  # noqa: F401  tayf/ yolunu ekler, ilk sırada kalmalı
import coklu
import dosya
import islem as I
from test_islem import ornek


def test_kolaj():
    try:
        coklu.kolaj([], 100, 100, 0, (0, 0, 0))
        raise AssertionError("boş kolaj")
    except ValueError:
        pass
    r = np.random.default_rng(5)
    boylar = [(300, 200), (200, 300), (400, 300), (300, 300), (300, 400)]  # gerçek fotoğraf oranları
    t, en_az, en_cok_kirpma = time.perf_counter(), 9, 0
    for n in (2, 3, 4, 5, 8, 10, 20):
        for W, H in ((600, 600), (400, 700), (900, 500)):
            for bosluk in (0, 6, max(W, H) // 10):
                secim = [boylar[i] for i in r.integers(0, 5, n)]
                resimler = [np.full((h, w, 3), (i + 1, 0, 0), np.uint8) for i, (w, h) in enumerate(secim)]
                s = coklu.kolaj(resimler, W, H, bosluk, (255, 255, 255))
                assert s.shape == (H, W, 3)
                paylar = np.array([(s[..., 0] == i + 1).sum() for i in range(n)])
                assert paylar.min() > 0, (n, W, H, bosluk, "kaybolan fotoğraf")
                if bosluk == 0:
                    assert paylar.sum() == W * H, "boşluk 0 iken arada çizgi kalmamalı"
                else:
                    assert (s[:bosluk] == 255).all() and (s[-bosluk + 1:] == 255).all() and (s[:, :bosluk] == 255).all() and (s[:, -bosluk + 1:] == 255).all()
                if bosluk <= 6:
                    en_az = min(en_az, paylar.min() / paylar.mean())
                    for i, (w, h) in enumerate(secim):
                        y, x = np.nonzero(s[..., 0] == i + 1)
                        en_cok_kirpma = max(en_cok_kirpma, abs(np.log(np.ptp(x) / np.ptp(y) / (w / h))))
    print(f"  63 kolaj {time.perf_counter() - t:.1f} sn; en küçük fotoğraf ortalamanın {en_az:.2f} katı, en çok kırpma %{100 * (1 - np.exp(-en_cok_kirpma)):.0f}")
    assert en_az > 0.2 and en_cok_kirpma < 0.8  # ölçülen 0.25 ve 0.71: iki fotoğraf sayfaya ancak bu kadar uyuyor


def test_hdr():
    r = np.random.default_rng(3)
    s = cv2.GaussianBlur(r.random((900, 1300)).astype(np.float32), (0, 0), 6)
    s = (s - s.min()) / np.ptp(s)
    isik = np.dstack([s, s * 0.9, s * 0.8]) * np.geomspace(0.01, 3.0, 1300, dtype=np.float32)[None, :, None]  # solu karanlık, sağı çok parlak

    def cek(ev, dx=0, dy=0, aci=0):
        M = cv2.getRotationMatrix2D((650, 450), aci, 1)
        M[:, 2] += dx, dy
        x = cv2.warpAffine(isik, M, (1300, 900), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
        return (np.clip(x * 2.0 ** ev, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8)[50:-50, 50:-50]
    orta, duz = cek(0), coklu.hdr([cek(-2), cek(0), cek(2)])
    kaymis = coklu.hdr([cek(-2, 14, -9, 0.6), cek(0), cek(2, -11, 6, -0.5)])
    assert duz.dtype == np.uint16 and duz.shape == orta.shape and kaymis.shape[0] > 700
    d = duz / 65535
    assert (orta[:, -200:] == 255).all(2).mean() > 0.05 and (d[:, -200:] > 0.995).all(2).mean() < 0.01, "patlayan yer kurtarılmalı"
    koyu, acik = np.median(orta[:, :150]) / 255, np.median(cek(2)[:, :150]) / 255
    print(f"  karanlık köşe {koyu:.2f} -> {np.median(d[:, :150]):.2f}")
    assert koyu < 0.25 and np.median(d[:, :150]) > (koyu + acik) / 2, "karanlık açılmalı"
    y, x = ((np.array(duz.shape) - kaymis.shape) // 2)[:2]
    k = kaymis / 65535
    fark = np.abs(k - d[y:y + k.shape[0], x:x + k.shape[1]]).mean()
    hizasiz = np.abs(coklu.cv2.createMergeMertens(1, 1, 1).process([a.astype(np.float32) for a in (cek(-2, 14, -9, 0.6), cek(0), cek(2, -11, 6, -0.5))]) - d).mean()
    print(f"  hizalı fark {fark:.4f}, hizalanmasa {hizasiz:.4f}")
    assert fark < hizasiz / 3 and fark < 0.012
    for kotu in ([orta, orta[:-10]], [orta, orta.transpose(1, 0, 2)]):
        try:
            coklu.hdr(kotu)
            raise SystemExit("farklı boyda fotoğrafları kabul etti")
        except ValueError:
            pass
    duzluk = np.full((300, 400, 3), 128, np.uint8)
    assert coklu.hdr([duzluk, duzluk]).shape == duzluk.shape  # hizalanacak ayrıntı yok: çökmemeli


def test_hareket_izi():
    """Kareler arasında yer değiştiren nesne iz bırakmaz, yalnız ortadaki çekimdeki yerinde durur."""
    r = np.random.default_rng(3)
    s = cv2.normalize(cv2.GaussianBlur(r.random((500, 700)).astype(np.float32), (0, 0), 5), None, 0.1, 0.5, cv2.NORM_MINMAX)

    def cek(ev, x):
        k = np.dstack([s, s * 0.9, s * 0.8])
        if x is not None:
            k[200:300, x:x + 50] = (0.03, 0.05, 0.3)
        return (np.clip(k * 2.0 ** ev, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8)
    for ad, birlestir, evler in (("hdr", coklu.hdr, (-1.5, 0, 1.5)), ("odak", coklu.odak, (0, 0, 0))):
        bos = birlestir([cek(e, None) for e in evler]) / 65535
        dolu = birlestir([cek(e, x) for e, x in zip(evler, (100, 300, 500))]) / 65535
        assert bos.shape == dolu.shape == (500, 700, 3), ad
        iz = max(np.abs(dolu - bos)[210:290, x + 8:x + 42].mean() for x in (100, 500))
        nesne = np.abs(dolu - bos)[210:290, 308:342].mean()
        print(f"  {ad}: iz {iz:.3f}, nesne {nesne:.3f}")
        assert iz < 0.03 and nesne > 0.15, ad


def test_gokyuzu_degistir():
    im = np.full((600, 900, 3), (170, 195, 225), np.uint8)
    im[380:] = np.random.default_rng(0).integers(30, 110, (220, 900, 3), np.uint8)
    im[200:380, 400:404] = 20  # ince direk
    gok = np.full((500, 1000, 3), (230, 130, 70), np.uint8)
    gok[420:] = np.random.default_rng(1).integers(0, 90, (80, 1000, 3), np.uint8)
    s = coklu.gokyuzu_degistir(im, gok)
    assert s.shape == im.shape and s.dtype == np.uint8 and np.abs(s[20:340, 20:380].astype(int) - (230, 130, 70)).max() < 12, "gökyüzü yenisi"
    assert np.corrcoef(s[420:].ravel(), im[420:].ravel())[0, 1] > 0.9 and s[420:, :, 0].mean() > s[420:, :, 2].mean(), "yer durur, ışığı ısınır"
    assert s[260:340, 401:403].max() < 80, "gökyüzünün önündeki ince direk durur"
    duvar = np.random.default_rng(2).integers(0, 255, (300, 400, 3), np.uint8)
    for a, b, soz in ((duvar, gok, "bulunamadı"), (im, duvar, "Seçtiğin")):
        try:
            coklu.gokyuzu_degistir(a, b)
            raise AssertionError("gökyüzü olmayan fotoğrafta durmalı")
        except ValueError as e:
            assert soz in str(e)


def test_uzun_pozlama():
    """Durağan yer aynı kalır, bir karede geçen silinir; yıldız izi en parlağı tutar."""
    taban = ornek(300, 200)
    kareler = [taban.copy() for _ in range(12)]
    for i, k in enumerate(kareler):
        k[90:100, 20 * i:20 * i + 20] = 0
    y = coklu.uzun_pozlama(iter(kareler)) / 65535
    assert np.abs(y - taban / 255)[:80].max() < 0.01 and np.abs(y - taban / 255)[90:100, :240].mean() < 0.04
    gece = [np.full((60, 200, 3), 5, np.uint8) for _ in range(10)]
    for i, k in enumerate(gece):
        k[30, 20 * i:20 * i + 20] = 220
    y = coklu.yildiz_izi(iter(gece)) >> 8
    assert (y[30] >= 219).all() and (y[:29] == 5).all()
    for f in (coklu.uzun_pozlama, coklu.yildiz_izi):
        try:
            f([taban, taban[:-4]])
            raise SystemExit("farklı boyda fotoğrafları kabul etti")
        except ValueError:
            pass


def test_moodboard_ve_kontakt():
    """Dizme kırpmaz, satırlar taşmaz ve binmez; palet baskın ve canlı renkleri bulur; kontakt baskıda sayfa ve sıra doğru."""
    oran = [1.5, 0.66, 1, 1.78, 0.75, 1.5, 1.5]
    k = coklu.yan_yana(oran, 1200, 300, 16)
    assert len(k) == 7 and all(abs(w / h - o) < 1e-6 for (_, _, w, h), o in zip(k, oran))
    for i, a in enumerate(k):
        assert a[0] >= 0 and a[0] + a[2] <= 1200.01
        assert all(a[0] + a[2] <= b[0] + 0.01 or b[0] + b[2] <= a[0] + 0.01 or a[1] + a[3] <= b[1] + 0.01 for b in k[i + 1:])
    r = np.full((90, 120, 3), (20, 40, 120), np.uint8)
    r[:20, :30] = 230, 40, 30
    p = coklu.ana_renkler([r, np.full((50, 50, 3), 240, np.uint8)])
    for renk in ((20, 40, 120), (230, 40, 30), (240, 240, 240)):
        assert min(np.abs(np.subtract(q, renk)).max() for q in p) < 12, (renk, p)
    renkler = [(i * 8, 255 - i * 8, 90) for i in range(30)]
    s = list(coklu.kontakt((np.full((60, 90, 3), c, np.uint8) for c in renkler), [f"çok uzun bir fotoğraf adı {i:03}.jpg" for i in range(30)], 4))
    assert len(s) == 2 and all(x.shape == (2339, 1654, 3) for x in s)
    assert all((s[0] == c).all(2).sum() > 20000 for c in renkler[:16]) and (s[1] == renkler[-1]).all(2).sum() > 20000
    with tempfile.TemporaryDirectory() as d:
        y = Path(d) / "k.pdf"
        dosya.pdf_yaz(y, iter(s), 200)
        assert y.read_bytes()[:5] == b"%PDF-" and y.read_bytes().count(b"/Type /Page\n") == 2


def test_odak():
    r = np.random.default_rng(5)
    net = cv2.resize(r.integers(0, 255, (300, 450, 3), np.uint8), (900, 600), interpolation=cv2.INTER_NEAREST)
    bulanik = cv2.GaussianBlur(net, (0, 0), 6)
    a, b = net.copy(), net.copy()
    a[:, 450:], b[:, :450] = bulanik[:, 450:], bulanik[:, :450]
    s = coklu.odak([a, b])
    assert s.dtype == np.uint16
    fark = [np.abs(x.astype(float)[40:-40, 40:-40] - net[40:-40, 40:-40]).mean() for x in (a, b, s / 257)] if s.shape == net.shape else None
    print("  fark", fark)
    assert fark and fark[2] < min(fark[:2]) / 4, "iki yarı da net olmalı"
    M = cv2.getRotationMatrix2D((450, 300), 0.4, 1.015)  # netlik değişince görüntü biraz büyür
    s = coklu.odak([a, cv2.warpAffine(b, M, (900, 600), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)])
    keskin = lambda x: cv2.Laplacian(x.astype(np.float32), cv2.CV_32F).std()
    h, w = s.shape[:2]
    assert min(keskin(s[60:-60, 60:w // 2 - 40] / 257), keskin(s[60:-60, w // 2 + 40:-60] / 257)) > keskin(net) / 2
    duz = np.full((300, 400, 3), 128, np.uint8)
    assert np.abs(coklu.odak([duz, duz]) / 257 - 128).max() < 1


def test_panorama():
    r = np.random.default_rng(4)
    sahne = cv2.resize(r.integers(0, 255, (60, 180, 3), np.uint8), (1800, 600), interpolation=cv2.INTER_CUBIC)
    for _ in range(150):
        x, y, b = int(r.integers(0, 1800)), int(r.integers(0, 600)), int(r.integers(8, 40))
        cv2.rectangle(sahne, (x, y), (x + b, y + b // 2), tuple(int(v) for v in r.integers(0, 255, 3)), -1)
    p = coklu.panorama([sahne[:, 0:800], sahne[:, 500:1300], sahne[:, 1000:1800]])
    assert p.dtype == np.uint8 and p.shape[1] > 1500 and p.shape[0] > 480 and not (p.max(2) == 0).all(0).any()
    try:
        coklu.panorama([np.full((300, 400, 3), 90, np.uint8), np.full((300, 400, 3), 200, np.uint8)])
        raise AssertionError("ilgisiz kareler birleşmemeli")
    except ValueError:
        pass


def test_susle(d):
    c = ornek(900, 600)
    ilk = c.copy()
    yok = dosya.sus_temizle({"boy": "x", "kenar": None})
    assert yok == dosya.SUS and dosya.susle(c, yok) is c
    bozuk = dosya.sus_temizle({"cerceve": "a:b", "renk": "mor gibi", "filigran": "x", "yer": "ay", "kenar": -5, "boy": 9999, "saydam": 0})
    assert bozuk == {**dosya.SUS, "kenar": 0, "boy": 100, "saydam": 10}, "bozuk kayıt başlangıca döner"
    for tur, (a, b) in (("1:1", (1, 1)), ("4:5", (4, 5)), ("9:16", (9, 16))):
        s = dosya.susle(c, {**yok, "cerceve": tur, "kenar": 0, "renk": "#102030"})
        h, w = s.shape[:2]
        assert abs(w / h - a / b) < 0.003 and w >= 900 and tuple(s[0, 0]) == (0x10, 0x20, 0x30)
        assert np.array_equal(s[(h - 600) // 2:(h - 600) // 2 + 600, (w - 900) // 2:(w - 900) // 2 + 900], c), "fotoğraf kırpılmamalı"
    assert dosya.susle(c, {**yok, "cerceve": "kenar", "kenar": 10}).shape == (780, 1080, 3)
    logo = d / "logo.png"
    a = np.zeros((50, 100, 4), np.uint8)
    a[10:40, 10:90] = (255, 0, 0, 255)
    Image.fromarray(a).save(logo)
    kose = {"sag alt": (slice(300, None), slice(450, None)), "sol ust": (slice(0, 300), slice(0, 450))}
    for tur in ("yazi", "logo"):
        for yer, dilim in kose.items():
            f = {**yok, "filigran": tur, "yazi": "© Şule ğ", "logo": str(logo), "yer": yer, "saydam": 100, "boy": 40}
            s = dosya.susle(c, f)
            fark = (s != c).any(2)
            assert fark[dilim].sum() > 500 and fark.sum() == fark[dilim].sum(), (tur, yer)
            on_alti = dosya.susle(c.astype(np.uint16) * 257, f)
            assert np.abs(on_alti / 257 - s).max() < 1.5
    assert dosya.susle(c[:20, :30], {**yok, "filigran": "yazi", "yazi": "çok uzun bir yazı", "boy": 100}).shape == (20, 30, 3)
    assert np.array_equal(c, ilk)
    # dosya: uzun kenar çerçeve dahil, boyut sınırı tutar, kalite gereğinden çok düşmez
    p, im = I.varsayilan(), ornek(3000, 2000)
    r = np.random.default_rng(1)
    im = np.clip(im + r.normal(0, 14, im.shape), 0, 255).astype(np.uint8)
    dosya.disa_aktar(None, d / "k.jpg", im, p, 92, 1080, sus={**yok, "cerceve": "1:1"})
    assert Image.open(d / "k.jpg").size == (1080, 1080)
    dosya.disa_aktar(None, d / "tam.jpg", im, p, 95)
    tam = (d / "tam.jpg").stat().st_size
    t = time.perf_counter()
    for sinir in (tam // 2, 150_000):
        dosya.disa_aktar(None, d / "s.jpg", im, p, 95, en_cok=sinir)
        boy = (d / "s.jpg").stat().st_size
        assert 0.6 * sinir < boy <= sinir, (sinir, boy)
    dosya.disa_aktar(None, d / "s.webp", im, p, 95, en_cok=150_000)
    assert 0.6 * 150_000 < (d / "s.webp").stat().st_size <= 150_000
    print(f"  6 MP, üç sınırlı kayıt {time.perf_counter() - t:.1f} sn; son boyut {Image.open(d / 's.jpg').size}")
    # keskinleştirme: kenar dikleşir, düz yer ve hafif gren aynı kalır, şerit sınırı iz bırakmaz, renk kaymaz
    k = np.full((1100, 300, 3), 90, np.uint16) * 257
    k[:, 150:] = 170 * 257
    k = cv2.GaussianBlur(k, (0, 0), 1)
    fark = {}
    for tur in dosya.KESKIN:
        s = dosya.keskinlestir(k, tur).astype(int)
        fark[tur] = np.abs(np.diff(s[0, :, 0])).max()
        assert s.shape == k.shape and (s[:, :130] == k[:, :130]).all() and np.ptp(s, 0).max() <= 1 and np.ptp(s, 2).max() <= 1
    assert np.abs(np.diff(k[0, :, 0].astype(int))).max() < fark["ekran"] < fark["baski"]
    gren = np.clip(np.random.default_rng(2).normal(120, 1.2, (200, 200, 1)), 0, 255).astype(np.uint8).repeat(3, 2)
    assert dosya.keskinlestir(gren, "baski").std() < gren.std() * 1.5
    dosya.disa_aktar(None, d / "n.png", im, p, uzun=800)
    dosya.disa_aktar(None, d / "e.png", im, p, uzun=800, keskin="ekran")
    n, e = (np.array(Image.open(d / a)) for a in ("n.png", "e.png"))
    assert n.shape == e.shape and e.std() > n.std()
    (d / "x.jpg").write_bytes(b"")
    assert dosya.bos_ad(d / "x.jpg").name == "x (1).jpg" and dosya.bos_ad(d / "y.jpg").name == "y.jpg"


if __name__ == "__main__":
    test_kolaj()
    test_hdr()
    test_hareket_izi()
    test_moodboard_ve_kontakt()
    test_uzun_pozlama()
    test_gokyuzu_degistir()
    test_odak()
    test_panorama()
    with tempfile.TemporaryDirectory() as d:
        test_susle(Path(d))
    print("tamam: kolaj, hdr, panorama, süs")
