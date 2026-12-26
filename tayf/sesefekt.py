# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Mikser efektleri. Her efekt sesi BLOK örneklik parçalarla işler ve parçalar arasında durumunu saklar. Arayüzü bilmez.

AYARLAR biçimi calgi.py'deki gibidir. isle(x, yan) (2, BLOK) float32 alır, aynısını döndürür; yan: yan zincir kaynağının sesi ya da None.
"""
from functools import lru_cache

import numpy as np

import ses
from ses import BLOK, HIZ, db

N2 = 2 * BLOK
_T = np.arange(BLOK + 1)


class Biquad:
    """İkinci dereceden süzgeç; örnek örnek döngü kurmadan, bilinen formülle birebir aynı sonucu verir.
    Parçanın çıkışı = girişin dürtü yanıtıyla evrişimi + önceki parçadan kalan iki durumun sönümü."""

    def __init__(self):
        self.k, self.s = None, np.zeros((2, 2))

    def ayarla(self, tur, f, q=0.707, kazanc=0.0):
        """tur: alcak, yuksek, bant, centik, tepe, alcakraf, yuksekraf."""
        k = tur, round(float(f), 2), round(float(q), 4), round(float(kazanc), 3)
        if k == self.k:
            return
        self.k = k
        f = min(max(f, 10), HIZ * 0.49)
        w = 2 * np.pi * f / HIZ
        c, al, A = np.cos(w), np.sin(w) / (2 * max(q, 0.05)), 10 ** (kazanc / 40)
        r = 2 * A ** 0.5 * al
        b, a = {
            "alcak": lambda: (((1 - c) / 2, 1 - c, (1 - c) / 2), (1 + al, -2 * c, 1 - al)),
            "yuksek": lambda: (((1 + c) / 2, -1 - c, (1 + c) / 2), (1 + al, -2 * c, 1 - al)),
            "bant": lambda: ((al, 0, -al), (1 + al, -2 * c, 1 - al)),
            "centik": lambda: ((1, -2 * c, 1), (1 + al, -2 * c, 1 - al)),
            "hepsi": lambda: ((1 - al, -2 * c, 1 + al), (1 + al, -2 * c, 1 - al)),
            "tepe": lambda: ((1 + al * A, -2 * c, 1 - al * A), (1 + al / A, -2 * c, 1 - al / A)),
            "alcakraf": lambda: ((A * (A + 1 - (A - 1) * c + r), 2 * A * (A - 1 - (A + 1) * c), A * (A + 1 - (A - 1) * c - r)),
                                 (A + 1 + (A - 1) * c + r, -2 * (A - 1 + (A + 1) * c), A + 1 + (A - 1) * c - r)),
            "yuksekraf": lambda: ((A * (A + 1 + (A - 1) * c + r), -2 * A * (A - 1 + (A + 1) * c), A * (A + 1 + (A - 1) * c - r)),
                                  (A + 1 - (A - 1) * c + r, 2 * (A - 1 - (A + 1) * c), A + 1 - (A - 1) * c - r))}[tur]()
        self.b, (a1, a2) = np.array(b) / a[0], np.array(a[1:]) / a[0]
        self.a1, self.a2 = a1, a2
        kok = np.sqrt(complex(a1 * a1 - 4 * a2))
        p1, p2 = (-a1 + kok) / 2, (-a1 - kok) / 2
        if p1.imag > 1e-4:  # eşlenik çift: aynı formülün kısası
            g = np.exp(np.log(p1) * (_T + 1)).imag / p1.imag  # 1/A'nın dürtü yanıtı
        else:
            if abs(p1 - p2) < 1e-6:
                p1 += 1e-6
            g = ((p1 ** (_T + 1) - p2 ** (_T + 1)) / (p1 - p2)).real
        self.g0, self.g1 = g[:BLOK], np.concatenate([[0], g[:BLOK - 1]])
        h = np.convolve(g[:BLOK], self.b)[:BLOK]
        self.H = np.fft.rfft(h, N2)

    def yanit(self, f):
        z = np.exp(-2j * np.pi * f / HIZ)
        return (self.b[0] + self.b[1] * z + self.b[2] * z * z) / (1 + self.a1 * z + self.a2 * z * z)

    def isle(self, x):
        s = self.s
        y = np.fft.irfft(np.fft.rfft(x.astype(np.float64), N2) * self.H, N2)[:, :BLOK]  # çift duyarlık: çok alçak kesimde hata birikmesin
        y += s[:, :1] * self.g0 + s[:, 1:] * self.g1
        x1, x2, y1, y2 = x[:, -1], x[:, -2], y[:, -1], y[:, -2]
        s[:, 0] = self.b[1] * x1 + self.b[2] * x2 - self.a1 * y1 - self.a2 * y2
        s[:, 1] = self.b[2] * x1 - self.a2 * y1
        s[np.abs(s) < 1e-12] = 0
        return y.astype(np.float32)


class Gecikme:
    """Halka bellek. Okuma yeri örnek başına değişebilir; en az 1 örnek geriden okunur."""

    def __init__(self, sn):
        self.n = int(sn * HIZ) + BLOK + 4
        self.b, self.i = np.zeros((2, self.n), np.float32), 0

    def yaz(self, x):
        m = x.shape[1]
        j = self.i + m
        if j <= self.n:
            self.b[:, self.i:j] = x
        else:
            k = self.n - self.i
            self.b[:, self.i:], self.b[:, :m - k] = x[:, :k], x[:, k:]
        self.i = j % self.n

    def oku(self, geri, m=BLOK):
        """Son yazılandan `geri` örnek önce başlayan m örnek."""
        y = (self.i - geri + np.arange(m)) % self.n
        return self.b[:, y]

    def kay(self, geri):
        """geri: (2, m) ya da (m,) kesirli gecikme; yazılacak ilk örneğe göre."""
        return self.al(*self.yer(geri))

    def yer(self, geri):
        """kay()'ın okuyacağı iki yer (düz bellekte) ve aradaki oran."""
        t = self.i + self.n + np.arange(np.shape(geri)[-1]) - np.atleast_2d(geri)
        i = t.astype(np.int64)
        f, kanal = (t - i).astype(np.float32), np.array([[0], [self.n]])
        i %= self.n
        j = i + 1
        j[j == self.n] = 0
        return i + kanal, j + kanal, f

    def al(self, i, j, f):
        a = self.b.take(i)
        return a + (self.b.take(j) - a) * f


