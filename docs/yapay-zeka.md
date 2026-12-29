# Yapay zekâyla kullanma (MCP)

[English](ai-assistants.md) · [Ana sayfa](../README.tr.md)

Claude gibi MCP destekleyen uygulamalar Tayf'ı arka planda kullanabilir: fotoğrafa bakar, ışığını ve rengini ayarlar, arka planını ya da istemediğin bir nesneyi siler, büyütür, şablon doldurur, PDF yapar. Her adımda sonucu resim olarak görür ve beğenmezse düzeltir. Portre, manzara, yemek, eski fotoğraf gibi 15 konuda, kaynaklı bir düzenleme bilgisi de Tayf'ın içindedir; yapay zekâ düzenlemeden önce fotoğrafa uyanı okur. Tayf'ın penceresi açılmaz.

Claude Code için (yolları kendine göre değiştir):

```powershell
claude mcp add --scope user tayf -- "$env:LOCALAPPDATA\Programs\Tayf\Tayf.exe" --mcp "$HOME\Pictures"
```

Ayar dosyası kullanan uygulamalar için:

```json
{"mcpServers": {"tayf": {"command": "C:\\Tayf\\Tayf.exe", "args": ["--mcp", "C:\\Fotograflar"]}}}
```

**Açık pencerede:** Tayf'ta **Araçlar > Yapay zekâ bu pencerede çalışabilsin**'i işaretlersen yapay zekâ Ayzıt, Ülgen, Tulpar, Ulukayın, Umay ve Akana'da açık olan işini görür, ekrandakini sen izlerken düzenler. Gökyüzünü ve konuyu kendisi bulur; zemin, bayrak ya da lamba gibi bir yeri de ayrıca seçip yalnız orayı değiştirir. Her değişiklik tek **Ctrl+Z** ile geri alınır. İstersen fotoğrafın kalitesini artırır: bu, fotoğrafın yanına yeni dosya yazar ve Ctrl+Z ile geri alınmaz. Ülgen'de yazı, şekil, efekt ve ayar katmanı ekler, arka planı gizler; Tulpar'da serbest eğrilerle logo ve şekil çizer. Akana'da akış şeması, zihin haritası ve not çıkarır, dağınık tahtayı düzenler. Fotoğraf ayarları her zamanki gibi fotoğrafın yanına kendiliğinden yazılır; Ülgen, Tulpar, Ulukayın ve Akana'daki işi kaydetmek sana kalır. İzin her açılışta kapalı gelir; izin yokken Tayf bu bilgisayardaki yapay zekâ aracına yalnız açık olduğunu belli eder. Kilitlediğin öğeleri yerinden oynatamaz, silemez. Korkut'ta açık müziğe kanal, nota, ritim, düzen ve efekt ekler; sesi duyamaz, nasıl duyulduğunu ona sen söylersin.

- Dosyalarda yalnızca `--mcp`'den sonra yazdığın klasörlerde çalışır; birden çok klasör yazabilirsin. Pencere izni verirsen bu altı modülde ve Korkut'ta açık olan işin bu klasörlerin dışında olsa da görünür.
- Orijinal fotoğrafların üstüne yazmaz, dosya silmez.
- Tayf internete bağlanmaz, ama yapay zekânın baktığı resimler kullandığın yapay zekâ hizmetine gider.
- Tayf'ı güncellemeden önce yapay zekâ uygulamasını kapat; arka planda çalışan Tayf dosyaları kilitler.
