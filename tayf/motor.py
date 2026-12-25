# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Müzik motoru: projeyi BLOK örneklik parçalar hâlinde sese çevirir. Çalma ve dışa aktarma aynı yoldan geçer.

Notalar çalgıdan bütün olarak bir kez alınır ve saklanır; parça üretirken yalnız toplanır. Ses aygıtına yazan iş parçacığı da buradadır.
"""
import random
import threading
import time
from bisect import bisect_left
from collections import OrderedDict, deque

import numpy as np
from PyQt5.QtCore import QEventLoop, QThread, pyqtSignal

import beste
import calgi
import otomasyon
import ses
import sesefekt
from beste import PPQ
from ses import BLOK, HIZ

SAKLA = 350_000_000   # saklanan notaların bayt sınırı
CANLI_TUT = 5 * HIZ   # klavyeden basılan nota en çok bu kadar sürer


def kazanc(v):
    """0-125 arası düzey ayarı -> çarpan; 80 = olduğu gibi."""
    return (v / 80) ** 2


class Depo:
    """Hesaplanmış notalar; sınır aşılınca en uzun süredir kullanılmayan atılır."""

    def __init__(self):
        self.d, self.boy, self.kilit = OrderedDict(), 0, threading.Lock()

    def al(self, k):
        with self.kilit:
            x = self.d.get(k)
            if x is not None:
                self.d.move_to_end(k)
            return x

    def koy(self, k, x):
        with self.kilit:
            if k not in self.d:
                self.d[k] = x
                self.boy += x.nbytes
                while self.boy > SAKLA and len(self.d) > 1:
                    self.boy -= self.d.popitem(False)[1].nbytes


class Plan:
    """Projenin çalmaya hazır özeti. Notalar değişmediyse öncekinden alınır."""

    def __init__(self, v, sarki, desen, ornekler, eski=None):
        self.v, self.sarki, self.desen, self.ornekler = v, sarki, desen, ornekler
        self.kanal = {}
        solo = any(k["solo"] for k in v["kanallar"])
        for k in v["kanallar"]:
            a = dict(k["ayar"])
            g = 0.0 if k["sessiz"] or solo and not k["solo"] else kazanc(k["duzey"])
            self.kanal[k["id"]] = (k["tur"], a, (k["tur"], tuple(a.items()), id(ornekler.get(a.get("ses")))), g * ses.yay(1, k["pan"] / 100), k["iz"], k["perde"],
                                   frozenset(x["id"] for x in v["kanallar"] if (k["kes"] if x is k else k.get("kesgrup") and k["kesgrup"] == x.get("kesgrup"))))
        self.katman = {k["id"]: k["katman"] for k in v["kanallar"] if k.get("katman")}
        if eski:
            self.olay, self.yer, self.son = eski.olay, eski.yer, eski.son
        else:
            d = beste.bul(v["desenler"], desen)
            self.olay = sorted(beste.sarki_olaylari(v) if sarki else beste.desen_olaylari(v, d))
            self.yer = [o[0] for o in self.olay]
            self.son = beste.sarki_sonu(v) if sarki else d["uzun"]
        self.olcu = beste.olcu(v, None if sarki else beste.bul(v["desenler"], desen))
        self.dongu = v["dongu"] if sarki else [0, self.son]
        self.sira = beste.sira(v)
        self.duyulan = self._duyulan(v)
        self.oto = otomasyon.Harita(v, sarki, desen)
        self.kapali = {k["id"] for k in v["kanallar"] if k["sessiz"] or solo and not k["solo"]}
        self.kazanc = {k["id"]: k for k in v["kanallar"] if k["id"] not in self.kapali and any(h[:2] == ("kanal", k["id"]) for h in self.oto.hedefler)}  # sesi otomasyonla değişenler

    def hiz(self, t):
        """t'de bir örneğin kaç vuruş ilerlettiği. Tempo değişimleri yalnız şarkıdadır."""
        return (beste.tempo(self.v, t) if self.sarki else self.v["tempo"]) * PPQ / 60 / HIZ

    @staticmethod
    def _duyulan(v):
        """Mikserde duyulacak izler. Yalnız çalınan izin gittiği ve beslendiği izler de açık kalır."""
        M = v["mikser"]
        n = range(len(M))
        solo = {i for i in n if i and M[i]["solo"]}
        if solo:
            ileri, geri = set(solo), set(solo)
            for _ in n:
                ileri |= {h for i in ileri for h in beste.baglar(v, i)}
                geri |= {i for i in n if set(beste.baglar(v, i)) & geri}
            acik = ileri | geri | {0}
        else:
            acik = set(n)
        return {i for i in acik if not M[i]["sessiz"]}

    def nota(self, depo, kanal, perde, tut, son=None, bekleme=False, bicem=(), hiz=1):
        """Notanın sesi; saklanmamışsa hesaplanır. son: {(kanal, perde): en son çalınanın anahtarı}.
        bekleme: yenisi arka planda hazırlanıyorsa aynı tuşun önceki sesiyle yetin."""
        tur, a, anahtar, _, _, kay, _ = self.kanal[kanal]
        perde = min(max(perde + kay, 0), 127)
        tut = 0 if tur in calgi.KISA or tur == "ornek" and a["tam"] == "Hayır" and a["don"] == "Hayır" else max(256, round(tut / 256) * 256)
        if bicem:
            vurus, fark, kay = bicem
            bicem = vurus, fark, round(kay / hiz / 256) * 256  # süre vuruştan örneğe
        k = anahtar, perde, tut, bicem
        x = depo.al(k)
        if x is None and bekleme:
            x = depo.al(son.get((kanal, perde)))
            if x is not None:
                return x
        if son is not None:
            son[kanal, perde] = k
        if x is None:
            x = calgi.uret(tur, a, perde, tut, self.ornekler, bicem)
            depo.koy(k, x)
        return x


