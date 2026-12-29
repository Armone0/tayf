# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Umay'da saklanıp yeniden kullanılanlar: marka setleri (renk, yazı tipi, logo) ve yazı stilleri. Kullanıcının veri klasöründe durur."""
import json
import os
import re
import shutil
from pathlib import Path

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor, QCursor, QFont, QPixmap
from PyQt5.QtWidgets import QColorDialog, QComboBox, QFontComboBox, QHBoxLayout, QInputDialog, QMenu, QMessageBox, QPushButton

import dil
import dosya
import tasarim as T
import tema
from katman import resim_oku
from parcalar import kart
from tasarimparca import Izgara, Kutucuk, ciz

EN_COK = 60  # marka, renk, logo ya da stil


def marka_oku(d):
    """Dosyadaki marka; bozuk alan atlanır."""
    if not isinstance(d, dict) or not isinstance(d.get("ad"), str):
        return None

    def yazilar(a):
        return [x for x in d.get(a) or [] if isinstance(x, str)][:EN_COK] if isinstance(d.get(a), list) else []
    return {"ad": d["ad"][:60] or "Marka", "renkler": [QColor(r).name() for r in yazilar("renkler") if QColor(r).isValid()],
            "baslik": d["baslik"] if isinstance(d.get("baslik"), str) else "Montserrat", "govde": d["govde"] if isinstance(d.get("govde"), str) else "Poppins",
            "logolar": [x for x in yazilar("logolar") if Path(x).name == x]}


def depo_oku(yol):
    """{"markalar", "secili", "stiller"}. Dosya hiç okunamıyorsa kenara ayrılır ki üstüne yazılıp kaybolmasın."""
    d = {}
    try:
        d = json.loads(yol.read_text(encoding="utf-8"))
        if not isinstance(d, dict):
            raise ValueError
    except FileNotFoundError:
        pass
    except (OSError, ValueError):
        d = {}
        try:
            os.replace(yol, dosya.bos_ad(yol.with_suffix(".bozuk.json")))
        except OSError:
            pass
    listeler = [d[a] if isinstance(d.get(a), list) else [] for a in ("markalar", "stiller")]
    markalar, stiller = ([y for x in liste[:EN_COK] if (y := oku(x))] for liste, oku in zip(listeler, (marka_oku, T.stil_oku)))
    s = d.get("secili")
    return {"markalar": markalar, "secili": s if type(s) is int and 0 <= s < len(markalar) else 0, "stiller": stiller}


