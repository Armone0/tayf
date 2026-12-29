# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Umay'ın hazır tasarımları. Hepsi Tayf için çizildi; yazı tipleri Tayf'la gelenlerdir (OFL), görseller ornek_resim'in çizimidir."""
import calendar
import math
from datetime import date

from PyQt5.QtCore import QRectF
from PyQt5.QtGui import QPainterPath

import dil
from duzen import cerceveye_koy
from katman import Katman
from tasarim import CIZGILER, FOTO_YERI, IKON_OGE, SEKILLER, SUSLER, bilgi, desen, oge, ornek_resim, sekil, zemin
from tasarim import yazi as _yazi


def yazi(metin, *a, **k):
    return _yazi(dil.c(metin), *a, **k)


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


AYLAR = ("Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık")
GUNLER = ("Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz")


def _takvim_yili():
    """Yılın son çeyreğinde gelecek yılın takvimi istenir."""
    b = date.today()
    return b.year + (b.month >= 10)


def _ay_tablosu(yil, ay, x, y, en, punto, renk, tatil, font="Montserrat", aralik=175):
    """Her gün bir sütun yazı: yazı tipi ya da rengi değişince tablo bozulmaz."""
    haftalar, L = calendar.Calendar(0).monthdayscalendar(yil, ay), []
    for i, g in enumerate(GUNLER):
        r = tatil if i == 6 else renk
        sutun = "\n".join(str(h[i] or " ") for h in haftalar)
        L += [yazi(g, x + i * en / 7, y, en / 7, round(punto * 0.55), r, font, True), yazi(sutun, x + i * en / 7, y + punto * 1.3, en / 7, punto, r, font, aralik=aralik)]
    return L


def _takvim_aylik():
    w, h, yil = 2480, 3508, _takvim_yili()
    renkler = ("#2a9db0", "#5961c9", "#7a9e5b", "#f06fa4", "#356b45", "#f25c54", "#e07a2f", "#2a9db0", "#b07d53", "#c0693c", "#6f4630", "#d02f4b")
    return _belge(w, h, *([zemin(w, h, "#fffdf8"), _foto("Kare", 0, 0, w, 1640, i), yazi(ay, 160, 1740, 1500, 230, r, "Playfair Display", True, "sol", aralik=100),
                           yazi(str(yil), 1560, 1810, 760, 130, "#4a4a4a", "Bebas Neue", hiza="sag", aralik=100), _s("Düz çizgi", 160, 2060, 2160, r, 8),
                           _ay_tablosu(yil, i + 1, 160, 2150, 2160, 100, "#2a2a2a", r)] for i, (ay, r) in enumerate(zip(AYLAR, renkler))), dpi=300)


