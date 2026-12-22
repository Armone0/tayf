# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Yapay zekâ uygulamalarının Tayf'ı kullanması için MCP sunucusu: Tayf.exe --mcp <izinli klasör>...

Pencere açılmaz, ağ kullanılmaz: istekler standart girişten satır satır JSON olarak gelir, yanıtlar standart çıkışa yazılır.
Yalnız verilen klasörlerde çalışır; var olan hiçbir dosyanın üstüne yazmaz (kendi yazdığı .tsf belgesi dışında).
Araçlar sonucu resim olarak da döndürür: yapay zekâ yaptığını görüp düzeltebilir.
"""
import base64
import copy
import hashlib
import io
import json
import math
import os
import sys
from pathlib import Path

import cv2
import numpy as np
from PyQt5.QtCore import QBuffer, QPointF, QRectF, Qt
from PyQt5.QtGui import QColor, QGuiApplication, QTransform
from PyQt5.QtNetwork import QLocalSocket

import arkaplan
import dosya
import ikon
import islem
import sablon
import sayfa as belgeler
import zeka
from duzen import cerceve_olur, cerceveye_koy
from katman import HIZALAR, Katman, bos, dizi, grup_sonu, katmanlari_ciz, proje_bayt, proje_oku, resim_oku

ONIZLEME = 1024  # yapay zekâya giden resmin uzun kenarı
SURUMLER = ("2025-06-18", "2025-03-26", "2024-11-05")
ACIKLAMA = """Tayf, bu bilgisayardaki fotoğraf düzenleme ve sayfa tasarımı uygulamasıdır.
Önce klasor_listele ile dosyaları gör. Düzenlemeden önce foto_bak ile fotoğrafa bak; her araç sonucu resim olarak döndürür, bakıp gerekirse düzelt.
Fotoğraf konumları 0 ile 1 arasında orandır (sol üst köşe 0, 0). Belge konumları pikseldir.
pencere_ ile başlayan araçlar kullanıcının açık Tayf penceresinde, onun gözü önünde çalışır: önce pencere_bak, her değişiklikten sonra gelen yeni surum ile devam et.
Orijinal dosyalar değişmez; ad doluysa sonuç "ad (2)" olarak kaydedilir, gerçek yol yanıtta yazar."""


class Hata(Exception):
    """Yapay zekâya gösterilecek, düzeltebileceği hata."""


# ---------- izinli klasörler ----------

KOKLER = []
BENIM = {}  # bu oturumda yazılan belgeler: yol -> değişme anı. Yalnız bunların üstüne yazılır.


def izinli(yol):
    """Kısayollar çözülmüş tam yol; izinli klasörlerin dışındaysa hata."""
    def icinde(y):
        return ":" not in str(y)[2:] and any(y.is_relative_to(k) for k in KOKLER)
    try:
        # Önce yalnız yazılışına bakılır: ağ yolunu çözmek bile o bilgisayara bağlanır
        y = Path(os.path.normpath(KOKLER[0] / yol))
        y = icinde(y) and y.resolve()
    except (OSError, ValueError) as e:
        raise Hata(f"Yol geçersiz: {yol}") from e
    if not y or not icinde(y):
        raise Hata(f"Bu yola izin yok. İzinli klasörler: {', '.join(map(str, KOKLER))}")
    return y


def okunacak(yol, turler):
    y = izinli(yol)
    if y.suffix.lower() not in turler:
        raise Hata(f"Bu dosya türü burada açılmaz: {y.name}. Olabilenler: {' '.join(sorted(turler))}")
    if not y.is_file():
        raise Hata(f"Dosya yok: {y}")
    return y


def yazilacak(yol, *turler):
    y = izinli(yol)
    if y.suffix.lower() not in turler:
        raise Hata(f"Hedefin uzantısı şunlardan biri olmalı: {' '.join(turler)}")
    if not y.parent.is_dir():
        raise Hata(f"Klasör yok: {y.parent}")
    return dosya.bos_ad(y)


# ---------- resim ve yanıt ----------

def resim(rgb):
    b = cv2.imencode(".jpg", cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 85])[1]
    return {"type": "image", "data": base64.b64encode(b).decode(), "mimeType": "image/jpeg"}


def yanit(metin, *resimler):
    return [{"type": "text", "text": metin}, *map(resim, resimler)]


def sekizlik(im):
    return im if im.dtype == np.uint8 else (im >> 8).astype(np.uint8)


def kes(im, bolge):
    """0..1 oranlı [x0, y0, x1, y1] bölgesi."""
    if not bolge:
        return im
    x0, y0, x1, y1 = piksel(bolge, im)
    return im[y0:y1, x0:x1]


def piksel(b, im):
    h, w = im.shape[:2]
    x0, y0, x1, y1 = math.floor(b[0] * w), math.floor(b[1] * h), math.ceil(b[2] * w), math.ceil(b[3] * h)
    if x1 <= x0 or y1 <= y0:
        raise Hata("Bölge [sol, üst, sağ, alt] olmalı; sağ soldan, alt üstten büyük.")
    return x0, y0, x1, y1


def izgarali(im, bolge):
    """Her yüzde 10'da çizgi ve oranı: yapay zekâ konumları buradan okur."""
    o = max(1, ONIZLEME * 0.75 / max(im.shape))  # küçük bölgede çizgiler ve yazılar resmi örtmesin
    im = cv2.resize(im, None, fx=o, fy=o, interpolation=cv2.INTER_CUBIC)
    h, w = im.shape[:2]
    x0, y0, x1, y1 = bolge or (0, 0, 1, 1)
    for i in range(1, 10):
        x, y = w * i // 10, h * i // 10
        for renk, kalin in ((0, 0, 0), 3), ((255, 255, 255), 1):
            cv2.line(im, (x, 0), (x, h), renk, kalin)
            cv2.line(im, (0, y), (w, y), renk, kalin)
        for yazi, yer in (f"{x0 + (x1 - x0) * i / 10:.2f}", (x + 3, 14)), (f"{y0 + (y1 - y0) * i / 10:.2f}", (3, y - 4)):
            for renk, kalin in ((0, 0, 0), 4), ((255, 255, 0), 1):
                cv2.putText(im, yazi, yer, cv2.FONT_HERSHEY_SIMPLEX, 0.45, renk, kalin, cv2.LINE_AA)
    return im


