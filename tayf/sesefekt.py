# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Mikser efektleri. Her efekt sesi BLOK örneklik parçalarla işler ve parçalar arasında durumunu saklar. Arayüzü bilmez.

AYARLAR biçimi calgi.py'deki gibidir. isle(x, yan) (2, BLOK) float32 alır, aynısını döndürür; yan: yan zincir kaynağının sesi ya da None.
"""
from functools import lru_cache

import numpy as np

import vst
import makam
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
        self.koy(b, a)

    def koy(self, b, a):
        """Katsayıları doğrudan verir."""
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


def beklet(bek, k, x, n):
    """Sesi n örnek geciktirir; bekleyen parça bek[k]'da durur."""
    b = bek.get(k)
    if b is None or b.shape[1] != n:
        y = np.zeros((2, n), np.float32)
        if b is not None and n:
            m = min(n, b.shape[1])
            y[:, n - m:] = b[:, b.shape[1] - m:]
        b = y
    x = np.concatenate([b, x], 1)
    bek[k] = x[:, BLOK:]
    return x[:, :BLOK]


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
    GIZLI = ()   # kaydırıcısı olmayan, eğriden sürüklenen ayarlar
    GECIK = 0    # sesi kaç örnek geciktirdiği; yuvanın karışımında kuru ses de bu kadar bekler
    KATAR = False   # girişini olduğu gibi geçirip üstüne kendi sesini ekler
    BOSLUK = False  # sessizlikten sonra yeniden ses verebilir

    def __init__(self):
        self.a, self.tempo, self.eski, self.ornekler = {x[0]: x[-1] for x in self.AYARLAR}, 120.0, {}, {}
        self.kuru = np.zeros((2, self.GECIK), np.float32)
        self.kur()

    def kur(self):
        pass

    def hazirla(self, a):
        """Bu ayarların uzun süren hesabını önceden yapar; ses üretilen iş parçacığından çağrılmaz."""

    def gecikme(self):
        return self.GECIK

    def yumusak(self, ad, v):
        """Değerin önceki parçadaki hâlinden şimdikine geçişi."""
        r = _rampa(self.eski.get(ad, v), v)
        self.eski[ad] = v
        return r

    def isle(self, x, yan=None):
        return x

    def calistir(self, x, yan=None, kar=100):
        """isle() ve yuvanın karışımı: kar yüzde kaçının efektli olduğu."""
        y = self.isle(x, yan)
        if self.GECIK:
            k = np.concatenate([self.kuru, x], 1)
            x, self.kuru = k[:, :BLOK], k[:, BLOK:]
        r = self.yumusak("_yuva", kar / 100)
        return y if np.ndim(r) == 0 and r == 1 else (x + (y - x) * r).astype(np.float32)


class Ekolayzer(Efekt):
    AD = "Ekolayzer"
    AYARLAR = [("ak", "Alt kesim (Hz)", 0, 500, 0), ("alt", "Alt raf (dB)", -18, 18, 0), ("altf", "Alt raf (Hz)", 40, 500, 110),
               ("b1", "1. bant (dB)", -18, 18, 0), ("b1f", "1. bant (Hz)", 60, 1500, 300), ("b1q", "1. bant darlığı", 3, 80, 10),
               ("b2", "2. bant (dB)", -18, 18, 0), ("b2f", "2. bant (Hz)", 200, 6000, 1000), ("b2q", "2. bant darlığı", 3, 80, 10),
               ("b3", "3. bant (dB)", -18, 18, 0), ("b3f", "3. bant (Hz)", 1000, 14000, 3500), ("b3q", "3. bant darlığı", 3, 80, 10),
               ("b4", "4. bant (dB)", -18, 18, 0), ("b4f", "4. bant (Hz)", 40, 18000, 14000), ("b4q", "4. bant darlığı", 3, 80, 10),
               ("b5", "5. bant (dB)", -18, 18, 0), ("b5f", "5. bant (Hz)", 40, 18000, 150), ("b5q", "5. bant darlığı", 3, 80, 10),
               ("ust", "Üst raf (dB)", -18, 18, 0), ("ustf", "Üst raf (Hz)", 2000, 16000, 8000), ("uk", "Üst kesim (kHz)", 1, 20, 20)]

    BANT = 5  # rafların arasındaki bantlar

    def kur(self):
        self.q = [Biquad() for _ in range(4 + self.BANT)]

    def ayarli(self):
        """Etkisi olan süzgeçler, ayarlanmış."""
        a, q = self.a, self.q
        for s, acik, k in ((q[0], a["ak"] >= 10, ("yuksek", a["ak"], 0.707)), (q[1], a["alt"], ("alcakraf", a["altf"], 0.707, a["alt"])),
                           *((q[i + 1], a[f"b{i}"], ("tepe", a[f"b{i}f"], a[f"b{i}q"] / 10, a[f"b{i}"])) for i in range(1, self.BANT + 1)),
                           (q[-2], a["ust"], ("yuksekraf", a["ustf"], 0.707, a["ust"])), (q[-1], a["uk"] < 20, ("alcak", a["uk"] * 1000, 0.707))):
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
    GECIK = ONCE * ALT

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
    AD, BOSLUK = "Yankı", True
    KATAR = True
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