class Ses:
    """Çalan bir nota. i: sıradaki örnek; eksiyse o kadar örnek sonra başlar."""
    __slots__ = ("x", "i", "kanal", "perde", "g", "sus", "sus_n", "canli")

    def __init__(self, x, i, kanal, perde, g, canli=False):
        self.x, self.i, self.kanal, self.perde, self.g, self.canli = x, i, kanal, perde, g, canli
        self.sus, self.sus_n = None, 0  # susmaya başlayacağı yer, sönme süresi


class Motor:
    def __init__(self):
        self.plan, self.depo, self.sesler = None, Depo(), []
        self.caliyor, self.tik, self.bitti = False, 0.0, False
        self.efekt = {}          # efektin no'su -> çalışan efekt
        self.istek = deque()     # öbür iş parçacıklarından gelen canlı notalar ve emirler
        self.tepe = np.zeros((1, 2), np.float32)
        self.kanal_tepe = {}
        self.metronom, self.durunca_sus = False, True
        self.oran, self.sessizlik = {}, {}
        self.oto, self.denetim, self.son_tepe = {}, otomasyon.Isleyici(), []  # {hedef: şu anki değeri}, denetçiler, izlerin önceki parçadaki tepesi
        self.mesgul, self.son, self.no = False, {}, 0  # notalar arka planda hazırlanıyor, nota()'daki son, çal/dur/git emirlerinin sayısı
        self.yuk = 0.0
        t = np.arange(1800) / HIZ
        self.tik_sesi = [(np.sin(2 * np.pi * f * t) * np.exp(-t * 160) * 0.35).astype(np.float32) for f in (1600, 1050)]
        self.tiklar, self.zar = [], random.Random()

    # --- arayüzden çağrılır ---

    def yukle(self, v, sarki, desen, ornekler, notalar=True):
        """Projenin son hâlini verir. notalar=False: yalnız düzey, efekt gibi ayarlar değişti."""
        e = self.plan
        ayni = e and not notalar and e.sarki == sarki and e.desen == desen
        yeni = Plan(v, sarki, desen, ornekler, e if ayni else None)
        for m in v["mikser"]:
            for x in m["efekt"]:
                self._efekt(x).hazirla(x["ayar"])  # uzun hesaplar (odanın yankısı gibi) çalmayı bekletmesin
        self.plan = yeni

    def _efekt(self, e):
        """Efektin çalışan hâli; geri alınıp başka efekt eklenince aynı no başka türe geçebilir."""
        sinif = sesefekt.EFEKTLER[e["tur"]]
        ef = self.efekt.get(e["id"])
        if type(ef) is not sinif:
            ef = sinif()
            ef.a, ef.tempo = e["ayar"], 120
            ef.isle(np.zeros((2, BLOK), np.float32), None)
            self.efekt[e["id"]] = ef
        return ef

    def cal(self, tik=None):
        self.istek.append(("cal", tik))

    def dur(self):
        self.istek.append(("dur",))

    def git(self, tik):
        self.istek.append(("git", tik))

    def bas(self, kanal, perde, guc=100, tut=CANLI_TUT):
        p = self.plan
        for k in (kanal, *p.katman.get(kanal, ())) if p else ():
            if k in p.kanal:
                self.istek.append(("bas", k, perde, guc, p.nota(self.depo, k, perde, tut)))

    def birak(self, kanal, perde):
        for k in (kanal, *self.plan.katman.get(kanal, ())) if self.plan else ():
            self.istek.append(("birak", k, perde))

    # --- ses iş parçacığında ---

    def canli(self):
        """Çalıyor ya da duyulan bir ses var; değilse iş parçacıkları seyrek uyanır."""
        return self.caliyor or bool(self.sesler or self.istek or self.oto) or max(self.son_tepe, default=0) > 1e-5

    def _istekler(self, p):
        while self.istek:
            ad, *a = self.istek.popleft()
            if ad == "cal":
                self.caliyor, self.bitti = True, False
                if a[0] is not None:
                    self.tik = a[0]
            elif ad == "dur":
                self.caliyor = False
                for s in self.sesler:
                    self._sustur(s, 0, 2000)
            elif ad == "git":
                self.tik = a[0]
                for s in self.sesler:
                    if not s.canli:
                        self._sustur(s, 0, 600)
            elif ad == "no":
                self.no = a[0]
            elif ad == "sustur":
                self.sesler = []
            elif ad == "bas" and a[0] in p.kanal:
                self._baslat(p, a[0], a[1], a[2], 0, 0, a[3], True)
            elif ad == "birak":
                for s in self.sesler:
                    if s.canli and s.kanal == a[0] and s.perde == a[1] and a[0] in p.kanal:
                        tur, ayar, *_ = p.kanal[a[0]]
                        if tur not in calgi.KISA:
                            self._sustur(s, 0, max(int(ses.sure(ayar.get("r", 20)) * HIZ), 600))

    @staticmethod
    def _sustur(s, n, sure):
        """n örnek sonra sönmeye başlar. Daha erken susacaksa dokunmaz."""
        yer = max(s.i, 0) + n
        if s.sus is None or yer < s.sus:
            s.sus, s.sus_n = yer, sure

    def _baslat(self, p, kanal, perde, guc, pan, n, x, canli=False):
        _, _, _, _, _, _, kes = p.kanal[kanal]
        if kes:
            for s in self.sesler:
                if s.kanal in kes and s.i > 0:  # birlikte başlayanlar birbirini kesmez
                    self._sustur(s, n, 220)
        self.denetim.basilan.add(kanal)
        self.sesler.append(Ses(x, -n, kanal, perde, (guc / 100) ** 1.5 * ses.yay(1, pan / 100), canli))

    def _notalar(self, p):
        """Bu parçada başlayan notaları başlatır, konumu ilerletir."""
        hiz = p.hiz(self.tik)
        kalan, n0 = BLOK * hiz, 0.0
        d = p.dongu
        if d and self.tik >= d[1]:
            self.tik = d[0]
        for _ in range(64):  # döngü çok kısaysa sonsuza kadar dönmesin
            son = min(self.tik + kalan, d[1] if d else 1e18)
            for i in range(bisect_left(p.yer, self.tik), len(p.yer)):
                b, u, kanal, perde, guc, pan, atla, bicem = p.olay[i]
                if b >= son:
                    break
                if kanal in p.kanal and (p.kanal[kanal][3].any() or kanal in p.kazanc) and not (atla and self.zar.random() * 100 < atla):
                    n = min(int(n0 + (b - self.tik) / hiz), BLOK - 1)
                    self._baslat(p, kanal, perde, guc, pan, n, p.nota(self.depo, kanal, perde, u / hiz, self.son, self.mesgul, bicem, hiz))
            if self.metronom:
                vurus, olcu = p.olcu
                for v in range(int(np.ceil(self.tik / vurus)), int(np.ceil(son / vurus))):
                    self.tiklar.append([-min(int(n0 + (v * vurus - self.tik) / hiz), BLOK - 1), self.tik_sesi[v * vurus % olcu > 0]])
            kalan -= son - self.tik
            n0 += (son - self.tik) / hiz
            self.tik = son
            if d and self.tik >= d[1]:
                self.tik = d[0]
            if kalan <= 1e-9:
                break
        if not d and self.tik >= p.son:
            self.caliyor, self.bitti = False, True

    def _yumusak(self, ad, v):
        """Çarpanın önceki parçadaki hâlinden şimdikine rampası."""
        e = self.oran.get(ad)
        self.oran[ad] = v
        if e is None or np.array_equal(e, v):
            return v[:, None]
        return np.linspace(e, v, BLOK, axis=1, dtype=np.float32)

    def uret(self):
        """Sıradaki parça: (2, BLOK) float32."""
        p = self.plan
        M = p.v["mikser"]
        self._istekler(p)
        basta = self.tik
        if self.caliyor:
            self._notalar(p)
        oto, ekler = {}, {}
        if p.oto:
            oto = self.denetim.isle(self, p.oto, basta if self.caliyor or self.bitti else None, p.hiz(basta))
            for (tur, no, ad), x in oto.items():
                ekler.setdefault((tur, no), {})[ad] = x
        self.oto = oto
        yol, tempo = [None] * len(M), beste.tempo(p.v, basta) if p.sarki else p.v["tempo"]
        kanallar = {}
        kalan = []
        for s in self.sesler:
            if s.kanal not in p.kanal:
                continue
            b = kanallar.get(s.kanal)
            if b is None:
                b = kanallar[s.kanal] = np.zeros((2, BLOK), np.float32)
            n0, i = max(-s.i, 0), max(s.i, 0)
            x = s.x[:, i:i + BLOK - n0]
            m = x.shape[1]
            if s.sus is not None and i + m > s.sus:
                z = np.clip(1 - (np.arange(i, i + m) - s.sus) / s.sus_n, 0, 1).astype(np.float32)
                x = x * (z * z)
            b[:, n0:n0 + m] += x * s.g[:, None]
            s.i = i + BLOK - n0
            if s.i < s.x.shape[1] and (s.sus is None or s.i < s.sus + s.sus_n):
                kalan.append(s)
        self.sesler = kalan
        for k, b in kanallar.items():
            _, _, _, g, iz, _, _ = p.kanal[k]
            if ("kanal", k) in ekler and k in p.kazanc:
                a = {**p.kazanc[k], **ekler["kanal", k]}
                g = kazanc(a["duzey"]) * ses.yay(1, a["pan"] / 100)
            b *= self._yumusak(("k", k), g)
            self.kanal_tepe[k] = max(self.kanal_tepe.get(k, 0), float(np.abs(b).max()))
            iz = iz if iz < len(M) else 0
            yol[iz] = b if yol[iz] is None else yol[iz] + b
        if len(self.tepe) != len(M):
            self.tepe = np.zeros((len(M), 2), np.float32)
        cikti = [None] * len(M)
        tepe = [0.0] * len(M)
        for i in p.sira:
            m, x = M[i], yol[i]
            if ("iz", i) in ekler:
                m = {**m, **ekler["iz", i]}
            if x is None:
                if self.sessizlik.get(i, 9999) > 850:  # en uzun yankıdan uzun süredir sessiz ya da sesi sönmüş: efektleri boşuna çalıştırma
                    continue
                self.sessizlik[i] += 1
                x = np.zeros((2, BLOK), np.float32)
            else:
                self.sessizlik[i] = 0
            for e in list(m["efekt"]):
                if e["acik"]:
                    ef = self._efekt(e)
                    ek = ekler.get(("efekt", e["id"]))
                    ef.a, ef.tempo = {**e["ayar"], **ek} if ek else e["ayar"], tempo
                    if e["tur"] == "titreme" and self.caliyor:
                        ef.yer = basta / PPQ
                    y = e["yan"]
                    x = ef.isle(x, None if not y or y == i or not ef.YAN or y >= len(M) else cikti[y] if cikti[y] is not None else np.zeros((2, BLOK), np.float32))
            if self.sessizlik[i] > 40 and np.abs(x).max() < 1e-5 and not any(e["tur"] == "yanki" for e in m["efekt"]):  # yankının tekrarları arasında uzun boşluk olabilir
                self.sessizlik[i] = 9999
            cikti[i] = x = x * self._yumusak(i, kazanc(m["duzey"]) * ses.yay(1, m["pan"] / 100) * np.float32(i in p.duyulan))
            y = np.abs(x).max(1)
            tepe[i] = y.max()
            np.maximum(self.tepe[i], y, out=self.tepe[i])
            for h, g in m["gonder"]:
                y = x * np.float32(kazanc(g * 0.8))
                yol[h] = y if yol[h] is None else yol[h] + y
            if i:
                h = m["cikis"]
                yol[h] = x if yol[h] is None else yol[h] + x
        self.son_tepe = tepe
        c = cikti[0] if cikti[0] is not None else np.zeros((2, BLOK), np.float32)
        if self.tiklar:
            c = c.copy()
            for t in self.tiklar:
                n0, i = max(-t[0], 0), max(t[0], 0)
                x = t[1][i:i + BLOK - n0]
                c[:, n0:n0 + len(x)] += x
                t[0] = i + BLOK - n0
            self.tiklar = [t for t in self.tiklar if t[0] < len(t[1])]
        return c


