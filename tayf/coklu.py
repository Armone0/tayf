# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Birkaç fotoğraftan tek görüntü: kolaj, HDR, odak birleştirme, panorama, uzun pozlama, yıldız izi ve gökyüzü değiştirme. Arayüzden bağımsız."""
import math

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

import islem

# shortcut: karelerin toplam piksel sınırı; birleştirme piksel başına ~50 bayt ister, 60 MP yaklaşık 4 GB tutar.
# Daha büyük çıktı gerekirse birleştirmeyi şerit şerit yapmak gerekir.
HDR_PIKSEL = 60e6


def kolaj(resimler, W, H, bosluk, renk):
    """RGB uint8 resimleri sırayla satırlara ya da sütunlara dizer; sayfayı dolduracak kadar ortadan kırpar. bosluk: piksel."""
    if not resimler:
        raise ValueError("Kolaj için fotoğraf seçilmedi.")
    oran = np.array([r.shape[1] / r.shape[0] for r in resimler])
    yatay, dikey = _diz(oran, W, H, bosluk), _diz(1 / oran, H, W, bosluk)
    kutular = yatay[1] if yatay[0] <= dikey[0] else [(y0, x0, y1, x1) for x0, y0, x1, y1 in dikey[1]]
    sayfa = np.full((H, W, 3), renk, np.uint8)
    for r, (x0, y0, x1, y1) in zip(resimler, kutular):
        sayfa[y0:y1, x0:x1] = _doldur(r, x1 - x0, y1 - y0)
    return sayfa


def _diz(oran, W, H, bosluk):
    """En iyi satır düzeni: (ceza, kutular). Ceza, kırpma ile fotoğraf boyları arasındaki eşitsizliğin toplamıdır."""
    n = len(oran)
    if n <= 10:  # bütün sıralı bölünmeler
        bolmeler = [np.split(np.arange(n), [i + 1 for i in range(n - 1) if b >> i & 1]) for b in range(1 << (n - 1))]
    else:  # toplam genişlik satırlara eşit bölünür
        orta = (np.cumsum(oran) - oran / 2) / oran.sum()
        bolmeler = [[g for g in (np.nonzero((orta * k).astype(int) == i)[0] for i in range(k)) if len(g)] for k in range(1, n + 1)]

    def dene(gruplar):
        boylar = np.array([max(W - (len(g) + 1) * bosluk, 1) / oran[g].sum() for g in gruplar])
        kat = max(H - (len(gruplar) + 1) * bosluk, 1) / boylar.sum()
        alan = np.concatenate([np.log(oran[g] * b * b) for g, b in zip(gruplar, boylar)])
        return abs(math.log(kat)) + 0.6 * alan.std(), gruplar, boylar * kat, boylar
    ceza, gruplar, yukseklik, boylar = min(map(dene, bolmeler), key=lambda s: s[0])
    kutular, y = [], bosluk
    for g, yuk, boy in zip(gruplar, yukseklik, boylar):
        x = bosluk
        for i in g:
            kutular.append((round(x), round(y), round(x + oran[i] * boy), round(y + yuk)))
            x += oran[i] * boy + bosluk
        y += yuk + bosluk
    return ceza, kutular


def yan_yana(oranlar, en, yuk, bosluk):
    """Kırpmadan dizme (moodboard): her satır en genişliğini doldurur, son satır yuk yüksekliğinde kalabilir. [(x, y, w, h)]"""
    kutular, satir, y = [], [], 0.0
    for i, o in enumerate(oranlar):
        satir.append(o)
        h = (en - bosluk * (len(satir) - 1)) / sum(satir)
        son = i == len(oranlar) - 1
        if h <= yuk or son:
            h, x = min(h, yuk * 1.3), 0.0
            for s in satir:
                kutular.append((x, y, s * h, h))
                x += s * h + bosluk
            y, satir = y + h + bosluk, []
    return kutular


