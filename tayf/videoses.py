# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Tepegöz'de klibin ve müziğin ses ayarları: gürültü azaltma, ton, sıkıştırma, oda, yankı ve ses yüksekliğini eşitleme.

Ses dosyasının tamamı arka planda bir kez işlenip saklanır; çalarken ve yazarken hazır hâli okunur. Efektler Korkut'unkilerdir."""
import cv2
import numpy as np

from ses import BLOK, HIZ

AYARLAR = {"temizle": ("Gürültüyü azalt", 0, 100), "bas": ("Bas", -12, 12), "orta": ("Orta", -12, 12), "tiz": ("Tiz", -12, 12),
           "sikistir": ("Sıkıştırma", 0, 100), "oda": ("Oda", 0, 100), "yanki": ("Yankı", 0, 100), "esitle": ("Ses yüksekliğini eşitle", 0, 1)}
HAZIR = {"Olduğu gibi": {}, "Net konuşma": {"temizle": 45, "bas": -3, "orta": 3, "tiz": 3, "sikistir": 50, "esitle": 1}, "Gürültülü ortam": {"temizle": 85, "bas": -6, "orta": 3, "sikistir": 40, "esitle": 1},
         "Sıcak radyo sesi": {"bas": 5, "orta": -1, "tiz": 3, "sikistir": 70, "esitle": 1}, "Geniş salon": {"oda": 55, "tiz": -2}, "Boğuk, yan odadan": {"bas": 4, "orta": -8, "tiz": -12, "oda": 25}}
HEDEF = -16.0  # eşitlenen sesin yüksekliği, LUFS
PARCA = 256 * BLOK  # bir seferde işlenen örnek; üç saniye
W, ADIM = 2048, 512  # gürültü azaltmanın penceresi ve adımı


def anahtar(fx):
    """Ayarların değişmez, sıralı hâli; hiçbiri etkili değilse boş."""
    return tuple(sorted((a, v) for a, v in fx.items() if v))


def dosyadan(d):
    x = {a: int(min(cok, max(az, float(d.get(a, 0))))) for a, (_, az, cok) in AYARLAR.items()}
    return {a: v for a, v in x.items() if v}


def _okunan(s, a, b):
    """s'nin a-b örnekleri, (2, b - a) float32; dışı sessiz."""
    x = np.asarray(s[max(0, a):max(0, b)], np.float32).T / 32768
    return np.pad(x, ((0, 0), (max(0, -a), b - a - max(0, -a) - x.shape[1])))


