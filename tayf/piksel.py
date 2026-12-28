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
from PIL import Image, ImageOps

import dosya

EN_COK = 1024      # tuvalin bir kenarı
EN_BUYUK_FIRCA = 32
PAY = EN_BUYUK_FIRCA  # yol, tuvalin dışında bu kadar daha izlenir: kalın fırçanın ucu içeri taşabilir
SURUM = 3             # 2: birden çok kare. 3: karışım modu, gizli grup. Gerekmeyince küçüğü yazılır, eski Tayf da açar
KARE_COK = 500
BELLEK_COK = 600_000_000  # bütün karelerin pikselleri
KARISIMLAR = {"normal": "Normal", "carpma": "Çarpma", "koyu": "Koyult", "ekran": "Ekran", "acik": "Açıklaştır", "toplama": "Toplama",
              "kaplama": "Kaplama", "yumusak": "Yumuşak ışık", "fark": "Fark"}
KARO_BOY, KARO_COK = 128, 2048  # bir karonun kenarı, setteki karo sayısı
YONLER = {"ileri": "Baştan sona", "geri": "Sondan başa", "gidipgel": "Gidip gel"}
ARTI = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]], np.uint8)


class Kat(NamedTuple):
    ad: str
    im: np.ndarray
    gorunur: bool = True
    opaklik: float = 1.0
    imler: tuple = (None,)  # öbür karelerdeki pikseller, her kare için bir tane; açık karenin yeri None, onunki im'dedir
    karisim: str = "normal"
    grup: int = 0      # Grup.no; 0: grupta değil. Aynı gruptakiler hep art arda durur
    bag: tuple = ()    # her kare için bağ numarası, 0 bağsız. Aynı numaralı kareler birlikte değişir
    karo: bool = False  # karo katmanı: aynı karolar birlikte değişir (pikselkaro.yay)
    kilit: bool = False  # pikselleri değişmez, silinmez; tuvalin boyu değişince o da değişir


class Grup(NamedTuple):
    no: int
    ad: str
    gorunur: bool = True


class Ornek(NamedTuple):
    """Bakarak çizmek için soluk duran resim; çizime karışmaz."""
    im: np.ndarray
    opaklik: float = 0.5
    gorunur: bool = True


class Etiket(NamedTuple):
    """Birlikte oynayan kareler: yürüme, zıplama. ilk ve son içindedir."""
    ad: str
    ilk: int
    son: int
    yon: str = "ileri"


class Belge(NamedTuple):
    """Katmanlar alttan üste dizilir. secim: seçili pikseller (bool dizi) ya da None.
    kareler: her karenin süresi (ms); kare: açık olan. Araçlar yalnız açık kareyi görür."""
    en: int
    boy: int
    katmanlar: tuple
    palet: tuple
    secim: np.ndarray | None = None
    kareler: tuple = (100,)
    kare: int = 0
    etiketler: tuple = ()
    gruplar: tuple = ()
    sinirli: bool = False  # yalnız paletteki renkler kullanılır
    ornek: Ornek | None = None
    karo: tuple = ()     # karonun eni ve boyu; boşsa karo seti yok
    karolar: tuple = ()  # setteki karolar, (boy, en, 4) diziler

    def kat(self, i, **d):
        """i. katmanı değişmiş yeni belge. Açık kareye bağlı kareler de aynı pikselleri alır."""
        L = list(self.katmanlar)
        if "im" in d:
            d["im"] = dondur(d["im"])
            bag = L[i].bag[self.kare] if L[i].bag else 0
            if bag and "imler" not in d:
                d["imler"] = tuple(d["im"] if n == bag and j != self.kare else im for j, (im, n) in enumerate(zip(L[i].imler, L[i].bag)))
        L[i] = L[i]._replace(**d)
        return self._replace(katmanlar=tuple(L))


def dondur(a):
    a.flags.writeable = False
    return a


def bos(en, boy):
    return dondur(np.zeros((boy, en, 4), np.uint8))


ZEMIN = "Zemin"  # yeni çizimin altındaki düz renkli katman


def zeminli(en, boy, palet, renk_="#ffffff"):
    """Altında düz renkli zemini olan boş çizim. Zemin ayrı katmandır: silgi çizimi siler, zemini değil; gizlenince arka saydam olur."""
    z = np.empty((boy, en, 4), np.uint8)
    z[:] = renk(renk_)
    return Belge(en, boy, (Kat(ZEMIN, dondur(z)), Kat("Katman 1", bos(en, boy))), palet)


