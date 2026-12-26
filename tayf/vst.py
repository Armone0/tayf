# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""VST3 eklentileri. Her eklenti kendi işleminde çalışır: çökerse ya da takılırsa Korkut kapanmaz, yalnız o eklenti susar.

Konak pencerenin ya da ses motorunun tuttuğu uçtur; sesi parça parça yollar, işlenmişini alır. Öbür uç calis()'tir: eklentiyi ana iş
parçacığında yükler ve penceresini orada gösterir, sesi ikinci iş parçacığında işler. tara() klasörlerdeki eklentileri bulur.
"""
import base64
import json
import os
import pickle
import queue
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path

import calisma  # noqa: F401  PyQt5'ten önce kalmalı
import numpy as np

from ses import BLOK, HIZ

ANAHTAR = "TAYF_EKLENTI_ANAHTAR"
EK = []  # kullanıcının eklediği klasörler; ses işlemine pencere bildirir
DENETIM = 8          # otomasyona açık, istenen ayara bağlanabilen denetim sayısı
EN_GECIK = 4 * HIZ   # bundan uzun bildirilen gecikmeye inanılmaz
_BAYRAK = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0


def klasorler(ek=()):
    """Eklentilerin durduğu yerler: işletim sisteminin VST3 klasörleri ve kullanıcının ekledikleri."""
    if sys.platform == "win32":
        l = [Path(os.environ[k]) / alt for k, alt in (("CommonProgramFiles", "VST3"), ("LOCALAPPDATA", "Programs/Common/VST3")) if os.environ.get(k)]
    else:
        l = [Path.home() / ".vst3", Path("/usr/lib/vst3"), Path("/usr/local/lib/vst3")]
    return list(dict.fromkeys([*l, *map(Path, ek)]))


def izinli(yol):
    """Eklenti yalnız VST3 klasörlerinden ve kullanıcının eklediklerinden açılır: başkasından gelen proje istediği dosyayı çalıştıramasın."""
    def duz(y):
        return Path(os.path.normcase(os.path.abspath(y)))
    y = duz(yol)
    return y.suffix.lower() == ".vst3" and any(duz(k) in y.parents for k in klasorler(EK))


def dosyalar(ek=()):
    """Klasörlerdeki .vst3 dosyaları; paket klasörse kendisi, içi aranmaz."""
    c = []

    def gez(k, derin):
        try:
            l = sorted(k.iterdir(), key=lambda y: y.name.casefold())
        except OSError:
            return
        for y in l:
            if y.suffix.lower() == ".vst3":
                c.append(y)
            elif derin and y.is_dir():
                gez(y, derin - 1)
    for k in klasorler(ek):
        gez(k, 4)
    return c


def _komut(bayrak, *a):
    return [sys.executable, *([bayrak] if getattr(sys, "frozen", False) else [str(Path(__file__).resolve()), bayrak]), *a]


def tara(ek, eski, ilerle=None):
    """{yol: {"zaman", "l": [{"ad", "calgi", "yapan"}], "hata"}}. Değişmeyen dosya yeniden açılmaz. ilerle(kaçıncı, toplam, ad) False dönerse durur."""
    c, l = {}, dosyalar(ek)
    for i, y in enumerate(l):
        zaman = y.stat().st_mtime
        e = eski.get(str(y))
        if e and e["zaman"] == zaman:
            c[str(y)] = e
            continue
        if ilerle and ilerle(i + 1, len(l), y.stem) is False:
            return {**eski, **c}
        cikti = Path(tempfile.gettempdir()) / f"tayf-tara-{uuid.uuid4().hex}.json"
        p = None
        try:
            p = subprocess.Popen(_komut("--eklenti-tara", str(y), str(cikti)), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=_BAYRAK)
            p.wait(40)
            c[str(y)] = {"zaman": zaman, **json.loads(cikti.read_text(encoding="utf8"))}
        except (OSError, ValueError, subprocess.TimeoutExpired):  # çöktü, takıldı ya da açılmadı
            if p and p.poll() is None:
                p.kill()
            c[str(y)] = {"zaman": zaman, "l": [], "hata": "açılamadı"}
        finally:
            cikti.unlink(missing_ok=True)
    return c


def _pedalboard():
    """VST3Plugin sınıfı. Bazı eklentiler 16 MIDI kanalının 2000'den çok denetimini ayar diye verir; pedalboard onları tek tek incelerse açılış 10 saniye sürer."""
    import re

    import pedalboard
    ic = getattr(pedalboard, "_pedalboard", None)
    if hasattr(ic, "PARAMETER_NAME_REGEXES_TO_IGNORE"):
        ic.PARAMETER_NAME_REGEXES_TO_IGNORE = [*ic.PARAMETER_NAME_REGEXES_TO_IGNORE, re.compile(r"MIDI Ch\. \d+ ")]
    return pedalboard.VST3Plugin


