# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Açılış: ana menü ekrana gelene kadar geçen süre. Çalıştır: python testler/test_acilis.py"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
# Ayrı işlemde çalışır: bu testin yükledikleri ölçüye karışmasın
COCUK = """
import time
t = [time.perf_counter()]
olc = lambda ad: (t.append(time.perf_counter()), sure.__setitem__(ad, round((t[-1] - t[-2]) * 1000)))
sure = {}
import json, os, sys
import cProfile, pstats, io
PR = cProfile.Profile()
sys.path.insert(0, sys.argv.pop(1))
import uygulama as u
olc("yükleme")
a = u.uygulama()
olc("tema ve yazılar")
PR.enable()
p = u.Pencere()
PR.disable()
f = io.StringIO()
st = pstats.Stats(PR, stream=f)
st.sort_stats('tottime').print_stats(25)
st.sort_stats('cumtime').print_stats(45)
print(f.getvalue())
olc("pencere")
p.menu_goster()
a.processEvents()
olc("ana menü")
p.tepsi.dinle(u.VERI)
p.kurtarma_baslat()
olc("kalan")
sure["toplam"] = round((t[-1] - t[0]) * 1000)
print(json.dumps([sure, sorted(sys.modules)]))
sys.stdout.flush()
os._exit(0)
"""


def ac(ev):
    ortam = {**os.environ, "USERPROFILE": str(ev), "HOME": str(ev), "PYTHONUTF8": "1", "TAYF_DIL": "tr"}
    r = subprocess.run([sys.executable, "-c", COCUK, str(KOK / "tayf")], env=ortam, capture_output=True, encoding="utf-8", timeout=120)
    assert r.returncode == 0, r.stderr
    if not hasattr(ac, 'n'):
        ac.n = 1
        print(r.stdout)
    return json.loads(r.stdout.splitlines()[-1])


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        for n in range(4):
            sure, yuklenen = ac(Path(d))
            print("açılış (ms)", sure)
    print("tamam açılış")
