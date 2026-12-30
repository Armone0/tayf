# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""PSD ve PSB okuma: Photoshop katmanları Ülgen katmanı olur. Biçim Adobe'nin açık belgesine göre çözülür, paket gerekmez.
Düz renkli şekil ve tek biçimli yazı düzenlenebilir gelir; karşılığı olmayan her şey uyarı listesine yazılır."""
import io
import math
import re
import struct
import zlib

import cv2
import numpy as np
from PIL import Image, ImageCms
from PyQt5.QtCore import QRectF, Qt
from PyQt5.QtGui import QFontDatabase, QPainter, QPainterPath, QTransform

import dosya
import efekt
import etiket
import klasor
from katman import BICIM, KARISIM, Katman, bos, dizi, maske_resmi, vektor_katmani, yoldan

EN_COK = 30000
EN_COK_KATMAN = 2000
MODLAR = {0: 1, 1: 1, 2: 1, 3: 3, 4: 4, 8: 1, 9: 3}  # renk kipi -> kanal sayısı: siyah beyaz, gri, dizinli, RGB, CMYK, çift ton, Lab
_K = list(KARISIM)
KIP = {b"norm": _K[0], b"mul ": _K[1], b"scrn": _K[2], b"over": _K[3], b"sLit": _K[4], b"hLit": _K[5], b"dark": _K[6], b"lite": _K[7], b"div ": _K[8], b"diff": _K[9],
       b"idiv": "Renk yakma", b"lbrn": "Doğrusal yakma", b"dkCl": "Koyu renk", b"lddg": "Işık ekle", b"lgCl": "Açık renk", b"vLit": "Canlı ışık", b"lLit": "Doğrusal ışık",
       b"pLit": "Nokta ışık", b"hMix": "Sert karışım", b"smud": "Dışlama", b"fsub": "Çıkar", b"fdiv": "Böl", b"hue ": "Yalnız ton", b"sat ": "Yalnız doygunluk",
       b"colr": "Yalnız renk", b"lum ": "Yalnız parlaklık"}
YAKIN = {b"diss": _K[0]}
AYARLAR = {b"levl": "Seviyeler", b"curv": "Eğriler", b"expA": "Pozlama", b"vibA": "Titreşim", b"blnc": "Renk dengesi", b"blwh": "Siyah beyaz", b"phfl": "Fotoğraf filtresi",
           b"clrL": "Renk tablosu", b"nvrt": "Ters çevir", b"post": "Posterleştir", b"thrs": "Eşik", b"selc": "Seçili renk", b"grdm": "Gradyan haritası",
           b"brit": "", b"hue2": "", b"mixr": ""}  # adı boş olanlar bizde de var
UZUN = {b"LMsk", b"Lr16", b"Lr32", b"Layr", b"Mt16", b"Mt32", b"Mtrn", b"Alph", b"FMsk", b"lnk2", b"FEid", b"FXid", b"PxSD"}  # PSB'de boyu 8 bayt


class _Oku:
    def __init__(self, veri, yer=0):
        self.v, self.i = veri, yer

    def al(self, n):
        if n < 0 or self.i + n > len(self.v):
            raise ValueError("dosya yarım")
        self.i += n
        return self.v[self.i - n:self.i]

    def __call__(self, bicim):
        r = struct.unpack(">" + bicim, self.al(struct.calcsize(">" + bicim)))
        return r[0] if len(r) == 1 else r

    def metin(self):
        return bytes(self.al(self("I") * 2)).decode("utf-16-be", "replace").rstrip("\0")

    def kimlik(self):
        return bytes(self.al(self("I") or 4))


# ---------- Photoshop'un sözlükleri ----------

def _tanim(o, derin=0):
    """Descriptor: {anahtar: değer}. İçindeki sınıf adı "_" anahtarındadır."""
    if derin > 40:
        raise ValueError("çok iç içe tanım")
    o.metin()
    d = {"_": o.kimlik()}
    for _ in range(o("I")):
        ad = o.kimlik()
        d[ad.decode("latin-1").strip()] = _deger(o, derin)
    return d


def _deger(o, derin):
    tur = bytes(o.al(4))
    if tur in (b"Objc", b"GlbO"):
        return _tanim(o, derin + 1)
    if tur == b"VlLs":
        return [_deger(o, derin + 1) for _ in range(o("I"))]
    if tur == b"doub":
        return o("d")
    if tur == b"UntF":
        o.al(4)
        return o("d")
    if tur == b"UnFl":
        o.al(4)
        return [o("d") for _ in range(o("I"))]
    if tur == b"TEXT":
        return o.metin()
    if tur == b"enum":
        o.kimlik()
        return o.kimlik()
    if tur == b"long":
        return o("i")
    if tur == b"comp":
        return o("q")
    if tur == b"bool":
        return bool(o("B"))
    if tur in (b"type", b"GlbC"):
        o.metin()
        return o.kimlik()
    if tur in (b"alis", b"tdta", b"Pth "):
        return bytes(o.al(o("I")))
    if tur == b"obj ":
        for _ in range(o("I")):
            t = bytes(o.al(4))
            if t not in (b"Idnt", b"indx"):
                o.metin()
                o.kimlik()
            if t in (b"prop",):
                o.kimlik()
            elif t == b"Enmr":
                o.kimlik()
                o.kimlik()
            elif t in (b"rele", b"Idnt", b"indx"):
                o("I")
            elif t == b"name":
                o.metin()
        return None
    raise ValueError(f"bilinmeyen tanım {tur}")


_PARCA = re.compile(rb"\s*(<<|>>|\[|\]|\(|/[^\s/\[\]<>()]*|[^\s/\[\]<>()]+)")


def _motor(v):
    """EngineData: yazının biçimi, PostScript sözlüğü gibi yazılır."""
    i, yigin, kok = 0, [], None

    def koy(x):
        nonlocal kok
        if not yigin:
            kok = x
        elif isinstance(yigin[-1][0], list):
            yigin[-1][0].append(x)
        elif yigin[-1][1] is not None:
            yigin[-1][0][yigin[-1][1]] = x
            yigin[-1][1] = None
    while m := _PARCA.match(v, i):
        p, i = m[1], m.end()
        if p in (b"<<", b"["):
            x = {} if p == b"<<" else []
            koy(x)
            yigin.append([x, None])
            if len(yigin) > 60:
                raise ValueError("çok iç içe yazı biçimi")
        elif p in (b">>", b"]"):
            if not yigin:
                break
            yigin.pop()
            if not yigin:
                break
        elif p == b"(":
            ham = bytearray()
            while i < len(v) and v[i] != 41:
                i += v[i] == 92
                if i < len(v):
                    ham.append(v[i])
                i += 1
            i += 1
            koy(ham[2:].decode("utf-16-be", "replace") if ham[:2] == b"\xfe\xff" else ham.decode("latin-1"))
        elif p[:1] == b"/" and yigin and isinstance(yigin[-1][0], dict) and yigin[-1][1] is None:
            yigin[-1][1] = p[1:].decode("latin-1")
        else:
            try:
                koy({b"true": True, b"false": False}[p] if p in (b"true", b"false") else float(p))
            except ValueError:
                koy(p.decode("latin-1"))
    return kok if isinstance(kok, dict) else {}


# ---------- pikseller ----------

def _coz(tur, v, w, h, bit, psb):
    """Tek kanalın sıkıştırılmış baytları -> uint8 (h, w)."""
    satir = (w + 7) // 8 if bit == 1 else w * bit // 8
    n = satir * h
    if tur == 0:
        a = v[:n]
    elif tur == 1:
        try:
            a = Image.frombytes("L", (satir, h), bytes(v[h * (4 if psb else 2):]), "packbits", "L").tobytes()
        except ValueError as e:
            raise ValueError("eksik piksel") from e
    elif tur in (2, 3):
        a = zlib.decompressobj().decompress(bytes(v), n)
    else:
        raise ValueError("bilinmeyen sıkıştırma")
    if len(a) < n:
        raise ValueError("eksik piksel")
    a = np.frombuffer(a, np.uint8).reshape(h, satir)
    if bit == 1:
        return (1 - np.unpackbits(a, axis=1)[:, :w]) * np.uint8(255)
    if bit == 8:
        return np.add.accumulate(a, axis=1, dtype=np.uint8) if tur == 3 else a.copy()
    if bit == 16:
        a = a.reshape(-1).view(">u2").reshape(h, w)
        if tur == 3:
            a = np.add.accumulate(a.astype(np.uint16), axis=1, dtype=np.uint16)
        return ((a.astype(np.uint32) * 255 + 32767) // 65535).astype(np.uint8)
    if tur == 3:
        a = np.add.accumulate(a, axis=1, dtype=np.uint8).reshape(h, 4, w).transpose(0, 2, 1).copy()
    a = np.nan_to_num(a.reshape(-1).view(">f4").reshape(h, w).astype(np.float32), posinf=1, neginf=0).clip(0, 1)
    return a


def _bayt(a, renk=True):
    """32 bitlik kanal doğrusal ışıktır; ekran değerine çevrilir."""
    if a.dtype == np.uint8:
        return a
    if renk:
        a = np.where(a <= 0.0031308, a * 12.92, 1.055 * np.power(a, 1 / 2.4) - 0.055)
    return (a * 255 + 0.5).astype(np.uint8)


class _Renk:
    """Dosyanın renk kipinden sRGB'ye."""

    def __init__(self, kip, icc, tablo):
        self.kip, self.tablo, self.cevir = kip, tablo, None
        im = {1: "L", 8: "L", 3: "RGB", 4: "CMYK"}.get(kip)
        if icc and im:
            try:
                self.cevir = ImageCms.buildTransform(ImageCms.ImageCmsProfile(io.BytesIO(icc)), dosya.SRGB, im, "RGB")
            except (ImageCms.PyCMSError, OSError):
                pass  # bozuk ya da uymayan profil: sRGB say
        if kip == 9:
            self.cevir = ImageCms.buildTransform(ImageCms.createProfile("LAB"), dosya.SRGB, "LAB", "RGB")

    def __call__(self, K):
        if self.kip == 2 and self.tablo is not None:
            return self.tablo[K[0]]
        if self.kip in (0, 2):
            return np.dstack([K[0]] * 3)
        K = [_bayt(k) for k in K]
        if self.kip == 9:
            im = Image.frombytes("LAB", K[0].shape[::-1], np.dstack([K[0], K[1] ^ 128, K[2] ^ 128]).tobytes())
        elif self.kip == 4:  # dosyada 255 boyasız demektir
            a = 255 - np.dstack(K)
            if not self.cevir:
                return ((255 - a[..., :3].astype(np.uint16)) * (255 - a[..., 3:].astype(np.uint16)) // 255).astype(np.uint8)
            im = Image.fromarray(a, "CMYK")
        elif not self.cevir:
            return np.dstack(K if len(K) == 3 else K * 3)
        else:
            im = Image.fromarray(np.dstack(K) if len(K) == 3 else K[0])
        return np.array(ImageCms.applyTransform(im, self.cevir))


def _resim(rgb, alfa=None):
    h, w = rgb.shape[:2]
    im = bos(w, h)
    a = dizi(im)[:, :w]
    if alfa is None:
        a[..., :3], a[..., 3] = rgb[..., ::-1], 255
    else:
        a[..., :3] = (rgb[..., ::-1].astype(np.uint16) * alfa[..., None] + 127) // 255
        a[..., 3] = alfa
    return im


# ---------- katman ----------

def _renk_kodu(d):
    """Tanımdaki renk (RGB, gri ya da CMYK) -> #rrggbb; tanınmazsa None."""
    if not isinstance(d, dict):
        return None
    if "Rd" in d:
        v = [d["Rd"], d.get("Grn", 0), d.get("Bl", 0)]
    elif "redFloat" in d:
        v = [d[k] * 255 for k in ("redFloat", "greenFloat", "blueFloat")]
    elif "Gry" in d:
        v = [255 * (1 - d["Gry"] / 100)] * 3
    elif "Cyn" in d:
        v = [255 * (1 - d.get(k, 0) / 100) * (1 - d.get("Blck", 0) / 100) for k in ("Cyn", "Mgnt", "Ylw")]
    else:
        return None
    return "#" + "".join(f"{min(max(round(x), 0), 255):02x}" for x in v)


def _yol(v, w, h):
    """Vektör maskesi -> (QPainterPath, ters mi, kapalı mı)."""
    o = _Oku(v)
    o("I")
    bayrak, parcalar, bekleyen, dolu = o("I"), [], 0, False
    while len(v) - o.i >= 26:
        r = _Oku(o.al(26))
        tur = r("H")
        if tur in (0, 3):
            bekleyen, islem_ = r("Hh")
            parcalar.append([tur == 0, islem_, []])
        elif tur in (1, 2, 4, 5) and parcalar and bekleyen:
            s = [x / 2 ** 24 for x in r("6i")]
            parcalar[-1][2].append([(s[j + 1] * w, s[j] * h) for j in (0, 2, 4)])  # önceki tutamaç, nokta, sonraki tutamaç
            bekleyen -= 1
        elif tur == 8:
            dolu = bool(r("H"))
    sonuc, parca = QPainterPath(), None
    if dolu:
        sonuc.addRect(0, 0, w, h)
    sonuc.setFillRule(Qt.OddEvenFill)

    def kat(p, islem_):
        nonlocal sonuc
        if sonuc.isEmpty() and islem_ in (0, 1):
            sonuc = p
        elif islem_ == 0:
            sonuc = sonuc.united(p).subtracted(sonuc.intersected(p))
        else:
            sonuc = sonuc.subtracted(p) if islem_ == 2 else sonuc.intersected(p) if islem_ == 3 else sonuc.united(p)
    son = 1
    for kapali, islem_, n in parcalar:
        if not n:
            continue
        p = QPainterPath()
        p.moveTo(*n[0][1])
        for a, b in zip(n, [*n[1:], n[0]] if kapali else n[1:]):
            if a[2] == a[1] and b[0] == b[1]:
                p.lineTo(*b[1])
            else:
                p.cubicTo(*a[2], *b[0], *b[1])
        if kapali:
            p.closeSubpath()
        if islem_ == -1 and parca is not None:  # öncekinin parçası: delik gibi
            parca.addPath(p)
            continue
        if parca is not None:
            kat(parca, son)
        parca, son = p, islem_
    if parca is not None:
        kat(parca, son)
    return sonuc, bool(bayrak & 1), bool(bayrak & 4)


def _stil(v, uyar):
    """Katman efektleri -> efekt.stil sözlüğü ya da None."""
    o = _Oku(v)
    o("II")
    d = _tanim(o)
    if d.get("masterFXSwitch") is False:
        return None
    s, olcek = {}, 1.0  # ölçüler dosyada uygulanmış durur
    for ad, tur, yer in (("DrSh", "golge", "golge"), ("IrSh", "ic_golge", "ic_golge"), ("OrGl", "parilti", None), ("FrFX", "kontur", None), ("SoFi", "kaplama", None)):
        e = d.get(ad)
        if not isinstance(e, dict) or not e.get("enab"):
            continue
        renk = _renk_kodu(e.get("Clr"))
        if ad == "FrFX" and (e.get("PntT") not in (None, b"SClr") or not renk):
            uyar("renk geçişli dış çizgi")
            continue
        k = {"ac": True, "renk": renk or "#000000", "guc": e.get("Opct", 100)}
        if yer:
            k.update(uzaklik=e.get("Dstn", 0) * olcek, yumusak=e.get("blur", 0) * olcek)
        elif ad == "OrGl":
            k["yumusak"] = max(1, e.get("blur", 1))
        elif ad == "FrFX":
            k["kalinlik"] = max(1, e.get("Sz", 1) / (2 if e.get("Styl") == b"CtrF" else 1))
            if e.get("Styl") == b"InsF":
                uyar("içe çizilen dış çizgi (dışa çizildi)")
        s[tur] = k
    def acik(ad):
        return d[ad] if isinstance(d.get(ad), dict) and d[ad].get("enab") else None
    if e := acik("IrGl"):
        s["ic_parilti"] = {"ac": True, "renk": _renk_kodu(e.get("Clr")), "guc": e.get("Opct", 75), "yumusak": max(1, e.get("blur", 1))}
    if e := acik("ChFX"):
        s["saten"] = {"ac": True, "renk": _renk_kodu(e.get("Clr")), "guc": e.get("Opct", 50), "aci": e.get("lagl", 20) % 360, "uzaklik": max(1, e.get("Dstn", 1)), "yumusak": e.get("blur", 0)}
    if e := acik("ebbl"):
        s["kabartma"] = {"ac": True, "renk": _renk_kodu(e.get("hglC")), "guc": e.get("hglO", 75), "aci": e.get("lagl", 120) % 360, "boyut": max(1, e.get("blur", 1)), "yumusak": e.get("Sftn", 0)}
        uyar("kabartma (yakını çizildi)")
    if e := acik("GrFl"):
        renkler = [_renk_kodu(x.get("Clr")) for x in (e.get("Grad") or {}).get("Clrs", [])]
        if len(renkler) > 1 and renkler[0] and renkler[-1] and e.get("Type") in (None, b"Lnr ", b"Rdl "):
            bas, son = (renkler[-1], renkler[0]) if e.get("Rvrs") else (renkler[0], renkler[-1])
            s["gecis"] = {"ac": True, "renk": bas, "renk2": son, "aci": e.get("Angl", 90) % 360, "guc": e.get("Opct", 100), "daire": e.get("Type") == b"Rdl "}
            if len(renkler) > 2:
                uyar("çok renkli geçiş kaplaması (iki renge indi)")
        else:
            uyar("renk geçişi kaplaması efekti")
    if acik("patternFill"):
        uyar("desen kaplaması efekti")
    return efekt.stil(s) if s else None


def _aile(ps):
    """PostScript yazı tipi adı (Montserrat-BoldItalic) -> (bilgisayardaki aile ya da None, kalın, italik)."""
    ad, _, ek = ps.partition("-")
    ara = re.sub(r"(PS)?MT$|PS$", "", ad)
    aileler = {re.sub(r"[\s\-_]", "", a.split(" [")[0]).lower(): a for a in QFontDatabase().families()}
    tam = aileler.get((ara + re.sub(r"(?i)bold|italic|oblique|regular|MT$", "", ek)).lower()) or (aileler.get(ara.lower()) if re.fullmatch(r"(?i)(regular|roman|bold|italic|oblique|mt|ps)*", ek) else None)
    return tam, "bold" in ek.lower(), bool(re.search(r"(?i)italic|oblique|it$", ek))


def _yazi(v, ad, im, sol, ust):
    """Tek biçimli, eğik olmayan yazı düzenlenebilir olur. Bilgisayardaki yazı tipiyle Photoshop'un çizdiği yere ve boya oturmuyorsa None."""
    o = _Oku(v)
    o("H")
    T = o("6d")
    o("HI")
    d = _tanim(o)
    motor = _motor(d.get("EngineData") or b"")
    e, kaynak = motor.get("EngineDict") or {}, motor.get("ResourceDict") or motor.get("DocumentResources") or {}
    metin = str(d.get("Txt") or "").replace("\r", "\n").replace("\x03", "\n").strip("\n")
    kosu = (e.get("StyleRun") or {}).get("RunArray") or []
    biten = [((r.get("StyleSheet") or {}).get("StyleSheetData") or {}) for r in kosu]
    if not metin or not biten or abs(T[1]) > 1e-6 or abs(T[2]) > 1e-6 or T[0] <= 0 or T[3] <= 0:
        return None
    ilk = next((((x.get("StyleSheetData") or {})) for x in kaynak.get("StyleSheetSet") or []), {})
    b = [{**ilk, **x} for x in biten]
    alan = ("Font", "FontSize", "FauxBold", "FauxItalic", "FillColor")
    if any([x.get(a) for a in alan] != [b[0].get(a) for a in alan] for x in b[1:]):
        return None
    b, tipler = b[0], kaynak.get("FontSet") or []
    aile, kalin, italik = _aile(str(tipler[int(b.get("Font", 0))].get("Name", "")))
    renk = ((b.get("FillColor") or {}).get("Values") or [1, 0, 0, 0])[-3:]
    if not aile or len(renk) < 3:
        return None
    if b.get("FontCaps") == 2:
        metin = metin.upper()
    boy = float(b.get("FontSize", 12)) * T[3]
    y = {"metin": metin, "font": aile, "boy": min(max(round(boy), 1), 5000), "renk": "#" + "".join(f"{min(max(round(c * 255), 0), 255):02x}" for c in renk),
         "kalin": kalin or bool(b.get("FauxBold")), "italik": italik or bool(b.get("FauxItalic")), "kenar": 0, "golge": False, "kavis": 0, "kenar_renk": "#000000",
         "harf": min(max(round(float(b.get("Tracking") or 0) / 10), -20), 200)}
    k = Katman(ad, 0, 0, yazi=y)
    if im is None:  # Photoshop'un çizimi yok: yazının başladığı yere konur
        k.x, k.y = T[4] + k.boyut()[0] / 2, T[5] - boy * 0.3
        return k
    alfa = dizi(im)[:, :im.width(), 3]
    x0, y0, en, yuk = cv2.boundingRect((alfa > 40).astype(np.uint8))
    r = k._yazi_yolu().boundingRect()
    if not en or not r.width() or abs(r.width() / en - 1) > 0.06 or abs(r.height() / yuk - 1) > 0.12:
        return None
    orta = k.matris().map(r.center())  # katman (0, 0)'dayken yazının ortası
    k.x, k.y = sol + x0 + en / 2 - orta.x(), ust + y0 + yuk / 2 - orta.y()
    return k


class _Dosya:
    def __init__(self, veri):
        self.uyarilar = {}
        o = self.o = _Oku(memoryview(veri))
        if bytes(o.al(4)) != b"8BPS":
            raise ValueError("bu bir PSD dosyası değil")
        surum = o("H")
        if surum not in (1, 2):
            raise ValueError("tanınmayan PSD sürümü")
        self.psb = surum == 2
        o.al(6)
        self.kanal, self.h, self.w, self.bit, self.kip = o("HIIHH")
        if not (0 < self.w <= EN_COK and 0 < self.h <= EN_COK):
            raise ValueError(f"resim çok büyük ({self.w} x {self.h})")
        if self.bit not in (1, 8, 16, 32) or self.kip not in MODLAR:
            raise ValueError("bu renk kipi açılmıyor")
        tablo = bytes(o.al(o("I")))
        tablo = np.frombuffer(tablo[:768], np.uint8).reshape(3, 256).T if self.kip == 2 and len(tablo) >= 768 else None
        self.renk = _Renk(self.kip, self._profil(o.al(o("I"))), tablo)
        boy = o("Q" if self.psb else "I")
        self.son = o.i + boy  # birleşik resmin başı

    def uyar(self, ne):
        self.uyarilar[ne] = self.uyarilar.get(ne, 0) + 1

    @staticmethod
    def _profil(v):
        o = _Oku(v)
        while o.i + 12 <= len(v):
            o.al(4)
            no, ad = o("H"), o("B")
            o.al(ad + (ad + 1) % 2)
            boy = o("I")
            if no == 1039:
                return bytes(o.al(boy))
            o.al(min(boy + boy % 2, len(v) - o.i))
        return None

    def bloklar(self, o, son, hiza):
        """Ek bilgi blokları: (anahtar, veri)."""
        while o.i + 12 <= son:
            if bytes(o.v[o.i:o.i + 4]) not in (b"8BIM", b"8B64"):
                if hiza <= 1 or not any(bytes(o.v[o.i + j:o.i + j + 4]) in (b"8BIM", b"8B64") for j in range(1, 4)):
                    return
                o.i += 1
                continue
            o.al(4)
            ad = bytes(o.al(4))
            boy = o("Q" if self.psb and ad in UZUN else "I")
            yield ad, o.al(boy)
            if bytes(o.v[o.i:o.i + 4]) not in (b"8BIM", b"8B64"):  # dolgu baytları her programda aynı değil
                o.i += next((j for j in range(1, 4) if bytes(o.v[o.i + j:o.i + j + 4]) in (b"8BIM", b"8B64")), 0)

    def katmanlar(self):
        o = self.o
        if o.i >= self.son:
            return []
        boy = o("Q" if self.psb else "I")
        bas = o.i
        if boy:
            K = self._katman_bilgisi(o)
            if K:
                return K
        o.i = bas + boy
        if o.i + 4 <= self.son:
            o.al(o("I"))
            for ad, v in self.bloklar(o, self.son, 4):
                if ad in (b"Lr16", b"Lr32", b"Layr") and len(v):
                    return self._katman_bilgisi(_Oku(v))
        return []

    def _katman_bilgisi(self, o):
        n = abs(o("h"))
        if n > EN_COK_KATMAN:
            raise ValueError("çok fazla katman")
        kayitlar = []
        for _ in range(n):
            ust, sol, alt, sag = o("4i")
            k = {"kutu": (sol, ust, sag - sol, alt - ust), "kanal": [o("hQ" if self.psb else "hI") for _ in range(o("H"))], "ek": {}}
            o.al(4)
            k["kip"] = bytes(o.al(4))
            k["opak"], k["kirp"], k["bayrak"], _ = o("4B")
            boy = o("I")
            son = o.i + boy
            m = _Oku(o.al(o("I")))
            if len(m.v) >= 18:
                y, x, y2, x2 = m("4i")
                k["maske"] = (x, y, x2 - x, y2 - y), m("B"), m("B")
            o.al(o("I"))
            ad = bytes(o.al(o("B")))
            o.al(-(len(ad) + 1) % 4)
            k["ad"] = ad.decode("cp1254", "replace")
            for a, v in self.bloklar(o, son, 1):
                k["ek"].setdefault(a, v)
            if b"luni" in k["ek"]:
                k["ad"] = _Oku(k["ek"][b"luni"]).metin() or k["ad"]
            o.i = son
            kayitlar.append(k)
        for k in kayitlar:
            k["veri"] = {no: o.al(boy) for no, boy in k["kanal"]}
        return kayitlar

    def kanal_coz(self, v, w, h):
        return _coz(struct.unpack(">H", v[:2])[0], v[2:], w, h, self.bit, self.psb)

    def pikseller(self, k):
        """Katmanın resmi; boşsa None."""
        w, h = k["kutu"][2:]
        n = 1 if self.kip == 8 else MODLAR[self.kip]
        if w <= 0 or h <= 0 or w > EN_COK or h > EN_COK or any(i not in k["veri"] or len(k["veri"][i]) < 3 for i in range(n)):
            return None
        K = [self.kanal_coz(k["veri"][i], w, h) for i in range(n)]
        alfa = k["veri"].get(-1)
        return _resim(self.renk(K), _bayt(self.kanal_coz(alfa, w, h), False) if alfa is not None and len(alfa) > 2 else None)

    def maske(self, k, sol, ust, w, h):
        """Katmanın (sol, ust, w, h) alanındaki maskesi: çizilen maske ile vektör maskesi birlikte; yoksa None."""
        m = None
        if "maske" in k and not k["maske"][2] & 2 and -2 in k["veri"]:
            (x, y, mw, mh), ilk, _ = k["maske"]
            m = np.full((h, w), ilk, np.uint8)
            if 0 < mw <= EN_COK and 0 < mh <= EN_COK and len(k["veri"][-2]) > 2:
                a = _bayt(self.kanal_coz(k["veri"][-2], mw, mh), False)
                x0, y0, x1, y1 = max(x, sol), max(y, ust), min(x + mw, sol + w), min(y + mh, ust + h)
                if x1 > x0 and y1 > y0:
                    m[y0 - ust:y1 - ust, x0 - sol:x1 - sol] = a[y0 - y:y1 - y, x0 - x:x1 - x]
        v = k["ek"].get(b"vmsk") or k["ek"].get(b"vsms")
        if v and not k.get("sekil"):
            yol, ters, kapali = _yol(v, self.w, self.h)
            if not kapali and not yol.isEmpty():
                im = bos(w, h)
                c = QPainter(im)
                c.setRenderHint(QPainter.Antialiasing)
                c.setTransform(QTransform.fromTranslate(-sol, -ust))
                c.fillPath(yol, Qt.black)
                c.end()
                a = dizi(im)[:, :w, 3]
                a = 255 - a if ters else a
                m = a.copy() if m is None else np.minimum(m, a)
        return m

    def sekil(self, k):
        """Düz renkli şekil: düzenlenebilir vektör katmanı; değilse None."""
        E = k["ek"]
        v, dolgu = E.get(b"vmsk") or E.get(b"vsms"), E.get(b"SoCo")
        if dolgu is None and bytes(E.get(b"vscg", b"")[:4]) == b"SoCo":
            dolgu = E[b"vscg"][4:]
        if dolgu is None:
            return None
        o = _Oku(dolgu)
        o("I")
        renk = _renk_kodu(_tanim(o).get("Clr"))
        if not renk:
            return None
        cizgi, kalin = None, 1
        if b"vstk" in E:
            o = _Oku(E[b"vstk"])
            o("I")
            d = _tanim(o)
            if d.get("strokeEnabled"):
                cizgi = _renk_kodu((d.get("strokeStyleContent") or {}).get("Clr"))
                kalin = max(0.1, float(d.get("strokeStyleLineWidth") or 1))
                if not cizgi:
                    self.uyar("renk geçişli şekil çizgisi")
            if d.get("fillEnabled") is False:
                renk = None
        if v:
            yol, ters, kapali = _yol(v, self.w, self.h)
            if ters or kapali:
                return None
        else:
            yol = QPainterPath()
            yol.addRect(QRectF(0, 0, self.w, self.h))
        yollar = yoldan(yol)
        return vektor_katmani(k["ad"], yollar, renk, cizgi, kalin) if yollar and (renk or cizgi) else None

    def ayar(self, k):
        E = k["ek"]
        if b"hue2" in E:
            o = _Oku(E[b"hue2"])
            _, renklendir, _ = o("HBB")
            o.al(6)
            t, d, a = o("3h")
            if renklendir:
                self.uyar("tek renge boyama")
                return None
            return efekt.ayar("renk", self.w, self.h, {"ton": t, "doygunluk": d, "aciklik": a})
        if b"brit" in E:
            p, c = _Oku(E[b"brit"])("2h")
            if b"CgEd" in E:
                o = _Oku(E[b"CgEd"])
                o("I")
                d = _tanim(o)
                p, c = d.get("Brgh", p), d.get("Cntr", c)
            return efekt.ayar("isik", self.w, self.h, {"parlaklik": p, "kontrast": c})
        if b"mixr" in E:
            o = _Oku(E[b"mixr"])
            _, tek = o("HH")
            v = [o("5h") for _ in range(1 if tek else 3)]
            v = v * 3 if tek else v
            return efekt.ayar("kanal", self.w, self.h, {c + g: v[i][j] for i, c in enumerate("kym") for j, g in enumerate("kym")})
        rgb = self.kip == 3  # CMYK'de kanallar ters işler
        if b"nvrt" in E:
            return efekt.ayar("egri", self.w, self.h, {"egri": {"rgb": [[0, 1], [1, 0]]}})
        if b"levl" in E and rgb:
            o = _Oku(E[b"levl"])
            o("H")
            L = [o("5H") for _ in range(4)]  # bütün renkler, kırmızı, yeşil, mavi: koyu uç, açık uç, çıkan koyu, çıkan açık, orta ton
            if any(v != (0, 255, 0, 255, 100) for v in L[1:]):
                self.uyar("seviyelerin renk kanalları")
            koyu, acik, en_koyu, en_acik, orta = L[0]
            return efekt.ayar("seviye", self.w, self.h, {"koyu_uc": koyu, "acik_uc": acik, "en_koyu": en_koyu, "en_acik": en_acik, "orta_ton": 50 * math.log2(max(orta, 1) / 100)})
        if b"curv" in E and rgb:
            o = _Oku(E[b"curv"])
            harita, _, kanallar = o("BHI")
            if not harita:
                egri = {}
                for i in range(32):
                    if kanallar >> i & 1:
                        n = [o("2H") for _ in range(o("H"))]
                        if i < 4:
                            egri[("rgb", "r", "g", "b")[i]] = [[x / 255, y / 255] for y, x in n]
                return efekt.ayar("egri", self.w, self.h, {"egri": egri})
        if b"blnc" in E:
            v = _Oku(E[b"blnc"])("9h")
            return efekt.ayar("denge", self.w, self.h, {t + c: v[3 * i + j] for i, t in enumerate("gop") for j, c in enumerate("kym")})
        if b"blwh" in E:
            o = _Oku(E[b"blwh"])
            o("I")
            d = _tanim(o)
            if d.get("useTint"):
                self.uyar("siyah beyazın renklendirmesi")
            return efekt.ayar("sb", self.w, self.h, {ad: d.get(a) for ad, a in (("kirmizi", "Rd"), ("sari", "Yllw"), ("yesil", "Grn"), ("camgobegi", "Cyn"), ("mavi", "Bl"), ("macenta", "Mgnt"))})
        self.uyar(next((AYARLAR[a] for a in E if AYARLAR.get(a)), "bilinmeyen") + " ayar katmanı")
        return None

    def cevir(self, k):
        """Dosyadaki kayıt -> Katman ya da None."""
        E, ad = k["ek"], (k["ad"] or "Katman")[:200]
        sol, ust, w, h = k["kutu"]
        y = None
        if any(a in E for a in AYARLAR):
            d = self.ayar(k)
            if not d:
                return None
            y = Katman(ad, self.w / 2, self.h / 2)
            y.ayar, sol, ust, w, h = d, 0, 0, self.w, self.h
        else:
            y = self._dene(lambda: self.sekil(k), None) if b"SoCo" in E or b"vscg" in E else None
            k["sekil"] = y is not None
            if not y:
                im = self.pikseller(k)
                if b"TySh" in E:
                    y = self._dene(lambda: _yazi(E[b"TySh"], ad, im, sol, ust), None)
                    if not y:
                        self.uyar("yazı (resim olarak geldi)")
                if not y:
                    if im is None:
                        if any(a in E for a in (b"GdFl", b"PtFl")):
                            self.uyar("renk geçişi ya da desen dolgusu")
                            return None
                        im, sol, ust, w, h = bos(self.w, self.h), 0, 0, self.w, self.h  # boş katman; üstüne boyanabilsin
                    y = Katman(ad, sol + w / 2, ust + h / 2, im)
        if y.im or y.ayar:
            m = self.maske(k, sol, ust, w, h)
            if m is not None and (m < 255).any():
                y.maske = maske_resmi(m)
        elif "maske" in k and not k["maske"][2] & 2 and len(k["veri"].get(-2, b"")) > 2:
            self.uyar("yazı ya da şekil maskesi")
        y.gorunur, y.opaklik, y.kirp = not k["bayrak"] & 2, k["opak"] / 255, bool(k["kirp"])
        if b"iOpa" in E and len(E[b"iOpa"]):
            y.opaklik *= E[b"iOpa"][0] / 255
        y.karisim = self.karisim(k["kip"])
        if len(E.get(b"lspf", b"")) >= 4:
            n = _Oku(E[b"lspf"])("I")
            y.kilit = bool(n >> 31 or n & 6 == 6)  # hepsi, ya da hem boya hem yer kilitli
        if len(E.get(b"lclr", b"")) >= 2:
            y.etiket = etiket.oku(_Oku(E[b"lclr"])("H"))  # renklerin sırası bizimkiyle aynı
        if not y.ayar and b"lfx2" in E:
            y.stil = self._dene(lambda: _stil(E[b"lfx2"], self.uyar), "katman efekti")
        return y

    def _dene(self, f, ad):
        try:
            return f()
        except (ValueError, KeyError, TypeError, IndexError, struct.error, AttributeError, OverflowError):
            if ad:
                self.uyar(ad)
            return None

    def karisim(self, kip):
        if kip in KIP:
            return KIP[kip]
        self.uyar("karışım kipi (yakını seçildi)")
        return YAKIN.get(kip, _K[0])

    def birlesik(self):
        """Dosyanın sonundaki, katmanları birleştirilmiş resim."""
        self.o.i = self.son
        tur, n, w, h = self.o("H"), self.kanal, self.w, self.h
        v = self.o.v[self.o.i:]
        renkli = MODLAR[self.kip]
        if n < renkli:
            raise ValueError("eksik renk kanalı")
        satir = ((w + 7) // 8 if self.bit == 1 else w * self.bit // 8)
        if tur == 0:
            K = [_coz(0, v[i * satir * h:], w, h, self.bit, self.psb) for i in range(renkli)]
        elif tur == 1:  # satır boyları bütün kanallar için başta durur
            b = 4 if self.psb else 2
            boylar = np.frombuffer(bytes(v[:n * h * b]), ">u4" if b == 4 else ">u2").reshape(n, h).sum(axis=1)
            yer, K = n * h * b, []
            for i in range(renkli):
                K.append(_coz(1, bytes(h * b) + bytes(v[yer:yer + int(boylar[i])]), w, h, self.bit, self.psb))
                yer += int(boylar[i])
        else:
            raise ValueError("birleşik resim açılamadı")
        return _resim(self.renk(K))


def oku(veri):
    """PSD ya da PSB baytları -> (w, h, katmanlar, [alınamayanlar])."""
    try:
        d = _Dosya(veri)
        L, yigin = [], []
        for k in d.katmanlar():
            tur = _Oku(k["ek"][b"lsct"])("I") if b"lsct" in k["ek"] else 0
            if tur == 3:  # klasörün altı
                yigin.append([])
            elif tur in (1, 2) and yigin:
                icinde = yigin.pop()
                opak, kip = k["opak"] / 255, bytes(k["ek"][b"lsct"][8:12]) if len(k["ek"][b"lsct"]) >= 12 else k["kip"]
                gorunur = not k["bayrak"] & 2
                if "maske" in k and not k["maske"][2] & 2 or b"vmsk" in k["ek"]:
                    d.uyar("klasör maskesi")
                if yigin:  # iç içe klasör: içtekinin ayarı katmanlarına geçer
                    d.uyar("iç içe klasör (dıştakine katıldı)")
                    for x in icinde:
                        x.gorunur, x.opaklik = x.gorunur and gorunur, x.opaklik * opak
                    yigin[-1] += icinde
                elif icinde:
                    bilgi = {**klasor.yeni(L, k["ad"][:200]), "gorunur": gorunur, "opaklik": opak, "acik": tur == 1,
                             "karisim": klasor.GECIRGEN if kip == b"pass" else d.karisim(kip)}
                    for x in icinde:
                        x.klasor = bilgi
                    L += icinde
            elif y := d.cevir(k):
                (yigin[-1] if yigin else L).append(y)
        for x in yigin:  # kapanmamış klasör
            L += x
        if not L:
            L = [Katman("Arka plan", d.w / 2, d.h / 2, d.birlesik())]
    except (struct.error, zlib.error, IndexError, KeyError, OverflowError) as e:
        raise ValueError("PSD dosyası bozuk ya da yarım.") from e
    except ValueError as e:
        raise ValueError(f"PSD açılamadı: {e}") from e
    L[0].kirp = False
    klasor.duzelt(L)
    return d.w, d.h, L, [ad if n == 1 else f"{ad} ({n})" for ad, n in d.uyarilar.items()]
