# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Kütüphanenin penceresiz işleri: tarama, çekim bilgisi önbelleği, koleksiyon, benzer bulma ve toplu adlandırma."""
import hashlib
import json
import math
import os
import re
import time
from contextlib import suppress
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

import dil
import dosya

EN_COK = 20000
AYLAR = "Ocak Şubat Mart Nisan Mayıs Haziran Temmuz Ağustos Eylül Ekim Kasım Aralık".split()
BENZER = 12  # 128 bitlik izde bu kadar bit farkı aynı kare sayılır
EKLER = ("", ".duzen.json", ".duzen.json.bozuk")  # fotoğrafla birlikte taşınan dosyalar


def duz(s):
    """Arama için: büyük küçük harf ve ı/i ayrımı kalkar."""
    return s.casefold().replace("\u0307", "").replace("ı", "i")


# ---------- tarama ve çekim bilgisi ----------

def onbellek_oku(kayit):
    """{yol: [boyut, değişme, tarih, makine, bilgi, lens]}; bozuksa boş. Lensi olmayan eski kayıt yeniden okunur."""
    try:
        d = json.loads(kayit.read_text(encoding="utf-8"))
        return {y: v for y, v in d.items() if isinstance(v, list) and len(v) == 6 and all(isinstance(s, str) for s in v[2:])}
    except (OSError, ValueError, AttributeError):
        return {}


def tara(klasorler, kayit):
    """{yol: künye}; alt klasörler dahil. Çekim bilgisi önbellekte yoksa tarih, makine, bilgi ve lens None kalır."""
    sonuc, onbellek = {}, onbellek_oku(kayit)
    for k in klasorler:
        for kok, altlar, adlar in os.walk(k):
            altlar[:] = sorted(a for a in altlar if not a.startswith((".", "$")))
            for ad in sorted(adlar, key=str.lower):
                y = Path(kok, ad)
                if y.suffix.lower() in dosya.UZANTILAR and y not in sonuc:
                    if len(sonuc) >= EN_COK:
                        return sonuc
                    try:
                        s = y.stat()
                    except OSError:
                        continue  # tarama sırasında silindi
                    v = onbellek.get(str(y))
                    tarih, makine, bilgi, lens = v[2:] if v and v[:2] == [s.st_size, s.st_mtime_ns] else (None,) * 4
                    sonuc[y] = {**dosya.kunye_oku(y), "tarih": tarih, "makine": makine, "bilgi": bilgi, "lens": lens,
                                "degisme": datetime.fromtimestamp(max(0, s.st_mtime)).isoformat(" ", "seconds")}
    return sonuc


def cekimleri_oku(yollar, kayit, dur=lambda: False, ilerle=lambda n, toplam: None):
    """Önbellekte olmayanların çekim bilgisini okur, önbelleği yazar: {yol: {tarih, makine, bilgi, lens}}. Yarıda kesilirse okunanlar kalır."""
    eski, yeni, sonuc = onbellek_oku(kayit), {}, {}
    for n, y in enumerate(yollar):
        try:
            s = y.stat()
        except OSError:
            continue
        anahtar = [s.st_size, s.st_mtime_ns]
        v = eski.get(str(y))
        if not v or v[:2] != anahtar:
            if dur():
                continue
            if n % 20 == 0:
                ilerle(n, len(yollar))
            v = anahtar + list(cekim_oku(y))
        yeni[str(y)] = v
        sonuc[y] = dict(zip(("tarih", "makine", "bilgi", "lens"), v[2:]))
    if yeni != eski:
        try:
            dosya.json_yaz(kayit, yeni)
        except OSError:
            pass  # önbellek yazılamadı: yalnız bir sonraki tarama yavaş olur
    return sonuc


