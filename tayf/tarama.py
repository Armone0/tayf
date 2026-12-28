# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Belge tarama: fotoğraftaki kâğıdın köşelerini bulma, düzeltme, gölgeyi temizleme. Arayüzü bilmez; görüntüler RGB uint8, köşeler 0..1 oranındadır
(sol üst, sağ üst, sağ alt, sol alt)."""
import math

import cv2
import numpy as np

KIPLER = {"renkli": "Renkli belge", "siyah": "Siyah beyaz yazı", "gri": "Gri", "ozgun": "Olduğu gibi"}
TAM = ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))
UZUN = 2400  # taranan sayfanın en uzun kenarı: A4'te yaklaşık 205 dpi
A4 = 297 / 210


def _sirala(q):
    """Dört noktayı sol üstten başlayıp saat yönünde dizer."""
    q = np.asarray(q, np.float32).reshape(4, 2)
    m = q.mean(0)
    q = q[np.argsort(np.arctan2(q[:, 1] - m[1], q[:, 0] - m[0]))]
    return np.roll(q, -int(np.argmin(q.sum(1))), 0)


def _puan(q, w, h):
    """Kâğıda benzeyen dörtgenin puanı; benzemiyorsa 0. Büyük ve köşeleri dike yakın olan iyidir."""
    alan = cv2.contourArea(q) / (w * h)
    if alan < 0.12 or alan > 0.985 or not cv2.isContourConvex(q.reshape(-1, 1, 2)):
        return 0
    e = np.roll(q, -1, 0) - q
    boy = np.hypot(e[:, 0], e[:, 1])
    if boy.min() < 0.12 * min(w, h):
        return 0
    kos = np.abs((e * np.roll(e, 1, 0)).sum(1) / (boy * np.roll(boy, 1)))
    if kos.max() > 0.6:  # 53 dereceden dar köşe kâğıt değildir
        return 0
    return alan * (1 - kos.mean())


def _destek(q, gx, gy):
    """Dörtgenin kenarlarının ne kadarı gerçekten bir kenarın üstünde (0..1); en zayıf kenara bakılır."""
    h, w = gx.shape
    en_az = []
    for a, b in zip(q, np.roll(q, -1, 0)):
        d = (b - a) / max(np.hypot(*(b - a)), 1e-6)
        t = np.linspace(0.06, 0.94, 48)[:, None]
        n = np.array([-d[1], d[0]])
        N = (a + (b - a) * t)[:, None] + n * np.arange(-3, 4)[None, :, None]
        x, y = np.clip(N[..., 0].round().astype(int), 0, w - 1), np.clip(N[..., 1].round().astype(int), 0, h - 1)
        guc = np.abs(gx[y, x] * n[0] + gy[y, x] * n[1]).max(1)
        en_az.append((guc > 1).mean())
    return min(en_az) * np.mean(en_az)


def kose_bul(a):
    """Kâğıdın köşeleri; bulunamazsa None."""
    h, w = a.shape[:2]
    k = 640 / max(h, w)
    kucuk = cv2.resize(a, (max(8, round(w * k)), max(8, round(h * k))), interpolation=cv2.INTER_AREA)
    h, w = kucuk.shape[:2]
    lab = cv2.cvtColor(cv2.bilateralFilter(kucuk, 9, 40, 9), cv2.COLOR_RGB2LAB)
    # Kenar gücü çevresine göre ölçülür: gölgede kalan kâğıdın kenarı da sayılsın, masanın dokusu sayılmasın
    parlak = cv2.GaussianBlur(cv2.cvtColor(kucuk, cv2.COLOR_RGB2LAB), (0, 0), 1.2).astype(np.float32)
    G = [np.stack([cv2.Sobel(parlak[..., i], cv2.CV_32F, dx, 1 - dx, ksize=3) for i in range(3)], -1) for dx in (1, 0)]
    hangi = np.argmax(np.hypot(*G), -1)[..., None]
    gx, gy = (np.take_along_axis(g, hangi, -1)[..., 0] for g in G)
    zemin = np.maximum(3 * cv2.blur(np.hypot(gx, gy), (61, 61)) ** 0.5 + 6, 1)
    gx, gy = gx / zemin, gy / zemin
    maskeler = []
    for kanal in cv2.split(lab):
        kanal = cv2.normalize(kanal, None, 0, 255, cv2.NORM_MINMAX) if np.ptp(kanal) > 24 else None
        if kanal is None:
            continue
        for alt, ust in ((30, 90), (60, 180)):
            maskeler.append(cv2.dilate(cv2.Canny(kanal, alt, ust), np.ones((5, 5), np.uint8)))
        esik = cv2.threshold(kanal, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
        cekirdek = np.ones((9, 9), np.uint8)
        maskeler += [cv2.morphologyEx(m, cv2.MORPH_OPEN, cekirdek) for m in (cv2.morphologyEx(esik, cv2.MORPH_CLOSE, cekirdek), cv2.morphologyEx(255 - esik, cv2.MORPH_CLOSE, cekirdek))]
    en_iyi, puan = None, 0
    for m in maskeler:
        m = cv2.copyMakeBorder(m, 1, 1, 1, 1, cv2.BORDER_CONSTANT, value=0)
        for c in cv2.findContours(m, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)[0]:
            if cv2.contourArea(c) < 0.1 * w * h:
                continue
            c = cv2.convexHull(c)
            for sapma in (0.02, 0.035, 0.06):
                q = cv2.approxPolyDP(c, sapma * cv2.arcLength(c, True), True)
                if len(q) == 4:
                    q = _sirala(q - 1)
                    doluluk = cv2.contourArea(c) / max(cv2.contourArea(q), 1)
                    destek = _destek(q, gx, gy)
                    p = (destek > 0.55) * _puan(q, w, h) ** 0.4 * destek * (doluluk if doluluk <= 1 else 1 / doluluk)
                    if p > puan:
                        en_iyi, puan = q, p
                    break
    if en_iyi is None:
        return None
    # Köşeyi çevresindeki kenarların kesiştiği yere oturtur
    L = cv2.createCLAHE(2.0, (4, 4)).apply(lab[..., 0])
    ince = cv2.cornerSubPix(L, en_iyi.reshape(-1, 1, 2).copy(), (7, 7), (-1, -1), (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.05)).reshape(4, 2)
    q = np.where(np.hypot(*(ince - en_iyi).T)[:, None] < 7, ince, en_iyi)
    return tuple((float(np.clip(x / (w - 1), 0, 1)), float(np.clip(y / (h - 1), 0, 1))) for x, y in q)


def oran(q, w, h):
    """Eğik çekilmiş kâğıdın gerçek boy/en oranı: dikdörtgenin görüntüsünden odak uzaklığı bulunur (Zhang ve He, 2004)."""
    q = [np.array([x * w, y * h, 1.0]) for x, y in q]
    duz = (np.linalg.norm(q[3] - q[0]) + np.linalg.norm(q[2] - q[1])) / max(np.linalg.norm(q[1] - q[0]) + np.linalg.norm(q[2] - q[3]), 1e-6)
    a, b, d, c = q  # c karşı köşe: a-b üst, d sağ alt, c sol alt
    m1, m2, m3, m4 = a, b, c, d
    p2, p3 = np.dot(np.cross(m2, m4), m3), np.dot(np.cross(m3, m4), m2)
    if abs(p2) < 1e-9 or abs(p3) < 1e-9:
        return duz
    k2, k3 = np.dot(np.cross(m1, m4), m3) / p2, np.dot(np.cross(m1, m4), m2) / p3
    n2, n3 = k2 * m2 - m1, k3 * m3 - m1
    if abs(n2[2]) < 1e-4 or abs(n3[2]) < 1e-4:  # neredeyse tam karşıdan çekilmiş
        return duz
    u, v = w / 2, h / 2
    f2 = -((n2[0] * n3[0] - (n2[0] * n3[2] + n2[2] * n3[0]) * u + n2[2] * n3[2] * u * u)
           + (n2[1] * n3[1] - (n2[1] * n3[2] + n2[2] * n3[1]) * v + n2[2] * n3[2] * v * v)) / (n2[2] * n3[2])
    if not (0.4 * max(w, h)) ** 2 < f2 < (4 * max(w, h)) ** 2:  # makineye benzemeyen odak: ölçü güvenilmez
        return duz

    def uz(n):
        return math.sqrt(((n[0] - u * n[2]) ** 2 + (n[1] - v * n[2]) ** 2) / f2 + n[2] ** 2)
    return uz(n3) / max(uz(n2), 1e-9)


def duzelt(a, q=TAM, a4=True, uzun=UZUN):
    """Köşeleri verilen kâğıdı karşıdan görünen dikdörtgene çevirir. a4: oranı A4'e yakınsa tam A4 yapılır."""
    h, w = a.shape[:2]
    if q == TAM:
        k = min(1, uzun / max(h, w))
        return cv2.resize(a, (round(w * k), round(h * k)), interpolation=cv2.INTER_AREA) if k < 1 else a.copy()
    o = min(max(oran(q, w, h), 0.05), 20)
    if a4 and abs(math.log(o / A4)) < 0.09:
        o = A4
    elif a4 and abs(math.log(o * A4)) < 0.09:
        o = 1 / A4
    p = np.float32([(x * (w - 1), y * (h - 1)) for x, y in q])
    p = p.mean(0) + (p - p.mean(0)) * 0.994  # kâğıdın kenarındaki gölge çizgisi sayfaya girmesin
    kenar = max(np.hypot(*(p[i] - p[i - 1])) for i in range(4))
    buyuk = max(16, round(min(uzun, kenar)))
    en, boy = (max(8, round(buyuk / o)), buyuk) if o >= 1 else (buyuk, max(8, round(buyuk * o)))
    k = kenar / buyuk
    if k > 1.5:  # küçültürken ince yazı kırılmasın
        a = cv2.GaussianBlur(a, (0, 0), k * 0.4)
    M = cv2.getPerspectiveTransform(p, np.float32([(0, 0), (en - 1, 0), (en - 1, boy - 1), (0, boy - 1)]))
    return cv2.warpPerspective(a, M, (en, boy), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def _isik(a):
    """Kâğıdın her yerdeki parlaklığı: yazı silinmiş, yumuşak. Koyu resimlerin olduğu yerde kâğıt kadar aydınlık sayılır ki resim ağarmasın."""
    h, w = a.shape[:2]
    k = 200 / max(h, w)
    s = cv2.resize(a, (max(8, round(w * k)), max(8, round(h * k))), interpolation=cv2.INTER_AREA)
    s = cv2.medianBlur(cv2.dilate(s, np.ones((9, 9), np.uint8)), 15).astype(np.float32)
    kagit = np.percentile(s.reshape(-1, s.shape[2] if s.ndim == 3 else 1), 90, axis=0)
    s = np.maximum(s, kagit * 0.42)
    s = cv2.GaussianBlur(s, (0, 0), 6)
    return cv2.resize(s, (w, h), interpolation=cv2.INTER_CUBIC).reshape(a.shape)


def temizle(a, kip="renkli"):
    """Gölgeyi ve kâğıdın rengini giderir, kâğıdı beyaz yapar."""
    if kip == "ozgun":
        return a
    if kip != "renkli":
        a = cv2.cvtColor(a, cv2.COLOR_RGB2GRAY)
    o = a.astype(np.float32) / np.maximum(_isik(a), 1)
    if kip == "siyah":  # yazının kenarı yumuşak kalır; tam iki renk ekranda tırtıklı görünür
        ince = cv2.GaussianBlur(o, (0, 0), 0.8)
        o = np.clip((o + 0.6 * (o - ince) - 0.58) / 0.2, 0, 1)
    else:
        o = np.clip((o - 0.08) / 0.84, 0, 1)
        o = o ** 1.15
    r = (o * 255 + 0.5).astype(np.uint8)
    return r if kip == "renkli" else cv2.cvtColor(r, cv2.COLOR_GRAY2RGB)


def tara(a, q, kip="renkli", donus=0, a4=True, uzun=UZUN):
    """donus: saat yönünde çeyrek tur sayısı."""
    r = temizle(duzelt(a, q, a4, uzun), kip)
    return np.ascontiguousarray(np.rot90(r, -donus)) if donus % 4 else r