def _tara_calis(yol, cikti):
    VST3Plugin = _pedalboard()
    l, hata = [], ""
    try:
        for ad in VST3Plugin.get_plugin_names_for_file(yol):
            p = VST3Plugin(yol, plugin_name=ad, initialization_timeout=0.2)
            l.append({"ad": ad, "calgi": bool(p.is_instrument), "yapan": p.manufacturer_name or ""})
            Path(cikti).write_text(json.dumps({"l": l, "hata": ""}), encoding="utf8")  # sonraki çökerse bulunanlar kalsın
    except Exception as e:  # noqa: BLE001
        hata = str(e)[:200]
    Path(cikti).write_text(json.dumps({"l": l, "hata": hata}), encoding="utf8")
    os._exit(0)  # kapanırken çöken eklenti sonucu bozmasın


class Konak:
    """Çalışan bir eklenti. Yüklenene kadar ve çökünce sesi olduğu gibi geçirir."""

    def __init__(self, yol, ad, durum=b""):
        self.kimlik, self.durum = (yol, ad), durum
        self.hazir, self.hata, self.kapandi = threading.Event(), "", False
        self.calgi, self.gecikme, self.ayarlar, self.acik, self.degisen = False, 0, [], False, None  # degisen: pencereden gelen yeni durum
        self.surec = self.ses = self.emir = None
        self.giden, self.kilit = {}, threading.Lock()
        threading.Thread(target=self._baslat, daemon=True).start()

    def _baslat(self):
        if not izinli(self.kimlik[0]):
            self._bozuldu("Bu eklenti VST3 klasörlerinde değil. Güveniyorsan eklenti menüsünden klasörünü ekle.")
            return
        from multiprocessing.connection import Client
        ad = f"tayf-eklenti-{uuid.uuid4().hex}"
        adres = rf"\\.\pipe\{ad}" if sys.platform == "win32" else str(Path(tempfile.gettempdir()) / ad)
        anahtar = os.urandom(24).hex()
        try:
            self.surec = subprocess.Popen(_komut("--eklenti", adres), env={**os.environ, ANAHTAR: anahtar}, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                          creationflags=_BAYRAK | (subprocess.ABOVE_NORMAL_PRIORITY_CLASS if sys.platform == "win32" else 0))
            b, son = [], time.monotonic() + 20
            while len(b) < 2:
                try:
                    b.append(Client(adres, authkey=anahtar.encode()))
                except OSError:
                    if time.monotonic() > son or self.surec.poll() is not None or self.kapandi:
                        raise
                    time.sleep(0.03)
            self.emir = b[0]
            self.emir.send(("yukle", *self.kimlik, self.durum))
            ad, d = self.emir.recv()
            if ad != "hazir":
                raise ValueError(d)
            self.calgi, self.gecikme, self.ayarlar = d["calgi"], min(max(d["gecikme"], 0), EN_GECIK), d["ayarlar"]
            self.ses = b[1]
            self.hazir.set()
            while True:
                ad, d = self.emir.recv()
                if ad == "durum":
                    self.durum = self.degisen = d
                elif ad == "pencere":
                    self.acik = d
        except (OSError, EOFError, ValueError) as e:
            if not self.kapandi:
                self._bozuldu(str(e) if isinstance(e, ValueError) else "Eklenti kapandı ya da çöktü.")
        if self.kapandi:
            self._oldur()

    def _bozuldu(self, metin):
        self.hata, self.acik = self.hata or metin, False
        self.hazir.set()
        self._oldur()

    def _oldur(self):
        if self.surec and self.surec.poll() is None:
            self.surec.kill()

    def isle(self, x, olay=(), ayar=None, sure=0.5):
        """x: (2, BLOK) ya da çalgıda None. olay: (örnek, MIDI baytları). ayar: {ayarın adı: 0-1}. Eklenti sure saniyede yanıt vermezse kapatılır."""
        if not self.hazir.is_set() or self.hata or self.kapandi:
            return np.zeros((2, BLOK), np.float32) if x is None else x
        yeni = {k: v for k, v in (ayar or {}).items() if self.giden.get(k) != v}
        self.giden.update(yeni)
        try:
            with self.kilit:
                self.ses.send_bytes(pickle.dumps((None if x is None else np.ascontiguousarray(x, np.float32).tobytes(), list(olay), yeni), 5))
                if not self.ses.poll(sure):
                    raise OSError
                return np.frombuffer(self.ses.recv_bytes(), np.float32).reshape(2, BLOK).copy()
        except (OSError, EOFError, ValueError):
            if not self.kapandi:
                self._bozuldu("Eklenti yanıt vermedi, kapatıldı.")
            return np.zeros((2, BLOK), np.float32) if x is None else x

    def _yolla(self, *e):
        try:
            if self.hazir.is_set() and not self.hata:
                self.emir.send(e)
        except OSError:
            pass

    def pencere(self, acik=True):
        self._yolla("pencere", acik)

    def durum_iste(self):
        """Eklentinin bütün ayarları; yanıt degisen alanına düşer."""
        self._yolla("durum")

    def kapat(self):
        self.kapandi = True
        self._yolla("kapan")
        if self.surec:
            threading.Timer(2, self._oldur).start()