def _rampa(a, b):
    """Parça boyunca a'dan b'ye düz geçiş; ayar değişince çıtlamasın."""
    return b if a == b else np.linspace(a, b, BLOK, dtype=np.float32)


@lru_cache(64)
def _donus(f):
    w = 2 * np.pi * f * np.arange(BLOK) / HIZ
    return np.sin(w), np.cos(w)


def _dalga(f, *faz):
    """f Hz'lik sinüsün parça boyunca hâli, her başlangıç fazı (0-1) için bir satır."""
    s, c = _donus(f)
    w = 2 * np.pi * np.array(faz)[:, None]
    return np.sin(w) * c + np.cos(w) * s


class Efekt:
    AD, AYARLAR, YAN = "", [], False
    BOLEN = {}  # ekranda bölünerek yazılan ayarlar; dosyada ve hesapta tam sayı kalır
    OTOSUZ = ()  # her değişimi uzun hesap isteyen, otomasyona kapalı ayarlar

    def __init__(self):
        self.a, self.tempo, self.eski = {x[0]: x[-1] for x in self.AYARLAR}, 120.0, {}
        self.kur()

    def kur(self):
        pass

    def hazirla(self, a):
        """Bu ayarların uzun süren hesabını önceden yapar; ses üretilen iş parçacığından çağrılmaz."""

    def yumusak(self, ad, v):
        """Değerin önceki parçadaki hâlinden şimdikine geçişi."""
        r = _rampa(self.eski.get(ad, v), v)
        self.eski[ad] = v
        return r

    def isle(self, x, yan=None):
        return x


