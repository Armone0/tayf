# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Yapay zekâ uygulamalarının Tayf'ı kullanması için MCP sunucusu: Tayf.exe --mcp <izinli klasör>...

Pencere açılmaz, ağ kullanılmaz: istekler standart girişten satır satır JSON olarak gelir, yanıtlar standart çıkışa yazılır.
Yalnız verilen klasörlerde çalışır; var olan hiçbir dosyanın üstüne yazmaz (kendi yazdığı .tsf belgesi dışında).
Araçlar sonucu resim olarak da döndürür: yapay zekâ yaptığını görüp düzeltebilir.
"""
import base64
import copy
import io
import json
import math
import os
import re
import sys
from pathlib import Path

import cv2
import numpy as np
from PyQt5.QtCore import QBuffer, QPointF, QRectF, Qt
from PyQt5.QtGui import QColor, QFontDatabase, QGuiApplication, QPainterPath, QTransform
from PyQt5.QtNetwork import QLocalSocket

import akis
import arkaplan
import bilgi
import dosya
import efekt
import hareket
import ikon
import islem
import liste
import makam
import otomasyon
import qr
import rehber
import sablon
import sahne
import sayfa as belgeler
import suzgec
import tahta
import tahtasekil
import tasarim
import tasarimsablon
import tema
import zeka
from duzen import cerceve_olur, cerceveye_koy
from efekt import stil as stil_oku
from moduller import kanal
from katman import (HIZALAR, TUM_KARISIM, Katman, bos, dizi, grup_sonu, katmanlari_ciz, maske_resmi, proje_bayt, proje_oku, qimage, resim_oku,
                    vektor_katmani, yoldan)

ONIZLEME = 1024  # yapay zekâya giden resmin uzun kenarı
SURUMLER = ("2025-06-18", "2025-03-26", "2024-11-05")
ACIKLAMA = """Tayf, bu bilgisayardaki fotoğraf düzenleme, katman, çizim ve sayfa tasarımı uygulamasıdır.
Önce klasor_listele ile dosyaları gör. Düzenlemeden önce foto_bak ile fotoğrafa bak; her araç sonucu resim olarak döndürür, bakıp gerekirse düzelt.
Fotoğraf konumları 0 ile 1 arasında orandır (sol üst köşe 0, 0). Belge konumları pikseldir.
pencere_ ile başlayan araçlar kullanıcının açık Tayf penceresinde, onun gözü önünde çalışır: önce pencere_bak, sonraki istekte hep son yanıttaki surum değerini ver.
Pencerenin bölümleri: fotograf (adı Ayzıt: ışık ve renk), studyo (adı Ülgen, katmanlar: fotoğraf üstüne yazı, şekil, efekt; afiş), cizim (adı Tulpar, vektör: logo, ikon), sayfa (adı Ulukayın: çok sayfalı belge), tasarim (adı Umay: hazır şablonlu gönderi, hikâye, kapak, sunum, davetiye; pencere_tasarim ile şablon, palet, öğe ve hareket verilir). Kullanıcıyla konuşurken bu adları kullan. Ekranda tek bölüm durur: öbürlerinde açık işe bakabilirsin ama yalnız ekrandakini değiştirebilirsin; kullanıcı bölümü ana menüden (Ctrl+Home) seçer.
Akana (bolum tahta) beyaz tahtadır: akış şeması, zihin haritası, not, plan. pencere_bak bolum=tahta ile bakılır, pencere_tahta ile değiştirilir.
Korkut müzik stüdyosudur; onun için pencere_muzik_bak ve pencere_muzik_degistir kullanılır, geri alma pencere_geri_al bolum=muzik iledir.
Her bölümün çalışma rehberi o bölüme ilk baktığında yanıta eklenir; işi ona göre yap. Rehber artık önünde değilse rehber aracıyla yeniden oku.
Fotoğraf düzenlemeden önce rehber aracının konu alanıyla o tür fotoğrafın bilgisini de oku (portre, manzara, yemek, eski_foto gibi).
Orijinal dosyalar değişmez; ad doluysa sonuç "ad (1)" olarak kaydedilir, gerçek yol yanıtta yazar."""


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
    x0, y0, x1, y1 = piksel(bolge, *im.shape[:2])
    return im[y0:y1, x0:x1]


def piksel(b, h, w):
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
        piksel(k["kutu"], *im.shape[:2])
        x0, y0, x1, y1 = p["kirp"]["kutu"]
        a, b, c, d = k["kutu"]
        p["kirp"]["kutu"] = [x0 + a * (x1 - x0), y0 + b * (y1 - y0), x0 + c * (x1 - x0), y0 + d * (y1 - y0)]


def gorunum(im, p, bolge=None):
    """Ayarlanmış fotoğrafın bölgesi. Yakından bakınca gerçek piksellerden hesaplanır: gren ve netlik görülür."""
    h, w = im.shape[:2]
    W, H = islem.donusum(w, h, p)[1]
    x0, y0, x1, y1 = piksel(bolge or (0, 0, 1, 1), H, W)
    o = ONIZLEME * 1.5 / max(x1 - x0, y1 - y0)  # payı küçültme götürür, kenarlar temiz çıkar
    im = islem.kucult(im, max(1, round(max(h, w) * min(1, o))))
    W, H = islem.donusum(im.shape[1], im.shape[0], p)[1]
    return islem.kucult(islem.isle(im, p, piksel(bolge or (0, 0, 1, 1), H, W), np.uint8), ONIZLEME)


BENDEN = "YZ "  # yapay zekânın maskeleri bu adla başlar: kullanıcınınkine dokunamaz


def maske_adi(m):
    return m.get("ad") or {"firca": "Fırça", "dogrusal": "Doğrusal", "dairesel": "Dairesel", "renk": "Renk", "parlaklik": "Parlaklık"}.get(m["tur"], "Resim")


def maske_alani(im, p, m):
    """Maskenin parçalarıyla birlikte görünen karedeki 0..1 yeri."""
    h, w = im.shape[:2]
    M, boyut = islem.donusum(w, h, p)
    grup = islem.maske_grubu(p["maskeler"], m)
    k = islem.isle(im, {**islem.varsayilan(), **{a: p[a] for a in ("kirp", "lekeler", *(o[0] for o in islem.OBJEKTIF))}}) if any(x["tur"] in islem.GORUNTULU for x in grup) else None
    return islem.grup_ciz(grup, M, boyut, (w, h), k)


def maske_listesi(im, p):
    """Her maskenin yeri ve ayarı: yapay zekâ neyin seçildiğini bilsin."""
    satir, im = [], islem.kucult(im, 400)
    for no, m in enumerate(p["maskeler"], 1):
        if m["birles"]:  # parça: asıl maskesinin yerine katıldı
            continue
        a = maske_alani(im, p, m)
        h, w = a.shape
        y, x = np.nonzero(a > 0.5)
        ad = maske_adi(m)
        satir.append("\nMaske " + json.dumps({
            "no": no, "ad": ad.removeprefix(BENDEN), "kimin": "senin" if ad.startswith(BENDEN) else "kullanıcının", "kapladigi_yuzde": round(float(a.mean()) * 100, 1),
            "kutu": [round(v, 2) for v in (x.min() / w, y.min() / h, (x.max() + 1) / w, (y.max() + 1) / h)] if len(x) else None,
            "ayar": {k: v for k, v in m["ayar"].items() if v},
            **({"ton_egrisi": True} if m["egri"] else {}), **({"gizli": True} if m["gizli"] else {}), **({"guc_yuzde": round(m["guc"] * 100)} if m["guc"] < 1 else {})}, ensure_ascii=False))
    return "".join(satir)


def _bolge_maskesi(m, im, p):
    """Görünen karede oranla verilen şekli, kaynak fotoğrafın konumlarına çevirir."""
    h, w = im.shape[:2]
    M, (W, H) = islem.donusum(w, h, p)
    T, L = np.linalg.inv(M), max(w, h)

    def n(x, y):
        x, y = islem.tasi(T, x * W - 0.5, y * H - 0.5)
        return [float((x + 0.5) / L), float((y + 0.5) / L)]
    if m["yer"] == "elips":
        piksel(m["kutu"], H, W)
        x0, y0, x1, y1 = m["kutu"]
        o = n((x0 + x1) / 2, (y0 + y1) / 2)
        a, b = (np.subtract(n(*q), o) for q in ((x1, (y0 + y1) / 2), ((x0 + x1) / 2, y1)))
        if abs(a[0]) < abs(a[1]):  # fotoğraf çeyrek döndürülmüş
            a, b = b, a
        return {**islem.yeni_maske("dairesel"), "m": o, "rx": float(np.hypot(*a)), "ry": float(np.hypot(*b)), "yumusak": m.get("yumusak", 0.6)}
    if m["yer"] == "gecis":
        return {**islem.yeni_maske("dogrusal"), "a": n(*m["bas"]), "b": n(*m["son"])}
    o = min(1, 1024 / L)
    s = np.zeros((max(1, round(h * o)), max(1, round(w * o))), np.uint8)
    cv2.fillPoly(s, [np.int32([[round(v * L * o * 16) for v in n(*q)] for q in m["noktalar"]])], 255, cv2.LINE_AA, 4)
    return islem.resim_maskesi("", cv2.GaussianBlur(s, (0, 0), 0.7 + 40 * m.get("yumusak", 0.05)))


KISI = {"kisi": "Bütün kişi", "yuz": "Yüz", "sac": "Saç", "ten": "Vücut teni", "kiyafet": "Kıyafet"}  # maske yeri: arkaplan.KISI_YERI adı
MANZARA = {"yesillik": "Yeşillik", "su": "Su", "dag": "Dağ ve kaya", "bina": "Bina", "yol": "Yol ve toprak"}  # arkaplan.MANZARA_YERI adı
GEREKEN = {"elips": ("kutu",), "gecis": ("bas", "son"), "cokgen": ("noktalar",)}


def _maskele(p, eski, im, maskeler, sil):
    adlar = [m.get("ad", m.get("yer")) for m in maskeler]
    if None in adlar or len(set(adlar)) < len(adlar):
        raise Hata("Her maskeye ayrı bir ad ver.")
    for ad in sil:
        if not any(x.get("ad") == BENDEN + ad for x in p["maskeler"]):
            raise Hata(f"Senin {ad} adlı bir masken yok. Kullanıcının maskesini yalnız kullanıcı siler.")
        p["maskeler"] = [x for g in islem.maske_gruplari(p["maskeler"]) if g[0].get("ad") != BENDEN + ad for x in g]
    bulunan = {}
    for m, ad in zip(maskeler, adlar):
        yer, onceki = m.get("yer"), next((x for x in p["maskeler"] if x.get("ad") == BENDEN + ad), None)
        if fazla := [a for a in ("kutu", "bas", "son", "noktalar") if a in m and a not in GEREKEN.get(yer, ())]:
            raise Hata(f"{yer or "yer verilmeyen"} maskede {' ve '.join(fazla)} kullanılmaz. Yerini kendin vermek için: elips (kutu), gecis (bas, son) ya da cokgen (noktalar).")
        if not yer:
            if not onceki:
                raise Hata(f"Senin {ad} adlı bir masken yok; yeni maske için yer de ver.")
            onceki["ayar"].update(m["ayar"])
            continue
        if eksik := [a for a in GEREKEN.get(yer, ()) if a not in m]:
            raise Hata(f"{yer} maskesi için {' ve '.join(eksik)} de gerekli.")
        if yer in GEREKEN:
            y = _bolge_maskesi(m, im, eski)
        else:
            ne = yer if yer in ("gokyuzu", *KISI, *MANZARA) else "konu"
            if ne not in bulunan:
                k = islem.lekesiz(islem.objektif(islem.kucult(im, islem.TUVAL), p), p["lekeler"])
                bulunan[ne] = islem.gokyuzu_bul(k) if ne == "gokyuzu" else arkaplan.kisi_maskesi(sekizlik(k), KISI[ne]) if ne in KISI else arkaplan.manzara_maskesi(sekizlik(k), MANZARA[ne]) if ne in MANZARA else arkaplan.konu_maskesi(sekizlik(k))
            if bulunan[ne] is None:
                raise Hata(f"Bu fotoğrafta {'gökyüzü' if ne == 'gokyuzu' else {**KISI, **MANZARA}[ne].lower() if ne in {**KISI, **MANZARA} else 'belirgin bir konu'} bulunamadı. Yerini kendin ver: elips, gecis ya da cokgen.")
            y = islem.resim_maskesi("", bulunan[ne])
        y["ayar"].update(m["ayar"])
        y.update(ad=BENDEN + ad, ters=(yer == "arka_plan") != m.get("ters", False))
        parcalar = islem.maske_grubu(p["maskeler"], onceki)[1:] if onceki else []  # kullanıcının eklediği parçalar kalır
        p["maskeler"] = [x for g in islem.maske_gruplari(p["maskeler"]) if g[0] is not onceki for x in g] + [y, *parcalar]


def _ayarla(im, ayar, otomatik, kirp, maskeler, eski=None, hazir=None, maske_sil=()):
    """eski: üstüne eklenecek ayar; yoksa sıfırdan başlar."""
    p = copy.deepcopy(eski or islem.varsayilan())
    if hazir:
        p = {**islem.varsayilan(), **islem.HAZIR[hazir], **{k: p[k] for k in islem.YEREL}}
    _kirp(p, kirp or {}, im)
    if otomatik:
        p.update(islem.otomatik_isik(islem.kucult(im, 800), p["kirp"]))
    p.update(ayar or {})
    _maskele(p, eski or islem.varsayilan(), im, maskeler or [], maske_sil)
    return islem.temizle(p)


def foto_duzenle(yol, ayar=None, otomatik=False, kirp=None, maskeler=None, karsilastir=False, hedef=None, uzun_kenar=0, kalite=92, hazir=None, bolge=None):
    y = okunacak(yol, dosya.UZANTILAR)
    h_yol = yazilacak(hedef, ".jpg", ".jpeg", ".png", ".tif", ".tiff") if hedef else None
    im, exif = dosya.ac(y)
    p = _ayarla(im, ayar, otomatik, kirp, maskeler, None, hazir)
    sonra = gorunum(im, p, bolge)
    metin = "Uygulanan ayar: " + json.dumps({k: round(p[k], 3) for k, *_ in islem.KAYDIRICILAR if p[k]}) + ". " + olcum(sonra) + maske_listesi(im, p)
    if h_yol:
        dosya.disa_aktar(y, h_yol, im, p, kalite, uzun_kenar, exif)
        metin += f"\nKaydedildi: {h_yol}"
    else:
        metin += "\nBu yalnız önizleme, dosya yazılmadı. Kaydetmek için aynı ayarlarla hedef ver."
    if karsilastir:
        return yanit(metin + "\nİlk resim önceki, ikinci resim sonraki hâli.", gorunum(im, {**islem.varsayilan(), "kirp": p["kirp"]}, bolge), sonra)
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
        x0, y0, x1, y1 = piksel(b, *im.shape[:2])
        m[y0:y1, x0:x1] = 255
    if m.mean() > 0.6 * 255:
        raise Hata("Silinecek alan fotoğrafın çoğunu kaplıyor. Kutuyu daralt.")
    zeka.nesne_sil(im, m)
    rgb_kaydet(h_yol, im, exif)
    return yanit(f"Kaydedildi: {h_yol}", islem.kucult(im, ONIZLEME))


def foto_buyut(yol, hedef, kat=2, temizle=False, ilerle=lambda oran: None):
    y, h_yol = okunacak(yol, dosya.UZANTILAR), yazilacak(hedef, ".jpg", ".jpeg", ".png")
    im, exif = dosya.ac(y)
    if im.shape[0] * im.shape[1] > (24e6 if kat == 1 else 6e6):  # megapikseli 8 sn sürüyor; çoğu istemci bir dakikadan sonra beklemeyi bırakır
        raise Hata("Bu fotoğraf zaten büyük (sınır 6, kat 1 için 24 megapiksel). Daha büyüğü Tayf'ın kendi penceresinde büyütülür.")
    b = zeka.buyut(sekizlik(im), kat, ilerle, temizle=temizle)
    rgb_kaydet(h_yol, b, exif)
    return yanit(f"Kaydedildi: {h_yol}, {b.shape[1]} x {b.shape[0]} piksel", islem.kucult(b, ONIZLEME))


# ---------- belge araçları ----------

def renk_oku(r):
    if not QColor(r).isValid():
        raise Hata(f"Renk geçersiz: {r}. Örnek: #1a2b3c")
    return QColor(r).name()


def font_oku(ad):
    for f in QFontDatabase().families():
        if f.lower() == ad.lower():
            return f
    raise Hata(f"Yazı tipi yok: {ad}. Tayf'la gelenler: {', '.join(tema.HAZIR_YAZI)}. Kullanıcı yazı penceresindeki Yazı tipi ekle düğmesiyle yenisini ekleyebilir.")


def cerceve(k):
    w, h = k.boyut()
    return k.matris().mapRect(QRectF(0, 0, w, h))


def sayfa_resmi(b, no, uzun, saydam=False):
    w, h = b["bilgi"]["w"], b["bilgi"]["h"]
    o = min(1, uzun / max(w, h)) if uzun else 1
    im = bos(max(1, round(w * o)), max(1, round(h * o)))
    if not saydam:
        im.fill(Qt.white)
    katmanlari_ciz(im, belgeler.sayfada(b, no - 1), QTransform.fromScale(o, o), None, lambda k: o)
    return im


def sayfa_al(b, no):
    if no > len(b["sayfalar"]):
        raise Hata(f"Belgede {len(b['sayfalar'])} sayfa var.")
    return b["sayfalar"][no - 1]


def kutulu(k):
    """Satırlarını kendisi atlayan yazı yalnız Sayfa'da olur."""
    return isinstance(k, belgeler.Metin) and k.kutulu()


