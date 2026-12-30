# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Ayar katmanları ve katman efektleri. Görüntüler önceden çarpılmış BGRA, uint8."""
import math
from functools import lru_cache

import cv2
import numpy as np

import islem
from islem import _havuz

KARE = 256  # ayar katmanı bu boyda karelerde hesaplanır
KANALLAR = [("k", "Kırmızı"), ("y", "Yeşil"), ("m", "Mavi")]
TONLAR = [("g", "Koyu yerler"), ("o", "Orta tonlar"), ("p", "Açık yerler")]
# tür: (ad, [(anahtar, ad, en az, en çok, başlangıç)])
AYARLAR = {
    "isik": ("Parlaklık ve kontrast", [("parlaklik", "Parlaklık", -100, 100, 0), ("kontrast", "Kontrast", -100, 100, 0)]),
    "seviye": ("Seviyeler", [("koyu_uc", "Koyu uç", 0, 253, 0), ("orta_ton", "Orta tonlar", -100, 100, 0), ("acik_uc", "Açık uç", 2, 255, 255),
                             ("en_koyu", "En koyu ton", 0, 255, 0), ("en_acik", "En açık ton", 0, 255, 255)]),
    "egri": ("Eğri", []),
    "renk": ("Ton ve doygunluk", [("ton", "Ton", -180, 180, 0), ("doygunluk", "Doygunluk", -100, 100, 0),
                                  ("aciklik", "Açıklık", -100, 100, 0)]),
    "denge": ("Renk dengesi", [(t + c, ad, -100, 100, 0) for t, _ in TONLAR for c, ad in KANALLAR]),
    "sb": ("Siyah beyaz", [("kirmizi", "Kırmızılar", -200, 300, 40), ("sari", "Sarılar", -200, 300, 60), ("yesil", "Yeşiller", -200, 300, 40),
                           ("camgobegi", "Camgöbekleri", -200, 300, 60), ("mavi", "Maviler", -200, 300, 20), ("macenta", "Macentalar", -200, 300, 80)]),
    "gradyan": ("Gradyan haritası", []),
    "kanal": ("Kanal karıştırıcı", [(c + g, ad, -200, 200, 100 if c == g else 0) for c, _ in KANALLAR for g, ad in KANALLAR]),
}
STIL = {
    "golge": ("Gölge", "#000000", [("uzaklik", "Uzaklık", 0, 200, 12), ("yumusak", "Yumuşaklık", 0, 100, 12), ("guc", "Koyuluk", 0, 100, 60)]),
    "ic_golge": ("İç gölge", "#000000", [("uzaklik", "Uzaklık", 0, 200, 8), ("yumusak", "Yumuşaklık", 0, 100, 12), ("guc", "Koyuluk", 0, 100, 60)]),
    "kontur": ("Dış çizgi", "#ffffff", [("kalinlik", "Kalınlık", 1, 100, 8)]),
    "parilti": ("Parıltı", "#ffcc44", [("yumusak", "Yayılma", 1, 200, 25), ("guc", "Güç", 0, 100, 80)]),
    "kaplama": ("Renk kaplama", "#ff3b30", [("guc", "Güç", 0, 100, 100)]),
    "gecis": ("Geçiş kaplama", "#ff7a18", [("aci", "Açı", 0, 359, 90), ("guc", "Güç", 0, 100, 100)]),
    "desen": ("Desen kaplama", "#ffffff", [("olcek", "Boyut", 10, 500, 100), ("guc", "Güç", 0, 100, 60)]),
    "kabartma": ("Kabartma", "#ffffff", [("boyut", "Boyut", 1, 200, 12), ("yumusak", "Yumuşaklık", 0, 100, 4), ("aci", "Işığın açısı", 0, 359, 120), ("guc", "Derinlik", 0, 100, 70)]),
    "ic_parilti": ("İç parıltı", "#fff2b3", [("yumusak", "Yayılma", 1, 200, 25), ("guc", "Güç", 0, 100, 75)]),
    "saten": ("Saten", "#000000", [("uzaklik", "Uzaklık", 1, 200, 20), ("yumusak", "Yumuşaklık", 0, 100, 20), ("aci", "Açı", 0, 359, 20), ("guc", "Güç", 0, 100, 45)]),
}
DESENLER = ("Nokta", "Halka", "Çizgi", "Kareli", "Dama", "Artı", "Zikzak", "Dalga", "Üçgen", "Baklava", "Yıldız", "Pul")  # desen.HAZIR
# Sayı olmayan alanlar: (anahtar, ad, "renk", "ac" ya da seçenekler, başlangıç)
STIL_EK = {"gecis": [("renk2", "İkinci renk", "renk", "#7a2ff7"), ("daire", "Daire", "ac", False)], "desen": [("ad", "Desen", DESENLER, "Nokta")]}


