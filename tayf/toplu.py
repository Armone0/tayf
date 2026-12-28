# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Toplu iş: bir kez ayarlanan adımları (arka planı sil, zemin koy, boyutlandır, filigran bas, kaydet) her fotoğrafa uygular."""
import json
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import ImageColor

import arkaplan
import dosya
import islem

ZEMINLER = [("Düz renk", "renk"), ("Saydam", "saydam"), ("Başka bir fotoğraf", "foto"), ("Fotoğrafın bulanık hâli", "bulanik")]
BOYUTLAR = [("Değişmesin", "yok"), ("Uzun kenarı küçült", "uzun"), ("Belirli ölçü", "kutu")]
YERLESIMLER = [("Tamamı sığsın", "sigdir"), ("Çerçeveyi doldursun", "doldur")]
BICIMLER = [("JPEG", ".jpg"), ("PNG", ".png"), ("WebP", ".webp")]
BILGILER = [("Hepsi (varsa konum dahil)", "hepsi"), ("Konum hariç hepsi", "konumsuz"), ("Ekleme", "yok")]
KLASOR = "Toplu"  # yer seçilmediyse fotoğrafın yanında açılan klasör

# ortala: konu boş kenarları atılıp ortaya alınır. pay: kenar boşluğu, yüzde. klasor boşsa KLASOR kullanılır.
IS = {"sil": False, "ortala": False, "zemin": "renk", "renk": "#ffffff", "zemin_foto": "", "boyut": "yok", "uzun": 2048, "en": 1080, "boy": 1080,
      "yerlesim": "sigdir", "pay": 0, "sus": dosya.SUS, "bicim": ".jpg", "kalite": 92, "bilgi": "hepsi", "klasor": ""}
SECENEK = {"zemin": ZEMINLER, "boyut": BOYUTLAR, "yerlesim": YERLESIMLER, "bicim": BICIMLER, "bilgi": BILGILER}
SINIR = {"uzun": (100, 10000), "en": (16, 10000), "boy": (16, 10000), "pay": (0, 40), "kalite": (40, 100)}
HAZIR = {"Ürün fotoğrafı: beyaz zemin, kare": {"sil": True, "ortala": True, "boyut": "kutu", "en": 1600, "boy": 1600, "pay": 8},
         "Arka planı saydam PNG": {"sil": True, "zemin": "saydam", "bicim": ".png"},
         "Kare gönderi: kenarları bulanık": {"zemin": "bulanik", "boyut": "kutu"},
         "İnternet için küçült": {"boyut": "uzun", "bilgi": "konumsuz"}}


def temizle(d):
    """Kayıtlı işi bilinen anahtar ve türlere indirger."""
    c = {k: d[k] if isinstance(d, dict) and type(d.get(k)) is type(v) else v for k, v in IS.items()}
    c["sus"] = {**dosya.sus_temizle(c["sus"]), "cerceve": "yok"}
    for k, secenek in SECENEK.items():
        if c[k] not in [v for _, v in secenek]:
            c[k] = IS[k]
    for k, (az, cok) in SINIR.items():
        c[k] = min(max(c[k], az), cok)
    try:
        ImageColor.getrgb(c["renk"])
    except ValueError:
        c["renk"] = IS["renk"]
    return c


