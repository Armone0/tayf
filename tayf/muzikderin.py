# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Korkut'un derin ses tasarımı yanı: dalga tablosu, üst ses çubukları, FM bağlantısı ve tanelerin yeri; "Kendi sesim" için kayıt seçme."""
import numpy as np
from PyQt5.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QPainter, QPen, QPolygonF
from PyQt5.QtWidgets import QFileDialog, QWidget

import derin
import ses
import tema
from muzikparca import _saydam, _yaz

IPUCU = {"tablo": "1. tablonun kareleri. Sürükleyince yeri değişir.", "topla": "Her çubuk bir üst sesin düzeyi. Üstünde sürükleyerek çiz, sağ tuşla sıfırla.",
         "fm4": "Oklar hangi işlemcinin hangisini titreştirdiğini gösterir. Dolu olanlar duyulur.", "tane": "Tanelerin alındığı kayıt. Tıklayıp sürükleyince yeri değişir."}


class DerinGoster(QWidget):
    """Seçili çalgının resmi; üstünde sürüklenince ilgili ayar değişir."""
    degisti = pyqtSignal(str, object)

    def __init__(self):
        super().__init__()
        self.setFixedHeight(118)
        self.tur, self.a, self.x, self.son = None, {}, None, None
        self.setAccessibleName("Çalgının resmi")

    def yaz(self, tur, ayar, ornekler, renk):
        self.setVisible(tur in IPUCU)
        if tur not in IPUCU:
            return
        if tur != self.tur:
            self.setToolTip(IPUCU[tur])
            self.setCursor(Qt.ArrowCursor if tur == "fm4" else Qt.CrossCursor)
        self.tur, self.a, self.ornekler, self.renk = tur, ayar, ornekler, QColor(renk)
        if tur == "tablo":
            T = derin.tablo_sec(ayar["t1"], ayar, ornekler)
            if T is not self.x:  # kareler yalnız tablo değişince çizime hazırlanır
                self.x = T
                p = np.linspace(0, len(T) - 1, 14)
                i = np.minimum(p.astype(int), len(T) - 2)
                H = T[i, :48] * (1 - (p - i))[:, None] + T[i + 1, :48] * (p - i)[:, None]
                y = (H @ np.exp(2j * np.pi * np.outer(np.arange(1, 49), np.arange(97) / 96))).imag
                self.dalga = y / max(float(np.abs(y).max()), 1e-6)
        elif tur == "tane":
            x = ornekler.get(ayar.get("ses")) if ayar["kay"] == "Kendi sesim" else derin.kaynak(ayar["kay"])
            if x is not self.x or x is None:
                self.x = x
                m = 0 if x is None else x.shape[1] // 200
                self.dalga = np.abs(x[0, :m * 200]).reshape(200, m).max(1) if m else np.zeros(200)
        else:
            self.x = None
        self.update()

    def _alan(self):
        return QRectF(8, 8, self.width() - 16, self.height() - 16)

    def cubuklar(self):
        return list(self.a.get("cubuk") or [100] * derin.CUBUK)

    def _yaz(self, e, sag):
        r, p = self._alan(), e.localPos()
        x, y = min(max((p.x() - r.x()) / r.width(), 0), 1), min(max((r.bottom() - p.y()) / r.height(), 0), 1)
        if self.tur == "tablo":
            self.degisti.emit("t1yer", int(round(100 * y)))
        elif self.tur == "tane":
            self.degisti.emit("yer", int(round(100 * x)))
        elif self.tur == "topla":
            l, i, v = self.cubuklar(), min(int(x * derin.CUBUK), derin.CUBUK - 1), 0 if sag else int(round(100 * y))
            i0, v0 = self.son or (i, v)
            self.son = i, v
            for k in range(min(i, i0), max(i, i0) + 1):
                l[k] = v if i == i0 else int(round(v0 + (v - v0) * (k - i0) / (i - i0)))
            if l != self.cubuklar():
                self.degisti.emit("cubuk", l)

    def mousePressEvent(self, e):
        self.son = None
        if e.button() in (Qt.LeftButton, Qt.RightButton):
            self._yaz(e, e.button() == Qt.RightButton)

    def mouseMoveEvent(self, e):
        if e.buttons() & (Qt.LeftButton | Qt.RightButton):
            self._yaz(e, bool(e.buttons() & Qt.RightButton))

    def paintEvent(self, _):
        c = QPainter(self)
        c.setRenderHint(QPainter.Antialiasing)
        c.setPen(QPen(QColor(tema.gri("#333333")), 1))
        c.setBrush(QColor(tema.gri("#151515")))
        c.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 6, 6)
        if self.tur:
            getattr(self, "_ciz_" + self.tur)(c, self._alan())

    def _ciz_tablo(self, c, r):
        n, secili = len(self.dalga), self.a["t1yer"] / 100 * (len(self.dalga) - 1)
        en, boy = r.width() * 0.72, r.height() * 0.2
        yakin = int(round(secili))
        for i in range(n - 1, -1, -1):  # arkadan öne
            o = i / (n - 1)
            x0, y0 = r.x() + o * (r.width() - en), r.bottom() - boy - o * (r.height() - 2 * boy)
            c.setPen(QPen(self.renk, 2) if i == yakin else QPen(_saydam(self.renk.name(), 80), 1))
            c.drawPolyline(QPolygonF([QPointF(x0 + k / 96 * en, y0 - v * boy) for k, v in enumerate(self.dalga[i].tolist())]))

    def _ciz_topla(self, c, r):
        en = r.width() / derin.CUBUK
        adet = self.a["adet"]
        for i, v in enumerate(self.cubuklar()):
            y = max(2.0, v / 100 * r.height())
            c.fillRect(QRectF(r.x() + i * en + 1, r.bottom() - y, en - 2, y), _saydam(self.renk.name(), 220 if i < adet else 50))

    def _ciz_fm4(self, c, r):
        kim, duyulan = derin.BAGLANTI[self.a["bag"]]
        kat = {}

        def derinlik(i):
            return kat.setdefault(i, 0 if i in duyulan else 1 + max(derinlik(j) for j, l in kim.items() if i in l))
        for i in (1, 2, 3, 4):
            derinlik(i)
        yer, enust = {}, max(kat.values())
        ara = min(30, (r.height() - 22) / max(enust, 1))
        for k in set(kat.values()):
            l = sorted(i for i in kat if kat[i] == k)
            for s, i in enumerate(l):
                yer[i] = QPointF(r.center().x() + (s - (len(l) - 1) / 2) * 62, r.center().y() + (enust / 2 - k) * ara)
        c.setPen(QPen(QColor(tema.KENAR), 1.5))
        for j, l in kim.items():
            for i in l:
                c.drawLine(yer[i], yer[j])
        for i, p in yer.items():
            guc = self.a[f"g{i}"]
            k = QRectF(p.x() - 24, p.y() - 10, 48, 20)
            c.setPen(QPen(self.renk if guc else QColor(tema.KENAR), 1.5))
            c.setBrush(self.renk if i in duyulan and guc else QColor(tema.PANEL))
            c.drawRoundedRect(k, 5, 5)
            _yaz(c, k, f"{i} · {self.a[f'o{i}'] / 100:g}", 11, "#161616" if i in duyulan and guc else "#c8c8c8", Qt.AlignCenter)

    def _ciz_tane(self, c, r):
        a, o = self.a, r.center().y()
        en = r.width() / len(self.dalga)
        for i, v in enumerate(self.dalga.tolist()):
            y = max(1.0, v * r.height() / 2)
            c.fillRect(QRectF(r.x() + i * en, o - y, max(en - 0.4, 0.6), 2 * y), _saydam(self.renk.name(), 130))
        x, d = r.x() + a["yer"] / 100 * r.width(), a["dagil"] / 200 * r.width()
        c.setClipRect(r)
        c.fillRect(QRectF(x - d, r.y(), 2 * d, r.height()), tema.isik(26))
        c.fillRect(QRectF(x - 1, r.y(), 2, r.height()), QColor(tema.YAZI))


