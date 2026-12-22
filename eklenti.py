# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Eklentiler: tek dosyalık Python süzgeçleri. Arayüzden bağımsız.

Eklenti, uygula(rgb) adlı bir işlevdir: yükseklik x genişlik x 3 boyutunda uint8 dizi alır, aynı boyutta uint8 dizi döndürür.
Kodu bilgisayarda her şeyi yapabilir; bu yüzden yalnızca kullanıcı onaylayınca çalıştırılır (bkz. Studyo.eklenti_calistir).
"""
import traceback

import numpy as np

ORNEK = '''"""Örnek Tayf eklentisi: görüntüyü sıcak tonlu siyah beyaza çevirir.

rgb: yükseklik x genişlik x 3 boyutunda, 0-255 arası sayılar (NumPy uint8).
Aynı boyutta bir uint8 dizi döndür. numpy, cv2 ve PIL kullanabilirsin.
"""
import cv2
import numpy as np


def uygula(rgb):
    gri = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)[..., None]
    return np.clip(gri * np.array([1.08, 1.0, 0.86]), 0, 255).astype(np.uint8)
'''


def calistir(kod, ad, rgb):
    """kod (bayt) içindeki uygula(rgb) sonucunu döndürür; eklentinin her hatası satır numarasıyla ValueError olur."""
    try:
        alan = {"__name__": "tayf_eklenti", "__file__": ad}
        exec(compile(kod, ad, "exec"), alan)
        sonuc = alan["uygula"](rgb.copy()) if callable(alan.get("uygula")) else None
    except (Exception, SystemExit) as e:  # yabancı kod: hiçbir hatası uygulamayı kapatmasın
        satir = e.lineno if isinstance(e, SyntaxError) else next(
            (s.lineno for s in reversed(traceback.extract_tb(e.__traceback__)) if s.filename == ad), None)
        raise ValueError(f"{ad}{f', satır {satir}' if satir else ''}: {type(e).__name__}: {e}") from e
    if not callable(alan.get("uygula")):
        raise ValueError(f"{ad}: içinde uygula(rgb) adlı bir işlev yok.")
    if not isinstance(sonuc, np.ndarray) or sonuc.shape != rgb.shape or sonuc.dtype != np.uint8:
        raise ValueError(f"{ad}: uygula(rgb), gelen görüntüyle aynı boyutta uint8 bir dizi döndürmeli.")
    return sonuc
