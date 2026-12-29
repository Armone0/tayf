# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Masaüstündeki Tayf simgesine Ctrl + sağ tıklayınca açılan modül halkası. Ayarlar > Genel'den açılır, kapalı gelir.

Tayf kapalıyken de çalışsın diye ayrı bir işlemdir: Tayf.exe --simge-halkasi (sonuna "kapat" yazılırsa çalışanı kapatır).
Windows'la birlikte başlar, görüntü kitaplıklarını yüklemez. Fareyi sürekli dinlemez: saniyede 20 kez Ctrl'ye bakar, fareyi yalnız
Ctrl basılı ve imleç Tayf simgesinin üstündeyken yakalar; böylece Windows'un kendi sağ tık menüsü açılmaz.
"""
import ctypes
import os
import sys
import time
from pathlib import Path

from PyQt5 import sip
from PyQt5.QtCore import QCoreApplication, QObject, QPointF, QProcess, QSettings, QStandardPaths, Qt, QTimer
from PyQt5.QtGui import QCursor, QGuiApplication
from PyQt5.QtNetwork import QLocalServer, QLocalSocket
from PyQt5.QtWidgets import QApplication

import dil
import gecis
import halka
import tema
from moduller import DALLAR, MODULLER, VERI, kanal

KAYIT = r"Software\Microsoft\Windows\CurrentVersion\Run", "TayfSimgeHalkasi"
ARALIK = 50  # ms
WINDOWS = sys.platform == "win32"


# --- işlemler arası ---

def _komut(*ek):
    """Bu Tayf'ı başlatan program ve değişkenleri; kaynaktan çalışırken pencereli olmayan Python."""
    if getattr(sys, "frozen", False):
        return sys.executable, list(ek)
    p = Path(sys.executable).with_name("pythonw.exe")
    return str(p if p.exists() else sys.executable), [str(Path(__file__).resolve().with_name("uygulama.py")), *ek]


def _baglan(ad):
    s = QLocalSocket()
    s.connectToServer(ad)
    return s if s.waitForConnected(200) else None


def gonder(i, veri=VERI):
    """Açık ya da saatin yanında bekleyen Tayf'ta modülü öne getirir. False: Tayf kapalı."""
    s = _baglan(kanal(veri) + "-modul")
    if not s:
        return False
    if WINDOWS:
        ctypes.windll.user32.AllowSetForegroundWindow(-1)  # yoksa Windows Tayf'ı öne getirmez, görev çubuğunda yanıp söner
    s.write(b"%d\n" % i)
    s.waitForDisconnected(2000)  # Tayf okuyunca kapatır; Windows'ta erken kapanan kanalın yazısı kaybolabiliyor
    return True


def durdur(veri=VERI):
    """Arkada bekleyeni kapatır ve bitmesini bekler; False: çalışan yoktu."""
    s = _baglan(kanal(veri) + "-simge")
    if not s:
        return False
    no = int(bytes(s.readLine())) if s.canReadLine() or s.waitForReadyRead(2000) else 0
    k32 = ctypes.WinDLL("kernel32") if WINDOWS else None
    if k32:
        k32.OpenProcess.restype = ctypes.c_void_p
        islem = ctypes.c_void_p(k32.OpenProcess(0x100000, False, no))  # SYNCHRONIZE
    s.write(b"kapat\n")
    s.waitForBytesWritten(1000)
    if k32 and islem:
        k32.WaitForSingleObject(islem, 5000)  # program dosyaları kurulum için boşalsın
        k32.CloseHandle(islem)
    return True


