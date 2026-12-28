# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Fotoğraf açma, ayar dosyası ve dışa aktarma. Kaynak fotoğrafa hiçbir zaman yazılmaz."""
import hashlib
import io
import json
import os
import struct
import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageCms, ImageColor, ImageDraw, ImageFilter, ImageFont, ImageOps

import islem

RAW = {".cr2", ".cr3", ".crw", ".nef", ".nrw", ".arw", ".dng", ".raf", ".rw2", ".orf", ".pef", ".srw"}
UZANTILAR = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp", ".bmp"} | RAW
SRGB = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB"))
SRGB_XYZ = np.array([[0.4124564, 0.3575761, 0.1804375], [0.2126729, 0.7151522, 0.0721750], [0.0193339, 0.1191920, 0.9503041]])


def ac(yol):
    """(RGB uint8/uint16 dizi, EXIF baytları) döndürür."""
    yol = Path(yol)
    if yol.suffix.lower() in RAW:
        import rawpy
        with open(yol, "rb") as f, rawpy.imread(f) as r:
            return r.postprocess(use_camera_wb=True, output_bps=16), b""
    if yol.suffix.lower() in (".tif", ".tiff", ".png"):
        # Pillow 16 bit RGB'yi 8 bite indirir: pikselleri OpenCV, geri kalan bilgiyi Pillow okur.
        im = cv2.imdecode(np.fromfile(yol, np.uint8), cv2.IMREAD_COLOR | cv2.IMREAD_ANYDEPTH)
        if im is not None and im.dtype == np.uint16:
            return _on_alti_bit(yol, cv2.cvtColor(im, cv2.COLOR_BGR2RGB))
    with Image.open(yol) as im:
        im = ImageOps.exif_transpose(im)
        exif, icc = _exif(im), im.info.get("icc_profile")
        if im.mode in ("RGBA", "LA", "P", "PA"):
            im = im.convert("RGBA")
            im = Image.alpha_composite(Image.new("RGBA", im.size, "white"), im).convert("RGB")
        if icc and im.mode in ("RGB", "CMYK", "L"):
            try:
                im = ImageCms.profileToProfile(im, ImageCms.ImageCmsProfile(io.BytesIO(icc)), SRGB, outputMode="RGB")
            except ImageCms.PyCMSError:
                pass  # bozuk profil: sRGB say
        return np.array(im.convert("RGB")), exif


def isik_matrisi(yol, ad):
    """RAW'ı islem.CEKIM_ISIGI'ndaki ışığa göre açılmış gibi yapan 3x3 matris; dosyada kamera rengi yoksa None."""
    import rawpy
    with open(yol, "rb") as f, rawpy.imread(f) as r:
        kamera, d65 = (np.array(v[:3], float) for v in (r.camera_whitebalance, r.daylight_whitebalance))
        P = np.array(r.color_matrix, float)[:3, :3]  # kameradan sRGB'ye
    if min(*kamera, *d65) <= 0 or abs(np.linalg.det(P)) < 1e-3:
        return None
    T = islem.CEKIM_ISIGI[ad][1]
    if T >= 4000:  # gün ışığı eğrisi (CIE D), altında akkor ışık (Planck)
        x = -4.6070e9 / T ** 3 + 2.9678e6 / T ** 2 + 99.11 / T + 0.244063
        y = -3 * x * x + 2.87 * x - 0.275
    else:
        x = -0.2661239e9 / T ** 3 - 0.2343589e6 / T ** 2 + 877.6956 / T + 0.179910
        y = -0.9549476 * x ** 3 - 1.37418593 * x * x + 2.09137015 * x - 0.16748867
    beyaz = np.linalg.solve(SRGB_XYZ, [x / y, 1, (1 - x - y) / y])
    kazanc = d65 / (np.linalg.inv(P) @ beyaz) / kamera  # d65: LibRaw'ın D65 için çarpanları
    return (P @ np.diag(kazanc / kazanc[1]) @ np.linalg.inv(P)).round(5).tolist()


