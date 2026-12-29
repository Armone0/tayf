# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Tayf başlarken ilk çalışan kısım: Qt'yi açar, saatin yanında bekleyen Tayf varsa işi ona bırakıp çıkar.

Görüntü kitaplıkları (numpy, OpenCV, Pillow) yüklenmeden çalışır, burada içe aktarılmamalı.
"""
import ctypes
import os
import sys
from pathlib import Path

from PyQt5.QtCore import QSettings, Qt
from PyQt5.QtWidgets import QApplication

from moduller import MODULLER, VERI

BOYUTLAR = (90, 100, 115, 130, 150)  # arayüz boyutu, Windows ekran ölçeğine göre yüzde
BOYUT = 100


def ayarlar(veri):
    veri.mkdir(exist_ok=True)
    return QSettings(str(veri / "ayarlar.ini"), QSettings.IniFormat)


def tam(s, ad, yoksa):
    """Tam sayı ayar; dosya elle bozulduysa varsayılanı."""
    try:
        return int(s.value(ad, yoksa))
    except (TypeError, ValueError):
        return yoksa


def arayuz_boyutu(veri):
    y = tam(ayarlar(veri), "arayuz_boyutu", BOYUT)
    return y if y in BOYUTLAR else BOYUT


def qt(veri):
    """QApplication; daha önce açıldıysa o."""
    if QApplication.instance():
        return QApplication.instance()
    os.environ.setdefault("QT_SCALE_FACTOR", str(arayuz_boyutu(veri) / 100))  # QApplication'dan önce verilmeli
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps)
    if sys.platform == "win32":  # görev çubuğunda Python'un değil uygulamanın simgesi görünsün
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Tayf")
    a = QApplication(sys.argv)
    a.setStyle("Fusion")
    return a


def modul_secimi():
    """Masaüstü halkasında seçilen modül: Tayf.exe --modul 8"""
    if "--modul" in sys.argv[:-1]:
        i = sys.argv[sys.argv.index("--modul") + 1]
        if i.isdigit() and int(i) < len(MODULLER):
            return int(i)
    return None


def basla():
    """QApplication; dönen nesne tutulmazsa Qt hemen kapanır. Açık Tayf işi üstlendiyse program burada biter."""
    a, modul = qt(VERI), modul_secimi()
    if modul is not None:
        import simgehalka
        if simgehalka.gonder(modul):
            sys.exit(0)  # Tayf açıkmış, modül orada geldi
    elif not any(x.startswith("--guncelle") for x in sys.argv):  # güncellemeden sonraki ilk açılış sonucu kendi gösterir
        import tepsi
        if tepsi.uyandir(VERI, Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ""):
            sys.exit(0)  # saatin yanında bekleyen Tayf açıldı
    return a