class Derinli:
    """Korkut penceresinin derin çalgılarla ilgili işlevleri."""

    def _derin_kur(self, d, satir, kutu):
        self.k_derin = DerinGoster()
        self.k_derin.degisti.connect(self._derinden)
        d.addWidget(self.k_derin)
        self.k_kaynak = kutu
        kutu.menu().aboutToShow.connect(self._kaynak_menusu)
        kutu.setToolTip("Çalgının kullandığı kendi ses kaydın")
        self.k_kaynak_satir = QWidget(objectName="bosluk")
        self.k_kaynak_satir.setLayout(satir("Ses kaydı", kutu))
        d.addWidget(self.k_kaynak_satir)

    def _derin_goster(self):
        k = self.kanal()
        self.k_derin.yaz(k["tur"], k["ayar"], self.ornekler, k["renk"])
        self.k_kaynak_satir.setVisible(derin.kayitli_mi(k["tur"], k["ayar"]))
        self.k_kaynak.setText(k["ayar"].get("ses") or "Seç...")

    def _derinden(self, ad, x):
        self._calgi_yaz(ad, x)
        self.k_paneller[self.kanal()["tur"]].yaz(self.kanal()["ayar"])

    def _kaynak_menusu(self):
        m = self.k_kaynak.menu()
        m.clear()
        m.addAction(tema.simge("klasor"), "Dosyadan aç...", self.kaynak_sor)
        if self.ornekler:
            m.addSeparator()
        for ad in sorted(self.ornekler, key=str.casefold):
            m.addAction(ad, lambda ad=ad: self.kaynak_sec(ad))

    def kaynak_sor(self):
        yol, _ = QFileDialog.getOpenFileName(self, "Ses kaydı aç", "", f"Ses dosyaları ({' '.join('*' + u for u in ses.ACILAN)})")
        ad = yol and self.ses_ac(yol)
        if ad:
            self.kaynak_sec(ad)

    def kaynak_sec(self, ad):
        """Seçili çalgı bu kayıttan beslensin."""
        k = self.kanal()
        k["ayar"]["ses"] = ad
        f = ses.perde(self.ornekler[ad].mean(0)[:3 * ses.HIZ]) if k["tur"] == "tane" else None
        if f:  # kaydın perdesi bulunursa çalgı tuşlarla uyumlu çalar
            k["ayar"]["temel"] = int(round(69 + 12 * np.log2(f / 440)))
        self.degisti()
        self.kanal_goster(True)
