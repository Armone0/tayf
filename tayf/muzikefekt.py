# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Korkut'un efekt yanı: sürüklenen ekolayzer ve bozma eğrileri, kayıtlı odanın dosyası, efekt zincirleri."""
import io
import json
import math
import zipfile
from pathlib import Path

import numpy as np
from PyQt5.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QPainter, QPainterPath, QPen, QPolygonF
from PyQt5.QtWidgets import QFileDialog, QWidget

import beste
import calgi
import dosya
import modul
import motor
import ses
import sesefekt
import tema
from muzikparca import Sor, _saydam, _yaz

ZINCIR_UZANTI = ".tmze"


class EkolayzerEgrisi(QWidget):
    """Ekolayzerin sıklığa göre yaptığı değişiklik ve çalan sesin tayfı. Noktalar sürüklenir, tekerlek darlığı değiştirir."""
    degisti, secildi = pyqtSignal(str, object), pyqtSignal(int)
    NOKTALAR = (("altf", "alt", "A"), *((f"b{i}f", f"b{i}", str(i)) for i in range(1, sesefekt.Ekolayzer.BANT + 1)), ("ustf", "ust", "Ü"))
    SINIR = {ad: g for ad, _, *g in sesefekt.Ekolayzer.AYARLAR}

    def __init__(self):
        super().__init__()
        self.setFixedHeight(164)
        self.setMouseTracking(True)
        self.setAccessibleName("Ekolayzer eğrisi")
        self.setToolTip("Noktaları sürükle. Tekerlek: bandın darlığı. Çift tık: noktayı sıfırla.\nA alt raf, Ü üst raf.")
        self.ef, self.tayf, self.sec, self.tut = sesefekt.Ekolayzer(), None, 1, None

    def yaz(self, ayar):
        self.ef.a = ayar
        self.update()

    def tayf_yaz(self, t):
        """Çalan sesin tayfı (motor.TAYF_F sıklıklarında dB) ya da None. Yavaşça iner."""
        if t is None and self.tayf is None:
            return
        yeni = np.full(len(motor.TAYF_F), -120.0) if t is None else np.asarray(t)
        if self.tayf is not None:
            yeni = np.maximum(yeni, self.tayf - 2.5)
        self.tayf = None if yeni.max() < -95 else yeni
        self.update()

    def _x(self, f):
        return math.log(f / 20) / math.log(1000) * self.width()

    def _y(self, d):
        return self.height() / 2 - d / 20 * self.height() / 2

    def yeri(self, i):
        f, g, _ = self.NOKTALAR[i]
        return QPointF(self._x(self.ef.a[f]), self._y(self.ef.a[g]))

    def _bul(self, p):
        l = [((self.yeri(i) - p).manhattanLength(), i != self.sec, i) for i in range(len(self.NOKTALAR))]
        u, _, i = min(l)
        return i if u < 16 else None

    def _ver(self, ad, x):
        az, cok, _ = self.SINIR[ad]
        x = int(min(max(round(x), az), cok))
        if x != self.ef.a[ad]:
            self.degisti.emit(ad, x)

    def nokta_sec(self, i):
        if i != self.sec:
            self.sec = i
            self.secildi.emit(i)
            self.update()

    def mousePressEvent(self, e):
        self.tut = self._bul(e.localPos()) if e.button() == Qt.LeftButton else None
        if self.tut is not None:
            self.nokta_sec(self.tut)

    def mouseMoveEvent(self, e):
        if self.tut is None:
            self.setCursor(Qt.ArrowCursor if self._bul(e.localPos()) is None else Qt.SizeAllCursor)
            return
        f, g, _ = self.NOKTALAR[self.tut]
        self._ver(f, 20 * 1000 ** (min(max(e.localPos().x() / self.width(), 0), 1)))
        self._ver(g, (self.height() / 2 - e.localPos().y()) / self.height() * 40)

    def mouseReleaseEvent(self, _):
        self.tut = None

    def mouseDoubleClickEvent(self, e):
        i = self._bul(e.localPos())
        if i is not None:
            self._ver(self.NOKTALAR[i][1], 0)

    def wheelEvent(self, e):
        i = self._bul(e.posF())
        q = i is not None and self.NOKTALAR[i][1] + "q"
        if q in self.SINIR:
            self.nokta_sec(i)
            self._ver(q, self.ef.a[q] * (1.15 if e.angleDelta().y() > 0 else 1 / 1.15) + (0.5 if e.angleDelta().y() > 0 else -0.5))
            e.accept()
        else:
            e.ignore()

    def paintEvent(self, _):
        c = QPainter(self)
        W, H = self.width(), self.height()
        c.fillRect(self.rect(), QColor(tema.GIRDI))
        c.setRenderHint(QPainter.Antialiasing)
        if self.tayf is not None:
            y = H - np.clip((self.tayf + 84) / 84, 0, 1) * H
            c.setPen(Qt.NoPen)
            c.setBrush(_saydam(tema.YAZI2, 60))
            c.drawPolygon(QPolygonF([QPointF(0, H), *(QPointF(i / (len(y) - 1) * W, v) for i, v in enumerate(y.tolist())), QPointF(W, H)]))
        c.setRenderHint(QPainter.Antialiasing, False)
        for f, ad in ((100, "100"), (1000, "1k"), (10000, "10k")):
            c.fillRect(QRectF(self._x(f), 0, 1, H), QColor(tema.CIZGI))
            _yaz(c, QRectF(self._x(f) + 3, H - 14, 40, 12), ad, 9, tema.YAZI3)
        for d in (-12, 0, 12):
            c.fillRect(QRectF(0, self._y(d), W, 1), QColor(tema.KENAR if d == 0 else tema.CIZGI))
        f = 20 * 1000 ** np.linspace(0, 1, 200)
        y = np.ones(200, complex)
        for s in self.ef.ayarli():
            y = y * s.yanit(f)
        d = np.clip(20 * np.log10(np.abs(y) + 1e-6), -24, 24)
        yol = QPainterPath(QPointF(0, self._y(d[0])))
        for i in range(1, 200):
            yol.lineTo(i / 199 * W, self._y(d[i]))
        c.setRenderHint(QPainter.Antialiasing)
        c.setPen(QPen(QColor(tema.VURGU), 2))
        c.drawPath(yol)
        yol.lineTo(W, H / 2)
        yol.lineTo(0, H / 2)
        c.fillPath(yol, _saydam(tema.VURGU, 40))
        for i in sorted(range(len(self.NOKTALAR)), key=lambda i: i == self.sec):  # seçili en üstte
            p, sec = self.yeri(i), i == self.sec
            c.setPen(QPen(QColor(tema.VURGU), 1.5))
            c.setBrush(QColor(tema.VURGU if sec else tema.PANEL))
            c.drawEllipse(p, 8, 8)
            _yaz(c, QRectF(p.x() - 8, p.y() - 8, 16, 16), self.NOKTALAR[i][2], 10, "#1a1a1a" if sec else tema.YAZI, Qt.AlignCenter, sec)


