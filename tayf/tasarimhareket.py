# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Umay'da hareketli gönderi: Hareket bölümü, tuvalde önizleme, GIF ve sessiz MP4 yazma."""
import math
import os
import shutil
import tempfile
import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from PyQt5.QtCore import QRectF, Qt, QTimer
from PyQt5.QtGui import QColor, QImage, QPainter, QTransform
from PyQt5.QtWidgets import QApplication, QComboBox, QFileDialog, QHBoxLayout, QLabel, QMessageBox, QProgressDialog, QPushButton, QWidget

import dosya
import hareket as H
import tema
from duzen import kutusu
from katman import bos, dizi, katmanlari_ciz, taban
from parcalar import Kaydirici
from sayfa import ana_sayfasi, sayfada

GIF_FPS, GIF_UZUN = 12.5, 720
VIDEO_FPS, VIDEO_UZUN = 30, 1920
EN_UZUN = {".gif": 30, ".mp4": 300}  # saniye


def birimler(katmanlar):
    """Birlikte hareket eden katmanlar: grup ya da şekil ile içindeki fotoğraf."""
    d = {}
    for i, k in enumerate(katmanlar):
        t = taban(katmanlar, i) if k.kirp else None
        b = k if t is None else katmanlar[t]
        d.setdefault(("g", b.grup) if b.grup else id(b), []).append(k)
    return list(d.values())


def sirayla(katmanlar, ad, sayfa):
    """Bütün öğelere yukarıdan aşağı, art arda başlayan giriş verir; kilitli olanlar (zemin) durur."""
    L = [b for b in birimler(katmanlar) if not any(k.kilit for k in b) and any(k.gorunur and not k.ayar for k in b)]
    adim = min(0.2, sayfa * 0.4 / max(1, len(L)))
    for i, b in enumerate(sorted(L, key=lambda b: (round(kutusu(b).top()), kutusu(b).left()))):
        for k in b:
            k.hareket = H.oku({**(k.hareket or {}), "giris": ad, "bas": round(i * adim, 2)})


class Sayfa_:
    """Tek sayfanın istenen andaki resmi. Verilen katmanlara dokunmaz."""

    def __init__(self, katmanlar, w, h, sure, oran, sayfanin=None, kay=0.0, toplam=None):
        """sayfanin: yalnız bu sayfaya ait katmanlar; geri kalanlar her sayfada durur ve hareketleri sayfa değişince baştan başlamaz.
        kay: onların bu sayfadan önce görünmüş olduğu süre, toplam: görünecekleri bütün süre."""
        self.w, self.h, self.sure, self.oran, self.kay, self.toplam = w, h, sure, oran, kay, toplam or sure
        ayni = None if sayfanin is None else {id(k) for k in sayfanin}
        self.L = [k.kopya() for k in katmanlar if k.gorunur]
        ortak = {id(y) for y, k in zip(self.L, (k for k in katmanlar if k.gorunur)) if ayni is not None and id(k) not in ayni}
        self.ilk = [(k.x, k.y, k.olcek, k.aci, k.opaklik) for k in self.L]
        sira = {id(k): i for i, k in enumerate(self.L)}
        self.birim = []
        for b in birimler(self.L):
            d = next((k.hareket for k in b if k.hareket), None)
            if d:
                r = kutusu(b)
                self.birim.append((d, [sira[id(k)] for k in b], (r.left(), r.top(), r.right(), r.bottom()), r.center(), id(b[0]) in ortak))
        n = min((min(i) for _, i, *_ in self.birim), default=len(self.L))
        while 0 < n < len(self.L) and self.L[n].kirp:
            n -= 1
        self.n, self.son = n, (None, None)
        self.alt = bos(max(1, round(w * oran)), max(1, round(h * oran)))
        self.alt.fill(Qt.white)
        katmanlari_ciz(self.alt, self.L[:n], QTransform.fromScale(oran, oran), None, lambda k: oran)  # hareketlilerin altı bir kez çizilir

    def resim(self, t):
        haller = [H.hal(d, t + self.kay, self.toplam, r, self.w, self.h) if ortak else H.hal(d, t, self.sure, r, self.w, self.h) for d, _, r, _, ortak in self.birim]
        if self.son[0] == haller:
            return self.son[1]
        for s, (_, sira, _, orta, _) in zip(haller, self.birim):
            a = math.radians(s["aci"])
            for i in sira:
                k, (x, y, olcek, aci, opak) = self.L[i], self.ilk[i]
                x, y = (x - orta.x()) * s["olcek"], (y - orta.y()) * s["olcek"]
                k.x = orta.x() + x * math.cos(a) - y * math.sin(a) + s["dx"]
                k.y = orta.y() + x * math.sin(a) + y * math.cos(a) + s["dy"]
                k.olcek, k.aci, k.opaklik = max(1e-3, olcek * s["olcek"]), aci + s["aci"], opak * s["opak"]
                if k.yazi and k.kutulu():
                    n = math.ceil(s["harf"] * sum(not c.isspace() for c in k.yazi["metin"])) if s["harf"] < 1 else None
                    if n != k.harfler:
                        k.harfler = n
                        k._kucuk.pop("yazi", None)
                elif s["harf"] < 1:  # tek tek yazılamayan kavisli yazı, resim ve şekil belirir
                    k.opaklik *= s["harf"]
        im = QImage(self.alt)
        ustteki = [k for k in self.L[self.n:]]
        katmanlari_ciz(im, ustteki, QTransform.fromScale(self.oran, self.oran), None, lambda k: self.oran)
        self.son = haller, im
        return im


