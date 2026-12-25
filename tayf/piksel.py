# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Piksel çizim motoru: belge, araçların hesabı, paletler ve dosya. Arayüzü bilmez.

Resimler (boy, en, 4) uint8 RGBA dizileridir ve değişmez: her iş yeni dizi üretir, geçmiş eskileri tutar."""
import colorsys
import io
import json
import re
import zipfile
from pathlib import Path
from typing import NamedTuple

import cv2
import numpy as np
from PIL import Image

import dosya

EN_COK = 1024      # tuvalin bir kenarı
EN_BUYUK_FIRCA = 32
PAY = EN_BUYUK_FIRCA  # yol, tuvalin dışında bu kadar daha izlenir: kalın fırçanın ucu içeri taşabilir
SURUM = 1
ARTI = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]], np.uint8)


class Kat(NamedTuple):
    ad: str
    im: np.ndarray
    gorunur: bool = True
    opaklik: float = 1.0


class Belge(NamedTuple):
    """Katmanlar alttan üste dizilir. secim: seçili pikseller (bool dizi) ya da None."""
    en: int
    boy: int
    katmanlar: tuple
    palet: tuple
    secim: np.ndarray | None = None

    def kat(self, i, **d):
        """i. katmanı değişmiş yeni belge."""
        if "im" in d:
            d["im"] = dondur(d["im"])
        L = list(self.katmanlar)
        L[i] = L[i]._replace(**d)
        return self._replace(katmanlar=tuple(L))


def dondur(a):
    a.flags.writeable = False
    return a


def bos(en, boy):
    return dondur(np.zeros((boy, en, 4), np.uint8))


def renk(r):
    """"#rrggbb" -> RGBA; None saydamdır."""
    return (int(r[1:3], 16), int(r[3:5], 16), int(r[5:7], 16), 255) if r else (0, 0, 0, 0)


def onalti(p):
    return "#%02x%02x%02x" % tuple(int(x) for x in p[:3])


# ---------- paletler ----------

PALETLER = {
    "Tayf 32": ("#16141c #2b2836 #4a4658 #716c80 #a09bab #cfcad3 #f6f2ea #4a1f2b #86303a #c4483f #e57a4e #f3ac6b #f8dca6 #5a3626 #8a5534 "
                "#bb8347 #e8a33d #f6d25a #26402f #35694a #35a66f #86c96a #cfe58e #1d3b4a #2e6b78 #3a9fa8 #7fd3cf #28305e #3f55a0 #5b8bd9 #6b3f86 #c069a8"),
    "Dört yeşil": "#122318 #2f5a3a #7ba35a #d5e6a3",
    "Sekiz gri": "#000000 #242424 #494949 #6d6d6d #929292 #b6b6b6 #dbdbdb #ffffff",
    "Şeker": "#2d1b3d #6a2c6e #b83b7e #f0628a #ff9e9e #ffd6b8 #fff4e0 #8fe3d0 #4aa8c9 #3b5fa8",
    "Orman": "#14181a #243329 #38533a #5c7d43 #93a85a #d3cf86 #6b4a32 #a0703f #d69c5a #4d6a78 #87a9ad #d9e4d8",
}
PALETLER = {k: tuple(v.split()) for k, v in PALETLER.items()}


def palet_oku(yol):
    """.gpl (GIMP), .hex ya da .pal (JASC) dosyasındaki renkler."""
    metin = Path(yol).read_bytes().decode("utf-8-sig", "replace")
    tur, renkler = Path(yol).suffix.lower(), []
    for s in metin.splitlines():
        if tur == ".hex":
            m = re.fullmatch(r"#?([0-9a-fA-F]{6})(?:[0-9a-fA-F]{2})?", s.strip())
            if m:
                renkler.append("#" + m[1].lower())
        else:
            m = re.match(r"\s*(\d{1,3})\s+(\d{1,3})\s+(\d{1,3})(?:\s|$)", s)
            if m and max(map(int, m.groups())) < 256:
                renkler.append(onalti(tuple(map(int, m.groups()))))
    renkler = tuple(dict.fromkeys(renkler))[:256]
    if not renkler:
        raise ValueError("Bu dosyada renk bulunamadı.")
    return renkler


def palet_yaz(yol, renkler):
    if Path(yol).suffix.lower() == ".hex":
        metin = "".join(r[1:] + "\n" for r in renkler)
    else:
        metin = f"GIMP Palette\nName: {Path(yol).stem}\nColumns: 8\n#\n" + "".join("%3d %3d %3d\t%s\n" % (*renk(r)[:3], r[1:]) for r in renkler)
    dosya.bayt_yaz(yol, metin.encode())


def resimden_palet(im, en_cok=64):
    """Resimde en çok kullanılan renkler, koyudan açığa."""
    r, n = np.unique(im[im[..., 3] > 0][:, :3], axis=0, return_counts=True)
    r = r[np.argsort(-n, kind="stable")[:en_cok]]
    return tuple(onalti(x) for x in r[np.argsort(r @ np.array([0.3, 0.59, 0.11]), kind="stable")])


def tonlar(r, n=3):
    """Rengin gölgeden ışığa tonları; r ortadadır. Yalnız açıklık değişse renkler donuk kalırdı: koyulaştıkça maviye, açıldıkça sarıya kayar."""
    h, s, v = colorsys.rgb_to_hsv(*(x / 255 for x in renk(r)[:3]))
    L = []
    for t in range(-n, n + 1):
        if not t:
            L.append(r)
            continue
        hedef = 2 / 3 if t < 0 else 1 / 6
        fark = (hedef - h + 0.5) % 1 - 0.5
        k = abs(t) / n
        h2 = (h + np.sign(fark) * min(abs(fark), 0.09 * k)) % 1
        v2 = v * (1 - 0.7 * k) if t < 0 else v + (1 - v) * 0.8 * k
        s2 = min(1, s * (1 + 0.25 * k)) if t < 0 else s * (1 - 0.6 * k)
        L.append(onalti(np.rint(np.array(colorsys.hsv_to_rgb(h2, s2, v2)) * 255)))
    return tuple(L)


# ---------- şekiller: hepsi piksel maskesi ----------

def cizgi(a, b):
    """a'dan b'ye giden pikseller, ikisi de içinde."""
    (x0, y0), (x1, y1) = a, b
    n = max(abs(x1 - x0), abs(y1 - y0))
    if not n:
        return [(x0, y0)]
    # yarım piksellerde yuvarlama hep aynı yöne: tersine çizilen çizgi de aynı pikselleri boyasın
    ters = (x1, y1) < (x0, y0)
    if ters:
        x0, y0, x1, y1 = x1, y1, x0, y0
    L = [((2 * x0 * n + 2 * (x1 - x0) * i + n) // (2 * n), (2 * y0 * n + 2 * (y1 - y0) * i + n) // (2 * n)) for i in range(n + 1)]
    return L[::-1] if ters else L


def duz_aci(a, b):
    """b'yi, a'dan yatay, dikey, 45 derece ya da ikiye bir eğimle görünen en yakın yere çeker."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    u, k = max(abs(dx), abs(dy)), min(abs(dx), abs(dy))
    k = 0 if k < u * 0.25 else round(u / 2) if k < u * 0.75 else u
    x, y = (u, k) if abs(dx) >= abs(dy) else (k, u)
    return a[0] + (x if dx >= 0 else -x), a[1] + (y if dy >= 0 else -y)


