# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Çok kamera: aynı anı çeken videolar seslerinden eşleştirilir, sonra zaman çizgisinde hangi kameranın görüneceği seçilir.

Takım p["kameralar"] içinde durur: {"no", "L": [{"yol", "kay", "ince"}]}. kay: ilk kameranın 0. saniyesinin bu videodaki saniyesi.
Seçilen her görüntü sıradan bir kliptir; "kamera" alanı takımının numarasıdır. Kamera değiştirmek klibi böler ve sonraki parçanın dosyasını değiştirir."""
import math

import numpy as np

import video

ADIM = video.HIZ // 200  # eşleştirme saniyede 200 noktayla yapılır
EN_AZ_GUVEN = 9.0  # doğru eşleşmenin tepesi, öbür yerlerin dağılımının en az bu kadar üstündedir


def _iz(ses):
    """Sesin anlık yükselişleri: mikrofonların uzaklığından ve ses düzeyinden az etkilenir."""
    L = []
    for i in range(0, len(ses) - ADIM + 1, ADIM * 4000):
        x = np.asarray(ses[i:i + ADIM * 4000], np.float32).mean(1)
        x = x[:len(x) // ADIM * ADIM].reshape(-1, ADIM)
        L.append(np.sqrt((x ** 2).mean(1)))
    if not L:
        return np.zeros(1)
    x = np.maximum(0, np.diff(np.log(np.concatenate(L) + 30), prepend=0))
    x[0] = 0
    return x - x.mean()


def kayma(a, b):
    """(b, a'dan kaç saniye önce kayda başlamış, güven): a'daki t anı b'de t + kayma'dadır. Sesler (n, 2) int16."""
    x, y = _iz(a), _iz(b)
    n = 1 << math.ceil(math.log2(len(x) + len(y)))
    c = np.fft.irfft(np.fft.rfft(y, n) * np.conj(np.fft.rfft(x, n)), n)
    j = int(c.argmax())
    return (j if j < len(y) else j - n) * ADIM / video.HIZ, float((c[j] - c.mean()) / (c.std() or 1))


def esles(depo, klipler, dur=lambda: False):
    """Kliplerin ilkine göre kaymaları: [saniye ya da sesi eşleşmediyse None]. Uzun sürer, arka planda çağrılır."""
    sesler = []
    for yol, sesli in klipler:
        if dur():
            return None
        sesler.append(depo.coz(yol) if sesli else None)
    L = [0.0]
    for s in sesler[1:]:
        k, guven = kayma(sesler[0], s) if s is not None and len(s) and sesler[0] is not None and len(sesler[0]) else (0, 0)
        L.append(k if guven >= EN_AZ_GUVEN else None)
    return L


def uygun(p, k):
    """Klip takıma girebilir mi: fotoğraf, grup, donmuş ya da hızı zamanla değişen klip giremez."""
    return not video.duran(p["medya"][k["yol"]]) and k["hiz"] == 1 and not video.ozel_hiz(k)


def kur(p, nolar, kaymalar):
    """Klipleri takım yapar: ilki zaman çizgisinde kalır ve sesi ayrılır, öbürleri çizgiden kalkar. Kayması None olan, kliplerin başları aynı an sayılarak hizalanır."""
    K = [next(k for k in p["klipler"] if k["no"] == no) for no in nolar]
    ilk = K[0]
    no = max((t["no"] for t in p["kameralar"]), default=0) + 1
    L = [{"yol": k["yol"], "kay": round(k["bas"] - ilk["bas"] if s is None else s, 4), "ince": 0} for k, s in zip(K, kaymalar)]
    p["kameralar"] = [*p["kameralar"], {"no": no, "L": L}]
    ilk["kamera"] = no
    p["klipler"][:] = [k for k in p["klipler"] if k is ilk or k["no"] not in nolar]
    if p["medya"][ilk["yol"]]["ses"] and video.sesli(ilk):
        video.sesi_ayir(p, ilk)
    return ilk


def takim(p, k):
    """(klibin kameraları, görünen kameranın sırası); klip bir takımdan değilse None."""
    t = next((t for t in p["kameralar"] if t["no"] == k["kamera"]), None) if k and k["kamera"] else None
    j = next((j for j, x in enumerate(t["L"]) if x["yol"] == k["yol"]), None) if t else None
    return None if j is None else (t["L"], j)


def ani(p, k, a, j):
    """Klibin a. karesinde j. kameranın videosundaki saniye; kamera o sırada kayıtta değilse None."""
    L, simdi = takim(p, k)
    t = video.kare_ani(p, k, a) + L[j]["kay"] - L[simdi]["kay"]
    return max(0.0, t) if -0.5 / p["fps"] < t < p["medya"][L[j]["yol"]]["sure"] else None


def gec(p, i, j):
    """i. kareden klibin sonuna dek j. kameranın görüntüsüne geçer; o kamera daha önce kapandıysa kapandığı yere dek. Değişen klip; geçilemiyorsa ValueError."""
    k, n = video.bul(p, i)
    L, simdi = takim(p, k)
    if j == simdi:
        return None
    if ani(p, k, i - n, j) is None:
        raise ValueError("Bu kamera o sırada kayıtta değil.")
    if i > n:
        k = video.bol(p, i)
        if k is None:
            raise ValueError("Bir geçişe çok yakın. Çubuğu biraz uzağa götür.")
    fark = L[j]["kay"] - L[simdi]["kay"]
    sigan = int((p["medya"][L[j]["yol"]]["sure"] - k["bas"] - fark) * p["fps"] + 0.05)
    if 0 < sigan < k["kare"]:
        video.bol(p, i + sigan)
    eski = next((x for x in p["klipler"] if x is not k and x["kamera"] == k["kamera"] and x["yol"] == L[j]["yol"]), None)
    k["yol"], k["bas"] = L[j]["yol"], max(0.0, k["bas"] + fark)
    video.gorunus_yapistir(eski or {**video.KLIP, "anahtar": {}}, k)  # her kameranın rengi ve yeri kendinin kalır
    j = p["klipler"].index(k)
    if j + 1 < len(p["klipler"]):
        _birlestir(p, k, p["klipler"][j + 1])
    return p["klipler"][j - 1] if j and _birlestir(p, p["klipler"][j - 1], k) else k


def _birlestir(p, a, b):
    """Aynı kameranın kesintisiz süren iki klibini tek klip yapar; ayarları ayrıysa dokunmaz."""
    ayni = all(a[x] == b[x] for x in ("yol", "kamera", "ses", "ses_fx", "sabit", "akis", *video.GORUNUS)) and not a["anahtar"] and not b["anahtar"] and b["gecis"] == "yok" and video.hal_oku(a) == video.hal_oku(b)
    if not ayni or abs(video.an(p, a, a["kare"]) - b["bas"]) > 0.5 / p["fps"]:
        return False
    a["kare"], a["ses_cik"] = a["kare"] + b["kare"], b["ses_cik"]
    p["klipler"].remove(b)
    return True


def duzelt(p, k, ince):
    """Klibin kamerasının eşlemesini, sesten bulunana göre ince kareye getirir; o kameradan alınan bütün klipler birlikte kayar."""
    L, j = takim(p, k)
    fark = (ince - L[j]["ince"]) / p["fps"]
    p["kameralar"] = [{**t, "L": [{**x, "kay": round(x["kay"] + fark, 4), "ince": ince} if i == j else x for i, x in enumerate(L)]} if t["no"] == k["kamera"] else t for t in p["kameralar"]]
    for x in p["klipler"]:
        if x["kamera"] == k["kamera"] and x["yol"] == k["yol"]:
            x["bas"] = min(max(0.0, x["bas"] + fark), max(0.0, p["medya"][x["yol"]]["sure"] - x["kare"] / p["fps"]))
