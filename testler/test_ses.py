# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Müzik motoru: ses dosyaları, çalgılar, efektler, mikser, proje ve MIDI dosyaları. Çalıştır: python testler/test_ses.py"""
import base64
import copy
import json
import struct
import sys
import tempfile
import time
import zipfile
import zlib
from pathlib import Path

import ortam  # noqa: F401  tayf/ yolunu ekler, ilk sırada kalmalı
import calisma  # noqa: F401  PyQt5'ten önce kalmalı
import numpy as np
from PyQt5.QtCore import QCoreApplication

import beste
import besteci
import calgi
import derin
import gercek
import vst
import kayitli
import klip
import makam
import modul
import motor
import olcum
import otomasyon
import ses
import sesefekt
import seshizmet
import tabnota
from beste import ADIM, OLCU, PPQ
from ses import BLOK, HIZ


def hata(f):
    try:
        f()
    except ValueError as e:
        return str(e)
    raise AssertionError("ValueError bekleniyordu")


def sinus(f, n, g=0.5):
    x = (g * np.sin(2 * np.pi * f * np.arange(n) / HIZ)).astype(np.float32)
    return np.stack([x, x])


def tepe_hz(x):
    f = np.abs(np.fft.rfft(x[0] * np.hanning(x.shape[1])))
    return np.argmax(f) * HIZ / x.shape[1]


def dosyalar(d):
    x = sinus(440, HIZ)
    for ad, (uz, _) in ses.KAYIT.items():
        yol = d / f"ses ş{uz}"
        ses.yaz(yol, x, ad)
        y = ses.oku(yol)
        assert y.dtype == np.float32 and abs(y.shape[1] - HIZ) < 3000, ad
        assert abs(tepe_hz(y) - 440) < 2 and abs(np.abs(y).max() - 0.5) < 0.02, ad
    assert {f.name for f in d.iterdir()} == {"ses ş.wav", "ses ş.mp3", "ses ş.flac", "ses ş.ogg"}, "geçici dosya kalmaz"
    ses.wav_yaz(d / "a.wav", x, 24)
    assert np.abs(ses.wav_oku(d / "a.wav") - x).max() < 1e-6
    (d / "bozuk.wav").write_bytes(b"RIFF0000WAVEfmt ")
    hata(lambda: ses.oku(d / "bozuk.wav"))
    (d / "kisa.wav").write_bytes(b"RIFF0000WAVEfmt \x08\0\0\0" + bytes(8) + b"data\0\0\0\0")
    hata(lambda: ses.oku(d / "kisa.wav"))
    b = bytearray(ses.wav_bayt(sinus(440, 4000)))
    b[24:28] = struct.pack("<I", 1)  # saniyede 1 örnek yazan dosya belleği doldurmaz
    (d / "yavas.wav").write_bytes(b)
    assert "uzun" in hata(lambda: ses.oku(d / "yavas.wav"))


