# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Uygulamayı dist/Tayf/Tayf.exe olarak paketler. Çalıştır: python exe_yap.py"""
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image
from PyQt5.QtGui import QGuiApplication

KOK = Path(__file__).resolve().parent
sys.path.insert(0, str(KOK / "tayf"))
import arkaplan  # noqa: E402
import calisma  # noqa: E402
import tema  # noqa: E402
import zeka  # noqa: E402

HEDEF = KOK / "dist" / "Tayf"
CIKTI = KOK / "build" / "dist" / "Tayf"  # sınamayı geçince HEDEF'in yerine geçer
GEREKSIZ = ["tkinter", "matplotlib", "scipy", "pandas", "IPython", "numba", "torch", "PySide6", "PyQt6", "pytest", "pygame",
            "PyQt5.QtWebEngineWidgets", "PyQt5.QtQml", "PyQt5.QtQuick", "PyQt5.QtTest"]

uyg = QGuiApplication([])
(KOK / "build").mkdir(exist_ok=True)
tema.uygulama_simgesi().save(str(KOK / "build" / "simge.png"))
Image.open(KOK / "build" / "simge.png").save(KOK / "build" / "simge.ico", sizes=[(b, b) for b in (16, 24, 32, 48, 64, 128, 256)])
subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--windowed", "--name", "Tayf", "--log-level", "WARN",
                "--icon", str(KOK / "build" / "simge.ico"), "--specpath", str(KOK / "build"),
                "--workpath", str(KOK / "build"), "--distpath", str(CIKTI.parent), *(a for f in (arkaplan.MODEL, zeka.NESNE, *zeka.TIKLA, zeka.BUYUT, zeka.KLASOR / "buyut-LISANS.txt", arkaplan.KISI, zeka.KLASOR / "kisi-LISANS.txt", arkaplan.MANZARA, zeka.KLASOR / "manzara-LISANS.txt", arkaplan.DERINLIK, zeka.KLASOR / "derinlik-LISANS.txt") for a in ("--add-data", f"{f};model")),
                "--add-data", f"{KOK / 'CHANGELOG.md'};.", "--add-data", f"{tema.YAZI_TIPI};yazi_tipi", "--add-data", f"{KOK / 'tayf' / 'dil'};dil", "--add-data", f"{KOK / 'tayf' / 'kayitlar'};kayitlar", "--add-data", f"{KOK / 'tayf' / 'mockuplar'};mockuplar", "--add-data", f"{KOK / 'tayf' / 'ders_foto'};ders_foto", "--collect-all", "pypdfium2", "--collect-all", "pypdfium2_raw",
                *(a for g in GEREKSIZ for a in ("--exclude-module", g)), str(KOK / "tayf" / "uygulama.py")], check=True)
for desen in ("opencv_videoio_ffmpeg*.dll", "opengl32sw.dll"):  # video ve yazılımsal OpenGL kullanılmıyor
    for f in CIKTI.rglob(desen):
        f.unlink()
for f in CIKTI.rglob("msvcp140.dll"):  # PyQt5'in eski kopyasıyla pedalboard çöküyor, bak: calisma.py
    shutil.copyfile(calisma.yeni_kitaplik(), f)
kod = subprocess.run([CIKTI / "Tayf.exe", "--kontrol"], timeout=60).returncode
boyut = sum(f.stat().st_size for f in CIKTI.rglob("*") if f.is_file()) / 1e6
if kod:
    sys.exit(f"BOZUK, kod {kod}: {CIKTI}")
eski = KOK / "build" / "eski"
halka = subprocess.run([CIKTI / "Tayf.exe", "--simge-halkasi", "kapat"], timeout=60).returncode == 0  # masaüstü halkası eski klasörü tutmasın
shutil.rmtree(eski, ignore_errors=True)
try:
    if b"Tayf" in subprocess.run(["tasklist", "/nh", "/fi", "imagename eq Tayf.exe"], capture_output=True).stdout:
        raise PermissionError  # klasör adı uygulama açıkken de değişebiliyor; pencere eski sürümde kalırdı
    if HEDEF.exists():
        HEDEF.rename(eski)
except PermissionError:
    sys.exit(f"Yeni sürüm hazır ama uygulama açık olduğu için yerine konamadı: {CIKTI}\nUygulamayı kapatıp yeniden çalıştır.")
HEDEF.parent.mkdir(exist_ok=True)
CIKTI.rename(HEDEF)
if halka:
    subprocess.Popen([HEDEF / "Tayf.exe", "--simge-halkasi"])
print(f"tamam: {HEDEF / 'Tayf.exe'} ({boyut:.0f} MB)")
