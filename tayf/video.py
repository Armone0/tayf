# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Tepegöz'ün hesabı: video projesi, karelerin ve sesin zaman çizgisinden üretilmesi, MP4 yazma. Arayüzü bilmez.

Klipler art arda, boşluksuz durur; süreleri projenin karesiyle sayılır. Önizleme ve dışa aktarma aynı Cizer.kare() ve karistir() yolundan geçer."""
import json
import os
import shutil
import sys
import tempfile
import threading
from pathlib import Path

import cv2
import numpy as np

from ses import BLOK, HIZ

UZANTILAR = (".mp4", ".mov", ".m4v", ".mkv", ".avi", ".wmv", ".webm", ".3gp", ".mts", ".m2ts")
UZANTI = ".tvd"
SURUM = 2
FPSLER = (23.976, 24, 25, 29.97, 30, 50, 59.94, 60)
OKUYUCU_COK = 3
BOYLAR = {"Özgün boy": None, "1080p": 1080, "720p": 720, "480p": 480}  # kısa kenar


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


def bilgi(yol):
    """Videonun boyu, hızı, süresi; açılamazsa OSError."""
    if not Path(yol).is_file():
        raise OSError("Dosya bulunamadı.")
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
        if sys.platform == "win32":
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

    def _sar(self, t):
        self.k.sar(max(0, t))
        self.simdi, self.sonra = None, self.k.ileri()

    def _ilerle(self, t):
        while self.sonra and (self.simdi is None or self.sonra[0] <= t):
            self.simdi, self.sonra = self.sonra, self.k.ileri()

    def kapat(self):
        self.k.kapat()


# ---------- proje ----------

def bos():
    return {"surum": SURUM, "en": 1920, "boy": 1080, "fps": 30, "medya": {}, "klipler": [], "yazilar": []}


def fps_yuvarla(fps):
    """Telefonlar 29.87 gibi değişken hız yazar; en yakın bilinen hız kullanılır."""
    return min(FPSLER, key=lambda f: abs(f - fps))


def yeni_no(p):
    return max((k["no"] for k in p["klipler"] + p["yazilar"]), default=0) + 1


def klip_ekle(p, yol, b, yer=None):
    """Videonun tamamını zaman çizgisine koyar; ilk klip projenin boyunu ve hızını belirler."""
    if not p["klipler"]:
        p["en"], p["boy"], p["fps"] = b["en"] // 2 * 2, b["boy"] // 2 * 2, fps_yuvarla(b["fps"])
    p["medya"][str(yol)] = b
    # aşağı yuvarlanır: ses görüntüden birkaç milisaniye uzun yazılır, klibin sonunda son kare iki kez durmasın
    k = {"no": yeni_no(p), "yol": str(yol), "bas": 0.0, "kare": max(1, int(b["sure"] * p["fps"] + 0.05)), "ses": 1.0}
    p["klipler"].insert(len(p["klipler"]) if yer is None else yer, k)
    return k


def toplam(p):
    return sum(k["kare"] for k in p["klipler"])


def baslangiclar(p):
    """[(klip, ilk karesi)]"""
    L, n = [], 0
    for k in p["klipler"]:
        L.append((k, n))
        n += k["kare"]
    return L


def bul(p, i):
    """i. karede görünen klip ve onun ilk karesi; çizginin dışında None."""
    if i >= 0:
        for k, n in baslangiclar(p):
            if i < n + k["kare"]:
                return k, n
    return None


def oge_bul(p, no):
    """("klip" ya da "yazi", öğe, zaman çizgisindeki ilk karesi)"""
    for k, n in baslangiclar(p):
        if k["no"] == no:
            return "klip", k, n
    return next((("yazi", y, y["yer"]) for y in p["yazilar"] if y["no"] == no), None)


def klip_bul(p, no):
    """(klip, ilk karesi)"""
    return next((x for x in baslangiclar(p) if x[0]["no"] == no), None)


def bol(p, i):
    """i. karedeki klibi ikiye böler, ikinci parçayı döndürür; i klibin ilk karesiyse None."""
    x = bul(p, i)
    if not x or x[1] == i:
        return None
    k, a = x[0], i - x[1]
    yeni = {**k, "no": yeni_no(p), "bas": k["bas"] + a / p["fps"], "kare": k["kare"] - a}
    k["kare"] = a
    p["klipler"].insert(p["klipler"].index(k) + 1, yeni)
    return yeni


def kisalt(p, no, kenar, fark):
    """Klibin ya da yazının başını (kenar -1) ya da sonunu (1) fark kare kaydırır; klip videonun elverdiği kadar uzar. Olan farkı döndürür."""
    (tur, k, _), fps = oge_bul(p, no), p["fps"]
    if tur == "yazi":
        if kenar < 0:
            fark = max(-k["yer"], min(fark, k["kare"] - 1))
            k["yer"] += fark
            k["kare"] -= fark
        else:
            fark = max(1, k["kare"] + fark) - k["kare"]
            k["kare"] += fark
    elif kenar < 0:
        fark = max(-int(k["bas"] * fps + 0.05), min(fark, k["kare"] - 1))
        k["bas"] = max(0.0, k["bas"] + fark / fps)
        k["kare"] -= fark
    else:
        en_cok = max(k["kare"], int((p["medya"][k["yol"]]["sure"] - k["bas"]) * fps + 0.05))
        fark = max(1, min(k["kare"] + fark, en_cok)) - k["kare"]
        k["kare"] += fark
    return fark


def yazi_ekle(p, i, yazi, altyazi=False, kare=None, **bicim):
    """i. kareden başlayan yazı; altyazılar ortak görünür, yenisi öncekilerin biçimini alır."""
    from videoyazi import BICIM, HAZIR
    y = {"no": yeni_no(p), "altyazi": altyazi, "yazi": yazi, "yer": i, "kare": kare or round(3 * p["fps"]), **BICIM, **(HAZIR["Altyazı"] if altyazi else {}), **bicim}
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


def esle(eski, p):
    """Klipler değişince yazılar üstünde durdukları görüntüyü izler: kesilen yerin yazısı kısalır ya da silinir. Silinen yazı sayısını döndürür."""
    fps, yerler = p["fps"], {k["no"]: (k, n) for k, n in baslangiclar(p)}
    eskiler = baslangiclar(eski)
    yeniler = [x for no, x in yerler.items() if no not in {k["no"] for k, _ in eskiler}]  # bölmenin ikinci parçaları
    son, kalan = toplam(eski), []
    for y in p["yazilar"]:
        yer, kare = None, max(0, y["yer"] + y["kare"] - max(son, y["yer"]))  # videonun sonundan taşan kısım olduğu gibi kalır
        for k, n in eskiler:
            a, b = max(y["yer"], n) - n, min(y["yer"] + y["kare"], n + k["kare"]) - n
            if a >= b:
                continue
            s, s1 = k["bas"] + a / fps, k["bas"] + b / fps
            ayni = yerler.get(k["no"])
            adaylar = [x for x in (ayni, *yeniler) if x and x[0]["yol"] == k["yol"]]
            while s < s1 - 0.5 / fps:
                q = next((x for x in adaylar if x[0]["bas"] - 0.5 / fps <= s < x[0]["bas"] + (x[0]["kare"] - 0.5) / fps), None)
                if q is None:  # bu an artık yok; klibin kalan ilk karesine atla
                    s = min((x[0]["bas"] for x in adaylar if x[0]["bas"] > s), default=s1)
                    continue
                son_an = min(s1, q[0]["bas"] + q[0]["kare"] / fps)
                yer = q[1] + round((s - q[0]["bas"]) * fps) if yer is None else yer
                kare += round((son_an - s) * fps)
                s = son_an
        if yer is None and kare:
            yer = toplam(p) + max(0, y["yer"] - son)
        if kare:
            kalan.append({**y, "yer": yer, "kare": kare})
    silinen = len(p["yazilar"]) - len(kalan)
    p["yazilar"] = kalan
    return silinen


def kare_ornek(p, i):
    """i. karenin başladığı ses örneği."""
    return round(i * HIZ / p["fps"])


def sigdir(en, boy, W, H):
    """en×boy görüntünün W×H içine, oranı bozulmadan sığan çift sayılı boyu."""
    o = min(W / en, H / boy)
    return tuple(max(2, min(sinir, round(x * o / 2) * 2)) for x, sinir in ((en, W), (boy, H)))


class Cizer:
    """Projenin karelerini verilen boyda üretir. Açıldığı iş parçacığında kullanılır."""

    def __init__(self, en, boy):
        self.en, self.boy, self.acik, self.bozuk, self.yazici = en, boy, {}, {}, None

    def _okuyucu(self, p, k):
        """Aynı dosyanın iki klibi ayrı okuyucu ister: geçişte sarma beklenmez."""
        ad = k["no"], k["yol"]
        o = self.acik.pop(ad, None)
        if o is None:
            b = p["medya"][k["yol"]]
            o = Okuyucu(k["yol"], b, *sigdir(b["en"], b["boy"], self.en, self.boy))
            while len(self.acik) >= OKUYUCU_COK:
                self.acik.pop(next(iter(self.acik))).kapat()
        self.acik[ad] = o  # en son kullanılan sonda
        return o

    def kare(self, p, i):
        """BGRX (boy, en, 4); klip yoksa ya da dosyası açılamazsa siyah."""
        im = self._goruntu(p, i)
        L = [y for y in p["yazilar"] if y["yer"] <= i < y["yer"] + y["kare"]]
        if L:
            if self.yazici is None:
                import videoyazi
                self.yazici = videoyazi.Yazici(self.en, self.boy)
            im = im.copy()  # okuyucu bu kareyi yeniden verebilir
            for y in sorted(L, key=lambda y: y["altyazi"]):  # altyazı en üstte
                self.yazici.isle(im, y, i - y["yer"], p["fps"])
        return im

    def _goruntu(self, p, i):
        x = bul(p, i)
        im = self._klip_karesi(p, x[0], x[0]["bas"] + (i - x[1]) / p["fps"]) if x else None
        if im is None:
            return np.zeros((self.boy, self.en, 4), np.uint8)
        h, w = im.shape[:2]
        if (h, w) == (self.boy, self.en):
            return im
        t = np.zeros((self.boy, self.en, 4), np.uint8)
        y, s = (self.boy - h) // 2, (self.en - w) // 2
        t[y:y + h, s:s + w] = im
        return t

    def _klip_karesi(self, p, k, t):
        if k["yol"] in self.bozuk:
            return None
        try:
            return self._okuyucu(p, k).kare(t)
        except OSError as e:
            self.bozuk[k["yol"]] = str(e)
            return None

    def hazirla(self, p, i):
        """i. karenin klibini önceden açar."""
        x = bul(p, i)
        if x and not self.hazir_mi(x[0]):
            self._klip_karesi(p, x[0], x[0]["bas"])

    def hazir_mi(self, k):
        return (k["no"], k["yol"]) in self.acik or k["yol"] in self.bozuk

    def kapat(self):
        for o in self.acik.values():
            o.kapat()
        self.acik.clear()


# ---------- ses ----------

class SesDeposu:
    """Videoların çözülmüş sesi: geçici klasörde ham dosya, bellekte yalnız okunan yeri durur."""

    def __init__(self):
        self.klasor, self.sesler, self.kilit, self.dur = None, {}, threading.Lock(), False

    def coz(self, yol):
        """Sesi çözüp saklar; (n, 2) int16. Uzun sürer, arka planda çağrılır."""
        yol = str(yol)
        with self.kilit:
            if yol in self.sesler:
                return self.sesler[yol]
            if self.klasor is None:
                self.klasor = Path(tempfile.mkdtemp(prefix="tayf-ses-"))
            dosya = self.klasor / f"{len(self.sesler)}.pcm"
            import videomf
            with open(dosya, "wb") as f:
                if not videomf.ses_coz(yol, f, lambda: self.dur):
                    raise OSError("Durduruldu.")
            bos_ = dosya.stat().st_size < 4
            self.sesler[yol] = np.zeros((0, 2), np.int16) if bos_ else np.memmap(dosya, np.int16, "r").reshape(-1, 2)
            return self.sesler[yol]

    def kapat(self):
        self.dur = True
        with self.kilit:
            self.sesler.clear()
            if self.klasor:
                shutil.rmtree(self.klasor, ignore_errors=True)
                self.klasor = None
            self.dur = False


def karistir(p, sesler, bas, n):
    """Zaman çizgisinin bas örneğinden başlayan n örneği; (2, n) float32. Sesi daha çözülmemiş klip sessizdir."""
    x = np.zeros((2, n), np.float32)
    for k, i in baslangiclar(p):
        a, b = kare_ornek(p, i), kare_ornek(p, i + k["kare"])
        if a >= bas + n:
            break
        s = sesler.get(k["yol"])
        if b <= bas or s is None or not k["ses"]:
            continue
        ilk, son = max(a, bas), min(b, bas + n)
        kaynak = round(k["bas"] * HIZ) + ilk - a
        parca = s[kaynak:kaynak + son - ilk]
        x[:, ilk - bas:ilk - bas + len(parca)] = np.asarray(parca, np.float32).T * (k["ses"] / 32768)
    return x


class Calinan:
    """motor.Calar'ın istediği yüz: zaman çizgisinin sesini BLOK BLOK verir. tik, ses örneği sayısıdır."""

    def __init__(self):
        self.p, self.sesler, self.caliyor, self.tik, self.no = bos(), {}, False, 0, 0
        self.yuk, self.gecikme, self.mesgul, self.istek = 0.0, 0, False, self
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
        return karistir(self.p, self.sesler, t, BLOK)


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

    def __init__(self, yol, en, boy, fps, sesli, bit):
        self.v = cv2.VideoWriter(str(yol), cv2.VideoWriter_fourcc(*"mp4v"), fps, (en, boy))

    def kare(self, im):
        self.v.write(cv2.cvtColor(im, cv2.COLOR_BGRA2BGR))

    def ses_ver(self, x):
        pass

    def bitir(self):
        self.v.release()

    kapat = bitir


