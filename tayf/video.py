# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Tepegöz'ün hesabı: video projesi, karelerin ve sesin zaman çizgisinden üretilmesi, MP4 yazma. Arayüzü bilmez.

Klipler art arda, boşluksuz durur; süreleri projenin karesiyle sayılır. Önizleme ve dışa aktarma aynı Cizer.kare() ve karistir() yolundan geçer."""
import json
import math
import os
import re
import shutil
import sys
import tempfile
import threading
import wave
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

import anahtar
import dil
import ses
import videoakis
import videoefekt
import videomaske
import videosabit
import videoses
from ses import BLOK, HIZ

UZANTILAR = (".mp4", ".mov", ".m4v", ".mkv", ".avi", ".wmv", ".webm", ".3gp", ".mts", ".m2ts")
RESIMLER = (".jpg", ".jpeg", ".png", ".webp", ".bmp")
SESLER = (".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".wma")
UZANTI = ".tvd"
RESIM_SURESI = 5.0
SURUM = 25
PAKET = "Dosyalar"  # paketlenen projenin yanında, videoların durduğu klasör
FPSLER = (23.976, 24, 25, 29.97, 30, 50, 59.94, 60)
OKUYUCU_COK = 6
EN_UZUN_HIZLI = HIZ * 60 * 20  # daha uzun videoda hız sesin perdesini de değiştirir
BOYLAR = {"Özgün boy": None, "1080p": 1080, "720p": 720, "480p": 480}  # kısa kenar
AKTARMALAR = {"mp4": ("MP4, H.264: her yerde açılır", ".mp4"), "hevc": ("MP4, HEVC: daha küçük dosya", ".mp4"), "gif": ("Hareketli GIF, sessiz", ".gif"), "png": ("Resim dizisi, PNG: her kare ayrı resim", ".png"), "ses": ("Yalnız ses", None)}
SES_BICIMLERI = {ad: ses.KAYIT[ad] for ad in ("MP3, 320 kbit/sn", "MP3, 192 kbit/sn", "WAV, 16 bit", "FLAC, kayıpsız")}
GIF_BOYLARI, GIF_EN_COK = {"480p": 480, "360p": 360, "240p": 240, "720p": 720}, 1500  # en çok kare
HEVC_ORANI = 0.6  # aynı görüntü için H.264'ün bit hızının bu kadarı yeter


# ---------- dosya okuma ----------

class _CvKareler:
    """Geliştirme ortamı (Windows dışı) için; Tayf'ın kendisi videomf kullanır."""

    def __init__(self, yol, b, en, boy):
        self.v, self.boyut = cv2.VideoCapture(str(yol)), (en, boy)
        if not self.v.isOpened():
            raise OSError("Dosya bulunamadı.")

    def ileri(self):
        t = self.v.get(cv2.CAP_PROP_POS_FRAMES) / (self.v.get(cv2.CAP_PROP_FPS) or 30)
        oldu, im = self.v.read()
        return (t, cv2.cvtColor(cv2.resize(im, self.boyut, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2BGRA)) if oldu else None

    def sar(self, t):
        self.v.set(cv2.CAP_PROP_POS_FRAMES, int(t * (self.v.get(cv2.CAP_PROP_FPS) or 30)))

    def kapat(self):
        self.v.release()


def _cv_bilgi(yol):
    v = cv2.VideoCapture(str(yol))
    if not v.isOpened():
        raise OSError("Bu dosya türü açılamıyor.")
    fps, n = v.get(cv2.CAP_PROP_FPS) or 30, v.get(cv2.CAP_PROP_FRAME_COUNT)
    b = {"en": int(v.get(cv2.CAP_PROP_FRAME_WIDTH)), "boy": int(v.get(cv2.CAP_PROP_FRAME_HEIGHT)), "fps": fps, "sure": n / fps, "ses": False, "donus": 0}
    v.release()
    return b


def _resim_oku(yol):
    """Fotoğraf dik ve BGRX gelir; saydam yeri siyahtır."""
    from PIL import Image, ImageOps
    try:
        with Image.open(yol) as r:
            r = ImageOps.exif_transpose(r).convert("RGBA")
            r.thumbnail((4096, 4096))
            im = cv2.cvtColor(np.asarray(r), cv2.COLOR_RGBA2BGRA)
    except Image.DecompressionBombError as e:
        raise OSError("Resim çok büyük.") from e
    if im[..., 3].min() < 255:
        im[..., :3] = (im[..., :3] * (im[..., 3:] / 255.0)).astype(np.uint8)
    return im


class _Resim:
    """Fotoğrafın okuyucusu: her anda aynı kare."""

    def __init__(self, yol, en, boy):
        self.im = cv2.resize(_resim_oku(yol), (en, boy), interpolation=cv2.INTER_AREA)

    def kare(self, t):
        return self.im

    def kapat(self):
        pass


def bilgi(yol):
    """Videonun boyu, hızı, süresi; açılamazsa OSError."""
    if not Path(yol).is_file():
        raise OSError("Dosya bulunamadı.")
    if Path(yol).suffix.lower() in RESIMLER:
        h, w = _resim_oku(yol).shape[:2]
        return {"en": w, "boy": h, "fps": 30, "sure": RESIM_SURESI, "ses": False, "donus": 0, "resim": True}
    if sys.platform == "win32":
        import videomf
        b = videomf.bilgi(yol)
    else:
        b = _cv_bilgi(yol)
    if b["sure"] <= 0:
        raise OSError("Videonun süresi okunamadı.")
    return b


class Okuyucu:
    """Bir videodan istenen andaki kareyi verir; ileri giderken sırayla okur, uzağa ya da geriye sarar."""

    def __init__(self, yol, b, en, boy):
        if b.get("sira"):
            from videodizi import Kareler
        elif sys.platform == "win32":
            from videomf import Kareler
        else:
            Kareler = _CvKareler
        self.k, self.simdi, self.sonra, self.sure = Kareler(yol, b, en, boy), None, None, b["sure"]

    def kare(self, t):
        """t anında ekranda duran kare; BGRX. Hiç kare yoksa None."""
        t = min(t, self.sure) + 0.0005  # karenin başlangıcı yuvarlanınca bir önceki kare gelmesin
        if self.simdi is None or t < self.simdi[0] or t > self.simdi[0] + 1.5:
            self._sar(t)
        self._ilerle(t)
        if self.simdi is None and t > 0.1:  # yazan süreden önce biten video: son karesi durur
            self._sar(max(0, t - 2))
            self._ilerle(t)
        return self.simdi and self.simdi[1]

    def cift(self, t):
        """t anını saran iki kare: ((an, kare), (an, kare)); sonrası yoksa None."""
        return (self.simdi, self.sonra) if self.kare(t) is not None and self.sonra else None

    def _sar(self, t):
        self.k.sar(max(0, t))
        self.simdi, self.sonra = None, self.k.ileri()

    def _ilerle(self, t):
        while self.sonra and (self.simdi is None or self.sonra[0] <= t):
            self.simdi, self.sonra = self.sonra, self.k.ileri()

    def kapat(self):
        self.k.kapat()


class TersOkuyucu(Okuyucu):
    """Geriye oynayan klip: videoyu baştan sona doğru parça parça okur, parçanın karelerini bellekte tutup sondan başa verir."""

    def __init__(self, yol, b, en, boy):
        super().__init__(yol, b, en, boy)
        self.L, self.fps = deque(maxlen=min(48, max(4, 160_000_000 // (en * boy * 4)))), b["fps"]

    def kare(self, t):
        t = min(t, self.sure) + 0.0005
        if not self.L or not self.L[0][0] <= t < self.L[-1][0] + 1.5 / self.fps:
            self.L.clear()
            self.k.sar(max(0, t - (self.L.maxlen - 1) / self.fps))
            while x := self.k.ileri():
                self.L.append((x[0], x[1].copy()))
                if x[0] > t:
                    break
            if not self.L:
                x = super().kare(t)  # yazan süreden önce biten video
                return x
        return next((im for a, im in reversed(self.L) if a <= t), self.L[0][1])

    def cift(self, t):
        if self.L and self.L[-1][0] <= t + 0.0005 < self.sure - 1 / self.fps:  # sonrası bellekte yok
            self.L.clear()
        self.kare(t)
        i = next((i for i in range(len(self.L) - 1) if self.L[i][0] <= t + 0.0005 < self.L[i + 1][0]), None)
        return None if i is None else (self.L[i], self.L[i + 1])


def okuyucu_ac(yol, b, en, boy, ters=False, medya=None, hafif=None):
    """medya: grubun içindeki dosyaların kayıtları; hafif: Cizer.hafif."""
    if b.get("dizi"):
        import videogrup
        return videogrup.Okuyucu(yol, medya, en, boy, hafif or {})
    return _Resim(yol, en, boy) if b.get("resim") else (TersOkuyucu if ters else Okuyucu)(yol, b, en, boy)


# ---------- proje ----------

# Klibin videodan bağımsız ayarları. gecis: bu klibe girilirken; ilk klipte siyahtan açılır. kay: dolduran görüntünün hangi yanı görünür.
KLIP = {"ses": 1.0, "hiz": 1.0, "ters": False, "akis": False, "ses_gir": 0.0, "ses_cik": 0.0, "ses_once": 0.0, "ses_sonra": 0.0, "ses_fx": {}, "kamera": 0, "gecis": "yok", "gecis_sure": 0.5, "sigdirma": "sigdir", "kay": 0, "don": 0, "ayna": False, "sabit": 0,
        "hareket": "yok", "isik": 0, "kontrast": 0, "sicaklik": 0, "doygunluk": 0,
        "x": 0.5, "y": 0.5, "boyut": 1.0, "aci": 0.0, "opak": 1.0, "anahtar": {}, **{ad: 0 for ad in videoefekt.EFEKTLER},
        "egri": {}, "denge": {}, "bant": {}, "lut": "", "lut_guc": 100, **videomaske.KLIP}  # egri, denge, bant, maske_nokta, ses_fx: yerinde değişmez, yenisi konur
# Anahtar kareyle değişebilen ayarlar ve sınırları. x, y: ortasının çerçevedeki yeri, oranla; boyut: 1 yerleşimin verdiği boy.
RENK = (*videoefekt.RENKLER, "egri", "denge", "bant", "lut", "lut_guc")  # medya kaydında "renk" olarak da durabilir: o videonun bütün parçalarına işler
KLIP_ANAHTAR = {"x": (-2, 3), "y": (-2, 3), "boyut": (0.05, 10), "aci": (-3600, 3600), "opak": (0, 1), **{ad: (-100, 100) for ad in videoefekt.RENKLER}, **{ad: (0, 100) for ad in videoefekt.EFEKTLER}, **videomaske.ALAN}
YER = "x", "y", "boyut", "aci", "opak"
SES_ANAHTAR = {"ses": (0, 2)}
HIZ_ANAHTAR = {"hiz": (0.1, 8)}  # değişince klibin süresi de değişir: hizi_koru
YAZI_ANAHTAR = {"x": (-0.5, 1.5), "y": (-0.5, 1.5), "boy": (0.002, 3), "en": (0.002, 4), "aci": (-3600, 3600), "opak": (0, 1)}
ORANLAR = {"ilk": ("İlk klipten", None), "yatay": ("Yatay 16:9", (1920, 1080)), "dikey": ("Dikey 9:16", (1080, 1920)), "kare": ("Kare 1:1", (1080, 1080)), "gonderi": ("Gönderi 4:5", (1080, 1350))}


# Üst katmanda duran klibin fazladan ayarları; belir, kaybol: saniye. Listede sonra gelen üsttedir.
UST = {"mod": "normal", "belir": 0.0, "kaybol": 0.0, "perde": False, "perde_renk": "#00c000", "perde_guc": 35, "perde_yumusak": 20}


def adi(medya, yol):
    """Dosyanın ya da grubun kullanıcıya görünen adı."""
    return medya.get(yol, {}).get("ad") or Path(yol).name


KARISIM = {"video": 1.0, "muzik": 1.0, "soz": 1.0}  # videoların, müziğin ve seslendirmenin ayrı ayrı ses düzeyi


def bos():
    return {"surum": SURUM, "oran": "ilk", "en": 1920, "boy": 1080, "fps": 30, "karart": False, "duzey": 0.0, "karisim": dict(KARISIM), "medya": {}, "klipler": [], "yazilar": [], "sesler": [], "ustler": [], "isaretler": [], "aralik": None, "kameralar": []}


def fps_yuvarla(fps):
    """Telefonlar 29.87 gibi değişken hız yazar; en yakın bilinen hız kullanılır."""
    return min(FPSLER, key=lambda f: abs(f - fps))


def yeni_no(p):
    return max((k["no"] for k in p["klipler"] + p["yazilar"] + p["sesler"] + p["ustler"]), default=0) + 1


def renk_farki(d):
    """Renk ayarlarından yalnız değişmiş olanlar."""
    return {a: d[a] for a in RENK if d[a] != KLIP[a]}


def medyaya(p, yol, b):
    """Dosyayı listeye koyar; önceden varsa etiketi ve rengi kalır."""
    p["medya"][str(yol)] = {**{a: v for a, v in p["medya"].get(str(yol), {}).items() if a in ("etiket", "renk")}, **b}


HAL = "gizli", "kilit"  # yalnız açıksa öğede durur. gizli: görünmez ve duyulmaz; kilit: değişmez, taşınmaz, silinmez


def hal_oku(k):
    return {a: True for a in HAL if k.get(a)}


def hal_yaz(p, nolar, ad, v):
    for k in (oge_bul(p, no)[1] for no in nolar):
        k.pop(ad, None)
        if v:
            k[ad] = True


def kilidi_bozan(eski, p):
    """Eski hâlde kilitli olup şimdi değişmiş ya da silinmiş öğe var mı? Kilidi açılan sayılmaz."""
    for ad in LISTELER.values():
        yeni = {k["no"]: k for k in p[ad]}
        for k in eski[ad]:
            if k.get("kilit"):
                y = yeni.get(k["no"])
                if y is None or y.get("kilit") and {**y, "gizli": 0} != {**k, "gizli": 0}:
                    return True
    return False


def klip_ekle(p, yol, b, yer=None):
    """Videonun tamamını zaman çizgisine koyar; ilk klip projenin boyunu ve hızını belirler."""
    if not p["klipler"]:
        p["fps"] = fps_yuvarla(b["fps"])
    medyaya(p, yol, b)
    # aşağı yuvarlanır: ses görüntüden birkaç milisaniye uzun yazılır, klibin sonunda son kare iki kez durmasın
    k = {"no": yeni_no(p), "yol": str(yol), "bas": 0.0, "kare": max(1, int(b["sure"] * p["fps"] + 0.05)), **KLIP}
    p["klipler"].insert(len(p["klipler"]) if yer is None else yer, k)
    if len(p["klipler"]) == 1:
        boyutla(p)
    return k


def boyutla(p):
    """Projenin boyu: seçilen oran ya da ilk klibin kendisi (fotoğrafta uzun kenar en çok 1920)."""
    boy = ORANLAR[p["oran"]][1]
    if boy is None and p["klipler"]:
        b = p["medya"][p["klipler"][0]["yol"]]
        o = min(1, 1920 / max(b["en"], b["boy"])) if b.get("resim") else 1
        boy = tuple(max(2, int(b[a] * o) // 2 * 2) for a in ("en", "boy"))
    if boy:
        p["en"], p["boy"] = boy


def toplam(p):
    L = baslangiclar(p)
    return L[-1][1] + L[-1][0]["kare"] if L else 0


def aralik(p):
    """İşaretlenen aralığın (ilk karesi, son karesinden sonrası); işaret yoksa ya da videonun dışında kaldıysa None. Sonu None ise videonun sonudur."""
    if not p["aralik"]:
        return None
    a, b = p["aralik"][0], min(toplam(p), p["aralik"][1] or toplam(p))
    return (a, b) if a < b else None


def baslangiclar(p):
    """[(klip, ilk karesi)]; geçişte klip öncekinin sonuna biner."""
    L, n, once = [], 0, None
    for k in p["klipler"]:
        if once:
            n += once["kare"] - ortusme(p, once, k)
        L.append((k, n))
        once = k
    return L


def ortusme(p, once, k):
    """İki klibin geçişte birlikte göründüğü kare sayısı; ikisinin de yarısını aşmaz, böylece üç klip üst üste binmez."""
    return min(round(k["gecis_sure"] * p["fps"]), once["kare"] // 2, k["kare"] // 2) if k["gecis"] != "yok" else 0


def an(p, k, a):
    """Klibin a. karesinin videodaki saniyesi."""
    m = mesafe(k, a)
    return k["bas"] + (mesafe(k, k["kare"]) - m if k.get("ters") else m) / p["fps"]


def kare_ani(p, k, a):
    """Klibin a. karesinde görünen görüntünün videodaki saniyesi; geri oynarken karenin sonu değil başı."""
    return an(p, k, a + 1 if k.get("ters") else a)


@lru_cache(64)
def _yol(L):
    """Hız anahtarlarından (kareler, o kareye dek videoda gidilen yol); uçların dışında hız sabittir."""
    x = np.arange(math.floor(min(0, L[0][0])) - 1, math.ceil(max(0, L[-1][0])) + 2)
    y = np.concatenate([[0], np.cumsum(anahtar.deger(L, x[:-1] + 0.5))])
    return x, y - y[np.searchsorted(x, 0)]


def _uzat(v, x, y):
    """np.interp, uçlarda aynı eğimle sürer."""
    s = np.interp(v, x, y)
    s = np.where(v < x[0], y[0] + (v - x[0]) * (y[1] - y[0]) / (x[1] - x[0]), s)
    s = np.where(v > x[-1], y[-1] + (v - x[-1]) * (y[-1] - y[-2]) / (x[-1] - x[-2]), s)
    return s if s.ndim else float(s)


def _hizlari(k):
    L = k["anahtar"].get("hiz")
    return L and _yol(tuple(map(tuple, L)))


def mesafe(k, a):
    """Klibin başından a. karesine dek videoda gidilen yol, kare sayısıyla. a dizi de olabilir."""
    Y = _hizlari(k)
    return _uzat(a, *Y) if Y else a * k.get("hiz", 1.0)


def _karesi(k, m):
    """mesafe()'nin tersi: videoda m kare gidilen yer, klibin kaçıncı karesi."""
    Y = _hizlari(k)
    return _uzat(m, *Y[::-1]) if Y else m / k.get("hiz", 1.0)


def gorunen_yer(p, k):
    """Klibin videodan gösterdiği yer, saniyeyle."""
    return k["bas"], k["bas"] + mesafe(k, k["kare"]) / p["fps"]


def duran(b):
    """Kamera titremesi ölçülemeyen: fotoğraf ya da grup."""
    return bool(b.get("resim") or b.get("dizi"))


def titreme_parcalari(p):
    """Titremesi giderilecek kliplerin ölçülmemiş parçaları: (video, parça)."""
    L = [x for y in dict.fromkeys(k["yol"] for k in p["klipler"] + p["ustler"]) if (d := p["medya"][y].get("dizi")) for x in titreme_parcalari({**d, "medya": p["medya"]})]
    L += [(k["yol"], i) for k in p["klipler"] + p["ustler"] if k["sabit"] and not duran(p["medya"][k["yol"]]) for i in videosabit.parcalar(*gorunen_yer(p, k), p["medya"][k["yol"]]["sure"])]
    return [x for x in dict.fromkeys(L) if x[1] not in videosabit.OLCULEN.get(x[0], ())]


def ozel_hiz(k):
    """Klip geriye oynuyor ya da hızı zamanla değişiyor."""
    return bool(k.get("ters") or k["anahtar"].get("hiz"))


def sinirsiz(p, k):
    """Fotoğraf ve dondurulmuş kare istenildiği kadar uzar."""
    return not k["hiz"] or bool(p["medya"][k["yol"]].get("resim"))


def bul(p, i):
    """i. karede görünen klip ve onun ilk karesi; çizginin dışında None."""
    L = _gorunen(p, i)
    return L[-1] if L else None


def _gorunen(p, i):
    """i. karedeki klipler; geçişte iki tane, yenisi sonda."""
    return [(k, n) for k, n in baslangiclar(p) if n <= i < n + k["kare"]]


def oge_bul(p, no):
    """("klip", "yazi", "ses" ya da "ust", öğe, zaman çizgisindeki ilk karesi)"""
    for k, n in baslangiclar(p):
        if k["no"] == no:
            return "klip", k, n
    return next(((tur, y, y["yer"]) for tur, L in (("yazi", p["yazilar"]), ("ses", p["sesler"]), ("ust", p["ustler"])) for y in L if y["no"] == no), None)


def klip_bul(p, no):
    """(klip, ilk karesi)"""
    return next((x for x in baslangiclar(p) if x[0]["no"] == no), None)


def bol(p, i):
    """i. karedeki klibi ikiye böler, ikinci parçayı döndürür; i klibin ilk karesiyse ya da geçişe çok yakınsa None."""
    x = bul(p, i)
    if not x or x[1] == i:
        return None
    (k, n), L = x, p["klipler"]
    a, j = i - n, L.index(k)
    if j and a // 2 < ortusme(p, L[j - 1], k) or j + 1 < len(L) and (k["kare"] - a) // 2 < ortusme(p, k, L[j + 1]):
        return None
    yeni = {**k, "no": yeni_no(p), "kare": k["kare"] - a, "gecis": "yok", "ses_gir": 0.0}
    _baslari_ayir(p, k, yeni, a)
    anahtar.kaydir(yeni, -a)
    k["kare"], k["ses_cik"] = a, 0.0
    L.insert(j + 1, yeni)
    return yeni


def _ayir(p, i):
    """Zaman çizgisini i. kareden keser; oradan başlayan klibin sırasını döndürür, kesilemiyorsa (geçişin ortası) None. i'de başlayan klibin geçişi kalkar."""
    L = baslangiclar(p)
    if i >= toplam(p):
        return len(L)
    j = next((j for j, (_, n) in enumerate(L) if n == i), None)
    if j is None:
        yeni = bol(p, i)
        return p["klipler"].index(yeni) if yeni else None
    if j:
        kisalt(p, L[j - 1][0]["no"], 1, -ortusme(p, L[j - 1][0], L[j][0]))
        L[j][0]["gecis"] = "yok"
    return j


def _parca(p, yol, bas, kare):
    """Kaynaktan seçilen parçanın klibi; daha zaman çizgisinde değildir."""
    return {"no": yeni_no(p), "yol": str(yol), "bas": max(0.0, bas), "kare": max(1, kare), **KLIP}


def araya_koy(p, i, yol, bas, kare):
    """Videonun bas saniyesinden başlayan parçasını i. kareye sokar, sonrası ileri kayar. Yeni klip; i bir geçişin ortasıysa None."""
    L = baslangiclar(p)
    j = next((j for j, (_, n) in enumerate(L) if n == i), None)
    if j is None and (j := _ayir(p, i)) is None:
        return None
    k = _parca(p, yol, bas, kare)
    if not j and L:  # videonun başındaki açılma yeni klibe kalır
        k["gecis"], L[0][0]["gecis"] = L[0][0]["gecis"], "yok"
    p["klipler"].insert(j, k)
    return k


def uzerine_yaz(p, i, yol, bas, kare):
    """Parçayı i. kareden başlayarak alttaki kliplerin yerine koyar; öncesi ve sonrası yerinden oynamaz. Yeni klip; uçlardan biri bir geçişin ortasındaysa None."""
    q = {**p, "klipler": [{**k, "anahtar": dict(k["anahtar"])} for k in p["klipler"]]}
    kare = max(1, kare)
    if (son := _ayir(q, i + kare)) is None:
        return None
    sag = q["klipler"][son:]
    if (ilk := _ayir(q, i)) is None:
        return None
    k = _parca(q, yol, bas, kare)
    q["klipler"] = [*q["klipler"][:ilk], k, *sag]
    p["klipler"] = q["klipler"]
    return k


def _baslari_ayir(p, k, yeni, a):
    """a. kareden bölünen klibin iki parçasının videodaki başı; k daha kısaltılmamıştır."""
    if not p["medya"][k["yol"]].get("resim"):
        (k if k["ters"] else yeni)["bas"] = an(p, k, a)  # geri oynarken ikinci parça videonun daha başındadır


def kisalt(p, no, kenar, fark):
    """Öğenin başını (kenar -1) ya da sonunu (1) fark kare kaydırır; videosunun elverdiği kadar uzar. Olan farkı döndürür."""
    (tur, k, _), fps = oge_bul(p, no), p["fps"]
    kaynak = tur != "yazi" and not (tur != "ses" and sinirsiz(p, k))  # süresi dosyanınkiyle sınırlı
    ters, boy = k.get("ters"), mesafe(k, k["kare"]) if kaynak else 0
    once = kaynak and k["bas"] * fps  # videonun öncesinde ve sonrasında kalan kareler
    sonra = kaynak and p["medya"][k["yol"]]["sure"] * fps - once - boy
    if kenar < 0:
        fark = min(fark, k["kare"] - 1)
        if tur != "klip":
            fark = max(fark, -k["yer"])
        if kaynak:
            fark = max(fark, min(0, math.ceil(_karesi(k, -(sonra if ters else once)) - 0.05)))
            if not ters:
                k["bas"] = max(0.0, k["bas"] + mesafe(k, fark) / fps)
        if tur != "klip":
            k["yer"] += fark
        k["kare"] -= fark
        anahtar.kaydir(k, -fark)
    else:
        fark = max(fark, 1 - k["kare"])
        if kaynak:
            fark = min(fark, max(0, int(_karesi(k, boy + (once if ters else sonra)) + 0.05) - k["kare"]))
            if ters:
                k["bas"] = max(0.0, k["bas"] - (mesafe(k, k["kare"] + fark) - boy) / fps)
        k["kare"] += fark
    return fark


def sinir_kaydir(p, no, fark):
    """Klibin önceki kliple sınırını kaydırır: biri uzarken öbürü kısalır, videonun kalanı yerinden oynamaz. Olan farkı döndürür."""
    j = next((j for j, k in enumerate(p["klipler"]) if k["no"] == no), 0)
    if not j:
        return 0
    q = {**p, "klipler": [dict(k) for k in p["klipler"]], "ustler": []}
    farklar = kisalt(q, q["klipler"][j - 1]["no"], 1, fark), kisalt(q, no, -1, fark)
    fark = min(farklar, key=abs) if farklar[0] * farklar[1] > 0 else 0
    kisalt(p, p["klipler"][j - 1]["no"], 1, fark)
    kisalt(p, no, -1, fark)
    return fark


def icerik_kaydir(p, no, fark):
    """Klip yerinde ve aynı uzunlukta kalır, içinde videonun başka yeri görünür. fark: görüntünün sağa gideceği kare; olanı döndürür."""
    k, fps = oge_bul(p, no)[1], p["fps"]
    if sinirsiz(p, k):
        return 0
    boy = mesafe(k, k["kare"])
    hiz, son = boy / k["kare"] * (1 if k["ters"] else -1), max(0.0, p["medya"][k["yol"]]["sure"] - boy / fps)
    eski, k["bas"] = k["bas"], min(son, max(0.0, k["bas"] + fark * hiz / fps))
    return round((k["bas"] - eski) * fps / hiz)


def birlikte_kaydir(p, nolar, fark):
    """Birlikte seçilen yazı, ses ve üst katmanları aynı kadar kaydırır; sıradaki klipler yerinde kalır."""
    for ad in ("yazilar", "sesler", "ustler"):
        for y in p[ad]:
            if y["no"] in nolar:
                y["yer"] = max(0, y["yer"] + fark)


def oge_bol(p, no, i):
    """Yazıyı, sesi ya da üst klibi i. kareden ikiye böler; ikinci parça ya da i üstünde değilse None."""
    tur, k, n = oge_bul(p, no)
    if not n < i < n + k["kare"]:
        return None
    yeni = {**k, "no": yeni_no(p), "yer": i, "kare": n + k["kare"] - i}
    if tur == "ust":
        _baslari_ayir(p, k, yeni, i - n)
        yeni["belir"] = k["kaybol"] = 0.0
    k["kare"] = i - n
    anahtar.kaydir(yeni, n - i)
    if tur != "yazi":
        yeni["ses_gir"] = k["ses_cik"] = 0.0
    if tur == "ses":
        yeni["bas"] = k["bas"] + (i - n) / p["fps"]
    L = p[LISTELER[tur]]
    L.insert(L.index(k) + 1, yeni)
    return yeni


AYAR = "ayar"  # ayar katmanının dosya yerine geçen adı: altındaki bütün görüntüye renk ve efekt uygular


def ayar_ekle(p, i):
    """i. kareden başlayan ayar katmanı."""
    b = {"en": p["en"], "boy": p["boy"], "fps": 30, "sure": RESIM_SURESI, "ses": False, "donus": 0, "resim": True, "ayar": True}
    k = ust_ekle(p, i, AYAR, b)
    k.update(x=0.5, y=0.5, boyut=1.0)
    return k


LISTELER = {"klip": "klipler", "yazi": "yazilar", "ses": "sesler", "ust": "ustler"}


def ust_ekle(p, i, yol, b):
    """i. kareden başlayan üst katman: sağ üstte küçük görüntü."""
    medyaya(p, yol, b)
    k = {"no": yeni_no(p), "yol": str(yol), "bas": 0.0, "yer": i, **KLIP, **UST, "boyut": 0.4, "x": 0.76, "y": 0.26}
    k["kare"] = max(1, min(int(b["sure"] * p["fps"] + 0.05), max(1, toplam(p) - i)))
    p["ustler"].append(k)
    return k


def uste_al(p, k):
    """Sıradaki klibi, durduğu yerde üst katmana taşır; tek klip taşınmaz."""
    if len(p["klipler"]) < 2:
        return None
    yer = klip_bul(p, k["no"])[1]
    p["klipler"].remove(k)
    yeni = {**k, **UST, "gecis": "yok", "yer": min(yer, toplam(p) - 1)}
    p["ustler"].append(yeni)
    return yeni


def alta_al(p, k):
    """Üst katmanı, durduğu yere en yakın klip sınırında sıraya koyar."""
    L = [n for _, n in baslangiclar(p)] + [toplam(p)]
    p["ustler"].remove(k)
    yeni = {a: v for a, v in k.items() if a != "yer" and a not in UST}
    p["klipler"].insert(min(range(len(L)), key=lambda j: abs(L[j] - k["yer"])), yeni)
    return yeni


def boyutu(p, k, en, boy):
    """Klibin karesinin en×boy çerçeveye göre okunan boyu; döndürülmeden önce."""
    b = p["medya"][k["yol"]]
    W, H = (boy, en) if k["don"] % 180 else (en, boy)
    if k["sigdirma"] == "doldur":
        o = max(W / b["en"], H / b["boy"])
        return tuple(max(2, math.ceil(b[a] * o / 2) * 2) for a in ("en", "boy"))
    return sigdir(b["en"], b["boy"], W, H)


def koseler(p, k, a, en, boy):
    """Klibin a. karesinin dört köşesi, en×boy çerçevede."""
    w, h = boyutu(p, k, en, boy)
    d = anahtar.coz(k, a)
    return videoefekt.koseler(*((h, w) if k["don"] % 180 else (w, h)), en, boy, k["sigdirma"], k["kay"], *(d[ad] for ad in ("x", "y", "boyut", "aci")))


def maske_matrisi(p, k, a, en, boy):
    """(klibin karesinin eni, boyu, onun noktalarını en×boy çerçeveye götüren 3×3 matris): maske klibin karesine göre durur."""
    if k["yol"] == AYAR:
        return en, boy, np.eye(3)
    w, h = boyutu(p, k, en, boy)
    w, h = (h, w) if k["don"] % 180 else (w, h)
    d = anahtar.coz(k, a)
    return w, h, np.vstack([videoefekt.matris(w, h, en, boy, k["sigdirma"], k["kay"], *(d[ad] for ad in ("x", "y", "boyut", "aci"))), (0, 0, 1)])


def maske_izle(p, k, a, dur=lambda: False, d=None):
    """d: maskenin ilk karedeki ayarları, verilmezse klibinkiler. Maskenin a. kareden sonra klibin sonuna dek görüntüyü izleyen yerleri; videomaske.izle'nin verdikleri. dur() doğru olunca bırakır."""
    en, boy = sigdir(p["en"], p["boy"], 640, 640)
    c = Cizer(en, boy)

    def kareler():
        n = oge_bul(p, k["no"])[2]
        q = {**p, "ustler": [u for u in p["ustler"][:next((i for i, u in enumerate(p["ustler"]) if u["no"] == k["no"]), 0)]], "yazilar": []}
        for i in range(a, k["kare"]):
            if dur():
                return
            im = c.kare(q, n + i) if k["yol"] == AYAR else c._klip_karesi(p, k, kare_ani(p, k, i))
            if im is None:
                return
            yield im if k["yol"] == AYAR else videoefekt.don(im, k["don"], k["ayna"])
    try:
        return list(videomaske.izle(kareler(), d or anahtar.coz(k, a)))
    finally:
        c.kapat()


def kadraj_noktasi(p, k, a, yer):
    """Çerçevede yer (oranla) noktasında duran şeyin klibin karesindeki yeri, oranla."""
    w, h, m = maske_matrisi(p, k, a, p["en"], p["boy"])
    x, y, _ = np.linalg.inv(m) @ (yer[0] * p["en"], yer[1] * p["boy"], 1)
    return x / w, y / h


def kadraj_izle(p, k, a, nokta, dur=lambda: False, ilerle=lambda o: None):
    """Klibin a. karesinde nokta'da duran şeyi ortada tutan ayarlar: (yazılacak ayarlar, izlenen kare sayısı). Çerçeve hep dolu kalır. Durdurulursa None."""
    w, h = (b := p["medya"][k["yol"]])["en"], b["boy"]
    w, h = (h, w) if k["don"] % 180 else (w, h)
    en = 0.2 * min(1, h / w)
    d = {**KLIP, "maske": "daire", "maske_x": nokta[0], "maske_y": nokta[1], "maske_en": en, "maske_boy": en * w / h}
    duz = {**k, "sabit": k["sabit"], "maske": "", "akis": False}
    ileri = maske_izle(p, duz, a, dur, d)
    ilerle(0.5)
    ters = {**duz, "ters": not k["ters"], "no": -1}  # geriye doğru okumak pahalı; ters oynayan kopyası ileri okunur
    geri = maske_izle({**p, "klipler": [ters]}, ters, k["kare"] - 1 - a, dur, d) if a and "hiz" not in k["anahtar"] else []
    if dur():
        return None
    L = np.array([x[:2] for x in geri[::-1]] + [nokta] + [x[:2] for x in ileri])
    ilk, izlenen = a - len(geri), len(L)
    L = np.concatenate([np.repeat(L[:1], ilk, 0), L, np.repeat(L[-1:], k["kare"] - ilk - izlenen, 0)])
    s = max(1.0, 0.25 * p["fps"])
    n = int(3 * s)
    g = np.exp(-0.5 * (np.arange(-n, n + 1) / s) ** 2)
    L = np.stack([np.convolve(np.pad(c, n, "edge"), g / g.sum(), "valid") for c in L.T], 1)
    W, H = p["en"], p["boy"]
    q = {**k, "sigdirma": "doldur", "kay": 0, "aci": 0.0, "hareket": "yok", "boyut": max(1.0, k["boyut"]), "anahtar": {}}
    w, h = boyutu(p, q, W, H)
    w, h = (h, w) if k["don"] % 180 else (w, h)
    if max(w * q["boyut"] / W, h * q["boyut"] / H) < 1.08:  # kayacak yer yoksa biraz yakınlaşır
        q["boyut"] = 1.4
    yeni = {}
    for i, (ad, uzun, cerceve) in enumerate((("x", w * q["boyut"], W), ("y", h * q["boyut"], H))):
        pay = max(0.0, (uzun - cerceve) / 2 / cerceve)  # bundan çok kayınca kenar görünür
        v = np.clip(0.5 - (L[:, i] - 0.5) * uzun / cerceve, 0.5 - pay, 0.5 + pay)
        yeni[ad] = [[t, x, "duz"] for t, x in videomaske.sadelestir([[t, float(x)] for t, x in enumerate(v)], 0.002)] if len(v) > 1 else [[0, float(v[0]), "duz"]]
        if np.ptp(v) < 0.004:
            q[ad] = float(v.mean())
            del yeni[ad]
    anahtarlar = {**{ad: M for ad, M in k["anahtar"].items() if ad not in ("x", "y", "boyut", "aci")}, **yeni}
    return {**{ad: q[ad] for ad in ("sigdirma", "kay", "aci", "hareket", "boyut", "x", "y")}, "anahtar": anahtarlar}, izlenen


def ses_ekle(p, i, yol, bas=0.0, kare=None, **ayar):
    """i. kareden başlayan müzik ya da ses; videonun sonunu aşmaz."""
    s = {"no": yeni_no(p), "yol": str(yol), "yer": i, "bas": bas, "ses": 1.0, "ses_gir": 0.0, "ses_cik": 0.0, "kis": False, "ses_fx": {}, "anahtar": {}, **ayar}
    s["kare"] = kare or max(1, min(int((p["medya"][s["yol"]]["sure"] - bas) * p["fps"] + 0.05), max(1, toplam(p) - i)))
    p["sesler"].append(s)
    return s


def sesi_ayir(p, k):
    """Klibin sesini müzik gibi ayrı bir öğe yapar, klibi susturur."""
    s = ses_ekle(p, oge_bul(p, k["no"])[2], k["yol"], k["bas"], k["kare"], **{a: k[a] for a in ("ses", "ses_gir", "ses_cik", "ses_fx")})
    s["anahtar"] = {a: L for a, L in k["anahtar"].items() if a in SES_ANAHTAR}
    k["ses"], k["anahtar"] = 0.0, {a: L for a, L in k["anahtar"].items() if a not in SES_ANAHTAR}
    return s


def sesli(o):
    """Klibin ya da müziğin sesi bir yerinde duyulur mu."""
    return not o.get("gizli") and bool(o["anahtar"].get("ses") or o["ses"])


def ses_kanali(p, o):
    """Öğenin sesinin KARISIM'daki adı. Klipten ayrılan ses de videonundur."""
    return "soz" if o.get("soz") else "muzik" if p["medya"][o["yol"]].get("muzik") else "video"


def ses_gucu(p, o, t):
    """Ses düzeyi; t: öğenin başından sayılan örnekler (dizi) ya da örnek."""
    L, g = o["anahtar"].get("ses"), p["karisim"][ses_kanali(p, o)]
    return (anahtar.deger(L, t * p["fps"] / HIZ) if L else o["ses"]) * g


def ses_yollari(p):
    """Sesi çözülmesi gereken dosyalar."""
    return list(dict.fromkeys(k["yol"] for k in p["klipler"] + p["ustler"] + p["sesler"] if p["medya"][k["yol"]]["ses"]))


def dondur(p, i, sure=2.0):
    """i. kareyi durdurur: klibi oradan böler, araya sure saniye duran görüntü koyar. Yeni klip ya da None."""
    x = bul(p, i)
    if not x:
        return None
    (k, n), L = x, p["klipler"]
    t = kare_ani(p, k, i - n)
    if i > n and bol(p, i) is None:
        return None
    yeni = {**k, "no": yeni_no(p), "bas": t, "kare": max(1, round(sure * p["fps"])), "gecis": "yok"}
    if i == n:  # klibin başı donuyor: geçiş donan kareye kalır
        yeni["gecis"], k["gecis"] = k["gecis"], "yok"
    anahtar.sabitle(yeni, i - n)
    yeni.update(hiz=0.0, ters=False)
    L.insert(L.index(k) + (i > n), yeni)
    return yeni


def hizlandir(p, k, hiz, uzunluk, a=0):
    """Klibin hızını değiştirir; hızı zamanla değişiyorsa a. kareye anahtar koyar. uzunluk: klibin videodan aldığı saniye; süresi ona göre değişir."""
    if "hiz" in k["anahtar"]:
        anahtar.yaz(k, "hiz", a, hiz)
    else:
        anahtar.olcekle(k, k["hiz"] / hiz)
        k["hiz"] = hiz
    suresini_bul(p, k, uzunluk)


def suresini_bul(p, k, uzunluk):
    """Klibin süresi, videodan uzunluk saniye alacak kadar olur."""
    k["kare"] = max(1, round(_karesi(k, uzunluk * p["fps"])))


def hizi_koru(p, k, f):
    """f() hız anahtarlarını değiştirse de klip videonun aynı yerini gösterir."""
    once, uzunluk = k["anahtar"].get("hiz"), k["hiz"] if k and "hiz" in k else 0
    uzunluk = uzunluk and mesafe(k, k["kare"]) / p["fps"]
    f()
    if uzunluk and k["anahtar"].get("hiz") != once and not sinirsiz(p, k):
        suresini_bul(p, k, uzunluk)


# Bir klipten öbürüne yapıştırılan görünüş ayarları
GORUNUS = [a for a in KLIP if a not in ("ses", "hiz", "ters", "akis", "ses_gir", "ses_cik", "ses_once", "ses_sonra", "ses_fx", "gecis", "gecis_sure", "anahtar", "sabit", "kamera")]


def gorunus_yapistir(k, hedef):
    """k klibinin rengi, efektleri, maskesi ve yeri hedefe geçer; hızı ve sesi kendinin kalır."""
    hedef.update({a: k[a] for a in GORUNUS})
    kalan = {**SES_ANAHTAR, **HIZ_ANAHTAR}
    hedef["anahtar"] = {**{a: L for a, L in hedef["anahtar"].items() if a in kalan}, **{a: L for a, L in k["anahtar"].items() if a not in kalan}}


def kopyala(p, nolar):
    """Panoya konacak kopya: öğeler, birbirlerine göre yerleri ve dosyaları."""
    L = sorted(([tur, json.loads(json.dumps(k)), n] for tur, k, n in (oge_bul(p, no) for no in nolar)), key=lambda x: x[2])
    ilk = min([n for tur, _, n in L if tur == "klip"] or [n for *_, n in L])
    import videogrup
    yollar = videogrup.hepsi(p["medya"], [k["yol"] for _, k, _ in L if "yol" in k])
    return {"ogeler": [[tur, k, n - ilk] for tur, k, n in L], "medya": {y: dict(b) for y, b in p["medya"].items() if y in yollar}}


def yapistir(p, pano, i):
    """Panodakileri i. kareye koyar; klipler en yakın klip sınırından sıraya girer. Yeni öğelerin numaralarını döndürür."""
    for y, b in pano["medya"].items():
        p["medya"].setdefault(y, dict(b))
    yeni = [[tur, {**{a: v for a, v in json.loads(json.dumps(k)).items() if a != "kilit"}, "no": yeni_no(p) + j}, n] for j, (tur, k, n) in enumerate(pano["ogeler"])]
    klipler = [k for tur, k, _ in yeni if tur == "klip"]
    if klipler:
        eski = json.loads(json.dumps(p))
        L = [n for _, n in baslangiclar(p)] + [toplam(p)]
        j = min(range(len(L)), key=lambda j: abs(L[j] - i))
        p["klipler"][j:j] = klipler
        i = baslangiclar(p)[j][1]
        if eski["klipler"]:
            esle(eski, p)
        else:
            boyutla(p)
    for tur, k, n in yeni:
        if tur != "klip":
            k["yer"] = max(0, i + n)
            p[LISTELER[tur]].append(k)
    return [k["no"] for _, k, _ in yeni]


def yazi_ekle(p, i, yazi, altyazi=False, kare=None, **bicim):
    """i. kareden başlayan yazı; altyazılar ortak görünür, yenisi öncekilerin biçimini alır."""
    from videoyazi import BICIM, HAZIR
    y = {"no": yeni_no(p), "altyazi": altyazi, "yazi": yazi, "yer": i, "kare": kare or round(3 * p["fps"]), "anahtar": {}, **BICIM, **(HAZIR["Altyazı"] if altyazi else {}), **bicim}
    eski = next((x for x in p["yazilar"] if x["altyazi"]), None) if altyazi else None
    if eski:
        y.update({a: eski[a] for a in BICIM})
    if altyazi:  # altyazılar üst üste binmesin: öncekini kısalt, sonrakine değmeden bit
        for x in p["yazilar"]:
            if x["altyazi"] and x["yer"] < i:
                x["kare"] = min(x["kare"], i - x["yer"])
            elif x["altyazi"] and x["yer"] > i:
                y["kare"] = min(y["kare"], x["yer"] - i)
    p["yazilar"].append(y)
    return y


def baslik_ekle(p, i, ad):
    """Hazır başlığın yazılarını ve şekillerini i. kareden başlatır; hepsi birlikte biter. Numaralarını döndürür."""
    from videoyazi import BASLIKLAR, sola_daya
    son, L = i + round(4 * p["fps"]), []
    son = max(min(son, toplam(p)), i + round(1.5 * p["fps"]))
    for yazi, b, gec in BASLIKLAR[ad]:
        yazi = dil.c(yazi)
        yer = i + round(gec * p["fps"])
        y = yazi_ekle(p, yer, yazi, kare=max(1, son - yer), **{a: v for a, v in b.items() if a != "_sol"})
        if "_sol" in b:
            y["x"] = sola_daya(y, b["_sol"], p["en"], p["boy"])
        L.append(y["no"])
    return L


def dizilis(p):
    """Yazıların yerini etkileyen her şey."""
    return [(k["no"], n, k["bas"], k["kare"], k["hiz"], k["ters"], k["anahtar"].get("hiz")) for k, n in baslangiclar(p)]


def esle(eski, p):
    """Klipler değişince yazılar üstünde durdukları görüntüyü izler: kesilen yerin yazısı kısalır ya da silinir. Silinen yazı sayısını döndürür."""
    fps, yerler = p["fps"], {k["no"]: (k, n) for k, n in baslangiclar(p)}
    eskiler = baslangiclar(eski)
    yeniler = [x for no, x in yerler.items() if no not in {k["no"] for k, _ in eskiler}]  # bölmenin ikinci parçaları
    son, kalan = toplam(eski), []
    for y in p["yazilar"]:
        if y.get("kilit"):
            kalan.append(y)
            continue
        yer, atlanan, kare = None, 0, max(0, y["yer"] + y["kare"] - max(son, y["yer"]))  # videonun sonundan taşan kısım olduğu gibi kalır
        for j, (k, n) in enumerate(eskiler):
            bitis = eskiler[j + 1][1] if j + 1 < len(eskiler) else n + k["kare"]  # geçişte yeni gelen klip sayılır
            a, b = max(y["yer"], n) - n, min(y["yer"] + y["kare"], bitis) - n
            if a >= b:
                continue
            ayni = yerler.get(k["no"])
            if sinirsiz(eski, k) or ayni and not ayni[0]["hiz"]:
                if ayni:
                    if yer is None:
                        atlanan = n + a - y["yer"]
                    a, b = min(a, ayni[0]["kare"] - 1), min(b, ayni[0]["kare"])
                    yer = ayni[1] + a if yer is None else yer
                    kare += b - a
                continue
            s, s1 = an(eski, k, a), an(eski, k, b)
            adaylar = [x for x in (ayni, *yeniler) if x and x[0]["yol"] == k["yol"]]
            if ozel_hiz(k) or any(ozel_hiz(x[0]) for x in adaylar):
                eski_an = an(eski, k, np.arange(a, b + 1))
                for q, ilk in sorted(adaylar, key=lambda x: x[1]):
                    t = an(p, q, np.arange(q["kare"]) + 0.5)
                    ic = np.flatnonzero((t > min(s, s1)) & (t < max(s, s1)))
                    if len(ic):
                        if yer is None:
                            atlanan, yer = n + a + int(np.abs(eski_an - an(p, q, int(ic[0]))).argmin()) - y["yer"], ilk + int(ic[0])
                        kare += len(ic)
                continue
            while s < s1 - 0.5 * k["hiz"] / fps:
                q = next((x for x in adaylar if x[0]["hiz"] and an(p, x[0], -0.5) <= s < an(p, x[0], x[0]["kare"] - 0.5)), None)
                if q is None:  # bu an artık yok; klibin kalan ilk karesine atla
                    s = min((x[0]["bas"] for x in adaylar if x[0]["bas"] > s), default=s1)
                    continue
                son_an = min(s1, an(p, q[0], q[0]["kare"]))
                if yer is None:  # başından kesilen kareler; anahtarları görüntüsünün üstünde kalsın
                    atlanan = n + round((s - k["bas"]) / k["hiz"] * fps) - y["yer"]
                yer = q[1] + max(0, round((s - q[0]["bas"]) / q[0]["hiz"] * fps)) if yer is None else yer
                kare += round((son_an - s) / q[0]["hiz"] * fps)
                s = son_an
        if yer is None and kare:
            yer = toplam(p) + max(0, y["yer"] - son)
        if kare:
            kalan.append({**y, "yer": yer, "kare": kare})
            anahtar.kaydir(kalan[-1], -atlanan)
    silinen = len(p["yazilar"]) - len(kalan)
    p["yazilar"] = kalan
    # üst katmanın yalnız başı izlenir, süresi değişmez; başındaki görüntü atıldıysa klibinin eski yerinde kalır
    for u in p["ustler"]:
        q = {**p, "yazilar": [{"yer": u["yer"], "kare": 1, "anahtar": {}}], "ustler": []}
        esle(eski, q)
        k = next(((k, n) for k, n in reversed(eskiler) if n <= u["yer"]), None)
        u["yer"] = q["yazilar"][0]["yer"] if q["yazilar"] else min(k[1], max(0, toplam(p) - 1))
    return silinen


def kare_ornek(p, i):
    """i. karenin başladığı ses örneği."""
    return round(i * HIZ / p["fps"])


def sigdir(en, boy, W, H):
    """en×boy görüntünün W×H içine, oranı bozulmadan sığan çift sayılı boyu."""
    o = min(W / en, H / boy)
    return tuple(max(2, min(sinir, round(x * o / 2) * 2)) for x, sinir in ((en, W), (boy, H)))


def acilma(p, i):
    """Videonun başında siyahtan açılma ve sonunda kararma; i kesirli olabilir, 0 ile 1 arası."""
    g, ilk = np.ones_like(i, np.float64), p["klipler"][0]
    if ilk["gecis"] != "yok":
        g = np.minimum(g, (i + 1) / max(1, round(ilk["gecis_sure"] * p["fps"])))
    if p["karart"]:
        g = np.minimum(g, (toplam(p) - 1 - i) / min(p["fps"], max(1, toplam(p) / 2)))
    return np.clip(g, 0, 1)


class Cizer:
    """Projenin karelerini verilen boyda üretir. Açıldığı iş parçacığında kullanılır."""

    def __init__(self, en, boy):
        self.en, self.boy, self.acik, self.bozuk, self.yazici = en, boy, {}, {}, None
        self.akislar = {}  # ağır çekimde son ölçülen hareket: klip -> (iki karenin anı, hareket)
        self.hafif = {}  # önizlemede özgünün yerine okunan kopyalar: yol -> (kopyanın yolu, kaydı)

    def _ad(self, k):
        return k["no"], self.hafif.get(k["yol"], (k["yol"],))[0], k["don"] % 180, k["sigdirma"] == "doldur", k["ters"]

    def _okuyucu(self, p, k):
        """Aynı dosyanın iki klibi ayrı okuyucu ister: geçişte sarma beklenmez."""
        ad = self._ad(k)
        o = self.acik.pop(ad, None)
        if o is None:
            o = okuyucu_ac(*self.hafif.get(k["yol"], (k["yol"], p["medya"][k["yol"]])), *boyutu(p, k, self.en, self.boy), k["ters"], p["medya"], self.hafif)
            while len(self.acik) >= OKUYUCU_COK:
                self.acik.pop(next(iter(self.acik))).kapat()
        self.acik[ad] = o  # en son kullanılan sonda
        return o

    def kare(self, p, i):
        """BGRX (boy, en, 4); klip yoksa ya da dosyası açılamazsa siyah."""
        im = self._goruntu(p, i)
        U = [u for u in p["ustler"] if u["yer"] <= i < u["yer"] + u["kare"] and not u.get("gizli")] if p["klipler"] else []
        if U:
            im = im.copy()
            for u in U:
                self._ust(p, im, u, i - u["yer"])
        L = [y for y in p["yazilar"] if y["yer"] <= i < y["yer"] + y["kare"] and not y.get("gizli")]
        if L:
            if self.yazici is None:
                import videoyazi
                self.yazici = videoyazi.Yazici(self.en, self.boy)
            im = im.copy()  # okuyucu bu kareyi yeniden verebilir
            for y in sorted(L, key=lambda y: y["altyazi"]):  # altyazı en üstte
                self.yazici.isle(im, anahtar.coz(y, i - y["yer"]), i - y["yer"], p["fps"])
        return im

    def _goruntu(self, p, i):
        L = _gorunen(p, i)[-2:]
        if not L:
            return np.zeros((self.boy, self.en, 4), np.uint8)
        k, n = L[-1]
        im = self._klip(p, k, i - n)
        if len(L) == 2:
            im = videoefekt.gecis(self._klip(p, L[0][0], i - L[0][1]), im, k["gecis"], (i - n + 1) / (ortusme(p, L[0][0], k) + 1))
        return videoefekt.karart(im, acilma(p, i))

    def _ust(self, p, alt, k, a):
        """Üst katmanın a. karesini alt'a işler; resmin saydam yeri saydam kalır."""
        d, fps = anahtar.coz(k, a), p["fps"]
        guc = d["opak"] * min(1, (a + 1) / max(1, k["belir"] * fps), (k["kare"] - a) / max(1, k["kaybol"] * fps))
        if k["yol"] == AYAR:
            y = videoefekt.efekt(videoefekt.renklendir(alt, d), d, a)
            if k["maske"] and (m := self._maske(d, alt)) is not None:
                y = videomaske.karis(alt, y, m)
            cv2.addWeighted(alt, 1 - guc, y, guc, 0, dst=alt)
            return
        im = self._klip_karesi(p, k, kare_ani(p, k, a))
        if im is None:
            return
        im, a_ = videoefekt.don(im, k["don"], k["ayna"]), None
        if k["perde"]:
            a_, im = videoefekt.perde(im, k["perde_renk"], k["perde_guc"], k["perde_yumusak"])
        resim = p["medya"][k["yol"]].get("resim") or p["medya"][k["yol"]].get("sira")  # ikisi de saydam olabilir

        def saydamla(x):
            x = x.copy() if x is im else x  # okuyucunun karesi değişmesin
            if resim:
                x[..., :3] = cv2.min(x[..., :3], cv2.cvtColor(x[..., 3], cv2.COLOR_GRAY2BGR))  # renk ayarı saydam yeri aydınlatmasın
            else:
                x[..., 3] = 255
            return x if a_ is None else videomaske.carp(x, a_)
        m = self._maske(d, im) if k["maske"] else None
        x = saydamla(videoefekt.renklendir(im, d))
        y = videoefekt.efekt(x, d, a)
        if y is not x:
            y[..., :3] = cv2.min(y[..., :3], cv2.cvtColor(y[..., 3], cv2.COLOR_GRAY2BGR))
        if m is not None:
            y = videomaske.karis(saydamla(im), y, m) if k["maske_is"] == "uygula" else videomaske.carp(y, m)
        im = y
        x = videoefekt.katman(im, self.en, self.boy, k["sigdirma"], k["kay"], *(d[ad] for ad in YER[:-1]), guc)
        if x:
            videoefekt.karis(alt, *x, k["mod"])

    def _klip(self, p, k, a):
        """Klibin a. karesi, ayarları uygulanmış ve çerçeveye oturmuş."""
        im = None if k.get("gizli") else self._klip_karesi(p, k, kare_ani(p, k, a))
        if im is None:
            return np.zeros((self.boy, self.en, 4), np.uint8)
        d = anahtar.coz(k, a)
        ham = videoefekt.don(im, k["don"], k["ayna"])
        im = videoefekt.efekt(videoefekt.renklendir(ham, d), d, a)
        m = self._maske(d, ham) if k["maske"] else None
        if m is not None and k["maske_is"] == "uygula":
            im, m = videomaske.karis(ham, im, m), None
        if m is not None:  # maskenin dışı siyah kalır
            y = np.zeros((self.boy, self.en, 4), np.uint8)
            x = videoefekt.katman(videomaske.carp(videoefekt.opaklas(im), m), self.en, self.boy, k["sigdirma"], k["kay"], *(d[ad] for ad in YER))
            if x:
                videoefekt.karis(y, *x)
            im = y
        elif (d["x"], d["y"], d["boyut"], d["aci"] % 360, d["opak"]) == (0.5, 0.5, 1, 0, 1):
            im = videoefekt.yerlestir(im, self.en, self.boy, k["sigdirma"], k["kay"])
        else:
            im = videoefekt.donustur(im, self.en, self.boy, k["sigdirma"], k["kay"], *(d[ad] for ad in YER))
        return videoefekt.suzul(im, k["hareket"], a / max(1, k["kare"] - 1))

    def _maske(self, d, im):
        try:
            return videomaske.resim(d, im)
        except OSError as e:  # kişi modeli eksik
            self.bozuk["maske"] = str(e)
            return None

    def _klip_karesi(self, p, k, t):
        im, renk = self._ham_kare(p, k, t), p["medya"][k["yol"]].get("renk")
        return videoefekt.renklendir(im, {**KLIP, **renk}) if renk and im is not None else im

    def _ham_kare(self, p, k, t):
        if k["yol"] in self.bozuk:
            return None
        b = p["medya"][k["yol"]]

        def sabitle(im, t):
            return videosabit.duzelt(im, k["yol"], t, *gorunen_yer(p, k), b["sure"], k["sabit"]) if k["sabit"] and im is not None and not duran(b) else im
        try:
            o = self._okuyucu(p, k)
            x = o.cift(t) if k["akis"] and not duran(b) and hasattr(o, "cift") else None
            if x:
                (t0, a), (t1, z) = x
                pay = (t - t0) / max(1e-6, t1 - t0)
                if 0.03 < pay < 0.97:
                    a, z, ad = sabitle(a, t0), sabitle(z, t1), (t0, t1, a.shape, k["sabit"], k["yol"])
                    if self.akislar.get(k["no"], (None,))[0] != ad:
                        self.akislar[k["no"]] = ad, videoakis.hareket(a, z)
                    return videoakis.ara(a, z, self.akislar[k["no"]][1], pay)
                t = t0 if pay < 0.5 else t1
                return sabitle(a if pay < 0.5 else z, t)
            return sabitle(o.kare(t), t)
        except OSError as e:
            self.bozuk[k["yol"]] = str(e)
            return None

    def hazirla(self, p, i):
        """i. karenin klibini önceden açar."""
        x = bul(p, i)
        if x and not self.hazir_mi(x[0]):
            self._klip_karesi(p, x[0], kare_ani(p, x[0], 0))

    def hazir_mi(self, k):
        return self._ad(k) in self.acik or k["yol"] in self.bozuk

    def kapat(self):
        for o in self.acik.values():
            o.kapat()
        self.acik.clear()


# ---------- ses ----------

class SesDeposu:
    """Videoların çözülmüş sesi: geçici klasörde ham dosya, bellekte yalnız okunan yeri durur."""

    def __init__(self):
        self.klasor, self.sesler, self.kilit, self.dur, self.eskiler = None, {}, threading.Lock(), False, []
        self.medya = {}  # grupların sesi karıştırılırken bakılan kayıtlar; projede olanlar buraya eklenir

    def ac(self):
        """Geçici klasör; ilk istenişte açılır."""
        if self.klasor is None:
            self.klasor = Path(tempfile.mkdtemp(prefix="tayf-ses-"))
        return self.klasor

    def coz(self, yol):
        """Sesi çözüp saklar; (n, 2) int16. Uzun sürer, arka planda çağrılır."""
        yol = str(yol)
        if self.medya.get(yol, {}).get("dizi"):
            return self._grubu_coz(yol)
        with self.kilit:
            if yol in self.sesler:
                return self.sesler[yol]
            dosya = self.ac() / f"{len(self.sesler)}.pcm"
            if not (Path(yol).suffix.lower() in SESLER and self._ses_dosyasi(yol, dosya)):
                import videomf
                with open(dosya, "wb") as f:
                    if not videomf.ses_coz(yol, f, lambda: self.dur):
                        raise OSError("Durduruldu.")
            bos_ = dosya.stat().st_size < 4
            self.sesler[yol] = np.zeros((0, 2), np.int16) if bos_ else np.memmap(dosya, np.int16, "r").reshape(-1, 2)
            return self.sesler[yol]

    def hepsini_coz(self, p, dur=lambda: False):
        """Projenin bütün seslerini, hızlanmış ve işlenmiş hâlleriyle hazırlar; dur() doğru olunca bırakır ve False döner."""
        L = [k for k in p["klipler"] + p["ustler"] + p["sesler"] if p["medya"][k["yol"]]["ses"]]
        for y in ses_yollari(p):
            if dur():
                return False
            self.coz(y)
            for hiz in {k.get("hiz", 1) for k in L if k["yol"] == y} - {0, 1}:
                self.hizli(y, hiz)
        for ad in {islenmis_ses(k) for k in L} - {None}:
            self.efektli(*ad)
        return True

    def _grubu_coz(self, yol):
        """Grubun sesi, içindekilerin karışımıdır."""
        if yol in self.sesler:
            return self.sesler[yol]
        p = {**self.medya[yol]["dizi"], "medya": self.medya}
        if not self.hepsini_coz(p, lambda: self.dur):
            raise OSError("Durduruldu.")
        with self.kilit:
            if yol not in self.sesler:
                tutamac, dosya = tempfile.mkstemp(".pcm", dir=self.ac())
                son = kare_ornek(p, toplam(p))
                with os.fdopen(tutamac, "wb") as f:
                    for i in range(0, son, 10 * HIZ):
                        if self.dur:
                            raise OSError("Durduruldu.")
                        f.write((np.clip(karistir(p, self.sesler, i, min(son - i, 10 * HIZ)), -1, 1).T * 32767).astype("<i2").tobytes())
                self.sesler[yol] = np.memmap(dosya, np.int16, "r").reshape(-1, 2) if son else np.zeros((0, 2), np.int16)
            return self.sesler[yol]

    @staticmethod
    def _ses_dosyasi(yol, dosya):
        """Korkut'un okuduğu biçimler onun yolundan geçer; olmazsa False, Windows dener."""
        try:
            x = ses.oku(yol)
        except (ValueError, OSError, RuntimeError):
            return False
        (np.clip(x, -1, 1).T * 32767).astype("<i2").tofile(dosya)
        return True

    def bilgi(self, yol):
        """Ses dosyasının medya kaydı; süresi çözülünce belli olur."""
        try:
            n = len(self.coz(yol))
        except (ImportError, AttributeError) as e:  # Windows dışında yedek çözücü yok
            raise OSError("Bu ses dosyası açılamıyor.") from e
        if not n:
            raise OSError("Dosyada ses yok.")
        return {"en": 0, "boy": 0, "fps": 30, "sure": n / HIZ, "ses": True, "donus": 0, "muzik": True}

    def hizli(self, yol, hiz):
        """Sesin perdesi bozulmadan hızlanmış ya da yavaşlamış hâli; (yol, hız) adıyla saklanır."""
        import klip
        x, ad = self.coz(yol), (str(yol), hiz)
        with self.kilit:
            if ad not in self.sesler and len(x) <= EN_UZUN_HIZLI:
                y = klip.cevir(np.asarray(x, np.float32).T / 32768, False, hiz, 0, True)
                dosya = self.klasor / f"{len(self.sesler)}.pcm"
                (np.clip(y, -1, 1).T * 32767).astype("<i2").tofile(dosya)
                self.sesler[ad] = np.memmap(dosya, np.int16, "r").reshape(-1, 2) if len(x) else x

    def efektli(self, yol, hiz, fx):
        """Sesin ses ayarları uygulanmış hâli; (yol, hız, ayarlar) adıyla saklanır. fx: videoses.anahtar'ın verdiği."""
        ad, x = (str(yol), hiz, fx), self.coz(yol)
        if hiz != 1:
            self.hizli(yol, hiz)
            x = self.sesler.get((str(yol), hiz))
        with self.kilit:
            if x is not None and len(x) and ad not in self.sesler:
                tutamac, dosya = tempfile.mkstemp(".pcm", dir=self.klasor)
                os.close(tutamac)
                if videoses.isle(x, dict(fx), dosya, lambda: self.dur):
                    self.sesler[ad] = np.memmap(dosya, np.int16, "r").reshape(-1, 2)

    def birak(self, kullanilan):
        """Artık kullanılmayan ses ayarlarının ve değişen grupların dosyalarını siler: her deneme diskte yer tutar. Silinenlerin adlarını döndürür."""
        atilan = set()

        def atilir(a):
            if isinstance(a, tuple) and len(a) == 3:
                return a not in kullanilan
            yol = a if isinstance(a, str) else a[0]
            return yol.startswith("dizi:") and yol not in kullanilan
        if self.kilit.acquire(blocking=False):  # bir ses hazırlanıyorsa sonraki değişiklikte
            try:
                for ad in [a for a in self.sesler if atilir(a) and hasattr(self.sesler[a], "filename")]:
                    atilan.add(ad)
                    self.eskiler.append(self.sesler.pop(ad).filename)
                for d in list(self.eskiler):
                    try:
                        os.remove(d)
                        self.eskiler.remove(d)
                    except OSError:
                        pass  # tam bu anda çalınıyor
            finally:
                self.kilit.release()
        return atilan

    def kapat(self):
        self.dur = True
        with self.kilit:
            self.sesler.clear()
            self.eskiler.clear()
            if self.klasor:
                shutil.rmtree(self.klasor, ignore_errors=True)
                self.klasor = None
            self.dur = False


def islenmis_ses(k):
    """Klibin ya da müziğin sesinin ses ayarları uygulanmış hâlinin SesDeposu'ndaki adı; ayarı yoksa None."""
    fx = videoses.anahtar(k["ses_fx"])
    return (k["yol"], 1.0 if "hiz" in k["anahtar"] else k.get("hiz", 1.0), fx) if fx and k.get("hiz", 1) else None


def ses_uclari(p, k, i, kare):
    """i. karede başlayan klibin sesinin başladığı ve bittiği kare: ses görüntüden önce başlayabilir, sonra sürebilir; videosunda ses olan yeri aşmaz."""
    if not (k["ses_once"] or k["ses_sonra"]) or not k["hiz"]:
        return i, i + kare
    fps, boy = p["fps"], mesafe(k, k["kare"])
    once, sonra = k["bas"] * fps, p["medya"][k["yol"]]["sure"] * fps - k["bas"] * fps - boy
    if k["ters"]:
        once, sonra = sonra, once
    a = max(0, i - k["ses_once"] * fps, i + _karesi(k, -max(0, once)))
    b = min(toplam(p), i + kare + k["ses_sonra"] * fps, i + _karesi(k, boy + max(0, sonra)))
    return (a, b) if b > a else (i, i)


def karistir(p, sesler, bas, n):
    """Zaman çizgisinin bas örneğinden başlayan n örneği; (2, n) float32. Sesi daha çözülmemiş klip sessizdir."""
    if not p["duzey"]:
        return _karistir(p, sesler, bas, n)
    y = videoses.YAN  # sınırlayıcı iki yana bakar; parça parça istenince de sonuç aynıdır
    return videoses.sinirla(_karistir(p, sesler, bas - y, n + 2 * y) * np.float32(10 ** (p["duzey"] / 20)))


def _karistir(p, sesler, bas, n):
    x = np.zeros((2, n), np.float32)
    L, son_kare = baslangiclar(p), toplam(p)
    for j, k, i, kare in [*((j, k, i, k["kare"]) for j, (k, i) in enumerate(L)), *((None, u, u["yer"], min(u["kare"], son_kare - u["yer"])) for u in p["ustler"])]:
        i0, i1 = ses_uclari(p, k, i, kare)
        a, b = kare_ornek(p, i0), kare_ornek(p, i1)
        if a >= bas + n:
            continue
        s = sesler.get(k["yol"])
        if b <= bas or s is None or not sesli(k) or not k["hiz"]:
            continue
        ilk, son = max(a, bas), min(b, bas + n)
        h, z = k["hiz"], a - kare_ornek(p, i)  # z: sesin görüntüye göre başladığı örnek
        fx = sesler.get(islenmis_ses(k))  # daha hazır değilse ayarsız hâli duyulur
        if fx is not None and (h == 1 or "hiz" in k["anahtar"]):
            s = fx
        hazir = None if "hiz" in k["anahtar"] else fx if fx is not None else s if h == 1 else sesler.get((k["yol"], h))
        if hazir is not None:
            kaynak = max(0, round(k["bas"] / h * HIZ) + (kare_ornek(p, i + k["kare"]) - son if k["ters"] else ilk - a + z))
            parca = np.asarray(hazir[kaynak:kaynak + son - ilk], np.float32).T
            if k["ters"]:
                parca = np.pad(parca, ((0, 0), (0, son - ilk - parca.shape[1])))[:, ::-1]
        else:  # hızı zamanla değişiyor ya da hızlı hâli daha hazır değil: perdesi de değişir
            t = np.maximum(0, an(p, k, (np.arange(ilk - a + z, son - a + z) + k["ters"]) * p["fps"] / HIZ) * HIZ)
            y0 = int(t.min())
            y = np.asarray(s[y0:int(t.max()) + 2], np.float32).T
            parca = np.stack([np.interp(t - y0, np.arange(y.shape[1]), c, right=0) for c in y]) if y.shape[1] else np.zeros((2, 0), np.float32)
        t = np.arange(ilk - a, ilk - a + parca.shape[1])
        x[:, ilk - bas:ilk - bas + len(t)] += parca * np.float32(ses_gucu(p, k, t + z) / 32768 * _zarf(p, L, k, j, t, b - a))
    _muzik(p, L, sesler, x, bas, n)
    if p["klipler"] and (p["karart"] or p["klipler"][0]["gecis"] != "yok"):
        x *= acilma(p, (bas + np.arange(n)) * p["fps"] / HIZ).astype(np.float32)
    return x


def _muzik(p, L, sesler, x, bas, n):
    """Müzikleri ve ayrı sesleri x'e ekler. Videonun sonunda kesilen ses de istenen sürede kısılarak biter."""
    son_kare, kisma = toplam(p), None
    for m in p["sesler"]:
        a, b, s = kare_ornek(p, m["yer"]), kare_ornek(p, min(m["yer"] + m["kare"], son_kare)), sesler.get(m["yol"])
        ilk, son = max(a, bas), min(b, bas + n)
        if ilk >= son or s is None or not sesli(m):
            continue
        fx = sesler.get(islenmis_ses(m))
        s = s if fx is None else fx
        kaynak = round(m["bas"] * HIZ) + ilk - a
        parca = np.asarray(s[kaynak:kaynak + son - ilk], np.float32).T
        t = np.arange(ilk - a, ilk - a + parca.shape[1])
        guc = np.float32(ses_gucu(p, m, t) / 32768)
        if m["ses_gir"]:
            guc = guc * np.clip(t / (m["ses_gir"] * HIZ), 0, 1)
        if m["ses_cik"]:
            guc = guc * np.clip((b - a - t) / (m["ses_cik"] * HIZ), 0, 1)
        if m["kis"] and not m.get("soz"):
            kisma = _kisma(p, L, sesler, bas, n) if kisma is None else kisma
            guc = guc * kisma[ilk - bas:ilk - bas + len(t)]
        x[:, ilk - bas:ilk - bas + parca.shape[1]] += (parca * guc).astype(np.float32)


KISMA_ADIM, KISMA_YAN, KISMA_ESIK, KISMA_GUC = HIZ // 50, 25, 0.02, 0.22  # örnek; iki yana bakılan adım (yarım saniye); konuşma sayılan güç; kısılınca kalan ses


def _kisma(p, L, sesler, bas, n):
    """Kliplerde ya da seslendirmede ses varken müziğin gücü. Yalnız zamana bağlıdır: önizleme ve MP4 parçaları başka boyda istese de aynı eğri çıkar."""
    i0 = bas // KISMA_ADIM - KISMA_YAN
    i = np.arange(i0, (bas + n) // KISMA_ADIM + KISMA_YAN + 3)
    var = np.zeros(len(i), np.float32)
    for k, ilk in [*L, *((u, u["yer"]) for u in p["ustler"])]:
        s = sesler.get(k["yol"])
        if s is None or not sesli(k) or not k["hiz"]:
            continue
        i0, i1 = ses_uclari(p, k, ilk, k["kare"])
        a, b, z = kare_ornek(p, i0), kare_ornek(p, i1), kare_ornek(p, ilk)
        t = i * KISMA_ADIM
        for j in np.flatnonzero((t >= a) & (t < b)):
            y = max(0, round(an(p, k, (t[j] - z) * p["fps"] / HIZ) * HIZ) - (KISMA_ADIM if k["ters"] else 0))
            parca = np.asarray(s[y:y + KISMA_ADIM:8], np.float32)
            if len(parca) and np.sqrt((parca ** 2).mean()) * ses_gucu(p, k, t[j] - z) / 32768 > KISMA_ESIK:
                var[j] = 1
    for m in p["sesler"]:
        s = sesler.get(m["yol"])
        if s is None or not m.get("soz") or not sesli(m):
            continue
        t = i * KISMA_ADIM - kare_ornek(p, m["yer"])
        for j in np.flatnonzero((t >= 0) & (t < kare_ornek(p, m["kare"]))):
            y = round(m["bas"] * HIZ) + t[j]
            parca = np.asarray(s[y:y + KISMA_ADIM:8], np.float32)
            if len(parca) and np.sqrt((parca ** 2).mean()) * ses_gucu(p, m, t[j]) / 32768 > KISMA_ESIK:
                var[j] = 1
    pencere = np.hanning(2 * KISMA_YAN + 1)
    g = np.convolve(var, pencere / pencere.sum(), "valid")
    g = 1 - (1 - KISMA_GUC) * np.clip(g * 2.5, 0, 1)
    return np.interp(np.arange(bas, bas + n), (i[KISMA_YAN:-KISMA_YAN]) * KISMA_ADIM, g).astype(np.float32)


def _zarf(p, L, k, j, t, n):
    """Klibin sesinin t örneklerindeki gücü: geçişte çapraz, başında ve sonunda istenen kadar yumuşak."""
    g = 1.0
    gir, cik = k["ses_gir"] * HIZ, k["ses_cik"] * HIZ
    if gir:
        g = g * np.clip(t / gir, 0, 1)
    if cik:
        g = g * np.clip((n - t) / cik, 0, 1)
    if j is None:  # üst katman
        return np.float32(g)
    if j and (o := ortusme(p, L[j - 1][0], k)):
        g = g * np.sin(np.clip(t / kare_ornek(p, o), 0, 1) * np.pi / 2)
    if j + 1 < len(L) and (o := ortusme(p, k, L[j + 1][0])):
        g = g * np.sin(np.clip((n - t) / kare_ornek(p, o), 0, 1) * np.pi / 2)
    return np.float32(g)


class Calinan:
    """motor.Calar'ın istediği yüz: zaman çizgisinin sesini BLOK BLOK verir. tik, ses örneği sayısıdır."""

    def __init__(self):
        self.p, self.sesler, self.caliyor, self.tik, self.no = bos(), {}, False, 0, 0
        self.yuk, self.gecikme, self.mesgul, self.istek, self.sessiz = 0.0, 0, False, self, False
        self.geldi, self.kilit = threading.Event(), threading.Lock()

    def canli(self):
        return self.caliyor

    def git(self, tik, caliyor):
        with self.kilit:
            self.tik, self.caliyor, self.no = tik, caliyor, self.no + 1
        self.geldi.set()

    def uret(self):
        with self.kilit:
            t, self.tik = self.tik, self.tik + BLOK
        return np.zeros((2, BLOK), np.float32) if self.sessiz else karistir(self.p, self.sesler, t, BLOK)


# ---------- MP4 ----------

def cikti_boyu(p, kisa=None):
    """Dışa aktarılan videonun boyu; kisa verilirse kısa kenarı ona iner, büyütülmez."""
    o = min(1, kisa / min(p["en"], p["boy"])) if kisa else 1
    return tuple(max(64, round(x * o / 2) * 2) for x in (p["en"], p["boy"]))


def bit_hizi(en, boy, fps):
    """1080p 30 kare için yaklaşık 10 Mbit/sn."""
    return int(min(60e6, max(1.5e6, en * boy * fps * 0.16)))


class _CvYazici:
    """Geliştirme ortamı için sessiz yazıcı."""

    def __init__(self, yol, en, boy, fps, sesli, bit, hevc=False, sik=False):
        self.v = cv2.VideoWriter(str(yol), cv2.VideoWriter_fourcc(*"mp4v"), fps, (en, boy))

    def kare(self, im):
        self.v.write(cv2.cvtColor(im, cv2.COLOR_BGRA2BGR))

    def ses_ver(self, x):
        pass

    def bitir(self):
        self.v.release()

    kapat = bitir


class _SesYazici:
    """Sesi parça parça dosyaya yazar; uzun video belleğe sığmak zorunda kalmaz. bicim: ses.KAYIT'taki ad."""

    def __init__(self, yol, bicim):
        uz, kalite = ses.KAYIT[bicim]
        if uz == ".wav":
            self.f = wave.open(str(yol), "wb")
            self.f.setnchannels(2)
            self.f.setsampwidth(2)
            self.f.setframerate(HIZ)
            self.ver = lambda x: self.f.writeframes((x.T * 32767).astype("<i2").tobytes())
        else:
            self.f = ses._ses_dosyasi()(str(yol), "w", HIZ, 2, **({"quality": kalite} if kalite else {"bit_depth": 24} if uz == ".flac" else {}))
            self.ver = lambda x: self.f.write(x.astype(np.float32))

    def kapat(self):
        if self.f:
            self.f.close()
            self.f = None


class _Vazgecildi(Exception):
    pass


def _gif_yaz(yol, c, p, a, b, fps, ilerle):
    """a ile b arasını hareketli GIF yapar. Bütün kareler aynı 256 rengi kullanır; renkler videodan alınan örneklerden seçilir."""
    fps = min(fps, p["fps"])
    n = max(1, round((b - a) / p["fps"] * fps))
    if n > GIF_EN_COK:
        raise OSError(f"GIF en çok {GIF_EN_COK / fps:.0f} saniye olabilir. Zaman çizgisinde kısa bir aralık işaretle ya da MP4 seç.")

    def al(j):
        im = c.kare(p, min(b - 1, a + round(j * p["fps"] / fps)))
        _bozuk_mu(c)
        return cv2.cvtColor(im, cv2.COLOR_BGRA2RGB)
    ornek = [cv2.resize(al(j), (160, 160), interpolation=cv2.INTER_AREA) for j in sorted({round(x) for x in np.linspace(0, n - 1, 12)})]
    palet = Image.fromarray(np.vstack(ornek)).quantize(256, Image.Quantize.MEDIANCUT)

    def kareler():
        for j in range(n):
            if not ilerle(j, n):
                raise _Vazgecildi
            yield Image.fromarray(al(j)).quantize(palette=palet, dither=Image.Dither.FLOYDSTEINBERG)
    L = kareler()
    anlar = [round(j * 100 / fps) * 10 for j in range(n + 1)]  # GIF süreyi yüzde bir saniyeyle sayar; yuvarlama birikmesin
    next(L).save(yol, "GIF", save_all=True, append_images=L, duration=[y - x for x, y in zip(anlar, anlar[1:])] if n > 1 else anlar[1], loop=0, optimize=False)


def _bozuk_mu(c):
    if c.bozuk:
        ad, hata = next(iter(c.bozuk.items()))
        raise OSError(hata if ad.startswith("dizi:") else f"{Path(ad).name}: {hata}")  # grubun hatasında dosyanın adı zaten yazar


ONDE = 3  # dışa aktarırken önden hazırlanan kare


def yaz(yol, p, sesler, kisa=None, ilerle=lambda i, n: True, tur="mp4", ara=None, fps=15, bicim=None):
    """Projeyi ya da ara'daki (ilk kare, son karesinden sonrası) bölümünü tur'daki dosya olarak yazar. fps: GIF'in kare hızı; bicim: yalnız sesin biçimi.
    Vazgeçilirse False ve dosya kalmaz. Hedefin yanında geçici dosyaya yazılır, bitince yerine geçer."""
    if sys.platform == "win32":
        from videomf import Yazici
    else:
        Yazici = _CvYazici
    en, boy = cikti_boyu(p, kisa)
    (a, b), yol = ara or (0, toplam(p)), Path(yol)
    gecici = yol.with_name(f".{yol.stem}.yaziliyor{yol.suffix}")
    sesli = any(len(sesler.get(k["yol"], ())) for k in p["klipler"] + p["ustler"] + p["sesler"])
    c = Cizer(en, boy)
    y = None

    def ses_al(i, j):
        return np.clip(karistir(p, sesler, i, j - i), -1, 1)
    try:
        if tur == "gif":
            _gif_yaz(gecici, c, p, a, b, fps, ilerle)
        elif tur == "png":
            import videodizi
            return videodizi.yaz(yol, c, p, a, b, ilerle)
        elif tur == "ses":
            if not sesli:
                raise OSError("Bu videoda ses yok.")
            y, i, son = _SesYazici(gecici, bicim or next(iter(SES_BICIMLERI))), kare_ornek(p, a), kare_ornek(p, b)
            for j in range(i, son, HIZ):
                if not ilerle(j - i, son - i):
                    return False
                y.ver(ses_al(j, min(son, j + HIZ)))
            y.kapat()
        else:
            bit = bit_hizi(en, boy, p["fps"])
            try:
                y = Yazici(gecici, en, boy, p["fps"], sesli, round(bit * HEVC_ORANI) if tur == "hevc" else bit, hevc=tur == "hevc")
            except OSError as e:
                raise OSError("Bu bilgisayarda HEVC yazılamıyor. MP4, H.264 seçersen her yerde açılır.") if tur == "hevc" else e

            def hazirla(i):
                x = (ses_al(kare_ornek(p, i), kare_ornek(p, i + 1)).T * 32767).astype("<i2") if sesli else None
                im = c.kare(p, i)
                _bozuk_mu(c)
                return x, im
            onde = ThreadPoolExecutor(1, "video-kare")  # bir kare kodlanırken sonrakiler hazırlanır
            try:
                sira = deque(onde.submit(hazirla, i) for i in range(a, min(b, a + ONDE)))
                for i in range(a, b):
                    if not ilerle(i - a, b - a):
                        return False
                    x, im = sira.popleft().result()
                    if i + ONDE < b:
                        sira.append(onde.submit(hazirla, i + ONDE))
                    if sesli:
                        y.ses_ver(x)
                    y.kare(im)
            finally:
                for x in sira:
                    x.cancel()
                onde.submit(c.kapat).result()  # okuyucular açıldıkları iş parçacığında kapanır
                onde.shutdown()
            y.bitir()
        try:
            os.replace(gecici, yol)
        except PermissionError as e:
            raise OSError(f"{yol.name} başka bir programda ya da Tayf'ta açık. Kapat ya da başka bir ad seç.") from e
        return True
    except _Vazgecildi:
        return False
    finally:
        c.kapat()
        if y:
            y.kapat()
        gecici.unlink(missing_ok=True)


# ---------- proje dosyası ----------

def proje_yaz(yol, p):
    """Videolar dosyaya girmez, yerleri yazılır; proje klasörüyle birlikte taşınırsa yanından bulunur."""
    yol, d = Path(yol), json.loads(json.dumps(p))
    d["tayf"] = "video"
    gecici = yol.with_name(yol.name + ".tmp")
    try:
        gecici.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(gecici, yol)
    finally:
        gecici.unlink(missing_ok=True)


def _secim(x, L, yedek):
    return x if x in L else yedek


def _renk_oku(x):
    """Renk ayarları sınırlarına çekilir."""
    for a in videoefekt.RENKLER:
        x[a] = min(100, max(-100, x[a]))
    x["egri"] = {a: [[min(1.0, max(0.0, float(v))) for v in n[:2]] for n in sorted(L)] for a, L in x["egri"].items() if a in videoefekt.KANALLAR and len(L) > 1 and len({n[0] for n in L}) == len(L)}
    x["denge"] = {a: [min(cok, max(az, float(v))) for v, az, cok in zip(L, (0, 0, -100), (360, 100, 100))] for a, L in x["denge"].items() if a in videoefekt.BOLGELER and len(L) == 3}
    x["bant"] = {a: [min(100.0, max(-100.0, float(v))) for v in L] for a, L in x["bant"].items() if a in videoefekt.BANTLAR and len(L) == 3}
    x["lut"] = "" if set(x["lut"]) & set("/\\:") or not x["lut"].endswith(".cube") else x["lut"]
    x["lut_guc"] = min(100, max(0, x["lut_guc"]))
    return x


def _klip_oku(p, k, yol):
    x = {"no": yeni_no(p), "yol": yol, "bas": max(0.0, float(k["bas"])), "kare": max(1, int(k["kare"])), **{a: type(v)(k.get(a, v)) for a, v in KLIP.items()}}
    for a, az, cok in (("ses", 0, 2), ("hiz", 0, 8), ("ses_gir", 0, 60), ("ses_cik", 0, 60), ("ses_once", -5, 5), ("ses_sonra", -5, 5), ("gecis_sure", 0.05, 10), ("sabit", 0, 100), ("kay", -100, 100)):
        x[a] = type(KLIP[a])(min(cok, max(az, x[a])))
    _renk_oku(x)
    x["ses_fx"] = videoses.dosyadan(x["ses_fx"])
    x["maske_nokta"] = [[min(0.5, max(-0.5, float(v))) for v in n[:2]] for n in x["maske_nokta"]][:2000]
    x["maske"] = "" if x["maske"] == "kalem" and len(x["maske_nokta"]) < 3 else _secim(x["maske"], videomaske.SEKILLER, "")
    x["maske_is"] = _secim(x["maske_is"], videomaske.ISLER, "goster")
    x["hiz"] = x["hiz"] and max(0.1, x["hiz"])
    x["don"] = x["don"] // 90 % 4 * 90
    for a, L in (("gecis", videoefekt.GECISLER), ("sigdirma", videoefekt.SIGDIRMALAR), ("hareket", videoefekt.HAREKETLER)):
        x[a] = _secim(x[a], L, KLIP[a])
    for a, (az, cok) in KLIP_ANAHTAR.items():
        x[a] = type(KLIP[a])(min(cok, max(az, x[a])))
    x["anahtar"] = anahtar.dosyadan(x["anahtar"], {**KLIP_ANAHTAR, **SES_ANAHTAR, **HIZ_ANAHTAR})
    return {**x, **hal_oku(k)}


def _yazi_oku(p, y):
    from videoyazi import BICIM, HAREKETLER, HIZALAR, SEKILLER, ZEMINLER
    x = {"no": yeni_no(p), "altyazi": bool(y["altyazi"]), "yazi": str(y["yazi"])[:2000], "yer": max(0, int(y["yer"])), "kare": max(1, int(y["kare"]))}
    x.update({a: type(v)(y.get(a, v)) for a, v in BICIM.items()})
    x.update({a: min(cok, max(az, x[a])) for a, (az, cok) in YAZI_ANAHTAR.items()}, aralik=min(200, max(-50, x["aralik"])))
    x["sekil"], x["hiza"] = _secim(x["sekil"], SEKILLER, ""), _secim(x["hiza"], HIZALAR, "orta")
    if not x["sekil"]:
        x["boy"] = min(1.0, max(0.01, x["boy"]))
    x["cikis"] = x["cikis"] if x["cikis"] in HAREKETLER else "ayni"
    x["zemin"] = x["zemin"] if x["zemin"] in ZEMINLER else "yok"
    x["hareket"] = x["hareket"] if x["hareket"] in HAREKETLER else "yok"
    x["anahtar"] = {} if x["altyazi"] else anahtar.dosyadan(y.get("anahtar", {}), YAZI_ANAHTAR)
    return {**x, **hal_oku(y)}


def _icerik_oku(d, medya, yeni):
    """Projenin ya da grubun kendisi, medya listesi dışında; bozuk değerler sınırına çekilir. yeni(ad): dosyanın şimdiki yolu."""
    p = {**bos(), "medya": medya}
    p.update(oran=_secim(d.get("oran"), ORANLAR, "ilk"), karart=bool(d.get("karart")), duzey=min(40.0, max(-40.0, float(d.get("duzey", 0)))), en=min(8192, max(2, int(d["en"]))), boy=min(8192, max(2, int(d["boy"]))), fps=min(240.0, max(1.0, float(d["fps"]))))
    p["karisim"] = {a: min(2.0, max(0.0, float(d.get("karisim", {}).get(a, 1)))) for a in KARISIM}
    for k in d["klipler"]:
        p["klipler"].append(_klip_oku(p, k, yeni(k["yol"])))
    for k in d.get("ustler", []):
        x = {**_klip_oku(p, k, yeni(k["yol"])), "gecis": "yok", "yer": max(0, int(k["yer"])), "mod": _secim(k.get("mod"), videoefekt.KARISIMLAR, "normal")}
        p["ustler"].append({**x, **{a: min(30.0, max(0.0, float(k.get(a, 0)))) for a in ("belir", "kaybol")}, "perde": bool(k.get("perde")), "perde_renk": str(k["perde_renk"]) if re.fullmatch("#[0-9a-f]{6}", str(k.get("perde_renk"))) else UST["perde_renk"],
                            **{a: min(100, max(0, int(k.get(a, UST[a])))) for a in ("perde_guc", "perde_yumusak")}})
    for y in d.get("yazilar", []):
        p["yazilar"].append(_yazi_oku(p, y))
    for s in d.get("sesler", []):
        p["sesler"].append({"no": yeni_no(p), "yol": yeni(s["yol"]), "yer": max(0, int(s["yer"])), "bas": max(0.0, float(s["bas"])), "ses": min(2.0, max(0.0, float(s["ses"]))),
                            **{a: min(60.0, max(0.0, float(s[a]))) for a in ("ses_gir", "ses_cik")}, "kis": bool(s["kis"]), "ses_fx": videoses.dosyadan(s.get("ses_fx", {})), "kare": max(1, int(s["kare"])), "anahtar": anahtar.dosyadan(s.get("anahtar", {}), SES_ANAHTAR), **hal_oku(s),
                            **({"soz": True} if s.get("soz", str(s["yol"]).replace("\\", "/").split("/")[-1].startswith("Seslendirme")) else {})})  # eski projede seslendirme adından tanınır
    p["isaretler"] = [{"kare": n, "ad": ad} for n, ad in sorted({max(0, int(x["kare"])): str(x["ad"])[:100] for x in d.get("isaretler", [])}.items())]
    p["kameralar"] = [{"no": int(t["no"]), "L": [{"yol": yeni(x["yol"]), "kay": float(x["kay"]), "ince": min(30, max(-30, int(x["ince"])))} for x in t["L"]]} for t in d.get("kameralar", [])]
    if d.get("aralik"):
        a, b = d["aralik"]
        a, b = max(0, int(a)), b and int(b)
        p["aralik"] = [a, b] if b is None or b > a else None
    return p


def proje_coz(d, konum):
    """Dosyadan gelen sözlüğün projesi. konum(ad): medyanın şimdiki yolu. Bozuksa ValueError."""
    try:
        if d.get("tayf") != "video":
            raise ValueError
        if d["surum"] > SURUM:
            raise ValueError("Bu proje Tayf'ın daha yeni bir sürümüyle kaydedilmiş.")
        yeni, medya = {}, {}
        for ad, b in d["medya"].items():
            if b.get("dizi"):
                continue
            if b.get("ayar"):
                yeni[ad] = AYAR
                medya[AYAR] = {"en": int(d["en"]), "boy": int(d["boy"]), "fps": 30, "sure": RESIM_SURESI, "ses": False, "donus": 0, "resim": True, "ayar": True}
                continue
            yeni[ad] = f = konum(ad)
            etiket = str(b.get("etiket", ""))[:60]
            medya[f] = {"en": int(b["en"]), "boy": int(b["boy"]), "fps": float(b["fps"]), "sure": float(b["sure"]), "ses": bool(b["ses"]), "donus": int(b["donus"]), **{a: True for a in ("resim", "muzik") if b.get(a)}, **({"etiket": etiket} if etiket else {}), **({"sira": int(b["sira"])} if b.get("sira") else {})}
            if b.get("renk"):
                medya[f]["renk"] = renk_farki(_renk_oku({a: type(KLIP[a])(b["renk"].get(a, KLIP[a])) for a in RENK}))

        def yolu(ad, icinde=()):
            """Dosyanın bulunduğu yer; grupsa önce içi okunur."""
            if ad not in yeni:
                if ad in icinde:
                    raise ValueError
                import videogrup
                b = d["medya"][ad]
                y, kayit = videogrup.kayit(medya, videogrup.icerik(_icerik_oku(b["dizi"], medya, lambda a: yolu(a, (*icinde, ad)))), str(b["ad"])[:100])
                medya[y], yeni[ad] = kayit, y
            return yeni[ad]
        for ad in d["medya"]:
            yolu(ad)
        medya = {yeni[ad]: medya[yeni[ad]] for ad in d["medya"]}
        return _icerik_oku(d, medya, yolu)
    except (KeyError, TypeError, AttributeError) as e:
        raise ValueError("Bu dosya bir Tayf video projesi değil ya da bozulmuş.") from e
    except ValueError as e:
        raise ValueError(str(e) or "Bu dosya bir Tayf video projesi değil.") from e


def proje_oku(yol):
    """(proje, bulunamayan dosyaların adları). Bozuk dosyada ValueError."""
    yol, eksik = Path(yol), []

    def konum(ad):
        """Dosyanın kendisi; yerinde yoksa projenin yanındaki ya da paketin içindeki."""
        f, adi_ = Path(ad), ad.replace("\\", "/").rsplit("/", 1)[-1]
        f = next((y for y in (f, yol.parent / adi_, yol.parent / PAKET / adi_, yol.parent / PAKET / Path(adi_).stem / adi_) if y.is_file()), f)
        if not f.is_file():
            eksik.append(f.name)
        return str(f)
    try:
        d = json.loads(yol.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise ValueError("Bu dosya bir Tayf video projesi değil ya da bozulmuş.") from e
    p = proje_coz(d, konum)
    _lutlari_al(p, yol.parent / PAKET)
    return p, eksik


def _lutlari_al(p, klasor):
    """Pakette gelen renk tablolarını, bu bilgisayarda yoksa Tayf'ın klasörüne koyar."""
    import islem
    for q in (p, *(b["dizi"] for b in p["medya"].values() if b.get("dizi"))):
        for k in q["klipler"] + q["ustler"] + [{"lut": "", **b.get("renk", {})} for b in p["medya"].values()]:
            f = klasor / k["lut"]
            if k["lut"] and islem.LUT_KLASOR and f.is_file() and not (islem.LUT_KLASOR / k["lut"]).exists():
                islem.LUT_KLASOR.mkdir(parents=True, exist_ok=True)
                shutil.copy2(f, islem.LUT_KLASOR / k["lut"])
