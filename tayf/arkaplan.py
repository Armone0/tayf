# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Fotoğraftaki konuyu ve kişiyi bulan yapay zekâ modelleri (internetsiz çalışır).

model/isnet-general-use.onnx: ISNet, md5 fc16ebd8b0c10d971d3513d564d01e29
  https://github.com/danielgatis/rembg/releases/download/v0.0.0/isnet-general-use.onnx
model/kisi.onnx: Google MediaPipe Selfie Multiclass, Apache-2.0 (model/kisi-LISANS.txt); tf2onnx ile çevrildi, ağırlıklar yarım duyarlıkla saklandı
  https://storage.googleapis.com/mediapipe-models/image_segmenter/selfie_multiclass_256x256/float32/latest/selfie_multiclass_256x256.tflite
"""
from pathlib import Path

import cv2
import numpy as np

import islem

MODEL = Path(__file__).parent / "model" / "isnet-general-use.onnx"
KISI = MODEL.with_name("kisi.onnx")
KISI_YERI = {"Bütün kişi": (1, 2, 3, 4, 5), "Yüz": (3,), "Saç": (1,), "Vücut teni": (2,), "Kıyafet": (4,)}  # modelin sınıfları; 0 arka plan, 5 takı ve eşya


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


def kisi_maskesi(rgb, yer):
    """RGB uint8 -> aynı boyda uint8 maske: kişinin KISI_YERI'ndeki bir yeri. Fotoğrafta yoksa None."""
    import onnxruntime
    if not KISI.exists():
        raise FileNotFoundError(f"Kişi bulma modeli bulunamadı: {KISI}")
    oturum = onnxruntime.InferenceSession(str(KISI), providers=["CPUExecutionProvider"])

    def bak(im):
        x = cv2.resize(im, (256, 256), interpolation=cv2.INTER_AREA if min(im.shape[:2]) > 256 else cv2.INTER_LINEAR)
        s = oturum.run(None, {oturum.get_inputs()[0].name: x[None].astype(np.float32) / 255})[0][0]
        s = np.exp(s - s.max(2, keepdims=True))
        return s / s.sum(2, keepdims=True)
    h, w = rgb.shape[:2]
    s, (x0, y0, x1, y1) = bak(rgb), (0, 0, w, h)
    ys, xs = np.nonzero(s[..., 0] < 0.5)
    if len(ys) < 60:
        return None
    # Model 256 piksele bakar: kişi kareyi doldurmuyorsa yalnız onun çevresine bir daha bakılır, kenar incelir
    ax, bx, ay, by = xs.min() / 256 * w, (xs.max() + 1) / 256 * w, ys.min() / 256 * h, (ys.max() + 1) / 256 * h
    pay = 0.15 * max(bx - ax, by - ay)
    kutu = int(max(0, ax - pay)), int(max(0, ay - pay)), int(min(w, bx + pay)), int(min(h, by + pay))
    if (kutu[2] - kutu[0]) * (kutu[3] - kutu[1]) < 0.8 * w * h:
        x0, y0, x1, y1 = kutu
        s = bak(rgb[y0:y1, x0:x1])
    m = s[..., KISI_YERI[yer]].sum(2)
    if (m > 0.5).sum() < 60:
        return None
    tam = np.zeros((h, w), np.uint8)
    tam[y0:y1, x0:x1] = cv2.resize(m, (x1 - x0, y1 - y0), interpolation=cv2.INTER_LINEAR) * 255 + 0.5
    return islem.kenara_uydur(tam, cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32), max(x1 - x0, y1 - y0) * 5 // 256 | 1)  # maskenin beş pikseli
