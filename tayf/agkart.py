# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Tulpar'da ağ geçişinin paneldeki kartı ve noktalarının tuvalde düzenlenmesi. Hesabı agrenk.py'de."""
import numpy as np
from PyQt5.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QPen, QPolygonF
from PyQt5.QtWidgets import QColorDialog, QPushButton

import agrenk
import tema
from parcalar import Kaydirici, kart


class AgTuvali:
    """CizimTuvali'ne karışır: kip açıkken seçili şeklin ağ noktaları sürüklenir."""
    ag_secildi, ag_bitti, ag_renk = pyqtSignal(), pyqtSignal(), pyqtSignal()
    ag_kipi, ag_nokta, ag_tut = False, None, False

    def agli(self):
        """Noktaları düzenlenen katman; kip kapalıysa None."""
        k = self.katman() if self.ag_kipi and self.arac == "tasi" else None
        return k if k and k.vektor and k.vektor.get("ag") and not k.kilit else None

    def _tutamaclar(self):
        return (None, {}) if self.agli() else super()._tutamaclar()

    def _ag_bul(self, pos):
        k = self.agli()
        T = k.matris() * self.gorunus()
        uz = [(T.map(QPointF(*n[:2])) - pos).manhattanLength() for n in k.vektor["ag"]["n"]]
        i = int(np.argmin(uz))
        return i if uz[i] < 16 else None

    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton or self.tut or not self.agli():
            super().mousePressEvent(e)
            return
        self.ag_nokta = self._ag_bul(e.localPos())
        self.ag_tut = False if self.ag_nokta is None else e.localPos()
        if self.ag_nokta is None and not self.agli().isabet(self.tuvale(e.localPos()), 2):  # dışarı tıklamak düzenlemeyi bitirir
            self.ag_kipi = False
            super().mousePressEvent(e)
        self.ag_secildi.emit()
        self.update()

    def mouseMoveEvent(self, e):
        k = self.agli()
        if not k or not self.ag_tut:
            super().mouseMoveEvent(e)
            return
        if self.ag_tut is not True and (e.localPos() - self.ag_tut).manhattanLength() < 3:
            return
        self.ag_tut = True
        q = k.matris().inverted()[0].map(self.tuvale(e.localPos()))
        k.vektor["ag"]["n"][self.ag_nokta][:2] = q.x(), q.y()
        self.update()

    def mouseReleaseEvent(self, e):
        if self.ag_tut and e.button() == Qt.LeftButton:
            oynadi, self.ag_tut = self.ag_tut is True, False
            if oynadi:
                self.ag_bitti.emit()
        else:
            super().mouseReleaseEvent(e)

    def mouseDoubleClickEvent(self, e):
        if self.agli() and self._ag_bul(e.localPos()) is not None:
            self.ag_tut = False
            self.ag_renk.emit()
        else:
            super().mouseDoubleClickEvent(e)

    def ag_ciz(self, c, T):
        k = self.agli()
        if not k:
            return
        ag, T = k.vektor["ag"], k.matris() * T
        c.save()
        c.setBrush(Qt.NoBrush)
        u, v = np.linspace(0, ag["en"] - 1, 12 * ag["en"]), np.linspace(0, ag["boy"] - 1, 12 * ag["boy"])
        cizgiler = [*agrenk.deger(ag, u, np.arange(ag["boy"])), *agrenk.deger(ag, np.arange(ag["en"]), v).swapaxes(0, 1)]
        for renk, kalin in (("#80000000", 3), ("#d0ffffff", 1)):
            c.setPen(QPen(QColor(renk), kalin))
            for s in cizgiler:
                c.drawPolyline(QPolygonF([T.map(QPointF(x, y)) for x, y in s[:, :2]]))
        for i, (x, y, renk) in enumerate(ag["n"]):
            q, r = T.map(QPointF(x, y)), 7 if i == self.ag_nokta else 5
            c.setPen(QPen(QColor(tema.VURGU if i == self.ag_nokta else "#ffffff"), 2))
            c.setBrush(QColor(renk))
            c.drawEllipse(QRectF(q.x() - r, q.y() - r, 2 * r, 2 * r))
        c.restore()