class Bagli:
    """Projedeki bir efekti ya da kanalı çalışan eklentisine bağlar. ayar: "yol", "ad", "durum" (base64), "bag" (denetimlerin bağlandığı ayarlar), p1-p8."""

    def __init__(self):
        self.k = None

    def esle(self, a):
        """Ayarlardaki eklentiyi açar, durumu değiştiyse yollar. Ses üretilen iş parçacığından çağrılmaz."""
        kimlik = a.get("yol", ""), a.get("ad", "")
        try:
            durum = base64.b64decode(a.get("durum") or "")
        except ValueError:  # bozuk dosya: eklenti kendi başlangıcıyla açılır
            durum = b""
        if self.k is None or self.k.kimlik != kimlik:
            self.kapat()
            if kimlik[0]:
                self.k = Konak(*kimlik, durum)
        elif durum and durum != self.k.durum:  # geri alma ya da başka proje
            self.k.durum = durum
            self.k._yolla("durum_ver", durum)

    def isle(self, a, x, olay=(), sure=0.5):
        if self.k is None:
            return np.zeros((2, BLOK), np.float32) if x is None else x
        return self.k.isle(x, olay, {ad: a[f"p{i}"] / 1000 for i, ad in enumerate(a.get("bag") or (), 1) if ad}, sure)

    @property
    def gecikme(self):
        k = self.k
        return k.gecikme if k and k.hazir.is_set() and not k.hata else 0

    def haber(self):
        """Pencereye gidecek bilgi: açılış, hata, pencerenin açık olması ve eklentide değişen durum."""
        k = self.k
        if k is None:
            return None
        durum, k.degisen = k.degisen, None
        return {"hazir": k.hazir.is_set(), "hata": k.hata, "acik": k.acik, "gecikme": k.gecikme, "ayarlar": k.ayarlar, "durum": base64.b64encode(durum).decode() if durum else ""}

    def yenile(self):
        """Çöken eklentiyi son bilinen durumuyla yeniden açar."""
        if self.k:
            k = self.k
            self.kapat()
            self.k = Konak(*k.kimlik, k.durum)

    def kapat(self):
        if self.k:
            self.k.kapat()
            self.k = None


AYARLAR = [(f"p{i}", f"Denetim {i}", 0, 1000, 0) for i in range(1, DENETIM + 1)]


# --- eklentinin işlemi ---

def _kanal_sayisi(p, calgi):
    """Eklentinin kabul ettiği ses kanalı sayısı."""
    for n in (2, 1, 4, 6, 8, 16, 32):
        try:
            p.process([], BLOK / HIZ, HIZ, n, BLOK, False) if calgi else p.process(np.zeros((n, BLOK), np.float32), HIZ, BLOK, False)
            return n
        except ValueError:
            continue
    raise ValueError("Eklentinin ses giriş çıkışı desteklenmiyor.")


