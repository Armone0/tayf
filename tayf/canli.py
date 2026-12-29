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
from PyQt5.QtWidgets import QApplication, QMenu

import islem
import tasarimyapay
import yapay
import yapaymuzik
import zeka
from egitim import Egitim
from yapay import Hata

BOLUMLER = {"studyo": "Ülgen", "cizim": "Tulpar", "sayfa": "Ulukayın", "tasarim": "Umay"}  # Pencere'deki adı: görünen adı
ADLAR = {"fotograf": "Ayzıt", **BOLUMLER, "tahta": "Akana"}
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
        self.adimlar = {b: [] for b in (*ADLAR, "muzik")}  # yapay zekânın geçmişte bıraktığı adımlar
        self.sunucu = QLocalServer(self)
        self.sunucu.setSocketOptions(QLocalServer.UserAccessOption)
        self.sunucu.newConnection.connect(self._baglandi)
        # İzin yokken de durur ama hiçbir şey okumaz: yapay zekâ "Tayf kapalı" ile "izin yok"u ayırabilsin
        self.acik = QLocalServer(self)
        self.acik.setSocketOptions(QLocalServer.UserAccessOption)
        self.acik.newConnection.connect(lambda: self.acik.nextPendingConnection().abort())
        self.acik.listen(self.kanal + yapay.ACIK)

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

    def one_geldi(self, pencere):
        """Ekrana gelen modül not edilir; ana menüde en son kullanılan kalır."""
        self.bolum = next((b for b, p in self._pencereler() if p is pencere), self.bolum)

    def _pencereler(self):
        return [("fotograf", self.p), *((b, p) for b in (*BOLUMLER, "tahta") if (p := getattr(self.p, b)))]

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
            if ad not in ("pencere_bak", "pencere_muzik_bak"):
                self._bos_mu()
            return ISLEVLER[ad](self, **girdi)
        return yapay.guvenli(f)

    def _bos_mu(self):
        """Kullanıcının işinin ortasına girilmez."""
        w = QApplication.activeModalWidget() or QApplication.activePopupWidget()
        if w or any(e.isVisible() for p in (*(p for _, p in self._pencereler()), self.p.muzik) if p for e in p.findChildren(Egitim)):
            ad = w and (w.title() if isinstance(w, QMenu) else w.windowTitle()).replace("&", "")
            raise Hata(f"Tayf'ta bir menü, soru ya da eğitim açık{f' ({ad})' if ad else ''}. Kullanıcıdan kapatmasını iste.")
        if QApplication.mouseButtons():
            raise Hata("Kullanıcı şu an fareyle çalışıyor. Birazdan yeniden dene.")

    # --- ortak ---

    def _ekranda(self, bolum):
        """Kullanıcının görmediği iş değiştirilmez."""
        if not dict(self._pencereler())[bolum].isVisible():
            ad = ADLAR[bolum]
            raise Hata(f"{ad} şu an ekranda değil. Kullanıcıdan Tayf'ın ana menüsünden {ad} modülünü açmasını iste.")

    def _tuval(self, bolum):
        p = getattr(self.p, bolum)
        if not p or not p.s.w:
            raise Hata("Ülgen boş. Kullanıcıdan Ayzıt'ta Ctrl+L ile fotoğrafı göndermesini ya da Ülgen'de yeni tuval açmasını iste." if bolum == "studyo"
                       else f"{BOLUMLER[bolum]} modülünde açık belge yok. Kullanıcıdan Tayf'ın ana menüsünden {BOLUMLER[bolum]} modülünü açmasını iste.")
        if bolum in ("sayfa", "tasarim") and p.yer < 0:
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

    def _belge(self, bolum):
        """Bölümün başlığı, belgesi ve açık sayfası: yapay.belge_yaniti'nin girdisi."""
        p, ad = self._tuval(bolum), f"Açık {BOLUMLER[bolum]} belgesi"
        if bolum not in ("sayfa", "tasarim"):
            return ad, {"bilgi": {"w": p.s.w, "h": p.s.h}, "ana": [], "sayfalar": [p.s.katmanlar], "bolum": bolum}, 1
        b, no = p._belge(), p.yer + 1
        b["sayfalar"] = [*b["sayfalar"][:p.yer], p.s.katmanlar, *b["sayfalar"][no:]]  # daha adım olmamış değişiklik de görünsün
        return ad, b, no

    def _tuval_surumu(self, bolum):
        return ozet(yapay.belge_listesi(*self._belge(bolum)))

    def _tuval_yaniti(self, bolum, bolge=None):
        y = yapay.belge_yaniti(*self._belge(bolum), bolge)
        y[0]["text"] += f"\nsurum: {self._tuval_surumu(bolum)}"
        return y

    def _surumun_bolumu(self, surum):
        for b in BOLUMLER:
            try:
                if self._tuval_surumu(b) == surum:
                    return b
            except Hata:
                pass  # bu bölüm kapalı
        if self.p.tahta and self.p.tahta.b and surum == self._tahta_surumu():
            raise Hata("Bu sürüm Akana'nın. Tahtayı pencere_tahta ile değiştir.")
        raise Hata("Tuval son bakışından beri değişmiş ya da kapanmış, öğe numaraları kaymış olabilir. Önce pencere_bak ile bak.")

    # --- araçlar ---

    def bak(self, bolum=None, bolge=None, izgara=False, maske=None, karsilastir=False):
        bolum = bolum or self.bolum
        if bolum == "tahta":
            return self._tahta_yaniti(bolge)
        if bolum != "fotograf":
            return self._tuval_yaniti(bolum, bolge)
        return self._foto_yaniti(self._foto(), bolge, izgara, maske, karsilastir)

    def _ayni_foto(self, surum):
        p = self._foto()
        self._ekranda("fotograf")
        if surum != foto_surumu(p):
            raise Hata("Kullanıcı başka bir fotoğrafa geçmiş ya da kırpmayı değiştirmiş. Önce pencere_bak ile bak.")
        return p

    def buyut(self, surum, kat, temizle=False):
        p = self._ayni_foto(surum)
        if p.buyuyen:
            raise Hata("Zaten süren bir büyütme var. pencere_bak ile bitmesini bekle.")
        w, h = islem.donusum(p.foto["tam"].shape[1], p.foto["tam"].shape[0], p.p)[1]
        if w * h * kat * kat > zeka.BUYUK_PIKSEL:
            raise Hata(f"Sonuç çok büyük olur ({w * kat} x {h * kat}). Daha az büyüt ya da önce kırp.")
        p.buyut(kat, temizle)
        return self._foto_yaniti(p, on=f"Başladı; bu bilgisayarın hızına göre yaklaşık {max(5, round(w * h * 8e-6 * (0.25 if kat == 1 else 1.25 if temizle else 1)))} saniye sürer. "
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
        bolum = self._surumun_bolumu(surum)
        p = self._tuval(bolum)
        self._ekranda(bolum)
        s = p.s
        if s.kalem or s.tut:
            raise Hata("Kullanıcı şu an çizim yapıyor. Birazdan yeniden dene.")
        p._bekleyeni_yaz()
        once, L = p.gecmis[p.sira], [k.kopya() for k in s.katmanlar]
        yapay.islemleri_uygula(self._belge(bolum)[1], L, islemler, True)
        if len(L) < s.en_az:
            raise Hata("Son katman silinemez. Hiçbir değişiklik yapılmadı.")
        if bolum == "studyo":
            for k in L:
                k.grup = 0  # stüdyoda grubu çözecek menü yok
        s.katmanlar, s.ek, s.aktif = L, [], min(s.aktif, len(L) - 1) if s.aktif >= 0 else len(L) - 1
        s.nokta = s.tutulan = s.sekil = s.miknatis = s.toplu = s.lastik = s.maskede = None
        p.adim()
        self._yazildi(bolum, p, once)
        return self._tuval_yaniti(bolum)

    def tasarla(self, surum, islemler):
        if self._surumun_bolumu(surum) != "tasarim":
            raise Hata("Bu sürüm Umay'ın değil. Önce pencere_bak bolum=tasarim ile bak.")
        p = self._tuval("tasarim")
        self._ekranda("tasarim")
        if p.s.kalem or p.s.tut:
            raise Hata("Kullanıcı şu an çizim yapıyor. Birazdan yeniden dene.")
        p._bekleyeni_yaz()
        once = p.gecmis[p.sira]
        p.tasarimi_yaz(*tasarimyapay.uygula(p.bilgi, p.sayfalar, p.yer, p.depo["markalar"], islemler))
        self._yazildi("tasarim", p, once)
        return self._tuval_yaniti("tasarim")

    # --- Akana ---

    def _tahta(self):
        p = self.p.tahta
        if not p or not p.b:
            raise Hata("Akana'da açık tahta yok. Kullanıcıdan Tayf'ın ana menüsünden Akana'yı açmasını iste.")
        return p

    def _tahta_yaz(self):
        """Ekrandaki Akana, değiştirilmeye hazır."""
        p = self._tahta()
        self._ekranda("tahta")
        if p.s.is_ or p.s.yazan:
            raise Hata("Kullanıcı şu an tahtada çiziyor ya da yazıyor. Birazdan yeniden dene.")
        return p

    def _tahta_surumu(self):
        b = self.p.tahta.b
        return ozet(repr((b.zemin, [o._replace(resim=hash(o.resim)) for o in b.ogeler])))

    def _tahta_yaniti(self, bolge=None, degisen=None, adlar=None):
        import yapaytahta  # Akana açılmadan yüklenmesin
        p = self._tahta()
        s = p.s
        gorunen = (*s.tahtada(s.rect().topLeft()), *s.tahtada(s.rect().bottomRight())) if p.isVisible() else None
        metin, resim = yapaytahta.oku(p.b, bolge, degisen, adlar, s.secim, gorunen)
        return yapay.yanit(f"Açık Akana tahtası: {p.ad}. surum: {self._tahta_surumu()}\n{metin}", *([] if resim is None else [resim]))

    def tahta_degistir(self, surum, islemler):
        import yapaytahta
        p = self._tahta_yaz()
        if surum != self._tahta_surumu():
            raise Hata("Tahta son bakışından beri değişmiş. Önce pencere_bak bolum=tahta ile bak.")
        once, eski = p.gecmis[p.sira], p.b
        b, adlar = yapaytahta.uygula(eski, islemler)
        p.adim(b)
        self._yazildi("tahta", p, once)
        ilk = {o.id: o for o in eski.ogeler}
        degisen = {o.id for o in b.ogeler if ilk.get(o.id) != o}
        if L := [o for o in b.ogeler if o.id in degisen]:
            p.s.yapilani_goster(L)
        return self._tahta_yaniti(degisen=degisen, adlar=adlar)

    # --- Korkut ---

    def _muzik(self):
        p = self.p.muzik
        if not p or not p.acik:
            raise Hata("Korkut'ta açık müzik yok. Kullanıcıdan Tayf'ın ana menüsünden Korkut'u açmasını iste.")
        return p

    def _muzik_yaz(self):
        """Ekrandaki Korkut, değiştirilmeye hazır."""
        p = self._muzik()
        if not p.isVisible():
            raise Hata("Korkut şu an ekranda değil. Kullanıcıdan Tayf'ın ana menüsünden Korkut'u açmasını iste.")
        if p.kaydeden or p.kayitta and p.caliyor or p.basili:
            raise Hata("Kullanıcı şu an çalıyor ya da kayıt yapıyor. Birazdan yeniden dene.")
        p.adim()  # kullanıcının bekleyen değişikliği kendi adımı olsun
        return p

    def muzik_bak(self, desen=None, liste=None):
        p = self._muzik()
        metin = yapaymuzik.oku(p.v, desen, liste)
        return yapay.yanit(metin if liste else f"Korkut'ta açık müzik: {p.ad}. surum: {ozet(json.dumps(p.v))}\n{metin}")

    def muzik_degistir(self, surum, islemler):
        p = self._muzik_yaz()
        if surum != ozet(json.dumps(p.v)):
            raise Hata("Müzik son bakışından beri değişmiş. Önce pencere_muzik_bak ile bak.")
        once, p.v = p.gecmis[p.sira], yapaymuzik.uygula(p.v, islemler)
        p._yer_bul()
        p.degisti()
        p._her_seyi_goster()
        self._yazildi("muzik", p, once)
        return self.muzik_bak()

    def geri_al(self, bolum):
        if bolum == "muzik":
            p = self._muzik_yaz()
            if not any(p.gecmis[p.sira] is a for a in self.adimlar["muzik"]):
                raise Hata("Son adım senin değil, kullanıcının; onu yalnız kullanıcı geri alır.")
            p.gecmise_git(-1)
            return self.muzik_bak()
        if bolum == "tahta":
            p = self._tahta_yaz()
            if not any(p.gecmis[p.sira] is a for a in self.adimlar["tahta"]):
                raise Hata("Son adım senin değil, kullanıcının; onu yalnız kullanıcı geri alır.")
            p.git(-1)
            return self._tahta_yaniti()
        p = self._foto() if bolum == "fotograf" else self._tuval(bolum)
        self._ekranda(bolum)
        p._durdu() if bolum == "fotograf" else p._bekleyeni_yaz()
        if not any(p.gecmis[p.sira] is a for a in self.adimlar[bolum]):
            raise Hata("Son adım senin değil, kullanıcının; onu yalnız kullanıcı geri alır.")
        p._gecmise_git(-1) if bolum == "fotograf" else p.git(-1)
        return self._foto_yaniti(p) if bolum == "fotograf" else self._tuval_yaniti(bolum)


ISLEVLER = {"pencere_bak": Canli.bak, "pencere_duzenle": Canli.duzenle, "pencere_degistir": Canli.degistir, "pencere_geri_al": Canli.geri_al, "pencere_tasarim": Canli.tasarla, "pencere_tahta": Canli.tahta_degistir,
            "pencere_buyut": Canli.buyut, "pencere_muzik_bak": Canli.muzik_bak, "pencere_muzik_degistir": Canli.muzik_degistir}
