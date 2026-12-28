# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Qt'nin yazdığı RGB PDF'i matbaanın istediği CMYK'ye çevirir. Renkler matbaanın renk profiliyle (.icc, .icm) hesaplanır;
profil yoksa düz formülle. Gri ve siyah şekiller, yazılar yalnız siyah mürekkeple basılır: dört renkten siyahın kenarı bulanır."""
import io
import os
import re
import zlib
from pathlib import Path

from PIL import Image, ImageChops, ImageCms

from dosya import SRGB

AD = "matbaa.icc"  # seçilen profil ayar klasörüne kopyalanır, dosya sonradan silinse de çalışsın


def profil_ac(yol):
    """CMYK yazıcı profili; değilse ValueError."""
    try:
        p = ImageCms.ImageCmsProfile(io.BytesIO(Path(yol).read_bytes()))
        uygun = p.profile.xcolor_space.strip() == "CMYK"
        if uygun:
            ImageCms.buildTransform(SRGB, p, "RGB", "CMYK")
    except (OSError, ImageCms.PyCMSError) as e:
        raise ValueError("Bu dosya bir renk profili değil ya da bozuk.") from e
    if not uygun:
        raise ValueError("Bu profil CMYK değil. Matbaadan baskı makinesinin CMYK profilini iste.")
    return p


def profil_adi(p):
    return ImageCms.getProfileDescription(p).strip() if p else ""


def profil_bul(veri):
    """Seçilmiş profil, yoksa Windows'la gelen; o da yoksa None."""
    for y in (Path(veri) / AD, Path(os.environ.get("SystemRoot", "C:/Windows")) / "System32/spool/drivers/color/RSWOP.icm"):
        try:
            return profil_ac(y)
        except ValueError:
            continue
    return None


class Cevirici:
    def __init__(self, profil):
        self.bellek = {}
        # göreli renk ölçüsü: kâğıdın beyazı boş kalır, mürekkep basılmaz
        self.t = ImageCms.buildTransform(SRGB, profil, "RGB", "CMYK", ImageCms.Intent.RELATIVE_COLORIMETRIC, ImageCms.Flags.BLACKPOINTCOMPENSATION) if profil else None

    def resim(self, im):
        if self.t:
            return ImageCms.applyTransform(im, self.t)
        c, m, y = (ImageChops.invert(x) for x in im.split())
        k = ImageChops.darker(ImageChops.darker(c, m), y)
        return Image.merge("CMYK", [ImageChops.subtract(x, k) for x in (c, m, y)] + [k])

    def renk(self, rgb):
        """0-1 arası üç sayı -> PDF'e yazılacak dört sayı."""
        r = tuple(round(min(max(float(x), 0), 1) * 255) for x in rgb)
        if r not in self.bellek:
            if max(r) - min(r) <= 1:
                d = 0, 0, 0, 1 - r[1] / 255
            else:
                d = (x / 255 for x in self.resim(Image.new("RGB", (1, 1), r)).getpixel((0, 0)))
            self.bellek[r] = b" ".join(b"%.4g" % x for x in d)
        return self.bellek[r]


def prova(im, profil):
    """RGB resim (PIL) -> (kâğıtta görüneceği hâli, belirgin değişen piksellerin oranı). Baskının tutamadığı parlak renkler burada solar."""
    geri = ImageCms.buildTransform(profil, SRGB, "CMYK", "RGB", ImageCms.Intent.RELATIVE_COLORIMETRIC)  # mürekkebin gerçek siyahı görünsün diye siyah nokta eşitlenmez
    yeni = ImageCms.applyTransform(Cevirici(profil).resim(im), geri)
    fark = ImageChops.difference(im, yeni).split()
    say = ImageChops.lighter(ImageChops.lighter(*fark[:2]), fark[2]).histogram()
    return yeni, sum(say[40:]) / max(1, sum(say))


SAYI = rb"([\d.]+(?:[eE]-?\d+)?)"
RENK = re.compile(rb"(?<![\w./])" + rb"\s+".join([SAYI] * 3) + rb"\s+((?:/Pat\d+\s+)?(?:SCN|scn))\b")
DURAK = re.compile(rb"/(C[01])\s*\[\s*" + rb"\s+".join([SAYI] * 3) + rb"\s*\]")


def _resim(sozluk, veri, c):
    w, h = (int(re.search(rb"/%s (\d+)" % a, sozluk)[1]) for a in (b"Width", b"Height"))
    foto = b"/DCTDecode" in sozluk
    im = c.resim(Image.open(io.BytesIO(veri)).convert("RGB") if foto else Image.frombytes("RGB", (w, h), zlib.decompress(veri)))
    if not foto:
        return sozluk, zlib.compress(im.tobytes())
    b = io.BytesIO()
    im.save(b, "JPEG", quality=95, subsampling=0)
    return sozluk.replace(b"/DeviceCMYK", b"/DeviceCMYK\n/Decode [1 0 1 0 1 0 1 0]"), b.getvalue()  # CMYK JPEG ters yazılır