class Oynatici:
    """Bütün tasarımın hareketi. oran: çıktının tasarıma göre boyu."""

    def __init__(self, belge, oran):
        b = belge["bilgi"]
        self.w, self.h, self.oran, self.belge = b["w"], b["h"], oran, belge
        self.sayfa, self.gecis = float(b.get("sure", H.SURE)), H.GECISLER[b.get("gecis", 0)]
        self.sure, self._hazir = self.sayfa * len(belge["sayfalar"]), {}

    def _sayfa(self, i):
        if i not in self._hazir:
            self._hazir = {j: s for j, s in self._hazir.items() if j == i - 1}  # geçiş için bir öncekinden başkası bellekte durmaz
            ilk, son = self._ana_araligi(i)
            self._hazir[i] = Sayfa_(sayfada(self.belge, i), self.w, self.h, self.sayfa, self.oran, self.belge["sayfalar"][i], (i - ilk) * self.sayfa, (son - ilk + 1) * self.sayfa)
        return self._hazir[i]

    def _ana_araligi(self, i):
        """i. sayfadaki ortak öğelerin kesintisiz göründüğü ilk ve son sayfa."""
        n, ana = len(self.belge["sayfalar"]), ana_sayfasi(self.belge, i)
        ilk = son = i
        while ilk and ana_sayfasi(self.belge, ilk - 1) is ana:
            ilk -= 1
        while son < n - 1 and ana_sayfasi(self.belge, son + 1) is ana:
            son += 1
        return ilk, son

    def resim(self, t):
        i = min(int(t / self.sayfa + 1e-6), len(self.belge["sayfalar"]) - 1)
        yerel = t - i * self.sayfa
        im, u = self._sayfa(i).resim(yerel), yerel / H.GECIS_SURE
        if not i or self.gecis == "Yok" or u >= 1:
            return im
        eski = self._sayfa(i - 1).resim(self.sayfa)
        sonuc = QImage(eski)
        c = QPainter(sonuc)
        if self.gecis == "Solma":
            c.setOpacity(u)
            c.drawImage(0, 0, im)
        else:
            x = round((1 - u) ** 3 * im.width())
            c.drawImage(x - im.width(), 0, eski)
            c.drawImage(x, 0, im)
        c.end()
        return sonuc


def hareketli(belge):
    return any(k.hareket for s in (*belge["sayfalar"], belge["ana"]) for k in s) or len(belge["sayfalar"]) > 1


def _bgr(im):
    return dizi(im)[:, :im.width(), :3]


def gif_yaz(yol, belge, ilerle=lambda i, n: True):
    """ilerle False dönerse vazgeçilir ve dosya bırakılmaz. Yazıldıysa True."""
    b = belge["bilgi"]
    o = Oynatici(belge, min(1, GIF_UZUN / max(b["w"], b["h"])))
    n, kareler, palet, onceki = max(1, round(o.sure * GIF_FPS)), [], None, None
    for i in range(n):
        if not ilerle(i, n):
            return False
        t = i / GIF_FPS
        sayfa = int(t / o.sayfa + 1e-6)
        if sayfa != onceki:  # sayfanın renkleri, her şey yerindeyken
            onceki = sayfa
            palet = Image.fromarray(_bgr(o._sayfa(min(sayfa, len(belge["sayfalar"]) - 1)).resim(o.sayfa * 0.6))[..., ::-1].copy()).quantize(255, Image.Quantize.MEDIANCUT)
        kareler.append(Image.fromarray(_bgr(o.resim(t))[..., ::-1].copy()).quantize(palette=palet, dither=Image.Dither.NONE))
    gecici = Path(f"{yol}.tmp")
    try:
        kareler[0].save(gecici, "GIF", save_all=True, append_images=kareler[1:], duration=round(1000 / GIF_FPS), loop=0)
        os.replace(gecici, yol)
    finally:
        gecici.unlink(missing_ok=True)
    return True


