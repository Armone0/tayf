# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Tepegöz'ün resim dizileri (numaralı resimler, her biri bir kare) ve zaman çizgisinin başka programlara aktarılan hâli: EDL ve XML.

Dizinin medya kaydında "sira" kaç resim olduğudur; yolu ilk resminkidir."""
import re
import shutil
from pathlib import Path
from urllib.parse import quote
from xml.sax.saxutils import escape

import cv2
import numpy as np

import video

EN_AZ = 2


# ---------- resim dizisi ----------

def _parcala(yol):
    """(klasör, önek, numara, hane, uzantı); adı numarayla bitmiyorsa None."""
    yol = Path(yol)
    m = re.fullmatch(r"(.*?)(\d+)", yol.stem)
    return m and (yol.parent, m[1], int(m[2]), len(m[2]), yol.suffix)


def resmi(yol, i):
    """Dizinin i. resminin yolu."""
    k, ad, no, hane, uz = _parcala(yol)
    return k / f"{ad}{no + i:0{hane}d}{uz}"


def bilgi(yol, fps):
    """Seçilen resimden başlayıp numarası kesintisiz süren resimlerin medya kaydı. Dizi değilse OSError."""
    if not _parcala(yol):
        raise OSError("Resmin adı numarayla bitmiyor. Dizinin resimleri kare_001, kare_002 gibi adlandırılmış olmalı.")
    n = 1
    while resmi(yol, n).is_file():
        n += 1
    if n < EN_AZ:
        raise OSError("Bu numaradan sonra gelen başka resim bulunamadı.")
    b = video.bilgi(yol)
    return {"en": b["en"], "boy": b["boy"], "fps": float(fps), "sure": n / fps, "ses": False, "donus": 0, "sira": n}


def yollari(yol, b):
    return [resmi(yol, i) for i in range(b["sira"])] if b.get("sira") else [Path(yol)]


class Kareler:
    """Dizinin okuyucusu; video.Okuyucu'nun beklediği yöntemlerle. Eksik resmin yerinde bir önceki durur."""

    def __init__(self, yol, b, en, boy):
        if not Path(yol).is_file():
            raise OSError("Dosya bulunamadı.")
        self.yol, self.b, self.boyut, self.i, self.son = yol, b, (en, boy), 0, None

    def ileri(self):
        if self.i >= self.b["sira"]:
            return None
        try:
            self.son = cv2.resize(video._resim_oku(resmi(self.yol, self.i)), self.boyut, interpolation=cv2.INTER_AREA)
        except OSError:
            if self.son is None:
                self.son = np.zeros((*self.boyut[::-1], 4), np.uint8)
        self.i += 1
        return (self.i - 1) / self.b["fps"], self.son

    def sar(self, t):
        self.i = max(0, min(self.b["sira"] - 1, int(t * self.b["fps"] + 1e-6)))

    def kapat(self):
        pass


def yaz(yol, c, p, a, b, ilerle):
    """a-b karelerini yol'un adındaki yeni klasöre PNG olarak yazar; vazgeçilirse False ve klasör kalmaz."""
    hedef = Path(yol).with_suffix("")
    gecici = hedef.with_name(f".{hedef.name}.yaziliyor")
    if hedef.exists():
        raise OSError(f"{hedef.name} adında bir klasör var. Başka bir ad seç.")
    shutil.rmtree(gecici, ignore_errors=True)
    gecici.mkdir()
    try:
        for i in range(a, b):
            if not ilerle(i - a, b - a):
                return False
            im = c.kare(p, i)
            video._bozuk_mu(c)
            (gecici / f"{hedef.name}_{i - a + 1:05d}.png").write_bytes(cv2.imencode(".png", im[..., :3], [cv2.IMWRITE_PNG_COMPRESSION, 3])[1].tobytes())
        gecici.replace(hedef)
        return True
    finally:
        shutil.rmtree(gecici, ignore_errors=True)


# ---------- başka programlara ----------

def _saat(kare, fps):
    f = round(fps)
    s = kare // f
    return f"{s // 3600:02d}:{s // 60 % 60:02d}:{s % 60:02d}:{kare % f:02d}"


