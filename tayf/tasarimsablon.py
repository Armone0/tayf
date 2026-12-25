# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Umay'ın hazır tasarımları. Hepsi Tayf için çizildi; yazı tipleri Tayf'la gelenlerdir (OFL), görseller ornek_resim'in çizimidir."""
from PyQt5.QtCore import QRectF
from PyQt5.QtGui import QPainterPath

from duzen import cerceveye_koy
from katman import Katman
from tasarim import CIZGILER, FOTO_YERI, IKON_OGE, SEKILLER, SUSLER, bilgi, desen, ornek_resim, sekil, yazi, zemin


def _s(ad, x, y, en, renk, boy=None, aci=0, saydam=1.0):
    yol = next(d[ad] for d in (SEKILLER, SUSLER, CIZGILER, IKON_OGE) if ad in d)()
    k = sekil(yol, x, y, en, renk, ad, boy)
    k.aci, k.opaklik = aci % 360, saydam
    return k


def _foto(ad, x, y, en, boy, no=0, aci=0):
    """İçinde örnek görsel olan çerçeve."""
    k = _s(ad, x, y, en, "#d9d9d9", boy, aci)
    k.ad = FOTO_YERI
    L = [k]
    cerceveye_koy(L, k, Katman("Örnek görsel", 0, 0, ornek_resim(no, *((960, 1200) if boy >= en else (1280, 800)))))
    return L


def _kose(x, y, en, boy, r, renk, ad="Kutu"):
    """Köşesi r piksel yuvarlak kutu."""
    y_ = QPainterPath()
    y_.addRoundedRect(QRectF(0, 0, en, boy), r, r)
    return sekil(y_, x, y, en, renk, ad)


def _dugme(metin, x, y, en, boy, renk, yazi_renk, punto, **ek):
    """Ortasında yazı olan yuvarlak düğme; ikisi birlikte seçilir."""
    t = yazi(metin, x, y, en, punto, yazi_renk, **{"kalin": True, **ek})
    t.y = y + boy / 2
    return [_kose(x, y, en, boy, boy / 2, renk, "Düğme"), t]


def _grupla(*parcalar):
    """Her parça (katman listesi) ayrı grup olur; çerçeve ile görselinin grubu da yeniden numaralanır."""
    L = []
    for i, p in enumerate(parcalar, 1):
        p = p if isinstance(p, list) else [p]
        for k in p:
            k.grup = i if len(p) > 1 else 0
        L += p
    return L


def _belge(w, h, *sayfalar, dpi=96):
    return {"bilgi": bilgi(w, h, dpi), "ana": [], "sayfalar": [_grupla(*s) for s in sayfalar]}


def _indirim():
    w, h = 1080, 1080
    return _belge(w, h, [zemin(w, h, "#f25c54"), _s("Işınlar", -190, -250, 1460, "#f7b267", saydam=0.35), _s("Çok köşeli rozet", 160, 150, 760, "#fff3e2"),
                         yazi("BÜYÜK İNDİRİM", 240, 292, 600, 50, "#2d1e2f", kalin=True, harf=12), yazi("%50", 190, 335, 700, 370, "#f25c54", "Bebas Neue", aralik=100),
                         yazi("seçili ürünlerde", 240, 712, 600, 46, "#2d1e2f", "Poppins"), _dugme("Hemen incele", 330, 930, 420, 96, "#2d1e2f", "#fff3e2", 38)])


def _alinti():
    w, h = 1080, 1350
    return _belge(w, h, [zemin(w, h, "#f4ede4"), _s("Leke 1", -260, -240, 760, "#e2c29a", saydam=0.6), _s("Leke 3", 690, 980, 640, "#c0693c", saydam=0.85),
                         _s("Tırnak", 110, 290, 170, "#c0693c"),
                         yazi("Küçük adımlar, seni düşündüğünden uzağa götürür.", 110, 480, 860, 98, "#33251c", "Playfair Display", italik=True, hiza="sol", aralik=108),
                         _s("Düz çizgi", 110, 1040, 130, "#c0693c", 5), yazi("Söyleyen kişi", 110, 1070, 520, 40, "#33251c", "Poppins", hiza="sol")])


