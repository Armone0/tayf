# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Resmi (logo, çizim, tarama) düzenlenebilen şekillere çevirmenin hesabı.

Resim az sayıda renge iner, her renk bir şekil olur. Şekiller üst üste durur: alttaki, üsttekilerin altında da sürer; arada boşluk kalmaz."""
import cv2
import numpy as np

import egri

EN_COK = 1400  # izlenen resmin uzun kenarı
AYAR = {"renk": 8, "ayrinti": 50, "yumusak": 40, "siyah": False, "esik": 50, "zemin": True}


def _keskin(im, r):
    """Kenar yumuşatmasının ara renkleri iki yandaki düz renkten yakın olanına döner; yoksa her kenarda ince bir şerit çıkar. İnce çizgiler kalır.
    r: kenardan kaç piksel uzağa bakılacağı."""
    c = np.ones((3, 3), np.uint8)
    duz = (cv2.dilate(im, c).astype(np.int16) - cv2.erode(im, c)).max(2) < 24
    Y, X = np.nonzero(~duz)
    if not len(Y) or duz.sum() < 16:
        return im
    p = im[Y, X].astype(np.float32)
    yakin, uzak, a, b = np.full(len(Y), 1e9, np.float32), np.full(len(Y), -1, np.float32), p.copy(), p.copy()
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            y, x = np.clip(Y + dy, 0, im.shape[0] - 1), np.clip(X + dx, 0, im.shape[1] - 1)
            q, d = im[y, x].astype(np.float32), duz[y, x]
            f = np.sqrt(((q - p) ** 2).sum(1))
            m = d & (f < yakin)
            yakin[m], a[m] = f[m], q[m]
            m = d & (f > uzak)
            uzak[m], b[m] = f[m], q[m]
    ara = np.sqrt(((a - b) ** 2).sum(1))
    m = (ara > 30) & (yakin + uzak < 1.3 * ara)
    sonuc = im.copy()
    sonuc[Y[m], X[m]] = a[m]
    return sonuc


def _renklere_ayir(im, dolu, n):
    """(etiketler, RGB renkler). Birbirine çok yakın renkler tek sayılır."""
    lab = cv2.cvtColor(im.astype(np.float32) / 255, cv2.COLOR_RGB2Lab)
    p = lab[dolu]
    ornek = p[np.random.default_rng(1).permutation(len(p))[:20000]]
    cv2.setRNGSeed(1)
    n = min(n, len(np.unique(ornek.round(), axis=0)))
    _, _, orta = cv2.kmeans(ornek, n, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.2), 4, cv2.KMEANS_PP_CENTERS)
    birak = []
    for r in orta:
        if all(np.linalg.norm(r - q) > 7 for q in birak):
            birak.append(r)
    orta = np.array(birak, np.float32)
    uzak = np.stack([((lab - r) ** 2).sum(2) for r in orta])
    etiket = uzak.argmin(0)
    renk = [np.median(im[dolu & (etiket == i)], axis=0) if (dolu & (etiket == i)).any() else np.zeros(3) for i in range(len(orta))]
    return etiket, np.array(renk).round().astype(int)


def _temizle(etiket, dolu, n, en_az):
    """en_az pikselden küçük lekeler çevresindeki renge katılır."""
    gecerli = np.zeros(etiket.shape, bool)
    for i in range(n):
        _, parca, olcu, _ = cv2.connectedComponentsWithStats((dolu & (etiket == i)).astype(np.uint8), connectivity=8)
        iyi = olcu[:, cv2.CC_STAT_AREA] >= en_az
        iyi[0] = False
        gecerli |= iyi[parca]
    if not gecerli.any() or gecerli[dolu].all():
        return etiket
    _, yer = cv2.distanceTransformWithLabels((~gecerli).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    renk = np.zeros(yer.max() + 1, int)
    renk[yer[gecerli]] = etiket[gecerli]
    return np.where(gecerli, etiket, renk[yer])


def _kenar(maske, sigma):
    """Maskenin kenar çizgileri: piksel basamakları yerine, bulanık maskenin yarı değerinden geçen noktalar."""
    m = cv2.copyMakeBorder(maske.astype(np.uint8), 3, 3, 3, 3, cv2.BORDER_REPLICATE)
    f = cv2.GaussianBlur(m.astype(np.float32), (0, 0), sigma)
    # resmin kenarına dayanan şekil kenarda dik biter
    m[:3], m[-3:], m[:, :3], m[:, -3:] = 0, 0, 0, 0
    H, W = m.shape
    gx, gy = cv2.Sobel(f, cv2.CV_32F, 1, 0, scale=1 / 8), cv2.Sobel(f, cv2.CV_32F, 0, 1, scale=1 / 8)
    sonuc = []
    for k in cv2.findContours(m, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)[0]:
        if len(k) < 4:
            continue
        q = k[:, 0].astype(np.float32)
        for _ in range(3):
            d, x, y = (cv2.remap(a, q[:, :1], q[:, 1:], cv2.INTER_LINEAR)[:, 0] for a in (f, gx, gy))
            g = np.maximum(x * x + y * y, 1e-3)
            q = q + np.clip(((0.5 - d) / g)[:, None] * np.stack([x, y], 1), -0.6, 0.6)
        ilk = k[:, 0]
        for e, son in ((0, W), (1, H)):  # resmin kenarı: noktalar tam kenara oturur
            q[ilk[:, e] <= 3, e], q[ilk[:, e] >= son - 4, e] = 2.5, son - 3.5
        sonuc.append(q.astype(float) - 2.5)
    return sonuc


def _koseler(n, k, sinir):
    """Yönün birden döndüğü noktaların sıraları. k: iki yana bakılan nokta sayısı, sinir: derece."""
    if len(n) < 4 * k:
        k = max(1, len(n) // 6)
    a, b = n - np.roll(n, k, 0), np.roll(n, -k, 0) - n
    aci = np.degrees(np.abs(np.arctan2(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0], (a * b).sum(1))))
    en_cok = np.max([np.roll(aci, i) for i in range(-k, k + 1)], axis=0)
    aday, sonuc = np.flatnonzero((aci >= en_cok) & (aci > sinir)), []
    for i in aday:
        if not sonuc or i - sonuc[-1] > k:
            sonuc.append(int(i))
    if len(sonuc) > 1 and sonuc[0] + len(n) - sonuc[-1] <= k:
        sonuc.pop()
    return sonuc


def _kose_ac(n, koseler, m):
    """Bulanıklığın yuvarladığı köşeleri açar: köşe, iki yanındaki düzgün parçaların kesiştiği yere gider. (noktalar, köşelerin sıraları)"""
    if not koseler:
        return n, koseler
    n, w = np.roll(n, -koseler[0], 0), m + 5
    k = [i - koseler[0] for i in koseler]
    uzun = np.diff([*k, len(n)])
    sira = []
    for j, i in enumerate(k):
        bas, son = i, i
        if uzun[j] > 2 * w and uzun[j - 1] > 2 * w:
            a1, a2, b1, b2 = (n[(i + t) % len(n)] for t in (-w, -m, m, w))
            u, v = a2 - a1, b1 - b2
            payda = u[0] * v[1] - u[1] * v[0]
            if abs(payda) > 0.2 * np.hypot(*u) * np.hypot(*v):
                q = a1 + u * ((b2 - a1)[0] * v[1] - (b2 - a1)[1] * v[0]) / payda
                if np.hypot(*(q - n[i])) < m:
                    n[i], bas, son = q, i - m, i + m
        sira.append((i, bas, son))
    tut = np.ones(len(n), bool)
    for i, bas, son in sira:
        tut[np.arange(bas, son + 1) % len(n)] = False
        tut[i] = True
    yer = np.cumsum(tut) - 1
    return n[tut], [int(yer[i]) for i, _, _ in sira]


def _duzle(yol, pay):
    """Düz kenarların kolları kalkar: dikdörtgen dört noktalı kalır."""
    n = yol["n"]
    for a, b in zip(n, [*n[1:], *(n[:1] if yol["kapali"] else [])]):
        d = np.subtract(b[:2], a[:2])
        uz = np.hypot(*d)
        if uz and max(abs(d[0] * k[1] - d[1] * k[0]) / uz for k in (a[4:], b[2:4])) < pay:
            a[4:], b[2:4] = [0.0, 0.0], [0.0, 0.0]
    return yol


def cevir(im, renk=8, ayrinti=50, yumusak=40, siyah=False, esik=50, zemin=True):
    """im: RGBA, uint8. -> [(renk, yollar)], alttan üste; noktalar im pikseli. siyah: tek renk, esik'ten koyu yerler. zemin: beyaz arka plan şekil olmaz."""
    H, W = im.shape[:2]
    o = min(2.0, EN_COK / max(H, W))  # küçük resim büyütülür: köşelerin iki yanında ölçecek yer kalsın
    im = cv2.resize(im, (max(1, round(W * o)), max(1, round(H * o))), interpolation=cv2.INTER_AREA if o < 1 else cv2.INTER_CUBIC)
    dolu, rgb = im[..., 3] > 127, np.ascontiguousarray(im[..., :3])
    if not dolu.any():
        return []
    if yumusak >= 25:
        rgb = cv2.medianBlur(rgb, 3 if yumusak < 75 else 5)
    if siyah:
        gri = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        etiket, renkler = (gri < esik * 2.55).astype(int), np.array([[255, 255, 255], [0, 0, 0]])
    else:
        etiket, renkler = _renklere_ayir(_keskin(rgb, 3 if o > 1 else 2), dolu, renk)
    en_az = 4 + ((100 - ayrinti) / 100) ** 2 * 0.002 * dolu.size
    etiket = _temizle(etiket, dolu, len(renkler), en_az)
    atilan = set()
    if siyah or zemin:
        beyaz = [i for i, r in enumerate(renkler) if min(r) > 235 and max(r) - min(r) < 14]
        kenar = np.zeros_like(dolu)
        kenar[[0, -1]], kenar[:, [0, -1]] = True, True
        atilan = {i for i in beyaz if siyah or (kenar & dolu & (etiket == i)).sum() > 0.25 * kenar.sum()}
        if atilan and not siyah:  # yalnız kenara değen beyaz zemindir; içerideki beyaz şekil kalır
            _, parca = cv2.connectedComponents(np.isin(etiket, list(atilan)).astype(np.uint8), connectivity=4)
            dis = np.isin(parca, np.unique(parca[kenar])) & (parca > 0)
            dolu, atilan = dolu & ~dis, set()
    alan = {i: int((dolu & (etiket == i)).sum()) for i in range(len(renkler)) if i not in atilan}
    sira = [i for i in sorted(alan, key=alan.get, reverse=True) if alan[i]]
    buyuk = max(o, 1)
    pay, sigma, sonuc = (0.35 + yumusak / 100 * 1.4) * buyuk ** 0.5, (0.7 + yumusak / 100 * 1.1) * buyuk ** 0.5, []
    for j, i in enumerate(sira):
        yollar = []
        for n in _kenar(dolu & np.isin(etiket, sira[j:]), sigma):
            if abs(cv2.contourArea(n.astype(np.float32))) < 3:
                continue
            n, koseler = _kose_ac(n, _koseler(n, 4 + round(yumusak / 25), 42 + yumusak * 0.25), round(1.5 * sigma + 1.5))
            y = _duzle(egri.uydur(n, pay, True, koseler), pay)
            if len(y["n"]) > 1:
                yollar.append({"kapali": True, "n": [[x / o for x in q] for q in y["n"]]})
        if yollar:
            sonuc.append(("#%02x%02x%02x" % tuple(renkler[i]), yollar))
    return sonuc
