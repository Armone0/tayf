# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Dersler penceresi: solda kurslar ve dersler, sağda dersin yazısı. "Uygulamada yap" dersi kendi fotoğrafıyla modülün üstünde yaptırır."""
import copy
import json
import shutil
from pathlib import Path

import numpy as np
from PIL import Image
from PyQt5.QtCore import QPoint, QPointF, QRectF, QSize, Qt
from PyQt5.QtGui import QColor, QFont, QPainter, QPen, QPixmap
from PyQt5.QtWidgets import QDialog, QFrame, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton, QScrollArea, QVBoxLayout, QWidget

import dil
import dosya
import islem
import tema
from ayzitders import FOTOLAR, KURSLAR
from egitim import Egitim
from parcalar import Egri, Histogram, qresim

KLASOR = Path(__file__).parent / "ders_foto"
EN = 620  # yazı sütunu; daha genişte satırlar okunmaz oluyor


def ayarlar(d):
    """Derste yazılan kısa ayarları tam ayara çevirir. egri: yalnız bütün renklerin eğrisi. kirp: yalnız değişenler."""
    p = {**islem.varsayilan(), **copy.deepcopy(d)}
    p["kirp"] = {**islem.varsayilan()["kirp"], **d.get("kirp", {})}
    if "egri" in d:
        p["egri"] = {**islem.varsayilan()["egri"], "rgb": copy.deepcopy(d["egri"])}
    return p


