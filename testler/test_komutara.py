# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Ctrl+K ile komut arama, son açılanlar ve seçimin üstündeki araç çubuğu. Çalıştır: python testler/test_komutara.py [görüntü klasörü]"""
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np
from PyQt5.QtCore import QPoint, QPointF, QRect, QRectF, QSize, Qt
from PyQt5.QtGui import QColor, QImage
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QMessageBox, QWidget

import ortam  # noqa: F401  tayf/ yolunu ekler, ilk sırada kalmalı
import katman as K
import komutara
import tema
import uygulama
import yuzen
from test_uygulama import bekle

CIKTI = Path(sys.argv[1]) if len(sys.argv) > 1 else None


def cek(w, ad):
    if CIKTI:
        QTest.qWait(300)
        w.grab().save(str(CIKTI / f"{ad}.png"))


def test_ara():
    k_ = komutara.Komut
    L = [k_("Kaydet", "Dosya"), k_("Farklı kaydet...", "Dosya"), k_("Gölge ve ışık", "Katman › Efekt", acik=False), k_("Işığı aç", "Görünüm"), k_("Yeni", "Dosya")]

    def adlar(m):
        return [k.ad for k in komutara.ara(L, m)]
    assert adlar("KAYDET") == ["Kaydet", "Farklı kaydet..."] and adlar("farkli kay") == ["Farklı kaydet..."]
    assert adlar("isi") == ["Işığı aç", "Gölge ve ışık"], "kapalı komut sonda gelmeli"
    assert adlar("efekt golge") == ["Gölge ve ışık"] and adlar("dosya yeni") == ["Yeni"] and not adlar("yok böyle")


def test_yer():
    """Yüzen çubuk seçimin üstünde, sığmazsa altında, o da olmazsa içinde durur; tuvalden taşmaz."""
    alan, boy = QRect(0, 0, 800, 600), QSize(200, 38)
    assert yuzen.yer_bul(QRectF(300, 200, 100, 100), boy, alan) == QPoint(250, 150)
    assert yuzen.yer_bul(QRectF(0, 10, 50, 100), boy, alan) == QPoint(8, 122)
    q = yuzen.yer_bul(QRectF(-50, -50, 900, 700), boy, alan)
    assert alan.contains(QRect(q, boy)) and yuzen.yer_bul(QRectF(900, 0, 50, 50), boy, alan) is None


def yuzen_dene(w):
    """Akana'da seçince çıkar, işini yapar, kilitli öğede yalnız kilit kalır; kapatınca öbür modülde de görünmez."""
    w._tahta_goster()
    t = w.tahta
    t._ekle([t.s._yeni_oge("kutu", x=0, y=0, w=200, h=120)])
    c = t.yuzen
    bekle(c.isVisible)
    n = len(t.b.ogeler)
    c.d["kopyala"].click()
    assert len(t.b.ogeler) == n + 1 and c.d["kilit"].isHidden() and not c.e["grup"].isVisible() and c.e["baglanti"].isVisible()
    c.e["asagi"].trigger()
    assert t.b.ogeler[0].id in t.s.secim, "üç noktadaki satır işini yapar"
    c.e["kilit"].trigger()
    bekle(lambda: c.d["sil"].isHidden())
    assert not c.d["kilit"].isHidden() and c.d["diger"].isHidden() and all(o.kilitli for o in t.s.secililer())
    c.d["kilit"].click()
    bekle(lambda: not c.d["sil"].isHidden())
    c.d["sil"].click()
    bekle(c.isHidden)
    assert len(t.b.ogeler) == n
    w._cizim_goster()
    u = w.cizim
    u._ekle([K.sekil_katmani("Kare", "dikdortgen", QPointF(300, 300), QPointF(700, 700), 6, True, QColor("#e8a33d"))])
    bekle(u.yuzen.isVisible)
    e = next(k for k in komutara.menudekiler(u.menuBar()) if "araç çubuğu" in k.ad)
    e.islev()
    assert u.yuzen.isHidden() and u._ini("yuzen") is False and not yuzen.YuzenCubuk.acik
    e.islev()
    bekle(u.yuzen.isVisible)
    u.s.arac = "firca"
    u.s.update()
    bekle(u.yuzen.isHidden)