def _renk(r, yedek):
    try:
        if isinstance(r, str) and len(r) == 7 and r[0] == "#" and int(r[1:], 16) >= 0:
            return r
    except ValueError:
        pass
    return yedek


def _sayi(v, az, cok, yedek):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        return yedek
    return min(max(v, az), cok)


def ayar(tur, w, h, d=None):
    """Yeni ya da dosyadan okunan (d) ayar katmanı; bilinmeyen değerler başlangıca döner."""
    d = d or {}
    y = {"tur": tur, "w": w, "h": h, **{k: _sayi(d.get(k), az, cok, s) for k, _, az, cok, s in AYARLAR[tur][1]}}
    if tur == "gradyan":
        y.update(koyu=_renk(d.get("koyu"), "#1b1464"), acik=_renk(d.get("acik"), "#ffd27a"))
    if tur == "egri":
        y["egri"] = islem._egri_temizle(d.get("egri"))
    return y


def stil(d=None):
    d = d if isinstance(d, dict) else {}
    y = {}
    for tur, (_, renk, alanlar) in STIL.items():
        e = d.get(tur) if isinstance(d.get(tur), dict) else {}
        y[tur] = {"ac": e.get("ac") is True, "renk": _renk(e.get("renk"), renk),
                  **{k: _sayi(e.get(k), az, cok, s) for k, _, az, cok, s in alanlar},
                  **{k: _renk(e.get(k), s) if t == "renk" else e.get(k) is True if t == "ac" else e[k] if e.get(k) in t else s for k, _, t, s in STIL_EK.get(tur, ())}}
    return y


def bgr(renk):
    return [int(renk[i:i + 2], 16) for i in (5, 3, 1)]


def seviye_bul(im):
    """BGRA görüntünün koyu ve açık ucu: en uçtaki binde beşlik parça dışarıda kalır."""
    h = np.cumsum(cv2.calcHist([cv2.cvtColor(im, cv2.COLOR_BGRA2GRAY)], [0], cv2.inRange(cv2.extractChannel(im, 3), 128, 255), [256], [0, 256]).ravel())
    if not h[-1]:
        return 0, 255
    koyu, acik = (int(np.searchsorted(h, h[-1] * o)) for o in (0.005, 0.995))
    return (min(koyu, 253), max(acik, 2)) if acik - koyu >= 8 else (0, 255)  # düz renkte uç aranmaz


@lru_cache(64)
def _tablo(tur, degerler):
    """Kanal kanal işleyen ayarların 1 x 256 x 3 tablosu (BGR)."""
    d, x = dict(degerler), np.arange(256) / 255
    if tur == "seviye":
        t = np.clip((x - d["koyu_uc"] / 255) / max(d["acik_uc"] - d["koyu_uc"], 1) * 255, 0, 1) ** 2 ** (-d["orta_ton"] / 50)
        L = [(d["en_koyu"] + (d["en_acik"] - d["en_koyu"]) * t) / 255] * 3
    elif tur == "egri":
        e = dict(d["egri"])
        ilk = np.clip(islem.egri_deger(e["rgb"], x), 0, 1)
        L = [np.clip(islem.egri_deger(e[k], ilk), 0, 1) for k in "bgr"]
    else:  # denge: üç rengin kayması ortak parlaklığı değiştirmez
        agirlik = {"g": (1 - x) ** 2, "o": 4 * x * (1 - x), "p": x * x}
        kay = {c: sum(agirlik[t] * d[t + c] for t in agirlik) * 0.004 for c in "kym"}
        ortak = 0.299 * kay["k"] + 0.587 * kay["y"] + 0.114 * kay["m"]
        L = [np.clip(x + kay[c] - ortak, 0, 1) for c in "myk"]
    return (np.dstack(L) * 255).round().astype(np.uint8)