def belge_listesi(yol, b, no):
    """b'de "bolum" varsa Katman Stüdyosu ya da Çizim'in tuvalidir, sayfası yoktur."""
    L, boy = sayfa_al(b, no), f"{b['bilgi']['w']} x {b['bilgi']['h']} piksel"
    satir = [f"{yol}", f"Tuval {boy}, saydam yerler beyaz görünür. Öğeler (katmanlar) alttan üste:" if "bolum" in b else
             f"Sayfa {no}/{len(b['sayfalar'])}, {boy}, {b['bilgi']['dpi']} dpi. Öğeler alttan üste:"]
    for i, k in enumerate(L):
        r = cerceve(k)
        d = {"oge": i, "tur": "foto" if k.im else "yazi" if k.yazi else "sekil" if k.vektor else "ayar", "ad": k.ad,
             "x": round(r.x()), "y": round(r.y()), "en": round(r.width()), "yuk": round(r.height())}
        if k.yazi:
            d.update({a: k.yazi[a] for a in ("metin", "boy", "renk")})
            if kutulu(k) and k.tasti():
                d["UYARI"] = "yazı kutusuna sığmıyor"
        elif k.vektor:
            d.update(renk=k.vektor["dolgu"] or k.vektor["cizgi"], cerceve_olur=cerceve_olur(k))
            if k.vektor.get("qr"):
                d["qr"] = k.vektor["qr"]
        elif k.ayar:
            d["ayar"] = {a: v for a, v in k.ayar.items() if a not in ("w", "h")}
        if k.stil:
            d["efekt"] = {tur: {a: v for a, v in e.items() if a != "ac"} for tur, e in k.stil.items() if e["ac"]}
        if k.suzgec:
            d["filtre"] = {tur: {a: v for a, v in e.items() if a != "ac"} for tur, e in k.suzgec.items()}
        d.update({a: v for a, v, ilk in (("aci", round(k.aci, 1), 0), ("opaklik", round(k.opaklik * 100), 100), ("karisim", k.karisim, "Normal"),
                                         ("gorunur", k.gorunur, True), ("maskeli", bool(k.maske), False), ("kilitli", k.kilit, False)) if v != ilk})
        if k.hareket:
            d["hareket"] = {a: v for a, v in k.hareket.items() if v is not None}
        if k.kirp:
            d["icinde"] = next(j for j in range(i, -1, -1) if not L[j].kirp)
        satir.append(json.dumps(d, ensure_ascii=False))
    if ana := belgeler.ana_sayfasi(b, no - 1):
        satir.append(f"Ayrıca ana sayfadan gelen {len(ana)} öğe var; onlar Tayf'ta düzenlenir.")
    return "\n".join(satir)


def belge_yaniti(yol, b, no, bolge=None):
    metin = belge_listesi(yol, b, no)
    # shortcut: yakınlaşınca bütün sayfa tam boyda çizilir, çok büyük sayfada yavaşsa yalnız bölge çizilmeli
    im = sayfa_resmi(b, no, 0 if bolge else ONIZLEME)
    rgb = cv2.cvtColor(dizi(im)[:, :im.width()], cv2.COLOR_BGRA2RGB)
    return yanit(metin, islem.kucult(kes(rgb, bolge), ONIZLEME))


