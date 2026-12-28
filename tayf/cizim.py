# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Çizim bölümü. Belge, katman, geçmiş ve dışa aktarma Katman Stüdyosu ile ortaktır."""
from pathlib import Path

from PyQt5.QtCore import QPointF, QRect, QRectF, Qt, pyqtSignal
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import QColorDialog, QFileDialog

import dosya
import halka
import tema
from duzen import DuzenStudyo, kutusu
from katman import IPUCU, Katman, birlestir, bos, sekil_katmani, svg, taban


# Halkadaki araçlar: (araç, şekil türü, ad, simge)
HALKA_ARACLARI = (("kalem", "", "Kalem", "kalem"), ("sekil", "cizgi", "Çizgi", "cizgi"), ("sekil", "ok", "Ok", "ok"), ("sekil", "dikdortgen", "Dikdörtgen", "kutu"),
                  ("sekil", "elips", "Elips", "daire"), ("yazi", "", "Yazı", "yazi"), ("damlalik", "", "Damlalık", "damlalik"), ("tasi", "", "Taşı", "tasi"))
RENKLER = (("#16141c", "Siyah"), ("#ffffff", "Beyaz"), ("#8c8a92", "Gri"), ("#d64541", "Kırmızı"), ("#e8a33d", "Turuncu"), ("#f6d25a", "Sarı"),
           ("#35a66f", "Yeşil"), ("#2e8c94", "Turkuaz"), ("#3f6fd8", "Mavi"), ("#8a4aa8", "Mor"), ("#f06fa4", "Pembe"))