def cekim_oku(yol):
    """(çekildiği an "2026-12-22 10:11:12", makine, bilgi metni, lens). Resmi çözmez; TIFF yapılı olmayan RAW dışında yalnız dosyanın başını okur."""
    ham, boy, e = b"", "", Image.Exif()
    tarih = makine = gps = lens = ""
    with suppress(Exception), open(yol, "rb") as f:  # bozuk çekim bilgisi taramayı durdurmasın
        if yol.suffix.lower() in dosya.RAW:
            e.load_from_fp(f)  # shortcut: yalnız TIFF yapılı RAW'larda tarih ve makine çıkar; CR3, RAF, ORF ve RW2 dosya tarihine düşer
        else:
            with Image.open(f) as im:
                # shortcut: PNG'nin resimden sonraki EXIF'i okunmaz, okumak bütün resmi çözmek demek
                png = im.format == "PNG"
                w, h = im.size
                if not png and im.getexif().get(274, 1) in (5, 6, 7, 8):
                    w, h = h, w
                boy = f"{w} x {h} · "
                ham = im.info.get("exif", b"") if png else dosya._exif(im)
            e.load(ham)
        makine = _temiz(f"{e.get(271, '')} {e.get(272, '')}")
        a = e.get_ifd(0x8769)
        tarih, gps = _tarih(a.get(36867)), _gps(e.get_ifd(0x8825))
        lens = _temiz(a.get(42036))
        if a and not ham:  # RAW: okunan bilgi JPEG'inki gibi verilir, yoksa rawpy 50 MB'lık dosyanın tamamını okur
            boy = f"{a[40962]} x {a[40963]} · " if a.get(40962) and a.get(40963) else ""
            k = Image.Exif()
            k[271], k[272] = _temiz(e.get(271)), _temiz(e.get(272))
            k.get_ifd(0x8769).update({t: a[t] for t in (34855, 37386, 33437, 33434, 42036, 36867) if a.get(t) is not None})
            ham = k.tobytes()
    kisa, uzun = dosya.cekim("bilgi.jpg" if ham else yol, ham)
    satirlar = uzun.split("\n")
    if makine and makine not in satirlar:
        satirlar.insert(0, makine)
    if tarih:
        satirlar = [s for s in satirlar if _tarih(s) != tarih] + [f"Çekim: {tarih[:16]}"]
    with suppress(OSError):
        b = yol.stat().st_size
        boy += f"{b / 1e6:.1f} MB".replace(".", ",") if b >= 1e6 else f"{b / 1e3:.0f} KB"
    return tarih, makine, "\n".join(filter(None, [*satirlar, kisa, boy, gps and f"Konum: {gps}"])), lens


def _temiz(v):
    return " ".join(str(v or "").replace("\0", "").split())


def _tarih(v):
    try:
        return datetime.strptime(_temiz(v)[:19], "%Y:%m:%d %H:%M:%S").isoformat(" ")
    except ValueError:
        return ""


def _gps(g):
    """GPS bölümünden "41.00823, 28.97836"; eksik ya da bozuksa boş."""
    try:
        enlem, boylam = (sum(float(v) / b for v, b in zip(g[i + 1], (1, 60, 3600))) * (-1 if g[i] in ("S", "W") else 1) for i in (1, 3))
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        return ""
    return f"{enlem:.5f}, {boylam:.5f}" if math.isfinite(enlem + boylam) else ""


# ---------- sıralama ve koleksiyon ----------

def an(k):
    """Çekildiği an; bilinmiyorsa ya da bozuksa dosyanın tarihi."""
    return k["tarih"] if re.match(r"\d{4}-(0[1-9]|1[0-2])", k["tarih"] or "") else k["degisme"]


def _ay(k):
    return f"{dil.c(AYLAR[int(an(k)[5:7]) - 1])} {an(k)[:4]}"


SIRALAR = [  # (ad, sıralama anahtarı, büyükten küçüğe mi, grup başlığı)
    ("Ada göre", lambda y, k: "", False, lambda y, k: duz(y.name)[0].upper()),
    ("Tarihe göre", lambda y, k: an(k), True, lambda y, k: _ay(k)),
    ("Yıldıza göre", lambda y, k: k["yildiz"], True, lambda y, k: "★" * k["yildiz"] or "Yıldızsız")]


def sirala(kunyeler, i):
    """[(grup başlığı, yollar)]; eşit olanlar ada göre dizilir."""
    _, anahtar, ters, grup = SIRALAR[i]
    adli = sorted(kunyeler, key=lambda y: (duz(y.name), str(y)))
    sonuc = []
    for y in sorted(adli, key=lambda y: anahtar(y, kunyeler[y]), reverse=ters):
        g = grup(y, kunyeler[y])
        if not sonuc or sonuc[-1][0] != g:
            sonuc.append((g, []))
        sonuc[-1][1].append(y)
    return sonuc