class BozmaEgrisi(QWidget):
    """Çizilen bozmanın eğrisi: yatay girişin, dikey çıkışın düzeyi. Üstünde sürükleyince geçilen noktalar oraya gelir."""
    degisti = pyqtSignal(str, object)

    def __init__(self):
        super().__init__()
        self.setFixedHeight(180)
        self.setCursor(Qt.CrossCursor)
        self.setAccessibleName("Bozma eğrisi")
        self.setToolTip("Eğriyi fareyle çiz. Yatay: gelen ses, dikey: çıkan ses.")
        self.ef, self.son = sesefekt.CizgiBozma(), None

    def yaz(self, ayar):
        self.ef.a = ayar
        self.update()

    def _alan(self):
        return QRectF(8, 8, self.width() - 16, self.height() - 16)

    def yeri(self, i, v):
        r = self._alan()
        return QPointF(r.x() + i / self.ef.NOKTA * r.width(), r.center().y() - v / 100 * r.height() / 2)

    def _ciz(self, p):
        r = self._alan()
        i = min(max((p.x() - r.x()) / r.width() * self.ef.NOKTA, 0), self.ef.NOKTA)
        v = min(max((r.center().y() - p.y()) / (r.height() / 2) * 100, -100), 100)
        i0, v0 = self.son or (i, v)
        self.son = i, v
        az, cok = sorted((i0, i))
        for k in range(max(1, math.ceil(az - 0.5)), min(self.ef.NOKTA, math.floor(cok + 0.5)) + 1):
            y = v if i == i0 else v0 + (v - v0) * min(max((k - i0) / (i - i0), 0), 1)
            if round(y) != self.ef.a[f"n{k}"]:
                self.degisti.emit(f"n{k}", int(round(y)))

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.son = None
            self._ciz(e.localPos())

    def mouseMoveEvent(self, e):
        if e.buttons() & Qt.LeftButton:
            self._ciz(e.localPos())

    def paintEvent(self, _):
        c, r = QPainter(self), self._alan()
        c.fillRect(self.rect(), QColor(tema.GIRDI))
        for i in range(1, self.ef.NOKTA):
            c.fillRect(QRectF(self.yeri(i, 0).x(), r.y(), 1, r.height()), QColor(tema.CIZGI))
        c.fillRect(QRectF(r.x(), r.center().y(), r.width(), 1), QColor(tema.KENAR))
        c.setRenderHint(QPainter.Antialiasing)
        c.setPen(QPen(QColor(tema.KENAR), 1, Qt.DashLine))
        c.drawLine(self.yeri(0, 0), self.yeri(self.ef.NOKTA, 100))
        l = [self.yeri(0, 0), *(self.yeri(i, self.ef.a[f"n{i}"]) for i in range(1, self.ef.NOKTA + 1))]
        c.setPen(QPen(QColor(tema.VURGU), 2))
        c.drawPolyline(QPolygonF(l))
        c.setBrush(QColor(tema.PANEL))
        for p in l[1:]:
            c.drawEllipse(p, 4, 4)


