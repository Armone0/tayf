# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Korkut'un ses klipleri: klip paneli, dalga düzenleyici, dilimleme, mikrofon kaydı, Sesler sekmesi, parçaları sese çevirme."""
import json
import re
import time
from pathlib import Path

import numpy as np
from PyQt5.QtCore import QDir, QPointF, QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QKeySequence, QPainter, QPen, QPolygonF
from PyQt5.QtWidgets import (QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QFileSystemModel, QHBoxLayout, QLabel, QListWidget, QMenu, QPushButton, QScrollBar, QShortcut, QSpinBox, QToolButton,
                             QTreeView, QVBoxLayout, QWidget)

import dil
import beste
import calgi
import derin
import klip
import motor
import ses
import tema
from muzikkit import COK_KAYITLI
from muzikparca import KLIP_RENGI as RENK, DalgaGoster, MenuDugmesi, Resimli, Sor, _saydam, _yaz
from parcalar import Isci, Kaydirici

EN_COK_DILIM = 16  # kanallara dağıtırken


class DalgaAlani(Resimli):
    """Kaydın yakınlaşan dalga biçimi. Sürükle: aralık seç. Tıkla: yer seç. Tekerlek: yakınlaş."""
    secildi = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.x, self.ozet, self.secim, self.isaretler = np.zeros((2, 1), np.float32), None, (0, 0), []
        self.bas, self.oran, self.tutulan = 0.0, 1.0, None  # soldaki örnek, piksel başına örnek
        self.setMinimumSize(720, 240)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName("Dalga biçimi")
        self.cubuk = QScrollBar(Qt.Horizontal, self)
        self.cubuk.valueChanged.connect(lambda v: (setattr(self, "bas", float(v) * 64), self.update()))

    def yaz(self, x, secim=None):
        sigdir = x.shape[1] != self.x.shape[1]
        self.x, self.ozet = x, klip.ozet(x)
        n = x.shape[1]
        self.secim = tuple(min(max(int(i), 0), n) for i in secim or self.secim)
        if sigdir:
            self.sigdir()
        self.update()
        self.secildi.emit()

    def sigdir(self):
        self.bas, self.oran = 0.0, max(self.x.shape[1] / max(self.width() - 16, 1), 0.05)
        self._cubuk()

    def _cubuk(self):
        gorunen = self.width() * self.oran
        self.cubuk.blockSignals(True)
        self.cubuk.setRange(0, max(0, int((self.x.shape[1] - gorunen) / 64) + 1) if gorunen < self.x.shape[1] else 0)
        self.cubuk.setPageStep(max(1, int(gorunen / 64)))
        self.cubuk.setValue(int(self.bas / 64))
        self.cubuk.blockSignals(False)

    def resizeEvent(self, _):
        self.cubuk.setGeometry(8, self.height() - 7, self.width() - 16, 6)
        self.sigdir()

    def px(self, n):
        return 8 + (n - self.bas) / self.oran

    def ornek(self, px):
        return int(min(max(self.bas + (px - 8) * self.oran, 0), self.x.shape[1]))

    def mousePressEvent(self, e):
        n = self.ornek(e.x())
        self.tutulan = self.secim[0] if e.modifiers() & Qt.ShiftModifier else n
        self.mouseMoveEvent(e)

    def mouseMoveEvent(self, e):
        if self.tutulan is not None:
            n = self.ornek(e.x())
            if abs(self.px(self.tutulan) - e.x()) < 3 and not e.modifiers() & Qt.ShiftModifier:
                n = self.tutulan
            self.secim = min(n, self.tutulan), max(n, self.tutulan)
            self.update()
            self.secildi.emit()

    def mouseReleaseEvent(self, _):
        if self.tutulan is not None:
            b, s = self.secim
            self.secim = (b, s) if b == s else (klip.sifira(self.x, b), klip.sifira(self.x, s))  # kesince çıtlamasın
            self.tutulan = None
            self.update()
            self.secildi.emit()

    def wheelEvent(self, e):
        d = e.angleDelta().y()
        if e.modifiers() & Qt.ShiftModifier:
            self.bas -= d * self.oran
        else:
            n = self.bas + (e.pos().x() - 8) * self.oran
            self.oran = min(max(self.oran * (1 / 1.3 if d > 0 else 1.3), 0.05), self.x.shape[1] / max(self.width() - 16, 1))
            self.bas = n - (e.pos().x() - 8) * self.oran
        self.bas = min(max(self.bas, 0.0), max(0.0, self.x.shape[1] - (self.width() - 16) * self.oran))
        self._cubuk()
        self.update()

    def ciz(self, c):
        w, h = self.width(), self.height()
        c.fillRect(self.rect(), QColor(tema.gri("#151515")))
        ust, o = 18, (h + 10) / 2
        sn = next((g for g in (0.01, 0.05, 0.1, 0.5, 1, 5, 10, 30, 60) if g * ses.HIZ / self.oran > 60), 120)
        i = int(self.bas / ses.HIZ / sn)
        while (x := self.px(i * sn * ses.HIZ)) < w:
            if x >= 0:
                c.fillRect(QRectF(int(x), 0, 1, h), QColor(tema.gri("#2a2a2a")))
                _yaz(c, QRectF(x + 4, 0, 60, ust), f"{i * sn:g} sn", 10, tema.YAZI2)
            i += 1
        b, s = self.secim
        if s > b:
            c.fillRect(QRectF(self.px(b), ust, max(1, (s - b) / self.oran), h - ust), _saydam(tema.VURGU, 40))
        x = np.arange(max(0, 8), w - 8)
        n0 = np.clip(self.bas + (x - 8) * self.oran, 0, self.x.shape[1])
        n1 = np.clip(n0 + self.oran, 0, self.x.shape[1])
        gen = (h - ust - 12) / 2
        c.setRenderHint(QPainter.Antialiasing)
        c.setPen(QPen(QColor(RENK).lighter(125), 1))
        if self.oran < 4:
            j = np.arange(int(n0[0]), int(min(n1[-1] + 2, self.x.shape[1])))
            m = self.x[:, j].mean(0)
            c.drawPolyline(QPolygonF([QPointF(self.px(a), o - y * gen) for a, y in zip(j.tolist(), m.tolist())]))
        else:
            alt, ustd = dalga_kolonlari(self.x, self.ozet, n0, n1)
            c.setBrush(_saydam(RENK, 150))
            c.drawPolygon(QPolygonF([QPointF(a, o - y * gen) for a, y in zip(x.tolist(), ustd.tolist())] + [QPointF(a, o - y * gen) for a, y in zip(x[::-1].tolist(), alt[::-1].tolist())]))
        c.setRenderHint(QPainter.Antialiasing, False)
        c.fillRect(QRectF(8, o, w - 16, 1), tema.isik(40))
        for n in self.isaretler:
            c.fillRect(QRectF(int(self.px(n)), ust, 1, h - ust), QColor(tema.VURGU))
            c.fillRect(QRectF(int(self.px(n)), ust, 6, 4), QColor(tema.VURGU))
        if s == b:
            c.fillRect(QRectF(int(self.px(b)), ust, 1, h - ust), QColor(tema.YAZI))

    def ustu(self, c):
        pass


