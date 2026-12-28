# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Mergen'de çizim videosu: çizimin adım adım nasıl yapıldığı, hızlandırılmış GIF olarak.

Yakın adımlar zaten geçmiştedir. Film, geçmişten düşenleri ve dosyayla gelenleri tutar: her adımda yalnız değişen dikdörtgen saklanır."""
import struct
import zipfile
import zlib

import numpy as np
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtWidgets import QApplication, QCheckBox, QComboBox, QDialog, QFormLayout, QHBoxLayout, QLabel, QVBoxLayout

import dosya
import piksel as P
from katman import _dugmeler
from pikselfoto import _Resim

BAS = struct.Struct("<6HI")  # tuvalin eni ve boyu, değişen yer (x, y, en, boy), sıkışmış baytların sayısı
BAYT_COK, ADIM_COK = 16_000_000, 5000  # aşılınca adımlar seyreltilir
FPS, SON_BEKLE = 12.5, 2000  # bitmiş çizim sonda bu kadar ms durur
VIDEO_BELLEK = 300_000_000
SURELER = (5, 10, 20, 30)


# ---------- motor ----------

class Film:
    def __init__(self, veri=b""):
        self.L, self.bayt, self.son, self.b = [], 0, None, None  # son: son adımın resmi; b: onun belgesi
        yer = 0
        while yer + BAS.size <= len(veri):
            n = BAS.size + BAS.unpack_from(veri, yer)[-1]
            if yer + n > len(veri):
                break
            self._koy(veri[yer:yer + n])
            yer += n
        for self.son in self.resimler():
            pass

    def kopya(self):
        f = Film()
        f.L, f.bayt, f.son, f.b = self.L[:], self.bayt, self.son, self.b
        return f

    def veri(self):
        return b"".join(self.L)

    def _koy(self, x):
        self.L.append(x)
        self.bayt += len(x)

    def ekle(self, b):
        """Belgenin açık karesi görünüşçe değiştiyse yeni adım olur."""
        o, self.b = self.b, b
        if o and (o.en, o.boy, o.kare, o.gruplar) == (b.en, b.boy, b.kare, b.gruplar) and [_gorunus(k) for k in o.katmanlar] == [_gorunus(k) for k in b.katmanlar]:
            kutular = [P.kutusu((x.im != y.im).any(2)) for x, y in zip(o.katmanlar, b.katmanlar) if x.im is not y.im]
            kutular = [k for k in kutular if k]
            if not kutular:
                return
            a = np.array(kutular)
            x0, y0, x1, y1 = kutu = (*a[:, :2].min(0).tolist(), *a[:, 2:].max(0).tolist())
            im = self.son.copy()
            im[y0:y1, x0:x1] = P.birlestir(b, kutu)  # bütün tuvali birleştirmekten çok daha hızlı
        else:
            im = P.birlestir(b)
        self.resim_ekle(im)

    def resim_ekle(self, im):
        boy, en = im.shape[:2]
        kutu = 0, 0, en, boy
        if self.son is not None and self.son.shape == im.shape:
            kutu = P.kutusu((im != self.son).any(2))
            if not kutu:
                return
        x0, y0, x1, y1 = kutu
        z = zlib.compress(im[y0:y1, x0:x1].tobytes(), 3)
        self._koy(BAS.pack(en, boy, x0, y0, x1 - x0, y1 - y0, len(z)) + z)
        self.son = im
        if self.bayt > BAYT_COK or len(self.L) > ADIM_COK:
            self._seyrelt()

    def _seyrelt(self):
        """İki adımdan biri kalır; son adım hep kalır."""
        f, n = Film(), len(self.L)
        for i, im in enumerate(self.resimler()):
            if (n - 1 - i) % 2 == 0:
                f.resim_ekle(im)
        self.L, self.bayt = f.L, f.bayt

    def resimler(self):
        """Adımların resimleri, sırayla. Bozuk bir adımda durur."""
        im = None
        for x in self.L:
            en, boy, x0, y0, w, h, _ = BAS.unpack_from(x)
            if not (0 < en <= P.EN_COK and 0 < boy <= P.EN_COK and w and h and x0 + w <= en and y0 + h <= boy):
                return
            if im is None or im.shape[:2] != (boy, en):
                if (w, h) != (en, boy):
                    return
                im = np.zeros((boy, en, 4), np.uint8)
            try:
                d = zlib.decompressobj().decompress(x[BAS.size:], w * h * 4)
            except zlib.error:
                return
            if len(d) != w * h * 4:
                return
            im = im.copy()
            im[y0:y0 + h, x0:x0 + w] = np.frombuffer(d, np.uint8).reshape(h, w, 4)
            yield im


def _gorunus(k):
    return k.gorunur, k.opaklik, k.karisim, k.grup


def film_oku(yol):
    """(film, dosyada saklansın mı)"""
    with zipfile.ZipFile(yol) as z:
        if "film.yok" in z.namelist():
            return Film(), False
        if "film.bin" not in z.namelist() or z.getinfo("film.bin").file_size > 2 * BAYT_COK:
            return Film(), True
        return Film(z.read("film.bin")), True


def video(film, sure):
    """Adımlardan sure saniyelik belge: her karesi tuvalin ortasına konmuş bir adım."""
    n = len(film.L)
    boyut = np.array([BAS.unpack_from(x)[:2] for x in film.L])
    en, boy = boyut.max(0).tolist()
    m = max(2, min(n, int(sure * FPS), VIDEO_BELLEK // (en * boy * 4)))
    al, L = set(np.linspace(0, n - 1, m).round().astype(int).tolist()), []
    for i, im in enumerate(film.resimler()):
        if i in al:
            h, w = im.shape[:2]
            a = im
            if (h, w) != (boy, en):
                a = np.zeros((boy, en, 4), np.uint8)
                y, x = (boy - h) // 2, (en - w) // 2
                a[y:y + h, x:x + w] = im
            L.append(P.dondur(a))
    if not L:
        raise ValueError("Çizimin adımları okunamadı.")
    son = np.rint(np.linspace(0, sure * 1000, len(L) + 1)).astype(int)
    sureler = np.diff(son).tolist()
    sureler[-1] = max(sureler[-1], SON_BEKLE)
    return P.kareli(L, sureler, "Çizim videosu", ())


# ---------- pencere ----------

class VideoPenceresi(QDialog):
    def __init__(self, ebeveyn, film, zemin, sakla):
        super().__init__(ebeveyn)
        self.setWindowTitle("Çizim videosu")
        self.film, self.v, self.i = film, None, 0
        self.resim = _Resim(zemin)
        self.resim.setToolTip("Videonun önizlemesi")
        self.resim.setAttribute(Qt.WA_TransparentForMouseEvents)  # basılı tutunca gösterilecek özgün resim yok
        self.sure, self.kat, self.sakla = QComboBox(), QComboBox(), QCheckBox("Adımları .tpx dosyasında sakla")
        for s in SURELER:
            self.sure.addItem(f"{s} saniye", s)
        self.sure.setCurrentIndex(1)
        self.sakla.setChecked(sakla)
        self.sakla.setToolTip("Çizimi sonra açıp sürdürünce video baştan başlar gibi olmasın.\nDosyayı başkasına verirsen sildiğin şeyler de adımlarda görünür; istemiyorsan kapat ve yeniden kaydet.")
        f = QFormLayout()
        f.addRow("Süre", self.sure)
        f.addRow("Boy", self.kat)
        f.addRow("", QLabel(f"{len(film.L)} adım var. Geri aldıkların videoya girmez.", objectName="ipucu"))
        sag = QVBoxLayout()
        sag.addLayout(f)
        sag.addStretch(1)
        sag.addWidget(self.sakla)
        sag.addWidget(_dugmeler(self))
        d = QHBoxLayout(self)
        d.addWidget(self.resim, 1)
        d.addLayout(sag)
        self.saat = QTimer(self, singleShot=True, timeout=self._sonraki)
        self._kur()
        for k in (1, 2, 4, 5, 8, 10, 16, 20, 32):
            if max(self.v.en, self.v.boy) * k <= 2048:
                self.kat.addItem(f"{self.v.en * k} x {self.v.boy * k}", k)
        self.kat.setCurrentIndex(max(i for i in range(self.kat.count()) if not i or max(self.v.en, self.v.boy) * self.kat.itemData(i) <= 720))
        self.sure.currentIndexChanged.connect(self._kur)
        self.finished.connect(self.saat.stop)

    def _kur(self, *_):
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            self.v = video(self.film, self.sure.currentData())
        finally:
            QApplication.restoreOverrideCursor()
        self.i = -1
        self._sonraki()

    def _sonraki(self):
        self.i = (self.i + 1) % len(self.v.kareler)
        self.resim.yaz(P.tum(self.v, self.v.katmanlar[0])[self.i])
        self.saat.start(self.v.kareler[self.i])


class Filmler:
    """Pencerenin çizim videosu yarısı: PikselPenceresi bundan da türer."""

    def _film_kur(self, film=None, sakla=True):
        self.film, self.film_sakla = film or Film(), sakla

    def _film_isi(self):
        """Dosyadaki ve geçmişteki bütün adımları birleştiren iş; arka planda da çalışabilir."""
        f, L = self.film.kopya(), [b for b, _ in self.gecmis[:self.sira + 1]]

        def yap():
            for b in L:
                f.ekle(b)
            return f
        return yap

    def _dosya_isi(self):
        """.tpx baytlarını veren iş."""
        b, film = self.b, self._film_isi() if self.film_sakla else None
        return lambda: P.yaz(b, film().veri() if film else None)

    def video_sor(self):
        self.dur()
        L = []
        if not self._dene("Çizim videosu", lambda: L.append(self._film_isi()())):
            return
        if len(L[0].L) < 2:
            self.statusBar().showMessage("Video için önce bir şeyler çiz: her çizgi bir adım olur.", 6000)
            return
        d = VideoPenceresi(self, L[0], self.s.zemin, self.film_sakla)
        tamam = d.exec_() == QDialog.Accepted
        if d.sakla.isChecked() != self.film_sakla:
            self.film_sakla = d.sakla.isChecked()
            if self.proje:
                self.kayitli = None  # dosya yeniden kaydedilmeli
                self._yenile()
        yol = self._hedef_sor("Çizim videosunu kaydet", ".gif", "GIF (*.gif)") if tamam else None
        if yol:
            self.video_aktar(yol, d.v, d.kat.currentData())

    def video_aktar(self, yol, v, kat=1):
        L = []

        def f():
            if len(v.kareler) * v.en * v.boy * kat * kat > 1_500_000_000:
                raise ValueError("Bu boyda video belleğe sığmaz. Daha küçük bir boy ya da kısa bir süre seç.")
            veri, azaldi = P.gif(v, None, kat)
            dosya.bayt_yaz(yol, veri)
            L.append(azaldi)
        if self._dene("Kaydedilemedi", f):
            self.bildir(f"✓ Video kaydedildi: {yol.name}" + (". Renkler 255'e indirildi." if L[0] else ""), yol)
