# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Tepegöz'ün kare hesapları: rengi değiştirme, görüntüyü çerçeveye yerleştirme, yavaş yakınlaşma ve klipler arası geçişler. Kareler BGRX uint8."""
import math
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache

import cv2
import numpy as np

import islem

GECISLER = {"yok": "Yok", "erime": "Erime", "siyah": "Siyahtan geçiş", "beyaz": "Beyazdan geçiş", "kay": "Kayma", "yukari": "Yukarı itme", "sil": "Silinme", "kapi": "Ortadan açılma", "daire": "Daire açılması", "saat": "Saat ibresi",
            "yakin": "Yakınlaşma", "firil": "Fırıl dönme", "bulanik": "Bulanıklaşma", "piksel": "Karelenme", "isik": "Işık patlaması", "parlak": "Parlaktan erime"}
SIGDIRMALAR = {"sigdir": "Tamamı görünsün", "doldur": "Çerçeveyi doldursun", "bulanik": "Kenarlar bulanık dolsun"}
HAREKETLER = {"yok": "Yok", "yakinlas": "Yavaşça yakınlaş", "uzaklas": "Yavaşça uzaklaş", "saga": "Sağa süzül", "sola": "Sola süzül"}
RENKLER = ("isik", "kontrast", "sicaklik", "doygunluk")
GORUNUMLER = {"Özgün": (0, 0, 0, 0), "Canlı": (5, 15, 0, 35), "Sıcak": (5, 5, 35, 10), "Soğuk": (0, 8, -35, -5), "Sinema": (-8, 28, 12, -18), "Soluk": (15, -30, 8, -25), "Siyah beyaz": (0, 20, 0, -100)}
YAKIN = 0.18  # yavaş hareketin büyütmesi


@lru_cache(32)
def _tablo(isik, kontrast, sicaklik):
    """Kanal kanal 256 değerlik tablo, BGRX."""
    x = np.arange(256) / 255
    y = x ** (2 ** (-isik / 100))
    k = kontrast / 100
    y = np.where(k >= 0, y + k * (y - 0.5) * 4 * y * (1 - y) * 1.2, 0.5 + (y - 0.5) * (1 + k * 0.6))  # artarken S eğrisi: uçlar kırpılmaz
    s = sicaklik / 100 * 0.22
    t = np.stack([y * (1 - s), y, y * (1 + s), x], 1)
    return (np.clip(t, 0, 1) * 255 + 0.5).astype(np.uint8)[:, None].reshape(256, 1, 4)


SERIT = ThreadPoolExecutor(4, "video-serit")