def _exif(im):
    """Çekim bilgisi. Yön uygulanmıştır; TIFF'in piksel düzeni etiketleri başka dosyaya taşınmaz."""
    e = im.getexif()
    for t in (254, 256, 257, 258, 259, 262, 273, 274, 277, 278, 279, 284, 317, 320, 322, 323, 324, 325, 338, 339, 34675):
        e.pop(t, None)
    return e.tobytes() if len(e) else b""


def bilgi_yaz(exif, ne="hepsi", yazar="", telif=""):
    """Kaydedilecek dosyanın çekim bilgisi. ne: "hepsi", "konumsuz" ya da "yok"; yazar ve telif verilirse her durumda eklenir."""
    e = Image.Exif()
    if exif and ne != "yok":
        e.load(exif)
        if ne == "konumsuz":
            e.pop(0x8825, None)
    for t, v in ((315, yazar), (33432, telif)):  # UTF-8 baytı: Pillow yazıyı ASCII'ye çevirip Türkçe harfi "?" yapardı
        if v.strip():
            e[t] = v.strip().encode()
    if yazar.strip():
        e[40093] = yazar.strip().encode("utf-16-le") + b"\0\0"  # Windows'un Özellikler penceresi bunu okur
    return e.tobytes() if len(e) else b""


TIFF_BILGI = {270, 271, 272, 305, 306, 315, 316, 18246, 33432, 34665, 34853, *range(40091, 40096)}  # ötekiler pikselin dizilişini anlatır
_TUR_BOY = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 6: 1, 7: 1, 8: 2, 9: 4, 10: 8, 11: 4, 12: 8}


def _ifd_oku(b, yon, yer):
    """TIFF dizinindeki girdiler: {etiket: (tür, sayı, küçük uçlu bayt)}. Bozuk girdi atlanır."""
    n, sonuc = struct.unpack_from(yon + "H", b, yer)[0], {}
    for i in range(n):
        y = yer + 2 + 12 * i
        t, tur, sayi = struct.unpack_from(yon + "HHI", b, y)
        boy = _TUR_BOY.get(tur, 0) * sayi
        if boy > 4:
            y = struct.unpack_from(yon + "I", b, y + 8)[0] - 8
        veri = b[y + 8:y + 8 + boy]
        if not boy or len(veri) < boy:
            continue
        birim = {5: 4, 10: 4}.get(tur, _TUR_BOY[tur])  # kesirli sayı iki ayrı tam sayıdır
        if yon == ">" and birim > 1:
            veri = np.frombuffer(veri, f">u{birim}").astype(f"<u{birim}").tobytes()
        sonuc[t] = tur, sayi, veri
    return sonuc


def tiff_bilgi(veri, exif=b""):
    """OpenCV'nin yazdığı TIFF'e sRGB profilini ve çekim bilgisini ekler: pikseller yerinde kalır, yeni dizin sona yazılır.
    Pillow 16 bit renkli TIFF yazamadığı için elle."""
    veri = bytearray(veri)
    if veri[:4] != b"II*\0":
        return veri
    ana = _ifd_oku(veri, "<", struct.unpack_from("<I", veri, 4)[0])
    ana[34675] = 7, len(SRGB.tobytes()), SRGB.tobytes()

    def ekle(b):
        if len(veri) % 2:
            veri.append(0)
        yer = len(veri)
        veri.extend(b)
        return yer

    def dizin(girdi):
        satir = [struct.pack("<HHI", t, tur, sayi) + (b.ljust(4, b"\0") if len(b) <= 4 else struct.pack("<I", ekle(b)))
                 for t, (tur, sayi, b) in sorted(girdi.items())]
        return ekle(struct.pack("<H", len(satir)) + b"".join(satir) + bytes(4))

    e = exif.removeprefix(b"Exif\0\0")
    if e[:2] in (b"II", b"MM"):
        yon = "<" if e[:2] == b"II" else ">"
        try:
            gelen = {t: v for t, v in _ifd_oku(e, yon, struct.unpack_from(yon + "I", e, 4)[0]).items() if t in TIFF_BILGI}
            alt = {t: _ifd_oku(e, yon, struct.unpack("<I", gelen.pop(t)[2])[0]) for t in (34665, 34853) if t in gelen}
        except struct.error:  # bozuk çekim bilgisi resmin kaydedilmesini engellemesin
            gelen, alt = {}, {}
        ana.update(gelen)
        for t, g in alt.items():
            g.pop(40965, None)  # birlikte çalışma dizini: yeri değişti, işe yarar bilgi taşımaz
            if g:
                ana[t] = 4, 1, struct.pack("<I", dizin(g))
    yer = dizin(ana)
    if len(veri) < 2 ** 32:
        struct.pack_into("<I", veri, 4, yer)
    return veri


