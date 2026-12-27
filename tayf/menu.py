# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Ana menü: Tayf açılınca modül sorar. Logodaki ışık çubuğu renklerine ayrılıp modül kartlarına iner."""
import math
from pathlib import Path

from PyQt5.QtCore import QElapsedTimer, QEvent, QPointF, QRect, QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QFontMetrics, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF
from PyQt5.QtWidgets import QAbstractButton, QHBoxLayout, QPushButton, QToolButton, QWidget

import gecis
import tema
from kisayol import AYARLAR, KOMUT_ARA
from parcalar import YerliMenu

# Sırası her yerde aynıdır: 0 fotoğraf, 1 stüdyo, 2 çizim, 3 sayfa, 4 müzik, 5 PDF, 6 piksel, 7 tasarım, 8 beyaz tahta. (ad, simge, tür, ne işe yarar, adı nereden)
MODULLER = (
    ("Ayzıt", "ayarlar", "Fotoğraf", "Işık, renk, maske ve onarım", "Adını güzellik tanrıçasından alır."),
    ("Ülgen", "katmanlar", "Katmanlar", "Fotoğraf birleştirme, afiş, arka plan silme", "Adını kat kat göğün yaratıcısından alır."),
    ("Tulpar", "kalem", "Çizim", "Logo, ikon ve şekiller", "Adını kanatlı attan alır."),
    ("Ulukayın", "sayfa", "Sayfalar", "Broşür, sunum, kartvizit ve PDF", "Adını yapraklı dünya ağacından alır."),
    ("Korkut", "nota", "Müzik", "Ritim, ezgi, çalgılar ve mikser", "Adını kopuzun atası sayılan Dede Korkut'tan alır."),
    ("Bitig", "metin_duzenle", "PDF", "Yazısını değiştir, imzala, birleştir, karart", "Adını eski Türkçedeki “yazı, kitap” sözünden alır."),
    ("Mergen", "pikseller", "Piksel", "Piksel çizim: simge, karakter, oyun resmi", "Adını okunu şaşırmayan bilge nişancıdan alır."),
    ("Umay", "tasarim", "Tasarım", "Hazır şablonla gönderi, hikâye, afiş", "Adını bereket tanrıçası Umay'dan alır."),
    ("Akana", "tahta", "Beyaz tahta", "Akış şeması, kroki, not: elle çizilmiş gibi", "Adını sonsuz sudan çıkıp yaratma ilhamı veren Ak Ana'dan alır."))
IPUCU = "Fotoğrafı ya da projeyi bu pencereye sürükleyebilirsin; doğru modülde açılır."
# Soldan sağa dallar, yukarıdan aşağı kartları: sayı MODULLER'deki sıradır, yazı daha yapılmamış modül. Renkler logodaki sıradadır.
DALLAR = (("Görsel", (1, 0, 7, "Mockup")), ("Çizim", (2, 6, 8, "Arayüz")), ("Yazı", (3, 5)), ("Ses ve video", (4, "Hareket")))
TEK = Qt.AlignLeft | Qt.AlignVCenter
KART_BOY, KART_KISA, SATIR_ARA = 104, 84, 12  # yer daralınca önce kartlar KART_KISA'ya iner, sonra kollar kısalır
ARA, KOL, CUBUK_EN, CUBUK_BOY = 20, 46, 272, 12
SOLUK = 0.6  # seçili olmayan dalların ışık kolundaki parlaklık (1 tam)


def _karis(a, b, o):
    """a ile b renklerinin arası; o 0'da a, 1'de b."""
    return QColor(tema.karis(QColor(a).name(), QColor(b).name(), o))


def _yazi(c, r, metin, boy, renk, kalin=False, hiza=Qt.AlignLeft | Qt.AlignTop | Qt.TextWordWrap):
    f = QFont("Segoe UI")
    f.setPixelSize(boy)
    f.setWeight(QFont.DemiBold if kalin else QFont.Normal)
    c.setFont(f)
    c.setPen(QColor(renk))
    if not hiza & Qt.TextWordWrap:
        metin = QFontMetrics(f).elidedText(metin, Qt.ElideMiddle, int(r.width()))
    c.drawText(r, int(hiza), metin)