class Evrisim:
    """Uzun bir yanıtla parça parça evrişim; sesi geciktirmez. Yanıt çalarken değişebilir."""

    def __init__(self):
        self.I, self.son = None, np.zeros((2, BLOK), np.float32)

    @staticmethod
    def bol(c):
        """(2, n) yanıt -> isle()'nin kullandığı parçalar."""
        P = max(1, -(-c.shape[1] // BLOK))
        c = np.concatenate([c, np.zeros((2, P * BLOK - c.shape[1]))], 1).reshape(2, P, BLOK)
        return np.fft.rfft(c, N2, axis=2).astype(np.complex64).transpose(1, 0, 2).copy()

    def koy(self, I):
        X = np.zeros_like(I)
        if self.I is not None:  # çalan yankı kesilmesin
            m = min(len(X), len(self.X))
            X[:m] = np.roll(self.X, -self.i, 0)[:m]
        self.I, self.X, self.i = I, X, 0

    def isle(self, x):
        P = len(self.I)
        self.i = (self.i - 1) % P  # X[i] en yeni parça, X[i+j] j parça eskisi
        self.X[self.i] = np.fft.rfft(x, N2).astype(np.complex64)
        s = P - self.i
        c = np.einsum("pcf,pcf->cf", self.X[self.i:], self.I[:s])
        if self.i:
            c = c + np.einsum("pcf,pcf->cf", self.X[:self.i], self.I[s:])
        y = np.fft.irfft(c, N2).astype(np.float32)
        cik, self.son = y[:, :BLOK] + self.son, y[:, BLOK:]
        return cik


class Yankilanim(Efekt):
    AD, OTOSUZ = "Oda", ("sure", "on", "tiz", "alt")
    BOLEN = {"sure": 10}
    KATAR = True
    AYARLAR = [("sure", "Süre (sn)", 2, 80, 20), ("on", "Ön gecikme (ms)", 0, 200, 15), ("tiz", "Tiz sönümü", 0, 100, 50), ("alt", "Alt kesim (Hz)", 20, 800, 180),
               ("gen", "Genişlik", 0, 100, 100), ("kar", "Oda düzeyi", 0, 100, 25)]

    def kur(self):
        self.k, self.e, self.hazir = None, Evrisim(), (None, None)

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
        return Evrisim.bol(c)

    def isle(self, x, yan=None):
        a = self.a
        k = self._anahtar(a)
        if k != self.k:
            self.hazirla(a)
            self.k, I = self.hazir
            self.e.koy(I)
        cik = self.e.isle(x)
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


class IkiKat:
    """Sesi iki kat örnekleyip bozar: doğan tizler duyulur sese katlanmaz. Ses 31 örnek gecikir."""
    H = np.fft.rfft(_yarim_bant(), 4 * BLOK)
    GECIK = 31

    def __init__(self):
        self.g, self.c, self.kuru = np.zeros((2, 62), np.float32), np.zeros((2, 62), np.float32), np.zeros((2, 31), np.float32)

    def _bant(self, x, son):
        x = np.concatenate([son, x], 1)
        return np.fft.irfft(np.fft.rfft(x, 4 * BLOK) * self.H, 4 * BLOK)[:, 62:62 + N2].astype(np.float32), x[:, -62:]

    def isle(self, x, f):
        y = np.zeros((2, N2), np.float32)
        y[:, ::2] = x * 2
        y, self.g = self._bant(y, self.g)
        y, self.c = self._bant(f(y).astype(np.float32), self.c)
        return y[:, ::2]

    def bekle(self, x):
        """Bozulmamış ses, bozulanla aynı anda gelsin diye geciktirilmiş."""
        k = np.concatenate([self.kuru, x], 1)
        self.kuru = k[:, -31:]
        return k[:, :BLOK]


def _iki(g):
    return np.repeat(g, 2) if np.ndim(g) else g


class Bozma(Efekt):
    AD, GECIK = "Bozma", IkiKat.GECIK
    AYARLAR = [("tur", "Tür", ("Yumuşak", "Sert", "Lamba", "Katlama"), "Yumuşak"), ("guc", "Güç", 0, 100, 35), ("ton", "Ton (kHz)", 1, 20, 12),
               ("duz", "Çıkış (dB)", -24, 12, -3), ("kar", "Karışım", 0, 100, 100)]

    def kur(self):
        self.q, self.k = Biquad(), IkiKat()

    def isle(self, x, yan=None):
        a, t = self.a, self.a["tur"]
        k = float(db(a["guc"] * 0.42))
        g = _iki(self.yumusak("guc", k))
        y = self.k.isle(x, lambda y: (np.tanh(y * g) if t == "Yumuşak" else np.clip(y * g, -1, 1) if t == "Sert" else (np.tanh(y * g + 0.35) - np.tanh(0.35)) * 1.1 if t == "Lamba"
                                      else np.sin(np.pi / 2 * (y * g))) * k ** -0.35)
        self.q.ayarla("alcak", a["ton"] * 1000)
        y = self.q.isle(y) * db(a["duz"])
        m = a["kar"] / 100
        return (self.k.bekle(x) * (1 - m) + y * m).astype(np.float32)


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


class KayitliOda(Efekt):
    """Bir yerin ya da aygıtın kaydedilmiş yanıtı. Hazır olanlar hesaplanır, "Kendi dosyam" projedeki bir kaydı kullanır (a["ses"])."""
    AD, OTOSUZ = "Kayıtlı oda", ("on", "uzun", "boy")
    AYARLAR = [("yer", "Yer", ("Tabak", "Yaylı", "Merdiven boşluğu", "Teneke kutu", "Telefon", "Radyo", "Kendi dosyam"), "Tabak"),
               ("on", "Ön gecikme (ms)", 0, 200, 0), ("uzun", "Uzunluk", 5, 100, 100), ("boy", "Boyut", 50, 200, 100), ("yon", "Yön", ("Düz", "Ters"), "Düz"),
               ("alt", "Alt kesim (Hz)", 20, 1000, 20), ("ust", "Üst kesim (kHz)", 1, 20, 20), ("kar", "Karışım", 0, 100, 30)]
    EN_UZUN = 8  # sn

    def kur(self):
        self.k, self.e, self.q, self.hazir = None, Evrisim(), (Biquad(), Biquad()), (None, None)

    def _anahtar(self, a):
        x = self.ornekler.get(a.get("ses")) if a["yer"] == "Kendi dosyam" else None
        return a["yer"], a["on"], a["uzun"], a["boy"], a["yon"], id(x) if x is not None else 0

    def hazirla(self, a):
        k = self._anahtar(a)
        if k not in (self.k, self.hazir[0]):
            self.hazir = k, self._yanit(a)

    def _yanit(self, a):
        if a["yer"] == "Kendi dosyam":
            c = self.ornekler.get(a.get("ses"))
            if c is None or not c.shape[1]:
                return None
            c = c[:, :int(self.EN_UZUN * HIZ)].astype(np.float64)
            t = np.abs(c).max(0)
            c = c[:, int(np.argmax(t > t.max() * 0.02)):]  # kaydın başındaki sessizlik sesi geciktirmesin
        else:
            c = _yer_yaniti(a["yer"])
        if a["boy"] != 100:
            n = max(2, int(c.shape[1] * a["boy"] / 100))
            y = np.linspace(0, c.shape[1] - 1, n)
            c = np.stack([np.interp(y, np.arange(c.shape[1]), k) for k in c])
        n = max(64, int(min(c.shape[1], self.EN_UZUN * HIZ) * a["uzun"] / 100))
        c = c[:, :n].copy()
        m = min(n // 4, 4000)
        if a["uzun"] < 100:
            c[:, -m:] *= np.linspace(1, 0, m) ** 2
        if a["yon"] == "Ters":
            c = c[:, ::-1]
        c = c / (np.sqrt((c ** 2).sum(1).max()) + 1e-9)
        return Evrisim.bol(np.concatenate([np.zeros((2, int(a["on"] / 1000 * HIZ))), c], 1))

    def isle(self, x, yan=None):
        a = self.a
        k = self._anahtar(a)
        if k != self.k:
            self.hazirla(a)
            self.k, I = self.hazir
            if I is not None:
                self.e.koy(I)
            else:
                self.e = Evrisim()
        if self.e.I is None:  # dosya seçilmedi
            return x
        y = self.e.isle(x)
        for q, tur, f, acik in ((self.q[0], "yuksek", a["alt"], a["alt"] > 20), (self.q[1], "alcak", a["ust"] * 1000, a["ust"] < 20)):
            if acik:
                q.ayarla(tur, f)
                y = q.isle(y)
        r = self.yumusak("kar", a["kar"] / 100)
        return (x * (1 - r) + y * r).astype(np.float32)


def _enaz(buyukluk):
    """Sıklık eğrisi (n/2+1 değer) -> aynı eğrinin en kısa, gecikmesiz yanıtı."""
    n = 2 * (len(buyukluk) - 1)
    c = np.fft.irfft(np.log(np.maximum(buyukluk, 1e-5)))
    c[1:n // 2] *= 2
    c[n // 2 + 1:] = 0
    return np.fft.irfft(np.exp(np.fft.rfft(c)))


def _tepeler(f, *l):
    """Eğriye tepe ve çukur ekler; l: (sıklık, dB, oktav genişliği)."""
    x = np.log2(np.maximum(f, 1))
    return db(sum(g * np.exp(-((x - np.log2(m)) / w) ** 2) for m, g, w in l))


def _gecir(f, alt, ust, a=4, u=4):
    """alt-ust arasını geçiren eğri; a, u: kenarların dikliği."""
    f = np.maximum(f, 1)
    return (1 + (alt / f) ** (2 * a)) ** -0.5 * (1 + (f / ust) ** (2 * u)) ** -0.5


@lru_cache(8)
def _yer_yaniti(ad):
    """Hesaplanan yerlerin yanıtı: (2, n)."""
    r = np.random.default_rng(11)
    f = np.fft.rfftfreq(4096, 1 / HIZ)
    if ad == "Telefon":
        return np.stack([_enaz(_gecir(f, 380, 3300, 5, 8) * _tepeler(f, (1800, 7, 0.5), (900, -4, 0.4)))[:1500]] * 2)
    if ad == "Radyo":
        return np.stack([_enaz(_gecir(f, 220, 4600, 3, 5) * _tepeler(f, (700, 5, 0.6), (2600, 6, 0.5), (1400, -3, 0.3)))[:1500]] * 2)
    if ad == "Yaylı":  # yay boyunca gidip gelen, alçakları önde giden darbeler
        n = int(2.2 * HIZ)
        W = 2 ** 17
        g = np.fft.rfftfreq(W, 1 / HIZ)
        c = np.zeros((2, n))
        for y, tur in ((0, 0.041), (1, 0.047)):
            for j in range(1, 34):
                gec = tur * j * (1 + 0.55 * np.minimum(g / 4200, 1) ** 3)
                H = np.exp(-2j * np.pi * g * gec - j * (0.11 + 0.10 * (g / 4000) ** 2)) * _gecir(g, 140, 4200, 2, 6)
                c[y] += np.fft.irfft(H, W)[:n] * (-0.97) ** j
        return c
    if ad == "Teneke kutu":
        n = int(0.35 * HIZ)
        t = np.arange(n) / HIZ
        c = [sum(np.sin(2 * np.pi * m * t + p) * np.exp(-t * (14 + m / 160)) * g for m, p, g in zip(np.sort(r.uniform(420, 5200, 46)), r.uniform(0, 6.28, 46), r.uniform(0.2, 1, 46))) for _ in (0, 1)]
        c = np.array(c) / 12
        c[:, 0] += 1
        return c
    sure, tiz, sik = (2.4, 0.35, 0.0) if ad == "Tabak" else (3.2, 0.6, 1.0)  # Merdiven boşluğu: seyrek ve belirgin yansımalar
    n = int(sure * 1.2 * HIZ)
    c = np.zeros((2, n))
    for b, (a, u) in enumerate(((60, 250), (250, 1000), (1000, 4000), (4000, 14000))):
        W = 2 ** int(np.ceil(np.log2(n)))
        g = np.fft.rfftfreq(W, 1 / HIZ)
        z = np.fft.irfft(np.fft.rfft(r.standard_normal((2, W))) * _gecir(g, a, u, 3, 3), W)[:, :n]
        c += z * np.exp(-6.9 * np.arange(n) / HIZ / (sure * (1 - tiz * b / 3))) * (0.7 if b == 0 else 1)
    c /= np.sqrt((c ** 2).sum(1, keepdims=True))
    if sik:
        c[:, :int(0.05 * HIZ)] *= np.linspace(0.05, 1, int(0.05 * HIZ))
        for j, ms in enumerate((11, 17, 26, 34, 47, 58, 76, 93, 118)):
            c[j % 2, int(ms / 1000 * HIZ)] += 0.32 * 0.86 ** j
            c[1 - j % 2, int(ms * 1.07 / 1000 * HIZ)] += 0.2 * 0.86 ** j
    return c


class CokBant(Efekt):
    """Alt, orta ve üst sesleri ayrı ayrı sıkıştırır. Hiçbir bant sıkışmıyorken sesi yalnız fazca değiştirir."""
    AD = "Üç bantlı sıkıştırıcı"
    AYARLAR = [("f1", "Alt sınır (Hz)", 60, 800, 180), ("f2", "Üst sınır (Hz)", 1000, 12000, 3000),
               *((b + k, f"{ad} {e}", *g) for b, ad in (("a", "Alt"), ("o", "Orta"), ("u", "Üst"))
                 for k, e, *g in (("esik", "eşik (dB)", -60, 0, -24), ("oran", "oran", 1, 20, 3), ("kaz", "kazanç (dB)", -18, 18, 0))),
               ("gir", "Giriş (ms)", 0, 200, 12), ("r", "Bırakış (ms)", 5, 1000, 140), ("kar", "Karışım", 0, 100, 100)]

    def kur(self):
        self.q, self.son, self.kisma = [Biquad() for _ in range(7)], [0.0] * 3, 0.0

    def bantlar(self, x):
        a, q = self.a, self.q
        for i, t, f in ((0, "alcak", a["f1"]), (1, "alcak", a["f1"]), (2, "hepsi", a["f1"]), (3, "alcak", a["f2"]), (4, "alcak", a["f2"]), (5, "hepsi", a["f2"]), (6, "hepsi", a["f2"])):
            q[i].ayarla(t, f, 0.70710678)
        alt = q[1].isle(q[0].isle(x))
        kalan = q[2].isle(x) - alt
        orta = q[4].isle(q[3].isle(kalan))
        return q[6].isle(alt), orta, q[5].isle(kalan) - orta

    def isle(self, x, yan=None):
        a, y, en = self.a, 0, 0.0
        g, r = _hiz(a["gir"]), _hiz(a["r"])
        bant = self.bantlar(x)
        for i, b in enumerate("aou"):
            ust = np.maximum(_duzey(bant[i]) - a[b + "esik"], 0)
            c, self.son[i] = _takip(ust * (1 - 1 / a[b + "oran"]), self.son[i], g, r)
            en = max(en, float(c.max()))
            y = y + bant[i] * db(a[b + "kaz"] - _kazanc(c))
        self.kisma = en
        k = a["kar"] / 100
        return (y if k == 1 else sum(bant) * (1 - k) + y * k).astype(np.float32)


class Parlat(Efekt):
    """Tek düğme: üç bantlı sıkıştırma, bantların dengesi ve hafif doygunluk birlikte artar."""
    AD = "Parlatıcı"
    AYARLAR = [("tur", "Renk", ("Dolgun", "Parlak", "Sıcak", "Yakın"), "Dolgun"), ("guc", "Güç", 0, 100, 40)]
    # bantların kazancı (dB), oranı ve doygunluk
    RENK = {"Dolgun": ((6, 2, 5), 3, 0.5), "Parlak": ((3, 2, 9), 3, 0.35), "Sıcak": ((6, 5, 0), 2.5, 1.0), "Yakın": ((2, 8, 6), 6, 0.6)}

    def kur(self):
        self.c = CokBant()

    def isle(self, x, yan=None):
        g = self.a["guc"] / 100
        kaz, oran, doy = self.RENK[self.a["tur"]]
        self.c.a = {**varsayilan("cokbant"), **{b + "esik": -14 - 16 * g for b in "aou"}, **{b + "oran": 1 + (oran - 1) * g for b in "aou"}, **{b + "kaz": k * g for b, k in zip("aou", kaz)},
                    "f1": 160, "f2": 3200, "gir": 8, "r": 110}
        y = self.c.isle(x)
        d = self.yumusak("doy", 0.02 + doy * g)
        return (np.tanh(y * d) / d).astype(np.float32)


class CizgiBozma(Efekt):
    """Girişin düzeyine karşılık çıkışı elle çizilen bozma. n1-n10: eğrinin onda bir aralıklı yükseklikleri."""
    AD, GECIK = "Çizilen bozma", IkiKat.GECIK
    NOKTA = 10
    GIZLI = tuple(f"n{i}" for i in range(1, NOKTA + 1))
    AYARLAR = [*((f"n{i}", f"{i}. nokta", -100, 100, i * 10) for i in range(1, 11)), ("kaz", "Giriş (dB)", 0, 36, 0), ("eksi", "Eksi yan", ("Aynısı", "Düz", "Sessiz"), "Aynısı"),
               ("duz", "Çıkış (dB)", -24, 12, 0), ("kar", "Karışım", 0, 100, 100)]
    HAZIR = {"Düz": range(10, 101, 10), "Yumuşak": (29, 52, 68, 79, 86, 91, 95, 97, 99, 100), "Sert": (25, 50, 75, 100, 100, 100, 100, 100, 100, 100),
             "Basamaklı": (0, 0, 33, 33, 33, 66, 66, 66, 100, 100), "Katlanan": (35, 70, 100, 70, 35, 0, -35, -70, -100, -70), "Kapılı": (0, 0, 10, 35, 60, 78, 88, 95, 98, 100)}

    def kur(self):
        self.k, self.q = IkiKat(), Biquad()
        self.q.ayarla("yuksek", 12)

    def egri(self, x):
        """-1..1 dışında kalan giriş ucun değerini alır."""
        a = self.a
        y = np.interp(np.abs(x), np.linspace(0, 1, self.NOKTA + 1), [0, *(a[n] / 100 for n in self.GIZLI)])
        return np.where(x >= 0, y, -y if a["eksi"] == "Aynısı" else np.maximum(x, -1) if a["eksi"] == "Düz" else 0)

    def isle(self, x, yan=None):
        a = self.a
        g = _iki(self.yumusak("kaz", float(db(a["kaz"]))))
        y = self.k.isle(x, lambda y: self.egri(y * g))
        if a["eksi"] != "Aynısı":  # iki yan farklıysa ses ortadan kayar
            y = self.q.isle(y)
        y = y * db(a["duz"])
        m = a["kar"] / 100
        return (self.k.bekle(x) * (1 - m) + y * m).astype(np.float32)


class Amfi(Efekt):
    AD, GECIK = "Gitar amfisi", IkiKat.GECIK
    AYARLAR = [("tur", "Kanal", ("Temiz", "Çıtırtılı", "Sert"), "Çıtırtılı"), ("guc", "Kazanç", 0, 100, 50), ("bas", "Bas", 0, 100, 50), ("orta", "Orta", 0, 100, 50), ("tiz", "Tiz", 0, 100, 50),
               ("canli", "Canlılık", 0, 100, 40), ("kabin", "Hoparlör", ("Küçük (1x10)", "Açık (2x12)", "Büyük (4x12)", "Bas (8x10)", "Yok"), "Açık (2x12)"),
               ("duz", "Çıkış (dB)", -24, 12, 0)]
    KANAL = {"Temiz": (0, 26, 60, -6), "Çıtırtılı": (12, 30, 110, -5), "Sert": (26, 38, 190, 2)}  # kazancın başı ve genişliği (dB), bozmadan önceki alt kesim, çıkış (dB)
    KABIN = {"Küçük (1x10)": ((110, 5600), ((190, 4, 0.5), (480, -3, 0.5), (2300, 5, 0.6))), "Açık (2x12)": ((85, 5200), ((130, 3, 0.4), (420, -4, 0.6), (2700, 6, 0.6), (3800, -3, 0.2))),
             "Büyük (4x12)": ((75, 4500), ((115, 6, 0.45), (400, -5, 0.6), (2300, 5, 0.6), (3300, -4, 0.2))), "Bas (8x10)": ((45, 3600), ((75, 4, 0.6), (600, -4, 0.7), (1800, 3, 0.5)))}

    def kur(self):
        self.k, self.q, self.e, self.kabin = IkiKat(), [Biquad() for _ in range(6)], Evrisim(), None

    @staticmethod
    @lru_cache(8)
    def _kabin(ad):
        (alt, ust), t = Amfi.KABIN[ad]
        f = np.fft.rfftfreq(4096, 1 / HIZ)
        c = _enaz(_gecir(f, alt, ust, 2, 5) * _tepeler(f, *t))[:2 * BLOK]
        c[-200:] *= np.linspace(1, 0, 200)
        return Evrisim.bol(np.stack([c, c]))

    def isle(self, x, yan=None):
        a, q = self.a, self.q
        az, cok, alt, son = self.KANAL[a["tur"]]
        kaz = az + cok * a["guc"] / 100
        q[0].ayarla("yuksek", alt)
        q[1].ayarla("tepe", 900 if a["tur"] == "Sert" else 1400, 0.5, 4 if a["tur"] == "Temiz" else 7)
        g = _iki(self.yumusak("guc", float(db(kaz))))
        # iki lamba art arda: ilki eğik çalışır (çift doğuşkanlar), ikincisi tepeleri yuvarlar
        y = self.k.isle(q[1].isle(q[0].isle(x)), lambda y: np.tanh(1.6 * (np.tanh(y * g + 0.25) - 0.2449)))
        y = y * float(db(-0.35 * kaz))
        for s, t, f, w, k in ((q[2], "alcakraf", 120, 0.6, a["bas"]), (q[3], "tepe", 600, 0.6, a["orta"]), (q[4], "yuksekraf", 2600, 0.6, a["tiz"]), (q[5], "tepe", 4000, 0.8, 50 + a["canli"] / 2)):
            s.ayarla(t, f, w, (k - 50) * 0.24)
            y = s.isle(y)
        if a["kabin"] != "Yok":
            if a["kabin"] != self.kabin:
                self.e.koy(self._kabin(a["kabin"]))
                self.kabin = a["kabin"]
            y = self.e.isle(y)
        return (y * self.yumusak("duz", float(db(a["duz"] + son)))).astype(np.float32)


class Oyun(Efekt):
    """Çalan sesin zamanıyla oynar: her turda son çalınanı ters, yavaş ya da kekeleyerek yeniden okur."""
    AD, BOSLUK = "Zaman oyunu", True
    AYARLAR = [("tur", "Oyun", ("Kekeme", "Hızlanan kekeme", "Yarım hız", "Ters", "Geri sar", "Plak durması"), "Kekeme"), ("nota", "Tur", tuple(NOTALAR), "1/1"),
               ("parca", "Tekrar sayısı", 2, 16, 4), ("bas", "Başlangıç (%)", 0, 90, 0), ("kar", "Karışım", 0, 100, 100)]
    YUMUSAK = 130  # sıçrama yerlerinde kısılıp açılma, örnek

    def kur(self):
        self.g, self.yer = Gecikme(17), 0.0  # yer: vuruş; çalarken motor her parçada yazar

    def _okuma(self, u, S):
        """u: oyunun başından beri geçen örnek, S: oyunun uzunluğu -> (kaç örnek geriden okunacağı, en yakın sıçramaya uzaklık)."""
        t = self.a["tur"]
        n = int(self.a["parca"])
        if t == "Kekeme":
            q = S / n
            k = u % q
            return u - k, np.minimum(k, q - k)
        if t == "Hızlanan kekeme":  # her tekrar öncekinden kısa
            boy = np.linspace(2, 0.35, n)
            son = np.cumsum(boy / boy.sum()) * S
            i = np.minimum(np.searchsorted(son, u, side="right"), n - 1)
            bas = np.concatenate([[0], son[:-1]])[i]
            return bas, np.minimum(u - bas, son[i] - u)
        kenar = np.minimum(u, S - u)
        if t == "Yarım hız":
            return u / 2, kenar
        if t == "Ters":
            return 2 * u, kenar
        if t == "Geri sar":  # el plağı ileri geri iter; başta ve sonda sese yetişir
            return S * 0.16 * (1 - np.cos(2 * np.pi * u * max(n // 2, 1) / S)), np.full(len(u), 1e9)
        return u * u / (2 * S), np.where(u < S / 2, 1e9, S - u)  # Plak durması

    def isle(self, x, yan=None):
        a = self.a
        self.g.yaz(x)
        self.g.i -= BLOK  # okuma yeri bu parçaya göre
        v = self.tempo / 60 / HIZ  # örnek başına vuruş
        S = NOTALAR[a["nota"]] / v
        p = self.yer / v + np.arange(BLOK)
        ilk = S * a["bas"] / 100
        u = p % S - ilk
        self.yer += BLOK * v
        geri, uzak = self._okuma(np.maximum(u, 0), S - ilk)
        geri = np.clip(np.where(u < 0, 0, geri), 0, self.g.n - 2 * BLOK - 4)
        y = self.g.kay(geri)
        self.g.i = (self.g.i + BLOK) % self.g.n
        y = y * np.where(u < 0, 1, np.clip(uzak / self.YUMUSAK, 0, 1))
        k = self.yumusak("kar", a["kar"] / 100)
        return (x * (1 - k) + y * k).astype(np.float32)


# --- pencere pencere işlenen efektler ---

class Pencereli(Efekt):
    """Sesi üst üste binen pencerelerin tayfında işler. Alt sınıf kare(X) yazar: (2, W/2+1) karmaşık alır, aynısını döndürür."""
    W, H = 1024, 256
    GECIK = 768  # W - H

    def __init__(self):
        self.gir, self.cik = np.zeros((2, self.W), np.float32), np.zeros((2, self.W), np.float32)
        self.pen = np.hanning(self.W + 1)[:-1].astype(np.float32)
        super().__init__()

    def isle(self, x, yan=None):
        W, H, y = self.W, self.H, np.empty((2, BLOK), np.float32)
        for i in range(0, BLOK, H):
            self.gir = np.concatenate([self.gir[:, H:], x[:, i:i + H]], 1)
            self.cik += np.fft.irfft(self.kare(np.fft.rfft(self.gir * self.pen)), W) * self.pen * (8 / 3 * H / W)
            y[:, i:i + H] = self.cik[:, :H]
            self.cik = np.concatenate([self.cik[:, H:], np.zeros((2, H), np.float32)], 1)
        return y

    def kare(self, X):
        return X


class SiklikKaydirma(Pencereli):
    """Bütün sıklıklara aynı Hz eklenir: perde kaydırmadan farklı olarak uyum bozulur, metalik ve dönen sesler çıkar."""
    AD = "Sıklık kaydırma"
    AYARLAR = [("hz", "Kaydırma (Hz)", -1000, 1000, 40), ("ince", "İnce (1/100 Hz)", -100, 100, 0), ("yon", "Yön", ("İki yanda aynı", "Sağda ters", "Yukarı ve aşağı birlikte"), "İki yanda aynı"), ("kar", "Karışım", 0, 100, 100)]

    def kur(self):
        self.faz, self.cik = 0.0, np.zeros((2, self.W), np.complex64)
        self.bekle = np.zeros((2, self.GECIK), np.float32)

    def isle(self, x, yan=None):
        a, W, H, y = self.a, self.W, self.H, np.empty((2, BLOK), np.complex64)
        for i in range(0, BLOK, H):
            self.gir = np.concatenate([self.gir[:, H:], x[:, i:i + H]], 1)
            X = np.zeros((2, W), np.complex64)  # eksi sıklıklar boş kalınca ses tek yana kaydırılabilir
            X[:, :W // 2 + 1] = np.fft.rfft(self.gir * self.pen) * 2
            X[:, 0] /= 2
            self.cik += np.fft.ifft(X) * self.pen * (8 / 3 * H / W)
            y[:, i:i + H] = self.cik[:, :H]
            self.cik = np.concatenate([self.cik[:, H:], np.zeros((2, H), np.complex64)], 1)
        f = self.yumusak("f", a["hz"] + a["ince"] / 100)
        faz = 2 * np.pi * (self.faz + np.cumsum(np.broadcast_to(np.asarray(f, np.float64), BLOK)) / HIZ)
        self.faz = faz[-1] / (2 * np.pi) % 1
        c, s = np.cos(faz), np.sin(faz)
        if a["yon"] == "Yukarı ve aşağı birlikte":
            z = y.real * c
        else:
            z = y.real * c - y.imag * s * np.array([[1], [-1 if a["yon"] == "Sağda ters" else 1]])
        k = np.concatenate([self.bekle, x], 1)
        kuru, self.bekle = k[:, :BLOK], k[:, BLOK:]
        g = self.yumusak("kar", a["kar"] / 100)
        return (kuru + (z - kuru) * g).astype(np.float32)


TASIYICI = ("Kendi akoru", "Dinlediği iz", "Fısıltı")
VOKAKOR = {"Tek ses": (0,), "Oktav": (0, 12), "Beşli": (0, 7, 12), "Majör": (0, 4, 7, 12), "Minör": (0, 3, 7, 12), "Minör 7": (0, 3, 7, 10), "Sus4": (0, 5, 7, 12)}


class Vokoder(Pencereli):
    """İzdeki sesin tınısı taşıyıcıya geçer: konuşan sentezleyici. Taşıyıcı kendi akoru ya da başka bir izin sesidir."""
    AD, YAN = "Vokoder", True
    AYARLAR = [("tas", "Taşıyıcı", TASIYICI, "Kendi akoru"), ("kok", "Kök perde", 24, 72, 45), ("akor", "Akor", tuple(VOKAKOR), "Minör"), ("bant", "Bant sayısı", 6, 40, 24),
               ("a", "Yükselme (ms)", 1, 100, 5), ("b", "Sönme (ms)", 5, 500, 40), ("kay", "Tını kaydırma", -12, 12, 0), ("unsuz", "Ünsüzler", 0, 100, 40), ("duz", "Çıkış (dB)", -12, 12, 0)]

    def kur(self):
        self.tas, self.e, self.bs, self.faz, self.tohum = np.zeros((2, self.W), np.float32), None, None, np.zeros((7, 2)), np.random.default_rng(4)

    def _bantlar(self, n):
        if self.bs != n:
            f = np.fft.rfftfreq(self.W, 1 / HIZ)
            m = np.log(np.maximum(f, 20) / 90) / np.log(11000 / 90) * (n - 1)  # her sıklığın bant yeri
            self.M = np.maximum(0, 1 - np.abs(m[None] - np.arange(n)[:, None])).astype(np.float32)
            self.M[-1, m > n - 1] = 1
            self.M[0, m < 0] = np.maximum(0, 1 + m[m < 0])
            self.bs, self.e = n, np.zeros(n, np.float32)

    def _akor(self):
        """Kendi taşıyıcısı: her ses için iki yana hafif akortsuz iki testere."""
        c = np.zeros((2, BLOK), np.float32)
        for i, p in enumerate(VOKAKOR[self.a["akor"]]):
            f = ses.hz(self.a["kok"] + p)
            H = ses.harmonikler("Testere", max(1, min(500, int(16000 / f))))[None]
            for y in (0, 1):
                g = f * (1.0025 if y else 0.9975)
                c[y] += ses.tonlu(H, g, BLOK, self.faz[i, y])
                self.faz[i, y] = (self.faz[i, y] + BLOK * g / HIZ) % 1
        return c

    def isle(self, x, yan=None):
        a, W, H, y = self.a, self.W, self.H, np.empty((2, BLOK), np.float32)
        self._bantlar(int(a["bant"]))
        g = self.tohum.standard_normal((2, BLOK)).astype(np.float32) * 0.2
        t = g if a["tas"] == "Fısıltı" else yan if a["tas"] == "Dinlediği iz" and yan is not None else self._akor()
        yuk, son = np.exp(-H / HIZ * 1000 / np.array([a["a"], a["b"]]))
        n = self.bs
        for i in range(0, BLOK, H):
            self.gir = np.concatenate([self.gir[:, H:], x[:, i:i + H]], 1)
            self.tas = np.concatenate([self.tas[:, H:], t[:, i:i + H]], 1)
            K = np.abs(np.fft.rfft((self.gir[0] + self.gir[1]) * 0.5 * self.pen)) ** 2
            e = np.sqrt(self.M @ K)
            self.e = np.where(e > self.e, e + (self.e - e) * yuk, e + (self.e - e) * son).astype(np.float32)
            e = self.e
            if a["kay"]:
                e = np.interp(np.arange(n) - a["kay"] / 12 * np.log(2) / np.log(11000 / 90) * (n - 1), np.arange(n), e)
            C = np.fft.rfft(self.tas * self.pen)
            if a["unsuz"]:  # s, ş, f gibi sesler tizde gürültüyle duyulur
                tiz = min(1.0, float(K[70:].sum() / max(K.sum(), 1e-9)) * 1.6) * a["unsuz"] / 100
                G = np.fft.rfft(self.tohum.standard_normal((2, W)).astype(np.float32) * 0.25 * self.pen)
                C = C + G * tiz
            c = np.sqrt((np.abs(C) ** 2).mean(0) @ self.M.T)
            k = e / np.maximum(c, 0.02 * float(c.max()) + 1e-4)  # taşıyıcıda olmayan bandı zorla yükseltmez
            self.cik += np.fft.irfft(C * (k @ self.M), W) * self.pen * (8 / 3 * H / W)
            y[:, i:i + H] = self.cik[:, :H]
            self.cik = np.concatenate([self.cik[:, H:], np.zeros((2, H), np.float32)], 1)
        return (y * self.yumusak("duz", db(a["duz"]))).astype(np.float32)


class _Kaydiran(Pencereli):
    """Perdeyi süreyi değiştirmeden kaydırır: tayftaki her tepe, çevresiyle birlikte yeni yerine taşınır ve fazı parçadan parçaya sürdürülür."""
    W, H = 2048, 512
    GECIK = 1536

    def kur(self):
        n = self.W // 2 + 1
        self.X, self.faz, self.guc, self.k = np.zeros((2, n), np.complex128), np.zeros(n), 0.0, np.arange(n)
        self.oran, self.tini, self.koru = 1.0, 1.0, False

    def _zarf(self, B):
        """Tayfın kaba biçimi: sesin tınısı."""
        c = np.fft.irfft(np.log(np.maximum(B, 1e-7)))
        c[60:-59] = 0
        return np.fft.rfft(c).real

    def kare(self, X):
        W, H, k, n, eski, r = self.W, self.H, self.k, len(self.k), self.X, self.oran
        self.X = X
        zit = (np.abs(X[0] - X[1]) ** 2).sum() > (np.abs(X[0] + X[1]) ** 2).sum()
        S, E = (X[0] - X[1], eski[0] - eski[1]) if zit else (X[0] + X[1], eski[0] + eski[1])
        B = np.abs(S)
        guc, once = float((B ** 2).sum()), self.guc
        self.guc = guc
        if guc < 1e-7 or r == 1 and self.tini == 1:
            self.faz[:] = 0
            return X
        t = np.flatnonzero((B[2:-2] > B[1:-3]) & (B[2:-2] >= B[3:-1]) & (B[2:-2] > B[:-4]) & (B[2:-2] >= B[4:])) + 2
        if not len(t):
            return X
        d = np.angle(S[t] * np.conj(E[t])) - 2 * np.pi * t * H / W
        sik = t + ((d + np.pi) % (2 * np.pi) - np.pi) * W / (2 * np.pi * H)  # gerçek sıklık, kutu
        kay = (r - 1) * sik
        if guc > 6 * once:  # vuruş başı: fazlar yeniden başlar, dağılmaz
            self.faz[:] = 0
        faz = (self.faz[t] + 2 * np.pi * kay * H / W) % (2 * np.pi)
        bolge = np.searchsorted((t[1:] + t[:-1]) / 2, k)
        self.faz = faz[bolge]
        tam = np.round(kay).astype(int)
        yeni = k + tam[bolge]
        carp = np.exp(1j * (faz + np.pi * (kay - tam)))[bolge]
        if self.koru or self.tini != 1:
            z = self._zarf(B)
            carp = carp * np.exp(np.clip(np.interp(np.clip(yeni / (self.tini * (1 if self.koru else r)), 0, n - 1), k, z) - z, -6, 6))
        v = (yeni > 0) & (yeni < n)
        Y = X[:, v] * carp[v]
        i = yeni[v]
        Y = np.stack([np.bincount(i, y.real, n) + 1j * np.bincount(i, y.imag, n) for y in Y])
        return Y * min(4.0, (float((np.abs(X) ** 2).sum()) / max(float((np.abs(Y) ** 2).sum()), 1e-12)) ** 0.5) if self.koru else Y


class PerdeKaydirma(_Kaydiran):
    AD = "Perde kaydırma"
    AYARLAR = [("yarim", "Yarım ses", -24, 24, 12), ("ince", "İnce ayar", -100, 100, 0), ("koru", "Tınıyı koru", ("Hayır", "Evet"), "Hayır"), ("tini", "Tını kaydırma", -12, 12, 0), ("kar", "Karışım", 0, 100, 50)]

    def kur(self):
        super().kur()
        self.bekle = np.zeros((2, self.GECIK), np.float32)

    def isle(self, x, yan=None):
        a = self.a
        self.oran, self.tini, self.koru = 2 ** ((a["yarim"] + a["ince"] / 100) / 12), 2 ** (a["tini"] / 12), a["koru"] == "Evet"
        k = np.concatenate([self.bekle, x], 1)
        kuru, self.bekle = k[:, :BLOK], k[:, BLOK:]
        y, g = super().isle(x), self.yumusak("kar", a["kar"] / 100)
        return (kuru + (y - kuru) * g).astype(np.float32)


# kökten uzaklıklar, yarım ses; Türk müziği dizilerinde koma sesleri kesirlidir
DIZILER = {"Bütün yarım sesler": tuple(range(12)), "Majör": (0, 2, 4, 5, 7, 9, 11), "Minör": (0, 2, 3, 5, 7, 8, 10), "Armonik minör": (0, 2, 3, 5, 7, 8, 11), "Beş sesli majör": (0, 2, 4, 7, 9), "Beş sesli minör": (0, 3, 5, 7, 10),
           **{ad + makam.SON: tuple(sum(a[:i]) * 12 / makam.KOMA for i in range(len(a))) for ad, m in makam.MAKAMLAR.items() for a in [makam.aralik(m[2]) + makam.aralik(m[3])]}}
NOTALAR_AD = ("Do", "Do#", "Re", "Re#", "Mi", "Fa", "Fa#", "Sol", "Sol#", "La", "La#", "Si")


class PerdeDuzeltme(_Kaydiran):
    """Tek sesli kaydı en yakın dizi sesine çeker."""
    AD = "Perde düzeltme"
    AYARLAR = [("kok", "Kök", NOTALAR_AD, "Do"), ("dizi", "Dizi", tuple(DIZILER), "Bütün yarım sesler"), ("hiz", "Yetişme (ms)", 0, 400, 40), ("guc", "Düzeltme gücü", 0, 100, 100),
               ("koru", "Tınıyı koru", ("Hayır", "Evet"), "Evet"), ("tini", "Tını kaydırma", -12, 12, 0), ("ek", "Aktarma", -12, 12, 0)]

    def kur(self):
        super().kur()
        self.son, self.hedef, self.duz, self.bulunan = np.zeros(2048, np.float32), None, 0.0, None

    def isle(self, x, yan=None):
        a = self.a
        self.son = np.concatenate([self.son[BLOK:], (x[0] + x[1]) / 2])
        f = ses.perde(self.son, 65, 1200)
        self.bulunan = None
        if f:
            p = 69 + 12 * np.log2(f / 440)
            kok = NOTALAR_AD.index(a["kok"])
            d = np.add.outer(np.arange(-1, 12) * 12 + kok, DIZILER[a["dizi"]]).ravel()
            h = float(d[np.abs(d - p).argmin()])
            if self.hedef is None or self.hedef not in d or abs(self.hedef - p) > abs(h - p) + 0.25:  # iki ses arasında titremesin
                self.hedef = h
            self.bulunan = p, self.hedef
            fark = (self.hedef - p) * a["guc"] / 100
            self.duz = fark + (self.duz - fark) * (np.exp(-BLOK / HIZ * 1000 / a["hiz"]) if a["hiz"] else 0)
        else:
            self.duz *= 0.8
            self.hedef = None
        self.oran, self.tini, self.koru = 2 ** ((self.duz + a["ek"]) / 12), 2 ** (a["tini"] / 12), a["koru"] == "Evet"
        return super().isle(x)


class Eklenti(Efekt):
    """VST3 efekti; vst.py'deki ayrı işlemde çalışır."""
    AD, BOSLUK = "VST3 eklentisi", True
    AYARLAR = vst.AYARLAR
    BOLEN = {ad: 10 for ad, *_ in AYARLAR}
    SURE = 0.5  # yanıt için en uzun bekleme (sn)

    def kur(self):
        self.b = vst.Bagli()

    def hazirla(self, a):
        self.b.esle(a)

    def gecikme(self):
        if self.GECIK != self.b.gecikme:  # eklenti açılınca bildirir
            self.GECIK = self.b.gecikme
            self.kuru = np.zeros((2, self.GECIK), np.float32)
        return self.GECIK

    def isle(self, x, yan=None):
        self.gecikme()
        return self.b.isle(self.a, x, (), self.SURE)


EFEKTLER = {"eko": Ekolayzer, "suzgec": Suzgec, "komp": Kompresor, "sinir": Sinirlayici, "kapi": Kapi, "vurus": Vurus, "yanki": Yanki, "oda": Yankilanim, "koro": Koro,
            "flanger": Flanger, "fazer": Fazer, "bozma": Bozma, "bit": Bit, "genislik": Genislik, "titreme": Titreme, "kayitoda": KayitliOda,
            "cokbant": CokBant, "parlat": Parlat, "cizgi": CizgiBozma, "amfi": Amfi, "oyun": Oyun,
            "vokoder": Vokoder, "perdekay": PerdeKaydirma, "akort": PerdeDuzeltme, "siklikkay": SiklikKaydirma, "eklenti": Eklenti}


# Ekleme menüsündeki bölümler; her efekt birinde olur
GRUPLAR = (("Ton", ("eko", "suzgec")), ("Perde", ("akort", "perdekay", "siklikkay", "vokoder")), ("Dinamik", ("komp", "cokbant", "sinir", "kapi", "vurus")), ("Mekân ve hareket", ("yanki", "oda", "kayitoda", "koro", "flanger", "fazer", "titreme", "oyun")),
           ("Karakter", ("parlat", "bozma", "cizgi", "amfi", "bit", "genislik")))


# Hazır efekt zincirleri: (tür, varsayılandan farklı ayarlar)
ZINCIRLER = {
    "Vokal": (("eko", {"ak": 90, "b1": -3, "b3": 3, "ust": 2}), ("komp", {"esik": -22, "oran": 3, "a": 8, "kaz": 8}), ("yanki", {"nota": "1/8", "geri": 25, "kar": 10}), ("oda", {"sure": 16, "kar": 16})),
    "Davul grubu": (("vurus", {"vur": 15}), ("cokbant", {"aesik": -20, "oesik": -20, "uesik": -24, "akaz": 2, "ukaz": 2}), ("parlat", {"guc": 20}), ("sinir", {})),
    "Bas": (("eko", {"ak": 30, "b1": -2}), ("komp", {"esik": -24, "oran": 4, "a": 15, "kaz": 7}), ("parlat", {"tur": "Sıcak", "guc": 30}), ("genislik", {"gen": 100, "mono": 150})),
    "Elektro gitar": (("kapi", {"esik": -58}), ("amfi", {}), ("yanki", {"nota": "1/8 noktalı", "geri": 30, "kar": 14}), ("kayitoda", {"yer": "Yaylı", "kar": 12})),
    "Geniş zemin": (("eko", {"ak": 160}), ("koro", {"kar": 40}), ("kayitoda", {"yer": "Tabak", "kar": 35, "alt": 200})),
    "Eski radyo": (("bozma", {"tur": "Lamba", "guc": 25, "duz": -11}), ("kayitoda", {"yer": "Radyo", "kar": 100}), ("genislik", {"gen": 0})),
    "Ana çıkış": (("eko", {"ak": 28}), ("cokbant", {"aoran": 2, "ooran": 2, "uoran": 2, "aesik": -18, "oesik": -18, "uesik": -22, "akaz": 3, "okaz": 3, "ukaz": 3}), ("parlat", {"guc": 20}), ("sinir", {"kaz": 3}))}


def adi(e):
    """Efektin ekrandaki adı; VST3'te eklentinin adı."""
    return e["ayar"].get("ad") or EFEKTLER[e["tur"]].AD


def efektler(v):
    """Projedeki bütün efektler, modüllerin içindekilerle: (mikser izi, efekt)."""
    for i, m in enumerate(v["mikser"]):
        for e in m["efekt"]:
            yield i, e
            for k in e["ayar"]["graf"]["kutu"] if e["tur"] == "modul" else ():
                if k["tur"] in EFEKTLER:
                    yield i, k


def varsayilan(tur):
    return {a[0]: a[-1] for a in EFEKTLER[tur].AYARLAR}
