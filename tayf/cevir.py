# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Dosya çevirme: görsel, PDF, belge, ses ve video. Pencereyi bilmez, asıl dosyaya hiç yazmaz.

cevir() yazdığı dosyaların yanında notlar döndürür: birebir çevrilemeyen her şey orada yazar ki eksik gizli kalmasın."""
import gzip
import io
import math
import shutil
import tempfile
from pathlib import Path

import cv2
import numpy as np
import pypdfium2 as pdfium
from PIL import Image, ImageCms, ImageOps
from PyQt5.QtCore import QBuffer, QIODevice, QMarginsF, QRectF, QSizeF, Qt
from PyQt5.QtGui import QImage, QPageSize, QPainter, QPdfWriter
from PyQt5.QtSvg import QSvgRenderer

import belgeoku
import belgeyaz
import dosya
import islem
import pdf
import video

SVG = (".svg", ".svgz")
# tür -> (ad, uzantılar, (hedefin adı, hedef))
TURLER = {
    "gorsel": ("Görsel", (*sorted(dosya.UZANTILAR), ".gif", ".ico", *SVG),
               (("JPEG", ".jpg"), ("PNG", ".png"), ("WebP", ".webp"), ("TIFF", ".tif"), ("BMP", ".bmp"), ("ICO, simge", ".ico"), ("PDF", ".pdf"))),
    "pdf": ("PDF", (".pdf",), (("JPEG, her sayfa ayrı", ".jpg"), ("PNG, her sayfa ayrı", ".png"), ("Word (DOCX)", ".docx"), ("Düz yazı (TXT)", ".txt"), ("Küçültülmüş PDF", ".pdf"))),
    "belge": ("Belge", belgeoku.UZANTILAR, (("PDF", ".pdf"), ("Word (DOCX)", ".docx"), ("HTML", ".html"), ("Markdown", ".md"), ("Düz yazı (TXT)", ".txt"),
                                            ("JPEG, her sayfa ayrı", ".jpg"), ("PNG, her sayfa ayrı", ".png"))),
    "ses": ("Ses", video.SESLER, (("MP3", ".mp3"), ("WAV", ".wav"), ("FLAC, kayıpsız", ".flac"), ("OGG", ".ogg"))),
    "video": ("Video", video.UZANTILAR, (("MP4", ".mp4"), ("GIF, sessiz", ".gif"), ("MP3, yalnız ses", ".mp3"), ("WAV, yalnız ses", ".wav")))}
UZANTILAR = {u: t for t, (_, uz, _) in TURLER.items() for u in uz}
AYNI = {".htm": ".html", ".markdown": ".md"}  # aynı biçimin öbür uzantısı
KLASOR = "Çevrilen"  # yer seçilmediyse dosyanın yanında açılan klasör
SAYFALAR = (("A4'e sığsın", "a4"), ("Resmin boyunda", "resim"))
AYAR = {"hedef": {t: h[0][1] for t, (_, _, h) in TURLER.items()}, "kalite": 90, "uzun": 0, "sayfa": "a4", "dpi": 200, "video_boy": 0, "birlestir": False, "klasor": "", "raflar": {}}
SINIR = {"kalite": (40, 100), "uzun": (0, 16000), "dpi": (72, 600), "video_boy": (0, 2160)}
RAF_AYARI = ("kalite", "uzun", "sayfa", "dpi", "video_boy")  # her rafın kendi ayarı olabilir; raf dosyanın türü ya da "tek" (tek PDF)
SVG_BOY = 2048  # küçük çizilmiş SVG'nin resminin uzun kenarı
EN_COK_PIKSEL = 120e6
EN_COK_SVG = 60 << 20


class Vazgecildi(Exception):
    pass


def raf_ayari(a, raf):
    """Ayarların o raftaki hâli."""
    return {**a, **a["raflar"].get(raf, {})}


def temizle(d):
    """Kayıtlı ayarı bilinen anahtar ve türlere indirger."""
    d = d if isinstance(d, dict) else {}
    a = {k: d[k] if type(d.get(k)) is type(v) else v for k, v in AYAR.items()}
    a["hedef"] = {t: a["hedef"].get(t) if a["hedef"].get(t) in [x for _, x in h] else h[0][1] for t, (_, _, h) in TURLER.items()}
    for k, (az, cok) in SINIR.items():
        a[k] = min(max(a[k], az), cok)
    if a["sayfa"] not in [v for _, v in SAYFALAR]:
        a["sayfa"] = AYAR["sayfa"]
    raflar = {}
    for r in (*TURLER, "tek"):
        if isinstance(x := a["raflar"].get(r), dict) and (x := {k: x[k] for k in RAF_AYARI if k in x}):
            y = temizle(x)
            raflar[r] = {k: y[k] for k in x}
    a["raflar"] = raflar
    return a


def turu(yol):
    return UZANTILAR.get(Path(yol).suffix.lower())


def etkiler(yol, a):
    """Bu dosyanın sonucunu belirleyen ayarlar; değişince dosya yeniden çevrilir."""
    t = turu(yol)
    h = a["hedef"][t]
    d = {"hedef": h, "klasor": a["klasor"]}
    if t == "gorsel":
        d["uzun"] = a["uzun"]
    if t == "gorsel" and h == ".pdf":
        d["sayfa"] = a["sayfa"]
    if h in (".jpg", ".png") and t != "gorsel" or t == "pdf" and h == ".pdf":
        d["dpi"] = a["dpi"]
    if t == "video" and h in (".mp4", ".gif"):
        d["video_boy"] = a["video_boy"]
    if h in (".jpg", ".webp", ".mp3") or h == ".pdf" and t != "belge":
        d["kalite"] = a["kalite"]
    return d


# ---------- görsel ----------

def _svg_ac(yol):
    veri = Path(yol).read_bytes()
    if veri[:2] == b"\x1f\x8b":
        with gzip.GzipFile(fileobj=io.BytesIO(veri)) as f:
            veri = f.read(EN_COK_SVG + 1)
    if len(veri) > EN_COK_SVG:
        raise ValueError("SVG dosyası çok büyük.")
    r = QSvgRenderer(veri)
    if not r.isValid() or r.defaultSize().isEmpty():
        raise ValueError("SVG okunamadı: bozuk ya da boş.")
    r.setAspectRatioMode(Qt.KeepAspectRatio)
    return r


def _svg_resmi(yol, uzun):
    r = _svg_ac(yol)
    b = r.defaultSize()
    o = (uzun or max(SVG_BOY, b.width(), b.height())) / max(b.width(), b.height())
    o = min(o, math.sqrt(EN_COK_PIKSEL / (b.width() * b.height())))
    im = QImage(max(1, round(b.width() * o)), max(1, round(b.height() * o)), QImage.Format_RGBA8888)
    if im.isNull():
        raise ValueError("SVG bu boyda çizilemedi.")
    im.fill(Qt.transparent)
    c = QPainter(im)
    r.render(c)
    c.end()
    return np.frombuffer(im.constBits().asarray(im.sizeInBytes()), np.uint8).reshape(im.height(), im.bytesPerLine() // 4, 4)[:, :im.width()].copy()


def _pillow(yol):
    try:
        return Image.open(yol)
    except Image.UnidentifiedImageError as e:
        raise ValueError("Resim açılamadı: dosya bozuk ya da uzantısı yanlış.") from e


def resim_ac(yol, uzun=0):
    """(RGB ya da saydamlığı olan RGBA dizi, EXIF, notlar)."""
    yol, uz, notlar = Path(yol), Path(yol).suffix.lower(), []
    if uz in SVG:
        return _svg_resmi(yol, uzun), b"", notlar
    if uz not in dosya.RAW:
        with _pillow(yol) as im:
            if getattr(im, "n_frames", 1) > 1 and uz != ".ico":
                notlar.append(f"Dosyada {im.n_frames} {'sayfa' if uz in ('.tif', '.tiff') else 'kare'} var, yalnız ilki çevrildi.")
            if im.mode in ("RGBA", "LA", "PA", "La", "RGBa") or "transparency" in im.info:
                exif, icc = dosya._exif(im), im.info.get("icc_profile")
                im = ImageOps.exif_transpose(im).convert("RGBA")
                if icc:
                    try:
                        im = ImageCms.profileToProfile(im, ImageCms.ImageCmsProfile(io.BytesIO(icc)), dosya.SRGB)
                    except ImageCms.PyCMSError:
                        pass  # bozuk ya da RGB olmayan profil: sRGB say
                a = np.array(im)
                return _kucult(a if (a[..., 3] < 255).any() else a[..., :3].copy(), uzun), exif, notlar
    a, exif = dosya.ac(yol)
    return _kucult(a, uzun), exif, notlar


def _kucult(a, uzun):
    if not uzun or max(a.shape[:2]) <= uzun:
        return a
    if a.shape[2] == 3:
        return islem.kucult(a, uzun)
    # saydam yerin gizli rengi kenara karışmasın
    o = uzun / max(a.shape[:2])
    im = Image.fromarray(a).convert("RGBa").resize((max(1, round(a.shape[1] * o)), max(1, round(a.shape[0] * o))), Image.LANCZOS)
    return np.array(im.convert("RGBA"))


def _sekiz(a):
    return cv2.convertScaleAbs(a, alpha=255 / 65535) if a.dtype == np.uint16 else a


def _duz(a):
    """8 bit, saydam yeri beyaz."""
    a = _sekiz(a)
    if a.shape[2] == 4:
        s = a[..., 3:].astype(np.uint16)
        a = ((a[..., :3] * s + 255 * (255 - s) + 127) // 255).astype(np.uint8)
    return a


def _resim_yaz(hedef, a, kalite, exif=b""):
    uz = hedef.suffix.lower()
    if uz == ".tif" and a.dtype == np.uint16:
        dosya.bayt_yaz(hedef, dosya.tiff_bilgi(cv2.imencode(".tif", cv2.cvtColor(a, cv2.COLOR_RGB2BGR))[1], exif))
        return
    if uz in (".jpg", ".bmp"):
        a = _duz(a)
    a = _sekiz(a)
    if uz in (".jpg", ".png", ".webp"):
        dosya.resim_yaz(hedef, a, kalite, exif)
        return
    t, im = io.BytesIO(), Image.fromarray(a)
    if uz == ".ico":  # kare olmalı; boşluk saydam kalır
        k = max(im.size)
        kare = Image.new("RGBA", (k, k))
        kare.paste(im, ((k - im.width) // 2, (k - im.height) // 2))
        kare = kare.resize((256, 256), Image.LANCZOS)
        kare.save(t, "ICO", sizes=[(b, b) for b in (16, 24, 32, 48, 64, 128, 256)])
    elif uz == ".tif":
        im.save(t, "TIFF", compression="tiff_lzw", icc_profile=dosya.SRGB.tobytes(), **({"exif": exif} if exif else {}))
    else:
        im.save(t, "BMP")
    dosya.bayt_yaz(hedef, t.getbuffer())


def _svg_pdf(yol, sayfa):
    """SVG vektör kalır."""
    r, t = _svg_ac(yol), QBuffer()
    b = QSizeF(r.defaultSize()) * 0.75  # 96 dpi piksel -> punto
    if sayfa == "a4":
        kagit = QSizeF(*(pdf.A4 if b.height() >= b.width() else pdf.A4[::-1]))
    else:
        kagit = b * min(1, 14000 / max(b.width(), b.height()))
    t.open(QIODevice.WriteOnly)
    w = QPdfWriter(t)
    w.setResolution(1200)
    w.setPageSize(QPageSize(kagit, QPageSize.Point, "", QPageSize.ExactMatch))
    w.setPageMargins(QMarginsF())
    c, k = QPainter(w), QRectF(0, 0, w.width(), w.height())
    b.scale(k.size(), Qt.KeepAspectRatio)
    yer = QRectF(0, 0, b.width(), b.height())
    yer.moveCenter(k.center())
    r.render(c, yer)
    c.end()
    return bytes(t.data())


def _resim_pdf(a, dpi, sayfa, kalite):
    """Tek resimden tek sayfalık PDF."""
    im = Image.fromarray(_duz(a))
    if sayfa == "a4":
        en, boy = pdf.A4 if im.height >= im.width else pdf.A4[::-1]
        o = min(en / im.width, boy / im.height)
    else:
        o = min(72 / dpi, 14000 / max(im.size))
        en, boy = im.width * o, im.height * o
    t = io.BytesIO()
    im.save(t, "JPEG", quality=kalite, subsampling=0 if kalite >= 90 else 2)
    t.seek(0)
    with pdf.KILIT:
        d = pdfium.PdfDocument.new()
        try:
            p, g = d.new_page(en, boy), pdfium.PdfImage.new(d)
            g.load_jpeg(t, inline=True)
            w, h = im.width * o, im.height * o
            g.set_matrix(pdfium.PdfMatrix(w, 0, 0, h, (en - w) / 2, (boy - h) / 2))
            p.insert_obj(g)
            p.gen_content()
            p.close()
            s = io.BytesIO()
            d.save(s)
            return s.getvalue()
        finally:
            d.close()


# ---------- PDF ----------

def _pdf_ac(yol):
    try:
        return pdf.Kaynak(Path(yol).read_bytes(), Path(yol).name)
    except pdf.ParolaGerek as e:
        raise ValueError("Bu PDF parolalı. Bitig'de parolasıyla açıp parolasını kaldır, sonra kaydettiğin kopyayı ekle.") from e


def _sayfa_resmi(k, no, dpi):
    w, h = k.boyutlar[no]
    im = k.resim(no, min(dpi / 72, math.sqrt(EN_COK_PIKSEL / max(1, w * h)))).convertToFormat(QImage.Format_RGB888)
    return np.frombuffer(im.constBits().asarray(im.sizeInBytes()), np.uint8).reshape(im.height(), im.bytesPerLine())[:, :im.width() * 3].reshape(im.height(), im.width(), 3).copy()


def pdf_metni(k, ilerle=lambda o: None):
    n, L = len(k.boyutlar), []
    for i in range(n):
        ilerle(i / n)
        L.append("\n".join(s.rstrip() for s in k.harfler(i)[0].replace("\x02", "").splitlines()).strip())  # \x02: satır sonunda bölünen sözcük
    return L


def birlestir(parcalar):
    """PDF baytlarını sırayla tek belge yapar."""
    with pdf.KILIT:
        d = pdfium.PdfDocument.new()
        try:
            for b in parcalar:
                k = pdfium.PdfDocument(b)
                try:
                    k.init_forms()
                    if k.formenv:  # form alanı kendi belgesinden ayrılınca görünmez olur
                        for i in range(len(k)):
                            p = k[i]
                            pdf.ham.FPDFPage_Flatten(p, pdf.ham.FLAT_NORMALDISPLAY)
                            p.close()
                    d.import_pages(k)
                finally:
                    k.close()
            t = io.BytesIO()
            d.save(t)
            return t.getvalue()
        finally:
            d.close()


# ---------- ses ve video ----------

SES_BICIMI = {".wav": "WAV, 16 bit", ".flac": "FLAC, kayıpsız", ".ogg": "OGG"}
GIF_BOY, GIF_FPS = 480, 15  # boy seçilmediyse GIF'in kısa kenarı


def _ses_video(yol, hedef, a, ilerle):
    """Notları döndürür. Çözme ve yazma video modülünündür: Windows'un açtığı her dosya açılır."""
    uz, notlar, depo = hedef.suffix, [], video.SesDeposu()
    bicim = SES_BICIMI.get(uz) or ("MP3, 320 kbit/sn" if a["kalite"] >= 90 else "MP3, 192 kbit/sn")

    def suruyor(i, n):
        ilerle(0.1 + 0.9 * i / n)
        return True
    try:
        ilerle(0.02)
        if turu(yol) == "ses":
            depo.bilgi(yol)
            x, y, gecici = depo.coz(yol), None, hedef.with_name(f".{hedef.stem}.yaziliyor{uz}")
            try:
                y = video._SesYazici(gecici, bicim)
                for i in range(0, len(x), video.HIZ):
                    suruyor(i, len(x))
                    y.ver(np.asarray(x[i:i + video.HIZ], np.float32).T / 32768)
                y.kapat()
                gecici.replace(hedef)
            finally:
                if y:
                    y.kapat()
                gecici.unlink(missing_ok=True)
            return notlar
        p, b = video.bos(), video.bilgi(yol)
        video.klip_ekle(p, yol, b)
        if uz != ".gif" and b["ses"]:
            depo.coz(yol)
        tur, kisa = {".mp4": "mp4", ".gif": "gif"}.get(uz, "ses"), a["video_boy"] or None
        if tur == "gif":
            fps = min(GIF_FPS, p["fps"])
            if b["sure"] * fps > video.GIF_EN_COK:
                raise ValueError(f"GIF en çok {video.GIF_EN_COK / fps:.0f} saniye olur. Tepegöz'de kısa bir parçasını seçip oradan kaydedebilirsin.")
            if not kisa and min(b["en"], b["boy"]) > GIF_BOY:
                kisa = GIF_BOY
                notlar.append(f"GIF çok büyümesin diye {GIF_BOY}p yapıldı")
        elif tur == "mp4" and not b["ses"]:
            notlar.append("Videoda ses yok")
        video.yaz(hedef, p, depo.sesler, kisa, suruyor, tur, fps=GIF_FPS, bicim=bicim)
        return notlar
    finally:
        depo.kapat()