def duz_zemin(k):
    """Katman, üstüne çizilmemiş zemin mi?"""
    return k.ad == ZEMIN and k.im[0, 0, 3] == 255 and bool((k.im == k.im[0, 0]).all())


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
    """Araçların izlediği bir piksel kalınlığındaki yol. maske() fırçayı, aynayı, seçimi uygular.
    karo: (yana, aşağı) döşenen desende kenardan çıkan çizgi karşı kenardan girer."""

    def __init__(self, en, boy, karo=(False, False)):
        self.en, self.boy, self.karo = en, boy, karo
        self.temizle()

    def temizle(self):
        self.a = np.zeros((self.boy + 2 * PAY, self.en + 2 * PAY), np.int32)  # her pikselden kaç kez geçildi
        self.son = []

    def _ekle(self, p, n):
        x, y = (p[0] % self.en if self.karo[0] else p[0]) + PAY, (p[1] % self.boy if self.karo[1] else p[1]) + PAY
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
        self._yerlestir(m, x0, y0)

    def kirik(self, L, kapali=False, dolu=False):
        """Noktaları sırayla birleştiren düz çizgiler; kapali: son nokta ilkine bağlanır."""
        self.temizle()
        if dolu and len(L) > 2:
            x0, y0 = min(p[0] for p in L), min(p[1] for p in L)
            self._yerlestir(cokgen([(x - x0, y - y0) for x, y in L], max(p[0] for p in L) - x0 + 1, max(p[1] for p in L) - y0 + 1), x0, y0)
        if len(L) == 1:
            self.noktalar(L)
        for a, b in zip(L, [*L[1:], *(L[:1] if kapali else ())]):
            self.noktalar(cizgi(a, b))

    def _yerlestir(self, m, x0, y0):
        h, w = m.shape
        if any(self.karo):
            for eksen, bas, n in ((1, x0, self.en), (0, y0, self.boy)):
                if self.karo[eksen == 0]:
                    m = katla(m, eksen, bas, n)
            x0, y0 = 0 if self.karo[0] else x0, 0 if self.karo[1] else y0
            h, w = m.shape
        X0, Y0 = x0 + PAY, y0 + PAY
        kx, ky, sx, sy = max(0, -X0), max(0, -Y0), min(w, self.a.shape[1] - X0), min(h, self.a.shape[0] - Y0)
        if kx < sx and ky < sy:
            self.a[Y0 + ky:Y0 + sy, X0 + kx:X0 + sx] = m[ky:sy, kx:sx]

    def maske(self, boy=1, yuvarlak=False, ayna_x=None, ayna_y=None, secim=None):
        m = (self.a > 0).astype(np.uint8)
        if boy > 1:
            u = boy - 1 - boy // 2
            m = cv2.dilate(m, firca_kalibi(boy, yuvarlak), anchor=(u, u))
        m = katla(m > 0, 1, -PAY, self.en) if self.karo[0] else m[:, PAY:-PAY] > 0
        m = katla(m, 0, -PAY, self.boy) if self.karo[1] else m[PAY:-PAY]
        return sinirla(aynala(m, ayna_x, ayna_y), secim)


def katla(m, eksen, bas, n):
    """bas'tan başlayan maskeyi n piksellik döşemeye sarar: dışarıda kalan karşı kenardan girer."""
    m = m if eksen else m.T
    s, i = np.zeros((len(m), n), bool), 0
    while i < m.shape[1]:
        x = (bas + i) % n
        k = min(n - x, m.shape[1] - i)
        s[:, x:x + k] |= m[:, i:i + k]
        i += k
    return s if eksen else s.T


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


def benzer(im, x, y, tolerans=0, bitisik=True, karo=(False, False)):
    """(x, y) pikselinin rengindeki alan; bitisik: yalnız kenardan değenler. karo: karşı kenarlar da değer."""
    a = im[y, x].astype(np.int16)
    fark = np.abs(im.astype(np.int16) - a).max(2)
    saydam = im[..., 3] == 0  # saydamın rengi önemsiz
    m = saydam if a[3] == 0 else (fark <= tolerans) & ~saydam
    if bitisik:
        n = cv2.connectedComponents(m.astype(np.uint8), connectivity=4)[1]
        esler = [(n[:, 0], n[:, -1])] * karo[0] + [(n[0], n[-1])] * karo[1]
        secili, once = {int(n[y, x])}, 0
        while esler and len(secili) != once:
            once = len(secili)
            for a, b in (e for u, v in esler for e in ((u, v), (v, u))):
                secili.update(np.unique(b[np.isin(a, list(secili)) & (b > 0)]).tolist())
        m = np.isin(n, list(secili)) if len(secili) > 1 else n == n[y, x]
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
        if not gorunur(b, k) or k.opaklik <= 0:
            continue
        ust = (yerine or {}).get(i, k.im)[y0:y1, x0:x1]
        if sonuc is None and k.opaklik >= 1:
            sonuc = ust.copy()
        else:
            sonuc = np.zeros_like(ust) if sonuc is None else sonuc
            dolu = kutusu(ust[..., 3] > 0)  # boş yerler hesaba girmez
            if dolu:
                a, c, d, e = dolu
                sonuc[c:e, a:d] = ust_uste(sonuc[c:e, a:d], ust[c:e, a:d], k.opaklik, k.karisim)
            sonuc[sonuc[..., 3] == 0] = 0
    return np.zeros((y1 - y0, x1 - x0, 4), np.uint8) if sonuc is None else sonuc


