# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Arayüz parçaları: arka plan işçisi, kaydırıcı, histogram, ton eğrisi, fotoğraf tuvali."""
import math
import re
import subprocess

import cv2
import numpy as np
from PyQt5.QtCore import QEvent, QMutex, QObject, QPoint, QPointF, QRectF, QSize, Qt, QThread, QTimer, QWaitCondition, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QIcon, QImage, QKeySequence, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QPolygonF
from PyQt5.QtWidgets import (QAction, QApplication, QDockWidget, QDoubleSpinBox, QFrame, QHBoxLayout, QLabel, QListWidget, QMainWindow, QMenu, QPushButton, QSizePolicy,
                             QSlider, QStyledItemDelegate, QToolBar, QToolButton, QVBoxLayout, QWidget)

import dil
import gecis
import islem
import tema
from kisayol import Kisayollu
from moduller import MODULLER

VURGU = tema.VURGU_QT


def qresim(a):
    h, w = a.shape[:2]
    return QImage(a.tobytes(), w, h, 3 * w, QImage.Format_RGB888).copy()


def resim_simgesi(resim, renk=None, soluk=False):
    """Listede seçilince de kendi renginde kalan küçük resim (Qt seçiliyi maviye boyar). renk: altına çekilen etiket şeridi."""
    p = QPixmap.fromImage(resim)
    if renk or soluk:
        c = QPainter(p)
        if soluk:
            c.fillRect(p.rect(), QColor(0, 0, 0, 170))
        if renk:
            c.fillRect(0, p.height() - max(4, p.height() // 12), p.width(), p.height(), QColor(renk))
        c.end()
    s = QIcon(p)
    s.addPixmap(p, QIcon.Selected)
    return s


def klasorde_goster(yol):
    subprocess.Popen(f'explorer /select,"{yol}"')


def aralik_oku(metin, n):
    """ "1-3, 5" gibi sayfa listesi -> sıralar (0'dan)."""
    L = []
    for p in filter(None, (x.strip() for x in metin.split(","))):
        m = re.fullmatch(r"(\d+)(?:\s*-\s*(\d+))?", p)
        a, b = (int(m[1]), int(m[2] or m[1])) if m else (0, 0)
        if not 1 <= a <= n or not 1 <= b <= n:
            raise ValueError(f'"{p}" anlaşılamadı. 1 ile {n} arasında, örnek: 1-3, 5')
        L += range(a - 1, b) if a <= b else range(a - 1, b - 2, -1)
    if not L:
        raise ValueError("Sayfa yazılmadı.")
    return L


SON_COK = 24  # "Son açılanlar"da saklanan dosya


class AnaPencere(Kisayollu, QMainWindow):
    """Fotoğraf, Katman Stüdyosu ve Çizim pencerelerinin ortak menü yardımcısı."""
    VERI = None  # kullanıcının veri klasörü; Fotoğraf penceresi verir
    kurtarma_dk = 1  # ara kaydın aralığı; 0 kapalı
    modulu_kapat = None  # pencerenin çarpısı: yalnız bu modülü kapatır; uygulama verir
    ayarlari_ac = None  # Ayarlar penceresini açar; uygulama verir
    BOLUM = 0  # modülün sırası (menu.MODULLER)
    _proje = None

    def __init__(self):
        super().__init__()
        self.foto_araclari = []  # fotoğraf yokken kapalı kalacak eylemler
        self.bildirim = QFrame(self, objectName="egitim")
        self.bildirim.yazi = QLabel(objectName="altbaslik")
        self.bildirim.goster = QPushButton("Klasörde göster")
        self.bildirim.goster.clicked.connect(self._bildirim_dugmesi)
        d = QHBoxLayout(self.bildirim)
        d.setContentsMargins(16, 10, 16, 10)
        d.setSpacing(14)
        d.addWidget(self.bildirim.yazi)
        d.addWidget(self.bildirim.goster)
        self.bildirim.hide()
        self.bildirim_sure = QTimer(self, singleShot=True, interval=8000, timeout=self.bildirim.hide)

    @property
    def proje(self):
        """Açık işin proje dosyası. Açılınca ya da kaydedilince dosya "Son açılanlar"a girer."""
        return self._proje

    @proje.setter
    def proje(self, yol):
        self._proje = yol
        if yol:
            self.son_ekle(yol)

    def son_acilanlar(self):
        """[(yol, modül)], en yenisi önce."""
        return [(y, i) for y, i in (o for o in self._ini("son_isler") or [] if isinstance(o, list) and len(o) == 2) if isinstance(y, str) and type(i) is int and 0 <= i < len(MODULLER)]

    def son_ekle(self, yol):
        yeni = [str(yol), self.BOLUM]
        self._ini("son_isler", [yeni, *([y, i] for y, i in self.son_acilanlar() if y != yeni[0])][:SON_COK])

    def kurtarma_kur(self):
        """Ara kaydı başlatır. Modül kurulurken yeri belliyse kendisi çağırır; dosyayla açılan modülde sonradan Pencere.kurtarma_baslat."""
        self.kurtar_isci = Isci(self, True)
        self.kurtar_isci.hata.connect(lambda _, m: self.statusBar().showMessage(f"Ara kayıt yazılamadı: {m}", 8000))
        self.kurtarma_saat = QTimer(self, timeout=self.kurtarma_yaz)
        self.kurtarma_araligi(self.kurtarma_dk)

    def kurtarma_araligi(self, dk):
        self.kurtarma_saat.start(dk * 60000) if dk else self.kurtarma_saat.stop()

    def _bildirim_dugmesi(self):
        if self.bildirim.islev:
            self.bildirim.hide()
            self.bildirim.islev()
        else:
            klasorde_goster(self.bildirim.yol)

    def bildir(self, metin, yol=None, dugme=None):
        """Çalışma alanının üstünde bildirim. yol verilirse iş bitmiştir: klasör düğmesi çıkar, bildirim bir süre sonra kapanır.
        dugme: klasör düğmesinin yerine (yazı, işlev)."""
        b, m = self.bildirim, self.centralWidget().geometry()
        b.yol, b.islev = yol, dugme and dugme[1]
        b.goster.setText(dugme[0] if dugme else "Klasörde göster")
        b.yazi.setText(b.yazi.fontMetrics().elidedText(dil.c(metin), Qt.ElideMiddle, max(120, m.width() - 220)))
        b.goster.setVisible(bool(yol or dugme))
        b.adjustSize()
        b.move(m.center().x() - b.width() // 2, m.top() + 16)
        b.show()
        b.raise_()
        self.bildirim_sure.start() if yol or dugme else self.bildirim_sure.stop()

    def _bos_ekran(self, tuval, baslik, aciklama, dugmeler):
        """Açık iş yokken tuvalin ortasında duran karşılama. dugmeler: (yazı, simge, işlev); ilki asıl düğmedir."""
        b = QWidget(tuval, objectName="bos")
        b.setCursor(Qt.ArrowCursor)
        b.resize(460, 210)
        d = QVBoxLayout(b)
        d.setContentsMargins(24, 30, 24, 26)
        d.setSpacing(10)
        for metin, ad in ((baslik, "bosbaslik"), (aciklama, "ipucu")):
            o = QLabel(metin, objectName=ad)
            o.setAlignment(Qt.AlignCenter)
            d.addWidget(o)
        d.addSpacing(8)
        s = QHBoxLayout()
        s.addStretch(1)
        for i, (ad, simge, islev) in enumerate(dugmeler):
            x = QPushButton(tema.simge(simge, tema.YAZI if i else tema.VURGU_YAZI), f" {ad}", objectName="" if i else "ana")
            x.clicked.connect(lambda _, f=islev: f())
            s.addWidget(x)
        s.addStretch(1)
        d.addLayout(s)
        tuval.installEventFilter(_Ortala(b))  # düzen kullanılmaz: kart pencerenin en az genişliğini büyütmesin
        return b

    def _eylem(self, menu, ad, islev, kisayol=None, secmeli=False, foto=True, grup=None):
        e = QAction(ad, self, checkable=secmeli)
        if kisayol:
            e.setShortcut(QKeySequence(kisayol))
        e.triggered.connect((lambda v: islev(v)) if secmeli else (lambda _: islev()))
        if grup:
            grup.addAction(e)
        if foto:
            self.foto_araclari.append(e)
        menu.addAction(e)
        return e

    def _ust_aktar(self, e):
        """Üst çubuktaki amber düğmenin eylemi. Menüdekinden ayrıdır: koyu simgesi menünün koyu zemininde görünmez."""
        a = QAction(tema.simge("aktar", tema.VURGU_YAZI), "Dışa aktar", self)
        a.setIconText(" Dışa aktar")
        a.setToolTip(f"Dışa aktar ({e.shortcut().toString(QKeySequence.NativeText)})")
        a.triggered.connect(e.trigger)
        e.changed.connect(lambda: a.setEnabled(e.isEnabled()))
        e.setIcon(tema.simge("aktar"))
        return a

    def _basilacak(self):
        """Yazdırılacak sayfalar: (ad, ciz, adet, açık sayfa, dpi); yazdırılacak bir şey yoksa None."""
        return self._onizlenen()

    def yazdir(self):
        if (a := self._basilacak()) and not QApplication.activeModalWidget():
            from yazdir import YazdirPenceresi  # yazıcı kitaplığı yalnız gerekince yüklenir
            YazdirPenceresi(self, *a).exec_()

    def showEvent(self, e):
        super().showEvent(e)
        if not self._menuler_ferah:
            self._menuler_ferah = True
            for m in self.findChildren(QMenu):
                m.aboutToShow.connect(lambda m=m: self._menu_ferahlat(m))

    @staticmethod
    def _menu_ferahlat(m):
        """Qt menüyü en uzun yazı kısayola değecek kadar dar açıyor; araya boşluk koyar."""
        satir = [e for e in m.actions() if not e.isSeparator() and e.isVisible()]
        if any(e.isCheckable() for e in satir) and all(e.icon().isNull() for e in satir):
            duz = next((e for e in satir if not e.isCheckable()), None)
            if duz:  # simgesiz menüde Qt yalnız işaretlenen satırları içeri alıyor; saydam bir simge hepsini hizalar
                bos = QPixmap(16, 16)
                bos.fill(Qt.transparent)
                duz.setIcon(QIcon(bos))
        if any(e.shortcut() for e in m.actions()):
            m.setMinimumWidth(0)
            QApplication.sendEvent(m, QEvent(QEvent.StyleChange))  # ölçü yeniden hesaplansın
            m.setMinimumWidth(max(m.actionGeometry(e).width() for e in m.actions()) + 34)  # 10: menünün kenarları; menü iki sütuna bölünebilir
            QApplication.sendEvent(m, QEvent(QEvent.StyleChange))

    _menuler_ferah = False
    ust_cubuk = ust_ana = None
    e_panel = {}  # Korkut'ta yok
    _cubuk_genis = 0

    def resizeEvent(self, e):
        """Dar pencerede üst çubuk yalnız simgeye döner; yoksa sağdaki Dışa aktar düğmesi » menüsüne düşer."""
        super().resizeEvent(e)
        c = self.ust_cubuk
        if not c:
            return
        if c.toolButtonStyle() == Qt.ToolButtonTextBesideIcon:
            self._cubuk_genis = c.sizeHint().width()
        genis = self.width() >= self._cubuk_genis
        c.setToolButtonStyle(Qt.ToolButtonTextBesideIcon if genis else Qt.ToolButtonIconOnly)
        self.ust_ana.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)

    def _gonder_menusu(self, dosya_menu):
        """Açık işi öbür modüllere yollayan menü; üst çubuktaki Gönder düğmesi de bunu açar."""
        self.gonder_menu = dosya_menu.addMenu(tema.simge("gonder"), "Gönder")
        self.foto_araclari.append(self.gonder_menu.menuAction())
        return self.gonder_menu

    def _gonder_dugmesi(self, cubuk):
        e = self.gonder_menu.menuAction()
        e.setToolTip("Açık işi başka bir modüle gönder")
        e.setIconText(" Gönder")
        cubuk.addAction(e)
        self.gonder_d = cubuk.widgetForAction(e)
        self.gonder_d.setObjectName("gonder")
        self.gonder_d.setPopupMode(QToolButton.InstantPopup)
        for x in self.gonder_menu.actions():
            x.setShortcutVisibleInContextMenu(True)

    def menu_dugmesi(self, cubuk, git):
        """Çubuğun başına ana menü düğmesini koyar; git(-1) çağrılır."""
        e = QAction(tema.simge("menu"), "Ana menü", self, shortcut="Ctrl+Home", toolTip="Öbür modüller (Ctrl+Home). Açık işin yerinde kalır.")
        e.setIconText(" Ana menü")
        e.triggered.connect(lambda: git(-1))
        cubuk.addAction(e)
        self.menu_d = cubuk.widgetForAction(e)
        cubuk.addSeparator()

    SOL_PANEL = "Sol panel", "Sol paneli"  # solda yalnız araç çubuğu olan pencere kendi adını yazar

    def _panel_dugmeleri(self, menu, cubuk):
        """Yan panelleri gizleyen eylemler: menüde ikisi de, üst çubukta her biri kendi tarafındaki uçta durur."""
        self.e_panel = {}
        menu.addSeparator()
        for yan, ad, tus in (("sol", self.SOL_PANEL[0], "F8"), ("sag", "Sağ panel", "F7")):
            e = self.e_panel[yan] = self._eylem(menu, ad, lambda _, y=yan: self._panel_degistir(y), tus, True, foto=False)
            e.setIcon(tema.simge((f"panel_{yan}", f"panel_{yan}_acik"), tema.YAZI2, tema.YAZI2))
            e.setPriority(QAction.LowPriority)  # yalnız simge
            if yan == "sol":
                cubuk.insertAction(cubuk.actions()[1], e)  # Ana menü düğmesinin yanına
            else:
                cubuk.addAction(e)
            cubuk.widgetForAction(e).setObjectName("panel")
            self.panel_goster(yan, True)

    def _yan(self, yan):
        """O kenardaki paneller; solda araç çubuğu da sayılır."""
        dok, cubuk = (Qt.LeftDockWidgetArea, Qt.LeftToolBarArea) if yan == "sol" else (Qt.RightDockWidgetArea, Qt.RightToolBarArea)
        return ([o for o in self.findChildren(QDockWidget) if self.dockWidgetArea(o) == dok]
                + [o for o in self.findChildren(QToolBar) if self.toolBarArea(o) == cubuk])

    def _panel_degistir(self, yan):
        L = self._yan(yan)
        acik = any(o.isHidden() for o in L)
        gecis.paneli_kaydir(self, L, yan == "sag", lambda: self.panel_goster(yan, acik))

    def panel_goster(self, yan, acik):
        """Kenardaki panelleri birlikte açar ya da gizler; çalışma alanı boşalan yere yayılır."""
        for o in self._yan(yan):
            o.setVisible(acik)
        e = self.e_panel[yan]
        e.setChecked(acik)
        e.setToolTip(f"{self.SOL_PANEL[1] if yan == 'sol' else 'Sağ paneli'} {'gizle' if acik else 'göster'} ({e.shortcut().toString()})")


class YerliMenu(QMenu):
    """Düğmesinin üstünde ("ust") ya da sağında ("sag") açılan menü; Qt'ninki aşağı açılıp başka yerleri örtüyor."""

    def __init__(self, dugme, yon):
        super().__init__(dugme)
        self.dugme, self.yon = dugme, yon

    def showEvent(self, e):
        super().showEvent(e)
        d, ekran = self.dugme, QApplication.desktop().availableGeometry(self.dugme)
        p = d.mapToGlobal(QPoint(0, -self.height() - 4) if self.yon == "ust" else QPoint(d.width() + 4, 0))
        self.move(max(ekran.left(), min(p.x(), ekran.right() - self.width())), max(ekran.top(), min(p.y(), ekran.bottom() - self.height())))


def ayrac(d, bosluk=10):
    """Panelde iki işi birbirinden ayıran ince çizgi ve altındaki boşluk."""
    c = QFrame(objectName="ayrac")
    c.setFixedHeight(1)
    d.addWidget(c)
    d.addSpacing(bosluk)


class SimgeEtiketi(QLabel):
    """Rengini çizerken temadan alan simge."""

    def __init__(self, ad="", renk=None, boy=16):
        super().__init__()
        self.renk, self.boy = renk or tema.VURGU, boy
        self.setFixedSize(boy, boy)
        self.yaz(ad)

    def yaz(self, ad):
        self.simge = ad and tema.simge(ad, self.renk)
        self.update()

    def paintEvent(self, _):
        if self.simge:
            self.simge.paint(QPainter(self), self.rect())


def kart(d, baslik="", *sagda):
    """Panelde başlıklı, yuvarlak köşeli bölüm; içinin düzenini döndürür (kendisi parentWidget()). sagda: başlığın sağında duranlar."""
    w = QWidget(objectName="kart")
    w.setAttribute(Qt.WA_StyledBackground)
    k = QVBoxLayout(w)
    k.setContentsMargins(10, 8, 9, 10)
    k.setSpacing(5)
    if baslik:
        w.baslik = b = QLabel((baslik if dil.KOD != "tr" and dil.c(baslik) == baslik else baslik.replace("i", "İ")).upper(), objectName="kartbaslik")
        b.setAccessibleName(baslik)
        f = b.font()
        f.setLetterSpacing(QFont.AbsoluteSpacing, 1)
        b.setFont(f)
        if sagda:
            s = QHBoxLayout()
            s.setSpacing(4)
            s.addWidget(b, 1)
            for o in sagda:
                s.addWidget(o)
            k.addLayout(s)
        else:
            k.addWidget(b)
    d.addWidget(w)
    return k


def bos_karti_gizle(*kartlar):
    """İçinde görünen bir şey kalmayan kart yer kaplamaz."""
    for w in kartlar:
        w.setVisible(any(not o.isHidden() for o in w.findChildren(QWidget, options=Qt.FindDirectChildrenOnly) if o is not w.baslik))


class RenkTekeri(QWidget):
    """Yön rengi, merkeze uzaklık miktarı verir. Çift tık sıfırlar."""
    degisti = pyqtSignal(float, float)  # ton 0..360, miktar 0..100
    basildi = pyqtSignal()
    secili = False

    def __init__(self, ad):
        super().__init__()
        self.ton = self.miktar = 0.0
        self.setFixedSize(84, 84)
        self.setCursor(Qt.CrossCursor)
        self.setToolTip(f"{ad}: noktayı istediğin renge sürükle · Çift tıkla: sıfırla")
        self.setAccessibleName(f"{ad} renk tekeri")
        y, x = np.mgrid[0:168, 0:168].astype(np.float32) - 83.5
        r = np.hypot(x, y) / 80
        hsv = np.dstack([np.degrees(np.arctan2(-y, x)) % 360, np.minimum(r, 1) * 0.75, np.full_like(r, 0.8)])
        renk = cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB)
        alfa = np.clip((1 - r) * 80 + 0.5, 0, 1)[..., None]
        a = (np.dstack([renk, np.ones_like(r)]) * alfa * 255).astype(np.uint8).copy()
        self.resim = QImage(a.data, 168, 168, 672, QImage.Format_RGBA8888_Premultiplied).copy()

    def sec(self, secili):
        self.secili = secili
        self.update()

    def yaz(self, ton, miktar):
        self.ton, self.miktar = ton, miktar
        self.update()

    def _al(self, e):
        d = e.localPos() - QPointF(42, 42)
        uz = min(math.hypot(d.x(), d.y()) / 40, 1)
        if uz:
            self.yaz(math.degrees(math.atan2(-d.y(), d.x())) % 360, uz * 100)
            self.degisti.emit(round(self.ton), round(self.miktar))

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.basildi.emit()
            self._al(e)

    def mouseMoveEvent(self, e):
        if e.buttons() & Qt.LeftButton:
            self._al(e)

    def mouseDoubleClickEvent(self, _):
        self.yaz(0.0, 0.0)
        self.degisti.emit(0.0, 0.0)

    def paintEvent(self, _):
        c = QPainter(self)
        c.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        c.setOpacity(1 if self.isEnabled() else 0.3)
        c.drawImage(QRectF(0, 0, 84, 84), self.resim)
        if self.secili:
            c.setPen(QPen(VURGU, 1.5))
            c.drawEllipse(QPointF(42, 42), 41, 41)
        a, r = math.radians(self.ton), self.miktar / 100 * 40
        q = QPointF(42 + r * math.cos(a), 42 - r * math.sin(a))
        for renk, kalin in ((Qt.black, 3.5), (Qt.white, 1.8)):
            c.setPen(QPen(renk, kalin))
            c.drawEllipse(q, 5, 5)


class Isci(QThread):
    """İşleri sırayla yürütür. tek=True ise bekleyenlerden yalnızca en yenisi kalır."""
    bitti = pyqtSignal(object, object)
    hata = pyqtSignal(object, str)

    def __init__(self, ebeveyn, tek):
        super().__init__(ebeveyn)
        self.tek, self.isler, self.kilit, self.sinyal, self.dur = tek, [], QMutex(), QWaitCondition(), False
        self.start()

    def ekle(self, etiket, is_):
        self.kilit.lock()
        if self.tek:
            self.isler.clear()
        self.isler.append((etiket, is_))
        self.sinyal.wakeOne()
        self.kilit.unlock()

    def bosalt(self):
        """Başlamamış işleri iptal eder; kaç tane olduğunu döndürür."""
        self.kilit.lock()
        n = len(self.isler)
        self.isler.clear()
        self.kilit.unlock()
        return n

    def cikar(self, etiket):
        """Başlamamış tek işi iptal eder; iş başlamışsa ya da yoksa False."""
        self.kilit.lock()
        n = len(self.isler)
        self.isler[:] = [x for x in self.isler if x[0] is not etiket]
        oldu = len(self.isler) < n
        self.kilit.unlock()
        return oldu

    def kapat(self):
        """Kuyruktaki işler bitince iş parçacığını kapatır."""
        self.kilit.lock()
        self.dur = True
        self.sinyal.wakeOne()
        self.kilit.unlock()
        self.wait()

    def run(self):
        while True:
            self.kilit.lock()
            while not self.isler and not self.dur:
                self.sinyal.wait(self.kilit)
            if not self.isler:
                self.kilit.unlock()
                return
            etiket, is_ = self.isler.pop(0)
            self.kilit.unlock()
            try:
                self.bitti.emit(etiket, is_())
            except Exception as e:  # iş parçacığı sınırı: hata arayüzde gösterilir
                self.hata.emit(etiket, str(e) or type(e).__name__)


class _Cubuk(QSlider):
    """İnce ray; değişen kısım sıfır noktasından itibaren dolar."""
    sifirla = pyqtSignal()

    def __init__(self, sifir, renkler):
        super().__init__(Qt.Horizontal)
        self.sifir, self.renkler = sifir, renkler
        self.setAttribute(Qt.WA_Hover)
        self.setFixedHeight(26)
        self.setMinimumWidth(88)
        self.setFocusPolicy(Qt.StrongFocus)

    def _x(self, v):
        return 4 + (v - self.minimum()) / (self.maximum() - self.minimum()) * (self.width() - 8)

    def _fareye(self, e):
        oran = (e.localPos().x() - 4) / (self.width() - 8)
        self.setValue(round(self.minimum() + min(max(oran, 0), 1) * (self.maximum() - self.minimum())))

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._fareye(e)

    def mouseMoveEvent(self, e):
        if e.buttons() & Qt.LeftButton:
            self._fareye(e)

    def mouseReleaseEvent(self, e):
        pass

    def mouseDoubleClickEvent(self, e):
        self.sifirla.emit()

    def wheelEvent(self, e):
        e.ignore()  # panel kaydırılırken ayar yanlışlıkla değişmesin

    def paintEvent(self, _):
        c = QPainter(self)
        c.setRenderHint(QPainter.Antialiasing)
        c.setPen(Qt.NoPen)
        ray, x, x0 = QRectF(4, 11.5, self.width() - 8, 3), self._x(self.value()), self._x(self.sifir)
        if self.renkler:
            g = QLinearGradient(ray.topLeft(), ray.topRight())
            for i, r in enumerate(self.renkler):
                g.setColorAt(i / (len(self.renkler) - 1), QColor(r))
            c.setOpacity(1 if self.isEnabled() else 0.35)
            c.setBrush(g)
            c.drawRoundedRect(ray, 1, 1)
        else:
            c.setBrush(QColor(tema.RAY))
            c.drawRoundedRect(ray, 1, 1)
            if self.minimum() < self.sifir < self.maximum():
                c.fillRect(QRectF(x0 - 0.5, 8.5, 1, 9), QColor(tema.SIFIR))
            if self.isEnabled():
                c.fillRect(QRectF(min(x, x0), 11.5, abs(x - x0), 3), VURGU)
        canli = self.isEnabled() and (self.underMouse() or self.hasFocus())
        if canli:
            c.setOpacity(0.25)
            c.setBrush(VURGU)
            c.drawRoundedRect(QRectF(x - 6, 3, 12, 20), 6, 6)
            c.setOpacity(1)
        c.setBrush(VURGU if canli else QColor(tema.TUTAMAC if self.isEnabled() else tema.KAPALI))
        c.setPen(QPen(QColor(tema.PANEL), 1))
        c.drawRoundedRect(QRectF(x - 3.5, 5.5, 7, 15), 3.5, 3.5)


class _Kutu(QDoubleSpinBox):
    def wheelEvent(self, e):
        e.ignore()


class _Ortala(QObject):
    """Kartı, üstünde durduğu tuvalin ortasında tutar; dar tuvalde kart da daralır."""

    def __init__(self, kart):
        super().__init__(kart)
        self.kart = kart

    def eventFilter(self, o, e):
        if e.type() == QEvent.Resize:
            en = min(460, o.width() - 16)
            self.kart.setGeometry((o.width() - en) // 2, (o.height() - 210) // 2, en, 210)
        return False


class KartCizer(QStyledItemDelegate):
    """Sayfa listelerinde küçük resmi ortaya, numarayı altına koyar."""

    def initStyleOption(self, o, i):
        super().initStyleOption(o, i)
        o.decorationPosition = o.Top
        o.decorationAlignment = o.displayAlignment = Qt.AlignCenter


class Kaydirici(QWidget):
    degisti = pyqtSignal(float)
    simge = None  # bütün kaydırıcılar aynı simgeyi paylaşır

    def __init__(self, etiket, az, cok, adim=1, sifir=0, renkler=None, arac=False, birim="", bolen=1):
        """arac=True: fotoğraf ayarı değil araç ayarı; baştan dolar, değişti diye işaretlenmez.
        bolen: kutuda değerin bölünmüşü yazar (saniyenin onda biri tutulur, saniye görünür); az, cok, deger() ve sinyal bölünmemiştir."""
        super().__init__()
        self.adim, self.sifir, self.arac, self.bolen, self.isaret = adim, sifir, arac, bolen, None
        self.ad = QLabel(etiket, objectName="ad")
        self.ad.setFixedWidth(108)
        self.kutu = _Kutu(objectName="deger")
        self.kutu.setDecimals(2 if adim / bolen < 0.1 else 1 if adim / bolen < 1 else 0)
        self.kutu.setRange(az / bolen, cok / bolen)
        self.kutu.setSingleStep(adim / bolen)
        self.kutu.setButtonSymbols(QDoubleSpinBox.NoButtons)
        self.kutu.setKeyboardTracking(False)
        self.kutu.setAlignment(Qt.AlignRight)
        self.kutu.setPrefix("%") if birim == "%" else self.kutu.setSuffix(birim)
        self.kutu.setFixedSize(52, 20)
        self.kutu.setAccessibleName(etiket)
        self.cubuk = _Cubuk(round((az if arac else sifir) / adim), renkler)
        self.cubuk.setRange(round(az / adim), round(cok / adim))
        self.cubuk.setPageStep(max(1, round((cok - az) / adim / 20)))
        self.cubuk.setAccessibleName(etiket)
        self.cubuk.setToolTip("Sıfırlamak için çift tıkla")
        Kaydirici.simge = Kaydirici.simge or tema.simge("sola", tema.YAZI2)
        self.sifirla = QToolButton(objectName="sifirla", icon=self.simge, toolTip=f"{etiket}: sıfırla")
        self.sifirla.setAccessibleName(f"{etiket}: sıfırla")
        self.sifirla.setIconSize(QSize(12, 12))
        self.sifirla.setFixedSize(18, 20)
        self.sifirla.setFocusPolicy(Qt.TabFocus)
        yer = self.sifirla.sizePolicy()
        yer.setRetainSizeWhenHidden(True)  # belirip kaybolurken kaydırıcı oynamasın
        self.sifirla.setSizePolicy(yer)
        d = QHBoxLayout(self)
        d.setContentsMargins(0, 0, 0, 0)
        d.setSpacing(4)
        d.addWidget(self.ad)
        d.addWidget(self.cubuk, 1)
        d.addWidget(self.kutu)
        d.addWidget(self.sifirla)
        self.setFixedHeight(26)
        self.yaz(sifir)
        self.cubuk.valueChanged.connect(lambda v: self._yeni(v * self.adim))
        self.kutu.valueChanged.connect(lambda v: self._yeni(v if bolen == 1 else round(v * bolen)))
        self.cubuk.sifirla.connect(lambda: self._yeni(self.sifir))
        self.sifirla.clicked.connect(self._sifirla)

    def yasla(self, ad_en=None):
        """Sayı sağ kenara yaslanır, sıfırlama oku onun solunda belirir. ad_en: adın genişliği; None ise ad ve sayı üstte, çubuk altta boydan boya."""
        d = self.layout()
        d.removeWidget(self.sifirla)
        if ad_en:
            self.ad.setFixedWidth(ad_en)
            d.insertWidget(2, self.sifirla)
            return self
        for o in (self.ad, self.cubuk, self.kutu):
            d.removeWidget(o)
        self.ad.setMinimumWidth(0)
        self.ad.setMaximumWidth(16777215)
        ust = QHBoxLayout()
        ust.setSpacing(4)
        ust.addWidget(self.ad, 1)
        ust.addWidget(self.sifirla)
        ust.addWidget(self.kutu)
        dikey = QVBoxLayout()
        dikey.setSpacing(0)
        dikey.addLayout(ust)
        dikey.addWidget(self.cubuk)
        d.addLayout(dikey)
        self.setFixedHeight(42)
        return self

    def _sifirla(self):
        self.cubuk.setFocus()  # düğme gizlenince odak başka yere kaçmasın
        self._yeni(self.sifir)

    def _yeni(self, v):
        self.yaz(v)
        self.degisti.emit(float(v))

    def yaz(self, v):
        """Sinyal göndermeden değeri gösterir."""
        for o, x in ((self.cubuk, round(v / self.adim)), (self.kutu, v / self.bolen)):
            o.blockSignals(True)
            o.setValue(x)
            o.blockSignals(False)
        self.cubuk.update()
        oynadi = abs(v - self.sifir) > 1e-6
        self.sifirla.setVisible(oynadi)
        isaret = not self.arac and oynadi
        if isaret != self.isaret:  # stil yenilemek pahalı; yalnızca durum değişince
            self.isaret = isaret
            for o in (self.ad, self.kutu):
                o.setProperty("degisti", isaret)
                o.style().unpolish(o)
                o.style().polish(o)

    def deger(self):
        return self.kutu.value() if self.bolen == 1 else round(self.kutu.value() * self.bolen)


class ResimIzgarasi(QListWidget):
    """Küçük resimler üç eşit sütunda; sağda boşluk kalmaz."""
    SATIR = 84

    def __init__(self):
        super().__init__()
        self.setViewMode(QListWidget.IconMode)
        self.setMovement(QListWidget.Static)
        self.setResizeMode(QListWidget.Adjust)
        self.setIconSize(QSize(82, 58))
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.boyunu_ayarla(0)

    def boyunu_ayarla(self, n):
        """n resim için en çok üç satır. Çubuk "gerekince" olsaydı Qt ona hep yer ayırır, üçüncü sütun alta düşerdi."""
        satir = -(-n // 3)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOn if satir > 3 else Qt.ScrollBarAlwaysOff)
        self.setFixedHeight(min(3, max(1, satir)) * self.SATIR + 8)

    def resizeEvent(self, e):
        self.setGridSize(QSize((self.viewport().width() - 1) // 3, self.SATIR))  # tam üçte bir olunca üçüncüsü alta düşüyor
        super().resizeEvent(e)


class Baslik(QToolButton):
    """Panel bölümünün başlığı; bölümde değişiklik varsa sağda amber nokta gösterir."""

    def __init__(self, ad, acik):
        super().__init__(objectName="baslik", text=ad, checkable=True, checked=acik)
        self.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.setIconSize(QSize(12, 12))
        self.setFixedHeight(28)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.degisti = False

    def isaretle(self, v):
        if v != self.degisti:
            self.degisti = v
            self.setAccessibleDescription("değişiklik var" if v else "")
            self.update()

    def paintEvent(self, e):
        super().paintEvent(e)
        if self.degisti:
            c = QPainter(self)
            c.setRenderHint(QPainter.Antialiasing)
            c.setPen(Qt.NoPen)
            c.setBrush(VURGU)
            c.drawEllipse(QRectF(self.width() - 18, 11, 6, 6))


def vektorskop(im, boy=160):
    """Fotoğraftaki renklerin dağılımı (boy x boy RGB): merkez gri, kenara doğru doygun; yön rengin tonu, parlaklık ne kadar çok olduğu."""
    kucuk = im[::max(1, im.shape[0] // 400), ::max(1, im.shape[1] // 400)]
    _, cr, cb = cv2.split(cv2.cvtColor(np.ascontiguousarray(kucuk), cv2.COLOR_RGB2YCrCb))
    h = cv2.calcHist([255 - cr, cb], [0, 1], None, [boy, boy], [0, 256, 0, 256])  # kırmızı yukarıda, mavi sağda
    guc = np.clip(np.log1p(h * (40000 / cr.size)) / np.log(200), 0, 1)
    y, x = np.mgrid[0:boy, 0:boy].astype(np.float32) * (256 / boy) + 128 / boy
    renk = cv2.cvtColor(np.dstack([np.full_like(x, 150), 255 - y, x]).astype(np.uint8), cv2.COLOR_YCrCb2RGB)
    return (renk * (np.where(guc > 0, 0.25 + 0.75 * guc, 0)[..., None])).astype(np.uint8)


class Histogram(QWidget):
    """Üstteki dağılım: histogram ya da vektörskop."""
    ANA_RENK = [(r, *cv2.cvtColor(np.uint8([[r]]), cv2.COLOR_RGB2YCrCb)[0, 0, 1:].tolist()) for r in (
        (210, 0, 0), (210, 210, 0), (0, 210, 0), (0, 210, 210), (0, 0, 210), (210, 0, 210))]

    def __init__(self):
        super().__init__()
        self.h = self.im = self.skop = None
        self.vektor_yap(False)

    def vektor_yap(self, acik):
        self.vektor = acik
        self.setFixedHeight(190 if acik else 60)
        self.setToolTip("Merkez gri, kenar doygun renk. Düz çizgi: insan teni hangi tende olursa olsun bu yönde toplanır." if acik else "")
        self.goster(self.im)

    def goster(self, im):
        self.im = im
        if im is None:
            self.h = self.skop = None
        elif self.vektor:
            self.skop = qresim(vektorskop(im))
        else:
            h = np.array([cv2.calcHist([im], [i], None, [128], [0, 256]).ravel() for i in range(3)])
            self.h = np.minimum(h / max(np.percentile(h, 98) * 1.15, 1), 1)
        self.update()

    def paintEvent(self, _):
        c = QPainter(self)
        c.setRenderHint(QPainter.Antialiasing)
        c.fillRect(self.rect(), QColor(tema.GIRDI if tema.KOYU else tema.NOTR[0]))  # renkler ışık gibi toplanır, açık zeminde görünmez
        if self.vektor:
            return self._vektor_ciz(c)
        if self.h is None:
            return
        c.setCompositionMode(QPainter.CompositionMode_Screen)
        c.setPen(Qt.NoPen)
        W, H = self.width(), self.height()
        for v, r in zip(self.h, ("#b04848", "#4c9a58", "#4a6cb8")):
            n = [QPointF(0, H)] + [QPointF(i * W / 127, H - y * (H - 4)) for i, y in enumerate(v)] + [QPointF(W, H)]
            c.setBrush(QColor(r))
            c.drawPolygon(QPolygonF(n))

    def _vektor_ciz(self, c):
        # Doygun renkler merkezden en çok 112 uzaklıkta: kare o kadarını gösterir
        r = self.height() / 2 - 6
        o, b = QPointF(self.width() / 2, self.height() / 2), r / 118
        if self.skop is not None:
            daire = QPainterPath()
            daire.addEllipse(o, r, r)
            c.setRenderHint(QPainter.SmoothPixmapTransform)
            c.setClipPath(daire)
            c.drawImage(QRectF(o.x() - 128 * b, o.y() - 128 * b, 256 * b, 256 * b), self.skop)
            c.setClipping(False)
        c.setBrush(Qt.NoBrush)
        c.setPen(QPen(QColor(tema.SIFIR), 1))
        c.drawEllipse(o, r, r)
        c.drawEllipse(o, r / 2, r / 2)
        ten = math.radians(123)
        c.drawLine(o, o + QPointF(math.cos(ten), -math.sin(ten)) * r)
        c.setPen(Qt.NoPen)
        for renk, cr, cb in self.ANA_RENK:
            c.setBrush(QColor(*renk))
            c.drawEllipse(o + QPointF(cb - 128, 128 - cr) * b, 3, 3)


class Egri(QWidget):
    """Tıkla: nokta ekle, sürükle: taşı, sağ tık: sil."""
    degisti = pyqtSignal()
    RENK = {"rgb": "#dddddd", "r": "#ff6b6b", "g": "#62d26f", "b": "#6b9bff"}

    def __init__(self):
        super().__init__()
        self.setFixedHeight(210)
        self.setToolTip("Tıkla: nokta ekle · Sürükle: taşı · Sağ tık: sil")
        self.n, self.kanal, self.tut = islem.DUZ_EGRI, "rgb", None

    def ayarla(self, noktalar, kanal):
        self.n, self.kanal = noktalar, kanal
        self.update()

    def _kare(self):
        return QRectF(6, 6, self.width() - 12, self.height() - 12)

    def _ekran(self, n):
        k = self._kare()
        return QPointF(k.left() + n[0] * k.width(), k.bottom() - n[1] * k.height())

    def _yakin(self, pos):
        d = [((self._ekran(n) - pos).manhattanLength(), i) for i, n in enumerate(self.n)]
        return min(d)[1] if min(d)[0] < 16 else None

    def _deger(self, pos):
        k = self._kare()
        return (min(max((pos.x() - k.left()) / k.width(), 0), 1), min(max((k.bottom() - pos.y()) / k.height(), 0), 1))

    def mousePressEvent(self, e):
        i = self._yakin(e.localPos())
        if e.button() == Qt.RightButton:
            if i not in (None, 0, len(self.n) - 1):
                self.n.pop(i)
                self._bildir()
            return
        if i is None:
            x, y = self._deger(e.localPos())
            i = sum(n[0] < x for n in self.n)
            if i in (0, len(self.n)):  # uç noktaların dışına nokta eklenmez
                return
            self.n.insert(i, [x, y])
        self.tut = i
        self.mouseMoveEvent(e)

    def mouseMoveEvent(self, e):
        if self.tut is None:
            return
        x, y = self._deger(e.localPos())
        i = self.tut
        az = self.n[i - 1][0] + 0.01 if i else 0
        cok = self.n[i + 1][0] - 0.01 if i + 1 < len(self.n) else 1
        self.n[i][:] = [min(max(x, az), max(az, cok)), y]
        self._bildir()

    def mouseReleaseEvent(self, e):
        self.tut = None

    def _bildir(self):
        self.update()
        self.degisti.emit()

    def paintEvent(self, _):
        c = QPainter(self)
        c.setRenderHint(QPainter.Antialiasing)
        c.fillRect(self.rect(), QColor(tema.GIRDI))
        k = self._kare()
        c.setPen(QColor(tema.CIZGI))
        for i in range(5):
            c.drawLine(QPointF(k.left() + i * k.width() / 4, k.top()), QPointF(k.left() + i * k.width() / 4, k.bottom()))
            c.drawLine(QPointF(k.left(), k.top() + i * k.height() / 4), QPointF(k.right(), k.top() + i * k.height() / 4))
        t = islem._tablo(0, 0, 0, (tuple(map(tuple, self.n)),))
        yol = QPainterPath()
        for i in range(101):
            q = self._ekran((i / 100, float(t[min(65535, round(i / 100 * 32767.5))])))
            yol.lineTo(q) if i else yol.moveTo(q)
        renk = QColor(self.RENK[self.kanal])
        c.setPen(QPen(renk, 1.8))
        c.drawPath(yol)
        c.setBrush(renk)
        for n in self.n:
            c.drawEllipse(self._ekran(n), 4, 4)


class Tuval(QWidget):
    """Fotoğrafı gösterir; yakınlaştırma, kaydırma, kırpma ve maske çizimini yönetir."""
    duzenlendi = pyqtSignal()   # araç parametreleri değiştirdi
    gorunum = pyqtSignal()      # yakınlık veya konum değişti
    nokta_secildi = pyqtSignal(object)  # beyaz ayarı damlalığı ve renk maskesi: kaynak koordinatı
    nesne_tiklandi = pyqtSignal(object, bool)  # kaynak koordinatı, False: maskeden çıkar
    leke_cizildi = pyqtSignal(object)   # leke silme vuruşunun noktaları
    leke_kaldir = pyqtSignal(int)
    ustunde = pyqtSignal(object, float)  # fotoğraf üstünde ayar: basılan yer (sürerken None), yukarı ya da sağa gidilen piksel

    def __init__(self):
        super().__init__()
        self.tekerlek = gecis.Akici(self, lambda adim, yer: self.yakinlas(self.simdiki_oran() * 1.25 ** adim, yer))
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(320, 240)
        self.resim = self.parca = None   # parca: (QImage, (x0, y0, x1, y1)) tam çözünürlüklü bölge
        self.once = self.parca_once = None  # karşılaştırmada solda duran düzenlenmemiş görüntü ve tam çözünürlüklü bölgesi
        self.bolme = None                # karşılaştırma çizgisinin yeri, pencere genişliğine oranla
        self.p = self.kaynak = None      # kaynak: tam boy (w, h)
        self.oran = None                 # ekran pikseli / fotoğraf pikseli; None = sığdır
        self.merkez = [0.5, 0.5]
        self.arac, self.maske, self.kirp_oran = "el", None, None
        self.nesne_bekle = False  # Nesneye tıkla seçildi, ilk tıklama bekleniyor
        self.firca = {"r": 0.04, "y": 0.5, "sil": False}
        self.leke_r, self.leke = 0.012, []  # leke fırçası; süren vuruş
        self.tut = self.son = None
        self.fare = QPointF(-1, -1)

    # --- koordinatlar ---

    def gorunen_p(self):
        """Kırpma aracında fotoğrafın tamamı gösterilir."""
        if self.arac != "kirp":
            return self.p
        return {**self.p, "kirp": {**self.p["kirp"], "kutu": islem.TAM_KARE}}

    def _donusum(self):
        return islem.donusum(*self.kaynak, self.gorunen_p())

    def olcek(self):
        """Mantıksal ekran pikseli / fotoğraf pikseli."""
        if self.oran:
            return self.oran / self.devicePixelRatioF()
        W, H = self._donusum()[1]
        return min((self.width() - 24) / W, (self.height() - 24) / H)

    def cerceve(self):
        W, H = self._donusum()[1]
        s = self.olcek()
        for i, (boy, alan) in enumerate(((W * s, self.width()), (H * s, self.height()))):
            pay = min(0.5, alan / 2 / boy)
            self.merkez[i] = min(max(self.merkez[i], pay), 1 - pay)
        return QRectF(self.width() / 2 - self.merkez[0] * W * s, self.height() / 2 - self.merkez[1] * H * s, W * s, H * s)

    def _uv(self, pos):
        c = self.cerceve()
        return (pos.x() - c.left()) / c.width(), (pos.y() - c.top()) / c.height()

    def kaynaga(self, pos):
        M, (W, H) = self._donusum()
        u, v = self._uv(pos)
        x, y = islem.tasi(np.linalg.inv(M), u * W - 0.5, v * H - 0.5)
        L = max(self.kaynak)
        return [float((x + 0.5) / L), float((y + 0.5) / L)]

    def ekrana(self, n):
        M, (W, H) = self._donusum()
        L = max(self.kaynak)
        x, y = islem.tasi(M, n[0] * L - 0.5, n[1] * L - 0.5)
        c = self.cerceve()
        return QPointF(c.left() + (x + 0.5) / W * c.width(), c.top() + (y + 0.5) / H * c.height())

    def _uzunluk(self, r, n):
        """n noktasında kaynak birimindeki uzunluk -> ekran pikseli (perspektifte yere göre değişir)."""
        d = self.ekrana([n[0] + r / 2, n[1]]) - self.ekrana([n[0] - r / 2, n[1]])
        return math.hypot(d.x(), d.y())

    def _bolme_x(self):
        """Karşılaştırma çizgisinin ekrandaki yeri; çizgi yoksa None."""
        if self.bolme is None or self.arac == "kirp" or not self.once:
            return None
        k = self.cerceve()
        return min(max(self.bolme * self.width(), k.left()), k.right())

    def gorunen_bolge(self):
        W, H = self._donusum()[1]
        c, s = self.cerceve(), self.olcek()
        x0, y0 = max(0, int(-c.left() / s)), max(0, int(-c.top() / s))
        return (x0, y0, min(W, math.ceil((self.width() - c.left()) / s)),
                min(H, math.ceil((self.height() - c.top()) / s)))

    # --- yakınlaştırma ---

    def yakinlas(self, oran, pos=None):
        if not self.kaynak:
            return
        self.tekerlek.kes()
        pos = pos or QPointF(self.width() / 2, self.height() / 2)
        u, v = self._uv(pos)
        W, H = self._donusum()[1]
        sigdir = min((self.width() - 24) / W, (self.height() - 24) / H) * self.devicePixelRatioF()
        self.oran = None if oran is None or oran <= sigdir else min(oran, 8)
        s = self.olcek()
        self.merkez = [u - (pos.x() - self.width() / 2) / (W * s), v - (pos.y() - self.height() / 2) / (H * s)]
        self.parca = None
        self.update()
        self.gorunum.emit()

    def simdiki_oran(self):
        return self.olcek() * self.devicePixelRatioF() if self.kaynak else 1

    def wheelEvent(self, e):
        if self.kaynak:
            self.tekerlek.ekle(e.angleDelta().y() / 120, QPointF(e.pos()), abs(e.angleDelta().y()) < 60)

    def resizeEvent(self, e):
        self.parca = None
        self.gorunum.emit()

    # --- fare ---

    def _tutamaclar(self):
        """Seçili maskenin ekrandaki tutamaçları."""
        m = self.maske
        if self.arac != "maske" or not m or m["tur"] in ("firca", "resim", *islem.GORUNTULU):
            return {}
        if m["tur"] == "dogrusal":
            a, b = m["a"], m["b"]
            return {"a": self.ekrana(a), "b": self.ekrana(b),
                    "m": self.ekrana([(a[0] + b[0]) / 2, (a[1] + b[1]) / 2])}
        x, y = m["m"]
        return {"m": self.ekrana([x, y]), "rx": self.ekrana([x + m["rx"], y]), "ry": self.ekrana([x, y + m["ry"]])}

    def _kirp_tut(self, pos):
        c = self.cerceve()
        x0, y0, x1, y1 = self.p["kirp"]["kutu"]
        k = QRectF(c.left() + x0 * c.width(), c.top() + y0 * c.height(), (x1 - x0) * c.width(), (y1 - y0) * c.height())
        if not k.adjusted(-14, -14, 14, 14).contains(pos):
            return None
        yat = 0 if abs(pos.x() - k.left()) < 14 else 2 if abs(pos.x() - k.right()) < 14 else None
        dik = 1 if abs(pos.y() - k.top()) < 14 else 3 if abs(pos.y() - k.bottom()) < 14 else None
        if (yat is None and dik is None) or (self.kirp_oran and (yat is None or dik is None)):
            return ("tasi",) if k.contains(pos) else None
        return yat, dik

    def mousePressEvent(self, e):
        if not self.kaynak:
            return
        pos = e.localPos()
        self.son = pos
        if e.button() == Qt.MiddleButton:
            self.tut = "el"
        elif e.button() != Qt.LeftButton:
            return
        elif self._bolme_x() is not None and abs(pos.x() - self._bolme_x()) < 14 and (
                self.arac == "el" or abs(pos.y() - self.height() / 2) < 14):
            self.tut = "bolme"
        elif self.arac in ("beyaz", "nokta") or (self.arac == "maske" and self.maske and (self.maske["tur"] in islem.GORUNTULU or "alt" in self.maske)):
            self.nokta_secildi.emit(self.kaynaga(pos))
        elif self.arac == "maske" and (self.nesne_bekle or self.maske and "noktalar" in self.maske):
            self.nesne_tiklandi.emit(self.kaynaga(pos), not e.modifiers() & Qt.AltModifier)
        elif self.arac.startswith("ust_"):
            self.tut, self.basla = "ustunde", pos
            self.ustunde.emit(self.kaynaga(pos), 0.0)
        elif self.arac == "leke" and e.modifiers() & Qt.AltModifier:
            q = self.kaynaga(pos)
            uzak = [min(math.dist(q, n) for n in l["n"]) - l["r"] for l in self.p["lekeler"]]
            if uzak and min(uzak) <= 0:
                self.leke_kaldir.emit(uzak.index(min(uzak)))
        elif self.arac == "leke":
            self.tut, self.leke = "leke", [self.kaynaga(pos)]
            self.update()
        elif self.arac == "kirp":
            self.tut = self._kirp_tut(pos)
            self.basla = (self._uv(pos), list(self.p["kirp"]["kutu"]))
        elif self.arac == "maske" and self.maske and self.maske["tur"] == "firca":
            self.tut = "firca"
            self.maske["vuruslar"].append({"n": [self.kaynaga(pos)], **self.firca})
            self.duzenlendi.emit()
        else:
            self.tut = next((k for k, q in self._tutamaclar().items() if (q - pos).manhattanLength() < 18), "el")

    def mouseMoveEvent(self, e):
        pos = self.fare = e.localPos()
        if not self.kaynak:
            return
        if self.tut == "el":
            d = pos - self.son
            c = self.cerceve()
            self.merkez[0] -= d.x() / c.width()
            self.merkez[1] -= d.y() / c.height()
            self.son = pos
            self.gorunum.emit()
        elif self.tut == "bolme":
            self.bolme = min(max(pos.x() / self.width(), 0), 1)
        elif isinstance(self.tut, tuple):
            self._kirp_surukle(pos)
            self.duzenlendi.emit()
        elif self.tut == "ustunde":
            self.ustunde.emit(None, pos.x() - self.basla.x() + self.basla.y() - pos.y())
        elif self.tut == "leke":
            q = self.kaynaga(pos)
            if math.dist(self.leke[-1], q) > self.leke_r * 0.15:
                self.leke.append(q)
        elif self.tut == "firca":
            n, q = self.maske["vuruslar"][-1]["n"], self.kaynaga(pos)
            if math.dist(n[-1], q) > self.firca["r"] * 0.15:
                n.append(q)
                self.duzenlendi.emit()
        elif self.tut:
            m, q = self.maske, self.kaynaga(pos)
            if self.tut in ("a", "b"):
                m[self.tut] = q
            elif self.tut in ("rx", "ry"):
                i = 0 if self.tut == "rx" else 1
                m[self.tut] = max(0.005, abs(q[i] - m["m"][i]))
            elif m["tur"] == "dairesel":
                m["m"] = q
            else:
                dx, dy = q[0] - (m["a"][0] + m["b"][0]) / 2, q[1] - (m["a"][1] + m["b"][1]) / 2
                m["a"], m["b"] = [m["a"][0] + dx, m["a"][1] + dy], [m["b"][0] + dx, m["b"][1] + dy]
            self.duzenlendi.emit()
        self.update()

    def _kirp_surukle(self, pos):
        (u0, v0), k = self.basla
        u, v = self._uv(pos)
        kutu = list(k)
        if self.tut == ("tasi",):
            du = min(max(u - u0, -k[0]), 1 - k[2])
            dv = min(max(v - v0, -k[1]), 1 - k[3])
            kutu = [k[0] + du, k[1] + dv, k[2] + du, k[3] + dv]
        else:
            for i, d in ((self.tut[0], u), (self.tut[1], v)):
                if i is not None:
                    kutu[i] = min(max(d, k[i - 2] + 0.03), 1) if i > 1 else max(min(d, k[i + 2] - 0.03), 0)
            if self.kirp_oran:  # karşı köşe sabit, genişlik esas; sığmıyorsa ikisi birden küçülür
                W, H = self._donusum()[1]
                o = self.kirp_oran * H / W
                yat, dik = self.tut
                sx, sy = kutu[(yat + 2) % 4], kutu[(dik + 2) % 4]
                gen = min(abs(kutu[2] - kutu[0]), (sy if dik == 1 else 1 - sy) * o)
                kutu[yat] = sx - gen if yat == 0 else sx + gen
                kutu[dik] = sy - gen / o if dik == 1 else sy + gen / o
        self.p["kirp"]["kutu"] = kutu

    def mouseReleaseEvent(self, e):
        tut, self.tut = self.tut, None
        if tut == "leke":
            self.leke_cizildi.emit(self.leke)
        self.update()

    def mouseDoubleClickEvent(self, e):
        if self.kaynak and self.arac == "el":
            self.yakinlas(None if self.oran else 1, e.localPos())
        else:
            self.mousePressEvent(e)

    def leaveEvent(self, e):
        self.fare = QPointF(-1, -1)
        self.update()

    # --- çizim ---

    def paintEvent(self, _):
        c = QPainter(self)
        c.fillRect(self.rect(), QColor(tema.FOTO_ZEMIN))
        if not self.resim or not self.kaynak:
            return
        k = self.cerceve()
        c.setRenderHint(QPainter.SmoothPixmapTransform, self.simdiki_oran() < 3)
        bx = self._bolme_x()
        self._resim_ciz(c, k, self.resim, self.parca)
        if bx is not None:
            c.setClipRect(QRectF(0, 0, bx, self.height()))
            self._resim_ciz(c, k, self.once, self.parca_once)
            c.setClipping(False)
        c.setRenderHint(QPainter.Antialiasing)
        if bx is not None:
            self._bolme_ciz(c, k, bx)
        if self.arac == "kirp":
            self._kirp_ciz(c, k)
        elif self.arac == "maske" and self.maske and self.maske["tur"] not in ("resim", *islem.GORUNTULU):
            self._maske_ciz(c)
        elif self.arac == "maske" and self.maske and "noktalar" in self.maske:
            for x, y, ekle in self.maske["noktalar"]:
                q = self.ekrana([x, y])
                c.setPen(QPen(Qt.white, 1.5))
                c.setBrush(QColor("#2e9e5b" if ekle else "#d64545"))
                c.drawEllipse(q, 7, 7)
                c.drawLine(q - QPointF(3, 0), q + QPointF(3, 0))
                if ekle:
                    c.drawLine(q - QPointF(0, 3), q + QPointF(0, 3))
        elif self.arac == "leke":
            self._leke_ciz(c)

    def _resim_ciz(self, c, k, resim, parca):
        c.drawImage(k, resim)
        if parca:
            im, (x0, y0, x1, y1) = parca
            s = self.olcek()
            c.drawImage(QRectF(k.left() + x0 * s, k.top() + y0 * s, (x1 - x0) * s, (y1 - y0) * s), im)

    def _bolme_ciz(self, c, k, x):
        ust, y = max(0.0, k.top()), self.height() / 2
        for renk, kalin in ((QColor(0, 0, 0, 120), 3), (QColor(Qt.white), 1)):
            c.setPen(QPen(renk, kalin))
            c.drawLine(QPointF(x, ust), QPointF(x, min(self.height(), k.bottom())))
        c.setBrush(Qt.white)
        c.drawEllipse(QPointF(x, y), 12, 12)
        c.setPen(QPen(QColor(tema.VURGU_YAZI), 1.6))
        for yon in (-1, 1):
            c.drawPolyline(QPolygonF([QPointF(x + 3 * yon, y - 4), QPointF(x + 7 * yon, y), QPointF(x + 3 * yon, y + 4)]))
        for ad, r, hiza in (("Öncesi", QRectF(x - 74, ust + 10, 62, 22), 0), ("Sonrası", QRectF(x + 12, ust + 10, 62, 22), 1)):
            c.setPen(Qt.NoPen)
            c.setBrush(QColor(0, 0, 0, 150))
            c.drawRoundedRect(r, 4, 4)
            c.setPen(Qt.white)
            c.drawText(r, Qt.AlignCenter, dil.c(ad))
        c.setBrush(Qt.NoBrush)

    def _leke_ciz(self, c):
        for l in self.p["lekeler"]:
            for n in (l["n"][0], l["n"][-1])[:len(l["n"])]:
                r = self._uzunluk(l["r"], n)
                for renk, ek in (("#000000", 1), (tema.VURGU, 0)):
                    c.setPen(QPen(QColor(renk), 1))
                    c.drawEllipse(self.ekrana(n), r + ek, r + ek)
        r = self._uzunluk(self.leke_r, self.leke[-1] if self.tut == "leke" else self.kaynaga(self.fare))
        if self.tut == "leke":
            c.setPen(QPen(QColor(255, 255, 255, 110), 2 * r, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            c.drawPolyline(QPolygonF([self.ekrana(n) for n in self.leke] * (2 if len(self.leke) == 1 else 1)))
        elif self.fare.x() >= 0:
            for renk, ek in (("#000000", 1), ("#ffffff", 0)):
                c.setPen(QPen(QColor(renk), 1.3))
                c.drawEllipse(self.fare, r + ek, r + ek)

    def _kirp_ciz(self, c, k):
        x0, y0, x1, y1 = self.p["kirp"]["kutu"]
        r = QRectF(k.left() + x0 * k.width(), k.top() + y0 * k.height(), (x1 - x0) * k.width(), (y1 - y0) * k.height())
        dis = QPainterPath()
        dis.addRect(k)
        ic = QPainterPath()
        ic.addRect(r)
        c.fillPath(dis - ic, QColor(0, 0, 0, 153))
        c.setPen(QPen(QColor(255, 255, 255, 128), 1))
        for i in (1, 2):
            c.drawLine(QPointF(r.left() + i * r.width() / 3, r.top()), QPointF(r.left() + i * r.width() / 3, r.bottom()))
            c.drawLine(QPointF(r.left(), r.top() + i * r.height() / 3), QPointF(r.right(), r.top() + i * r.height() / 3))
        c.setPen(QPen(Qt.white, 1))
        c.drawRect(r)
        for x, sx in ((r.left(), 1), (r.right(), -1)):  # köşe kolları ve kenar tutamaçları
            for y, sy in ((r.top(), 1), (r.bottom(), -1)):
                c.fillRect(QRectF(x, y, 20 * sx, 3 * sy).normalized(), Qt.white)
                c.fillRect(QRectF(x, y, 3 * sx, 20 * sy).normalized(), Qt.white)
            if not self.kirp_oran:
                c.fillRect(QRectF(x, r.center().y() - 12, 3 * sx, 24).normalized(), Qt.white)
        if not self.kirp_oran:
            for y, sy in ((r.top(), 1), (r.bottom(), -1)):
                c.fillRect(QRectF(r.center().x() - 12, y, 24, 3 * sy).normalized(), Qt.white)

    def _maske_ciz(self, c):
        m, t = self.maske, self._tutamaclar()
        if m["tur"] == "firca":
            if self.fare.x() >= 0:
                r = self._uzunluk(self.firca["r"], self.kaynaga(self.fare))
                for renk, ek in (("#000000", 1), ("#ff6b6b" if self.firca["sil"] else "#ffffff", 0)):
                    c.setPen(QPen(QColor(renk), 1.3))
                    c.drawEllipse(self.fare, r + ek, r + ek)
            return
        golge, beyaz = QPen(QColor(0, 0, 0, 128), 3), QPen(Qt.white, 1)
        if m["tur"] == "dogrusal":
            d = t["b"] - t["a"]
            boy = math.hypot(d.x(), d.y()) or 1
            dik = QPointF(-d.y() / boy, d.x() / boy) * 3000
            for kalem in (golge, beyaz):
                c.setPen(kalem)
                for q in t.values():
                    c.drawLine(q - dik, q + dik)
        else:
            def elips(k):
                c.drawPolyline(QPolygonF([
                    self.ekrana([m["m"][0] + k * m["rx"] * math.cos(a), m["m"][1] + k * m["ry"] * math.sin(a)])
                    for a in np.linspace(0, 2 * math.pi, 73)]))
            for kalem in (golge, beyaz):
                c.setPen(kalem)
                elips(1)
            c.setPen(QPen(QColor(255, 255, 255, 178), 1, Qt.DashLine))
            elips(1 - m["yumusak"])
        for ad, q in t.items():
            if ad == "m":
                c.setPen(QPen(QColor(tema.VURGU_YAZI), 2))
                c.setBrush(VURGU)
                c.drawEllipse(q, 6, 6)
            else:
                c.setPen(QPen(Qt.black, 1))
                c.setBrush(Qt.white)
                c.drawRect(QRectF(q.x() - 4, q.y() - 4, 8, 8))
