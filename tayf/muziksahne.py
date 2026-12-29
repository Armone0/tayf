# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Korkut'un Sahne sekmesi: desenleri ve klipleri kutulardan canlı başlatma, çalınanı düzene yazma."""
from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import QColor, QPen, QPolygonF
from PyQt5.QtWidgets import QComboBox, QMenu, QPushButton

import beste
import dil
import sahne
import tema
from muzikparca import Resimli, Sor, nota_adi


class SahneGorunumu(Resimli):
    """Kutular. Tıklanan kutu sırası gelince başlar, çalana tıklanınca durur; sütun başlığı hepsini birden başlatır."""
    UST, ARA, EN_AZ = 34, 4, 20

    def __init__(self, P):
        super().__init__()
        self.P, self.uzerinde, self.tutulan, self.son = P, None, None, None
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.ClickFocus)
        self.setAccessibleName("Sahne")
        self.setMinimumHeight(self.UST + sahne.SATIR * self.EN_AZ)

    @property
    def SOL(self):
        """Sol sütunun eni: satırlardan birinin adı varsa ad da sığar."""
        return 124 if sahne.al(self.P.v)["satirlar"] else 44

    def kutu(self, i, j):
        g, b = (self.width() - self.SOL) / sahne.SUTUN, min((self.height() - self.UST) / sahne.SATIR, 64)
        return QRectF(self.SOL + j * g, self.UST + i * b, g - self.ARA, b - self.ARA)

    def yer(self, p):
        """(satır, sütun); satır -1 sütun başlığı, sütun -1 satırın durdurma düğmesi. Dışarıda None."""
        r = self.kutu(0, 0)
        i, j = int((p.y() - self.UST) // (r.height() + self.ARA)) if p.y() >= self.UST else -1, int((p.x() - self.SOL) // (r.width() + self.ARA)) if p.x() >= self.SOL else -1
        return (i, j) if i < sahne.SATIR and j < sahne.SUTUN and (i, j) != (-1, -1) else None

    def ciz(self, c):
        v = self.P.v
        s, f = sahne.al(v), c.font()
        c.setRenderHint(c.Antialiasing)
        f.setPixelSize(12)
        c.setFont(f)
        dolu = {tuple(h["yer"]): h for h in s["hucre"]}
        for j in range(sahne.SUTUN):
            r = self.kutu(0, j)
            r = QRectF(r.x(), 5, r.width(), self.UST - 9)
            var = any(y[1] == j for y in dolu)
            c.setPen(Qt.NoPen)
            c.setBrush(QColor(tema.SECILI if self.uzerinde == (-1, j) and var else tema.CUBUK))
            c.drawRoundedRect(r, 4, 4)
            if var:
                self._ucgen(c, r.x() + 13, r.center().y(), tema.YAZI)
            c.setPen(QColor(tema.YAZI if var else tema.YAZI3))
            c.drawText(r.adjusted(24, 0, -4, 0), Qt.AlignVCenter | Qt.AlignLeft, c.fontMetrics().elidedText(dil.c(s["adlar"].get(str(j)) or f"Sahne {j + 1}"), Qt.ElideRight, int(r.width() - 28)))
        for i in range(sahne.SATIR):
            r = self.kutu(i, 0)
            r = QRectF(8, r.y(), self.SOL - 14, r.height())
            c.setPen(Qt.NoPen)
            c.setBrush(QColor(tema.SECILI if self.uzerinde == (i, -1) else tema.CUBUK))
            c.drawRoundedRect(r, 4, 4)
            c.setBrush(QColor(tema.YAZI2))
            c.drawRect(QRectF((r.x() + 9) if s["satirlar"] else r.center().x() - 4, r.center().y() - 4, 8, 8))
            if ad := s["satirlar"].get(str(i)):
                c.setPen(QColor(tema.YAZI))
                c.drawText(r.adjusted(24, 0, -4, 0), Qt.AlignVCenter | Qt.AlignLeft, c.fontMetrics().elidedText(dil.c(ad), Qt.ElideRight, int(r.width() - 28)))
            for j in range(sahne.SUTUN):
                r, h = self.kutu(i, j), dolu.get((i, j))
                ust = self.uzerinde == (i, j)
                if not h:
                    c.setPen(QPen(QColor(tema.CIZGI), 1))
                    c.setBrush(QColor(tema.CUBUK) if ust else Qt.NoBrush)
                    c.drawRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), 4, 4)
                    if ust:
                        c.setPen(QColor(tema.YAZI2))
                        c.drawText(r, Qt.AlignCenter, "+")
                    continue
                ad, renk, _ = sahne.icerik(v, h)
                z = QColor(renk)
                c.setPen(Qt.NoPen)
                c.setBrush(z.lighter(112) if ust else z)
                c.drawRoundedRect(r, 4, 4)
                koyu = "#141414" if z.lightness() > 105 else "#ffffff"
                self._ucgen(c, r.x() + 13, r.center().y(), koyu)
                c.setPen(QColor(koyu))
                ek = {1: "bir kez", 2: "sonra sıradaki"}.get(h["bitince"], "")
                if h.get("nota") is not None:
                    ek = f"{nota_adi(h['nota'])}{', ' + ek if ek else ''}"
                ad, ek, m = dil.c(ad), dil.c(ek), c.fontMetrics()
                if r.height() < 40 or not ek:
                    c.drawText(r.adjusted(24, 0, -4, 0), Qt.AlignVCenter | Qt.AlignLeft, m.elidedText(ad + (f" · {ek}" if ek else ""), Qt.ElideRight, int(r.width() - 28)))
                else:
                    c.drawText(r.adjusted(24, 4, -4, -r.height() / 2), Qt.AlignVCenter | Qt.AlignLeft, m.elidedText(ad, Qt.ElideRight, int(r.width() - 28)))
                    c.drawText(r.adjusted(24, r.height() / 2, -4, -4), Qt.AlignVCenter | Qt.AlignLeft, m.elidedText(ek, Qt.ElideRight, int(r.width() - 28)))

    @staticmethod
    def _ucgen(c, x, y, renk):
        c.setPen(Qt.NoPen)
        c.setBrush(QColor(renk))
        c.drawPolygon(QPolygonF([QPointF(x - 4, y - 5), QPointF(x + 5, y), QPointF(x - 4, y + 5)]))

    def hal(self):
        """Ekranda değişen kısım: çalan kutular ve yüzde kaçında oldukları, bekleyenler, yanıp sönme."""
        P = self.P
        if not (P.sahnede and P.caliyor):
            return (), (), False
        c = []
        for i, (j, bas) in sorted(P.motor.sahne.items()):
            h = sahne.bul(P.v, i, j)
            if h:
                uzun = sahne.icerik(P.v, h)[2]
                c.append((i, j, int((max(P.tik - bas, 0) % uzun) / uzun * 100)))
        b = tuple(sorted((i, j) for i, (j, _) in P.motor.siradaki.items()))
        return tuple(c), b, bool(b) and int(P.tik // (beste.PPQ / 2)) % 2 == 0

    def yurut(self):
        h = self.hal()
        if h != self.son:
            self.son = h
            self.kipirda()

    def ustu(self, c):
        calan, bekleyen, yanik = self.hal()
        c.setRenderHint(c.Antialiasing)
        for i, j, oran in calan:
            r = self.kutu(i, j)
            c.setBrush(Qt.NoBrush)
            c.setPen(QPen(QColor("#ffffff"), 2))
            c.drawRoundedRect(r.adjusted(1, 1, -1, -1), 4, 4)
            c.fillRect(QRectF(r.x() + 4, r.bottom() - 6, (r.width() - 8) * oran / 100, 3), QColor("#ffffff"))
        if yanik:
            c.setBrush(Qt.NoBrush)
            c.setPen(QPen(QColor("#ffffff"), 2, Qt.DotLine))
            for i, j in bekleyen:
                c.drawRoundedRect((self.kutu(i, j) if j is not None else QRectF(8, self.kutu(i, 0).y(), self.SOL - 14, self.kutu(i, 0).height())).adjusted(1, 1, -1, -1), 4, 4)

    def mousePressEvent(self, e):
        y = self.yer(e.pos())
        if not y:
            return
        i, j = y
        dolu = sahne.bul(self.P.v, i, j) if i >= 0 and j >= 0 else None
        if e.button() == Qt.RightButton:
            self.P.sahne_kutu_menusu(i, j, e.globalPos())
        elif e.button() != Qt.LeftButton:
            return
        elif i < 0:
            self.P.sahne_baslat(j)
        elif j < 0:
            self.P.satir_durdur(i)
        elif not dolu:
            self.P.sahne_kutu_menusu(i, j, e.globalPos())
        elif e.modifiers() & (Qt.ShiftModifier | Qt.ControlModifier):
            self.tutulan = y
            self.setCursor(Qt.ClosedHandCursor)
        else:
            self.P.kutu_bas(i, j)

    def mouseMoveEvent(self, e):
        y = self.yer(e.pos())
        if y != self.uzerinde:
            self.uzerinde = y
            self.update()

    def mouseReleaseEvent(self, e):
        a, self.tutulan = self.tutulan, None
        if a:
            self.unsetCursor()
            b = self.yer(e.pos())
            if b and min(b) >= 0 and b != a:
                sahne.tasi(self.P.v, a, b, bool(e.modifiers() & Qt.ControlModifier))
                self.P.degisti()

    def mouseDoubleClickEvent(self, e):
        self.mousePressEvent(e)

    def leaveEvent(self, e):
        self.uzerinde = None
        self.update()


class Sahneli:
    """Muzik penceresinin sahne işlevleri."""

    def _sahne_kur(self, serit, alan):
        self.sahnede, self.tus_bekleyen, self.son_calis = False, None, None  # sahne çalıyor, tuş atanacak kutu, son çalışta olanlar
        self.sahne_oto = []  # kayıt açıkken oynatılan ayarlar: (tik, hedef, 0-1)
        self.sahneler = SahneGorunumu(self)
        self.sahneler.setToolTip("Tıkla: başlat ya da durdur · Shift ile sürükle: taşı · Ctrl ile sürükle: kopyala · Sağ tık: menü")
        self.s_bekle = QComboBox()
        self.s_bekle.addItems(sahne.BEKLE)
        self.s_bekle.setAccessibleName("Kutu ne zaman başlasın")
        self.s_bekle.activated.connect(lambda i: (sahne.yaz(self.v).update(bekle=i), self.degisti(notalar=False)))
        doldur, dur, self.s_yaz = QPushButton(tema.simge("zaman"), " Düzenden doldur"), QPushButton(tema.simge("sustur"), " Hepsini durdur"), QPushButton(tema.simge("aktar"), " Çalınanı düzene yaz")
        doldur.setToolTip("Sütunlara bölümleri, satırlara izleri koyar")
        self.s_yaz.setToolTip("Son canlı çalışını yeni bir düzene dizer; kayıt açıkken oynattığın düğmeler de otomasyon olur")
        doldur.clicked.connect(self.sahneyi_doldur)
        dur.clicked.connect(self.sahne_durdur)
        self.s_yaz.clicked.connect(self.sahneyi_yaz)
        return alan(serit(doldur, dur, None, "Başlama", self.s_bekle, self.s_yaz), self.sahneler)

    def _sahne_goster(self):
        self.s_bekle.setCurrentIndex(sahne.al(self.v)["bekle"])
        self.s_yaz.setEnabled(bool(self.son_calis) or self.sahnede and self.caliyor)
        self.sahneler.update()

    # --- çalma ---

    def _sahneye_gec(self):
        """Sahne kipinde çalmaya başlar; şarkı ya da desen çalıyorsa durur."""
        if self.sahnede and self.caliyor:
            return
        if self.caliyor:
            self.dur()
        if not self.motor.aygit:
            self.motor.aygiti_yenile()
        self.sahnede, self.sarki, self.sahne_oto = True, False, []
        self.tik = 0.0
        self.motor.sahne, self.motor.siradaki, self.motor.sahne_olay = {}, {}, []
        self.yukle_t.stop()
        self.yeni_nota = True
        self._motora_ver()
        self.motor.cal(0.0)
        self.caliyor = True
        self._kip_goster()
        self._sahne_goster()

    def _sahneden_cik(self):
        """Çalınanı saklar, desen kipine döner. Durduktan sonra çağrılır."""
        l = list(self.motor.sahne_olay)
        if any(j is not None for _, _, j in l):
            self.son_calis = l, max(self.sahne_tik, l[-1][0]), self.sahne_oto
        self.sahnede = False
        self.yeni_nota = True
        self._motora_ver()
        self._sahne_goster()

    def kutu_bas(self, i, j):
        """Kutuyu sırası gelince başlatır; çalıyorsa durdurur."""
        if not sahne.bul(self.v, i, j):
            return
        self._sahneye_gec()
        x = self.motor.sahne.get(i)
        self.motor.hucre(i, None if x and x[0] == j and i not in self.motor.siradaki else j, sahne.aralik(self.v))

    def sahne_baslat(self, j):
        """Sütundaki bütün kutular; sütunda kutusu olmayan satırlar susar."""
        dolu = {h["yer"][0] for h in sahne.al(self.v)["hucre"] if h["yer"][1] == j}
        if not dolu:
            return
        self._sahneye_gec()
        for i in range(sahne.SATIR):
            if i in dolu or i in self.motor.sahne or i in self.motor.siradaki:
                self.motor.hucre(i, j if i in dolu else None, sahne.aralik(self.v))

    def satir_durdur(self, i):
        if self.sahnede and self.caliyor:
            self.motor.hucre(i, None, sahne.aralik(self.v))

    def sahne_durdur(self):
        if self.sahnede and self.caliyor:
            self.dur()

    def _sahne_yurut(self):
        if self.sahnede and self.caliyor:
            self.sahne_tik = self.tik
        if self.sahneler.isVisible():
            self.sahneler.yurut()

    def _sahne_notasi(self, p):
        """Çalınan tuş bir kutuya atanmışsa kutuyu başlatır; tuş atanıyorsa kutuya yazar. Nota yutulduysa True."""
        if not self.sahneler.isVisible():
            self.tus_bekleyen = None
            return False
        if self.tus_bekleyen:
            h, self.tus_bekleyen = sahne.bul(self.v, *self.tus_bekleyen), None
            if h:
                for x in sahne.al(self.v)["hucre"]:
                    if x.get("nota") == p:
                        x["nota"] = None
                h["nota"] = p
                self.degisti(notalar=False)
                self.haber(f"{nota_adi(p)} tuşu artık bu kutuyu başlatır.")
            return True
        h = next((h for h in sahne.al(self.v)["hucre"] if h.get("nota") == p), None)
        if h:
            self.kutu_bas(*h["yer"])
        return bool(h)

    # --- düzenleme ---

    def sahne_kutu_menusu(self, i, j, yer):
        m = QMenu(self)
        self._kutu_menusu(m, i, j)
        if m.actions():
            m.exec_(yer)

    def _kutu_menusu(self, m, i, j):
        if j < 0:
            m.addAction("Bu satırı durdur", lambda: self.satir_durdur(i))
            m.addAction("Adını değiştir...", lambda: self.sahne_adlandir(i, True))
            return
        if i < 0:
            m.addAction("Adını değiştir...", lambda: self.sahne_adlandir(j))
            m.addAction("Sütunu boşalt", lambda: self._kutu_isi(lambda: [sahne.sil(self.v, x, j) for x in range(sahne.SATIR)]))
            return
        h = sahne.bul(self.v, i, j)
        a = m.addMenu("Deseni değiştir") if h else m
        for d in self.v["desenler"]:
            a.addAction(tema.renk_simgesi(d["renk"]), d["ad"], lambda d=d: self._kutu_isi(lambda: sahne.koy(self.v, i, j, {"desen": d["id"]})))
        klipler = {}
        for p in self.v["parcalar"]:
            if "klip" in p:
                klipler.setdefault((p["klip"]["ses"], p["klip"]["bas"], p["uzun"]), p)
        if klipler:
            a.addSeparator()
            for (ad, _, uzun), p in list(klipler.items())[:20]:
                a.addAction(tema.simge("dalga"), f"{ad} ({uzun / beste.olcu(self.v)[1]:.3g} ölçü)".replace(".", ","), lambda p=p: self._kutu_isi(lambda: sahne.koy(self.v, i, j, {"klip": p["klip"], "uzun": p["uzun"]})))
        if not h:
            return
        b = m.addMenu("Bitince")
        for n, ad in enumerate(sahne.BITINCE):
            e = b.addAction(ad, lambda n=n: self._kutu_isi(lambda: h.update(bitince=n)))
            e.setCheckable(True)
            e.setChecked(h["bitince"] == n)
        m.addAction("Tuş ata...", lambda: self.kutuya_tus(i, j))
        if h.get("nota") is not None:
            m.addAction(f"{nota_adi(h['nota'])} tuşunu kaldır", lambda: self._kutu_isi(lambda: h.update(nota=None)))
        if "desen" in h:
            m.addAction("Deseni aç", lambda: (self.desen_sec(h["desen"]), self.sekme.setCurrentIndex(1)))
        m.addSeparator()
        m.addAction("Kutuyu boşalt", lambda: self._kutu_isi(lambda: sahne.sil(self.v, i, j)))

    def _kutu_isi(self, f):
        f()
        self.degisti()

    def kutuya_tus(self, i, j):
        self.tus_bekleyen = i, j
        self.haber("Kutuyu başlatacak tuşa bas: MIDI klavye ya da bilgisayar klavyesi.")

    def sahne_adlandir(self, no, satir=False):
        ne = "satirlar" if satir else "adlar"
        ad, tamam = Sor.metin(self, "Satırın adı" if satir else "Sütunun adı", "Ad:", sahne.al(self.v)[ne].get(str(no), ""))
        if tamam:
            a = sahne.yaz(self.v)[ne]
            a.pop(str(no), None)
            if ad.strip():
                a[str(no)] = ad.strip()[:40]
            self.degisti(notalar=False)

    def sahneyi_doldur(self):
        if not self.v["parcalar"]:
            self.haber("Düzen boş. Boş bir kutuya tıklayıp desen seçebilirsin.")
            return
        self.sahne_durdur()
        n = sahne.duzenden(self.v)
        self.degisti()
        self.haber(f"{n} kutu dolduruldu. Sütun başlığına tıklayınca hepsi birden başlar.")

    def sahneyi_yaz(self):
        self.sahne_durdur()
        if not self.son_calis:
            self.haber("Önce sahnede bir şeyler çal.")
            return
        n = []
        self._duzen_isi(lambda: n.append(sahne.duzene(self.v, *self.son_calis)))
        self._sahne_goster()
        self.haber(f"\"Canlı çalış\" düzenine {n[0]} parça yazıldı." if n[0] else "Çalınan kutular artık yok, yazılacak bir şey kalmadı.")
