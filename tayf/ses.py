# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Ses işlemenin temelleri: dalga, zarf, süzgeç, perde değiştirme, WAV okuma ve yazma. Arayüzü bilmez.

Sesler float32 dizidir: tek kanal (n,), iki kanal (2, n). 1.0 tam düzeydir.
"""
import struct
from functools import lru_cache
from pathlib import Path

import numpy as np

import calisma
import dosya

HIZ = 44100   # saniyedeki örnek sayısı
BLOK = 512    # motorun bir seferde ürettiği örnek; 11,6 ms


def hz(perde):
    """MIDI perdesinin sıklığı; 69 = La 440 Hz."""
    return 440.0 * 2 ** ((perde - 69) / 12)


def db(v):
    return 10 ** (v / 20)


def sure(v):
    """0-100 arası süre ayarı -> saniye. Küçük değerlerde ince, büyüklerde kaba: 10 -> 8 ms, 50 -> 1 sn, 100 -> 8 sn."""
    return (v / 100) ** 3 * 8


def siklik(v):
    """0-100 arası süzgeç ayarı -> Hz (20 - 20000)."""
    return 20 * 1000 ** (np.asarray(v) / 100)


def zarf(tut, a, d, s, r, us=5.0):
    """Düzey zarfı. tut: tuşun basılı kaldığı örnek; a, d, r saniye; s 0-1. Bırakınca o anki düzeyden söner."""
    na, nd, nr = max(int(a * HIZ), 24), max(int(d * HIZ), 1), max(int(r * HIZ), 220)
    t = np.arange(tut, dtype=np.float32)
    z = np.where(t < na, t / na, s + (1 - s) * np.exp(-us * np.maximum(t - na, 0) / nd))
    son = z[-1] if tut else 0.0
    u = np.arange(nr, dtype=np.float32) / nr
    return np.concatenate([z, son * np.exp(-us * u) * (1 - u)]).astype(np.float32)


# --- dalgalar ---

DALGALAR = ("Sinüs", "Üçgen", "Testere", "Kare", "Dar darbe")


@lru_cache(64)
def harmonikler(dalga, n):
    """Dalganın 1..n harmoniklerinin genliği."""
    k = np.arange(1, n + 1)
    tek = k % 2 == 1
    return {"Sinüs": lambda: (k == 1) * 1.0,
            "Üçgen": lambda: np.where(tek, (-1.0) ** (k // 2) / k ** 2, 0) * 0.81,
            "Testere": lambda: 0.55 / k,
            "Kare": lambda: np.where(tek, 0.9 / k, 0),
            "Dar darbe": lambda: np.sin(np.pi * k * 0.18) / k * 0.8}[dalga]()


def suzgec_yanit(tur, f, kesim, rez, kat=2):
    """Süzgecin f sıklıklarındaki karmaşık yanıtı. kat: 12 dB'lik kaç basamak."""
    w = 1j * f / np.maximum(kesim, 10)
    q = 0.707 * 24 ** rez
    payda = 1 + w / q + w * w
    pay = {"Alçak geçiren": 1, "Yüksek geçiren": w * w, "Bant geçiren": w / q, "Çentik": 1 + w * w}[tur]
    y = pay / payda
    if kat == 2 and tur in ("Alçak geçiren", "Yüksek geçiren"):
        y = y * (pay / (1 + w / 0.707 + w * w))
    return y