def _siyah_beyaz(a, d):
    """Her renk ailesinin griye katkısı ayrı ayarlanır: gri = en küçük kanal + ana ve ara rengin payları."""
    b, g, r = cv2.split(a)
    gri = cv2.min(cv2.min(b, g), r).astype(np.float32)
    for ad, p in (("kirmizi", cv2.subtract(r, cv2.max(g, b))), ("yesil", cv2.subtract(g, cv2.max(r, b))), ("mavi", cv2.subtract(b, cv2.max(r, g))),
                  ("sari", cv2.subtract(cv2.min(r, g), b)), ("camgobegi", cv2.subtract(cv2.min(g, b), r)), ("macenta", cv2.subtract(cv2.min(r, b), g))):
        gri += p * np.float32(d[ad] / 100)
    return cv2.merge([np.clip(gri + 0.5, 0, 255).astype(np.uint8)] * 3)


def _renkler(a, d):
    if d["tur"] in ("seviye", "egri", "denge"):
        return cv2.LUT(a, _tablo(d["tur"], tuple((k, tuple((e, tuple(map(tuple, n))) for e, n in v.items()) if k == "egri" else v) for k, v in d.items())))
    if d["tur"] == "sb":
        return _siyah_beyaz(a, d)
    x = np.arange(256, dtype=np.float32)
    if d["tur"] == "isik":
        k = d["kontrast"] / 100
        return cv2.LUT(a, np.clip((x - 127.5) * (1 + (2 * k if k > 0 else k)) + 127.5 + d["parlaklik"] * 1.275, 0, 255).round().astype(np.uint8))
    if d["tur"] == "gradyan":
        t = np.array([np.linspace(k, c, 256) for k, c in zip(bgr(d["koyu"]), bgr(d["acik"]))]).T.round().astype(np.uint8)
        return cv2.LUT(cv2.merge([cv2.cvtColor(a, cv2.COLOR_BGR2GRAY)] * 3), t[None])
    if d["tur"] == "kanal":
        return cv2.transform(a, np.float32([[d[c + g] / 100 for g in "myk"] for c in "myk"]))
    if d["ton"] or d["doygunluk"]:
        hsv = cv2.cvtColor(a, cv2.COLOR_BGR2HSV_FULL)
        tablo = np.dstack([(x + d["ton"] / 360 * 256) % 256, np.clip(x * (1 + d["doygunluk"] / 100), 0, 255), x])
        a = cv2.cvtColor(cv2.LUT(hsv, tablo.astype(np.uint8).reshape(1, 256, 3)), cv2.COLOR_HSV2BGR_FULL)
    if d["aciklik"]:
        k = d["aciklik"] / 100
        a = cv2.LUT(a, (x + (255 - x) * k if k > 0 else x * (1 + k)).round().astype(np.uint8))
    return a


def ayar_uygula(a, d, opaklik, m=None):
    """a'yı yerinde değiştirir. m: 0..255 maske; None ise her yer. Hesap piksel piksel olduğundan karelere bölünür:
    boş kare atlanır, dolu karede saydamlık hesabı yapılmaz."""
    x, y, w, h = cv2.boundingRect(cv2.extractChannel(a, 3))
    kareler = [(slice(j, min(j + KARE, y + h)), slice(i, min(i + KARE, x + w))) for j in range(y, y + h, KARE) for i in range(x, x + w, KARE)]
    list(_havuz.map(lambda k: _kareye_uygula(a[k], d, opaklik, None if m is None else m[k]), kareler))