def dalga_kolonlari(x, ozet, n0, n1):
    """Her piksel kolonu için dalganın en altı ve en üstü. n0, n1: kolonların kayıttaki yerleri."""
    A = klip.ADIM
    if n1[0] - n0[0] >= A:
        a, b = np.clip((n0 / A).astype(int), 0, ozet.shape[1] - 1), np.clip((n1 / A).astype(int), 1, ozet.shape[1])
        l, kat = ozet, 1
    else:
        i0 = int(n0.min())
        l = x[:, i0:int(n1.max()) + 1]
        l = np.stack([l.min(0), l.max(0)]) if l.shape[1] else np.zeros((2, 1), np.float32)
        a, b, kat = np.clip((n0 - i0).astype(int), 0, l.shape[1] - 1), np.clip((n1 - i0).astype(int), 1, l.shape[1]), 1
    b = np.maximum(b, a + kat)
    k = np.stack([a, np.minimum(b, l.shape[1] - 1)], 1).ravel()
    bos = n1 <= n0
    alt, ust = np.minimum.reduceat(l[0], k)[::2], np.maximum.reduceat(l[1], k)[::2]
    return np.where(bos, 0, alt), np.where(bos, 0, ust)


def klip_ciz(c, r, gorunen, x, ozet, p, sn_tik, px, renk):
    """Şarkı düzenindeki klibin dalgası ve giriş, çıkış eğimi. sn_tik: bir vuruşta geçen kayıt saniyesi."""
    k = p["klip"]
    a, b = int(max(r.x(), gorunen.x())), int(min(r.right(), gorunen.right()))
    if b - a < 2:
        return
    kolon = np.arange(a, b)
    n0 = (k["bas"] + (kolon - r.x()) / px * sn_tik) * ses.HIZ
    n1 = n0 + sn_tik / px * ses.HIZ
    n = x.shape[1]
    if k["ters"]:
        n0, n1 = n - n1, n - n0
        n0, n1, kolon = n0[::-1], n1[::-1], kolon[::-1]
    alt, ust = dalga_kolonlari(x, ozet, np.clip(n0, 0, n), np.clip(n1, 0, n))
    o, g = r.center().y() + 6, (r.height() - 16) / 2 * min(1.2, motor.kazanc(k["duzey"]))
    t = kolon.tolist()
    c.setPen(QPen(QColor(renk).lighter(140), 1))
    c.setBrush(_saydam(renk, 170))
    c.setClipRect(QRectF(gorunen).intersected(r.adjusted(0, 12, 0, 0)))
    c.drawPolygon(QPolygonF([QPointF(i, o - y * g) for i, y in zip(t, ust.tolist())] + [QPointF(i, o - y * g + 0.5) for i, y in zip(t[::-1], alt[::-1].tolist())]))
    sn_px = sn_tik / px / max(klip.oran({**k, "uy": 0}, 120), 1e-6)  # yaklaşık: eğim yalnız gösterim
    c.setPen(QPen(tema.isik(170), 1))
    if k["giris"] / 1000 / sn_px > 4:
        c.drawLine(QPointF(r.x(), r.bottom()), QPointF(r.x() + k["giris"] / 1000 / sn_px, r.y() + 12))
    if k["cikis"] / 1000 / sn_px > 4:
        c.drawLine(QPointF(r.right() - k["cikis"] / 1000 / sn_px, r.y() + 12), QPointF(r.right(), r.bottom()))


