# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Çizim bölümü. Belge, katman, geçmiş ve dışa aktarma Katman Stüdyosu ile ortaktır."""
import itertools
import re
from pathlib import Path

import numpy as np
from PyQt5.QtCore import QPointF, QRect, QRectF, Qt, pyqtSignal
from PyQt5.QtGui import QBrush, QColor, QTransform
from PyQt5.QtWidgets import QCheckBox, QColorDialog, QComboBox, QFileDialog, QMessageBox, QPushButton, QSizePolicy

import dosya
import egri
import halka
import tema
from agkart import Agli, AgTuvali
from cizimpanel import SadePanel
from desenpencere import Desenli
from duzen import DuzenStudyo, DuzenTuvali, kutusu
from katman import CIZIM_ARACLARI, IPUCU, Katman, birlestir, bos, sekil_katmani, svg, taban, vektor_katmani, yol_kur
from parcalar import Kaydirici, kart
from vektorlepencere import Vektorleyen
from yuzey import Yuzeyli, kes, yuzey_cerceveleri, yuzeyler


# Halkadaki araçlar: (araç, şekil türü, ad, simge)
HALKA_ARACLARI = (("kalem", "", "Kalem", "kalem"), ("vfirca", "", "Fırça", "firca"), ("sekil", "cizgi", "Çizgi", "cizgi"), ("sekil", "ok", "Ok", "ok"), ("sekil", "dikdortgen", "Dikdörtgen", "kutu"),
                  ("sekil", "elips", "Elips", "daire"), ("yazi", "", "Yazı", "yazi"), ("damlalik", "", "Damlalık", "damlalik"), ("tasi", "", "Taşı", "tasi"))
RENKLER = (("#16141c", "Siyah"), ("#ffffff", "Beyaz"), ("#8c8a92", "Gri"), ("#d64541", "Kırmızı"), ("#e8a33d", "Turuncu"), ("#f6d25a", "Sarı"),
           ("#35a66f", "Yeşil"), ("#2e8c94", "Turkuaz"), ("#3f6fd8", "Mavi"), ("#8a4aa8", "Mor"), ("#f06fa4", "Pembe"))


def firca_izi(iz, kalinlik, renk, profil, yassi, pay):
    """Elle çizilen iz -> şekil katmanı. iz: [(yer, basınç)]; basınç değiştiyse kalınlığı o belirler. pay: düzleştirirken en çok sapma, piksel."""
    n, basinc = np.array([[q.x(), q.y()] for q, _ in iz], float), np.array([b for _, b in iz])
    uz = np.r_[0, np.cumsum(np.hypot(*np.diff(n, axis=0).T))]
    if uz[-1] < 0.5:  # tıklama: nokta
        k = sekil_katmani("Fırça", "elips", iz[0][0] - QPointF(kalinlik, kalinlik) / 2, iz[0][0] + QPointF(kalinlik, kalinlik) / 2, 1, True, renk)
        return k
    if basinc.min() < 0.999:
        yer = np.linspace(0, 1, 25)
        profil = [[round(float(t), 3), round(float(b), 3)] for t, b in zip(yer, np.interp(yer * uz[-1], uz, basinc))]
    if len(n) > 4:  # elin titremesi
        ic = np.pad(n, ((2, 2), (0, 0)), mode="edge")
        n[1:-1] = sum(ic[i:i + len(n)] for i in range(5))[1:-1] / 5
    k = vektor_katmani("Fırça", [egri.uydur(n, pay)], None, renk.name(), kalinlik)
    k.vektor.update(profil=profil, yassi=yassi, kose="yuvarlak")
    k.oturt()
    return k


class CizimTuvali(AgTuvali, DuzenTuvali):
    firca_cizildi = pyqtSignal(list)
    yuzeyli = False
    iz = None  # süren fırça vuruşu: [(tuvaldeki yer, basınç)]
    profil, yassi, duzlestir = egri.PROFILLER["Sivri uçlar"], None, 40

    def mousePressEvent(self, e):
        if self.arac == "vfirca" and e.button() == Qt.LeftButton and self.w and not self.tut:
            self.iz = [(self.tuvale(e.localPos()), self.basinc)]
            self.update()
        else:
            super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self.iz and self.tut != "el":
            self.fare = e.localPos()
            self.iz.append((self.tuvale(self.fare), self.basinc))
            self.update()
        else:
            super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        if self.iz and e.button() == Qt.LeftButton:
            iz, self.iz = self.iz, None
            self.firca_cizildi.emit(iz)
        else:
            super().mouseReleaseEvent(e)

    @property
    def kareli(self):
        """Tuvalin zemini; yüzeylerin arası masanın kendisidir."""
        return QBrush(QColor(tema.TUVAL)) if self.yuzeyli else self._kareli

    @kareli.setter
    def kareli(self, b):
        self._kareli = b

    def firca_katmani(self, iz):
        return firca_izi(iz, self.kalinlik, self.renk, self.profil, self.yassi, (0.6 + self.duzlestir / 100 * 6) / self.olcek())

    def ust_ciz(self, c, T):
        super().ust_ciz(c, T)
        self.ag_ciz(c, T)
        yuzey_cerceveleri(c, T, self.katmanlar, self.katman())
        if self.iz:
            c.save()
            c.setRenderHint(c.Antialiasing)
            c.setTransform(T, True)
            self.firca_katmani(self.iz).ciz(c)
            c.restore()


