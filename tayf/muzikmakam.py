# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Müzik penceresinin makam ve ritim kitaplığı bölümü: gam seçimi, makam penceresi, kendi makamların ve ritimlerin."""
import copy
import json

from PyQt5.QtCore import QSettings, Qt, QTimer
from PyQt5.QtWidgets import QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QSpinBox, QVBoxLayout

import beste
import besteci
import calgi
import makam
import ses
from muzikparca import GAMLAR, NOTA_AD, Sor


class MakamPenceresi(QDialog):
    """Makamın bilgisi ve kendi makamını kurma."""

    def __init__(self, P):
        super().__init__(P)
        self.P, self.calinan = P, []
        self.setWindowTitle("Makamlar")
        self.setMinimumWidth(460)
        self.liste, self.bilgi = QComboBox(), QLabel(wordWrap=True, textFormat=Qt.RichText)
        self.liste.setAccessibleName("Makam")
        self.liste.setMaxVisibleItems(24)
        self.liste.currentTextChanged.connect(self._goster)
        self.bilgi.setMinimumHeight(118)
        self.bilgi.setAlignment(Qt.AlignTop)
        self.sil_d = QPushButton("Sil")
        dinle, kullan, sakla = QPushButton("Dizisini dinle"), QPushButton("Kullan", objectName="ana"), QPushButton("Makamı sakla")
        for b, islev in ((self.sil_d, self.sil), (dinle, self.dinle), (kullan, self.kullan), (sakla, self.sakla)):
            b.setAutoDefault(False)
            b.clicked.connect(islev)
        kullan.setDefault(True)
        self.ad, self.araliklar = QLineEdit(placeholderText="Makamın adı", maxLength=30), QLineEdit()
        self.alt, self.ust, self.seyir, self.guclu, self.durak = QComboBox(), QComboBox(), QComboBox(), QSpinBox(), QComboBox()
        for o in (self.alt, self.ust):
            o.addItems(makam.CESNILER)
            o.activated.connect(self._cesni)
        self.seyir.addItems(makam.SEYIR)
        self.durak.addItems(NOTA_AD)
        self.durak.setCurrentIndex(9)
        self.guclu.setRange(2, 12)
        self.guclu.setButtonSymbols(QSpinBox.NoButtons)
        self.alt.setCurrentText("Hicaz dörtlüsü")
        self.ust.setCurrentText("Buselik beşlisi")
        self.araliklar.setToolTip("Sesler arasındaki koma sayıları, toplamı 53")
        self._cesni()
        d = QVBoxLayout(self)
        d.setSpacing(8)

        def satir(*l):
            s = QHBoxLayout()
            s.setSpacing(8)
            for x in l:
                if x is None:
                    s.addStretch(1)
                elif isinstance(x, str):
                    y = QLabel(x, objectName="ad")
                    y.setFixedWidth(78)
                    s.addWidget(y)
                else:
                    s.addWidget(x, 1 if isinstance(x, (QComboBox, QLineEdit, QSpinBox)) else 0)
            d.addLayout(s)
        satir(self.liste, self.sil_d)
        d.addWidget(self.bilgi)
        satir(None, dinle, kullan)
        d.addSpacing(8)
        d.addWidget(QLabel("Kendi makamım", objectName="altbaslik"))
        satir("Adı", self.ad)
        satir("Alt çeşni", self.alt, "Üst çeşni", self.ust)
        satir("Koma", self.araliklar)
        satir("Durak", self.durak, "Güçlü (ses)", self.guclu)
        satir("Seyir", self.seyir, "", sakla)
        self.uyari = QLabel(objectName="ipucu")
        d.addWidget(self.uyari)
        self.doldur(P.v["gam"][1])

    def doldur(self, secili):
        self.liste.blockSignals(True)
        self.liste.clear()
        self.liste.addItems(makam.liste(self.P.makamlarim()))
        self.liste.setCurrentText(secili)
        self.liste.blockSignals(False)
        self._goster()

    def secili(self):
        return makam.bul(self.liste.currentText(), self.P.makamlarim())

    def _goster(self, *_):
        m = self.secili()
        self.sil_d.setVisible(any(x["ad"] == m["ad"] for x in self.P.makamlarim()))
        dizi = []
        for g, s, a in zip(m["gam"], m["sent"], m["aralik"]):
            dizi += [f"<b>{NOTA_AD[(m['durak'] + g) % 12]}</b>" + (f"<small>{s:+d}</small>" if s else ""), f"<small style='color:#969696'>{a}</small>"]
        dizi.append(f"<b>{NOTA_AD[m['durak']]}</b>")
        durak = NOTA_AD[m["durak"]] + (f" ({m['durak_ad']})" if m["durak_ad"] else "")
        cesni = f"<br>Yapısı: {m['cesni']}" if m["cesni"] else ""
        self.bilgi.setText(f"Karar: <b>{durak}</b> · Güçlü: <b>{NOTA_AD[(m['durak'] + m['gam'][m['guclu']]) % 12]}</b> ({m['guclu'] + 1}. ses) · Seyir: <b>{m['seyir'].lower()}</b>{cesni}"
                           f"<br><br>{'&nbsp; '.join(dizi)}<br><br><span style='color:#969696'>Küçük sayılar komadır; + ve - işaretliler piyanodaki tuştan farkı (sent).</span>")

    def _cesni(self, *_):
        a, u = makam.aralik(self.alt.currentText()), makam.aralik(self.ust.currentText())
        self.araliklar.setText(" ".join(map(str, a + u)))
        self.guclu.setValue(len(a) + 1)

    def dinle(self):
        """Diziyi seçili kanalın sesiyle çıkar ve iner."""
        m = self.secili()
        k = 60 + m["durak"] - (12 if m["durak"] > 7 else 0)
        l = [k + g + s / 100 for g, s in zip(m["gam"], m["sent"])] + [k + 12]
        self.calinan = l + l[-2::-1]
        self._sonraki()

    def _sonraki(self):
        if self.calinan and self.P.kanal_no:
            self.P.motor.bas(self.P.kanal_no, self.calinan.pop(0), 100, ses.HIZ // 4)
            QTimer.singleShot(300, self._sonraki)

    def kullan(self):
        self.P.makam_sec(self.liste.currentText())
        self.accept()

    def done(self, x):
        self.calinan = []
        super().done(x)

    def sakla(self):
        try:
            m = makam.denetle({"ad": self.ad.text().strip(), "aralik": [int(x) for x in self.araliklar.text().replace(",", " ").split()], "guclu": self.guclu.value(),
                               "seyir": self.seyir.currentText(), "durak": self.durak.currentIndex()})
            if m["ad"] in makam.MAKAMLAR:
                raise ValueError("Bu adda hazır bir makam var, başka ad ver.")
        except ValueError as e:
            self.uyari.setText("Koma kutusuna yalnız sayı yaz." if "int()" in str(e) else str(e))
            return
        self.P.makam_sakla(m)
        self.uyari.setText(f"{m['ad']} saklandı, listede.")
        self.doldur(m["ad"] + makam.SON)

    def sil(self):
        self.P.makam_sil(self.secili()["ad"])
        self.doldur("")


class Makamli:
    """Muzik penceresine karışan bölüm."""

    def _sakli(self, ad, yeni=None):
        """Projelerden bağımsız duran liste (makamlarım, ritimlerim). yeni verilirse yazılır."""
        if not self.VERI:
            return yeni or []
        a = QSettings(str(self.VERI / "ayarlar.ini"), QSettings.IniFormat)
        if yeni is not None:
            a.setValue(f"muzik/{ad}", json.dumps(yeni))
        try:
            l = json.loads(a.value(f"muzik/{ad}", "[]"))
            return l if isinstance(l, list) else []
        except (TypeError, ValueError):
            return []

    # --- makamlar ---

    def makamlarim(self):
        """Saklananlar ve projenin yanında gelenler."""
        if self._makamlarim is None:
            self._makamlarim = []
            for m in self._sakli("makamlar"):
                try:
                    self._makamlarim.append(makam.denetle(m))
                except (KeyError, TypeError, ValueError):  # elle bozulmuş ayar dosyası
                    continue
        adlar = {m["ad"] for m in self.v.get("makamlar", ())}
        return self.v.get("makamlar", []) + [m for m in self._makamlarim if m["ad"] not in adlar]

    def makam_sakla(self, m):
        self.makamlarim()
        self._makamlarim = [x for x in self._makamlarim if x["ad"] != m["ad"]] + [m]
        self._sakli("makamlar", self._makamlarim)
        if any(x["ad"] == m["ad"] for x in self.v.get("makamlar", ())):
            self.v["makamlar"] = [m if x["ad"] == m["ad"] else x for x in self.v["makamlar"]]
            self.degisti(notalar=False)
        self._gamlari_doldur()

    def makam_sil(self, ad):
        self._makamlarim = [x for x in self._makamlarim or [] if x["ad"] != ad]
        self._sakli("makamlar", self._makamlarim)
        if any(x["ad"] == ad for x in self.v.get("makamlar", ())):
            self.v["makamlar"] = [x for x in self.v["makamlar"] if x["ad"] != ad]
            if self.v["gam"][1] == ad + makam.SON:
                self.v["gam"] = [self.v["gam"][0], "Yok"]
            self.degisti(notalar=False)
        self._gamlari_doldur()

    def _gamlari_doldur(self):
        self.gam.clear()
        self.gam.addItems(GAMLAR)
        self.gam.insertSeparator(self.gam.count())
        self.gam.addItems(makam.liste(self.makamlarim()))
        self.kok.setCurrentIndex(self.v["gam"][0])
        self.gam.setCurrentText(self.v["gam"][1])
        self.gama_yapis.setEnabled(self.v["gam"][1] != "Yok")
        self.koma_k.setVisible(bool(self.makam()))
        self.koma_k.blockSignals(True)
        self.koma_k.setChecked(bool(self.v.get("koma", 1)))
        self.koma_k.blockSignals(False)

    def makam(self):
        return makam.bul(self.v["gam"][1], self.v.get("makamlar", ()) or self.makamlarim())

    def makam_sec(self, ad):
        """Gam ya da makam seçer; makam alışılmış karar sesine geçer."""
        m = makam.bul(ad, self.makamlarim())
        if m:
            self.kok.setCurrentIndex(m["durak"])
            ozel = next((x for x in self.makamlarim() if x["ad"] == m["ad"]), None)
            if ozel and ozel not in self.v.get("makamlar", []):  # proje başka bilgisayarda da açılsın
                self.v.setdefault("makamlar", []).append(copy.deepcopy(ozel))
            self.statusBar().showMessage(f"{ad}: karar {NOTA_AD[m['durak']]}, güçlü {NOTA_AD[(m['durak'] + m['gam'][m['guclu']]) % 12]}, seyri {m['seyir'].lower()}.", 9000)
        self.gam.setCurrentText(ad)
        self._gam_yaz()

    def _gam_yaz(self):
        self.v["gam"] = [self.kok.currentIndex(), self.gam.currentText()]
        self.gama_yapis.setEnabled(self.v["gam"][1] != "Yok")
        self.koma_k.setVisible(bool(self.makam()))
        self.degisti(notalar=False)
        self.piyano.setFocus()

    def _koma_yaz(self, x):
        self.v["koma"] = int(x)
        self.degisti(notalar=False)
        self.piyano.update()

    def makam_penceresi(self):
        self._birak_hepsi()
        p = MakamPenceresi(self)
        p.setAttribute(Qt.WA_DeleteOnClose)
        p.exec_()
        self.piyano.setFocus()

    def gam_ortami(self):
        m = self.makam()
        return {"kok": self.v["gam"][0], "gam": m["gam"] if m else GAMLAR.get(self.v["gam"][1]), "makam": m, "koma": bool(m and self.v.get("koma", 1)), "olcu": self.olcu(False)[1]}

    def ince(self, p):
        """Tuşun makamdaki gerçek yeri, sent."""
        m = self.makam() if self.v.get("koma", 1) else None
        return makam.ince(m, self.v["gam"][0], p) if m and self.kanal()["tur"] not in ("davul", "kit") else 0

    def nota(self, t, uzun, p, guc=100):
        """Yeni nota; makam seçiliyse koma farkıyla."""
        x = self.ince(p)
        return [t, uzun, p, guc, 0] + ([x] if x else [])

    # --- ritimler ---

    def _ritim_menusu(self, m):
        m.clear()
        for grup, l in besteci.RITIMLER.items():
            a = m.addMenu(grup)
            for ad in l:
                a.addAction(ad, lambda grup=grup, ad=ad: self.ritim_koy(grup, ad))
        benim = self._sakli("ritimler")
        a = m.addMenu("Benim ritimlerim")
        for i, r in enumerate(benim):
            a.addAction(str(r.get("ad", "")) or "Adsız", lambda r=r: self.ritmimi_koy(r))
        if benim:
            a.addSeparator()
            s = a.addMenu("Sil")
            for i, r in enumerate(benim):
                s.addAction(str(r.get("ad", "")) or "Adsız", lambda i=i: self._sakli("ritimler", [x for j, x in enumerate(self._sakli("ritimler")) if j != i]))
        a.setEnabled(bool(benim))
        m.addSeparator()
        m.addAction("Bu deseni ritimlerime ekle...", self.ritim_sakla)
        m.addAction(f"{besteci.VELVELE}...", lambda: self.arac_ac(besteci.VELVELE, 0))

    def ritim_sakla(self, _=False, ad=None):
        d = self.desen()
        sesler = [{"ad": k["ad"], "tur": k["tur"], "ayar": k["ayar"], "nota": d["nota"][str(k["id"])]} for k in self.v["kanallar"] if d["nota"].get(str(k["id"])) and not calgi.sesleri(k["tur"], k["ayar"])]
        if not sesler:
            self.haber("Bu desende saklanacak nota yok. Kendi ses dosyalarınla çalan kanallar ritimlerine eklenmez.")
            return
        if ad is None:
            ad, tamam = Sor.metin(self, "Ritimlerime ekle", "Ritmin adı:", d["ad"])
            if not tamam or not ad.strip():
                return
        ad = ad.strip()[:40]
        self._sakli("ritimler", [r for r in self._sakli("ritimler") if r.get("ad") != ad] + [{"ad": ad, "uzun": d["uzun"], "olcu": d.get("olcu") or self.v.get("olcu") or [4, 4], "sesler": sesler}])
        self.statusBar().showMessage(f"{ad}, Ritimler menüsünde Benim ritimlerim altında.", 6000)

    def ritmimi_koy(self, r):
        try:
            v = beste.bos()  # elle bozulmuş ayar dosyası projeyi bozmasın
            v["kanallar"] = [beste.kanal(i, str(s["ad"]), s["tur"], s["ayar"]) for i, s in enumerate(r["sesler"], 1)]
            v["desenler"][0].update(uzun=r["uzun"], olcu=list(r["olcu"]), nota={str(i): copy.deepcopy(s["nota"]) for i, s in enumerate(r["sesler"], 1)})
            v = beste.denetle(v)
        except (KeyError, TypeError, ValueError, IndexError, AttributeError):
            self.haber("Bu ritim okunamadı.")
            return
        d = v["desenler"][0]
        self.ritim_yaz(r["ad"], d["uzun"], d["olcu"], {k["ad"]: (k["tur"], k["ayar"], d["nota"][str(k["id"])]) for k in v["kanallar"]})

    def ritim_koy(self, grup, ad):
        uzun, sesler = besteci.ritim(grup, ad)
        self.ritim_yaz(ad, uzun, [int(x) for x in ad[ad.index("(") + 1:-1].split("/")] if "(" in ad else None, {s: (*calgi.hazir(s), l) for s, l in sesler.items()})

    def ritim_yaz(self, ad, uzun, olcu, sesler):
        """Ritmi açık desene, o doluysa yeni desene yazar; eksik sesleri kanal olarak ekler."""
        d = self.desen()
        if any(d["nota"].values()):
            d = beste.desen_ekle(self.v)
            self.desen_no = d["id"]
        d.update(ad=ad, uzun=uzun)
        d.pop("olcu", None)
        if olcu:
            d["olcu"] = olcu
        for s, (tur, ayar, l) in sesler.items():
            k = next((k for k in self.v["kanallar"] if k["ad"] == s), None) or beste.kanal_ekle(self.v, tur, ayar, s)
            d["nota"][str(k["id"])] = l
        self.piyano.secim = []
        self.degisti()
        self._her_seyi_goster()