def ayarla(acik):
    """Windows'la birlikte başlamayı açar ya da kapatır, arkadaki işlemi de ona uydurur."""
    if not WINDOWS:
        return
    import winreg
    p, d = _komut("--simge-halkasi")
    komut = " ".join(f'"{x}"' for x in (p, *d))
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, KAYIT[0], 0, winreg.KEY_READ | winreg.KEY_WRITE) as k:
        try:
            eski = winreg.QueryValueEx(k, KAYIT[1])[0]
        except FileNotFoundError:
            eski = None
        if acik:
            if eski != komut:  # yeni açıldı ya da Tayf'ın yeri değişti
                winreg.SetValueEx(k, KAYIT[1], 0, winreg.REG_SZ, komut)
                durdur()
            if not _baglan(kanal(VERI) + "-simge"):
                _baslat(p, d)
        elif eski is not None:
            winreg.DeleteValue(k, KAYIT[1])
            durdur()


def _baslat(p, d):
    boy = os.environ.pop("QT_SCALE_FACTOR", None)  # yeni işlem kendi ayarını okusun
    try:
        return QProcess.startDetached(p, d)
    finally:
        if boy is not None:
            os.environ["QT_SCALE_FACTOR"] = boy


# --- masaüstündeki simge ---

class _Nokta(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


class _Varyant(ctypes.Structure):
    _fields_ = [("tur", ctypes.c_ushort), ("bos", ctypes.c_ushort * 3), ("deger", ctypes.c_longlong), ("ek", ctypes.c_longlong)]


if WINDOWS:
    _P = ctypes.c_void_p
    _KANCA = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, ctypes.c_size_t, ctypes.POINTER(_Nokta))  # MSLLHOOKSTRUCT imlecin yeriyle başlar

    def _islev(kitaplik, ad, donen, *alan):
        f = getattr(kitaplik, ad)
        f.restype, f.argtypes = donen, alan
        return f

    # Kendi kopyaları: başka modüllerin aynı işlevlere verdiği türler bozulmasın
    _u32, _acc, _ole = ctypes.WinDLL("user32"), ctypes.WinDLL("oleacc"), ctypes.WinDLL("oleaut32")
    _tus = _islev(_u32, "GetAsyncKeyState", ctypes.c_short, ctypes.c_int)
    _imlec = _islev(_u32, "GetCursorPos", ctypes.c_int, ctypes.POINTER(_Nokta))
    _pencere = _islev(_u32, "WindowFromPoint", _P, _Nokta)
    _ust = _islev(_u32, "GetAncestor", _P, _P, ctypes.c_uint)
    _sinif = _islev(_u32, "GetClassNameW", ctypes.c_int, _P, ctypes.c_wchar_p, ctypes.c_int)
    _kanca_tak = _islev(_u32, "SetWindowsHookExW", _P, ctypes.c_int, _KANCA, _P, ctypes.c_uint)
    _kanca_sok = _islev(_u32, "UnhookWindowsHookEx", ctypes.c_int, _P)
    _sonraki = _islev(_u32, "CallNextHookEx", ctypes.c_ssize_t, _P, ctypes.c_int, ctypes.c_size_t, ctypes.POINTER(_Nokta))
    _kendim = _islev(ctypes.WinDLL("kernel32"), "GetModuleHandleW", _P, ctypes.c_wchar_p)
    _noktadaki = _islev(_acc, "AccessibleObjectFromPoint", ctypes.c_long, _Nokta, ctypes.POINTER(_P), ctypes.POINTER(_Varyant))
    _metin_sil = _islev(_ole, "SysFreeString", None, _P)

    def _yontem(nesne, sira, *alan):
        tablo = ctypes.cast(ctypes.cast(nesne, ctypes.POINTER(_P))[0], ctypes.POINTER(_P))
        return ctypes.WINFUNCTYPE(ctypes.c_long, _P, *alan)(tablo[sira])


def _sinif_adi(w):
    s = ctypes.create_unicode_buffer(64)
    _sinif(w, s, 64)
    return s.value