def gorunur(b, k):
    """Katman ve varsa grubu açık."""
    return k.gorunur and all(g.gorunur for g in b.gruplar if g.no == k.grup)


def _karistir(a, u, kip):
    """a: alttaki, u: üstteki renk; ikisi de 0 ile 1 arası."""
    return (a * u if kip == "carpma" else np.minimum(a, u) if kip == "koyu" else a + u - a * u if kip == "ekran" else np.maximum(a, u) if kip == "acik"
            else np.minimum(a + u, 1) if kip == "toplama" else np.where(a <= 0.5, 2 * a * u, 1 - 2 * (1 - a) * (1 - u)) if kip == "kaplama"
            else (1 - 2 * u) * a * a + 2 * u * a if kip == "yumusak" else np.abs(a - u))


def ust_uste(alt, ust, opaklik=1.0, karisim="normal"):
    a = ust[..., 3:].astype(np.float32) * (opaklik / 255)
    b = alt[..., 3:].astype(np.float32) / 255 * (1 - a)
    t = a + b
    if karisim != "normal":  # altı saydam olan yerde üstün kendi rengi kalır
        ort = alt[..., 3:].astype(np.float32) / 255
        ust = ust[..., :3] * (1 - ort) + ort * 255 * _karistir(alt[..., :3].astype(np.float32) / 255, ust[..., :3].astype(np.float32) / 255, karisim)
    r = (ust[..., :3] * a + alt[..., :3] * b) / np.maximum(t, 1e-6)
    s = np.empty_like(alt)
    s[..., :3], s[..., 3:] = np.rint(r), np.rint(t * 255)
    s[t[..., 0] <= 0] = 0
    return s


# ---------- kareler ----------

def tum(b, k):
    """Katmanın bütün karelerdeki pikselleri."""
    return (*k.imler[:b.kare], k.im, *k.imler[b.kare + 1:])


def _dagit(b, imler, kareler, kare, baglar=lambda t: t):
    """imler: her katman için kare kare pikseller; baglar: bağ numaralarının yeni dizilişi."""
    return b._replace(kareler=tuple(kareler), kare=kare, katmanlar=tuple(
        k._replace(im=L[kare], imler=(*L[:kare], None, *L[kare + 1:]), bag=k.bag and tuple(baglar(k.bag))) for k, L in zip(b.katmanlar, imler)))


def kareye(b, j):
    """j. kare açık."""
    return b if j == b.kare else _dagit(b, [tum(b, k) for k in b.katmanlar], b.kareler, j)


def bellek(b):
    """Farklı resimlerin tuttuğu bayt; aynı resmi paylaşan kareler bir kez sayılır."""
    return sum({id(im): im.nbytes for k in b.katmanlar for im in tum(b, k)}.values())


def _sigar(b, n, bayt):
    if len(b.kareler) + n > KARE_COK:
        raise ValueError(f"Bir çizimde en çok {KARE_COK} kare olabilir.")
    if bellek(b) + bayt > BELLEK_COK:
        raise ValueError("Çizim çok büyüdü, bu kadar kare belleğe sığmaz. Tuvali küçült ya da kare sil.")


def kare_ekle(b, ilk, son, kopya=True):
    """ilk..son karelerinin kopyasını ya da bir boş kareyi son'un arkasına koyar; yenilerin ilki açılır."""
    n = son - ilk + 1 if kopya else 1
    _sigar(b, n, 0)
    bosluk = bos(b.en, b.boy)
    L = []
    for k in b.katmanlar:
        t = tum(b, k)
        L.append((*t[:son + 1], *(t[ilk:son + 1] if kopya else (k.im if duz_zemin(k) else bosluk,)), *t[son + 1:]))
    sureler = b.kareler[ilk:son + 1] if kopya else (b.kareler[son],)
    e = tuple(x._replace(ilk=x.ilk + n * (x.ilk > son), son=x.son + n * (x.son >= son)) for x in b.etiketler)
    return _dagit(b, L, (*b.kareler[:son + 1], *sureler, *b.kareler[son + 1:]), son + 1,
                  lambda t: (*t[:son + 1], *(0,) * n, *t[son + 1:]))._replace(etiketler=e)