def olcum(rgb):
    p = 100 / (rgb.shape[0] * rgb.shape[1])
    return (f"Ortalama parlaklık {rgb.mean() / 2.55:.0f}/100, patlamış parlak alan %{(rgb >= 254).all(-1).sum() * p:.1f}, "
            f"tam siyah alan %{(rgb <= 1).all(-1).sum() * p:.1f}.")


def rgb_kaydet(hedef, rgb, exif=b""):
    dosya.disa_aktar(None, hedef, rgb, islem.varsayilan(), exif=exif)


# ---------- fotoğraf araçları ----------

def klasor_listele(klasor=None):
    satir = []
    for k in [izinli(klasor)] if klasor else KOKLER:
        if not k.is_dir():
            raise Hata(f"Klasör yok: {k}")
        satir.append(f"{k}:")
        dosyalar = sorted(k.iterdir(), key=lambda f: f.name.lower())
        ic = [f"  {f.name}\\" for f in dosyalar if f.is_dir()]
        ic += [f"  {f.name}" for f in dosyalar if f.suffix.lower() in dosya.UZANTILAR | {".tsf"} and f.is_file()]
        satir += ic[:300] or ["  (fotoğraf ya da belge yok)"]
        if len(ic) > 300:
            satir.append(f"  ... {len(ic) - 300} öğe daha")
    return yanit("\n".join(satir))


def foto_bak(yol, bolge=None, izgara=False):
    y = okunacak(yol, dosya.UZANTILAR)
    im = dosya.ac(y)[0]
    h, w = im.shape[:2]
    k = islem.kucult(sekizlik(kes(im, bolge)), ONIZLEME)
    return yanit(f"{y.name}: {w} x {h} piksel. {olcum(k)}", izgarali(k, bolge) if izgara else k)


def _kirp(p, k, im):
    """Fotoğrafın o an görünen karesine göre döndürür, aynalar, kırpar: yapay zekâ konumu gördüğü resimden okur."""
    if k.get("sifirla"):
        p["kirp"] = islem.varsayilan()["kirp"]
    for _ in range(k.get("don", 0)):
        islem.dondur(p, 1)
    for eksen in ("yatay", "dikey"):
        if k.get(eksen):
            islem.cevir(p, eksen)
    p["kirp"]["aci"] = k.get("aci", p["kirp"]["aci"])
    if "kutu" in k:
        piksel(k["kutu"], im)
        x0, y0, x1, y1 = p["kirp"]["kutu"]
        a, b, c, d = k["kutu"]
        p["kirp"]["kutu"] = [x0 + a * (x1 - x0), y0 + b * (y1 - y0), x0 + c * (x1 - x0), y0 + d * (y1 - y0)]


def _ayarla(im, ayar, otomatik, kirp, maskeler, eski=None):
    """eski: üstüne eklenecek ayar; yoksa sıfırdan başlar."""
    p = copy.deepcopy(eski or islem.varsayilan())
    _kirp(p, kirp or {}, im)
    if otomatik:
        p.update(islem.otomatik_isik(islem.kucult(im, 800), p["kirp"]))
    p.update(ayar or {})
    bulunan = {}
    for m in maskeler or []:
        yer = "gokyuzu" if m["yer"] == "gokyuzu" else "konu"
        if yer not in bulunan:
            k = islem.lekesiz(islem.objektif(islem.kucult(im, islem.TUVAL), p), p["lekeler"])
            bulunan[yer] = islem.gokyuzu_bul(k) if yer == "gokyuzu" else arkaplan.konu_maskesi(sekizlik(k))
        if bulunan[yer] is None:
            raise Hata(f"Bu fotoğrafta {'gökyüzü' if yer == 'gokyuzu' else 'belirgin bir konu'} bulunamadı.")
        y = islem.resim_maskesi(m["yer"], bulunan[yer])
        y["ayar"].update(m["ayar"])
        p["maskeler"] = [x for x in p["maskeler"] if x.get("ad") != m["yer"]] + [{**y, "ters": m["yer"] == "arka_plan"}]
    return islem.temizle(p)


def foto_duzenle(yol, ayar=None, otomatik=False, kirp=None, maskeler=None, karsilastir=False, hedef=None, uzun_kenar=0, kalite=92):
    y = okunacak(yol, dosya.UZANTILAR)
    h_yol = yazilacak(hedef, ".jpg", ".jpeg", ".png", ".tif", ".tiff") if hedef else None
    im, exif = dosya.ac(y)
    p = _ayarla(im, ayar, otomatik, kirp, maskeler)
    kucuk = islem.kucult(im, ONIZLEME)
    sonra = islem.isle(kucuk, p, tur=np.uint8)
    metin = "Uygulanan ayar: " + json.dumps({k: round(p[k], 3) for k, *_ in islem.KAYDIRICILAR if p[k]}) + ". " + olcum(sonra)
    if h_yol:
        dosya.disa_aktar(y, h_yol, im, p, kalite, uzun_kenar, exif)
        metin += f"\nKaydedildi: {h_yol}"
    else:
        metin += "\nBu yalnız önizleme, dosya yazılmadı. Kaydetmek için aynı ayarlarla hedef ver."
    if karsilastir:
        return yanit(metin + "\nİlk resim önceki, ikinci resim sonraki hâli.", sekizlik(kucuk), sonra)
    return yanit(metin, sonra)


