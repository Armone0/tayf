# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Fotoğraftaki konuyu bulan yapay zekâ modeli (ISNet, internetsiz çalışır).

Model: model/isnet-general-use.onnx, md5 fc16ebd8b0c10d971d3513d564d01e29
https://github.com/danielgatis/rembg/releases/download/v0.0.0/isnet-general-use.onnx
"""
from pathlib import Path

import cv2
import numpy as np

MODEL = Path(__file__).parent / "model" / "isnet-general-use.onnx"


def konu_maskesi(rgb):
    """RGB uint8 -> aynı boyda uint8 maske (255: konu). Belirgin bir konu yoksa None."""
    import onnxruntime  # açılışı yavaşlatmasın
    if not MODEL.exists():
        raise FileNotFoundError(f"Arka plan silme modeli bulunamadı: {MODEL}")
    h, w = rgb.shape[:2]
    x = cv2.resize(rgb, (1024, 1024), interpolation=cv2.INTER_AREA if max(h, w) > 1024 else cv2.INTER_LINEAR)
    x = x.astype(np.float32).transpose(2, 0, 1)[None] / 255 - 0.5
    # Oturum saklanmaz: 1.6 GB belleği iş bitince geri verir, yeniden açılması 0.3 sn.
    m = onnxruntime.InferenceSession(str(MODEL), providers=["CPUExecutionProvider"]).run(["output_image"], {"input_image": x})[0][0, 0]
    if m.max() < 0.5:
        return None
    m = np.clip((m - 0.05) / 0.9, 0, 1)  # arka planda kalan belli belirsiz izler
    # shortcut: maske 1024 pikselden büyütülür, çok büyük fotoğrafta kenar birkaç piksel yumuşar;
    # keskin kenar gerekirse maskeyi fotoğrafın ayrıntısına göre inceltmek gerekir.
    return (cv2.resize(m, (w, h), interpolation=cv2.INTER_LINEAR) * 255 + 0.5).astype(np.uint8)
