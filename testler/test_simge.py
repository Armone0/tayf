# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Masaüstündeki Tayf simgesinin modül halkası. Windows'ta gerçek masaüstünde gerçek fareyle denenir. Çalıştır: python testler/test_simge.py [görüntü klasörü]"""
import ctypes
import os
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from PyQt5.QtCore import QPoint, QPointF, QRect, QStandardPaths, Qt
from PyQt5.QtNetwork import QLocalSocket
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QWidget

import ortam  # noqa: F401  tayf/ yolunu ekler, ilk sırada kalmalı
import simgehalka
import tepsi
from moduller import MODULLER, kanal

CIKTI = Path(sys.argv[1]) if len(sys.argv) > 1 else None


def bekle(kosul, sn=5):
    for _ in range(int(sn * 50)):
        if kosul():
            return
        QTest.qWait(20)
    raise AssertionError("beklenen olmadı")


def dilim(h, ad):
    return h.yeri(next(no for no, d, *_ in h._dilimler() if d.ad == ad)).toPoint()


def halka_testi(b):
    """Halka ekranın dışına taşmaz, dilim seçilen modülü bildirir."""
    secilen, b.modul_ac = [], lambda i: secilen.append(i)
    ekran = QApplication.primaryScreen().availableGeometry()
    for q in (ekran.topLeft(), ekran.center(), ekran.bottomRight()):
        b.ac(QPoint(q))
        h = b.halka
        QTest.qWait(400)
        assert h.isWindow() and ekran.adjusted(-1, -1, 1, 1).contains(h.geometry()), (q, h.geometry())
        assert [d.ad for d in h.kusaklar[0].dilimler] == ["Ülgen", "Ayzıt", "Umay", "Tulpar", "Mergen", "Akana", "Ulukayın", "Bitig", "Alaz", "Korkut", "Tepegöz"]
    if CIKTI:
        h.grab().save(str(CIKTI / "simge_halkasi.png"))
    QTest.mouseClick(h, Qt.LeftButton, pos=dilim(h, "Akana"))
    bekle(lambda: secilen)
    assert secilen == [8]
    del b.modul_ac


class Pencere(QWidget):
    """tepsi.Tepsi'nin beklediği kadarı."""
    gelen = None

    def bolume_git(self, i):
        self.gelen = i


def kanal_testi(veri):
    """Seçim açık Tayf'a gider; kapalıysa bir kez başlatılır."""
    assert not simgehalka.gonder(3, veri)
    b, baslayan = simgehalka.Bekci(veri), []
    eski, simgehalka._baslat = simgehalka._baslat, lambda p, d: baslayan.append(d)
    gonder = simgehalka.gonder

    def ayri(*a):  # gerçekte iki ayrı işlem: gönderen beklerken Tayf okuyabilsin
        sonuc = []
        t = threading.Thread(target=lambda: sonuc.append(gonder(*a)))
        t.start()
        while t.is_alive():
            QTest.qWait(10)
        return sonuc[0]
    simgehalka.gonder = ayri
    try:
        b.modul_ac(5)
        b.modul_ac(5)
        assert len(baslayan) == 1 and baslayan[0][-2:] == ["--modul", "5"]
        p = Pencere()
        t = tepsi.Tepsi(p, veri)
        t.dinle(veri)
        bekle(lambda: p.gelen == 5)  # başlayan Tayf dinlemeye geçince ikinci seçim ona ulaşır
        for metin, sonuc in ((b"2\n", 2), (b"99\n", 2), (b"../x\n", 2), (b"0\n", 0)):
            s = QLocalSocket()
            s.connectToServer(kanal(veri) + "-modul")
            assert s.waitForConnected(1000)
            s.write(metin)
            QTest.qWait(150)
            assert p.gelen == sonuc, metin
        assert len(baslayan) == 1
    finally:
        simgehalka._baslat, simgehalka.gonder = eski, gonder
    halka_testi(b)
    b.sunucu.close()
    b.saat.stop()


def islem_testi(d):
    """Ayrı işlem olarak başlar, ikincisi hemen çıkar, "kapat" ile biter. Görüntü kitaplıklarını yüklemez."""
    ortam_ = {**os.environ, "HOME": str(d), "USERPROFILE": str(d)}
    komut = [sys.executable, str(ortam.KOK / "tayf" / "uygulama.py"), "--simge-halkasi"]
    assert subprocess.run([*komut, "kapat"], env=ortam_, timeout=60).returncode == 1
    p = subprocess.Popen(komut, env=ortam_)
    try:
        ad = kanal(d / ".foto_duzenleyici") + "-simge"
        bekle(lambda: simgehalka._baglan(ad), 30)
        assert subprocess.run(komut, env=ortam_, timeout=60).returncode == 0
        assert p.poll() is None
        assert subprocess.run([*komut, "kapat"], env=ortam_, timeout=60).returncode == 0
        assert p.wait(10) == 0
    finally:
        p.kill()
    agir = "import sys; sys.path.insert(0, sys.argv[1]); import simgehalka; print([m for m in ('cv2', 'numpy', 'PIL', 'onnxruntime') if m in sys.modules])"
    assert subprocess.run([sys.executable, "-c", agir, str(ortam.KOK / "tayf")], capture_output=True, text=True, timeout=60).stdout.strip() == "[]"