def koleksiyonlar(d):
    """Kütüphane kaydındaki akıllı koleksiyonlar; bozuk olanlar atlanır, eski kayıtta hiç yoktur."""
    sonuc, liste = {}, d.get("koleksiyonlar")
    for k in liste if isinstance(liste, list) else []:
        if (isinstance(k, dict) and all(isinstance(k.get(a), str) for a in ("ad", "ara")) and k["ad"].strip() and type(k.get("yildiz")) is int
                and 0 <= k["yildiz"] <= 5 and type(k.get("isaret", 0)) is int and 0 <= k.get("isaret", 0) <= 8 and all(isinstance(k.get(a), (str, type(None))) for a in ("klasor", "makine", "lens"))):
            sonuc[k["ad"]] = {**{a: k.get(a) for a in ("ad", "ara", "yildiz", "klasor", "makine", "lens")}, "isaret": k.get("isaret", 0)}  # eskisinde yok
    return list(sonuc.values())


# ---------- benzer ve aynı fotoğraflar ----------

def iz(rgb):
    """128 bitlik algısal iz (dHash): komşu bölgelerden hangisi daha açık. Düz renkte iz yoktur, None döner."""
    g = cv2.resize(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32), (9, 9), interpolation=cv2.INTER_AREA)
    if g.std() < 2:
        return None
    return np.packbits([g[:8, 1:] > g[:8, :8], g[1:, :8] > g[:8, :8]]).view(np.uint64)


def grupla(izler):
    """Birbirine benzeyen izlerin sıra numaraları: [[0, 4], ...]. 5000 iz saniyenin altında."""
    izler, bos, sonuc = np.asarray(izler, np.uint64).reshape(-1, 2), np.ones(len(izler), bool), []
    for i in range(len(izler)):
        if bos[i]:
            # shortcut: grup ilk fotoğrafına benzeyenlerdir; birbirine zincirleme benzeyenler ayrı grupta kalabilir
            j = i + np.flatnonzero((np.bitwise_count(izler[i:] ^ izler[i]).sum(1) <= BENZER) & bos[i:])
            bos[j] = False
            if len(j) > 1:
                sonuc.append(j.tolist())
    return sonuc


def benzerler(yollar, dur=lambda: False, ilerle=lambda n, toplam: None):
    """[(birebir aynı mı, yollar)]; aynı olanlar önce. Durdurulursa None. Hiçbir dosyaya dokunmaz."""
    boylar = {}
    for y in yollar:
        try:
            boylar.setdefault(y.stat().st_size, []).append(y)
        except OSError:
            pass
    ayni = {}  # {içerik: yollar}; boyu başka hiçbir dosyada olmayan okunmaz
    for boy, ys in boylar.items():
        for y in ys:
            if dur():
                return None
            anahtar = y
            if len(ys) > 1:
                try:
                    with open(y, "rb") as f:
                        anahtar = hashlib.file_digest(f, "sha256").digest()
                except OSError:
                    continue
            ayni.setdefault(anahtar, []).append(y)
    ayni, izli, izler = list(ayni.values()), [], []
    for n, ys in enumerate(ayni):
        if dur():
            return None
        if n % 10 == 0:
            ilerle(n, len(ayni))
        try:
            v = iz(dosya.kucuk_resim(ys[0]))  # shortcut: izler saklanmaz, her arama resimleri yeniden okur
        except Exception:  # açılamayan fotoğraf aramayı durdurmasın
            continue
        if v is not None:
            izli.append(ys)
            izler.append(v)
    gruplar = [[izli[i] for i in g] for g in grupla(izler)]
    katilan = {g[0] for ks in gruplar for g in ks}
    return ([(True, ys) for ys in ayni if len(ys) > 1 and ys[0] not in katilan]
            + [(False, [y for ys in ks for y in ys]) for ks in gruplar])


# ---------- toplu adlandırma ----------

def _anahtar(yol):
    return os.path.normcase(yol)