def belge_kaydet(yol, b):
    """Bu oturumda yazılmış ve o günden beri değişmemiş belgenin üstüne, yoksa yeni ada yazar."""
    if not yol.exists() or BENIM.get(yol) != yol.stat().st_mtime_ns:
        yol = dosya.bos_ad(yol)
    b["sayfalar"] = akis.akit(b["sayfalar"])  # akan yazı değiştiyse kutulara yeniden bölünür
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
    k = sablon._kutulu(metin, x, y, en, yuk, boy, renk_oku(renk), kalin, hiza, font=font_oku(font), italik=italik, harf=harf)
    if "bolum" in b:  # kutulu yazı yalnız Sayfa'da var: satırlar burada bölünüp düz yazı yapılır
        k.duzen()
        parca = [(d.text(), d.lineAt(i)) for d in k._kucuk["duzen"][3] for i in range(d.lineCount())]
        k.yazi["metin"] = "\n".join(t[s.textStart():s.textStart() + s.textLength()].rstrip() for t, s in parca)
        k = Katman(k.ad, 0, 0, yazi={a: v for a, v in k.yazi.items() if a not in belgeler.KUTU})
        pay, w = boy * 0.2, k.boyut()[0]
        _tasi(k, {"orta": x + (en - w) / 2, "sag": x + en - w + pay}.get(hiza, x - pay), y)
    L.append(k)


def _sekil_ekle(b, L, x, y, en, yuk, renk, tur="dikdortgen", gecis=None, aci=90):
    f = renk_oku
    L.append(sablon._kutu({"dikdortgen": "Dikdörtgen", "elips": "Elips"}[tur], x, y, x + en, y + yuk, f(renk), tur, gecis=gecis and f(gecis), aci=aci))


YOL = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "Q": 4, "Z": 0}  # komut: sayı adedi


def yol_oku(d):
    """SVG yolunun büyük harfli (mutlak konumlu) komutları -> düzenlenebilir noktalar."""
    y = QPainterPath()
    if not re.fullmatch(r"\s*M[MLHVCQZ\d\s,.+-]*", d):
        raise Hata(f"Yol M ile başlamalı ve yalnız {' '.join(YOL)} komutlarını içermeli (büyük harf, mutlak konum).")
    for ad, s in re.findall(r"([A-Z])([^A-Z]*)", d):
        n = [float(x) for x in re.findall(r"[-+]?(?:\d+\.?\d*|\.\d+)", s)]
        adet = YOL[ad]
        if len(n) % adet if adet else n or not n and adet:
            raise Hata(f"{ad} komutunda {adet} sayı ya da katı olmalı.")
        if any(abs(x) > 30000 for x in n):
            raise Hata("Yolun noktaları -30000 ile 30000 arasında olmalı.")
        if ad == "Z":
            y.closeSubpath()
        for i in range(0, len(n), adet or 1):
            p, son = n[i:i + adet], y.currentPosition()
            if ad == "M" and not i:
                y.moveTo(*p)
            elif ad in "ML":
                y.lineTo(*p)
            elif ad == "H":
                y.lineTo(p[0], son.y())
            elif ad == "V":
                y.lineTo(son.x(), p[0])
            else:
                (y.cubicTo if ad == "C" else y.quadTo)(*p)
    if not (yollar := yoldan(y)):
        raise Hata("Yolda en az iki nokta olmalı.")
    return yollar


def _yol_ekle(b, L, d, dolgu=None, cizgi=None, kalinlik=6, gecis=None, aci=90):
    if not (dolgu or cizgi):
        raise Hata("dolgu ya da cizgi rengi ver.")
    if gecis and not dolgu:
        raise Hata("Renk geçişi için dolgu da ver.")
    k = vektor_katmani("Yol", yol_oku(d), dolgu and renk_oku(dolgu), cizgi and renk_oku(cizgi), kalinlik)
    if gecis:
        k.vektor["gecis"] = {"renk": renk_oku(gecis), "aci": aci, "daire": False}
    L.append(k)


def _yalniz_studyo(b, ne):
    if b.get("bolum") != "studyo":
        raise Hata(f"{ne} yalnız Ülgen'de var.")


def _ayar_yaz(k, deger):
    if fazla := deger.keys() - k.ayar.keys():
        raise Hata(f"{k.ayar['tur']} katmanında {', '.join(sorted(fazla))} yok.")
    k.ayar.update(efekt.ayar(k.ayar["tur"], k.ayar["w"], k.ayar["h"], {**k.ayar, **{a: renk_oku(v) if isinstance(v, str) else {**k.ayar["egri"], "rgb": v} if a == "egri" else v for a, v in deger.items()}}))


def _ayar_ekle(b, L, tur, ayar, oge=None):
    _yalniz_studyo(b, "Ayar katmanı")
    w, h = b["bilgi"]["w"], b["bilgi"]["h"]
    k = Katman(efekt.AYARLAR[tur][0], w / 2, h / 2)
    k.ayar = efekt.ayar(tur, w, h)
    _ayar_yaz(k, ayar)
    if oge and (oge.kirp or oge.ayar):
        raise Hata("Yalnız bir katmanı etkilemek için oge resim, yazı ya da şekil olmalı; kırpılı ya da ayar katmanı olmaz.")
    k.kirp = bool(oge)
    L.insert(grup_sonu(L, L.index(oge)) if oge else len(L), k)


def _arka_plan_gizle(b, L, oge):
    _yalniz_studyo(b, "Arka plan gizleme")
    if not oge.im:
        raise Hata("Arka plan yalnız fotoğraf katmanında gizlenir.")
    if oge.maske:
        raise Hata("Bu katmanın maskesi zaten var; kullanıcının maskesi bozulmasın diye değiştirilmez.")
    m = arkaplan.konu_maskesi(cv2.cvtColor(dizi(oge.im)[:, :oge.im.width()], cv2.COLOR_BGRA2RGB))
    if m is None:
        raise Hata("Bu katmanda belirgin bir konu bulunamadı.")
    oge.maske = maske_resmi(m)
    oge.degisti()


def _ikon_ekle(b, L, ad, x, y, boy, renk="#222222"):
    L.append(sablon._ikon(ad, x + boy / 2, y + boy / 2, boy, renk_oku(renk)))


def _qr_ekle(b, L, metin, x, y, boy, renk="#000000", zemin="#ffffff"):
    try:
        L += qr.katmanlar(metin, x, y, boy, renk_oku(renk), renk_oku(zemin), max((k.grup for k in L), default=0) + 1)
    except ValueError as h:
        raise Hata(str(h))


def _foto(yol):
    """Tayf'ta ayarlanmış fotoğraf düzenlenmiş hâliyle gelir."""
    y = okunacak(yol, dosya.UZANTILAR)
    ilk = islem.varsayilan()
    try:
        p = islem.temizle(json.loads(dosya.ayar_yolu(y).read_text(encoding="utf-8")))
    except (OSError, ValueError):
        p = ilk
    if any(p[a] != v for a, v in ilk.items() if a not in islem.KUNYE):
        return Katman(y.stem, 0, 0, qimage(islem.isle(dosya.ac(y)[0], p, tur=np.uint8)))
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


def _degistir(b, L, oge, x=None, y=None, en=None, yuk=None, aci=None, opaklik=None, renk=None, gorunur=None, karisim=None, efekt=None, filtre=None, ayar=None, **yazi):
    if "font" in yazi:
        yazi["font"] = font_oku(yazi["font"])
    if yazi and not oge.yazi:
        raise Hata(f"{', '.join(yazi)} yalnız yazıda değişir.")
    if "hiza" in yazi and not kutulu(oge):
        raise Hata("Bu yazının kutusu yok, hizası değişmez; yerini x ile değiştir.")
    if oge.ayar and any(v is not None for v in (x, y, en, yuk, aci, renk, karisim, efekt, filtre)):
        raise Hata("Ayar katmanında yalnız ayar, opaklik ve gorunur değişir.")
    if ayar is not None:
        if not oge.ayar:
            raise Hata("ayar yalnız ayar katmanında değişir; bu katmana ayar_ekle ile (oge vererek) ayar ekle.")
        _ayar_yaz(oge, ayar)
    if karisim or efekt or filtre:
        _yalniz_studyo(b, "Karışım, efekt ve filtre")
    if karisim:
        oge.karisim = karisim
    if efekt:
        s = stil_oku(oge.stil)
        for tur, d in efekt.items():
            s[tur].update({"ac": True, **d, **{a: renk_oku(d[a]) for a in ("renk", "renk2") if a in d}})
        oge.stil = s if any(e["ac"] for e in s.values()) else None
    if filtre:
        if not oge.im:
            raise Hata("Filtre yalnız resim katmanına eklenir.")
        s = suzgec.oku(oge.suzgec, max(oge.im.width(), oge.im.height()) / 1600)
        for tur, d in filtre.items():
            s[tur].update({"ac": True, **d})
        oge.suzgec = suzgec.acik(s)
    if gorunur is not None:
        oge.gorunur = gorunur
    eski, oran = (oge.x, oge.y), 1
    r, icindekiler = cerceve(oge), L[L.index(oge) + 1:grup_sonu(L, L.index(oge))] if not oge.kirp else []
    if renk:
        if oge.im:
            raise Hata("Fotoğrafın rengi buradan değişmez; foto_duzenle kullan.")
        (oge.yazi or oge.vektor)["renk" if oge.yazi else "dolgu" if oge.vektor["dolgu"] else "cizgi"] = renk_oku(renk)
    if oge.yazi:
        oge.yazi.update(yazi)
        if kutulu(oge):
            oge.yazi.update({a: v for a, v in (("en", en), ("yuk", yuk)) if v})
        elif en or yuk:
            raise Hata("Bu yazının kutusu yok; boyunu boy ile değiştir.")
    elif en and yuk and oge.vektor:  # şekil esner, çizgisinin kalınlığı aynı kalır
        if oge.aci % 360:
            raise Hata("Döndürülmüş şekil esnemez: önce aci 0 ver ya da yalnız en'i değiştir.")
        pay = 2 * oge.olcek * (1 + (oge.vektor["kalinlik"] / 2 if oge.vektor["cizgi"] else 0))
        o = [max(yeni - pay, 1) / max(eski - pay, 1) for yeni, eski in ((en, r.width()), (yuk, r.height()))]
        for n in (n for y_ in oge.vektor["yollar"] for n in y_["n"]):
            n[:] = [v * o[j % 2] for j, v in enumerate(n)]
        oge.oturt()
        for k in icindekiler:  # fotoğraf çerçeveyi doldurmayı sürdürür
            k.olcek = min(max(k.olcek * max(o), 0.01), 100)
        oran = max(o)
    elif en or yuk:
        o = min(v / e for v, e in ((en, r.width()), (yuk, r.height())) if v)
        for k in (oge, *icindekiler):
            k.olcek = min(max(k.olcek * o, 0.01), 100)
        oran = o
    if aci is not None:
        oge.aci = aci % 360
    if opaklik is not None:
        oge.opaklik = opaklik / 100
    oge.degisti()
    if x is not None or y is not None or en or yuk:
        _tasi(oge, r.x() if x is None else x, r.y() if y is None else y)
    for k in icindekiler:  # çerçevedeki fotoğraf çerçeveyle gider
        k.x, k.y = oge.x + (k.x - eski[0]) * oran, oge.y + (k.y - eski[1]) * oran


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
            yeni = i["is"] in EKLEYENLER
            opaklik, katman_adi = (a.pop("opaklik", 100), a.pop("katman_adi", None)) if yeni else (100, None)
            ISLEMLER[i["is"]][0](b, L, **a)
            if yeni:
                L[-1].opaklik, L[-1].ad = opaklik / 100, katman_adi or L[-1].ad
        except Hata as e:
            raise Hata(f"{n}. işlem ({i['is']}): {e} Hiçbir değişiklik kaydedilmedi.") from e