def yaz(yol, p, sesler, kisa=None, ilerle=lambda i, n: True):
    """Projeyi MP4 olarak yazar; vazgeçilirse False ve dosya kalmaz. Hedefin yanında geçici dosyaya yazılır, bitince yerine geçer."""
    if sys.platform == "win32":
        from videomf import Yazici
    else:
        Yazici = _CvYazici
    en, boy = cikti_boyu(p, kisa)
    n, gecici = toplam(p), Path(yol).with_name(f".{Path(yol).stem}.yaziliyor.mp4")
    sesli = any(len(sesler.get(k["yol"], ())) for k in p["klipler"])
    c = Cizer(en, boy)
    y = None
    try:
        y = Yazici(gecici, en, boy, p["fps"], sesli, bit_hizi(en, boy, p["fps"]))
        for i in range(n):
            if not ilerle(i, n):
                return False
            if sesli:
                a, b = kare_ornek(p, i), kare_ornek(p, i + 1)
                y.ses_ver((np.clip(karistir(p, sesler, a, b - a), -1, 1).T * 32767).astype("<i2"))
            y.kare(c.kare(p, i))
            if c.bozuk:
                raise OSError("{}: {}".format(Path(next(iter(c.bozuk))).name, next(iter(c.bozuk.values()))))
        y.bitir()
        try:
            os.replace(gecici, yol)
        except PermissionError as e:
            raise OSError(f"{Path(yol).name} başka bir programda ya da Tayf'ta açık. Kapat ya da başka bir ad seç.") from e
        return True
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


