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
def F(*l):
    f = S()
    f.setFamilies(list(l))
    return f
def gdi():
    import ctypes as C
    from ctypes import wintypes as W
    class LF(C.Structure):
        _fields_ = [(x, W.LONG) for x in ("h", "w", "e", "o", "k")] + [(x, W.BYTE) for x in "abcdefgh"] + [("ad", W.WCHAR * 32)]
    g, us = C.WinDLL("gdi32"), C.WinDLL("user32")
    us.GetDC.restype = W.HDC
    dc, L = us.GetDC(None), {}
    CB = C.WINFUNCTYPE(C.c_int, C.POINTER(LF), C.c_void_p, W.DWORD, W.LPARAM)
    def geri(lf, tm, tur, _):
        k = LF.from_buffer_copy(lf.contents); L[k.ad] = k
        return 1
    ilk = LF(); ilk.f = 0
    cb = CB(geri)
    g.EnumFontFamiliesExW(W.HDC(dc), C.byref(ilk), cb, 0, 0)
    g.CreateFontIndirectW.restype = C.c_void_p; g.SelectObject.restype = C.c_void_p
    g.SelectObject.argtypes = [W.HDC, C.c_void_p]; g.DeleteObject.argtypes = [C.c_void_p]
    for k in L.values():
        f = g.CreateFontIndirectW(C.byref(k)); e = g.SelectObject(dc, f); g.GetFontData(W.HDC(dc), 0x656d616e, 0, None, 0); g.SelectObject(dc, e); g.DeleteObject(f)
    print("aile", len(L))
def ciz(f, m):
    r = QImage(300, 80, QImage.Format_RGB32); c = QPainter(r); c.setFont(f); c.drawText(5, 40, m); c.end()
"""
DENE = ['ciz(S(), "Tayf")', 'ciz(F("Segoe UI", "Segoe UI Symbol"), "Tayf")', 'ciz(F("Segoe UI", "Segoe UI Symbol"), "Tayf ▾")', 'f = S(); f.setStyleStrategy(QFont.NoFontMerging); ciz(f, "Tayf")',
        'p = QPainterPath(); p.addText(0, 0, S(), "Tayf")', 'QFontMetrics(S()).width("Tayf")', 'QFontMetrics(S()).boundingRect("Tayf")', 'QTextLayout("Tayf", S()).beginLayout()',
        'l = QTextLayout("Tayf", S()); l.beginLayout(); l.createLine(); l.endLayout()', 'r = QImage(300, 80, QImage.Format_RGB32); c = QPainter(r); c.setFont(S()); c.fontMetrics().width("Tayf"); c.end()',
        'QRawFont.fromFont(S())', 'x = QLabel("Tayf"); x.setFont(F("Segoe UI", "Segoe UI Symbol")); x.sizeHint()', 'a.setStyleSheet(a.styleSheet().replace("\'Segoe UI\';", "\'Segoe UI\', \'Segoe UI Symbol\';")); t = time.perf_counter(); QLabel("Tayf").sizeHint()',
        'gdi()', 'gdi(); t = time.perf_counter(); ciz(S(), "Tayf")', 'QFontMetrics(S()).elidedText("Tayf", Qt.ElideRight, 400)']
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
    ortam = {**os.environ, "USERPROFILE": d, "HOME": d, "PYTHONUTF8": "1", "TAYF_DIL": "tr"}
    for x in ['gdi()'] + DENE:
        kod = BAS + f"t = time.perf_counter()\n{x}\nn1 = (time.perf_counter() - t) * 1000\nt = time.perf_counter()\nprint('OLCUM', round(n1), round((time.perf_counter() - t) * 1000), {x!r})\nsys.stdout.flush()\nos._exit(0)"
        r = subprocess.run([sys.executable, "-c", kod, str(KOK / "tayf")], env=ortam, capture_output=True, encoding="utf-8", timeout=100)
        print(r.stdout.strip() or r.stderr[-600:])
