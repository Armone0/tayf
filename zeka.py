# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Nesne silme, büyütme ve tıklanan nesneyi bulma modelleri; internetsiz çalışır. Arayüzden bağımsız.

model/nesne.onnx: LaMa, Apache-2.0, sha256 7df918ac3921d3daf0aae1d219776cf0dc4e4935f035af81841b40adcf74fdf2
  https://huggingface.co/opencv/inpainting_lama/resolve/main/inpainting_lama_2025jan.onnx
model/buyut.onnx: Real-ESRGAN realesr-general-x4v3, BSD-3-Clause (model/buyut-LISANS.txt); .pth dosyasından ONNX'e çevrildi
  https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesr-general-x4v3.pth
model/tikla-kodlayici.onnx, tikla-cozucu.onnx: MobileSAM, Apache-2.0
  sha256 580f5fb648ea1062c0aabc26217aed56921985f03f0cbbd852bba81d760cc749, 93915fc7c993ab9d59ab8c9ccd3bce37f7509c81ab4150a74abd4d2abbd8570d
  https://huggingface.co/Acly/MobileSAM (mobile_sam_image_encoder.onnx, sam_mask_decoder_single.onnx)
"""
import hashlib
from pathlib import Path

import cv2
import numpy as np

import islem

KLASOR = Path(__file__).parent / "model"
NESNE, BUYUT = KLASOR / "nesne.onnx", KLASOR / "buyut.onnx"
TIKLA = KLASOR / "tikla-kodlayici.onnx", KLASOR / "tikla-cozucu.onnx"
_tikla_onbellek = (None, None)  # son fotoğrafın özeti ve modelin ondan çıkardığı
BUYUK_PIKSEL = 120e6  # büyütülmüş görüntünün sınırı


class Durduruldu(Exception):
    pass


def _oturum(yol):
    import onnxruntime  # açılışı yavaşlatmasın
    if not yol.exists():
        raise FileNotFoundError(f"Yapay zekâ modeli bulunamadı: {yol}")
    a = onnxruntime.SessionOptions()
    a.log_severity_level = 3  # model kullanılmayan parçalar için yüzlerce uyarı basıyor
    return onnxruntime.InferenceSession(str(yol), a, providers=["CPUExecutionProvider"])


def nesne_sil(a, m):
    """a (uint8 RGB ya da BGRA) içinde m maskesinin (0/255) yerini, çevreye uyan yeni görüntüyle doldurur.

    Model yoksa ya da yakınında saydam yer varsa çevreden doku kopyalar."""
    if not m.any():
        return
    n, _, kutular, _ = cv2.connectedComponentsWithStats(cv2.dilate(m, np.ones((31, 31), np.uint8)))  # yakın parçalar birlikte
    H, W = m.shape
    oturum = None
    for x, y, w, h, _ in kutular[1:n]:
        # Nesnenin iki katı kadar çevre: model neyle dolduracağını oradan anlar.
        kenar = max(512, 2 * max(w, h))
        x0, y0 = (int(np.clip(o + b / 2 - kenar / 2, 0, max(0, B - kenar))) for o, b, B in ((x, w, W), (y, h, H)))
        d = slice(y0, y0 + kenar), slice(x0, x0 + kenar)
        parca, pm = a[d], m[d]
        if not NESNE.exists() or a.shape[2] == 4 and (parca[..., 3] < 255).any():
            tek = np.zeros_like(m)
            tek[y:y + h, x:x + w] = m[y:y + h, x:x + w]
            islem.leke_sil(a, tek)
            continue
        oturum = oturum or _oturum(NESNE)
        ph, pw = pm.shape
        o = min(1, 512 / max(ph, pw))
        kh, kw = max(1, round(ph * o)), max(1, round(pw * o))
        renk = parca[..., :3] if a.shape[2] == 3 else parca[..., 2::-1]
        k = cv2.resize(np.ascontiguousarray(renk), (kw, kh), interpolation=cv2.INTER_AREA)
        km = (cv2.resize(pm, (kw, kh), interpolation=cv2.INTER_AREA) > 0).astype(np.uint8)
        pay = (0, 512 - kh, 0, 512 - kw)
        k, km = (cv2.copyMakeBorder(v, *pay, cv2.BORDER_REFLECT) for v in (k, km))
        s = oturum.run(None, {"image": (k.astype(np.float32) / 255).transpose(2, 0, 1)[None],
                              "mask": km.astype(np.float32)[None, None]})[0][0].transpose(1, 2, 0)[:kh, :kw]
        # shortcut: dolgu 512 pikselde üretilir, çok büyük nesnenin yeri çevresinden yumuşak kalır; gerekirse parça parça ikinci geçiş yapılır.
        s = cv2.resize(np.clip(s, 0, 255), (pw, ph), interpolation=cv2.INTER_CUBIC)
        g = cv2.GaussianBlur(cv2.dilate(pm, np.ones((5, 5), np.uint8)), (0, 0), 1.5)[..., None].astype(np.float32) / 255
        g = np.maximum(g, pm[..., None] > 0)
        renk[:] = np.clip(renk * (1 - g) + s * g + 0.5, 0, 255)


def tiklanan(rgb, noktalar):
    """RGB uint8 fotoğrafta tıklanan nesnenin uint8 maskesi (uzun kenar 1024); bulunamazsa None.

    noktalar: [x, y, ekle] listesi; x ve y uzun kenara bölünmüş, ekle False ise oradaki nesne maskeden çıkarılır."""
    global _tikla_onbellek
    h, w = rgb.shape[:2]
    o = 1024 / max(h, w)
    x = cv2.resize(rgb, (max(1, round(w * o)), max(1, round(h * o))), interpolation=cv2.INTER_AREA if o < 1 else cv2.INTER_LINEAR)
    ozet = hashlib.sha256(x).digest(), x.shape
    if _tikla_onbellek[0] != ozet:
        _tikla_onbellek = ozet, _oturum(TIKLA[0]).run(None, {"input_image": x.astype(np.float32)})[0]
    cozucu = _oturum(TIKLA[1])
    # Model bütün noktaları tek nesne sayar: ikinci nesneye tıklayınca birincisi düşerdi. Her tıklamanın nesnesi ayrı bulunup eklenir ya da çıkarılır.
    s = np.full(x.shape[:2], -1, np.float32)
    for a, b, ekle in noktalar:
        m = cozucu.run(["masks"], {
            "image_embeddings": _tikla_onbellek[1],
            "point_coords": np.float32([[[a * 1024, b * 1024], [0, 0]]]), "point_labels": np.float32([[1, -1]]),  # ikinci nokta: kutu verilmedi
            "mask_input": np.zeros((1, 1, 256, 256), np.float32), "has_mask_input": np.zeros(1, np.float32),
            "orig_im_size": np.float32(x.shape[:2])})[0][0, 0]
        s = np.maximum(s, m) if ekle else np.minimum(s, -m)
    return (np.clip(s + 0.5, 0, 1) * 255 + 0.5).astype(np.uint8) if (s > 0).any() else None


def buyut(rgb, kat, ilerle=lambda oran: None, dur=lambda: False, temizle=False):
    """uint8 RGB görüntüyü ayrıntısını tamamlayarak 2 ya da 4 kat büyütür. kat=1: aynı boyda greni temizler, kenarları netleştirir.
    temizle: büyütmeden önce kat=1 uygulanır; grenli fotoğrafta temiz sonuç verir, küçük yazıyı bozabilir."""
    h, w = rgb.shape[:2]
    if kat == 1:  # yarıya küçültmek greni ve telefonun yumuşaklığını götürür, model ayrıntıyı geri çizer
        yari = cv2.resize(rgb, (max(1, w // 2), max(1, h // 2)), interpolation=cv2.INTER_AREA)
        return cv2.resize(buyut(yari, 2, ilerle, dur), (w, h), interpolation=cv2.INTER_AREA)
    if h * w * kat * kat > BUYUK_PIKSEL:
        raise ValueError(f"Sonuç çok büyük olur ({w * kat} x {h * kat}). Daha az büyüt ya da önce kırp.")
    if temizle:
        rgb, son = buyut(rgb, 1, lambda o: ilerle(o * 0.2), dur), ilerle
        ilerle = lambda o: son(0.2 + o * 0.8)  # noqa: E731
    oturum, B, P = _oturum(BUYUT), 256, 12
    genis = cv2.copyMakeBorder(rgb, P, P, P, P, cv2.BORDER_REFLECT_101 if min(h, w) > P else cv2.BORDER_REPLICATE)
    sonuc = np.empty((h * kat, w * kat, 3), np.uint8)
    yerler = [(y, x) for y in range(0, h, B) for x in range(0, w, B)]
    for i, (y, x) in enumerate(yerler):
        if dur():
            raise Durduruldu
        ilerle(i / len(yerler))
        ph, pw = min(B, h - y), min(B, w - x)
        g = genis[y:y + ph + 2 * P, x:x + pw + 2 * P].astype(np.float32) / 255
        s = oturum.run(None, {"input": g.transpose(2, 0, 1)[None]})[0][0].transpose(1, 2, 0)[4 * P:-4 * P, 4 * P:-4 * P]
        if kat != 4:
            s = cv2.resize(s, (pw * kat, ph * kat), interpolation=cv2.INTER_AREA)
        sonuc[y * kat:(y + ph) * kat, x * kat:(x + pw) * kat] = np.clip(s * 255 + 0.5, 0, 255)
    return sonuc