class DalgaPenceresi(QDialog):
    """Kaydı düzenler ve vuruşlarından dilimler. Kaydın aslı durur; Uygula deyince yeni bir kayıt olur."""

    def __init__(self, P, ad, x, p=None):
        super().__init__(P)
        self.P, self.p, self.ad = P, p, ad
        self.gecmis, self.yer, self.pano = [x], 0, None
        self.setWindowTitle(f"Dalga düzenleyici: {ad}")
        d = QVBoxLayout(self)
        d.setSpacing(8)
        s = QHBoxLayout()
        s.setSpacing(6)

        def dugme(ad, simge, ipucu, islev, tus=None):
            b = QToolButton(icon=tema.simge(simge), toolTip=ipucu + (f" ({QKeySequence(tus).toString()})" if tus else ""))
            b.setAccessibleName(ad)
            b.setIconSize(QSize(18, 18))
            b.clicked.connect(lambda: islev())
            if tus:
                QShortcut(QKeySequence(tus), self, islev)
            s.addWidget(b)
            return b
        self.g = dugme("Geri al", "geri", "Geri al", lambda: self.git(-1), "Ctrl+Z")
        self.i = dugme("İleri al", "ileri", "İleri al", lambda: self.git(1), "Ctrl+Y")
        s.addSpacing(8)
        dugme("Dinle", "cal", "Seçileni ya da çizgiden sonrasını dinle", self.dinle, "Space")
        s.addSpacing(8)
        dugme("Kes", "makas", "Seçileni kes", self.kes, "Ctrl+X")
        dugme("Kopyala", "kopyala", "Seçileni kopyala", self.kopyala, "Ctrl+C")
        dugme("Yapıştır", "yeni", "Kopyalananı çizginin yerine koy", self.yapistir, "Ctrl+V")
        dugme("Sil", "sil", "Seçileni sil", self.sil, "Delete")
        dugme("Yalnız bu kalsın", "kirp", "Seçilenin dışını at", self.kirp, "Ctrl+T")
        s.addSpacing(8)
        islem = MenuDugmesi(tema.simge("degnek"), "İşlemler")
        m = QMenu(islem)
        tema.menu_tak(islem, m)
        s.addWidget(islem)
        islem.setToolTip("Seçilene, seçim yoksa kaydın hepsine uygulanır")
        for x_ in (("Sustur", lambda x, b, s: klip.carp(x, b, s, 0)), ("Yavaş yavaş aç", lambda x, b, s: klip.carp(x, b, s, 0, 1)), ("Yavaş yavaş kıs", lambda x, b, s: klip.carp(x, b, s, 1, 0)), None,
                   ("Tavana kadar yükselt", klip.duzeyle), ("3 dB aç", lambda x, b, s: klip.carp(x, b, s, 1.4125)), ("3 dB kıs", lambda x, b, s: klip.carp(x, b, s, 0.7079)), None, ("Ters çevir", klip.tersle)):
            if x_:
                m.addAction(x_[0], lambda f=x_[1]: self.islem(f))
            else:
                m.addSeparator()
        s.addStretch(1)
        self.bilgi = QLabel(objectName="ipucu")
        s.addWidget(self.bilgi)
        d.addLayout(s)
        self.alan = DalgaAlani()
        self.alan.secildi.connect(self._bilgi)
        d.addWidget(self.alan, 1)
        s = QHBoxLayout()
        s.setSpacing(8)
        self.dilim = QCheckBox("Dilimle")
        self.dilim.setToolTip("Vuruşların başını bulup işaretler")
        self.dilim.toggled.connect(self._dilimler)
        self.duyarlik = Kaydirici("Duyarlık", 0, 100, 1, 50, arac=True)
        self.duyarlik.ad.setFixedWidth(58)
        self.duyarlik.setFixedWidth(270)
        self.duyarlik.setToolTip("Sağa gittikçe hafif vuruşlar da bulunur")
        self.duyarlik.degisti.connect(lambda _: self._dilimler())
        self.duzene, self.kanallara = QPushButton("Düzende böl"), QPushButton("Kanallara dağıt")
        self.duzene.setToolTip("Klibi işaretlerden böler; her vuruş ayrı parça olur")
        self.kanallara.setToolTip(f"İlk {EN_COK_DILIM} dilim ayrı kanallara konur, sıralarını çalan yeni bir desen yazılır")
        self.duzene.clicked.connect(lambda: self._dilim_isi(self.P.klibi_dilimle))
        self.kanallara.clicked.connect(lambda: self._dilim_isi(self.P.dilimleri_dagit))
        for o in (self.dilim, self.duyarlik, self.duzene, self.kanallara):
            s.addWidget(o)
        s.addStretch(1)
        vazgec, tamam = QPushButton("Vazgeç"), QPushButton("Uygula", objectName="ana")
        vazgec.setAutoDefault(False)
        tamam.setDefault(True)
        vazgec.clicked.connect(self.reject)
        tamam.clicked.connect(self.accept)
        s.addWidget(vazgec)
        s.addWidget(tamam)
        d.addLayout(s)
        self.finished.connect(lambda _: P.motor.dinle(None))
        self.resize(980, 430)
        self.alan.yaz(x, (0, 0))
        self._dilimler()
        self._goster()

    x = property(lambda self: self.gecmis[self.yer])

    def _bilgi(self):
        b, s = self.alan.secim
        self.bilgi.setText(f"{b / ses.HIZ:.3f} sn" + (f" ile {s / ses.HIZ:.3f} sn arası, {(s - b) / ses.HIZ:.3f} sn" if s > b else ""))

    def _goster(self):
        self.g.setEnabled(self.yer > 0)
        self.i.setEnabled(self.yer < len(self.gecmis) - 1)

    def git(self, yon):
        if 0 <= self.yer + yon < len(self.gecmis):
            self.yer += yon
            self.alan.yaz(self.x)
            self._dilimler()
            self._goster()

    def _yeni(self, x, secim):
        if not x.shape[1]:
            self.P.haber("Kaydın hepsi silinemez.")
            return
        self.gecmis[self.yer + 1:] = [x]
        self.gecmis = self.gecmis[-20:]
        self.yer = len(self.gecmis) - 1
        self.alan.yaz(x, secim)
        self._dilimler()
        self._goster()

    def islem(self, f):
        b, s = self.alan.secim
        b, s = (b, s) if s > b else (0, self.x.shape[1])
        self._yeni(f(self.x, b, s), self.alan.secim)

    def kopyala(self):
        b, s = self.alan.secim
        if s > b:
            self.pano = self.x[:, b:s]
        return s > b

    def sil(self):
        b, s = self.alan.secim
        if s > b:
            self._yeni(klip.sil(self.x, b, s), (b, b))

    def kes(self):
        if self.kopyala():
            self.sil()

    def kirp(self):
        b, s = self.alan.secim
        if s > b:
            self._yeni(self.x[:, b:s], (0, 0))

    def yapistir(self):
        if self.pano is not None:
            b, s = self.alan.secim
            self._yeni(klip.yapistir(klip.sil(self.x, b, s), b, self.pano), (b, b + self.pano.shape[1]))

    def dinle(self):
        b, s = self.alan.secim
        self.P.dinle(self.x[:, b:s if s > b else None])

    def _dilimler(self, *_):
        ac = self.dilim.isChecked()
        self.alan.isaretler = klip.vuruslar(self.x, self.duyarlik.kutu.value()) if ac else []
        self.alan.update()
        for o in (self.duyarlik, self.kanallara, self.duzene):
            o.setEnabled(ac)
        self.duzene.setVisible(self.p is not None)

    def _dilim_isi(self, f):
        yerler = self.alan.isaretler
        if not yerler:
            self.P.haber("Belirgin bir vuruş bulunamadı. Duyarlığı artır.")
            return
        self.accept()
        f(self.p, self.ad if self.p is None else self.p["klip"]["ses"], yerler)