def seritle(f, im, maske=False):
    """Noktaları birbirinden bağımsız işlenen kareyi yatay şeritlere bölüp aynı anda işler; sonuç f(im) ile aynıdır. maske: f, (tek kanal, kare) verir."""
    h, n = im.shape[0], 8
    if im.size < 1 << 20:
        return f(im)
    y, a = np.empty_like(im), np.empty(im.shape[:2], np.uint8) if maske else None

    def serit(i):
        r = slice(i * h // n, (i + 1) * h // n)
        if maske:
            a[r], y[r] = f(im[r])
        else:
            y[r] = f(im[r])
    list(SERIT.map(serit, range(n)))
    return (a, y) if maske else y


def renk(im, isik, kontrast, sicaklik, doygunluk):
    if isik or kontrast or sicaklik:
        im = cv2.LUT(im, _tablo(isik, kontrast, sicaklik))
    if doygunluk:
        d = 1 + doygunluk / 100
        m = np.zeros((4, 4), np.float32)
        m[:3, :3] = np.eye(3) * d + (1 - d) * np.array([0.0722, 0.7152, 0.2126])
        m[3, 3] = 1
        im = seritle(lambda x: cv2.transform(x, m), im)
    return im


KANALLAR = {"rgb": "Bütün renkler", "r": "Kırmızı", "g": "Yeşil", "b": "Mavi"}
BOLGELER = {"golge": "Gölgeler", "orta": "Orta tonlar", "parlak": "Parlaklar"}


@lru_cache(32)
def _ince_tablo(egri, denge):
    """Eğrilerin ve renk dengesinin birlikte 256 değerlik tablosu, BGRX. egri, denge: _anahtari()'nın verdiği."""
    x = np.arange(256) / 255
    t = np.repeat(x[:, None], 3, 1)
    for bolge, ton, miktar, isik in denge:
        r = math.radians(ton)
        v = np.array([math.cos(r - a * 2 * math.pi / 3) for a in (2, 1, 0)]) * miktar * 0.002 + isik * 0.002  # mavi, yeşil, kırmızı
        agirlik = {"golge": (1 - t) ** 2, "orta": 4 * t * (1 - t), "parlak": t ** 2}[bolge]
        t = np.clip(t + v * agirlik, 0, 1)
    e = dict(egri)
    for i, ad in enumerate("bgr"):
        for n in (e.get(ad), e.get("rgb")):
            if n:
                t[:, i] = np.clip(islem.egri_deger(n, t[:, i]), 0, 1)
    return (np.column_stack([t, x]) * 255 + 0.5).astype(np.uint8).reshape(256, 1, 4)


BANTLAR = {"kirmizi": ("Kırmızı", 0), "turuncu": ("Turuncu", 30), "sari": ("Sarı", 60), "yesil": ("Yeşil", 120), "turkuaz": ("Camgöbeği", 180), "mavi": ("Mavi", 240), "mor": ("Mor", 270), "pembe": ("Macenta", 300)}
BANT_AYAR = ("Ton", "Doygunluk", "Parlaklık")  # bant: {renk: [ton, doygunluk, parlaklık]}, hepsi -100 ile 100 arası


@lru_cache(1)
def _bant_paylari():
    """Her (Cr, Cb) ikilisi için: açısı (derece), renk miktarı ve sekiz rengin her birinden payı. Renksiz yerlerde pay sıfıra iner."""
    ton = np.array([t // 2 for _, t in BANTLAR.values()], np.uint8)
    hsv = np.stack([ton, np.full(8, 255, np.uint8), np.full(8, 255, np.uint8)], 1)[None]
    c = cv2.cvtColor(cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR), cv2.COLOR_BGR2YCrCb)[0].astype(np.float64) - 128
    y, x = np.mgrid[-128:128, -128:128]
    aci = np.degrees(np.arctan2(y, x)) % 360
    r = np.hypot(y, x)
    renkli = np.clip((r - 3) / 15, 0, 1)
    merkez = np.degrees(np.arctan2(c[:, 1], c[:, 2])) % 360
    return aci, r, [np.interp(aci, merkez, np.eye(8)[i], period=360) * renkli for i in range(8)]


@lru_cache(16)
def _bant_tablosu(bant):
    """Her (Cr, Cb) ikilisindeki rengin ne kadar değişeceği: BGRX int16'lar tek uint64'te."""
    aci, r, pay = _bant_paylari()
    ton, doygun, isik = (sum(pay[list(BANTLAR).index(ad)] * v[i] / 100 for ad, v in bant) for i in range(3))
    a = np.radians(aci + ton * 45)  # artı: bir sonraki renge (kırmızıdan turuncuya)
    y = r * (1 + np.where(doygun > 0, doygun * 1.2, doygun))
    dy, dcr, dcb = isik * np.minimum(r, 80), y * np.sin(a) - r * np.sin(np.radians(aci)), y * np.cos(a) - r * np.cos(np.radians(aci))
    t = np.stack([dy + 1.773 * dcb, dy - 0.714 * dcr - 0.344 * dcb, dy + 1.403 * dcr, np.zeros_like(r)], -1)
    return np.ascontiguousarray(np.round(t).astype(np.int16)).view(np.uint64).ravel()


def bantla(im, bant):
    """Yalnız seçilen renklerin tonunu, doygunluğunu ve parlaklığını değiştirir. bant: ((renk, (ton, doygunluk, parlaklık)), ...)"""
    tablo = _bant_tablosu(bant)

    def isle(im):
        y = cv2.cvtColor(im, cv2.COLOR_BGR2YCrCb)
        f = tablo[y[..., 1].astype(np.uint16) << 8 | y[..., 2]]
        return cv2.add(im, f[..., None].view(np.int16), dtype=cv2.CV_8U)
    return seritle(isle, im)


def bant_bul(im):
    """Küçük bir parçanın en çok hangi renge girdiği; renksizse None."""
    b, g, k = (int(x) for x in np.median(im.reshape(-1, im.shape[2])[:, :3], 0))
    _, cr, cb = cv2.cvtColor(np.uint8([[[b, g, k]]]), cv2.COLOR_BGR2YCrCb)[0, 0]
    L = [p[cr, cb] for p in _bant_paylari()[2]]
    return list(BANTLAR)[int(np.argmax(L))] if max(L) > 0.05 else None


def _anahtari(d):
    return tuple((ad, tuple(map(tuple, n))) for ad, n in d["egri"].items()), tuple((b, *x) for b, x in d["denge"].items() if any(x[1:]))


def renklendir(im, d):
    """Klibin bütün renk ayarları: ışık ve doygunluk, tek tek renkler, eğriler ve renk dengesi, renk tablosu (LUT). d: ayarları."""
    im = renk(im, *(d[r] for r in RENKLER))
    if d["bant"]:
        im = bantla(im, tuple((ad, tuple(v)) for ad, v in sorted(d["bant"].items())))
    egri, denge = _anahtari(d)
    if egri or denge:
        im = cv2.LUT(im, _ince_tablo(egri, denge))
    if d["lut"] and d["lut_guc"] and islem.lut_tablosu(d["lut"]) is not None:
        y = _lut(im, d["lut"])
        im = cv2.addWeighted(im, 1 - d["lut_guc"] / 100, y, d["lut_guc"] / 100, 0) if d["lut_guc"] < 100 else y
    return im


@lru_cache(2)
def _lut_farki(ad):
    """LUT'un her rengi ne kadar değiştirdiği: kanal başına 128 adım, BGRX int16."""
    x = (np.arange(128, dtype=np.float32) * 2 + 0.5) / 255
    g, r = np.meshgrid(x, x, indexing="ij")
    L = []
    for b in x:  # satır yeşil, sütun kırmızı
        rgb = np.dstack([r, g, np.full_like(r, b)])
        f = np.clip(islem.lut_uygula(rgb, islem.lut_tablosu(ad)), 0, 1) - rgb
        L.append(np.dstack([f[..., ::-1] * 255, np.zeros_like(r)]))
    return np.round(np.stack(L)).astype(np.int16).view(np.uint64).ravel()


def _lut(im, ad):
    """islem.lut_uygula'nın hızlısı: renge değil, tablonun yaptığı farka bakılır; fark yavaş değiştiği için basamak görünmez."""
    x = np.ascontiguousarray(im).view(np.uint32)[..., 0]
    f = _lut_farki(ad)[(x & 0xFE) << 13 | (x >> 9 & 0x7F) << 7 | x >> 17 & 0x7F]
    return cv2.add(im, f[..., None].view(np.int16), dtype=cv2.CV_8U)


def don(im, derece, ayna):
    if derece:
        im = cv2.rotate(im, {90: cv2.ROTATE_90_CLOCKWISE, 180: cv2.ROTATE_180, 270: cv2.ROTATE_90_COUNTERCLOCKWISE}[derece])
    return cv2.flip(im, 1) if ayna else im


def yerlestir(im, en, boy, sigdirma, kay):
    """Kareyi en×boy çerçeveye koyar. kay (-100, 100): dolduran görüntünün hangi yanı görünsün."""
    h, w = im.shape[:2]
    if (h, w) == (boy, en):
        return im
    if sigdirma == "doldur":
        x, y = (round((a - b) * (0.5 + kay / 200)) for a, b in ((w, en), (h, boy)))
        x, y = max(0, min(w - en, x)), max(0, min(h - boy, y))
        im = im[y:y + boy, x:x + en]
        if im.shape[:2] != (boy, en):
            im = cv2.resize(im, (en, boy), interpolation=cv2.INTER_LINEAR)
        return np.ascontiguousarray(im)
    t = zemin(im, en, boy, sigdirma)
    y, x = (boy - h) // 2, (en - w) // 2
    t[y:y + h, x:x + w] = im
    return t


def zemin(im, en, boy, sigdirma):
    """Klibin doldurmadığı yer: siyah ya da kendisinin bulanığı."""
    if sigdirma != "bulanik":
        return np.zeros((boy, en, 4), np.uint8)
    h, w = im.shape[:2]
    o = max(en / w, boy / h)
    a, b = max(4, round(en / 24)), max(4, round(boy / 24))
    kucuk = cv2.resize(im, (max(a, round(w * o / 24)), max(b, round(h * o / 24))), interpolation=cv2.INTER_AREA)
    y, x = (kucuk.shape[0] - b) // 2, (kucuk.shape[1] - a) // 2
    kucuk = cv2.GaussianBlur(kucuk[y:y + b, x:x + a], (0, 0), max(1.0, min(a, b) / 14))
    return cv2.resize(cv2.convertScaleAbs(kucuk, alpha=0.7), (en, boy), interpolation=cv2.INTER_CUBIC)


def matris(w, h, en, boy, sigdirma, kay, x, y, boyut, aci):
    """w×h görüntünün noktasını çerçevedeki yerine götüren 2×3 matris."""
    # görüntünün noktası -> çerçevede yerleştiği yer (ortaya göre) -> büyütme ve dönme -> taşınan yer
    ox, oy = ((e - b) * (0.5 + kay / 200) if sigdirma == "doldur" else (e - b) / 2 for e, b in ((en, w), (boy, h)))
    r = math.radians(aci)
    c, s = math.cos(r) * boyut, math.sin(r) * boyut
    dx, dy = ox - en / 2, oy - boy / 2
    return np.array([[c, -s, c * dx - s * dy + x * en], [s, c, s * dx + c * dy + y * boy]], np.float64)


def koseler(w, h, *yer):
    """Görüntünün dört köşesinin çerçevedeki yeri; yer: matris()'in kalanı."""
    m = matris(w, h, *yer)
    return [tuple(m @ (x, y, 1)) for x, y in ((0, 0), (w, 0), (w, h), (0, h))]


def katman(im, en, boy, sigdirma, kay, x, y, boyut, aci, opak):
    """Kareyi yerine koyar; (önceden çarpılmış BGRA, sol, üst) ya da görünen yeri yoksa None. aci saat yönünde derecedir."""
    h, w = im.shape[:2]
    yer = en, boy, sigdirma, kay, x, y, boyut, aci
    K = koseler(w, h, *yer)
    x0, y0 = (max(0, math.floor(min(k[i] for k in K)) - 1) for i in (0, 1))
    x1, y1 = (min(b, math.ceil(max(k[i] for k in K)) + 1) for i, b in ((0, en), (1, boy)))
    if x0 >= x1 or y0 >= y1 or opak <= 0:
        return None
    m = matris(w, h, *yer)
    m[:, 2] += m[:, :2] @ (0.5, 0.5) - 0.5 - (x0, y0)  # OpenCV noktanın ortasını tam sayı sayar
    if boyut < 0.5:  # çok küçülünce titremesin
        o = max(boyut, 1 / min(h, w))
        yeni = max(1, round(w * o)), max(1, round(h * o))
        im = cv2.resize(im, yeni, interpolation=cv2.INTER_AREA)
        m = m @ np.array([[w / yeni[0], 0, (w / yeni[0] - 1) / 2], [0, h / yeni[1], (h / yeni[1] - 1) / 2], [0, 0, 1]])
    ust = cv2.warpAffine(im, m, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
    return cv2.convertScaleAbs(ust, alpha=opak) if opak < 1 else ust, x0, y0


def opaklas(im):
    """Çözücünün boş bıraktığı dördüncü kanalı doldurur; okuyucunun karesi değişmez."""
    im = im.copy()
    im[..., 3] = 255
    return im


def donustur(im, en, boy, sigdirma, kay, *yer):
    """Kareyi zemininin üstüne istenen yerde, boyda, açıda ve saydamlıkta koyar."""
    t = zemin(im, en, boy, sigdirma)
    k = katman(opaklas(im), en, boy, sigdirma, kay, *yer)
    if k:
        karis(t, *k)
    return t


EFEKTLER = {"bulanik": "Bulanıklık", "keskin": "Keskinlik", "mozaik": "Mozaik", "parlama": "Parlama", "kose": "Köşe karartma", "gren": "Film greni", "kayma": "Renk kayması"}  # hepsi 0 ile 100 arası
EFEKT_HAZIR = {"Efektsiz": {}, "Düş": {"parlama": 65, "bulanik": 6, "kose": 20}, "Eski film": {"gren": 55, "kose": 60, "bulanik": 5}, "Video kaset": {"kayma": 45, "gren": 30, "bulanik": 8}, "Net": {"keskin": 45}, "Gizle": {"mozaik": 55}}


def _bulaniklastir(im, s):
    """Gauss bulanıklığı; büyüğü küçültülmüş karede yapılır."""
    if s < 0.3:
        return im
    if s <= 4:
        return cv2.GaussianBlur(im, (0, 0), s, borderType=cv2.BORDER_REPLICATE)
    h, w = im.shape[:2]
    b = 2 ** int(math.log2(s / 2))
    k = cv2.resize(im, (max(1, round(w / b)), max(1, round(h / b))), interpolation=cv2.INTER_AREA)
    return cv2.resize(cv2.GaussianBlur(k, (0, 0), s / b, borderType=cv2.BORDER_REPLICATE), (w, h), interpolation=cv2.INTER_LINEAR)


@lru_cache(2)
def _kose_maskesi(w, h, guc):
    y, x = np.ogrid[-1:1:h * 1j, -1:1:w * 1j]
    o = np.clip((x * x + y * y - 0.35) / 1.65, 0, 1).astype(np.float32)
    m = ((1 - guc * o ** 0.8) * 255 + 0.5).astype(np.uint8)
    return cv2.merge((m, m, m, np.full_like(m, 255)))


@lru_cache(1)
def _gren_deseni():
    return np.clip(np.random.default_rng(7).normal(128, 34, (800, 1300)), 0, 255).astype(np.uint8)


def efekt(im, d, a):
    """Klibin efektleri; d: ayarları, a: kaçıncı karesi (gren her karede başkadır). Boylar karenin kısa kenarına göredir: önizleme ve MP4 aynı görünür."""
    h, w = im.shape[:2]
    kisa, g = min(h, w), {ad: d[ad] / 100 for ad in EFEKTLER}
    if g["bulanik"]:
        im = _bulaniklastir(im, g["bulanik"] ** 1.5 * 0.07 * kisa)
    if g["keskin"]:
        k = 2.5 * g["keskin"]
        im = cv2.addWeighted(im, 1 + k, cv2.GaussianBlur(im, (0, 0), max(0.6, kisa * 0.0016)), -k, 0)
    if g["mozaik"]:
        b = max(1.0, g["mozaik"] ** 1.4 * 0.15 * kisa)
        im = cv2.resize(cv2.resize(im, (max(1, round(w / b)), max(1, round(h / b))), interpolation=cv2.INTER_AREA), (w, h), interpolation=cv2.INTER_NEAREST)
    if g["kayma"]:
        n = max(1, round(g["kayma"] * 0.02 * w))
        b, y, r, x = cv2.split(im)
        r = cv2.copyMakeBorder(r[:, :-n], 0, 0, n, 0, cv2.BORDER_REPLICATE) if n < w else r
        b = cv2.copyMakeBorder(b[:, n:], 0, 0, 0, n, cv2.BORDER_REPLICATE) if n < w else b
        im = cv2.merge((b, y, r, x))
    if g["parlama"]:
        im = cv2.addWeighted(im, 1, _bulaniklastir(cv2.subtract(im, (110, 110, 110, 255)), 0.03 * kisa), 2 * g["parlama"], 0)
    if g["kose"]:
        im = cv2.multiply(im, _kose_maskesi(w, h, round(g["kose"], 2)), scale=1 / 255)
    if g["gren"]:
        o = 540 / kisa
        H, W = min(800, max(1, round(h * o))), min(1300, max(1, round(w * o)))
        y, x = (np.random.default_rng(a).random(2) * (801 - H, 1301 - W)).astype(int)
        n = cv2.resize(_gren_deseni()[y:y + H, x:x + W], (w, h), interpolation=cv2.INTER_LINEAR)
        im = cv2.addWeighted(im, 1, cv2.merge((n, n, n, np.full_like(n, 128))), g["gren"] * 0.8, -128 * g["gren"] * 0.8)
    return im


@lru_cache(8)
def _perde_tablosu(renk, guc, yumusak):
    """Her (Cr, Cb) ikilisinin ne kadar görüneceği. Parlaklığa bakılmaz: perdenin gölgesi de silinir."""
    b = np.array([[[int(renk[i:i + 2], 16) for i in (5, 3, 1)]]], np.uint8)
    _, cr, cb = (int(x) for x in cv2.cvtColor(b, cv2.COLOR_BGR2YCrCb)[0, 0])
    y, x = np.mgrid[0:256, 0:256]
    ic = 4 + guc * 0.9
    return (np.clip((np.hypot(y - cr, x - cb) - ic) / (1 + yumusak * 0.9), 0, 1) * 255 + 0.5).astype(np.uint8).ravel()


def perde(im, renk, guc, yumusak):
    """(görünürlük, perdenin yansıyan rengi alınmış kare)"""
    tablo = _perde_tablosu(renk, guc, yumusak)
    R, G, B = (int(renk[i:i + 2], 16) for i in (1, 3, 5))

    def isle(im):
        y = cv2.cvtColor(im, cv2.COLOR_BGR2YCrCb)
        b, g, r, x = cv2.split(im)
        if G > max(R, B):
            g = cv2.min(g, cv2.max(r, b))
        elif B > max(R, G):
            b = cv2.min(b, cv2.max(r, g))
        return tablo[y[..., 1].astype(np.uint16) << 8 | y[..., 2]], cv2.merge((b, g, r, x))
    return seritle(isle, im, True)


def perde_bul(im):
    """Karenin kenarlarında yaygın olan canlı renk (#rrggbb) ya da None."""
    h, w = im.shape[:2]
    p = max(1, h // 12), max(1, w // 12)
    L = np.concatenate([x.reshape(-1, im.shape[2])[:, :3] for x in (im[:p[0]], im[:, :p[1]], im[:, -p[1]:])])
    c = cv2.cvtColor(L[None], cv2.COLOR_BGR2YCrCb)[0].astype(int)
    canli = np.hypot(c[:, 1] - 128, c[:, 2] - 128) > 24
    if canli.mean() < 0.4:
        return None
    b, g, r = np.median(L[canli], 0).astype(int)
    return f"#{r:02x}{g:02x}{b:02x}"


KARISIMLAR = {"normal": "Normal", "carp": "Koyulaştır (çarpma)", "ekran": "Aydınlat (ekran)", "ortus": "Kontrast (örtüşme)", "topla": "Işık ekle", "koyu": "Koyu olan", "acik": "Açık olan", "fark": "Fark"}


def karis(alt, ust, x, y, tur="normal"):
    """Önceden çarpılmış üst resmi alt'ın üstüne işler; x, y ve boyu alt'ın içindedir."""
    h, w = ust.shape[:2]
    if ust.size > 1 << 20:  # büyük katman şerit şerit, aynı anda
        list(SERIT.map(lambda i: _karis(alt[y + i * h // 8:y + (i + 1) * h // 8, x:x + w], ust[i * h // 8:(i + 1) * h // 8], tur), range(8)))
    else:
        _karis(alt[y:y + h, x:x + w], ust, tur)


def _karis(yer, ust, tur):
    a = cv2.cvtColor(ust[..., 3], cv2.COLOR_GRAY2BGRA)
    a[..., 3] = ust[..., 3]
    kalan = cv2.multiply(yer, 255 - a, scale=1 / 255)
    if tur == "normal":
        x = ust
    elif tur == "carp":
        x = cv2.multiply(yer, ust, scale=1 / 255)
    elif tur == "ekran":  # a·(B + C − BC)
        x, kalan = cv2.subtract(ust, cv2.multiply(yer, ust, scale=1 / 255)), yer
    elif tur == "topla":
        x, kalan = ust, yer
    elif tur == "koyu":
        x = cv2.min(cv2.multiply(yer, a, scale=1 / 255), ust)
    elif tur == "acik":
        x = cv2.max(cv2.multiply(yer, a, scale=1 / 255), ust)
    elif tur == "fark":
        x = cv2.absdiff(cv2.multiply(yer, a, scale=1 / 255), ust)
    else:  # örtüşme: altı koyuysa çarpma, açıksa ekran
        koyu = cv2.multiply(yer, ust, scale=2 / 255)
        acik = cv2.subtract(a, cv2.multiply(255 - yer, cv2.subtract(a, ust), scale=2 / 255))
        x = np.where(yer < 128, koyu, acik)
    yer[:] = cv2.add(kalan, x)


def suzul(im, tur, o):
    """Klip boyunca (o: 0'dan 1'e) yavaş yakınlaşma ya da kayma."""
    if tur == "yok":
        return im
    h, w = im.shape[:2]
    b = 1 + YAKIN * {"yakinlas": o, "uzaklas": 1 - o}.get(tur, 1)
    x = {"saga": 1 - o, "sola": o}.get(tur, 0.5)  # görünen parçanın yeri
    m = np.array([[b, 0, -(b - 1) * w * x], [0, b, -(b - 1) * h * 0.5]], np.float32)
    return cv2.warpAffine(im, m, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def dalga(im, en=256, boy=128):
    """Dalga göstergesi (BGRX): soldan sağa karenin sütunları, aşağıdan yukarı o sütundaki renklerin değeri."""
    im = cv2.resize(im, (en, min(im.shape[0], 270)), interpolation=cv2.INTER_NEAREST)
    x = np.zeros((boy, en, 4), np.float32)
    sutun = np.broadcast_to(np.arange(en), im.shape[:2]).ravel()
    for i in range(3):
        satir = boy - 1 - (im[..., i].ravel().astype(int) * boy >> 8)
        x[..., i] = np.bincount(satir * en + sutun, minlength=en * boy).reshape(boy, en)
    x = np.minimum(255, 255 * (x / im.shape[0] * 14) ** 0.6).astype(np.uint8)
    for j in (0, boy // 4, boy // 2, 3 * boy // 4, boy - 1):
        x[j] = np.maximum(x[j], 60)
    return x


def karart(im, guc):
    return im if guc >= 1 else cv2.convertScaleAbs(im, alpha=max(0.0, guc))


@lru_cache(4)
def _acilma_sirasi(tur, h, w):
    """Her noktanın geçişte açılacağı an, 0-1 float32."""
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    x, y = x - (w - 1) / 2, y - (h - 1) / 2
    if tur == "kapi":
        return np.abs(x) / (w / 2)
    if tur == "daire":
        return np.hypot(x, y) / math.hypot(w / 2, h / 2)
    return np.mod(np.arctan2(x, -y) / (2 * np.pi), 1).astype(np.float32)  # saat: tepeden sağa döner


def _sirayla(a, b, sira, o, pay):
    """sira'sı o'dan küçük yerlerde b, büyük yerlerde a; aradaki kenar pay kadar yumuşak."""
    g = cv2.threshold(cv2.max(cv2.addWeighted(sira, -1 / pay, sira, 0, o * (1 + pay) / pay), 0), 1, 1, cv2.THRESH_TRUNC)[1]
    return cv2.blendLinear(b, a, g, 1 - g)


def gecis(a, b, tur, o):
    """a'dan b'ye geçişin o (0 ile 1 arası) anı."""
    if tur in ("siyah", "beyaz"):
        im, g = (a, 1 - 2 * o) if o < 0.5 else (b, 2 * o - 1)
        return cv2.convertScaleAbs(im, alpha=g, beta=0 if tur == "siyah" else 255 * (1 - g))
    h, w = a.shape[:2]
    y = o * o * (3 - 2 * o)  # yumuşak başlar ve durur
    if tur == "kay":
        x = round(w * y)
        return np.concatenate([a[:, x:], b[:, :x]], 1)
    if tur == "yukari":
        x = round(h * y)
        return np.concatenate([a[x:], b[:x]], 0)
    if tur in ("kapi", "daire", "saat"):
        return _sirayla(a, b, _acilma_sirasi(tur, h, w), y, 0.02 if tur == "saat" else 0.05)
    if tur == "parlak":
        return _sirayla(a, b, 1 - cv2.cvtColor(b, cv2.COLOR_BGRA2GRAY).astype(np.float32) / 255, y, 0.35)
    if tur == "isik":
        im = cv2.addWeighted(a, 1 - y, b, y, 0)
        return cv2.convertScaleAbs(im, alpha=1 + 0.5 * math.sin(math.pi * o), beta=110 * math.sin(math.pi * o) ** 2)
    if tur in ("piksel", "bulanik"):
        g, im = math.sin(math.pi * o), cv2.addWeighted(a, 1 - y, b, y, 0)
        if g < 0.02:
            return im
        n = max(1.0, g * min(w, h) / (12 if tur == "piksel" else 30))
        kucuk = cv2.resize(im, (max(2, round(w / n)), max(2, round(h / n))), interpolation=cv2.INTER_AREA)
        return cv2.resize(kucuk if tur == "piksel" else cv2.GaussianBlur(kucuk, (0, 0), 1), (w, h), interpolation=cv2.INTER_NEAREST if tur == "piksel" else cv2.INTER_CUBIC)
    if tur == "firil":  # ilk yarıda çıkan, ikinci yarıda gelen klip döner
        im, g = (a, 2 * o * o) if o < 0.5 else (b, -2 * (1 - o) ** 2)
        m = cv2.getRotationMatrix2D((w / 2, h / 2), -g * 180, 1 + 3 * abs(g))
        return cv2.warpAffine(im, m, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    if tur == "sil":
        pay = max(2, w // 12)  # yumuşak kenar
        g = np.clip((y * (w + pay) - np.arange(w)) / pay, 0, 1).astype(np.float32)
        x0, x1 = int(np.count_nonzero(g == 1)), int(np.count_nonzero(g > 0))
        im = np.concatenate([b[:, :x0], a[:, x0:]], 1)
        if x1 > x0:
            p = g[x0:x1][None, :, None]
            im[:, x0:x1] = (b[:, x0:x1] * p + a[:, x0:x1] * (1 - p) + 0.5).astype(np.uint8)
        return im
    if tur == "yakin":
        k = 1 + 0.6 * y
        a = cv2.warpAffine(a, np.array([[k, 0, (1 - k) * w / 2], [0, k, (1 - k) * h / 2]], np.float32), (w, h), borderMode=cv2.BORDER_REPLICATE)
    return cv2.addWeighted(a, 1 - y, b, y, 0)
