# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Ses motorunu ayrı bir işlemde çalıştırır: ekran çizilirken ses, ses hesaplanırken ekran beklemez.

Pencere SesMotoru'yu kullanır. O, bu dosyayı ikinci bir işlem olarak başlatır, emirleri yollar, durumu saniyede 60 kez geri alır.
İşlem başlatılamazsa aynı emirler pencerenin kendi işleminde çalışan Hizmet'e gider.
"""
import os
import pickle
import queue
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from collections import deque
from pathlib import Path

import calisma  # noqa: F401  PyQt5'ten önce kalmalı
import numpy as np
from PyQt5.QtCore import QCoreApplication, QObject, pyqtSignal

import calgi
import motor
import vst

# Burada PyQt5 yalnız ses aygıtı içindir; pencereyle ilgili bir şey yüklenirse ses işlemi boşuna büyür.
ANAHTAR = "TAYF_SES_ANAHTAR"


class Hizmet:
    """Motor, notaları hazırlayan ve aygıta yazan iş parçacıkları. Emirler komut() ile gelir."""

    def __init__(self):
        self.m = motor.Motor()
        self.ornekler, self.uyari = {}, deque()
        self.h, self.c = motor.Hazirlayici(self.m), None
        self.ayar = None  # seçilen ses çıkışı ve tampon
        self.giden = {}  # eklentilerin pencereye en son yollanan bilgisi

    def baslat(self):
        self.c = motor.Calar(self.m)
        if self.ayar:
            self.c.ayar = self.ayar
        self.c.aygit_yok.connect(lambda x: self.uyari.append(("aygit_yok", x)), 1)  # 1: doğrudan, olay döngüsü beklemez
        self.c.hata.connect(lambda x: self.uyari.append(("hata", x)), 1)
        self.c.start(self.c.TimeCriticalPriority)

    def komut(self, ad, *a):
        m = self.m
        if ad == "yukle":
            v, sarki, desen, notalar = a
            m.mesgul = notalar or m.mesgul
            m.yukle(pickle.loads(v), sarki, desen, self.ornekler, notalar)
            if not self.c:
                self.baslat()
            self.h.uyan.set()
        elif ad == "ses":
            self.ornekler[a[0]] = a[1]
        elif ad == "sonsuz":
            m.sonsuz = a[0]
        elif ad == "metronom":
            m.metronom = a[0]
        elif ad == "kanal":
            self.h.kanal = a[0]
            self.h.uyan.set()
        elif ad == "dinlet":
            m.dinlet = a[0]
            m.ham.clear()
        elif ad == "izle":
            m.izle = a[0]
            m.izlenen.clear()
        elif ad == "sifirla":
            m.kapat()
            m.efekt, m.calgilar = {}, {}
            m.istek.append(("sustur",))
        elif ad == "aygit":
            if self.c:
                self.c.aygiti_yenile()
        elif ad == "ses_ayari":
            self.ayar = a[0]
            if self.c:
                self.c.ayarla(a[0])
        elif ad == "no":
            m.istek.append(("no", a[0]))
        elif ad == "dinle":
            m.istek.append(("dinle", a[0]))
        elif ad == "eklenti_klasor":
            vst.EK[:] = a[0]
        elif ad == "eklenti":  # (hedef, işlem, ...)
            b = m.bagli().get(a[0])
            if b and a[1] == "yenile":
                b.yenile()
            elif b and b.k:
                getattr(b.k, a[1])(*a[2:])
        elif ad == "tanit":  # burada hesaplanır, pencere beklemez
            m.istek.append(("dinle", calgi.tanit(a[0]) if a[1] is None else calgi.tanit_ses(*a[1])))
        else:
            getattr(m, ad)(*a)

    def durum(self):
        m = self.m
        tepe, m.tepe = m.tepe, np.zeros_like(m.tepe)
        vuran, m.kanal_tepe = m.kanal_tepe, {}
        u, ham = [], []
        while m.ham:
            ham.append(m.ham.popleft())
        while self.uyari:
            u.append(self.uyari.popleft())
        ek = {k: h for k, b in m.bagli().items() if (h := b.haber()) and (h["durum"] or self.giden.get(k) != h)}
        self.giden.update({k: {**h, "durum": ""} for k, h in ek.items()})
        tik, no = self.c.duyulan() if self.c else (m.tik, m.no)
        olay = []
        while m.sahne_olay:
            olay.append(m.sahne_olay.popleft())  # (tik, satır, sütun, hangi çalışta)
        return {"no": no, "sahne": (m.no, dict(m.sahne), dict(m.siradaki), olay), "eklenti": ek, "tik": tik, "bitti": m.bitti, "yuk": m.yuk, "oto": m.oto, "aygit": self.c.aygit if self.c else "", "tayf": m.tayf(), "ham": np.concatenate(ham, 1) if ham else None, "tepe": tepe, "vuran": vuran, "uyari": u,
                "kisma": {no: e.kisma for no, e in list(m.efekt.items()) if hasattr(e, "kisma")}}

    def kapat(self):
        if self.c:
            self.c.kapat()
        self.h.kapat()
        self.m.kapat()




class SesMotoru(QObject):
    """Pencerenin gördüğü motor. Emirler sıraya girer, durum gelince alanlar yenilenir; hiçbir çağrı bekletmez."""
    aygit_yok = pyqtSignal(str)
    hata = pyqtSignal(str)

    def __init__(self, ebeveyn=None, ayri=True):
        super().__init__(ebeveyn)
        self.ayri, self.acik = ayri, False
        self._bosalt()

    def _bosalt(self):
        self.tik, self.bitti, self.yuk, self.aygit, self.kisma, self.oto = 0.0, False, 0.0, "", {}, {}
        self.tayf, self._izlenen = None, None
        self.dinlenen, self._ham = None, []
        self.eklenti, self._yeni_ek = {}, {}  # {hedef: eklentinin bilgisi}, pencerenin daha almadıkları
        self.sahne, self.siradaki, self.sahne_olay = {}, {}, []  # sahnede çalanlar, sırada bekleyenler, bu çalışta olanlar
        self.no, self._tepe, self._vuran, self._giden = 0, None, {}, {}
        self.kilit, self.sira, self.yerel, self.surec = threading.Lock(), queue.Queue(), None, None
        self.tur, self.bitis = object(), threading.Event()  # bu açılışın kimliği; yerelde çalışan bittiğinde

    # --- açma, kapama ---

    def ac(self):
        if self.acik:
            return
        self._bosalt()
        self.acik = True
        self.eklenti_klasorleri(vst.EK)
        threading.Thread(target=self._kos if self.ayri else self._yerelde, args=(self.sira, self.tur, self.bitis), daemon=True).start()

    def kapat(self):
        if self.acik:
            self.acik = False
            self.sira.put(None)
            if not self.ayri or self.yerel:
                self.bitis.wait(4)

    def _yerelde(self, sira, tur, bitis):
        """Emirleri bu işlemde çalıştırır."""
        h = self.yerel = Hizmet()
        try:
            while True:
                try:
                    e = sira.get(timeout=0.016)
                    if e is None:
                        break
                    h.komut(*e)
                except queue.Empty:
                    self._al(h.durum(), tur)
        except Exception as e:  # noqa: BLE001
            self._sorun(tur, f"{type(e).__name__}: {e}")
        finally:
            h.kapat()
            bitis.set()

    def _baslat(self):
        from multiprocessing.connection import Client
        ad = f"tayf-ses-{uuid.uuid4().hex}"
        adres = rf"\\.\pipe\{ad}" if sys.platform == "win32" else str(Path(tempfile.gettempdir()) / ad)
        anahtar = os.urandom(24).hex()
        betik = ["--ses-motoru"] if getattr(sys, "frozen", False) else [str(Path(__file__).resolve())]
        bayrak = subprocess.CREATE_NO_WINDOW | subprocess.ABOVE_NORMAL_PRIORITY_CLASS if sys.platform == "win32" else 0
        p = subprocess.Popen([sys.executable, *betik, adres], env={**os.environ, ANAHTAR: anahtar}, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=bayrak)
        son = time.monotonic() + 15
        while time.monotonic() < son and p.poll() is None:
            try:
                return p, Client(adres, authkey=anahtar.encode())
            except OSError:
                time.sleep(0.03)
        p.kill()
        raise OSError("ses işlemi başlamadı")

    def _kos(self, sira, tur, bitis):
        """Ayrı işlemi başlatır, emirleri yollar. Durumu öbür iş parçacığı okur."""
        try:
            self.surec, b = self._baslat()
        except Exception:  # noqa: BLE001  güvenlik yazılımı engellemiş olabilir: ses yine çalsın
            return self._yerelde(sira, tur, bitis)
        surec = self.surec
        threading.Thread(target=self._oku, args=(b, tur), daemon=True).start()
        try:
            while (e := sira.get()) is not None:
                b.send(e)
            b.send(("kapan",))
            surec.wait(4)
        except (OSError, ValueError):
            pass  # okuyan iş parçacığı haber verir
        except subprocess.TimeoutExpired:
            surec.kill()
        finally:
            b.close()

    def _oku(self, b, tur):
        try:
            while True:
                self._al(b.recv(), tur)
        except (EOFError, OSError, TypeError, ValueError):
            self._sorun(tur, "ses işlemi kapandı")

    def _sorun(self, tur, metin):
        if self.acik and tur is self.tur:
            self.hata.emit(metin)

    def _al(self, d, tur):
        if tur is not self.tur or not self.acik:
            return
        with self.kilit:
            if d["no"] == self.no:  # daha eskiyse son çal, dur ya da git emrinden öncesini anlatıyor
                self.tik, self.bitti = d["tik"], d["bitti"]
            no, calan, siradaki, olay = d["sahne"]
            if no == self.no:  # motorun o anki hâli; hoparlöre varması beklenmez
                self.sahne, self.siradaki = calan, siradaki
            self.sahne_olay += [x[:3] for x in olay if x[3] == self.no]
            self.yuk, self.aygit, self.kisma, self.oto = d["yuk"], d["aygit"], d["kisma"], d["oto"]
            self.tayf = d["tayf"]
            for k, h in d["eklenti"].items():
                self._yeni_ek[k] = {**h, "durum": h["durum"] or self._yeni_ek.get(k, {}).get("durum", "")}
                self.eklenti[k] = h
            if d["ham"] is not None:
                self._ham = [*self._ham[-60:], d["ham"]]
            t = self._tepe
            self._tepe = np.maximum(t, d["tepe"]) if t is not None and t.shape == d["tepe"].shape else d["tepe"]
            for k, x in d["vuran"].items():
                self._vuran[k] = max(x, self._vuran.get(k, 0))
        for tur_, x in d["uyari"]:
            getattr(self, tur_).emit(x)

    # --- pencerenin kullandıkları ---

    def _yolla(self, *e):
        if self.acik:
            self.sira.put(e)

    def _konumlu(self, *e):
        with self.kilit:
            self.no += 1
            self.bitti = False
        self._yolla(*e)
        self._yolla("no", self.no)

    def yukle(self, v, sarki, desen, ornekler, notalar=True):
        for ad, x in ornekler.items():
            if self._giden.get(ad) is not x:
                self._giden[ad] = x
                self._yolla("ses", ad, x)
        self._yolla("yukle", pickle.dumps(v, 5), sarki, desen, notalar)

    def cal(self, tik):
        self._konumlu("cal", tik)

    def dur(self):
        self._konumlu("dur")

    def hucre(self, satir, sutun, bekle=0):
        """Sahnede kutu başlatır ya da (sutun None) satırı susturur."""
        self._yolla("hucre", satir, sutun, bekle)

    def git(self, tik):
        self.tik = tik
        self._konumlu("git", tik)

    def bas(self, kanal, perde, guc=100, tut=motor.CANLI_TUT):
        self._yolla("bas", kanal, perde, guc, tut)

    def birak(self, kanal, perde):
        self._yolla("birak", kanal, perde)

    def izle(self, no):
        """tayf alanında çıkışının tayfı görünecek efekt; None: hiçbiri."""
        if no != self._izlenen and self.acik:
            self._izlenen, self.tayf = no, None
            self._yolla("izle", no)

    def dinlet(self, iz):
        """Sesi ham_al() ile alınacak mikser izi; None: hiçbiri."""
        if iz != self.dinlenen and self.acik:
            self.dinlenen, self._ham = iz, []
            self._yolla("dinlet", iz)

    def ham_al(self):
        """Ölçülen izin son çağrıdan beri gelen sesi, parça parça."""
        with self.kilit:
            l, self._ham = self._ham, []
        return l

    def eklentiye(self, hedef, islem, *a):
        """hedef: ("kanal" ya da "efekt", no); islem: pencere, durum_iste, yenile."""
        self._yolla("eklenti", hedef, islem, *a)

    def eklenti_klasorleri(self, l):
        """Kullanıcının eklediği VST3 klasörleri; eklenti başka yerden açılmaz."""
        vst.EK[:] = list(l)
        self._yolla("eklenti_klasor", list(l))

    def eklenti_al(self):
        """Son çağrıdan beri değişen eklenti bilgileri: {hedef: bilgi}."""
        with self.kilit:
            c, self._yeni_ek = self._yeni_ek, {}
        return c

    def sonsuz(self, v):
        self._yolla("sonsuz", v)

    def dinle(self, x):
        """Kaydı projeden bağımsız çalar; None: durdurur."""
        self._yolla("dinle", x)

    def tanit(self, ad, tanim=None):
        """Hazır çalgının kısa örneğini çalar. tanim: hazır değilse (tür, ayarlar, grup, kayıtlar)."""
        self._yolla("tanit", ad, tanim)

    def sifirla(self):
        self._yolla("sifirla")

    def metronom(self, v):
        self._yolla("metronom", v)

    def kanal(self, no):
        self._yolla("kanal", no)

    def ses_ayari(self, ayar):
        """Ses çıkışı ve tampon: {"aygit": ad ya da "", "tampon": ad}."""
        self._yolla("ses_ayari", ayar)

    def aygiti_yenile(self):
        self._yolla("aygit")

    def tepeler(self):
        """Son sorudan bu yana en yüksek yerler: (mikser izleri ya da None, {kanal: düzey})."""
        with self.kilit:
            c = self._tepe, self._vuran
            self._tepe, self._vuran = None, {}
        return c


def calis(adres):
    """Ses işleminin kendisi."""
    from multiprocessing.connection import Listener
    sys.setswitchinterval(0.001)  # nota hazırlanırken aygıta yazan iş parçacığı sırasını beklemesin
    uyg = QCoreApplication([])  # noqa: F841  QtMultimedia ister
    bekci = threading.Timer(20, os._exit, (1,))  # pencere bağlanmadan kapandıysa ortada kalma
    bekci.daemon = True
    bekci.start()
    with Listener(adres, authkey=os.environ.pop(ANAHTAR).encode()) as l:
        b = l.accept()
    bekci.cancel()
    h, bitti, uyan, hata = Hizmet(), threading.Event(), threading.Event(), []

    def dinle():
        try:
            e = b.recv()
            while e[0] != "kapan":
                sonraki = None
                while e[0] == "yukle" and b.poll():  # ayar sürüklerken yetişemediyse aradakileri atla
                    sonraki = b.recv()
                    if sonraki[0] != "yukle":
                        break
                    e, sonraki = (*sonraki[:4], sonraki[4] or e[4]), None
                h.komut(*e)
                uyan.set()
                e = sonraki or b.recv()
        except (EOFError, OSError):
            pass
        except Exception as x:  # noqa: BLE001
            hata.append(("hata", f"{type(x).__name__}: {x}"))
        bitti.set()
        uyan.set()
    threading.Thread(target=dinle, daemon=True).start()
    try:
        while not bitti.wait(0.016):
            if not h.m.canli():  # sessizken saniyede sekiz kez yeter; emir gelince hemen uyanır
                uyan.wait(0.12)
            uyan.clear()
            b.send(h.durum())
        if hata:
            b.send({**h.durum(), "uyari": hata})
    except OSError:
        pass
    h.kapat()
    os._exit(0)


if __name__ == "__main__":
    calis(sys.argv[-1])