class Efektli:
    """Muzik penceresinin efekt zincirlerini ve kayıtlı odanın dosyasını yürüten bölümü."""

    # --- kayıtlı oda ---

    def _oda_menusu(self):
        m = self.e_dosya.menu()
        m.clear()
        m.addAction(tema.simge("klasor"), "Dosyadan aç...", self.oda_dosyasi_sor)
        if self.ornekler:
            m.addSeparator()
        for ad in sorted(self.ornekler, key=str.casefold):
            m.addAction(ad, lambda ad=ad: self.oda_sesi(ad))

    def oda_dosyasi_sor(self):
        yol, _ = QFileDialog.getOpenFileName(self, "Oda kaydı aç", "", f"Ses dosyaları ({' '.join('*' + u for u in ses.ACILAN)})")
        ad = yol and self.ses_ac(yol)
        if ad:
            self.oda_sesi(ad)

    def oda_sesi(self, ad):
        """Seçili kayıtlı oda efekti bu kaydın yanıtını kullansın."""
        self.efekt()["ayar"].update(ses=ad, yer="Kendi dosyam")
        self.degisti(notalar=False)
        self._efekt_goster()

    # --- zincirler ---

    def _zincir_klasoru(self, ne="zincirler"):
        return self.VERI / ne if self.VERI else None

    def sakli_zincirler(self, ne="zincirler"):
        k = self._zincir_klasoru(ne)
        return sorted(k.glob("*" + ZINCIR_UZANTI), key=lambda y: y.stem.casefold()) if k and k.is_dir() else []

    def _zincir_menusu(self, m, ne="zincirler"):
        m.clear()
        l = self.sakli_zincirler(ne)
        for y in l:
            m.addAction(y.stem, lambda y=y: self.zincir_ac(y))
        if not l:
            m.addAction("Sakladığın zincir yok").setEnabled(False)

    def zincir_sakla_sor(self):
        m = self.v["mikser"][self.iz_no]
        if not m["efekt"]:
            self.haber("Bu izde saklanacak efekt yok.")
            return
        ad, tamam = Sor.metin(self, "Efekt zincirini sakla", "Adı:", m["ad"])
        if tamam:
            self.zincir_sakla(ad)

    def zincir_sakla(self, ad, l=None, ne="zincirler"):
        """l'deki, yoksa seçili izin efektlerini, kullandıkları kayıtlar ve modüllerindeki kanallarla birlikte her projede kullanılmak üzere saklar."""
        ad, k = dosya_adi(ad), self._zincir_klasoru(ne)
        if not ad or not k:
            return
        l, b = l or self.v["mikser"][self.iz_no]["efekt"], io.BytesIO()
        no = {x for e in l if e["tur"] == "modul" for x in modul.kanallari(e["ayar"]["graf"])}
        kanallar = [x for x in self.v["kanallar"] if x["id"] in no]
        with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("zincir.json", json.dumps([{**e, "id": 0, "yan": 0} for e in l], ensure_ascii=False))
            z.writestr("kanallar.json", json.dumps(kanallar, ensure_ascii=False))
            for s in beste.efekt_sesleri(l).union(*(calgi.sesleri(x["tur"], x["ayar"]) for x in kanallar)):
                if s in self.ornekler:
                    z.writestr(f"ses/{s}.wav", ses.wav_bayt(self.ornekler[s], 24))

        def yaz():
            k.mkdir(parents=True, exist_ok=True)
            dosya.bayt_yaz(dosya.bos_ad(k / (ad + ZINCIR_UZANTI)), b.getvalue())
        if self._dene("Saklanamadı", yaz):
            self.haber(f"\"{ad}\" saklandı. \"Efekt ekle\" menüsünde \"{'Benim zincirlerim' if ne == 'zincirler' else 'Benim modüllerim'}\" altında.")

    def zincir_ac(self, yol):
        d = []

        def oku():
            try:
                with zipfile.ZipFile(yol) as z:
                    l = [e for e in map(beste.efekt_denetle, json.loads(z.read("zincir.json"))) if e]
                    kanallar = json.loads(z.read("kanallar.json")) if "kanallar.json" in z.namelist() else []
                    for x in kanallar:
                        beste.kanal_denetle(x)
                    d.append((l, kanallar, {ad[4:-4]: ses.wav_oku(io.BytesIO(z.read(ad))) for ad in z.namelist() if ad.startswith("ses/")}))
            except (KeyError, TypeError, IndexError, AttributeError, zipfile.BadZipFile) as e:
                raise ValueError("Bu zincir dosyası bozuk.") from e
        if self._dene("Zincir açılamadı", oku):
            l, kanallar, kayitlar = d[0]
            yeni = {k: self.kayit_al(k, x) for k, x in kayitlar.items()}
            for _, e in sesefekt.efektler({"mikser": [{"efekt": l}]}):
                if e["ayar"].get("ses"):
                    e["ayar"]["ses"] = yeni.get(e["ayar"]["ses"], "")
            if len(self.v["mikser"][self.iz_no]["efekt"]) + len(l) <= beste.EN_COK_EFEKT:
                no = self.kanallari_al(kanallar, yeni)
                for e in l:
                    if e["tur"] == "modul":
                        modul.yenile(e["ayar"]["graf"], self.yeni_no)
                        for x in e["ayar"]["graf"]["kutu"]:
                            if x["tur"] == "kanal":
                                x["ayar"]["kanal"] = no.get(x["ayar"]["kanal"], 0)
            self.zincir_ekle([(e["tur"], e["ayar"], e["kar"], e["acik"]) for e in l], Path(yol).stem)

    def zincir_ekle(self, zincir, ad):
        """zincir: (tür, ayarlar[, yuva karışımı, açık]) listesi. İzdeki efektlerin sonuna eklenir."""
        l = self.v["mikser"][self.iz_no]["efekt"]
        if len(l) + len(zincir) > beste.EN_COK_EFEKT:
            self.haber(f"Bir izde en çok {beste.EN_COK_EFEKT} efekt olur.")
            return
        son = [l.pop()] if l and zincir[-1][0] == l[-1]["tur"] == "sinir" else []  # izin sınırlayıcısı sonda kalsın, ikinci eklenmesin
        for tur, ayar, *ek in zincir[:-1] if son else zincir:
            e = beste.efekt(self.v, tur, **ayar)
            e["kar"], e["acik"] = ek or (100, True)
            l.append(e)
            self.efekt_no = e["id"]
        l += son
        self.degisti(notalar=False)
        self._iz_goster()
        if any(x[0] == "modul" for x in zincir):  # kanallarıyla gelmiş olabilir
            self.degisti()
            self._gruplari_goster()
            self.kanal_goster(True)
        self.haber(f"\"{ad}\" izin efektlerine eklendi.")


def dosya_adi(ad):
    return "".join(" " if x in '\\/:*?"<>|' or ord(x) < 32 else x for x in ad).strip(" .")[:60]