def belge_sayfa(yol, islem, sayfa=1):
    y = okunacak(yol, {".tsf"})
    b = belgeler.belge_oku(y)
    L, S = sayfa_al(b, sayfa), b["sayfalar"]
    h = b.get("hangi") or [0] * len(S)
    notlar = b.get("notlar") or [""] * len(S)
    if islem == "sil":
        if len(S) == 1:
            raise Hata("Belgenin tek sayfası silinemez.")
        del S[sayfa - 1], h[sayfa - 1], notlar[sayfa - 1]
        sayfa = min(sayfa, len(S))
    else:
        if len(S) >= belgeler.EN_COK:
            raise Hata("Belge en çok sayfa sayısına ulaştı.")
        h.insert(sayfa, h[sayfa - 1])
        notlar.insert(sayfa, notlar[sayfa - 1] if islem == "cogalt" else "")
        S.insert(sayfa, [k.kopya() for k in L] if islem == "cogalt" else [])
        sayfa += 1
    return belge_yaniti(belge_kaydet(y, b), b, sayfa)


def belge_listeden(yol, hedef, liste_yolu=None, satirlar=None):
    b = belgeler.belge_oku(okunacak(yol, {".tsf"}))
    if bool(liste_yolu) == bool(satirlar):
        raise Hata("liste_yolu ya da satirlar'dan birini ver.")
    try:
        if liste_yolu:
            sutunlar, S = liste.oku(okunacak(liste_yolu, {".csv", ".txt", ".tsv"}))
        else:
            sutunlar = list(dict.fromkeys(a for s in satirlar for a in s))
            sutunlar, S = liste.tablo(sutunlar, [[str(s.get(a, "")) for a in sutunlar] for s in satirlar])
        var, yok = liste.eslesme(b, sutunlar)
        if not var:
            raise Hata(f"Belgede listeden doldurulacak yer yok. Yazıya sütun adını ayraçla koy; sütunlar: {', '.join(f'{{{s}}}' for s in sutunlar)}")
        yeni = liste.uret(b, S)
    except ValueError as h:
        raise Hata(str(h))
    y = belge_kaydet(yazilacak(hedef, ".tsf"), yeni)
    tasan = [i for i, s in enumerate(yeni["sayfalar"], 1) if any(k.yazi and k.gorunur and k.tasti() for k in s)]
    r = belge_yaniti(y, yeni, 1)
    r[0]["text"] += f"\n{len(S)} satırdan {len(yeni['sayfalar'])} sayfa." + (f" Listede olmayan alanlar: {', '.join(yok)}." if yok else "") + (
        f" UYARI: yazı şu sayfalarda kutusuna sığmıyor: {', '.join(map(str, tasan[:30]))}" if tasan else "")
    return r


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

ACIK = "-acik"  # izin olmasa da açık duran, hiçbir istek okumayan kanalın eki


def pencereye(ad):
    """İsteği açık Tayf penceresine iletip yanıtını döndüren araç (canli.py)."""
    def f(**girdi):
        s = QLocalSocket()
        s.connectToServer(kanal(Path.home() / ".foto_duzenleyici"))
        if not s.waitForConnected(2000):
            s.connectToServer(kanal(Path.home() / ".foto_duzenleyici") + ACIK)
            if s.waitForConnected(500):
                raise Hata("Tayf açık ama izin verilmemiş. Kullanıcıdan Araçlar menüsünden 'Yapay zekâ bu pencerede çalışabilsin'i işaretlemesini iste.")
            raise Hata("Tayf açık değil. Kullanıcıdan Tayf'ı açıp Araçlar menüsünden 'Yapay zekâ bu pencerede çalışabilsin'i işaretlemesini iste.")
        s.write(json.dumps({"ad": ad, "girdi": girdi, "kokler": [str(k) for k in KOKLER]}).encode() + b"\n")
        while not s.canReadLine():
            if not s.waitForReadyRead(60000):
                raise Hata("Tayf penceresi yanıt vermedi. İş yapılmış olabilir; pencere_bak ile kontrol et.")
        r = json.loads(bytes(s.readLine()))
        if r["isError"]:
            raise Hata(r["content"][0]["text"])
        return r["content"]
    return f


# ---------- rehber ----------

VERILEN = set()  # bu bağlantıda rehberi verilen bölümler
PENCERE_ADI = {"fotograf": "Açık fotoğraf:", "studyo": "Açık Ülgen belgesi", "cizim": "Açık Tulpar belgesi", "sayfa": "Açık Ulukayın belgesi", "tasarim": "Açık Umay belgesi", "tahta": "Açık Akana tahtası"}


def arac_bolumu(ad):
    return "sayfa" if ad.startswith("belge_") else "fotograf" if ad.startswith("foto_") else None


def rehber_oku(bolum, konu=None):
    if konu:
        if bolum != "fotograf":
            raise Hata("konu yalnız fotograf bölümünde var.")
        return yanit(rehber.rehber(bolum, konu))
    VERILEN.add(bolum)
    return yanit(rehber.rehber(bolum))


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


FOTO = metin("Fotoğrafın yolu; izinli ilk klasöre göre de verilebilir. Belgeye ve tuvale, Tayf'ta ayarlandıysa düzenlenmiş hâliyle eklenir")
BELGE = metin("Tayf Sayfa belgesinin (.tsf) yolu")
HEDEF = metin("Kaydedilecek yeni dosyanın yolu, uzantısıyla")
KUTU4 = {"type": "array", "items": sayi(0, 1), "minItems": 4, "maxItems": 4, "description": "[sol, üst, sağ, alt], 0 ile 1 arası oran"}
SAYFA = sayi(1, belgeler.EN_COK, "Sayfa numarası", "integer")
RENK, YER = metin("#rrggbb"), sayi(-30000, 30000, "piksel, sol üst köşe")
UZUN = sayi(1, 30000, "piksel")
OGE = sayi(0, 100000, "Listedeki öğe numarası", "integer")
AYAR = [k for k in islem.KAYDIRICILAR if k not in islem.LUT + islem.KALIBRASYON]
RENK_ADLARI = ", ".join(f"{i} {ad}" for i, (ad, _) in enumerate(islem.RENKLER))

YAZI_ALAN = dict(metin=metin(), boy=sayi(1, 5000, "Harf boyu, piksel", "integer"), renk=RENK, kalin=dogru("Kalın"), italik=dogru("İtalik"),
                 hiza=metin(enum=list(HIZALAR)), font=metin(f"Yazı tipi adı. Tayf'la gelenler: {', '.join(tema.HAZIR_YAZI)}. Windows'takiler de olur. Bahnschrift'in kalınını kullanma: Windows bazı harflerini ince çiziyor"), harf=sayi(-20, 200, "Harf aralığı, harf boyunun yüzdesi", "integer"))
EFEKT = {**nesne(**{tur: {**nesne(ac=dogru("false: kaldır"), renk=RENK, **{a: sayi(az, cok, ad) for a, ad, az, cok, _ in alanlar},
                                        **{a: RENK if t == "renk" else dogru(ad) if t == "ac" else metin(ad, enum=list(t)) for a, ad, t, _ in efekt.STIL_EK.get(tur, ())}), "description": baslik}
                   for tur, (baslik, _, alanlar) in efekt.STIL.items()}), "description": "Yalnız Ülgen. Yazdığın efekt açılır, ötekiler kalır"}
FILTRE = {**nesne(**{tur: nesne(ac=dogru("false: kaldır"), **{a: sayi(az, cok, ad) for a, ad, az, cok, _ in alanlar}, **{a: dogru(ad) for a, ad, _, _ in suzgec.EK.get(tur, ())})
                     for tur, alanlar in suzgec.SUZGEC.items()}), "description": "Yalnız Ülgen'in resim katmanı. Piksel değişmez; yazdığın filtre açılır, ötekiler kalır. Uzunluklar resmin kendi pikselidir"}
KATMAN_AYAR = {**nesne(**{a: sayi(az, cok, ad) for t in ("isik", "seviye", "renk", "denge", "sb") for a, ad, az, cok, _ in efekt.AYARLAR[t][1]},
                       egri={"type": "array", "minItems": 2, "maxItems": 16, "items": {"type": "array", "items": sayi(0, 1), "minItems": 2, "maxItems": 2}, "description": "Eğrinin noktaları [giren ton, çıkan ton]; [[0,0],[1,1]] düz"},
                       koyu=metin("Koyu yerlerin rengi, #rrggbb"), acik=metin("Açık yerlerin rengi, #rrggbb")), "description": "Ayar katmanının değerleri; türüne uymayan alan hata verir"}