# ---------- çevirme ----------

def _belge_yaz(b, uz, ad):
    """Açılmış belge -> dosyanın baytları."""
    if uz == ".docx":
        return belgeyaz.docx(b)
    if uz == ".html":
        return belgeyaz.html(b, ad)
    if n := sum(p.charFormat().isImageFormat() for s in b.bolumler for p in belgeoku.parcalar(s.doc)):
        b.not_al("Görsel alınmadı, bu biçim yalnız yazı tutar", n)
    return belgeyaz.markdown(b).encode() if uz == ".md" else belgeyaz.metin(b).encode("utf-8-sig")


def pdf_yap(yol, a, ilerle=lambda o: None):
    """Dosyanın PDF hâli: (baytlar, notlar)."""
    yol = Path(yol)
    if turu(yol) == "gorsel":
        if yol.suffix.lower() in SVG:
            return _svg_pdf(yol, a["sayfa"]), []
        im, _, notlar = resim_ac(yol, a["uzun"])
        dpi = 96
        if yol.suffix.lower() not in dosya.RAW:
            with Image.open(yol) as r:
                d = r.info.get("dpi", (96, 96))[0]
                dpi = float(d) if 50 <= d <= 2400 else 96
        return _resim_pdf(im, dpi, a["sayfa"], a["kalite"]), notlar
    if turu(yol) == "belge":
        b = belgeoku.ac(yol)
        ilerle(0.3)
        return belgeyaz.pdf_bayt(b, yol.stem, lambda o: ilerle(0.3 + 0.7 * o)), b.notlar()
    k = _pdf_ac(yol)
    b = pdf.yaz(k.sayfalar(), a["dpi"], a["kalite"])
    if len(b) >= len(k.bayt):
        return k.bayt, ["Zaten küçük, boyutu değişmedi."]
    return b, []