class Cizim(SadePanel, Yuzeyli, Agli, Desenli, Vektorleyen, DuzenStudyo):
    """Vektör bölümü: yalnız kalem, şekil ve yazı. Piksel araçları, maske ve seçim stüdyoda kalır."""
    AD, BOLUM, RENK_ADI, CIZIM = "Tulpar", 2, "Çizim rengi", True
    GONDER = (("Akana'daki tahtaya, resim olarak", "tahta", "tahta"), ("Mockup'a: ürünün üstünde göster", "mockup", "mockup"))  # öbürlerine şekiller resme dönmeden, katman olarak gider
    EK_UZANTI, SAHNE, SERIT = (".svg", ".svgz"), CizimTuvali, (*CIZIM_ARACLARI, "vfirca")
    gonderildi = pyqtSignal(int, int, list)
    sayfaya_gonderildi = pyqtSignal(int, int, list)

    def __init__(self):
        super().__init__()
        self._renk_yaz(QColor(tema.VURGU))
        self._arac("tasi")
        self.s.firca_cizildi.connect(self.firca_ekle)
        self.s.halka_istendi.connect(lambda q: self.kalem_halkasi(q, True))

    def _arac(self, ad):
        self.s.iz = None
        self.s.ag_kipi = self.s.ag_kipi and ad == "tasi"
        super()._arac(ad)
        self.kalinlik.setVisible(ad in ("sekil", "vfirca"))
        for o in (self.uc_profil, self.uc_duz):
            o.setVisible(ad == "vfirca")
        self.statusBar().showMessage(IPUCU[ad] + (" · Boş yere sağ tık: araçlar ve renkler" if ad == "kalem" else " · Sağ tık: araçlar ve renkler"))

    def _panel_kur(self):
        super()._panel_kur()
        d = kart(self.secili_ic, "Yol üzerinde yazı")
        self.yol_kart = d.parentWidget()
        self.secili_ic.insertWidget(1, self.yol_kart)
        self.yola_d, self.yoldan_d = QPushButton(tema.simge("yazi"), " Seçili yola oturt"), QPushButton("Yoldan ayır")
        self.yola_d.setToolTip("Yazıyı birlikte seçili çizginin ya da şeklin kenarına dizer; yazı da yol da sonradan düzenlenir")
        self.yoldan_d.setToolTip("Yazı düz olur; oturduğu çizgi ayrı katman olarak geri gelir")
        self.yola_d.clicked.connect(lambda: self.yola_oturt())
        self.yoldan_d.clicked.connect(lambda: self.yoldan_ayir())
        self.yol_bas = Kaydirici("Yoldaki yeri", 0, 100, 0.1, 50, arac=True, birim="%")
        self.yol_uzak = Kaydirici("Yoldan uzaklık", -200, 200, 1, 0, arac=True, birim="%")
        self.yol_uzak.setToolTip("Yazı boyunun yüzdesi; eksi: yolun öbür yanına geçer")
        self.yol_ters = QCheckBox("Yolun öbür yanında")
        self.yol_ters.setToolTip("Yazı ters yönde ilerler: çemberin dışından içine geçer")
        self.yol_bas.degisti.connect(lambda v: self._yol_yaz(bas=v))
        self.yol_uzak.degisti.connect(lambda v: self._yol_yaz(uzak=v))
        self.yol_ters.clicked.connect(lambda ac: self._yol_yaz(ters=ac, bas=100 - self.yol_bas.deger()))
        for o in (self.yola_d, self.yol_bas, self.yol_uzak, self.yol_ters, self.yoldan_d):
            d.addWidget(o)
        self._desen_kur()
        self._ag_kur()
        self._vektorle_kur()
        self._sade_kur()

    def _menu_kur(self):
        super()._menu_kur()
        m = next(x.menu() for x in self.menuBar().actions() if x.text() == "&Katman")
        self._eylem(m, "Yazıyı seçili yola oturt", self.yola_oturt)
        self._desen_menusu(m)
        self._eylem(m, "Resmi vektöre çevir...", self.vektore_cevir)
        self._eylem(m, "Çalışma yüzeyleri...", self.yuzeyleri_duzenle)
        self._menuyu_topla(m)

    def _secenek_kur(self):
        super()._secenek_kur()
        self.uc_profil, self.uc_duz = QComboBox(), Kaydirici("Düzleştirme", 0, 100, 1, CizimTuvali.duzlestir, arac=True, birim="%")
        for ad in ("Düzgün kalınlık", *egri.PROFILLER, "Kaligrafi ucu"):
            self.uc_profil.addItem(ad)
        self.uc_profil.setAccessibleName("Fırçanın ucu")
        self.uc_profil.setCurrentText("Sivri uçlar")
        self.uc_profil.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.uc_profil.currentTextChanged.connect(self._uc_sec)
        self.uc_duz.setToolTip("Yükseldikçe elin titremesi gider, çizgi az noktayla yumuşar")
        self.uc_duz.degisti.connect(lambda v: setattr(self.s, "duzlestir", v))
        self.uc_duz.ad.setMinimumWidth(0)
        self.uc_duz.cubuk.setMinimumWidth(48)
        self.uc_duz.setMaximumWidth(270)
        i = self.arac_ic.indexOf(self.kalinlik)
        self.arac_ic.insertWidget(i, self.uc_profil)
        self.arac_ic.insertWidget(i + 2, self.uc_duz, 100)

    def _uc_sec(self, ad):
        self.s.profil, self.s.yassi = egri.PROFILLER.get(ad), egri.YASSI if ad == "Kaligrafi ucu" else None

    def firca_ekle(self, iz):
        k, adlar = self.s.firca_katmani(iz), {k.ad for k in self.s.katmanlar}
        k.ad = next(a for n in itertools.count(1) if (a := f"Fırça {n}" if n > 1 else "Fırça") not in adlar)
        self.katman_ekle(k)

    def _yer_goster(self):
        super()._yer_goster()
        self._desen_goster()
        self._ag_goster()
        self._vektorle_goster()
        y, yol = self._yazi_ve_yol()
        yolda = bool(y and y.yazi.get("yol"))
        self.yol_kart.setVisible(bool(y and (yol or yolda)))
        self.yola_d.setVisible(bool(yol))
        for o in (self.yol_bas, self.yol_uzak, self.yol_ters, self.yoldan_d):
            o.setVisible(yolda)
        if yolda:
            d = y.yazi["yol"]
            self.yol_bas.yaz(d["bas"])
            self.yol_uzak.yaz(d["uzak"])
            self.yol_ters.setChecked(d["ters"])
        self._sade_goster()

    # --- yol üzerinde yazı ---

    def _yazi_ve_yol(self):
        """Seçimdeki tek yazı ve tek şekil; olmayan None."""
        s = self.s.oynayan() if self.s.w else []
        y, v = [k for k in s if k.yazi], [k for k in s if k.vektor]
        return y[0] if len(y) == 1 else None, v[0] if len(v) == 1 and len(y) == 1 else None

    def yola_oturt(self):
        """Açık çizgi yazının yolu olur, kapalı şekil yerinde kalır. Yolun noktaları Kalem ile düzenlenir."""
        self.s.kalem_birak()
        self._bekleyeni_yaz()
        k, v = self._yazi_ve_yol()
        if not v:
            self.s.mesaj.emit("Bir yazı ile bir çizgi ya da şekli birlikte seç: Shift ile tıkla.")
            return
        T = v.matris()
        yer = T.map(yol_kur(v.vektor))
        bas, ters = egri.yazi_yeri(yer)
        k.x, k.y, k.aci = v.x, v.y, 0.0
        T = T * QTransform.fromTranslate(-k.x, -k.y) * QTransform.fromScale(1 / k.olcek, 1 / k.olcek)
        k.yazi = {**k.yazi, "kavis": 0, "yol": {"yollar": egri.tasi(v.vektor["yollar"], T), "bas": bas, "ters": ters, "uzak": 8, "kok": [0.0, 0.0]}}
        k.oturt()
        if not all(y["kapali"] for y in v.vektor["yollar"]):
            self.s.katmanlar = [x for x in self.s.katmanlar if x is not v]
        self.s.aktif, self.s.ek = next(i for i, x in enumerate(self.s.katmanlar) if x is k), []
        k.grup = 0
        self.adim()
        self.s.mesaj.emit("Yazı yola oturdu. Yolun noktalarını Kalem ile çekebilirsin.")

    def _yol_yaz(self, **d):
        k = self._yazi_ve_yol()[0]
        if k and k.yazi.get("yol"):
            self._yazi_uygula(k, {"yol": {**k.yazi["yol"], **d}})
            self.s.update()
            self.bekle.start()
            self._yer_goster()

    def yoldan_ayir(self):
        self._bekleyeni_yaz()
        k = self._yazi_ve_yol()[0]
        if not k or not k.yazi.get("yol"):
            return
        yollar = egri.tasi(k.yollar(), k.yol_matrisi())
        k.yazi = {a: v for a, v in k.yazi.items() if a != "yol"}
        k.degisti()
        if not all(y["kapali"] for y in yollar):  # kapalı şekil zaten yerinde kalmıştı
            self.s.katmanlar.insert(self.s.aktif, vektor_katmani("Yol", yollar, None, k.yazi["renk"], self.s.kalinlik))
            self.s.aktif += 1
        self.adim()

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
        self._aktar(yol if yol.lower().endswith(".svg") else yol + ".svg")

    def _aktar(self, yol):
        """Birden çok yüzey varsa her biri kendi adıyla ayrı dosya olur."""
        self.s.kalem_birak()
        self._bekleyeni_yaz()
        yol, Y, L = Path(yol), yuzeyler(self.s.katmanlar), []
        for no, y in enumerate(Y if len(Y) > 1 else Y or [None]):
            ad = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", y.ad).strip(" .") if len(Y) > 1 else ""
            p = yol.with_name(f"{yol.stem} - {ad or no + 1}{yol.suffix}") if len(Y) > 1 else yol
            L.append((p if not any(p == q for q, _ in L) else p.with_name(f"{p.stem} {no + 1}{p.suffix}"), y))
        if len(L) > 1 and (var := sum(p.exists() for p, _ in L)) and QMessageBox.question(
                self, "Dışa aktar", f"Bu adlarla {var} dosya zaten var. Değiştirilsin mi?") != QMessageBox.Yes:
            return

        def yaz():
            for p, y in L:
                w, h, katmanlar = self._cikti(y)
                if p.suffix.lower() == ".svg":
                    dosya.bayt_yaz(str(p), svg(katmanlar, w, h).encode())
                elif p.suffix.lower() == ".eps":
                    import eps
                    dosya.bayt_yaz(str(p), eps.yaz(katmanlar, w, h))
                else:
                    self.resim_yaz(str(p), birlestir(katmanlar, w, h))
        if self._dene("Dışa aktarılamadı", yaz):
            self._aktarildi(str(L[0][0]), len(L))

    def _onizlenen(self):
        self._bekleyeni_yaz()
        Y = yuzeyler(self.s.katmanlar)
        if not Y:
            return super()._onizlenen()
        L, etkin = self.s.katmanlar, self._etkin_yuzey()
        return self.ad, lambda no: birlestir(*(b := kes(L, Y[no]))[2:], *b[:2]), len(Y), next(i for i, y in enumerate(Y) if y is etkin)

    def gonder(self, sayfaya=False):
        self._bekleyeni_yaz()
        self.s.kalem_birak()
        w, h, hepsi = self._cikti()
        k = []
        for i, x in enumerate(hepsi):
            t = taban(hepsi, i) if x.kirp else None
            if x.gorunur and (not x.im or t is not None and hepsi[t].vektor) and (t is None or hepsi[t].gorunur):
                k.append(x.kopya())
                k[-1].kilit, k[-1].grup = False, 0  # stüdyoda bunları açacak menü yok
                k[-1].kirp = t is not None and not hepsi[t].im  # tabanı gitmeyen, stüdyoda başka katmana kırpılmasın
        if k:
            (self.sayfaya_gonderildi if sayfaya else self.gonderildi).emit(w, h, k)
        else:
            self.statusBar().showMessage("Gönderilecek görünür şekil ya da yazı yok.", 6000)

    def _tek_resim(self):
        """Tahtaya giden resim: arka plan kâğıdı gelmez, yalnız çizimin kapladığı yer."""
        w, h, L = self._cikti()
        L = [k for k in L if k.gorunur]
        if L and L[0].im and L[0].ad == "Arka plan":
            del L[0]
        r = kutusu(L).toAlignedRect().intersected(QRect(0, 0, w, h)) if L else QRect()
        if r.isEmpty():
            self.statusBar().showMessage("Gönderilecek görünür şekil ya da yazı yok.", 6000)
            return None
        return birlestir(L, w, h).copy(r)

    def _butun_resim(self):
        """Mockup'a çizimin bütünü gider, kâğıdıyla: telefonun ekranı boş kalmasın. Kupa ve tişörtte kâğıdın beyazını Mockup gizler."""
        w, h, L = self._cikti()
        return birlestir(L, w, h)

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