def tonlu(genlik, sik, n, evre=0.0, adim=256):
    """Harmonikleri zamanla değişen ton. genlik: (kare, harmonik); her kare `adim` örnek sürer. sik: Hz, sayı ya da örnek başına dizi.
    Her kare için bir dalga tablosu kurulur ve komşu tablolar arasında geçilir; süzgeç harmoniklere uygulandığı için tizler katlanmaz."""
    k = genlik.shape[1]
    T = 256
    while T < 4 * k and T < 2048:
        T *= 2
    tayf = np.zeros((len(genlik), T // 2 + 1), np.complex64)
    k = min(k, T // 2 - 1)
    tayf[:, 1:k + 1] = -1j * genlik[:, :k] * (T / 2)
    tablo = np.empty((len(genlik), T + 1), np.float32)
    tablo[:, :T] = np.fft.irfft(tayf, T, axis=1)
    tablo[:, T] = tablo[:, 0]
    faz = np.arange(n) * (sik / HIZ) if np.isscalar(sik) else np.cumsum(sik[:n] / HIZ)
    faz = (faz + evre) % 1.0 * T
    i = faz.astype(np.int32)
    f = (faz - i).astype(np.float32)
    duz = tablo.ravel()

    def oku(kare):
        y = kare * (T + 1) + i
        a = duz[y]
        return a + (duz[y + 1] - a) * f
    if len(genlik) == 1:
        return oku(0)
    z = np.arange(n, dtype=np.float32) / adim
    j = np.minimum(z.astype(np.int32), len(genlik) - 1)
    g = z - j
    a = oku(j)
    return a + (oku(np.minimum(j + 1, len(genlik) - 1)) - a) * np.clip(g, 0, 1)


@lru_cache(16)
def gurultu(n, tohum=7):
    """Her açılışta aynı çıkan beyaz gürültü."""
    g = np.random.default_rng(tohum).standard_normal(n).astype(np.float32) * 0.33
    g.flags.writeable = False
    return g


def bantla(x, yanit):
    """Sesi, sıklığa göre yanıt veren işlevden geçirir (sabit süzgeç, tamamı bir kerede)."""
    n = x.shape[-1]
    m = _hizli(n + 2048)
    return np.fft.irfft(np.fft.rfft(x, m) * yanit(np.fft.rfftfreq(m, 1 / HIZ)), m)[..., :n].astype(np.float32)


def _hizli(n):
    m = 1
    while m < n:
        m *= 2
    return m * 3 // 4 if m * 3 // 4 >= n else m


def kare_suz(x, yanitlar, adim=256):
    """Zamanla değişen süzgeç: her `adim` örnekte bir yanıt (kare, 2*adim+1 sıklık)."""
    n, W = len(x), adim * 4
    p = np.sin(np.pi * (np.arange(W) + 0.5) / W).astype(np.float32)
    kare = n // adim + 5
    y = np.zeros((kare + 4) * adim, np.float32)
    y[3 * adim:3 * adim + n] = x
    k = np.lib.stride_tricks.sliding_window_view(y, W)[::adim][:kare] * p
    s = yanitlar[np.clip(np.arange(kare) - 1, 0, len(yanitlar) - 1)]
    k = np.fft.irfft(np.fft.rfft(k, axis=1) * s, W, axis=1).astype(np.float32) * p * 0.5
    c = np.zeros((kare + 4) * adim, np.float32)
    for j in range(4):  # üst üste binen pencereler dörtte bir kayar
        c[j * adim:(j + kare) * adim] += k[:, j * adim:(j + 1) * adim].ravel()
    return c[3 * adim:3 * adim + n]


def hizlandir(x, oran, n=None):
    """Sesi `oran` hızında okur (2 = bir oktav tiz, yarı süre). Dört noktalı eğriyle ara değer bulur."""
    m = x.shape[-1]
    n = int((m - 1) / oran) + 1 if n is None else n
    return yerden(x, np.arange(n) * oran)


def yerden(x, t):
    """Sesin t (örnek, kesirli olabilir) yerlerindeki değerleri."""
    m = x.shape[-1]
    i = t.astype(np.int64)
    f = (t - i).astype(np.float32)
    y = np.concatenate([x[..., :1], x, np.zeros(x.shape[:-1] + (3,), np.float32)], -1)
    i = np.minimum(i, m)
    a, b, c, d = (y[..., i + j] for j in range(4))
    return (b + 0.5 * f * (c - a + f * (2 * a - 5 * b + 4 * c - d + f * (3 * (b - c) + d - a)))).astype(np.float32)


def perde(x, az=30.0, cok=2200.0):
    """Tek sesin sıklığı (Hz); belirgin bir perde yoksa None. x: tek kanal, en az 4096 örnek."""
    x = x.astype(np.float64) - x.mean()
    n = len(x)
    if np.sqrt((x ** 2).mean()) < 1e-3:
        return None
    W = 2 ** int(np.ceil(np.log2(2 * n)))
    r = np.fft.irfft(np.abs(np.fft.rfft(x, W)) ** 2)[:n // 2]
    k = np.concatenate([[0], np.cumsum(x ** 2)])
    j = np.arange(n // 2)
    m = k[n - j] + k[n] - k[j]
    d = 2 * r / np.maximum(m, 1e-12)  # 1: o kadar kayınca kendisiyle aynı
    ilk = np.flatnonzero(d < 0)
    if not len(ilk):
        return None
    d[:max(ilk[0], int(HIZ / cok))] = 0
    d[int(HIZ / az):] = 0
    tepe = np.flatnonzero((d[1:-1] > d[:-2]) & (d[1:-1] >= d[2:]) & (d[1:-1] > 0)) + 1
    if not len(tepe) or d[tepe].max() < 0.8:
        return None
    i = tepe[d[tepe] > 0.93 * d[tepe].max()][0]  # en yükseğe yakın ilk tepe: bir oktav altına düşmesin
    a, b, c = d[i - 1:i + 2]
    return float(HIZ / (i + 0.5 * (a - c) / (a - 2 * b + c)))


def ikili(x):
    return np.stack([x, x]) if x.ndim == 1 else x


def yay(sol_sag, pan):
    """Sesi sola ya da sağa kaydırmanın kazançları. pan -1..1; ortada ikisi de 1."""
    a = (pan + 1) * np.pi / 4
    return np.float32([np.cos(a), np.sin(a)]) * np.float32(2 ** 0.5) * sol_sag


# --- WAV ---

def wav_oku(yol):
    """WAV dosyasını (2, n) float32 ve HIZ'a çevirir; 8, 16, 24, 32 bit ve kayan noktalı."""
    b = yol.read() if hasattr(yol, "read") else Path(yol).read_bytes()
    if b[:4] != b"RIFF" or b[8:12] != b"WAVE":
        raise ValueError("Bu dosya WAV değil.")
    i, bicim, veri = 12, None, None
    while i + 8 <= len(b):
        ad, n = b[i:i + 4], struct.unpack("<I", b[i + 4:i + 8])[0]
        if ad == b"fmt ":
            if n < 16 or len(b) < i + 24:
                raise ValueError("WAV dosyası bozuk.")
            tur, kanal, hiz, _, _, bit = struct.unpack("<HHIIHH", b[i + 8:i + 24])
            if tur == 0xFFFE and n >= 26 and len(b) >= i + 34:
                tur = struct.unpack("<H", b[i + 32:i + 34])[0]
            bicim = tur, kanal, hiz, bit
        elif ad == b"data":
            veri = b[i + 8:i + 8 + n]
            break
        i += 8 + n + n % 2
    if not bicim or veri is None:
        raise ValueError("WAV dosyası bozuk.")
    tur, kanal, hiz, bit = bicim
    if not kanal or not hiz or (tur, bit) not in ((1, 8), (1, 16), (1, 24), (1, 32), (3, 32), (3, 64)):
        raise ValueError(f"Bu WAV türü desteklenmiyor (tür {tur}, {bit} bit).")
    veri = veri[:len(veri) // (kanal * bit // 8) * (kanal * bit // 8)]
    if tur == 3:
        x = np.frombuffer(veri, f"<f{bit // 8}").astype(np.float32)
    elif bit == 8:
        x = (np.frombuffer(veri, np.uint8).astype(np.float32) - 128) / 128
    elif bit == 24:
        a = np.frombuffer(veri, np.uint8).reshape(-1, 3).astype(np.int32)
        x = ((a[:, 0] << 8 | a[:, 1] << 16 | a[:, 2] << 24) / 2 ** 31).astype(np.float32)
    else:
        x = (np.frombuffer(veri, f"<i{bit // 8}") / 2 ** (bit - 1)).astype(np.float32)
    x = np.nan_to_num(x.reshape(-1, kanal).T)
    x = np.stack([x[0], x[min(1, kanal - 1)]])
    if not x.shape[1]:
        raise ValueError("WAV dosyasında ses yok.")
    if hiz != HIZ and x.shape[1] * HIZ / hiz > EN_UZUN:  # çok düşük hız yazan bozuk dosya belleği doldurmasın
        raise ValueError("Ses 20 dakikadan uzun.")
    return x if hiz == HIZ else hizlandir(x, hiz / HIZ)


def wav_bayt(x, bit=16):
    """(2, n) sesin WAV baytları. bit: 16, 24 ya da 32 (kayan noktalı)."""
    x = np.asarray(x, np.float32)
    if bit == 32:
        v, tur = x.T.astype("<f4").tobytes(), 3
    else:
        x = np.clip(x, -1, 1).T.astype(np.float64)
        if bit == 16:  # titretme: çok kısık sesler basamak basamak duyulmasın
            r = np.random.default_rng(1)
            v, tur = np.clip(np.round(x * 32767 + r.random(x.shape) - r.random(x.shape)), -32768, 32767).astype("<i2").tobytes(), 1
        else:
            v, tur = np.round(x * 8388607).astype("<i4").tobytes(), 1
            v = np.frombuffer(v, np.uint8).reshape(-1, 4)[:, :3].tobytes()
    k = x.shape[1] if bit != 32 else x.shape[0]
    bas = struct.pack("<4sHHIIHH", b"", tur, k, HIZ, HIZ * k * bit // 8, k * bit // 8, bit)[4:]
    return b"RIFF" + struct.pack("<I", 36 + len(v)) + b"WAVEfmt " + struct.pack("<I", 16) + bas + b"data" + struct.pack("<I", len(v)) + v


def wav_yaz(yol, x, bit=16):
    dosya.bayt_yaz(yol, wav_bayt(x, bit))


# --- öbür biçimler ---

ACILAN = (".wav", ".mp3", ".flac", ".ogg", ".aif", ".aiff")
KAYIT = {"WAV, 16 bit": (".wav", 16), "WAV, 24 bit": (".wav", 24), "WAV, 32 bit kayan noktalı": (".wav", 32),
         "MP3, 320 kbit/sn": (".mp3", 320), "MP3, 192 kbit/sn": (".mp3", 192), "FLAC, kayıpsız": (".flac", None), "OGG": (".ogg", None)}
EN_UZUN = 20 * 60 * HIZ


def _ses_dosyasi():
    if not calisma.HAZIR:
        raise ValueError("MP3, FLAC ve OGG bu bilgisayarda açılamıyor. WAV kullanabilirsin.")
    from pedalboard.io import AudioFile
    return AudioFile


def oku(yol):
    """Ses dosyasını (2, n) float32 olarak açar."""
    yol = Path(yol)
    if yol.suffix.lower() == ".wav":
        x = wav_oku(yol)
    else:
        AudioFile = _ses_dosyasi()
        with AudioFile(str(yol)) as f:
            x, h = f.read(min(f.frames, int(EN_UZUN * f.samplerate / HIZ))), f.samplerate
        if not x.shape[1]:
            raise ValueError("Dosyada ses yok.")
        x = np.stack([x[0], x[min(1, len(x) - 1)]])
        x = x if h == HIZ else hizlandir(x, h / HIZ)
    if x.shape[1] > EN_UZUN:
        raise ValueError("Ses 20 dakikadan uzun.")
    return x


def yaz(yol, x, bicim):
    """bicim: KAYIT'taki ad."""
    uz, kalite = KAYIT[bicim]
    if uz == ".wav":
        return wav_yaz(yol, x, kalite)
    AudioFile = _ses_dosyasi()
    gecici = Path(f"{yol}.tmp{uz}")  # biçimi uzantıdan anlıyor
    try:
        with AudioFile(str(gecici), "w", HIZ, 2, **({"quality": kalite} if kalite else {}), **({"bit_depth": 24} if uz == ".flac" else {})) as f:
            f.write(np.clip(x, -1, 1))
        gecici.replace(yol)
    finally:
        gecici.unlink(missing_ok=True)