class MarkaBolumu:
    """Tasarim penceresinin Marka bölümü, yazı stilleri ve yazı tipi eşleri."""
    _depo = None

    # --- saklama ---

    @property
    def depo(self):
        if self._depo is None:
            self._depo = depo_oku(self.VERI / "marka.json") if self.VERI else depo_oku(Path("yok") / "marka.json")
        return self._depo

    def _depo_yaz(self):
        if self.VERI:
            self._dene("Saklanamadı", lambda: (self.VERI.mkdir(parents=True, exist_ok=True), dosya.bayt_yaz(self.VERI / "marka.json", json.dumps(self.depo, ensure_ascii=False).encode())))

    def marka(self):
        m = self.depo["markalar"]
        return m[self.depo["secili"]] if m else None

    def _logo_klasoru(self):
        d = self.VERI / "marka"
        d.mkdir(parents=True, exist_ok=True)
        return d

    # --- Marka bölümü ---

    def _marka_bolumu(self, d):
        self._baslik(d, "Marka", "Renklerini, yazı tiplerini ve logonu bir kez kaydet, her tasarımda tek tıkla kullan.")
        sayfa, s = d, QHBoxLayout()
        d = kart(sayfa, "Markan")
        self.m_kart = [d.parentWidget()]
        s.setSpacing(4)
        self.m_sec = QComboBox()
        self.m_sec.setAccessibleName("Marka seç")
        self.m_sec.activated.connect(self._marka_sec)
        s.addWidget(self.m_sec, 1)
        self.m_diger = QPushButton(tema.simge("diger"), "")
        self.m_diger.setAccessibleName("Marka işlemleri")
        self.m_diger.setToolTip("Adını değiştir ya da sil")
        m = QMenu(self)
        m.addAction("Adını değiştir...", self.marka_adlandir)
        m.addAction(tema.simge("sil"), "Markayı sil", self.marka_sil)
        self.m_diger.setMenu(m)
        s.addWidget(self.m_diger)
        d.addLayout(s)

        def dugme(yazi, f, simge=None, ipucu=None):
            b = QPushButton(tema.simge(simge, tema.VURGU_YAZI if simge == "palet" else tema.YAZI), f" {yazi}") if simge else QPushButton(yazi)
            b.setToolTip(ipucu or "")
            b.clicked.connect(lambda _: f())
            d.addWidget(b)
            return b
        self.m_uygula = dugme("Bu tasarıma uygula", self.marka_uygula, "palet", "Bütün sayfaların renkleri ve yazı tipleri markanınkine döner")
        self.m_uygula.setObjectName("ana")
        d = sayfa
        self.m_yeni = dugme("Yeni marka...", self.marka_ekle, "yeni")
        d = kart(sayfa, "Renkler")
        self.m_kart.append(d.parentWidget())
        self.m_renk = Izgara(None, 6, aralik=8)
        d.addWidget(self.m_renk)
        self.m_renk_ekle = dugme("Renk ekle...", self.marka_renk_ekle)
        self.m_renk_al = dugme("Bu tasarımın renklerini al", self.marka_renk_al)
        d = kart(sayfa, "Yazı tipleri")
        self.m_kart.append(d.parentWidget())
        self.m_font = {}
        for a, ad in (("baslik", "Başlık"), ("govde", "Metin")):
            f = self.m_font[a] = QFontComboBox()
            f.setAccessibleName(f"{ad} yazı tipi")
            f.setMinimumWidth(40)
            f.currentFontChanged.connect(lambda y, a=a: self._marka_font(a, y.family()))
            self._satir(d, ad, f)
        d = kart(sayfa, "Logolar")
        self.m_kart.append(d.parentWidget())
        self.m_logo = Izgara(None, 3, aralik=8)
        d.addWidget(self.m_logo)
        self.m_logo_ekle = dugme("Logo ekle...", self.marka_logo_sec)
        self._marka_goster()

    def _marka_goster(self):
        if "marka" not in self.sayfa_i and not hasattr(self, "m_logo_ekle"):
            return
        m = self.marka()
        self.m_sec.clear()
        self.m_sec.addItems([x["ad"] for x in self.depo["markalar"]] or ["Daha marka yok"])
        self.m_sec.setCurrentIndex(self.depo["secili"])
        for o in (self.m_sec, self.m_diger, self.m_uygula, self.m_renk_ekle, self.m_renk_al, self.m_logo_ekle, *self.m_font.values()):
            o.setEnabled(bool(m))
        for o in self.m_kart:  # marka yokken yalnız "Yeni marka" görünür
            o.setVisible(bool(m))
        self.m_yeni.setIcon(tema.simge("yeni", tema.YAZI if m else tema.VURGU_YAZI))
        self.m_yeni.setObjectName("" if m else "ana")
        self.m_yeni.style().unpolish(self.m_yeni)
        self.m_yeni.style().polish(self.m_yeni)
        for a, f in self.m_font.items():
            f.blockSignals(True)
            f.setCurrentFont(QFont(m[a] if m else "Montserrat"))
            f.blockSignals(False)

        def resim(r):
            p = QPixmap(78, 78)
            p.fill(QColor(r))
            p.setDevicePixelRatio(2)
            return p
        self.m_renk.doldur([self._silinen(Kutucuk(r, lambda r=r: resim(r), lambda _, r=r: self.renk_ver(r), 37, 37, pay=0, birak=False), "Seçili öğeye uygula",
                                          lambda i=i: self._marka_cikar("renkler", i)) for i, r in enumerate(m["renkler"] if m else [])])
        yollar = [(i, self._logo_klasoru() / x) for i, x in enumerate(m["logolar"])] if m and self.VERI else []
        self.m_logo.doldur([self._silinen(Kutucuk(y.stem, lambda y=y: self._kucuk_foto(str(y), 146), lambda q, y=y: self.kendi_oge(y, q), 82, 82), y.stem,
                                          lambda i=i: self._marka_cikar("logolar", i)) for i, y in yollar if y.is_file()])

    def _silinen(self, k, ipucu, sil):
        """Sağ tıkla listeden çıkarılan kutucuk."""
        def menu(_):
            m = QMenu(self)
            m.addAction(tema.simge("sil"), "Çıkar", sil)
            m.exec_(QCursor.pos())
        k.setToolTip(f"{ipucu}\nSağ tık: çıkar")
        k.setContextMenuPolicy(Qt.CustomContextMenu)
        k.customContextMenuRequested.connect(menu)
        return k

    def _marka_degisti(self):
        self._depo_yaz()
        self._marka_goster()

    def _marka_sec(self, i):
        if self.depo["markalar"]:
            self.depo["secili"] = i
            self._marka_degisti()

    def _ad_sor(self, baslik, ad):
        d = QInputDialog(self)
        d.setWindowTitle(baslik)
        d.setLabelText("Adı:")
        d.setTextValue(ad)
        d.setOkButtonText("Tamam")
        d.setCancelButtonText("Vazgeç")
        d.resize(340, d.height())
        return d.textValue().strip()[:60] if d.exec_() else ""

    def marka_ekle(self, ad=None):
        """Yeni marka, açık tasarımın renkleriyle başlar."""
        ad = ad or self._ad_sor("Yeni marka", "Markam")
        if not ad:
            return
        if len(self.depo["markalar"]) >= EN_COK:
            self.statusBar().showMessage(f"En çok {EN_COK} marka saklanır.", 6000)
            return
        self.depo["markalar"].append({"ad": ad, "renkler": T.renkler(self.sayfalar)[:6], "baslik": "Montserrat", "govde": "Poppins", "logolar": []})
        self.depo["secili"] = len(self.depo["markalar"]) - 1
        self._marka_degisti()

    def marka_adlandir(self):
        ad = self.marka() and self._ad_sor("Markanın adı", self.marka()["ad"])
        if ad:
            self.marka()["ad"] = ad
            self._marka_degisti()

    def marka_sil(self):
        m = self.marka()
        if m and QMessageBox.question(self, "Markayı sil", f'"{m["ad"]}" ve logoları silinsin mi? Tasarımların değişmez.') == QMessageBox.Yes:
            for i in reversed(range(len(m["logolar"]))):
                self._logo_dosyasi_sil(m["logolar"].pop(i))
            self.depo["markalar"].remove(m)
            self.depo["secili"] = 0
            self._marka_degisti()

    def _logo_dosyasi_sil(self, ad):
        if self.VERI:
            self._dene("Silinemedi", lambda: (self._logo_klasoru() / ad).unlink(missing_ok=True))

    def _marka_cikar(self, alan, i):
        silinen = self.marka()[alan].pop(i)
        if alan == "logolar":
            self._logo_dosyasi_sil(silinen)
        self._marka_degisti()

    def _marka_font(self, alan, font):
        if self.marka():
            self.marka()[alan] = font
            self._depo_yaz()

    def marka_renk_ekle(self, r=None):
        r = r or QColorDialog.getColor(QColor("#f25c54"), self, "Marka rengi")
        if QColor(r).isValid():
            self._renkleri_kat([QColor(r).name()])

    def marka_renk_al(self):
        self._renkleri_kat(T.renkler(self.sayfalar)[:12])

    def _renkleri_kat(self, yeni):
        m = self.marka()
        m["renkler"] = [*m["renkler"], *(r for r in yeni if r not in m["renkler"])][:24]
        self._marka_degisti()

    def marka_logo_sec(self):
        yol = self._resim_sor("Logo seç")
        if yol:
            self.marka_logo_ekle(Path(yol))

    def marka_logo_ekle(self, yol):
        """Logo kopyalanır: asıl dosya taşınsa da marka bozulmaz."""
        if not self.VERI:
            return

        def ekle():
            resim_oku(yol)  # açılmayan dosya saklanmasın
            ad = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "", yol.stem).strip(" .")[:60] or "Logo"
            hedef = dosya.bos_ad(self._logo_klasoru() / f"{ad}{yol.suffix.lower()}")
            shutil.copyfile(yol, hedef)
            self.marka()["logolar"].append(hedef.name)
        if self._dene("Logo eklenemedi", ekle):
            self._marka_degisti()

    def marka_uygula(self):
        m = self.marka()
        self._bitir()
        sayfalar = [*self.sayfalar, self.ana]
        var = T.renkler(sayfalar)
        if not var:
            self.statusBar().showMessage("Tasarım daha boş. Önce bir şablon seç ya da öğe ekle.", 6000)
            return
        if m["renkler"]:
            sayfalar = T.renk_degistir(sayfalar, T.palet_esle(var, m["renkler"]))
        self._hepsini_yaz(T.yazi_tipi_ver(sayfalar, m["baslik"], m["govde"]))
        self.bildir(f"✓ {m['ad']} bütün sayfalara uygulandı. Geri almak için Ctrl+Z.")

    def renk_ver(self, r):
        """Seçili yazı ve şekillerin rengi."""
        hedef = [k for k in self._hedefler() if k and (k.yazi or k.vektor)] if self.s.katman() else []
        if not hedef:
            self.statusBar().showMessage("Önce rengini değiştireceğin yazıyı ya da şekli seç.", 6000)
            return
        self._bekleyeni_yaz()
        for k in hedef:
            if k.yazi:
                k.yazi = {**k.yazi, "renk": r}
            else:
                k.vektor["dolgu" if k.vektor["dolgu"] or not k.vektor["cizgi"] else "cizgi"] = r
            k.degisti()
        self.adim()

    # --- yazı stilleri ve eşleri (Yazı bölümünde) ---

    def _stil_bolumu(self, d):
        self.stil_izgara = Izgara("Yazı stillerim", 2)
        d.addWidget(self.stil_izgara)
        b = QPushButton("Seçili yazının stilini sakla")
        b.setToolTip("Yazı tipi, boyu, rengi, aralığı, kavisi ve efekti saklanır")
        b.clicked.connect(self.stil_sakla)
        d.addWidget(b)
        self._stilleri_goster()

        def es(a, b):
            ust, alt = T.yazi(a, 0, 0, 500, 54 if len(a) > 12 else 74, tema.YAZI, a), T.yazi(dil.c(f"{b} ile"), 0, 0, 500, 40, tema.YAZI2, b)
            ust.y, alt.y = 72, 170  # satır yüksekliği yazı tipine göre değişir, ortaları aynı çizgide durur
            return ciz([ust, alt], 500, 224, 116, 52)
        d.addWidget(Izgara("Yakışan yazı tipleri", 2, [Kutucuk(f"{a} ve {b}", lambda a=a, b=b: es(a, b), lambda _, a=a, b=b: self.esi_uygula(a, b), 128, 62, birak=False)
                                                      for a, b in T.ESLER]))

    def _stilleri_goster(self):
        def resim(s):
            zemin = "#2c2c31" if T.parlaklik(s["renk"]) > 0.35 else "#d3cfc7" if tema.KOYU else "#f2efe9"
            k = T.yazi("Abc", 0, 0, 400, 80, s["renk"])
            k.yazi = {**k.yazi, **T.stil_yazisi({**s, "oran": 0.4, "hiza": "orta"}, 200, 200)}
            k.yazi["yuk"] = 200
            k.x, k.y = 200, 100 + (100 - k.duzen()[1] / 2 if k.kutulu() else 0)
            k.degisti()
            return ciz([k], 400, 200, 116, 58, zemin=zemin)
        self.stil_izgara.doldur([self._silinen(Kutucuk(f"{s['font']} stili", lambda s=s: resim(s), lambda _, s=s: self.stil_ver(s), 128, 70, birak=False), s["font"],
                                               lambda i=i: self._stil_sil(i)) for i, s in enumerate(self.depo["stiller"])])

    def stil_sakla(self):
        k = self.s.katman()
        if not (k and k.yazi):
            self.statusBar().showMessage("Önce stilini saklayacağın yazıyı seç.", 6000)
            return
        s = T.stil_al(k, self.s.w, self.s.h)
        if s not in self.depo["stiller"]:
            self.depo["stiller"] = [s, *self.depo["stiller"]][:EN_COK]
            self._depo_yaz()
            self._stilleri_goster()
        self.bildir("✓ Stil saklandı. Başka bir yazıyı seçip üstüne tıkla.")

    def _stil_sil(self, i):
        del self.depo["stiller"][i]
        self._depo_yaz()
        self._stilleri_goster()

    def stil_ver(self, s):
        """Seçili yazılara; yazı seçili değilse o stilde yeni yazı eklenir."""
        yazilar = [k for k in self._hedefler() if k.yazi and not k.kilit] if self.s.katman() else []
        if not yazilar:
            y = T.stil_yazisi(s, self.s.w, self.s.h)
            self._metin_koy({**y, "metin": dil.c("Yazın")}, None)
            return
        self._bekleyeni_yaz()
        for k in yazilar:
            y, orta = T.stil_yazisi(s, self.s.w, self.s.h, k.olcek), (k.x, k.y)
            if k.kutulu():
                self._genislet(k, y)
            self._kutu_uygula(k, {**y, "yuk": 0})
            k.x, k.y = orta
        self.adim()

    def esi_uygula(self, baslik, govde):
        self._bitir()
        if not any(k.yazi for s in self.sayfalar for k in s):
            self.statusBar().showMessage("Tasarımda daha yazı yok.", 5000)
            return
        self._hepsini_yaz(T.yazi_tipi_ver([*self.sayfalar, self.ana], baslik, govde))
        self.bildir(f"✓ Başlıklar {baslik}, metinler {govde} oldu.")