def kare_sil(b, ilk, son):
    n = son - ilk + 1
    if n >= len(b.kareler):
        raise ValueError("Son kare silinmez.")
    e = []
    for x in b.etiketler:
        a, z = (q if q < ilk else max(q - n, ilk - bitis) for q, bitis in ((x.ilk, 0), (x.son, 1)))
        if a <= z:
            e.append(x._replace(ilk=a, son=z))
    L = [(*tum(b, k)[:ilk], *tum(b, k)[son + 1:]) for k in b.katmanlar]
    kare = b.kare if b.kare < ilk else max(b.kare - n, ilk)
    kareler = b.kareler[:ilk] + b.kareler[son + 1:]
    return _dagit(b, L, kareler, min(kare, len(kareler) - 1), lambda t: t[:ilk] + t[son + 1:])._replace(etiketler=tuple(e))


def kare_sirala(b, sira):
    """sira: karelerin yeni dizilişi. Açık kare aynı kalır, etiketler yerinde durur."""
    return _dagit(b, [tuple(tum(b, k)[i] for i in sira) for k in b.katmanlar], [b.kareler[i] for i in sira], list(sira).index(b.kare), lambda t: [t[i] for i in sira])


def kare_tasi(b, ilk, son, hedef):
    """ilk..son'u, şimdi hedef'te duran karenin önüne alır; hedef kare sayısıysa sona."""
    if ilk <= hedef <= son + 1:
        return b
    L = [i for i in range(len(b.kareler)) if not ilk <= i <= son]
    y = hedef if hedef < ilk else hedef - (son - ilk + 1)
    return kare_sirala(b, L[:y] + list(range(ilk, son + 1)) + L[y:])


def kare_sure(b, ilk, son, ms):
    ms = min(max(int(ms), 10), 60000)
    return b._replace(kareler=tuple(ms if ilk <= i <= son else x for i, x in enumerate(b.kareler)))


def kare_bagla(b, i, ilk, son):
    """i. katman ilk..son karelerinde açık karedeki pikselleri alır; sonra birine çizmek hepsini değiştirir."""
    k = b.katmanlar[i]
    bag = k.bag or (0,) * len(b.kareler)
    no = max(bag) + 1
    L = [k.im if ilk <= j <= son else im for j, im in enumerate(tum(b, k))]
    L[b.kare] = None
    return b.kat(i, bag=tuple(no if ilk <= j <= son else n for j, n in enumerate(bag)), imler=tuple(L))


def kare_coz(b, i, ilk, son):
    """Bağı kaldırır; pikseller olduğu gibi kalır."""
    bag = tuple(0 if ilk <= j <= son else n for j, n in enumerate(b.katmanlar[i].bag))
    return b.kat(i, bag=bag if any(bag) else ())


def uydur(b, k):
    """Yeni katmana, açık kare dışındakilerde boş piksel verir."""
    n = len(b.kareler)
    if len(k.imler) == n:
        return k
    a = bos(b.en, b.boy)
    return k._replace(bag=(), imler=tuple(None if i == b.kare else a for i in range(n)))


def katman_birlestir(b, i):
    """i. katmanı bütün karelerde altındakine ekler."""
    iki, L, biten = b._replace(katmanlar=b.katmanlar[i - 1:i + 1]), [], {}
    alt = b.katmanlar[i - 1]
    for j, k in enumerate(zip(tum(b, alt), tum(b, b.katmanlar[i]))):
        k = tuple(map(id, k))
        if k not in biten:  # aynı görünen kareler yine tek resmi paylaşsın
            biten[k] = dondur(birlestir(kareye(iki, j)))
        L.append(biten[k])
    bag = alt.bag if len({(n, id(im)) for n, im in zip(alt.bag, L) if n}) == len({n for n in alt.bag if n}) else ()  # içeriği ayrılan kareler bağlı kalmaz
    k = Kat(alt.ad, L[b.kare], imler=(*L[:b.kare], None, *L[b.kare + 1:]), karisim=alt.karisim, grup=alt.grup, bag=bag, karo=alt.karo)
    return b._replace(katmanlar=(*b.katmanlar[:i - 1], k, *b.katmanlar[i + 1:]))


# ---------- katman grupları ----------