def edl(p, ad):
    """Ana sıradaki klipler, CMX 3600 biçiminde: kesmeler, erimeler ve hızlar."""
    fps, L = p["fps"], [f"TITLE: {ad}", "FCM: NON-DROP FRAME", ""]
    kaynak = lambda k, a: round(video.an(p, k, a) * fps)
    once = None
    for i, (k, n) in enumerate(video.baslangiclar(p), 1):
        b = p["medya"][k["yol"]]
        ses = "B" if b["ses"] and k["hiz"] else "V"
        a0, a1 = sorted((kaynak(k, 0), kaynak(k, k["kare"])))
        a1 = max(a1, a0 + 1)
        bindirme = video.ortusme(p, once[0], k) if once else 0
        if bindirme:
            z = kaynak(once[0], once[0]["kare"] - bindirme)
            L += [f"{i:03d}  AX       {ses}     C        {_saat(z, fps)} {_saat(z, fps)} {_saat(n, fps)} {_saat(n, fps)}",
                  f"{i:03d}  AX       {ses}     D    {bindirme:03d} {_saat(a0, fps)} {_saat(a1, fps)} {_saat(n, fps)} {_saat(n + k['kare'], fps)}",
                  f"* FROM CLIP NAME: {video.adi(p['medya'], once[0]['yol'])}", f"* TO CLIP NAME: {video.adi(p['medya'], k['yol'])}"]
        else:
            L += [f"{i:03d}  AX       {ses}     C        {_saat(a0, fps)} {_saat(a1, fps)} {_saat(n, fps)} {_saat(n + k['kare'], fps)}", f"* FROM CLIP NAME: {video.adi(p['medya'], k['yol'])}"]
        if k["hiz"] != 1 or k["ters"]:
            L.append(f"M2   AX             {(-1 if k['ters'] else 1) * k['hiz'] * fps:05.1f}                {_saat(a0, fps)}")
        L.append("")
        once = k, n
    return "\r\n".join(L)


def _hizi(fps):
    t = round(fps)
    return f"<rate><timebase>{t}</timebase><ntsc>{'TRUE' if abs(fps - t * 1000 / 1001) < 0.005 else 'FALSE'}</ntsc></rate>"


