# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Çok kayıtlı çalgılar: perde ve güç bölgeleri, SoundFont (SF2) ve SFZ okuma. Arayüzü bilmez.

Bir çalgının bütün kayıtları uç uca eklenip tek ses olarak durur; bölgeler o sesin içindeki yerleri gösterir. Böylece proje dosyası,
ses işlemi ve kayıt listesi çok kayıtlı çalgıyı tek ses dosyası gibi görür. Bölge, ALANLAR sırasındaki sayılardır.
"""
import re
import struct
from pathlib import Path

import numpy as np

import ses
from ses import HIZ

# alt-ust: perde aralığı; galt-gust: güç aralığı; kok: kaydın perdesi (kesirli); iz: perdeyi izler; yer, boy: seste nerede (örnek)
# db, ds: tuş basılıyken dönen bölüm, yere göre (dönmüyorsa -1); duzey dB; pan -100..100; sira, say: aynı sesin kaçıncı çeşidi, kaç çeşit
# sonum: tuş basılıyken sönme süresi (sn, 0 sönmez); tutma: söndüğü düzey 0-1; r: bırakış (sn); kesim: süzgeç (Hz, 0 yok); grup: birbirini kesenler
ALANLAR = {"alt": 0, "ust": 127, "galt": 0, "gust": 127, "kok": 60.0, "iz": 1, "yer": 0, "boy": 0, "db": -1, "ds": -1, "duzey": 0.0, "pan": 0.0,
           "sira": 0, "say": 1, "sonum": 0.0, "tutma": 1.0, "r": 0.15, "kesim": 0, "grup": 0}
SINIR = {"alt": (0, 127), "ust": (0, 127), "galt": (0, 127), "gust": (0, 127), "kok": (-60, 200), "iz": (0, 1), "yer": (0, 1e9), "boy": (1, 1e9), "db": (-1, 1e9), "ds": (-1, 1e9),
         "duzey": (-100, 24), "pan": (-100, 100), "sira": (0, 99), "say": (1, 100), "sonum": (0, 100), "tutma": (0, 1), "r": (0, 20), "kesim": (0, 20000), "grup": (0, 999)}
A = {ad: i for i, ad in enumerate(ALANLAR)}
EN_COK = 600                 # bölge
EN_UZUN = 180 * HIZ          # bir çalgının bütün kayıtları
PARCA = 8 * HIZ              # dönmeyen tek kayıt


def bolge(**a):
    return tuple({**ALANLAR, **a}.values())


def denetle(l):
    """Dosyadan gelen bölgeleri doğrular."""
    if len(l) > EN_COK:
        raise ValueError("çok bölge")
    c = []
    for b in l:
        if len(b) != len(ALANLAR):
            raise ValueError("bölge")
        for ad, x in zip(ALANLAR, b):
            if type(x) not in (int, float) or not SINIR[ad][0] <= x <= SINIR[ad][1]:
                raise ValueError(ad)
        c.append(list(b))
    return c


def sec(bolgeler, perde, guc=100, no=0):
    """Bu perde ve güçte çalacak bölgelerin sıra numaraları. no: çeşitler arasında gezdiren sayı.
    Perdenin bölgesi yoksa en yakındaki, gücün katmanı yoksa en yakın katman çalar."""
    if not bolgeler:
        return ()
    alt, ust, galt, gust = A["alt"], A["ust"], A["galt"], A["gust"]
    uzak = [max(b[alt] - perde, perde - b[ust], 0) for b in bolgeler]
    yakin = min(uzak)
    l = [i for i, u in enumerate(uzak) if u == yakin]
    fark = {i: max(bolgeler[i][galt] - guc, guc - bolgeler[i][gust], 0) for i in l}
    en_az = min(fark.values())
    l = [i for i in l if fark[i] == en_az]
    cesit = {b[A["sira"]] for b in (bolgeler[i] for i in l) if b[A["say"]] > 1}
    if len(cesit) > 1:
        s = sorted(cesit)[no % len(cesit)]
        l = [i for i in l if bolgeler[i][A["say"]] < 2 or bolgeler[i][A["sira"]] == s]
    return tuple(l[:8])


def cal(x, bolgeler, secili, perde, tut, perde_ek=0.0, r_kat=1.0):
    """Seçili bölgelerin toplamı: (2, n). perde_ek: yarım ses; r_kat: bırakışın katı."""
    c = np.zeros((2, 64), np.float32)
    for i in secili:
        b = dict(zip(ALANLAR, bolgeler[i]))
        kayit = x[:, b["yer"]:b["yer"] + b["boy"]]
        if not kayit.shape[1]:
            continue
        oran = 2 ** (((perde - b["kok"] if b["iz"] else 0) + perde_ek) / 12)
        r = max(int(b["r"] * r_kat * HIZ), 300)
        donen = 0 <= b["db"] < b["ds"] - 8 and b["ds"] <= b["boy"]
        n = tut + r if donen else min(tut + r, int((b["boy"] - 1) / oran) + 1)
        t = np.arange(n) * oran
        if donen:
            t = np.where(t < b["ds"], t, b["db"] + (t - b["db"]) % (b["ds"] - b["db"]))
        if kayit.dtype == np.int16:  # programla gelen kayıtlar bellekte 16 bit durur, yalnız çalan yeri çevrilir
            kayit = kayit[:, :int(t.max()) + 4] / np.float32(32768)
        y = ses.yerden(kayit, t)
        if b["kesim"]:
            y = ses.bantla(y, lambda f: ses.suzgec_yanit("Alçak geçiren", f, b["kesim"], 0, 1))
        z = np.ones(n, np.float32)
        if b["sonum"]:
            z = b["tutma"] + (1 - b["tutma"]) * np.exp(-5 * np.arange(n, dtype=np.float32) / HIZ / b["sonum"])
        if n > tut:
            u = np.arange(n - tut, dtype=np.float32) / r
            z[tut:] *= np.exp(-5 * u) * (1 - u)
        m = min(n, 96)
        z[n - m:] *= np.linspace(1, 0, m)
        z[:8] *= np.linspace(0, 1, 8)[:n]
        y = y * z * (ses.yay(ses.db(b["duzey"]), b["pan"] / 100)[:, None])
        if y.shape[1] > c.shape[1]:
            c, y = y.astype(np.float32), c
        c[:, :y.shape[1]] += y
    return c


# --- toplama ---

class _Topla:
    """Kayıtları uç uca ekler; aynı kaydı iki bölge kullanıyorsa bir kez koyar."""

    def __init__(self):
        self.l, self.n, self.yer = [], 0, {}

    def koy(self, anahtar, x):
        if anahtar not in self.yer:
            self.yer[anahtar] = self.n, x.shape[1]
            self.l.append(x)
            self.n += x.shape[1]
        return self.yer[anahtar]


def _bitir(bolgeler, oku):
    """bolgeler: [(sözlük, kaydın anahtarı)]; oku(anahtar) -> (2, n). Sığmazsa güç katmanları azaltılır."""
    if not bolgeler:
        raise ValueError("Bu çalgıda çalınacak kayıt yok.")
    for deneme in range(2):
        t, c = _Topla(), []
        for b, anahtar in bolgeler:
            x = oku(anahtar)
            if b.get("db", -1) < 0 or not b["db"] < b["ds"] <= x.shape[1]:
                b.update(db=-1, ds=-1)
                x = x[:, :PARCA]
            if not x.shape[1]:
                continue
            b["yer"], b["boy"] = t.koy(anahtar, x)
            c.append(bolge(**b))
            if t.n > EN_UZUN:
                break
        else:
            if not c:
                break
            if len(c) > EN_COK:
                raise ValueError("Bu çalgıda çok fazla kayıt var.")
            return np.concatenate(t.l, 1), denetle(c)
        bolgeler = [({**b, "galt": 0, "gust": 127, "sira": 0, "say": 1}, k) for b, k in bolgeler if b.get("galt", 0) <= 100 <= b.get("gust", 127) and not b.get("sira")]
    raise ValueError("Bu çalgının kayıtları çok uzun (en çok 3 dakika).")


# --- SoundFont ---

class SF2:
    """SoundFont 2 dosyası. hazirlar: [(banka, sıra, ad)]"""

    def __init__(self, yol):
        d = Path(yol).read_bytes()
        if d[:4] != b"RIFF" or d[8:12] != b"sfbk":
            raise ValueError("Bu dosya SoundFont (SF2) değil.")
        p, i = {}, 12
        while i + 8 <= len(d):
            ad, n = d[i:i + 4], struct.unpack_from("<I", d, i + 4)[0]
            if ad == b"LIST":
                j, son = i + 12, min(i + 8 + n, len(d))
                while j + 8 <= son:
                    m = struct.unpack_from("<I", d, j + 4)[0]
                    p[d[j:j + 4].decode("latin1")] = (j + 8, m)
                    j += 8 + m + m % 2
            i += 8 + n + n % 2
        if "smpl" not in p or not {"phdr", "pbag", "pgen", "inst", "ibag", "igen", "shdr"} <= set(p):
            raise ValueError("SoundFont dosyası bozuk.")

        def tablo(ad, bicim):
            b, n = p[ad]
            boy = struct.calcsize(bicim)
            return [struct.unpack_from(bicim, d, b + k * boy) for k in range(n // boy)]
        b, n = p["smpl"]
        self.ses = np.frombuffer(d, "<i2", min(n, len(d) - b) // 2, b)
        self.pbag, self.pgen = tablo("pbag", "<HH"), tablo("pgen", "<Hh")
        self.ibag, self.igen = tablo("ibag", "<HH"), tablo("igen", "<Hh")
        self.inst, self.shdr = tablo("inst", "<20sH"), tablo("shdr", "<20sIIIIIBbHH")
        self.phdr = tablo("phdr", "<20sHHHIII")
        ad = lambda b: b.split(b"\0")[0].decode("latin1").strip()  # noqa: E731
        self.hazirlar = [(x[2], x[1], ad(x[0]) or f"Çalgı {x[1]}", k) for k, x in enumerate(self.phdr[:-1])]
        self.hazirlar.sort()
        if any(x[9] & 0x10 for x in self.shdr):
            raise ValueError("Sıkıştırılmış SoundFont (SF3) desteklenmiyor. SF2 kullanabilirsin.")

    @staticmethod
    def _bolumler(bag, gen, b, s, son):
        """Bir çalgının bölgeleri: [{ayar: değer}]; son ayarı (41 ya da 53) olmayan ilk bölge genel ayardır."""
        genel, l = {}, []
        for i in range(b, s):
            g = {k: v for k, v in gen[bag[i][0]:bag[i + 1][0]]}
            if son in g:
                l.append({**genel, **g})
            elif i == b:
                genel = g
        return l

    @staticmethod
    def _aralik(g, k):
        v = g.get(k, 127 << 8) & 0xFFFF
        return v & 255, v >> 8

    def al(self, k):
        """Hazır çalgı -> (ses, bölgeler)."""
        l = []
        sn = lambda v: 2 ** (v / 1200)  # noqa: E731
        for pg in self._bolumler(self.pbag, self.pgen, self.phdr[k][3], self.phdr[k + 1][3], 41):
            no = pg[41]
            for g in self._bolumler(self.ibag, self.igen, self.inst[no][1], self.inst[no + 1][1], 53):
                (a1, u1), (a2, u2) = self._aralik(pg, 43), self._aralik(g, 43)
                (g1, h1), (g2, h2) = self._aralik(pg, 44), self._aralik(g, 44)
                alt, ust, galt, gust = max(a1, a2), min(u1, u2, 127), max(g1, g2), min(h1, h2, 127)
                s = self.shdr[g[53]]
                if alt > ust or galt > gust or s[9] & 0x8000:
                    continue
                t = lambda no, ilk=0: g.get(no, ilk) + pg.get(no, 0)  # noqa: E731, B023
                b = max(s[1] + g.get(0, 0) + 32768 * g.get(4, 0), 0)
                e = min(s[2] + g.get(1, 0) + 32768 * g.get(12, 0), len(self.ses))
                if e - b < 8 or not s[5]:
                    continue
                kok = g[58] if g.get(58, -1) >= 0 else s[6] if s[6] < 128 else 60
                iz = g.get(56, 100) > 0
                kok -= t(51) + (t(52) + s[7]) / 100 + (12 * np.log2(s[5] / HIZ) if iz else 0)
                kesim = 8.176 * sn(t(8, 13500))
                tutma = 10 ** (-min(max(t(37), 0), 1440) / 200)
                a = {"alt": alt, "ust": ust, "galt": galt, "gust": gust, "kok": round(min(max(float(kok), -60), 200), 4), "iz": int(iz), "duzey": -round(min(max(t(48), 0), 1440) * 0.04, 2),
                     "pan": min(max(t(17) / 5, -100), 100), "r": round(min(sn(t(38, -12000)) * 0.6, 20), 4), "kesim": int(kesim) if kesim < 12000 else 0, "grup": max(g.get(57, 0), 0)}
                if tutma < 0.99:
                    a.update(sonum=round(min(max(sn(t(36, -12000)) * 0.55, 0.01), 100), 4), tutma=round(tutma, 5))
                if g.get(54, 0) & 1:
                    a.update(db=s[3] + g.get(2, 0) + 32768 * g.get(45, 0) - b, ds=s[4] + g.get(3, 0) + 32768 * g.get(50, 0) - b)
                l.append((a, (b, e, 0 if iz else s[5])))
        return _bitir(l, self._oku)

    def _oku(self, k):
        b, e, h = k
        x = self.ses[b:e].astype(np.float32) / 32768
        if h and h != HIZ:
            x = ses.hizlandir(x, h / HIZ)
        return ses.ikili(x)


# --- SFZ ---

_NOTA = {"c": 0, "d": 2, "e": 4, "f": 5, "g": 7, "a": 9, "b": 11}


def _perde(s):
    m = re.fullmatch(r"([a-g])([#b]?)(-?\d+)", s.strip().lower())
    return _NOTA[m[1]] + {"#": 1, "b": -1, "": 0}[m[2]] + 12 * (int(m[3]) + 1) if m else int(float(s))


def _sfz_metin(yol, derin=0):
    m = Path(yol).read_text("utf-8", "replace")
    m = re.sub(r"/\*.*?\*/", "", m, flags=re.S)
    m = re.sub(r"//[^\n]*", "", m)
    return re.sub(r'#include\s+"([^"]+)"', lambda x: _sfz_metin(yol.parent / x[1].replace("\\", "/"), derin + 1) if derin < 5 else "", m)


def _dosya_bul(yol):
    """Büyük küçük harf ayırmadan bulur; SFZ dosyaları çoğu kez Windows'ta yazılmıştır."""
    if yol.is_file():
        return yol
    if yol.parent.is_dir():
        return next((x for x in yol.parent.iterdir() if x.name.lower() == yol.name.lower()), None)