def gruplari_duzelt(b):
    """Boşalan grubu atar; öbeğinden kopmuş katmanı gruptan çıkarır."""
    if not b.gruplar and not any(k.grup for k in b.katmanlar):
        return b
    adlar, bitti, once, L = {g.no for g in b.gruplar}, set(), 0, []
    for k in b.katmanlar:
        no = k.grup if k.grup in adlar and k.grup not in bitti else 0
        if once and no != once:
            bitti.add(once)
        once = no
        L.append(k if no == k.grup else k._replace(grup=no))
    var = {k.grup for k in L}
    if var >= adlar and all(x is y for x, y in zip(L, b.katmanlar)):
        return b
    return b._replace(katmanlar=tuple(L), gruplar=tuple(g for g in b.gruplar if g.no in var))


def grupla(b, i, ad):
    """i. katmandan yeni grup."""
    no = max((g.no for g in b.gruplar), default=0) + 1
    L = list(b.katmanlar)
    eski = L[i].grup
    if eski and i and i + 1 < len(L) and L[i - 1].grup == L[i + 1].grup == eski:  # ortasından çıkan katman grubu bölmesin
        ust = max(j for j, k in enumerate(L) if k.grup == eski)
        L.insert(ust, L.pop(i))
        i = ust
    L[i] = L[i]._replace(grup=no)
    return gruplari_duzelt(b._replace(katmanlar=tuple(L), gruplar=(*b.gruplar, Grup(no, ad)))), i


def grup_dagit(b, no):
    return b._replace(gruplar=tuple(g for g in b.gruplar if g.no != no), katmanlar=tuple(k._replace(grup=0) if k.grup == no else k for k in b.katmanlar))


def kat_tasi(b, i, yon):
    """(belge, katmanın yeni sırası). Grubun kenarında bir adım gruba girer ya da çıkar, sıra değişmez."""
    L, j = list(b.katmanlar), i + yon
    k, komsu = L[i], L[j].grup if 0 <= j < len(L) else 0
    if k.grup and komsu != k.grup:
        L[i], j = k._replace(grup=0), i
    elif komsu and not k.grup:
        L[i], j = k._replace(grup=komsu), i
    elif 0 <= j < len(L):
        L[i], L[j] = L[j], L[i]
    else:
        return b, i
    return gruplari_duzelt(b._replace(katmanlar=tuple(L))), j


def grup_tasi(b, no, yon):
    """Bütün grubu bir üstteki ya da alttaki katmanın veya grubun ötesine alır."""
    L = list(b.katmanlar)
    yer = [i for i, k in enumerate(L) if k.grup == no]
    a, z = yer[0], yer[-1] + 1
    j = z if yon > 0 else a - 1
    if not 0 <= j < len(L):
        return b
    n = sum(k.grup == L[j].grup for k in L) if L[j].grup else 1
    L = L[:a] + L[z:z + n] + L[a:z] + L[z + n:] if yon > 0 else L[:a - n] + L[a:z] + L[a - n:a] + L[z:]
    return b._replace(katmanlar=tuple(L))


def oynatma(b, etiket=None):
    """Oynarken karelerin sırası; başa dönünce aynı kare iki kez görünmez."""
    L = list(range(etiket.ilk, etiket.son + 1)) if etiket else list(range(len(b.kareler)))
    yon = etiket.yon if etiket else "ileri"
    return L[::-1] if yon == "geri" else L + L[-2:0:-1] if yon == "gidipgel" else L


def ayni_is(a, b):
    """Kaydedilecek bir fark yok: yalnız açık kare ya da seçim değişmiş olabilir."""
    return (a.palet is b.palet and a.kareler == b.kareler and a.etiketler == b.etiketler and a.gruplar == b.gruplar and a.sinirli == b.sinirli
            and a.ornek is b.ornek and a.karo == b.karo and a.karolar is b.karolar and len(a.katmanlar) == len(b.katmanlar)
            and (a.katmanlar is b.katmanlar or all(
                x.ad == y.ad and x.gorunur == y.gorunur and x[3] == y[3] and x[5:] == y[5:] and all(p is q for p, q in zip(tum(a, x), tum(b, y)))
                for x, y in zip(a.katmanlar, b.katmanlar))))


def dolu_alan(b):
    """Görünen katmanlarda, karelerin herhangi birinde dolu olan pikseller."""
    m = np.zeros((b.boy, b.en), bool)
    for im in {id(im): im for k in b.katmanlar if gorunur(b, k) and k.opaklik > 0 for im in tum(b, k)}.values():
        m |= im[..., 3] > 0
    return m


