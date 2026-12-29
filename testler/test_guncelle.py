# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Uygulama içinden güncelleme; ağ yerine sahte sürüm kullanır. Windows'ta klasörü değiştiren betik sahte bir Tayf.exe ile gerçekten çalışır.
Çalıştır: python testler/test_guncelle.py [görüntü klasörü]"""
import hashlib
import io
import os
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import zipfile
from pathlib import Path

from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication

import ortam  # noqa: F401  tayf/ yolunu ekler, ilk sırada kalmalı
import guncelle as G
import guncellepencere as GP
import tema

CIKTI = Path(sys.argv[1]) if len(sys.argv) > 1 else None


def bekle(kosul, sn=15):
    son = time.monotonic() + sn
    while not kosul():
        assert time.monotonic() < son, "beklenen olmadı"
        QTest.qWait(20)


def hata(islev, *a, tur=G.Hata):
    try:
        islev(*a)
    except tur as e:
        return str(e)
    raise AssertionError("hata vermedi")


def yanit(no="9.9", **ek):
    ad = f"Tayf-{no}-windows.zip"
    d = {"name": ad, "size": 100, "digest": "sha256:" + "a" * 64, "browser_download_url": f"{G.INDIRME}v{no}/{ad}"} | ek
    return {"tag_name": "v" + no, "body": "- yeni", "assets": [{"name": ad + ".sha256"}, d]}


def bilgi_testi():
    assert G.surum() == next(s for s in (Path(__file__).parent.parent / "CHANGELOG.md").read_text(encoding="utf-8").split("## [")[1:] if s[0].isdigit()).split("]")[0]
    assert G.yeni_mi("2.31.1", "2.31") and G.yeni_mi("2.100", "2.32") and G.yeni_mi("3.0", "2.32")
    assert not G.yeni_mi("2.32", "2.32") and not G.yeni_mi("2.32.0", "2.32") and not G.yeni_mi("2.9", "2.32")
    s = G.coz(yanit())
    assert (s.no, s.boy, s.ozet) == ("9.9", 100, "a" * 64)
    for ek in ({"browser_download_url": "https://github.com/baskasi/tayf/releases/download/v9.9/Tayf-9.9-windows.zip"}, {"digest": None}, {"digest": "md5:1"}, {"size": 0}):
        hata(G.coz, yanit(**ek))
    hata(G.coz, {"message": "Not Found"})
    assert not G.coz({**yanit(), "assets": []}).url  # sürüm çıktı, dosyası daha yüklenmedi
    for u in ("http://github.com/a", "https://github.com.kotu.com/a", "https://kotugithubusercontent.com/a", "file:///etc/passwd"):
        hata(G._baglan, u)
    y, istek = G._Yonlendirme(), urllib.request.Request("https://github.com/a")
    hata(y.redirect_request, istek, None, 302, "", {}, "https://baska.com/a")
    assert y.redirect_request(istek, None, 302, "", {}, "https://release-assets.githubusercontent.com/a")


class Yanit(io.BytesIO):
    def __init__(self, veri, bas, status):
        super().__init__(veri)
        self.status, self.headers = status, {"Content-Range": f"bytes {bas}-{bas + len(veri)}/x"}


class Sunucu:
    """G._baglan yerine geçer. kopmalar: her bağlantıda kaç bayt gönderip kesileceği; bitince sonuna kadar gönderir."""

    def __init__(self, veri, kopmalar=(), aralik=True):
        self.veri, self.kopmalar, self.aralik, self.baslar = veri, list(kopmalar), aralik, []

    def __call__(self, url, bas=0):
        self.baslar.append(bas)
        bas = bas if self.aralik else 0
        n = self.kopmalar.pop(0) if self.kopmalar else len(self.veri)
        if n == 0:
            raise ConnectionResetError
        return Yanit(self.veri[bas:bas + n], bas, 206 if bas else 200)


def surum_yap(veri, no="9.9"):
    return G.Surum(no, "### Yeni\n\n- **Güncelleme** uygulamanın içinde, [liste](https://github.com/a) burada", f"{G.INDIRME}v{no}/Tayf-{no}-windows.zip", len(veri), hashlib.sha256(veri).hexdigest())


def indirme_testi(d):
    veri, f = os.urandom(3 * G.PARCA + 17), d / "x.zip"
    s = surum_yap(veri)

    def indir(sunucu, s=s, dur=lambda: False):
        G._baglan = sunucu
        oranlar = []
        G.indir(s, f, oranlar.append, dur)
        assert f.read_bytes() == veri and oranlar[-1] == 1
        return sunucu.baslar
    assert indir(Sunucu(veri)) == [0]
    assert indir(Sunucu(veri, [1000, 0, G.PARCA])) == [0, 1000, 1000, 1000 + G.PARCA], "koptuğu yerden sürer"
    assert indir(Sunucu(veri, [1000], aralik=False)) == [0, 1000], "sunucu baştan gönderirse baştan yazılır"
    assert "koptu" in hata(indir, Sunucu(veri, [0] * 50))
    assert "doğrulanamadı" in hata(indir, Sunucu(bytes(len(veri))))
    assert "boyu" in hata(indir, Sunucu(veri + b"fazla"))
    hata(indir, Sunucu(veri), s, lambda: True, tur=G.Durduruldu)


def paket(no="9.9", mod="acilir", exe=b"exe", ek=(), degisiklik=True):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for ad, v in (("Tayf/Tayf.exe", exe), ("Tayf/mod.txt", mod), ("Tayf/_internal/CHANGELOG.md", f"# D\n\n## [Yayınlanmadı]\n\n## [{no}] - 2027-01-01\n"), *ek):
            if degisiklik or "CHANGELOG" not in ad:
                z.writestr(ad, v)
    return b.getvalue()


def kur(k, no="1.0", exe=b"eski"):
    """Kurulu sahte Tayf."""
    (k / "_internal").mkdir(parents=True)
    (k / "Tayf.exe").write_bytes(exe)
    (k / "mod.txt").write_text("acilir")
    (k / "_internal" / "CHANGELOG.md").write_text(f"## [{no}] - 2026-01-01\n")


def hazirlama_testi(d):
    k = d / "Tayf"
    kur(k)
    assert G.engel(None) and G.engel(d) and not G.engel(k)
    y = G.yeni_yeri(k)
    y.mkdir()
    (y / "benim.txt").write_text("a")
    assert "ait görünmüyor" in G.engel(k)
    G.temizle(k)
    assert (y / "benim.txt").exists(), "Tayf'ın yapmadığı klasör silinmez"
    (y / "benim.txt").unlink()
    y.rmdir()
    denenen, dene = [], G._dene
    G._dene = lambda yeni, k, dur: denenen.append(yeni)

    def hazirla(veri, s=None, dur=lambda: False):
        G._baglan = Sunucu(veri)
        G.hazirla(s or surum_yap(veri), k, lambda *_: None, dur)
    hazirla(paket())
    assert denenen == [y / "Tayf"] and (y / "Tayf" / "Tayf.exe").read_bytes() == b"exe" and not (y / "tayf.zip").exists()
    assert (k / "Tayf.exe").read_bytes() == b"eski", "hazırlarken kurulu sürüme dokunulmaz"
    for veri in (paket("9.8"), paket("yok"), paket(degisiklik=False), paket(ek=[("disari.txt", "a")]), paket(ek=[("Tayf/../../kacak.txt", "a")]), b"zip degil"):
        m = hata(hazirla, veri)
        assert "beklendiği gibi değil" in m if veri != b"zip degil" else "hazırlanamadı" in m, m
        assert not y.exists(), "olmayınca iz kalmaz"
    assert not (d.parent / "kacak.txt").exists()
    v = paket()
    assert "yer yetmiyor" in hata(hazirla, v, surum_yap(v)._replace(boy=10 ** 15))
    hata(hazirla, v, None, lambda: True, tur=G.Durduruldu)
    assert not y.exists()
    G._dene = dene
    ic = str(k / "_internal")
    os.environ["TAYF_SINA"], os.environ["PATH"], eski = ic + os.sep + "x", os.pathsep.join((ic, os.environ["PATH"])), os.environ["PATH"]
    o = G._ortam(k)
    assert "TAYF_SINA" not in o and ic not in next(v for a, v in o.items() if a.upper() == "PATH")
    os.environ["PATH"] = eski
    del os.environ["TAYF_SINA"]


def pencere_testi(d):
    k = d / "Tayf"
    veri = paket()
    s, kapanis, denendi = surum_yap(veri), [], []
    G._dene = lambda *_: denendi.append(1)
    G.son_surum = lambda: s
    G.surum, asil = (lambda kok=None: asil(kok) if kok else "2.32"), G.surum
    G.betigi_baslat = lambda k: None
    G.betik_durumu = lambda k: durum[0]
    durum, cevap, cikti = ["tamam"], [False], []
    GP.QApplication.quit, cik = staticmethod(lambda: cikti.append(1)), QApplication.quit

    def cek(ad):
        if CIKTI:
            QTest.qWait(200)
            w.grab().save(str(CIKTI / f"{ad}.png"))

    def kapat():
        kapanis.append(1)
        return cevap[0]
    w = GP.GuncellePenceresi(kapat, k)
    w.denetle()
    bekle(lambda: w.durum == GP.VAR)
    assert w.isVisible() and "9.9" in w.baslik.text() and "2.32" in w.yazi.text() and "Güncelleme" in w.notlar.toPlainText()
    renk = {x.charFormat().foreground().color().name() for x in GP.baglantilar(w.notlar.document())}
    assert renk == {tema.VURGU.lower()}, renk
    cek("guncelle-1-yeni")
    G._baglan = Sunucu(veri, [0] * 3)  # bağlantı gidip gelirken iptal
    w.ana_d.click()
    assert w.indiriyor() and w.isVisible()
    w.birak_d.click()
    assert w.durum == GP.DURDU and not w.indiriyor()
    w.ana_d.click()
    bekle(lambda: w.durum == GP.VAR)
    sunucu, birak = Sunucu(veri, [0]), threading.Event()
    G._baglan = lambda *a: birak.wait(30) and sunucu(*a)
    w.ana_d.click()
    w._ilerledi(w.kosu, "İndiriliyor", 0.4)
    cek("guncelle-2-iniyor")
    w.close()
    assert not w.isVisible(), "indirirken pencere kapatılabilir"
    birak.set()
    bekle(lambda: w.durum == GP.HAZIR)
    assert w.isVisible() and denendi and (G.yeni_yeri(k) / "Tayf" / "Tayf.exe").exists()
    cek("guncelle-3-hazir")
    w.ana_d.click()  # kaydedilmemiş iş sorulunca vazgeçti
    bekle(lambda: kapanis)
    assert w.durum == GP.HAZIR and (G.yeni_yeri(k) / "vazgec").exists() and not (G.yeni_yeri(k) / "kur").exists() and not cikti
    durum[0] = "mesgul"
    w.ana_d.click()
    bekle(lambda: "başka bir program" in w.yazi.text())
    assert len(kapanis) == 1, "kurulum başlayamıyorsa Tayf kapatılmaz"
    durum[0], cevap[0] = "tamam", True
    w.ana_d.click()
    bekle(lambda: cikti)
    assert (G.yeni_yeri(k) / "kur").exists()
    w.bitir()
    assert (G.yeni_yeri(k) / "Tayf").exists(), "kurulacak dosyalar kapanırken silinmez"
    for kl, yeni, metin in ((k, s._replace(no="2.32"), "güncel"), (k, s._replace(no="2.31"), "güncel"), (None, s, "çıktı"), (k, s._replace(url=""), "çıktı")):
        G.son_surum = lambda yeni=yeni: yeni
        w = GP.GuncellePenceresi(kapat, kl)
        w.denetle()
        bekle(lambda: w.durum == GP.DURDU)
        assert metin in w.baslik.text() and not w.ana_d.isVisible() and w.sayfa_d.isVisible() == (metin == "çıktı")
        w.bitir()
    G.son_surum = lambda: (_ for _ in ()).throw(G.Hata("GitHub'a bağlanılamadı."))
    w = GP.GuncellePenceresi(kapat, k)
    w.denetle()
    bekle(lambda: w.durum == GP.DURDU)
    assert "bağlanılamadı" in w.yazi.text() and w.ana_d.isVisible()
    w.bitir()
    assert not G.yeni_yeri(k).exists()
    GP.QApplication.quit = cik


def acilis_testi(d):
    a = ["Tayf.exe", "--guncellendi"]
    assert G.acilis(a) == (True, "") and a == ["Tayf.exe"]
    a = ["Tayf.exe", "--guncellenemedi", "acilmadi"]
    assert G.acilis(a) == (False, "Yeni sürüm açılmadı.") and a == ["Tayf.exe"]
    assert G.acilis(["Tayf.exe", "foto.jpg"]) is None
    k = d / "Tayf"
    G.acildi(None)
    G.acildi(k)
    assert not G.yeni_yeri(k).exists()
    G.yeni_yeri(k).mkdir()
    G.acildi(k)
    assert (G.yeni_yeri(k) / "acildi").exists()
    G.BETIK.encode("ascii")


SAHTE = r"""using System; using System.IO; using System.Threading;
class P { static int Main(string[] a) {
    string d = AppDomain.CurrentDomain.BaseDirectory.TrimEnd('\\'), s = string.Join(" ", a);
    if (s == "--kontrol") return File.ReadAllText(d + "\\mod.txt") == "bozuk" ? 1 : 0;
    if (s.StartsWith("--bekle") || s.StartsWith("--mcp")) { Thread.Sleep(120000); return 0; }
    File.AppendAllText(d + ".gunluk", s + "\n");
    if (s != "--guncellendi") return 0;
    string m = File.ReadAllText(d + "\\mod.txt");
    if (m == "coker") return 3;
    if (m == "takilir") Thread.Sleep(120000);
    File.WriteAllText(d + ".yeni\\acildi", "");
    Thread.Sleep(3000);
    return 0; } }"""


def betik_testi(d):
    """Gerçek PowerShell, gerçek dosyalar: yerine koyma, geri dönüş, vazgeçme, meşgul klasör."""
    (d / "p.cs").write_text(SAHTE)
    subprocess.run([Path(os.environ["SystemRoot"]) / "Microsoft.NET" / "Framework64" / "v4.0.30319" / "csc.exe", "/nologo", f"/out:{d / 'sahte.exe'}", str(d / "p.cs")], check=True)
    exe = (d / "sahte.exe").read_bytes()

    def dene(ad, mod, *acilan, once="", sure=60, kur_=True):
        """(klasör, betiğin ilk yanıtı). acilan: Tayf'ın sırayla hangi seçeneklerle açılacağı. once: başka işlemin seçeneği."""
        k = d / f"Tayf {ad} [ş]"
        kur(k, exe=exe)
        (k / "projem.txt").write_text("benim")
        kur(G.eski_yeri(k), "0.9", exe)
        G._baglan = Sunucu(paket(mod=mod, exe=exe))
        G.hazirla(surum_yap(G._baglan.veri), k, lambda *_: None, lambda: False)
        tayf = subprocess.Popen([k / "Tayf.exe", "--bekle"])
        baska = once and subprocess.Popen([k / "Tayf.exe", once])
        try:
            b = G.betigi_baslat(k, tayf.pid, sure)
            bekle(lambda: G.betik_durumu(k), 60)
            ilk = G.betik_durumu(k)
            if ilk == "tamam":
                assert (k / "projem.txt").exists() and G.surum(k / "_internal") == "1.0", "Tayf kapanmadan dokunulmaz"
                G.betige_yaz(k, "kur" if kur_ else "vazgec")
                if kur_:
                    tayf.kill()
            b.wait(120)
        finally:
            for p in filter(None, (tayf, baska)):
                p.kill()
                p.wait()
        gunluk = k.with_name(k.name + ".gunluk")
        try:
            bekle(lambda: (gunluk.read_text().splitlines() if gunluk.exists() else []) == list(acilan), 30)  # açılan işlem günlüğe betik bittikten sonra da yazabilir
        except AssertionError:
            print(gunluk.exists() and gunluk.read_text(), sorted(str(f.relative_to(d)) for f in d.rglob("*")))
            for f in G.yeni_yeri(k).glob("*"):
                if f.name == "hata":
                    print(f.read_text(errors="replace"))
            raise
        return k, ilk

    k, _ = dene("olur", "acilir", "--guncellendi")
    assert G.surum(k / "_internal") == "9.9" and G.surum(G.eski_yeri(k) / "_internal") == "1.0", "eski sürüm yedekte"
    assert (k / "projem.txt").read_text() == "benim" and not G.yeni_yeri(k).exists()
    k, _ = dene("coker", "coker", "--guncellendi", "--guncellenemedi acilmadi")
    assert G.surum(k / "_internal") == "1.0" and (k / "projem.txt").exists()
    G.temizle(k)
    assert not G.yeni_yeri(k).exists() and not G.eski_yeri(k).exists()
    k, _ = dene("takilir", "takilir", "--guncellendi", "--guncellenemedi acilmadi", sure=3)
    assert G.surum(k / "_internal") == "1.0"
    k, _ = dene("vazgecti", "acilir", kur_=False)
    assert G.surum(k / "_internal") == "1.0" and G.surum(G.eski_yeri(k) / "_internal") == "0.9"
    k, ilk = dene("mesgul", "acilir", once="--mcp")
    assert ilk == "mesgul" and G.surum(k / "_internal") == "1.0"
    k = d / "Tayf bozuk"
    kur(k, exe=exe)
    G._baglan = Sunucu(paket(mod="bozuk", exe=exe))
    assert "çalışmadı" in hata(G.hazirla, surum_yap(G._baglan.veri), k, lambda *_: None, lambda: False) and not G.yeni_yeri(k).exists()


def main():
    app = QApplication([])
    app.setQuitOnLastWindowClosed(False)
    G.BEKLEME = 0.05
    gercek = {a: getattr(G, a) for a in ("_baglan", "_dene", "surum", "son_surum", "betigi_baslat", "betik_durumu")}
    if CIKTI:
        tema.yazi_tiplerini_yukle(CIKTI)
        tema.uygula("obsidyen", "amber")
        app.setStyle("Fusion")
        app.setStyleSheet(tema.stil(CIKTI))
    for t in (bilgi_testi, indirme_testi, hazirlama_testi, pencere_testi, acilis_testi, betik_testi):
        if t is betik_testi and sys.platform != "win32":
            print("betik_testi atlandı: yalnız Windows")
            continue
        for a, v in gercek.items():
            setattr(G, a, v)
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            yer = Path(d).resolve() / "ic"
            yer.mkdir()
            if t in (pencere_testi, acilis_testi):
                kur(yer / "Tayf")
            t(yer) if t is not bilgi_testi else t()
        print(t.__name__, "tamam", flush=True)


if __name__ == "__main__":
    main()