def _kareye_uygula(a, d, opaklik, m):
    alfa, once = a[..., 3], a[..., :3].copy()
    az = alfa.min()
    if not az and not alfa.max():
        return
    if az == 255:
        y = _renkler(once, d)
    else:
        al = np.maximum(alfa, 1)[..., None].astype(np.float32)
        y = _renkler(np.minimum(once * (255 / al), 255).round().astype(np.uint8), d)
        y = (y * (alfa[..., None] / np.float32(255))).round().astype(np.uint8)
    if m is None:
        a[..., :3] = cv2.addWeighted(y, opaklik, once, 1 - opaklik, 0)
    else:
        k = m[..., None].astype(np.float32) * (opaklik / 255)
        a[..., :3] = (once + (y.astype(np.float32) - once) * k).round()


def _boya(m, renk):
    """uint8 maskenin renkli, önceden çarpılmış BGRA'sı."""
    return cv2.LUT(cv2.merge([m] * 4), _boya_tablosu(renk))


@lru_cache(64)
def _boya_tablosu(renk):
    x = np.arange(256, dtype=np.float32)
    return np.dstack([x * (k / 255) for k in bgr(renk)] + [x]).round().astype(np.uint8)


def _ust_uste(ust, alt):
    return cv2.add(ust, cv2.multiply(alt, cv2.merge([255 - cv2.extractChannel(ust, 3)] * 4), scale=1 / 255))


def menzil(d, s):
    """Efektlerin en çok kaç piksel öteye baktığı ya da taştığı; s: tuval pikseli başına görüntü pikseli."""
    def r(tur, *alanlar):
        return sum(d[tur][a] * kat for a, kat in alanlar) * s if d[tur]["ac"] else 0
    ic = max(r("saten", ("uzaklik", 1), ("yumusak", 1.5)), r("ic_parilti", ("yumusak", 1.5)), r("ic_golge", ("uzaklik", 0.71), ("yumusak", 1.5)),
             r("kabartma", ("boyut", 1), ("yumusak", 2)))
    dis = r("kontur", ("kalinlik", 1)) + r("parilti", ("yumusak", 1.5)) + r("golge", ("uzaklik", 0.71), ("yumusak", 1.5))
    return math.ceil(max(ic, dis)) + 8