def _on_alti_bit(yol, a):
    """OpenCV'nin atladıkları: saydam yer beyaz olur, renk profili sRGB'ye çevrilir, çekim bilgisi okunur."""
    try:
        with Image.open(yol) as im:
            icc, alfa = im.info.get("icc_profile"), None
            if im.mode in ("RGBA", "LA"):
                alfa = np.array(ImageOps.exif_transpose(im).getchannel("A"), np.float32)[..., None] / 255
            exif = _exif(im)
    except OSError:
        return a, b""  # Pillow bu türü tanımıyor; pikseller yine de sağlam
    if icc and icc != SRGB.tobytes():
        a = _srgbye(a, icc)
    if alfa is not None and alfa.shape[:2] == a.shape[:2]:
        a = (a * alfa + 65535 * (1 - alfa) + 0.5).astype(np.uint16)
    return a, exif


def _srgbye(a, icc):
    """16 bit RGB'yi matrisli ICC profilinden (Adobe RGB, ProPhoto, P3...) sRGB'ye çevirir; Pillow yalnız 8 bit çevirir."""
    def etiketler(b):
        n = struct.unpack(">I", b[128:132])[0]
        return {ad: b[y:y + boy] for ad, y, boy in struct.iter_unpack(">4sII", b[132:132 + 12 * n])}

    def matris(e):
        return np.array([struct.unpack(">3i", e[k][8:20]) for k in (b"rXYZ", b"gXYZ", b"bXYZ")]).T / 65536

    def egri(e):
        x = np.linspace(0, 1, 65536)
        if e[:4] == b"curv":
            n = struct.unpack(">I", e[8:12])[0]
            v = np.frombuffer(e[12:12 + 2 * n], ">u2")
            return x if n == 0 else x ** (v[0] / 256) if n == 1 else np.interp(x, np.linspace(0, 1, n), v / 65535)
        tur = struct.unpack(">H", e[8:10])[0]
        g, a, b, c, d, ek, f = (list(np.frombuffer(e[12:12 + 4 * (1, 3, 4, 5, 7)[tur]], ">i4") / 65536) + [0] * 6)[:7]
        if tur == 0:
            return x ** g
        if tur < 3:  # 1: aşağısı 0, 2: aşağısı c
            ek, f, c, d = c, c, 0, -b / a
        return np.where(x >= d, np.maximum(a * x + b, 0) ** g + ek, c * x + f)

    try:
        e, s = etiketler(icc), etiketler(SRGB.tobytes())
        M = (np.linalg.inv(matris(s)) @ matris(e)).astype(np.float32)
        ac_ = [egri(e[k]).astype(np.float32) for k in (b"rTRC", b"gTRC", b"bTRC")]
    except (KeyError, IndexError, ValueError, struct.error, np.linalg.LinAlgError):
        return a  # matrissiz ya da bozuk profil: sRGB say
    x = np.linspace(0, 1, 65536)
    kapa = np.where(x <= 0.0031308, 12.92 * x, 1.055 * x ** (1 / 2.4) - 0.055)
    sonuc = np.empty_like(a)
    for y in range(0, len(a), 256):
        d = np.stack([ac_[i][a[y:y + 256, :, i]] for i in range(3)], -1) @ M.T
        sonuc[y:y + 256] = np.interp(d, x, kapa) * 65535 + 0.5
    return sonuc


