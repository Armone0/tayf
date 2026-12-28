# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Tepegöz'de sahne kesimlerini bulma: tek parça bir videoda görüntünün bir anda değiştiği yerler."""
import cv2
import numpy as np

EN, BOY = 64, 36
EN_AZ = 9.0       # iki kare arasında, 255 üstünden ortalama fark; bunun altı kesim sayılmaz
KAT = 3.5         # çevresindeki karelerin farkından en az bu kadar büyük olmalı: hızlı kamera hareketi kesim değildir
YAN = 10          # çevre olarak bakılan kare, her yandan
EN_KISA = 0.4     # saniye; bundan yakın iki kesimin güçlüsü alınır


def _iz(im):
    """Karenin küçük ve bulanık hâli: küçük hareketler farkı büyütmesin."""
    return cv2.GaussianBlur(cv2.resize(im[..., :3], (EN, BOY), interpolation=cv2.INTER_AREA), (0, 0), 1.5).astype(np.int16)


def _benzemez(a, b):
    """İki karenin renk dağılımının farkı, 0 ile 1 arası; yerleri oynasa da aynı sahnede küçüktür."""
    h = [cv2.calcHist([x.astype(np.uint8)], [0, 1, 2], None, [6, 6, 6], [0, 256] * 3).ravel() / (EN * BOY) for x in (a, b)]
    return 1 - float(np.minimum(*h).sum())


def kesimler(yol, b, t0, t1, medya=None, dur=lambda: False, ilerle=lambda o: None):
    """Videonun t0 ile t1 saniyeleri arasında yeni sahnenin başladığı anlar, saniyeyle. dur() doğru olunca None."""
    import video
    fps, n = b["fps"], max(1, int((t1 - t0) * b["fps"]))
    o = video.okuyucu_ac(yol, b, *video.sigdir(b["en"], b["boy"], 256, 256), medya=medya)
    zaman, fark, izler, kesim = [], [], [], []
    try:
        for i in range(n):
            if dur():
                return None
            t = t0 + (i + 0.5) / fps  # karenin ortası: yuvarlama komşu kareye düşürmesin
            im = o.kare(t)
            if im is None:
                break
            iz = _iz(im)
            fark.append(float(np.abs(iz - izler[-1]).mean()) if izler else 0.0)
            izler.append(iz)
            zaman.append(t0 + i / fps)
            j = len(izler) - 3  # iki kare sonrası da bilinince karar verilir
            if j > 0 and fark[j] > EN_AZ:
                # flaş: görüntü bir iki kare sonra eskisine döner, dönüşü de kesim değildir
                eskiyle = min(float(np.abs(izler[a] - izler[k]).mean()) for a in range(max(0, j - 3), j) for k in (j, j + 1, j + 2))
                if eskiyle > 0.6 * fark[j] and _benzemez(izler[j - 1], izler[j + 1]) > 0.25:
                    kesim.append(j)
            if j > 3:
                izler[j - 3] = None
            if i % 30 == 0:
                ilerle(i / n)
    finally:
        o.kapat()
    f, L = np.array(fark), []
    for j in kesim:
        cevre = np.concatenate([f[max(1, j - YAN):j], f[j + 1:j + 1 + YAN]])
        if len(cevre) and f[j] < KAT * max(1.0, float(np.median(cevre))):
            continue
        if L and zaman[j] - zaman[L[-1]] < EN_KISA:
            if f[j] > f[L[-1]]:
                L[-1] = j
            continue
        L.append(j)
    return [zaman[j] for j in L]


def bol(p, no, anlar):
    """Klibi, videosundaki anlarda böler; olan parçaların numaraları, ilki klibin kendisi."""
    import video
    k, n = video.klip_bul(p, no)
    t = [video.kare_ani(p, k, a) for a in range(k["kare"])]
    sira = np.array(t[::-1] if k["ters"] else t)
    yerler = set()
    for x in anlar:
        a = int(np.searchsorted(sira, x - 0.25 / p["fps"]))  # sahnenin ilk karesi
        yerler.add(k["kare"] - a if k["ters"] else a)
    L = [no]
    for a in sorted((a for a in yerler if 0 < a < k["kare"]), reverse=True):
        yeni = video.bol(p, n + a)
        if yeni:
            L.insert(1, yeni["no"])
    return L