class Agli:
    """Cizim'e karışır."""

    def _ag_kur(self):
        d = kart(self.secili_ic, "Ağ geçişi")
        self.ag_kart = d.parentWidget()
        self.secili_ic.insertWidget(self.secili_ic.indexOf(self.vektor_panel) + 1, self.ag_kart)
        self.ag_ekle_d, self.ag_duzenle_d, self.ag_renk_d, self.ag_sil_d = (QPushButton(ad) for ad in ("Ağ geçişi ekle", "Noktaları düzenle", " Noktanın rengi", "Ağı kaldır"))
        self.ag_ekle_d.setToolTip("Şeklin üstüne renk noktaları serer; noktaların renkleri birbirine yumuşak karışır")
        self.ag_duzenle_d.setCheckable(True)
        self.ag_duzenle_d.setToolTip("Noktayı sürükle; rengi için çift tıkla. Şeklin dışına tıklayınca biter.")
        self.ag_en, self.ag_boy = Kaydirici("Sütun", 2, 8, 1, 4, arac=True), Kaydirici("Satır", 2, 8, 1, 4, arac=True)
        self.ag_ekle_d.clicked.connect(lambda: self.ag_ekle())
        self.ag_duzenle_d.clicked.connect(self._ag_kipi)
        self.ag_renk_d.clicked.connect(lambda: self._ag_rengi())
        self.ag_sil_d.clicked.connect(lambda: self._vektor_yaz(ag=None))
        for o, ad in ((self.ag_en, "en"), (self.ag_boy, "boy")):
            o.degisti.connect(lambda v, ad=ad: self._ag_boyutla(ad, int(v)))
        for o in (self.ag_ekle_d, self.ag_duzenle_d, self.ag_renk_d, self.ag_en, self.ag_boy, self.ag_sil_d):
            d.addWidget(o)
        self.s.ag_secildi.connect(self._ag_goster)
        self.s.ag_bitti.connect(self.adim)
        self.s.ag_renk.connect(self._ag_rengi)

    def _ag_goster(self):
        k = self.s.katman() if self.s.w else None
        v = (k and k.vektor) or {}
        ag = v.get("ag")
        if not ag:
            self.s.ag_kipi = False
        if not ag or (self.s.ag_nokta or 0) >= len(ag["n"]) or not self.s.ag_kipi:
            self.s.ag_nokta = None
        self.ag_kart.setVisible(bool(v) and not v.get("sembol") and not v.get("yuzey") and any(y["kapali"] for y in v["yollar"]))
        self.ag_ekle_d.setVisible(not ag)
        for o in (self.ag_duzenle_d, self.ag_renk_d, self.ag_en, self.ag_boy, self.ag_sil_d):
            o.setVisible(bool(ag))
        self.ag_duzenle_d.setChecked(self.s.ag_kipi)
        if ag:
            i = self.s.ag_nokta
            self.vektor_renk["dolgu"][1].setEnabled(False)  # renkler noktalarda
            self.ag_en.yaz(ag["en"])
            self.ag_boy.yaz(ag["boy"])
            self.ag_renk_d.setEnabled(i is not None)
            self.ag_renk_d.setIcon(tema.renk_simgesi(ag["n"][i][2] if i is not None else None))

    def _ag_kipi(self, ac):
        self.s.ag_kipi = ac
        if ac:
            self._arac("tasi")
            self.s.mesaj.emit("Ağ noktasını sürükle, rengi için çift tıkla. Bitince şeklin dışına tıkla.")
        self._ag_goster()
        self.s.update()

    def ag_ekle(self):
        """Şeklin şimdiki rengiyle ya da renk geçişiyle başlar; düz renkte ortaya biraz ışık ve gölge konur ki ağ görünsün."""
        k = self.s.katman()
        v = k.vektor
        g, renk = v.get("gecis"), QColor(v["dolgu"] or self.s.renk)
        if g:
            from katman import gecis_yeri
            a, b = gecis_yeri(v)
            d, son = b - a, QColor(g["renk"])

            def renkler(x, y):
                q = QPointF(x, y) - a
                t = np.hypot(q.x(), q.y()) / max(d.x(), 1e-6) if g["daire"] else QPointF.dotProduct(q, d) / max(QPointF.dotProduct(d, d), 1e-6)
                t = min(max(t, 0), 1)
                return QColor(*(round(p + (r - p) * t) for p, r in zip(renk.getRgb()[:3], son.getRgb()[:3])))
        else:
            def renkler(x, y):
                return renk
        ag = agrenk.yeni(v["w"], v["h"], renkler)
        if not g:
            ag["n"][5][2], ag["n"][10][2] = QColor.fromHslF(max(renk.hslHueF(), 0), renk.hslSaturationF(), min(renk.lightnessF() + 0.22, 0.95)).name(), renk.darker(150).name()
        v["dolgu"] = v["dolgu"] or renk.name()
        v["ag"] = ag
        v.pop("gecis", None)
        self.s.ag_nokta = 5
        self.s.ag_kipi = True
        self.adim()
        self._ag_kipi(True)

    def _ag_boyutla(self, ad, n):
        v = self.s.katman().vektor
        if v.get("ag") and v["ag"][ad] != n:
            v["ag"] = agrenk.boyutla(v["ag"], **{"en": v["ag"]["en"], "boy": v["ag"]["boy"], ad: n})
            self.s.ag_nokta = None
            self.s.update()
            self.bekle.start()
            self._ag_goster()

    def _ag_rengi(self):
        k, i = self.s.katman(), self.s.ag_nokta
        if i is None:
            return
        r = QColorDialog.getColor(QColor(k.vektor["ag"]["n"][i][2]), self, "Noktanın rengi")
        if r.isValid():
            k.vektor["ag"]["n"][i][2] = r.name()
            self.adim()