def stil_uygula(a, d, s, ustune=None, kutu=None):
    """Katmanın içine ve çevresine efekt ekler; a değişebilir. s: tuval pikseli başına görüntü pikseli.
    kutu: katmanın dolu yerinin a'daki (x, y, en, boy) yeri; geçiş ve desen buna oturur, görünüm kayınca yerinden oynamaz.
    ustune(a): kaplamadan sonra, öteki efektlerden önce çağrılır; katmana kırpılanları çizer."""
    H, W = a.shape[:2]
    alfa = cv2.extractChannel(a, 3)
    x, y, en, boy = cv2.boundingRect(alfa)
    if not en:
        if ustune:
            ustune(a)
        return a
    # Hesap yalnız dolu yerin çevresinde yapılır. Kayıp bulanan maske dışarıda da sürer; ötekilere bir piksel yeter.
    kapali = {"ac": False}
    pay = menzil({**d, **dict.fromkeys(("ic_parilti", "kabartma", "kontur", "parilti", "golge"), kapali)}, s) if d["saten"]["ac"] or d["ic_golge"]["ac"] else 1
    ic = slice(max(0, y - pay), min(H, y + boy + pay)), slice(max(0, x - pay), min(W, x + en + pay))
    m, p = alfa[ic], a[ic]

    def yay(m, r):
        return cv2.GaussianBlur(m, (0, 0), r * s / 2, borderType=cv2.BORDER_REPLICATE) if r * s > 0.4 else m

    def kaydir(m, dx, dy, **k):
        return cv2.warpAffine(m, np.float32([[1, 0, dx], [0, 1, dy]]), m.shape[::-1], **k)

    def ic_boya(guc, renk):  # saydamlık aynı kalır, yalnız renk değişir; guc: sayı ya da float32 dizi
        r = _boya(m, renk)
        p[:] = cv2.blendLinear(r, p, guc, 1 - guc) if isinstance(guc, np.ndarray) else cv2.addWeighted(r, guc, p, 1 - guc, 0)

    def tablo(kat, guc):
        """Bulanık maske (0..255) -> boyama gücü (0..1)."""
        return (np.minimum(np.arange(256, dtype=np.float32) * kat, 255) * np.float32(guc / 25500))[None]

    def yon(e):
        return math.cos(math.radians(e["aci"])), -math.sin(math.radians(e["aci"]))
    if d["desen"]["ac"] or d["gecis"]["ac"]:
        import kaplama  # yalnız kullanılınca yüklenir
        kutu = kutu or (x, y, en, boy)
        yer, (h, w) = (kutu[0] - ic[1].start, kutu[1] - ic[0].start, *kutu[2:]), m.shape
        cok = cv2.merge([m] * 4)
        if d["desen"]["ac"]:
            e = d["desen"]
            k = kaplama.doseme(w, h, yer, e["ad"], e["renk"], e["olcek"] / 100 * s)
            kalan = 255 - cv2.convertScaleAbs(cv2.extractChannel(k, 3), alpha=e["guc"] / 100)
            p[..., :3] = cv2.add(cv2.multiply(p[..., :3], cv2.merge([kalan] * 3), scale=1 / 255), cv2.multiply(k, cok, scale=e["guc"] / 25500)[..., :3])
        if d["gecis"]["ac"]:
            e = d["gecis"]
            r = cv2.convertScaleAbs(kaplama.gecis(w, h, yer, bgr(e["renk"]), bgr(e["renk2"]), e["aci"], e["daire"]))
            r = cv2.multiply(r, cok[..., :3], scale=1 / 255)
            p[..., :3] = cv2.addWeighted(r, e["guc"] / 100, p[..., :3], 1 - e["guc"] / 100, 0)
    if d["kaplama"]["ac"]:
        ic_boya(d["kaplama"]["guc"] / 100, d["kaplama"]["renk"])
    if ustune:
        ustune(a)
    if d["saten"]["ac"]:
        e = d["saten"]
        kx, ky = (v * e["uzaklik"] * s for v in yon(e))
        q = [yay(kaydir(m, t * kx, t * ky, borderMode=cv2.BORDER_REPLICATE), e["yumusak"]) for t in (1, -1)]
        ic_boya(cv2.LUT(255 - cv2.absdiff(*q), tablo(1, e["guc"])), e["renk"])
    if d["ic_parilti"]["ac"]:
        e = d["ic_parilti"]
        ic_boya(cv2.LUT(yay(255 - m, e["yumusak"]), tablo(2, e["guc"])), e["renk"])
    if d["ic_golge"]["ac"]:
        # shortcut: yarı saydam yer yarı "dışarı" sayılır, orada iç gölge hafifçe her yere düşer; rahatsız ederse alfayı eşiklemek gerekir
        e = d["ic_golge"]
        k = e["uzaklik"] * s * math.sqrt(0.5)
        ic_boya(cv2.LUT(yay(kaydir(255 - m, k, k, borderMode=cv2.BORDER_REPLICATE), e["yumusak"]), tablo(1, e["guc"])), e["renk"])
    if d["kabartma"]["ac"]:
        # Kenardan içe doğru yükselen bir yamaç: ışığa bakan yanı açılır, ötekisi koyulaşır
        e = d["kabartma"]
        r = max(e["boyut"] * s, 1)
        yuk = cv2.min(cv2.distanceTransform(cv2.threshold(m, 127, 1, cv2.THRESH_BINARY)[1], cv2.DIST_L2, 5), r)
        yuk = cv2.GaussianBlur(yuk, (0, 0), max(0.7, e["yumusak"] * s / 2), borderType=cv2.BORDER_REPLICATE)
        (lx, ly), g = yon(e), e["guc"] / 100
        isik = cv2.addWeighted(cv2.Scharr(yuk, cv2.CV_32F, 1, 0), -g / 32 * lx, cv2.Scharr(yuk, cv2.CV_32F, 0, 1), -g / 32 * ly, 0)
        ic_boya(np.clip(isik, 0, 1), e["renk"])
        ic_boya(np.clip(-isik, 0, 1), "#000000")
    if not (d["kontur"]["ac"] or d["parilti"]["ac"] or d["golge"]["ac"]):
        return a
    pay = menzil({**d, **dict.fromkeys(("saten", "ic_parilti", "ic_golge", "kabartma"), kapali)}, s)
    dis = slice(max(0, y - pay), min(H, y + boy + pay)), slice(max(0, x - pay), min(W, x + en + pay))
    sonuc, m = a[dis], alfa[dis]
    if d["kontur"]["ac"]:
        e = d["kontur"]
        yok = cv2.threshold(m, 127, 1, cv2.THRESH_BINARY_INV)[1]
        if not yok.all():
            uzak = cv2.distanceTransform(yok, cv2.DIST_L2, 5)
            k = np.clip(e["kalinlik"] * s + 0.5 - uzak, 0, 1)
            sonuc = _ust_uste(sonuc, _boya(cv2.convertScaleAbs(k, alpha=255), e["renk"]))
    if d["parilti"]["ac"]:
        e = d["parilti"]
        t = (np.minimum(np.arange(256) * 2, 255) * (e["guc"] / 100)).round().astype(np.uint8)
        sonuc = _ust_uste(sonuc, _boya(cv2.LUT(yay(m, e["yumusak"]), t), e["renk"]))
    if d["golge"]["ac"]:
        e = d["golge"]
        k = e["uzaklik"] * s * math.sqrt(0.5)
        t = (np.arange(256) * (e["guc"] / 100)).round().astype(np.uint8)
        sonuc = _ust_uste(sonuc, _boya(cv2.LUT(yay(kaydir(cv2.extractChannel(sonuc, 3), k, k), e["yumusak"]), t), e["renk"]))
    a[dis] = sonuc
    return a