def _yazi_oku(p, y):
    from videoyazi import BICIM, HAREKETLER, ZEMINLER
    x = {"no": yeni_no(p), "altyazi": bool(y["altyazi"]), "yazi": str(y["yazi"])[:2000], "yer": max(0, int(y["yer"])), "kare": max(1, int(y["kare"]))}
    x.update({a: type(v)(y.get(a, v)) for a, v in BICIM.items()})
    x.update(boy=min(1.0, max(0.01, x["boy"])), x=min(1.5, max(-0.5, x["x"])), y=min(1.5, max(-0.5, x["y"])))
    x["zemin"] = x["zemin"] if x["zemin"] in ZEMINLER else "yok"
    x["hareket"] = x["hareket"] if x["hareket"] in HAREKETLER else "yok"
    return x


def proje_oku(yol):
    """(proje, bulunamayan dosyaların adları). Bozuk dosyada ValueError."""
    yol = Path(yol)
    try:
        d = json.loads(yol.read_text(encoding="utf-8"))
        if d.get("tayf") != "video":
            raise ValueError
        if d["surum"] > SURUM:
            raise ValueError("Bu proje Tayf'ın daha yeni bir sürümüyle kaydedilmiş.")
        p = bos()
        p.update(en=min(8192, max(2, int(d["en"]))), boy=min(8192, max(2, int(d["boy"]))), fps=min(240.0, max(1.0, float(d["fps"]))))
        yeni, eksik = {}, []
        for ad, b in d["medya"].items():
            f = Path(ad)
            if not f.is_file():
                yan = yol.parent / ad.replace("\\", "/").rsplit("/", 1)[-1]
                f = yan if yan.is_file() else f
            if not f.is_file():
                eksik.append(f.name)
            yeni[ad] = str(f)
            p["medya"][str(f)] = {"en": int(b["en"]), "boy": int(b["boy"]), "fps": float(b["fps"]), "sure": float(b["sure"]), "ses": bool(b["ses"]), "donus": int(b["donus"])}
        for k in d["klipler"]:
            p["klipler"].append({"no": yeni_no(p), "yol": yeni[k["yol"]], "bas": max(0.0, float(k["bas"])), "kare": max(1, int(k["kare"])), "ses": min(2.0, max(0.0, float(k["ses"])))})
        for y in d.get("yazilar", []):
            p["yazilar"].append(_yazi_oku(p, y))
        return p, eksik
    except (KeyError, TypeError, AttributeError, json.JSONDecodeError, UnicodeDecodeError) as e:
        raise ValueError("Bu dosya bir Tayf video projesi değil ya da bozulmuş.") from e
    except ValueError as e:
        raise ValueError(str(e) or "Bu dosya bir Tayf video projesi değil.") from e
