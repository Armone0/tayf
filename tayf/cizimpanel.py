# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Tulpar'ın sağ paneli: yalnız seçili olana yarayan ayarlar görünür, az kullanılanlar "Diğer ayarlar"ın içindedir (Akana ile aynı düzen)."""
from PyQt5.QtWidgets import QHBoxLayout, QLabel, QPushButton

import dil
import tema
import yaziefekt
from parcalar import Kaydirici, kart
from tahtaciz import Renkler, Secenekler, cizgi_simgesi
from tasarimparca import Izgara, Kutucuk, Solma, efekt_ornegi

PALET = "#16141c", "#ffffff", "#d64541", "#e8a33d", "#35a66f", "#3f6fd8", "#8a4aa8"
AD_EN, EN = 104, 326  # adların genişliği; panelin en az genişliği


KATMAN_MENUSU = (  # demet: (alt menünün adı, içindekiler); burada adı geçmeyen satır sona kalır
    "Grupla", "Grubu çöz", "Kilitle", None, "Katmanı çoğalt", "Katmanı sil", "Bir üste taşı", "Bir alta taşı", None,
    ("Ekle", "İkon ekle...", "QR kod...", "Barkod...", "Tablo ve grafik..."), "Hizala",
    ("Döndür ve çevir", "Döndür", None, "Yatay çevir", "Dikey çevir", "Sayfaya sığdır", "Konum ve boyutu sıfırla"), "Alttaki şekille",
    ("Yazı", "Yazıyı düzenle...", "Yazıyı şekle çevir", "Yazıyı seçili yola oturt"),
    ("Desen ve sembol", "Seçilenden desen yap...", "Seçilenden sembol yap...", "Semboller..."), None,
    "Şekle fotoğraf koy...", "Resmi vektöre çevir...", "Çalışma yüzeyleri...")