def kucuk_resim(yol, boy=160):
    if Path(yol).suffix.lower() in RAW:
        import rawpy
        with open(yol, "rb") as f, rawpy.imread(f) as r:
            try:
                t = r.extract_thumb()
            except (rawpy.LibRawNoThumbnailError, rawpy.LibRawUnsupportedThumbnailError):  # telefonların DNG'sinde gömülü resim olmayabilir
                return islem.kucult(r.postprocess(use_camera_wb=True, half_size=True), boy)
        if t.format != rawpy.ThumbFormat.JPEG:
            return islem.kucult(np.array(t.data), boy)
        yol = io.BytesIO(t.data)
    with Image.open(yol) as im:
        im.draft("RGB", (boy * 2, boy * 2))
        im = ImageOps.exif_transpose(im)
        im.thumbnail((boy, boy))
        return np.array(im.convert("RGB"))


def cekim(yol, exif):
    """(kısa, uzun) çekim bilgisi: "ISO 100 · 50 mm · f/2.8 · 1/200 sn" ve makine, lens, tarih. Yoksa boş."""
    try:
        if Path(yol).suffix.lower() in RAW:
            import rawpy
            with open(yol, "rb") as f, rawpy.imread(f) as r:
                o, l = r.other, r.lens
                iso, odak, f_, sure = o.iso_speed, o.focal_length, o.aperture, o.shutter_speed
                uzun = [getattr(l, "model", "")]
        else:
            e = Image.Exif()
            e.load(exif)
            a = e.get_ifd(0x8769)
            iso, odak, f_, sure = (a.get(t) for t in (34855, 37386, 33437, 33434))
            uzun = [f"{e.get(271, '')} {e.get(272, '')}", a.get(42036), a.get(36867)]
        iso = iso[0] if isinstance(iso, tuple) else iso
        iso, odak, f_, sure = (float(v or 0) for v in (iso, odak, f_, sure))
        kisa = [f"ISO {iso:.0f}" if iso > 0 else "", f"{odak:g} mm" if odak > 0 else "", f"f/{f_:.2g}" if f_ > 0 else "",
                "" if not sure > 0 else f"1/{1 / sure:.0f} sn" if sure < 0.3 else f"{sure:.3g} sn"]
        temiz = [" ".join(str(v or "").replace("\0", "").split()) for v in uzun]
        return " · ".join(filter(None, kisa)), "\n".join(filter(None, temiz))
    except Exception:  # bozuk çekim bilgisi fotoğrafın açılmasını engellemesin
        return "", ""


def ayar_yolu(yol):
    return Path(f"{yol}.duzen.json")


def bayt_yaz(yol, veri):
    """Yarım dosya bırakmadan yazar."""
    gecici = Path(f"{yol}.tmp")
    gecici.write_bytes(veri)
    for kalan in range(9, -1, -1):
        try:
            os.replace(gecici, yol)
            return
        except PermissionError:  # Windows: dosya o an okunuyor olabilir (kütüphane taraması, virüs tarayıcı)
            if not kalan:
                raise
            time.sleep(0.1)


def pdf_yaz(yol, sayfalar, dpi):
    """uint8 RGB sayfalardan PDF; sayfalar sırayla okunur."""
    sayfalar, tampon = map(Image.fromarray, sayfalar), io.BytesIO()
    next(sayfalar).save(tampon, "PDF", save_all=True, append_images=sayfalar, resolution=dpi, quality=90)
    bayt_yaz(yol, tampon.getbuffer())


def json_yaz(yol, veri):
    bayt_yaz(yol, json.dumps(veri, ensure_ascii=False).encode("utf-8"))


def kaynak_mi(kaynak_yol, hedef):
    """Hedef orijinal fotoğrafsa hata verir."""
    if kaynak_yol and Path(hedef).exists() and os.path.samefile(kaynak_yol, hedef):
        raise ValueError("Orijinal fotoğrafın üstüne yazılamaz. Başka bir ad seç.")