class Ekolayzer(Efekt):
    AD = "Ekolayzer"
    AYARLAR = [("ak", "Alt kesim (Hz)", 0, 500, 0), ("alt", "Alt raf (dB)", -18, 18, 0), ("altf", "Alt raf (Hz)", 40, 500, 110),
               ("b1", "1. bant (dB)", -18, 18, 0), ("b1f", "1. bant (Hz)", 60, 1500, 300), ("b1q", "1. bant darlığı", 3, 80, 10),
               ("b2", "2. bant (dB)", -18, 18, 0), ("b2f", "2. bant (Hz)", 200, 6000, 1000), ("b2q", "2. bant darlığı", 3, 80, 10),
               ("b3", "3. bant (dB)", -18, 18, 0), ("b3f", "3. bant (Hz)", 1000, 14000, 3500), ("b3q", "3. bant darlığı", 3, 80, 10),
               ("ust", "Üst raf (dB)", -18, 18, 0), ("ustf", "Üst raf (Hz)", 2000, 16000, 8000), ("uk", "Üst kesim (kHz)", 1, 20, 20)]

    def kur(self):
        self.q = [Biquad() for _ in range(7)]

    def ayarli(self):
        """Etkisi olan süzgeçler, ayarlanmış."""
        a, q = self.a, self.q
        for s, acik, k in ((q[0], a["ak"] >= 10, ("yuksek", a["ak"], 0.707)), (q[1], a["alt"], ("alcakraf", a["altf"], 0.707, a["alt"])),
                           *((q[i + 1], a[f"b{i}"], ("tepe", a[f"b{i}f"], a[f"b{i}q"] / 10, a[f"b{i}"])) for i in (1, 2, 3)),
                           (q[5], a["ust"], ("yuksekraf", a["ustf"], 0.707, a["ust"])), (q[6], a["uk"] < 20, ("alcak", a["uk"] * 1000, 0.707))):
            if acik:
                s.ayarla(*k)
                yield s
            elif s.s.any():
                s.s[:] = 0

    def isle(self, x, yan=None):
        for s in self.ayarli():
            x = s.isle(x)
        return x


class Suzgec(Efekt):
    AD = "Süzgeç"
    AYARLAR = [("tur", "Tür", ("Alçak geçiren", "Yüksek geçiren", "Bant geçiren", "Çentik"), "Alçak geçiren"), ("kesim", "Kesim", 0, 100, 70), ("rez", "Rezonans", 0, 100, 20),
               ("hiz", "Dalgalanma hızı", 1, 200, 20), ("guc", "Dalgalanma gücü", 0, 100, 0)]
    TUR = {"Alçak geçiren": "alcak", "Yüksek geçiren": "yuksek", "Bant geçiren": "bant", "Çentik": "centik"}

    def kur(self):
        self.q, self.faz = (Biquad(), Biquad()), 0.0

    def isle(self, x, yan=None):
        a = self.a
        self.faz = (self.faz + a["hiz"] / 10 * BLOK / HIZ) % 1
        k = np.clip(a["kesim"] + a["guc"] * 0.5 * np.sin(2 * np.pi * self.faz), 0, 100)
        t = self.TUR[a["tur"]]
        self.q[0].ayarla(t, ses.siklik(k), 0.707 * 24 ** (a["rez"] / 100))
        x = self.q[0].isle(x)
        if t in ("alcak", "yuksek"):
            self.q[1].ayarla(t, ses.siklik(k), 0.707)
            x = self.q[1].isle(x)
        return x


ALT = 32  # düzey takibinin adımı


def _duzey(x):
    """Her ALT örnekteki en yüksek tepe, dB."""
    return 20 * np.log10(np.abs(x).reshape(2, -1, ALT).max((0, 2)) + 1e-7)


def _takip(hedef, son, yukari, asagi):
    """hedefi verilen hızlarla izler; hız: adım başına kalan pay."""
    c = np.empty(len(hedef) + 1, np.float32)
    c[0] = son
    for i, h in enumerate(hedef.tolist(), 1):
        k = yukari if h > son else asagi
        son = c[i] = h + (son - h) * k
    return c, son


_YER = np.arange(1, BLOK + 1) / ALT


def _kazanc(c):
    return np.interp(_YER, np.arange(len(c)), c).astype(np.float32)


def _hiz(ms):
    return float(np.exp(-ALT / (max(ms, 0.05) / 1000 * HIZ)))