class _Xml:
    """Final Cut Pro 7'nin XML biçimi (xmeml 5); kurgu programlarının çoğu açar."""

    def __init__(self):
        self.dosyalar, self.no = {}, 0

    def yeni(self, tur):
        self.no += 1
        return f"{tur}-{self.no}"

    def dosya(self, yol, b, fps):
        if yol in self.dosyalar:
            return f'<file id="{self.dosyalar[yol]}"/>'
        self.dosyalar[yol] = ad = self.yeni("file")
        yer = str(yol).replace("\\", "/")
        ortam = "" if b.get("muzik") else f"<video><samplecharacteristics>{_hizi(b['fps'])}<width>{b['en']}</width><height>{b['boy']}</height></samplecharacteristics></video>"
        ortam += "<audio><samplecharacteristics><depth>16</depth><samplerate>48000</samplerate></samplecharacteristics><channelcount>2</channelcount></audio>" if b["ses"] else ""
        kendi = fps if b.get("resim") or b.get("muzik") else b["fps"]
        return f'<file id="{ad}"><name>{escape(video.adi({}, yol))}</name><pathurl>file://localhost/{quote(yer.lstrip("/"))}</pathurl>{_hizi(kendi)}<duration>{round(b["sure"] * kendi)}</duration><media>{ortam}</media></file>'

    def klip(self, p, k, bas, son, tur, kanal=0):
        """bas, son: zaman çizgisindeki yeri; geçişin olduğu yanı -1."""
        fps, b, hiz = p["fps"], p["medya"][k["yol"]], k.get("hiz", 1) or 1
        ilk = round(video.an(p, k, k["kare"] if k.get("ters") else 0) / hiz * fps) if not b.get("resim") else 0
        s = f'<clipitem id="{self.yeni("clipitem")}"><name>{escape(video.adi(p["medya"], k["yol"]))}</name><enabled>{"FALSE" if k.get("gizli") else "TRUE"}</enabled><duration>{max(round(b["sure"] / hiz * fps), ilk + k["kare"])}</duration>{_hizi(fps)}<start>{bas}</start><end>{son}</end><in>{ilk}</in><out>{ilk + k["kare"]}</out>'
        s += self.sira({**video.bos(), **b["dizi"], "medya": p["medya"]}, b["ad"]) if b.get("dizi") else self.dosya(k["yol"], b, fps)
        if kanal:
            s += f"<sourcetrack><mediatype>audio</mediatype><trackindex>{kanal}</trackindex></sourcetrack>"
            guc = k["ses"] * p["karisim"][video.ses_kanali(p, k)]
            if guc != 1:
                s += f"<filter><effect><name>Audio Levels</name><effectid>audiolevels</effectid><effectcategory>audiolevels</effectcategory><effecttype>audiolevels</effecttype><mediatype>audio</mediatype><parameter><parameterid>level</parameterid><name>Level</name><valuemin>0</valuemin><valuemax>3.98109</valuemax><value>{guc:.4f}</value></parameter></effect></filter>"
        if hiz != 1 or k.get("ters"):
            s += f"<filter><effect><name>Time Remap</name><effectid>timeremap</effectid><effectcategory>motion</effectcategory><effecttype>motion</effecttype><mediatype>{tur}</mediatype><parameter><parameterid>variablespeed</parameterid><name>variablespeed</name><valuemin>0</valuemin><valuemax>1</valuemax><value>0</value></parameter><parameter><parameterid>speed</parameterid><name>speed</name><valuemin>-100000</valuemin><valuemax>100000</valuemax><value>{hiz * 100:.2f}</value></parameter><parameter><parameterid>reverse</parameterid><name>reverse</name><value>{'TRUE' if k.get('ters') else 'FALSE'}</value></parameter></effect></filter>"
        return s + "</clipitem>"

    @staticmethod
    def izler(L):
        """Üst üste binmeyen öğeler aynı ize girer: [[(öğe, başı, sonu)]]"""
        izler = []
        for x in L:
            iz = next((z for z in izler if all(x[2] <= y[1] or y[2] <= x[1] for y in z)), None)
            if iz is None:
                izler.append(iz := [])
            iz.append(x)
        return [sorted(z, key=lambda x: x[1]) for z in izler]

    def sira(self, p, ad):
        fps, L = p["fps"], video.baslangiclar(p)
        b = [video.ortusme(p, x[0], y[0]) for x, y in zip(L, L[1:])]
        ana, sesler = "", ["", ""]
        for i, (k, n) in enumerate(L):
            once, sonra = b[i - 1] if i else 0, b[i] if i < len(b) else 0
            yer = -1 if once else n, -1 if sonra else n + k["kare"]
            gecis = lambda tur, e: f"<transitionitem><start>{n}</start><end>{n + once}</end><alignment>center</alignment>{_hizi(fps)}<effect>{e}<effecttype>transition</effecttype><mediatype>{tur}</mediatype></effect></transitionitem>" if once else ""
            ana += gecis("video", "<name>Cross Dissolve</name><effectid>Cross Dissolve</effectid><effectcategory>Dissolve</effectcategory>") + self.klip(p, k, *yer, "video")
            if p["medya"][k["yol"]]["ses"] and k["hiz"]:
                for j in (0, 1):
                    sesler[j] += gecis("audio", "<name>Cross Fade (+3dB)</name><effectid>KGAudioTransCrossFade3dB</effectid>") + self.klip(p, k, *yer, "audio", j + 1)
        ust = [f"<track>{''.join(self.klip(p, k, a, z, 'video') for k, a, z in iz)}</track>" for iz in self.izler([(u, u["yer"], u["yer"] + u["kare"]) for u in p["ustler"] if u["yol"] != video.AYAR])]
        L = [(s, s["yer"], s["yer"] + s["kare"]) for s in p["ustler"] + p["sesler"] if s["yol"] != video.AYAR and p["medya"][s["yol"]]["ses"]]
        for iz in self.izler(L):
            sesler += ["".join(self.klip(p, k, a, z, "audio", j) for k, a, z in iz) for j in (1, 2)]
        return (f'<sequence id="{self.yeni("sequence")}"><name>{escape(ad)}</name><duration>{video.toplam(p)}</duration>{_hizi(fps)}<timecode>{_hizi(fps)}<string>00:00:00:00</string><frame>0</frame><displayformat>NDF</displayformat></timecode>'
                f'<media><video><format><samplecharacteristics>{_hizi(fps)}<width>{p["en"]}</width><height>{p["boy"]}</height><pixelaspectratio>square</pixelaspectratio></samplecharacteristics></format><track>{ana}</track>{"".join(ust)}</video>'
                f'<audio><format><samplecharacteristics><depth>16</depth><samplerate>48000</samplerate></samplecharacteristics></format>{"".join(f"<track>{s}<outputchannelindex>{i % 2 + 1}</outputchannelindex></track>" for i, s in enumerate(sesler) if s)}</audio></media></sequence>')


def xml(p, ad):
    return '<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xmeml>\n<xmeml version="5">' + _Xml().sira(p, ad) + "</xmeml>\n"


def aktar(yol, p, ad):
    """Uzantısına göre EDL ya da XML yazar."""
    metin = edl(p, ad) if Path(yol).suffix.lower() == ".edl" else xml(p, ad)
    Path(yol).write_text(metin, encoding="utf-8", newline="")