def main(d):
    test_ara()
    test_yer()
    uygulama.VERI = d / "veri"
    uyg = uygulama.uygulama()  # noqa: F841  silinmesin
    foto = d / "Fotoğraf & ışık.png"
    cv2.imencode(".png", np.full((300, 400, 3), 120, np.uint8))[1].tofile(str(foto))
    w = uygulama.Pencere()
    w.menu_goster()
    m = w.menu
    assert not m.son_d.isEnabled() and not w.son_acilanlar()
    haber = []
    QMessageBox.information = staticmethod(lambda *a: haber.append(a[2]))

    def ara(metin, bas=True):
        """Kutuyu açar, yazar, Enter'a basar; bulunanların adını döndürür."""
        w.komut_ara()
        k = w.ekrandaki().findChildren(komutara.KomutAra)[-1]
        k.kutu.setText(metin)
        L = [k.liste.item(i).data(Qt.UserRole).ad for i in range(k.liste.count())]
        if bas:
            QTest.keyClick(k.kutu, Qt.Key_Return)
            QTest.qWait(50)
        else:
            cek(k, "komutara_" + (metin or "bos"))
            k.close()
        return L

    # kutunun zemini dolu, yuvarlak köşesinin dışı saydam: arkadaki menü yazıların içinden görünmemeli
    w.komut_ara()
    k = m.findChildren(komutara.KomutAra)[-1]
    r = QImage(k.size(), QImage.Format_ARGB32_Premultiplied)
    r.fill(Qt.transparent)
    k.render(r, flags=QWidget.DrawChildren)
    assert r.pixelColor(6, k.height() // 2) == QColor(tema.CUBUK) and r.pixelColor(0, 0).alpha() == 0, "arama kutusunun zemini boş"
    k.close()

    # ana menüden modüle, oradan komuta, oradan başka modüle
    assert ara("mergen")[0] == "Mergen modülüne geç" and w.ekrandaki() is w.piksel
    yol = d / "çizim.tpx"
    w.piksel._hedef_sor = lambda *a, **b: yol
    w.piksel.kaydet()
    assert w.son_acilanlar() == [(str(yol), 6)], "kaydedilen dosya son açılanlara girmeli"
    L = ara("karo seti", False)
    assert L[0] == "Karo seti..." and "Mergen modülüne geç" not in ara("modülüne", False)
    ara("ana menüye")
    assert w.ekrandaki() is m and m.son_d.isEnabled()
    w._son_isler_doldur(m.son_m)
    assert [e.text() for e in m.son_m.actions()] == ["çizim.tpx"]
    cek(m, "komutara_menu")

    # dosya adıyla bulup açma; fotoğraf Ayzıt'ta açılır, & işareti menüde kaybolmaz
    w.dosya_ac(foto)
    bekle(lambda: w.foto)
    assert w.son_acilanlar()[0] == (str(foto), 0)
    ara("cizim.tpx")
    assert w.ekrandaki() is w.piksel and w.piksel.proje == str(yol) and w.son_acilanlar()[0][0] == str(yol)
    w._son_isler_doldur(m.son_m)
    assert m.son_m.actions()[1].text() == "Fotoğraf && ışık.png"
    s = next(x for a in w.piksel.menuBar().actions() if a.text() == "&Dosya" for x in a.menu().actions() if x.text() == "Son açılanlar").menu()
    s.parent().aboutToShow.emit()
    assert [e.text() for e in s.actions()] == ["çizim.tpx"], "modülün menüsünde yalnız kendi dosyaları durur"

    # silinen dosya listeden çıkar, kapalı komut çalışmaz
    foto.unlink()
    ara("fotoğraf & ışık")
    assert "Listeden çıkarıldı" in haber[-1] and [y for y, _ in w.son_acilanlar()] == [str(yol)]
    w._tahta_goster()
    kapali = next(k for k in komutara.menudekiler(w.tahta.menuBar()) if not k.acik)
    ara(kapali.ad)
    w.kisayol_ver(next(iter(w.komutlar)), "Ctrl+K")
    assert not any(e.shortcut().toString() == "Ctrl+K" for e in w.komutlar.values()), "Ctrl+K başka komuta verilemez"

    yuzen_dene(w)
    ara("", False)
    ara("dos", False)
    w.son_klasorleri_temizle()
    assert not w.son_acilanlar()
    print("tamam: komut arama")
    sys.stdout.flush()
    __import__("os")._exit(0)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        main(Path(d))