def _ses_dongusu(b, p, calgi, kanal, ayarlar, gecikme):
    """Gelen her parçayı işler. pedalboard eklentinin gecikmesi kadar sesi baştan atar; çıkış kesilmesin diye kuyruk o kadar sessizlikle başlar."""
    kuyruk = np.zeros((2, gecikme), np.float32)
    try:
        while True:
            x, olay, ayar = pickle.loads(b.recv_bytes())
            for k, v in ayar.items():
                if k in ayarlar:
                    ayarlar[k].raw_value = v
            if calgi:
                y = p.process([(m, n / HIZ) for n, m in olay], BLOK / HIZ, HIZ, kanal, BLOK, False)
            else:
                x = np.frombuffer(x, np.float32).reshape(2, BLOK)
                y = p.process(x.mean(0, keepdims=True) if kanal == 1 else x if kanal == 2 else np.concatenate([x, np.zeros((kanal - 2, BLOK), np.float32)]), HIZ, BLOK, False)
            y = np.nan_to_num(y[:2] if kanal > 1 else np.repeat(y, 2, 0))
            kuyruk = np.concatenate([kuyruk, y], 1)
            if kuyruk.shape[1] < BLOK:
                kuyruk = np.pad(kuyruk, ((0, 0), (BLOK - kuyruk.shape[1], 0)))
            b.send_bytes(kuyruk[:, :BLOK].astype(np.float32).tobytes())
            kuyruk = kuyruk[:, BLOK:]
    except (EOFError, OSError):
        os._exit(0)


def calis(adres):
    from multiprocessing.connection import Listener
    VST3Plugin = _pedalboard()
    bekci = threading.Timer(25, os._exit, (1,))
    bekci.daemon = True
    bekci.start()
    with Listener(adres, authkey=os.environ.pop(ANAHTAR).encode()) as l:
        emir = l.accept()
        ses = l.accept()
    bekci.cancel()
    _, yol, ad, durum = emir.recv()
    try:
        p = VST3Plugin(yol, plugin_name=ad or None, initialization_timeout=2)
        if durum:
            p.raw_state = durum
        calgi = bool(p.is_instrument)
        kanal = _kanal_sayisi(p, calgi)
        p.reset()
        ayarlar = {k: v for k, v in p.parameters.items() if k not in ("buffer_size_frames", "sample_rate_frames")}
        gecikme = int(p.reported_latency_samples)
    except Exception as e:  # noqa: BLE001
        emir.send(("hata", str(e)[:200] or "Eklenti açılamadı."))
        os._exit(1)
    emir.send(("hazir", {"calgi": calgi, "gecikme": gecikme, "ayarlar": [(k, getattr(v, "name", k), float(v.raw_value)) for k, v in list(ayarlar.items())[:600]]}))
    threading.Thread(target=_ses_dongusu, args=(ses, p, calgi, kanal, ayarlar, gecikme), daemon=True).start()
    sira, kapa = queue.Queue(), threading.Event()

    def dinle():
        try:
            while True:
                e = emir.recv()
                if e[0] == "kapan":
                    break
                if e[0] == "pencere" and not e[1]:
                    kapa.set()
                elif e[0] == "durum_ver":
                    p.raw_state = e[1]
                elif e[0] == "durum":
                    emir.send(("durum", bytes(p.raw_state)))
                else:
                    sira.put(e)
        except (EOFError, OSError):
            pass
        os._exit(0)
    threading.Thread(target=dinle, daemon=True).start()
    while True:  # pencere ana iş parçacığını kapanana kadar tutar
        sira.get()
        kapa.clear()
        emir.send(("pencere", True))
        try:
            p.show_editor(kapa)
        except Exception:  # noqa: BLE001  penceresi olmayan eklenti
            pass
        while not sira.empty():  # açıkken yeniden istenenler
            sira.get()
        emir.send(("durum", bytes(p.raw_state)))
        emir.send(("pencere", False))


def ana(a):
    """Komut satırındaki bayrağa göre eklenti işlemini ya da taramayı çalıştırır; bayrak yoksa döner."""
    if "--eklenti" in a:
        calis(a[-1])
    elif "--eklenti-tara" in a:
        _tara_calis(a[-2], a[-1])


if __name__ == "__main__":
    ana(sys.argv)
