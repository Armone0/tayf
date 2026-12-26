# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Mergen'de birkaç tıklamada biten işler: çokgen, eğri ve seçileni tuvalde serbestçe döndürüp büyütme. Hesabı pikselarac.py'dedir."""
import math

import numpy as np
from PyQt5.QtCore import QLineF, QPointF, QRectF, Qt
from PyQt5.QtGui import QColor, QPen

import piksel as P
import pikselarac as A
from parcalar import VURGU
from pikselkaro import yay

TUTAMACLAR = [(x, y) for x in (-1, 0, 1) for y in (-1, 0, 1) if x or y]


class Donusturme:
    """Tuvalin bir yarısı: pikselciz.Tuval bundan da türer. Süren iş is_ içinde kalır, fare bırakılınca bitmez."""

    def _suren_bas(self, e):
        """Süren işin sonraki tıklaması."""
        s, p = self.is_, self.piksel(e.localPos())
        if s["tur"] == "donustur":
            if e.button() == Qt.LeftButton:
                s["tut"] = self._donus_tut(s, e.localPos())
                s["bas"] = e.localPos(), {k: s[k] for k in ("cx", "cy", "w", "h", "aci")}
        elif e.button() == Qt.MiddleButton:
            return
        elif s["tur"] == "cokgen":
            if e.modifiers() & Qt.ShiftModifier:
                p = P.duz_aci(s["L"][-1], p)
            basta = len(s["L"]) > 2 and QLineF(self.yeri(*s["L"][0]), QPointF(e.localPos())).length() < 9
            if e.button() == Qt.RightButton or p == s["L"][-1] or basta:
                self.bitir()
            else:
                s["L"].append(p)
                self._cokgen(p)
        elif s["tur"] == "egri" and s.get("bukuluyor"):
            self._buk(p)
            self.bitir()

    def bitir(self):
        """Süren çokgeni, eğriyi ya da dönüştürmeyi uygular; öyle bir iş yoksa False."""
        s = self.is_
        if not s or s["tur"] not in ("cokgen", "egri", "donustur"):
            return False
        if s["tur"] == "cokgen":
            self._cokgen(None, True)
        self.is_ = None
        if s["tur"] == "donustur" and s["yeni"]:
            self._tasi_bitir(s, "")
        elif s["tur"] != "donustur" and not np.array_equal(s["im"], self.b.katmanlar[self.i].im):
            self.degisti.emit(yay(self.b, self.i, s["im"]), "")
        self._imlec_bicimi()
        self.durum.emit()
        self.update()
        return True

    def _buk(self, p):
        s = self.is_
        s["yol"].temizle()
        s["yol"].noktalar(A.egri(s["a"], s["b"], p))
        self._boya(s)

    def _cokgen(self, p, kapali=False):
        s = self.is_
        s["yol"].kirik(s["L"] if kapali else [*s["L"], p], kapali, kapali and self.ayar["dolu"])
        self._boya(s)

    # --- serbest dönüştürme ---

    def donustur(self):
        """Seçili piksellerin çevresine tutamaç koyar; seçim yoksa katmandaki çizimin."""
        self.bitir()
        self.vazgec()
        if not self._boyanir():
            return
        im = self.b.katmanlar[self.i].im
        y = self._yuzen_al() if self.b.secim is not None else P.kaldir(im, im[..., 3] > 0)
        if not y or not y.im[..., 3].any():
            self.mesaj.emit("Dönüştürülecek piksel yok.")
            return
        h, w = y.maske.shape
        self.is_ = {"tur": "donustur", "yuzen": y, "yeni": None, "sonuc": None, "cx": y.x + w / 2, "cy": y.y + h / 2, "w": w, "h": h, "aci": 0, "tut": None}
        if self.b.secim is not None:
            self.is_["secim"] = self.b.secim
        self.setFocus()
        self.durum.emit()
        self.update()

    def _donus_yeri(self, s, hx, hy):
        """Tutamacın pencerede durduğu yer; hx, hy: -1, 0, 1."""
        r, d = math.radians(s["aci"]), self.devicePixelRatioF()
        x, y = hx * s["w"] / 2, hy * s["h"] / 2
        X, Y = s["cx"] + x * math.cos(r) - y * math.sin(r), s["cy"] + x * math.sin(r) + y * math.cos(r)
        return QPointF((self.kay[0] + X * self.n) / d, (self.kay[1] + Y * self.n) / d)

    def _donus_ic(self, s, pos):
        """Pencere yeri -> parçanın kendi ekseninde, ortasına göre piksel."""
        d, r = self.devicePixelRatioF(), math.radians(s["aci"])
        x, y = (pos.x() * d - self.kay[0]) / self.n - s["cx"], (pos.y() * d - self.kay[1]) / self.n - s["cy"]
        return x * math.cos(r) + y * math.sin(r), y * math.cos(r) - x * math.sin(r)

    def _donus_tut(self, s, pos):
        """(hx, hy) tutamacı, "tasi" ya da "don"."""
        uzak, k = min((QLineF(self._donus_yeri(s, *q), QPointF(pos)).length(), q) for q in TUTAMACLAR)
        if uzak <= 9:
            return k
        x, y = self._donus_ic(s, pos)
        return "tasi" if abs(x) <= abs(s["w"]) / 2 and abs(y) <= abs(s["h"]) / 2 else "don"

    def _donus_surukle(self, s, e):
        tut, shift, pos = s["tut"], e.modifiers() & Qt.ShiftModifier, e.localPos()
        if tut is None:
            k = self._donus_tut(s, pos)
            self.setCursor(Qt.SizeAllCursor if k == "tasi" else Qt.PointingHandCursor if k == "don" else Qt.CrossCursor)
            return
        bas, ilk = s["bas"]
        if tut == "tasi":
            d, f = self.devicePixelRatioF(), pos - bas
            s["cx"], s["cy"] = ilk["cx"] + round(f.x() * d / self.n), ilk["cy"] + round(f.y() * d / self.n)
        elif tut == "don":
            o = self._donus_yeri(ilk, 0, 0)
            aci = ilk["aci"] + math.degrees(math.atan2(pos.y() - o.y(), pos.x() - o.x()) - math.atan2(bas.y() - o.y(), bas.x() - o.x()))
            s["aci"] = (round(aci / 15) * 15 if shift else round(aci)) % 360
        else:
            (hx, hy), m, r = tut, self._donus_ic(ilk, pos), math.radians(ilk["aci"])
            w = (round(m[0] * hx + ilk["w"] / 2) or 1) if hx else ilk["w"]
            h = (round(m[1] * hy + ilk["h"] / 2) or 1) if hy else ilk["h"]
            if shift and hx and hy:
                o = max(abs(w / ilk["w"]), abs(h / ilk["h"]))
                w, h = ((round(abs(u) * o) or 1) * (1 if v > 0 else -1) for u, v in ((ilk["w"], w), (ilk["h"], h)))
            w, h = (min(max(v, -2 * P.EN_COK), 2 * P.EN_COK) for v in (w, h))
            x, y = hx * (w - ilk["w"]) / 2, hy * (h - ilk["h"]) / 2  # karşı kenar yerinde kalır
            s["w"], s["h"] = w, h
            s["cx"], s["cy"] = ilk["cx"] + x * math.cos(r) - y * math.sin(r), ilk["cy"] + x * math.sin(r) + y * math.cos(r)
        s["yeni"] = A.donustur(s["yuzen"], *(s[k] for k in ("cx", "cy", "w", "h", "aci")))
        s["sonuc"] = s["yeni"].oturt()
        if self.b.secim is not None:
            s["secim"] = s["sonuc"][1]
        self._tazele((0, 0, self.b.en, self.b.boy), {self.i: s["sonuc"][0]})
        self.durum.emit()

    def _donus_ciz(self, c):
        s = self.is_
        k = [self._donus_yeri(s, *q) for q in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        c.setBrush(Qt.NoBrush)
        for renk, en in ((QColor("#000000"), 3), (VURGU, 1.5)):
            c.setPen(QPen(renk, en))
            c.drawPolygon(*k)
        c.setPen(QPen(QColor("#000000"), 1))
        for q in TUTAMACLAR:
            q = self._donus_yeri(s, *q)
            c.fillRect(QRectF(q.x() - 4, q.y() - 4, 8, 8), VURGU)
            c.drawRect(QRectF(q.x() - 4, q.y() - 4, 8, 8))