def _yer(yol, a):
    return Path(a["klasor"]) if a["klasor"] else Path(yol).parent / KLASOR


def cevir(yol, a, ilerle=lambda o: None):
    """(yazılan dosyalar, notlar). ilerle(0..1) arada çağrılır; Vazgecildi atarsa yarım kalan dosyalar silinir."""
    yol = Path(yol)
    t, yer = turu(yol), _yer(yol, a)
    uz = a["hedef"][t]
    if t in ("belge", "ses") and AYNI.get(yol.suffix.lower(), yol.suffix.lower()) == uz:
        raise ValueError("Dosya zaten bu biçimde.")
    yer.mkdir(parents=True, exist_ok=True)
    hedef = dosya.bos_ad(yer / f"{yol.stem}{uz}")
    if uz == ".pdf":
        b, notlar = pdf_yap(yol, a, ilerle)
        dosya.bayt_yaz(hedef, b)
        return [hedef], notlar
    if t in ("ses", "video"):
        return [hedef], _ses_video(yol, hedef, a, ilerle)
    if t == "gorsel":
        im, exif, notlar = resim_ac(yol, a["uzun"])
        ilerle(0.5)
        _resim_yaz(hedef, im, a["kalite"], exif)
        return [hedef], notlar
    notlar = []
    if t == "belge" and uz in (".jpg", ".png"):
        b, notlar = pdf_yap(yol, a, lambda o: ilerle(o / 2))
        k = pdf.Kaynak(b)
    elif t == "belge" or uz == ".docx":
        b = belgeoku.ac(yol, False) if t == "belge" else belgeoku.pdften(_pdf_ac(yol), ilerle)
        ilerle(0.6)
        dosya.bayt_yaz(hedef, _belge_yaz(b, uz, yol.stem))
        return [hedef], b.notlar()
    else:
        k = _pdf_ac(yol)
    if uz == ".txt":
        L = pdf_metni(k, ilerle)
        if not any(L):
            raise ValueError("Bu PDF'te yazı yok: sayfaları resim ya da taranmış olabilir.")
        bos = sum(not s for s in L)
        dosya.bayt_yaz(hedef, "\n\n".join(filter(None, L)).encode("utf-8-sig"))  # imza: Not Defteri ve Word Türkçe harfleri tanısın
        return [hedef], [f"{bos} sayfada yazı yoktu."] if bos else []
    n = len(k.boyutlar)
    if n == 1:
        _resim_yaz(hedef, _sayfa_resmi(k, 0, a["dpi"]), a["kalite"])
        return [hedef], notlar
    # sayfalar kendi klasöründe; klasör ancak hepsi yazılınca yerine konur
    gecici = Path(tempfile.mkdtemp(prefix=".tayf-", dir=yer))
    try:
        adlar = [f"{yol.stem} {i + 1:0{len(str(n))}d}{uz}" for i in range(n)]
        for i, ad in enumerate(adlar):
            ilerle(i / n)
            _resim_yaz(gecici / ad, _sayfa_resmi(k, i, a["dpi"]), a["kalite"])
        kap = dosya.bos_ad(yer / yol.stem)
        gecici.rename(kap)
        return [kap / ad for ad in adlar], notlar
    except BaseException:
        shutil.rmtree(gecici, ignore_errors=True)
        raise