def sfz_oku(yol):
    """SFZ dosyası -> (ses, bölgeler)."""
    yol = Path(yol)
    m = _sfz_metin(yol)
    for ad, x in re.findall(r"#define\s+(\$\w+)\s+(\S+)", m):
        m = m.replace(ad, x)
    m = re.sub(r"#define[^\n]*", "", m)
    kat, l, klasor = {"global": {}, "master": {}, "group": {}}, [], ""
    for baslik, govde in re.findall(r"<(\w+)>([^<]*)", m):
        a = {k: v.strip() for k, v in re.findall(r"(\w+)=(.*?)(?=\s+\w+=|\s*\n|\s*$)", govde, re.S)}
        if "key" in a:
            a = {"lokey": a["key"], "hikey": a["key"], "pitch_keycenter": a["key"], **a}
        if baslik == "control":
            klasor = a.get("default_path", klasor)
        elif baslik in kat:
            kat[baslik] = a
            for alt in ("master", "group")[("global", "master", "group").index(baslik):]:
                kat[alt] = {}
        elif baslik == "region":
            l.append({**kat["global"], **kat["master"], **kat["group"], **a, "_klasor": klasor})
    kayitlar, c = {}, []
    s = lambda a, k, ilk=0.0: float(a.get(k, ilk))  # noqa: E731
    for a in l:
        if not a.get("sample") or a["sample"].startswith("*") or a.get("trigger", "attack") not in ("attack", "first") or s(a, "locc64") > 0:
            continue
        d = _dosya_bul(yol.parent / (a["_klasor"] + a["sample"]).replace("\\", "/"))
        if not d:
            continue
        alt, ust = _perde(a.get("lokey", "0")), _perde(a.get("hikey", "127"))
        if ust < 0:
            continue
        bas = int(s(a, "offset"))
        if (d, bas) not in kayitlar:
            kayitlar[d, bas] = ses.oku(d)[:, bas:]
        b = {"alt": max(alt, 0), "ust": min(ust, 127), "galt": int(s(a, "lovel", 0)), "gust": int(s(a, "hivel", 127)), "iz": int(s(a, "pitch_keytrack", 100) > 0),
             "kok": _perde(a.get("pitch_keycenter", "60")) - s(a, "transpose") - s(a, "tune", s(a, "pitch")) / 100, "duzey": min(max(s(a, "volume"), -100), 24),
             "pan": min(max(s(a, "pan"), -100), 100), "r": 20 if a.get("loop_mode") == "one_shot" else min(max(s(a, "ampeg_release", 0.15), 0.02), 20), "say": max(int(s(a, "seq_length", 1)), 1), "sira": max(int(s(a, "seq_position", 1)) - 1, 0),
             "grup": int(s(a, "group")) if s(a, "off_by") and s(a, "off_by") == s(a, "group") else 0}
        if a.get("loop_mode") in ("loop_continuous", "loop_sustain") and "loop_end" in a:
            b.update(db=int(s(a, "loop_start")) - bas, ds=int(s(a, "loop_end")) + 1 - bas)
        if "ampeg_sustain" in a and s(a, "ampeg_sustain") < 100:
            b.update(tutma=s(a, "ampeg_sustain") / 100, sonum=min(max(s(a, "ampeg_decay") * 1.2, 0.01), 100))
        c.append((b, (d, bas)))
    return _bitir(c, kayitlar.get)


