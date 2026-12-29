"""GEÇİCİ ölçüm"""
import os, subprocess, sys, tempfile
from pathlib import Path
KOK = Path(__file__).resolve().parent.parent
BAS = """
import sys, time, os
sys.path.insert(0, sys.argv.pop(1))
import uygulama as u, menu, tema
from PyQt5.QtGui import *
from PyQt5.QtWidgets import *
from PyQt5.QtCore import *
a = u.uygulama()
def S(ad="Segoe UI", w=None):
    f = QFont(ad)
    if w: f.setWeight(w)
    return f
def ciz(f, m):
    r = QImage(300, 80, QImage.Format_RGB32); c = QPainter(r); c.setFont(f); c.drawText(5, 40, m); c.end()
"""
DENE = ['QFontMetrics(S()).width("Tayf")', 'QFontMetrics(S()).width("0")', 'QFontMetrics(S()).width("ğüşıöçİ“”·")', 'QFontMetrics(S(w=600//10)).width("Tayf")', 'QFontMetrics(S(w=63)).width("Tayf")',
        'QFontMetrics(QFont()).width("Tayf")', 'ciz(S(), "Tayf")', 'ciz(S(w=63), "Tayf")', 'QLabel("Tayf").sizeHint()', 'QPushButton("Tayf").sizeHint()', 'QLineEdit("0").sizeHint()',
        'x = QDoubleSpinBox(); x.setDecimals(1)', 'x = QDoubleSpinBox(objectName="deger"); x.ensurePolished(); x.setDecimals(1)', 'QFontMetrics(S()).width("▾")', 'QFontMetrics(S()).width("\\u200e")', 'QFontMetrics(S()).width("0\\u2028")', 'QFontDatabase().families()',
        'QFontMetrics(S()).elidedText("Tayf fotoğraf uygulaması", Qt.ElideRight, 40)', 'QFontInfo(S()).family()', 'QFontInfo(S("Yok Boyle")).family()']
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
    ortam = {**os.environ, "USERPROFILE": d, "HOME": d, "PYTHONUTF8": "1", "TAYF_DIL": "tr"}
    for x in DENE[-1:] + DENE:
        kod = BAS + f"t = time.perf_counter()\n{x}\nn1 = (time.perf_counter() - t) * 1000\nt = time.perf_counter()\n{x}\nprint('OLCUM', round(n1), round((time.perf_counter() - t) * 1000), {x!r})\nsys.stdout.flush()\nos._exit(0)"
        r = subprocess.run([sys.executable, "-c", kod, str(KOK / "tayf")], env=ortam, capture_output=True, encoding="utf-8", timeout=100)
        print(r.stdout.strip() or r.stderr[-600:])