class Cizim(DuzenStudyo):
    """Vektör bölümü: yalnız kalem, şekil ve yazı. Piksel araçları, maske ve seçim stüdyoda kalır."""
    AD, BOLUM, RENK_ADI, CIZIM = "Tulpar", 2, "Çizim rengi", True
    GONDER = (("Akana'daki tahtaya, resim olarak", "tahta", "tahta"), ("Mockup'a: ürünün üstünde göster", "mockup", "mockup"))  # öbürlerine şekiller resme dönmeden, katman olarak gider
    EK_UZANTI = (".svg", ".svgz")
    gonderildi = pyqtSignal(int, int, list)
    sayfaya_gonderildi = pyqtSignal(int, int, list)

    def __init__(self):
        super().__init__()
        self._renk_yaz(QColor(tema.VURGU))
        self._arac("tasi")
        self.s.halka_istendi.connect(lambda q: self.kalem_halkasi(q, True))

    def _arac(self, ad):
        super()._arac(ad)
        self.statusBar().showMessage(IPUCU[ad] + (" · Boş yere sağ tık: araçlar ve renkler" if ad == "kalem" else " · Sağ tık: araçlar ve renkler"))

    # --- kalem halkası ---

    def _halka_hedefi(self):
        """Taşı aracında seçili şekil: halkadaki renk ve kalınlık ona da uygulanır."""
        k = self.s.katman()
        return k.vektor if self.s.arac == "tasi" and k and k.vektor and not k.kilit else None

    def _halka_renk(self, r):
        self._renk_yaz(QColor(r))
        v = self._halka_hedefi()
        if v:
            self._vektor_yaz(**{"dolgu" if v["dolgu"] else "cizgi": r})

    def _halka_rengi_sor(self):
        r = QColorDialog.getColor(self.s.renk, self, self._renk_adi())
        if r.isValid():
            self._halka_renk(r.name())

    def _halka_kalin(self, x):
        self.kalinlik.yaz(x)
        self._sekil_ayar()
        v = self._halka_hedefi()
        if v and v["cizgi"]:
            self._vektor_yaz(kalinlik=x)

    def _halka_arac(self, arac, tur):
        if tur:
            self.sekil_tur.setCurrentIndex(self.sekil_tur.findData(tur))
        self._arac(arac)

    def kalem_halkasi(self, q, basili=False):
        """Sağ tık (kalemde noktanın üstündeyken Ctrl + sağ tık): içte araçlar, dışta renkler ve kalınlıklar."""
        s, D = self.s, halka.Dilim
        orta = max(2, round(max(s.w, s.h) / 250))  # yeni belgenin kalınlığıyla aynı ölçü
        kalinliklar = [(max(1, round(orta * o)), ad, k) for o, ad, k in ((0.5, "İnce", 1), (1, "Orta", 2), (2, "Kalın", 4), (4, "Çok kalın", 7))]

        def simdi():
            v = self._halka_hedefi()
            return (v["dolgu"] or v["cizgi"] or s.renk.name(), v["kalinlik"] if v["cizgi"] else s.kalinlik) if v else (s.renk.name(), s.kalinlik)

        def kur():
            renk, kalin = simdi()
            A = [D(ad, "", lambda a=a, t=t: self._halka_arac(a, t), simge, secili=a == s.arac and t in ("", s.sekil_tur)) for a, t, ad, simge in HALKA_ARACLARI]
            L = halka.renk_dilimleri(*zip(*RENKLER), renk, self._halka_renk, self._halka_rengi_sor)
            K = [D(ad, "", lambda v=v: self._halka_kalin(v), kalem=k, secili=v == kalin, kal=True) for v, ad, k in reversed(kalinliklar)]
            return [halka.Kusak(46, 88, -180 / len(A), 360, A), halka.Kusak(96, 134, -120, 240, L), halka.Kusak(96, 134, 124, 112, K)]

        def ornek(c, r, d):
            renk, kalin = simdi()
            kalin = next((v for v, ad, _ in kalinliklar if d and d.kalem and ad == d.ad), kalin)
            halka.iz_ciz(c, r, "#ffffff", d.dolu if d and d.dolu else renk, 2 * kalin / orta, ad=d.ad if d else "")
        halka.Halka(s, q, kur, orta_ciz=ornek, basili=basili)

    def bos_sayfa(self, w=1920, h=1080):
        im = bos(w, h)
        im.fill(Qt.white)
        self.belge_ac(w, h, [Katman("Arka plan", w / 2, h / 2, im)], "Yeni çizim")

    # --- SVG ---

    def svg_sor(self, ekle=False):
        yol, _ = QFileDialog.getOpenFileName(self, "SVG ekle" if ekle else "SVG aç", "", "SVG (*.svg *.svgz)")
        if yol:
            self.svg_ekle(yol) if ekle else self.proje_yukle(yol)

    @staticmethod
    def _svg_mi(yol):
        return str(yol).lower().endswith(Cizim.EK_UZANTI)

    def _svg_oku(self, yol):
        import svgal
        w, h, L, uyari = svgal.oku(Path(yol).read_bytes())
        if uyari:
            self.statusBar().showMessage("Tulpar'da karşılığı olmayanlar atlandı ya da sadeleşti: " + ", ".join(uyari) + ".", 20000)
        return w, h, L

    def proje_yukle(self, yol):
        if not self._svg_mi(yol):
            super().proje_yukle(yol)
        elif self.birakilabilir():
            self._dene("Açılamadı", lambda: self._svg_ac(yol))

    def _svg_ac(self, yol):
        """SVG yeni belge olur. Kaydedilince proje dosyası yazılır, SVG'nin üstüne yazılmaz."""
        w, h, L = self._svg_oku(yol)
        v, (en, boy) = L[0].vektor, L[0].boyut()
        if v and v["dolgu"] and not v["cizgi"] and not v.get("gecis") and len(v["yollar"]) == 1 and len(v["yollar"][0]["n"]) == 4 and L[0].opaklik == 1 \
                and L[0].matris().mapRect(QRectF(0, 0, en, boy)).adjusted(-0.6, -0.6, 0.6, 0.6).contains(QRectF(0, 0, w, h)):  # bütün sayfayı kaplayan düz dikdörtgen: kâğıdın kendisi
            im = bos(w, h)
            im.fill(QColor(v["dolgu"]))
            L[0] = Katman("Arka plan", w / 2, h / 2, im)
        self.belge_ac(w, h, L, Path(yol).name, str(yol))
        self._arac("tasi")

    def svg_ekle(self, yol):
        """SVG'yi açık çizimin ortasına, tek grup olarak koyar."""
        if not self.s.w:
            self.proje_yukle(yol)
            return

        def ekle():
            w, h, L = self._svg_oku(yol)
            no = max((k.grup for k in self.s.katmanlar), default=0) + 1
            for k in L:
                k.grup = no if len(L) > 1 else 0
            self.cizim_al(w, h, L)
        self._dene("Eklenemedi", ekle)

    def _resim_ekle(self, yol):
        self.svg_ekle(yol) if self._svg_mi(yol) else super()._resim_ekle(yol)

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

    def _butun_resim(self):
        """Mockup'a çizimin bütünü gider, kâğıdıyla: telefonun ekranı boş kalmasın. Kupa ve tişörtte kâğıdın beyazını Mockup gizler."""
        return birlestir(self.s.katmanlar, self.s.w, self.s.h)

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