def gurultu(s):
    """Sesin sürekli gürültüsü: her sıklıkta, en sessiz anlardaki güç."""
    p = np.hanning(W)
    n = max(1, (len(s) - W) // ADIM)
    i = np.unique(np.linspace(0, n - 1, min(n, 3000)).astype(int)) * ADIM  # uzun kayıtta örnekleyerek
    guc = np.concatenate([np.abs(np.fft.rfft(np.stack([_okunan(s, a, a + W).mean(0) for a in i[j:j + 500]]) * p)) for j in range(0, len(i), 500)])
    guc = guc[guc.sum(1) > 1e-3]  # bütünüyle boş yerler ölçüyü bozmasın
    return np.percentile(guc, 15, 0) if len(guc) else np.zeros(W // 2 + 1)


def _temizle(s, a, n, taban, guc):
    """s'nin a'dan başlayan n örneği, gürültüsü kısılmış. n, ADIM'ın katıdır; iki yanından fazlası okunur, parçalar dikişsiz birleşir."""
    yan = 4 * W
    x = _okunan(s, a - yan, a + n + yan)
    p = np.hanning(W + 1)[:W]
    c = np.lib.stride_tricks.sliding_window_view(x, W, 1)[:, ::ADIM] * p
    F = np.fft.rfft(c, axis=2)
    m = np.abs(F).mean(0)
    m = (np.pad(m, ((1, 1), (0, 0)), "edge")[:-2] + m + np.pad(m, ((1, 1), (0, 0)), "edge")[2:]) / 3
    g = np.clip((m / np.maximum(taban * (1.5 + guc * 1.5), 1e-9) - 1) / 1.5, 0, 1)
    q = np.pad(g, ((2, 2), (2, 2)), "edge")  # tek tük kalan sıklıklar cıvıldamasın
    q = sum(q[i:len(q) - 4 + i] for i in range(5)) / 5
    g = sum(q[:, i:q.shape[1] - 4 + i] for i in range(5)) / 5
    en_az = 10 ** (-(6 + 24 * guc) / 20)
    y = np.fft.irfft(F * (en_az + (1 - en_az) * g), W, axis=2) * p
    cik = np.zeros((2, y.shape[1] * ADIM + W))
    for i in range(W // ADIM):
        cik[:, i * ADIM:i * ADIM + y.shape[1] * ADIM] += y[:, :, i * ADIM:(i + 1) * ADIM].reshape(2, -1)
    return (cik[:, yan:yan + n] / 1.5).astype(np.float32)  # hann karesinin dörtte bir adımla toplamı


def _efektler(fx):
    import sesefekt as E
    L = []
    if any(fx.get(a) for a in ("bas", "orta", "tiz")):
        e = E.Ekolayzer()
        e.a.update(alt=fx.get("bas", 0), altf=160, b2=fx.get("orta", 0), b2f=1600, b2q=7, ust=fx.get("tiz", 0), ustf=5000)
        L.append(e)
    if g := fx.get("sikistir"):
        e = E.Kompresor()
        e.a.update(esik=-12 - g * 0.22, oran=1.5 + g * 0.035, a=8, r=160, diz=10, kaz=g * 0.09)
        L.append(e)
    if g := fx.get("yanki"):
        e = E.Yanki()
        e.a.update(nota="1/8 noktalı", geri=20 + g * 0.4, kar=g * 0.7)
        L.append(e)
    if g := fx.get("oda"):
        e = E.Yankilanim()
        e.a.update(sure=8 + g * 0.3, kar=g * 0.7)
        L.append(e)
    return L


class _Yukseklik:
    """Sesin duyulan yüksekliği (LUFS): ITU-R BS.1770'in süzgeçleri ve iki eşiği."""

    def __init__(self):
        from sesefekt import Biquad
        self.q, self.L = (Biquad(), Biquad()), []
        self.q[0].ayarla("yuksekraf", 1500, 0.707, 4)
        self.q[1].ayarla("yuksek", 38, 0.5)

    def ekle(self, x):
        self.L.append((self.q[1].isle(self.q[0].isle(x)) ** 2).mean(1).sum())

    def sonuc(self):
        n = round(0.4 * HIZ / BLOK)
        if len(self.L) < n:
            g = np.array([np.mean(self.L)]) if self.L else np.zeros(1)
        else:
            c = np.concatenate([[0], np.cumsum(self.L)])
            g = (c[n:] - c[:-n]) / n
        g = g[g > 10 ** ((-70 + 0.691) / 10)]
        return -0.691 + 10 * np.log10(g[g > g.mean() * 0.1].mean()) if len(g) else None


TAVAN = 10 ** (-1 / 20)
PENCERE = HIZ // 100  # sınırlayıcının kısmaya önceden başladığı ve bıraktığı örnek
YAN = 2 * PENCERE


def sinirla(x):
    """x'in iki yanından YAN'ı atılmış, tepeleri tavanı aşmayan hâli. Belleği yoktur: her örnek yalnız çevresine bakar."""
    tepe = np.abs(x).max(0)
    if tepe.max(initial=0) <= TAVAN:
        return x[:, YAN:-YAN]
    g = np.minimum(1, TAVAN / np.maximum(tepe, 1e-9)).astype(np.float32)
    w = 2 * (PENCERE // 2) + 1  # en küçüğü alıp aynı pencereyle ortalayınca hiçbir tepe tavanı aşmaz
    g = cv2.blur(cv2.erode(g[None], np.ones((1, w), np.uint8), borderType=cv2.BORDER_REPLICATE), (w, 1), borderType=cv2.BORDER_REPLICATE)[0]
    return (x * g)[:, YAN:-YAN]


HEDEFLER = {-14: "İnternet videosu (-14 LUFS)", -16: "Konuşma, podcast (-16 LUFS)", -23: "Televizyon (-23 LUFS)"}


def olc(al, n, dur=lambda: False, ilerle=lambda o: None):
    """(yükseklik LUFS ya da sessizse None, en yüksek tepe dB). al(a, n): sesin a'dan başlayan n örneği. Durdurulursa None."""
    y, tepe = _Yukseklik(), 0.0
    for a in range(0, n, PARCA):
        if dur():
            return None
        x = al(a, PARCA)
        tepe = max(tepe, float(np.abs(x).max()))
        for i in range(0, min(PARCA, n - a), BLOK):
            y.ekle(x[:, i:i + BLOK])
        ilerle(min(1.0, (a + PARCA) / n))
    return y.sonuc(), 20 * np.log10(max(tepe, 1e-6))


def duzey_bul(p, sesler, hedef, dur=lambda: False, ilerle=lambda o: None):
    """Projenin sesini hedef yüksekliğe getiren kazanç (dB) ve sonunda ölçülen; durdurulursa None. Sınırlayıcı sesi biraz kısar, o yüzden sonuç yeniden ölçülür."""
    import video
    kazanc, n = 0.0, video.kare_ornek(p, video.toplam(p))
    for tur in range(3):
        x = olc(lambda a, k: video.karistir({**p, "duzey": kazanc}, sesler, a, k), n, dur, lambda o: ilerle((tur + o) / 3))
        if x is None or x[0] is None:
            return x and (0.0, *x)
        if tur == 2 or abs(hedef - x[0]) < 0.2:
            return round(kazanc, 2), *x
        kazanc = float(np.clip(kazanc + hedef - x[0], -40, 40))


def isle(s, fx, yol, dur=lambda: False):
    """s sesini ((n, 2) int16) işleyip yol dosyasına aynı biçimde yazar. dur() doğru olunca yarıda bırakır ve False döndürür."""
    L, n = _efektler(fx), len(s)
    taban = gurultu(s) if fx.get("temizle") else None
    olcu = _Yukseklik() if fx.get("esitle") else None
    with open(yol, "wb") as f:
        for a in range(0, n, PARCA):
            if dur():
                return False
            x = _okunan(s, a, a + PARCA) if taban is None else _temizle(s, a, PARCA, taban, fx["temizle"] / 100)
            for i in range(0, PARCA if L or olcu else 0, BLOK):
                y = x[:, i:i + BLOK]
                for e in L:
                    y = e.isle(y)
                x[:, i:i + BLOK] = y
                if olcu and a + i < n:
                    olcu.ekle(y)
            (np.clip(x[:, :n - a], -1, 1).T * 32767).astype("<i2").tofile(f)
    y = olcu and olcu.sonuc()
    return True if y is None else _esitle(yol, float(np.clip(HEDEF - y, -24, 24)), dur)


def _esitle(yol, kazanc, dur):
    """Dosyadaki sesi kazanc dB yükseltir ya da kısar; tepeler tavana çarpmadan bastırılır."""
    from sesefekt import Sinirlayici
    m, e = np.memmap(yol, np.int16, "r+").reshape(-1, 2), Sinirlayici()
    e.a.update(kaz=kazanc, tavan=-1)
    e.eski["kaz"] = float(10 ** (kazanc / 20))
    g, n = e.GECIK, len(m)
    for a in range(0, n + g, BLOK):  # sınırlayıcının geciktirdiği kadar geri yazılır
        if a % PARCA == 0 and dur():
            return False
        y = (e.isle(_okunan(m, a, a + BLOK)).T * 32767).astype(np.int16)
        b = a - g
        m[max(0, b):max(0, b + BLOK)] = y[max(0, -b):max(0, -b) + max(0, min(n, b + BLOK) - max(0, b))]
    m.flush()
    return True