class SadePanel:
    """Cizim'e karışır. Studyo'nun kurduğu parçaları yeni kartlara dizer; yerine geçtiği parçalar gizli kalır."""

    def _sade_kur(self):
        self.diger_acik = self._ini("cizim_diger") is True
        self.panel_alan.setMinimumWidth(EN)
        Solma(self.panel_alan)
        v = self.vektor_panel.layout()
        self.eski_kart = v.itemAt(0).widget()  # Görünüm: içindekiler aşağıdaki iki karta geçer
        # dolgu: renk, türü ve yalnız o türün ayarları
        d = kart(v, "Dolgu")
        self.dolgu_renk = Renkler("Renk", ("", *PALET))
        self.dolgu_renk.secildi.connect(self._dolgu_yaz)
        self.dolgu_tur = Secenekler("Tür", (("duz", dil.c("Düz", "cizgi"), None), ("gecis", "Geçiş", None), ("desen", "Desen", None), ("ag", "Ağ", None), ("foto", "Foto", None)))
        for tur, ipucu in (("duz", "Tek renk"), ("gecis", "Bir renkten ötekine yumuşak geçiş"), ("desen", "Hazır ya da kendi desenin"),
                           ("ag", "Ağ geçişi: şeklin üstündeki renk noktaları birbirine karışır"), ("foto", self.foto_d.toolTip())):
            self.dolgu_tur.d[tur].setToolTip(ipucu)
        self.dolgu_tur.secildi.connect(self.dolgu_turu_sec)
        self.gecis_renk2 = Renkler("İkinci renk", PALET)
        self.gecis_renk2.secildi.connect(lambda r: self._gecis_yaz(renk=r))
        for o in (self.dolgu_renk, self.dolgu_tur, self.gecis_renk2, self.gecis_daire, self.gecis_aci, self.desen_kart, self.ag_kart):
            d.addWidget(o)
        # çizgi
        d = kart(v, "Çizgi")
        self.cizgi_renk = Renkler("Renk", ("", *PALET))
        self.cizgi_renk.secildi.connect(lambda r: self._vektor_yaz(cizgi=r or None))
        self.cizgi_tur = Secenekler("Çizgi", [(t, ad, cizgi_simgesi(stil=s)) for t, ad, s in ((None, "Düz çizgi", "duz"), ("kesik", "Kesikli", "kesik"), ("nokta", "Noktalı", "nokta"))])
        self.cizgi_tur.secildi.connect(lambda t: self._vektor_yaz(kesik=t))
        for o in (self.cizgi_renk, self.vektor_kalin, self.cizgi_tur, self.profil, self.yassi):
            d.addWidget(o)
        s = QHBoxLayout()
        s.setSpacing(4)
        for o in self.uclar:
            s.addWidget(o, 1)
        d.addLayout(s)
        v.removeWidget(self.islem_kart)
        v.addWidget(self.islem_kart)
        # yazı
        self.yazi_gor_panel.baslik.setText("YAZI")
        d = self.yazi_gor_panel.layout()
        self.yazi_renk = Renkler("Renk", PALET)
        self.yazi_renk.secildi.connect(lambda r: self._yazi_gor_yaz(lambda y: {"renk": r}))
        self.yazi_duzenle_d = QPushButton(tema.simge("yazi"), " Metin ve yazı tipi...")
        self.yazi_duzenle_d.clicked.connect(lambda: self._yazi_duzenle(self.s.katman()))
        self.efekt_izgara = Izgara("Efekt", 4, [self._efekt_kutusu(t, ad) for t, ad in ((None, "Yok"), *((t, a[0]) for t, a in yaziefekt.TURLER.items()))], 6, kartli=False)
        for i, o in enumerate((self.yazi_duzenle_d, self.yazi_renk, self.efekt_izgara)):
            d.insertWidget(i + 1, o)
        # sıra: seçilene özel olanlar, az kullanılanlar, düğme
        self.diger_d = QPushButton()
        self.diger_d.clicked.connect(self._diger_ac)
        self.karisim_kart = self.karisim_satir.parentWidget()
        for o in (self.yer_panel, self.karisim_kart, self.diger_d):
            self.secili_ic.removeWidget(o)
            self.secili_ic.addWidget(o)
        for o in self.secili_panel.findChildren(Kaydirici):
            o.yasla(AD_EN)
        self.karisim_satir.findChild(QLabel, "ad").setFixedWidth(AD_EN)
        # seçim yokken
        self.zemin_renk = Renkler("Arka plan", PALET)
        self.zemin_renk.secildi.connect(self.zemin_boya)
        self.ozet_kart.layout().insertWidget(2, self.zemin_renk)
        for o in (self.eski_kart, self.efekt_tur, self.foto_d, *self.ozet_ekle, self.ozet_renk, self.ozet_renk.ad):
            o.hide()

    def _menuyu_topla(self, m):
        """Uzun Katman menüsünü alt menülere ayırır; eylemler ve kısayolları aynı kalır."""
        L = {a.text(): a for a in m.actions() if not a.isSeparator()}
        for a in m.actions():
            m.removeAction(a)

        def diz(menu, adlar):
            for ad in adlar:
                if ad is None:
                    menu.addSeparator()
                elif isinstance(ad, tuple):
                    diz(menu.addMenu(ad[0]), ad[1:])
                elif ad in L:
                    a = L.pop(ad)
                    if a.menu() and menu is not m:  # iç içe üçüncü menü açılmaz
                        for x in a.menu().actions():
                            menu.addAction(x)
                    else:
                        menu.addAction(a)
        diz(m, KATMAN_MENUSU)
        m.addActions(L.values())

    def _efekt_kutusu(self, tur, ad):
        k = Kutucuk(ad, lambda: efekt_ornegi(tur), lambda _: self.efekt_sec(tur), 66, 43, True, pay=0, birak=False)
        k.tur = tur
        return k

    def _diger_ac(self):
        self.diger_acik = not self.diger_acik
        self._ini("cizim_diger", self.diger_acik)
        self._katman_goster()

    def tema_degisti(self):
        getattr(super(), "tema_degisti", lambda: None)()
        for t, b in self.cizgi_tur.d.items():
            b.setIcon(cizgi_simgesi(stil=t or "duz"))
        for k in self.efekt_izgara.kutucuklar:
            k.hazir = None

    # --- dolgu ---

    @staticmethod
    def _dolgu_turu(v):
        return next((t for t in ("ag", "desen", "gecis") if v.get(t)), "duz")

    def dolgu_turu_sec(self, tur):
        """Türler birbirinin yerine geçer; desenin arkasındaki renk geçişi kalır."""
        v = self.s.katman().vektor
        eski = self._dolgu_turu(v)
        if tur == "foto":
            self.sekle_foto()
        elif tur == "desen":
            self.desen_sec()
        elif tur == "ag" and eski != "ag":
            self._vektor_yaz(desen=None)
            self.ag_ekle()
        elif tur != eski:
            renk = v["dolgu"] or self.s.renk.name()
            self._vektor_yaz(desen=None, ag=None, **({} if v["dolgu"] else {"dolgu": renk}))
            self._vektor_yaz(gecis=(v.get("gecis") or {"renk": "#ffffff" if renk != "#ffffff" else PALET[5]}) if tur == "gecis" else None)
        self._katman_goster()

    def _dolgu_yaz(self, renk):
        ag, i = self.s.katman().vektor.get("ag"), self.s.ag_nokta
        if not ag:
            self._vektor_yaz(dolgu=renk or None)
        elif i is not None:
            ag["n"][i][2] = renk
            self.adim()

    # --- gösterme ---

    @staticmethod
    def _renk_goster(w, deger, L):
        """Değişmediyse düğmeler yeniden boyanmaz; sürüklerken sık çağrılır."""
        deger = deger and deger.lower()
        if (w.deger, w.L) != (deger, list(L)) or not w.d[0].styleSheet():
            w.yaz(deger, L)

    def _katman_goster(self):
        super()._katman_goster()
        k, acik = self.s.katman(), self.diger_acik
        v = k and k.vektor
        if v:
            tur, cizgili = self._dolgu_turu(v), bool(v["cizgi"])
            for o in (self.gecis_daire, self.gecis_aci):
                o.setVisible(not o.isHidden() and tur == "gecis")
            self.gecis_renk2.setVisible(tur == "gecis" and bool(v["dolgu"]))
            if v.get("gecis"):
                self._renk_goster(self.gecis_renk2, v["gecis"]["renk"], PALET)
            self.dolgu_tur.setVisible(bool(v["dolgu"]) or any(y["kapali"] for y in v["yollar"]))
            self.dolgu_tur.d["ag"].setHidden(bool(v.get("yuzey")))
            self.dolgu_tur.d["foto"].setVisible(self._cerceve() is not None)
            self.dolgu_tur.yaz(tur)
            self._renk_goster(self.cizgi_renk, v["cizgi"] or "", ("", *PALET))
            self.cizgi_tur.setHidden(self.kesik.isHidden())
            self.cizgi_tur.yaz(v.get("kesik"))
            self.profil.setVisible(cizgili and acik)
            for o in (self.yassi, *self.uclar):
                o.setVisible(acik and not o.isHidden())
        if k and k.yazi:
            self._renk_goster(self.yazi_renk, k.yazi["renk"], PALET)
            for o in (self.yazi_kenar, self.yazi_kenar_renk, self.yazi_golge, self.sekle_cevir_d):
                o.setVisible(acik and not (o is not self.sekle_cevir_d and o.isHidden()))
        self.diger_d.setText(" Daha az ayar" if acik else " Diğer ayarlar")
        self.diger_d.setIcon(tema.simge("ok_yukari" if acik else "ok_asagi"))

    def _efekt_goster(self, e):
        eski = self.efekt_kurulu
        super()._efekt_goster(e)
        if self.efekt_kurulu != eski:
            for o in self.efekt_kutu.values():
                if isinstance(o, Kaydirici):
                    o.yasla(AD_EN)
        for k in self.efekt_izgara.kutucuklar:
            if k.secili != (k.tur == self.efekt_kurulu):
                k.secili = k.tur == self.efekt_kurulu
                k.update()

    def _sade_goster(self):
        """Seçim ya da ağ noktası değişince: yer ayarları tek öğede "Diğer ayarlar"da, çoklu seçimde hep görünür."""
        s = self.s
        k, cok = s.katman() if s.w else None, len(s.birimler()) > 1
        v = k and k.vektor
        self.secili_panel.setVisible(bool(k) and self.ozet_kart.isHidden())
        self.yer_panel.setVisible(not self.yer_panel.isHidden() and (cok or self.diger_acik))
        if cok:
            self.vektorle_d.hide()
        self.karisim_kart.setVisible(self.diger_acik or bool(k and k.im))
        if v:
            ag, i = v.get("ag"), s.ag_nokta
            self.dolgu_renk.adlandir("Seçili noktanın rengi" if ag else "İlk renk" if self._dolgu_turu(v) == "gecis" else "Desenin arkası" if v.get("desen") else "Renk")
            self.dolgu_renk.setVisible(not ag or i is not None)
            self._renk_goster(self.dolgu_renk, (ag["n"][i][2] if i is not None else None) if ag else v["dolgu"] or "", ("#8c8a92" if ag else "", *PALET))
            altta = any(x.vektor and x.gorunur and not x.kilit for x in s.katmanlar[:max(s.aktif, 0)])
            self.islem_kart.setVisible(not self.geri_ayir_d.isHidden() or cok or altta)

    def _ozet_goster(self):
        super()._ozet_goster()
        if not self.ozet_kart.isHidden():
            r = self._ozet_rengi()
            self.zemin_renk.setVisible(r is not None)
            self._renk_goster(self.zemin_renk, r, PALET)
