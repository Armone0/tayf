# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Yapay zekânın açık Tayf penceresinde çalışması. Araçlar menüsünden izin verilince dinler; her açılışta kapalı gelir.

MCP sunucusu (yapay.py) ayrı bir işlemdir. İsteğini yalnız bu Windows kullanıcısının ulaşabildiği yerel kanaldan gönderir, ağ kullanılmaz.
İstekler arayüzün kendi iş parçacığında ve pencerenin kendi geri alma adımlarıyla işlenir: her değişiklik Ctrl+Z ile geri alınır.
"""
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np
from PyQt5.QtCore import QObject
from PyQt5.QtNetwork import QLocalServer, QLocalSocket
from PyQt5.QtWidgets import QApplication

import islem
import yapay
import zeka
from egitim import Egitim
from yapay import Hata

EN_BUYUK = 5_000_000  # bir isteğin bayt sınırı


def ozet(metin):
    return hashlib.sha256(metin.encode()).hexdigest()[:8]


def foto_surumu(p):
    """Fotoğraf ya da görünen karesi değişince değişir: eski kareden okunan konum yanlış yere düşmesin."""
    return ozet(f"{p.yol}{json.dumps(p.p['kirp'], sort_keys=True)}")


class Canli(QObject):
    def __init__(self, pencere, veri):
        super().__init__(pencere)
        self.p, self.kanal, self.bolum = pencere, yapay.kanal(veri), "fotograf"  # bolum: en son kullanılan
        self.adimlar = {"fotograf": [], "sayfa": []}  # yapay zekânın geçmişte bıraktığı adımlar
        self.sunucu = QLocalServer(self)
        self.sunucu.setSocketOptions(QLocalServer.UserAccessOption)
        self.sunucu.newConnection.connect(self._baglandi)
        # İzin yokken de durur ama hiçbir şey okumaz: yapay zekâ "Tayf kapalı" ile "izin yok"u ayırabilsin
        self.acik = QLocalServer(self)
        self.acik.setSocketOptions(QLocalServer.UserAccessOption)
        self.acik.newConnection.connect(lambda: self.acik.nextPendingConnection().abort())
        self.acik.listen(self.kanal + yapay.ACIK)
        QApplication.instance().focusChanged.connect(self._odak)

    def ac(self):
        """Dinlemeye başlar; olmazsa nedenini döndürür."""
        s = QLocalSocket()
        s.connectToServer(self.kanal)
        if s.waitForConnected(200):  # Windows aynı adla ikinci dinleyiciye de izin veriyor, istek hangisine giderse
            return "Yapay zekâ izni zaten açık olan başka bir Tayf penceresinde verilmiş."
        return None if self.sunucu.listen(self.kanal) else self.sunucu.errorString()

    def kapat(self):
        self.sunucu.close()

    def bitir(self):
        self.kapat()
        self.acik.close()

    def _odak(self, _, yeni):
        if yeni and yeni.window() in (self.p, self.p.sayfa):
            self.bolum = "fotograf" if yeni.window() is self.p else "sayfa"

    def _baglandi(self):
        s = self.sunucu.nextPendingConnection()
        s.disconnected.connect(s.deleteLater)
        s.readyRead.connect(lambda: self._geldi(s))
        self._geldi(s)

    def _geldi(self, s):
        if s.bytesAvailable() > EN_BUYUK:
            s.abort()
        elif s.canReadLine():
            s.write(json.dumps(self.isle(bytes(s.readLine()))).encode() + b"\n")
            s.flush()

    def isle(self, bayt):
        def f():
            d = json.loads(bayt)
            ad, girdi = d["ad"], d["girdi"]
            if ad not in ISLEVLER:
                raise Hata(f"Bu Tayf sürümünde {ad} yok; Tayf'ı güncelle.")
            yapay.denetle(girdi, yapay.ARACLAR[ad][3])
            yapay.KOKLER[:] = [Path(k) for k in d["kokler"]]
            if ad != "pencere_bak":
                self._bos_mu()
            return ISLEVLER[ad](self, **girdi)
        return yapay.guvenli(f)

    def _bos_mu(self):
        """Kullanıcının işinin ortasına girilmez."""
        w = QApplication.activeModalWidget() or QApplication.activePopupWidget()
        if w or any(e.isVisible() for p in (self.p, self.p.sayfa) if p for e in p.findChildren(Egitim)):
            raise Hata("Tayf'ta bir menü, soru ya da eğitim açık. Kullanıcıdan kapatmasını iste.")
        if QApplication.mouseButtons():
            raise Hata("Kullanıcı şu an fareyle çalışıyor. Birazdan yeniden dene.")

    # --- ortak ---

    def _sayfa(self):
        p = self.p.sayfa
        if not p or not p.s.w:
            raise Hata("Sayfa bölümünde açık belge yok. Kullanıcıdan Tayf'ta Sayfa bölümünü açmasını iste.")
        if p.yer < 0:
            raise Hata("Kullanıcı ana sayfayı düzenliyor. Sıradan bir sayfaya geçmesini iste.")
        return p

    def _foto(self):
        p = self.p
        if p.istenen != p.yol:
            raise Hata("Fotoğraf açılıyor. Birazdan yeniden dene.")
        if not p.foto:
            raise Hata("Tayf'ta açık fotoğraf yok. Kullanıcıdan bir fotoğraf açmasını iste.")
        return p

    def _yazildi(self, bolum, p, once):
        """Yeni geçmiş adımı yapay zekânınsa not edilir ve kullanıcıya gösterilir."""
        son = p.gecmis[p.sira]
        if son is once:
            return
        self.adimlar[bolum] = [a for a in self.adimlar[bolum] if any(a is g for g in p.gecmis)] + [son]
        p.bildir("Yapay zekâ bir değişiklik yaptı. Geri almak için Ctrl+Z.")
        p.bildirim_sure.start()

    def _foto_yaniti(self, p, bolge=None, izgara=False, maske=None, karsilastir=False, on=""):
        ayar = {k: round(p.p[k], 3) for k, *_ in islem.KAYDIRICILAR if p.p[k]}
        k, (h, w) = yapay.gorunum(p.foto["tam"], p.p, bolge), p.foto["tam"].shape[:2]
        if p.buyuyen:
            on += f"{p.buyuyen.name} büyütülüyor, daha bitmedi.\n"
        metin = (f"{on}Açık fotoğraf: {p.yol.name}, {w} x {h} piksel. surum: {foto_surumu(p)}\nŞu anki ayarlar: {json.dumps(ayar)}, "
                 f"kırpma {json.dumps(p.p['kirp'])}, {len(p.p['maskeler'])} maske, {len(p.p['lekeler'])} silinmiş leke. {yapay.olcum(k)}")
        metin += yapay.maske_listesi(p.foto["orta"], p.p)
        once = []
        if karsilastir:
            once = [yapay.gorunum(p.foto["tam"], {**islem.varsayilan(), "kirp": p.p["kirp"]}, bolge)]
            metin += "\nİlk resim ayarsız, ikinci resim şimdiki hâli."
        if maske:
            if maske > len(p.p["maskeler"]):
                raise Hata(f"{maske} numaralı maske yok.")
            a = yapay.kes(yapay.maske_alani(p.foto["orta"], p.p, p.p["maskeler"][maske - 1]), bolge)
            a = cv2.resize(np.ascontiguousarray(a), k.shape[1::-1])[..., None] * 0.6
            k = (k * (1 - a) + np.float32([255, 0, 0]) * a).astype(np.uint8)
            metin += f"\n{maske}. maskenin yeri kırmızı."
        return yapay.yanit(metin, *once, yapay.izgarali(k, bolge) if izgara else k)

    def _sayfa_yaniti(self, p, bolge=None):
        b, no = p._belge(), p.yer + 1
        b["sayfalar"] = [*b["sayfalar"][:p.yer], p.s.katmanlar, *b["sayfalar"][no:]]  # daha adım olmamış değişiklik de görünsün
        y = yapay.belge_yaniti("Açık Sayfa belgesi", b, no, bolge)
        y[0]["text"] += f"\nsurum: {ozet(y[0]['text'])}"
        return y

    # --- araçlar ---

    def bak(self, bolum=None, bolge=None, izgara=False, maske=None, karsilastir=False):
        if (bolum or self.bolum) == "sayfa":
            return self._sayfa_yaniti(self._sayfa(), bolge)
        return self._foto_yaniti(self._foto(), bolge, izgara, maske, karsilastir)

    def _ayni_foto(self, surum):
        p = self._foto()
        if surum != foto_surumu(p):
            raise Hata("Kullanıcı başka bir fotoğrafa geçmiş ya da kırpmayı değiştirmiş. Önce pencere_bak ile bak.")
        return p

    def buyut(self, surum, kat):
        p = self._ayni_foto(surum)
        if p.buyuyen:
            raise Hata("Zaten süren bir büyütme var. pencere_bak ile bitmesini bekle.")
        w, h = islem.donusum(p.foto["tam"].shape[1], p.foto["tam"].shape[0], p.p)[1]
        if w * h * kat * kat > zeka.BUYUK_PIKSEL:
            raise Hata(f"Sonuç çok büyük olur ({w * kat} x {h * kat}). Daha az büyüt ya da önce kırp.")
        p.buyut(kat)
        return self._foto_yaniti(p, on=f"Başladı; bu bilgisayarın hızına göre yaklaşık {max(5, round(w * h * 8e-6 / (4 if kat == 1 else 1)))} saniye sürer. "
                                       "Bitince pencerede yeni dosya açılır ve surum değişir; pencere_bak ile bak.\n")

    def duzenle(self, surum, ayar=None, otomatik=False, kirp=None, maskeler=None, hazir=None, maske_sil=()):
        p = self._ayni_foto(surum)
        p._durdu()  # kullanıcının bekleyen değişikliği kendi adımı olsun
        once = p.gecmis[p.sira]
        p._ayarla(yapay._ayarla(p.foto["orta"], ayar, otomatik, kirp, maskeler, p.p, hazir, maske_sil))
        p._durdu()
        self._yazildi("fotograf", p, once)
        return self._foto_yaniti(p)

    def degistir(self, surum, islemler):
        p = self._sayfa()
        s = p.s
        if s.kalem or s.tut:
            raise Hata("Kullanıcı şu an çizim yapıyor. Birazdan yeniden dene.")
        if surum != self._sayfa_yaniti(p)[0]["text"][-8:]:
            raise Hata("Sayfa son bakışından beri değişmiş, öğe numaraları kaymış olabilir. Önce pencere_bak ile bak.")
        p._bekleyeni_yaz()
        once, L = p.gecmis[p.sira], [k.kopya() for k in s.katmanlar]
        yapay.islemleri_uygula(p._belge(), L, islemler, True)
        s.katmanlar, s.ek, s.aktif = L, [], min(s.aktif, len(L) - 1) if s.aktif >= 0 else len(L) - 1
        s.nokta = s.tutulan = s.sekil = s.toplu = s.lastik = None
        p.adim()
        self._yazildi("sayfa", p, once)
        return self._sayfa_yaniti(p)

    def geri_al(self, bolum):
        p = self._foto() if bolum == "fotograf" else self._sayfa()
        p._durdu() if bolum == "fotograf" else p._bekleyeni_yaz()
        if not any(p.gecmis[p.sira] is a for a in self.adimlar[bolum]):
            raise Hata("Son adım senin değil, kullanıcının; onu yalnız kullanıcı geri alır.")
        p._gecmise_git(-1) if bolum == "fotograf" else p.git(-1)
        return self._foto_yaniti(p) if bolum == "fotograf" else self._sayfa_yaniti(p)


ISLEVLER = {"pencere_bak": Canli.bak, "pencere_duzenle": Canli.duzenle, "pencere_degistir": Canli.degistir, "pencere_geri_al": Canli.geri_al,
            "pencere_buyut": Canli.buyut}