def masaustu_testi(veri):
    """Gerçek masaüstü: Ctrl + sağ tık halkayı açar ve Windows'un menüsünü açmaz; Ctrl'siz sağ tıka ve boş yere dokunmaz."""
    u = ctypes.WinDLL("user32")
    u.FindWindowW.restype = ctypes.c_void_p
    if not u.FindWindowW("Progman", None):
        print("   masaüstü yok, atlandı")
        return
    masa = Path(QStandardPaths.writableLocation(QStandardPaths.DesktopLocation))
    kisayol = masa / "Tayf deneme.lnk"
    subprocess.run(["powershell", "-NoProfile", "-Command", (
        f"$k = (New-Object -ComObject WScript.Shell).CreateShortcut('{kisayol}'); $k.TargetPath = 'C:\\Windows\\Tayf.exe'; $k.Save();"
        "(New-Object -ComObject Shell.Application).MinimizeAll()")], check=True, timeout=60)
    N, CTRL = simgehalka._Nokta, 0x11
    try:
        assert simgehalka._tayf_mi("Tayf deneme") and not simgehalka._tayf_mi("Tayf")
        yer = [None]

        def ara():
            yer[0] = next((r for x in range(30, u.GetSystemMetrics(0), 40) for y in range(20, u.GetSystemMetrics(1) - 60, 30) if (r := simgehalka.simge_alti(N(x, y)))), None)
            return yer[0]
        bekle(ara, 20)
        sol, ust, sag, alt = yer[0]
        x, y = (sol + sag) // 2, (ust + alt) // 2
        b = simgehalka.Bekci(veri)
        secilen, b.modul_ac = [], lambda i: secilen.append(i)

        def menu():  # Windows'un sağ tık menüsü açık mı
            return any(simgehalka._sinif_adi(simgehalka._pencere(N(x + a, y + c))) != "SysListView32" for a, c in ((12, 12), (30, 40)))

        def tikla(tus):
            for o in ((8, 16) if tus == "sag" else (2, 4)):
                u.mouse_event(o, 0, 0, 0, 0)
                QTest.qWait(60)
        # Ctrl yokken dinlenmez
        u.SetCursorPos(x, y)
        QTest.qWait(200)
        assert not b.kanca
        # Ctrl + sağ tık
        u.keybd_event(CTRL, 0, 0, 0)
        QTest.qWait(250)
        assert b.kanca and b.yer
        tikla("sag")
        bekle(b._acik)
        u.keybd_event(CTRL, 0, 2, 0)
        QTest.qWait(500)
        assert b._acik() and not b.kanca and b.halka.isVisible(), "tuşlar bırakılınca halka açık kalır"
        if CIKTI:
            QApplication.primaryScreen().grabWindow(0).save(str(CIKTI / "masaustu.png"))
        q, o = b.halka.mapToGlobal(dilim(b.halka, "Mergen")), QApplication.primaryScreen().devicePixelRatio()
        u.SetCursorPos(int(q.x() * o), int(q.y() * o))
        QTest.qWait(150)
        tikla("sol")
        bekle(lambda: secilen)
        assert secilen == [6]
        QTest.qWait(400)
        u.SetCursorPos(x, y)
        assert not b._acik() and not menu(), "Windows'un menüsü açılmamalı"
        # dışarı tıklayınca ve Esc ile kapanır
        for kapat in ("sol", "esc"):
            b.ac(QPoint(600, 400))
            QTest.qWait(400)
            if kapat == "sol":
                u.SetCursorPos(u.GetSystemMetrics(0) - 40, 200)
                u.mouse_event(2, 0, 0, 0, 0)
                QTest.qWait(150)
                u.mouse_event(4, 0, 0, 0, 0)
            else:
                u.keybd_event(0x1B, 0, 0, 0)
                QTest.qWait(150)
                u.keybd_event(0x1B, 0, 2, 0)
            bekle(lambda: not b._acik())
        # boş yerde Ctrl basılıyken de dinlenmez
        u.SetCursorPos(u.GetSystemMetrics(0) - 40, 200)
        u.keybd_event(CTRL, 0, 0, 0)
        QTest.qWait(250)
        assert not b.kanca
        u.keybd_event(CTRL, 0, 2, 0)
        b.saat.stop()
        b._birak()
        print("   gerçek masaüstünde denendi")
    finally:
        u.keybd_event(CTRL, 0, 2, 0)
        kisayol.unlink(missing_ok=True)


if __name__ == "__main__":
    uyg = QApplication(sys.argv[:1])
    uyg.setQuitOnLastWindowClosed(False)
    with tempfile.TemporaryDirectory() as k:
        kanal_testi(Path(k) / "veri")
        islem_testi(Path(k))
        if sys.platform == "win32":
            masaustu_testi(Path(k) / "veri")
    print("tamam")