ISLEMLER = {
    "yazi_ekle": (_yazi_ekle, nesne(("metin", "x", "y", "en", "yuk", "boy"), x=YER, y=YER, en=UZUN, yuk=UZUN, **YAZI_ALAN)),
    "sekil_ekle": (_sekil_ekle, nesne(("x", "y", "en", "yuk", "renk"), tur=metin(enum=["dikdortgen", "elips"]), x=YER, y=YER, en=UZUN, yuk=UZUN, renk=RENK,
                                      gecis=metin("Renk geçişinin ikinci rengi, #rrggbb"), aci=sayi(0, 360, "Geçişin açısı"))),
    "ikon_ekle": (_ikon_ekle, nesne(("ad", "x", "y", "boy"), ad=metin(enum=list(ikon.IKONLAR)), x=YER, y=YER, boy=UZUN, renk=RENK)),
    "foto_ekle": (_foto_ekle, nesne(("yol", "x", "y", "en"), yol=FOTO, x=YER, y=YER, en=UZUN)),
    "sekle_foto": (_sekle_foto, nesne(("oge", "yol"), oge=OGE, yol=FOTO)),
    "degistir": (_degistir, nesne(("oge",), oge=OGE, x=YER, y=YER, en=UZUN, yuk=sayi(1, 30000, "Şekilde en ve yuk birlikte verilirse şekil esner; yalnız biri verilirse ve fotoğrafta oran korunur"), aci=sayi(-360, 360), opaklik=sayi(0, 100), gorunur=dogru("false: gizle"),
                                    karisim=metin("Yalnız Ülgen", enum=list(TUM_KARISIM)), efekt=EFEKT, filtre=FILTRE, ayar=KATMAN_AYAR, **YAZI_ALAN)),
    "yol_ekle": (_yol_ekle, nesne(("d",), d=metin("Serbest şekil, SVG yolu: M L H V C Q Z, büyük harf, tuvalin pikseli. Aynı yoldaki iç içe ikinci parça delik olur", maxLength=20000),
                                  dolgu=RENK, cizgi=metin("Çizginin rengi, #rrggbb"), kalinlik=sayi(0.1, 5000, "Çizgi kalınlığı, piksel"),
                                  gecis=metin("Renk geçişinin ikinci rengi, #rrggbb"), aci=sayi(0, 360, "Geçişin açısı"))),
    "ayar_ekle": (_ayar_ekle, nesne(("tur", "ayar"), tur=metin("Ülgen: altındaki her şeyin rengini değiştiren katman. isik: parlaklik, kontrast; renk: ton, doygunluk, aciklik; gradyan: koyu, acik; seviye: koyu_uc, orta_ton, acik_uc, en_koyu, en_acik; "
                                                              "egri: egri; denge: iki harf, önce g koyu, o orta, p açık yerler, sonra k kırmızı, y yeşil, m mavi; sb (siyah beyaz): kirmizi, sari, yesil, camgobegi, mavi, macenta",
                                                              enum=["isik", "seviye", "egri", "renk", "denge", "sb", "gradyan"]), ayar=KATMAN_AYAR,
                                    oge=sayi(0, 100000, "Verirsen yalnız bu katmanı etkiler", "integer"))),
    "qr_ekle": (_qr_ekle, nesne(("metin", "x", "y", "boy"), metin=metin("Kodun içeriği: bağlantı, yazı, WIFI: ya da VCARD metni", maxLength=qr.EN_COK), x=YER, y=YER,
                                boy=sayi(20, 30000, "Beyaz zeminiyle birlikte, piksel; baskıda en az 2 cm"), renk=metin("Koyu renk"), zemin=metin("Açık renk"))),
    "arka_plan_gizle": (_arka_plan_gizle, nesne(("oge",), oge=sayi(0, 100000, "Ülgen: konusu kalacak fotoğraf katmanı; piksel silinmez, maske eklenir", "integer"))),
    "sil": (_sil, nesne(("oge",), oge=OGE)),
    "sirala": (_sirala, nesne(("oge", "yer"), oge=OGE, yer=metin(enum=["on", "arka"]))),
}
EKLEYENLER = ("yazi_ekle", "sekil_ekle", "ikon_ekle", "qr_ekle", "foto_ekle", "yol_ekle")  # yeni öğeyi en üste koyanlar
for ad in EKLEYENLER:
    ISLEMLER[ad][1]["properties"].update(opaklik=sayi(0, 100, "Boşsa 100"), katman_adi=metin("Listede görünen ad", maxLength=30))
for ad, (_, s) in ISLEMLER.items():
    s["properties"] = {"is": {"type": "string", "const": ad}, **s["properties"]}
    s["required"] = ["is", *s["required"]]

OTOMATIK = dogru("Işığı kendisi ayarlasın; ayar içindekiler bunun yerine geçer")
AYARLAR = {**ayarlar(AYAR), "description": "0 değişiklik yok demek. gren_azalt 50'yi geçince ince ayrıntıyı da siler. parlak, bembeyaz patlamış yere ayrıntı getirmez. Karanlık fotoğrafta golge tek başına az gelir, pozlama ile birlikte kullan. rb_*_t rengin açısı (0 kırmızı, 60 sarı, 120 yeşil, 180 camgöbeği, 240 mavi, 300 macenta), rb_*_d o rengin miktarı, rb_*_p o bölgenin parlaklığı. kes_* yalnız keskinlik, vinyet_gen vinyet, gren_boy gren ile işe yarar. " f"hsl_t renk tonu, hsl_d doygunluk, hsl_p parlaklık; sondaki sayı renk: {RENK_ADLARI}"}
TEMIZLE = dogru("Çok grenli (gece, yüksek ISO) fotoğrafta büyütmeden önce greni temizle. Küçük yazıyı ve ince dokuyu bozabilir; az grenlide kullanma")
KATLAR = {"type": "integer", "enum": [1, 2, 4], "description": "1: boyu değişmez, greni temizler ve kenarları netleştirir"}
KIRP = nesne(sifirla=dogru("Önce var olan kırpmayı ve döndürmeyi kaldır"), kutu={**KUTU4, "description": "Görünen karenin (dönüş ve aynalamadan sonraki) kalacak kısmı: [sol, üst, sağ, alt], 0 ile 1 arası oran"},
             don=sayi(0, 3, "Saat yönünde 90 derecelik dönüş sayısı", "integer"), aci=sayi(-45, 45, "Ufuk düzeltme, derece"),
             yatay=dogru("Yatay aynala"), dikey=dogru("Dikey aynala"))
NOKTA = {"type": "array", "items": sayi(0, 1), "minItems": 2, "maxItems": 2, "description": "[x, y] oranı"}
MASKELER = {"type": "array", "maxItems": 10, "description": "Yalnız bir bölgeye ayar. Konumlar fotoğrafın son gördüğün karesine göre 0 ile 1 arası oran; önce izgara ile bak.",
            "items": nesne(("ayar",), ad=metin("Maskenin adı, boşsa yer. Var olan adla yeni yer verirsen o maske yenilenir; yer vermezsen yalnız ayarı değişir", maxLength=30),
                           yer=metin("konu, arka_plan, gokyuzu ve kişinin yerleri (kisi: bütünü, yuz, sac, ten: yüz dışı, kiyafet) ile manzaranın yerleri (yesillik: ağaç, çimen, çiçek; su, dag, bina, yol: yol, kum, toprak) kendisi bulunur. elips: kutu içindeki yuvarlak, ışık ve yüz için. gecis: bas noktasında tam, son noktasında biten, "
                                     "zemin ve ufuk için. cokgen: noktaların içi, bayrak ve bina için", enum=["konu", "arka_plan", "gokyuzu", *KISI, *MANZARA, *GEREKEN]),
                           kutu=KUTU4, bas=NOKTA, son=NOKTA, noktalar={"type": "array", "items": NOKTA, "minItems": 3, "maxItems": 60},
                           yumusak=sayi(0, 1, "Kenar yumuşaklığı; elips ve cokgen için"), ters=dogru("Bölgenin dışına uygula"), ayar=ayarlar(islem.MASKE_AYAR))}
HAZIR = metin("Hazır görünüm: ayarları sıfırlayıp bununla başlar, ayar içindekiler üstüne gelir", enum=list(islem.HAZIR))
ISLEM_LISTESI = {"type": "array", "minItems": 1, "maxItems": 100, "items": {"type": "object", "anyOf": [s for _, s in ISLEMLER.values()]}}
SURUM = metin("Son yanıttaki surum. Fotoğrafta başka fotoğrafa geçilince ya da kırpma değişince, öteki bölümlerde öğe listesi değişince yenilenir")
BOLUM = metin(enum=["fotograf", "studyo", "cizim", "sayfa", "tasarim", "tahta"])

# Umay'ın işlemleri; yapanlar tasarimyapay.py'de
HAREKET = metin(enum=["Yok", *hareket.GIRISLER])
UMAY = {
    "sablon": nesne(("ad",), ad=metin("Hazır tasarım. Tasarım boşsa kendi boyuyla açılır, doluysa açık sayfanın yerine geçer", enum=[s[0] for s in tasarimsablon.SABLONLAR])),
    "oge": nesne(("ad", "x", "y", "boy"), ad=metin("Şekil, çerçeve, çıkartma, çizgi, süs ya da ikon", enum=list(dict.fromkeys(a for d in tasarim.OGELER.values() for a in d))),
                 x=sayi(-30000, 30000, "Ortasının yeri, piksel"), y=sayi(-30000, 30000, "Ortasının yeri, piksel"), boy=sayi(4, 30000, "Uzun kenarı, piksel"), renk=metin("#rrggbb; çıkartmada geçmez")),
    "yazi_takimi": nesne(("ad", "x", "y", "en"), ad=metin("Birbirine uyan yazılar; metnini sonra pencere_degistir ile değiştir", enum=list(tasarim.KOMBINLER)),
                         x=sayi(-30000, 30000, "Ortasının yeri"), y=sayi(-30000, 30000, "Ortasının yeri"), en=sayi(40, 30000, "Genişliği"), renk=metin("#rrggbb"), vurgu=metin("#rrggbb")),
    "zemin": nesne(("renk",), renk=metin("#rrggbb"), gecis=metin("Renk geçişinin ikinci rengi, #rrggbb"), aci=sayi(0, 360, "Geçişin açısı"), butun_sayfalar=dogru("Her sayfada")),
    "desen": nesne(ad=metin("Zeminin üstüne desen ya da doku; boşsa kaldırır", enum=[*tasarim.DESENLER, *tasarim.DOKULAR])),
    "palet": nesne(ad=metin("Bütün tasarımı bu renklere çevirir", enum=list(tasarim.PALETLER)), renkler={"type": "array", "items": metin("#rrggbb"), "minItems": 1, "maxItems": 12, "description": "Kendi paletin"}),
    "yazi_tipleri": nesne(("baslik", "metin"), baslik=metin("Büyük yazıların yazı tipi", maxLength=80), metin=metin("Küçük yazıların yazı tipi", maxLength=80)),
    "marka": nesne(("ad",), ad=metin("Kullanıcının Umay'da kayıtlı markası; renkleri ve yazı tipleri bütün tasarıma uygulanır", maxLength=60)),
    "boyut": nesne(("en", "yuk"), en=sayi(50, 12000, "Piksel; içerik yeni boya uyarlanır", "integer"), yuk=sayi(50, 12000, "Piksel", "integer")),
    "hareket": nesne(giris=HAREKET, cikis=HAREKET, surekli=metin(enum=["Yok", *hareket.SUREKLILER]), oge=sayi(0, 100000, "Boşsa sayfadaki bütün öğeler sırayla", "integer"),
                     bas=sayi(0, 30, "Girişin başladığı saniye"), sure=sayi(0.1, 10, "Girişin ve çıkışın süresi, saniye"), sayfa_suresi=sayi(0.5, 60, "Her sayfanın saniyesi"),
                     gecis=metin("Sayfa geçişi", enum=list(hareket.GECISLER))),
    "sayfa": nesne(("ne",), ne=metin("ekle: boş sayfa, cogalt: açık sayfanın kopyası, sil: açık sayfa, git: no sayfasına", enum=["ekle", "cogalt", "sil", "git"]), no=sayi(1, 500, "", "integer")),
}
for ad, s in UMAY.items():
    s["properties"] = {"is": {"type": "string", "const": ad}, **s["properties"]}
    s["required"] = ["is", *s["required"]]

