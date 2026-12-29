# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Ülgen'in katman klasörleri. Klasör ayrı bir nesne değildir: üyeleri art arda duran katmanlardır ve hepsinin
Katman.klasor alanı aynı bilgiyi taşır: {"no", "ad", "gorunur", "opaklik", "karisim", "acik"} ve isteğe bağlı "etiket". Sözlük yerinde
değiştirilmez, yenisi konur: geçmişteki adımlar eskisini paylaşır."""
from PyQt5.QtCore import QEvent, QPoint, QSize, Qt
from PyQt5.QtGui import QIcon, QPainter, QPixmap
from PyQt5.QtWidgets import QAbstractItemView, QListWidgetItem, QStyle, QStyleOptionViewItem

import etiket
import tema

GECIRGEN = "Geçirgen"  # klasör yokmuş gibi: içindekiler alttakilerle doğrudan karışır


def yeni(katmanlar, ad=""):
    no = max((k.klasor["no"] for k in katmanlar if k.klasor), default=0) + 1
    return {"no": no, "ad": ad or f"Klasör {no}", "gorunur": True, "opaklik": 1.0, "karisim": GECIRGEN, "acik": True}


def oku(d, karisimlar):
    """Dosyadan gelen bilgi; geçersizse None."""
    if not isinstance(d, dict) or type(d.get("no")) is not int or not 0 < d["no"] <= 10 ** 6:
        return None
    o = d.get("opaklik")
    return {"no": d["no"], "ad": str(d.get("ad") or "Klasör")[:200], "gorunur": d.get("gorunur") is not False,
            "opaklik": min(max(float(o), 0.0), 1.0) if type(o) in (int, float) and o == o else 1.0,
            "karisim": d["karisim"] if d.get("karisim") in karisimlar else GECIRGEN, "acik": d.get("acik") is not False,
            **({"etiket": n} if (n := etiket.oku(d.get("etiket"))) else {})}


def no(k):
    return k.klasor["no"] if k and k.klasor else None


def uyeler(katmanlar, n):
    return [k for k in katmanlar if no(k) == n]


def yaz(katmanlar, n, **d):
    """Klasörün bilgisini bütün üyelerinde değiştirir."""
    L = uyeler(katmanlar, n)
    if L:
        bilgi = {**L[0].klasor, **d}
        for k in L:
            k.klasor = bilgi


def parcalar(katmanlar):
    """Alttan üste art arda: (klasör bilgisi ya da None, katmanlar)."""
    P = []
    for k in katmanlar:
        if P and no(P[-1][1][-1]) == no(k):
            P[-1][1].append(k)
        else:
            P.append((k.klasor, [k]))
    return P


def duzelt(katmanlar):
    """Klasörün üyeleri art arda durur; ayrı düşen dışarı çıkar. Kırpma klasör sınırını aşmaz."""
    if not any(k.klasor for k in katmanlar):
        return
    gorulen = set()
    for bilgi, L in parcalar(katmanlar):
        n = bilgi and bilgi["no"]
        for k in L:
            k.klasor = None if n in gorulen else bilgi
        gorulen.add(n)
        gorulen.discard(None)
    for _, L in parcalar(katmanlar):
        if L is not None and L[0] is not katmanlar[0]:
            L[0].kirp = False


def topla(katmanlar, secili, ad=""):
    """Seçili katmanları en üsttekinin yerinde yeni klasöre koyar. Yeni liste ve klasör bilgisini döndürür."""
    kimlik = {id(k) for k in secili}
    son = max(i for i, k in enumerate(katmanlar) if id(k) in kimlik)
    ust = katmanlar[son]
    if ust.klasor:  # klasör klasörün içine konmaz: yenisi eskisinin üstünde durur
        son = max(i for i, k in enumerate(katmanlar) if no(k) == no(ust))
    bilgi = yeni(katmanlar, ad)
    icine = [k for k in katmanlar if id(k) in kimlik]
    alt, uste = [k for k in katmanlar[:son + 1] if id(k) not in kimlik], katmanlar[son + 1:]
    for k in icine:
        k.klasor = bilgi
    L = alt + icine + uste
    duzelt(L)
    return L, bilgi


def birim(katmanlar, i):
    """i. katmanla birlikte yer değiştirecek aralık: klasörün tamamı ya da katman ile ona kırpılılar."""
    bas, son = i, i + 1
    if katmanlar[i].klasor:
        while bas and no(katmanlar[bas - 1]) == no(katmanlar[i]):
            bas -= 1
        while son < len(katmanlar) and no(katmanlar[son]) == no(katmanlar[i]):
            son += 1
        return bas, son
    while bas and katmanlar[bas].kirp:
        bas -= 1
    while son < len(katmanlar) and katmanlar[son].kirp and not katmanlar[son].klasor:
        son += 1
    return bas, son


class Klasorlu(etiket.Etiketli):
    """Ülgen penceresinin klasör işleri: listede klasör satırı, çoklu seçim, klasöre koyma ve çıkarma."""

    def _klasor_kur(self):
        self.liste.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.liste.itemSelectionChanged.connect(self._coklu_secildi)
        self.liste.viewport().installEventFilter(self)
        self.liste.setIconSize(QSize(111, 24))  # renk çubuğu ve kilit de sığsın
        self._etiket_kur()

    # --- liste ---

    def _satirlari_bul(self):
        """Listenin satırları, üstten: katmanın kendisi ya da klasörün numarası."""
        S, L = [], self.s.katmanlar
        if self.CIZIM:
            return list(reversed(L))
        for bilgi, uye in reversed(parcalar(L)):
            if bilgi:
                S.append(bilgi["no"])
            if not bilgi or bilgi["acik"] or self._araniyor():
                S += reversed(uye)
        return S

    def _klasor_satiri(self, n):
        b = uyeler(self.s.katmanlar, n)[0].klasor
        simge = QIcon()
        for kip, renk in ((QIcon.Normal, tema.YAZI), (QIcon.Selected, tema.VURGU)):
            r = QPixmap(38, 24)
            r.fill(Qt.transparent)
            c = QPainter(r)
            c.drawPixmap(0, 6, tema.simge("ok_asagi" if b["acik"] else "ok_sag", renk).pixmap(12, 12))
            c.drawPixmap(16, 3, tema.simge("klasor", renk).pixmap(18, 18))
            c.end()
            simge.addPixmap(etiket.isaretle(r, b.get("etiket", 0), False), kip)
        o = QListWidgetItem(simge, b["ad"])
        o.setToolTip("Klasör: oka tıkla, aç ya da kapat · Çift tık: adını değiştir")
        o.setData(Qt.AccessibleDescriptionRole, "Klasör, açık" if b["acik"] else "Klasör, kapalı")
        o.setFlags(o.flags() | Qt.ItemIsUserCheckable | Qt.ItemIsEditable)
        o.setCheckState(Qt.Checked if b["gorunur"] else Qt.Unchecked)
        return o

    def _klasor_tazele(self):
        """Seçim artık olmayan klasörü ya da katmanı göstermesin; gizlenen katman seçiliyse klasörü açılır."""
        s = self.s
        if s.klasor and not uyeler(s.katmanlar, s.klasor):
            s.klasor = None
        s.birlikte = uyeler(s.katmanlar, s.klasor) if s.klasor else [k for k in s.birlikte if any(k is x for x in s.katmanlar)]
        if len(s.birlikte) < 2 and not s.klasor:
            s.birlikte = []
        k = s.katman()
        if k and k.klasor and not k.klasor["acik"] and not s.klasor:
            yaz(s.katmanlar, no(k), acik=True)

    def _klasor_okuna_mi(self, pos):
        """Listede tıklanan yer bir klasörün açma oku ya da simgesiyse klasörün numarası."""
        satir = self.liste.indexAt(pos)
        if not satir.isValid() or not isinstance(self.satirlar[satir.row()], int):
            return None
        o = QStyleOptionViewItem()
        o.initFrom(self.liste)
        o.rect, o.decorationSize = self.liste.visualRect(satir), self.liste.iconSize()
        o.features = QStyleOptionViewItem.HasCheckIndicator | QStyleOptionViewItem.HasDecoration | QStyleOptionViewItem.HasDisplay
        sol = self.liste.style().subElementRect(QStyle.SE_ItemViewItemCheckIndicator, o, self.liste).right() + 3
        return self.satirlar[satir.row()] if sol <= pos.x() <= sol + 40 else None

    def _liste_olayi(self, e):
        """Klasör okuna basılınca satır seçilmeden açılır ya da kapanır."""
        if e.type() not in (QEvent.MouseButtonPress, QEvent.MouseButtonDblClick) or e.button() != Qt.LeftButton:
            return False
        n = self._klasor_okuna_mi(QPoint(e.pos()))
        if n is None:
            return False
        self.klasor_ac(n)
        return True

    def klasor_ac(self, n):
        self._bekleyeni_yaz()
        b, s = uyeler(self.s.katmanlar, n)[0].klasor, self.s
        yaz(s.katmanlar, n, acik=not b["acik"])
        if b["acik"] and no(s.katman()) == n:  # seçili katman gizlendi: klasör seçilsin
            s.klasor = n
        yaz(self.gecmis[self.sira][0], n, acik=not b["acik"])  # görünüm; geri alınacak iş değil
        self._yenile()

    def _coklu_secildi(self):
        s, secili = self.s, [self.satirlar[self.liste.row(o)] for o in self.liste.selectedItems()]
        if not secili:
            return
        s.klasor = secili[0] if len(secili) == 1 and isinstance(secili[0], int) else None
        kimlik = {id(k) for x in secili for k in (uyeler(s.katmanlar, x) if isinstance(x, int) else [x])}
        s.birlikte = [k for k in s.katmanlar if id(k) in kimlik] if len(kimlik) > 1 or s.klasor else []
        self._katman_goster()
        s.update()

    def _klasor_goster(self):
        """Sağdaki kartlar klasör seçiliyken klasörün ayarlarını gösterir."""
        s = self.s
        n = s.klasor
        i = self.karisim.findText(GECIRGEN)
        if n and i < 0:
            self.karisim.insertItem(0, GECIRGEN)
        elif not n and i >= 0:
            self.karisim.removeItem(i)
        kilitli = any(k.kilit for k in self._secilenler())
        for e in self.tek_katman:
            e.setEnabled(bool(s.w) and not s.birlikte and not kilitli)
        for e in self.maske_eylem:
            e.setEnabled(e.isEnabled() and not kilitli)
        for o in (self.maske_ekle_d, self.maske_sil_d, self.arka_sil_d):
            o.setEnabled(not kilitli)
        self.e_kilit.setText("Kilidi aç" if kilitli and all(k.kilit for k in self._secilenler()) else "Kilitle")
        self.e_klasor_coz.setEnabled(any(k.klasor for k in s.birlikte or [s.katman()] if k))
        if not n:
            if s.birlikte:
                self.secili_ad.setText(f"Seçili: {len(s.birlikte)} katman")
            elif s.katman():
                self.karisim.setCurrentText(s.katman().karisim)
            return
        b = uyeler(s.katmanlar, n)[0].klasor
        self.secili_simge.yaz("klasor")
        self.secili_ad.setText(f"Seçili: {b['ad']}")
        self.karisim.setCurrentText(b["karisim"])
        self.opaklik.yaz(b["opaklik"] * 100)
        self.karisim_satir.setHidden(False)
        for o in (self.vektor_panel, self.ayar_panel, *self.katman_dugme):
            o.setHidden(True)

    # --- işler ---

    def klasore_koy(self):
        """Seçili katmanlar yeni klasöre girer; tek katman seçiliyse ona kırpılılar da."""
        self._bekleyeni_yaz()
        s = self.s
        secili = list(s.birlikte)
        if not secili:
            bas, son = birim(s.katmanlar, s.aktif) if not s.katman().klasor else (s.aktif, s.aktif + 1)
            secili = s.katmanlar[bas:son]
        s.katmanlar, bilgi = topla(s.katmanlar, secili)
        s.aktif = next(i for i, k in reversed(list(enumerate(s.katmanlar))) if no(k) == bilgi["no"])
        s.klasor = bilgi["no"]
        self.adim()

    def klasoru_coz(self):
        """Klasör seçiliyse dağılır; katman seçiliyse yalnız o dışarı, klasörün üstüne çıkar."""
        self._bekleyeni_yaz()
        s = self.s
        if s.klasor:
            for k in uyeler(s.katmanlar, s.klasor):
                k.klasor = None
            s.klasor, s.birlikte = None, []
        else:
            for k in s.birlikte or [s.katman()]:
                if k.klasor:
                    son = birim(s.katmanlar, next(i for i, x in enumerate(s.katmanlar) if x is k))[1]
                    s.katmanlar.insert(son, k)
                    s.katmanlar.pop(next(i for i, x in enumerate(s.katmanlar) if x is k))
                    k.klasor, k.kirp = None, False
            duzelt(s.katmanlar)
            s.aktif = next(i for i, x in enumerate(s.katmanlar) if x is (s.birlikte or [k])[-1])
        self.adim()

    def _klasor_sirala(self, yon):
        """Klasör bütünüyle taşınır; katman klasörün kenarına gelince içine girer ya da dışına çıkar. İş görüldüyse True."""
        s, L = self.s, self.s.katmanlar
        if not any(k.klasor for k in L):
            return False
        if s.klasor:
            bas, son = birim(L, s.aktif)
            if yon > 0 and son < len(L):
                n = birim(L, son)[1]
                L[bas:n] = L[son:n] + L[bas:son]
            elif yon < 0 and bas:
                n = birim(L, bas - 1)[0]
                L[n:son] = L[bas:son] + L[n:bas]
            else:
                return True
            s.aktif = max(i for i, k in enumerate(L) if no(k) == s.klasor)
            self.adim()
            return True
        k, son = L[s.aktif], s.aktif + 1
        while not k.kirp and son < len(L) and L[son].kirp:
            son += 1
        j = son if yon > 0 else s.aktif - 1
        komsu = L[j] if 0 <= j < len(L) else None
        if no(komsu) == no(k):
            return False
        for x in L[s.aktif:son]:
            x.klasor = None if k.klasor else {**komsu.klasor, "acik": True}
        k.kirp = False
        if k.klasor:
            yaz(L, no(k), acik=True)
        duzelt(L)
        self.adim()
        return True

    def _klasor_sil(self):
        """Klasör ya da listede seçilen birden çok katman silinir."""
        s, giden = self.s, {id(k) for k in self.s.birlikte}
        if len(giden) > len(s.katmanlar) - s.en_az:
            self.statusBar().showMessage("Bütün katmanlar silinemez; en az biri kalır.", 5000)
            return
        if self._kilitli_mi():
            return
        self._bekleyeni_yaz()
        i = min(i for i, k in enumerate(s.katmanlar) if id(k) in giden)
        L = s.katmanlar
        for x, k in enumerate(L):  # tabanı giden katman daha alttakine kırpılıp kaybolmasın
            t = x
            while L[t].kirp:
                t -= 1
            k.kirp = k.kirp and id(L[t]) not in giden
        s.katmanlar = [k for k in L if id(k) not in giden]
        duzelt(s.katmanlar)
        s.aktif, s.klasor, s.birlikte = max(0, i - 1), None, []
        self.adim()

    def _klasor_cogalt(self):
        self._bekleyeni_yaz()
        s = self.s
        b, son = uyeler(s.katmanlar, s.klasor)[0].klasor, birim(s.katmanlar, s.aktif)[1]
        yeni_ = {**b, "no": yeni(s.katmanlar)["no"], "ad": b["ad"] + " kopya"}
        L = [k.kopya() for k in uyeler(s.katmanlar, s.klasor)]
        for k in L:
            k.klasor, k.bagli, k.kilit = yeni_, None, False
        s.katmanlar[son:son] = L
        s.aktif, s.klasor = son + len(L) - 1, yeni_["no"]
        self.adim()