def _kart_ici(c, r, simge, ad, tur, boy, renk, tur_renk, tur_kalin):
    """Kartın solunda simge, sağında ad ve türü. Dar kartta kenar boşlukları azalır."""
    x, yazi = (22, 76) if r.width() >= 220 else (12, 54)
    c.drawPixmap(QRectF(r.x() + x, r.center().y() - 18, 36, 36), simge, QRectF(simge.rect()))
    _yazi(c, QRectF(r.x() + yazi, r.center().y() - 28, r.width() - yazi - 8, 30), ad, boy, renk, True, TEK)
    _yazi(c, QRectF(r.x() + yazi, r.center().y() + 2, r.width() - yazi - 8, 22), tur, 13, tur_renk, tur_kalin, TEK)


class Kart(QAbstractButton):
    """Bir modülün kartı. is_: açık iş varsa {"ad", "durum", "uyari"}, yoksa None."""

    def __init__(self, ebeveyn, sira):
        super().__init__(ebeveyn)
        self.ad, simge, self.tur, self.acik, koken = MODULLER[sira]
        self.renk, self.is_ = next(r for r, (_, k) in zip(tema.LOGO, DALLAR) if sira in k), None
        self.vurgu = 0.0  # 0 sönük, 1 seçili; arası AnaMenu._yumusat ile geçilir
        self.ust = any(k[0] == sira for _, k in DALLAR)  # ışık kolu bu karta iner
        self.simge = simge
        self.ipucu = f"{self.acik}\n{koken}"
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.yaz(None)

    def yaz(self, is_):
        self.is_ = is_
        self.setAccessibleName(f"{self.ad}: {self.tur}" + (f", {is_['ad']}, {is_['durum']}" if is_ else ""))
        self.setToolTip(self.ipucu + (f"\n\nAçık iş: {is_['ad']}\n{is_['durum']}" if is_ else ""))
        self.update()

    def secili(self):
        return self.underMouse() or self.hasFocus()

    def enterEvent(self, e):
        super().enterEvent(e)
        self.parent().vurgula(self)

    def leaveEvent(self, e):
        super().leaveEvent(e)
        self.parent().vurgula()

    def focusInEvent(self, e):
        super().focusInEvent(e)
        self.parent().vurgula(self)

    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        self.parent().vurgula()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.click()
        else:
            super().keyPressEvent(e)

    def paintEvent(self, _):
        c = QPainter(self)
        c.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        w, h = self.width(), self.height()
        kalem = 1 + self.vurgu
        c.setBrush(_karis(tema.KART, tema.UZERI, self.vurgu))
        c.setPen(QPen(_karis(tema.KART_KENAR, self.renk, self.vurgu), kalem))
        c.drawRoundedRect(QRectF(0, 0, w, h).adjusted(kalem / 2, kalem / 2, -kalem / 2, -kalem / 2), 14, 14)
        if self.ust:
            en = self.parent().kol_en
            c.fillRect(QRectF((w - en) / 2, 0, en, 4), QColor(self.renk))
        _kart_ici(c, QRectF(0, 0, w, h), tema._ciz(self.simge, self.renk, 108, 1.4), self.ad, self.tur, 21, tema.YAZI, QColor(self.renk).lighter(118) if tema.KOYU else QColor(self.renk).darker(135), True)
        if self.is_:  # açık iş var; adı ve durumu ipucunda
            c.setPen(Qt.NoPen)
            c.setBrush(QColor(self.renk))
            c.drawEllipse(QPointF(w - 20, 20), 4, 4)