def kare_yap(a, b):
    """b'yi, a ile kare oluşturacak yere çeker."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    u = max(abs(dx), abs(dy))
    return a[0] + (u if dx >= 0 else -u), a[1] + (u if dy >= 0 else -u)


def firca_kalibi(boy, yuvarlak):
    if not yuvarlak or boy < 3:
        return np.ones((boy, boy), np.uint8)
    if boy == 3:
        return ARTI
    return _elips(boy, boy).astype(np.uint8)


def _elips(w, h):
    x, y = (np.arange(w) + 0.5) * 2 / w - 1, (np.arange(h) + 0.5) * 2 / h - 1
    if w == 3 and h == 3:
        return ARTI > 0
    return x[None] ** 2 + y[:, None] ** 2 <= 1.0


class Yol:
    """Araçların izlediği bir piksel kalınlığındaki yol. maske() fırçayı, aynayı, seçimi uygular."""

    def __init__(self, en, boy):
        self.en, self.boy = en, boy
        self.temizle()

    def temizle(self):
        self.a = np.zeros((self.boy + 2 * PAY, self.en + 2 * PAY), np.int32)  # her pikselden kaç kez geçildi
        self.son = []

    def _ekle(self, p, n):
        x, y = p[0] + PAY, p[1] + PAY
        if 0 <= x < self.a.shape[1] and 0 <= y < self.a.shape[0]:
            self.a[y, x] += n

    def noktalar(self, L, kusursuz=False):
        """kusursuz: elle çizilen ince çizgide köşedeki fazla piksel silinir, merdiven tek piksel kalınlığında kalır."""
        for p in L:
            if self.son and self.son[-1] == p:
                continue
            self._ekle(p, 1)
            self.son.append(p)
            if kusursuz and len(self.son) > 2:
                a, b, c = self.son[-3:]
                if abs(a[0] - c[0]) == 1 and abs(a[1] - c[1]) == 1 and (b[0] == a[0] or b[1] == a[1]) and (b[0] == c[0] or b[1] == c[1]):
                    self._ekle(b, -1)
                    del self.son[-2]
            del self.son[:-3]

    def sekil(self, tur, a, b, dolu=False):
        self.temizle()
        if tur == "cizgi":
            self.noktalar(cizgi(a, b))
            return
        x0, x1, y0, y1 = min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1])
        w, h = x1 - x0 + 1, y1 - y0 + 1
        m = np.ones((h, w), bool) if tur == "dikdortgen" else _elips(w, h)
        if not dolu:
            m &= ~(cv2.erode(np.pad(m.astype(np.uint8), 1), ARTI)[1:-1, 1:-1] > 0)
        X0, Y0 = x0 + PAY, y0 + PAY
        kx, ky, sx, sy = max(0, -X0), max(0, -Y0), min(w, self.a.shape[1] - X0), min(h, self.a.shape[0] - Y0)
        if kx < sx and ky < sy:
            self.a[Y0 + ky:Y0 + sy, X0 + kx:X0 + sx] = m[ky:sy, kx:sx]

    def maske(self, boy=1, yuvarlak=False, ayna_x=None, ayna_y=None, secim=None):
        m = (self.a > 0).astype(np.uint8)
        if boy > 1:
            u = boy - 1 - boy // 2
            m = cv2.dilate(m, firca_kalibi(boy, yuvarlak), anchor=(u, u))
        m = m[PAY:-PAY, PAY:-PAY] > 0
        return sinirla(aynala(m, ayna_x, ayna_y), secim)


def aynala(m, ayna_x, ayna_y):
    """ayna_x, ayna_y: eksenin iki yanındaki eş piksellerin sıralarının toplamı, None ise ayna yok. x'in eşi ayna_x - x'tir;
    ortadaki eksen en - 1 olur. Toplam çiftse eksen bir pikselin ortasından, tekse iki pikselin arasından geçer."""
    if ayna_x is not None:
        m = m | _yansit(m.T, ayna_x).T
    return m if ayna_y is None else m | _yansit(m, ayna_y)


def _yansit(m, e):
    s, a, b = np.zeros_like(m), max(0, e - len(m) + 1), min(len(m) - 1, e)
    if a <= b:
        s[a:b + 1] = m[e - b:e - a + 1][::-1]
    return s


def sinirla(m, secim):
    return m if secim is None else m & secim


def boya(im, m, r):
    """m içindeki pikseller r renginde (RGBA) yeni resim."""
    a = im.copy()
    a[m] = r
    return dondur(a)


def benzer(im, x, y, tolerans=0, bitisik=True):
    """(x, y) pikselinin rengindeki alan; bitisik: yalnız kenardan değenler."""
    a = im[y, x].astype(np.int16)
    fark = np.abs(im.astype(np.int16) - a).max(2)
    saydam = im[..., 3] == 0  # saydamın rengi önemsiz
    m = saydam if a[3] == 0 else (fark <= tolerans) & ~saydam
    if bitisik:
        n = cv2.connectedComponents(m.astype(np.uint8), connectivity=4)[1]
        m = n == n[y, x]
    return m


def cokgen(noktalar, en, boy):
    """Kementle çevrilen alan; çizginin geçtiği pikseller de içinde."""
    m = np.zeros((boy, en), np.uint8)
    if noktalar:
        cv2.fillPoly(m, [np.array(noktalar, np.int32)], 1)
    return m > 0


def dikdortgen(a, b, en, boy):
    m = np.zeros((boy, en), bool)
    x0, x1, y0, y1 = min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1])
    m[max(y0, 0):max(y1 + 1, 0), max(x0, 0):max(x1 + 1, 0)] = True
    return m


def kutusu(m):
    """Maskenin sınırları: x0, y0, x1, y1 (son ikisi dışarıda); boşsa None."""
    y, x = np.flatnonzero(m.any(1)), np.flatnonzero(m.any(0))
    return (int(x[0]), int(y[0]), int(x[-1]) + 1, int(y[-1]) + 1) if len(x) else None


# ---------- birleştirme ----------

def birlestir(b, kutu=None, yerine=None):
    """Görünen katmanların üst üste hâli. kutu: yalnız o bölge; yerine: {katman sırası: çizim sürerken onun yerine geçen resim}."""
    x0, y0, x1, y1 = kutu or (0, 0, b.en, b.boy)
    sonuc = None
    for i, k in enumerate(b.katmanlar):
        if not k.gorunur or k.opaklik <= 0:
            continue
        ust = (yerine or {}).get(i, k.im)[y0:y1, x0:x1]
        if sonuc is None and k.opaklik >= 1:
            sonuc = ust.copy()
        else:
            sonuc = ust_uste(np.zeros_like(ust) if sonuc is None else sonuc, ust, k.opaklik)
    return np.zeros((y1 - y0, x1 - x0, 4), np.uint8) if sonuc is None else sonuc


def ust_uste(alt, ust, opaklik=1.0):
    a = ust[..., 3:].astype(np.float32) * (opaklik / 255)
    b = alt[..., 3:].astype(np.float32) / 255 * (1 - a)
    t = a + b
    r = (ust[..., :3] * a + alt[..., :3] * b) / np.maximum(t, 1e-6)
    s = np.empty_like(alt)
    s[..., :3], s[..., 3:] = np.rint(r), np.rint(t * 255)
    s[t[..., 0] <= 0] = 0
    return s


# ---------- seçili pikselleri taşıma ----------

class Yuzen(NamedTuple):
    """Yerinden kaldırılmış pikseller. Tuvalin dışına çıkan parça, taşıma sürdükçe kaybolmaz."""
    taban: np.ndarray   # altta kalan
    im: np.ndarray
    maske: np.ndarray
    x: int
    y: int

    def oturt(self):
        """(resim, seçim) tuval boyunda."""
        a, s = self.taban.copy(), np.zeros(self.taban.shape[:2], bool)
        H, W = s.shape
        h, w = self.maske.shape
        x0, y0, x1, y1 = max(self.x, 0), max(self.y, 0), min(self.x + w, W), min(self.y + h, H)
        if x0 < x1 and y0 < y1:
            p = slice(y0 - self.y, y1 - self.y), slice(x0 - self.x, x1 - self.x)
            t = slice(y0, y1), slice(x0, x1)
            s[t] = self.maske[p]
            a[t] = np.where((self.maske[p] & (self.im[p][..., 3] > 0))[..., None], self.im[p], a[t])
        return dondur(a), dondur(s)


def kaldir(im, secim, kopya=False):
    """Seçili pikselleri (seçim yoksa hepsini) resimden ayırır; kopya: altta aynısı kalır."""
    m = secim if secim is not None else np.ones(im.shape[:2], bool)
    k = kutusu(m)
    if not k:
        return None
    x0, y0, x1, y1 = k
    maske = m[y0:y1, x0:x1].copy()
    parca = np.where(maske[..., None], im[y0:y1, x0:x1], 0).astype(np.uint8)
    return Yuzen(im if kopya else boya(im, m, (0, 0, 0, 0)), parca, maske, x0, y0)


# ---------- bütün tuval ----------

def _hepsine(b, f, en, boy, secim=None):
    return b._replace(en=en, boy=boy, katmanlar=tuple(k._replace(im=dondur(np.ascontiguousarray(f(k.im)))) for k in b.katmanlar), secim=secim)


def cevir(b, is_):
    """Bütün tuval: "yatay", "dikey" ayna; "saga", "sola" 90 derece."""
    f = {"yatay": lambda a: a[:, ::-1], "dikey": lambda a: a[::-1], "saga": lambda a: np.rot90(a, -1), "sola": lambda a: np.rot90(a)}[is_]
    en, boy = (b.boy, b.en) if is_ in ("saga", "sola") else (b.en, b.boy)
    return _hepsine(b, f, en, boy, None if b.secim is None else dondur(np.ascontiguousarray(f(b.secim))))


def tuval_boyu(b, en, boy, x, y):
    """Çizim büyümez; eski tuvalin sol üst köşesi yenisinde (x, y) olur, dışarıda kalan kesilir."""
    def f(a):
        s = np.zeros((boy, en, 4), np.uint8)
        x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + b.en, en), min(y + b.boy, boy)
        if x0 < x1 and y0 < y1:
            s[y0:y1, x0:x1] = a[y0 - y:y1 - y, x0 - x:x1 - x]
        return s
    return _hepsine(b, f, en, boy)


def olcekle(b, en, boy):
    """Çizim yeni boya gerilir; pikseller bulanmaz."""
    return _hepsine(b, lambda a: cv2.resize(a, (en, boy), interpolation=cv2.INTER_NEAREST_EXACT), en, boy)


def renk_degistir(b, eski, yeni):
    """Bütün katmanlarda bir rengin yerine öbürü; saydamlık korunur."""
    e, y = np.array(renk(eski)[:3], np.uint8), renk(yeni)[:3]

    def f(a):
        a = a.copy()
        a[..., :3][(a[..., :3] == e).all(2) & (a[..., 3] > 0)] = y
        return a
    return _hepsine(b, f, b.en, b.boy, b.secim)


def dis_cizgi(im, r):
    """Çizimin dışını bir piksel çevreler."""
    dolu = (im[..., 3] > 0).astype(np.uint8)
    return boya(im, (cv2.dilate(dolu, ARTI) > 0) & (dolu == 0), r)


# ---------- dosya ----------

def png(im, kat=1):
    """PNG baytları; kat: her piksel kaç piksel olsun."""
    t = io.BytesIO()
    Image.fromarray(im if kat == 1 else im.repeat(kat, 0).repeat(kat, 1)).save(t, "PNG")
    return t.getvalue()


def resim_oku(yol_ya_da_bayt):
    """PNG, GIF, WebP ya da başka bir resim -> RGBA; tuvale sığmıyorsa ValueError."""
    kaynak = io.BytesIO(yol_ya_da_bayt) if isinstance(yol_ya_da_bayt, bytes) else yol_ya_da_bayt
    with Image.open(kaynak) as im:
        _boyu_denetle(*im.size)
        return dondur(np.array(im.convert("RGBA")))


def _boyu_denetle(en, boy):
    if not (1 <= en <= EN_COK and 1 <= boy <= EN_COK):
        raise ValueError(f"Resim {en} x {boy} piksel. Piksel çizimi en çok {EN_COK} x {EN_COK} olabilir.")


def yaz(b):
    """Proje dosyasının (.tpx) baytları. Kareler listesi animasyon için ayrıldı; şimdilik tek karedir."""
    t = io.BytesIO()
    with zipfile.ZipFile(t, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("piksel.json", json.dumps({
            "surum": SURUM, "en": b.en, "boy": b.boy, "palet": b.palet, "kareler": [100],
            "katmanlar": [{"ad": k.ad, "gorunur": k.gorunur, "opaklik": k.opaklik, "kareler": [f"{i}-0.png"]} for i, k in enumerate(b.katmanlar)]},
            ensure_ascii=False))
        for i, k in enumerate(b.katmanlar):
            z.writestr(f"{i}-0.png", png(k.im), zipfile.ZIP_STORED)
    return t.getvalue()


def oku(yol):
    try:
        with zipfile.ZipFile(yol) as z:
            v = json.loads(z.read("piksel.json"))
            if v["surum"] > SURUM:
                raise ValueError("Bu dosya Tayf'ın daha yeni bir sürümüyle yapılmış.")
            en, boy = int(v["en"]), int(v["boy"])
            _boyu_denetle(en, boy)
            L = []
            for k in v["katmanlar"][:500]:
                im = resim_oku(z.read(k["kareler"][0]))
                if im.shape != (boy, en, 4):
                    raise KeyError("boy")
                L.append(Kat(str(k["ad"]), im, bool(k["gorunur"]), min(max(float(k["opaklik"]), 0.0), 1.0)))
            palet = tuple(r.lower() for r in v["palet"][:256] if re.fullmatch(r"#[0-9a-fA-F]{6}", r))
            if not L:
                raise KeyError("katmanlar")
            return Belge(en, boy, tuple(L), palet)
    except (zipfile.BadZipFile, KeyError, TypeError, IndexError, json.JSONDecodeError, Image.UnidentifiedImageError) as e:
        raise ValueError(f"{Path(yol).name} bir piksel çizimi değil ya da bozuk.") from e