def _urun():
    w, h = 1080, 1350
    return _belge(w, h, [zemin(w, h, "#e2ece9"), _s("Daire", 560, -200, 780, "#ffffff", saydam=0.6), _foto("Kemer", 250, 170, 580, 760, 1),
                         [_s("Daire", 720, 660, 260, "#1f5651"), yazi("yeni", 740, 716, 220, 92, "#ffffff", "Pacifico", aralik=100)],
                         yazi("Ürününün adı", 90, 980, 900, 96, "#1f5651", "Playfair Display", True),
                         yazi("Onu özel yapan şeyi tek cümleyle anlat.", 190, 1112, 700, 40, "#33524f", "Poppins", aralik=130)])


def _duyuru():
    w, h = 1080, 1080
    return _belge(w, h, [zemin(w, h, "#14213d"), _s("Eğik çizgiler", 800, -110, 420, "#fca311"), _s("Noktalar", 80, 870, 150, "#ffffff", saydam=0.35),
                         yazi("DUYURU", 80, 250, 700, 62, "#fca311", "Oswald", True, "sol", harf=30),
                         yazi("Önemli\nhaberin\nburada", 80, 350, 800, 134, "#ffffff", kalin=True, hiza="sol", aralik=100),
                         yazi("Tarih, saat ve yer bilgisini buraya yaz.", 420, 880, 580, 40, "#e5e5e5", "Poppins", hiza="sag", aralik=135)])


def _kafe():
    w, h = 1080, 1080
    return _belge(w, h, [zemin(w, h, "#6f4630"), desen("Puantiye", w, h, "#e2c29a"), _s("Papatya", 150, 70, 780, "#fbf4ea"), _s("Fincan", 430, 230, 220, "#6f4630"),
                         yazi("Günaydın", 200, 420, 680, 112, "#6f4630", "Pacifico", aralik=100), yazi("taze demlendi", 240, 620, 600, 44, "#8a5a3a", "Poppins"),
                         _dugme("08.00 - 20.00 açığız", 280, 900, 520, 92, "#e2c29a", "#2f1d14", 36)])


def _ipucu():
    w, h = 1080, 1350
    def ic(no, baslik, metin):
        return [zemin(w, h, "#f8f5fd"), _s("Leke 2", 620, -230, 760, "#d3c4ee"), yazi(str(no), 90, 150, 420, 420, "#5b4a94", "Bebas Neue", hiza="sol", aralik=85),
                yazi(baslik, 90, 610, 900, 96, "#2a1f4a", kalin=True, hiza="sol", aralik=105), yazi(metin, 90, 780, 860, 46, "#2a1f4a", "Poppins", hiza="sol", aralik=140),
                _s("İnce ok", 860, 1210, 130, "#5b4a94")]
    return _belge(w, h, [zemin(w, h, "#5b4a94"), _s("Leke 2", -200, 760, 900, "#9a83cf", saydam=0.6), _s("Halkalar", 720, -120, 520, "#d3c4ee", saydam=0.5),
                         yazi("2 İPUCU", 90, 330, 700, 52, "#d3c4ee", "Oswald", True, "sol", harf=25),
                         yazi("Daha iyi fotoğraf çekmek için", 90, 430, 900, 124, "#ffffff", kalin=True, hiza="sol", aralik=104),
                         _dugme("Kaydır", 90, 1140, 280, 92, "#ffffff", "#5b4a94", 38)],
                  ic(1, "Işığa bak", "Güneşi arkana değil, yanına al. Yüzdeki gölgeler yumuşar, renkler canlanır."),
                  ic(2, "Kareyi üçe böl", "Konuyu tam ortaya değil, üçte birine koy. Fotoğraf daha rahat görünür."))


