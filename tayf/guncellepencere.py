# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Güncellemeleri denetle penceresi: yenilikleri gösterir, arkada indirir, Tayf'ı kapatıp yenisini kurdurur. İşi guncelle.py yapar."""
import time

from PyQt5.QtCore import Qt, QTimer, QUrl, pyqtSignal
from PyQt5.QtGui import QColor, QDesktopServices, QTextCharFormat, QTextCursor, QTextDocument
from PyQt5.QtWidgets import QApplication, QDialog, QHBoxLayout, QLabel, QProgressBar, QPushButton, QTextBrowser, QVBoxLayout

import guncelle
import tema
from parcalar import Isci

DENETLENIYOR, VAR, INIYOR, HAZIR, KURULUYOR, DURDU = range(6)


def sayfayi_ac(url=guncelle.SAYFA):
    u = QUrl(url)
    if u.scheme() == "https":  # sürüm notundaki bağlantı program ya da dosya açamasın
        QDesktopServices.openUrl(u)


def baglantilar(belge):
    """Belgedeki bağlantıların yazı parçaları."""
    b = belge.begin()
    while b.isValid():
        i = b.begin()
        while not i.atEnd():
            if i.fragment().charFormat().isAnchor():
                yield i.fragment()
            i += 1
        b = b.next()