def ana_renkler(resimler, n=6):
    """Fotoğrafların ortak paleti: birbirinden ayrı en çok n renk [(r, g, b)], koyudan açığa. resimler: uint8 RGB."""
    p = np.concatenate([cv2.resize(r, (48, 48), interpolation=cv2.INTER_AREA).reshape(-1, 3) for r in resimler])
    lab = cv2.cvtColor(p[None].astype(np.float32) / 255, cv2.COLOR_RGB2LAB)[0]
    cv2.setRNGSeed(1)  # aynı fotoğraflar hep aynı renkleri versin
    _, no, orta = cv2.kmeans(lab, min(n * 2, len(lab)), None, (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 30, 0.5), 2, cv2.KMEANS_PP_CENTERS)
    sayi, secilen = np.bincount(no.ravel(), minlength=len(orta)), []
    # Yalnız çokluğa bakılsa küçük ama canlı renkler (kırmızı şemsiye) hiç gelmezdi
    for i in np.argsort(-np.sqrt(sayi) * (20 + np.hypot(orta[:, 1], orta[:, 2]))):
        if sayi[i] and all(np.linalg.norm(orta[i] - orta[j]) > 12 for j in secilen):
            secilen.append(i)
    secilen = sorted(secilen[:n], key=lambda i: orta[i, 0])
    rgb = cv2.cvtColor(orta[None, secilen], cv2.COLOR_LAB2RGB)[0]
    return [tuple(int(v) for v in np.clip(r * 255 + 0.5, 0, 255)) for r in rgb]


