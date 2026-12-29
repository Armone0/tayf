# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Ulukayın ve Umay'da sunum: sayfalar sırayla tam ekran gösterilir, geçişler ve Umay'ın giriş hareketleri oynar. İkinci ekran varsa sunum
orada açılır, bu ekranda notlar, sıradaki sayfa ve süre durur. Belgeyi değiştirmez."""
import time

from PyQt5.QtCore import QRectF, Qt, QTime, QTimer
from PyQt5.QtGui import QColor, QFont, QPainter, QPixmap
from PyQt5.QtWidgets import QApplication, QDialog, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QSizePolicy, QVBoxLayout

import dil
import hareket as H
from sayfa import sayfada
from tahtasunum import ARKA, Sunum
from tasarimhareket import Sayfa_

SONSUZ = 1e6  # sayfa konuşmacıyı bekler, çıkış hareketi oynamaz


class Slayt(Sunum):
    IPUCU = Sunum.IPUCU + ", notun için N"

    def __init__(self, ebeveyn, belge, no=0):
        super().__init__(ebeveyn, belge["sayfalar"], None, no)
        self.belge, self.gecis = belge, H.GECISLER[belge["bilgi"].get("gecis", 0)]
        self.notlar = [*(belge.get("notlar") or []), *[""] * len(self.sayfalar)]
        self.bellek, self.eski, self.yon, self.not_acik, self.sunucu = {}, None, 1, False, None  # eski: geçişte giden sayfanın resmi
        self.bas = time.monotonic()  # sayfanın açıldığı an
        self.film = QTimer(self, interval=16, timeout=self._oynat)
        ekranlar, burasi = QApplication.screens(), ebeveyn.window().windowHandle() and ebeveyn.window().windowHandle().screen()
        oteki = next((e for e in ekranlar if e is not burasi), None) if burasi else None
        if oteki:
            self.setGeometry(oteki.geometry())
            self.sunucu = Sunucu(self)
            self.sunucu.setGeometry(burasi.availableGeometry().adjusted(60, 60, -60, -60))
        self.film.start()

    def showEvent(self, e):
        super().showEvent(e)
        if self.sunucu:
            self.sunucu.goster()
            self.sunucu.show()

    # --- resimler ---

    def _oran(self):
        b = self.belge["bilgi"]
        return min(self.width() / b["w"], self.height() / b["h"]) * self.devicePixelRatioF()

    def oynatan(self, i):
        """i. sayfanın hareketli resmi; açık olan ve iki yanı bellekte durur."""
        anahtar = i, round(self._oran(), 6)
        if anahtar not in self.bellek:
            self.bellek = {a: s for a, s in self.bellek.items() if abs(a[0] - i) < 2 and a[1] == anahtar[1]}
            b = self.belge["bilgi"]
            s = self.bellek[anahtar] = Sayfa_(sayfada(self.belge, i), b["w"], b["h"], SONSUZ, max(anahtar[1], 1e-3))
            d = [x[0] for x in s.birim]
            s.giris = max((h["bas"] + h["sure"] for h in d if h["giris"]), default=0.0) + 0.01  # yuvarlama payı: giriş tam bitsin
            s.surer = any(h["surekli"] for h in d)
        return self.bellek[anahtar]

    def _sayfa(self):
        t, s, dpr = time.monotonic() - self.bas, self.oynatan(self.no), self.devicePixelRatioF()
        im = s.resim(t if s.surer else min(t, s.giris))
        p = QPixmap(self.size() * dpr)
        p.fill(QColor(ARKA))
        c = QPainter(p)
        x, y = (p.width() - im.width()) // 2, (p.height() - im.height()) // 2
        c.setClipRect(x, y, im.width(), im.height())
        u = t / H.GECIS_SURE
        if not self.eski or u >= 1:
            c.drawImage(x, y, im)
        elif self.gecis == "Solma":
            c.drawImage(x, y, self.eski)
            c.setOpacity(u)
            c.drawImage(x, y, im)
        else:
            kay = round((1 - u) ** 3 * im.width()) * self.yon
            c.drawImage(x + kay - self.yon * im.width(), y, self.eski)
            c.drawImage(x + kay, y, im)
        c.end()
        p.setDevicePixelRatio(dpr)
        return p

    def _oynat(self):
        t, s = time.monotonic() - self.bas, self.oynatan(self.no)
        if t > H.GECIS_SURE:
            self.eski = None
        if t > max(s.giris, H.GECIS_SURE) and not s.surer:
            self.film.stop()
        self.update()

    def git(self, no):
        no = min(max(no, 0), len(self.sayfalar) - 1)
        if no != self.no:
            s = self.oynatan(self.no)
            self.eski = None if self.gecis == "Yok" else s.resim(time.monotonic() - self.bas if s.surer else s.giris)
            self.yon, ileri = (1 if no > self.no else -1), no > self.no
            self.bas = time.monotonic()
            super().git(no)
            if not ileri:  # geri dönünce girişler baştan oynamaz
                self.bas -= max(self.oynatan(no).giris, 0) if self.gecis == "Yok" else 0
            self.film.start()
        else:
            super().git(no)
        if self.sunucu:
            self.sunucu.goster()

    # --- not ve tuşlar ---

    def paintEvent(self, e):
        super().paintEvent(e)
        metin = self.notlar[self.no].strip()
        if self.not_acik:
            c = QPainter(self)
            f = QFont(self.font())
            f.setPixelSize(max(18, self.height() // 40))
            c.setFont(f)
            en = min(self.width() - 80, 1200)
            r = QRectF(c.boundingRect(QRectF(0, 0, en, self.height() * 0.45), Qt.TextWordWrap, metin or dil.c("Bu sayfanın notu yok.")))
            r = QRectF((self.width() - en) / 2, self.height() - r.height() - 90, en, r.height())
            c.fillRect(r.adjusted(-20, -14, 20, 14), QColor(0, 0, 0, 205))
            c.setPen(QColor("#ffffff"))
            c.drawText(r, Qt.TextWordWrap, metin or dil.c("Bu sayfanın notu yok."))

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_N:
            self.not_acik = not self.not_acik
            self.update()
        else:
            super().keyPressEvent(e)

    def done(self, r):
        self.film.stop()
        self.bellek, self.eski = {}, None
        super().done(r)


class Sunucu(QDialog):
    """Konuşmacının ekranı: açık sayfa, sıradaki, notlar, geçen süre ve saat."""

    def __init__(self, slayt):
        super().__init__(slayt)
        self.slayt, self.t0 = slayt, time.monotonic()
        self.setWindowTitle("Sunucu ekranı")
        self.acik, self.sonraki, self.sure, self.no = (QLabel(alignment=Qt.AlignCenter) for _ in range(4))
        for o in (self.acik, self.sonraki):
            o.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)  # resim pencereyi büyütmesin
        self.metin = QPlainTextEdit(readOnly=True, focusPolicy=Qt.NoFocus)
        self.metin.setAccessibleName("Bu sayfanın notu")
        self.metin.setStyleSheet("font-size: 20px;")
        self.sure.setStyleSheet("font-size: 26px;")
        d, ust, alt, sag = QVBoxLayout(self), QHBoxLayout(), QHBoxLayout(), QVBoxLayout()
        ust.addWidget(self.acik, 3)
        sag.addWidget(QLabel("Sıradaki", objectName="altbaslik"))
        sag.addWidget(self.sonraki, 1)
        sag.addWidget(self.sure)
        ust.addLayout(sag, 2)
        d.addLayout(ust, 3)
        d.addWidget(QLabel("Not", objectName="altbaslik"))
        d.addWidget(self.metin, 2)
        for ad, is_ in (("Önceki", lambda: slayt.git(slayt.no - 1)), ("Sonraki", lambda: slayt.git(slayt.no + 1)), ("Sunumu bitir", slayt.reject)):
            b = QPushButton(ad, autoDefault=False, focusPolicy=Qt.NoFocus)
            b.clicked.connect(lambda _, f=is_: f())
            alt.addWidget(b)
        alt.insertWidget(1, self.no, 1)
        d.addLayout(alt)
        self.saat = QTimer(self, interval=1000, timeout=self._saat)
        self.saat.start()
        self._saat()

    def _saat(self):
        s = int(time.monotonic() - self.t0)
        self.sure.setText(f"{s // 3600:02d}:{s // 60 % 60:02d}:{s % 60:02d}   ·   {QTime.currentTime().toString('HH:mm')}")

    def goster(self):
        s, n = self.slayt, len(self.slayt.sayfalar)
        for o, i in ((self.acik, s.no), (self.sonraki, s.no + 1)):
            if i < n:
                a = s.oynatan(i)
                k = self.devicePixelRatioF()
                p = QPixmap.fromImage(a.resim(a.giris)).scaled(round(max(o.width(), 200) * k), round(max(o.height(), 150) * k), Qt.KeepAspectRatio, Qt.SmoothTransformation)
                p.setDevicePixelRatio(k)
                o.setPixmap(p)
            else:
                o.setText("Son sayfa")
        self.no.setText(f"{s.no + 1} / {n}")
        self.metin.setPlainText(s.notlar[s.no] or dil.c("Bu sayfanın notu yok."))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        QTimer.singleShot(0, self.goster)

    def keyPressEvent(self, e):
        self.slayt.keyPressEvent(e)

    def reject(self):  # Esc ve çarpı sunumu bitirir
        self.slayt.reject()