class Kompresor(Efekt):
    AD, YAN = "Sıkıştırıcı", True
    AYARLAR = [("esik", "Eşik (dB)", -60, 0, -18), ("oran", "Oran", 1, 20, 4), ("a", "Giriş (ms)", 0, 200, 10), ("r", "Bırakış (ms)", 5, 1000, 120),
               ("diz", "Yumuşaklık (dB)", 0, 24, 6), ("kaz", "Kazanç (dB)", 0, 24, 0), ("kar", "Karışım", 0, 100, 100)]

    def kur(self):
        self.son = self.kisma = 0.0

    def isle(self, x, yan=None):
        a = self.a
        fark = _duzey(x if yan is None else yan) - a["esik"]
        d = max(a["diz"], 0.01)
        ust = np.where(fark <= -d / 2, 0, np.where(fark >= d / 2, fark, (fark + d / 2) ** 2 / (2 * d)))
        c, self.son = _takip(ust * (1 - 1 / a["oran"]), self.son, _hiz(a["a"]), _hiz(a["r"]))
        self.kisma = float(c.max())
        g = db(a["kaz"] - _kazanc(c))
        k = a["kar"] / 100
        return x * (1 - k + k * g)


class Sinirlayici(Efekt):
    AD = "Sınırlayıcı"
    AYARLAR = [("kaz", "Kazanç (dB)", 0, 24, 0), ("tavan", "Tavan (dB)", -12, 0, -1), ("r", "Bırakış (ms)", 5, 1000, 120)]
    ONCE = 4  # tepeyi görüp kısmaya başladığı süre, ALT adımı; ses bu kadar (2,9 ms) gecikir

    def kur(self):
        self.son, self.kisma = 0.0, 0.0
        self.bek = np.zeros((2, self.ONCE * ALT), np.float32)
        self.d = np.zeros(self.ONCE + 1, np.float32)

    def isle(self, x, yan=None):
        x = x * self.yumusak("kaz", float(db(self.a["kaz"])))
        tum = np.concatenate([self.bek, x], 1)
        ger = np.concatenate([self.d, np.maximum(_duzey(x) - self.a["tavan"], 0)]).astype(np.float32)
        # her adımda, içinde bulunduğu ve sonraki ONCE adımın en büyüğü: ses tavana değmeden kısılmış olur
        n = BLOK // ALT
        hedef = np.lib.stride_tricks.sliding_window_view(ger, self.ONCE + 1).max(1)[-n:]
        k = _hiz(self.a["r"])
        c = np.empty(n + 1, np.float32)
        c[0] = son = self.son
        for i, h in enumerate(hedef.tolist(), 1):
            son = c[i] = max(h, son - max((son - h) * (1 - k), 0))
        self.son, self.kisma = son, float(c.max())
        self.bek, self.d = tum[:, -self.ONCE * ALT:], ger[-self.ONCE - 1:]
        t = db(self.a["tavan"])
        return np.clip(tum[:, :BLOK] * db(-_kazanc(c)), -t, t).astype(np.float32)


class Kapi(Efekt):
    AD, YAN = "Kapı", True
    AYARLAR = [("esik", "Eşik (dB)", -80, 0, -45), ("a", "Açılış (ms)", 0, 100, 1), ("r", "Kapanış (ms)", 5, 1000, 120), ("kis", "Kısma (dB)", 0, 80, 80)]

    def kur(self):
        self.son = 0.0

    def isle(self, x, yan=None):
        kapali = (_duzey(x if yan is None else yan) < self.a["esik"]) * float(self.a["kis"])
        c, self.son = _takip(kapali, self.son, _hiz(self.a["r"]), _hiz(self.a["a"]))
        return x * db(-_kazanc(c))


