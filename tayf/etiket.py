# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Ülgen'in katman listesinde renk etiketi, kilit ve arama. Etiket Katman.etiket alanında sıra numarasıdır (0: yok);
klasörünki klasör bilgisinin "etiket" alanında durur."""
from PyQt5.QtCore import QPoint, QRectF, Qt
from PyQt5.QtGui import QColor, QIcon, QPainter, QPixmap
from PyQt5.QtWidgets import QLineEdit, QMenu

import tema
from komutara import duz

RENKLER = [("Kırmızı", "#e5484d"), ("Turuncu", "#f0883e"), ("Sarı", "#e8c13a"), ("Yeşil", "#46a758"), ("Mavi", "#3e82f7"), ("Mor", "#9a5cd0"), ("Gri", "#8b9096")]
ARAMA_SINIRI = 9  # bu kadar katmandan sonra arama kutusu kendiliğinden görünür


def oku(v):
    return v if type(v) is int and 0 < v <= len(RENKLER) else 0


def isaretle(r, etiket, kilit):
    """Listedeki küçük resmin soluna renk çubuğunu ve kilidi koyar."""
    if not (etiket or kilit):
        return r
    o, sol = r.devicePixelRatio(), (8 if etiket else 0) + (15 if kilit else 0)
    p = QPixmap(round(r.width() + sol * o), r.height())
    p.setDevicePixelRatio(o)
    p.fill(Qt.transparent)
    c, h = QPainter(p), r.height() / o
    if etiket:
        c.setRenderHint(QPainter.Antialiasing)
        c.setPen(Qt.NoPen)
        c.setBrush(QColor(RENKLER[etiket - 1][1]))
        c.drawRoundedRect(QRectF(0, 1, 4, h - 2), 2, 2)
    if kilit:
        c.drawPixmap(QRectF(sol - 15, (h - 12) / 2, 12, 12), tema._ciz("kilit", tema.YAZI2, 24), QRectF(0, 0, 24, 24))
    c.drawPixmap(sol, 0, r)
    c.end()
    return p


class AramaKutusu(QLineEdit):
    """Esc boşaltır ve kutudan çıkar; boşken başka yere geçilince pencere onu gizleyebilir."""

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.clear()
            self.clearFocus()
        else:
            super().keyPressEvent(e)

    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        self.bosaldi()


class Etiketli:
    """Ülgen penceresine eklenir; liste (self.liste) ve klasörler hazır olmalı."""

    def _etiket_kur(self):
        self.aranan_renk = 0
        k = self.katman_ara = AramaKutusu(placeholderText="Katman ara", clearButtonEnabled=True, visible=False)
        k.setAccessibleName("Katman ara")
        k.bosaldi = self._kutuyu_goster
        k.addAction(tema.simge("ara", tema.YAZI2), QLineEdit.LeadingPosition)
        self.renk_suz = k.addAction(tema.renk_simgesi(None), QLineEdit.TrailingPosition)
        self.renk_suz.setToolTip("Yalnız bu renkte etiketlileri göster")
        self.renk_suz.triggered.connect(lambda: self._renk_menusu(self._renge_gore).exec_(k.mapToGlobal(QPoint(0, k.height()))))
        k.textChanged.connect(lambda _: self._yenile())
        d = self.katman_kart.layout()
        d.insertWidget(d.indexOf(self.liste), k)
        self.liste.setContextMenuPolicy(Qt.CustomContextMenu)
        self.liste.customContextMenuRequested.connect(self._liste_menusu)

    def _renk_menusu(self, islev, menu=None):
        m = menu or QMenu(self)
        m.addAction(tema.renk_simgesi(None), "Etiket yok" if menu else "Bütün renkler", lambda: islev(0))
        for i, (ad, renk) in enumerate(RENKLER, 1):
            m.addAction(tema.renk_simgesi(renk), ad, lambda i=i: islev(i))
        return m

    def _liste_menusu(self, yer):
        if self.liste.itemAt(yer):
            self.etiket_menu.exec_(self.liste.mapToGlobal(yer))

    # --- etiket ve kilit ---

    def _secilenler(self):
        return self.s.birlikte or [k for k in [self.s.katman()] if k]

    def etiketle(self, n):
        self._bekleyeni_yaz()
        if self.s.klasor:
            import klasor  # o da bunu kullanıyor
            klasor.yaz(self.s.katmanlar, self.s.klasor, etiket=n)
        else:
            for k in self._secilenler():
                k.etiket = n
        self.adim()

    def kilitle(self):
        """Seçilenleri kilitler; hepsi kilitliyse açar."""
        self._bekleyeni_yaz()
        L = self._secilenler()
        ac = all(k.kilit for k in L)
        for k in L:
            k.kilit = not ac
        self.adim()

    def _kilitli_mi(self):
        """İş kilitli bir katmanı değiştirecekse söyler."""
        if any(k.kilit for k in self._secilenler()):
            self.statusBar().showMessage("Katman kilitli. Kilidi açmak için Ctrl+Alt+L.", 6000)
            return True
        return False

    # --- arama ---

    def katman_bul(self):
        """Arama kutusunu açar."""
        self.panel_goster("sag", True)
        self.katman_ara.show()
        self.katman_ara.setFocus()
        self.katman_ara.selectAll()

    def _renge_gore(self, n):
        self.aranan_renk = n
        self.renk_suz.setIcon(tema.renk_simgesi(RENKLER[n - 1][1] if n else None))
        self._yenile()

    def _araniyor(self):
        return bool(self.katman_ara.text().strip() or self.aranan_renk)

    def _kutuyu_goster(self):
        self.katman_ara.setVisible(self.katman_ara.hasFocus() or self._araniyor() or len(self.s.katmanlar) >= ARAMA_SINIRI)

    def _suz(self):
        """Aranana uymayan satırları gizler. Klasör, içinde uyan varsa görünür; kendisi uyuyorsa içi de görünür."""
        import klasor
        self._kutuyu_goster()
        aranan, renk = duz(self.katman_ara.text().strip()), self.aranan_renk

        def uyar(ad, etiket):
            return aranan in duz(ad) and (not renk or etiket == renk)
        acik, gorunen = {}, set()
        for i, x in enumerate(self.satirlar):
            if not isinstance(x, int) and uyar(x.ad, x.etiket):
                gorunen.add(i)
        for i, x in enumerate(self.satirlar):
            if isinstance(x, int):
                b = klasor.uyeler(self.s.katmanlar, x)[0].klasor
                acik[x] = i
                if uyar(b["ad"], b.get("etiket", 0)):
                    gorunen |= {i} | {j for j, y in enumerate(self.satirlar) if not isinstance(y, int) and klasor.no(y) == x}
        gorunen |= {acik[klasor.no(self.satirlar[i])] for i in list(gorunen) if not isinstance(self.satirlar[i], int) and klasor.no(self.satirlar[i])}
        for i in range(len(self.satirlar)):
            self.liste.setRowHidden(i, i not in gorunen)
