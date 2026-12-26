# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Müzik motoru: projeyi BLOK örneklik parçalar hâlinde sese çevirir. Çalma ve dışa aktarma aynı yoldan geçer.

Notalar çalgıdan bütün olarak bir kez alınır ve saklanır; parça üretirken yalnız toplanır. Ses aygıtına yazan iş parçacığı da buradadır.
"""
import ctypes
import random
import sys
import threading
import time
from bisect import bisect_left
from collections import OrderedDict, deque

import numpy as np
from PyQt5.QtCore import QEventLoop, QThread, pyqtSignal

import beste
import calgi
import gercek
import vst
import klip
import modul
import otomasyon
import sahne
import ses
import sesefekt
from beste import PPQ
from ses import BLOK, HIZ

SAKLA = 350_000_000   # saklanan notaların bayt sınırı
TAMPONLAR = {"Kısa": (1, "58 ms, hafif projede"), "Dengeli": (3, "58 ile 174 ms arası"), "Güvenli": (6, "350 ms'ye kadar, ağır projede")}  # bir yazışta en çok kaç parça
TAMPON = "Dengeli"
SESSIZ = np.zeros((2, BLOK), np.float32)
CANLI_TUT = 5 * HIZ   # klavyeden basılan nota en çok bu kadar sürer


TAYF_F = 20 * 1000 ** (np.arange(80) / 79)  # ekrandaki tayfın sıklıkları
TAYF_I = np.maximum.accumulate(np.round(TAYF_F * 8 * BLOK / HIZ).astype(int))
TAYF_P = np.hanning(8 * BLOK)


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


class Istek(deque):
    """Öbür iş parçacıklarından gelen emirler; gelince uyuyan ses iş parçacığı kalkar."""

    def __init__(self):
        super().__init__()
        self.geldi = threading.Event()

    def append(self, x):
        super().append(x)
        self.geldi.set()


def cesit(tik):
    """Aynı sesin birkaç kaydı varsa hangisinin çalacağını notanın yerine göre dağıtır; her dinleyişte aynıdır."""
    return int(tik / beste.ADIM) * 2654435761 >> 13


class Plan:
    """Projenin çalmaya hazır özeti. Notalar değişmediyse öncekinden alınır."""

    def __init__(self, v, sarki, desen, ornekler, eski=None):
        self.v, self.sarki, self.desen, self.ornekler = v, sarki, desen, ornekler
        self.kanal = {}
        solo = any(k["solo"] for k in v["kanallar"])
        for k in v["kanallar"]:
            a = dict(k["ayar"])
            g = 0.0 if k["sessiz"] or solo and not k["solo"] else kazanc(k["duzey"])
            self.kanal[k["id"]] = (k["tur"], a, calgi.anahtar(k["tur"], a, ornekler), g * ses.yay(1, k["pan"] / 100), k["iz"], k["perde"],
                                   frozenset(x["id"] for x in v["kanallar"] if (k["kes"] if x is k else k.get("kesgrup") and k["kesgrup"] == x.get("kesgrup"))))
        self.katman = {k["id"]: k["katman"] for k in v["kanallar"] if k.get("katman")}
        self.sahne = eski.sahne if eski else {} if desen == "sahne" else None
        if eski:
            self.olay, self.yer, self.son = eski.olay, eski.yer, eski.son
        elif self.sahne is not None:
            hazir = {}
            for h in sahne.al(v)["hucre"]:
                if "desen" in h and h["desen"] not in hazir:
                    d = beste.bul(v["desenler"], h["desen"])
                    l = sorted(beste.desen_olaylari(v, d))
                    hazir[h["desen"]] = d["uzun"], l, [o[0] for o in l]
                self.sahne[tuple(h["yer"])] = (*(hazir[h["desen"]] if "desen" in h else (h["uzun"], (), ())), h["bitince"], h.get("desen"))
            self.olay = sorted(o for _, l, _ in hazir.values() for o in l)  # yalnız önceden hazırlamak için
            self.yer, self.son = [o[0] for o in self.olay], 1e18
        else:
            d = beste.bul(v["desenler"], desen)
            self.olay = sorted(beste.sarki_olaylari(v) if sarki else beste.desen_olaylari(v, d))
            self.yer = [o[0] for o in self.olay]
            self.son = beste.sarki_sonu(v) if sarki else d["uzun"]
        self.olcu = beste.olcu(v, None if sarki or self.sahne is not None else beste.bul(v["desenler"], desen))
        self.dongu = v["dongu"] if sarki else None if self.sahne is not None else [0, self.son]
        self.sira = beste.sira(v)
        self.duyulan = self._duyulan(v)
        self.oto = otomasyon.Harita(v, sarki, desen, None if self.sahne is None else [{"desen": d["id"], "bas": 0, "uzun": 1e12, "ofset": 0} for d in v["desenler"]])
        self.klip = {p["id"]: self._klip(p) for p in beste.calinanlar(v) if "klip" in p and p["klip"]["ses"] in ornekler} if sarki else {}
        if self.sahne:
            self.klip = {("sahne", *h["yer"]): self._klip({"bas": 0, "uzun": h["uzun"], "klip": h["klip"]}) for h in sahne.al(v)["hucre"] if "klip" in h and h["klip"]["ses"] in ornekler}
        self.kutu = {}  # {kanal: (iz, modül)}: sesi izin girişine değil modülün kutusuna giden kanallar
        for i, m in enumerate(v["mikser"]):
            for e in m["efekt"]:
                if e["tur"] == "modul" and e["acik"]:
                    for no in modul.kanallari(e["ayar"]["graf"]):
                        if no in self.kanal and self.kanal[no][4] == i:
                            self.kutu.setdefault(no, (i, e["id"]))
        self.kapali = {k["id"] for k in v["kanallar"] if k["sessiz"] or solo and not k["solo"]}
        self.kazanc = {k["id"]: k for k in v["kanallar"] if k["id"] not in self.kapali and any(h[:2] == ("kanal", k["id"]) for h in self.oto.hedefler)}  # sesi otomasyonla değişenler

    def hiz(self, t):
        """t'de bir örneğin kaç vuruş ilerlettiği. Tempo değişimleri yalnız şarkıdadır."""
        return (beste.tempo(self.v, t) if self.sarki else self.v["tempo"]) * PPQ / 60 / HIZ

    def _klip(self, p):
        """(baş, son, ses anahtarı, kaydın kaçıncı saniyesi, hız, giriş, çıkış), düzey, mikser izi"""
        k, t = p["klip"], beste.tempo(self.v, p["bas"])
        return ((p["bas"], p["bas"] + p["uzun"], (id(self.ornekler[k["ses"]]), *klip.anahtar(k, t)), k["bas"], klip.oran(k, t), k["giris"], k["cikis"]),
                kazanc(k["duzey"]) * ses.yay(1, k["pan"] / 100), k["iz"])

    def klip_sesi(self, depo, k, hesapla=True):
        """Klibin çalınacak kaydı; saklanmamışsa ve hesapla değilse None."""
        _, ad, ters, r, perde, koru = k
        if r == 1 and not perde:
            x = self.ornekler[ad]
            return x[:, ::-1] if ters else x
        x = depo.al(k)
        if x is None and hesapla:
            x = klip.cevir(self.ornekler[ad], ters, r, perde, koru)
            depo.koy(k, x)
        return x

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

    def nota(self, depo, kanal, perde, tut, son=None, bekleme=False, bicem=(), hiz=1, guc=100, no=0):
        """Notanın sesi; saklanmamışsa hesaplanır. son: {(kanal, perde): en son çalınanın anahtarı}.
        bekleme: yenisi arka planda hazırlanıyorsa aynı tuşun önceki sesiyle yetin."""
        tur, a, anahtar, _, _, kay, _ = self.kanal[kanal]
        perde = min(max(perde + kay, 0), 127)
        tut = 0 if tur in calgi.KISA or tur == "ornek" and a["tam"] == "Hayır" and a["don"] == "Hayır" else max(256, round(tut / 256) * 256)
        if tur == "eklenti":  # sesi eklenti canlı üretir, burada yalnız notanın boyu durur
            return np.broadcast_to(np.float32(0), (2, tut))
        if bicem:
            vurus, fark, kay = bicem
            bicem = vurus, fark, round(kay / hiz / 256) * 256  # süre vuruştan örneğe
        katman = calgi.katman(tur, a, perde, guc, no)
        k = anahtar, perde, tut, bicem, katman
        x = depo.al(k)
        if x is None and bekleme:
            x = depo.al(son.get((kanal, perde)))
            if x is not None:
                return x
        if son is not None:
            son[kanal, perde] = k
        if x is None:
            x = calgi.uret(tur, a, perde, tut, self.ornekler, bicem, katman)
            depo.koy(k, x)
        return x


