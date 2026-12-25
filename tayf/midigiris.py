# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""MIDI klavye ve düğmeler. Windows'un kendi arayüzünü (winmm) kullanır; başka sistemde aygıt bulunmaz."""
import ctypes
import sys

from PyQt5.QtCore import QObject, pyqtSignal

VERI, ISLEV = 0x3C3, 0x30000  # MIM_DATA, CALLBACK_FUNCTION


class MidiGiris(QObject):
    """Bütün MIDI girişlerini birden dinler. İletiler Windows'un iş parçacığından gelir; Qt sinyalleri pencereninkine taşır."""
    nota = pyqtSignal(int, int)   # perde, güç; güç 0: bırakıldı
    dugme = pyqtSignal(int, int)  # düğme no'su, değer 0-127

    def __init__(self, ebeveyn=None):
        super().__init__(ebeveyn)
        self.acik, self.adlar, self.islev = [], [], None

    def ac(self):
        """Takılı aygıtları açar, adlarını döndürür. Başka programın kullandığı aygıt atlanır."""
        self.kapat()
        if sys.platform != "win32":
            return []
        from ctypes import wintypes as w

        class Bilgi(ctypes.Structure):
            _fields_ = [("mid", w.WORD), ("pid", w.WORD), ("surum", w.UINT), ("ad", w.WCHAR * 32), ("destek", w.DWORD)]
        k = self.kutuphane = ctypes.WinDLL("winmm")
        self.islev = ctypes.WINFUNCTYPE(None, ctypes.c_void_p, w.UINT, ctypes.c_size_t, ctypes.c_size_t, ctypes.c_size_t)(self._ileti)
        k.midiInOpen.argtypes = [ctypes.POINTER(ctypes.c_void_p), w.UINT, ctypes.c_void_p, ctypes.c_size_t, w.DWORD]
        k.midiInGetDevCapsW.argtypes = [ctypes.c_size_t, ctypes.c_void_p, w.UINT]
        for f in (k.midiInStart, k.midiInStop, k.midiInReset, k.midiInClose):
            f.argtypes = [ctypes.c_void_p]
        for i in range(k.midiInGetNumDevs()):
            h, b = ctypes.c_void_p(), Bilgi()
            k.midiInGetDevCapsW(i, ctypes.byref(b), ctypes.sizeof(b))
            if k.midiInOpen(ctypes.byref(h), i, ctypes.cast(self.islev, ctypes.c_void_p), 0, ISLEV) == 0:
                k.midiInStart(h)
                self.acik.append(h)
                self.adlar.append(b.ad)
        return self.adlar

    def _ileti(self, _h, tur, _ornek, veri, _zaman):
        if tur == VERI:
            self.al(veri & 0xFF, veri >> 8 & 0x7F, veri >> 16 & 0x7F)

    def al(self, durum, a, b):
        """Bir MIDI iletisi. Kanal numarasına bakılmaz."""
        tur = durum & 0xF0
        if tur in (0x80, 0x90):
            self.nota.emit(a, b if tur == 0x90 else 0)
        elif tur == 0xB0:
            self.dugme.emit(a, b)

    def kapat(self):
        for h in self.acik:
            for f in (self.kutuphane.midiInStop, self.kutuphane.midiInReset, self.kutuphane.midiInClose):
                f(h)
        self.acik, self.adlar = [], []