def oku(yol):
    """(son kullanılan iş, {ad: iş}); dosya yoksa ya da bozuksa boş."""
    try:
        d = json.loads(Path(yol).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    d = d if isinstance(d, dict) else {}
    isler = d.get("isler")
    return temizle(d.get("son")), {ad: temizle(t) for ad, t in isler.items()} if isinstance(isler, dict) else {}


def yaz(yol, son, isler):
    dosya.json_yaz(yol, {"son": son, "isler": isler})


def zeminli(t):
    """Zemin sonuçta görünebilir mi?"""
    return t["sil"] or t["boyut"] == "kutu" and t["yerlesim"] == "sigdir"


def payli(t):
    """Kenar boşluğu bu işte bir şey değiştirir mi?"""
    return t["sil"] and t["ortala"] or t["boyut"] == "kutu" and t["yerlesim"] == "sigdir"


def _boyutla(a, w, h):
    if a.shape[1::-1] == (w, h):
        return a
    return cv2.resize(a, (w, h), interpolation=cv2.INTER_AREA if w < a.shape[1] else cv2.INTER_CUBIC)


def _orta(a, W, H):
    """W:H oranında, ortadan en büyük parça."""
    h, w = a.shape[:2]
    kw, kh = min(w, max(1, round(h * W / H))), min(h, max(1, round(w * H / W)))
    y, x = (h - kh) // 2, (w - kw) // 2
    return a[y:y + kh, x:x + kw]


@lru_cache(1)
def _zemin_foto(yol, _zaman):
    c = islem.kucult(dosya.ac(yol)[0], 4096)
    return cv2.convertScaleAbs(c, alpha=255 / 65535) if c.dtype == np.uint16 else c


def _zemin(t, c, W, H):
    if t["zemin"] == "foto":
        return _boyutla(_orta(_zemin_foto(t["zemin_foto"], Path(t["zemin_foto"]).stat().st_mtime_ns), W, H), W, H).copy()
    if t["zemin"] == "bulanik":
        k = cv2.GaussianBlur(islem.kucult(_orta(c, W, H), 128), (0, 0), 4)
        return cv2.resize(k, (W, H), interpolation=cv2.INTER_LINEAR)
    return np.full((H, W, 3), ImageColor.getrgb(t["renk"])[:3], np.uint8)


def _kenar_rengi(c, m):
    """Konunun yarı saydam kenarına eski arka planın rengi karışmıştır: yerine konunun yanı başındaki dolu renk gelir."""
    h, w = m.shape
    kc = islem.kucult(c, 1500)
    dolu = (cv2.resize(m, kc.shape[1::-1], interpolation=cv2.INTER_AREA) > 245).astype(np.float32)
    n = max(kc.shape) // 100 * 2 + 3
    pay = cv2.blur(dolu, (n, n))
    renk = cv2.blur(kc * dolu[..., None], (n, n)) / np.maximum(pay, 1e-6)[..., None]
    renk = np.where(pay[..., None] > 0.02, renk, kc)  # yakınında dolu yer yoksa (saç teli) kendi rengi kalır
    renk = cv2.resize(renk.astype(np.uint8), (w, h), interpolation=cv2.INTER_LINEAR)
    return np.where((m > 0)[..., None] & (m < 245)[..., None], renk, c)


def olustur(c, t, maske=None):
    """c: düzenlenmiş fotoğraf, RGB uint8; maske: konusu (iş arka planı siliyorsa). RGB, zemin saydamsa RGBA döndürür; c değişmez."""
    ilk, m, ortala = c, maske, maske is not None and t["ortala"]
    if ortala:
        dolu = m > 25
        ys, xs = np.flatnonzero(dolu.any(1)), np.flatnonzero(dolu.any(0))
        if len(ys):
            kes = slice(ys[0], ys[-1] + 1), slice(xs[0], xs[-1] + 1)
            c, m = c[kes], m[kes]
    pay = t["pay"] / 100 if payli(t) else 0
    if t["boyut"] == "kutu":
        W, H = t["en"], t["boy"]
        if not ortala and t["yerlesim"] == "doldur":
            c, m = _orta(c, W, H), m if m is None else _orta(m, W, H)
            w, h = W, H
        else:
            h, w = c.shape[:2]
            k = (1 - 2 * pay) * min(W / w, H / h)
            w, h = max(1, round(w * k)), max(1, round(h * k))
    else:
        h, w = c.shape[:2]
        bosluk = max(w, h) * pay / (1 - 2 * pay)
        k = min(1, t["uzun"] / (max(w, h) + 2 * bosluk)) if t["boyut"] == "uzun" else 1
        w, h, bosluk = max(1, round(w * k)), max(1, round(h * k)), round(bosluk * k)
        W, H = w + 2 * bosluk, h + 2 * bosluk
    c = _boyutla(c, w, h)
    if m is None and (w, h) == (W, H):
        return c
    if m is None:
        m = np.full((h, w), 255, np.uint8)
    else:
        m = _boyutla(m, w, h)
        c = _kenar_rengi(c, m)
    y, x = (H - h) // 2, (W - w) // 2
    if t["zemin"] == "saydam" and t["bicim"] != ".jpg":
        sonuc = np.zeros((H, W, 4), np.uint8)
        sonuc[y:y + h, x:x + w] = np.dstack((c, m))
        return sonuc
    sonuc = _zemin({**t, "zemin": "renk", "renk": "#ffffff"} if t["zemin"] == "saydam" else t, ilk, W, H)  # JPEG saydam olamaz
    yer, a = sonuc[y:y + h, x:x + w], m[..., None].astype(np.uint16)
    yer[:] = (c * a + yer * (255 - a) + 127) // 255
    return sonuc


def konu(c):
    m = arkaplan.konu_maskesi(c)
    if m is None:
        raise ValueError("Belirgin bir konu bulunamadı, arka planı silinemedi.")
    return m


def hedef(yol, t):
    """Sonucun yazılacağı ad; doluysa dosya.bos_ad sonuna sayı ekler."""
    return (Path(t["klasor"]) if t["klasor"] else yol.parent / KLASOR) / f"{yol.stem}_duzenli{t['bicim']}"


def uygula(yol, cikti, p, t):
    """p: fotoğrafın Ayzıt'taki ayarları. Fotoğrafın kendisine yazılmaz."""
    im, exif = dosya.ac(yol)
    c = islem.isle(im, p, tur=np.uint8)
    del im
    c = dosya.susle(olustur(c, t, konu(c) if t["sil"] else None), t["sus"])
    cikti.parent.mkdir(parents=True, exist_ok=True)
    dosya.kaynak_mi(yol, cikti)
    dosya.resim_yaz(cikti, c, t["kalite"], dosya.bilgi_yaz(exif, t["bilgi"]))