def kareli(resimler, sureler, ad, palet):
    """Kare kare resimlerden tek katmanlı çizim."""
    h, w = resimler[0].shape[:2]
    return Belge(w, h, (Kat(ad, resimler[0], imler=(None, *resimler[1:])),), palet, kareler=tuple(sureler))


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
    yeni = {}  # aynı resmi paylaşan kareler yine paylaşsın

    def g(im):
        if im is not None and id(im) not in yeni:
            yeni[id(im)] = dondur(np.ascontiguousarray(f(im)))
        return im if im is None else yeni[id(im)]
    return b._replace(en=en, boy=boy, secim=secim, katmanlar=tuple(k._replace(im=g(k.im), imler=tuple(map(g, k.imler))) for k in b.katmanlar))


def cevir(b, is_):
    """Bütün tuval: "yatay", "dikey" ayna; "saga", "sola" 90 derece."""
    f = {"yatay": lambda a: a[:, ::-1], "dikey": lambda a: a[::-1], "saga": lambda a: np.rot90(a, -1), "sola": lambda a: np.rot90(a)}[is_]
    en, boy = (b.boy, b.en) if is_ in ("saga", "sola") else (b.en, b.boy)
    return _hepsine(b, f, en, boy, None if b.secim is None else dondur(np.ascontiguousarray(f(b.secim))))


def dose(b, dx, dy):
    """Deseni kaydırır; dışarı çıkan karşı kenardan girer. Yarım kaydırınca ek yeri ortaya gelir."""
    return _hepsine(b, lambda a: np.roll(a, (dy, dx), (0, 1)), b.en, b.boy, None if b.secim is None else dondur(np.roll(b.secim, (dy, dx), (0, 1))))


def tuval_boyu(b, en, boy, x, y):
    """Çizim büyümez; eski tuvalin sol üst köşesi yenisinde (x, y) olur, dışarıda kalan kesilir."""
    def f(a):
        s = np.zeros((boy, en, 4), np.uint8)
        x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + b.en, en), min(y + b.boy, boy)
        if x0 < x1 and y0 < y1:
            s[y0:y1, x0:x1] = a[y0 - y:y1 - y, x0 - x:x1 - x]
        return s
    yeni = _hepsine(b, f, en, boy)
    for i, k in enumerate(b.katmanlar):
        if duz_zemin(k) and all(duz_zemin(k._replace(im=im)) for im in tum(b, k)):  # zemin yeni boyu da doldurur
            doldur = {id(im): dondur(np.full((boy, en, 4), im[0, 0], np.uint8)) for im in tum(b, k)}
            yeni = yeni.kat(i, im=doldur[id(k.im)], imler=tuple(im if im is None else doldur[id(im)] for im in k.imler))
    return yeni


def olcekle(b, en, boy):
    """Çizim yeni boya gerilir; pikseller bulanmaz."""
    return _hepsine(b, lambda a: cv2.resize(a, (en, boy), interpolation=cv2.INTER_NEAREST_EXACT), en, boy)


def renk_degistir(b, eski, yeni):
    """Kilitli olmayan bütün katmanlarda ve karelerde bir rengin yerine öbürü; saydamlık korunur."""
    e, y = np.array(renk(eski)[:3], np.uint8), renk(yeni)[:3]

    def f(a):
        a = a.copy()
        a[..., :3][(a[..., :3] == e).all(2) & (a[..., 3] > 0)] = y
        return a
    s = _hepsine(b, f, b.en, b.boy, b.secim)
    return s._replace(katmanlar=tuple(o if o.kilit else k for k, o in zip(s.katmanlar, b.katmanlar)), karolar=tuple(dondur(f(k)) for k in b.karolar))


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
        return dondur(np.array(ImageOps.exif_transpose(im).convert("RGBA")))


def kareleri_oku(yol):
    """Hareketli GIF, PNG ya da WebP -> (kareler, süreleri ms). Hareketsiz resim tek karedir."""
    L, sureler = [], []
    with Image.open(yol) as im:
        _boyu_denetle(*im.size)
        n = getattr(im, "n_frames", 1)
        if n > KARE_COK or n * im.size[0] * im.size[1] * 4 > BELLEK_COK:
            raise ValueError(f"Bu dosyada {n} kare var, hepsi belleğe sığmaz." if n <= KARE_COK else f"Bu dosyada {n} kare var. En çok {KARE_COK} kare açılır.")
        for i in range(n):
            im.seek(i)
            a = np.array((im if n > 1 else ImageOps.exif_transpose(im)).convert("RGBA"))
            L.append(L[-1] if L and np.array_equal(a, L[-1]) else dondur(a))
            sureler.append(min(max(int(im.info.get("duration") or 100), 10), 60000))
    return L, sureler