def _gecici_klasor():
    """Windows'un video yazıcısı yolda Türkçe harf olunca açılmayabiliyor: kullanıcı adında varsa ortak klasör kullanılır."""
    ortak = os.environ.get("PROGRAMDATA")
    if ortak and ortak.isascii() and not tempfile.gettempdir().isascii():
        try:
            return Path(tempfile.mkdtemp(prefix="tayf-", dir=ortak))
        except OSError:
            pass
    return Path(tempfile.mkdtemp(prefix="tayf-"))


def video_yaz(yol, belge, ilerle=lambda i, n: True):
    """Sessiz MP4; Windows'un kendi H.264 kodlayıcısıyla. Yazıldıysa True."""
    b = belge["bilgi"]
    oran = min(1, VIDEO_UZUN / max(b["w"], b["h"]))
    en, boy = (max(64, round(x * oran / 2) * 2) for x in (b["w"], b["h"]))  # H.264 çift sayı ister
    o = Oynatici(belge, oran)
    n = max(1, round(o.sure * VIDEO_FPS))
    klasor = _gecici_klasor()
    v = None
    try:
        gecici = klasor / "video.mp4"
        for api, kod in ((cv2.CAP_MSMF, "H264"), (cv2.CAP_FFMPEG, "mp4v")):  # ikincisi yalnız geliştirme ortamında bulunur
            try:
                v = cv2.VideoWriter(str(gecici), api, cv2.VideoWriter_fourcc(*kod), VIDEO_FPS, (en, boy))
            except cv2.error:
                continue
            if v.isOpened():
                break
        if v is None or not v.isOpened():
            raise OSError("Windows'un video kodlayıcısı açılamadı. GIF olarak kaydetmeyi dene.")
        son = None
        for i in range(n):
            if not ilerle(i, n):
                return False
            im = o.resim(i / VIDEO_FPS)
            if son is None or son[0] is not im:
                a = _bgr(im)
                son = im, np.ascontiguousarray(a) if a.shape[:2] == (boy, en) else cv2.resize(a, (en, boy), interpolation=cv2.INTER_AREA)
            v.write(son[1])
        v.release()
        if not gecici.exists() or gecici.stat().st_size < 500:
            raise OSError("Video yazılamadı. GIF olarak kaydetmeyi dene.")
        hedef = Path(f"{yol}.tmp")
        try:
            shutil.copyfile(gecici, hedef)
            os.replace(hedef, yol)
        finally:
            hedef.unlink(missing_ok=True)
        return True
    finally:
        if v is not None:
            v.release()
        shutil.rmtree(klasor, ignore_errors=True)


class Onizleme(QWidget):
    """Tuvalin üstünde, tasarımı baştan sona bir kez oynatır; tıklayınca ya da Esc ile kapanır."""

    def __init__(self, tuval, belge, basla=0.0, bitince=lambda: None):
        super().__init__(tuval)
        b = belge["bilgi"]
        self.bitince, self.bas = bitince, basla
        self.setGeometry(tuval.rect())
        self.setCursor(Qt.PointingHandCursor)
        self.oynatici = Oynatici(belge, max(0.02, min((self.width() - 40) / b["w"], (self.height() - 40) / b["h"])))
        self.im, self.t0 = self.oynatici.resim(basla), time.monotonic()
        self.saat = QTimer(self, interval=33, timeout=self._ilerle)
        self.saat.start()
        self.show()
        self.setFocus()

    def _ilerle(self):
        t = self.bas + time.monotonic() - self.t0
        if t >= self.oynatici.sure + 0.4:
            self.kapat()
            return
        self.im = self.oynatici.resim(min(t, self.oynatici.sure))
        self.update()

    def kapat(self):
        if self.saat.isActive():
            self.saat.stop()
            self.hide()
            self.deleteLater()
            self.bitince()

    def paintEvent(self, _):
        c = QPainter(self)
        c.fillRect(self.rect(), QColor(tema.TUVAL))
        c.drawImage(QRectF((self.width() - self.im.width()) / 2, (self.height() - self.im.height()) / 2, self.im.width(), self.im.height()), self.im)

    def mousePressEvent(self, _):
        self.kapat()

    def keyPressEvent(self, e):
        self.kapat() if e.key() in (Qt.Key_Escape, Qt.Key_Space) else super().keyPressEvent(e)

    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        self.kapat()