def dok(v, ornekler, sarki=True, desen=None, depo=None, ilerle=None, izler=None):
    """Projeyi baştan sona sese çevirir: (2, n). Sonunda yankılar sönene kadar, en çok 12 saniye bekler.
    ilerle(oran) False dönerse durur ve None verir. izler: yalnız bu mikser izi duyulsun."""
    m = Motor()
    m.depo, m.zar = depo or m.depo, random.Random(1)  # aynı şarkı hep aynı dosyayı versin
    v = {**v, "dongu": None}
    if izler is not None:
        v["mikser"] = [{**x, "solo": i == izler, "sessiz": x["sessiz"] and i != izler} for i, x in enumerate(v["mikser"])]
    m.yukle(v, sarki, desen, ornekler)
    m.plan.dongu = None
    if not m.plan.son:
        raise ValueError("Şarkı düzeni boş. Desenleri düzene yerleştir ya da yalnız deseni kaydet.")
    m.cal(0)
    c, i = [], 0
    toplam = (beste.saniye(v, m.plan.son) if sarki else m.plan.son / PPQ * 60 / v["tempo"]) * HIZ / BLOK
    while not m.bitti:
        c.append(m.uret())
        i += 1
        if ilerle and i % 40 == 0 and ilerle(min(i / toplam, 1)) is False:
            return None
    sessiz = 0
    for _ in range(12 * HIZ // BLOK):
        x = m.uret()
        c.append(x)
        sessiz = sessiz + 1 if np.abs(x).max() < 3e-4 else 0
        if sessiz > 40 and not m.sesler:
            c = c[:-sessiz + 2]
            break
    return np.concatenate(c, 1)


class Hazirlayici(threading.Thread):
    """Çalınacak notaları önceden hesaplar; motor onları beklemeden bulur."""

    def __init__(self, motor):
        super().__init__(daemon=True)
        self.m, self.uyan, self.kapan = motor, threading.Event(), False
        self.kanal = None  # klavyeden çalınacak kanal; orta tuşları boş kalınca hazırlanır
        self.start()

    def run(self):
        while True:
            self.uyan.wait()
            self.uyan.clear()
            if self.kapan:
                return
            p = self.m.plan
            if not p:
                continue
            i = bisect_left(p.yer, self.m.tik)  # önce sırası yakın olanlar
            gorulen = set()
            for b, u, kanal, perde, *_, bicem in p.olay[i:] + p.olay[:i]:
                if self.uyan.is_set() or self.kapan:
                    break  # proje değişti: yeni hâliyle baştan
                if kanal in p.kanal and (kanal, perde, u, bicem) not in gorulen:
                    gorulen.add((kanal, perde, u, bicem))
                    if self.m.depo.boy > SAKLA * 0.9:
                        break
                    try:
                        p.nota(self.m.depo, kanal, perde, u / p.hiz(b), bicem=bicem, hiz=p.hiz(b))
                    except Exception:  # noqa: BLE001  aynı hata çalarken görünür
                        break
                    time.sleep(0.001)
            if not self.uyan.is_set():
                self.m.mesgul = False
            for perde in range(60, 77):
                if self.uyan.is_set() or self.kapan or self.kanal not in p.kanal:
                    break
                p.nota(self.m.depo, self.kanal, perde, CANLI_TUT)
                time.sleep(0.004)

    def kapat(self):
        self.kapan = True
        self.uyan.set()
        self.join(3)


class Calar(QThread):
    """Motorun sesini aygıta yazar. Aygıt yoksa sessizce, gerçek zamanda ilerler; böylece ekran yine çalışır."""
    aygit_yok = pyqtSignal(str)
    hata = pyqtSignal(str)

    def __init__(self, motor, ebeveyn=None, ms=80):
        super().__init__(ebeveyn)
        self.m, self.ms, self.kapan, self.yeniden = motor, ms, False, False
        self.yazilan, self.bekleyen, self.iz, self.aygit = 0, 0, deque(maxlen=400), ""
        self.no = 0

    def duyulan(self):
        """Şu an kulağa gelen vuruş konumu ve onu başlatan emrin sayısı."""
        n = self.yazilan - self.bekleyen
        for y, tik, no in list(self.iz)[::-1]:
            if y <= n:
                return tik, no
        return self.m.tik, self.m.no

    def _ac(self):
        from PyQt5.QtMultimedia import QAudio, QAudioDeviceInfo, QAudioFormat, QAudioOutput
        b = QAudioFormat()
        b.setSampleRate(HIZ)
        b.setChannelCount(2)
        b.setSampleSize(16)
        b.setCodec("audio/pcm")
        b.setByteOrder(QAudioFormat.LittleEndian)
        b.setSampleType(QAudioFormat.SignedInt)
        d = QAudioDeviceInfo.defaultOutputDevice()
        if d.isNull() or not d.isFormatSupported(b):
            return None
        c = QAudioOutput(d, b)
        c.setBufferSize(max(int(HIZ * self.ms / 1000), 2 * BLOK) * 4)
        g = c.start()
        if c.error() != QAudio.NoError or g is None:
            return None
        self.aygit = d.deviceName()
        return c, g

    def _parca(self):
        t, tik = time.perf_counter(), self.m.tik
        x = self.m.uret()
        self.iz.append((self.yazilan, tik if self.m.no == self.no else self.m.tik, self.m.no))
        self.no = self.m.no
        self.m.yuk = 0.95 * self.m.yuk + 0.05 * (time.perf_counter() - t) / (BLOK / HIZ)
        self.yazilan += BLOK
        return x

    def run(self):
        try:
            while not self.kapan:
                self.yeniden = False
                a = self._ac()
                self._sesli(*a) if a else self._sessiz()
        except Exception as e:  # noqa: BLE001  iş parçacığındaki hata uygulamayı kapatmasın
            self.hata.emit(f"{type(e).__name__}: {e}")

    def _sesli(self, c, g):
        from PyQt5.QtMultimedia import QAudio
        dongu, boy = QEventLoop(), BLOK * 4
        try:
            while not self.kapan and not self.yeniden:
                dongu.processEvents()
                if c.state() == QAudio.StoppedState:
                    return  # kulaklık çıkarıldı gibi: yeni aygıtı bul
                bos = c.bytesFree()
                self.bekleyen = (c.bufferSize() - bos) // 4
                if bos < boy:
                    self.msleep(2 if self.m.canli() else 8)
                    continue
                g.write((np.clip(self._parca(), -1, 1).T * 32767).astype("<i2").tobytes())
        finally:
            c.stop()

    def _sessiz(self):
        self.aygit = ""
        self.aygit_yok.emit("Ses çıkışı bulunamadı. Hoparlörü ya da kulaklığı takıp yeniden çal.")
        bas, n = time.perf_counter(), 0
        self.bekleyen = 0
        while not self.kapan and not self.yeniden:
            self._parca()
            n += BLOK
            self.msleep(max(0, int((n / HIZ - (time.perf_counter() - bas)) * 1000)))

    def aygiti_yenile(self):
        self.yeniden = True

    def kapat(self):
        self.kapan = True
        self.wait(3000)