def calgilar():
    for grup in calgi.HAZIR.values():
        for ad, (tur, a) in grup.items():
            x = calgi.uret(tur, {**calgi.varsayilan(tur), **a}, 60, HIZ // 4)
            assert x.dtype == np.float32 and x.shape[0] == 2 and np.isfinite(x).all() and 0.02 < np.abs(x).max() < 1.6, ad
            assert np.abs(x[:, -8:]).max() < 0.01, f"{ad} sonda tık yapmaz"
    for ad, perde in (("Piyano", 69), ("Bağlama", 57), ("Org", 69), ("Yumuşak solo", 69)):  # doğru perde
        tur, a = calgi.hazir(ad)
        x = calgi.uret(tur, {**calgi.varsayilan(tur), **a}, perde, HIZ)[:, 4000:44000]
        f = np.abs(np.fft.rfft(x[0] * np.hanning(x.shape[1])))
        beklenen = ses.hz(perde)
        k = np.arange(len(f)) * HIZ / x.shape[1]
        yakin = (k > beklenen * 0.94) & (k < beklenen * 1.06)
        assert abs(k[yakin][np.argmax(f[yakin])] - beklenen) < beklenen * 0.012, ad
    kayit = sinus(440, HIZ)  # ses dosyası: bir oktav yukarısı iki kat tiz; "bırakınca sus" kapalıysa sonuna kadar çalar
    a = {**calgi.varsayilan("ornek"), "ses": "a"}
    for sus, uzun in (("Hayır", HIZ // 2), ("Evet", HIZ // 8)):
        x = calgi.uret("ornek", {**a, "tam": sus, "r": 0}, 72, HIZ // 8, {"a": kayit})
        assert abs(tepe_hz(x) - 880) < 8 and abs(x.shape[1] - uzun) < 600, (sus, x.shape)
    assert calgi.uret("ornek", {**a, "ses": "yok"}, 60, HIZ, {}).shape[0] == 2, "eksik ses dosyası çalmayı bozmaz"


def derin_calgilar(d):
    """Dalga tablosu, toplamalı, dörtlü FM, tanecikli ve yaylı tel; kendi kaydından beslenme ve dosya biçimi."""
    for h in derin.HAZIR.values():
        for ad, (tur, ayar) in h.items():
            tanim = {x[0]: x for x in calgi.AYARLAR[tur]}
            assert all(k in tanim and (v in tanim[k][2] if isinstance(tanim[k][2], tuple) else tanim[k][2] <= v <= tanim[k][3]) for k, v in ayar.items()), ad
            for p in (24, 60, 108):
                x = calgi.uret(tur, ayar, p, HIZ // 2)
                assert x.dtype == np.float32 and np.isfinite(x).all() and 0.02 < np.abs(x).max() < 1.6, (ad, p)
    for tur, ayar in (("tablo", {"gezz": 0}), ("topla", {}), ("fm4", {"acik": 0}), ("yayli", {"vib": 0}), ("yayli", {"vib": 0, "calgi": "Viyolonsel"}), ("tane", {"pdag": 0, "dagil": 0})):
        f = ses.perde(calgi.uret(tur, ayar, 57, HIZ)[0][HIZ // 2:HIZ // 2 + 8192])
        assert f and abs(12 * np.log2(f / ses.hz(57))) < 0.25, (tur, f)
    # tiz notada üst sesler katlanmaz: harmoniklerin arası boştur
    for tur, ayar in (("tablo", {"t1": "Eşzamanlı testere", "gezz": 0}), ("fm4", {"bag": "4 > 3 > 2 > 1", "acik": 0, "o4": 100, "g2": 60, "g3": 60, "g4": 60, "s1": 100, "s2": 100, "s3": 100, "s4": 100})):
        y = calgi.uret(tur, ayar, 93, 2 * HIZ)[0][HIZ // 2:HIZ // 2 + 32768]
        t, f = np.abs(np.fft.rfft(y * np.blackman(len(y)))) ** 2, np.fft.rfftfreq(len(y), 1 / HIZ) / ses.hz(93)
        assert t[(np.abs(f - np.round(f)) > 0.05) | (f < 0.5)].sum() < 1e-5 * t.sum(), tur
    # çizilen üst sesler
    y = calgi.uret("topla", {"cubuk": [0, 0, 100] + [0] * 29, "oynak": 0}, 57, HIZ)
    assert abs(tepe_hz(y[:, :HIZ]) - 660) < 3
    # kendi kaydından: dalga tablosu kaydın tınısını, taneler kaydın sesini alır
    kayit = calgi.uret("sentez", {"o1": "Kare", "o2duz": 0, "s": 100}, 52, HIZ)
    for tur, ayar in (("tablo", {"t1": "Kendi sesim", "gezz": 0}), ("tane", {"kay": "Kendi sesim", "temel": 52, "pdag": 0, "dagil": 0})):
        x = calgi.uret(tur, {**ayar, "ses": "a"}, 64, HIZ, {"a": kayit})
        f = ses.perde(x[0][HIZ // 2:HIZ // 2 + 8192])
        assert abs(12 * np.log2(f / ses.hz(64))) < 0.3, (tur, f)
        assert np.isfinite(calgi.uret(tur, ayar, 64, 4000)).all(), "kayıt seçilmemişken de çalar"
    assert calgi.sesleri("tane", {"kay": "Koro", "ses": "a"}) == set() and calgi.sesleri("tane", {"kay": "Kendi sesim", "ses": "a"}) == {"a"}
    v = beste.bos()
    beste.kanal_ekle(v, "tane", {"kay": "Kendi sesim", "ses": "a"}, "t")
    beste.kanal_ekle(v, "topla", {"cubuk": [50] * 32}, "c")
    beste.kaydet(v, {"a": kayit, "b": kayit}, d / "derin.tmz")
    v2, o2 = beste.ac(d / "derin.tmz")
    assert v2["surum"] == 7 and list(o2) == ["a"] and v2["kanallar"] == json.loads(json.dumps(v["kanallar"]))


def _isle(e, x, yan=None):
    n = x.shape[1] // BLOK
    return np.concatenate([e.isle(x[:, i * BLOK:(i + 1) * BLOK], None if yan is None else yan[:, i * BLOK:(i + 1) * BLOK]) for i in range(n)], 1)


def perde_efektleri():
    x = sinus(440, 2 * HIZ, 0.3)
    for yarim in (12, 7, -5, -12):
        e = sesefekt.PerdeKaydirma()
        e.a.update(yarim=yarim, kar=100)
        y = _isle(e, x)[:, HIZ // 2:HIZ // 2 + 32768]
        assert abs(tepe_hz(y) - 440 * 2 ** (yarim / 12)) < 1.5 and 0.18 < np.sqrt((y ** 2).mean()) < 0.24, yarim
    e = sesefekt.PerdeKaydirma()
    e.a.update(yarim=0, kar=50)
    y = _isle(e, x)
    assert np.abs(y[:, 4096:] - x[:, 4096 - e.GECIK:y.shape[1] - e.GECIK]).max() < 1e-4, "kuru ses efektliyle aynı anda çıkar"
    e = sesefekt.SiklikKaydirma()
    e.a.update(hz=100)
    assert abs(tepe_hz(_isle(e, x)[:, HIZ // 2:]) - 540) < 1.5
    # 40 sent tiz ses en yakın notaya, makamda koma sesine çekilir
    f = ses.hz(57.4)
    t = np.arange(2 * HIZ) / HIZ
    x = np.stack([sum(np.sin(2 * np.pi * f * k * t) / k for k in range(1, 12)) * 0.2] * 2).astype(np.float32)
    for ayar, hedef in (({}, 57), ({"kok": "Sol", "dizi": "Majör", "ek": 2}, 59), ({"kok": "Sol", "dizi": "Rast makamı", "guc": 0}, 57.4), ({"kok": "Fa", "dizi": "Rast makamı"}, 53 + 17 * 12 / 53)):
        e = sesefekt.PerdeDuzeltme()
        e.a.update(ayar)
        p = 69 + 12 * np.log2(ses.perde(_isle(e, x)[0][HIZ:HIZ + 8192]) / 440)
        assert abs(p - hedef) < 0.06, (ayar, p)
    # vokoder: ses kesilince taşıyıcı da susar
    x[:, HIZ:] = 0
    for tas in sesefekt.TASIYICI:
        e = sesefekt.Vokoder()
        e.a["tas"] = tas
        y = _isle(e, x, sinus(220, 2 * HIZ, 0.3))
        assert np.sqrt((y[:, HIZ // 2:HIZ] ** 2).mean()) > 0.02 and np.abs(y[:, -HIZ // 4:]).max() < 1e-3 and np.isfinite(y).all(), tas


def sahte_eklentiler():
    """Eklenti işleminin yerine testler/sahte_eklenti.py çalışır."""
    betik = str(Path(__file__).with_name("sahte_eklenti.py"))
    vst._komut = lambda *a: [sys.executable, betik, *a]


def eklentiler(d):
    """VST3: tarama, gecikme dengeleme, MIDI, denetimler, pencereden gelen durum, çökme."""
    sahte_eklentiler()
    k = d / "vst"
    (k / "alt").mkdir(parents=True)
    for ad in ("gecikmeli", "alt/calgi", "iki", "bozuk", "cokme"):
        (k / f"{ad}.vst3").write_bytes(b"x")
    eski_k, vst.klasorler = vst.klasorler, lambda ek=(): [Path(x) for x in ek]
    gorulen = []
    l = vst.tara([k], {}, lambda i, n, ad: gorulen.append(ad))
    b = {Path(y).stem: e for y, e in l.items()}
    assert len(gorulen) == 5 and [x["ad"] for x in b["iki"]["l"]] == ["Bir", "İki"] and b["calgi"]["l"][0]["calgi"] and "bozuk" in b["bozuk"]["hata"] and not b["bozuk"]["l"]
    assert vst.tara([k], l, lambda *a: gorulen.append(1)) == l and len(gorulen) == 5, "değişmeyen dosya yeniden açılmaz"
    vst.klasorler = eski_k
    vst.EK[:] = [str(k)]
    assert vst.izinli(k / "alt" / "calgi.vst3") and not vst.izinli(d / "x.vst3") and not vst.izinli(k / "x.dll") and not vst.izinli(k / ".." / "x.vst3")
    yabanci = vst.Bagli()  # tanınmayan yerden gelen eklenti açılmaz, bozuk durum hata vermez
    yabanci.esle({"yol": str(d / "x.vst3"), "ad": "Bir", "durum": "a"})
    assert yabanci.k.hazir.wait(5) and "klasör" in yabanci.k.hata and yabanci.k.surec is None
    # gecikmeli eklentiden geçen iz ile düz iz aynı anda duyulur, baştaki boşluk atılır
    v = beste.bos()
    x = np.zeros((2, HIZ), np.float32)
    x[:, 500:520] = 0.05
    for i in (1, 2):
        c = beste.kanal_ekle(v, "ornek", {"ses": "a"}, f"k{i}")
        c["iz"], c["duzey"] = i, 100
        v["desenler"][0]["nota"][str(c["id"])] = [[0, 24, 60, 100, 0]]
    duz = motor.dok(v, {"a": x}, False, 1)
    e = beste.efekt(v, "eklenti", yol=str(k / "gecikmeli.vst3"), ad="Bir")
    v["mikser"][1]["efekt"].append(e)
    y = motor.dok(v, {"a": x}, False, 1)
    n = min(duz.shape[1], y.shape[1], HIZ)
    assert n > 1000 and np.abs(y[:, :n] - duz[:, :n]).max() < 1e-4, np.abs(y[:, :n] - duz[:, :n]).max()
    e["ayar"].update(bag=["kazanc"] + [""] * 7, p1=0)  # denetim eklentinin ayarını sürer
    z = motor.dok(v, {"a": x}, False, 1)
    assert abs(np.abs(z).max() / np.abs(duz).max() - 0.5) < 0.02
    # çalgı: notanın perdesi, uzunluğu, gücü
    v = beste.bos()
    c = beste.kanal_ekle(v, "eklenti", {"yol": str(k / "alt" / "calgi.vst3"), "ad": "Bir", "durum": base64.b64encode(b"0.250").decode()}, "vst")
    v["desenler"][0]["nota"][str(c["id"])] = [[0, 96, 69, 100, 0]]
    v["tempo"] = 120
    y = motor.dok(v, {}, False, 1)
    assert abs(tepe_hz(y[:, 2000:20000]) - 440) < 4 and np.abs(y[:, 22050 + 600:]).max() < 1e-3 and np.abs(y[:, :20000]).max() > 0.02
    c["ayar"]["durum"] = ""
    assert abs(np.abs(motor.dok(v, {}, False, 1)).max() / np.abs(y).max() - 2) < 0.05, "saklanan durum eklentiye geri verilir"
    beste.kaydet(v, {}, d / "vst.tmz")
    v2, _ = beste.ac(d / "vst.tmz")
    assert v2["surum"] == 7 and v2["kanallar"][-1]["ayar"]["yol"] == c["ayar"]["yol"]
    # ayrı ses işlemi üzerinden: pencere açılır, orada değişen durum gelir; çöken eklenti ötekileri susturmaz
    s = seshizmet.SesMotoru(ayri=False)
    s.ac()
    e = beste.efekt(v, "eklenti", yol=str(k / "cokme.vst3"), ad="Bir")
    v["mikser"][0]["efekt"].append(e)
    s.yukle(v, False, 1, {})
    hedef, gelen = ("kanal", c["id"]), {}

    def bekle(kosul, sn=20):
        son = time.monotonic() + sn
        while time.monotonic() < son:
            QCoreApplication.processEvents()
            for h, x in s.eklenti_al().items():
                gelen[h] = {**x, "durum": x["durum"] or gelen.get(h, {}).get("durum", "")}
            if kosul():
                return True
            time.sleep(0.02)
        return False
    assert bekle(lambda: gelen.get(hedef, {}).get("hazir")) and [a[0] for a in gelen[hedef]["ayarlar"]] == ["kazanc", "ton"]
    s.eklentiye(hedef, "pencere")
    assert bekle(lambda: gelen[hedef]["acik"])
    s.eklentiye(hedef, "pencere", False)
    assert bekle(lambda: not gelen[hedef]["acik"] and gelen[hedef]["durum"]) and base64.b64decode(gelen[hedef]["durum"]) == b"0.250"
    s.bas(c["id"], 69)
    assert bekle(lambda: gelen.get(("efekt", e["id"]), {}).get("hata")) and not gelen[hedef]["hata"]
    s.eklentiye(("efekt", e["id"]), "yenile")
    assert bekle(lambda: gelen["efekt", e["id"]]["hazir"] and not gelen["efekt", e["id"]]["hata"])
    s.kapat()


def tanitim():
    """Her hazır sesin menüde çalan örneği duyulur, kısa ve patlamasız."""
    for h in calgi.HAZIR.values():
        for ad in h:
            x = calgi.tanit(ad)
            assert x.shape[0] == 2 and x.shape[1] <= 2.5 * HIZ and 0.45 < np.abs(x).max() <= 0.51 and np.abs(x[:, -1]).max() < 1e-3, (ad, x.shape)


def efektler():
    r = np.random.default_rng(3)
    x = (r.normal(0, 0.2, (2, 200 * BLOK))).astype(np.float32)
    for ad, sinif in sesefekt.EFEKTLER.items():
        for uc in (None, 1, 2):  # varsayılan, bütün ayarlar en altta, en üstte
            e = sinif()
            e.a = {k: g[-1] if uc is None or isinstance(g[0], tuple) else g[uc - 1] for k, _, *g in sinif.AYARLAR}
            c = np.concatenate([e.isle(x[:, i:i + BLOK].copy(), x[:, i:i + BLOK] if sinif.YAN else None) for i in range(0, x.shape[1], BLOK)], 1)
            assert c.shape == x.shape and c.dtype == np.float32 and np.isfinite(c).all() and np.abs(c).max() < 60, (ad, uc)
    e = sesefekt.EFEKTLER["sinir"]()  # tavanı aşmaz
    e.a = {**sesefekt.varsayilan("sinir"), "kaz": 24, "tavan": -1}
    c = np.concatenate([e.isle(x[:, i:i + BLOK].copy(), None) for i in range(0, x.shape[1], BLOK)], 1)
    assert np.abs(c).max() <= 10 ** (-1 / 20) + 1e-4
    e = sesefekt.EFEKTLER["eko"]()  # çizilen eğri gerçekten olan
    e.a = {**sesefekt.varsayilan("eko"), "b2": 12, "b2f": 1000}
    s = sinus(1000, 200 * BLOK, 0.1)
    c = np.concatenate([e.isle(s[:, i:i + BLOK].copy(), None) for i in range(0, s.shape[1], BLOK)], 1)
    assert abs(20 * np.log10(np.abs(c[:, -20000:]).max() / 0.1) - 12) < 0.3


def yeni_efektler():
    def kos(efekt, x, yuva=100, ornekler=None, **a):
        e = sesefekt.EFEKTLER[efekt]()
        e.a, e.ornekler = {**sesefekt.varsayilan(efekt), **a}, ornekler or {}
        return np.concatenate([e.calistir(x[:, i:i + BLOK].copy(), None, yuva) for i in range(0, x.shape[1], BLOK)], 1)

    r = np.random.default_rng(4)
    x = r.normal(0, 0.1, (2, 100 * BLOK)).astype(np.float32)
    d = np.zeros((2, 16 * BLOK), np.float32)
    d[:, 0] = 1
    # çok bantlı: sıkıştırmıyorken sıklık dengesi değişmez; yalnız gürültülü bant kısılır
    c = kos("cokbant", d, aoran=1, ooran=1, uoran=1)
    assert np.abs(20 * np.log10(np.abs(np.fft.rfft(c[0])))).max() < 0.01
    n = 200 * BLOK
    c = kos("cokbant", sinus(60, n, 0.7) + sinus(6000, n, 0.02), aesik=-30, aoran=10)[0, -44100:]
    s = np.abs(np.fft.rfft(c)) / 22050
    assert s[60] < 0.1 and abs(s[6000] - 0.02) < 0.002, (s[60], s[6000])
    # kayıtlı oda: kaydın kendisiyle evrişim, baştaki sessizlik atılır
    oda = np.zeros((2, 5000), np.float32)
    oda[:, 1000], oda[:, 1700] = 0.8, 0.6
    c = kos("kayitoda", d, yer="Kendi dosyam", kar=100, ses="o", ornekler={"o": oda})
    assert np.allclose(c[:, [0, 700]], [[0.8, 0.6]] * 2, atol=1e-3) and np.abs(np.delete(c, [0, 700], 1)).max() < 1e-3
    assert np.array_equal(kos("kayitoda", x, yer="Kendi dosyam"), x), "kayıt seçilmeden ses değişmez"
    # çizilen bozma: düz çizgi sesi değiştirmez, yatay çizgi tavandır
    s = sinus(300, 60 * BLOK, 0.6)
    c = kos("cizgi", s)
    assert np.abs(c[:, 8000:] - s[:, 8000 - 31:-31]).max() < 0.03
    c = kos("cizgi", s, **{f"n{i}": 20 for i in range(1, 11)})
    assert np.abs(c[:, 8000:]).max() < 0.27
    # yuva karışımı: kuru ses efektin gecikmesi kadar bekler, tarak süzgeci oluşmaz
    for tur in ("sinir", "bozma", "cizgi"):
        g = sesefekt.EFEKTLER[tur].GECIK
        assert np.allclose(kos(tur, x, 0)[:, g:], x[:, :-g]), tur
    c = kos("sinir", s, 50)
    assert np.abs(c[:, 8000:] - s[:, 8000 - 128:-128]).max() < 0.01
    # zaman oyunları: 120 vuruşta 1/4 = 22050 örnek
    x = r.normal(0, 0.1, (2, 130 * BLOK)).astype(np.float32)
    c = kos("oyun", x, tur="Ters", nota="1/4")
    assert np.allclose(c[:, 22050 + 1000], x[:, 22050 - 1000], atol=1e-4)
    c = kos("oyun", x, tur="Kekeme", nota="1/2", parca=4)
    b = np.round(44100 / 4).astype(int)
    assert np.allclose(c[:, 44100 + 500:44100 + b - 500], c[:, 44100 + b + 500:44100 + 2 * b - 500], atol=1e-4)
    # amfi: sıkı bozar, hoparlör tizleri keser; her zincir çalışır
    c = kos("amfi", sinus(200, 100 * BLOK, 0.3), tur="Sert", guc=80)[0, -44100:]
    s = np.abs(np.fft.rfft(c))
    assert s[600] > s[200] * 0.05 and s[9000:].max() < s[200] * 0.02
    v = beste.bos()
    for ad, l in sesefekt.ZINCIRLER.items():
        for tur, a in l:
            assert set(a) <= set(sesefekt.varsayilan(tur)), (ad, tur)
            assert beste.efekt_denetle(beste.efekt(v, tur, **a))["ayar"] == {**sesefekt.varsayilan(tur), **a}, (ad, tur)


def iz_ayarlari(d):
    v = bir_vurus()
    ilk = dok(v)
    v["mikser"][1]["faz"] = True
    assert np.allclose(dok(v), -ilk, atol=1e-6)
    v["mikser"][1].update(faz=False, pan=0)
    v["kanallar"][0]["pan"] = -100
    sol = dok(v)
    v["mikser"][1]["degis"] = True
    assert np.allclose(dok(v), sol[::-1], atol=1e-6) and np.abs(sol[1]).max() < 1e-6 < np.abs(sol[0]).max()
    v["mikser"][1].update(degis=False, gen=0)
    c = dok(v)
    assert np.allclose(c[0], c[1], atol=1e-6) and np.abs(c).max() > 0.01
    # dosya: yeni olan varsa 6. biçim, kayıtlı odanın kaydı dosyayla taşınır
    e = beste.efekt(v, "kayitoda", yer="Kendi dosyam", ses="oda")
    e["kar"] = 40
    v["mikser"][1]["efekt"].append(e)
    o = {"oda": np.ones((2, 100), np.float32) * 0.5, "boş": np.zeros((2, 9), np.float32)}
    beste.kaydet(v, o, d / "alti.tmz")
    v2, o2 = beste.ac(d / "alti.tmz")
    assert v2["surum"] == 6 and v2["mikser"] == v["mikser"] and list(o2) == ["oda"]
    # eski dosyada yeni alanlar yoktur
    for m in v["mikser"]:
        for k in beste.IZ_EK:
            del m[k]
        m["efekt"] = [{k: x for k, x in beste.efekt(v, "eko", b1=3).items() if k != "kar"}]
        for k in ("b4", "b4f", "b4q"):
            del m["efekt"][0]["ayar"][k]
    beste.kaydet(v, {}, d / "eski5.tmz")
    v2, _ = beste.ac(d / "eski5.tmz")
    assert v2["surum"] < 6 and v2["mikser"][1]["gen"] == 100 and v2["mikser"][1]["efekt"][0]["ayar"]["b4f"] == 14000 and v2["mikser"][1]["efekt"][0]["kar"] == 100
    # ekrandaki tayf çalan sesi gösterir
    m = motor.Motor()
    m.yukle(v2, True, None, {})
    assert m.tayf() is None
    m.izle = 1
    s = sinus(1000, 8 * BLOK, 0.5)[0]
    m.izlenen.extend(s.reshape(8, -1))
    t = m.tayf()
    assert abs(motor.TAYF_F[t.argmax()] - 1000) < 100 and abs(t.max() + 6) < 1.5


def bir_vurus(iz_sayisi=2):
    """Boş proje; 1. kanal her vuruşta."""
    v = beste.bos()
    v["desenler"][0]["nota"] = {"1": [[i * PPQ, 0, 60, 100, 0] for i in range(4)]}
    v["mikser"][0]["efekt"] = []
    return v


def dok(v, **k):
    return motor.dok(v, {}, False, 1, **k)


def mikser():
    v = bir_vurus()
    x = dok(v)
    bas = [int(np.argmax(np.abs(x[0, i * HIZ // 2:]) > 1e-4)) for i in range(4)]  # 120 vuruş/dk: yarım saniyede bir
    assert max(bas) - min(bas) <= 2, bas
    assert np.array_equal(x, dok(v)), "aynı proje hep aynı sesi verir"
    v2 = copy.deepcopy(v)
    v2["tempo"], v2["desenler"][0]["nota"] = 240, {"1": [[PPQ, 0, 60, 100, 0]]}
    assert abs(int(np.argmax(np.abs(dok(v2)[0]) > 1e-4)) - HIZ // 4 - bas[0]) <= 2
    # susturma ve tek çalma, kanalda ve mikserde
    v["desenler"][0]["nota"]["2"] = [[PPQ // 2, 0, 60, 100, 0]]
    iki = dok(v)
    v["kanallar"][1]["sessiz"] = True
    assert np.allclose(dok(v)[:, :HIZ * 2], x[:, :HIZ * 2], atol=1e-6)
    v["kanallar"][1]["sessiz"], v["mikser"][1]["solo"] = False, True
    assert np.allclose(dok(v)[:, :HIZ * 2], x[:, :HIZ * 2], atol=1e-6) and not np.allclose(iki[:, :HIZ], x[:, :HIZ], atol=1e-3)
    v["mikser"][1]["solo"] = False
    assert np.allclose(dok(v, izler=1)[:, :HIZ * 2], x[:, :HIZ * 2], atol=1e-6)
    # yön: tam solda sağ kanal susar
    v = bir_vurus()
    v["kanallar"][0]["pan"] = -100
    y = dok(v)
    assert np.abs(y[1]).max() < 1e-4 < np.abs(y[0]).max()
    # gönderme: 5. izin çıkışı kapalı değil, 1. izden yarım düzeyde ses alır
    v = bir_vurus()
    v["mikser"][1]["gonder"] = [[5, 100]]
    assert np.allclose(np.abs(dok(v)).max(), 2 * np.abs(x).max(), rtol=0.02)
    # yan zincir: bas, kick vurunca kısılır
    v = bir_vurus()
    v["desenler"][0]["nota"]["5"] = [[0, OLCU, 48, 100, 0]]
    duz = dok(v, izler=5)
    v["mikser"][5]["efekt"].append(beste.efekt(v, "komp", yan=1, esik=-40, oran=20, a=0, r=60))
    kisik = dok(v)
    v["mikser"][5]["efekt"][0]["acik"] = False
    acik = dok(v)
    an = slice(HIZ // 2 + 1500, HIZ // 2 + 4000)
    assert np.abs(duz).max() > 0.01 and np.square(kisik[:, an]).mean() < 0.9 * np.square(acik[:, an]).mean()
    # halka kurulamaz
    v["mikser"][1]["cikis"], v["mikser"][2]["cikis"] = 2, 1
    assert "halka" in hata(lambda: beste.sira(v))
    # şarkı düzeni: ofset, tekrar, susturulan iz
    v = bir_vurus()
    v["parcalar"] = [{"id": 90, "iz": 0, "bas": OLCU, "uzun": OLCU * 2, "ofset": PPQ, "desen": 1}]
    assert sorted(o[0] for o in beste.sarki_olaylari(v)) == [OLCU + i * PPQ for i in range(8)]
    assert beste.sarki_sonu(v) == 3 * OLCU
    v["izler"][0]["sessiz"] = True
    assert not beste.sarki_olaylari(v)
    v["parcalar"] = []
    assert "boş" in hata(lambda: motor.dok(v, {}))
    # salınım yalnız çift adımları geciktirir
    v = bir_vurus()
    v["salinim"], v["desenler"][0]["nota"] = 50, {"1": [[0, 0, 60, 100, 0], [ADIM, 0, 60, 100, 0]]}
    assert [o[0] for o in beste.desen_olaylari(v, v["desenler"][0])] == [0, ADIM + ADIM / 3]


def olcumler():
    olcum.nota(0.0)  # sessizlikte hata vermez
    # BS.1770: tek kanalda tam düzeyde 997 Hz -3,01 LUFS
    s = sinus(997, 12 * HIZ, 1.0)
    y = olcum.olc(s * [[1], [0]])
    assert max(abs(y.butun + 3.01), abs(y.anlik + 3.01), abs(y.kisa + 3.01)) < 0.02 and abs(y.tepe) < 0.02
    # sessiz yer sayılmaz; parça boyu sonucu değiştirmez
    x = np.concatenate([s * 0.1, s * 0, s * 0.05], 1).astype(np.float32)
    a, b = olcum.olc(x), olcum.Yukseklik()
    for i in range(0, x.shape[1], 777):
        b.ver(x[:, i:i + 777])
    assert abs(a.butun - b.butun) < 0.05 and -23 < a.butun < -21 and 5.5 < a.aralik < 8.5
    # gerçek tepe örneklerin arasındadır
    t = np.arange(HIZ)
    q = np.sin(np.pi / 2 * t + np.pi / 4)
    y = olcum.olc(np.stack([q, q]).astype(np.float32))
    assert np.abs(q).max() < 0.708 and abs(y.tepe) < 0.2
    assert olcum.Yukseklik().butun == -np.inf
    # perde: temeli zayıf telli çalgıda bile doğru oktav
    t = np.arange(8192) / HIZ
    for f in (41.2, 82.41, 146.83, 440, 1318.5):
        z = sum(np.sin(2 * np.pi * f * k * t + k) * g for k, g in ((1, 0.1), (2, 0.4), (3, 0.2)))
        assert abs(1200 * np.log2(olcum.perde(z) / f)) < 1, f
    assert olcum.perde(np.random.default_rng(0).normal(0, 0.1, 8192)) is None and olcum.perde(np.zeros(8192)) is None
    assert olcum.nota(446)[0] == 69 and abs(olcum.nota(446)[1] - 23.4) < 0.1 and olcum.nota(432, 432) == (69, 0.0)
    s = sinus(300, 5000)
    assert olcum.uyum(s) > 0.999 and olcum.uyum(s * [[1], [-1]]) < -0.999 and olcum.uyum(s * 0) is None
    d = olcum.Tayf().isle(sinus(1000, 8192, 0.5)[0])
    assert abs(olcum.SIKLIK[d.argmax()] - 1000) < 40 and abs(d.max() + 6) < 0.6


def projeler(d):
    v = beste.ornek()
    k = beste.kanal_ekle(v, "ornek", {"ses": "kayıt ş"}, "Kayıt")
    o = {"kayıt ş": sinus(300, 5000), "kullanılmayan": sinus(100, 5000)}
    beste.kaydet(v, o, d / "a.tmz")
    v2, o2 = beste.ac(d / "a.tmz")
    assert v2 == {**json.loads(json.dumps(v)), "surum": 3} and list(o2) == ["kayıt ş"] and np.array_equal(o2["kayıt ş"], o["kayıt ş"])
    assert k["ayar"]["temel"] == 60
    (d / "b.tmz").write_bytes(b"bozuk")
    assert "bozuk" in hata(lambda: beste.ac(d / "b.tmz"))

    def bozuk(**degisen):
        with zipfile.ZipFile(d / "c.tmz", "w") as z:
            z.writestr("beste.json", json.dumps({**v, **degisen}))
        return hata(lambda: beste.ac(d / "c.tmz"))
    assert "yeni" in bozuk(surum=99)
    for degisen in ({"tempo": "hızlı"}, {"mikser": []}, {"parcalar": [{"bas": -5}]}, {"kanallar": [{**v["kanallar"][0], "tur": "yok"}]}, {"desenler": [{"id": 1, "uzun": 0}]}):
        bozuk(**degisen)
    kesirli = copy.deepcopy(v)
    kesirli["parcalar"][0].update(iz=0.0, uzun=384.0)
    beste.kaydet(kesirli, {}, d / "k.tmz")
    p = beste.ac(d / "k.tmz")[0]["parcalar"][0]
    assert type(p["iz"]) is type(p["uzun"]) is int
    eski = copy.deepcopy(v)  # eksik ya da sınır dışı çalgı ayarı düzeltilir
    eski["kanallar"][0]["ayar"] = {"perde": 9999, "bilinmeyen": 1}
    beste.kaydet(eski, {}, d / "e.tmz")
    assert beste.ac(d / "e.tmz")[0]["kanallar"][0]["ayar"] == {**calgi.varsayilan("davul"), "perde": 24}


def midi(d):
    v = beste.ornek()
    beste.midi_yaz(d / "a.mid", v)
    tempo, izler = beste.midi_oku(d / "a.mid")
    assert abs(tempo - 104) < 0.01 and sum(len(n) for _, _, n in izler) == len(beste.sarki_olaylari(v))
    ezgi = next(n for ad, _, n in izler if ad == "Bağlama")
    assert [n[2] for n in ezgi[:4]] == [69, 71, 72, 71] and any(davul for _, davul, _ in izler)
    v2 = beste.bos()
    n = len(v2["kanallar"])
    s = beste.midi_ekle(v2, d / "a.mid")
    assert len(v2["kanallar"]) > n + 3 and s["uzun"] % OLCU == 0 and beste.denetle(json.loads(json.dumps(v2)))
    (d / "b.mid").write_bytes((d / "a.mid").read_bytes()[:200])
    try:
        beste.midi_oku(d / "b.mid")
    except ValueError:
        pass
    (d / "c.mid").write_bytes(b"degil")
    assert "MIDI değil" in hata(lambda: beste.midi_oku(d / "c.mid"))


GP_DOSYA = {
    "gp3": "eNqTcPN09vB0DVJwD/UMcQxSCAjyVygz1jMwYAADRiIJMOiB0rJAzMuByZakAfs/ENDSfMlR94+6n0Q2EzRX8LOwAClW98ySxCIGwoANiB2A2BqIzYHYCIh1gViDAZEXGaHGS0DF/gMxC8RSBZAcjwYjEyNjClQVHNgAMUiQgYC0A1BYABwmQAAR0WBkFmBiY4Jo+A+0hRlEQrQDABAcM5g=",
    "gp4": "eNqTcPN09vB0DVJwD/UMcQxSCAjyVygz0TMwYwADRiIJOGAkku6BaZAFYl4OTLYkDdj/gYCW5kuOun/U/SSymaCZwp+FBZw3WN0zSxKLGAgDNiB2AGJrIDYHYiMg1gViDaScxgi1QAIq9h+IWSDWKoDkeDQYmRgZGFOgyuDABohBggyE5B2AwgLgcAECsAiDgwYjswADExsTRMt/oE3MIJKJAQDEdjPk",
    "gp5": "eNrtVE1PwkAQ7RbEqhDxoIEDZi9r8IBfCXrQg6Qq9oCQIuFc6AabFGq2Wwz/wV/nH6qz7UKJaFATbrzk7b6dmZ2ZbdIpPBj6o3Fv4nrHeK6ZuGU28bh6cn6mREB/WaZAv9xtZQEfwGPwbysxd+UuQkOkwbpJuMNdSnaEh/hBLz5uwVEjFuOOz0kcZ7m9YEj2QOe7HrN93Jtg8iZUbGwEvtOPjEOhyCEYS3HkEU6c3aZ512502oZODiBiX/deJ8wZvHBM+lNJLsFTrbkuNsXRxyb1KRtTG1ewMeKUjSzueCPLxcntNu0HjNo5uJltWQOKyRM5Ja34JQ3Ppszi9H32ZUrAnLaoiyvQIWCV+Yvr/tf9/yPncohIVY6YZjoNUgXIX0jbqDvcYspyZIC3wGvgFfACWAGW5yYYkqUK0iZq6/NJvo6373qdG57paFWxnI7ZMlLBg2xZZoabaeqlAfCGyJH/6eOhWZtICZNWbssoBZfUTJI3EiE0l5IiqfgJFOjA+w==",
}  # PyGuitarPro ile yazıldı: iki ölçü, ilki iki kez çalınır; bükme, süsleme notası, tempo değişimi, bağlı nota
GPIF = """<?xml version="1.0"?><GPIF><MasterTrack><Automations><Automation><Type>Tempo</Type><Bar>0</Bar><Position>0</Position><Value>90 2</Value></Automation></Automations></MasterTrack>
<Tracks><Track id="0"><Name>Gitar</Name><GeneralMidi><Program>25</Program></GeneralMidi><Properties><Property name="Tuning"><Pitches>40 45 50 55 59 64</Pitches></Property>
<Property name="CapoFret"><Fret>2</Fret></Property></Properties></Track><Track id="1"><Name>Davul</Name><InstrumentSet><Type>drumKit</Type><Elements><Element><Articulations><Articulation>
<OutputMidiNumber>36</OutputMidiNumber></Articulation></Articulations></Element></Elements></InstrumentSet></Track></Tracks>
<MasterBars><MasterBar><Time>3/4</Time><Bars>0 1</Bars><Repeat start="true" end="false" count="0"/></MasterBar><MasterBar><Time>3/4</Time><Bars>2 -1</Bars><AlternateEndings>1</AlternateEndings>
<Repeat start="false" end="true" count="2"/></MasterBar><MasterBar><Time>3/4</Time><Bars>3 -1</Bars><AlternateEndings>2</AlternateEndings></MasterBar></MasterBars>
<Bars><Bar id="0"><Voices>0 -1 -1 -1</Voices></Bar><Bar id="1"><Voices>1 -1 -1 -1</Voices></Bar><Bar id="2"><Voices>2</Voices></Bar><Bar id="3"><Voices>3</Voices></Bar></Bars>
<Voices><Voice id="0"><Beats>0 1</Beats></Voice><Voice id="1"><Beats>2</Beats></Voice><Voice id="2"><Beats>3</Beats></Voice><Voice id="3"><Beats>4</Beats></Voice></Voices>
<Beats><Beat id="0"><Rhythm ref="0"/><Notes>0 1</Notes></Beat><Beat id="1"><Rhythm ref="1"/><Notes>2</Notes></Beat><Beat id="2"><Rhythm ref="0"/><Notes>3</Notes></Beat>
<Beat id="3"><Rhythm ref="0"/><Notes>1</Notes></Beat><Beat id="4"><Rhythm ref="0"/></Beat></Beats>
<Rhythms><Rhythm id="0"><NoteValue>Quarter</NoteValue><AugmentationDot count="1"/></Rhythm><Rhythm id="1"><NoteValue>Eighth</NoteValue><PrimaryTuplet num="3" den="2"/></Rhythm></Rhythms>
<Notes><Note id="0"><Properties><Property name="String"><String>0</String></Property><Property name="Fret"><Fret>3</Fret></Property></Properties></Note>
<Note id="1"><Properties><Property name="String"><String>5</String></Property><Property name="Fret"><Fret>0</Fret></Property></Properties></Note>
<Note id="2"><Tie origin="false" destination="true"/><Properties><Property name="String"><String>0</String></Property><Property name="Fret"><Fret>3</Fret></Property></Properties></Note>
<Note id="3"><InstrumentArticulation>0</InstrumentArticulation></Note></Notes></GPIF>"""
MUSICXML = """<?xml version="1.0"?><!DOCTYPE score-partwise PUBLIC "-//Recordare//DTD MusicXML 3.1 Partwise//EN" "http://www.musicxml.org/dtds/partwise.dtd"><score-partwise><part-list>
<score-part id="P1"><part-name>Klarnet</part-name><midi-instrument id="I1"><midi-program>72</midi-program></midi-instrument></score-part></part-list><part id="P1">
<measure number="1"><attributes><divisions>2</divisions><time><beats>2</beats><beat-type>4</beat-type></time><transpose><chromatic>-2</chromatic></transpose></attributes>
<direction><sound tempo="96"/></direction><barline location="left"><repeat direction="forward"/></barline>
<note><pitch><step>D</step><octave>4</octave></pitch><duration>2</duration></note><note><chord/><pitch><step>F</step><alter>1</alter><octave>4</octave></pitch><duration>2</duration></note>
<note><grace/><pitch><step>B</step><octave>4</octave></pitch></note><note><pitch><step>E</step><octave>4</octave></pitch><duration>2</duration><tie type="start"/></note>
<backup><duration>4</duration></backup><forward><duration>2</duration></forward><note><pitch><step>D</step><octave>3</octave></pitch><duration>2</duration></note></measure>
<measure number="2"><note><pitch><step>E</step><octave>4</octave></pitch><duration>2</duration><tie type="stop"/></note><note><rest/><duration>2</duration></note>
<barline location="right"><repeat direction="backward"/></barline></measure></part></score-partwise>"""


def notalar(s, i=0):
    """[(adım, perde)]"""
    return sorted((n[0] / ADIM, n[2]) for n in s["izler"][i]["nota"])


def boylar(s):
    """{(adım, perde): uzunluk}"""
    return {(n[0] / ADIM, n[2]): n[1] for n in s["izler"][0]["nota"]}


def tablar(d):
    """Yapıştırılan gitar tabı ve harfli piyano notası."""
    oku = tabnota.metin_oku
    s = oku("Tempo: 104  Capo 2\n[Intro]\ne|-0-------0-------|-3---------------|\nB|---1-------1-----|-----0-----------|\nG|-----0-------0---|---------0-------|\n"
            "D|-------2-------2-|-------------0---|\nA|-3---------------|-----------------|\nE|-----------------|-3---------------| x2\n")
    assert s["tur"] == tabnota.TAB and s["tempo"] == 104 and s["uzun"] == 4 * OLCU and "Kapo 2" in s["uyari"][0] and s["izler"][0]["program"] == 25
    assert notalar(s)[:10] == [(0, 50), (0, 66), (2, 62), (4, 57), (6, 54), (8, 66), (10, 62), (12, 57), (14, 54), (16, 45)] and notalar(s)[14] == (32, 50)
    assert boylar(s)[0, 50] == OLCU, "bas tel ölçü sonuna dek çınlar"
    # tekrar işareti, kaç kez çalınacağı, iki basamaklı perde; adsız ve eksik teller
    s = oku("G|----------------|:----------------:|\nD|----------------|*----------------*|\nA|-7---7-10-7-5-3-|--2---------------| x3\nE|----------------|------------------|")
    assert s["uzun"] == 4 * OLCU and [n[1] for n in notalar(s)] == [40, 40, 43, 40, 38, 36, 35, 35, 35] and s["izler"][0]["program"] == 33
    akor = [(0, p) for p in (48, 52, 55, 60, 64)]
    dikey = ["e|-0-------|", "B|-1-------|", "G|-0-------|", "D|-2-------|", "A|-3-------|", "E|---------|"]
    assert notalar(oku("\n".join(dikey))) == notalar(oku("\n\n".join(dikey))) == notalar(oku("\n".join(dikey[::-1]))) == akor, "satır arası boş ya da ters yazılmış"
    assert notalar(oku("\n".join(x[1:] for x in dikey))) == akor
    assert notalar(oku("Tuning: Eb Ab Db Gb Bb Eb\n" + "\n".join(x[1:] for x in dikey)))[0] == (0, 47) and notalar(oku("\n".join(dikey), kaydir=12))[0] == (0, 60)
    assert notalar(oku("\n".join(dikey[:5] + ["D|-0-------|"])))[0] == (0, 38) == notalar(oku("\n".join(dikey[:5] + ["E|-0-------|"]), akort="Drop D"))[0]
    assert notalar(oku("A|-0---|\nE|-----|\nC|-0---|\nG|-----|")) == [(0, 60), (0, 69)], "ukulele"
    assert [n[1] for n in notalar(oku("E|--<12>--7h9--x--(5)--|"))] == [52, 47, 49, 45], "doğuşkan; x çalınmaz"
    s = oku("E|--0--3--5--0--3--6-5--0--3--5--3--0-------------------------|")  # ölçü çizgisi yok
    assert notalar(s)[:7] == [(0, 40), (2, 43), (4, 45), (6, 40), (8, 43), (10, 46), (11, 45)]
    assert [n[0] for n in notalar(oku("E|-0-1--2|-3---|", aralik=PPQ))] == [0, 4, 8, 12]
    assert oku("3/4\nE|-0---0---0---|")["olcu"] == (3, 4) and notalar(oku("3/4\nE|-0---0---0---|")) == [(0, 40), (4, 40), (8, 40)]
    # harfli piyano notası
    s = oku("Title: Deneme\nTranspose: -1\n[tf] h j k | l asdf\n[sf] p")
    assert s["tur"] == tabnota.HARF and [n[1] for n in notalar(s)][:3] == [tabnota.KLAVYE[c] - 1 for c in "tfh"]
    s = oku("[tf] h j k | l asdf\n[sf] p\nhttps://ornek.com/x")
    assert [n[1] for n in notalar(s)][:6] == [tabnota.KLAVYE[c] for c in "tfhjkl"] and [n[0] for n in notalar(s)] == [0, 0, 2, 4, 6, 10, 12, 13, 14, 15, 19, 19, 21]
    assert tabnota.KLAVYE["1"] == 36 and tabnota.KLAVYE["t"] == 60 and tabnota.KLAVYE["m"] == 96 and "1 satır" in s["uyari"][0]
    for m in ("", "Am  G  C\nhello my friend", "merhaba nasılsın iyi misin", "e|-----|\nB|-----|"):
        hata(lambda: oku(m))
    assert "tab bulunamadı" in hata(lambda: oku("[tf] h j", tabnota.TAB))
    v = beste.bos()
    n = len(v["kanallar"])
    e = beste.nota_ekle(v, oku("3/4  BPM 90\nE|-0---0---0---|"), "Tab")
    assert len(v["kanallar"]) == n + 1 and e["olcu"] == [3, 4] and e["uzun"] == 288 and v["tempo"] == 90 and calgi.hazir_adi(v["kanallar"][-1]["tur"], v["kanallar"][-1]["ayar"]) == "Çelik gitar"
    e = beste.nota_ekle(v, oku("[tf] h j k"), "Nota", v["kanallar"][5]["id"])
    assert len(v["kanallar"]) == n + 1 and list(e["nota"]) == [str(v["kanallar"][5]["id"])] and beste.denetle(json.loads(json.dumps(v)))
    for no in range(128):
        calgi.hazir(beste.gm_sesi(no))


def _bcfz(x):
    """Guitar Pro 6 sıkıştırması; yineleyen üç baytlar öncekine bağlanır."""
    b, i, yer = [], 0, {}
    while i < len(x):
        j, uz = yer.get(x[i:i + 3], i), 0
        while uz < min(i - j, 32767) and x[j + uz:j + uz + 1] == x[i + uz:i + uz + 1] != b"":
            uz += 1
        if uz > 2:
            b += [1, 1, 1, 1, 1, *((i - j) >> k & 1 for k in range(15)), *(uz >> k & 1 for k in range(15))]
        else:
            uz = 1
            b += [0, 1, 0, *(x[i] >> k & 1 for k in range(7, -1, -1))]
        yer[x[i:i + 3]] = i
        i += uz
    b += [0] * (-len(b) % 8)
    return b"BCFZ" + struct.pack("<i", len(x)) + bytes(int("".join(map(str, b[k:k + 8])), 2) for k in range(0, len(b), 8))


def nota_dosyalari(d):
    """Guitar Pro 3-8 ve MusicXML."""
    ses_ = [(0, 40), (4, 47), (4, 52), (12, 67), (16, 40), (20, 47), (20, 52), (28, 67), (32, 43)]
    for u, x in GP_DOSYA.items():
        x = zlib.decompress(base64.b64decode(x))
        (d / f"a.{u}").write_bytes(x)
        s = tabnota.dosya_oku(d / f"a.{u}")
        assert notalar(s) == ses_ and boylar(s)[32, 43] == OLCU and s["tempo"] == 140 and s["tempolar"] == [[288, 100, 0]] and s["izler"][0]["program"] == 29, u
        for n in range(40, len(x), 97):  # yarım kalmış dosya
            (d / "y.gp5").write_bytes(x[:n])
            hata(lambda: tabnota.dosya_oku(d / "y.gp5")) if n < len(x) - 40 else None
    with zipfile.ZipFile(d / "a.gp", "w") as z:
        z.writestr("Content/score.gpif", GPIF)
    s = tabnota.dosya_oku(d / "a.gp")
    assert notalar(s) == [(0, 45), (0, 66), (12, 66), (24, 45), (24, 66)] and boylar(s)[0, 45] == 144 + 32, "bağlı üçleme uzatır, ikinci geçişte 2. son çalınır"
    assert s["uzun"] == 4 * 288 and s["olcu"] == (3, 4) and s["tempo"] == 90 and s["izler"][1]["davul"] and notalar(s, 1) == [(0, 36), (24, 36)]
    x = GPIF.encode()
    dizin = bytearray(4096)
    struct.pack_into("<i", dizin, 0, 2), struct.pack_into("<i", dizin, 140, len(x)), struct.pack_into("<2i", dizin, 148, 2, 3)
    dizin[4:14] = b"score.gpif"
    kap = b"BCFS" + bytes(4096) + bytes(dizin) + x.ljust(8192, b"\0")
    for b in (kap, _bcfz(kap)):
        (d / "a.gpx").write_bytes(b)
        assert tabnota.dosya_oku(d / "a.gpx") == s
    (d / "a.musicxml").write_text(MUSICXML, encoding="utf-8")
    with zipfile.ZipFile(d / "a.mxl", "w") as z:
        z.writestr("META-INF/container.xml", '<container><rootfiles><rootfile full-path="nota.xml"/></rootfiles></container>')
        z.writestr("nota.xml", MUSICXML)
    s = tabnota.dosya_oku(d / "a.musicxml")
    assert s == tabnota.dosya_oku(d / "a.mxl") and s["olcu"] == (2, 4) and s["tempo"] == 96 and s["izler"][0]["program"] == 71
    assert notalar(s) == [(0, 60), (0, 64), (4, 48), (4, 62), (16, 60), (16, 64), (20, 48), (20, 62)] and boylar(s)[4, 62] == 2 * PPQ
    # iç içe varlıklı, bilinmeyen ve bozuk dosyalar
    for ad, b in (("k.xml", b'<!DOCTYPE a [<!ENTITY b "c">]><score-partwise/>'), ("k.gp", b"PK\3\4bozuk"), ("k.gpx", b"BCFZ\xff\xff\0\0abc"), ("k.gp4", b"degil"), ("k.musicxml", b"<svg/>")):
        (d / ad).write_bytes(b)
        hata(lambda: tabnota.dosya_oku(d / ad))
    v = beste.bos()
    e = beste.nota_ekle(v, tabnota.dosya_oku(d / "a.gp"), "a")
    assert e["olcu"] == [3, 4] and v["kanallar"][-1]["ad"] == "Kick" and beste.denetle(json.loads(json.dumps(v)))
    assert [tabnota._ac([{"ac": a, "kapa": k, "secenek": x} for a, k, x in l]) for l in (
        [(1, 0, set()), (0, 2, {1}), (0, 0, {2}), (0, 0, set())], [(0, 0, set()), (0, 3, set()), (1, 0, set()), (0, 2, set())])] == [[0, 1, 0, 2, 3], [0, 1, 0, 1, 0, 1, 2, 3, 2, 3]]


def besteleme(d):
    """Piyano araçları; notadaki ince perde ve susturma."""
    o = {"uzun": OLCU, "bas": 0, "kok": 9, "gam": (0, 2, 3, 5, 7, 8, 10)}  # la minör
    tek, akor = [[0, OLCU, 57, 100, 0]], [[0, OLCU, p, 100, 0] for p in (57, 60, 64)]

    def u(ad, l, **a):
        ilk = json.dumps(l)
        c = besteci.uygula(ad, l, a, o)
        assert json.dumps(l) == ilk, f"{ad} verilen notayı değiştirdi"
        v = beste.bos()
        v["desenler"][0]["nota"] = {"6": c}
        beste.denetle(v)
        return c
    for ad, (_, tanim, bostan) in besteci.ARACLAR.items():  # her seçenek geçerli nota üretir
        for t in tanim:
            for x in t[2] if isinstance(t[2], tuple) else t[2:4]:
                u(ad, akor, **{t[0]: x})
        assert bool(u(ad, [])) == bostan
        assert u(ad, akor) == u(ad, akor), "aynı ayar aynı sonucu verir"
    assert [n[2] for n in u("Akor kur", tek)] == [57, 60, 64] and [n[2] for n in u("Akor kur", tek, tur="Majör 7", cevir=1)] == [61, 64, 68, 69]
    assert [n[2] for n in u("Arpej", akor, hiz="1/4", yon="Yukarı aşağı")] == [57, 60, 64, 60]
    assert [n[0] for n in u("Strum", akor, sure=10, yon="Tizden pese")] == [0, 5, 10] and {n[0] + n[1] for n in u("Strum", akor)} == {OLCU}
    assert len(u("Doğra", tek, aralik="1/4")) == 4 and besteci.birlestir(u("Doğra", tek, aralik="1/4", doluluk=100)) == tek
    assert u("Oturt", [[ADIM + 5, ADIM, 60, 100, 0]])[0][0] == ADIM and u("Aralığa sığdır", [[0, 9, 30, 100, 0]])[0][2] == 54
    assert {(n[2] - 9) % 12 for n in u("Ezgi üret", [], atla=100)} <= set(o["gam"]) and besteci.gama([[0, 9, 58, 100, 0]], o=o)[0][2] == 57
    # ince perde ve susturma
    v = bir_vurus()
    v["desenler"][0]["nota"] = {"6": [[0, PPQ, 69, 100, 0, 50], [PPQ, PPQ, 60, 100, 0, 0, 1]]}
    assert beste.desen_olaylari(v, v["desenler"][0]) == [(0, PPQ, 6, 69.5, 100, 0, 0, ())]
    x = dok(v).mean(0)[2000:18000]
    f = np.argmax(np.abs(np.fft.rfft(x * np.hanning(len(x)), 1 << 18))) * HIZ / (1 << 18)
    assert abs(1200 * np.log2(f / (440 * 2 ** (0.5 / 12)))) < 12, f
    beste.midi_yaz(d / "ince.mid", v, False, v["desenler"][0])
    assert len(beste.midi_oku(d / "ince.mid")[1][0][2]) == 1
    beste.kaydet(v, {}, d / "yeni.tmz")
    assert beste.ac(d / "yeni.tmz")[0]["surum"] == 2 and beste.ac(d / "yeni.tmz")[0]["desenler"] == v["desenler"]
    beste.kaydet(bir_vurus(), {}, d / "eski.tmz")
    assert beste.ac(d / "eski.tmz")[0]["surum"] == 1, "yeni özellik kullanılmayan projeyi eski Tayf da açar"
    v["desenler"][0]["nota"]["6"][1][6] = 2
    hata(lambda: beste.denetle(v))


def zaman(d):
    """Ölçü, tempo değişimi ve geçişi, parça bölme, düzenler; bozuk dosya; metronom; MIDI."""
    v = beste.bos()
    assert beste.olcu(v) == (PPQ, OLCU) and beste.olcu(v, {"olcu": [7, 8]}) == (PPQ // 2, 336)
    v["tempo"], v["tempolar"] = 120, [[OLCU, 60, 0], [2 * OLCU, 120, 1]]
    assert [beste.tempo(v, t) for t in (0, OLCU - 1, OLCU, OLCU * 1.5, 2 * OLCU, 9 * OLCU)] == [120, 120, 60, 90, 120, 120]
    ara = np.linspace(OLCU, 2 * OLCU, 20001)
    sayisal = np.mean([60 / beste.tempo(v, t) for t in (ara[1:] + ara[:-1]) / 2]) * 4
    assert abs(beste.saniye(v, OLCU) - 2) < 1e-9 and abs(beste.saniye(v, 2 * OLCU) - 2 - sayisal) < 1e-4 and abs(beste.saniye(v, 3 * OLCU) - 4 - sayisal) < 1e-4
    v["desenler"][0]["nota"] = {"1": [[0, ADIM, 60, 100, 0]]}
    v["parcalar"] = [{"id": 90, "iz": 0, "bas": 0, "uzun": 4 * OLCU, "ofset": 0, "desen": v["desenler"][0]["id"]}]
    once = sorted(beste.sarki_olaylari(v))
    v["parcalar"].append({**beste.parca_bol(v["parcalar"][0], OLCU + PPQ), "id": 91})
    assert sorted(beste.sarki_olaylari(v)) == once and beste.parca_bol(v["parcalar"][0], 0) is None
    # sesin yeri tempo haritasına uyar
    m = motor.Motor()
    m.yukle(v, True, v["desenler"][0]["id"], {})
    m.cal(0)
    yer, ornek = {}, 0
    while m.tik < 3 * OLCU:
        t0 = m.tik
        m.uret()
        ornek += BLOK
        for o in range(1, 4):
            if t0 < o * OLCU <= m.tik:
                yer[o] = ornek / HIZ
    assert all(abs(yer[o] - beste.saniye(v, o * OLCU)) < 0.03 for o in yer) and len(yer) == 3, yer
    v["olcu"] = [6, 8]
    beste.midi_yaz(d / "z.mid", v)
    b = (d / "z.mid").read_bytes()
    assert b"\xff\x58\x04\x06\x03" in b and b.count(b"\xff\x51\x03") == 6 and beste.midi_oku(d / "z.mid")[0] == 120  # ilk, 60, geçişte üç vuruş, 120
    # düzenler
    beste.duzen_ekle(v, True)
    v["parcalar"] = []
    beste.duzen_sec(v, 0)
    assert len(v["parcalar"]) == 2 and [x["ad"] for x in v["duzenler"]] == ["Düzen 1", "Düzen 2"]
    beste.kaydet(v, {}, d / "z.tmz")
    assert beste.ac(d / "z.tmz")[0]["tempolar"] == v["tempolar"]
    beste.duzen_sil(v)
    assert v["parcalar"] == [] and len(v["duzenler"]) == 1 and v["duzen"] == 0
    for ad, x in (("olcu", [7, 5]), ("olcu", [0, 4]), ("tempolar", [[10, 5000, 0]]), ("isaretler", [[-1, "a"]]), ("duzen", 5)):
        try:
            beste.denetle({**json.loads(json.dumps(v)), ad: x})
        except (ValueError, TypeError, KeyError):
            continue
        raise AssertionError(ad)


def otomasyonlar(d):
    """Eğriler, denetçiler, formül süzgeci, motorun eğriyi uygulaması, dosya."""
    n = [[0, 0, 0], [100, 1, 0], [100, 0.5, 60], [200, 1, 0]]
    assert [otomasyon.egri(n, t) for t in (-5, 0, 50, 100, 200, 999)] == [0, 0, 0.5, 0.5, 1, 1] and 0.5 < otomasyon.egri(n, 150) < 0.75
    for ad in otomasyon.BICIMLER:
        b = otomasyon.bicim(ad, OLCU, PPQ)
        assert b == sorted(b, key=lambda x: x[0]) and b[-1][0] <= OLCU and all(0 <= y <= 1 for _, y, _ in b), ad
    f = otomasyon.formul("0.5 + 0.5*sin(v/4) if a > 0.2 else 9**9**9")
    assert f(v=1, s=0, a=1, b=0, c=0, t=0) == 1 and f(v=1, s=0, a=0, b=0, c=0, t=0) == 0
    for kotu in ("__import__('os')", "v.real", "[1][0]", "(lambda: 1)()", "sin(x=1)", "'a'*9", "q", "sin", "", "v("):
        try:
            otomasyon.formul(kotu)
        except ValueError:
            continue
        raise AssertionError(kotu)
    v = beste.bos()
    v["mikser"][0]["efekt"] = [{"id": 70, "tur": "suzgec", "acik": True, "yan": 0, "ayar": sesefekt.Suzgec().a}, {"id": 71, "tur": "oda", "acik": True, "yan": 0, "ayar": sesefekt.Yankilanim().a}]
    assert otomasyon.aralik(v, ["efekt", 70, "kesim"]) and not otomasyon.aralik(v, ["efekt", 70, "tur"]) and not otomasyon.aralik(v, ["efekt", 71, "sure"]) and not otomasyon.aralik(v, ["efekt", 5, "a"])
    desen, k = v["desenler"][0], v["kanallar"][0]["id"]
    desen["nota"] = {str(k): [[i * ADIM, ADIM, 40, 100, 0] for i in range(16)]}
    ses1 = motor.dok(v, {}, False, desen["id"])
    # kanal düzeyi yarıda sıfıra iner
    desen["oto"] = [{"hedef": ["kanal", k, "duzey"], "nokta": [[0, 0.62, 0], [OLCU // 2, 0.62, 0], [OLCU // 2, 0, 0]]}]
    v["mikser"][0]["efekt"] = []
    ses2 = motor.dok(v, {}, False, desen["id"])
    yari = ses2.shape[1] // 2
    assert np.abs(ses2[:, :yari // 2]).max() > 0.05 and np.abs(ses2[:, int(HIZ * 1.1):int(HIZ * 1.9)]).max() < 1e-3 and np.abs(ses1).max() > 0.05
    # kısık kanal eğriyle açılır, susturulan açılmaz
    v["kanallar"][0]["duzey"] = 0
    assert np.abs(motor.dok(v, {}, False, desen["id"])).max() > 0.05
    v["kanallar"][0]["sessiz"] = True
    assert np.abs(motor.dok(v, {}, False, desen["id"])).max() == 0
    v["kanallar"][0].update(sessiz=False, duzey=80)
    desen["oto"] = []
    # her denetçi çalışır, sınırlar içinde kalır; ters bağ ters gider
    v["denetim"] = []
    for i, tur in enumerate(otomasyon.ADLAR):
        x = otomasyon.denetci(80 + i, tur, 1)
        x.update(kanal=k, hedef=[[["iz", 1 + i, "duzey"], 0, 80, 20]])
        v["denetim"].append(x)
    v["denetim"][0]["ayar"]["sure"] = "1/4"
    m = motor.Motor()
    m.yukle(v, False, desen["id"], {})
    m.cal(0)
    gor = []
    for _ in range(170):
        m.uret()
        gor.append([m.oto["iz", 1 + i, "duzey"] for i in range(5)])
    gor = np.array(gor)
    assert gor.min() >= 25 - 1e-6 and gor.max() <= 100 + 1e-6 and (np.ptp(gor[:, :4], 0) > 10).all() and np.ptp(gor[:, 4]) == 0, (gor.min(0), gor.max(0))
    # şarkıda: ilk parçadan önce ayarın kendisi, parça bitince son değer
    v["denetim"], desen["oto"] = [], [{"hedef": ["iz", 0, "pan"], "nokta": [[0, 0, 0], [OLCU, 1, 0]]}]
    v["parcalar"] = [{"id": 90, "iz": 0, "bas": OLCU, "uzun": OLCU, "ofset": 0, "desen": desen["id"]}]
    h = otomasyon.Harita(v, True, desen["id"])
    assert h.degerler(0) == {} and abs(h.degerler(OLCU * 1.5)["iz", 0, "pan"]) < 1e-6 and h.degerler(9 * OLCU)["iz", 0, "pan"] > 99
    v["izler"][0]["sessiz"] = True
    assert not otomasyon.Harita(v, True, desen["id"])
    # dosya
    v["denetim"], v["midi"] = [otomasyon.denetci(80, "formul", 1)], [[7, ["iz", 0, "duzey"]]]
    beste.kaydet(v, {}, d / "o.tmz")
    y = beste.ac(d / "o.tmz")[0]
    assert y["denetim"] == v["denetim"] and y["desenler"][0]["oto"] == desen["oto"] and y["midi"] == v["midi"]
    for bozuk in ({"midi": [[200, ["iz", 0, "duzey"]]]}, {"denetim": [{**v["denetim"][0], "tur": "yok"}]}, {"denetim": [{**v["denetim"][0], "hedef": [[["os", 1, "a"], 0, 0, 1]]}]}):
        try:
            beste.denetle({**json.loads(json.dumps(v)), **bozuk})
        except (ValueError, TypeError, KeyError):
            continue
        raise AssertionError(bozuk)
    # sayısal her efekt ayarı ara değer alabilir
    for tur, sinif in sesefekt.EFEKTLER.items():
        e = sinif()
        for oran in (0, 0.333, 0.77, 1):
            e.a = {a: g[-1] if isinstance(g[0], tuple) or a in sinif.OTOSUZ else g[0] + (g[1] - g[0]) * oran for a, _, *g in sinif.AYARLAR}
            x = e.isle(np.random.default_rng(1).normal(0, 0.1, (2, BLOK)).astype(np.float32), None)
            assert np.isfinite(x).all(), (tur, oran)


def ritim(d):
    """Olasılık, kanala ayrı salınım, kesme grubu, katman, Öklid, hazır ritimler ve usuller."""
    v = beste.bos()
    v["salinim"] = 60
    v["kanallar"][0].update(salinim=0, katman=[2])
    v["desenler"][0]["nota"] = {"1": [[ADIM, 0, 60, 100, 0]], "3": [[ADIM, 0, 60, 100, 0, 0, 0, 40]]}
    o = sorted(beste.desen_olaylari(v, v["desenler"][0]), key=lambda x: x[2])
    assert [(x[0], x[2], x[6]) for x in o] == [(ADIM, 1, 0), (ADIM, 2, 0), (ADIM + ADIM * 0.4, 3, 40)], o
    beste.kaydet(v, {}, d / "r.tmz")
    assert beste.ac(d / "r.tmz")[0]["kanallar"][0]["katman"] == [2]
    beste.kanal_sil(v, 2)
    assert v["kanallar"][0]["katman"] == []
    # olasılık: yarı yarıya atlanan 400 nota
    v = beste.bos()
    v["mikser"][0]["efekt"] = []
    v["desenler"][0].update(uzun=400 * ADIM, nota={"1": [[i * ADIM, 0, 60, 100, 0, 0, 0, 50] for i in range(400)]})
    m, basladi = motor.Motor(), []
    m._baslat = lambda *a, **k: basladi.append(a)
    m.yukle(v, False, 1, {})
    m.plan.dongu = None
    m.cal(0)
    while not m.bitti:
        m.uret()
    assert 140 < len(basladi) < 260, len(basladi)
    a = motor.dok({**v, "desenler": [{**v["desenler"][0], "uzun": OLCU}]}, {}, False, 1)
    assert np.array_equal(a, motor.dok({**v, "desenler": [{**v["desenler"][0], "uzun": OLCU}]}, {}, False, 1)), "dışa aktarma her seferinde aynı"
    # kesme grubu: kapalı zil açık zili susturur, birlikte başlayanlar susturmaz
    v = beste.bos()
    v["mikser"][0]["efekt"] = []
    acik = beste.kanal_ekle(v, *calgi.hazir("Açık zil"), "Açık zil")
    v["desenler"][0]["nota"] = {str(acik["id"]): [[0, 0, 60, 100, 0]], "3": [[ADIM, 0, 60, 1, 0]]}

    def kuyruk():
        x = dok(v)
        return np.abs(x[:, int(0.2 * HIZ):int(0.3 * HIZ)]).max()
    ilk = kuyruk()
    acik["kesgrup"] = v["kanallar"][2]["kesgrup"] = 3
    assert ilk > 0.005 and kuyruk() < ilk * 0.05, (ilk, kuyruk())
    # adım araçları
    o = {"uzun": OLCU, "bas": 0, "kok": 0, "gam": None}
    assert "".join("x" if any(n[0] == i * ADIM for n in besteci.uygula(besteci.OKLID, [], {"vurus": 3, "adim": 8}, o)) else "." for i in range(8)) in ("x..x..x.", "x..x.x..", "x.x..x..")
    assert len(besteci.uygula(besteci.OKLID, [], {"vurus": 5}, o)) == 5
    assert [n[0] for n in besteci.kaydir([[0, 0, 60, 100, 0], [15 * ADIM, 0, 60, 100, 0]], 1, OLCU)] == [ADIM, 0]
    for grup, l in besteci.RITIMLER.items():
        for ad in l:
            assert len({len(x) for x in l[ad].values()}) == 1, ad
            uzun, sesler = besteci.ritim(grup, ad)
            assert uzun >= 8 * ADIM and all(calgi.hazir(s)[0] == "davul" or s.startswith("Darbuka") for s in sesler)
    for ad, (zaman, vurus) in besteci.USULLER.items():
        pay, payda = map(int, ad[ad.index("(") + 1:-1].split("/"))
        assert zaman * payda == 16 and sum(int(x[1:]) for x in vurus.split()) == pay, ad


def calma():
    """İş parçacıkları: aygıt olsa da olmasa da gerçek zamanda ilerler, döngüde başa döner."""
    v = bir_vurus()
    v["tempo"] = 240  # desen bir saniye
    m = motor.Motor()
    m.yukle(v, False, 1, {})
    h, c = motor.Hazirlayici(m), motor.Calar(m)
    h.uyan.set()
    c.ayar = {"aygit": "Takılı olmayan aygıt", "tampon": "Güvenli"}  # bulunamayınca Windows'un seçtiği
    c.start()
    son = time.time() + 15  # yüklü makinede hazırlık yarım saniyeyi aşıyor
    while not m.depo.boy and time.time() < son:
        time.sleep(0.05)
    assert m.depo.boy, "notalar çalmadan hazırlanır"
    m.cal(0)
    gorulen, son = [], time.time() + 2.5
    while time.time() < son:
        QCoreApplication.processEvents()
        gorulen.append(m.tik)
        time.sleep(0.02)
    assert any(b < a for a, b in zip(gorulen, gorulen[1:])) and 0 <= min(gorulen) and max(gorulen) <= OLCU and np.abs(m.tepe).max() > 0.05
    m.dur()
    time.sleep(0.2)
    a = m.tik
    m.bas(1, 64)
    time.sleep(0.2)
    assert m.tik == a and not m.caliyor
    # geri alınıp aynı no'yla başka efekt gelirse eskisi çalışmaz
    v["mikser"][1]["efekt"] = [beste.efekt(v, "eko")]
    m.yukle(v, False, 1, {})
    v["mikser"][1]["efekt"][0].update(tur="bit", ayar=sesefekt.varsayilan("bit"))
    m.yukle(v, False, 1, {})
    time.sleep(0.2)
    assert c.isRunning() and type(m.efekt[v["mikser"][1]["efekt"][0]["id"]]) is sesefekt.EFEKTLER["bit"]
    c.kapat()
    h.kapat()
    assert c.isFinished() and not h.is_alive()


def beklemeden():
    """Çalgı ayarı değişince yeni ses arka planda hazırlanırken motor hesap yapmaz, eskisiyle sürer; odanın yankısı da önceden hesaplanır."""
    v = bir_vurus()
    v["mikser"][0]["efekt"] = [beste.efekt(v, "oda")]
    m = motor.Motor()
    m.yukle(v, False, 1, {})
    m.cal(0)
    a = m.uret()
    asil, oda, sayi = calgi.uret, sesefekt.Yankilanim._oda, []
    calgi.uret = lambda *x: sayi.append(x) or asil(*x)
    try:
        v = json.loads(json.dumps(v))
        v["kanallar"][0]["ayar"] = {k: x + 1 if isinstance(x, int) else x for k, x in v["kanallar"][0]["ayar"].items()}
        v["mikser"][0]["efekt"][0]["ayar"]["sure"] += 9
        m.mesgul = True
        m.yukle(v, False, 1, {})
        sesefekt.Yankilanim._oda = lambda *x: sayi.append(x)
        m.cal(0)
        b = m.uret()
        assert not sayi and m.sesler and np.abs(b).max() > 0.01 and np.abs(a).max() > 0.01
        m.mesgul = False
        m.cal(0)
        m.uret()
        assert len(sayi) == 1, "hazırlık bitince eksik nota hesaplanır"
    finally:
        calgi.uret, sesefekt.Yankilanim._oda = asil, oda
    m.dur()
    for _ in range(9 * HIZ // BLOK):
        m.uret()
    assert m.sessizlik[0] == 9999, "sönmüş izde efekt çalışmaz"


def ayri_islem():
    """Pencerenin kullandığı motor: ayrı işlemde, o açılmazsa burada çalışır; işlem ölürse haber verir, yeniden açılır."""
    v = bir_vurus()
    v["tempo"] = 240

    def bekle(f, ne, sn=20):
        son = time.time() + sn
        while not f():
            assert time.time() < son, ne
            QCoreApplication.processEvents()
            time.sleep(0.01)

    def dene(s):
        s.ac()
        s.yukle(v, False, 1, {})
        s.cal(0)
        bekle(lambda: s.tik > 5, "çalmıyor")
        bekle(lambda: (s.tepeler()[0] if s._tepe is not None else np.zeros(1)).max() > 0.05, "ses yok")
        s.dur()
        s.git(50)
        assert s.tik == 50
        time.sleep(0.3)
        assert s.tik == 50 and s.yuk > 0, "eski konum geri gelmez"
        s.tepeler()
        s.tanit("Gitar")
        bekle(lambda: (s.tepeler()[0] if s._tepe is not None else np.zeros(1)).max() > 0.05, "çalgı örneği duyulmuyor")
    s, hatalar = seshizmet.SesMotoru(), []
    s.hata.connect(hatalar.append)
    dene(s)
    assert s.surec.poll() is None and not s.yerel
    s.surec.kill()
    bekle(lambda: hatalar, "işlemin kapandığı görülmedi")
    s.kapat()
    dene(s)
    p = s.surec
    s.kapat()
    bekle(lambda: p.poll() is not None, "ses işlemi açık kaldı")
    s = seshizmet.SesMotoru(ayri=False)
    dene(s)
    s.kapat()
    assert s.yerel.c.isFinished() and len(hatalar) == 1


def turk_muzigi(d):
    """Makamlar, koma, seyir, bağlama ve ney, kayan notalar, dosya."""
    for ad in makam.liste():
        m = makam.bul(ad)
        assert sum(m["aralik"]) == 53 and len(set(m["gam"])) == len(m["gam"]) == len(m["sent"]) and max(map(abs, m["sent"])) < 50, ad
        for t in range(1, 9):
            o = {"uzun": OLCU, "bas": 0, "kok": m["durak"], "gam": m["gam"], "makam": m, "koma": True, "olcu": 336}
            l = besteci.uygula("Makam ezgisi", [], {"tohum": t}, o)
            assert (l[-1][2] - m["durak"]) % 12 == 0 and all((n[2] - m["durak"]) % 12 in m["gam"] for n in l), "kararda biter, dışına çıkmaz"
            assert all(beste.nota_al(n, 5) == makam.ince(m, m["durak"], n[2]) for n in l) and max(n[0] + n[1] for n in l) <= 4 * 336
    r = makam.bul("Rast makamı")
    assert r["gam"] == (0, 2, 4, 5, 7, 9, 11) and r["sent"][2] == -15 and makam.gorev(r, 7, 62) == "Güçlü" and makam.bul("Hicaz") is None
    k = makam.yeni("Benim", "Hicaz dörtlüsü", "Buselik beşlisi", 4, "İnici")
    assert makam.bul("Benim makamı", [k])["guclu"] == 3
    for y in ({"aralik": [9] * 5}, {"guclu": 9}, {"ad": ""}, {"seyir": "Yok"}):
        try:
            makam.denetle({**k, **y})
        except ValueError:
            continue
        raise AssertionError(y)
    o = {"uzun": OLCU, "bas": 0, "kok": 9, "gam": (0, 2, 3, 5, 7, 9, 10), "makam": makam.bul("Hüseyni makamı"), "koma": True, "olcu": OLCU}
    assert besteci.komala([[0, 24, 71, 100, 0]], o=o)[0][5] == -19 and besteci.komala([[0, 24, 71, 100, 0, 30]], o={**o, "makam": None})[0][5] == 0
    l = [[i * PPQ, PPQ, 69 + i, 100, 0] for i in range(4)]
    assert [n[9] for n in besteci.uygula("Tezene vuruşu", l, {"yon": "Aşağı aşağı yukarı", "tara": 0}, o)] == [1, 1, 2, 1]
    s = besteci.uygula("Süsle", l, {"carp": 100}, o)
    assert len(s) == 8 and s[-1][9] == 3 and s[-1][0] + s[-1][1] == 4 * PPQ
    s = besteci.uygula("Süsle", l, {"carp": 0, "kay": 100}, o)
    assert [beste.nota_al(n, 8) for n in s] == [0, 20, 20, 20]
    s = besteci.uygula(besteci.VELVELE, [[0, 0, 60, 100, 0]], {"yogun": 100}, o)
    assert len(s) > 8 and s[0][3] == 100 and all(n[3] < 70 for n in s[1:])

    def perde(x, a, b):
        y = x[0][a:b] * np.hanning(b - a)
        f = np.abs(np.fft.rfft(y, 1 << 17))
        i = int(300 / HIZ * (1 << 17))  # 300-600 Hz: telin ikinci sesi temelden güçlü olabilir
        return (i + np.argmax(f[i:2 * i])) * HIZ / (1 << 17)
    for tur in ("baglama", "ney"):
        x = calgi.uret(tur, {"vib": 0} if tur == "ney" else {}, 69, HIZ)
        assert abs(perde(x, 12000, 40000) / 440 - 1) < 0.004 and 0.2 < np.abs(x).max() < 1.2, tur
    for v in range(6):
        assert np.isfinite(calgi.uret("baglama", {}, 69, 8000, None, (v, 0, 0))).all()
    for ad in calgi.DUZENLER:
        assert np.abs(calgi.uret("baglama", {"duzen": ad}, 30, 8000)).max() > 0.05  # en pes telin altı da çalar
    for tur in ("sentez", "ney"):  # iki yarım ses alttan süzülerek gelir
        x = calgi.uret(tur, {"o2duz": 0} if tur == "sentez" else {"vib": 0, "tutun": 0}, 69, HIZ, None, (0, -2, HIZ // 2))
        assert perde(x, 300, 5000) < 410 and abs(perde(x, HIZ * 6 // 10, HIZ) - 440) < 4, tur

    v = beste.bos()
    k = beste.kanal_ekle(v, "ney", {}, "Ney")
    b = beste.kanal_ekle(v, "baglama", {}, "Bağlama")
    n = [[0, PPQ, 69, 100, 0], [PPQ, PPQ, 71, 100, 0, -19], [3 * PPQ, ADIM, 69, 100, 0]]
    v["desenler"][0]["nota"] = {str(k["id"]): n, str(b["id"]): [[0, ADIM, 69, 100, 0], [ADIM, ADIM, 69, 100, 0], [2 * ADIM, ADIM, 71, 100, 0, 0, 0, 0, 12, 4]], "6": [[0, 24, 60, 100, 0], [24, 24, 62, 100, 0, 0, 0, 0, 12]]}
    o = sorted(beste.desen_olaylari(v, v["desenler"][0]))
    assert [x[7] for x in o if x[2] == k["id"]] == [(), (0, -1.81, 0), ()], "bitişik nota bağlanır, ayrı olan bağlanmaz"
    assert [x[7] for x in o if x[2] == b["id"]] == [(1, 0, 0), (2, 0, 0), (4, -2, 12)] and [x[7] for x in o if x[2] == 6] == [(), (0, -2, 12)]
    v["makamlar"] = [makam.yeni("Benim", "Hicaz dörtlüsü", "Buselik beşlisi", 4, "İnici")]
    beste.kaydet(v, {}, d / "t.tmz")
    v2, _ = beste.ac(d / "t.tmz")
    assert v2["surum"] == 3 and v2["desenler"] == v["desenler"] and v2["makamlar"] == v["makamlar"]
    x = motor.dok(v, {}, False, 1)
    assert np.isfinite(x).all() and np.abs(x).max() > 0.05


def sf2_yaz(yol, hiz=22050):
    """İki bölgeli küçük SoundFont: altta dönen La4, üstte iki güç katmanlı La5."""
    t = np.arange(hiz) / hiz
    a, b = ((np.sin(2 * np.pi * f * t) * 15000).astype("<i2") for f in (440, 880))
    z = np.zeros(46, "<i2")

    def bol(ad, d):
        return ad + struct.pack("<I", len(d)) + d + b"\0" * (len(d) % 2)

    def gen(*l):
        return b"".join(struct.pack("<Hh", *x) for x in l)

    def ad(s, *x):
        return struct.pack("<20s" + x[0], s, *x[1:])

    def ar(x, y):
        return struct.unpack("<h", bytes([x, y]))[0]
    o = hiz + 46
    pdta = [(b"phdr", ad(b"Deneme", "HHHIII", 0, 0, 0, 0, 0, 0) + ad(b"Pes", "HHHIII", 1, 0, 1, 0, 0, 0) + ad(b"EOP", "HHHIII", 0, 0, 2, 0, 0, 0)),
            (b"pbag", struct.pack("<6H", 0, 0, 1, 0, 3, 0)), (b"pmod", b"\0" * 10), (b"pgen", gen((41, 0), (51, -12), (41, 0), (0, 0))),
            (b"inst", ad(b"I", "H", 0) + ad(b"EOI", "H", 3)), (b"ibag", struct.pack("<8H", 0, 0, 4, 0, 7, 0, 11, 0)), (b"imod", b"\0" * 10),
            (b"igen", gen((43, ar(0, 71)), (54, 1), (38, -1200), (53, 0), (43, ar(72, 127)), (44, ar(0, 63)), (53, 1), (43, ar(72, 127)), (44, ar(64, 127)), (48, 100), (53, 1), (0, 0))),
            (b"shdr", ad(b"a", "IIIIIBbHH", 0, hiz, 100, 100 + hiz // 10, hiz, 69, 0, 0, 1) + ad(b"b", "IIIIIBbHH", o, o + hiz, 0, 0, hiz, 81, 0, 0, 1) + b"\0" * 46)]
    r = b"sfbk" + bol(b"LIST", b"INFO" + bol(b"ifil", b"\2\0\1\0")) + bol(b"LIST", b"sdta" + bol(b"smpl", np.concatenate([a, z, b, z]).tobytes())) + bol(b"LIST", b"pdta" + b"".join(bol(*x) for x in pdta))
    Path(yol).write_bytes(b"RIFF" + struct.pack("<I", len(r)) + r)


def kayitlilar(d):
    """Çok kayıtlı çalgılar ve kitler: SoundFont, SFZ, kayıtlardan kurma, güç katmanı, çeşitler, kesme, dosya."""
    def cal(x, b, perde, guc=100, tut=HIZ, no=0):
        a = {**calgi.varsayilan("kayit"), "ses": "S", "bolge": b}
        k = calgi.katman("kayit", a, perde, guc, no)
        return k, calgi.uret("kayit", a, perde, tut, {"S": x}, katman=k)
    sf2_yaz(d / "a.sf2")
    f = kayitli.SF2(d / "a.sf2")
    assert [x[2] for x in f.hazirlar] == ["Deneme", "Pes"], f.hazirlar
    x, b = f.al(0)
    for perde, guc, bolge, frekans in ((57, 100, (0,), 220), (69, 100, (0,), 440), (81, 100, (2,), 880), (81, 30, (1,), 880)):
        k, y = cal(x, b, perde, guc)
        assert k == bolge and abs(tepe_hz(y) - frekans) < 2, (perde, guc, k, tepe_hz(y))
    assert np.abs(cal(x, b, 69, tut=4 * HIZ)[1][:, 3 * HIZ:4 * HIZ]).max() > 0.4, "döngü sürmüyor"
    assert abs(tepe_hz(cal(*f.al(1), 69)[1]) - 220) < 2, "hazır çalgının perde kayması"
    (d / "bozuk.sf2").write_bytes(b"RIFF0000sfbk")
    hata(lambda: kayitli.SF2(d / "bozuk.sf2"))

    (d / "s").mkdir()
    for ad, frekans in (("A3", 220), ("a4 v1", 440), ("a4 v2", 440), ("vur", 100)):
        ses.wav_yaz(d / "s" / f"{ad}.wav", sinus(frekans, HIZ // 2, 0.8 if "v2" in ad else 0.3))
    (d / "c.sfz").write_text("""// deneme
<control> default_path=S\\
#define $REL 0.3
<global> ampeg_release=$REL
<group> lokey=0 hikey=c4 pitch_keycenter=a3
<region> sample=A3.wav
<group> lokey=c#4 hikey=g5 pitch_keycenter=69
<region> sample=A4 V1.WAV hivel=80
<region> sample=a4 v2.wav lovel=81 volume=-3
<region> sample=yok.wav
<group> key=100 seq_length=2 loop_mode=one_shot
<region> sample=vur.wav seq_position=1
<region> sample=vur.wav seq_position=2 tune=100
""".replace("S\\", "s\\"), "utf-8")
    x, b = kayitli.sfz_oku(d / "c.sfz")
    assert len(b) == 5 and x.shape[1] == 4 * (HIZ // 2), (len(b), x.shape)
    for perde, guc, frekans in ((57, 100, 220), (60, 90, 261.6), (69, 40, 440), (69, 100, 440), (100, 100, 100)):
        assert abs(tepe_hz(cal(x, b, perde, guc, tut=HIZ // 3)[1]) - frekans) < 4, (perde, guc)
    assert cal(x, b, 69, 40)[0] != cal(x, b, 69, 100)[0] and cal(x, b, 100, no=0)[0] != cal(x, b, 100, no=1)[0]
    assert len({motor.cesit(t) % 4 for t in range(0, OLCU * 4, PPQ)}) > 1, "vuruş başlarında hep aynı çeşit"

    assert [kayitli.addan_perde(a) for a in ("Gitar_C#3_f", "piyano A4 v2", "Bb2", "Trampet 1", "C10")] == [49, 69, 46, None, None]
    x, b, bilinen = kayitli.kur([("G_A3", sinus(220, 9000)), ("G_A4_yumusak", sinus(440, 9000, 0.2)), ("G_A4_sert", sinus(440, 9000, 0.7))])
    assert bilinen and cal(x, b, 63)[0] == (0,) and cal(x, b, 69, 20)[0] == (1,) and cal(x, b, 127, 127)[0] == (2,)
    assert not kayitli.kur([("vur", sinus(100, 900))])[2]

    v = beste.bos()
    k = beste.kanal_ekle(v, "kayit", {"ses": "Piyanom", "bolge": b}, "Piyanom")
    q = beste.kanal_ekle(v, *calgi.hazir("Stüdyo kiti"), "Kit")
    q["ayar"]["pedler"][15].update(ad="Vur", tur="ornek", ayar={**calgi.varsayilan("ornek"), "ses": "vur"})
    nota = v["desenler"][0]["nota"]
    nota[str(k["id"])], nota[str(q["id"])] = [[0, PPQ, 69, 100, 0]], [[0, ADIM, 60, 100, 0], [PPQ, ADIM, 65, 100, 0], [PPQ + ADIM, ADIM, 40, 100, 0], [3 * PPQ, ADIM, 75, 100, 0]]
    o = {"Piyanom": x, "vur": sinus(300, 4000), "kullanılmayan": sinus(1, 10)}
    beste.kaydet(v, o, d / "k.tmz")
    v2, o2 = beste.ac(d / "k.tmz")
    assert v2["kanallar"] == v["kanallar"] and set(o2) == {"Piyanom", "vur"}
    v2["kanallar"] = [z for z in v2["kanallar"] if z["id"] == q["id"]]
    acik = motor.dok(v2, o2, False, 1)
    v2["kanallar"][0]["ayar"]["pedler"][5]["grup"] = 0  # açık zil artık kesilmesin
    serbest = motor.dok(v2, o2, False, 1)
    bas = int((PPQ + ADIM) / PPQ * 0.5 * HIZ) + 4000
    assert np.abs(acik[:, bas:bas + 6000]).max() < 0.6 * np.abs(serbest[:, bas:bas + 6000]).max(), "kapalı zil açık zili kesmedi"
    assert np.abs(acik[:, int(1.5 * HIZ) + 200:int(1.5 * HIZ) + 3000]).max() > 0.05, "pede konan kayıt çalmıyor"
    for bozuk in ({"bolge": [[1, 2]]}, {"bolge": [[*b[0][:-1], "x"]]}):
        z = json.loads(json.dumps(v))
        next(c for c in z["kanallar"] if c["tur"] == "kayit")["ayar"].update(bozuk)
        hata(lambda z=z: beste.denetle(z))


def klipler(d):
    """Ses klipleri: yerinde ve aynen çalar, bölünce ses değişmez, tempoya uyar, ters döner, dosyada kalır."""
    t = np.arange(4 * HIZ) / HIZ
    x = np.stack([np.sin(2 * np.pi * 440 * t) * 0.3] * 2).astype(np.float32)
    v = beste.bos()
    v["mikser"][0]["efekt"] = []
    p = beste.klip_ekle(v, klip.yeni("a", giris=0, cikis=0), 2, OLCU, 4.0)
    assert p["uzun"] == 8 * PPQ and beste.sarki_sonu(v) == 3 * OLCU
    y, b = motor.dok(v, {"a": x}), 2 * HIZ
    assert not np.abs(y[:, :b]).max() and np.abs(y[:, b:b + 4 * HIZ - 9] - x[:, :-9]).max() < 1e-6
    q = beste.parca_bol(p, OLCU + 250, v)
    v["parcalar"].append({**q, "id": 99})
    assert np.array_equal(motor.dok(v, {"a": x}), y), "bölünen klip kesintisiz sürer"
    y = motor.dok(v, {"a": x}, aralik=(2 * OLCU, 3 * OLCU))
    assert np.abs(y[:, 100:HIZ] - x[:, 2 * HIZ + 100:3 * HIZ]).max() < 1e-6, "ortadan başlayınca kaldığı yerden"
    v["izler"][2]["sessiz"] = True
    assert not np.abs(motor.dok(v, {"a": x})).max()
    v["izler"][2]["sessiz"] = False
    # hız, tempo, ters
    v["parcalar"] = [p]
    p.update(uzun=8 * PPQ, klip=klip.yeni("a", tempo=120, giris=0))
    beste.klip_yaz(v, p, 4.0, hiz=200)
    assert p["uzun"] == 4 * PPQ and p["klip"]["hiz"] == 200
    beste.klip_yaz(v, p, 4.0, hiz=100, uy=1)
    v["tempo"] = 90
    assert abs(beste.klip_yeri(v, p, OLCU + 8 * PPQ) - 4) < 1e-6 and p["uzun"] == 8 * PPQ
    for koru, f in ((1, 440), (0, 330)):
        p["klip"]["koru"] = koru
        y = motor.dok(v, {"a": x})[0, -3 * HIZ:-2 * HIZ]
        assert abs(np.abs(np.fft.rfft(y * np.hanning(HIZ))).argmax() - f) <= 2, "yavaşlayınca perde kalır, plak gibiyken iner"
    v["tempo"], x2 = 120, x * np.linspace(0, 1, x.shape[1], dtype=np.float32)
    p["klip"].update(uy=0, bas=3.0)
    p["uzun"] = 2 * PPQ
    beste.klip_yaz(v, p, 4.0, ters=1)
    assert p["klip"]["bas"] == 0, "son saniye ters dönünce kaydın başı olur"
    y = motor.dok(v, {"a": x2})
    assert np.abs(y[:, b:b + 4000]).max() > 0.29 and np.abs(y[:, b + HIZ - 5000:b + HIZ - 500]).max() < 0.24
    # canlı çalarken: hazır olmayan klip beklenir, sonra yerinden girer
    v["tempo"], p["klip"]["uy"], p["bas"], istendi = 100, 1, 0, []
    m = motor.Motor()
    m.klip_iste = lambda: istendi.append(1)
    m.yukle(v, True, 1, {"a": x})
    m.cal(0)
    assert not np.abs(m.uret()).max() and istendi
    m.plan.klip_sesi(m.depo, m.plan.klip[p["id"]][0][2])
    assert np.abs(np.concatenate([m.uret() for _ in range(3)], 1)).max() > 0.1 and len(m.sesler) == 1
    m.istek.append(("dinle", x))
    v["parcalar"] = []
    m.yukle(v, True, 1, {"a": x})
    m.dur()
    for _ in range(12):
        m.uret()
    assert not m.sesler and not m.acik and not m.canli()
    # çözümleme
    z, r = np.zeros((2, 10 * HIZ), np.float32), np.random.default_rng(1)
    yerler = [int(i * 60 / 96 * HIZ) for i in range(16)]
    for i, y in enumerate(yerler):
        z[:, y:y + 4000] += r.standard_normal(4000) * np.exp(-np.arange(4000) / 600) * (0.6 if i % 2 else 0.3)
    bulunan = klip.vuruslar(z)
    assert len(bulunan) == 16 and max(abs(a - b) for a, b in zip(bulunan, yerler)) < 120 and abs(klip.tempo_bul(z) - 96) < 0.5
    assert klip.tempo_bul(x * 0) is None and klip.vuruslar(x * 0) == [] and klip.tempo_bul(x[:, :50]) is None
    # dalga düzenleme
    assert klip.sil(x, 10, 20).shape[1] == x.shape[1] - 10 and np.array_equal(klip.yapistir(klip.sil(x, 10, 20), 10, x[:, 10:20]), x)
    assert abs(np.abs(klip.duzeyle(x, 0, HIZ)[:, :HIZ]).max() - 0.97) < 1e-4 and abs(x[0, klip.sifira(x, 1234)]) < 0.02 and np.array_equal(klip.tersle(klip.tersle(x, 5, 99), 5, 99), x)
    # dosya
    v["parcalar"] = [p]
    beste.kaydet(v, {"a": x, "bos": x}, d / "k.tmz")
    v2, o2 = beste.ac(d / "k.tmz")
    assert v2["surum"] == 4 and v2["parcalar"] == v["parcalar"] and list(o2) == ["a"]
    v2["parcalar"][0]["klip"]["bas"] = -1
    hata(lambda: beste.denetle(v2))


def moduller(d):
    """Kutu kutu bağlama: yolların hizası, kanal kutusu, denetçiler, dosya, halka."""
    def proje(*efektler):
        v = beste.bos()
        v["mikser"][0]["efekt"] = []
        v["desenler"][0]["nota"] = {"5": [[0, 96, 40, 100, 0], [192, 96, 45, 100, 0]]}
        v["mikser"][5]["efekt"] = list(efektler)
        return v

    def cal(v):
        return motor.dok(v, {}, sarki=False, desen=1)

    def ayni(a, b):
        n = min(a.shape[1], b.shape[1])
        return np.abs(a[:, :n] - b[:, :n]).max() < 1e-6

    def yeni(v, ad=None):
        e = beste.efekt(v, "modul", **(modul.hazir(ad, lambda: beste.yeni_no(v)) if ad else {}))
        v["mikser"][5]["efekt"].append(e)
        g = e["ayar"]["graf"]
        return e, g, g["kutu"][0]["id"], g["kutu"][1]["id"]

    def ekle(v, g, tur, **ayar):
        k = modul.kutu(beste.yeni_no(v), tur, 0, 0, ayar)
        g["kutu"].append(k)
        return k
    kuru = cal(proje())
    v = proje()
    yeni(v)
    assert ayni(cal(v), kuru), "boş modül sesi değiştirmez"
    # sesi geciktiren kutunun yanındaki kuru yol onu bekler, bütün iz de öbür izlerle aynı anda duyulur
    for tur in ("perdekay", "akort"):
        v = proje()
        e, g, a, b = yeni(v)
        k = ekle(v, g, tur)
        modul.bagla(g, a, k["id"])
        modul.bagla(g, k["id"], b)
        k["cik"] = 0
        assert ayni(cal(v), kuru), tur
        k["cik"] = 100
        k["acik"] = False
        assert ayni(cal(v), kuru * 2), "kapalı kutu sesi olduğu gibi geçirir"
    # kanal kutusu: kanalın sesi izin girişinden değil kutudan gelir, önündeki efektin gecikmesini bekler
    v = proje(beste.efekt(proje(), "perdekay"))
    v["mikser"][5]["efekt"][0]["kar"] = 0
    e, g, a, b = yeni(v)
    k = ekle(v, g, "kanal", kanal=5)
    assert ayni(cal(v), kuru), "bağlanmamış kanal kutusu kanalı susturmaz"
    modul.bagla(g, k["id"], b, duzey=50)
    assert ayni(cal(v), kuru * 0.25)
    v["kanallar"][4]["iz"] = 3
    assert ayni(cal(v), kuru), "başka ize giden kanal kutuya gelmez"
    # denetçiler: makro, dalga, tepe izleyici
    v = proje()
    e, g, a, b = yeni(v)
    k, m = ekle(v, g, "genislik"), ekle(v, g, "makro", no=2)
    g["bag"] = []
    modul.bagla(g, a, k["id"])
    modul.bagla(g, k["id"], b)
    modul.denetle_bagla(g, m["id"], k["id"], "cik", 0, 50)
    e["ayar"]["m2"] = 0
    assert np.abs(cal(v)).max() < 1e-6
    e["ayar"]["m2"] = 100
    assert ayni(cal(v), kuru * 0.25), "makro ayarı kendi aralığında oynatır"
    assert otomasyon.aralik(v, ["efekt", e["id"], "m2"]) == ("Makro 2", 0, 100) and otomasyon.aralik(v, ["efekt", k["id"], "gen"]), "makro da kutunun ayarı da otomasyona açık"
    t = ekle(v, g, "takip", guc=400, a=0, r=2000)
    modul.bagla(g, a, t["id"])
    modul.denetle_bagla(g, t["id"], k["id"], "cik", 100, 0)
    assert len(g["kon"]) == 1 and np.sqrt((cal(v) ** 2).mean()) < np.sqrt((kuru ** 2).mean()) * 0.3, "ses gelince kısar"
    o = ekle(v, g, "lfo", bicim="Kare", sure="1/8")
    modul.denetle_bagla(g, o["id"], k["id"], "cik")
    x = np.abs(cal(v)[0])
    assert x[BLOK * 4:5000].max() > 0.1 and x[7000:10700].max() < 1e-4, "sekizliğin ilk yarısı açık, ikincisi kapalı"
    # yanlış bağlar
    hata(lambda: modul.bagla(g, k["id"], k["id"]))
    hata(lambda: modul.bagla(g, b, k["id"]))
    hata(lambda: modul.bagla(g, a, k["id"]))
    hata(lambda: modul.denetle_bagla(g, o["id"], k["id"], "yok"))
    s = ekle(v, g, "suzgec")
    modul.bagla(g, k["id"], s["id"])
    n = len(g["bag"])
    hata(lambda: modul.bagla(g, s["id"], k["id"]))
    assert len(g["bag"]) == n, "olmayan bağ geri alınır"
    g["bag"] = [c for c in g["bag"] if c[1] != b]
    modul.bagla(g, s["id"], b)
    modul.sil(g, s["id"])
    assert [k["id"], b, 100, False] in g["bag"], "aradan çıkan kutunun iki yanı birleşir"
    # hazır modüller: sesi taşar ya da susturur mu, dosyadan aynı döner mi, kutular üst üste gelir mi
    for ad in modul.HAZIR:
        v = proje()
        e, g, *_ = yeni(v, ad)
        x = cal(v)
        assert 0.1 < np.abs(x).max() < 1.2 and np.isfinite(x).all(), ad
        beste.kaydet(v, {}, d / "m.tmz")
        v2, _ = beste.ac(d / "m.tmz")
        assert v2["surum"] == 8 and v2["mikser"][5]["efekt"][0] == e, ad
        l = [(k["x"], k["y"]) for k in g["kutu"]]
        assert all(abs(p[0] - q[0]) >= modul.EN or abs(p[1] - q[1]) >= modul.BOY for i, p in enumerate(l) for q in l[:i]), ad
    # bozuk dosya
    for boz in (lambda g: g["kutu"].pop(1), lambda g: g["bag"].append([g["bag"][0][1], g["bag"][0][0], 100, False]), lambda g: g["bag"][0].__setitem__(2, 500), lambda g: g["kutu"][0].__setitem__("id", "x")):
        v2 = json.loads(json.dumps(v))
        boz(v2["mikser"][5]["efekt"][0]["ayar"]["graf"])
        hata(lambda: beste.denetle(v2))


def yardimcilar():
    """Şablonlar açılır ve çalar; düzen önerisi desenleri dizer; adımların adı okunur."""
    import oneri
    for ad in oneri.SABLONLAR:
        v = oneri.sablon(ad)
        beste.denetle(json.loads(json.dumps(v)))
        assert (np.abs(motor.dok(v, {}, sarki=False, desen=v["desenler"][0]["id"])).max() > 0.05) and v["parcalar"], ad
    for ad in ("Pirinç üfleme", "Buzlu piyano"):
        assert abs(calgi.uret(*calgi.hazir(ad), 60, HIZ).mean(1)).max() < 0.002, "FM sesi sıfırdan kaymaz"
    hata(lambda: oneri.duzen_kur(beste.bos(), "Şarkı"))
    v = beste.ornek()
    for bicim, l in oneri.BICIMLER.items():
        w = json.loads(json.dumps(v))
        oneri.duzen_kur(w, bicim)
        w = beste.denetle(json.loads(json.dumps(w))) or w
        n = sum(x[1] for x in l)
        assert max(p["bas"] + p["uzun"] for p in w["parcalar"]) == n * OLCU and len(w["isaretler"]) == len(l)
        assert len(w["duzenler"]) == 2 and w["duzenler"][0]["parcalar"] == v["parcalar"], "eski düzen durur"
        assert oneri.fark(v, w) == f"Düzen eklendi: {bicim}"
    # tek desende her iş varsa ayrılır, ikinci istekte yeniden kopyalanmaz
    t = json.loads(json.dumps(v))
    d = beste.desen_ekle(t)
    for x in v["desenler"]:
        d["nota"].update(x["nota"])
    t["desenler"] = [d]
    t["parcalar"] = []
    oneri.duzen_kur(t, "Şarkı")
    n = len(t["desenler"])
    assert n > 3
    oneri.rollere_ayir(t)
    assert len(t["desenler"]) == n
    # adımlar
    g = [json.dumps(v)]
    def adim(f):
        w = json.loads(g[-1])
        f(w)
        g.append(json.dumps(w))
    no = next(iter(v["desenler"][0]["nota"]))
    adim(lambda w: w["kanallar"][0].update(duzey=10))
    adim(lambda w: w["desenler"][0]["nota"][no].pop())
    adim(lambda w: w["mikser"][1]["efekt"].append(beste.efekt(w, "oda")))
    adim(lambda w: w["kanallar"].pop())
    sakla = {}
    a = oneri.adimlar(g, sakla)
    assert a[1] == f"{v['kanallar'][0]['ad']}: düzey" and a[2].endswith("1 nota silindi") and "efekt eklendi" in a[3] and a[4] == f"Kanal silindi: {v['kanallar'][-1]['ad']}", a
    assert oneri.adimlar(g, sakla) == a and len(sakla) == 4


def sahneler():
    """Sahne: kutu düzendekiyle aynı sesi verir, sırasını bekler, bitince ne yapacağını bilir; çalınan düzene yazılır."""
    import sahne
    v = beste.ornek()
    assert sahne.duzenden(v) == 7
    beste.denetle(json.loads(json.dumps(v)))
    d, e = v["desenler"][:2]

    def cal(v, sesler=None):
        m = motor.Motor()
        m.yukle(v, False, "sahne", sesler or {})
        m.cal(0.0)
        return m

    def ilerle(m, tik):
        c = []
        while m.tik < tik:
            c.append(m.uret())
        return np.concatenate(c, 1)
    v["sahne"] = {"hucre": [], "bekle": 2, "adlar": {}}
    sahne.koy(v, 0, 0, {"desen": d["id"]})
    m = cal(v)
    m.hucre(0, 0, OLCU)
    a = ilerle(m, 3 * d["uzun"])
    w = json.loads(json.dumps(v))
    w.update(dongu=None, parcalar=[{"id": beste.yeni_no(w), "iz": 0, "bas": 0, "uzun": 4 * d["uzun"], "ofset": 0, "desen": d["id"]}])
    m = motor.Motor()
    m.yukle(w, True, d["id"], {})
    m.cal(0.0)
    assert np.array_equal(a, ilerle(m, 3 * d["uzun"]))
    # ikinci kutu ölçü başını bekler, aynı satırdakini susturur; olmayan kutu satırı susturur
    sahne.koy(v, 0, 1, {"desen": e["id"]})
    sahne.koy(v, 1, 1, {"desen": d["id"]})
    m = cal(v)
    m.hucre(0, 0, OLCU)
    ilerle(m, 100)
    m.hucre(0, 1, OLCU)
    m.hucre(1, 1, OLCU)
    m.uret()
    assert m.sahne == {0: (0, 0.0)} and m.siradaki == {0: (1, OLCU), 1: (1, OLCU)}
    ilerle(m, OLCU + 10)
    assert m.sahne == {0: (1, OLCU), 1: (1, OLCU)}
    m.hucre(0, None, 0)
    m.uret()
    assert list(m.sahne) == [1] and all(s.sus is not None for s in m.sesler if s.satir == 0)
    # proje değişince çalan sürer, silinen kutu susar
    m.yukle(v, False, "sahne", {})
    m.uret()
    assert list(m.sahne) == [1]
    sahne.sil(v, 1, 1)
    m.yukle(v, False, "sahne", {})
    m.uret()
    assert not m.sahne
    olay = [x[:3] for x in m.sahne_olay]
    m.dur()
    # bitince: sıradaki, sonra dur
    sahne.bul(v, 0, 0)["bitince"], sahne.bul(v, 0, 1)["bitince"] = 2, 1
    m = cal(v)
    m.hucre(0, 0, OLCU)
    ilerle(m, d["uzun"] + e["uzun"] + 200)
    assert [x[:3] for x in m.sahne_olay] == [(0.0, 0, 0), (d["uzun"], 0, 1), (d["uzun"] + e["uzun"], 0, None)] and not m.sahne
    # taşıma, kopya, silinen desen
    sahne.tasi(v, (0, 0), (3, 3))
    sahne.tasi(v, (3, 3), (4, 4), True)
    assert not sahne.bul(v, 0, 0) and sahne.bul(v, 3, 3)["desen"] == sahne.bul(v, 4, 4)["desen"] == d["id"]
    beste.desen_sil(v, d["id"])
    assert [h["yer"] for h in v["sahne"]["hucre"]] == [[0, 1]]
    # ses klibi yinelenir, dosyayla saklanır, düzene yazılınca tekrar başına bir parça olur
    x = np.zeros((2, HIZ * 3), np.float32)
    x[:, :2000] = 0.5
    k = {"klip": klip.yeni("vurus"), "uzun": OLCU}
    v = beste.bos()
    sahne.koy(v, 0, 0, k)
    with tempfile.TemporaryDirectory() as t:
        beste.kaydet(v, {"vurus": x}, Path(t) / "a.tmz")
        v2, sesler = beste.ac(Path(t) / "a.tmz")
        assert "vurus" in sesler and v2["sahne"] == v["sahne"]
    m = cal(v, {"vurus": x})
    m.hucre(0, 0, OLCU)
    a = np.abs(ilerle(m, 2 * OLCU + 90)).max(0)
    b = OLCU / PPQ * 60 / v["tempo"] * HIZ
    assert all(a[int(i * b) + 400:int(i * b) + 1500].max() > 0.05 for i in range(3)) and a[int(b * 0.8):int(b * 0.95)].max() < 0.01
    m = sahne.duzene(v, [(0.0, 0, 0)], 2 * OLCU + 90)
    assert m == 3 and [p["bas"] for p in v["parcalar"]] == [0, OLCU, 2 * OLCU] and v["parcalar"][2]["uzun"] == 90
    v = beste.ornek()
    sahne.duzenden(v)
    n = sahne.duzene(v, [(OLCU, 0, 0), (OLCU, 1, 0), (3 * OLCU, 0, None)], 5 * OLCU)
    beste.denetle(json.loads(json.dumps(v)))
    assert n == 2 and [(p["iz"], p["bas"], p["uzun"]) for p in v["parcalar"]] == [(0, 0, 2 * OLCU), (1, 0, 4 * OLCU)] and v["duzenler"][-1]["ad"] == "Canlı çalış"
    assert olay[0] == (0.0, 0, 0)
    # desendeki otomasyon sahnede de işler
    v = beste.ornek()
    v["desenler"][0]["oto"] = [{"hedef": ["iz", 1, "duzey"], "nokta": [[0, 0, 0], [v["desenler"][0]["uzun"], 1, 0]]}]
    sahne.koy(v, 0, 0, {"desen": v["desenler"][0]["id"]})
    m = cal(v)
    m.uret()
    assert not m.oto
    m.hucre(0, 0, 0)
    m.uret()
    m.uret()
    assert ("iz", 1, "duzey") in m.oto


def gercekler():
    """Programla gelen çalgı kayıtları: perde, düzey, güç katmanı, proje dosyası, kayıt yoksa yedek."""
    hepsi = (*gercek.CALGILAR, *gercek.DAVULLAR)
    assert set(gercek.liste()) == set(hepsi) == set(gercek.YEDEK) and all(calgi.hazir(ad) for ad in (*hepsi, *gercek.YEDEK.values()))
    assert sum(f.stat().st_size for f in gercek.KLASOR.iterdir()) < 90e6 and (gercek.KLASOR / "LISANS.txt").exists()
    for ad in hepsi:
        al = gercek.al(ad)
        assert al.dtype == np.int16 and all(b[kayitli.A["yer"]] + b[kayitli.A["boy"]] <= al.shape[1] for b in gercek.bolgeler(ad)), ad
    for ad in gercek.CALGILAR:
        tur, a = calgi.hazir(ad)
        for perde in (30, 41) if "bas" in ad else (45, 60, 73):
            x = calgi.uret(tur, a, perde, HIZ)
            f = 440 * 2 ** ((perde - 69) / 12)
            y = x.mean(0)[min(4000, x.shape[1] // 4):HIZ]  # ksilofon gibi kısa sesler bir saniyeden önce biter
            s = np.abs(np.fft.rfft(y * np.hanning(len(y)), 1 << 18))
            guc = [sum(s[round(f * k * o / HIZ * (1 << 18))] for k in range(1, 6)) for o in (1, 2 ** (0.5 / 12), 2 ** (-0.5 / 12))]
            assert guc[0] > 2 * max(guc[1:]), (ad, perde, guc)
            assert x.shape[0] == 2 and 0.05 < np.abs(x).max() < 1.2, (ad, perde, np.abs(x).max())
    for ad in (*gercek.GRUPLAR["Gerçek yaylılar"][:6], *gercek.GRUPLAR["Gerçek üflemeliler"], "Boru orgu", "Akordeon"):
        tur, a = calgi.hazir(ad)
        x = calgi.uret(tur, a, 60, 5 * HIZ)[:, HIZ // 2:5 * HIZ].reshape(2, -1, HIZ // 10)
        duzey = np.sqrt((x ** 2).mean((0, 2)))
        assert all(b[kayitli.A["ds"]] > b[kayitli.A["db"]] > 0 for b in gercek.bolgeler(ad)) and duzey.min() > 0.03, f"{ad} tuş basılıyken kesilmeden sürer: {duzey.min()}"
    for ad in gercek.DAVULLAR:
        tur, a = calgi.hazir(ad)
        x = calgi.uret(tur, a, 60, 64)
        kisa = calgi.uret(tur, {**a, "sonum": 30}, 60, 64)
        assert 0.5 < np.abs(x).max() < 1.1 and np.array_equal(x, calgi.uret(tur, a, 60, HIZ)) and kisa.shape[1] < x.shape[1] * 0.4, ad
    a = {**calgi.varsayilan("gercek"), "calgi": "Çelik gitar"}
    assert calgi.katman("gercek", a, 43, 40, 0) != calgi.katman("gercek", a, 43, 120, 0)
    v = beste.bos()
    k = beste.kanal_ekle(v, *calgi.hazir("Konser arpı"), "Arp")
    v["desenler"][0]["nota"][str(k["id"])] = [[0, 96, 60, 100, 0]]
    kit = beste.kanal_ekle(v, *calgi.hazir("Gerçek yöresel kit"), "Kit")
    assert calgi.kayitlari(v) >= {"Konser arpı", "Gerçek düm"}
    with tempfile.TemporaryDirectory() as t:
        beste.kaydet(v, {}, Path(t) / "a.tmz")
        v2, o = beste.ac(Path(t) / "a.tmz")
        assert v2["surum"] == 9 and not o and (Path(t) / "a.tmz").stat().st_size < 20000, "kayıtlar projeye girmez"
        assert v2["kanallar"][-1]["ayar"] == json.loads(json.dumps(kit["ayar"])) and v2["kanallar"][-2]["ayar"]["calgi"] == "Konser arpı"
    x = motor.dok(v, {}, False, 1)
    assert np.abs(x).max() > 0.03
    eski, sesler = gercek.KLASOR, dict(gercek._sesler)
    try:  # dosyalar silinmişse hesaplanan ses çalar
        gercek.KLASOR = Path("yok")
        gercek._sesler.clear()
        gercek.liste.cache_clear()
        assert np.abs(calgi.uret("gercek", a, 60, 9000)).max() > 0.05 and np.abs(calgi.uret("vurma", {}, 60, 64)).max() > 0.05
    finally:
        gercek.KLASOR = eski
        gercek._sesler.update(sesler)
        gercek.liste.cache_clear()


if __name__ == "__main__":
    uyg = QCoreApplication([])
    for f in (dosyalar, calgilar, derin_calgilar, perde_efektleri, tanitim, efektler, yeni_efektler, mikser, iz_ayarlari, olcumler, projeler, midi, besteleme, zaman, otomasyonlar, ritim, turk_muzigi, klipler, kayitlilar, gercekler, eklentiler, moduller, yardimcilar, sahneler, tablar, nota_dosyalari, calma, beklemeden, ayri_islem):
        t = time.time()
        with tempfile.TemporaryDirectory() as d:
            f(Path(d)) if f.__code__.co_argcount else f()
        print(f"tamam {f.__name__} {time.time() - t:.1f} sn")