class HareketBolumu:
    """Tasarim penceresinin Hareket bölümü."""
    onizleme = None

    def _hareket_bolumu(self, d):
        self._baslik(d, "Hareket", "Bir öğe seçiliyse ona, seçili değilse sayfadaki bütün öğelere sırayla uygulanır.")
        s = QHBoxLayout()
        self.h_oynat = QPushButton(tema.simge("cal"), " Önizle")
        self.h_oynat.clicked.connect(self.hareket_onizle)
        s.addWidget(self.h_oynat, 1)
        b = QPushButton(tema.simge("aktar"), " GIF, MP4")
        b.setToolTip("Hareketli olarak kaydet")
        b.clicked.connect(self.hareketli_aktar)
        s.addWidget(b, 1)
        d.addLayout(s)
        self.h_sec = {}
        for a, ad, adlar in (("giris", "Giriş", H.GIRISLER), ("cikis", "Çıkış", H.GIRISLER), ("surekli", "Sürekli", H.SUREKLILER)):
            s = QHBoxLayout()
            s.addWidget(QLabel(ad, objectName="ad"))
            o = self.h_sec[a] = QComboBox()
            o.setAccessibleName(f"{ad} hareketi")
            o.addItems(["Yok", *adlar])
            o.activated[str].connect(lambda x, a=a: self.hareket_ver(a, None if x == "Yok" else x))
            s.addWidget(o, 1)
            d.addLayout(s)
        self.h_bas = Kaydirici("Başlama", 0, 100, 1, 0, arac=True, birim=" s", bolen=10)
        self.h_sure = Kaydirici("Süre", 1, 50, 1, 7, arac=True, birim=" s", bolen=10)
        for o, a in ((self.h_bas, "bas"), (self.h_sure, "sure")):
            o.degisti.connect(lambda v, a=a: self._hareket_alan(a, v / 10))
            d.addWidget(o)
        d.addSpacing(8)
        d.addWidget(QLabel("Bütün sayfalar", objectName="grup"))
        self.h_sayfa = Kaydirici("Sayfa süresi", 10, 200, 1, round(H.SURE * 10), arac=True, birim=" s", bolen=10)
        self.h_sayfa.degisti.connect(lambda v: self._hareket_bilgi(sure=v / 10))
        d.addWidget(self.h_sayfa)
        s = QHBoxLayout()
        s.addWidget(QLabel("Sayfa geçişi", objectName="ad"))
        self.h_gecis = QComboBox()
        self.h_gecis.setAccessibleName("Sayfa geçişi")
        self.h_gecis.addItems(H.GECISLER)
        self.h_gecis.activated.connect(lambda i: self._hareket_bilgi(gecis=i))
        s.addWidget(self.h_gecis, 1)
        d.addLayout(s)
        b = QPushButton("Bütün hareketleri kaldır")
        b.clicked.connect(self.hareket_kaldir)
        d.addWidget(b)
        d.addSpacing(8)
        d.addWidget(QLabel("Sunum", objectName="grup"))
        self._sunum_bolumu(d)
        self._hareket_goster()

    def _hareket_goster(self):
        if not hasattr(self, "h_gecis"):
            return
        k = self.s.katman()
        h = k and k.hareket or {}
        for a, o in self.h_sec.items():
            o.setCurrentText(h.get(a) or "Yok")
        for o, a, ilk in ((self.h_bas, "bas", 0), (self.h_sure, "sure", 0.7)):
            o.setEnabled(bool(h))
            o.yaz(round(h.get(a, ilk) * 10))
        self.h_sayfa.yaz(round(self.bilgi.get("sure", H.SURE) * 10))
        self.h_gecis.setCurrentIndex(self.bilgi.get("gecis", 0))
        self._not_goster()

    def _hareket_hedefi(self):
        """Seçilenler, içlerindeki fotoğraflarla birlikte."""
        s = [k for k in self.s.secililer() if not k.ayar] if self.s.katman() else []
        return [k for b in birimler(self.s.katmanlar) if any(x is y for x in b for y in s) for k in b]

    def hareket_ver(self, alan, ad):
        self._bitir()
        hedef = self._hareket_hedefi()
        if not hedef:
            L = [k for k in self.s.katmanlar if not k.kilit and not k.ayar]
            if not L:
                self.statusBar().showMessage("Sayfa daha boş. Önce bir şablon seç ya da öğe ekle.", 6000)
                self._hareket_goster()
                return
            if alan == "giris" and ad:
                sirayla(self.s.katmanlar, ad, self.bilgi.get("sure", H.SURE))
                hedef = None
            else:
                hedef = L
        for k in hedef or ():
            k.hareket = H.oku({**(k.hareket or {}), alan: ad})
        secili = bool(self.s.katman())
        self.adim()
        if not secili:  # seçim yokken listeler son seçileni göstersin
            self.h_sec[alan].setCurrentText(ad or "Yok")
        if ad:
            self.hareket_onizle(yalniz=True)

    def _hareket_alan(self, a, v):
        for k in self._hareket_hedefi():
            if k.hareket:
                k.hareket = {**k.hareket, a: v}
        self.bekle.start()

    def _hareket_bilgi(self, **d):
        self.bilgi = {**self.bilgi, **d}
        self.bekle.start()

    def hareket_kaldir(self):
        self._bitir()
        if any(k.hareket for s in (*self.sayfalar, self.ana) for k in s):
            yeni = [[k.kopya() for k in s] for s in (*self.sayfalar, self.ana)]
            for s in yeni:
                for k in s:
                    k.hareket = None
            self._hepsini_yaz(yeni)

    def hareket_onizle(self, _=False, yalniz=False):
        """yalniz: yalnız açık sayfa oynar."""
        if self.onizleme:
            self.onizleme.kapat()
            return
        self._bitir()
        b = self._belge()
        if yalniz:
            b = {**b, "sayfalar": [self.sayfalar[max(self.yer, 0)]], "hangi": self.hangi[self.yer:self.yer + 1] if self.yer >= 0 else []}
        elif not hareketli(b):
            self.statusBar().showMessage("Daha hareket yok. Giriş listesinden birini seç.", 6000)
            return

        def bitti():
            self.onizleme = None
            self.h_oynat.setText(" Önizle")
            self.h_oynat.setIcon(tema.simge("cal"))
        self.onizleme = Onizleme(self.s, b, 0.0 if yalniz else max(self.yer, 0) * b["bilgi"].get("sure", H.SURE), bitti)
        self.h_oynat.setText(" Durdur")
        self.h_oynat.setIcon(tema.simge("duraklat"))

    def hareketli_aktar(self):
        self._bitir()
        b = {**self._belge(), "sayfalar": [[k.kopya() for k in s] for s in self.sayfalar]}
        if not hareketli(b):
            self.statusBar().showMessage("Tasarımda hareket yok. Hareket bölümünde Giriş listesinden birini seç.", 8000)
            self.bolum_ac("hareket")
            return
        turler = {"MP4 video, sessiz (*.mp4)": ".mp4", "GIF (*.gif)": ".gif"}
        ilk = dosya.bos_ad((Path(self.proje) if self.proje else Path.home() / "tasarim").with_suffix(".mp4"))
        yol, secilen = QFileDialog.getSaveFileName(self, "Hareketli olarak kaydet", str(ilk), ";;".join(turler))
        if not yol:
            return
        if Path(yol).suffix.lower() not in turler.values():
            yol += turler.get(secilen, ".mp4")
        yol = Path(yol)
        uz, sure = EN_UZUN[yol.suffix.lower()], len(b["sayfalar"]) * b["bilgi"].get("sure", H.SURE)
        if sure > uz:
            QMessageBox.information(self, "Çok uzun", f"Tasarım {sure:g} saniye sürüyor. {yol.suffix[1:].upper()} en çok {uz} saniye olabilir; sayfa süresini kısalt ya da sayfaları böl.")
            return
        p = QProgressDialog("Kareler hazırlanıyor...", "Vazgeç", 0, 100, self)
        p.setWindowTitle("Hareketli olarak kaydet")
        p.setWindowModality(Qt.WindowModal)
        p.setMinimumDuration(400)

        def ilerle(i, n):
            p.setMaximum(n)
            p.setValue(i)
            QApplication.processEvents()
            return not p.wasCanceled()
        yazildi = []
        tamam = self._dene("Kaydedilemedi", lambda: yazildi.append((gif_yaz if yol.suffix.lower() == ".gif" else video_yaz)(yol, b, ilerle)))
        p.close()
        p.deleteLater()
        if tamam and yazildi[0]:
            self.bildir(f"✓ Kaydedildi: {yol.name}", yol)