class AnaMenu(QWidget):
    secildi = pyqtSignal(int)        # modül
    dosya_istendi = pyqtSignal()
    birakildi = pyqtSignal(object)   # sürüklenen dosyanın yolu
    ayar_istendi = pyqtSignal()
    tema_istendi = pyqtSignal()
    ara_istendi = pyqtSignal()
    egitim_istendi = pyqtSignal(int)  # modül; -1 yenilikler turu
    modul_halkasi = None  # Ctrl + sağ tık; uygulama verir

    def __init__(self, kapat, beklet=None):
        super().__init__()
        self.kapat = kapat  # Tayf'ı kapatır; vazgeçilirse False döner
        self.beklet = beklet  # saatin yanına geçirir; seçenek kapalıysa False döner
        self.setWindowTitle("Tayf")
        self.setMinimumSize(900, 620)
        self.setAcceptDrops(True)
        self.ipucu = IPUCU
        self.kol_en = KOL
        self.vurgulu, self.parlak, self.kollar = None, [1.0] * len(DALLAR), []  # vurgulanan kart, dalların parlaklığı, ışık kollarının yolları
        self.saat = QElapsedTimer()
        self.adimla = QTimer(self, interval=15, timeout=self._yumusat)
        self.birak = QTimer(self, singleShot=True, interval=180, timeout=self._vurguyu_birak)  # kartlar arasındaki boşlukta sönmesin
        self.setFocusPolicy(Qt.StrongFocus)  # açılınca hiçbir kart seçili görünmesin; Sekme tuşu ilk karta geçer
        self.kartlar = [Kart(self, i) for i in range(len(MODULLER))]
        for i, k in enumerate(self.kartlar):
            k.clicked.connect(lambda _, i=i: self.secildi.emit(i))
        sirayla = [self.kartlar[x] for _, dal in DALLAR for x in dal if isinstance(x, int)]
        for a, b in zip(sirayla, sirayla[1:]):
            self.setTabOrder(a, b)
        self.alt = QWidget(self, objectName="bosluk")
        d = QHBoxLayout(self.alt)
        d.setContentsMargins(0, 0, 0, 0)
        d.setSpacing(8)
        self.ac_d, self.egitim_d = QPushButton(tema.simge("klasor"), " Dosya aç..."), QPushButton(tema.simge("kitap"), " Eğitim")
        self.ac_d.setShortcut("Ctrl+O")
        self.ac_d.setToolTip("Fotoğraf ya da proje aç (Ctrl+O)")
        self.ac_d.clicked.connect(self.dosya_istendi)
        m = YerliMenu(self.egitim_d, "ust")
        for i in (x for _, dal in DALLAR for x in dal if isinstance(x, int)):  # kartların sırası
            ad, simge, tur, *_ = MODULLER[i]
            m.addAction(tema.simge(simge), f"{ad}: {tur if tur.isupper() else tur.lower()}", lambda i=i: self.egitim_istendi.emit(i))
        m.addSeparator()
        m.addAction("Yenilikler turu", lambda: self.egitim_istendi.emit(-1))
        tema.menu_tak(self.egitim_d, m)
        self.son_d = QPushButton(tema.simge("saat"), " Son açılanlar")
        self.son_m = YerliMenu(self.son_d, "ust")  # açılırken uygulama doldurur
        tema.menu_tak(self.son_d, self.son_m)
        for b in (self.ac_d, self.son_d, self.egitim_d):
            b.setObjectName("hap")
            b.setIconSize(QSize(16, 16))
            d.addWidget(b)

        self.sag = QWidget(self, objectName="bosluk")
        d = QHBoxLayout(self.sag)
        d.setContentsMargins(0, 0, 0, 0)
        d.setSpacing(4)
        self.ara_d = QToolButton(objectName="menudugme", icon=tema.simge("ara", tema.YAZI2), toolTip=f"Komut, modül ya da dosya ara ({KOMUT_ARA})")
        self.ara_d.setAccessibleName("Komut ara")
        self.ara_d.setShortcut(KOMUT_ARA)
        self.ara_d.clicked.connect(self.ara_istendi)
        self.tema_d, self.ayar_d = QToolButton(objectName="menudugme"), QToolButton(objectName="menudugme", text="Ayarlar")
        self.tema_d.clicked.connect(self.tema_istendi)
        self.tema_d.setAccessibleName("Tema")
        self.ayar_d.setIcon(tema.simge("ayarlar", tema.YAZI2))
        self.ayar_d.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.ayar_d.setShortcut(AYARLAR)
        self.ayar_d.setToolTip(f"Ayarlar ({AYARLAR})")
        self.ayar_d.clicked.connect(self.ayar_istendi)
        for b in (self.ara_d, self.tema_d, self.ayar_d):
            b.setIconSize(QSize(16, 16))
            d.addWidget(b)
        self._tema_simgesi()

    def _tema_simgesi(self):
        """Düğme tıklanınca gelecek olanı gösterir: koyu temada güneş, açık temada ay."""
        self.tema_d.setIcon(tema.simge("parlaklik" if tema.KOYU else "ay", tema.YAZI2))
        self.tema_d.setToolTip("Açık temaya geç" if tema.KOYU else "Koyu temaya geç")

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() == QEvent.StyleChange and hasattr(self, "tema_d"):
            self._tema_simgesi()

    def isler(self, liste):
        """Kartlara açık işleri yazar; sıra MODULLER'deki gibidir."""
        for k, is_ in zip(self.kartlar, liste):
            k.yaz(is_)
            k.vurgu = 0.0
        self.setFocus()
        self.vurgulu, self.parlak = None, [1.0] * len(DALLAR)
        self.adimla.stop()
        self.birak.stop()
        self._yerles()

    def vurgula(self, kart=None):
        """Vurguyu karta geçirir; kart yoksa fare ya da odak hâlâ birindeyse ona, değilse az sonra söndürür."""
        kart = kart or next((k for k in self.kartlar if k.secili()), None)
        if not kart:
            self.birak.start()
            return
        self.birak.stop()
        self._gec(kart)

    def _vurguyu_birak(self):
        self._gec(None)

    def _gec(self, kart):
        self.vurgulu = kart
        if not self.adimla.isActive():
            self.saat.start()
            self.adimla.start()

    def _yumusat(self):
        """Kartların ve ışık kollarının parlaklığını hedefine yaklaştırır; hepsi varınca durur."""
        o = 1 - math.exp(-self.saat.restart() / 65) if gecis.animasyon_acik() else 1

        def yaklas(v, hedef):
            v += (hedef - v) * o
            return hedef if abs(hedef - v) < 0.01 else v

        surer = False
        for k in self.kartlar:
            hedef = float(k is self.vurgulu)
            if k.vurgu != hedef:
                k.vurgu, surer = yaklas(k.vurgu, hedef), True
                k.update()
        for i, (_, dal) in enumerate(DALLAR):
            hedef = float(not self.vurgulu or any(isinstance(x, int) and self.kartlar[x] is self.vurgulu for x in dal))
            if self.parlak[i] != hedef:
                self.parlak[i], surer = yaklas(self.parlak[i], hedef), True
                self.update()
        if not surer:
            self.adimla.stop()

    def _yerles(self):
        """Pencere daralınca önce kartlar biraz kısalır ki kollar uzun kalsın; sonra kollar, en son yine kartlar."""
        W, H, n = self.width(), self.height(), len(DALLAR)
        satir = max(len(dal) for _, dal in DALLAR)
        bos = H - 110 - 62 - CUBUK_BOY - (satir - 1) * SATIR_ARA  # kollara ve kartlara kalan yükseklik
        self.kol = max(70, min(232, bos - satir * KART_KISA - 8))
        kart = min(KART_BOY, (bos - self.kol - 8) // satir)
        self.ust = max(8, (bos - self.kol - satir * kart) // 2) + 62  # ışık çubuğunun üstü
        en = min(276, (W - 80 - (n - 1) * ARA) // n)
        x = (W - n * en - (n - 1) * ARA) // 2
        self.yerler = [[QRect(x + i * (en + ARA), self.ust + CUBUK_BOY + self.kol + j * (kart + SATIR_ARA), en, kart) for j in range(len(dal))]
                       for i, (_, dal) in enumerate(DALLAR)]
        for (_, dal), yerler in zip(DALLAR, self.yerler):
            for k, r in zip(dal, yerler):
                if isinstance(k, int):
                    self.kartlar[k].setGeometry(r)
        # kısa kol sert döner; dönüşün yarıçapından kalın olursa ucu kırılır
        uzak = max(abs(QRectF(y[0]).center().x() - W / 2 - (i - (n - 1) / 2) * 34) for i, y in enumerate(self.yerler))
        self.kol_en = min(KOL, round(0.72 * (self.kol + 8) ** 2 / uzak))
        self.kollar = [self._kol_yolu(W / 2 + (i - (n - 1) / 2) * 34, QRectF(y[0]).center().x()) for i, y in enumerate(self.yerler)]
        self.alt.adjustSize()
        self.alt.move((W - self.alt.width()) // 2, H - 88)
        self.sag.adjustSize()
        self.sag.move(W - self.sag.width() - 16, 14)
        self.update()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._yerles()

    def _kol_yolu(self, ust, alt):
        """Çubuktaki noktadan karta inen, eğrisi boyunca eşit kalınlıkta kol."""
        y0, y1 = self.ust + CUBUK_BOY - 6, self.ust + CUBUK_BOY + self.kol + 2
        orta, o = QPainterPath(QPointF(ust, y0)), y1 - y0
        orta.cubicTo(ust, y0 + o * 0.55, alt, y0 + o * 0.45, alt, y1)
        sol, sag, ince = [], [], min(34, self.kol_en)
        for j in range(61):
            t = j / 60
            p, a, g = orta.pointAtPercent(t), math.radians(orta.angleAtPercent(t)), (ince + (self.kol_en - ince) * t) / 2
            dx, dy = math.sin(a) * g, math.cos(a) * g
            sol.append(QPointF(p.x() + dx, p.y() + dy))
            sag.append(QPointF(p.x() - dx, p.y() - dy))
        yol = QPainterPath()
        yol.addPolygon(QPolygonF(sol + sag[::-1]))
        yol.setFillRule(Qt.WindingFill)
        return yol, y0, y1

    def paintEvent(self, _):
        c = QPainter(self)
        c.setRenderHint(QPainter.Antialiasing)
        W, n = self.width(), len(DALLAR)
        c.fillRect(self.rect(), QColor(tema.TUVAL))
        for i, ((ad, dal), yerler) in enumerate(zip(DALLAR, self.yerler)):
            orta, renk = QRectF(yerler[0]).center().x(), tema.LOGO[i]
            yol, y0, y1 = self.kollar[i]
            g, son = QLinearGradient(0, y0, 0, y1), QColor(renk)
            g.setColorAt(0, son)
            son = _karis(tema.TUVAL, renk, SOLUK + (1 - SOLUK) * self.parlak[i])  # saydam değil: kollar üst üste gelince leke olmasın
            g.setColorAt(1, son)
            c.fillPath(yol, g)
            sol = i < n / 2  # dalın adı, kolun geldiği yönün tersinde, kartın kenarına yaslı durur
            r = QRectF(yerler[0].x() + 4 if sol else orta + KOL / 2 + 6, yerler[0].y() - 28, yerler[0].width() / 2 - KOL / 2 - 10, 22)
            if r.width() >= 80:  # dar pencerede kolların altında kalır
                _yazi(c, r.adjusted(14 if sol else 0, 0, 0 if sol else -14, 0), ad, 13, tema.YAZI2, True, (Qt.AlignLeft if sol else Qt.AlignRight) | Qt.AlignVCenter)
                c.setPen(Qt.NoPen)
                c.setBrush(QColor(renk))
                c.drawEllipse(QPointF(r.x() + 5 if sol else r.right() - 5, r.center().y() + 1), 3, 3)
            for j, (k, r) in enumerate(zip(dal, map(QRectF, yerler))):
                if j:
                    ara = QRectF(orta - 3, r.y() - SATIR_ARA, 6, SATIR_ARA)
                    c.fillRect(ara, son) if isinstance(k, int) else c.fillRect(ara.adjusted(0, 4, 0, -4), _karis(tema.TUVAL, son, 0.5))  # yapılmamışa kesik iner
                if isinstance(k, int):
                    continue
                c.setBrush(QColor(tema.PANEL))
                c.setPen(QPen(QColor(tema.CIZGI), 1, Qt.DashLine))
                c.drawRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), 14, 14)
                if not j:
                    c.fillRect(QRectF(orta - self.kol_en / 2, r.y(), self.kol_en, 4), QColor(renk))
                _kart_ici(c, r, tema._ciz("saat", _karis(tema.PANEL, renk, 0.45).name(), 108, 1.4), k, "Yakında", 18, tema.YAZI2, tema.YAZI3, False)
        c.setPen(Qt.NoPen)
        c.setBrush(QColor("#f4f1ea" if tema.KOYU else tema.YAZI))
        c.drawRoundedRect(QRectF((W - CUBUK_EN) / 2, self.ust, CUBUK_EN, CUBUK_BOY), CUBUK_BOY / 2, CUBUK_BOY / 2)
        _yazi(c, QRectF(0, self.ust - 60, W, 40), "Ne yapmak istiyorsun?", 24, tema.YAZI, True, Qt.AlignCenter)
        _yazi(c, QRectF(20, self.height() - 42, W - 40, 20), self.ipucu, 12, tema.YAZI3, hiza=Qt.AlignCenter)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() and e.mimeData().urls()[0].isLocalFile():
            e.acceptProposedAction()

    def dropEvent(self, e):
        self.birakildi.emit(Path(e.mimeData().urls()[0].toLocalFile()))

    def closeEvent(self, e):
        """Çarpı, Ayarlar'da seçilmişse saatin yanında bekletir; yoksa Tayf kapanır."""
        if e.spontaneous() and self.beklet and self.beklet():
            e.ignore()
        else:
            e.setAccepted(self.kapat())