class GuncellePenceresi(QDialog):
    """Ana pencereyi kilitlemez; indirirken kapatılırsa gizlenir, hazır olunca geri gelir. kapat(): Tayf'ı kapatır, vazgeçilirse False."""
    ilerledi = pyqtSignal(int, str, object)

    def __init__(self, kapat, klasor=None):
        super().__init__()
        self.kapat, self.klasor, self.surum, self.durum, self.kosu = kapat, klasor, None, DURDU, 0
        self.setWindowTitle("Tayf güncellemesi")
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        self.setMinimumSize(520, 200)
        d = QVBoxLayout(self)
        d.setContentsMargins(20, 18, 20, 16)
        d.setSpacing(10)
        self.baslik = QLabel(objectName="bolumbaslik", wordWrap=True)
        self.yazi = QLabel(wordWrap=True)
        self.yazi.setTextFormat(Qt.PlainText)
        self.notlar = QTextBrowser(openLinks=False)
        self.notlar.setAccessibleName("Yenilikler")
        self.notlar.setMinimumHeight(260)
        self.notlar.anchorClicked.connect(lambda u: sayfayi_ac(u.toString()))
        self.cubuk = QProgressBar(textVisible=False)
        self.cubuk.setAccessibleName("İlerleme")
        for w in (self.baslik, self.yazi, self.cubuk):
            d.addWidget(w)
        d.addWidget(self.notlar, 100)
        d.addStretch(1)  # yenilikler gizliyken yazılar yukarıda toplansın
        a = QHBoxLayout()
        self.sayfa_d, self.birak_d, self.ana_d = QPushButton("Sürüm sayfası"), QPushButton(), QPushButton(objectName="ana")
        self.sayfa_d.clicked.connect(lambda _: sayfayi_ac())
        self.birak_d.clicked.connect(lambda _: self._birak())
        self.ana_d.clicked.connect(lambda _: self._ana())
        a.addWidget(self.sayfa_d)
        a.addStretch(1)
        a.addWidget(self.birak_d)
        a.addWidget(self.ana_d)
        d.addLayout(a)
        self.isci = Isci(self, False)
        self.isci.bitti.connect(self._bitti)
        self.isci.hata.connect(self._olmadi)
        self.ilerledi.connect(self._ilerledi)
        self.tema_degisti()
        self.saat = QTimer(self, interval=100, timeout=self._betik_bekle)

    def _yaz(self, durum, baslik, yazi="", ana="", birak="Kapat", sayfa=False, notlar=False, cubuk=False):
        self.durum = durum
        self.baslik.setText(baslik)
        self.yazi.setText(yazi)
        self.yazi.setVisible(bool(yazi))
        self.ana_d.setText(ana)
        self.birak_d.setText(birak)
        for w, v in ((self.ana_d, ana), (self.birak_d, birak), (self.sayfa_d, sayfa), (self.notlar, notlar), (self.cubuk, cubuk)):
            w.setVisible(bool(v))
        self.cubuk.setRange(0, 0)
        if ana:
            self.ana_d.setDefault(True)
            self.ana_d.setFocus()
        self.resize(self.width(), max(self.minimumSizeHint().height(), 560 if notlar else 200))

    def tema_degisti(self):
        """setMarkdown bağlantılara Qt'nin koyu mavisini yazar ve paleti dinlemez; vurgu rengiyle değiştirilir."""
        f = QTextCharFormat()
        f.setForeground(QColor(tema.VURGU))
        for p in list(baglantilar(self.notlar.document())):
            c = QTextCursor(self.notlar.document())
            c.setPosition(p.position())
            c.setPosition(p.position() + p.length(), QTextCursor.KeepAnchor)
            c.mergeCharFormat(f)
        self.cubuk.setStyleSheet(f"QProgressBar {{ background: {tema.DUGME}; border: none; border-radius: 4px; max-height: 8px; }} "
                                 f"QProgressBar::chunk {{ background: {tema.VURGU}; border-radius: 4px; }}")

    def _one(self):
        self.show()
        self.raise_()
        self.activateWindow()

    # --- denetleme ---

    def denetle(self):
        """Menüden çağrılır. Süren indirme ya da hazır güncelleme varsa yalnız onu gösterir."""
        if self.durum in (VAR, DURDU):
            self.kosu += 1
            self._yaz(DENETLENIYOR, "Güncellemeler denetleniyor...", cubuk=True)
            self.isci.ekle((self.kosu, "denetle"), lambda: (guncelle.son_surum(), guncelle.engel(self.klasor)))
        self._one()

    def _bitti(self, etiket, sonuc):
        kosu, is_ = etiket
        if kosu != self.kosu:
            return
        if is_ == "hazirla":
            self._yaz(HAZIR, f"Tayf {self.surum.no} kurulmaya hazır",
                      "Tayf kapanıp yeni sürümle açılacak. Kaydedilmemiş işin varsa önce sorulur. Ayarlarına ve projelerine dokunulmaz.", "Şimdi kur", "Sonra")
            self._one()
            return
        s, engel = sonuc
        self.surum, simdiki = s, guncelle.surum()
        if not guncelle.yeni_mi(s.no, simdiki):
            self._yaz(DURDU, "Tayf güncel", f"Kullandığın sürüm: {simdiki}")
            return
        self.notlar.document().setMarkdown(s.notlar, QTextDocument.MarkdownFeatures(QTextDocument.MarkdownNoHTML | QTextDocument.MarkdownDialectGitHub))
        self.tema_degisti()
        QTimer.singleShot(0, lambda: self.notlar.verticalScrollBar().setValue(0))
        baslik = f"Tayf {s.no} çıktı"
        if engel or not s.url:
            self._yaz(DURDU, baslik, engel or "İndirme dosyası daha hazır değil. Biraz sonra yeniden dene.", sayfa=True, notlar=True)
        else:
            self._yaz(VAR, baslik, f"Sende {simdiki} var. İndirme {round(s.boy / 1e6)} MB; inerken çalışmaya devam edebilirsin.", "Güncelle", "Sonra", sayfa=True, notlar=True)

    def _olmadi(self, etiket, metin):
        if etiket[0] == self.kosu:
            self._yaz(DURDU, "Güncelleme indirilemedi" if etiket[1] == "hazirla" else "Güncellemeler denetlenemedi", metin, "Yeniden dene", sayfa=True)
            self._one()

    # --- indirme ---

    def _ana(self):
        if self.durum == VAR:
            self._indir()
        elif self.durum == HAZIR:
            self._kur()
        else:
            self.denetle()

    def _indir(self):
        self.kosu += 1
        kosu, s, son = self.kosu, self.surum, [0.0]

        def ilerle(asama, oran):
            if oran in (None, 1) or time.monotonic() - son[0] > 0.1:  # her parçada pencereyi yenilemesin
                son[0] = time.monotonic()
                self.ilerledi.emit(kosu, asama, oran)
        self._yaz(INIYOR, f"Tayf {s.no} indiriliyor", "Bağlanılıyor...", "", "İptal", cubuk=True)
        self.isci.ekle((kosu, "hazirla"), lambda: guncelle.hazirla(s, self.klasor, ilerle, lambda: self.kosu != kosu))

    def _ilerledi(self, kosu, asama, oran):
        if kosu != self.kosu or self.durum != INIYOR:
            return
        self.cubuk.setRange(0, 1000 if oran is not None else 0)
        if oran is not None:
            self.cubuk.setValue(int(oran * 1000))
        mb = round(self.surum.boy / 1e6)
        self.yazi.setText(f"{asama}: {round(oran * mb)} / {mb} MB" if asama == "İndiriliyor" else f"{asama}...")

    def _birak(self):
        if self.durum == INIYOR:
            self.kosu += 1  # süren iş bunu görünce durur, indirdiğini siler
            self._yaz(DURDU, "Güncelleme iptal edildi", "İnen dosyalar silindi, hiçbir şey değişmedi.", "Yeniden dene")
        else:
            self.close()

    def reject(self):  # Esc
        self.close()

    def closeEvent(self, e):
        if self.durum == KURULUYOR:
            e.ignore()

    # --- kurma ---

    def _kur(self):
        try:
            guncelle.betigi_baslat(self.klasor)
        except OSError as e:
            self._kurulamadi(str(e))
            return
        self._yaz(KURULUYOR, "Kuruluma geçiliyor...", birak="", cubuk=True)
        self.son = time.monotonic() + 30
        self.saat.start()

    def _betik_bekle(self):
        """Kurulumu yapacak işlem çalıştığını bildirmeden Tayf kapatılmaz."""
        d = guncelle.betik_durumu(self.klasor)
        if not d and time.monotonic() < self.son:
            return
        self.saat.stop()
        if d == "tamam":
            if self.kapat():
                guncelle.betige_yaz(self.klasor, "kur")
                QApplication.quit()
                return
            guncelle.betige_yaz(self.klasor, "vazgec")
            self._yaz(HAZIR, f"Tayf {self.surum.no} kurulmaya hazır", "Kurulmadı, çünkü Tayf kapatılmadı. İşini kaydedince yeniden deneyebilirsin.", "Şimdi kur", "Sonra")
        elif d:
            self._kurulamadi("Tayf'ı şu an başka bir program da kullanıyor. İkinci bir Tayf penceresi ya da yapay zekâ bağlantısı (Claude gibi) açıksa kapat.")
        else:
            guncelle.betige_yaz(self.klasor, "vazgec")
            self._kurulamadi("Kurulumu yapacak Windows aracı (PowerShell) çalışmadı. Yeniden dene ya da sürüm sayfasından kendin indir.")

    def _kurulamadi(self, neden):
        self._yaz(HAZIR, "Güncelleme kurulamadı", f"{neden}\n\nHiçbir şey değişmedi.", "Yeniden dene", "Sonra", sayfa=True)

    def indiriyor(self):
        return self.durum == INIYOR

    def bitir(self):
        """Tayf kapanırken: indirmeyi durdurur, kurulmayacaksa inenleri siler."""
        kuruluyor = self.durum == KURULUYOR
        self.kosu += 1
        self.saat.stop()
        self.isci.bosalt()
        self.isci.kapat()
        if self.klasor and not kuruluyor:
            guncelle.temizle(self.klasor)
        self.hide()
