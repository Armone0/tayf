# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Fotoğraftaki konuyu, kişiyi, manzaranın yerlerini ve derinliği bulan yapay zekâ modelleri (internetsiz çalışır).

model/isnet-general-use.onnx: ISNet, md5 fc16ebd8b0c10d971d3513d564d01e29
  https://github.com/danielgatis/rembg/releases/download/v0.0.0/isnet-general-use.onnx
model/kisi.onnx: Google MediaPipe Selfie Multiclass, Apache-2.0 (model/kisi-LISANS.txt); tf2onnx ile çevrildi, ağırlıklar yarım duyarlıkla saklandı
  https://storage.googleapis.com/mediapipe-models/image_segmenter/selfie_multiclass_256x256/float32/latest/selfie_multiclass_256x256.tflite
model/manzara.onnx: Google DeepLabv3+ MobileNetV2 (ADE20K), Apache-2.0 (model/manzara-LISANS.txt); çevrilişi kisi.onnx gibi
  https://storage.googleapis.com/download.tensorflow.org/models/deeplabv3_mnv2_ade20k_train_2018_12_03.tar.gz
model/derinlik.onnx: Depth Anything V2 Small, Apache-2.0 (model/derinlik-LISANS.txt); ağırlıklar 8 bit saklandı
  https://github.com/fabio-sim/Depth-Anything-ONNX/releases/download/v2.0.0/depth_anything_v2_vits_dynamic.onnx
"""
from pathlib import Path

import cv2
import numpy as np

import islem

MODEL = Path(__file__).parent / "model" / "isnet-general-use.onnx"
KISI = MODEL.with_name("kisi.onnx")
KISI_YERI = {"Bütün kişi": (1, 2, 3, 4, 5), "Yüz": (3,), "Saç": (1,), "Vücut teni": (2,), "Kıyafet": (4,)}  # modelin sınıfları; 0 arka plan, 5 takı ve eşya
MANZARA, DERINLIK = MODEL.with_name("manzara.onnx"), MODEL.with_name("derinlik.onnx")
MANZARA_YERI = {"Yeşillik": (5, 10, 18, 30, 67, 73), "Su": (22, 27, 61, 105, 110, 114, 129), "Dağ ve kaya": (17, 35, 69),
                "Bina": (2, 26, 49, 62, 80, 85), "Yol ve toprak": (7, 12, 14, 47, 53, 55, 92, 95)}  # ADE20K sınıfları, 0 bilinmeyen
CEKIRDEK = 0  # modellerin kullandığı işlemci çekirdeği; 0 hepsi


def oturum_ac(yol):
    import onnxruntime  # açılışı yavaşlatmasın
    a = onnxruntime.SessionOptions()
    a.intra_op_num_threads = CEKIRDEK
    a.log_severity_level = 3  # model kullanılmayan parçalar için yüzlerce uyarı basıyor
    return onnxruntime.InferenceSession(str(yol), a, providers=["CPUExecutionProvider"])


def konu_maskesi(rgb):
    """RGB uint8 -> aynı boyda uint8 maske (255: konu). Belirgin bir konu yoksa None."""
    if not MODEL.exists():
        raise FileNotFoundError(f"Arka plan silme modeli bulunamadı: {MODEL}")
    h, w = rgb.shape[:2]
    x = cv2.resize(rgb, (1024, 1024), interpolation=cv2.INTER_AREA if max(h, w) > 1024 else cv2.INTER_LINEAR)
    x = x.astype(np.float32).transpose(2, 0, 1)[None] / 255 - 0.5
    # Oturum saklanmaz: 1.6 GB belleği iş bitince geri verir, yeniden açılması 0.3 sn.
    m = oturum_ac(MODEL).run(["output_image"], {"input_image": x})[0][0, 0]
    if m.max() < 0.5:
        return None
    m = np.clip((m - 0.05) / 0.9, 0, 1)  # arka planda kalan belli belirsiz izler
    # shortcut: maske 1024 pikselden büyütülür, çok büyük fotoğrafta kenar birkaç piksel yumuşar;
    # keskin kenar gerekirse maskeyi fotoğrafın ayrıntısına göre inceltmek gerekir.
    return (cv2.resize(m, (w, h), interpolation=cv2.INTER_LINEAR) * 255 + 0.5).astype(np.uint8)


def kisi_maskesi(rgb, yer):
    """RGB uint8 -> aynı boyda uint8 maske: kişinin KISI_YERI'ndeki bir yeri. Fotoğrafta yoksa None."""
    if not KISI.exists():
        raise FileNotFoundError(f"Kişi bulma modeli bulunamadı: {KISI}")
    oturum = oturum_ac(KISI)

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