def cevir(bayt, profil=None, kesim=None):
    """QPdfWriter çıktısı -> CMYK PDF. kesim: (sayfanın kenarından kesim yerine, taşma payının kenarına) uzaklık, punto."""
    c = Cevirici(profil)
    tablo = int(re.search(rb"startxref\s+(\d+)\s+%%EOF\s*$", bayt)[1])
    n = int(re.match(rb"xref\s+0 (\d+)\s", bayt[tablo:])[1])
    ilk = tablo + re.match(rb"xref\s+0 \d+\s+", bayt[tablo:]).end()
    yer = {i: int(bayt[ilk + 20 * i:ilk + 20 * i + 10]) for i in range(1, n) if bayt[ilk + 20 * i + 17:ilk + 20 * i + 18] == b"n"}
    sirali = sorted(yer.items(), key=lambda x: x[1])
    nesne, uzunluk = {}, {}
    for (no, bas), son in zip(sirali, [y for _, y in sirali[1:]] + [tablo]):
        nesne[no] = bayt[bas:son]
    for no, g in nesne.items():
        bas = re.match(rb"\d+ 0 obj\s*<<.*?>>\s*stream\r?\n", g, re.S)
        if not bas:
            continue
        sozluk, L = bas[0], re.search(rb"/Length (\d+) 0 R", bas[0])
        if not L:  # Qt yalnız resim ve sayfa içeriğinin boyunu ayrı nesneye yazar
            continue
        L = int(L[1])
        veri = g[bas.end():bas.end() + int(re.match(rb"\d+ 0 obj\s*(\d+)", nesne[L])[1])]
        if b"/Subtype /Image" in sozluk:
            if b"/DeviceRGB" not in sozluk:
                continue
            sozluk, veri = _resim(sozluk.replace(b"/DeviceRGB", b"/DeviceCMYK"), veri, c)
        elif b"/Length1" in sozluk or b"/FontFile" in sozluk or b"/Subtype /CIDFontType0C" in sozluk or b"/FlateDecode" not in sozluk:
            continue  # gömülü yazı tipi
        else:
            ic = zlib.decompress(veri)
            yeni = RENK.sub(lambda m: c.renk(m.groups()[:3]) + b" " + m[4], ic)
            sozluk = sozluk.replace(b"/DeviceRGB", b"/DeviceCMYK")
            veri = zlib.compress(yeni)
        nesne[no], uzunluk[L] = sozluk + veri + b"\nendstream\nendobj\n", len(veri)
    for no, g in nesne.items():
        if no in uzunluk:
            nesne[no] = b"%d 0 obj\n%d\nendobj\n" % (no, uzunluk[no])
        elif b"stream" not in g:
            g = DURAK.sub(lambda m: b"/" + m[1] + b" [" + c.renk(m.groups()[1:]) + b"]", g.replace(b"/DeviceRGB", b"/DeviceCMYK"))
            if m := re.search(rb"/MediaBox \[0 0 ([\d.]+) ([\d.]+)\]", g):
                ek = b"\n/Group << /Type /Group /S /Transparency /CS /DeviceCMYK >>"
                if kesim:
                    for ad, pay in zip((b"TrimBox", b"BleedBox"), kesim):
                        ek += b"\n/%s [%.4f %.4f %.4f %.4f]" % (ad, pay, pay, float(m[1]) - pay, float(m[2]) - pay)
                g = g[:m.end()] + ek + g[m.end():]
            nesne[no] = g
    if profil:  # baskının hangi profile göre hazırlandığı dosyada dursun
        icc = zlib.compress(profil.tobytes())
        ad = re.sub(r"[^ -~]|[()\\]", "", profil_adi(profil)).encode() or b"CMYK"
        nesne[n] = b"%d 0 obj\n<<\n/N 4\n/Alternate /DeviceCMYK\n/Filter /FlateDecode\n/Length %d\n>>\nstream\n" % (n, len(icc)) + icc + b"\nendstream\nendobj\n"
        for no, g in nesne.items():
            if b"/Type /Catalog" in g and b"stream" not in g:
                nesne[no] = g.replace(b"/Type /Catalog", b"/Type /Catalog\n/OutputIntents [<< /Type /OutputIntent /S /GTS_PDFX /OutputConditionIdentifier (%s) /Info (%s) /DestOutputProfile %d 0 R >>]" % (ad, ad, n), 1)
        n += 1
    cikti, yerler = io.BytesIO(), {}
    cikti.write(bayt[:sirali[0][1]])
    for no, g in nesne.items():
        yerler[no] = cikti.tell()
        cikti.write(g)
    tablo2 = cikti.tell()
    cikti.write(b"xref\n0 %d\n0000000000 65535 f \n" % n)
    for i in range(1, n):
        cikti.write(b"%010d 00000 n \n" % yerler[i] if i in yerler else b"0000000000 65535 f \n")
    kuyruk = bayt[tablo:]
    kuyruk = re.sub(rb"/Size \d+", b"/Size %d" % n, kuyruk[kuyruk.index(b"trailer"):kuyruk.index(b"startxref")])
    cikti.write(kuyruk + b"startxref\n%d\n%%%%EOF\n" % tablo2)
    return cikti.getvalue()