def _takvim_yillik():
    w, h, yil = 2480, 3508, _takvim_yili()
    return _belge(w, h, [zemin(w, h, "#f4ede4"), _s("Leke 2", 1500, -420, 1500, "#e2c29a", saydam=0.6), yazi(str(yil), 160, 130, 1500, 420, "#c0693c", "Bebas Neue", hiza="sol", aralik=100),
                         *([yazi(ay, 170 + i % 3 * 740, 690 + i // 3 * 690, 660, 70, "#c0693c", "Playfair Display", True, "sol", aralik=100),
                            *_ay_tablosu(yil, i + 1, 170 + i % 3 * 740, 800 + i // 3 * 690, 660, 42, "#33251c", "#c0693c", "Poppins", 132)] for i, ay in enumerate(AYLAR))], dpi=300)


def _masaustu():
    w, h = 2560, 1440
    return _belge(w, h, [_foto("Kare", -4, -4, w + 8, h + 8, 2), yazi("Bugün, dünden bir adım ileri.", 160, 300, 1060, 128, "#ffffff", "Playfair Display", italik=True, hiza="sol", aralik=112),
                         _s("Fırça çizgisi", 160, 660, 420, "#f7b267")])


def _masaustu_pano():
    w, h = 2560, 1440
    def kart(x, baslik, renk):
        return [_kose(x, 330, 680, 860, 36, "#ffffff"), _kose(x + 48, 380, 584, 92, 46, renk), yazi(baslik, x + 48, 397, 584, 46, "#ffffff", kalin=True)]
    return _belge(w, h, [zemin(w, h, "#e2ece9"), desen("Kareler", w, h, "#1f5651"), _s("Yapraklar", 2180, -40, 420, "#7fb7a4"), yazi("Masam düzenli", 150, 110, 1500, 120, "#1f5651", "Pacifico", hiza="sol", aralik=100),
                         kart(150, "Yapılacak", "#f25c54"), kart(940, "Süren işler", "#f7a23b"), kart(1730, "Bitti", "#3f8577")])


def _telefon_duvar():
    w, h = 1440, 3120
    return _belge(w, h, [zemin(w, h, "#f8e1ee", "#9a83cf", 90), _s("Daire", 370, 1130, 700, "#fff5f7", saydam=0.75), _s("Leke 1", -420, 2220, 1300, "#5b4a94", saydam=0.85),
                         _s("Leke 2", 620, 2480, 1300, "#2a1f4a", saydam=0.9), _s("Yıldızlar", 200, 760, 1040, "#ffffff", saydam=0.8), yazi("yavaşla", 220, 1360, 1000, 200, "#5b4a94", "Pacifico", aralik=100)])


def _telefon_cizgili():
    w, h = 1440, 3120
    yaylar = [_s("Daire", 720 - r, 3120 - r, 2 * r, c) for r, c in ((1500, "#a63d57"), (1200, "#f25c54"), (900, "#f7b267"), (600, "#ffd166"), (300, "#fff3e2"))]
    return _belge(w, h, [zemin(w, h, "#2d1e2f"), _s("Yıldızlar", 220, 420, 1000, "#f7b267", saydam=0.6), yaylar])


def _ozgecmis():
    w, h = 2480, 3508
    def bolum(baslik, y, *isler):
        L = [yazi(baslik, 960, y, 1360, 62, "#1f5651", kalin=True, hiza="sol", harf=8), _s("Düz çizgi", 960, y + 100, 1360, "#1f5651", 5)]
        for i, (ad, yer, metin) in enumerate(isler):
            L += [yazi(ad, 960, y + 150 + i * 330, 900, 50, "#1d2b29", kalin=True, hiza="sol"), yazi(yer, 1840, y + 154 + i * 330, 480, 40, "#3f8577", "Poppins", hiza="sag"),
                  yazi(metin, 960, y + 232 + i * 330, 1360, 40, "#33524f", "Poppins", hiza="sol", aralik=135)]
        return L

    def yan(baslik, y, metin):
        return [yazi(baslik, 130, y, 580, 50, "#f7d9a8", kalin=True, hiza="sol", harf=8), yazi(metin, 130, y + 100, 600, 40, "#ffffff", "Poppins", hiza="sol", aralik=155)]
    is_ = "Burada ne yaptığını ve sonucunu iki satırda anlat. Sayı vermek etkisini artırır."
    return _belge(w, h, [zemin(w, h, "#ffffff"), _s("Kare", -4, -4, 844, "#1f5651", 3516), _foto("Daire", 170, 170, 500, 500, 1), yan("İLETİŞİM", 800, "telefon\ne-posta\nşehir\nportfolyo adresi"),
                         yan("BECERİLER", 1300, "Birinci beceri\nİkinci beceri\nÜçüncü beceri\nDördüncü beceri\nBeşinci beceri"), yan("DİLLER", 1870, "Türkçe, anadil\nİngilizce, iyi"), yan("İLGİ ALANLARI", 2230, "Fotoğraf, doğa yürüyüşü, müzik"),
                         yazi("Ad Soyad", 960, 190, 1360, 170, "#1f5651", kalin=True, hiza="sol", aralik=100), yazi("Mesleğin", 960, 410, 1360, 68, "#3f8577", "Poppins", hiza="sol"),
                         yazi("Kendini iki üç cümleyle tanıt. Ne yaptığını, neyi iyi yaptığını ve ne aradığını yaz.", 960, 560, 1360, 44, "#33524f", "Poppins", hiza="sol", aralik=140),
                         bolum("DENEYİM", 830, ("Görev adı, Kurum", "2024 - bugün", is_), ("Görev adı, Kurum", "2021 - 2024", is_), ("Görev adı, Kurum", "2019 - 2021", is_)),
                         bolum("EĞİTİM", 2030, ("Bölüm, Üniversite", "2015 - 2019", "Bitirme konusu ya da öne çıkan başarı."),), bolum("PROJELER", 2580, ("Proje adı", "2025", is_), ("Proje adı", "2023", is_))], dpi=300)


def _ozgecmis_sade():
    w, h = 2480, 3508
    def satir(y, yil, ad, metin):
        return [yazi(yil, 220, y + 6, 480, 42, "#c0693c", "Lora", italik=True, hiza="sol"), yazi(ad, 760, y, 1500, 52, "#33251c", "Lora", True, "sol"),
                yazi(metin, 760, y + 82, 1500, 42, "#5a4a3f", "Lora", hiza="sol", aralik=140)]

    def baslik(ad, y):
        return [yazi(ad, 220, y, 2040, 66, "#33251c", "Playfair Display", True, "sol"), _s("Düz çizgi", 220, y + 108, 2040, "#dfae79", 4)]
    m = "Sorumluluğunu ve elde ettiğin sonucu kısaca yaz, gereksiz ayrıntıya girme."
    return _belge(w, h, [zemin(w, h, "#fdfaf5"), yazi("Ad Soyad", 220, 240, 2040, 210, "#33251c", "Playfair Display", aralik=100), yazi("Meslek  ·  Şehir  ·  e-posta  ·  telefon", 220, 530, 2040, 46, "#c0693c", "Lora"),
                         _s("Ortası yıldızlı", 1040, 650, 400, "#c0693c"), yazi("Kim olduğunu ve ne aradığını anlatan iki cümle. Sade ve dürüst olsun.", 460, 770, 1560, 50, "#5a4a3f", "Lora", italik=True, aralik=145),
                         baslik("Deneyim", 1030), satir(1190, "2024 - bugün", "Görev adı, Kurum", m), satir(1480, "2021 - 2024", "Görev adı, Kurum", m), satir(1770, "2019 - 2021", "Görev adı, Kurum", m),
                         baslik("Eğitim", 2120), satir(2280, "2015 - 2019", "Bölüm, Üniversite", "Ortalama, burs ya da bitirme konusu."), baslik("Beceriler", 2620),
                         yazi("Birinci beceri, ikinci beceri, üçüncü beceri, dördüncü beceri, beşinci beceri, altıncı beceri", 220, 2780, 2040, 48, "#5a4a3f", "Lora", hiza="sol", aralik=150)], dpi=300)


def _menu():
    w, h = 2480, 3508
    def bolum(baslik, x, y, *urunler):
        return [yazi(baslik, x, y, 940, 110, "#d02f4b", "Pacifico", hiza="sol", aralik=100),
                *(k for i, (ad, fiyat, ic) in enumerate(urunler) for k in (yazi(ad, x, y + 210 + i * 225, 700, 56, "#2b0f1a", kalin=True, hiza="sol"), yazi(fiyat, x + 680, y + 210 + i * 225, 260, 56, "#d02f4b", kalin=True, hiza="sag"),
                                                                         yazi(ic, x, y + 290 + i * 225, 900, 40, "#7d5560", "Poppins", hiza="sol")))]
    u = ("Yemeğin adı", "120 TL", "içindekileri buraya yaz")
    return _belge(w, h, [zemin(w, h, "#fdf1ef"), _s("Kare", -4, -4, w + 8, "#2b0f1a", 760), _s("Dal", 180, 150, 240, "#f29ca0", aci=-30, saydam=0.7), _s("Dal", 2060, 150, 240, "#f29ca0", aci=30, saydam=0.7),
                         yazi("MENÜ", 440, 150, 1600, 330, "#fdf1ef", "Bebas Neue", harf=14, aralik=100), yazi("mekânının adı", 440, 520, 1600, 84, "#f29ca0", "Playfair Display", italik=True),
                         bolum("Başlangıçlar", 200, 900, u, u, u, u), bolum("Ana yemekler", 1340, 900, u, u, u, u), bolum("Tatlılar", 200, 2110, u, u, u), bolum("İçecekler", 1340, 2110, u, u, u),
                         _dugme("Rezervasyon: telefon numaran", 640, 3180, 1200, 150, "#d02f4b", "#ffffff", 60)], dpi=300)


def _menu_hikaye():
    w, h = 1080, 1920
    L = [zemin(w, h, "#2f1d14"), _s("Leke 1", -260, 1330, 900, "#6f4630", saydam=0.7), oge("Çıkartmalar", "Sıcak içecek", 540, 330, 330, "#ffffff"), yazi("Bugün ne içsek?", 90, 540, 900, 104, "#e2c29a", "Pacifico", aralik=100)]
    for i, (ad, f) in enumerate((("Türk kahvesi", "70 TL"), ("Filtre kahve", "85 TL"), ("Sütlü kahve", "95 TL"), ("Soğuk kahve", "110 TL"), ("Sıcak çikolata", "100 TL"))):
        y = 800 + i * 150
        L.append([yazi(ad, 130, y, 560, 56, "#fbf4ea", "Poppins", hiza="sol"), yazi(f, 690, y, 260, 56, "#f7b267", "Poppins", True, "sag"), _s("Noktalı çizgi", 130, y + 96, 820, "#b07d53", 7)])
    return _belge(w, h, [*L, yazi("Mekânının adı ve adresi", 90, 1690, 900, 42, "#e2c29a", "Poppins")])


def _is_ilani():
    w, h = 1200, 627
    return _belge(w, h, [zemin(w, h, "#0b2545"), _s("Leke 3", 700, -190, 820, "#13517a"), _foto("Daire", 780, 124, 380, 380, 1), yazi("EKİBİMİZE KATIL", 64, 84, 640, 34, "#8fd3d1", "Oswald", True, "sol", harf=20),
                         yazi("Pozisyonun\nadı", 64, 150, 680, 104, "#ffffff", kalin=True, hiza="sol", aralik=104), yazi("Şehir  ·  Tam zamanlı", 64, 410, 640, 34, "#8fd3d1", "Poppins", hiza="sol"),
                         _dugme("Başvur", 64, 496, 240, 72, "#2a9db0", "#ffffff", 32)])


def _basari():
    w, h = 1200, 627
    return _belge(w, h, [zemin(w, h, "#f2fbfa"), _s("Kare", -4, -4, 30, "#2a9db0", 635), yazi("%48", 90, 110, 520, 270, "#13517a", "Bebas Neue", hiza="sol", aralik=100),
                         yazi("daha hızlı teslimat", 90, 400, 520, 40, "#2a9db0", kalin=True, hiza="sol"), yazi("Bunu nasıl başardık?", 640, 140, 480, 58, "#0b2545", kalin=True, hiza="sol", aralik=110),
                         yazi("Sonuca götüren adımı burada iki üç satırla anlat. Kısa tut, ayrıntıyı yoruma bırak.", 640, 320, 480, 30, "#35516b", "Poppins", hiza="sol", aralik=145)])


def _yatay_soz():
    w, h = 1600, 900
    return _belge(w, h, [zemin(w, h, "#111111"), _s("Tırnak", 120, 120, 150, "#ffd166"), yazi("Kısa yaz, bir şey söyle, sonra sus.", 120, 300, 1240, 108, "#ffffff", "Oswald", True, "sol", aralik=112),
                         _s("Düz çizgi", 120, 720, 160, "#ffd166", 8), yazi("Adın", 120, 756, 800, 44, "#cfcfcf", "Poppins", hiza="sol"), _s("Halkalar", 1220, 520, 620, "#ffd166", saydam=0.35)])


def _kanal():
    w, h = 2560, 1440  # orta 1546 x 423 her ekranda görünür: yazı oraya sığar
    return _belge(w, h, [zemin(w, h, "#4326c9", "#111118", 20), _s("Işınlar", 280, -280, 2000, "#ff2e93", saydam=0.3), _s("Nokta geçişi", -60, 900, 620, "#2ee6c8", saydam=0.5), _s("Nokta geçişi", 2000, -80, 620, "#2ee6c8", aci=180, saydam=0.5),
                         yazi("KANALININ ADI", 530, 560, 1500, 200, "#ffffff", "Bebas Neue", harf=5, aralik=100), _dugme("Her hafta yeni video", 930, 800, 700, 104, "#2ee6c8", "#111118", 48)])


def _profil_kapak():
    w, h = 1584, 396
    return _belge(w, h, [zemin(w, h, "#14213d"), _s("Eğik çizgiler", 1180, -30, 480, "#fca311", saydam=0.9), yazi("Ne yaptığını tek cümleyle söyle", 470, 96, 720, 58, "#ffffff", kalin=True, hiza="sol", aralik=110),
                         yazi("uzmanlık  ·  uzmanlık  ·  uzmanlık", 470, 262, 700, 30, "#fca311", "Poppins", hiza="sol")])


def _ince_kapak():
    w, h = 1500, 500
    return _belge(w, h, [zemin(w, h, "#f7d9c8", "#f29ca0", 0), _s("Güneş doğuşu", 1070, 90, 420, "#fff5f0"), _s("Dalgalar", -40, 300, 420, "#ffffff", saydam=0.5), yazi("merhaba, ben...", 420, 120, 620, 96, "#7d1535", "Pacifico", aralik=100),
                         yazi("çizer, yazar, gezer", 420, 300, 620, 40, "#7d1535", "Poppins")])


def _video_ogretici():
    w, h = 1280, 720
    return _belge(w, h, [zemin(w, h, "#ffd166"), _s("Halkalar", 720, 60, 700, "#f7b267", saydam=0.9), oge("Çıkartmalar", "Işık", 1010, 380, 440, "#ffffff"), _dugme("3 ADIMDA", 60, 80, 280, 76, "#d02f4b", "#ffffff", 38),
                         yazi("KOLAYCA ÖĞREN", 60, 190, 700, 196, "#2d1e2f", "Bebas Neue", hiza="sol", aralik=88), yazi("baştan sona anlatım", 60, 600, 640, 40, "#2d1e2f", kalin=True, hiza="sol")])


def _once_sonra():
    w, h = 1080, 1080
    return _belge(w, h, [zemin(w, h, "#f7f6e7"), _foto("Kare", 40, 190, 490, 720, 3), _foto("Kare", 550, 190, 490, 720, 1), yazi("Ne değişti?", 90, 48, 900, 88, "#1b3022", "Playfair Display", True, aralik=100),
                         _dugme("ÖNCE", 185, 870, 200, 80, "#1b3022", "#f7f6e7", 34), _dugme("SONRA", 695, 870, 200, 80, "#f6dd4a", "#1b3022", 34), yazi("kısa açıklama buraya", 90, 985, 900, 36, "#356b45", "Poppins")])


def _yorum():
    w, h = 1080, 1080
    return _belge(w, h, [zemin(w, h, "#d3c4ee"), _kose(90, 200, 900, 700, 48, "#ffffff"), _foto("Daire", 440, 100, 200, 200, 1), *(_s("Yıldız", 350 + i * 78, 340, 68, "#f7b267") for i in range(5)),
                         yazi("Beklediğimden çok daha iyiydi. Herkese gönül rahatlığıyla öneririm.", 170, 460, 740, 56, "#2a1f4a", "Lora", italik=True, aralik=140), yazi("Müşterinin adı", 170, 790, 740, 38, "#5b4a94", kalin=True)])


def _tarif():
    w, h = 1080, 1350
    return _belge(w, h, [zemin(w, h, "#fbf4ea"), _foto("Kare", -4, -4, 1088, 600, 3), [_s("Fırça izi", 120, 560, 840, "#7a9e5b", 290), yazi("Tarifin adı", 160, 640, 760, 110, "#ffffff", "Caveat", True, aralik=100)],
                         yazi("MALZEMELER", 90, 930, 420, 36, "#c0693c", kalin=True, hiza="sol", harf=8), yazi("2 su bardağı un\n1 yumurta\nyarım paket tereyağı\nbir tutam tuz", 90, 995, 420, 34, "#33251c", "Poppins", hiza="sol", aralik=155),
                         yazi("YAPILIŞI", 560, 930, 430, 36, "#c0693c", kalin=True, hiza="sol", harf=8), yazi("Hepsini karıştır, yarım saat dinlendir, 180 derecede altın rengi olana kadar pişir.", 560, 995, 430, 34, "#33251c", "Poppins", hiza="sol", aralik=155)])


def _emlak():
    w, h = 1080, 1350
    return _belge(w, h, [zemin(w, h, "#ffffff"), _foto("Kare", 0, 0, 1080, 800, 1), [_kose(60, 60, 330, 92, 16, "#f25c54"), yazi("SATILIK", 60, 80, 330, 44, "#ffffff", "Oswald", True, harf=8)],
                         yazi("Bahçeli, aydınlık ev", 70, 850, 940, 74, "#14213d", kalin=True, hiza="sol"), yazi("Mahalle, ilçe, şehir", 70, 965, 940, 38, "#6b7280", "Poppins", hiza="sol"),
                         *([_s(s, 70 + i * 320, 1065, 54, "#f25c54"), yazi(m, 140 + i * 320, 1068, 240, 36, "#14213d", "Poppins", hiza="sol")] for i, (s, m) in enumerate((("Ev", "3 + 1"), ("Güneş", "Güney"), ("Konum", "120 m²")))),
                         _dugme("Ara: telefon numaran", 70, 1190, 940, 104, "#14213d", "#ffffff", 40)])


def _geri_sayim():
    w, h = 1080, 1920
    return _belge(w, h, [zemin(w, h, "#d02f4b"), desen("Konfeti", w, h, "#ffffff"), yazi("SON", 90, 330, 900, 130, "#ffd166", "Oswald", True, harf=40, aralik=100), yazi("3", 90, 440, 900, 820, "#ffffff", "Bebas Neue", aralik=90),
                         yazi("GÜN", 90, 1230, 900, 180, "#ffd166", "Oswald", True, harf=30, aralik=100), yazi("Kaçırmamak için takipte kal", 140, 1520, 800, 46, "#ffffff", "Poppins")])


def _gunluk_hikaye():
    w, h = 1080, 1920
    a, b = oge("Çıkartmalar", "Polaroid", 380, 690, 860, "#ffffff"), oge("Çıkartmalar", "Polaroid", 700, 1230, 860, "#ffffff")
    for L, aci in ((a, 354), (b, 5)):
        x, y = L[0].x, L[0].y
        for k in L:
            r = math.radians(aci)
            k.x, k.y, k.aci = x + (k.x - x) * math.cos(r) - (k.y - y) * math.sin(r), y + (k.x - x) * math.sin(r) + (k.y - y) * math.cos(r), aci
    return _belge(w, h, [zemin(w, h, "#e8d9c5"), desen("Kâğıt", w, h, "#000000"), a, b, oge("Çıkartmalar", "Bant", 360, 270, 260, "#ffffff"), yazi("güzel günler", 90, 1700, 900, 110, "#7a4a2f", "Caveat", True, aralik=100)])


def _sunum_koyu():
    w, h = 1920, 1080
    def ust(no, baslik):
        return [zemin(w, h, "#0e1020"), yazi(f"0{no}", 130, 110, 300, 60, "#f7b267", "Oswald", True, "sol"), yazi(baslik, 130, 200, 1500, 96, "#f1f2ff", kalin=True, hiza="sol"), _s("Düz çizgi", 130, 340, 160, "#f7b267", 8)]
    def sutun(i, oran, ad):
        boy = 440 * oran // 100
        return [_kose(1010 + i * 200, 860 - boy, 130, boy, 16, "#f7b267" if i == 3 else "#5961c9", "Sütun"), yazi(f"%{oran}", 980 + i * 200, 800 - boy, 190, 36, "#f1f2ff", kalin=True), yazi(ad, 980 + i * 200, 885, 190, 30, "#a3a9f2", "Poppins")]
    def adim(i, ad):
        x = 130 + i * 430
        return [_s("Daire", x, 480, 110, "#5961c9"), yazi(str(i + 1), x, 502, 110, 54, "#ffffff", kalin=True), yazi(ad, x, 640, 370, 46, "#f1f2ff", kalin=True, hiza="sol"),
                yazi("Bu adımda ne olacağını kısaca yaz.", x, 720, 360, 32, "#a3a9f2", "Poppins", hiza="sol", aralik=140)]
    return _belge(w, h, [zemin(w, h, "#0e1020", "#2b2f63", 30), _s("Halkalar", 1020, -160, 1200, "#5961c9", saydam=0.6), yazi("PROJE ADI", 130, 380, 1300, 220, "#f1f2ff", "Bebas Neue", hiza="sol", aralik=100),
                         yazi("Tek cümlelik özet buraya gelir", 130, 640, 1100, 50, "#a3a9f2", "Poppins", hiza="sol")],
                  [*ust(1, "Neden şimdi?"), yazi("Sorunu ve fırsatı üç dört satırla anlat. Dinleyen kişi, bu slayttan tek bir düşünceyle ayrılmalı.", 130, 460, 760, 44, "#a3a9f2", "Poppins", hiza="sol", aralik=150), _foto("Yuvarlak kare", 1040, 300, 740, 620, 2)],
                  [*ust(2, "Rakamlarla"), yazi("Dört çeyrekte büyüme. Sütunların boyunu kendi sayılarına göre ayarla.", 130, 460, 720, 44, "#a3a9f2", "Poppins", hiza="sol", aralik=150), *(sutun(i, o, f"{i + 1}. çeyrek") for i, o in enumerate((35, 48, 70, 92)))],
                  [*ust(3, "Yol planı"), *(adim(i, ad) for i, ad in enumerate(("Hazırlık", "Deneme", "Açılış", "Büyüme")))])


def _sertifika():
    w, h = 3508, 2480
    cerceve = _kose(130, 130, 3248, 2220, 0, "#fffdf7", "Kâğıt")
    cerceve.vektor["cizgi"], cerceve.vektor["kalinlik"] = "#b08d57", 14
    cerceve.oturt()
    return _belge(w, h, [zemin(w, h, "#14213d"), cerceve, _s("Köşe süsü", 220, 220, 300, "#b08d57"), _s("Köşe süsü", 2988, 220, 300, "#b08d57", aci=90), _s("Köşe süsü", 2988, 1960, 300, "#b08d57", aci=180), _s("Köşe süsü", 220, 1960, 300, "#b08d57", aci=270),
                         yazi("BAŞARI BELGESİ", 500, 360, 2508, 210, "#14213d", "Playfair Display", True, harf=6), yazi("Bu belge", 700, 740, 2108, 74, "#6d5a3a", "Lora", italik=True),
                         yazi("Ad Soyad", 500, 870, 2508, 290, "#b08d57", "Pacifico", aralik=100), _s("Düz çizgi", 1054, 1340, 1400, "#b08d57", 6),
                         yazi("gösterdiği emek ve başarı için verilmiştir.", 700, 1400, 2108, 78, "#6d5a3a", "Lora", italik=True), _s("Defne", 1564, 1680, 380, "#b08d57"), _s("Yıldız", 1674, 1770, 160, "#b08d57"),
                         [_s("Düz çizgi", 560, 2010, 700, "#14213d", 5), yazi("Tarih", 560, 2030, 700, 56, "#14213d", "Lora")], [_s("Düz çizgi", 2248, 2010, 700, "#14213d", 5), yazi("İmza", 2248, 2030, 700, 56, "#14213d", "Lora")]], dpi=300)


def _bebek():
    w, h = 1500, 2102
    return _belge(w, h, [zemin(w, h, "#e8f4fa"), desen("Puantiye", w, h, "#5aa0c8"), _kose(130, 130, 1240, 1842, 90, "#ffffff"), oge("Çıkartmalar", "Gökkuşağı", 750, 520, 720, "#ffffff"), yazi("Hoş geldin bebek", 200, 860, 1100, 148, "#d6708a", "Pacifico", aralik=110),
                         yazi("Minik misafirimizi kutluyoruz, seni de aramızda görmek isteriz.", 280, 1240, 940, 50, "#4a5d6b", "Poppins", aralik=145), yazi("12 OCAK CUMARTESİ, 14.00", 200, 1560, 1100, 58, "#3a7ca5", kalin=True),
                         yazi("Adres bilgisini buraya yaz", 200, 1670, 1100, 48, "#4a5d6b", "Poppins")], dpi=300)


def _tesekkur():
    w, h = 1500, 2102
    return _belge(w, h, [zemin(w, h, "#f8efe2"), _s("Leke 1", -360, -380, 1150, "#dfae79", saydam=0.7), _s("Leke 2", 800, 1420, 1150, "#c0693c", saydam=0.7), _s("Yapraklar", 1010, 90, 420, "#7a4a2f"), _s("Yapraklar", 60, 1600, 420, "#7a4a2f", aci=180),
                         yazi("teşekkür\nederim", 150, 700, 1200, 260, "#7a4a2f", "Caveat", True, aralik=85), yazi("Yanımda olduğun için.", 250, 1330, 1000, 64, "#33251c", "Lora", italik=True)], dpi=300)


def _el_ilani():
    w, h = 1748, 2480
    def satir(i, ad, metin):
        return [_s("Tik", 150, 1340 + i * 190, 80, "#ffd166"), yazi(ad, 280, 1325 + i * 190, 1300, 64, "#ffffff", kalin=True, hiza="sol"), yazi(metin, 280, 1408 + i * 190, 1300, 44, "#cfe3e0", "Poppins", hiza="sol")]
    return _belge(w, h, [zemin(w, h, "#1f5651"), _foto("Kemer", 850, 130, 780, 1020, 3), _s("Vurgu çizgileri", 640, 150, 200, "#ffd166", aci=-40), yazi("ATÖLYE", 130, 330, 700, 210, "#ffd166", "Bebas Neue", hiza="sol", aralik=100),
                         yazi("Kendi ellerinle yap", 130, 590, 660, 110, "#ffffff", "Playfair Display", True, "sol", aralik=112), satir(0, "Malzeme bizden", "yalnız kendini getir"), satir(1, "Küçük gruplar", "en çok sekiz kişi"), satir(2, "Yeni başlayana uygun", "ön bilgi gerekmez"),
                         _dugme("12 Ocak, 14.00", 150, 2010, 760, 150, "#ffd166", "#1f5651", 64), yazi("Adres, telefon", 150, 2240, 1440, 52, "#cfe3e0", "Poppins", hiza="sol")], dpi=300)


def _festival():
    w, h = 3508, 4961
    return _belge(w, h, [zemin(w, h, "#ffd166"), _s("Işınlar", -900, -500, 5300, "#f7b267", saydam=0.8), _s("Daire", 654, 1020, 2200, "#f25c54"), _s("Güneş doğuşu", 954, 1450, 1600, "#fff3e2"), yazi("YAZ ŞENLİĞİ", 150, 270, 3208, 720, "#a63d57", "Bebas Neue", aralik=90),
                         [_s("Şerit", 300, 3080, 2908, "#2d1e2f", 440), yazi("müzik, yemek, oyun", 700, 3180, 2108, 180, "#fff3e2", "Pacifico", aralik=100)], yazi("20 - 22 Haziran", 300, 3720, 2908, 260, "#2d1e2f", kalin=True),
                         yazi("Şehir parkı, giriş ücretsiz", 300, 4110, 2908, 140, "#2d1e2f", "Poppins"), _s("Dalgalı çizgi", 954, 4480, 1600, "#a63d57")], dpi=300)


def _haftalik():
    w, h = 3508, 2480
    def gun(i, ad):
        x, y = 150 + i % 4 * 812, 520 + i // 4 * 930
        r = ("#f25c54", "#f7a23b", "#7a9e5b", "#2a9db0", "#5961c9", "#9a83cf", "#f06fa4", "#6b7280")[i]
        return [_kose(x, y, 772, 880, 36, "#ffffff"), _kose(x, y, 772, 130, 36, r), yazi(ad, x + 30, y + 28, 712, 60, "#ffffff", kalin=True), *(_s("Düz çizgi", x + 50, y + 260 + j * 110, 672, "#d9dde3", 4) for j in range(6))]
    return _belge(w, h, [zemin(w, h, "#f4f5f8"), yazi("Haftalık plan", 150, 130, 1900, 200, "#14213d", "Pacifico", hiza="sol", aralik=100), yazi("Hafta: ............", 2300, 220, 1060, 70, "#6b7280", "Poppins", hiza="sag"),
                         *(gun(i, ad) for i, ad in enumerate(("Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar", "Notlar")))], dpi=300)


def _kartvizit_koyu():
    w, h = 1004, 650
    return _belge(w, h, [zemin(w, h, "#111111"), _s("Halkalar", 560, -160, 700, "#b08d57", saydam=0.5), yazi("AS", 80, 90, 260, 170, "#b08d57", "Playfair Display", True, "sol", aralik=100), yazi("Ad Soyad", 80, 370, 800, 66, "#ffffff", "Playfair Display", hiza="sol"),
                         yazi("mimar  ·  telefon  ·  e-posta", 80, 480, 840, 30, "#cfcfcf", "Poppins", hiza="sol")],
                  [zemin(w, h, "#b08d57"), yazi("AS", 302, 170, 400, 250, "#111111", "Playfair Display", True, aralik=100)], dpi=300)


def _etiket():
    w, h = 591, 591
    return _belge(w, h, [zemin(w, h, "#ffffff"), _s("Daire", 20, 20, 551, "#33402b"), _s("Defne", 65, 90, 461, "#cfd99b"), yazi("markan", 170, 190, 251, 58, "#fffdf7", "Pacifico", aralik=100), yazi("EL YAPIMI\nSABUN", 190, 300, 211, 24, "#cfd99b", kalin=True, harf=8)], dpi=300)


def _podcast():
    w, h = 1600, 1600
    return _belge(w, h, [zemin(w, h, "#5b4a94", "#2a1f4a", 60), _s("Leke 2", 520, -120, 1300, "#9a83cf", saydam=0.7), _foto("Daire", 830, 170, 640, 640, 2), yazi("SOHBET SAATİ", 110, 860, 1380, 300, "#ffffff", "Bebas Neue", hiza="sol", aralik=92),
                         yazi("her salı yeni bölüm", 110, 1420, 1100, 66, "#ffd166", "Poppins", hiza="sol"), _s("Dalgalı çizgi", 110, 180, 520, "#ffd166")])


def _roman():
    w, h = 1600, 2560
    return _belge(w, h, [zemin(w, h, "#14131a"), _foto("Kare", -4, -4, 1608, 1500, 2), _s("Kare", -4, 1380, 1608, "#14131a", 1184), _s("Dağlar", -120, 780, 1840, "#14131a"), yazi("KAYIP\nGECE", 110, 1400, 1380, 350, "#f1f2ff", "Bebas Neue", aralik=84),
                         yazi("bir gerilim romanı", 110, 2150, 1380, 66, "#d67ba8", "Lora", italik=True), yazi("YAZAR ADI", 110, 2340, 1380, 76, "#f1f2ff", harf=30)])


# (ad, tür, üretici). Tür, tasarim.BOYUTLAR'daki türlerden ya da "Takvim ve plan"dır.
SABLONLAR = [("İndirim", "Gönderi", _indirim), ("Alıntı", "Gönderi", _alinti), ("Yeni ürün", "Gönderi", _urun), ("Yolculuk", "Hikâye", _yolculuk),
             ("Duyuru", "Gönderi", _duyuru), ("Bana sor", "Hikâye", _soru), ("İpuçları, 3 sayfa", "Gönderi", _ipucu), ("Kafe", "Gönderi", _kafe),
             ("Yeni video", "Hikâye", _yeni_video), ("Oyun videosu", "Video kapağı", _video_oyun), ("Günlük video", "Video kapağı", _video_vlog),
             ("Sunum, 3 sayfa", "Sunum", _sunum), ("Doğum günü", "Baskı", _dogum_gunu), ("Düğün davetiyesi", "Baskı", _dugun), ("Konser afişi", "Baskı", _konser),
             ("Kartvizit, 2 yüz", "Baskı", _kartvizit), ("Albüm kapağı", "Kapak", _album), ("Kitap kapağı", "Kapak", _kitap),
             ("Önce ve sonra", "Gönderi", _once_sonra), ("Müşteri yorumu", "Gönderi", _yorum), ("Yemek tarifi", "Gönderi", _tarif), ("Satılık ev", "Gönderi", _emlak),
             ("İş ilanı", "Gönderi", _is_ilani), ("Sonuç paylaşımı", "Gönderi", _basari), ("Kısa söz", "Gönderi", _yatay_soz), ("Kahve menüsü", "Hikâye", _menu_hikaye),
             ("Geri sayım", "Hikâye", _geri_sayim), ("Anı fotoğrafları", "Hikâye", _gunluk_hikaye), ("Öğretici video", "Video kapağı", _video_ogretici),
             ("Kanal kapağı", "Kapak", _kanal), ("Profil kapağı", "Kapak", _profil_kapak), ("İnce kapak", "Kapak", _ince_kapak), ("Podcast kapağı", "Kapak", _podcast), ("Roman kapağı", "Kapak", _roman),
             ("Koyu sunum, 4 sayfa", "Sunum", _sunum_koyu), ("Gün batımı", "Duvar kâğıdı", _masaustu), ("Masaüstü panosu", "Duvar kâğıdı", _masaustu_pano),
             ("Yavaşla", "Duvar kâğıdı", _telefon_duvar), ("Renkli yaylar", "Duvar kâğıdı", _telefon_cizgili), ("Aylık takvim, 12 sayfa", "Takvim ve plan", _takvim_aylik),
             ("Yıllık takvim", "Takvim ve plan", _takvim_yillik), ("Haftalık plan", "Takvim ve plan", _haftalik), ("Özgeçmiş", "Baskı", _ozgecmis), ("Sade özgeçmiş", "Baskı", _ozgecmis_sade),
             ("Menü", "Baskı", _menu), ("Başarı belgesi", "Baskı", _sertifika), ("Bebek kutlaması", "Baskı", _bebek), ("Teşekkür kartı", "Baskı", _tesekkur), ("El ilanı", "Baskı", _el_ilani),
             ("Şenlik afişi", "Baskı", _festival), ("Koyu kartvizit, 2 yüz", "Baskı", _kartvizit_koyu), ("Ürün etiketi", "Baskı", _etiket)]