class Mikrofon:
    """Ses girişini okur. Aygıt yoksa ya da izin verilmemişse ValueError."""

    def __init__(self, ad, veri):
        from PyQt5.QtMultimedia import QAudio, QAudioDeviceInfo, QAudioFormat, QAudioInput
        l = QAudioDeviceInfo.availableDevices(QAudio.AudioInput)
        d = next((x for x in l if x.deviceName() == ad), QAudioDeviceInfo.defaultInputDevice())
        if d.isNull():
            raise ValueError("Mikrofon bulunamadı. Takılı olduğuna ve Windows'un gizlilik ayarlarında mikrofona izin verildiğine bak.")
        b = QAudioFormat()
        for ad_, x in (("SampleRate", ses.HIZ), ("ChannelCount", 2), ("SampleSize", 16), ("Codec", "audio/pcm"), ("ByteOrder", QAudioFormat.LittleEndian), ("SampleType", QAudioFormat.SignedInt)):
            getattr(b, f"set{ad_}")(x)
        if not d.isFormatSupported(b):
            b = d.nearestFormat(b)
        if b.sampleSize() != 16 or b.sampleType() != QAudioFormat.SignedInt:
            raise ValueError("Mikrofonun ses biçimi desteklenmiyor.")
        self.hiz, self.kanal, self.veri = b.sampleRate(), b.channelCount(), veri
        self.giris = QAudioInput(d, b)
        self.giris.setBufferSize(self.hiz * self.kanal * 2 // 2)  # yarım saniye: ekran takılsa da kayıt atlamaz
        self.aygit = self.giris.start()
        if self.giris.error() != QAudio.NoError or self.aygit is None:
            raise ValueError("Mikrofon açılamadı. Başka bir program kullanıyor olabilir ya da Windows'un gizlilik ayarlarında izin yoktur.")
        self.aygit.readyRead.connect(self._geldi)

    def _geldi(self):
        x = np.frombuffer(bytes(self.aygit.readAll()), "<i2")
        x = x[:len(x) // self.kanal * self.kanal].reshape(-1, self.kanal).T.astype(np.float32) / 32768
        self.veri(np.stack([x[0], x[min(1, self.kanal - 1)]]))

    def kapat(self):
        self.giris.stop()

    @staticmethod
    def adlar():
        from PyQt5.QtMultimedia import QAudio, QAudioDeviceInfo
        return list(dict.fromkeys(d.deviceName() for d in QAudioDeviceInfo.availableDevices(QAudio.AudioInput)))


class _DarSayfa(QWidget):
    """Dar pencerede düğmelerinin yazısı kesilmez, yalnız simgesi kalır; adı ipucunda okunur."""

    def __init__(self):
        super().__init__()
        self.dugmeler = {}  # {düğme: yazısı}

    def resizeEvent(self, e):
        super().resizeEvent(e)
        for b, ad in self.dugmeler.items():
            b.setText(ad if self.width() >= 900 else "")


class Klipli:
    """Muzik penceresinin ses klipleri bölümü."""

    def _klip_kur(self):
        """Pencere kurulurken, paneller ve sekmelerden önce."""
        self.klip_no, self.ozetler, self.kaydeden, self.k_son = None, {}, None, None
        self.ses_isci, self.dok_isci = Isci(self, True), Isci(self, False)
        self.ses_isci.bitti.connect(lambda yol, x: self.dinle(x))
        self.ses_isci.hata.connect(lambda _, m: self.haber(f"Dinlenemedi: {m}"))
        self.dok_isci.bitti.connect(self._dokuldu)
        self.dok_isci.hata.connect(lambda _, m: self.haber(f"Sese çevrilemedi: {m}"))
        self.mikrofon = Mikrofon  # denemede sahtesi konur

    klip_ciz = staticmethod(klip_ciz)

    # --- kayıtlar ---

    def ozeti(self, ad):
        """Kaydın çizim için özeti; kayıt değişmedikçe bir kez hesaplanır."""
        x = self.ornekler.get(ad)
        if x is None:
            return None
        k = self.ozetler.get(ad)
        if k is None or k[0] is not x:
            k = self.ozetler[ad] = x, klip.ozet(x)
        return k

    def ornek_koy(self, ad, x):
        """Kaydı boşta bir adla saklar, adı döndürür."""
        ilk, n = ad[:40] or "Kayıt", 2
        ad = ilk
        while ad in self.ornekler or ad in self.silinen and self.silinen[ad] is not x:
            ad, n = f"{ilk} {n}", n + 1
        self.silinen.pop(ad, None)
        self.ornekler[ad] = x
        self._sesleri_goster()
        return ad

    def kayit_adlandir(self, eski):
        ad, tamam = Sor.metin(self, "Kaydın adı", "Ad:", eski)
        ad = ad.strip()[:40]
        if not tamam or not ad or ad == eski:
            return
        x = self.silinen[eski] = self.ornekler.pop(eski)
        ad = self.ornek_koy(ad, x)
        beste.kayit_adlandir(self.v, eski, ad)
        self.s_liste.setCurrentItem(self.s_liste.findItems(ad, Qt.MatchExactly)[0])
        self.degisti()
        self.klip_goster()
        self.kanal_goster(True)

    def kayit_sil(self, ad):
        """Kullanılmayan kaydı listeden kaldırır. Geri alınca gerekirse döner."""
        if ad in beste.kullanilan(self.v):
            self.haber(f"\"{ad}\" şarkıda kullanılıyor. Önce onu çalan klibi, kanalı ya da efekti kaldır.")
            return
        self.dinle(None)
        self.silinen[ad] = self.ornekler.pop(ad)
        self._sesleri_goster()
        self.haber(f"\"{ad}\" projeden silindi.")

    def _kayitlari_esle(self):
        """Geri alma ya da yapıştırma silinmiş veya eski adlı bir kaydı yeniden istiyorsa kayıt döner; aynı kaydın öbür adı kalkar."""
        if not self.silinen:
            return
        gerek = beste.kullanilan(self.v)
        donen = [ad for ad in self.silinen if ad in gerek]
        for ad in donen:
            x = self.ornekler[ad] = self.silinen.pop(ad)
            for b in [b for b, y in self.ornekler.items() if y is x and b not in gerek]:
                self.silinen[b] = self.ornekler.pop(b)
        if donen:
            self._sesleri_goster()

    def ses_ac(self, yol):
        """Dosyayı kayıtlara ekler; açılamazsa None."""
        x = []
        if self._dene("Açılamadı", lambda: x.append(ses.oku(yol))):
            return self.ornek_koy(Path(yol).stem, x[0])

    def dinle(self, x):
        self.motor.dinle(None if x is None else np.ascontiguousarray(x))

    # --- klipler ---

    def klip(self):
        """Paneldeki klibin parçası ya da None."""
        p = beste.bul(self.v["parcalar"], self.klip_no) if self.klip_no else None
        return p if p and "klip" in p else None

    def bos_iz(self, bas, son):
        """Bu aralıkta parçası olmayan ilk iz; hepsi doluysa yenisi."""
        for i in range(len(self.v["izler"])):
            if not any(p["iz"] == i and p["bas"] < son and p["bas"] + p["uzun"] > bas for p in self.v["parcalar"]):
                return i
        self.v["izler"].append({"ad": f"İz {len(self.v['izler']) + 1}", "sessiz": False})
        return len(self.v["izler"]) - 1

    def klip_koy(self, ad, yer=None, iz=None, sec=True, **ayar):
        """Kaydı şarkı düzenine koyar: yer verilmezse çalma çizgisine, boş bir ize."""
        x = self.ornekler[ad]
        sn = x.shape[1] / ses.HIZ
        olcu = self.olcu(True)[1]
        if yer is None:
            yer = int((self.tik if self.sarki else self.konumlar[True]) // olcu * olcu)
        if "tempo" not in ayar:
            ayar["tempo"] = klip.tempo_bul(x) or self.v["tempo"]
        p = beste.klip_ekle(self.v, klip.yeni(ad, **ayar), 0, yer, sn - ayar.get("bas", 0))
        p["iz"] = -1
        p["iz"] = self.bos_iz(p["bas"], p["bas"] + p["uzun"]) if iz is None else iz
        self.duzen.olc()
        self.degisti()
        if not self.sarki:
            self.kip(True)
        if sec:
            self.klip_sec(p)
        return p

    def klip_sec(self, p):
        self.klip_no = p["id"] if p else None
        self._panel_sec()
        self.klip_goster()
        self.duzen.update()

    def klip_yaz(self, ad, x):
        """Seçili kliplerin ayarını değiştirir."""
        p = self.klip()
        if not p:
            return
        l = [q for q in self.duzen.secim if "klip" in q] if any(q is p for q in self.duzen.secim) else [p]
        for q in l:
            o = self.ornekler.get(q["klip"]["ses"])
            beste.klip_yaz(self.v, q, o.shape[1] / ses.HIZ if o is not None else 0, **{ad: x})
        self.degisti(notalar=ad not in ("duzey", "pan", "iz"), bekle=True)
        if ad in ("ters", "uy"):
            self.klip_goster()

    def _klip_paneli(self, kart, satir, govde):
        w, dis = govde()
        d = kart(dis, "SES KLİBİ")
        self.c_ad = QLabel(objectName="altbaslik")
        d.addWidget(self.c_ad)
        self.c_dalga = DalgaGoster()
        d.addWidget(self.c_dalga)
        s = QHBoxLayout()
        for ad, simge, islev in (("Dalgayı düzenle", "dalga", self.dalga_ac), ("Dilimle", "makas", lambda: self.dalga_ac(dilim=True))):
            b = QPushButton(tema.simge(simge), f" {ad}")
            b.clicked.connect(lambda _, f=islev: f())
            s.addWidget(b)
        d.addLayout(s)
        d = kart(dis, "ÇALIŞI")
        self.c_kay = {}
        for ad, etiket in (("duzey", "Düzey"), ("pan", "Yön"), ("perde", "Perde (yarım ses)"), ("hiz", "Hız (%)"), ("giris", "Açılma (ms)"), ("cikis", "Kısılma (ms)")):
            az, cok, ilk = klip.AYARLAR[ad]
            o = self.c_kay[ad] = Kaydirici(dil.c(etiket, "ses"), az, 4000 if ad in ("giris", "cikis") else cok, 1, ilk, arac=ad in ("duzey", "giris", "cikis", "hiz"))
            o.degisti.connect(lambda x, ad=ad: self.klip_yaz(ad, int(x)))
            d.addWidget(o)
        self.c_isaret = {}
        for ad, etiket, ipucu in (("koru", "Hız değişince perde aynı kalsın", "Kapalıyken plak gibi: hızlanan ses incelir"), ("ters", "Ters çal", "Kaydın aynı yerini sondan başa çalar")):
            o = self.c_isaret[ad] = QCheckBox(etiket)
            o.setToolTip(ipucu)
            o.clicked.connect(lambda x, ad=ad: self.klip_yaz(ad, int(x)))
            d.addWidget(o)
        d = kart(dis, "TEMPO")
        o = self.c_isaret["uy"] = QCheckBox("Projenin temposuna uy")
        o.setToolTip("Kaydı uzatıp kısaltarak projenin temposuna oturtur; tempo değişince o da değişir")
        o.clicked.connect(lambda x: self.klip_yaz("uy", int(x)))
        d.addWidget(o)
        self.c_tempo, bul = QDoubleSpinBox(), QPushButton("Bul")
        self.c_tempo.setRange(20, 400)
        self.c_tempo.setDecimals(2)
        self.c_tempo.setButtonSymbols(QDoubleSpinBox.NoButtons)
        self.c_tempo.setKeyboardTracking(False)
        self.c_tempo.valueChanged.connect(lambda x: self.klip_yaz("tempo", x))
        self.c_tempo.setToolTip("Kaydın kendi temposu")
        bul.setToolTip("Kaydın vuruşlarından temposunu bulur")
        bul.clicked.connect(self._klip_tempo_bul)
        d.addLayout(satir("Kaydın temposu", self.c_tempo, bul))
        d = kart(dis, "ÇIKIŞ")
        self.c_iz = QComboBox()
        self.c_iz.activated.connect(lambda i: self.klip_yaz("iz", i))
        d.addLayout(satir("Mikser izi", self.c_iz))
        dis.addStretch(1)
        return w

    def klip_goster(self):
        p = self.klip()
        if not p:
            return
        k = p["klip"]
        self.c_ad.setText(k["ses"])
        for ad, o in self.c_kay.items():
            o.yaz(k[ad])
        for ad, o in self.c_isaret.items():
            o.setChecked(bool(k[ad]))
        self.c_tempo.blockSignals(True)
        self.c_tempo.setValue(k["tempo"])
        self.c_tempo.blockSignals(False)
        self.c_iz.clear()
        self.c_iz.addItems([m["ad"] if not i else f"{i}. {m['ad']}" for i, m in enumerate(self.v["mikser"])])
        self.c_iz.setCurrentIndex(k["iz"])
        x = self.ornekler.get(k["ses"])
        if x is not None:
            x = x[:, ::-1] if k["ters"] else x
            b, s = (int(beste.klip_yeri(self.v, p, t) * ses.HIZ) for t in (p["bas"], p["bas"] + p["uzun"]))
            self.c_dalga.yaz(x[:, b:s] if x[:, b:s].shape[1] else np.zeros((2, 2), np.float32), RENK)

    def _klip_tempo_bul(self):
        p = self.klip()
        x = self.ornekler.get(p["klip"]["ses"]) if p else None
        t = None if x is None else klip.tempo_bul(x)
        if t:
            self.c_tempo.setValue(t)
        else:
            self.haber("Kayıtta belirgin bir vuruş bulunamadı. Tempoyu biliyorsan elle yaz.")

    # --- dalga düzenleyici, dilimleme ---

    def dalga_ac(self, p=None, dilim=False):
        p = p or self.klip()
        if p and p["klip"]["ses"] in self.ornekler:
            self._dalga_penceresi(p["klip"]["ses"], p, dilim)

    def _dalga_penceresi(self, ad, p=None, dilim=False):
        w = DalgaPenceresi(self, ad, self.ornekler[ad], p)
        w.dilim.setChecked(dilim)
        w.accepted.connect(lambda: self._dalga_uygula(w))
        w.exec_()

    def _dalga_uygula(self, w):
        """Düzenlenen kayıt yeni bir adla durur: geri alınca klip eskisine döner."""
        if w.x is w.gecmis[0] and w.yer == 0:
            return
        eski = w.ad
        w.ad = self.ornek_koy(eski, w.x)
        if w.p:
            w.p["klip"]["ses"] = w.ad
            sn = w.x.shape[1] / ses.HIZ
            w.p["klip"]["bas"] = min(w.p["klip"]["bas"], max(0.0, sn - 0.01))
            w.p["uzun"] = min(w.p["uzun"], beste.klip_boyu(self.v, w.p, sn - w.p["klip"]["bas"]))
        else:
            for k in self.v["kanallar"]:
                if k["tur"] in ("ornek", "kit", *derin.SESLI):
                    k["ayar"] = calgi.sesleri_degistir(k["tur"], k["ayar"], {eski: w.ad})
        self.degisti()
        self.klip_goster()
        self.kanal_goster(True)

    def klibi_dilimle(self, p, _, yerler):
        """Klibi vuruşlarından böler."""
        n = self.ornekler[p["klip"]["ses"]].shape[1]
        kalan, sayi = p, 1
        for y in sorted(n - y for y in yerler) if p["klip"]["ters"] else yerler:
            sn = (y / ses.HIZ - p["klip"]["bas"]) / klip.oran(p["klip"], beste.tempo(self.v, p["bas"]))
            t = round(beste.vurus_bul(self.v, beste.saniye(self.v, p["bas"]) + max(sn, 0)))
            sag = beste.parca_bol(kalan, t, self.v) if sn > 0 else None
            if sag:
                self.duzen.ekle(sag)
                kalan, sayi = sag, sayi + 1
        self.degisti()
        self.klip_goster()
        self.haber(f"Klip {sayi} parçaya bölündü.")

    def dilimleri_dagit(self, _, ad, yerler):
        """Dilimleri ayrı kanallara koyar ve onları sırayla çalan bir desen yazar."""
        x = self.ornekler[ad]
        yerler = ([0] if yerler[0] > ses.HIZ // 20 else []) + yerler
        uclar = [*yerler[1:], x.shape[1]][:EN_COK_DILIM]
        tempo = klip.tempo_bul(x) or self.v["tempo"]
        olcu = self.olcu(False)[1]
        d = beste.desen_ekle(self.v)
        son = 0
        for i, (b, s) in enumerate(zip(yerler, uclar), 1):
            y = x[:, b:s].copy()
            m = min(200, y.shape[1])
            y[:, -m:] *= np.linspace(1, 0, m, dtype=np.float32)
            k = beste.kanal_ekle(self.v, "ornek", {"ses": self.ornek_koy(f"{ad[:34]} {i}", y)}, f"{ad[:20]} {i}")
            t = round((b - yerler[0]) / ses.HIZ * tempo / 60 * 4) * beste.ADIM
            d["nota"][str(k["id"])] = [[t, 0, 60, 100, 0]]
            son = max(son, t + 1)
        d.update(ad=ad[:40], uzun=min(-(-son // olcu) * olcu, beste.OLCU * 64))
        self.degisti()
        self.desen_sec(d["id"])
        self._her_seyi_goster()
        self.sekme.setCurrentIndex(0)
        self.haber(f"{len(uclar)} dilim ayrı kanallarda; sırayla çalan desen açıldı.")

    # --- parçaları sese çevirme ---

    def parcalari_dok(self):
        """Seçili parçaları sese çevirip yerlerine tek klip koyar; asılları susturulmuş olarak durur."""
        l = self.duzen.secim or ([self.klip()] if self.klip() else [])
        if not l:
            self.haber("Önce düzende parça seç: Ctrl ile sürükle ya da Ctrl ile tıkla.")
            return
        v = json.loads(json.dumps(self.v))
        sec = {p["id"] for p in l}
        v["parcalar"] = [p for p in v["parcalar"] if p["id"] in sec]
        for p in v["parcalar"]:
            p["sessiz"] = False
        for z in v["izler"]:
            z.update(sessiz=False, solo=False)
        v["mikser"][0].update(efekt=[], duzey=80, pan=0)  # ana çıkışın efektleri klip çalarken bir kez uygulanır
        b, s, o = min(p["bas"] for p in l), max(p["bas"] + p["uzun"] for p in l), dict(self.ornekler)
        self.haber("Parçalar sese çevriliyor...")
        self.dok_isci.ekle((b, s, sec, self.ornekler), lambda: motor.dok(v, o, aralik=(b, s)))

    def _dokuldu(self, t, x):
        b, s, sec, ornekler = t
        if ornekler is not self.ornekler:
            return  # bu sırada başka proje açılmış
        if np.abs(x).max(initial=0) < 1e-4:
            self.haber("Seçili parçalardan ses çıkmadı.")
            return
        for p in self.v["parcalar"]:
            if p["id"] in sec:
                p["sessiz"] = True
        ad = self.ornek_koy("Sese çevrilen", x)
        self.klip_koy(ad, b, tempo=beste.tempo(self.v, b), giris=0)
        self.haber("Parçalar sese çevrildi. Asılları susturuldu, silinmedi.")

    # --- mikrofon ---

    def mikrofon_ac(self):
        """Kaydı başlatır ya da bitirir. Şarkı bu sırada çalma çizgisinden çalar."""
        if self.kaydeden:
            self._mikrofon_bitir()
            return
        if self.caliyor:
            self.cal()
        self.k_parca, self.k_t0, self.k_calma, self.k_n = [], None, None, 0
        try:
            self.kaydeden = self.mikrofon(self.m_aygit.currentData() or "", self._mikrofon_geldi)
        except ValueError as e:
            self.haber(str(e))
            return
        self.k_bas = float(self.tik if self.sarki else self.konumlar[True])
        self.kip(True)
        self.git(self.k_bas, True)
        self.motor.sonsuz(True)
        self.cal(bos_da=True)
        self.k_olcum = QTimer(self, interval=8, timeout=self._mikrofon_olc)
        self.k_olcum.start()
        self._mikrofon_goster()

    def _mikrofon_geldi(self, x):
        """Başlangıç anı: verinin en erken gelişine göre; geç gelenler ekranın takılmasındandır."""
        self.k_parca.append(x)
        self.k_n += x.shape[1]
        t = time.perf_counter() - self.k_n / self.kaydeden.hiz
        self.k_t0 = t if self.k_t0 is None else min(self.k_t0, t)
        self.m_olcer.yurut(np.abs(x).max(1) if x.shape[1] else np.zeros(2))
        self.m_sure.setText(f"{self.k_n / self.kaydeden.hiz:.1f} sn")

    def _mikrofon_olc(self):
        """Şarkının kulağa geldiği başlangıç anı; ilk iki saniyede ölçülür."""
        gecen = beste.saniye(self.v, self.motor.tik) - beste.saniye(self.v, self.k_bas)
        if gecen > 0.02:
            t = time.perf_counter() - gecen
            self.k_calma = t if self.k_calma is None else min(self.k_calma, t)
        if gecen > 2:
            self.k_olcum.stop()

    def _mikrofon_bitir(self):
        m, self.kaydeden = self.kaydeden, None
        m.kapat()
        self.k_olcum.stop()
        if self.caliyor:
            self.cal()
        self.motor.sonsuz(False)
        self._mikrofon_goster()
        if not self.k_n:
            self.haber("Mikrofondan ses gelmedi. Windows'un gizlilik ayarlarında mikrofona izin verildiğine bak.")
            return
        x = np.concatenate(self.k_parca, 1)
        self.k_parca = []
        if m.hiz != ses.HIZ:
            x = ses.hizlandir(x, m.hiz / ses.HIZ)
        once = max(0.0, (self.k_calma or self.k_t0) - self.k_t0 + self.m_kay.value() / 1000)  # şarkı başlamadan kaydedilen kısım
        if x.shape[1] / ses.HIZ - once < 0.05:
            once = 0.0
        ad = self.ornek_koy("Kayıt", x)
        self.klip_koy(ad, int(self.k_bas), bas=once, tempo=beste.tempo(self.v, self.k_bas))
        if np.abs(x).max() < 1e-3:
            self.haber("Kayıt çok sessiz. Mikrofonun açık ve doğru aygıtın seçili olduğuna bak.")

    def _mikrofon_goster(self):
        ac = bool(self.kaydeden)
        self.m_kaydet.setChecked(ac)
        self.m_kaydet.setText(" Kaydı bitir" if ac else " Kayda başla")
        self.m_aygit.setEnabled(not ac)
        if not ac:
            self.m_sure.setText("")
            self.m_olcer.d = np.zeros(2)
            self.m_olcer.update()

    def _aygitlari_goster(self):
        sec = self.m_aygit.currentData() or next(iter(self._sakli("mikrofon")), "")
        self.m_aygit.clear()
        self.m_aygit.addItem("Windows'un seçtiği", "")
        for ad in self.mikrofon.adlar():
            self.m_aygit.addItem(ad, ad)
        self.m_aygit.setCurrentIndex(max(0, self.m_aygit.findData(sec)))

    # --- Sesler sekmesi ---

    def _sesler_kur(self, Olcer):
        w = _DarSayfa()
        d = QHBoxLayout(w)
        d.setContentsMargins(8, 8, 8, 8)
        d.setSpacing(12)

        def sutun(baslik, oran):
            s = QVBoxLayout()
            s.setSpacing(6)
            s.addWidget(QLabel(baslik, objectName="altbaslik"))
            d.addLayout(s, oran)
            return s

        def dugmeler(s, *l):
            h = QHBoxLayout()
            h.setSpacing(6)
            for ad, simge, ipucu, islev in l:
                b = QPushButton(tema.simge(simge), f" {ad}" if ad else "")
                b.setToolTip(ipucu)
                b.setAccessibleName(ad or ipucu)
                b.clicked.connect(lambda _, f=islev: f())
                w.dugmeler[b] = b.text()
                h.addWidget(b)
            h.addStretch(1)
            s.addLayout(h)
        s = sutun("Bilgisayardaki sesler", 5)
        self.s_model = QFileSystemModel(self)
        self.s_model.setNameFilters(["*" + u for u in (*ses.ACILAN, *COK_KAYITLI)])
        self.s_model.setNameFilterDisables(False)
        self.s_model.setFilter(QDir.AllDirs | QDir.Files | QDir.NoDotAndDotDot)
        a = self.s_agac = QTreeView(objectName="agac")
        self.s_model.directoryLoaded.connect(self._sistemi_gizle)
        a.setHeaderHidden(True)
        a.setDragEnabled(True)
        a.setAccessibleName("Bilgisayardaki sesler")
        a.setToolTip("Tıkla: dinle. Çift tıkla ya da şarkı düzenine sürükle: klip olur.")
        a.clicked.connect(lambda i: self._dosya_sec(self.s_model.filePath(i)))
        a.doubleClicked.connect(lambda i: self._dosya_koy())
        s.addWidget(a, 1)
        dugmeler(s, ("Klasör", "klasor", "Hangi klasör görünsün", self._klasor_sor), ("Düzene koy", "zaman", "Düzene koy: seçili dosyayı çalma çizgisine klip olarak koyar", self._dosya_koy),
                 ("Kanal yap", "adimlar", "Kanal yap: seçili dosyayı çalgı gibi çalınan bir kanal yapar", lambda: self._dosya_koy(True)))
        s = sutun("Projedeki kayıtlar", 4)
        self.s_liste = QListWidget()
        self.s_liste.setAccessibleName("Projedeki kayıtlar")
        self.s_liste.setToolTip("Tıkla: dinle. Çift tıkla: düzene koy.")
        self.s_liste.itemClicked.connect(lambda i: self.dinle(self.ornekler.get(i.text())))
        self.s_liste.itemDoubleClicked.connect(lambda i: self._kayit_isi("klip"))
        s.addWidget(self.s_liste, 1)
        dugmeler(s, ("Düzene koy", "zaman", "Düzene koy: kaydı çalma çizgisine koyar", lambda: self._kayit_isi("klip")), ("Kanal yap", "adimlar", "Kanal yap: kaydı çalgı gibi çalınan bir kanal yapar", lambda: self._kayit_isi("kanal")),
                 ("Düzenle", "dalga", "Dalga düzenleyicide aç", lambda: self._kayit_isi("dalga")), ("", "kalem", "Kaydın adını değiştir", lambda: self._kayit_isi("ad")),
                 ("", "sil", "Kaydı projeden sil", lambda: self._kayit_isi("sil")))
        s = sutun("Mikrofon", 3)
        self.m_aygit, self.m_kaydet = QComboBox(), QPushButton(tema.simge("kayit"), " Kayda başla", checkable=True)
        self.m_aygit.setAccessibleName("Mikrofon")
        self.m_aygit.setMinimumWidth(120)
        self.m_aygit.addItem("Windows'un seçtiği", "")
        self.m_aygit.activated.connect(lambda _: self._sakli("mikrofon", [self.m_aygit.currentData()]))
        s.addWidget(self.m_aygit)
        h = QHBoxLayout()
        self.m_olcer, self.m_sure = Olcer(), QLabel(objectName="ipucu")
        self.m_olcer.setToolTip("Mikrofonun düzeyi. Sağ uç kırmızıysa mikrofonu kıs.")
        self.m_kaydet.setToolTip("Şarkı çalma çizgisinden çalarken mikrofonu kaydeder, sonra düzene klip olarak koyar (Ctrl+Shift+R). Kulaklık tak ki şarkı kayda girmesin.")
        self.m_kaydet.clicked.connect(lambda: (self.mikrofon_ac(), self._mikrofon_goster()))
        for o in (self.m_kaydet, self.m_olcer, self.m_sure):
            h.addWidget(o)
        h.addStretch(1)
        s.addLayout(h)
        h = QHBoxLayout()
        self.m_kay = QSpinBox()
        self.m_kay.setRange(-500, 500)
        self.m_kay.setSuffix(" ms")
        self.m_kay.setButtonSymbols(QSpinBox.NoButtons)
        self.m_kay.setFixedWidth(70)
        self.m_kay.setAccessibleName("Kaydı öne al")
        self.m_kay.setToolTip("Kayıt şarkının gerisinde kalıyorsa artır, önünde gidiyorsa azalt")
        self.m_kay.setValue(next((x for x in self._sakli("mikrofonkay") if type(x) is int), 0))
        self.m_kay.valueChanged.connect(lambda x: self._sakli("mikrofonkay", [x]))
        h.addWidget(QLabel("Kaydı öne al", objectName="ad"))
        h.addWidget(self.m_kay)
        h.addStretch(1)
        s.addLayout(h)
        s.addStretch(1)
        self.s_hazir = False
        return w

    def _sesler_ac(self):
        """Sekme ilk açılınca klasör ve aygıtlar okunur."""
        if not self.s_hazir:
            self.s_hazir = True
            self._klasor_ac(next(iter(self._sakli("sesklasoru")), "") or str(Path.home()))
        if not self.kaydeden:
            self._aygitlari_goster()
        self._sesleri_goster()

    def _sistemi_gizle(self, yol):
        """Programların kendi klasörleri (AppData, noktayla başlayanlar) ses arayanın yolunu uzatmasın."""
        ust = self.s_model.index(yol)
        for i in range(self.s_model.rowCount(ust)):
            ad = self.s_model.fileName(self.s_model.index(i, 0, ust))
            self.s_agac.setRowHidden(i, ust, ad.startswith(".") or ad == "AppData")

    def _klasor_ac(self, yol):
        yol = yol if Path(yol).is_dir() else str(Path.home())
        self.s_model.setRootPath(yol)
        self.s_agac.setModel(self.s_model)
        for i in (1, 2, 3):
            self.s_agac.hideColumn(i)
        self.s_agac.setRootIndex(self.s_model.index(yol))

    def _klasor_sor(self):
        yol = QFileDialog.getExistingDirectory(self, "Ses klasörü", self.s_model.rootPath())
        if yol:
            self._sakli("sesklasoru", [yol])
            self._klasor_ac(yol)

    def _dosya_sec(self, yol):
        if Path(yol).is_file() and Path(yol).suffix.lower() not in COK_KAYITLI:
            self.ses_isci.ekle(yol, lambda: ses.oku(yol)[:, :30 * ses.HIZ])

    def _dosya_koy(self, kanal=False):
        yol = self.s_model.filePath(self.s_agac.currentIndex()) if self.s_hazir else ""
        if not yol or not Path(yol).is_file():
            self.haber("Önce soldan bir ses dosyası seç.")
        elif kanal or Path(yol).suffix.lower() in COK_KAYITLI:
            self.ses_ekle(yol)
        elif ad := self.ses_ac(yol):
            self.dinle(None)
            self.klip_koy(ad)

    def _sesleri_goster(self):
        sec = self.s_liste.currentItem().text() if self.s_liste.currentItem() else None
        self.s_liste.clear()
        self.s_liste.addItems(sorted(self.ornekler, key=lambda ad: [int(x) if x.isdigit() else x.casefold() for x in re.split(r"(\d+)", ad)]))
        for i in self.s_liste.findItems(sec, Qt.MatchExactly) if sec else ():
            self.s_liste.setCurrentItem(i)

    def _kayit_isi(self, ne):
        i = self.s_liste.currentItem()
        if not i or i.text() not in self.ornekler:
            self.haber("Önce listeden bir kayıt seç. Dosya bırakarak ya da mikrofonla kayıt ekleyebilirsin.")
        elif ne == "klip":
            self.dinle(None)
            self.klip_koy(i.text())
        elif ne == "ad":
            self.kayit_adlandir(i.text())
        elif ne == "sil":
            self.kayit_sil(i.text())
        elif ne == "kanal":
            self._kanal_eklendi(beste.kanal_ekle(self.v, "ornek", {"ses": i.text()}, i.text()))
        else:
            self._dalga_penceresi(i.text())