# Akana'nın işlemleri; yapanlar yapaytahta.py'de
T_NO = metin("Öğenin listedeki numarası (yazı olarak: \"12\") ya da bu istekte verdiğin ad", maxLength=40)
T_NOLAR = {"type": "array", "items": T_NO, "minItems": 1, "maxItems": 500}
T_AD = metin("Aynı istekteki sonraki işlemlerde bu öğeyi göstermek için geçici ad; tahtada görünmez", maxLength=40)
T_X, T_Y = sayi(-100000, 100000, "Sol kenarı, tahta birimi"), sayi(-100000, 100000, "Üst kenarı; aşağı doğru artar")
T_EN, T_YUK = sayi(4, 20000, "Genişliği"), sayi(4, 20000, "Yüksekliği; şekil yazısına dar gelirse kendisi uzar")
T_METIN = metin("Yazısı; satır sonu olabilir", maxLength=5000)
T_YAZI = dict(boy=sayi(4, 1000, "Harf boyu; boşsa 28"), yazi_tipi=metin("el: el yazısı, duz: düz, kitap: tırnaklı", enum=list(tahta.YAZI_TIPLERI)), hiza=metin(enum=list(tahta.HIZALAR)))
T_CIZGI = dict(renk=metin("Çizginin ve yazının rengi, #rrggbb; boşsa zeminde okunan koyu ya da açık renk"), kalinlik=sayi(0.5, 40, "Çizgi kalınlığı; 1 ince, 2 orta, 4 kalın"),
               cizgi_stili=metin(enum=list(tahta.STILLER)), puruz=sayi(0, 3, "Elle çizilmiş görünüm: 0 cetvelle çizilmiş gibi, 1 olağan", "integer"), opaklik=sayi(5, 100, "Boşsa 100"))
T_DOLGU = dict(dolgu=metin(f"İçinin rengi, #rrggbb; boş yazı kaldırır. Tahtanın kendi açık renkleri: {', '.join(tahta.DOLGULAR)}"), doku=metin("Dolgunun dokusu; boşsa duz", enum=list(tahta.DOKULAR)))
T_UCLAR = dict(uc_bas=metin("Başındaki uç; boş yazı uçsuz", enum=list(tahta.UCLAR)), uc_son=metin("Sonundaki uç; okta boşsa ok", enum=list(tahta.UCLAR)))
T_NOKTALAR = {"type": "array", "minItems": 1, "maxItems": 500, "items": {"type": "array", "items": sayi(-100000, 100000), "minItems": 2, "maxItems": 2},
              "description": "[x, y] tahtadaki noktalar, baştan sona. Bağlı uç buraya yazılmaz: iki ucu bağlı okta gerekmez, verilirse aradaki dönüş noktalarıdır"}
T_BAS, T_SON = {**T_NO, "description": "Başının bağlandığı şekil: numarası ya da adı"}, {**T_NO, "description": "Sonunun bağlandığı şekil: numarası ya da adı"}
T_YUVARLAK = dogru("Şekilde yumuşak köşe, çizgide yumuşak eğri")
TAHTA = {
    "sekil": nesne(("x", "y", "en", "yuk"), ad=T_AD, tur=metin("Boşsa kutu; akış şemasında karar için baklava", enum=list(tahta.SEKILLER)), x=T_X, y=T_Y, en=T_EN, yuk=T_YUK, metin=T_METIN, **T_DOLGU, **T_CIZGI, **T_YAZI,
                   dikey=metin("Yazının yukarıdan aşağı yeri", enum=list(tahta.DIKEYLER)), yuvarlak=T_YUVARLAK),
    "not": nesne(("x", "y", "metin"), ad=T_AD, x=T_X, y=T_Y, metin=T_METIN, en=sayi(40, 20000, "Boşsa 200"), yuk=sayi(40, 20000, "Boşsa 200; yazı uzunsa kendisi büyür"), kagit=metin("Kâğıdın rengi, #rrggbb; boşsa sarı"), **T_YAZI),
    "yazi": nesne(("x", "y", "metin"), ad=T_AD, x=T_X, y=T_Y, metin=T_METIN, en=sayi(20, 20000, "Verilirse satır bu genişlikte bölünür"), renk=T_CIZGI["renk"], **T_YAZI),
    "ok": nesne(ad=T_AD, bas=T_BAS, son=T_SON, noktalar=T_NOKTALAR, metin=metin("Okun ortasındaki kısa yazı: Evet, Hayır", maxLength=200), dik=dogru("Yalnız yatay ve dikey gider, aradaki şekillerin çevresinden dolaşır; akış şeması için"),
                **T_UCLAR, **T_CIZGI, boy=T_YAZI["boy"], yuvarlak=T_YUVARLAK),
    "cizgi": nesne(ad=T_AD, bas=T_BAS, son=T_SON, noktalar=T_NOKTALAR, kapali=dogru("Son noktayı ilkine bağla: içi boyanabilen serbest şekil olur, en az 3 nokta"), metin=T_METIN, **T_DOLGU, **T_CIZGI, boy=T_YAZI["boy"], yuvarlak=T_YUVARLAK),
    "cerceve": nesne(("metin",), ad=T_AD, metin=metin("Üstünde yazan ad", maxLength=200), icine={**T_NOLAR, "description": "Bu öğeleri saracak boyda kurulur; verilirse x, y, en, yuk yazılmaz"}, x=T_X, y=T_Y, en=T_EN, yuk=T_YUK),
    "hazir_sekil": nesne(("sekil", "x", "y"), ad=T_AD, sekil=metin("Hazır çizim", enum=[a for _, L in tahtasekil.SEKILLER for a, _ in L]), x=T_X, y=T_Y, en=sayi(10, 20000, "Genişliği; boşsa kendi boyu"), metin=T_METIN, renk=T_CIZGI["renk"], dolgu=T_DOLGU["dolgu"]),
    "hazir_tahta": nesne(("tahta",), tahta=metin("Örnek yazılarıyla gelir, tahta doluysa sağına konur; yazılarını sonra degistir ile değiştir", enum=[a for a, *_ in tahtasekil.TAHTALAR])),
    "resim": nesne(("yol", "x", "y", "en"), ad=T_AD, yol=FOTO, x=T_X, y=T_Y, en=T_EN),
    "degistir": nesne(("no",), no=T_NO, x=T_X, y=T_Y, en=T_EN, yuk=T_YUK, aci=sayi(-360, 360, "Döndürme, derece"), metin={**T_METIN, "description": "Yeni yazısı; çerçevede adı"}, **T_DOLGU, **T_CIZGI, **T_YAZI,
                      dikey=metin(enum=list(tahta.DIKEYLER)), yuvarlak=T_YUVARLAK, **T_UCLAR, dik=dogru("Yalnız okta"), bas=T_BAS, son=T_SON,
                      baglanti=metin("Tıklanınca gidilen yer: https adresi ya da oge:numara (tahtadaki başka öğe); boş yazı kaldırır", maxLength=2000)),
    "tasi": nesne(("nolar", "dx", "dy"), nolar={**T_NOLAR, "description": "Grubu ve çerçevenin içindekiler birlikte gelir, bağlı oklar uyar"}, dx=sayi(-100000, 100000, "Sağa"), dy=sayi(-100000, 100000, "Aşağı")),
    "sil": nesne(("nolar",), nolar={**T_NOLAR, "description": "Çerçeve silinince içindekiler kalır, silinen şekle bağlı ok da kalır"}),
    "sirala": nesne(("nolar", "yer"), nolar=T_NOLAR, yer=metin(enum=["on", "arka"])),
    "hizala": nesne(("nolar", "kenar"), nolar=T_NOLAR, kenar=metin("yatay_orta: ortaları aynı dikey çizgide; dikey_orta: aynı yatay çizgide", enum=["sol", "yatay_orta", "sag", "ust", "dikey_orta", "alt"])),
    "dagit": nesne(("nolar", "yon"), nolar={**T_NOLAR, "description": "Uçtakiler kalır, aralar eşitlenir"}, yon=metin(enum=["yatay", "dikey"])),
    "diz": nesne(("bicim",), bicim=metin("Dağınık öğeleri düzene sokar. izgara: okunuş sırasıyla satır satır; akis: okların yönüne göre basamak basamak (akış şeması, ağaç)", enum=["izgara", "akis"]),
                 nolar={**T_NOLAR, "description": "Boşsa kilitsiz bütün şekiller, notlar ve yazılar; çerçeve içindekilerle tek parça sayılır"},
                 sutun=sayi(1, 200, "izgara: yan yana kaç öğe; boşsa kareye yakın", "integer"), yon=metin("akis: okların gittiği yön; boşsa asagi", enum=["asagi", "sag"]), aralik=sayi(0, 2000, "Öğelerin arası; boşsa izgarada 40, akışta 90")),
    "grupla": nesne(("nolar",), nolar=T_NOLAR, coz=dogru("Grubu çöz")),
    "zemin": nesne(("renk",), renk=metin("Tahtanın rengi, #rrggbb; açıktan koyuya geçince hazır renkler de uyar")),
}
for ad, s in TAHTA.items():
    s["properties"] = {"is": {"type": "string", "const": ad}, **s["properties"]}
    s["required"] = ["is", *s["required"]]

# Korkut'un işlemleri; yapanlar yapaymuzik.py'de
NO = metin("Adı ya da numarası", maxLength=80)
DUZEY, PAN, M_IZ = sayi(0, 125, "Düzey; 80 olağan"), sayi(-100, 100, "-100 sol, 100 sağ"), sayi(0, 199, "Mikser izi; 0 ana çıkış", "integer")
OLCU_NO, D_IZ, KUTU_NO = sayi(1, 5000, "Kaçıncı ölçüde; ilk ölçü 1"), sayi(1, 500, "Düzen izi; ilki 1", "integer"), sayi(1, 8, tur="integer")
KANAL = dict(ad=metin(maxLength=60), duzey=DUZEY, pan=PAN, sessiz=dogru("Sustur"), iz=M_IZ)
E_AYAR = {"type": "object", "description": "Efektin ayarları, {ad: değer}; adlar liste=efektler ile gelir"}
HEDEF_AYAR = {**nesne(("tur", "ayar"), tur=metin("Neyin ayarı", enum=["kanal", "iz", "efekt", "denetci"]), kim={**NO, "description": "Kanalın ya da denetçinin adı ya da numarası"}, iz=M_IZ,
                      sira=sayi(1, 25, "Efektin izdeki sırası", "integer"), ayar=metin("duzey, pan ya da efektin, denetçinin ayarı", maxLength=40)), "description": "Oynayacak ayar; olanlar ve sınırları liste=hedefler ile gelir"}
