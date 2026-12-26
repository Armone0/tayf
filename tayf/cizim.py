# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Çizim bölümü. Belge, katman, geçmiş ve dışa aktarma Katman Stüdyosu ile ortaktır."""
from pathlib import Path

from PyQt5.QtCore import QPointF, QRect, Qt, pyqtSignal
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import QFileDialog

import dosya
import tema
from duzen import DuzenStudyo, kutusu
from katman import Katman, birlestir, bos, sekil_katmani, svg, taban


class Cizim(DuzenStudyo):
    """Vektör bölümü: yalnız kalem, şekil ve yazı. Piksel araçları, maske ve seçim stüdyoda kalır."""
    AD, BOLUM, RENK_ADI, CIZIM = "Tulpar", 2, "Çizim rengi", True
    GONDER = (("Akana'daki tahtaya, resim olarak", "tahta", "tahta"),)  # öbürlerine şekiller resme dönmeden, katman olarak gider
    gonderildi = pyqtSignal(int, int, list)
    sayfaya_gonderildi = pyqtSignal(int, int, list)

    def __init__(self):
        super().__init__()
        self._renk_yaz(QColor(tema.VURGU))
        self._arac("kalem")

    def bos_sayfa(self, w=1920, h=1080):
        im = bos(w, h)
        im.fill(Qt.white)
        self.belge_ac(w, h, [Katman("Arka plan", w / 2, h / 2, im)], "Yeni çizim")

    def svg_kaydet(self):
        ilk = Path(self.proje).with_suffix(".svg") if self.proje else Path.home() / "cizim.svg"
        yol, _ = QFileDialog.getSaveFileName(self, "SVG olarak kaydet", str(dosya.bos_ad(ilk)), "SVG (*.svg)")
        if yol:
            self.svg_yaz(yol)

    def svg_yaz(self, yol):
        yol = yol if yol.lower().endswith(".svg") else yol + ".svg"
        self.s.kalem_birak()
        if self._dene("Kaydedilemedi", lambda: dosya.bayt_yaz(yol, svg(self.s.katmanlar, self.s.w, self.s.h).encode())):
            self.bildir(f"✓ Kaydedildi: {Path(yol).name}", Path(yol))

    def gonder(self, sayfaya=False):
        self._bekleyeni_yaz()
        self.s.kalem_birak()
        k, hepsi = [], self.s.katmanlar
        for i, x in enumerate(hepsi):
            t = taban(hepsi, i) if x.kirp else None
            if x.gorunur and (not x.im or t is not None and hepsi[t].vektor) and (t is None or hepsi[t].gorunur):
                k.append(x.kopya())
                k[-1].kilit, k[-1].grup = False, 0  # stüdyoda bunları açacak menü yok
                k[-1].kirp = t is not None and not hepsi[t].im  # tabanı gitmeyen, stüdyoda başka katmana kırpılmasın
        if k:
            (self.sayfaya_gonderildi if sayfaya else self.gonderildi).emit(self.s.w, self.s.h, k)
        else:
            self.statusBar().showMessage("Gönderilecek görünür şekil ya da yazı yok.", 6000)

    def _tek_resim(self):
        """Tahtaya giden resim: arka plan kâğıdı gelmez, yalnız çizimin kapladığı yer."""
        L = [k for k in self.s.katmanlar if k.gorunur]
        if L and L[0].im and L[0].ad == "Arka plan":
            del L[0]
        r = kutusu(L).toAlignedRect().intersected(QRect(0, 0, self.s.w, self.s.h)) if L else QRect()
        if r.isEmpty():
            self.statusBar().showMessage("Gönderilecek görünür şekil ya da yazı yok.", 6000)
            return None
        return birlestir(L, self.s.w, self.s.h).copy(r)

    def ornek_sekil(self):
        w, h = self.s.w, self.s.h
        r = min(w, h) / 4
        return sekil_katmani("Elips", "elips", QPointF(w / 2 - r, h / 2 - r), QPointF(w / 2 + r, h / 2 + r), 4, True, QColor(tema.VURGU))

    def yenilikler(self):
        from egitim import yenilik_cizim
        yenilik_cizim(self)

    def egitim(self):
        from egitim import cizim_egitimi
        cizim_egitimi(self)