def gif(b, etiket=None, kat=1):
    """(GIF baytları, renkler azaldı mı). 255 renge kadar hepsi aynen kalır; GIF'te yarı saydam piksel olmaz."""
    sira = oynatma(b, etiket)
    kareler = {j: birlestir(kareye(b, j)) for j in set(sira)}
    renkler = np.unique(np.concatenate([np.unique(_sayi(a)[a[..., 3] > 127]) for a in kareler.values()]))
    azaldi = len(renkler) > 255
    if azaldi:
        ornek = np.concatenate([a[a[..., 3] > 127][:, :3][::max(1, a.size // 4 // 40000)] for a in kareler.values()])
        q = Image.fromarray(ornek[None]).quantize(255, Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
        palet = q.getpalette()[:765]
    else:
        palet = np.stack([renkler >> 16, renkler >> 8 & 255, renkler & 255], 1).ravel().tolist()
    palet += [0] * (768 - len(palet))
    es = Image.new("P", (1, 1))
    es.putpalette(palet[:765] + palet[:3])  # saydamın yerine hiçbir renk düşmesin
    resimler = {}
    for j, a in kareler.items():
        d = np.array(Image.fromarray(a[..., :3].copy()).quantize(palette=es, dither=Image.Dither.NONE)) if azaldi else np.searchsorted(renkler, _sayi(a))
        d = np.where(a[..., 3] > 127, np.where(d == 255, 0, d) if azaldi else d, 255).astype(np.uint8)
        im = resimler[j] = Image.fromarray(d.repeat(kat, 0).repeat(kat, 1), "P")
        im.putpalette(palet)
        im.info["transparency"] = 255
    # GIF süreyi yüzde bir saniyeyle sayar; yuvarlama birikmesin
    son = np.rint(np.cumsum([b.kareler[j] for j in sira]) / 10).astype(int)
    sureler = [max(2, int(x)) * 10 for x in np.diff(son, prepend=0)]
    t = io.BytesIO()
    L = [resimler[j] for j in sira]
    L[0].save(t, "GIF", save_all=True, append_images=L[1:], duration=sureler if len(L) > 1 else sureler[0], loop=0, disposal=2, transparency=255, optimize=False)
    return t.getvalue(), azaldi


def hareketli(b, uzanti, etiket=None, kat=1):
    """Hareketli PNG (.png) ya da WebP (.webp) baytları: renkler ve yarı saydamlık kayıpsız."""
    sira, resimler = oynatma(b, etiket), {}
    for j in set(sira):
        a = birlestir(kareye(b, j))
        resimler[j] = Image.fromarray(a if kat == 1 else a.repeat(kat, 0).repeat(kat, 1))
    L, sureler, t = [resimler[j] for j in sira], [b.kareler[j] for j in sira], io.BytesIO()
    ek = dict(save_all=True, append_images=L[1:], duration=sureler if len(L) > 1 else sureler[0], loop=0)
    if uzanti == ".webp":
        L[0].save(t, "WEBP", lossless=True, exact=True, quality=60, method=4, **ek)
    else:
        L[0].save(t, "PNG", disposal=1, blend=0, **ek)
    return t.getvalue()


def _sayi(a):
    a = a.astype(np.int32)
    return a[..., 0] << 16 | a[..., 1] << 8 | a[..., 2]


def _boyu_denetle(en, boy):
    if not (1 <= en <= EN_COK and 1 <= boy <= EN_COK):
        raise ValueError(f"Resim {en} x {boy} piksel. Piksel çizimi en çok {EN_COK} x {EN_COK} olabilir.")


def yaz(b, film=b""):
    """Proje dosyasının (.tpx) baytları. Kareler arasında aynı kalan resim bir kez yazılır.
    film: çizim videosunun adımları (pikselfilm); None: saklanmasın."""
    t, adlar = io.BytesIO(), {}
    with zipfile.ZipFile(t, "w", zipfile.ZIP_DEFLATED) as z:
        katmanlar = []
        for i, k in enumerate(b.katmanlar):
            L = []
            for j, im in enumerate(tum(b, k)):
                if id(im) not in adlar:
                    adlar[id(im)] = f"{i}-{j}.png"
                    z.writestr(f"{i}-{j}.png", png(im), zipfile.ZIP_STORED)
                L.append(adlar[id(im)])
            katmanlar.append({"ad": k.ad, "gorunur": k.gorunur, "opaklik": k.opaklik, "kareler": L, "karisim": k.karisim, "grup": k.grup, "bag": k.bag, "karo": k.karo, "kilit": k.kilit})
        if film or film is None:
            z.writestr("film.yok" if film is None else "film.bin", film or b"", zipfile.ZIP_STORED)
        if b.karolar:
            z.writestr("karolar.png", png(np.concatenate(b.karolar)), zipfile.ZIP_STORED)
        if b.ornek:
            z.writestr("ornek.png", png(b.ornek.im), zipfile.ZIP_STORED)
        yeni = any(k.karisim != "normal" for k in b.katmanlar) or not all(g.gorunur for g in b.gruplar)
        z.writestr("piksel.json", json.dumps({
            "gruplar": [g._asdict() for g in b.gruplar], "sinirli": b.sinirli, "karo": b.karo,
            "ornek": {"opaklik": b.ornek.opaklik, "gorunur": b.ornek.gorunur} if b.ornek else None,
            "surum": 3 if yeni else 2 if len(b.kareler) > 1 else 1, "en": b.en, "boy": b.boy, "palet": b.palet, "kareler": b.kareler, "kare": b.kare,
            "etiketler": [e._asdict() for e in b.etiketler], "katmanlar": katmanlar}, ensure_ascii=False))
    return t.getvalue()


def oku(yol):
    try:
        with zipfile.ZipFile(yol) as z:
            v = json.loads(z.read("piksel.json"))
            if v["surum"] > SURUM:
                raise ValueError("Bu dosya Tayf'ın daha yeni bir sürümüyle yapılmış.")
            en, boy = int(v["en"]), int(v["boy"])
            _boyu_denetle(en, boy)
            kareler = tuple(min(max(int(x), 10), 60000) for x in v["kareler"][:KARE_COK]) or (100,)
            n, resimler, L = len(kareler), {}, []
            kare = min(max(int(v.get("kare", 0)), 0), n - 1)
            for k in v["katmanlar"][:500]:
                for ad in k["kareler"][:n]:
                    if ad not in resimler:
                        if (len(resimler) + 1) * en * boy * 4 > 2 * BELLEK_COK:
                            raise ValueError("Bu çizim belleğe sığmayacak kadar büyük.")
                        im = resimler[ad] = resim_oku(z.read(ad))
                        if im.shape != (boy, en, 4):
                            raise KeyError("boy")
                imler = [resimler[k["kareler"][j]] for j in range(n)]
                bag = tuple(max(int(x), 0) for x in k.get("bag", ()))
                L.append(Kat(str(k["ad"]), imler[kare], bool(k["gorunur"]), min(max(float(k["opaklik"]), 0.0), 1.0),
                             (*imler[:kare], None, *imler[kare + 1:]), k["karisim"] if k.get("karisim") in KARISIMLAR else "normal",
                             int(k.get("grup", 0)), bag if len(bag) == n and any(bag) else (), bool(k.get("karo")), bool(k.get("kilit"))))
            palet = tuple(r.lower() for r in v["palet"][:256] if re.fullmatch(r"#[0-9a-fA-F]{6}", r))
            if not L:
                raise KeyError("katmanlar")
            etiketler = tuple(Etiket(str(e["ad"])[:60], int(e["ilk"]), int(e["son"]), e["yon"] if e["yon"] in YONLER else "ileri")
                              for e in v.get("etiketler", ())[:KARE_COK] if 0 <= int(e["ilk"]) <= int(e["son"]) < n)
            gruplar = {int(g["no"]): Grup(int(g["no"]), str(g["ad"])[:60], bool(g["gorunur"])) for g in v.get("gruplar", ()) if int(g["no"]) > 0}
            o = v.get("ornek")
            if o:
                o = Ornek(resim_oku(z.read("ornek.png")), min(max(float(o["opaklik"]), 0.0), 1.0), bool(o["gorunur"]))
            karo, karolar = tuple(int(x) for x in v.get("karo") or ()), ()
            if karo and not (len(karo) == 2 and all(1 <= x <= KARO_BOY for x in karo)):
                raise KeyError("karo")
            if karo and "karolar.png" in z.namelist():
                with Image.open(io.BytesIO(z.read("karolar.png"))) as im:
                    if im.width != karo[0] or im.height % karo[1] or im.height > KARO_COK * karo[1]:
                        raise KeyError("karolar")
                    a = np.array(im.convert("RGBA"))
                karolar = tuple(dondur(a[y:y + karo[1]].copy()) for y in range(0, len(a), karo[1]))
            return gruplari_duzelt(Belge(en, boy, tuple(L), palet, None, kareler, kare, etiketler, tuple(gruplar.values()), bool(v.get("sinirli")) and bool(palet), o,
                                         karo, karolar))
    except (zipfile.BadZipFile, KeyError, TypeError, IndexError, json.JSONDecodeError, Image.UnidentifiedImageError) as e:
        raise ValueError(f"{Path(yol).name} bir piksel çizimi değil ya da bozuk.") from e
