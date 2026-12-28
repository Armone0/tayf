# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Tepegöz'ün maskesi: klibin yalnız bir parçasını gösteren ya da rengi ve efekti yalnız oraya uygulayan alan, ve onun görüntüyü izlemesi.

Maskenin yeri ve boyu klibin karesinin oranıdır; klip taşınınca maske de onunla gider. Kalem noktaları maskenin
ortasına göre -0,5 ile 0,5 arasındadır, bu yüzden çizilen şekil de taşınır, büyür ve döner."""
import math
from functools import lru_cache

import cv2
import numpy as np

SEKILLER = {"": "Yok", "daire": "Daire", "kutu": "Kutu", "kalem": "Kalemle çizilen", "kisi": "Kişi (kendisi bulunur)"}
ISLER = {"goster": "Yalnız içi görünsün", "uygula": "Renk ve efekt yalnız içine"}
ALAN = {"maske_x": (-1, 2), "maske_y": (-1, 2), "maske_en": (0.01, 4), "maske_boy": (0.01, 4), "maske_aci": (-3600, 3600), "maske_yumusak": (0, 100)}  # zamanla değişebilenler
KLIP = {"maske": "", "maske_is": "goster", "maske_ters": False, "maske_nokta": [], "maske_x": 0.5, "maske_y": 0.5, "maske_en": 0.5, "maske_boy": 0.5, "maske_aci": 0.0, "maske_yumusak": 10}
KOSELER = (-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)
DAIRE = tuple((math.cos(i * math.pi / 36) / 2, math.sin(i * math.pi / 36) / 2) for i in range(72))


def matris(d, w, h):
    """Maskenin birim karesini w×h görüntüye götüren 2×3 matris."""
    r = math.radians(d["maske_aci"])
    a, b = d["maske_en"] * w, d["maske_boy"] * h
    return np.array([[math.cos(r) * a, -math.sin(r) * b, d["maske_x"] * w], [math.sin(r) * a, math.cos(r) * b, d["maske_y"] * h]])


def noktalar(d):
    return {"kutu": KOSELER, "daire": DAIRE}.get(d["maske"]) or d["maske_nokta"]


def cevre(d, w, h, L=None):
    """Maskenin (ya da birim karedeki L noktalarının) w×h görüntüdeki noktaları."""
    m = matris(d, w, h)
    return np.array(L or noktalar(d), float) @ m[:, :2].T + m[:, 2]


def resim(d, im):
    """BGRX görüntünün görünürlüğü, 0-255. Değiştirilmez: saklanan kopya olabilir."""
    h, w = im.shape[:2]
    if d["maske"] == "kisi":
        return _kisi(im, d["maske_yumusak"], d["maske_ters"])
    return _resim(w, h, d["maske_ters"], *(d[a] for a in ALAN), d["maske"], tuple(map(tuple, d["maske_nokta"])))


@lru_cache(1)
def _kisi_modeli():
    import arkaplan
    if not arkaplan.KISI.exists():
        raise OSError("Kişiyi bulan model eksik. Tayf'ı yeniden kurmak düzeltir.")
    return arkaplan.oturum_ac(arkaplan.KISI)


def _kisi(im, yumusak, ters):
    """Görüntüdeki kişilerin görünürlüğü."""
    h, w = im.shape[:2]
    o = _kisi_modeli()
    x = cv2.resize(cv2.cvtColor(im, cv2.COLOR_BGRA2RGB), (256, 256), interpolation=cv2.INTER_AREA)
    s = o.run(None, {o.get_inputs()[0].name: x[None].astype(np.float32) / 255})[0][0]
    m = 1 - 1 / np.exp(s - s[..., :1]).sum(2)  # ilk sınıf arka plan
    m = cv2.resize(m.astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC)
    pay = 0.12 + yumusak * 0.0038  # modelin bulanık kenarı ne kadar keskinleşsin
    m = np.clip((m - 0.5) / (2 * pay) + 0.5, 0, 1)
    return cv2.convertScaleAbs(1 - m if ters else m, alpha=255)


@lru_cache(8)
def _resim(w, h, ters, x, y, en, boy, aci, yumusak, sekil, nokta):
    d = {"maske": sekil, "maske_nokta": nokta, "maske_x": x, "maske_y": y, "maske_en": en, "maske_boy": boy, "maske_aci": aci}
    s = yumusak * 0.0012 * min(w, h)
    o = min(1.0, 4 / s) if s else 1.0  # geniş yumuşama küçük boyda hesaplanır
    a, b = max(2, round(w * o)), max(2, round(h * o))
    m = np.zeros((b, a), np.uint8)
    n = cevre(d, a, b) - 0.5  # OpenCV noktanın ortasını tam sayı sayar
    cv2.fillPoly(m, [np.round(np.clip(n, -30000, 30000) * 16).astype(np.int32)], 255, cv2.LINE_AA, 4)
    if s:
        m = cv2.GaussianBlur(m, (0, 0), s * o, borderType=cv2.BORDER_REPLICATE)
    if o < 1:
        m = cv2.resize(m, (w, h), interpolation=cv2.INTER_LINEAR)
    m = 255 - m if ters else m
    m.setflags(write=False)
    return m


def carp(im, m):
    """Dört kanalı da görünürlükle çarpar."""
    return cv2.multiply(im, cv2.merge((m, m, m, m)), scale=1 / 255)


def karis(ham, islenmis, m):
    """Maskenin içinde işlenmiş, dışında ham görüntü."""
    m = m.astype(np.float32) / 255
    return cv2.blendLinear(islenmis, ham, m, 1 - m)


def cizilen(L):
    """Görüntünün oranıyla çizilen noktalardan maskenin ayarları; alan kaplamıyorsa None."""
    L = np.clip(np.array(L, float), 0, 1)
    if len(L) < 3:
        return None
    az, cok = L.min(0), L.max(0)
    if (cok - az).min() < 0.01:
        return None
    orta, boy = (az + cok) / 2, cok - az
    return {"maske": "kalem", "maske_nokta": [[round(float(v), 4) for v in n] for n in (L - orta) / boy], "maske_x": float(orta[0]), "maske_y": float(orta[1]),
            "maske_en": float(boy[0]), "maske_boy": float(boy[1]), "maske_aci": 0.0}


# ---------- izleme ----------

def izle(kareler, d):
    """Maskenin içindeki görüntünün hareketi: ilk kareden sonraki her kare için maskenin (x, y, en, boy, açı) değeri.

    kareler: BGRX görüntüler; d: maskenin ilk karedeki ayarları. Görüntü kaybolunca üretim durur."""
    kareler = iter(kareler)
    ilk = next(kareler, None)
    if ilk is None:
        return
    once = cv2.cvtColor(ilk, cv2.COLOR_BGRA2GRAY)
    h, w = once.shape
    T, d, n, sayi = np.eye(3), {**d, "maske_ters": False, "maske_yumusak": 0}, None, 0
    orta0, aci0, en0, boy0 = np.array([d["maske_x"] * w, d["maske_y"] * h, 1]), d["maske_aci"], d["maske_en"], d["maske_boy"]
    secenek = dict(winSize=(21, 21), maxLevel=3, criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 20, 0.02))
    for im in kareler:
        if n is None or len(n) < sayi * 0.6:
            n = cv2.goodFeaturesToTrack(once, 150, 0.01, 5, mask=np.array(resim(d, im)))
            if n is None:
                return
            sayi = len(n)
        simdi = cv2.cvtColor(im, cv2.COLOR_BGRA2GRAY)
        y, var, _ = cv2.calcOpticalFlowPyrLK(once, simdi, n, None, **secenek)
        g, var2, _ = cv2.calcOpticalFlowPyrLK(simdi, once, y, None, **secenek)  # geri izleyince başladığı yere dönmeyen nokta güvenilmez
        iyi = (var.ravel() == 1) & (var2.ravel() == 1) & (np.abs(g - n).reshape(-1, 2).max(1) < 0.7)
        if not iyi.any():
            return
        a, b = n[iyi].reshape(-1, 2), y[iyi].reshape(-1, 2)
        m, ic = cv2.estimateAffinePartial2D(a, b, ransacReprojThreshold=1.5) if len(a) >= 6 else (None, None)
        if m is None or not 0.8 < math.hypot(m[0, 0], m[1, 0]) < 1.25:
            m, ic = np.column_stack([np.eye(2), np.median(b - a, 0)]), None
        T = np.vstack([m, (0, 0, 1)]) @ T
        x, y0 = (T @ orta0)[:2]
        o = math.hypot(T[0, 0], T[1, 0])
        if not (-0.2 * w < x < 1.2 * w and -0.2 * h < y0 < 1.2 * h and 0.05 < o < 20):
            return
        d.update(maske_x=x / w, maske_y=y0 / h, maske_en=en0 * o, maske_boy=boy0 * o, maske_aci=aci0 + math.degrees(math.atan2(T[1, 0], T[0, 0])))
        yield tuple(float(d[a]) for a in ("maske_x", "maske_y", "maske_en", "maske_boy", "maske_aci"))
        n, once = (b if ic is None else b[ic.ravel() == 1]).reshape(-1, 1, 2), simdi


def sadelestir(L, pay):
    """[[kare, değer], ...] listesinden, düz çizgiyle birleşince pay kadar bile sapmayan en az nokta."""
    x, y = np.array(L, float).T
    kalan, yigin = {0, len(L) - 1}, [(0, len(L) - 1)]
    while yigin:
        a, b = yigin.pop()
        if b - a < 2:
            continue
        s = np.abs(y[a:b + 1] - np.interp(x[a:b + 1], (x[a], x[b]), (y[a], y[b])))
        i = a + int(s.argmax())
        if s.max() > pay:
            kalan.add(i)
            yigin += [(a, i), (i, b)]
    return [L[i] for i in sorted(kalan)]


def izlenen_anahtarlar(k, t0, d, L):
    """Klibin izlemeden sonraki anahtarları: t0'dan öncekiler durur, sonrakilerin yerini izlenen yer alır. d: t0'daki ayarlar, L: izle()'nin verdikleri."""
    yeni = dict(k["anahtar"])
    ilk = [d[a] for a in ("maske_x", "maske_y", "maske_en", "maske_boy", "maske_aci")]
    L = [ilk, *L]
    buyudu, dondu = any(abs(x[2] / ilk[2] - 1) > 0.03 for x in L), any(abs(x[4] - ilk[4]) > 2 for x in L)
    for i, (ad, pay, olsun) in enumerate((("maske_x", 0.0015, True), ("maske_y", 0.0015, True), ("maske_en", 0.004, buyudu), ("maske_boy", 0.004, buyudu), ("maske_aci", 0.7, dondu))):
        if olsun:
            yeni[ad] = [a for a in yeni.get(ad, ()) if a[0] < t0] + [[t0 + t, v, "duz"] for t, v in sadelestir([[t, x[i]] for t, x in enumerate(L)], pay)]
    return yeni
