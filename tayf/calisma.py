# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""PyQt5'ten önce içe aktarılır: Microsoft C++ çalışma kitaplığının (msvcp140.dll) yenisini yükler.

PyQt5 2020'nin kitaplığını getiriyor. İşlemde ilk yüklenen kopya herkese kaldığı için Visual Studio 2022 17.10 ve sonrasıyla
derlenmiş paketler (pedalboard) onunla çöküyor. numpy yenisini getiriyor ama adı değiştirilmiş; asıl adıyla kopyalanıp yüklenir.
Hazır pakette kopyayı exe_yap.py değiştirir.
"""
import ctypes
import os
import shutil
import sys
import tempfile
from pathlib import Path


def yeni_kitaplik():
    """numpy'nin getirdiği msvcp140 dosyası, yoksa None."""
    import numpy as np  # hazır pakette gerekmez, açılışı beklettirmesin
    return next((Path(np.__file__).parent.parent / "numpy.libs").glob("msvcp140-*.dll"), None)


def _yukle():
    if sys.platform != "win32" or getattr(sys, "frozen", False):
        return True
    try:
        asil = yeni_kitaplik()
        hedef = Path(tempfile.gettempdir()) / f"tayf-{asil.stem}" / "msvcp140.dll"
        if not hedef.exists():
            hedef.parent.mkdir(parents=True, exist_ok=True)
            gecici = hedef.with_suffix(f".{os.getpid()}")
            shutil.copyfile(asil, gecici)
            gecici.replace(hedef)
        bul = ctypes.WinDLL("kernel32").GetModuleHandleW
        bul.restype, bul.argtypes = ctypes.c_void_p, [ctypes.c_wchar_p]
        return ctypes.WinDLL(str(hedef))._handle == bul("msvcp140.dll")  # eşit değilse eskisi daha önce yüklenmiş
    except (OSError, AttributeError):
        return False


HAZIR = _yukle()  # False iken pedalboard kullanılmaz: hata vermeden uygulamayı kapatır
