# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Ayar katmanları ve katman efektleri. Görüntüler önceden çarpılmış BGRA, uint8."""
import math

import cv2
import numpy as np

from islem import _havuz

KARE = 256  # ayar katmanı bu boyda karelerde hesaplanır
KANALLAR = [("k", "Kırmızı"), ("y", "Yeşil"), ("m", "Mavi")]
# tür: (ad, [(anahtar, ad, en az, en çok, başlangıç)])
AYARLAR = {
    "isik": ("Parlaklık ve kontrast", [("parlaklik", "Parlaklık", -100, 100, 0), ("kontrast", "Kontrast", -100, 100, 0)]),
    "renk": ("Ton ve doygunluk", [("ton", "Ton", -180, 180, 0), ("doygunluk", "Doygunluk", -100, 100, 0),
                                  ("aciklik", "Açıklık", -100, 100, 0)]),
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


def _renkler(a, d):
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
    x, y, w, h = cv2.boundingRect(np.ascontiguousarray(a[..., 3]))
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


def _ust_uste(ust, alt):
    return cv2.add(ust, ((alt.astype(np.uint16) * (255 - ust[..., 3:].astype(np.uint16)) + 127) // 255).astype(np.uint8))


def stil_uygula(a, d, s, ustune=None, kutu=None):
    """Katmanın içine ve çevresine efekt ekler; a değişebilir. s: tuval pikseli başına görüntü pikseli.
    kutu: katmanın dolu yerinin a'daki (x, y, en, boy) yeri; geçiş ve desen buna oturur, görünüm kayınca yerinden oynamaz.
    ustune(a): kaplamadan sonra, öteki efektlerden önce çağrılır; katmana kırpılanları çizer."""
    alfa, h, w = a[..., 3].copy(), *a.shape[:2]

    def boya(m, renk):
        m = m.astype(np.float32)
        return np.dstack([m * (k / 255) for k in bgr(renk)] + [m]).round().astype(np.uint8)

    def yay(m, r):
        return cv2.GaussianBlur(m, (0, 0), r * s / 2, borderType=cv2.BORDER_REPLICATE) if r * s > 0.4 else m

    x, y, en, boy = cv2.boundingRect(alfa)
    dolu = slice(y, y + boy), slice(x, x + en)  # içe işleyen efektler boş yerde hesaplanmaz
    kutu = kutu or (x, y, en, boy)

    def ic_boya(guc, renk):  # saydamlık aynı kalır, yalnız renk değişir
        p = a[dolu]
        p[:] = (p + (boya(alfa[dolu], renk).astype(np.float32) - p) * (guc[dolu] if guc.ndim else guc)).round()

    def yon(e):
        return math.cos(math.radians(e["aci"])), -math.sin(math.radians(e["aci"]))
    if en and (d["desen"]["ac"] or d["gecis"]["ac"]):
        import kaplama  # yalnız kullanılınca yüklenir
        yer, p = (kutu[0] - x, kutu[1] - y, *kutu[2:]), a[dolu]
        m = alfa[dolu][..., None].astype(np.float32) / 255
        if d["desen"]["ac"]:
            e = d["desen"]
            k = kaplama.doseme(en, boy, yer, e["ad"], e["renk"], e["olcek"] / 100 * s) * (m * (e["guc"] / 100))
            p[..., :3] = (p[..., :3] * (1 - k[..., 3:] / np.maximum(m * 255, 1e-6)) + k[..., :3]).round()
        if d["gecis"]["ac"]:
            e = d["gecis"]
            r = kaplama.gecis(en, boy, yer, bgr(e["renk"]), bgr(e["renk2"]), e["aci"], e["daire"])
            p[..., :3] = (p[..., :3] + (r * m - p[..., :3]) * np.float32(e["guc"] / 100)).round()
    if d["kaplama"]["ac"]:
        ic_boya(np.float32(d["kaplama"]["guc"] / 100), d["kaplama"]["renk"])
    if ustune:
        ustune(a)
    if d["saten"]["ac"]:
        e = d["saten"]
        kx, ky = (v * e["uzaklik"] * s for v in yon(e))
        p, q = (yay(cv2.warpAffine(alfa, np.float32([[1, 0, t * kx], [0, 1, t * ky]]), (w, h), borderMode=cv2.BORDER_REPLICATE), e["yumusak"]) for t in (1, -1))
        ic_boya((255 - cv2.absdiff(p, q))[..., None].astype(np.float32) * (e["guc"] / 25500), e["renk"])
    if d["ic_parilti"]["ac"]:
        e = d["ic_parilti"]
        ic_boya(np.minimum(yay(255 - alfa, e["yumusak"])[..., None].astype(np.float32) * 2, 255) * (e["guc"] / 25500), e["renk"])
    if d["ic_golge"]["ac"]:
        # shortcut: yarı saydam yer yarı "dışarı" sayılır, orada iç gölge hafifçe her yere düşer; rahatsız ederse alfayı eşiklemek gerekir
        e = d["ic_golge"]
        k = e["uzaklik"] * s * math.sqrt(0.5)
        m = cv2.warpAffine(255 - alfa, np.float32([[1, 0, k], [0, 1, k]]), (w, h), borderMode=cv2.BORDER_REPLICATE)
        ic_boya(yay(m, e["yumusak"])[..., None].astype(np.float32) * (e["guc"] / 25500), e["renk"])
    if d["kabartma"]["ac"] and en:
        # Kenardan içe doğru yükselen bir yamaç: ışığa bakan yanı açılır, ötekisi koyulaşır
        e = d["kabartma"]
        r = max(e["boyut"] * s, 1)
        yuk = np.minimum(cv2.distanceTransform((alfa > 127).astype(np.uint8), cv2.DIST_L2, 5), r)
        yuk = cv2.GaussianBlur(yuk, (0, 0), max(0.7, e["yumusak"] * s / 2), borderType=cv2.BORDER_REPLICATE)
        (lx, ly), g = yon(e), e["guc"] / 100
        isik = (cv2.Scharr(yuk, cv2.CV_32F, 1, 0) * lx + cv2.Scharr(yuk, cv2.CV_32F, 0, 1) * ly) * (-g / 32)
        ic_boya(np.clip(isik, 0, 1)[..., None], e["renk"])
        ic_boya(np.clip(-isik, 0, 1)[..., None], "#000000")
    sonuc = a
    if d["kontur"]["ac"]:
        e = d["kontur"]
        if (alfa > 127).any():
            uzak = cv2.distanceTransform((alfa <= 127).astype(np.uint8), cv2.DIST_L2, 5)
            sonuc = _ust_uste(sonuc, boya(np.clip(e["kalinlik"] * s + 0.5 - uzak, 0, 1) * 255, e["renk"]))
    if d["parilti"]["ac"]:
        e = d["parilti"]
        m = np.minimum(yay(alfa, e["yumusak"]).astype(np.float32) * 2, 255) * (e["guc"] / 100)
        sonuc = _ust_uste(sonuc, boya(m, e["renk"]))
    if d["golge"]["ac"]:
        e = d["golge"]
        k = e["uzaklik"] * s * math.sqrt(0.5)
        m = cv2.warpAffine(sonuc[..., 3], np.float32([[1, 0, k], [0, 1, k]]), (w, h))
        sonuc = _ust_uste(sonuc, boya(yay(m, e["yumusak"]).astype(np.float32) * (e["guc"] / 100), e["renk"]))
    return sonuc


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
