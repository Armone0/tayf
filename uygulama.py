# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Tayf'ı kaynaktan başlatır: python uygulama.py [fotoğraf]. Kod tayf/ klasöründedir."""
import runpy
import sys
from pathlib import Path

KOD = Path(__file__).resolve().parent / "tayf"
sys.path[0] = str(KOD)  # "import uygulama" bu dosyayı değil asıl kodu bulsun
runpy.run_path(str(KOD / "uygulama.py"), run_name="__main__")
