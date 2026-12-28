# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Umay'ın Mockup bölümü: açık sayfa ürünlerin üstünde küçük küçük görünür, tıklanan ürün Mockup penceresinde açılır."""
from pathlib import Path

from PyQt5.QtCore import QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QImage, QPixmap

import mockup
import tema
from mockuppencere import KUCUK, ayarlari_oku, tasarim_dizisi, urun_resmi
from parcalar import Isci
from sayfa import sayfada
from tasarimparca import Izgara, Kutucuk, ciz

EN, BOY = 128, 96


class MockupBolumu:
    """Tasarim penceresinin Mockup bölümü. Pencereyi uygulama açar, çünkü sonucu Ülgen kaydeder."""
    mockup_istendi = pyqtSignal(QImage, str, str)  # sayfanın resmi, adı, ürün ("": son kullanılan)
    mockup_isci = None

    def _mockup_bolumu(self, d):
        self._baslik(d, "Mockup", "Açık sayfan ürünlerin üstünde. Birine tıkla; yerini, boyunu ve ürünün rengini ayarla, resim olarak kaydet.")
        self.mockup_resim = {}
        self.mockup_isci = Isci(self, False)
        self.mockup_isci.bitti.connect(self._mockup_geldi)
        self.mockup_bekle = QTimer(self, singleShot=True, interval=400, timeout=self._mockuplari_ciz)  # her tuşta yeniden çizilmesin

        def resim(a):
            if a in self.mockup_resim:
                return self.mockup_resim[a]
            r = QPixmap(EN * 2, BOY * 2)
            r.fill(QColor(tema.CUBUK))
            r.setDevicePixelRatio(2)
            return r
        self.mockup_izgara = Izgara("Ürünler", 2, [Kutucuk(u["ad"], lambda a=a: resim(a), lambda _, a=a: self.mockup_ac(a), EN, BOY, True, pay=0, birak=False)
                                                   for a, u in mockup.URUNLER.items()])
        d.addWidget(self.mockup_izgara)

    def _mockuplari_ciz(self):
        """Ürünler, Mockup penceresinde bırakılan ayarlarıyla çizilir."""
        self.mockup_bekle.stop()
        self.mockup_isci.bosalt()
        if not self.s.w:
            return
        w, h = self.bilgi["w"], self.bilgi["h"]
        t = tasarim_dizisi(ciz(sayfada(self._belge(), max(0, self.yer)), w, h, 480, 480, 1, "#ffffff").toImage())
        for a, x in ayarlari_oku(self.VERI)[1].items():
            self.mockup_isci.ekle(a, lambda a=a, x=x: urun_resmi(a, t, x, KUCUK))

    def _mockup_geldi(self, a, im):
        r = self.mockup_resim[a] = QPixmap.fromImage(im)
        r.setDevicePixelRatio(im.width() / EN)
        k = self.mockup_izgara.kutucuklar[list(mockup.URUNLER).index(a)]
        k.hazir = None
        k.update()

    def mockup_ac(self, urun=""):
        self._bekleyeni_yaz()
        self.s.kalem_birak()
        self._sayfaya_don()
        im = []
        if self._dene("Açılamadı", lambda: im.append(self._tek_resim())) and im[0]:
            self.mockup_istendi.emit(im[0], Path(self.ad).stem, urun)
            if self.mockup_isci:
                self._mockuplari_ciz()  # ayarları değişmiş olabilir

    def _resim_gonder(self, hedef):
        if hedef == "mockup":
            self.mockup_ac()
        else:
            super()._resim_gonder(hedef)

    def bitir(self):
        """Tayf kapanıyor: arka plandaki çizimler durur."""
        if self.mockup_isci:
            self.mockup_isci.bosalt()
            self.mockup_isci.kapat()