def arka_plan_sil(yol, hedef):
    y, h_yol = okunacak(yol, dosya.UZANTILAR), yazilacak(hedef, ".png")
    im = sekizlik(dosya.ac(y)[0])
    m = arkaplan.konu_maskesi(im)
    if m is None:
        raise Hata("Bu fotoğrafta öne çıkan bir konu bulunamadı.")
    dosya.bayt_yaz(h_yol, cv2.imencode(".png", cv2.cvtColor(np.dstack([im, m]), cv2.COLOR_RGBA2BGRA))[1].tobytes())
    k, a = islem.kucult(im, ONIZLEME), islem.kucult(m, ONIZLEME)[..., None] / 255
    kareler = np.where((np.indices(k.shape[:2]) // 16).sum(0) % 2, 235, 200)[..., None]
    return yanit(f"Kaydedildi: {h_yol}. Damalı yerler saydam.", (k * a + kareler * (1 - a)).astype(np.uint8))


def nesne_sil(yol, kutular, hedef):
    y, h_yol = okunacak(yol, dosya.UZANTILAR), yazilacak(hedef, ".jpg", ".jpeg", ".png")
    im, exif = dosya.ac(y)
    im = np.ascontiguousarray(sekizlik(im)).copy()
    m = np.zeros(im.shape[:2], np.uint8)
    for b in kutular:
        x0, y0, x1, y1 = piksel(b, im)
        m[y0:y1, x0:x1] = 255
    if m.mean() > 0.6 * 255:
        raise Hata("Silinecek alan fotoğrafın çoğunu kaplıyor. Kutuyu daralt.")
    zeka.nesne_sil(im, m)
    rgb_kaydet(h_yol, im, exif)
    return yanit(f"Kaydedildi: {h_yol}", islem.kucult(im, ONIZLEME))


def foto_buyut(yol, hedef, kat=2, ilerle=lambda oran: None):
    y, h_yol = okunacak(yol, dosya.UZANTILAR), yazilacak(hedef, ".jpg", ".jpeg", ".png")
    im, exif = dosya.ac(y)
    if im.shape[0] * im.shape[1] > 6e6:  # megapikseli 8 sn sürüyor; çoğu istemci bir dakikadan sonra beklemeyi bırakır
        raise Hata("Bu fotoğraf zaten büyük (sınır 6 megapiksel). Daha büyüğü Tayf'ın kendi penceresinde büyütülür.")
    b = zeka.buyut(sekizlik(im), kat, ilerle)
    rgb_kaydet(h_yol, b, exif)
    return yanit(f"Kaydedildi: {h_yol}, {b.shape[1]} x {b.shape[0]} piksel", islem.kucult(b, ONIZLEME))


# ---------- belge araçları ----------

def renk_oku(r):
    if not QColor(r).isValid():
        raise Hata(f"Renk geçersiz: {r}. Örnek: #1a2b3c")
    return QColor(r).name()


def cerceve(k):
    w, h = k.boyut()
    return k.matris().mapRect(QRectF(0, 0, w, h))


def sayfa_resmi(b, no, uzun, saydam=False):
    w, h = b["bilgi"]["w"], b["bilgi"]["h"]
    o = min(1, uzun / max(w, h)) if uzun else 1
    im = bos(max(1, round(w * o)), max(1, round(h * o)))
    if not saydam:
        im.fill(Qt.white)
    katmanlari_ciz(im, belgeler.sayfa_katmanlari(b["ana"], b["sayfalar"][no - 1], no), QTransform.fromScale(o, o), None, lambda k: o)
    return im


def sayfa_al(b, no):
    if no > len(b["sayfalar"]):
        raise Hata(f"Belgede {len(b['sayfalar'])} sayfa var.")
    return b["sayfalar"][no - 1]


def belge_yaniti(yol, b, no, bolge=None):
    L = sayfa_al(b, no)
    satir = [f"{yol}", f"Sayfa {no}/{len(b['sayfalar'])}, {b['bilgi']['w']} x {b['bilgi']['h']} piksel, {b['bilgi']['dpi']} dpi. Öğeler alttan üste:"]
    for i, k in enumerate(L):
        r = cerceve(k)
        d = {"oge": i, "tur": "foto" if k.im else "yazi" if k.yazi else "sekil" if k.vektor else "ayar", "ad": k.ad,
             "x": round(r.x()), "y": round(r.y()), "en": round(r.width()), "yuk": round(r.height())}
        if k.yazi:
            d.update({a: k.yazi[a] for a in ("metin", "boy", "renk")})
            if k.tasti():
                d["UYARI"] = "yazı kutusuna sığmıyor"
        elif k.vektor:
            d.update(renk=k.vektor["dolgu"] or k.vektor["cizgi"], cerceve_olur=cerceve_olur(k))
        if k.kirp:
            d["icinde"] = next(j for j in range(i, -1, -1) if not L[j].kirp)
        satir.append(json.dumps(d, ensure_ascii=False))
    if b["ana"]:
        satir.append(f"Ayrıca ana sayfadan gelen {len(b['ana'])} öğe var; onlar Tayf'ta düzenlenir.")
    # shortcut: yakınlaşınca bütün sayfa tam boyda çizilir, çok büyük sayfada yavaşsa yalnız bölge çizilmeli
    im = sayfa_resmi(b, no, 0 if bolge else ONIZLEME)
    rgb = cv2.cvtColor(dizi(im)[:, :im.width()], cv2.COLOR_BGRA2RGB)
    return yanit("\n".join(satir), islem.kucult(kes(rgb, bolge), ONIZLEME))


def belge_kaydet(yol, b):
    """Bu oturumda yazılmış ve o günden beri değişmemiş belgenin üstüne, yoksa yeni ada yazar."""
    if not yol.exists() or BENIM.get(yol) != yol.stat().st_mtime_ns:
        yol = dosya.bos_ad(yol)
    belgeler.belge_yaz(yol, b)
    BENIM[yol] = yol.stat().st_mtime_ns
    return yol


SABLONLAR = {ad: (bolum, uret) for bolum, d in sablon.HAZIR.items() for ad, uret in d.items()}


def belge_olustur(hedef, sablon=None, en=210, yuk=297, birim="mm"):
    yol = yazilacak(hedef, ".tsf")
    if sablon:
        bolum, uret = SABLONLAR[sablon]
        b = uret()
        if bolum != 3:  # Stüdyo ve Çizim şablonu: tek sayfalık belge olur
            w, h, L = b
            b = {"bilgi": {**belgeler.BILGI, "w": w, "h": h, "dpi": 96, "kenar": 0.0, "tasma": 0.0}, "ana": [],
                 "sayfalar": [proje_oku(io.BytesIO(proje_bayt(w, h, L)), belgeler.Metin)[2]]}
    else:
        dpi = 300 if birim == "mm" else 96
        w, h = (round(v / 25.4 * 300) if birim == "mm" else round(v) for v in (en, yuk))
        if not (1 <= w <= 15000 and 1 <= h <= 15000):
            raise Hata("Sayfa boyu geçersiz.")
        b = {"bilgi": {**belgeler.BILGI, "w": w, "h": h, "dpi": dpi}, "ana": [], "sayfalar": [[]]}
    return belge_yaniti(belge_kaydet(yol, b), b, 1)


def belge_gor(yol, sayfa=1, bolge=None):
    y = okunacak(yol, {".tsf"})
    return belge_yaniti(y, belgeler.belge_oku(y), sayfa, bolge)


def _tasi(k, x, y):
    r = cerceve(k)
    k.x += x - r.x() if x is not None else 0
    k.y += y - r.y() if y is not None else 0


def _yazi_ekle(b, L, metin, x, y, en, yuk, boy, renk="#222222", kalin=False, italik=False, hiza="sol", font="Segoe UI", harf=0):
    L.append(sablon._kutulu(metin, x, y, en, yuk, boy, renk_oku(renk), kalin, hiza, font=font, italik=italik, harf=harf))


def _sekil_ekle(b, L, x, y, en, yuk, renk, tur="dikdortgen", gecis=None, aci=90):
    f = renk_oku
    L.append(sablon._kutu({"dikdortgen": "Dikdörtgen", "elips": "Elips"}[tur], x, y, x + en, y + yuk, f(renk), tur, gecis=gecis and f(gecis), aci=aci))


def _ikon_ekle(b, L, ad, x, y, boy, renk="#222222"):
    L.append(sablon._ikon(ad, x + boy / 2, y + boy / 2, boy, renk_oku(renk)))


def _foto(yol):
    y = okunacak(yol, dosya.UZANTILAR)
    return Katman(y.stem, 0, 0, resim_oku(y))


def _foto_ekle(b, L, yol, x, y, en):
    k = _foto(yol)
    k.olcek = min(max(en / k.im.width(), 0.01), 100)
    _tasi(k, x, y)
    L.append(k)


def _sekle_foto(b, L, oge, yol):
    if not cerceve_olur(oge):
        raise Hata("Fotoğraf yalnız kapalı bir şeklin içine konur (listede cerceve_olur: true).")
    cerceveye_koy(L, oge, _foto(yol))


def _degistir(b, L, oge, x=None, y=None, en=None, yuk=None, aci=None, opaklik=None, renk=None, **yazi):
    if yazi and not oge.yazi:
        raise Hata(f"{', '.join(yazi)} yalnız yazıda değişir.")
    r, icindekiler = cerceve(oge), L[L.index(oge) + 1:grup_sonu(L, L.index(oge))] if not oge.kirp else []
    if renk:
        if oge.im:
            raise Hata("Fotoğrafın rengi buradan değişmez; foto_duzenle kullan.")
        (oge.yazi or oge.vektor)["renk" if oge.yazi else "dolgu" if oge.vektor["dolgu"] else "cizgi"] = renk_oku(renk)
    if oge.yazi:
        oge.yazi.update(yazi)
        if oge.kutulu():
            oge.yazi.update({a: v for a, v in (("en", en), ("yuk", yuk)) if v})
        elif en or yuk:
            raise Hata("Bu yazının kutusu yok; boyunu boy ile değiştir.")
    elif en or yuk:
        o = min(v / e for v, e in ((en, r.width()), (yuk, r.height())) if v)
        for k in (oge, *icindekiler):
            k.olcek = min(max(k.olcek * o, 0.01), 100)
    if aci is not None:
        oge.aci = aci % 360
    if opaklik is not None:
        oge.opaklik = opaklik / 100
    oge.degisti()
    eski = oge.x, oge.y
    if x is not None or y is not None or en or yuk:
        _tasi(oge, r.x() if x is None else x, r.y() if y is None else y)
    for k in icindekiler:  # çerçevedeki fotoğraf çerçeveyle gider
        k.x, k.y = k.x + oge.x - eski[0], k.y + oge.y - eski[1]


def _sil(b, L, oge):
    i = L.index(oge)
    del L[i:i + 1 if oge.kirp else grup_sonu(L, i)]


def _sirala(b, L, oge, yer):
    if oge.kirp:
        raise Hata("Çerçevedeki fotoğraf çerçevesiyle birlikte sıralanır.")
    i = L.index(oge)
    parca = L[i:grup_sonu(L, i)]
    del L[i:i + len(parca)]
    L[0 if yer == "arka" else len(L):0 if yer == "arka" else len(L)] = parca


def belge_degistir(yol, islemler, sayfa=1):
    y = okunacak(yol, {".tsf"})
    b = belgeler.belge_oku(y)
    islemleri_uygula(b, sayfa_al(b, sayfa), islemler)
    return belge_yaniti(belge_kaydet(y, b), b, sayfa)


def islemleri_uygula(b, L, islemler, kilide_uy=False):
    """L yerinde değişir. kilide_uy: kullanıcının kilitlediği öğe yerinden oynamaz, silinmez."""
    baslangic = list(L)  # öğe numaraları çağrının başındaki listeye göredir, silme ve ekleme kaydırmaz
    for n, i in enumerate(islemler, 1):
        a = {k: v for k, v in i.items() if k != "is"}
        try:
            if "oge" in a:
                if a["oge"] >= len(baslangic) or not any(k is baslangic[a["oge"]] for k in L):
                    raise Hata(f"{a['oge']} numaralı öğe yok ya da silindi.")
                a["oge"] = baslangic[a["oge"]]
                if kilide_uy and a["oge"].kilit and (i["is"] != "degistir" or a.keys() & {"x", "y", "en", "yuk", "aci"}):
                    raise Hata("Bu öğe kilitli; kullanıcı Tayf'ta kilidini açmalı.")
            ISLEMLER[i["is"]][0](b, L, **a)
        except Hata as e:
            raise Hata(f"{n}. işlem ({i['is']}): {e} Hiçbir değişiklik kaydedilmedi.") from e


def belge_sayfa(yol, islem, sayfa=1):
    y = okunacak(yol, {".tsf"})
    b = belgeler.belge_oku(y)
    L, S = sayfa_al(b, sayfa), b["sayfalar"]
    if islem == "sil":
        if len(S) == 1:
            raise Hata("Belgenin tek sayfası silinemez.")
        del S[sayfa - 1]
        sayfa = min(sayfa, len(S))
    else:
        if len(S) >= belgeler.EN_COK:
            raise Hata("Belge en çok sayfa sayısına ulaştı.")
        S.insert(sayfa, [k.kopya() for k in L] if islem == "cogalt" else [])
        sayfa += 1
    return belge_yaniti(belge_kaydet(y, b), b, sayfa)


def belge_aktar(yol, hedef, sayfa=1, saydam=False):
    y, h_yol = okunacak(yol, {".tsf"}), yazilacak(hedef, ".pdf", ".png", ".jpg", ".jpeg")
    b = belgeler.belge_oku(y)
    sayfa_al(b, sayfa)
    if h_yol.suffix.lower() == ".pdf":
        belgeler.pdf_yaz(h_yol, b)
        return yanit(f"Kaydedildi: {h_yol}, {len(b['sayfalar'])} sayfa")
    png, t = h_yol.suffix.lower() == ".png", QBuffer()
    t.open(QBuffer.WriteOnly)
    if not sayfa_resmi(b, sayfa, 0, png and saydam).save(t, "PNG" if png else "JPG", -1 if png else 92):
        raise Hata("Resim oluşturulamadı.")
    dosya.bayt_yaz(h_yol, bytes(t.data()))
    return yanit(f"Kaydedildi: {h_yol}, {b['bilgi']['w']} x {b['bilgi']['h']} piksel")


# ---------- açık pencere ----------

def kanal(veri):
    """Açık Tayf'ın dinlediği yerel kanalın adı; veri klasörüne bağlı."""
    return "tayf-" + hashlib.sha256(str(veri).lower().encode()).hexdigest()[:16]


def pencereye(ad):
    """İsteği açık Tayf penceresine iletip yanıtını döndüren araç (canli.py)."""
    def f(**girdi):
        s = QLocalSocket()
        s.connectToServer(kanal(Path.home() / ".foto_duzenleyici"))
        if not s.waitForConnected(2000):
            raise Hata("Tayf açık değil ya da izin verilmemiş. Kullanıcıdan Tayf'ı açıp Araçlar menüsünden "
                       "'Yapay zekâ bu pencerede çalışabilsin'i işaretlemesini iste.")
        s.write(json.dumps({"ad": ad, "girdi": girdi, "kokler": [str(k) for k in KOKLER]}).encode() + b"\n")
        while not s.canReadLine():
            if not s.waitForReadyRead(60000):
                raise Hata("Tayf penceresi yanıt vermedi. İş yapılmış olabilir; pencere_bak ile kontrol et.")
        r = json.loads(bytes(s.readLine()))
        if r["isError"]:
            raise Hata(r["content"][0]["text"])
        return r["content"]
    return f


# ---------- araç tanımları ----------

def nesne(gerekli=(), **alanlar):
    return {"type": "object", "properties": alanlar, "required": list(gerekli), "additionalProperties": False}


def metin(aciklama="", **ek):
    return {"type": "string", **({"description": aciklama} if aciklama else {}), **ek}


def sayi(az, cok, aciklama="", tur="number"):
    return {"type": tur, "minimum": az, "maximum": cok, **({"description": aciklama} if aciklama else {})}


def dogru(aciklama):
    return {"type": "boolean", "description": aciklama}


def ayarlar(tanimlar):
    return nesne(**{k: sayi(az, cok, ad) for k, ad, az, cok, _ in tanimlar})


FOTO = metin("Fotoğrafın yolu; izinli ilk klasöre göre de verilebilir")
BELGE = metin("Tayf Sayfa belgesinin (.tsf) yolu")
HEDEF = metin("Kaydedilecek yeni dosyanın yolu, uzantısıyla")
KUTU4 = {"type": "array", "items": sayi(0, 1), "minItems": 4, "maxItems": 4, "description": "[sol, üst, sağ, alt], 0 ile 1 arası oran"}
SAYFA = sayi(1, belgeler.EN_COK, "Sayfa numarası", "integer")
RENK, YER = metin("#rrggbb"), sayi(-30000, 30000, "piksel, sol üst köşe")
UZUN = sayi(1, 30000, "piksel")
OGE = sayi(0, 100000, "Listedeki öğe numarası", "integer")
AYAR = [k for k in islem.KAYDIRICILAR if k not in islem.LUT]
RENK_ADLARI = ", ".join(f"{i} {ad}" for i, (ad, _) in enumerate(islem.RENKLER))

YAZI_ALAN = dict(metin=metin(), boy=sayi(1, 5000, "Harf boyu, piksel", "integer"), renk=RENK, kalin=dogru("Kalın"), italik=dogru("İtalik"),
                 hiza=metin(enum=list(HIZALAR)), font=metin("Yazı tipi adı"), harf=sayi(-20, 200, "Harf aralığı, harf boyunun yüzdesi", "integer"))
ISLEMLER = {
    "yazi_ekle": (_yazi_ekle, nesne(("metin", "x", "y", "en", "yuk", "boy"), x=YER, y=YER, en=UZUN, yuk=UZUN, **YAZI_ALAN)),
    "sekil_ekle": (_sekil_ekle, nesne(("x", "y", "en", "yuk", "renk"), tur=metin(enum=["dikdortgen", "elips"]), x=YER, y=YER, en=UZUN, yuk=UZUN, renk=RENK,
                                      gecis=metin("Renk geçişinin ikinci rengi, #rrggbb"), aci=sayi(0, 360, "Geçişin açısı"))),
    "ikon_ekle": (_ikon_ekle, nesne(("ad", "x", "y", "boy"), ad=metin(enum=list(ikon.IKONLAR)), x=YER, y=YER, boy=UZUN, renk=RENK)),
    "foto_ekle": (_foto_ekle, nesne(("yol", "x", "y", "en"), yol=FOTO, x=YER, y=YER, en=UZUN)),
    "sekle_foto": (_sekle_foto, nesne(("oge", "yol"), oge=OGE, yol=FOTO)),
    "degistir": (_degistir, nesne(("oge",), oge=OGE, x=YER, y=YER, en=UZUN, yuk=UZUN, aci=sayi(-360, 360), opaklik=sayi(0, 100), **YAZI_ALAN)),
    "sil": (_sil, nesne(("oge",), oge=OGE)),
    "sirala": (_sirala, nesne(("oge", "yer"), oge=OGE, yer=metin(enum=["on", "arka"]))),
}
for ad, (_, s) in ISLEMLER.items():
    s["properties"] = {"is": {"type": "string", "const": ad}, **s["properties"]}
    s["required"] = ["is", *s["required"]]

OTOMATIK = dogru("Işığı kendisi ayarlasın; ayar içindekiler bunun yerine geçer")
AYARLAR = {**ayarlar(AYAR), "description": f"0 değişiklik yok demek. hsl_t renk tonu, hsl_d doygunluk, hsl_p parlaklık; sondaki sayı renk: {RENK_ADLARI}"}
KIRP = nesne(sifirla=dogru("Önce var olan kırpmayı ve döndürmeyi kaldır"), kutu={**KUTU4, "description": "Görünen karenin (dönüş ve aynalamadan sonraki) kalacak kısmı: [sol, üst, sağ, alt], 0 ile 1 arası oran"},
             don=sayi(0, 3, "Saat yönünde 90 derecelik dönüş sayısı", "integer"), aci=sayi(-45, 45, "Ufuk düzeltme, derece"),
             yatay=dogru("Yatay aynala"), dikey=dogru("Dikey aynala"))
MASKELER = {"type": "array", "maxItems": 10, "description": "Yalnız bir bölgeye ayar",
            "items": nesne(("yer", "ayar"), yer=metin(enum=["konu", "arka_plan", "gokyuzu"]), ayar=ayarlar(islem.MASKE_AYAR))}
ISLEM_LISTESI = {"type": "array", "minItems": 1, "maxItems": 100, "items": {"type": "object", "anyOf": [s for _, s in ISLEMLER.values()]}}
SURUM = metin("Son yanıttaki surum")
BOLUM = metin(enum=["fotograf", "sayfa"])

# ad: (işlev, yalnız okur mu, açıklama, girdi)
ARACLAR = {
    "klasor_listele": (klasor_listele, True, "İzinli klasörlerdeki fotoğrafları, belgeleri (.tsf) ve alt klasörleri listeler.", nesne(klasor=metin("Boşsa izinli klasörler"))),
    "foto_bak": (foto_bak, True, "Fotoğrafı gösterir. bolge ile bir yerine yakınlaş, izgara ile konum oranlarını üstüne yazdır.",
                 nesne(("yol",), yol=FOTO, bolge=KUTU4, izgara=dogru("Oranlı ızgara çiz"))),
    "foto_duzenle": (foto_duzenle, False,
                     "Işık, renk, detay, kırpma ve bölgesel ayar uygular, sonucu gösterir. hedef verilmezse yalnız önizler. Ayarlar her çağrıda sıfırdan verilir, birikmez. "
                     "Fotoğrafta küçük değerlerle başla (pozlama ±1, ötekiler ±30).",
                     nesne(("yol",), yol=FOTO, ayar=AYARLAR, otomatik=OTOMATIK, kirp=KIRP, maskeler=MASKELER,
                           karsilastir=dogru("Önceki hâlini de göster"), hedef=metin("Kaydetmek için yeni dosya: .jpg, .png ya da .tif"),
                           uzun_kenar=sayi(0, 30000, "Kaydedilenin uzun kenarı, piksel; 0 tam boy", "integer"), kalite=sayi(40, 100, "JPEG kalitesi", "integer"))),
    "arka_plan_sil": (arka_plan_sil, False, "Konunun arkasını saydam yapıp PNG kaydeder.", nesne(("yol", "hedef"), yol=FOTO, hedef=HEDEF)),
    "nesne_sil": (nesne_sil, False, "Kutuların içindeki nesneleri silip çevreye uygun doldurur, yeni dosyaya kaydeder. Önce foto_bak'ı izgara ile kullanıp kutuyu belirle; gölgesini de kapsa.",
                  nesne(("yol", "kutular", "hedef"), yol=FOTO, kutular={"type": "array", "items": KUTU4, "minItems": 1, "maxItems": 20}, hedef=HEDEF)),
    "foto_buyut": (foto_buyut, False, "En çok 6 megapiksellik fotoğrafı ayrıntısını tamamlayarak büyütür; bir dakikaya kadar sürebilir.",
                   nesne(("yol", "hedef"), yol=FOTO, hedef=HEDEF, kat={"type": "integer", "enum": [2, 4]})),
    "belge_olustur": (belge_olustur, False, "Şablondan ya da verilen boyda boş sayfadan yeni belge yapar ve gösterir.",
                      nesne(("hedef",), hedef=metin("Yeni .tsf dosyası"), sablon=metin("Boşsa en, yuk ve birim kullanılır", enum=list(SABLONLAR)),
                            en=sayi(1, 15000), yuk=sayi(1, 15000), birim=metin(enum=["mm", "px"]))),
    "belge_gor": (belge_gor, True, "Belgenin sayfasını gösterir, öğelerini numara ve konumlarıyla listeler.", nesne(("yol",), yol=BELGE, sayfa=SAYFA, bolge=KUTU4)),
    "belge_degistir": (belge_degistir, False,
                       "Sayfadaki öğeleri ekler, değiştirir, siler; sonucu gösterir. Biri hatalıysa hiçbiri uygulanmaz. Öğe numaraları son listeye göredir. "
                       "Belgeyi bu oturumda sen oluşturmadıysan kopyası yazılır; yanıttaki yolla devam et.",
                       nesne(("yol", "islemler"), yol=BELGE, sayfa=SAYFA,
                             islemler=ISLEM_LISTESI)),
    "belge_sayfa": (belge_sayfa, False, "Verilen sayfadan sonra boş sayfa ekler, sayfayı çoğaltır ya da siler.",
                    nesne(("yol", "islem"), yol=BELGE, sayfa=SAYFA, islem=metin(enum=["bos_ekle", "cogalt", "sil"]))),
    "belge_aktar": (belge_aktar, False, "Belgeyi PDF (bütün sayfalar) ya da resim (tek sayfa: .png, .jpg) olarak kaydeder.",
                    nesne(("yol", "hedef"), yol=BELGE, hedef=HEDEF, sayfa=SAYFA, saydam=dogru("PNG'de kâğıt saydam kalsın"))),
    "pencere_bak": (pencereye("pencere_bak"), True, "Kullanıcının açık Tayf penceresindeki fotoğrafı ya da Sayfa belgesinin açık sayfasını, ayarları veya öğeleriyle gösterir.",
                    nesne(bolum={**BOLUM, "description": "Boşsa kullanıcının en son kullandığı"}, bolge=KUTU4, izgara=dogru("Fotoğrafa oranlı ızgara çiz"))),
    "pencere_duzenle": (pencereye("pencere_duzenle"), False,
                        "Açık penceredeki fotoğrafın ayarlarını değiştirir. Verilmeyen ayar kullanıcının bıraktığı gibi kalır, verilen yeni değer eskinin yerine geçer; aynı yere verdiğin yeni maske eskisini değiştirir. Dönüş, aynalama ve kırpma o an görünene uygulanır. "
                        "Kullanıcı Ctrl+Z ile geri alabilir.",
                        nesne(("surum",), surum=SURUM, ayar=AYARLAR, otomatik=OTOMATIK, kirp=KIRP, maskeler=MASKELER)),
    "pencere_degistir": (pencereye("pencere_degistir"), False,
                         "Sayfa bölümünde açık sayfanın öğelerini ekler, değiştirir, siler. Biri hatalıysa hiçbiri uygulanmaz. Belgeyi kaydetmek kullanıcıya kalır.",
                         nesne(("surum", "islemler"), surum=SURUM, islemler=ISLEM_LISTESI)),
    "pencere_geri_al": (pencereye("pencere_geri_al"), False, "Açık pencerede son adım senin değişikliğinse geri alır.", nesne(("bolum",), bolum=BOLUM)),
}

TURLER = {"string": str, "boolean": bool, "integer": int, "number": (int, float), "array": list, "object": dict}


def denetle(v, s, yer="girdi"):
    """Girdiyi yayınlanan tanıma göre sınar: yapay zekâ yanlış adı sessizce geçmesin, düzeltebilsin."""
    if "anyOf" in s:
        sec = [a for a in s["anyOf"] if isinstance(v, dict) and a["properties"]["is"]["const"] == v.get("is")]
        if not sec:
            raise Hata(f"{yer}: is şunlardan biri olmalı: {', '.join(ISLEMLER)}")
        s = sec[0]
    if not isinstance(v, TURLER[s["type"]]) or isinstance(v, bool) and s["type"] != "boolean":
        raise Hata(f"{yer}: {s['type']} olmalı.")
    if "enum" in s and v not in s["enum"]:
        raise Hata(f"{yer}: şunlardan biri olmalı: {', '.join(map(str, s['enum']))}")
    if "minimum" in s and not s["minimum"] <= v <= s["maximum"]:  # NaN da burada elenir
        raise Hata(f"{yer}: {s['minimum']} ile {s['maximum']} arasında olmalı.")
    if s["type"] == "array":
        if not s.get("minItems", 0) <= len(v) <= s["maxItems"]:
            raise Hata(f"{yer}: {s.get('minItems', 0)} ile {s['maxItems']} arası öğe olmalı.")
        for i, x in enumerate(v):
            denetle(x, s["items"], f"{yer}[{i}]")
    if s["type"] == "object":
        if fazla := v.keys() - s["properties"].keys():
            raise Hata(f"{yer}: bilinmeyen alan {', '.join(sorted(fazla))}. Olabilenler: {', '.join(s['properties'])}")
        if eksik := [a for a in s["required"] if a not in v]:
            raise Hata(f"{yer}: eksik alan {', '.join(eksik)}")
        for a, x in v.items():
            denetle(x, s["properties"][a], f"{yer}.{a}")


# ---------- protokol ----------

def cagir(p, gonder):
    ad, girdi = p.get("name"), p.get("arguments") or {}
    if ad not in ARACLAR:
        raise KeyError(ad)
    islev, _, _, tanim = ARACLAR[ad]

    def f():
        denetle(girdi, tanim)
        jeton, ek = (p.get("_meta") or {}).get("progressToken"), {}
        if ad == "foto_buyut" and jeton is not None:
            ek["ilerle"] = lambda o: gonder({"method": "notifications/progress", "params": {"progressToken": jeton, "progress": o, "total": 1}})
        return islev(**girdi, **ek)
    return guvenli(f)


def guvenli(f):
    """f'nin yanıtı ya da yapay zekânın okuyacağı hata."""
    try:
        return {"content": f(), "isError": False}
    except Hata as e:
        m = str(e)
    except MemoryError:
        m = "Bellek yetmedi. Daha küçük bir dosya ya da boy dene."
    except Exception as e:  # bozuk dosya, dolu disk: sunucu ayakta kalsın
        m = f"Yapılamadı: {e or type(e).__name__}"
    return {"content": yanit(m), "isError": True}


def yanitla(m, gonder):
    """Tek JSON-RPC isteğinin sonucu ya da hatası; bildirimse None."""
    if not isinstance(m, dict) or not isinstance(m.get("method"), str):
        return {"id": None, "error": {"code": -32600, "message": "Geçersiz istek"}} if not isinstance(m, dict) or "result" not in m and "error" not in m else None
    if "id" not in m:
        return None
    ne, p = m["method"], m.get("params")
    p = p if isinstance(p, dict) else {}
    if ne == "initialize":
        s = p.get("protocolVersion")
        r = {"protocolVersion": s if s in SURUMLER else SURUMLER[0], "capabilities": {"tools": {}},
             "serverInfo": {"name": "tayf", "version": "1.0"}, "instructions": ACIKLAMA}
    elif ne == "ping":
        r = {}
    elif ne == "tools/list":
        r = {"tools": [{"name": ad, "description": a, "inputSchema": s, "annotations": {"readOnlyHint": okur, "destructiveHint": False, "openWorldHint": False}}
                       for ad, (_, okur, a, s) in ARACLAR.items()]}
    elif ne == "tools/call" and p.get("name") in ARACLAR:
        r = cagir(p, gonder)
    else:
        return {"id": m["id"], "error": {"code": -32602 if ne == "tools/call" else -32601, "message": f"Bilinmiyor: {p.get('name') or ne}"}}
    return {"id": m["id"], "result": r}


def calistir(klasorler):
    KOKLER[:] = [Path(k).resolve() for k in klasorler if Path(k).is_dir()]
    if not klasorler or len(KOKLER) != len(klasorler):
        print("Kullanım: Tayf.exe --mcp <klasör> [<klasör>...]\nYapay zekâ yalnız bu klasörlerde çalışır; klasörler var olmalı.", file=sys.stderr or open(os.devnull, "w"))
        return 2
    giris, cikis = os.fdopen(os.dup(0), "rb"), os.fdopen(os.dup(1), "wb")
    os.dup2(os.open(os.devnull, os.O_WRONLY), 1)  # kitaplıkların yazdığı satırlar protokolü bozmasın
    uyg = QGuiApplication(sys.argv[:1])  # yazı çizmek için gerekli; pencere açılmaz

    def gonder(m):
        cikis.write(json.dumps({"jsonrpc": "2.0", **m}, ensure_ascii=False).encode("utf-8") + b"\n")
        cikis.flush()
    # shortcut: istekler sırayla işlenir ve süren iş iptal edilemez; uzun işler çoğalırsa ayrı iş parçacığı gerekir
    try:
        for satir in giris:
            if not satir.strip():
                continue
            try:
                y = yanitla(json.loads(satir), gonder)
            except (ValueError, RecursionError):
                y = {"id": None, "error": {"code": -32700, "message": "JSON okunamadı"}}
            if y:
                gonder(y)
    except OSError:
        pass  # karşı taraf kapandı
    del uyg
    return 0