DENETCI = dict(ad=metin(maxLength=40), ayar={"type": "object", "description": "; ".join(f"{t}: {', '.join(f'{a[0]} ({'/'.join(a[2])})' if isinstance(a[2], tuple) else f'{a[0]} {a[2]}..{a[3]}' for a in l)}" for t, l in otomasyon.AYARLAR.items())},
               formul=metin("formul türünde 0-1 veren hesap: v vuruş, a b c düğmeler, sin cos tri kare min max...", maxLength=300), kaynak=metin("zarf: kanalın adı; tepe: mikser izinin numarası", maxLength=80))
MUZIK = {
    "proje": nesne(tempo=sayi(20, 400), salinim=sayi(0, 100), gam=metin("Gamın adı: Majör, Minör, Hicaz, Dor... ya da Yok", maxLength=40), kok=sayi(0, 11, "0 Do, 2 Re, 9 La", "integer"), notlar=metin("Proje notları", maxLength=20000)),
    "kanal_ekle": nesne(("ses",), ses=metin("Hazır sesin adı (liste=sesler)", maxLength=80), **KANAL),
    "kanal": nesne(("kanal",), kanal=NO, ses=metin("Başka hazır ses", maxLength=80), **KANAL),
    "kanal_sil": nesne(("kanal",), kanal=NO),
    "desen_ekle": nesne(("ad",), ad=metin(maxLength=60), olcu=sayi(0.25, 64, "Uzunluğu, ölçü"), kopya=NO),
    "desen": nesne(("desen",), desen=NO, ad=metin(maxLength=60), olcu=sayi(0.25, 64, "Uzunluğu, ölçü")),
    "desen_sil": nesne(("desen",), desen=NO),
    "notalar": nesne(("desen", "kanal", "notalar"), desen=NO, kanal=NO, ekle=dogru("Kanaldaki notalar kalsın; verilmezse yenileri yerlerine geçer"),
                     notalar={"type": "array", "maxItems": 2000, "description": "[başlangıç, uzunluk, perde, güç]: ilk ikisi dörtlük vuruş (0.25 on altılık), perde MIDI (60 orta Do), güç 1-127",
                              "items": {"type": "array", "items": {"type": "number"}, "minItems": 3, "maxItems": 4}}),
    "adimlar": nesne(("desen", "kanal", "adimlar"), desen=NO, kanal=NO, adimlar=metin("On altılık adımlar: x güçlü, o hafif, . boş; desen boyunca yinelenir. Vurmalılar için", maxLength=1024), perde=sayi(0, 127, "Boşsa 60", "integer")),
    "ritim": nesne(("desen", "grup", "ad"), desen=NO, grup=metin(maxLength=40), ad=metin("Hazır ritim (liste=ritimler); eksik davul kanallarını ekler", maxLength=80)),
    "parca": nesne(("desen", "iz", "bas"), desen=NO, iz=D_IZ, bas=OLCU_NO, olcu=sayi(0.25, 5000, "Uzunluğu; desenden uzunsa desen yinelenir. Boşsa desen kadar")),
    "parcalari_sil": nesne(iz={**D_IZ, "description": "Düzendeki bu izi boşaltır; boşsa bütün düzeni"}),
    "bolum_adi": nesne(("bas", "ad"), bas=OLCU_NO, ad=metin("Giriş, Nakarat gibi; boş yazı siler", maxLength=40)),
    "duzen_oner": nesne(("bicim",), bicim=metin("Desenleri yeni bir düzene dizer, eskisi durur", enum=["Şarkı", "Türkü", "Dans", "Kat kat", "Kısa tanıtım"])),
    "iz": nesne(("iz",), iz=M_IZ, duzey=DUZEY, pan=PAN, sessiz=dogru("Sustur")),
    "efekt_ekle": nesne(("iz", "tur"), iz=M_IZ, tur=metin("Efektin kısa adı (liste=efektler)", maxLength=20), ayar=E_AYAR),
    "efekt": nesne(("iz", "sira"), iz=M_IZ, sira=sayi(1, 25, "İzdeki sırası", "integer"), ayar=E_AYAR, acik=dogru("Açık mı")),
    "efekt_sil": nesne(("iz", "sira"), iz=M_IZ, sira=sayi(1, 25, "İzdeki sırası", "integer")),
    "makam": nesne(("ad",), ad=metin("Hicaz, Rast, Uşşak... (liste=makamlar). Sonra yazılan notalar koma perdelerini kendiliğinden alır", maxLength=30), kok=sayi(0, 11, "Karar sesi, 0 Do; boşsa makamın alışılmış kararı", "integer"),
                   koma=dogru("false: piyano perdeleriyle çalsın"), uyarla=dogru("Var olan notalar da makamın koma perdesine çekilsin; tuşları değişmez"),
                   aralik={"type": "array", "items": sayi(2, 53, tur="integer"), "minItems": 3, "maxItems": 12, "description": "Yeni makam kurmak için: karardan başlayan aralıklar, koma; toplamı 53"},
                   guclu=sayi(2, 12, "Yeni makamın güçlüsü kaçıncı ses", "integer"), seyir=metin("Yeni makamın seyri", enum=list(makam.SEYIR))),
    "otomasyon": nesne(("hedef",), hedef=HEDEF_AYAR, desen={**NO, "description": "Eğri bu desene yazılır, desenle yinelenir; boşsa düzene ayrı otomasyon parçası konur"},
                       bas=OLCU_NO, olcu=sayi(0.25, 256, "Düzendeki parçanın uzunluğu; boşsa şarkının sonuna kadar"),
                       noktalar={"type": "array", "minItems": 1, "maxItems": 500, "description": "[yer, değer, bükülme]: yer parçanın ya da desenin başından dörtlük vuruş, değer ayarın kendi biriminde, bükülme -100..100 (boşsa 0, düz)",
                                 "items": {"type": "array", "items": {"type": "number"}, "minItems": 2, "maxItems": 3}},
                       bicim=metin("noktalar yerine hazır biçim", enum=list(otomasyon.BICIMLER)), yinele=sayi(0.25, 1024, "Biçim kaç dörtlükte bir yinelensin; boşsa bir kez"),
                       en_az=sayi(-100000, 100000, "Biçimin en alçak değeri, ayarın biriminde"), en_cok=sayi(-100000, 100000, "Biçimin en yüksek değeri")),
    "otomasyon_sil": nesne(("hedef",), hedef=HEDEF_AYAR, desen={**NO, "description": "Boşsa ayarın bütün eğrileri"}),
    "denetci_ekle": nesne(("tur",), tur=metin("Ayarı kendiliğinden oynatır. lfo: dalga, tepe: bir izin sesini izler, zarf: notayla açılır, formul: yazdığın hesap, xy: elle", enum=list(otomasyon.ADLAR)), **DENETCI),
    "denetci": nesne(("denetci",), denetci=NO, **DENETCI),
    "denetci_sil": nesne(("denetci",), denetci=NO),
    "denetci_bagla": nesne(("denetci", "hedef"), denetci=NO, hedef=HEDEF_AYAR, en_az=sayi(0, 100, "Yüzde; en_cok'tan büyükse ters çalışır"), en_cok=sayi(0, 100, "Yüzde"),
                           cikis=metin("Yalnız xy", enum=["x", "y"]), kaldir=dogru("Bağı kaldır")),
    "sahne_kutu": nesne(("satir", "sutun"), satir=KUTU_NO, sutun=KUTU_NO, desen={**NO, "description": "Canlı çalma kutusuna konacak desen; desen de bitince de boşsa kutu boşalır"},
                        bitince=metin("Kutu bitince ne olsun", enum=list(sahne.BITINCE))),
    "sahne": nesne(baslama=metin("Basılan kutu ne zaman başlasın", enum=list(sahne.BEKLE)), sutun=KUTU_NO, satir=KUTU_NO, ad=metin("Verilen sütunun ya da satırın adı; boş yazı siler", maxLength=40)),
    "sahne_doldur": nesne(),
    "sahne_duzene": nesne(("sira",), sira={"type": "array", "minItems": 1, "maxItems": 200, "description": "Sahneyi çalınmış gibi yeni bir düzene dizer, eskisi durur: [sütun, kaç ölçü] sırayla",
                                           "items": {"type": "array", "items": {"type": "number"}, "minItems": 2, "maxItems": 2}}, ad=metin("Yeni düzenin adı", maxLength=40)),
}
for ad, s in MUZIK.items():
    s["properties"] = {"is": {"type": "string", "const": ad}, **s["properties"]}
    s["required"] = ["is", *s["required"]]