def _yolculuk():
    w, h = 1080, 1920
    return _belge(w, h, [_foto("Kare", -4, -4, 1088, 1928, 0), yazi("ROTA", 90, 250, 900, 54, "#fff3e2", "Oswald", True, harf=45),
                         yazi("YENİ YERLER", 40, 330, 1000, 214, "#fff3e2", "Bebas Neue", aralik=100),
                         [_kose(290, 1560, 500, 104, 52, "#fff3e2", "Etiket"), _s("Konum", 336, 1584, 44, "#a63d57"),
                          yazi("Şehir, ülke", 400, 1583, 350, 40, "#2d1e2f", "Poppins", hiza="sol")]])


def _soru():
    w, h = 1080, 1920
    return _belge(w, h, [zemin(w, h, "#f06fa4", "#5b4a94", 60), _s("Parıltı", 120, 300, 130, "#ffffff"), _s("Parıltı", 850, 1420, 90, "#ffffff", saydam=0.8),
                         yazi("Bana sor!", 90, 420, 900, 190, "#ffffff", "Pacifico", aralik=100), _kose(110, 820, 860, 460, 48, "#ffffff"),
                         yazi("Merak ettiğin her şeyi buraya yaz", 180, 900, 720, 64, "#3b2350", kalin=True, aralik=120), _kose(180, 1110, 720, 104, 52, "#f8e1ee", "Yazı yeri"),
                         yazi("Cevapları yarın paylaşıyorum", 140, 1340, 800, 44, "#ffffff", "Poppins")])


def _yeni_video():
    w, h = 1080, 1920
    return _belge(w, h, [zemin(w, h, "#111118"), _s("Işınlar", -260, 160, 1600, "#4326c9", saydam=0.55), _foto("Yuvarlak kare", 110, 520, 860, 560, 2),
                         _s("Oynat", 450, 710, 180, "#ffffff"), yazi("YENİ VİDEO", 60, 210, 960, 230, "#2ee6c8", "Bebas Neue", aralik=90),
                         yazi("Videonun başlığını buraya yaz", 110, 1150, 860, 76, "#ffffff", kalin=True, aralik=115),
                         _dugme("Şimdi izle", 300, 1480, 480, 120, "#ff2e93", "#111118", 50)])


def _video_oyun():
    w, h = 1280, 720
    return _belge(w, h, [zemin(w, h, "#111118", "#4326c9", 20), _s("Eğik çizgiler", 760, -160, 1040, "#ff2e93", saydam=0.9), _foto("Leke 2", 720, 90, 520, 540, 2),
                         yazi("İNANILMAZ", 50, 110, 680, 88, "#2ee6c8", "Oswald", True, "sol", aralik=100),
                         yazi("BU NASIL OLDU?", 50, 215, 700, 172, "#ffffff", "Bebas Neue", hiza="sol", aralik=84, kenar=7, kenar_renk="#111118"),
                         _dugme("BÖLÜM 1", 60, 600, 240, 72, "#ff2e93", "#111118", 34)])


def _video_vlog():
    w, h = 1280, 720
    return _belge(w, h, [_foto("Kare", -4, -4, 1288, 728, 1), [_kose(60, 190, 640, 350, 24, "#ffffff"), yazi("Bir günüm", 90, 215, 580, 118, "#1f5651", "Pacifico", aralik=100),
                         yazi("BENİMLE BİR GÜN GEÇİR", 90, 430, 580, 34, "#3f8577", kalin=True, harf=8)], _s("Oynat", 1080, 560, 110, "#ffffff")])