class Vurus(Efekt):
    AD = "Vuruş belirginliği"
    AYARLAR = [("vur", "Vuruş", -100, 100, 30), ("kuy", "Kuyruk", -100, 100, 0)]

    def kur(self):
        self.h = self.y = self.u = -80.0

    def isle(self, x, yan=None):
        d = np.maximum(_duzey(x), -80)
        h, self.h = _takip(d, self.h, _hiz(1), _hiz(60))
        y, self.y = _takip(d, self.y, _hiz(25), _hiz(60))   # vuruşu geç fark eder: aradaki fark vuruşun kendisi
        u, self.u = _takip(d, self.u, _hiz(1), _hiz(400))   # yavaş söner: aradaki fark kuyruk
        g = np.clip((h - y) * self.a["vur"] / 100 * 1.2, -18, 18) + np.clip((u - h) * self.a["kuy"] / 100, -18, 12)
        return x * db(_kazanc(g))


NOTALAR = {"1/32": 0.125, "1/16": 0.25, "1/16 üçleme": 1 / 6, "1/8": 0.5, "1/8 üçleme": 1 / 3, "1/8 noktalı": 0.75, "1/4": 1, "1/4 üçleme": 2 / 3, "1/4 noktalı": 1.5, "1/2": 2, "1/1": 4}


class Yanki(Efekt):
    AD = "Yankı"
    AYARLAR = [("nota", "Süre", tuple(NOTALAR), "1/8 noktalı"), ("geri", "Tekrar", 0, 95, 40), ("tur", "Yön", ("Düz", "Sağ sol"), "Sağ sol"),
               ("alt", "Alt kesim (Hz)", 20, 1000, 150), ("ust", "Üst kesim (kHz)", 1, 20, 6), ("kar", "Yankı düzeyi", 0, 100, 30)]

    def kur(self):
        self.g, self.q, self.sure = Gecikme(9), (Biquad(), Biquad()), None

    def isle(self, x, yan=None):
        a = self.a
        n = max(BLOK, round(NOTALAR[a["nota"]] * 60 / self.tempo * HIZ))
        n = min(n, self.g.n - BLOK - 4)
        y = self.g.oku(n)
        if self.sure not in (None, n):  # süre değişince eskisinden yenisine geç
            r = np.linspace(0, 1, BLOK, dtype=np.float32)
            y = self.g.oku(self.sure) * (1 - r) + y * r
        self.sure = n
        self.q[0].ayarla("yuksek", a["alt"])
        self.q[1].ayarla("alcak", a["ust"] * 1000)
        d = self.q[1].isle(self.q[0].isle(y)) * (a["geri"] / 100)
        if a["tur"] == "Sağ sol":
            self.g.yaz(np.stack([x.mean(0) + d[1], d[0]]))
        else:
            self.g.yaz(x + d)
        return x + y * self.yumusak("kar", a["kar"] / 100)