def _tayf_mi(ad):
    """Masaüstünde bu adla görünen simge Tayf'ı mı açıyor?"""
    for d in (*QStandardPaths.standardLocations(QStandardPaths.DesktopLocation), str(Path(os.environ.get("PUBLIC", r"C:\Users\Public")) / "Desktop")):
        try:
            for f in Path(d).iterdir():
                if ad not in (f.name, f.stem):
                    continue
                if f.name.lower() == "tayf.exe":
                    return True
                if f.suffix.lower() == ".lnk":
                    b = f.read_bytes().lower()
                    if b"tayf.exe" in b or "tayf.exe".encode("utf-16-le") in b:
                        return True
        except OSError:  # klasör yok ya da okunamıyor
            pass
    return False


def simge_alti(n):
    """Noktada masaüstünün Tayf simgesi varsa ekrandaki yeri (sol, üst, sağ, alt), yoksa None."""
    w = _pencere(n)
    if not w or _sinif_adi(w) != "SysListView32" or _sinif_adi(_ust(w, 2)) not in ("Progman", "WorkerW"):  # 2: GA_ROOT
        return None
    nesne, v = _P(), _Varyant()
    if _noktadaki(n, ctypes.byref(nesne), ctypes.byref(v)) or not nesne:
        return None
    try:
        if v.tur != 3 or not v.deger & 0xffffffff:  # simge değil, listenin kendisi
            return None
        metin = _P()
        if _yontem(nesne, 10, _Varyant, ctypes.POINTER(_P))(nesne, v, ctypes.byref(metin)) or not metin:  # get_accName
            return None
        ad = ctypes.wstring_at(metin.value)
        _metin_sil(metin)
        r = [ctypes.c_long() for _ in range(4)]
        if _yontem(nesne, 22, *[ctypes.POINTER(ctypes.c_long)] * 4, _Varyant)(nesne, *map(ctypes.byref, r), v) or not _tayf_mi(ad):  # accLocation
            return None
        x, y, en, boy = (k.value for k in r)
        return x, y, x + en, y + boy
    finally:
        _yontem(nesne, 2)(nesne)  # Release