# --- kayıtlardan kurma ---

def addan_perde(ad):
    """Dosya adındaki nota: "Gitar_C#3_f" -> 49. Yoksa None."""
    l = re.findall(r"(?<![A-Za-z])([A-Ga-g][#b]?-?\d)(?![0-9])", ad)
    return _perde(l[-1]) if l else None


def kur(kayitlar):
    """[(ad, ses)] -> (ses, bölgeler, adlardan mı). Notalar adlardan bulunur; aynı notanın kayıtları gürlüklerine göre güç katmanı olur."""
    perdeler = [addan_perde(ad) for ad, _ in kayitlar]
    bilinen = all(p is not None and 0 <= p <= 127 for p in perdeler)
    if not bilinen:
        perdeler = list(range(60, 60 + len(kayitlar)))
    gruplar = {}
    for i, p in enumerate(perdeler):
        gruplar.setdefault(p, []).append(i)
    l, s = [], sorted(gruplar)
    for j, p in enumerate(s):
        alt = 0 if not j else (s[j - 1] + p) // 2 + 1
        ust = 127 if j == len(s) - 1 else (p + s[j + 1]) // 2
        sira = sorted(gruplar[p], key=lambda i: float(np.abs(kayitlar[i][1]).max()))
        for k, i in enumerate(sira):
            tepe = max(float(np.abs(kayitlar[i][1]).max()), 1e-4)
            l.append(({"alt": alt, "ust": ust, "galt": 128 * k // len(sira), "gust": 128 * (k + 1) // len(sira) - 1, "kok": float(p), "r": 0.2,
                       "duzey": round(float(min(20 * np.log10(0.7 / tepe), 24)), 2)}, i))
    return *_bitir(l, lambda i: kayitlar[i][1]), bilinen