# ad: (işlev, yalnız okur mu, açıklama, girdi)
ARACLAR = {
    "rehber": (rehber_oku, True, "Bölümün çalışma rehberi: hangi sırayla bakılır, iyi başlangıç değerleri, bitirmeden önce neler denetlenir. Bölüme ilk bakışta kendiliğinden gelir; yalnız artık önünde değilse çağır. "
               "konu verirsen o tür fotoğrafın nasıl düzenleneceğini kaynaklarıyla anlatır: fotoğrafı düzenlemeden önce uyan konuyu oku.",
               nesne(("bolum",), bolum=BOLUM, konu=metin(f"Yalnız fotograf bölümünde. {bilgi.LISTE}", enum=list(bilgi.KONULAR)))),
    "klasor_listele": (klasor_listele, True, "İzinli klasörlerdeki fotoğrafları, belgeleri (.tsf) ve alt klasörleri listeler.", nesne(klasor=metin("Boşsa izinli klasörler"))),
    "foto_bak": (foto_bak, True, "Fotoğrafı gösterir. bolge ile bir yerine yakınlaş, izgara ile konum oranlarını üstüne yazdır.",
                 nesne(("yol",), yol=FOTO, bolge=KUTU4, izgara=dogru("Oranlı ızgara çiz"))),
    "foto_duzenle": (foto_duzenle, False,
                     "Işık, renk, detay, kırpma ve bölgesel ayar uygular, sonucu gösterir. hedef verilmezse yalnız önizler. Ayarlar her çağrıda sıfırdan verilir, birikmez. "
                     "Fotoğrafta küçük değerlerle başla (pozlama ±1, ötekiler ±30).",
                     nesne(("yol",), yol=FOTO, ayar=AYARLAR, otomatik=OTOMATIK, kirp=KIRP, maskeler=MASKELER, hazir=HAZIR,
                           bolge={**KUTU4, "description": "Önizlemede sonucun yalnız bu bölgesini yakından göster"},
                           karsilastir=dogru("Önceki hâlini de göster"), hedef=metin("Kaydetmek için yeni dosya: .jpg, .png ya da .tif"),
                           uzun_kenar=sayi(0, 30000, "Kaydedilenin uzun kenarı, piksel; 0 tam boy", "integer"), kalite=sayi(40, 100, "JPEG kalitesi", "integer"))),
    "arka_plan_sil": (arka_plan_sil, False, "Konunun arkasını saydam yapıp PNG kaydeder.", nesne(("yol", "hedef"), yol=FOTO, hedef=HEDEF)),
    "nesne_sil": (nesne_sil, False, "Kutuların içindeki nesneleri silip çevreye uygun doldurur, yeni dosyaya kaydeder. Önce foto_bak'ı izgara ile kullanıp kutuyu belirle; gölgesini de kapsa.",
                  nesne(("yol", "kutular", "hedef"), yol=FOTO, kutular={"type": "array", "items": KUTU4, "minItems": 1, "maxItems": 20}, hedef=HEDEF)),
    "foto_buyut": (foto_buyut, False, "En çok 6 megapiksellik fotoğrafı ayrıntısını tamamlayarak büyütür; bir dakikaya kadar sürebilir. kat 1 aynı boyda greni temizleyip netleştirir. Odağı kaçmış fotoğrafı düzeltmez.",
                   nesne(("yol", "hedef"), yol=FOTO, hedef=HEDEF, kat=KATLAR, temizle=TEMIZLE)),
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
    "belge_listeden": (belge_listeden, False, "Şablon belgeden listenin her satırı için ayrı sayfa üretip yeni belgeye yazar (sertifika, kartvizit). Şablondaki yazıya ve QR koda "
                       "{Ad} gibi sütun adı koy. Kişisel listeyi yanıtta tekrar etme.",
                       nesne(("yol", "hedef"), yol=BELGE, hedef=metin("Yeni .tsf dosyası"), liste_yolu=metin("CSV dosyası; ilk satırı sütun adları"),
                             satirlar={"type": "array", "minItems": 1, "maxItems": belgeler.EN_COK, "items": {"type": "object"}, "description": "Dosya yoksa: [{\"Ad\": \"Ayşe\"}, ...]"})),
    "belge_aktar": (belge_aktar, False, "Belgeyi PDF (bütün sayfalar) ya da resim (tek sayfa: .png, .jpg) olarak kaydeder.",
                    nesne(("yol", "hedef"), yol=BELGE, hedef=HEDEF, sayfa=SAYFA, saydam=dogru("PNG'de kâğıt saydam kalsın"))),
    "pencere_bak": (pencereye("pencere_bak"), True, "Kullanıcının açık Tayf penceresindeki fotoğrafı, Ülgen'i, Tulpar'ı ya da Ulukayın'daki belgenin, Umay'daki tasarımın açık sayfasını ya da Akana'daki tahtayı, ayarları veya öğeleriyle gösterir.",
                    nesne(bolum={**BOLUM, "description": "Boşsa kullanıcının en son kullandığı"}, bolge={**KUTU4, "description": "Yakından bak: küçük bölge gerçek piksellerle gelir, gren ve netliği böyle denetle. Tahtada yalnız oradaki öğeler listelenir"}, izgara=dogru("Fotoğrafa oranlı ızgara çiz"),
                          maske=sayi(1, 1000, "Bu numaralı maskenin yerini kırmızı göster", "integer"), karsilastir=dogru("Fotoğrafın ayarsız hâlini de göster"))),
    "pencere_duzenle": (pencereye("pencere_duzenle"), False,
                        "Açık penceredeki fotoğrafın ayarlarını değiştirir. Verilmeyen ayar kullanıcının bıraktığı gibi kalır, verilen yeni değer eskinin yerine geçer; yanıttaki listeden maskelerinin yerini denetle. Dönüş, aynalama ve kırpma o an görünene uygulanır. "
                        "Kullanıcı Ctrl+Z ile geri alabilir.",
                        nesne(("surum",), surum=SURUM, ayar=AYARLAR, otomatik=OTOMATIK, kirp=KIRP, maskeler=MASKELER, hazir=HAZIR,
                              maske_sil={"type": "array", "items": metin("Senin maskenin adı"), "maxItems": 20})),
    "pencere_buyut": (pencereye("pencere_buyut"), False,
                      "Açık fotoğrafı ayarları ve kırpmasıyla, ayrıntısını tamamlayarak büyütür ya da aynı boyda temizleyip netleştirir. Fotoğrafın yanına YENİ DOSYA yazar ve bitince pencerede onu açar; "
                      "Ctrl+Z ile geri alınmaz, orijinal değişmez. Dakikalar sürebilir, hemen yanıt döner. Kullanıcı istemeden kullanma. Odağı kaçmış fotoğrafı düzeltmez.",
                      nesne(("surum", "kat"), surum=SURUM, kat=KATLAR, temizle=TEMIZLE)),
    "pencere_degistir": (pencereye("pencere_degistir"), False,
                         "Ülgen'de, Tulpar'da, Ulukayın'da ya da Umay'da açık tuvalin öğelerini (katmanlarını) ekler, değiştirir, siler. Hangi bölüm olduğu surum'dan anlaşılır. Biri hatalıysa hiçbiri uygulanmaz. "
                         "Ülgen ve Tulpar'da yazı eklenirken en'e göre satırlara bölünür, satırlar ortalanır; sonra değiştirdiğin metni kendin böl. Kaydetmek kullanıcıya kalır.",
                         nesne(("surum", "islemler"), surum=SURUM, islemler=ISLEM_LISTESI)),
    "pencere_tasarim": (pencereye("pencere_tasarim"), False,
                        "Umay'da açık tasarıma hazır şablon, öğe, yazı takımı, zemin, palet, marka ve hareket verir, boyutunu ve sayfalarını değiştirir. İşlemler sırayla uygulanır, biri hatalıysa hiçbiri uygulanmaz. "
                        "Tek tek öğeleri ve yazıları pencere_degistir ile düzenle. Kaydetmek ve GIF, MP4 almak kullanıcıya kalır.",
                        nesne(("surum", "islemler"), surum=SURUM, islemler={"type": "array", "minItems": 1, "maxItems": 60, "items": {"type": "object", "anyOf": list(UMAY.values())}})),
    "pencere_tahta": (pencereye("pencere_tahta"), False,
                      "Akana'da açık beyaz tahtaya şekil, yapışkan not, yazı, ok, çerçeve, hazır şekil ve resim ekler; var olanları değiştirir, taşır, siler, hizalar, dizer. Önce pencere_bak bolum=tahta ile bak. "
                      "İşlemler sırayla uygulanır, sonraki işlem yeni eklenene verdiğin adla başvurabilir; biri hatalıysa hiçbiri uygulanmaz. Öğe numaraları kalıcıdır. "
                      "Yanıt değişen öğeleri, varsa üst üste binenleri ve sığmayan yazıları yazar. Kilitli öğeye dokunamazsın. Kullanıcı Ctrl+Z ile geri alabilir; kaydetmek ona kalır.",
                      nesne(("surum", "islemler"), surum=metin("Son yanıttaki surum"), islemler={"type": "array", "minItems": 1, "maxItems": 300, "items": {"type": "object", "anyOf": list(TAHTA.values())}})),
    "pencere_geri_al": (pencereye("pencere_geri_al"), False, "Açık pencerede son adım senin değişikliğinse geri alır.", nesne(("bolum",), bolum=metin(enum=[*BOLUM["enum"], "muzik"]))),
    "pencere_muzik_bak": (pencereye("pencere_muzik_bak"), True, "Kullanıcının Korkut'ta (müzik stüdyosu) açık projesini yazıyla anlatır: kanallar, desenler, düzen, mikser. desen verilirse notalarını da; liste verilirse seçilebilecek adları yazar.",
                          nesne(desen=NO, liste=metin("Proje yerine adları göster", enum=["sesler", "efektler", "ritimler", "makamlar", "hedefler"]))),
    "pencere_muzik_degistir": (pencereye("pencere_muzik_degistir"), False,
                               "Korkut'ta açık müziğe kanal, desen, nota, ritim, makam, düzen parçası, efekt, otomasyon ve sahne kutusu ekler ya da değiştirir. İşlemler sırayla uygulanır, sonraki işlem yeni eklenene adıyla başvurabilir; biri hatalıysa hiçbiri uygulanmaz. "
                               "Sesi duyamazsın: düzeyleri 60-90 arasında, basları 28-50, ezgiyi 60-84 perdelerinde tut, kullanıcıya nasıl duyulduğunu sor. Kullanıcı Ctrl+Z ile geri alabilir; kaydetmek ona kalır.",
                               nesne(("surum", "islemler"), surum=metin("Son yanıttaki surum"), islemler={"type": "array", "minItems": 1, "maxItems": 200, "items": {"type": "object", "anyOf": list(MUZIK.values())}})),
}

TURLER = {"string": str, "boolean": bool, "integer": int, "number": (int, float), "array": list, "object": dict}


def denetle(v, s, yer="girdi"):
    """Girdiyi yayınlanan tanıma göre sınar: yapay zekâ yanlış adı sessizce geçmesin, düzeltebilsin."""
    if "anyOf" in s:
        sec = [a for a in s["anyOf"] if isinstance(v, dict) and a["properties"]["is"]["const"] == v.get("is")]
        if not sec:
            raise Hata(f"{yer}: is şunlardan biri olmalı: {', '.join(a['properties']['is']['const'] for a in s['anyOf'])}")
        s = sec[0]
    if not isinstance(v, TURLER[s["type"]]) or isinstance(v, bool) and s["type"] != "boolean":
        raise Hata(f"{yer}: {s['type']} olmalı.")
    if "enum" in s and v not in s["enum"]:
        raise Hata(f"{yer}: şunlardan biri olmalı: {', '.join(map(str, s['enum']))}")
    if "maxLength" in s and len(v) > s["maxLength"]:
        raise Hata(f"{yer}: en çok {s['maxLength']} harf olmalı.")
    if "minimum" in s and not s["minimum"] <= v <= s["maximum"]:  # NaN da burada elenir
        raise Hata(f"{yer}: {s['minimum']} ile {s['maximum']} arasında olmalı.")
    if s["type"] == "array":
        if not s.get("minItems", 0) <= len(v) <= s["maxItems"]:
            raise Hata(f"{yer}: {s.get('minItems', 0)} ile {s['maxItems']} arası öğe olmalı.")
        for i, x in enumerate(v):
            denetle(x, s["items"], f"{yer}[{i}]")
    if s["type"] == "object" and "properties" in s:  # tanımsızsa anahtarları kullanıcı belirler (liste satırı)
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
        r, bolum = islev(**girdi, **ek), arac_bolumu(ad)
        if ad.startswith("pencere_"):
            bolum = next((b for b, a in PENCERE_ADI.items() if a in r[0]["text"]), None)
        if bolum and bolum not in VERILEN:
            VERILEN.add(bolum)
            r = [*r, *yanit(rehber.rehber(bolum))]
        return r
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
    tema.yazi_tiplerini_yukle(Path.home() / ".foto_duzenleyici")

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
