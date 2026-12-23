# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""MCP sunucusunu gerçek bir istemci gibi dener: ayrı işlem, standart giriş ve çıkış. Çalıştır: python testler/test_yapay.py [görüntü klasörü]"""
import base64
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np
import ortam  # noqa: F401  tayf/ yolunu ekler, ilk sırada kalmalı

KOMUT = [sys.executable, str(ortam.KOK / "uygulama.py")] if not os.environ.get("TAYF_EXE") else [os.environ["TAYF_EXE"]]
CIKTI = Path(sys.argv[1]) if len(sys.argv) > 1 else None


class Istemci:
    def __init__(self, ev, *klasorler):
        self.p = subprocess.Popen([*KOMUT, "--mcp", *map(str, klasorler)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  env={**os.environ, "USERPROFILE": str(ev), "PYTHONUTF8": "0"})
        self.no, self.bildirim = 0, []

    def yaz(self, bayt):
        self.p.stdin.write(bayt + b"\n")
        self.p.stdin.flush()

    def oku(self):
        while True:
            m = json.loads(self.p.stdout.readline())  # JSON olmayan satır burada patlar
            assert m["jsonrpc"] == "2.0"
            if "id" in m:
                return m
            self.bildirim.append(m)

    def iste(self, ne, **p):
        self.no += 1
        self.yaz(json.dumps({"jsonrpc": "2.0", "id": self.no, "method": ne, "params": p}, ensure_ascii=False).encode())
        m = self.oku()
        assert m["id"] == self.no
        return m

    def arac(self, ad, hata=False, **girdi):
        r = self.iste("tools/call", name=ad, arguments=girdi)["result"]
        metin = r["content"][0]["text"]
        assert r["isError"] == hata, metin
        resimler = [cv2.imdecode(np.frombuffer(base64.b64decode(c["data"]), np.uint8), cv2.IMREAD_COLOR) for c in r["content"] if c["type"] == "image"]
        assert all(im is not None and max(im.shape) <= 1024 for im in resimler)
        if CIKTI and resimler:
            cv2.imencode(".png", resimler[-1])[1].tofile(CIKTI / f"80_{self.no:02}_{ad}.png")
        return (metin, *resimler)


def ogeler(metin):
    return [json.loads(s) for s in metin.splitlines() if s.startswith("{")]


with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as gecici:
    kok = Path(gecici).resolve()
    ev, is_, dis = kok / "ev", kok / "iş klasörü", kok / "iş klasörü dışı"
    for k in (ev, is_, dis):
        k.mkdir()
    im = np.full((900, 1600, 3), (200, 120, 60), np.uint8)
    im[500:] = (60, 110, 70)
    cv2.circle(im, (800, 450), 200, (40, 40, 230), -1)
    cv2.rectangle(im, (1300, 600), (1360, 700), (255, 255, 255), -1)
    for yol in (is_ / "foto.jpg", dis / "gizli.jpg"):
        cv2.imencode(".jpg", im)[1].tofile(yol)
    ozet = hashlib.sha256((is_ / "foto.jpg").read_bytes()).hexdigest()

    assert subprocess.run([*KOMUT, "--mcp"], capture_output=True).returncode == 2, "klasörsüz başlamaz"
    from PyQt5.QtGui import QGuiApplication
    uyg = QGuiApplication([])
    import bilgi
    import islem
    import katman as K
    import tema
    import yapay
    # yapay zekâ maskesini yenileyince ya da silince kullanıcının parçaları doğru maskede kalır
    p = islem.varsayilan()
    parca = {**islem.yeni_maske("dairesel", (0.2, 0.2)), "birles": "cikar", "ad": "benim"}
    p["maskeler"] = [{**islem.yeni_maske("dogrusal"), "ad": "Kullanıcının"}, {**islem.yeni_maske("dairesel"), "ad": "YZ lamba"}, parca, islem.yeni_maske("firca")]
    q = yapay._ayarla(im, None, False, None, [{"ad": "lamba", "yer": "elips", "kutu": [0, 0, 1, 1], "ayar": {"sis": 20}}], p)
    assert [(m.get("ad"), m["birles"]) for m in q["maskeler"]] == [("Kullanıcının", ""), (None, ""), ("YZ lamba", ""), ("benim", "cikar")]
    alan = yapay.maske_alani(im, q, q["maskeler"][2])
    assert alan[320, 320] < 0.01 and alan[450, 800] > 0.9
    assert yapay.maske_listesi(im, q).count("\nMaske") == 3
    assert len(yapay._ayarla(im, None, False, None, None, p, None, ["lamba"])["maskeler"]) == 2
    yapay.KOKLER[:], coz, cozulen = [is_], Path.resolve, []
    Path.resolve = lambda y, *a: cozulen.append(y) or coz(y, *a)
    for kotu in (r"\\sunucu\paylas\a.jpg", "//sunucu/paylas/a.jpg", r"\\.\C:\a.jpg", r"\\?\UNC\sunucu\a.jpg", r"C:\Windows\a.jpg", "Q:a.jpg", r"\Windows\a.jpg"):
        try:
            yapay.izinli(kotu)
            raise AssertionError(kotu)
        except yapay.Hata:
            pass
    assert not cozulen, "dışarıdaki yola hiç bakılmaz, ağdaki bilgisayara bağlanılmaz"
    assert yapay.izinli("foto.jpg") == is_ / "foto.jpg" and cozulen
    Path.resolve = coz
    eklenen = ev / ".foto_duzenleyici" / "yazi_tipi"  # kullanıcının pencereden eklediği yazı tipini arka plan da kullanır
    eklenen.mkdir(parents=True)
    b = (tema.YAZI_TIPI / "Pacifico-Regular.ttf").read_bytes()
    (eklenen / "a.ttf").write_bytes(b.replace("Pacifico".encode("utf-16-be"), "TayfDene".encode("utf-16-be")).replace(b"Pacifico", b"TayfDene"))
    c = Istemci(ev, is_)
    r = c.iste("initialize", protocolVersion="2025-06-18", capabilities={}, clientInfo={"name": "deneme", "version": "1"})["result"]
    assert r["protocolVersion"] == "2025-06-18" and "tools" in r["capabilities"] and r["serverInfo"]["name"] == "tayf"
    c.yaz(b'{"jsonrpc":"2.0","method":"notifications/initialized"}')
    assert c.iste("ping")["result"] == {}
    araclar = {t["name"]: t for t in c.iste("tools/list")["result"]["tools"]}
    assert len(araclar) == 18 and all(t["inputSchema"]["type"] == "object" for t in araclar.values())
    c.yaz(b"bozuk {")
    assert c.oku()["error"]["code"] == -32700
    assert c.iste("yok")["error"]["code"] == -32601 and c.iste("tools/call", name="yok")["error"]["code"] == -32602
    print("tamam protokol")

    assert "foto.jpg" in c.arac("klasor_listele")[0]
    for kotu in (str(dis / "gizli.jpg"), "../iş klasörü dışı/gizli.jpg", r"C:\Windows\win.ini", "foto.jpg:x.jpg", "\0"):
        c.arac("foto_bak", True, yol=kotu)
    subprocess.run(["cmd", "/c", "mklink", "/J", str(is_ / "kisayol"), str(dis)], check=True, capture_output=True)
    assert "izin yok" in c.arac("foto_bak", True, yol="kisayol/gizli.jpg")[0], "klasör kısayoluyla dışarı çıkılmaz"
    assert "izin yok" in c.arac("foto_duzenle", True, yol="foto.jpg", hedef=str(dis / "x.jpg"))[0]
    c.arac("arka_plan_sil", True, yol="foto.jpg", hedef="x.exe")
    print("tamam klasör")

    r = [c.iste("tools/call", name=ad, arguments=g)["result"]["content"] for ad, g in (("foto_bak", {"yol": "foto.jpg"}), ("foto_bak", {"yol": "foto.jpg"}), ("rehber", {"bolum": "cizim"}))]
    assert ["REHBERİ" in x[-1].get("text", "") for x in r] == [True, False, True] and "TULPAR" in r[2][0]["text"], "rehber bölüme ilk bakışta kendiliğinden gelir"
    m = c.arac("rehber", bolum="fotograf", konu="portre")[0]
    assert m.startswith("KONU: portre") and "Kaynaklar: " in m and "https://" in m
    assert "yalnız fotograf" in c.arac("rehber", True, bolum="cizim", konu="portre")[0]
    c.arac("rehber", True, bolum="fotograf", konu="yok")
    assert all(ad in yapay.rehber.rehber("fotograf") for ad in bilgi.KONULAR), "ana rehber bütün konuları tanıtır"
    # bilgi yalnız araçların gerçekten sunduğu ayarları anlatır; ayar adı değişirse burada görünür
    var = {*yapay.ARACLAR, *yapay.AYARLAR["properties"], *(k[0] for k in islem.MASKE_AYAR), *bilgi.KONULAR, "arka_plan", "uzun_kenar"}
    for ad in bilgi.KONULAR:
        for s in re.findall(r"\b[a-z]+(?:_[a-z0-9*]+)+", re.sub(r"https?://\S+", "", bilgi.konu(ad))):
            assert s in var or "*" in s and any(re.fullmatch(s.replace("*", ".+"), str(v)) for v in var), (ad, s)
    m, a = c.arac("foto_bak", yol="foto.jpg")
    assert "1600 x 900" in m and a.shape == (576, 1024, 3)
    assert c.arac("foto_bak", yol="foto.jpg", bolge=[0.8, 0.6, 0.9, 0.8], izgara=True)[1].shape == (768, 683, 3)
    c.arac("foto_bak", True, yol="foto.jpg", bolge=[0.9, 0.6, 0.8, 0.8])
    assert "pozlamaa" in c.arac("foto_duzenle", True, yol="foto.jpg", ayar={"pozlamaa": 1})[0]
    c.arac("foto_duzenle", True, yol="foto.jpg", ayar={"pozlama": 9})
    c.arac("foto_duzenle", True, yol="foto.jpg", ayar={"pozlama": float("nan")})
    m, once, sonra = c.arac("foto_duzenle", yol="foto.jpg", ayar={"pozlama": 1}, karsilastir=True)
    assert sonra.mean() > once.mean() + 10 and "yalnız önizleme" in m and len(list(is_.glob("*.jpg"))) == 1
    for ad in ("yeni.jpg", "yeni (2).jpg"):
        assert ad in c.arac("foto_duzenle", yol="foto.jpg", otomatik=True, kirp={"kutu": [0, 0, 0.5, 1]}, hedef="yeni.jpg", uzun_kenar=600)[0]
    assert cv2.imdecode(np.fromfile(is_ / "yeni (2).jpg", np.uint8), 1).shape == (600, 533, 3)
    assert "foto (2).jpg" in c.arac("foto_duzenle", yol="foto.jpg", hedef="foto.jpg")[0], "orijinalin üstüne yazılmaz"
    a = c.arac("foto_duzenle", yol="foto.jpg", maskeler=[{"yer": "konu", "ayar": {"doygunluk": -100}}])[1]
    assert np.ptp(a[288, 512].astype(int)) < 60 < np.ptp(a[60, 60].astype(int)), "yalnız konu griye döner"
    a = c.arac("foto_duzenle", yol="foto.jpg", kirp={"kutu": [0.4, 0.4, 0.6, 0.6]})[1]
    assert a.shape == (180, 320, 3), "kırpılmış önizleme gerçek piksellerle gelir"
    assert c.arac("foto_duzenle", yol="foto.jpg", hazir="Siyah beyaz")[1].std(-1).max() < 6
    c.arac("arka_plan_sil", yol="foto.jpg", hedef="kesik.png")
    a = cv2.imdecode(np.fromfile(is_ / "kesik.png", np.uint8), cv2.IMREAD_UNCHANGED)
    assert a.shape == (900, 1600, 4) and a[450, 800, 3] > 200 and a[30, 30, 3] < 30 and a[450, 800, 2] > 180
    a = c.arac("nesne_sil", yol="foto.jpg", kutular=[[0.80, 0.65, 0.86, 0.79]], hedef="silik.png")[1]
    assert a[416, 851].max() < 170, "beyaz kutu gitti"
    c.arac("nesne_sil", True, yol="foto.jpg", kutular=[[0, 0, 1, 1]], hedef="x.png")
    cv2.imencode(".png", im[::6, ::6])[1].tofile(is_ / "minik.png")
    r = c.iste("tools/call", name="foto_buyut", arguments={"yol": "minik.png", "hedef": "buyuk.png"}, _meta={"progressToken": "t"})["result"]
    assert not r["isError"] and "534 x 300" in r["content"][0]["text"] and c.bildirim[0]["params"]["progressToken"] == "t"
    cv2.imencode(".jpg", np.zeros((2500, 2500), np.uint8))[1].tofile(is_ / "iri.jpg")
    assert "sınır" in c.arac("foto_buyut", True, yol="iri.jpg", hedef="x.png")[0]
    assert hashlib.sha256((is_ / "foto.jpg").read_bytes()).hexdigest() == ozet, "orijinal değişmez"
    print("tamam foto")

    for i, ad in enumerate(araclar["belge_olustur"]["inputSchema"]["properties"]["sablon"]["enum"]):
        assert ogeler(c.arac("belge_olustur", hedef=f"s{i}.tsf", sablon=ad)[0]), ad
    m, _ = c.arac("belge_olustur", hedef="belge.tsf", en=1000, yuk=800, birim="px")
    belge = m.splitlines()[0]
    m, a = c.arac("belge_degistir", yol=belge, islemler=[
        {"is": "sekil_ekle", "x": 0, "y": 0, "en": 1000, "yuk": 800, "renk": "#102040", "gecis": "#406080"},
        {"is": "sekil_ekle", "tur": "elips", "x": 100, "y": 200, "en": 400, "yuk": 400, "renk": "#ffffff"},
        {"is": "yazi_ekle", "metin": "Merhaba dünya", "x": 560, "y": 300, "en": 400, "yuk": 90, "boy": 50, "renk": "#ffcc00", "kalin": True},
        {"is": "ikon_ekle", "ad": "Yıldız", "x": 700, "y": 100, "boy": 100, "renk": "#ff0000"}])
    L = ogeler(m)
    assert m.splitlines()[0] == belge and len(L) == 4 and L[1]["cerceve_olur"] and abs(L[2]["x"] - 560) < 2 and "UYARI" not in L[2]
    assert a[150, 750][2] > 200 > 60 > a[150, 750][0] and a[400, 300].min() > 240
    m, a = c.arac("belge_degistir", yol=belge, islemler=[
        {"is": "sil", "oge": 3}, {"is": "sekle_foto", "oge": 1, "yol": "foto.jpg"}, {"is": "degistir", "oge": 1, "x": 50, "en": 500},
        {"is": "degistir", "oge": 2, "metin": "Uzun bir yazı kutuya sığmaz da taşar", "renk": "#00ff00"}])
    L = ogeler(m)
    assert [o["tur"] for o in L] == ["sekil", "sekil", "foto", "yazi"] and L[2]["icinde"] == 1 and "sığmıyor" in L[3]["UYARI"]
    assert abs(L[1]["x"] - 50) < 3 and abs(L[1]["en"] - 500) < 5 and a[450, 300][2] > 180, "fotoğraf çerçevesiyle taşınır"
    b, C = {"bilgi": {"w": 1600, "h": 1000}, "ana": [], "sayfalar": [[]], "bolum": "studyo"}, []
    yapay.islemleri_uygula(b, C, [{"is": "sekil_ekle", "x": 50, "y": 50, "en": 300, "yuk": 300, "renk": "#ff00ff"}])
    yapay.islemleri_uygula(b, C, [{"is": "sekle_foto", "oge": 0, "yol": "foto.jpg"}])
    for boy in ({"en": 900, "yuk": 300}, {"en": 1200}, {"en": 300, "yuk": 900}):
        yapay.islemleri_uygula(b, C, [{"is": "degistir", "oge": 0, "x": 50, "y": 50, **boy}])
        k = K.birlestir(C, 1600, 1000)
        r = yapay.cerceve(C[0])
        assert all(k.pixelColor(int(r.x() + r.width() * i), int(r.y() + r.height() * j)).name() != "#ff00ff" for i in (.02, .5, .98) for j in (.02, .5, .98)), "çerçeve esneyince fotoğraf doldurmayı sürdürür"
    C = []
    yapay.islemleri_uygula(b, C, [{"is": "foto_ekle", "yol": "foto.jpg", "x": 0, "y": 0, "en": 1600}])
    acik = K.birlestir(C, 1600, 1000).pixelColor(100, 100)
    yapay.islemleri_uygula(b, C, [{"is": "arka_plan_gizle", "oge": 0}])
    k = K.birlestir(C, 1600, 1000)
    assert k.pixelColor(800, 450).alpha() > 200 and k.pixelColor(30, 30).alpha() < 30, "konu kalır, arkası gizlenir"
    (is_ / "foto.jpg.duzen.json").write_text(json.dumps({**islem.varsayilan(), "pozlama": -2}), encoding="utf-8")
    C = []
    yapay.islemleri_uygula(b, C, [{"is": "foto_ekle", "yol": "foto.jpg", "x": 0, "y": 0, "en": 1600}])
    assert K.birlestir(C, 1600, 1000).pixelColor(100, 100).lightness() < acik.lightness() * 0.8, "Tayf'taki düzenlemesiyle eklenir"
    (is_ / "foto.jpg.duzen.json").unlink()
    yaz = {"is": "yazi_ekle", "metin": "Işığı çöz", "x": 100, "y": 100, "en": 800, "yuk": 300, "boy": 150}
    c.arac("belge_olustur", hedef="font.tsf", en=1000, yuk=800, birim="px")
    resim = {f: c.arac("belge_degistir", yol="font.tsf", islemler=[*([{"is": "sil", "oge": 0}] if i else []), {**yaz, "font": f}])[1]
             for i, f in enumerate(("Segoe UI", *tema.HAZIR_YAZI, "pacifico", "TayfDene"))}
    assert (resim["Pacifico"] == resim["pacifico"]).all() and (resim["Pacifico"] == resim["TayfDene"]).all()
    fark = ["Segoe UI", *tema.HAZIR_YAZI]
    assert all((resim[a] != resim[b]).any() for i, a in enumerate(fark) for b in fark[:i]), "her yazı tipi gerçekten kendi harfleriyle çizilir"
    assert "Yazı tipi yok: Playfair." in c.arac("belge_degistir", True, yol="font.tsf", islemler=[{**yaz, "font": "Playfair"}])[0]
    assert "Yazı tipi yok" in c.arac("belge_degistir", True, yol="font.tsf", islemler=[{"is": "degistir", "oge": 0, "font": "Yok"}])[0]
    c.arac("belge_olustur", hedef="kart.tsf", en=1000, yuk=600, birim="px")
    m, a = c.arac("belge_degistir", yol="kart.tsf", islemler=[{**yaz, "metin": "{Ad} {soyad}", "en": 600, "boy": 60},
                                                              {"is": "qr_ekle", "metin": "https://ornek.com/{Ad}", "x": 700, "y": 250, "boy": 250}])
    assert cv2.QRCodeDetector().detectAndDecode(a)[0] == "https://ornek.com/{Ad}" and ogeler(m)[2]["qr"].endswith("{Ad}")
    m, a = c.arac("belge_listeden", yol="kart.tsf", hedef="kartlar.tsf", satirlar=[{"Ad": "Işıl", "Soyad": "Öz"}, {"Ad": "Can", "Soyad": "Uzun " * 20}])
    assert "2 satırdan 2 sayfa" in m and "sığmıyor: 2" in m and ogeler(m)[0]["metin"] == "Işıl Öz"
    assert cv2.QRCodeDetector().detectAndDecode(a)[0] == "https://ornek.com/Işıl"
    (is_ / "l.csv").write_bytes("Ad;Soyad\nŞule;Ay\n".encode("cp1254"))
    assert "Şule Ay" in c.arac("belge_listeden", yol="kart.tsf", hedef="k2.tsf", liste_yolu="l.csv")[0]
    assert "{Adı}" in c.arac("belge_listeden", True, yol="kart.tsf", hedef="k3.tsf", satirlar=[{"Adı": "x"}])[0]
    assert "kart (2).tsf" in c.arac("belge_listeden", yol="kart.tsf", hedef="kart.tsf", satirlar=[{"Ad": "x"}])[0]
    c.arac("belge_listeden", True, yol="kart.tsf", hedef="k3.tsf", liste_yolu=str(dis / "gizli.csv"))
    ilk = Path(belge).read_bytes()
    for kotu in ([{"is": "sil", "oge": 0}, {"is": "sil", "oge": 0}], [{"is": "sekle_foto", "oge": 1, "yol": str(dis / "gizli.jpg")}],
                 [{"is": "degistir", "oge": 0, "metin": "x"}], [{"is": "degistir", "oge": 0, "renk": "mavimsi"}], [{"is": "uç"}], [{"is": "sil"}]):
        c.arac("belge_degistir", True, yol=belge, islemler=kotu)
    assert Path(belge).read_bytes() == ilk, "hatalı işlem belgeye dokunmaz"
    assert "Sayfa 2/2" in c.arac("belge_sayfa", yol=belge, islem="cogalt")[0]
    c.arac("belge_gor", True, yol=belge, sayfa=3)
    assert c.arac("belge_gor", yol=belge, bolge=[0, 0.25, 0.5, 1])[1].shape == (600, 500, 3)
    assert "2 sayfa" in c.arac("belge_aktar", yol=belge, hedef="belge.pdf")[0] and (is_ / "belge.pdf").read_bytes()[:4] == b"%PDF"
    c.arac("belge_aktar", yol=belge, hedef="belge.png")
    assert cv2.imdecode(np.fromfile(is_ / "belge.png", np.uint8), 1).shape == (800, 1000, 3)
    os.utime(belge, (1, 1))  # kullanıcı bu arada Tayf'ta kaydetti
    ilk = Path(belge).read_bytes()
    assert "belge (2).tsf" in c.arac("belge_degistir", yol=belge, islemler=[{"is": "sil", "oge": 0}])[0]
    assert Path(belge).read_bytes() == ilk, "kullanıcının değiştirdiği belgenin üstüne yazılmaz"
    assert "Tayf açık değil" in c.arac("pencere_bak", True)[0]
    print("tamam belge")

    c.p.stdin.close()
    assert c.p.wait(20) == 0, "istemci kapanınca sunucu da kapanır"
    assert [f.name for f in (ev / ".foto_duzenleyici").rglob("*")] == ["yazi_tipi", "a.ttf"], "kullanıcı ayarlarına dokunmaz"
    os.rmdir(is_ / "kisayol")  # kısayol silinir, gösterdiği klasör durur
    print("tamam kapanış")