class Ses:
    """Çalan bir nota. i: sıradaki örnek; eksiyse o kadar örnek sonra başlar."""
    __slots__ = ("x", "i", "kanal", "perde", "g", "sus", "sus_n", "canli", "iz", "giris", "guc", "satir")

    def __init__(self, x, i, kanal, perde, g, canli=False):
        self.x, self.i, self.kanal, self.perde, self.g, self.canli = x, i, kanal, perde, g, canli
        self.sus, self.sus_n = None, 0  # susmaya başlayacağı yer, sönme süresi
        self.satir = None  # sahnenin hangi satırı çaldı
        self.guc = None  # VST3 çalgısında notanın gücü; çalmaya başlayınca eksiye döner
        self.iz, self.giris = None, None  # ses klibiyse mikser izi; (şimdiye dek geçen, giriş süresi)


class Motor:
    def __init__(self):
        self.plan, self.depo, self.sesler = None, Depo(), []
        self.caliyor, self.tik, self.bitti = False, 0.0, False
        self.efekt = {}          # efektin no'su -> çalışan efekt
        self.istek = Istek()     # öbür iş parçacıklarından gelen canlı notalar ve emirler
        self.tepe = np.zeros((1, 2), np.float32)
        self.kanal_tepe = {}
        self.metronom, self.durunca_sus, self.sonsuz = False, True, False  # sonsuz: mikrofon kaydında şarkı bitince durma
        self.oran, self.sessizlik = {}, {}
        self.oto, self.denetim, self.son_tepe = {}, otomasyon.Isleyici(), []  # {hedef: şu anki değeri}, denetçiler, izlerin önceki parçadaki tepesi
        self.dinlet, self.ham = None, deque(maxlen=64)  # ölçülen mikser izi, pencereye gidecek sesi
        self.izle, self.izlenen = None, deque(maxlen=8)  # ekranda tayfı çizilen efektin no'su, son çıkışı
        self.mesgul, self.son, self.no = False, {}, 0  # notalar arka planda hazırlanıyor, nota()'daki son, çal/dur/git emirlerinin sayısı
        self.yuk = 0.0
        t = np.arange(1800) / HIZ
        self.tik_sesi = [(np.sin(2 * np.pi * f * t) * np.exp(-t * 160) * 0.35).astype(np.float32) for f in (1600, 1050)]
        self.acik, self.klip_iste = {}, None  # çalan klipler {parça: (Ses, tanımı)}; hazır değilse çağrılır, yoksa o an hesaplanır
        self.tiklar, self.zar = [], random.Random()
        self.once = {}  # {efekt: girişine gelen sesin gecikmesi}
        self.sahne, self.siradaki, self.sahne_olay, self.sahne_oto = {}, {}, deque(maxlen=20000), None  # {satır: (sütun, başladığı tik)}, {satır: (sütun ya da None, tik)}, olanlar, (plan, çalanlar, otomasyon haritası)
        self.calgilar, self.bek, self.gecikme, self.sure, self.hepsini_sus = {}, {}, 0, 0.5, False  # {kanal: VST3 çalgısı}, gecikmesi az olan yolların bekleyen sesi, ana çıkışın gecikmesi

    # --- arayüzden çağrılır ---

    def yukle(self, v, sarki, desen, ornekler, notalar=True):
        """Projenin son hâlini verir. notalar=False: yalnız düzey, efekt gibi ayarlar değişti."""
        e = self.plan
        ayni = e and not notalar and e.sarki == sarki and e.desen == desen
        yeni = Plan(v, sarki, desen, ornekler, e if ayni else None)
        for _, x in sesefekt.efektler(v):
            ef = self._efekt(x)
            ef.ornekler = ornekler
            ef.hazirla(x["ayar"])  # uzun hesaplar (odanın yankısı gibi) çalmayı bekletmesin
        for ad in calgi.kayitlari(v):  # dosyası ilk notada değil şimdi açılsın
            gercek.al(ad)
        self._eklentiler(v)
        self.plan = yeni

    def _eklentiler(self, v):
        """VST3 çalgılarını açar; projeden çıkan eklentileri kapatır."""
        kanal = {k["id"]: k["ayar"] for k in v["kanallar"] if k["tur"] == "eklenti"}
        for no, a in kanal.items():
            b = self.calgilar.get(no) or vst.Bagli()
            b.esle(a)
            b.a = a
            self.calgilar[no] = b
        for no in set(self.calgilar) - set(kanal):
            self.calgilar.pop(no).kapat()
        kalan = {e["id"] for _, e in sesefekt.efektler(v) if e["tur"] == "eklenti"}
        for no in [no for no, e in self.efekt.items() if type(e) is sesefekt.Eklenti and no not in kalan]:
            self.efekt.pop(no).b.kapat()

    def bagli(self):
        """Projedeki bütün eklentiler: {("kanal" ya da "efekt", no): Bagli}."""
        return {**{("kanal", no): b for no, b in list(self.calgilar.items())}, **{("efekt", no): e.b for no, e in list(self.efekt.items()) if type(e) is sesefekt.Eklenti}}

    def eklentileri_bekle(self):
        """Dosyaya çevirmeden önce: hepsi açılsın, açılamayan varsa söylesin."""
        self.sure = 20
        for e in self.efekt.values():
            if type(e) is sesefekt.Eklenti:
                e.SURE = 20
        for b in self.bagli().values():
            if b.k and (not b.k.hazir.wait(60) or b.k.hata):
                raise ValueError(f"{b.k.kimlik[1] or 'VST3'} eklentisi açılamadı: {b.k.hata or 'çok uzun sürdü'} Eklentiyi projeden çıkarıp yeniden dene.")

    def kapat(self):
        for b in self.bagli().values():
            b.kapat()

    def _efekt(self, e):
        """Efektin çalışan hâli; geri alınıp başka efekt eklenince aynı no başka türe geçebilir."""
        sinif = sesefekt.EFEKTLER[e["tur"]]
        ef = self.efekt.get(e["id"])
        if type(ef) is not sinif:
            ef = sinif()
            ef.a, ef.tempo = e["ayar"], 120
            ef.isle(np.zeros((2, BLOK), np.float32), None)
            if sinif is modul.Modul:
                ef.m = self
            self.efekt[e["id"]] = ef
        return ef

    def cal(self, tik=None):
        self.istek.append(("cal", tik))

    def dur(self):
        self.istek.append(("dur",))

    def git(self, tik):
        self.istek.append(("git", tik))

    def hucre(self, satir, sutun, bekle=0):
        """Sahnede kutu başlatır; sutun None ise satır susar. bekle: bu kadar tik'in katında."""
        self.istek.append(("hucre", satir, sutun, bekle))

    def bas(self, kanal, perde, guc=100, tut=CANLI_TUT):
        p = self.plan
        for k in (kanal, *p.katman.get(kanal, ())) if p else ():
            if k in p.kanal:
                self.istek.append(("bas", k, perde, guc, p.nota(self.depo, k, perde, tut, guc=guc, no=int(time.monotonic() * 1000))))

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
                self._klipler_sus()
                if a[0] is not None:
                    self.tik = a[0]
            elif ad == "dur":
                self.caliyor = False
                self.sahne, self.siradaki = {}, {}
                self.acik.clear()
                for s in self.sesler:
                    self._sustur(s, 0, 2000)
            elif ad == "git":
                self.tik = a[0]
                self._klipler_sus()
                for s in self.sesler:
                    if not s.canli:
                        self._sustur(s, 0, 600)
            elif ad == "hucre":
                satir, sutun, bekle = a
                self.siradaki[satir] = sutun, float(np.ceil(self.tik / bekle - 1e-9) * bekle) if bekle and self.sahne else self.tik
            elif ad == "no":
                self.no = a[0]
            elif ad == "sustur":
                self.sesler, self.hepsini_sus = [], True
                self.acik.clear()
            elif ad == "dinle":  # dosya tarayıcı ve dalga düzenleyici: doğrudan ana çıkışa
                for s in self.sesler:
                    if s.kanal == ("dinle", None):
                        self._sustur(s, 0, 400)
                if a[0] is not None:
                    s = Ses(a[0], 0, ("dinle", None), None, np.ones(2, np.float32), True)
                    s.iz = 0
                    self.sesler.append(s)
            elif ad == "bas" and a[0] in p.kanal:
                self._baslat(p, a[0], a[1], a[2], 0, 0, a[3], True)
            elif ad == "birak":
                for s in self.sesler:
                    if s.canli and s.kanal == a[0] and s.perde == a[1] and a[0] in p.kanal:
                        tur, ayar, *_ = p.kanal[a[0]]
                        if tur not in calgi.KISA:
                            self._sustur(s, 0, max(int(calgi.birakis(tur, ayar) * HIZ), 600))

    @staticmethod
    def _sustur(s, n, sure):
        """n örnek sonra sönmeye başlar. Daha erken susacaksa dokunmaz."""
        yer = max(s.i, 0) + n
        if s.sus is None or yer < s.sus:
            s.sus, s.sus_n = yer, sure

    def _baslat(self, p, kanal, perde, guc, pan, n, x, canli=False):
        tur, ayar, _, _, _, ek, kes = p.kanal[kanal]
        for q in calgi.kesenler(tur, ayar, perde + ek):
            for s in self.sesler:
                if s.kanal == kanal and s.perde == q - ek and s.i > 0:
                    self._sustur(s, n, 300)
        if kes:
            for s in self.sesler:
                if s.kanal in kes and s.i > 0:  # birlikte başlayanlar birbirini kesmez
                    self._sustur(s, n, 220)
        self.denetim.basilan.add(kanal)
        s = Ses(x, -n, kanal, perde, (guc / 100) ** 1.5 * ses.yay(1, pan / 100), canli)
        s.guc = min(max(int(guc), 1), 127) if tur == "eklenti" else None
        self.sesler.append(s)

    def _klipler_sus(self, n=0):
        for s, _ in self.acik.values():
            self._sustur(s, n, 300)
        self.acik.clear()

    def _klipler(self, p, son, n0, hiz):
        """Çalma çizgisinin üstünde olup daha çalmayan klipleri kaldığı yerden başlatır, değişeni ve bitmişi bırakır."""
        for no in [no for no, (_, t) in self.acik.items() if no not in p.klip or p.klip[no][0] != t or t[1] <= self.tik]:
            s, t = self.acik.pop(no)
            self._sustur(s, n0, 300)
        for no, (t, _, iz) in p.klip.items():
            bas, bit, k, yer, r, giris, cikis = t
            if no in self.acik or bas >= son or bit <= self.tik:
                continue
            x = p.klip_sesi(self.depo, k, self.klip_iste is None)
            if x is None:
                self.klip_iste()
                continue
            b = max(bas, self.tik)
            n = min(n0 + round((b - self.tik) / hiz), BLOK - 1)
            sn = beste.saniye(p.v, bas)
            gecen = beste.saniye(p.v, b) - sn
            i, boy = round((yer / r + gecen) * HIZ), round((beste.saniye(p.v, bit) - sn - gecen) * HIZ)
            s = Ses(x[:, i:i + boy], -n, ("klip", no), None, np.ones(2, np.float32))
            s.iz, s.giris = iz, (int(gecen * HIZ), int(giris * HIZ / 1000))
            if cikis:  # 0 ise bölünmüş parçadır, sesi bitişiğinde sürer
                s.sus_n = max(1, min(int(cikis * HIZ / 1000), boy))
                s.sus = boy - s.sus_n
            self.acik[no] = s, t
            self.sesler.append(s)

    def _sahnede(self, p):
        """Sahnede çalarken: sırası gelen kutuları başlatır, çalanların notalarını yinelenerek dizer."""
        hiz = p.hiz(self.tik)
        bit, n0 = self.tik + BLOK * hiz, 0.0
        for _ in range(64):
            for i, (j, bas) in list(self.sahne.items()):
                h = p.sahne.get((i, j))
                if not h:  # kutu silindi
                    self.siradaki.setdefault(i, (None, self.tik))
                elif h[3] and i not in self.siradaki:
                    k = max(int(np.ceil((self.tik - bas) / h[0] - 1e-9)), 1)  # yinelemenin sonu
                    self.siradaki[i] = (next((y for y in (*range(j + 1, sahne.SUTUN), *range(j + 1)) if (i, y) in p.sahne), None) if h[3] == 2 else None), bas + k * h[0]
            for i, (j, t) in list(self.siradaki.items()):
                if t <= self.tik + 1e-6:
                    del self.siradaki[i]
                    n = min(int(n0), BLOK - 1)
                    for s in self.sesler:
                        if s.satir == i:
                            self._sustur(s, n, 600)
                    if j is not None and (i, j) in p.sahne:
                        self.sahne[i] = j, self.tik
                    elif i in self.sahne:
                        del self.sahne[i]
                    else:
                        continue
                    self.sahne_olay.append((self.tik, i, self.sahne[i][0] if i in self.sahne else None, self.no))
            son = min([bit, *(t for _, t in self.siradaki.values() if t > self.tik + 1e-6)])
            for i, (j, bas) in self.sahne.items():
                if (i, j) not in p.sahne:
                    continue
                uzun, olay, yer, *_ = p.sahne[i, j]
                b0 = bas + int((self.tik - bas) // uzun) * uzun
                while b0 < son:
                    if not olay:
                        if b0 >= self.tik:
                            self._sahne_klibi(p, i, j, min(int(n0 + (b0 - self.tik) / hiz), BLOK - 1), hiz)
                    for x in range(bisect_left(yer, self.tik - b0), len(yer)):
                        b, u, kanal, perde, guc, pan, atla, bicem = olay[x]
                        if b0 + b >= son or b >= uzun:
                            break
                        if kanal in p.kanal and (p.kanal[kanal][3].any() or kanal in p.kazanc) and not (atla and self.zar.random() * 100 < atla):
                            n = min(int(n0 + (b0 + b - self.tik) / hiz), BLOK - 1)
                            self._baslat(p, kanal, perde, guc, pan, n, p.nota(self.depo, kanal, perde, u / hiz, self.son, self.mesgul, bicem, hiz, guc, cesit(b)))
                            self.sesler[-1].satir = i
                    b0 += uzun
            if self.metronom:
                vurus, olcu = p.olcu
                for x in range(int(np.ceil(self.tik / vurus)), int(np.ceil(son / vurus))):
                    self.tiklar.append([-min(int(n0 + (x * vurus - self.tik) / hiz), BLOK - 1) - self.gecikme, self.tik_sesi[x * vurus % olcu > 0]])
            n0 += (son - self.tik) / hiz
            self.tik = son
            if son >= bit - 1e-9:
                break

    def _sahne_klibi(self, p, i, j, n, hiz):
        """Kutudaki ses klibini baştan çalar."""
        no = "sahne", i, j
        if no not in p.klip:
            return
        (_, uzun, k, yer, r, giris, cikis), _, iz = p.klip[no]
        x = p.klip_sesi(self.depo, k, self.klip_iste is None)
        if x is None:
            self.klip_iste()
            return
        a, boy = round(yer / r * HIZ), max(round(uzun / hiz), 1)
        s = Ses(x[:, a:a + boy], -n, ("klip", no), None, np.ones(2, np.float32))
        s.iz, s.giris, s.satir = iz, (0, int(giris * HIZ / 1000)), i
        if cikis:
            s.sus_n = max(1, min(int(cikis * HIZ / 1000), boy))
            s.sus = boy - s.sus_n
        self.sesler.append(s)

    def _oto_haritasi(self, p):
        """Çalan kutuların desenlerindeki otomasyon; yalnız çalanlar ya da proje değişince yeniden kurulur."""
        k = tuple(sorted(self.sahne.items()))
        if not self.sahne_oto or self.sahne_oto[0] is not p or self.sahne_oto[1] != k:
            l = sorted(({"desen": p.sahne[i, j][4], "bas": bas, "uzun": 1e12, "ofset": 0} for i, (j, bas) in self.sahne.items() if p.sahne.get((i, j), (None,) * 5)[4]), key=lambda x: x["bas"])
            self.sahne_oto = p, k, otomasyon.Harita(p.v, False, None, l)
        return self.sahne_oto[2]

    def _notalar(self, p):
        """Bu parçada başlayan notaları başlatır, konumu ilerletir."""
        if p.sahne is not None:
            self._sahnede(p)
            return
        hiz = p.hiz(self.tik)
        kalan, n0 = BLOK * hiz, 0.0
        d = p.dongu
        if d and self.tik >= d[1]:
            self.tik = d[0]
            self._klipler_sus()
        for _ in range(64):  # döngü çok kısaysa sonsuza kadar dönmesin
            son = min(self.tik + kalan, d[1] if d else 1e18)
            if p.klip or self.acik:
                self._klipler(p, son, int(n0), hiz)
            for i in range(bisect_left(p.yer, self.tik), len(p.yer)):
                b, u, kanal, perde, guc, pan, atla, bicem = p.olay[i]
                if b >= son:
                    break
                if kanal in p.kanal and (p.kanal[kanal][3].any() or kanal in p.kazanc) and not (atla and self.zar.random() * 100 < atla):
                    n = min(int(n0 + (b - self.tik) / hiz), BLOK - 1)
                    self._baslat(p, kanal, perde, guc, pan, n, p.nota(self.depo, kanal, perde, u / hiz, self.son, self.mesgul, bicem, hiz, guc, cesit(b)))
            if self.metronom:
                vurus, olcu = p.olcu
                for v in range(int(np.ceil(self.tik / vurus)), int(np.ceil(son / vurus))):
                    self.tiklar.append([-min(int(n0 + (v * vurus - self.tik) / hiz), BLOK - 1) - self.gecikme, self.tik_sesi[v * vurus % olcu > 0]])
            kalan -= son - self.tik
            n0 += (son - self.tik) / hiz
            self.tik = son
            if d and self.tik >= d[1]:
                self.tik = d[0]
                self._klipler_sus(min(int(n0), BLOK - 1))
            if kalan <= 1e-9:
                break
        if not d and self.tik >= p.son and not self.sonsuz:
            self.caliyor, self.bitti = False, True

    def _yumusak(self, ad, v):
        """Çarpanın önceki parçadaki hâlinden şimdikine rampası."""
        e = self.oran.get(ad)
        self.oran[ad] = v
        if e is None or np.array_equal(e, v):
            return v[:, None]
        return np.linspace(e, v, BLOK, axis=1, dtype=np.float32)

    def _iz_sesi(self, i, m, x):
        """İzin genişliği, sağ sol değişimi ve fazı; efektlerden sonra, koldan önce."""
        g = self._yumusak(("g", i), np.array([m.get("gen", 100) / 100], np.float32))
        if g.size > 1 or g[0, 0] != 1:
            o, y = (x[0] + x[1]) / 2, (x[0] - x[1]) / 2 * g[0]
            x = np.stack([o + y, o - y])
        if m.get("degis"):
            x = x[::-1]
        return -x if m.get("faz") else x

    def _eklenti_notasi(self, s, kay, olay):
        """VST3 çalgısındaki notanın bu parçadaki MIDI olayları; nota bitince False."""
        n0, i, perde = max(-s.i, 0), max(s.i, 0), min(max(int(round(s.perde + kay)), 0), 127)
        if s.guc > 0:
            olay.append((n0, 1, bytes((0x90, perde, s.guc))))
            s.guc = -s.guc
        son = s.x.shape[1] if s.sus is None else min(s.sus, s.x.shape[1])
        if son < i + BLOK - n0:
            olay.append((n0 + max(son - i, 0), 0, bytes((0x80, perde, 0))))
            return False
        s.i = i + BLOK - n0
        return True

    def _eklenti_calgilari(self, olaylar, kanallar, ekler):
        for no, b in list(self.calgilar.items()):
            olay = [(n, m) for n, _, m in sorted(olaylar.get(no, ()))]
            if self.hepsini_sus:
                olay = [(0, bytes((0xB0, 123, 0))), (0, bytes((0xB0, 120, 0))), *olay]
            if olay:
                b.bos = 0
            if getattr(b, "bos", 999) > 344 and not any(s.kanal == no for s in self.sesler):  # dört saniyedir sessiz
                continue
            x = b.isle({**b.a, **ekler.get(("kanal", no), {})}, None, olay, self.sure)
            b.bos = 0 if np.abs(x).max() > 1e-5 else getattr(b, "bos", 0) + 1
            kanallar[no] = x
        self.hepsini_sus = False

    def _gecikmeler(self, p, M):
        """İzlerin girişinde ve çıkışında birikmiş gecikme (örnek): efektleri sesi geciktiren izlerle öbürleri aynı anda duyulsun diye."""
        gir, cik = [0] * len(M), [0] * len(M)
        for no, b in list(self.calgilar.items()):
            if b.gecikme and no in p.kanal and p.kanal[no][4] < len(M):
                gir[p.kanal[no][4]] = max(gir[p.kanal[no][4]], b.gecikme)
        for i in p.sira:
            n = gir[i]
            for e in M[i]["efekt"]:
                if e["acik"] and e["id"] in self.efekt:
                    self.once[e["id"]] = n
                    n += self.efekt[e["id"]].gecikme()
            cik[i] = n
            for h in beste.baglar(p.v, i):
                gir[h] = max(gir[h], cik[i])
        self.gecikme = cik[0]
        return gir, cik

    def tayf(self):
        """İzlenen efektin çıkışının tayfı: TAYF_F sıklıklarında dB; izlenen yoksa None."""
        l = list(self.izlenen)
        if self.izle is None or len(l) < 8:
            return None
        g = np.abs(np.fft.rfft(np.concatenate(l) * TAYF_P)) / (TAYF_P.sum() / 2)
        g = np.maximum.reduceat(g, TAYF_I)
        return (20 * np.log10(g + 1e-6)).astype(np.float32)

    def uret(self):
        """Sıradaki parça: (2, BLOK) float32."""
        p = self.plan
        M = p.v["mikser"]
        self._istekler(p)
        basta = self.tik
        if self.caliyor:
            self._notalar(p)
        oto, ekler = {}, {}
        harita = p.oto if p.sahne is None else self._oto_haritasi(p)
        if harita:
            oto = self.denetim.isle(self, harita, basta if self.caliyor or self.bitti else None, p.hiz(basta))
            for (tur, no, ad), x in oto.items():
                ekler.setdefault((tur, no), {})[ad] = x
        self.oto = oto
        yol, tempo = [None] * len(M), beste.tempo(p.v, basta) if p.sarki else p.v["tempo"]
        kanallar, olaylar = {}, {}
        kalan = []
        gir, cik = self._gecikmeler(p, M)
        beslenen = set()

        def kat(h, kaynak, x, gecik):
            """Kaynağın sesini h izine, oradaki en geç kaynakla aynı anda duyulacak kadar bekletip ekler."""
            k, n = (h, kaynak), gir[h] - gecik
            if n > 0 or k in self.bek:
                beslenen.add(k)
                x = sesefekt.beklet(self.bek, k, x, max(n, 0))
            yol[h] = x if yol[h] is None else yol[h] + x

        def kutuya(k, x, n):
            """Kanalın sesini modüldeki kutusuna, modülün girişine gelen sesle aynı anda verir."""
            a = "kutu", k
            if n > 0 or a in self.bek:
                beslenen.add(a)
                x = sesefekt.beklet(self.bek, a, x, max(n, 0))
            self.efekt[p.kutu[k][1]].kanal[k] = x
        for s in self.sesler:
            if s.iz is None and s.kanal not in p.kanal:
                continue
            if s.guc is not None:
                if self._eklenti_notasi(s, p.kanal[s.kanal][5], olaylar.setdefault(s.kanal, [])):
                    kalan.append(s)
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
            if s.giris:
                e, sure = s.giris
                if i + e < sure or e and i < 64:
                    j = np.arange(i, i + m, dtype=np.float32)
                    x = x * (np.minimum(1, (j + e) / max(sure, 1)) * (np.minimum(1, j / 64) if e else 1))
            b[:, n0:n0 + m] += x * s.g[:, None]
            s.i = i + BLOK - n0
            if s.i < s.x.shape[1] and (s.sus is None or s.i < s.sus + s.sus_n):
                kalan.append(s)
        self.sesler = kalan
        if self.calgilar:
            self._eklenti_calgilari(olaylar, kanallar, ekler)
        for k, b in kanallar.items():
            if type(k) is tuple:  # klip ya da dinlenen dosya; silinen klip son düzeyiyle söner
                _, g, iz = p.klip.get(k[1]) or (None, self.oran.get(("k", k), np.ones(2, np.float32)), 0)
            else:
                if k not in p.kanal:
                    continue
                _, _, _, g, iz, _, _ = p.kanal[k]
            if ("kanal", k) in ekler and k in p.kazanc:
                a = {**p.kazanc[k], **ekler["kanal", k]}
                g = kazanc(a["duzey"]) * ses.yay(1, a["pan"] / 100)
            b *= self._yumusak(("k", k), g)
            if type(k) is int:
                self.kanal_tepe[k] = max(self.kanal_tepe.get(k, 0), float(np.abs(b).max()))
            iz = iz if iz < len(M) else 0
            gecik = self.calgilar[k].gecikme if k in self.calgilar else 0
            if k in p.kutu and p.kutu[k][1] in self.efekt:
                if yol[iz] is None:
                    yol[iz] = np.zeros((2, BLOK), np.float32)
                kutuya(k, b, self.once[p.kutu[k][1]] - gecik)
            else:
                kat(iz, ("kanal", k), b, gecik)
        for a in [a for a in self.bek if a[0] == "kutu" and a not in beslenen]:  # susan kanalın bekleyen sesi
            if a[1] in p.kutu and self.bek[a].any():
                kutuya(a[1], np.zeros((2, BLOK), np.float32), self.bek[a].shape[1])
            else:
                del self.bek[a]
        if len(self.tepe) != len(M):
            self.tepe = np.zeros((len(M), 2), np.float32)
        cikti = [None] * len(M)
        tepe = [0.0] * len(M)
        for i in p.sira:
            for k in [k for k in self.bek if k[0] == i and k not in beslenen]:  # kaynağı susmuş yolda kalan ses
                x = sesefekt.beklet(self.bek, k, np.zeros((2, BLOK), np.float32), self.bek[k].shape[1])
                yol[i] = x if yol[i] is None else yol[i] + x
                if not self.bek[k].any():
                    del self.bek[k]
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
                    if e["tur"] == "modul":
                        ef.ekler = ekler
                    if self.caliyor and hasattr(ef, "yer"):
                        ef.yer = basta / PPQ
                    y = e["yan"]
                    x = ef.calistir(x, None if not y or y == i or not ef.YAN or y >= len(M) else cikti[y] if cikti[y] is not None else np.zeros((2, BLOK), np.float32), e.get("kar", 100))
                    if e["id"] == self.izle:
                        self.izlenen.append(x.mean(0))
            x = self._iz_sesi(i, m, x)
            if self.sessizlik[i] > 40 and np.abs(x).max() < 1e-5 and not any(sesefekt.EFEKTLER[e["tur"]].BOSLUK for e in m["efekt"]):  # yankının tekrarları arasında uzun boşluk olabilir
                self.sessizlik[i] = 9999
            cikti[i] = x = x * self._yumusak(i, kazanc(m["duzey"]) * ses.yay(1, m["pan"] / 100) * np.float32(i in p.duyulan))
            if i == self.dinlet:
                self.ham.append(x)
            y = np.abs(x).max(1)
            tepe[i] = y.max()
            np.maximum(self.tepe[i], y, out=self.tepe[i])
            for h, g in m["gonder"]:
                kat(h, ("gonder", i), x * np.float32(kazanc(g * 0.8)), cik[i])
            if i:
                kat(m["cikis"], ("cikis", i), x, cik[i])
        self.son_tepe = tepe
        c = cikti[0] if cikti[0] is not None else np.zeros((2, BLOK), np.float32)
        if self.tiklar:
            c = c.copy()
            for t in self.tiklar:
                if t[0] <= -BLOK:  # efektlerin gecikmesi kadar bekler
                    t[0] += BLOK
                    continue
                n0, i = max(-t[0], 0), max(t[0], 0)
                x = t[1][i:i + BLOK - n0]
                c[:, n0:n0 + len(x)] += x
                t[0] = i + BLOK - n0
            self.tiklar = [t for t in self.tiklar if t[0] < len(t[1])]
        return c


def dok(v, ornekler, sarki=True, desen=None, depo=None, ilerle=None, izler=None, aralik=None):
    """Projeyi baştan sona sese çevirir: (2, n). Sonunda yankılar sönene kadar, en çok 12 saniye bekler.
    ilerle(oran) False dönerse durur ve None verir. izler: yalnız bu mikser izi duyulsun. aralik: (başı, sonu)."""
    m = Motor()
    m.depo, m.zar = depo or m.depo, random.Random(1)  # aynı şarkı hep aynı dosyayı versin
    v = {**v, "dongu": None}
    if izler is not None:
        v["mikser"] = [{**x, "solo": i == izler, "sessiz": x["sessiz"] and i != izler} for i, x in enumerate(v["mikser"])]
    try:
        m.yukle(v, sarki, desen, ornekler)
        m.eklentileri_bekle()
        return _dok(m, v, sarki, ilerle, aralik)
    finally:
        m.kapat()


def _dok(m, v, sarki, ilerle, aralik):
    m.plan.dongu = None
    if not m.plan.son:
        raise ValueError("Şarkı düzeni boş. Desenleri düzene yerleştir ya da yalnız deseni kaydet.")
    if aralik:
        m.plan.son = aralik[1]
    m.cal(aralik[0] if aralik else 0)
    c, i = [], 0
    toplam = (beste.saniye(v, aralik[1]) - beste.saniye(v, aralik[0]) if aralik else beste.saniye(v, m.plan.son) if sarki else m.plan.son / PPQ * 60 / v["tempo"]) * HIZ / BLOK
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
    return np.concatenate(c, 1)[:, m.gecikme:]  # efektlerin geciktirdiği kadar baştaki sessizlik atılır


class Hazirlayici(threading.Thread):
    """Çalınacak notaları önceden hesaplar; motor onları beklemeden bulur."""

    def __init__(self, motor):
        super().__init__(daemon=True)
        self.m, self.uyan, self.kapan = motor, threading.Event(), False
        motor.klip_iste = self.uyan.set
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
            for t, _, _ in sorted(p.klip.values(), key=lambda x: (x[0][1] <= self.m.tik, x[0][0])):
                if self.uyan.is_set() or self.kapan:
                    break
                p.klip_sesi(self.m.depo, t[2])
            gorulen = set()
            for b, u, kanal, perde, guc, *_, bicem in p.olay[i:] + p.olay[:i]:
                if self.uyan.is_set() or self.kapan:
                    break  # proje değişti: yeni hâliyle baştan
                if kanal not in p.kanal:
                    continue
                k = kanal, perde, u, bicem, calgi.katman(*p.kanal[kanal][:2], perde + p.kanal[kanal][5], guc, cesit(b))
                if k not in gorulen:
                    gorulen.add(k)
                    if self.m.depo.boy > SAKLA * 0.9:
                        break
                    t = time.perf_counter()
                    try:
                        p.nota(self.m.depo, kanal, perde, u / p.hiz(b), bicem=bicem, hiz=p.hiz(b), guc=guc, no=cesit(b))
                    except Exception:  # noqa: BLE001  aynı hata çalarken görünür
                        break
                    time.sleep(max(0.001, (time.perf_counter() - t) * min(self.m.yuk, 1)))  # ağır projede sesi hesaplayan iş parçacığına yer aç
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


def aygitlar():
    """Takılı ses çıkışlarının adları."""
    from PyQt5.QtMultimedia import QAudio, QAudioDeviceInfo
    return list(dict.fromkeys(d.deviceName() for d in QAudioDeviceInfo.availableDevices(QAudio.AudioOutput)))


def aygit_bul(ad):
    """Adı verilen ses çıkışı; takılı değilse None. Ses iş parçacığından çağrılır: Windows'ta aygıtları saymak o iş parçacığında COM ister, yoksa program çöker."""
    from PyQt5.QtMultimedia import QAudio, QAudioDeviceInfo
    com = sys.platform == "win32" and ctypes.windll.ole32.CoInitializeEx(None, 0) in (0, 1)
    try:
        return next((d for d in QAudioDeviceInfo.availableDevices(QAudio.AudioOutput) if d.deviceName() == ad), None)
    finally:
        if com:
            ctypes.windll.ole32.CoUninitialize()


class Calar(QThread):
    """Motorun sesini aygıta yazar. Aygıt yoksa sessizce, gerçek zamanda ilerler; böylece ekran yine çalışır."""
    aygit_yok = pyqtSignal(str)
    hata = pyqtSignal(str)

    def __init__(self, motor, ebeveyn=None):
        super().__init__(ebeveyn)
        self.m, self.kapan, self.yeniden = motor, False, False
        self.kat, self.yazilanlar = 1, deque(maxlen=5)  # bir yazışta kaç parça; ağır projede artar, takılmaz ama canlı çalınan nota biraz geç duyulur
        self.yazilan, self.bekleyen, self.iz, self.aygit = 0, 0, deque(maxlen=400), ""
        self.no, self.ayar, self.en_kat = 0, {"aygit": "", "tampon": TAMPON}, TAMPONLAR[TAMPON][0]

    def ayarla(self, ayar):
        """Aygıtı ve tamponu değiştirir; ses kısa bir an kesilip yeni ayarla sürer."""
        self.ayar, self.yeniden = ayar, True

    def duyulan(self):
        """Şu an kulağa gelen vuruş konumu ve onu başlatan emrin sayısı."""
        n = self.yazilan - self.bekleyen - self.m.gecikme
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
        self.en_kat = TAMPONLAR[self.ayar["tampon"]][0]
        self.kat = min(self.kat, self.en_kat)
        self.yazilanlar.clear()
        d = self.ayar["aygit"] and aygit_bul(self.ayar["aygit"]) or QAudioDeviceInfo.defaultOutputDevice()  # seçilen takılı değilse Windows'unki
        if d.isNull() or not d.isFormatSupported(b):
            return None
        c = QAudioOutput(d, b)
        c.setBufferSize(5 * self.en_kat * BLOK * 4)  # Windows bunu beşe böler, her yazışa birini ayırır: 58 ile 174 ms arası
        g = c.start()
        if c.error() != QAudio.NoError or g is None:
            return None
        self.aygit = d.deviceName()
        return c, g

    def _parca(self):
        if not self.m.canli():  # sessiz: hesap yok
            self.iz.append((self.yazilan, self.m.tik, self.m.no))
            self.no = self.m.no
            self.yazilan += BLOK
            self.m.yuk *= 0.95
            return SESSIZ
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
        dongu, dilim = QEventLoop(), self.en_kat * BLOK * 4
        dilimli = sys.platform == "win32"
        try:
            while not self.kapan and not self.yeniden:
                dongu.processEvents()
                if c.state() == QAudio.StoppedState:
                    return  # kulaklık çıkarıldı gibi: yeni aygıtı bul
                bos = c.bytesFree()
                dolu = c.bufferSize() - bos
                self.bekleyen = sum(list(self.yazilanlar)[-dolu // dilim:]) if dilimli and dolu else dolu // 4
                if bos < dilim or not dilimli and dolu > 5 * self.kat * BLOK * 4:
                    if self.m.canli():
                        self.msleep(2)
                    else:
                        self.m.istek.geldi.wait(0.02)
                        self.m.istek.geldi.clear()
                    continue
                y = self.m.yuk
                self.kat = min(self.kat + 1, self.en_kat) if y > 0.45 + 0.2 * self.kat else max(self.kat - 1, 1) if y < 0.1 + 0.2 * self.kat else self.kat
                x = np.concatenate([self._parca() for _ in range(self.kat)], 1)
                self.yazilanlar.append(self.kat * BLOK)
                g.write((np.clip(x, -1, 1).T * 32767).astype("<i2").tobytes())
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