def tek_pdf(yollar, a, ilerle=lambda i, o: None):
    """Dosyaları sırayla tek PDF yapar: (yazılan, {yol sırası: notlar}, {yol sırası: hata}). Açılamayan dosya ötekileri durdurmaz."""
    parcalar, notlar, hatalar = [], {}, {}
    for i, yol in enumerate(yollar):
        ilerle(i, 0)
        try:
            if turu(yol) == "pdf":
                parcalar.append(_pdf_ac(yol).bayt)  # küçültme istenmedi: sayfalar olduğu gibi
            else:
                b, notlar[i] = pdf_yap(yol, a, lambda o, i=i: ilerle(i, o))
                parcalar.append(b)
        except Vazgecildi:
            raise
        except Exception as e:  # dosya kütüphanelerinin hata türleri çok çeşitli
            hatalar[i] = str(e) or type(e).__name__
    if not parcalar:
        return None, notlar, hatalar
    ilk = next(y for i, y in enumerate(yollar) if i not in hatalar)
    yer = _yer(ilk, a)
    yer.mkdir(parents=True, exist_ok=True)
    hedef = dosya.bos_ad(yer / f"{Path(ilk).stem} (birleşik).pdf")
    dosya.bayt_yaz(hedef, birlestir(parcalar))
    return hedef, notlar, hatalar