def manzara_maskesi(rgb, yer):
    """RGB uint8 -> aynı boyda uint8 maske: MANZARA_YERI'ndeki bir yer. Fotoğrafta yoksa None."""
    if not MANZARA.exists():
        raise FileNotFoundError(f"Manzara modeli bulunamadı: {MANZARA}")
    h, w = rgb.shape[:2]
    o = 513 / max(h, w)
    kw, kh = max(1, round(w * o)), max(1, round(h * o))
    x = np.full((513, 513, 3), 127.5, np.float32)  # artan yer gri kalır
    x[:kh, :kw] = cv2.resize(rgb, (kw, kh), interpolation=cv2.INTER_AREA if o < 1 else cv2.INTER_LINEAR)
    oturum = oturum_ac(MANZARA)
    s = oturum.run(None, {oturum.get_inputs()[0].name: x[None] / 127.5 - 1})[0][0]
    s = np.exp(s - s.max(2, keepdims=True))
    m = s[..., MANZARA_YERI[yer]].sum(2) / s.sum(2)
    # Çıktının her noktası girdinin dört pikselinde bir: köşeler çakışık
    x, y = np.meshgrid(np.arange(kw, dtype=np.float32) / 4, np.arange(kh, dtype=np.float32) / 4)
    m = cv2.remap(m, x, y, cv2.INTER_LINEAR)
    if (m > 0.5).mean() < 0.005:
        return None
    m = (cv2.resize(m, (w, h), interpolation=cv2.INTER_LINEAR) * 255 + 0.5).astype(np.uint8)
    return islem.kenara_uydur(m, cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32), max(h, w) * 5 // 256 | 1)


def derinlik(rgb):
    """RGB uint8 -> uint8 yakınlık: 0 en uzak, 255 en yakın. Ölçü değil, yalnız bu fotoğrafın içindeki sıra."""
    if not DERINLIK.exists():
        raise FileNotFoundError(f"Derinlik modeli bulunamadı: {DERINLIK}")
    h, w = rgb.shape[:2]
    o = 518 / min(h, w) * min(1, 2 * min(h, w) / max(h, w))  # çok uzun panoramada bellek şişmesin
    kw, kh = (max(1, round(v * o / 14)) * 14 for v in (w, h))
    x = cv2.resize(rgb, (kw, kh), interpolation=cv2.INTER_AREA if o < 1 else cv2.INTER_CUBIC).astype(np.float32) / 255
    x = (x - np.float32([0.485, 0.456, 0.406])) / np.float32([0.229, 0.224, 0.225])
    oturum = oturum_ac(DERINLIK)
    d = oturum.run(None, {oturum.get_inputs()[0].name: x.transpose(2, 0, 1)[None]})[0].squeeze()
    az, cok = np.percentile(d, (0.5, 99.5))
    d = np.sqrt(np.clip((d - az) / max(cok - az, 1e-6), 0, 1))  # model yakını geniş, uzağı dar aralığa koyar; karekök uzağı açar
    return (cv2.resize(d, (w, h), interpolation=cv2.INTER_LINEAR) * 255 + 0.5).astype(np.uint8)