def _sunum():
    w, h = 1920, 1080
    ince = [zemin(w, h, "#f2fbfa"), _s("Kare", -4, -4, 40, "#2a9db0", 1088)]
    def kart(i, simge, baslik):
        x = 140 + i * 570
        return [_kose(x, 420, 500, 480, 28, "#ffffff"), _s(simge, x + 50, 470, 90, "#2a9db0"), yazi(baslik, x + 50, 600, 400, 50, "#0b2545", kalin=True, hiza="sol"),
                yazi("Bu konuyu iki satırda, sade bir dille anlat.", x + 50, 690, 400, 34, "#35516b", "Poppins", hiza="sol", aralik=140)]
    return _belge(w, h, [zemin(w, h, "#0b2545"), _s("Leke 3", 1060, -260, 1300, "#13517a"), _foto("Daire", 1180, 190, 640, 640, 1),
                         yazi("Sunumun\nbaşlığı", 140, 270, 960, 150, "#ffffff", kalin=True, hiza="sol", aralik=104),
                         yazi("Kısa bir alt başlık", 140, 690, 900, 52, "#8fd3d1", "Poppins", hiza="sol"), yazi("Ad Soyad  ·  2026", 140, 920, 700, 36, "#ffffff", "Poppins", hiza="sol")],
                  [*ince, yazi("Üç ana konu", 140, 170, 1500, 104, "#0b2545", kalin=True, hiza="sol"), kart(0, "Güneş", "Birinci"), kart(1, "Damla", "İkinci"), kart(2, "Yaprak", "Üçüncü")],
                  [zemin(w, h, "#2a9db0"), _s("Halkalar", -300, 380, 1100, "#8fd3d1", saydam=0.5), yazi("Teşekkürler", 210, 370, 1500, 210, "#ffffff", "Playfair Display", True),
                   yazi("Sorularını bekliyorum", 210, 680, 1500, 54, "#f2fbfa", "Poppins")])


def _dogum_gunu():
    w, h = 1500, 2102
    return _belge(w, h, [zemin(w, h, "#fff5f7"), _s("Konfeti", 60, 60, 1380, "#f06fa4"), _s("Konfeti", 100, 1240, 1300, "#ffd166", aci=90),
                         _s("Papatya", 200, 440, 1100, "#ffc0cf"), yazi("Doğum günü", 250, 700, 1000, 160, "#b0428f", "Pacifico", aralik=100),
                         yazi("PARTİSİ", 250, 1000, 1000, 200, "#3b2350", "Bebas Neue", harf=6, aralik=95),
                         yazi("12 Ocak Cumartesi, saat 15.00", 200, 1640, 1100, 62, "#3b2350", kalin=True), yazi("Adres bilgisini buraya yaz", 200, 1745, 1100, 50, "#3b2350", "Poppins")], dpi=300)


def _dugun():
    w, h = 1500, 2102
    ince = _kose(90, 90, 1320, 1922, 660, "#fffdf7", "Kâğıt")
    ince.vektor["cizgi"], ince.vektor["kalinlik"] = "#b08d57", 5
    ince.oturt()
    return _belge(w, h, [zemin(w, h, "#dfe5d8"), ince, _s("Dal", 540, 240, 190, "#7a9e5b", aci=-35), _s("Dal", 770, 240, 190, "#7a9e5b", aci=35),
                         yazi("BİRLİKTE EVLENİYORUZ", 250, 640, 1000, 42, "#6d5a3a", harf=30), yazi("Ayşe\n& Mehmet", 200, 730, 1100, 200, "#33402b", "Playfair Display", italik=True, aralik=100),
                         _s("Ortası yıldızlı", 550, 1310, 400, "#b08d57"), yazi("12 HAZİRAN 2027", 250, 1420, 1000, 60, "#33402b", kalin=True, harf=15),
                         yazi("Saat 19.00\nMekân adı, şehir", 250, 1530, 1000, 52, "#6d5a3a", "Lora", aralik=140)], dpi=300)


