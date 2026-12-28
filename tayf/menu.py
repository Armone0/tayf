# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Ana menü: Tayf açılınca modül sorar. Logodaki ışık çubuğu renklerine ayrılıp modül kartlarına iner."""
import math
import time
from pathlib import Path

from PyQt5.QtCore import QElapsedTimer, QEvent, QPointF, QRect, QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QBrush, QColor, QCursor, QFont, QFontMetrics, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QPolygonF, QRadialGradient, QRegion
from PyQt5.QtWidgets import QAbstractButton, QHBoxLayout, QPushButton, QToolButton, QWidget

import gecis
import menuisik
import tema
from kisayol import AYARLAR, KOMUT_ARA
from moduller import DALLAR, MODULLER, PENCERELER
from parcalar import YerliMenu

IPUCU = "Fotoğrafı ya da projeyi bu pencereye sürükleyebilirsin; doğru modülde açılır."
TEK = Qt.AlignLeft | Qt.AlignVCenter
KART_BOY, KART_KISA, SATIR_ARA = 104, 84, 12  # yer daralınca önce kartlar KART_KISA'ya iner, sonra kollar kısalır
KOSE = 16  # kartın köşe yarıçapı
ARA, KOL, CUBUK_EN, CUBUK_BOY = 20, 46, 272, 12
SOLUK = 0.6  # seçili olmayan dalların ışık kolundaki parlaklık (1 tam)
KALKIS = 3  # üstüne gelinen kart bu kadar yükselir
GIRIS, KAYMA = 200, 24  # açılışta her kart bu sürede (ms), bu kadar aşağıdan gelir
KARE = 16  # ms, ışığın iki karesinin en kısa arası
AKIS = 320  # ms, ışığın koldan karta inmesi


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
    """Bir modülün ya da PENCERELER'deki bir pencerenin kartı. is_: açık iş varsa {"ad", "durum", "uyari"}, yoksa None."""

    def __init__(self, ebeveyn, sira):
        super().__init__(ebeveyn)
        self.ad, simge, self.tur, self.acik, koken = PENCERELER[sira] if sira in PENCERELER else MODULLER[sira]
        self.dal, self.is_ = next(i for i, (_, k) in enumerate(DALLAR) if sira in k), None
        self.vurgu, self.giris = 0.0, 1.0  # 0 sönük, 1 seçili; açılışta 0'dan 1'e belirir. Arası AnaMenu._yumusat ile geçilir
        self.durum = self.resim = None
        self.yer = QRect()  # menüdeki asıl yeri; geometry() kalkınca ve gelirken ondan ayrılır
        self.ust = any(k[0] == sira for _, k in DALLAR)  # ışık kolu bu karta iner
        self.simge = simge
        self.ipucu = f"{self.acik}\n{koken}".strip()
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.yaz(None)

    @property
    def renk(self):
        return tema.DAL[self.dal]  # tema değişince o da değişir

    @property
    def yazi_renk(self):
        r = QColor(tema.LOGO[self.dal])
        return r.lighter(118) if tema.KOYU else r

    def yaz(self, is_):
        self.is_ = is_
        self.setAccessibleName(f"{self.ad}: {self.tur}" + (f", {is_['ad']}, {is_['durum']}" if is_ else ""))
        self.setToolTip(self.ipucu + (f"\n\nAçık iş: {is_['ad']}\n{is_['durum']}" if is_ else ""))
        self.update()

    def yerles(self, yer=None):
        """Kalkan kartın alt kenarı yerinde kalır; yoksa alttan yaklaşan fare onu bir kaldırır bir indirirdi."""
        self.yer = yer or self.yer
        self.setGeometry(self.yer.adjusted(0, -round(KALKIS * self.vurgu), 0, 0).translated(0, round(KAYMA * (1 - self.giris))))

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
        """Işık arkada akarken kart da her karede yenilenir; değişmediyse hazır resmi basılır."""
        o = self.devicePixelRatioF()
        durum = self.yer.size(), self.vurgu, o, tema.AKTIF, bool(self.is_), self.parent().kol_en
        if durum != self.durum:
            self.durum, self.resim = durum, QPixmap(self.yer.size() * o)
            self.resim.setDevicePixelRatio(o)
            self.resim.fill(Qt.transparent)
            self._ciz(QPainter(self.resim))
        c = QPainter(self)
        c.setOpacity(self.giris)
        c.drawPixmap(0, 0, self.resim)

    def _ciz(self, c):
        c.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        w, h = self.yer.width(), self.yer.height()
        guc = tema.KART_ISIK[0] + (tema.KART_ISIK[1] - tema.KART_ISIK[0]) * self.vurgu
        kutu = QRectF(0, 0, w, h).adjusted(0.6, 0.6, -0.6, -0.6)
        isik, kenar = QRadialGradient(w / 2, 0, w * (0.66 if tema.KOYU else 0.8)), QLinearGradient(0, 0, 0, h)  # kolun ışığı üst kenardan karta dökülür
        for g, bas, son in ((isik, guc, 0), (kenar, 0.95, 0.12 if tema.KOYU else 0.35)):
            for yer, o in ((0, bas), (1, son)):
                r = QColor(self.renk)
                r.setAlphaF(o)
                g.setColorAt(yer, r)
        c.setPen(Qt.NoPen)
        c.setBrush(_karis(tema.TUVAL, tema.KART, 0.3) if tema.KOYU else QColor("#ffffff"))
        c.drawRoundedRect(kutu, KOSE, KOSE)
        c.setBrush(isik)
        c.setPen(QPen(QBrush(kenar), 1.2))
        c.drawRoundedRect(kutu, KOSE, KOSE)
        if self.ust:
            en = self.parent().kol_en
            c.fillRect(QRectF((w - en) / 2, 0, en, 4), QColor(self.renk))
        _kart_ici(c, QRectF(0, 0, w, h), tema._ciz(self.simge, "#f4f1ea" if tema.KOYU else tema.LOGO[self.dal], 108, 1.4), self.ad, self.tur, 21, "#ffffff" if tema.KOYU else tema.YAZI, self.yazi_renk, True)
        if self.is_:  # açık iş var; adı ve durumu ipucunda
            c.setPen(Qt.NoPen)
            c.setBrush(QColor(self.renk))
            c.drawEllipse(QPointF(w - 20, 20), 4, 4)