class Bekci(QObject):
    """Ctrl basılıyken imlecin altındaki simgeye bakar, Tayf'ınkiyse sağ tıkı alıp halkayı açar."""

    def __init__(self, veri=VERI):
        super().__init__()
        self.veri, self.kanca, self.yer, self.son, self.yutulan, self.halka, self.acilan = veri, None, None, None, False, None, 0.0
        self.geri = _KANCA(self._fare) if WINDOWS else None  # atılırsa Windows silinmiş işlevi çağırır
        self.sunucu = QLocalServer(self)
        self.sunucu.setSocketOptions(QLocalServer.UserAccessOption)
        self.sunucu.newConnection.connect(self._baglandi)
        self.sunucu.listen(kanal(veri) + "-simge")
        self.saat = QTimer(self, interval=ARALIK, timeout=self._bak)
        if WINDOWS:
            self.saat.start()

    def _baglandi(self):
        s = self.sunucu.nextPendingConnection()
        s.disconnected.connect(s.deleteLater)
        s.readyRead.connect(lambda: s.canReadLine() and bytes(s.readLine()) == b"kapat\n" and self.bitir())
        s.write(b"%d\n" % os.getpid())

    def bitir(self):
        self.saat.stop()
        self._birak()
        self.sunucu.close()
        QCoreApplication.quit()

    # --- fare ---

    def _birak(self):
        if self.kanca:
            _kanca_sok(self.kanca)
        self.kanca = self.yer = self.son = None
        self.yutulan = False

    def _acik(self):
        return self.halka is not None and not sip.isdeleted(self.halka) and not self.halka.kapaniyor

    def _bak(self):
        n = _Nokta()
        if self._acik():
            _imlec(ctypes.byref(n))
            if _tus(0x1B) & 0x8000 or (_tus(1) | _tus(2)) & 0x8000 and _pencere(n) != int(self.halka.winId()):  # Esc ya da halkanın dışına tıklandı
                self.halka.kapat()
        if self.yutulan:  # bırakması da yutulacak
            return
        if not _tus(0x11) & 0x8000:  # Ctrl
            if self.kanca or self.son:
                self._birak()
            return
        _imlec(ctypes.byref(n))
        if (n.x, n.y) == self.son:
            return
        self.son, self.yer = (n.x, n.y), simge_alti(n)
        if self.yer and not self.kanca:
            self.kanca = _kanca_tak(14, self.geri, _kendim(None), 0)  # WH_MOUSE_LL
        elif self.kanca and not self.yer:
            self._birak()

    def _fare(self, kod, ileti, n):
        if kod == 0:
            x, y = n[0].x, n[0].y
            if ileti == 0x204 and self.yer and self.yer[0] <= x < self.yer[2] and self.yer[1] <= y < self.yer[3]:  # WM_RBUTTONDOWN
                self.yutulan = True
                QTimer.singleShot(0, self.ac)
                return 1
            if ileti == 0x205 and self.yutulan:  # WM_RBUTTONUP
                self.yutulan = False
                return 1
        return _sonraki(self.kanca, kod, ileti, n)

    # --- halka ---

    def ac(self, q=None):
        """q: ekrandaki yer; verilmezse imleç."""
        if self._acik():
            self.halka.kapat(True)
        s = QSettings(str(self.veri / "ayarlar.ini"), QSettings.IniFormat)
        ad, vurgu = s.value("tema", "obsidyen"), s.value("vurgu", "amber")
        tema.uygula(ad if ad in tema.TEMALAR else "obsidyen", vurgu if vurgu in tema.VURGULAR else "amber")
        k = dil.secili(s.value("dil", ""))
        if k != dil.KOD:
            dil.yukle(k)
        gecis.ANIMASYON = {"acik": True, "kapali": False}.get(s.value("animasyon", ""))
        q = q or QCursor.pos()
        ekran = (QGuiApplication.screenAt(q) or QGuiApplication.primaryScreen()).availableGeometry()
        sira = [(i, renk) for renk, (_, dal) in zip(tema.LOGO, DALLAR) for i in dal if isinstance(i, int)]  # aynı dalın modülleri yan yana
        kusak = halka.Kusak(62, 152, -180 / len(sira), 360, [
            halka.Dilim(MODULLER[i][0], MODULLER[i][2], lambda i=i: self.modul_ac(i), MODULLER[i][1], MODULLER[i][0], renk) for i, renk in sira])
        orta = halka.Dilim("Tayf", "Modül seç", lambda: None)
        self.halka = halka.Halka(None, QPointF(q), lambda: [kusak], lambda: orta, ekran=ekran)

    def modul_ac(self, i):
        """Tayf açıksa orada, değilse başlatıp açar."""
        if gonder(i, self.veri):
            return
        if time.monotonic() - self.acilan < 20:  # az önce başlatıldı, daha dinlemiyor: ikinci Tayf açılmasın
            QTimer.singleShot(500, lambda: self.modul_ac(i))
            return
        self.acilan = time.monotonic()
        p, d = _komut("--modul", str(i))
        _baslat(p, d)


def ana(argv):
    if argv[-1] == "kapat":
        a = QCoreApplication(argv)  # noqa: F841
        sys.exit(0 if durdur() else 1)
    VERI.mkdir(exist_ok=True)
    try:
        boy = int(QSettings(str(VERI / "ayarlar.ini"), QSettings.IniFormat).value("arayuz_boyutu", 100))
    except (TypeError, ValueError):
        boy = 100
    os.environ.setdefault("QT_SCALE_FACTOR", str(min(max(boy, 90), 150) / 100))
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps)
    a = QApplication(argv)
    a.setQuitOnLastWindowClosed(False)
    if _baglan(kanal(VERI) + "-simge"):
        sys.exit(0)  # zaten çalışıyor
    b = Bekci()  # noqa: F841  atılırsa durur
    sys.exit(a.exec_())