class Karsi(QWidget):
    """Aynı yerin iki hâli; ortadaki çizgi fareyle ya da ok tuşlarıyla kayar."""

    def __init__(self, once, sonra):
        super().__init__()
        self.resimler, self.yer = (once, sonra), 0.5
        self.setFixedSize(EN, round(EN * once[1].height() / once[1].width()))
        self.setCursor(Qt.SplitHCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName(f"Karşılaştırma: solda {once[0]}, sağda {sonra[0]}")
        self.setToolTip("Çizgiyi sürükle")

    def _tasi(self, yer):
        self.yer = min(max(yer, 0), 1)
        self.update()

    def mousePressEvent(self, e):
        self._tasi(e.localPos().x() / self.width())

    mouseMoveEvent = mousePressEvent

    def keyPressEvent(self, e):
        yon = {Qt.Key_Left: -0.05, Qt.Key_Right: 0.05}.get(e.key())
        self._tasi(self.yer + yon) if yon else super().keyPressEvent(e)

    def paintEvent(self, _):
        c = QPainter(self)
        c.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        x, tam = self.yer * self.width(), QRectF(self.rect())
        for (ad, im), alan, sag in zip(self.resimler, (QRectF(0, 0, x, tam.height()), QRectF(x, 0, tam.width() - x, tam.height())), (False, True)):
            ad = dil.c(ad)
            c.save()
            c.setClipRect(alan)
            c.drawImage(tam, im)
            en = c.fontMetrics().horizontalAdvance(ad) + 18
            k = QRectF(tam.width() - en - 10 if sag else 10, 10, en, 24)
            c.setPen(Qt.NoPen)
            c.setBrush(QColor(0, 0, 0, 150))
            c.drawRoundedRect(k, 6, 6)
            c.setPen(Qt.white)
            c.drawText(k, Qt.AlignCenter, ad)
            c.restore()
        c.setPen(QPen(Qt.white, 2))
        c.drawLine(QPointF(x, 0), QPointF(x, tam.height()))
        c.setBrush(QColor(tema.VURGU) if self.hasFocus() else Qt.white)
        c.drawEllipse(QPointF(x, tam.height() / 2), 7, 7)


class Uygulama(Egitim):
    """Panele ve şeride bakan adımlarda kutu fotoğrafın sol altında durur: ayar değişirken güneş ve gökyüzü görünsün."""

    def _yerles(self, acik):
        t = self.pencere.tuval
        yer = t.mapTo(self.pencere, QPoint(16, t.height() - self.height() - 16))
        altta = bool(acik) and acik[0].top() >= yer.y() + self.height()  # şeride bakan adım: kutu fotoğrafları örtmesin
        if not acik or not altta and acik[0].left() < yer.x() + self.width():
            super()._yerles(acik)
        elif self.pos() != yer:
            self.move(yer)


class DersPenceresi(QDialog):
    """P: ana pencere (uygulama.Pencere)."""

    def __init__(self, P):
        super().__init__(P)
        self.P, self.donus, self.resimler, self.kaynaklar = P, None, {}, {}
        self.dersler = [d for k in KURSLAR for d in k.dersler]
        try:
            self.biten = set(json.loads(P.ayar.value("ders_biten", "[]")))
        except (ValueError, TypeError):
            self.biten = set()
        self.setWindowTitle("Ayzıt dersleri")
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        self.setMinimumSize(920, 480)
        self.resize(960, 720)
        d = QHBoxLayout(self)
        d.setContentsMargins(0, 0, 0, 0)
        d.setSpacing(0)
        sol = QWidget(objectName="ayarsol")
        sol.setAttribute(Qt.WA_StyledBackground)
        sol.setFixedWidth(250)
        k = QVBoxLayout(sol)
        k.setContentsMargins(10, 14, 10, 14)
        k.setSpacing(10)
        self.liste = QListWidget()
        self.liste.setAccessibleName("Dersler")
        self.liste.setIconSize(QSize(16, 16))
        self.liste.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.ogeler = []
        for kurs in KURSLAR:
            b = QListWidgetItem(kurs.ad)
            b.setFlags(Qt.NoItemFlags)
            f = QFont(self.font())
            f.setBold(True)
            b.setFont(f)
            b.setForeground(QColor(tema.YAZI3))
            self.liste.addItem(b)
            for ders in kurs.dersler:
                o = QListWidgetItem(ders.ad)
                o.setData(Qt.UserRole, len(self.ogeler))
                self.liste.addItem(o)
                self.ogeler.append(o)
        self.durum = QLabel(objectName="aciklama")
        k.addWidget(self.liste, 1)
        k.addWidget(self.durum, 0, Qt.AlignCenter)
        d.addWidget(sol)
        s = QVBoxLayout()
        s.setContentsMargins(0, 0, 0, 14)
        s.setSpacing(12)
        self.kay = QScrollArea(widgetResizable=True)
        self.kay.setFrameShape(QFrame.NoFrame)
        self.kay.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        s.addWidget(self.kay, 1)
        alt = QHBoxLayout()
        alt.setContentsMargins(28, 0, 28, 0)
        alt.setSpacing(8)
        self.onceki, self.sonraki = QPushButton("Önceki ders"), QPushButton("Sonraki ders")
        self.yap = QPushButton("Uygulamada yap", objectName="ana")
        self.yap.setToolTip("Dersi hazır bir fotoğrafla, adım adım yaptırır. Kendi fotoğrafın değişmez")
        self.onceki.clicked.connect(lambda: self.sec(self.no - 1))
        self.sonraki.clicked.connect(lambda: self.sec(self.no + 1))
        self.yap.clicked.connect(self.basla)
        alt.addWidget(self.onceki)
        alt.addWidget(self.sonraki)
        alt.addStretch(1)
        alt.addWidget(self.yap)
        s.addLayout(alt)
        d.addLayout(s, 1)
        for b in self.findChildren(QPushButton):
            b.setAutoDefault(False)
        self._isaretle()
        self.liste.currentItemChanged.connect(lambda o, _: self._goster(o.data(Qt.UserRole)))
        self.sec(next((i for i, x in enumerate(self.dersler) if x.kod not in self.biten), 0))  # kaldığı yer

    def sec(self, i):
        self.liste.setCurrentItem(self.ogeler[i])

    def _isaretle(self):
        for o, ders in zip(self.ogeler, self.dersler):
            bitti = ders.kod in self.biten
            o.setIcon(tema.simge("tik" if bitti else "kitap", tema.VURGU if bitti else tema.YAZI3))
            o.setToolTip("Bitti" if bitti else f"{ders.dakika} dakika")
        self.durum.setText(f"{sum(x.kod in self.biten for x in self.dersler)} / {len(self.dersler)} ders bitti")

    # --- dersin yazısı ---

    def _goster(self, i):
        self.no, ders = i, self.dersler[i]
        ic = QWidget()
        d = QVBoxLayout(ic)
        d.setContentsMargins(28, 24, 28, 12)
        d.setSpacing(12)
        d.addWidget(QLabel(ders.ad, objectName="dersbaslik"))
        d.addWidget(self._yazi(ders.ozet, "dersozet"))
        for parca in ders.icerik:
            d.addWidget(self._yazi(parca, "dersyazi") if isinstance(parca, str) else getattr(self, f"_{parca[0]}")(*parca[1:]))
        d.addStretch(1)
        self.kay.setWidget(ic)
        self.kay.verticalScrollBar().setValue(0)
        self.onceki.setEnabled(i > 0)
        self.sonraki.setEnabled(i < len(self.dersler) - 1)
        self.yap.setText("Yeniden yap" if ders.kod in self.biten else "Uygulamada yap")

    @staticmethod
    def _yazi(metin, ad):
        w = QLabel(metin, objectName=ad, wordWrap=True)
        w.setTextFormat(Qt.RichText)
        w.setTextInteractionFlags(Qt.TextSelectableByMouse)
        w.setIndent(0)
        w.setFixedWidth(EN)
        w.ensurePolished()
        w.setFixedHeight(w.heightForWidth(EN))  # kaydırma alanı dar hesaplayınca yazılar birbirine yapışıyordu
        return w

    def _baslik(self, metin):
        return self._yazi(metin, "dersara")

    def _ipucu(self, metin):
        return self._yazi(metin, "dersipucu")

    def _alt(self, w, metin):
        k, y = QWidget(), self._yazi(metin, "aciklama")
        k.setFixedWidth(EN)
        d = QVBoxLayout(k)
        d.setContentsMargins(0, 4, 0, 4)
        d.setSpacing(6)
        d.addWidget(w)
        d.addWidget(y)
        k.setFixedHeight(d.sizeHint().height())
        return k

    def _resim(self, ayar):
        """Dersin fotoğrafının bu ayarlarla hâli; bir kez hesaplanır. Ayar olmayan anahtarlar: foto (başka fotoğraf),
        yakin (sonucun gösterilecek parçası, 0..1), maskelerde bul: Gökyüzü."""
        ayar = {"foto": self.dersler[self.no].foto, **ayar}
        ad = json.dumps(ayar, sort_keys=True)
        if ad not in self.resimler:
            foto, yakin = ayar.pop("foto"), ayar.pop("yakin", None)
            if foto not in self.kaynaklar:
                with Image.open(KLASOR / FOTOLAR[foto]) as im:
                    self.kaynaklar[foto] = np.asarray(im.convert("RGB"))
            a = self.kaynaklar[foto]
            p = ayarlar(ayar)
            for m in p["maskeler"]:
                if m.pop("bul", None):
                    m.update(islem.resim_maskesi("Gökyüzü", islem.gokyuzu_bul(a)), ayar=m["ayar"], birles=m["birles"])
            a = islem.sekiz_bit(islem.isle(a if yakin else islem.kucult(a, 2 * EN), p))
            if yakin:
                h, w = a.shape[:2]
                a = a[round(yakin[1] * h):round(yakin[3] * h), round(yakin[0] * w):round(yakin[2] * w)].copy()
            self.resimler[ad] = a
        return self.resimler[ad]

    def _karsi(self, once, sonra, metin):
        return self._alt(Karsi(*((ad, qresim(self._resim(a))) for ad, a in (once, sonra))), metin)

    def _yanyana(self, ogeler, kur, pay=None):
        """Adlı parçaları sütunlara dizer. kur(öge, en, düzen) sütunu doldurur; pay: enlerin oranı, yoksa eşit."""
        k, ara = QWidget(), 12
        s = QHBoxLayout(k)
        s.setContentsMargins(0, 0, 0, 0)
        s.setSpacing(ara)
        pay = pay or [1] * len(ogeler)
        for (ad, x), n in zip(ogeler, pay):
            en = int((EN - ara * (len(ogeler) - 1)) * n / sum(pay))
            d = QVBoxLayout()
            d.setSpacing(4)
            kur(x, en, d)
            d.addWidget(QLabel(ad, objectName="altbaslik"), 0, Qt.AlignCenter)
            s.addLayout(d)
        return k

    def _kare(self, ayar, en, d):
        r, o = QLabel(), self.devicePixelRatioF()
        im = qresim(self._resim(ayar)).scaledToWidth(round(en * o), Qt.SmoothTransformation)
        im.setDevicePixelRatio(o)
        r.setPixmap(QPixmap.fromImage(im))
        d.addWidget(r)

    def _resimler(self, *p):
        oran = [a.shape[1] / a.shape[0] for a in (self._resim(ayar) for _, ayar in p[:-1])]
        return self._alt(self._yanyana(p[:-1], self._kare, oran), p[-1])

    def _dagilim(self, *p):
        def kur(ayar, en, d):
            self._kare(ayar, en, d)
            h = Histogram()
            h.setFixedWidth(en)
            h.goster(self._resim(ayar))
            d.addWidget(h)
        return self._alt(self._yanyana(p[:-1], kur), p[-1])

    def _egri(self, *p):
        def kur(noktalar, en, d):
            e = Egri()
            e.setFixedSize(en, en)
            e.setToolTip("")
            e.setAttribute(Qt.WA_TransparentForMouseEvents)
            e.ayarla(noktalar, "rgb")
            d.addWidget(e)
        return self._alt(self._yanyana(p[:-1], kur), p[-1])

    # --- uygulama ---

    def _yer(self):
        return self.P._ornek().parent / "dersler"

    def _hazirla(self):
        """Ders fotoğraflarını yazılabilir bir klasöre koyar; önceki derslerden kalan ayarlar silinir."""
        yer = self._yer()
        yer.mkdir(parents=True, exist_ok=True)
        for ad in FOTOLAR.values():
            if not (yer / ad).exists() or (yer / ad).stat().st_size != (KLASOR / ad).stat().st_size:
                shutil.copyfile(KLASOR / ad, yer / ad)
            dosya.ayar_yolu(yer / ad).unlink(missing_ok=True)
        return yer / FOTOLAR[self.dersler[self.no].foto]

    def basla(self):
        """Pencere çekilir, dersin fotoğrafı açılır; adımlar bitince ya da atlanınca pencere geri gelir."""
        P = self.P
        if P.yol and P.yol.parent != self._yer():
            self.donus = P.yol
        self.hide()
        P._egitim_baslat(self._adimlar, self._hazirla())

    def _adimlar(self, P):
        ders = self.dersler[self.no]
        for e in (P.e_patlama, P.e_bolme, P.e_once):  # önceki dersten açık kalmasın
            if e.isChecked():
                e.trigger()
        e = Uygulama(P, ders.adimlar(P), lambda: self._bitti(ders))
        e.atla.clicked.connect(self._geri_gel)

    def _bitti(self, ders):
        self.biten.add(ders.kod)
        self.P.ayar.setValue("ders_biten", json.dumps(sorted(self.biten)))
        self._isaretle()
        if self.no + 1 < len(self.dersler):
            self.sec(self.no + 1)
        else:
            self._goster(self.no)
        self._geri_gel()

    def _geri_gel(self):
        self.show()
        self.raise_()
        self.activateWindow()

    def closeEvent(self, e):
        """Derslerden önce açık olan fotoğrafa döner."""
        if self.donus and self.donus.exists() and self.P.yol and self.P.yol.parent == self._yer():
            self.P.konum_ac(self.donus)
        super().closeEvent(e)