def it(a, x, y, dx, dy, r, secim=None):
    """Sıvılaştırma: (x, y) çevresindeki r yarıçaplı alanı (dx, dy) kadar iter; a yerinde değişir."""
    # shortcut: her hareket pikselleri yeniden örnekler, aynı yerde çok uzun oynanırsa ayrıntı yumuşar;
    # rahatsız ederse vuruş boyunca kayma alanı biriktirip en baştaki görüntüden bir kez örneklemek gerekir.
    h, w = a.shape[:2]
    pay = r + abs(dx) + abs(dy) + 3
    X0, Y0, X1, Y1 = max(0, int(x - pay)), max(0, int(y - pay)), min(w, int(x + pay) + 1), min(h, int(y + pay) + 1)
    if X1 - X0 < 2 or Y1 - Y0 < 2:
        return
    kx = np.arange(X0, X1, dtype=np.float32)[None] + 0.5
    ky = np.arange(Y0, Y1, dtype=np.float32)[:, None] + 0.5
    g = np.clip(1 - ((kx - x) ** 2 + (ky - y) ** 2) / (r * r), 0, 1) ** 2
    if secim is not None:
        g = g * (secim[Y0:Y1, X0:X1] / np.float32(255))
    p = a[Y0:Y1, X0:X1]
    y_ = cv2.remap(p.copy(), (kx - g * dx - 0.5 - X0).astype(np.float32), (ky - g * dy - 0.5 - Y0).astype(np.float32),
                   cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    if a.ndim == 3:
        y_[..., :3] = np.minimum(y_[..., :3], y_[..., 3:])  # renk alfayı aşmasın
    p[g > 0] = y_[g > 0]