def _ad_denetle(govde, uzanti):
    """Windows'un kabul etmediği adda anlaşılır hata verir."""
    if not govde:
        raise ValueError("Ad boş kalıyor.")
    if re.search(r'[<>:"/\\|?*\x00-\x1f]', govde):
        raise ValueError(f'"{govde}" olmaz: adda < > : " / \\ | ? * bulunamaz.')
    if re.fullmatch(r"(CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|(COM|LPT)[0-9¹²³])", govde.split(".")[0].strip(), re.I):
        raise ValueError(f'"{govde}" adını Windows kendine ayırmış. Başka bir ad yaz.')
    if len((govde + uzanti + max(EKLER, key=len)).encode("utf-16-le")) // 2 > 250:
        raise ValueError("Ad çok uzun.")


def ad_plani(fotolar, desen):
    """[(eski, yeni)]; fotolar: [(yol, "2026-12-22 ...")]. {ad}, {tarih} ve {no} yerine konur, dolu adın sonuna (2) eklenir."""
    yanlis = [a for a in re.findall(r"\{[^{}]*\}?|\}", desen) if a not in ("{ad}", "{tarih}", "{no}")]
    if yanlis:
        raise ValueError(f"{yanlis[0]} tanınmıyor. Kullanılabilenler: {{ad}} {{tarih}} {{no}}")
    dolu = {_anahtar(f) for k in {y.parent for y, _ in fotolar} for f in k.iterdir()}
    dolu -= {_anahtar(f"{y}{ek}") for y, _ in fotolar for ek in EKLER}  # bunlar zaten yer değiştiriyor
    basamak, plan = max(3, len(str(len(fotolar)))), []
    for no, (yol, tarih) in enumerate(fotolar, 1):
        yerine = {"{ad}": yol.stem, "{tarih}": tarih[:10], "{no}": f"{no:0{basamak}}"}
        govde, n = re.sub(r"\{\w+\}", lambda m: yerine[m[0]], desen).strip(), 1
        while True:
            ad = govde if n == 1 else f"{govde} ({n})"
            _ad_denetle(ad, yol.suffix)
            hedef = [_anahtar(f"{yol.parent / (ad + yol.suffix)}{ek}") for ek in EKLER]
            if dolu.isdisjoint(hedef):  # sahipsiz bir ayar dosyası da adı dolu sayar, yoksa fotoğrafa başkasının ayarı geçerdi
                break
            n += 1
        dolu.update(hedef)
        plan.append((yol, yol.parent / (ad + yol.suffix)))
    return plan