def _konser():
    w, h = 2480, 3508
    return _belge(w, h, [zemin(w, h, "#0e1020", "#2b2f63", 90), _s("Halkalar", 290, 560, 1900, "#5961c9", saydam=0.7), _foto("Daire", 590, 860, 1300, 1300, 2),
                         yazi("CANLI MÜZİK", 200, 250, 2080, 110, "#a3a9f2", "Oswald", True, harf=45), yazi("GECE KONSERİ", 60, 2230, 2360, 460, "#f1f2ff", "Bebas Neue", aralik=100),
                         yazi("Sanatçı adı  ·  Konuk sanatçı", 200, 2780, 2080, 90, "#a3a9f2", "Poppins"),
                         _dugme("12 Ocak Cumartesi, 21.00", 540, 2960, 1400, 220, "#f7b267", "#0e1020", 90), yazi("Mekân adı, şehir", 200, 3250, 2080, 84, "#f1f2ff", "Poppins")], dpi=300)


def _kartvizit():
    w, h = 1004, 650
    return _belge(w, h, [zemin(w, h, "#1f5651"), _s("Leke 1", 620, 220, 640, "#3f8577"), _s("Yaprak", 432, 150, 140, "#f7d9a8"), yazi("MARKA", 102, 320, 800, 104, "#ffffff", kalin=True, harf=18),
                         yazi("kısa tanıtım sözün", 102, 460, 800, 36, "#f7d9a8", "Poppins")],
                  [zemin(w, h, "#ffffff"), _s("Kare", -4, 560, 1012, "#1f5651", 94), _s("Leke 1", 740, -140, 420, "#e2ece9"),
                   yazi("Ad Soyad", 70, 110, 660, 78, "#1f5651", kalin=True, hiza="sol"), yazi("Görev", 70, 212, 660, 38, "#3f8577", "Poppins", hiza="sol"),
                   yazi("telefon\ne-posta\nadres", 70, 330, 700, 34, "#33524f", "Poppins", hiza="sol", aralik=140)], dpi=300)


def _album():
    w, h = 1600, 1600
    return _belge(w, h, [zemin(w, h, "#f3e3cf"), _foto("Kare", 200, 170, 1200, 900, 3), _s("Leke 2", 1010, 760, 480, "#c0693c", saydam=0.92),
                         yazi("ALBÜM ADI", 200, 1130, 1200, 230, "#33251c", "Bebas Neue", hiza="sol", aralik=100), yazi("sanatçı adı", 200, 1390, 1200, 72, "#c0693c", "Lora", hiza="sol", italik=True)])


def _kitap():
    w, h = 1600, 2560
    return _belge(w, h, [zemin(w, h, "#1b3022"), _s("Dal", 560, 1180, 480, "#7a9e5b"), _s("Daire", 500, 480, 600, "#f6dd4a"), _s("Leke 3", -300, 1900, 1100, "#356b45"),
                         _s("Leke 1", 900, 2000, 1100, "#356b45"), yazi("Kitabın Adı", 100, 180, 1400, 200, "#f7f6e7", "Playfair Display", True), yazi("YAZAR ADI", 100, 2340, 1400, 84, "#f7f6e7", harf=30)])


# (ad, tür, üretici). Tür, tasarim.BOYUTLAR'daki türlerdendir.
SABLONLAR = [("İndirim", "Gönderi", _indirim), ("Alıntı", "Gönderi", _alinti), ("Yeni ürün", "Gönderi", _urun), ("Yolculuk", "Hikâye", _yolculuk),
             ("Duyuru", "Gönderi", _duyuru), ("Bana sor", "Hikâye", _soru), ("İpuçları, 3 sayfa", "Gönderi", _ipucu), ("Kafe", "Gönderi", _kafe),
             ("Yeni video", "Hikâye", _yeni_video), ("Oyun videosu", "Video kapağı", _video_oyun), ("Günlük video", "Video kapağı", _video_vlog),
             ("Sunum, 3 sayfa", "Sunum", _sunum), ("Doğum günü", "Baskı", _dogum_gunu), ("Düğün davetiyesi", "Baskı", _dugun), ("Konser afişi", "Baskı", _konser),
             ("Kartvizit, 2 yüz", "Baskı", _kartvizit), ("Albüm kapağı", "Kapak", _album), ("Kitap kapağı", "Kapak", _kitap)]
