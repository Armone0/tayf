# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""sahne.py'nin çıktısını tayf/mockuplar/ dosyalarına çevirir: python docs/mockup/cevir.py <klasör>"""
import sys
from pathlib import Path

import cv2
import numpy as np

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK / "tayf"))
import mockup  # noqa: E402


def ekran(a):
    a = np.clip(a, 0, 1)
    return np.where(a <= 0.0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - 0.055) * 255


for f in sorted(Path(sys.argv[1]).glob("*-isik.npy")):
    ad = f.name[:-9]
    isik, parlak, harita, urun = (np.load(f.with_name(f"{ad}-{t}.npy")) for t in ("isik", "parlak", "harita", "urun"))
    zar = np.random.default_rng(1).uniform(-0.5, 0.5, isik.shape[:2])  # düz fonda bant olmasın
    for ad2, a in (("isik", isik.mean(2) / 0.8 / mockup.TAVAN), ("parlak", parlak.mean(2))):
        a = (ekran(a) + zar * (a > 1e-4)).round().clip(0, 255).astype(np.uint8)
        cv2.imencode(".jpg", a, [cv2.IMWRITE_JPEG_QUALITY, 93])[1].tofile(mockup.KLASOR / f"{ad}-{ad2}.jpg")
    cv2.imencode(".png", (urun[..., ::-1].clip(0, 1) * 255).round().astype(np.uint8), [cv2.IMWRITE_PNG_COMPRESSION, 9])[1].tofile(mockup.KLASOR / f"{ad}-urun.png")
    m = harita[..., 2]
    alan = (m.clip(0, 1) * 255).round().astype(np.uint8)
    alan[alan < 6] = 0
    alan *= cv2.morphologyEx((alan > 0).astype(np.uint8), cv2.MORPH_OPEN, np.ones((7, 7), np.uint8))  # kupanın ağzındaki ince sızıntı
    u, v = (harita[..., i] / np.maximum(m, 1e-6) for i in (0, 1))
    if ad == "tisort":  # kumaşın ağı seyrek, komşu düğümler hafifçe titrer: kırışık kalsın, titreme gitsin
        ic = cv2.erode((alan == 255).astype(np.uint8), np.ones((3, 3), np.uint8)).astype(np.float32)
        yakin = np.maximum(cv2.GaussianBlur(ic, (0, 0), 9), 1e-6)
        x, y = np.meshgrid(*(np.arange(n, dtype=np.float32) for n in alan.shape[::-1]))
        for k, a in enumerate((u, v)):  # düzlemden sapması yumuşatılır; yoksa alan kenarında harita içeri çöker
            egim = np.linalg.lstsq(np.stack([x[ic > 0][::97], y[ic > 0][::97], np.ones_like(x[ic > 0][::97])], 1), a[ic > 0][::97], rcond=None)[0]
            duz = x * egim[0] + y * egim[1] + egim[2]
            yeni = duz + cv2.GaussianBlur((a - duz) * ic, (0, 0), 9) / yakin
            u, v = (yeni, v) if k == 0 else (u, yeni)
    mockup.yer_yaz(mockup.KLASOR / f"{ad}-yer.npz", u, v, alan)
    print(ad, alan.shape, sum(x.stat().st_size for x in mockup.KLASOR.glob(f"{ad}-*")) // 1000, "KB")