def ayar_oku(yol):
    """(ayar, uyarı) döndürür. Bozuk dosya silinmez, yedeğe alınır."""
    a = ayar_yolu(yol)
    if not a.exists():
        return islem.varsayilan(), ""
    try:
        return islem.temizle(json.loads(a.read_text(encoding="utf-8"))), ""
    except ValueError:
        yedek = Path(f"{a}.bozuk")
        os.replace(a, yedek)
        return islem.varsayilan(), f"Ayar dosyası bozuktu, {yedek.name} olarak yedeklendi."


def ozet_oku(yol):
    """Kütüphane için (yıldız, etiketler): yalnız okur, bozuk dosyaya dokunmaz."""
    k = kunye_oku(yol)
    return k["yildiz"], k["etiket"]


def kunye_oku(yol):
    """Yıldız, bayrak, renk, etiketler, başlık ve not; ozet_oku gibi yalnız okur."""
    try:
        d = json.loads(ayar_yolu(yol).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    d = d if isinstance(d, dict) else {}
    return {**islem.isaretler(d), "etiket": islem.etiketler(d),
            "baslik": islem.yazi(d, "baslik"), "not": islem.yazi(d, "not")}


# ---------- çerçeve ve filigran ----------

CERCEVELER = [("Yok", "yok"), ("Kenarlık", "kenar"), ("Kare (kırpmadan)", "1:1"), ("4:5 dikey (kırpmadan)", "4:5"),
              ("9:16 hikâye (kırpmadan)", "9:16")]
YERLER = [("Sağ alt", "sag alt"), ("Sol alt", "sol alt"), ("Sağ üst", "sag ust"), ("Sol üst", "sol ust"), ("Orta", "orta")]
SUS = {"cerceve": "yok", "kenar": 5, "renk": "#ffffff", "filigran": "yok", "yazi": "", "logo": "", "yer": "sag alt", "boy": 20, "saydam": 70}


def sus_temizle(d):
    """Kayıtlı süs ayarını bilinen anahtar ve türlere indirger."""
    c = {k: d[k] if isinstance(d, dict) and type(d.get(k)) is type(v) else v for k, v in SUS.items()}
    for k, secenek in (("cerceve", [x for _, x in CERCEVELER]), ("filigran", ("yok", "yazi", "logo")), ("yer", [x for _, x in YERLER])):
        if c[k] not in secenek:
            c[k] = SUS[k]
    for k, az, cok in (("kenar", 0, 40), ("boy", 5, 100), ("saydam", 10, 100)):
        c[k] = min(max(c[k], az), cok)
    try:
        ImageColor.getrgb(c["renk"])
    except ValueError:
        c["renk"] = SUS["renk"]
    return c


def _cerceve_boyut(w, h, s):
    if s["cerceve"] == "yok":
        return w, h
    pay = 2 * round(max(w, h) * s["kenar"] / 100)
    W, H = w + pay, h + pay
    if ":" in s["cerceve"]:
        a, b = map(int, s["cerceve"].split(":"))
        W, H = max(W, round(H * a / b)), max(H, round(W * b / a))
    return W, H


def susle(c, s):
    """Fotoğrafa filigran basar, sonra çevresine çerçeve ekler. c değişmez; saydam (RGBA) olabilir, o zaman çerçeve verilmez."""
    c = _filigran(c, s)
    h, w = c.shape[:2]
    W, H = _cerceve_boyut(w, h, s)
    if (W, H) == (w, h):
        return c
    sayfa = np.full((H, W, 3), np.array(ImageColor.getrgb(s["renk"])[:3]) * (np.iinfo(c.dtype).max // 255), c.dtype)
    y, x = (H - h) // 2, (W - w) // 2
    sayfa[y:y + h, x:x + w] = c
    return sayfa


def _filigran(c, s):
    if s["filigran"] == "yok" or (s["filigran"] == "yazi" and not s["yazi"].strip()):
        return c
    h, w = c.shape[:2]
    kisa = min(h, w)
    if s["filigran"] == "yazi":
        px = max(6, round(kisa * s["boy"] / 100 * 0.3))
        try:
            f = ImageFont.truetype("segoeuib.ttf", px)
        except OSError:
            f = ImageFont.load_default(px)
        x0, y0, x1, y1 = f.getbbox(s["yazi"])
        pay = px // 3 + 1
        harf = Image.new("L", (round(x1 - x0) + 2 * pay, round(y1 - y0) + 2 * pay))
        ImageDraw.Draw(harf).text((pay - x0, pay - y0), s["yazi"], 255, f)
        golge = harf.filter(ImageFilter.GaussianBlur(px / 12))  # beyaz yazı açık zeminde de okunsun
        golge = Image.fromarray(np.minimum(np.array(golge, np.uint16) * 2, 170).astype(np.uint8))
        r = Image.new("RGBA", harf.size, "black")
        r.putalpha(golge)
        beyaz = Image.new("RGBA", harf.size, "white")
        beyaz.putalpha(harf)
        r = Image.alpha_composite(r, beyaz)
    else:
        with Image.open(s["logo"]) as im:
            r = ImageOps.exif_transpose(im).convert("RGBA")
        k = kisa * s["boy"] / 100 / r.width
        r = r.resize((max(1, round(r.width * k)), max(1, round(r.height * k))), Image.LANCZOS)
    r.thumbnail((max(1, round(w * 0.94)), max(1, round(h * 0.94))), Image.LANCZOS)
    a = np.array(r, np.float32)
    bosluk = round(kisa * 0.03)
    y = (h - r.height) // 2 if s["yer"] == "orta" else h - r.height - bosluk if "alt" in s["yer"] else bosluk
    x = (w - r.width) // 2 if s["yer"] == "orta" else w - r.width - bosluk if "sag" in s["yer"] else bosluk
    y, x = max(0, y), max(0, x)
    alfa = a[..., 3:] / 255 * (s["saydam"] / 100)
    c = c.copy()
    yer = c[y:y + r.height, x:x + r.width]
    if c.shape[2] == 4:  # saydam zemin: filigran boş yerde de görünür
        alt = yer[..., 3:] / np.float32(255) * (1 - alfa)
        dolu = alt + alfa
        yer[..., :3] = (yer[..., :3] * alt + a[..., :3] * alfa) / np.maximum(dolu, 1e-6) + 0.5
        yer[..., 3:] = dolu * 255 + 0.5
        return c
    yer[:] = yer * (1 - alfa) + a[..., :3] * (np.iinfo(c.dtype).max / 255) * alfa + 0.5
    return c


def _sikistir(c, tur, kalite, en_cok, **ek):
    """JPEG ya da WebP. en_cok bayta sığan en yüksek kalite; en düşük kalite de sığmazsa resmi küçültür."""
    if tur == "WEBP" and max(c.shape) > 16383:
        raise ValueError("WebP'nin bir kenarı en çok 16383 piksel olabilir. Uzun kenarı küçült ya da başka bir biçim seç.")

    def yaz(k):
        t = io.BytesIO()
        r.save(t, tur, quality=k, icc_profile=SRGB.tobytes(), **({"subsampling": 0 if k >= 90 else 2} if tur == "JPEG" else {}), **ek)
        return t.getbuffer()
    while True:
        r = Image.fromarray(c)
        son = yaz(kalite)
        if not en_cok or len(son) <= en_cok:
            return son
        az, cok, son = 40, kalite - 1, None
        while az <= cok:
            k = (az + cok) // 2
            v = yaz(k)
            if len(v) <= en_cok:
                son, az = v, k + 1
            else:
                cok = k - 1
        if son is not None:
            return son
        if max(c.shape) < 200:
            raise ValueError("Bu kadar küçük bir dosyaya sığmıyor. Sınırı biraz yükselt.")
        c = islem.kucult(c, round(max(c.shape) * 0.8))


def bos_ad(yol, alinmis=()):
    """Var olan bir dosyayla çakışmayan yol: gerekirse sonuna (1), (2)... ekler."""
    hedef, n = yol, 1
    while hedef.exists() or str(hedef).lower() in alinmis:
        hedef, n = yol.with_name(f"{yol.stem} ({n}){yol.suffix}"), n + 1
    return hedef


KESKIN = {"ekran": (0.6, 0.7), "baski": (1.2, 1.1)}  # yarıçap (piksel), güç; mürekkep kâğıtta yayıldığı için baskıda ikisi de büyük


def keskinlestir(c, tur):
    """Küçültmenin yumuşattığı kenarları son boyutta toparlar. Yalnız parlaklığa bakar; çok küçük farklar (gren) büyümez."""
    r, guc = KESKIN[tur]
    cok, sonuc = np.iinfo(c.dtype).max, np.empty_like(c)
    for y in range(0, len(c), 512):
        ust = max(0, y - 8)
        f = c[ust:y + 520].astype(np.float32) / cok
        Y = cv2.cvtColor(f, cv2.COLOR_RGB2GRAY)
        k = Y - cv2.GaussianBlur(Y, (0, 0), r)
        a = np.abs(k)
        f += (guc * k * a / (a + 0.01))[..., None]
        sonuc[y:y + 512] = (np.clip(f, 0, 1) * cok + 0.5)[y - ust:y - ust + 512]
    return sonuc


def disa_aktar(kaynak_yol, hedef, im, p, kalite=92, uzun=0, exif=b"", sus=None, en_cok=0, keskin=""):
    """uzun: çerçeve dahil uzun kenar. en_cok: JPEG ve WebP için bayt sınırı (0: yok). keskin: KESKIN anahtarı ya da boş."""
    hedef = Path(hedef)
    kaynak_mi(kaynak_yol, hedef)
    tur = hedef.suffix.lower()
    on_alti = tur in (".tif", ".tiff")
    c = islem.isle(im, p, tur=np.uint16 if on_alti or uzun else np.uint8)
    if uzun:
        h, w = c.shape[:2]
        c = islem.kucult(c, max(1, round(uzun * max(w, h) / max(_cerceve_boyut(w, h, sus or SUS)))))
    if keskin:  # çerçeve ve filigrandan önce
        c = keskinlestir(c, keskin)
    if sus:
        c = susle(c, sus)
    if c.dtype == np.uint16 and not on_alti:
        c = cv2.convertScaleAbs(c, alpha=255 / 65535)
    if on_alti:
        ok, veri = cv2.imencode(".tif", cv2.cvtColor(c, cv2.COLOR_RGB2BGR, dst=c))
        if not ok:
            raise OSError("TIFF oluşturulamadı.")
        bayt_yaz(hedef, tiff_bilgi(veri, exif))
        return
    resim_yaz(hedef, c, kalite, exif, en_cok)


def resim_yaz(hedef, c, kalite=92, exif=b"", en_cok=0):
    """uint8 resmi uzantısına göre JPEG, WebP ya da PNG yazar; WebP ve PNG saydam (RGBA) olabilir."""
    tur = Path(hedef).suffix.lower()
    if tur in (".jpg", ".jpeg"):
        veri = _sikistir(c, "JPEG", kalite, en_cok, **({"exif": exif} if 0 < len(exif) < 65000 else {}))  # JPEG'de EXIF sınırı 64 KB
    elif tur == ".webp":
        veri = _sikistir(c, "WEBP", kalite, en_cok, **({"exif": exif} if exif else {}))
    elif tur == ".png":
        tampon = io.BytesIO()
        Image.fromarray(c).save(tampon, "PNG", icc_profile=SRGB.tobytes(), **({"exif": exif} if exif else {}))
        veri = tampon.getbuffer()
    else:
        raise ValueError("Desteklenmeyen biçim: " + tur)
    bayt_yaz(hedef, veri)


def lut_sakla(ad, metin):
    """.cube tablosunun kopyasını uygulamanın klasörüne koyar, dosyanın adını döndürür: asıl dosya taşınsa da görüntü aynı kalır."""
    islem.lut_oku(metin)
    ad = "".join(h for h in ad if h.isalnum() or h in " -_")[:60].strip() or "lut"
    ad = f"{ad}-{hashlib.sha256(metin.encode()).hexdigest()[:8]}.cube"
    islem.LUT_KLASOR.mkdir(parents=True, exist_ok=True)
    if not (islem.LUT_KLASOR / ad).exists():
        bayt_yaz(islem.LUT_KLASOR / ad, metin.encode("utf-8"))
    return ad