def kontakt(resimler, adlar, sutun, W=1654, H=2339):
    """Kontakt baskının sayfaları (A4, 200 dpi; uint8 RGB), sırayla: fotoğraflar kırpılmadan ızgarada, altında adı."""
    kenar, ara = round(W * 0.05), round(W * 0.02)
    en = (W - 2 * kenar - (sutun - 1) * ara) // sutun
    px = max(14, min(30, en // 13))
    yazi = 2 * px
    satir = max(1, (H - 2 * kenar + ara) // (round(en * 0.75) + yazi + ara))
    boy = (H - 2 * kenar + ara) // satir - yazi - ara
    try:
        f = ImageFont.truetype("segoeui.ttf", px)
    except OSError:
        f = ImageFont.load_default(px)
    sayfa = None
    for i, (r, ad) in enumerate(zip(resimler, adlar)):
        n = i % (sutun * satir)
        if n == 0:
            if sayfa:
                yield np.array(sayfa)
            sayfa = Image.new("RGB", (W, H), "white")
        x, y = kenar + n % sutun * (en + ara), kenar + n // sutun * (boy + yazi + ara)
        k = min(en / r.shape[1], boy / r.shape[0])
        r = cv2.resize(r, (max(1, round(r.shape[1] * k)), max(1, round(r.shape[0] * k))), interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)
        sayfa.paste(Image.fromarray(r), (x + (en - r.shape[1]) // 2, y + (boy - r.shape[0]) // 2))
        while f.getlength(ad) > en and len(ad) > 4:
            ad = ad[:-4].rstrip() + "..." if not ad.endswith("...") else ad[:-5].rstrip() + "..."
        ImageDraw.Draw(sayfa).text((x + en / 2, y + boy + yazi / 2), ad, "#333333", f, "mm")
    if sayfa:
        yield np.array(sayfa)


def _doldur(im, w, h):
    s = max(w / im.shape[1], h / im.shape[0])
    kw, kh = min(im.shape[1], max(1, round(w / s))), min(im.shape[0], max(1, round(h / s)))
    x, y = (im.shape[1] - kw) // 2, (im.shape[0] - kh) // 2
    return cv2.resize(im[y:y + kh, x:x + kw], (w, h), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC)


def hdr(resimler):
    """Aynı yerin farklı pozlamalı çekimlerini (uint8/uint16 RGB) hizalar ve tek 16 bit görüntüde toplar."""
    kareler = _ayni_boy(list(resimler))
    ref = sorted(range(len(kareler)), key=lambda i: kareler[i][::8, ::8].mean())[len(kareler) // 2]
    kareler, ic = _ust_uste(kareler, ref, cv2.MOTION_EUCLIDEAN)
    kareler = _izsiz(kareler, ref, 0.002)
    c = cv2.createMergeMertens(1, 1, 1).process(kareler)  # OpenCV varsayılanı pozlamayı hesaba katmaz
    return (np.clip(c[ic], 0, 1) * 65535 + 0.5).astype(np.uint16)


def odak(resimler):
    """Aynı yerin farklı uzaklığa netlenmiş çekimlerinin net yerlerini tek 16 bit görüntüde toplar."""
    kareler = _ayni_boy(list(resimler))
    # Netlik değişince görüş açısı da biraz değişir: hizalama büyütmeyi de kapsar.
    kareler, ic = _ust_uste(kareler, len(kareler) // 2, cv2.MOTION_AFFINE, True)
    kareler = _izsiz(kareler, len(kareler) // 2, 0.012)  # geniş yumuşatma: netlik farkı hareket sanılmasın
    kat = max(1, int(math.log2(min(kareler[0].shape[:2]) / 16)))
    en_iyi, taban = [None] * kat, 0
    for a in kareler:
        a = a / 255
        for i in range(kat):
            alt = cv2.pyrDown(a)
            ayrinti = a - cv2.pyrUp(alt, dstsize=a.shape[1::-1])
            guc = cv2.GaussianBlur((ayrinti ** 2).sum(2), (0, 0), 2)
            if en_iyi[i] is None:
                en_iyi[i] = ayrinti, guc
            else:
                e, g = en_iyi[i]
                e[guc > g] = ayrinti[guc > g]
                np.maximum(g, guc, out=g)
            a = alt
        taban = taban + a / len(kareler)
    for ayrinti, _ in reversed(en_iyi):
        taban = cv2.pyrUp(taban, dstsize=ayrinti.shape[1::-1]) + ayrinti
    return (np.clip(taban[ic], 0, 1) * 65535 + 0.5).astype(np.uint16)


def _ayni_boy(resimler):
    """Kareler float32 (0..255), gerekirse belleğe sığacak kadar küçültülmüş."""
    h, w = resimler[0].shape[:2]
    if any(r.shape != resimler[0].shape for r in resimler):
        raise ValueError("Birleştirilecek fotoğraflar aynı boyda ve aynı yönde olmalı.")
    k = min(1, math.sqrt(HDR_PIKSEL / (w * h * len(resimler))))
    return [np.multiply(islem.kucult(r, round(max(w, h) * k)), 255 / np.iinfo(r.dtype).max, dtype=np.float32) for r in resimler]


def _ust_uste(kareler, ref, hareket, ayni_isik=False):
    """(ref karesinin üstüne oturtulmuş kareler, hepsinde dolu olan alan)

    ayni_isik: pozlamaları aynı. Akan su ya da yürüyen biri hizayı kandırabilir: ortanca fark azalmıyorsa (sehpa) kare olduğu gibi kalır.
    """
    h, w = kareler[0].shape[:2]
    pay = np.zeros(2)
    kose = np.array([[0, w, 0, w], [0, 0, h, h], [1, 1, 1, 1.0]])
    for i, a in enumerate(kareler):
        if i != ref:
            M = _hizala(kareler[ref], a, hareket)
            oturan = cv2.warpAffine(a, M[:2], (w, h), flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)
            if ayni_isik:
                once, sonra = (float(np.median(np.abs(k[::4, ::4] - kareler[ref][::4, ::4]))) for k in (a, oturan))
                if sonra >= once:
                    continue
            pay = np.maximum(pay, np.abs(M[:2] @ kose - kose[:2]).max(1))
            kareler[i] = oturan
    x, y = (int(math.ceil(v)) if v > 0.5 else 0 for v in pay)  # kaymış karelerin boş kalan kenarları
    return kareler, (slice(y, h - y), slice(x, w - x))


def _izsiz(kareler, ref, yumusak):
    """Çekimler arasında yeri değişen şeyin olduğu yerleri ref karesinden alır; yoksa her karede yarı saydam izi kalırdı.

    ref'in ışığı önce öteki karenin ışığına getirilir: pozlama farkı hareket sayılmaz. yumusak: uzun kenarın oranı.
    """
    r = kareler[ref]
    h, w = r.shape[:2]
    kucuk = islem.kucult(np.clip(r, 0, 255).astype(np.uint8), 1000)
    sigma = max(0.8, yumusak * max(kucuk.shape))
    belli = ((kucuk.min(2) > 6) & (kucuk.max(2) < 249)).astype(np.uint8)  # patlayan ve kararan yer karşılaştırılamaz
    for i, a in enumerate(kareler):
        if i == ref:
            continue
        b = islem.kucult(np.clip(a, 0, 255).astype(np.uint8), 1000)
        esler = [_dagilim_esi(kucuk[..., k], b[..., k]) for k in range(3)]
        beklenen = np.dstack([e[kucuk[..., k]] for k, e in enumerate(esler)])
        fark = np.abs(cv2.GaussianBlur(beklenen - b.astype(np.float32), (0, 0), sigma)).max(2)
        m = cv2.morphologyEx(((fark > 28) & (belli > 0)).astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        if not m.any():
            continue
        cap = 2 * round(0.008 * max(b.shape)) + 1
        m = cv2.GaussianBlur(cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (cap, cap))).astype(np.float32), (0, 0), cap / 4)
        m = cv2.resize(m, (w, h), interpolation=cv2.INTER_LINEAR)[..., None]
        yerine = np.dstack([np.interp(r[..., k], np.arange(256), e) for k, e in enumerate(esler)]).astype(np.float32)
        kareler[i] = a + (yerine - a) * m
    return kareler


def _dagilim_esi(a, b):
    """a'nın (uint8, tek kanal) her düzeyinin b'deki karşılığı, 256 ondalıklı değer."""
    ka, kb = (np.cumsum(np.bincount(x.ravel(), minlength=256)) / x.size for x in (a, b))
    kb, ilk = np.unique(kb, return_index=True)
    return np.interp(ka, kb, ilk).astype(np.float32)


def uzun_pozlama(resimler):
    """Art arda çekimlerin ortalaması: su ve bulut akar, geçen insanlar silinir. resimler: sırayla okunur, hepsi bellekte durmaz."""
    ref = toplam = None
    for n, r in enumerate(_sirayla(resimler), 1):
        if ref is None:
            ref, toplam = r, np.zeros_like(r)
            continue
        kare = _ust_uste([ref, r], 0, cv2.MOTION_EUCLIDEAN, True)[0][1]
        toplam += np.clip(kare / 255, 0, 1) ** 2.2  # ortalama ışıkta alınır: farlar ve parıltılar sönmesin
    toplam += (ref / 255) ** 2.2
    return ((toplam / n) ** (1 / 2.2) * 65535 + 0.5).astype(np.uint16)


def yildiz_izi(resimler):
    """Sehpadan çekilmiş gece karelerinin her yerdeki en parlak hâli. Hizalanmaz: yıldızın yer değiştirmesi izin kendisidir."""
    y = None
    for r in _sirayla(resimler):
        y = r if y is None else np.maximum(y, r, out=y)
    return (y / 255 * 65535 + 0.5).astype(np.uint16)


def _sirayla(resimler):
    """Kareleri tek tek, float32 (0..255) verir; boyu ilkinden ayrı olan kabul edilmez."""
    boy = None
    for r in resimler:
        if boy is None:
            boy = r.shape
        elif r.shape != boy:
            raise ValueError("Birleştirilecek fotoğraflar aynı boyda ve aynı yönde olmalı.")
        yield np.multiply(r, 255 / np.iinfo(r.dtype).max, dtype=np.float32)


def _isik_esitle(koyu, parlak):
    """koyu'nun parlaklık dağılımını parlak'ınkine eşler (uint8, tek kanal)."""
    k, p = (np.cumsum(np.bincount(x.ravel(), minlength=256)) / x.size for x in (koyu, parlak))
    return np.minimum(np.searchsorted(p, k), 255).astype(np.uint8)[koyu]


def _hizala(ref, a, hareket=cv2.MOTION_EUCLIDEAN):
    """ref pikselini a'daki yerine götüren matris. Bulunamazsa ya da kayma akla yatkın değilse birim matris."""
    r, b = (islem.kucult(np.clip(x, 0, 255).astype(np.uint8), 1000)[..., 1] for x in (ref, a))
    # Koyu kare parlak olanın dağılımına getirilir: ikisi de aynı yerde patlar, patlayan alanlar hizayı kaydırmaz.
    if r.mean() < b.mean():
        r = _isik_esitle(r, b)
    else:
        b = _isik_esitle(b, r)
    M = np.eye(3)
    try:
        for boy in (4, 1):  # önce küçükte kabaca
            S = np.diag([boy, boy, 1.0])
            T = (np.linalg.inv(S) @ M @ S)[:2].astype(np.float32)
            kucuk = [cv2.resize(x, None, fx=1 / boy, fy=1 / boy, interpolation=cv2.INTER_AREA) for x in (r, b)]
            _, T = cv2.findTransformECC(*kucuk, T, hareket, (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 80, 1e-5), None, 5)
            M = S @ np.vstack([T, [0, 0, 1]]) @ np.linalg.inv(S)
    except cv2.error:
        return np.eye(3)
    if np.abs(M[:2, 2]).max() > 0.1 * max(r.shape) or abs(M[0, 1]) > 0.1:
        return np.eye(3)
    k = max(ref.shape) / max(r.shape)
    return islem._kaydir(-0.5, -0.5) @ np.diag([k, k, 1]) @ islem._kaydir(0.5, 0.5) @ M @ (
        islem._kaydir(-0.5, -0.5) @ np.diag([1 / k, 1 / k, 1]) @ islem._kaydir(0.5, 0.5))


def panorama(resimler):
    """Yan yana çekilmiş, birbirine binen kareleri (uint8/uint16 RGB) tek geniş görüntüde birleştirir."""
    if sum(r.shape[0] * r.shape[1] for r in resimler) > HDR_PIKSEL * 2:
        resimler = [islem.kucult(r, 4000) for r in resimler]
    sekiz = [cv2.cvtColor(r if r.dtype == np.uint8 else (r >> 8).astype(np.uint8), cv2.COLOR_RGB2BGR) for r in resimler]
    durum, p = cv2.Stitcher.create(cv2.Stitcher_PANORAMA).stitch(sekiz)
    if durum != cv2.Stitcher_OK:
        raise ValueError("Kareler birleşmedi. Yan yana fotoğraflar birbirine en az üçte bir oranında binmeli.")
    return cv2.cvtColor(_ic_kutu(p), cv2.COLOR_BGR2RGB)


def _ic_kutu(p):
    """Birleştirmenin siyah kalan kenarlarını atar: içinde boş yer olmayan dikdörtgen, en boş kenardan kısaltılarak bulunur."""
    bos = cv2.copyMakeBorder((p.max(2) == 0).astype(np.uint8), 1, 1, 1, 1, cv2.BORDER_CONSTANT, value=1)
    n, etiket = cv2.connectedComponents(bos)  # yalnız kenara bağlı siyahlar boştur, fotoğrafın içindeki siyah değil
    bos = (etiket == etiket[0, 0])[1:-1, 1:-1]
    y0, y1, x0, x1 = 0, bos.shape[0], 0, bos.shape[1]
    while y1 - y0 > 2 and x1 - x0 > 2:
        k = [bos[y0, x0:x1].mean(), bos[y1 - 1, x0:x1].mean(), bos[y0:y1, x0].mean(), bos[y0:y1, x1 - 1].mean()]
        i = int(np.argmax(k))
        if k[i] == 0:
            break
        y0, y1, x0, x1 = y0 + (i == 0), y1 - (i == 1), x0 + (i == 2), x1 - (i == 3)
    return p[y0:y1, x0:x1]


# ---------- gökyüzü değiştirme ----------

def _gok_kutusu(m):
    """Maskede yalnız gökyüzü olan en büyük dikdörtgen: (x0, y0, x1, y1), 0..1."""
    h, w = 120, 160
    dolu = cv2.resize(m, (w, h), interpolation=cv2.INTER_AREA) > 215
    boy, en_iyi, kutu = np.zeros(w + 1, int), 0, None
    for y in range(h):
        boy[:w] = np.where(dolu[y], boy[:w] + 1, 0)
        yigin = []
        for x in range(w + 1):  # sondaki 0 yığını boşaltır
            sol = x
            while yigin and yigin[-1][1] >= boy[x]:
                sol, b = yigin.pop()
                if b * (x - sol) > en_iyi:
                    en_iyi, kutu = b * (x - sol), (sol / w, (y - b + 1) / h, x / w, (y + 1) / h)
            yigin.append((sol, boy[x]))
    return kutu


def gokyuzu_degistir(im, yeni):
    """im: uint8 RGB; gökyüzünün yerine yeni fotoğrafın (uint8 RGB) gökyüzünü koyar. Yerin ışığını da biraz yeni gökyüzüne yaklaştırır."""
    H, W = im.shape[:2]
    m, my = islem.gokyuzu_bul(im), islem.gokyuzu_bul(yeni)
    if m is None:
        raise ValueError("Bu fotoğrafta gökyüzü bulunamadı.")
    kutu = _gok_kutusu(my) if my is not None else None
    if kutu is None or (kutu[2] - kutu[0]) * (kutu[3] - kutu[1]) < 0.08:
        raise ValueError("Seçtiğin gökyüzü fotoğrafında yeterince büyük, boş bir gökyüzü bulunamadı.")
    h, w = m.shape
    k = islem.kucult(im, 640).astype(np.float32)
    # Eski gökyüzünün düz rengi: yalnız kesin gökyüzünden, kenara doğru yayılarak
    kesin = cv2.erode((m > 250).astype(np.uint8), np.ones((5, 5), np.uint8)).astype(np.float32)
    s = 0.03 * w
    pay, payda = cv2.GaussianBlur(k * kesin[..., None], (0, 0), s), cv2.GaussianBlur(kesin, (0, 0), s)
    ort = k[kesin > 0].mean(0) if kesin.any() else k[m > 128].mean(0)
    eski = (pay + 1e-3 * ort) / (payda + 1e-3)[..., None]
    # Dal ve yaprak yalnız kenara yakın korunur; açıkta kalan bulut ve kuş eski gökyüzüyle gider
    uzak = cv2.distanceTransform((m > 128).astype(np.uint8), cv2.DIST_L2, 5)
    kenar = np.clip(2 - uzak / (0.02 * w), 0, 1).astype(np.float32)
    # Yeni gökyüzü: eskisinin kapladığı yere sığacak en küçük boyda, altı ufka oturur
    satir = np.flatnonzero((m > 25).any(1))
    boy = min(H, math.ceil((satir[-1] + 1) / h * H))
    yh, yw = yeni.shape[:2]
    g = yeni[round(kutu[1] * yh):round(kutu[3] * yh), round(kutu[0] * yw):round(kutu[2] * yw)]
    o = max(W / g.shape[1], boy / g.shape[0])
    ew, eh = W / o, boy / o
    x, y = (g.shape[1] - ew) / 2, g.shape[0] - eh
    g = cv2.warpAffine(g, np.float32([[o, 0, -x * o + (o - 1) / 2], [0, o, -y * o + (o - 1) / 2]]), (W, boy), flags=cv2.INTER_CUBIC if o > 1 else cv2.INTER_AREA, borderMode=cv2.BORDER_REPLICATE)
    isik = np.clip((g.reshape(-1, 3).mean(0) + 12) / (ort + 12), 0.4, 1.6) ** 0.3
    sonuc = np.empty_like(im)
    for a in range(0, H, 512):  # şerit şerit: büyük fotoğrafta ara diziler gigabaytlar tutardı
        b = min(H, a + 512)
        M = np.float32([[w / W, 0, (w / W - 1) / 2], [0, h / H, a * h / H + (h / H - 1) / 2]])
        ma, es, ke = (cv2.warpAffine(z, M, (W, b - a), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE) for z in (m, eski, kenar))
        t, ma = im[a:b].astype(np.float32), (ma.astype(np.float32) / 255)[..., None]
        yer = t * isik
        ust = np.zeros_like(t)
        if a < boy:
            ust[:min(b, boy) - a] = g[a:min(b, boy)]
        # Kenarda kalan fark yalnız koyuysa daldır; açık fark eski gökyüzünün halesidir
        dal = np.clip((es - t).max(2) / np.maximum(es.max(2), 1) * 2.2 - 0.25, 0, 1) * ke
        ma = ma * (1 - dal[..., None])
        sonuc[a:b] = np.clip(yer * (1 - ma) + ust * ma, 0, 255) + 0.5
    return sonuc
