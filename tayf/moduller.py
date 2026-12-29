# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Modüllerin adları ve dalları, veri klasörü, yerel kanalın adı. Masaüstü halkası az bellekle çalışsın diye başka hiçbir şey yüklemez."""
import hashlib
import re
from pathlib import Path

VERI = Path.home() / ".foto_duzenleyici"
# Sırası her yerde aynıdır: 0 fotoğraf, 1 stüdyo, 2 çizim, 3 sayfa, 4 müzik, 5 PDF, 6 piksel, 7 tasarım, 8 beyaz tahta, 9 video, 10 çevirici. (ad, simge, tür, ne işe yarar, adı nereden)
MODULLER = (
    ("Ayzıt", "ayarlar", "Fotoğraf", "Işık, renk, maske ve onarım", "Adını güzellik tanrıçasından alır."),
    ("Ülgen", "katmanlar", "Katmanlar", "Fotoğraf birleştirme, afiş, arka plan silme", "Adını kat kat göğün yaratıcısından alır."),
    ("Tulpar", "kalem", "Çizim", "Logo, ikon ve şekiller", "Adını kanatlı attan alır."),
    ("Ulukayın", "sayfa", "Sayfalar", "Broşür, sunum, kartvizit ve PDF", "Adını yapraklı dünya ağacından alır."),
    ("Korkut", "nota", "Müzik", "Ritim, ezgi, çalgılar ve mikser", "Adını kopuzun atası sayılan Dede Korkut'tan alır."),
    ("Bitig", "metin_duzenle", "PDF", "Yazısını değiştir, imzala, birleştir, karart", "Adını eski Türkçedeki “yazı, kitap” sözünden alır."),
    ("Mergen", "pikseller", "Piksel", "Piksel çizim: simge, karakter, oyun resmi", "Adını okunu şaşırmayan bilge nişancıdan alır."),
    ("Umay", "tasarim", "Tasarım", "Hazır şablonla gönderi, hikâye, afiş", "Adını bereket tanrıçası Umay'dan alır."),
    ("Akana", "tahta", "Beyaz tahta", "Akış şeması, kroki, not: elle çizilmiş gibi", "Adını sonsuz sudan çıkıp yaratma ilhamı veren Ak Ana'dan alır."),
    ("Tepegöz", "video", "Video", "Kes, yazı ve müzik ekle, MP4 kaydet", "Adını Dede Korkut'un tek gözlü devinden alır: kamera gibi."),
    ("Alaz", "cevir", "Çevirici", "Görsel, PDF, Word, ses ve videoyu başka biçime çevir", "Adını ateşin ruhu Alaz Han'dan alır: ateş, değdiğini başka bir şeye çevirir."))
# Soldan sağa dallar, yukarıdan aşağı kartları: sayı MODULLER'deki sıradır, yazı daha yapılmamış modül. Renkler logodaki sıradadır.
DALLAR = (("Görsel", (1, 0, 7)), ("Çizim", (2, 6, 8, "Arayüz")), ("Yazı", (3, 5, 10)), ("Ses ve video", (4, 9, "Hareket")))

# Ana pencere, video modülünü yüklemeden dosyanın onun olduğunu bilsin
VIDEO_PROJE = ".tvd"
VIDEOLAR = (".mp4", ".mov", ".m4v", ".mkv", ".avi", ".wmv", ".webm", ".3gp", ".mts", ".m2ts")


def kanal(veri):
    """Açık Tayf'ın dinlediği yerel kanalın adı; veri klasörüne bağlı."""
    return "tayf-" + hashlib.sha256(str(veri).lower().encode()).hexdigest()[:16]


def surum(kok=None):
    """Değişiklik listesindeki en üst sürüm. Numara başka yere yazılmaz ki sürüm çıkarken unutulmasın."""
    kod = Path(__file__).resolve().parent
    yol = Path(kok) / "CHANGELOG.md" if kok else next(y for y in (kod / "CHANGELOG.md", kod.parent / "CHANGELOG.md") if y.exists())
    with open(yol, encoding="utf-8") as f:
        return next(m[1] for s in f if (m := re.match(r"## \[(\d[\d.]*)\]", s)))
