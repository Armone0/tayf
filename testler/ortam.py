# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Testler tayf/ klasöründeki kodu bulsun."""
import os
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK / "tayf"))
os.environ.setdefault("TAYF_DIL", "tr")  # test bilgisayarının dili ne olursa olsun
