# Katkı rehberi

Küçük düzeltmeler dahil her katkı hoş gelir. Nereden başlayacağını bilmiyorsan [good first issue](https://github.com/Armone0/tayf/labels/good%20first%20issue) etiketli işlere bak. Büyük bir değişiklikten önce issue ya da [Discussions](https://github.com/Armone0/tayf/discussions) üzerinden haber ver.

## Kurulum

Windows ve Python 3.13 ile geliştiriliyor.

```powershell
git clone https://github.com/Armone0/tayf.git
cd tayf
pip install -r requirements.txt
python uygulama.py
```

Arka plan ve nesne silme modellerini indirmek isteğe bağlı, komutları [README](README.md#kaynaktan-çalıştırma) içinde. Model yoksa o özelliğin testi atlanır.

## Testler

Ayrı bir test aracı yok, dosyalar doğrudan çalışır:

```powershell
$env:PYTHONUTF8 = 1
python test_islem.py      # görüntü işleme
python test_coklu.py      # kolaj, HDR, çerçeve, filigran
python test_uygulama.py   # ana pencere
python test_arsiv.py      # kütüphane: tarama, benzerler, toplu adlandırma
python test_katman.py     # Katman Stüdyosu ve eğitim
```

`test_uygulama.py`, `test_arsiv.py` ve `test_katman.py` bir klasör adı alırsa ekran görüntülerini oraya kaydeder.

## Kod nasıl yazılıyor?

- Adlar, yorumlar ve arayüz metinleri Türkçe.
- `islem.py`, `coklu.py`, `dosya.py` ve `arkaplan.py` arayüzü bilmez. Görüntü işlemeyi buraya, düğmeleri pencerelere koy.
- Önizleme ve dışa aktarma aynı `islem.isle()` yolundan geçer. İkisi farklı sonuç verirse hatadır.
- Orijinal fotoğrafa asla yazılmaz.
- Uzun işler `Isci` ile arka planda yürür, arayüz donmaz.
- Yeni bir paket eklemeden önce var olanlarla yapılıp yapılamadığına bak.

## Dal ve commit

- `main` üzerinden kısa adlı bir dal aç: `webp-kaydetme`, `kolaj-16-9` gibi.
- Her commit tek bir işi anlatsın.
- PR açmadan önce dört test dosyasını da çalıştır. Görünen değişikliklere ekran görüntüsü ekle.

Katkın GPL-3.0 ile yayınlanır.