class Yankilanim(Efekt):
    AD, OTOSUZ = "Oda", ("sure", "on", "tiz", "alt")
    BOLEN = {"sure": 10}
    AYARLAR = [("sure", "Süre (sn)", 2, 80, 20), ("on", "Ön gecikme (ms)", 0, 200, 15), ("tiz", "Tiz sönümü", 0, 100, 50), ("alt", "Alt kesim (Hz)", 20, 800, 180),
               ("gen", "Genişlik", 0, 100, 100), ("kar", "Oda düzeyi", 0, 100, 25)]

    def kur(self):
        self.k, self.I, self.hazir = None, None, (None, None)

    @staticmethod
    def _anahtar(a):
        return a["sure"], a["on"], a["tiz"], a["alt"]

    def hazirla(self, a):
        k = self._anahtar(a)
        if k not in (self.k, self.hazir[0]):
            self.hazir = k, self._oda(k[0] / 10, *k[1:])

    def _oda(self, sn, on, tiz, alt):
        """Oda yanıtı: her sıklıkta ayrı hızla sönen gürültü, başında birkaç erken yansıma."""
        n = int(min(sn * 1.15, 9) * HIZ)
        W = 1024
        kare = n // (W // 2) + 2
        r = np.random.default_rng(5)
        f = np.fft.rfftfreq(W, 1 / HIZ)
        t = np.arange(kare) * (W // 2) / HIZ
        omur = sn / (1 + (f / 5000) * tiz / 100 * 5) * (1 - 0.25 * np.exp(-f / 120))
        zar = np.exp(-6.9 * t[:, None] / omur) * (1 / (1 + (alt / np.maximum(f, 1)) ** 4) ** 0.5)
        p = np.sin(np.pi * (np.arange(W) + 0.5) / W)
        c = np.zeros((2, (kare + 1) * W // 2))
        for y in (0, 1):
            k = np.fft.irfft(np.fft.rfft(r.standard_normal((kare, W)) * p, axis=1) * zar, W, axis=1) * p
            c[y, :kare * W // 2] += k[:, :W // 2].ravel()
            c[y, W // 2:] += k[:, W // 2:].ravel()
        c = c[:, W // 2:W // 2 + n]
        c[:, :1500] *= np.linspace(0.15, 1, 1500)
        c /= np.sqrt((c ** 2).sum(1, keepdims=True)) + 1e-9
        for i, (ms, g) in enumerate(((7, 0.5), (13, 0.42), (19, 0.35), (29, 0.28), (41, 0.2))):
            c[i % 2, int(ms / 1000 * HIZ)] += g * 0.5
        c = np.concatenate([np.zeros((2, int(on / 1000 * HIZ))), c], 1)
        P = c.shape[1] // BLOK + 1
        c = np.concatenate([c, np.zeros((2, P * BLOK - c.shape[1]))], 1).reshape(2, P, BLOK)
        return np.fft.rfft(c, N2, axis=2).astype(np.complex64).transpose(1, 0, 2).copy()

    def isle(self, x, yan=None):
        a = self.a
        k = self._anahtar(a)
        if k != self.k:
            self.hazirla(a)
            self.k, I = self.hazir
            X = np.zeros_like(I)
            if self.I is not None:  # çalan yankı kesilmesin
                m = min(len(X), len(self.X))
                X[:m] = np.roll(self.X, -self.i, 0)[:m]
            else:
                self.son = np.zeros((2, BLOK), np.float32)
            self.I, self.X, self.i = I, X, 0
        P = len(self.I)
        self.i = (self.i - 1) % P  # X[i] en yeni parça, X[i+j] j parça eskisi
        self.X[self.i] = np.fft.rfft(x, N2).astype(np.complex64)
        s = P - self.i
        c = np.einsum("pcf,pcf->cf", self.X[self.i:], self.I[:s])
        if self.i:
            c = c + np.einsum("pcf,pcf->cf", self.X[:self.i], self.I[s:])
        y = np.fft.irfft(c, N2).astype(np.float32)
        cik, self.son = y[:, :BLOK] + self.son, y[:, BLOK:]
        o = cik.mean(0)
        return x + (o + (cik - o) * (a["gen"] / 100)) * self.yumusak("kar", (a["kar"] / 100) ** 1.5 * 1.4)


class Koro(Efekt):
    AD = "Koro"
    AYARLAR = [("hiz", "Hız", 1, 100, 8), ("der", "Derinlik", 0, 100, 40), ("ses", "Ses sayısı", 1, 4, 3), ("kar", "Karışım", 0, 100, 45)]

    def kur(self):
        self.g, self.faz = Gecikme(0.08), 0.0

    def isle(self, x, yan=None):
        a, faz = self.a, self.faz
        self.faz = (self.faz + BLOK * a["hiz"] / 10 / HIZ) % 1
        self.g.yaz(x)
        self.g.i -= BLOK  # okuma yeri bu parçaya göre
        y, n = 0, int(a["ses"])
        for j in range(n):
            y = y + self.g.kay((9 + 4 * j + a["der"] / 100 * 5 * (1 + _dalga(a["hiz"] / 10, faz + j / n, faz + j / n + 0.25))) / 1000 * HIZ)
        self.g.i = (self.g.i + BLOK) % self.g.n
        k = self.yumusak("kar", a["kar"] / 100)
        return x * (1 - k * 0.4) + y / n ** 0.6 * k


class Flanger(Efekt):
    AD = "Flanger"
    BOLEN = {"hiz": 100}
    AYARLAR = [("hiz", "Hız (Hz)", 2, 500, 25), ("der", "Derinlik", 0, 100, 70), ("geri", "Geri besleme", -95, 95, 50), ("kar", "Karışım", 0, 100, 50)]
    K = 32  # geri besleme bu kadar örnekte bir döner

    def kur(self):
        self.g, self.faz = Gecikme(0.03), 0.0

    def isle(self, x, yan=None):
        a, K = self.a, self.K
        f = a["hiz"] / 100
        i0, i1, o = self.g.yer(K + 6 + a["der"] / 100 * 0.0035 * HIZ * (1 + _dalga(f, self.faz, self.faz + 0.25)))
        self.faz = (self.faz + BLOK * f / HIZ) % 1
        y, b = np.empty_like(x), a["geri"] / 100
        for i in range(0, BLOK, K):
            y[:, i:i + K] = self.g.al(i0[:, i:i + K], i1[:, i:i + K], o[:, i:i + K])
            self.g.yaz(np.tanh(x[:, i:i + K] + y[:, i:i + K] * b))
        return x + y * self.yumusak("kar", a["kar"] / 100)


class Fazer(Efekt):
    AD = "Fazer"
    BOLEN = {"hiz": 100}
    AYARLAR = [("hiz", "Hız (Hz)", 2, 800, 40), ("alt", "Alt sıklık (Hz)", 80, 2000, 300), ("ust", "Üst sıklık (Hz)", 500, 10000, 3000), ("kat", "Basamak", 1, 6, 3),
               ("kar", "Karışım", 0, 100, 50)]

    def kur(self):
        self.q, self.faz = [Biquad() for _ in range(6)], 0.0

    def isle(self, x, yan=None):
        a = self.a
        self.faz = (self.faz + a["hiz"] / 100 * BLOK / HIZ) % 1
        s = 0.5 + 0.5 * np.sin(2 * np.pi * self.faz)
        f, y = a["alt"] * (max(a["ust"], a["alt"] + 1) / a["alt"]) ** s, x
        for i in range(int(a["kat"])):
            self.q[i].ayarla("hepsi", f * (1 + 0.35 * i), 0.6)
            y = self.q[i].isle(y)
        k = self.yumusak("kar", a["kar"] / 100)
        return x * (1 - k) + y * k


def _yarim_bant():
    """2 kat örnekleme için alçak geçiren; 63 katsayı."""
    n = np.arange(63) - 31
    return (np.sinc(n / 2) / 2 * np.blackman(63)).astype(np.float32)


class Bozma(Efekt):
    AD = "Bozma"
    AYARLAR = [("tur", "Tür", ("Yumuşak", "Sert", "Lamba", "Katlama"), "Yumuşak"), ("guc", "Güç", 0, 100, 35), ("ton", "Ton (kHz)", 1, 20, 12),
               ("duz", "Çıkış (dB)", -24, 12, -3), ("kar", "Karışım", 0, 100, 100)]
    H = np.fft.rfft(_yarim_bant(), 4 * BLOK)

    def kur(self):
        self.q, self.g, self.c = Biquad(), np.zeros((2, 62), np.float32), np.zeros((2, 62), np.float32)
        self.kuru = np.zeros((2, 31), np.float32)

    def _bant(self, x, son):
        x = np.concatenate([son, x], 1)
        return np.fft.irfft(np.fft.rfft(x, 4 * BLOK) * self.H, 4 * BLOK)[:, 62:62 + N2].astype(np.float32), x[:, -62:]

    def isle(self, x, yan=None):
        a = self.a
        y = np.zeros((2, N2), np.float32)  # iki kat örneklemede bozulur: doğan tizler duyulur sese katlanmasın
        y[:, ::2] = x * 2
        y, self.g = self._bant(y, self.g)
        k = float(db(a["guc"] * 0.42))
        g = self.yumusak("guc", k)
        y = y * (np.repeat(g, 2) if np.ndim(g) else g)
        t = a["tur"]
        y = (np.tanh(y) if t == "Yumuşak" else np.clip(y, -1, 1) if t == "Sert" else (np.tanh(y + 0.35) - np.tanh(0.35)) * 1.1 if t == "Lamba"
             else np.sin(np.pi / 2 * y)) * k ** -0.35
        y, self.c = self._bant(y.astype(np.float32), self.c)
        self.q.ayarla("alcak", a["ton"] * 1000)
        y = self.q.isle(y[:, ::2]) * db(a["duz"])
        kuru = np.concatenate([self.kuru, x], 1)  # iki bantlama 31 örnek geciktirir
        self.kuru = kuru[:, -31:]
        m = a["kar"] / 100
        return (kuru[:, :BLOK] * (1 - m) + y * m).astype(np.float32)


class Bit(Efekt):
    AD = "Bit düşürme"
    AYARLAR = [("bit", "Bit", 1, 16, 8), ("hiz", "Örnek atlama", 1, 40, 4), ("kar", "Karışım", 0, 100, 100)]

    def kur(self):
        self.i, self.v = 0, np.zeros((2, 1), np.float32)

    def isle(self, x, yan=None):
        a, h = self.a, int(self.a["hiz"])
        yer = np.arange(BLOK)
        t = yer - (yer + self.i) % h  # her örnek, grubunun ilkinin değerini alır; grup önceki parçada başlamışsa eski değer
        y = np.where(t >= 0, x[:, np.maximum(t, 0)], self.v)
        self.i, self.v = (self.i + BLOK) % h, y[:, -1:]
        b = 2.0 ** (a["bit"] - 1)
        k = a["kar"] / 100
        return (x * (1 - k) + np.round(y * b) / b * k).astype(np.float32)


class Genislik(Efekt):
    AD = "Genişlik"
    AYARLAR = [("gen", "Genişlik (%)", 0, 200, 130), ("mono", "Mono bas (Hz)", 0, 400, 0), ("pan", "Yön", -100, 100, 0)]

    def kur(self):
        self.q = Biquad()

    def isle(self, x, yan=None):
        o, y = (x[0] + x[1]) / 2, (x[0] - x[1]) / 2 * self.yumusak("gen", self.a["gen"] / 100)
        if self.a["mono"] >= 20:
            self.q.ayarla("yuksek", self.a["mono"])
            y = self.q.isle(np.stack([y, y]))[0]
        return (np.stack([o + y, o - y]) * ses.yay(1, self.a["pan"] / 100)[:, None]).astype(np.float32)


class Titreme(Efekt):
    AD = "Titreme"
    AYARLAR = [("nota", "Hız", tuple(NOTALAR), "1/8"), ("bicim", "Biçim", ("Yumuşak", "Kesik", "Pompa"), "Yumuşak"), ("der", "Derinlik", 0, 100, 60), ("don", "Sağ sol", 0, 100, 0)]

    def kur(self):
        self.yer = 0.0  # vuruş; çalarken motor her parçada yazar

    def isle(self, x, yan=None):
        a = self.a
        s = NOTALAR[a["nota"]]
        adim = self.tempo / 60 / HIZ / s
        bas = self.yer / s
        f = (bas + np.arange(BLOK) * adim)[None] + np.array([[0], [a["don"] / 200]])
        f = f % 1
        if a["bicim"] == "Yumuşak":
            z = 0.5 + 0.5 * np.cos(2 * np.pi * f)
        elif a["bicim"] == "Kesik":
            z = np.clip(np.minimum(f, 0.5 - f) * 60 + 0.5, 0, 1)
        else:
            z = np.minimum(f / 0.75, 1) ** 1.5
        self.yer += BLOK * adim * s
        return (x * (1 - a["der"] / 100 * (1 - z))).astype(np.float32)


EFEKTLER = {"eko": Ekolayzer, "suzgec": Suzgec, "komp": Kompresor, "sinir": Sinirlayici, "kapi": Kapi, "vurus": Vurus, "yanki": Yanki, "oda": Yankilanim, "koro": Koro,
            "flanger": Flanger, "fazer": Fazer, "bozma": Bozma, "bit": Bit, "genislik": Genislik, "titreme": Titreme}


# Ekleme menüsündeki bölümler; her efekt birinde olur
GRUPLAR = (("Ton", ("eko", "suzgec")), ("Dinamik", ("komp", "sinir", "kapi", "vurus")), ("Mekân ve hareket", ("yanki", "oda", "koro", "flanger", "fazer", "titreme")),
           ("Karakter", ("bozma", "bit", "genislik")))


def varsayilan(tur):
    return {a[0]: a[-1] for a in EFEKTLER[tur].AYARLAR}