class AnaMenu(QWidget):
    secildi = pyqtSignal(int)        # modül
    mockup_istendi = pyqtSignal()
    dosya_istendi = pyqtSignal()
    birakildi = pyqtSignal(object)   # sürüklenen dosyanın yolu
    ayar_istendi = pyqtSignal()
    tema_istendi = pyqtSignal()
    ara_istendi = pyqtSignal()
    guncelle_istendi = pyqtSignal()
    egitim_istendi = pyqtSignal(int)  # modül; -1 yenilikler turu, -2 Ayzıt dersleri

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
        self.girdi, self.akan = None, {}  # açılıştan beri geçen ms (bitince None); dal: kolundan inen ışığın yeri, 0-1
        self.acildi = False
        self.isik, self.isik_saat = menuisik.Isik(), QElapsedTimer()
        self.isik_adim = QTimer(self, interval=KARE, timerType=Qt.PreciseTimer, timeout=self._isik_ilerle)  # Windows'ta kaba zamanlayıcı kare atlatır
        self.on = self.on_durum = None  # ışığın önünde duranların (kollar, adlar) hazır resmi ve neyi gösterdiği
        self.setAttribute(Qt.WA_OpaquePaintEvent)
        self.saat = QElapsedTimer()
        self.adimla = QTimer(self, interval=15, timeout=self._yumusat)
        self.birak = QTimer(self, singleShot=True, interval=180, timeout=self._vurguyu_birak)  # kartlar arasındaki boşlukta sönmesin
        self.setFocusPolicy(Qt.StrongFocus)  # açılınca hiçbir kart seçili görünmesin; Sekme tuşu ilk karta geçer
        self.kart = {k: Kart(self, k) for k in (*range(len(MODULLER)), *PENCERELER)}  # DALLAR'daki karşılığı: kart; yapılmamışların kartı yok
        self.kartlar = list(self.kart.values())  # önce modüller, sırasıyla
        for i in range(len(MODULLER)):
            self.kart[i].clicked.connect(lambda _, i=i: self.secildi.emit(i))
        self.kart["Mockup"].clicked.connect(lambda: self.mockup_istendi.emit())
        sirayla = [self.kart[x] for _, dal in DALLAR for x in dal if x in self.kart]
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
        m.addAction(tema.simge("kitap"), "Ayzıt dersleri...", lambda: self.egitim_istendi.emit(-2))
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
        self.guncelle_d = QToolButton(objectName="menudugme", icon=tema.simge("guncelle", tema.YAZI2), toolTip="Güncellemeleri denetle")
        self.guncelle_d.setAccessibleName("Güncellemeleri denetle")
        self.guncelle_d.clicked.connect(self.guncelle_istendi)
        self.tema_d, self.ayar_d = QToolButton(objectName="menudugme"), QToolButton(objectName="menudugme", text="Ayarlar")
        self.tema_d.clicked.connect(self.tema_istendi)
        self.tema_d.setAccessibleName("Tema")
        self.ayar_d.setIcon(tema.simge("ayarlar", tema.YAZI2))
        self.ayar_d.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.ayar_d.setShortcut(AYARLAR)
        self.ayar_d.setToolTip(f"Ayarlar ({AYARLAR})")
        self.ayar_d.clicked.connect(self.ayar_istendi)
        for b in (self.ara_d, self.guncelle_d, self.tema_d, self.ayar_d):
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
        elif e.type() == QEvent.WindowStateChange:
            self.isik_ayarla()

    def showEvent(self, e):
        super().showEvent(e)
        if not self.acildi:  # yalnız Tayf açılırken; modülden dönünce kart zaten yerine iner
            self.acildi = True
            if gecis.animasyon_acik():
                self._girisi_yaz(0)
                QTimer.singleShot(0, self._giris_basla)  # pencere ekrana çıkınca başlasın
        self.isik_ayarla()

    def hideEvent(self, e):
        super().hideEvent(e)
        self.isik_adim.stop()

    def _giris_basla(self):
        if self.findChild(gecis.Gecis):
            self._girisi_yaz(None)
        else:
            self._baslat()

    def _girisi_yaz(self, ms):
        self.girdi = ms
        for i, (_, dal) in enumerate(DALLAR):
            for j, k in enumerate(dal):
                if k in self.kart:
                    self.kart[k].giris = self._giris(i, j)
                    self.kart[k].yerles()
        self.update()

    def _giris(self, i, j):
        """Açılışta i. dalın j. kartı ne kadar geldi; -1 ışık kolunun kendisi. Kartlar soldan sağa, yukarıdan aşağı sırayla gelir."""
        if self.girdi is None:
            return 1.0
        return 1 - (1 - min(1, max(0, self.girdi - 25 * i - 55 * (j + 1)) / GIRIS)) ** 3

    def isik_ayarla(self):
        """Işık yalnız menü ekrandayken akar. Animasyonlar kapalıysa durur, ayarı kapalıysa hiç çizilmez."""
        if menuisik.ACIK and gecis.animasyon_acik() and self.isVisible() and not self.isMinimized():
            if not self.isik_adim.isActive():
                self.isik_saat.start()
                self.isik_adim.start(KARE)
        else:
            self.isik_adim.stop()
        self.update()

    def _isik_ilerle(self):
        sn = self.isik_saat.restart() / 1000
        if self.findChild(gecis.Gecis):  # üstünde geçiş oynarken bütün hız onun olsun
            return
        bas, f = time.perf_counter(), self.mapFromGlobal(QCursor.pos())
        self.isik.ilerle(sn, (f.x() / self.width(), 1 - f.y() / self.height()) if self.rect().contains(f) else None)
        self.isik.ciz(*self._noktalar())
        alan = QRegion(self.rect())
        for k in self.kartlar:  # kartın içi dolu, ışık yalnız yuvarlak köşelerinden görünür
            if k.giris == 1:
                alan -= QRegion(k.geometry().adjusted(5, 5, -5, -5))
        self.repaint(alan)
        sure = (time.perf_counter() - bas) * 1000
        self.isik_adim.setInterval(max(1, round(min(120, max(KARE, sure * 3)) - sure)))  # yavaş bilgisayarda bir çekirdeğin üçte birini geçmesin

    def _noktalar(self):
        """Menünün ekrandaki gerçek boyu; Windows'un ölçeği yüzde yüz değilse width() ve height()'ten büyüktür."""
        o = self.devicePixelRatioF()
        return round(self.width() * o), round(self.height() * o)

    def isler(self, liste):
        """Kartlara açık işleri yazar; sıra MODULLER'deki gibidir."""
        for k, is_ in zip(self.kartlar, liste):
            k.yaz(is_)
        for k in self.kartlar:
            k.vurgu = 0.0
        self.setFocus()
        self.vurgulu, self.parlak, self.akan = None, [1.0] * len(DALLAR), {}
        if self.girdi is None:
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
        if kart and (not self.vurgulu or kart.dal != self.vurgulu.dal):
            self.akan[kart.dal] = 0.0
        self.vurgulu = kart
        self._baslat()

    def _baslat(self):
        if not self.adimla.isActive():
            self.saat.start()
            self.adimla.start()

    def _yumusat(self):
        """Kartların ve ışık kollarının parlaklığını hedefine yaklaştırır; hepsi varınca durur."""
        ms = self.saat.restart() if gecis.animasyon_acik() else 1e6
        o = 1 - math.exp(-ms / 65)

        def yaklas(v, hedef):
            v += (hedef - v) * o
            return hedef if abs(hedef - v) < 0.01 else v

        surer = False
        if self.girdi is not None:
            surer, son = True, 25 * (len(DALLAR) - 1) + 55 * max(len(dal) for _, dal in DALLAR) + GIRIS
            self._girisi_yaz(self.girdi + ms if self.girdi + ms < son else None)
        for i, y in list(self.akan.items()):
            self.akan[i], surer = y + ms / AKIS, True
            if self.akan[i] >= 1:
                del self.akan[i]
            self.update()
        for k in self.kartlar:
            hedef = float(k is self.vurgulu)
            if k.vurgu != hedef:
                k.vurgu, surer = yaklas(k.vurgu, hedef), True
                k.yerles()
                k.update()
        for i in range(len(DALLAR)):
            hedef = float(not self.vurgulu or self.vurgulu.dal == i)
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
                if k in self.kart:
                    self.kart[k].yerles(r)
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
        """Işık akarken yalnız arka değişir; önündekiler kıpırdamıyorsa hazır resimleri basılır."""
        c, o = QPainter(self), self.devicePixelRatioF()
        if menuisik.ACIK:
            c.save()
            c.scale(1 / o, 1 / o)  # oran resme yazılırsa Qt onu kopyalar, ışığın sonraki kareleri ekrana gelmez
            c.drawImage(0, 0, self.isik.guncel(*self._noktalar()))
            c.restore()
        else:
            c.fillRect(self.rect(), QColor(menuisik.zemin()))
        if self.adimla.isActive() or self.girdi is not None:
            self._on_ciz(c)
            return
        durum = self.size(), o, tema.AKTIF, tuple(self.parlak), self.ipucu
        if durum != self.on_durum:
            self.on_durum, self.on = durum, QPixmap(QSize(*self._noktalar()))
            self.on.setDevicePixelRatio(o)
            self.on.fill(Qt.transparent)
            self._on_ciz(QPainter(self.on))
        c.drawPixmap(0, 0, self.on)

    def _on_ciz(self, c):
        c.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        W, n = self.width(), len(DALLAR)
        for i, ((ad, dal), yerler) in enumerate(zip(DALLAR, self.yerler)):
            orta, renk = QRectF(yerler[0]).center().x(), tema.DAL[i]
            yol, y0, y1 = self.kollar[i]
            g, son = QLinearGradient(0, y0, 0, y1), QColor(renk)
            g.setColorAt(0, son)
            son = _karis(menuisik.zemin(), renk, SOLUK + (1 - SOLUK) * self.parlak[i])  # saydam değil: kollar üst üste gelince leke olmasın
            g.setColorAt(1, son)
            if i in self.akan:  # üstüne gelinen dalın kolundan karta bir parıltı iner
                p, isilti = self.akan[i] * 1.4 - 0.2, _karis(renk, "#ffffff", 0.45)
                for yer, renk2 in ((p - 0.2, renk), (p, isilti), (p + 0.2, renk)):
                    if 0 < yer < 1:
                        g.setColorAt(yer, QColor(renk2))
            geldi = self._giris(i, -1)
            c.save()
            c.setClipRect(QRectF(0, 0, W, y0 + (y1 - y0) * geldi))
            c.fillPath(yol, g)
            c.restore()
            c.setOpacity(geldi)
            sol = i < n / 2  # dalın adı, kolun geldiği yönün tersinde, kartın kenarına yaslı durur
            r = QRectF(yerler[0].x() + 4 if sol else orta + KOL / 2 + 6, yerler[0].y() - 28, yerler[0].width() / 2 - KOL / 2 - 10, 22)
            if r.width() >= 80:  # dar pencerede kolların altında kalır
                _yazi(c, r.adjusted(14 if sol else 0, 0, 0 if sol else -14, 0), ad, 13, tema.YAZI2, True, (Qt.AlignLeft if sol else Qt.AlignRight) | Qt.AlignVCenter)
                c.setPen(Qt.NoPen)
                c.setBrush(QColor(renk))
                c.drawEllipse(QPointF(r.x() + 5 if sol else r.right() - 5, r.center().y() + 1), 3, 3)
            for j, (k, r) in enumerate(zip(dal, map(QRectF, yerler))):
                c.setOpacity(self._giris(i, j))
                r.translate(0, KAYMA * (1 - self._giris(i, j)))
                if not tema.KOYU and k in self.kart:  # açık zeminde kartı ayıran yumuşak gölge
                    c.setPen(Qt.NoPen)
                    c.setBrush(QColor(40, 35, 25, 3))
                    for e in range(0, 11, 2):
                        c.drawRoundedRect(r.adjusted(-e, 4 - e, e, 4 + e), KOSE + e, KOSE + e)
                if j:
                    ara = QRectF(orta - 3, r.y() - SATIR_ARA, 6, SATIR_ARA)
                    if k in self.kart:  # üstteki kart kalkınca arada boşluk kalmasın
                        ara.setTop(ara.y() - KALKIS)
                    c.fillRect(ara, son) if k in self.kart else c.fillRect(ara.adjusted(0, 4, 0, -4), _karis(menuisik.zemin(), son, 0.5))  # yapılmamışa kesik iner
                if k in self.kart:
                    continue
                c.setBrush(QColor(tema.PANEL))
                c.setPen(QPen(QColor(tema.CIZGI), 1, Qt.DashLine))
                c.drawRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), KOSE, KOSE)
                if not j:
                    c.fillRect(QRectF(orta - self.kol_en / 2, r.y(), self.kol_en, 4), QColor(renk))
                _kart_ici(c, r, tema._ciz("saat", _karis(tema.PANEL, renk, 0.45).name(), 108, 1.4), k, "Yakında", 18, tema.YAZI2, tema.YAZI3, False)
        c.setOpacity(1)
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
