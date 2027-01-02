# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Değişen modülün testlerini seçer ve yan yana çalışacak gruplara böler. Bağları koddaki import satırlarından okur.

Çalıştır: python testler/sec.py canli   (o daldan beri değişenler)
          python testler/sec.py hepsi
"""
import ast
import json
import os
import subprocess
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent

# Süreleri birbirine yakın gruplar; her biri ayrı bilgisayarda çalışır. Listede olmayan yeni test kendi grubunu alır.
GRUPLAR = [
    ["test_katman.py 1/2"],
    ["test_katman.py 2/2"],
    ["test_zeka.py"],
    ["test_uygulama.py"],
    ["test_islem.py", "test_coklu.py"],
    ["test_yapay.py", "test_canli.py"],
    ["test_arsiv.py", "test_sayfa.py", "test_duzen.py", "test_sistem.py", "test_onizle.py", "test_menu.py", "test_komutara.py", "test_gecis.py", "test_yazdir.py", "test_dil.py", "test_mobil.py"],
]

# Ana pencere (uygulama.py) bütün modülleri açar. Bu yüzden bağlar onun üstünden başka modüllere geçmez;
# yoksa bir modül değişince hepsinin testi çalışırdı. Ana pencere aynı zamanda Ayzıt'tır: test_uygulama.py
# onun kullandıklarını da dener, şu ayrı modüller dışında. Buraya yazılmayan modülde fazladan test çalışır, eksik değil.
MODULLER = {"simgehalka", "guncelle", "guncellepencere", "ders", "ayzitders", "katman", "klasor", "etiket", "kaplama", "karisim", "isikfirca", "gecisarac", "suzgec", "sinir", "miknatis", "sac", "klonpers", "bukme", "psdoku", "mockup", "mockuppencere", "cizim", "egri", "desen", "desenpencere", "agrenk", "agkart", "cizimpanel", "ulgenpanel", "yuzey", "eps", "vektorle", "vektorlepencere", "svgal", "sayfa", "akis", "matbaa", "barkod", "cizelge", "slayt", "sablon", "yapay", "canli", "muzik", "beste", "besteci", "otomasyon", "midigiris", "muzikoto", "muzikses", "klip", "kayitli", "gercek", "muzikkit", "muzikefekt", "olcum", "muzikolcum", "derin", "muzikderin", "vst", "muzikeklenti", "modul", "muzikmodul", "oneri", "muzikyardim", "sahne", "muziksahne", "muziktab", "tabnota", "yapaymuzik", "makam", "muzikmakam", "motor", "ses", "seshizmet", "pdf", "belge_pdf", "pdfparola", "tarama", "taramapencere",
            "piksel", "pikselciz", "pikselkare", "pikseltablo", "pikselyazi", "pikselfoto", "pikselarac", "pikseldonus", "pikselkaro", "pikselfilm", "pikselcesit", "pikselhazir",
            "tasarim", "tasarimsablon", "tasarimciz", "tasarimal", "tasarimmarka", "tasarimparca", "tasarimhareket", "tasarimmockup", "tasarimyapay", "hareket",
            "tahta", "tahtaciz", "tahtasekil", "tahtakatman", "tahtasvg", "tahtasunum", "tahtatani", "tahtaharita", "yapaytahta", "yuzen",
            "video", "videomf", "videociz", "videocizgi", "videoyazi", "videoefekt", "videomaske", "videoses", "videosabit", "videohafif", "videogrup", "videokamera", "videodosya", "videosahne", "videodizi", "videomuzik", "videoakis", "videoesit", "videokaynak", "videopencere", "anahtar",
            "cevir", "cevirpencere", "cevirresim", "belgeoku", "belgeyaz"}
# Ana pencereyi yalnız kendi modülünü açmak için kullanan uzun testler; uygulama.py değişince çalışmaz.
KENDI_PENCERESI = {"test_katman", "test_sayfa", "test_duzen", "test_video", "test_cevir"}


def belge(yol):
    """Hiçbir testin okumadığı dosyalar."""
    return yol.startswith("docs/") or yol.endswith(".md") or yol in ("LICENSE", ".gitignore", "install.ps1", "baslat.bat", "exe_yap.py")


def duzen(yol):
    """Test düzeninin kendisi: uygulamayı değiştirmez, düzen çalışıyor mu diye tek kısa test yeter."""
    return yol.startswith(".github/") or yol == "testler/sec.py"


def baglar():
    """Her test dosyasının denediği kod dosyaları: kendi modülü ve onun kullandığı ortak dosyalar."""
    dosyalar = {f.stem: f for k in ("tayf", "testler") for f in (KOK / k).glob("*.py")}
    dogrudan = {}
    for ad, f in dosyalar.items():
        s = dogrudan[ad] = set()
        for n in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if isinstance(n, ast.Import):
                s.update(a.name for a in n.names)
            elif isinstance(n, ast.ImportFrom) and n.module:
                s.add(n.module)
            elif isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value.endswith(".py"):
                s.add(n.value[:-3])  # ayrı işlem olarak başlatılan program: KOK / "uygulama.py"
        # başka bir testten yalnız yardımcı işlev alınır, o testin modülü denenmez
        s.intersection_update(a for a in dosyalar if not a.startswith("test_"))
    ana = dogrudan["uygulama"]
    sonuc = {}
    for ad in dosyalar:
        if ad.startswith("test_"):
            dogrudan["uygulama"] = ana - MODULLER if ad == "test_uygulama" else set()
            ilk = dogrudan[ad] - ({"uygulama"} if ad in KENDI_PENCERESI else set())
            gorulen, sira = {ad} | ilk, list(ilk)
            while sira:
                yeni = dogrudan[sira.pop()] - gorulen
                gorulen |= yeni
                sira += yeni
            sonuc[f"{ad}.py"] = {dosyalar[a].relative_to(KOK).as_posix() for a in gorulen}
    return sonuc


def sec(degisen):
    """degisen None ise ya da içinde hangi teste bağlı olduğu bilinmeyen bir dosya varsa hepsi."""
    bag = baglar()
    if degisen is None:
        return set(bag)
    secilen = set()
    for yol in degisen:
        if yol.startswith("tayf/kayitlar/"):  # yalnız gercek.py okur
            yol = "tayf/gercek.py"
        if yol.startswith("tayf/mockuplar/"):  # yalnız mockup.py okur
            yol = "tayf/mockup.py"
        if yol.startswith("tayf/ders_foto/"):  # yalnız ders.py okur
            yol = "tayf/ders.py"
        if yol.startswith("tayf/dil/"):  # sözlük
            secilen |= {"test_dil.py", "test_mobil.py"}  # telefondaki İngilizce de buradan gelir
            continue
        if yol.startswith("android/"):
            secilen.add("test_mobil.py")
            continue
        if belge(yol):
            continue
        if duzen(yol):
            secilen.add("test_islem.py")
            continue
        bagli = {t for t, d in bag.items() if yol in d}
        if yol.removeprefix("tayf/").removesuffix(".py") in json.loads((KOK / "android" / "karsilik.json").read_text(encoding="utf-8")):
            bagli.add("test_mobil.py")  # yeni özelliğin telefonda karşılığı var mı
        if not bagli:
            return set(bag)
        secilen |= bagli
        if yol.startswith("tayf/") and yol.endswith(".py"):  # yeni yazının İngilizcesi de var mı
            secilen.add("test_dil.py")
    return secilen


def android(degisen):
    """Telefon uygulaması derlensin mi: kendisi, masaüstünden aldığı bilgi ya da karşılaştırıldığı hesap değiştiyse."""
    return degisen is None or any(y.startswith(("android/", ".github/")) or y in ("tayf/islem.py", "tayf/tahta.py", "tayf/tahtatani.py", "tayf/tahtasekil.py", "tayf/arkaplan.py", "tayf/tasarim.py", "tayf/tasarimsablon.py", "tayf/model/kisi.onnx", "tayf/model/manzara.onnx", "testler/mobil_yap.py", "testler/mobil_umay.py") for y in degisen)


def grupla(secilen):
    bilinen = {t.split()[0] for g in GRUPLAR for t in g}
    gruplar = [[t for t in g if t.split()[0] in secilen] for g in GRUPLAR] + [[t] for t in sorted(secilen - bilinen)]
    return [{"ad": ", ".join(t.removeprefix("test_").replace(".py", "") for t in g), "testler": "\n".join(g)} for g in gruplar if g]


def degisenler(taban):
    """Tabandan beri değişen dosyalar; bulunamazsa None."""
    r = subprocess.run(["git", "-c", "core.quotepath=off", "diff", "--name-only", "--no-renames", taban, "--"],
                       cwd=KOK, capture_output=True, encoding="utf-8")
    return r.stdout.splitlines() if r.returncode == 0 else None


if __name__ == "__main__":
    taban = sys.argv[1] if len(sys.argv) > 1 else "hepsi"
    degisen = None if taban == "hepsi" else degisenler(taban)
    gruplar = grupla(sec(degisen))
    print("Değişen:", "bilinmiyor, hepsi çalışacak" if degisen is None else ", ".join(degisen) or "yok")
    for g in gruplar:
        print("  ", g["ad"])
    if not gruplar:
        print("Çalışacak test yok.")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write(f"gruplar={json.dumps(gruplar)}\nandroid={json.dumps(android(degisen))}\n")