def klasor_plani(fotolar):
    """[(eski, yeni)]; fotolar: [(yol, etiketler)]. Her fotoğraf bulunduğu klasörde ilk etiketinin adını taşıyan alt klasöre gider."""
    plan, dolu = [], {}
    for yol, etiketler in fotolar:
        ad = next(filter(None, (re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", e).strip(" .") for e in etiketler)), "")
        if not ad or _anahtar(yol.parent.name) == _anahtar(ad):  # etiketsiz ya da zaten yerinde
            continue
        _ad_denetle(ad, "")
        k = yol.parent / ad
        d = dolu.setdefault(_anahtar(k), {_anahtar(f) for f in k.iterdir()} if k.is_dir() else set())
        n = 1
        while not d.isdisjoint(hedef := [_anahtar(f"{k / (yol.stem + (f' ({n})' if n > 1 else '') + yol.suffix)}{ek}") for ek in EKLER]):
            n += 1
        d.update(hedef)
        plan.append((yol, k / (yol.stem + (f" ({n})" if n > 1 else "") + yol.suffix)))
    return plan


def sahipsizler(klasorler, yollar):
    """Fotoğrafı dışarıda taşınmış ayar dosyaları: [(eski fotoğraf yolu, yeni yeri ya da None)]. Hiçbir dosyaya dokunmaz.

    Yeni yer, kütüphanede aynı adlı ve kendi ayarı olmayan tek fotoğraftır; birden çoksa seçilmez.
    """
    adli = {}
    for y in yollar:
        if not dosya.ayar_yolu(y).exists():
            adli.setdefault(_anahtar(y.name), []).append(y)
    sonuc, son = [], EKLER[1]
    for k in klasorler:
        for kok, altlar, adlar in os.walk(k):
            altlar[:] = sorted(a for a in altlar if not a.startswith((".", "$")))
            for ad in sorted(adlar):
                y = Path(kok, ad[:-len(son)])
                if ad.endswith(son) and y.suffix.lower() in dosya.UZANTILAR and not y.exists() and all(y != e for e, _ in sonuc):
                    sonuc.append((y, adli.get(_anahtar(y.name), [])))
    sayi = {}
    for y, _ in sonuc:
        sayi[_anahtar(y.name)] = sayi.get(_anahtar(y.name), 0) + 1
    return [(y, a[0] if len(a) == 1 and sayi[_anahtar(y.name)] == 1 else None) for y, a in sonuc]


def sahiplendir(eski, yeni):
    """Sahipsiz ayar dosyasını taşınmış fotoğrafın yanına götürür; orada ayar varsa dokunmaz."""
    _yerini_degistir(dosya.ayar_yolu(eski), dosya.ayar_yolu(yeni))


def _yerini_degistir(k, h):
    if h.exists() and _anahtar(h) != _anahtar(k):
        raise FileExistsError(f"{h.name} zaten var")
    for kalan in range(9, -1, -1):
        try:
            os.rename(k, h)  # os.replace değil: dolu adın üstüne yazmaz
            return
        except PermissionError:  # küçük resim okunuyor ya da virüs tarayıcı bakıyor olabilir
            if not kalan:
                raise
            time.sleep(0.1)


def _tasi(eski, yeni):
    """Fotoğrafı ayar dosyasıyla birlikte taşır; biri taşınamazsa ikisi de eski yerinde kalır."""
    olan = []
    try:
        for ek in EKLER:
            k, h = Path(f"{eski}{ek}"), Path(f"{yeni}{ek}")
            if not ek or k.exists():
                _yerini_degistir(k, h)
                olan.append((k, h))
    except OSError:
        for k, h in reversed(olan):
            try:
                _yerini_degistir(h, k)
            except OSError as hata:
                raise OSError(f"{h.name} eski adına ({k.name}) döndürülemedi, elle düzeltmen gerekiyor: {hata}") from hata
        raise


def adlandir(plan):
    """({eski: yeni}, hata). Bir adım başarısız olursa yapılanların hepsi geri alınır; geri alınamayan sözlükte kalır.

    shortcut: elektrik kesilirse geri alma çalışmaz; dosyalar silinmez ama bir kısmı yeni adında kalır."""
    kalan, yapilan = {_anahtar(e): (e, y) for e, y in plan if str(e) != str(y)}, []
    hata = ""

    def tasi(e, y):
        y.parent.mkdir(exist_ok=True)  # etikete göre klasörleme
        _tasi(e, y)
        if e.parent.parent == y.parent:
            with suppress(OSError):
                e.parent.rmdir()  # geri alınca boşalan klasör; içinde dosya varsa silinmez
        yapilan.append((e, y))
    try:
        while kalan:
            # a -> b, b -> c zincirinde önce sondaki taşınır ki yer açılsın
            zincir, k = [], next(iter(kalan))
            while k in kalan:
                zincir.append(kalan.pop(k))
                k = _anahtar(zincir[-1][1])
            if len(zincir) > 1 and k == _anahtar(zincir[0][0]):  # a <-> b: biri geçici ada çekilir
                son, hedef = zincir.pop()
                gecici = dosya.bos_ad(son.with_name(f"tayf-gecici{son.suffix}"))
                tasi(son, gecici)
                zincir.insert(0, (gecici, hedef))
            for e, y in reversed(zincir):
                tasi(e, y)
    except OSError as h:
        hata = str(h)
        for e, y in reversed(yapilan.copy()):
            try:
                tasi(y, e)
            except OSError as h2:
                hata += f"\n{y.name} eski adına döndürülemedi: {h2}"
    asil = {}  # {şimdiki yer: ilk yer}
    for e, y in yapilan:
        asil[y] = asil.pop(e, e)
    return {e: y for y, e in asil.items() if str(e) != str(y)}, hata
