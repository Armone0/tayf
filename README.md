<div align="center">

# Tayf

**Photo editing, design, drawing, PDF, music and video in one free Windows app. Everything runs on your own computer.**

[![Download for Windows](https://img.shields.io/badge/Download_for_Windows-E8A33D?style=for-the-badge)](https://github.com/Armone0/tayf/releases/latest)

[![CI](https://github.com/Armone0/tayf/actions/workflows/ci.yml/badge.svg)](https://github.com/Armone0/tayf/actions/workflows/ci.yml)
[![Latest release](https://img.shields.io/github/v/release/Armone0/tayf?label=release&color=E8A33D)](https://github.com/Armone0/tayf/releases/latest)
![Platform](https://img.shields.io/badge/platform-Windows-0078D4)
[![License](https://img.shields.io/badge/license-GPL--3.0-3DA66B)](LICENSE)

<img src="docs/screenshots/demo.gif" alt="A tour of Tayf: the main menu, then its eleven modules for photos, layers, design, vector drawing, pixel art, whiteboards, pages, PDF, music, file conversion and video" width="100%">

[All features](docs/features.md) · [Use it with AI assistants](docs/ai-assistants.md) · [Roadmap (Turkish)](https://armone0.github.io/tayf/yol-haritasi/) · **[Türkçe](README.tr.md)**

</div>

> [!NOTE]
> The interface is in English and Turkish. Tayf follows the language of Windows; you can change it in **Settings > General and Files > Language**. The screenshots show the Turkish interface.

## What is it?

Tayf (Turkish for "spectrum") puts eleven creative tools in one app. You pick one from the main menu and only that one opens. **Send** moves your work to another module, for example from the photo editor to a poster, or from a song to a video.

The modules take their names from Turkic mythology, epics and old texts:

| Module | What it does | Named after |
|---|---|---|
| **Ayzıt** | Photo: light, color, masks, RAW, HDR, panorama | The goddess of beauty |
| **Ülgen** | Layers: background removal, compositing, PSD files | The creator who sits above the layers of the sky |
| **Umay** | Design: templates for posts, stories and posters | The goddess of fertility |
| **Tulpar** | Vector: logos, icons, SVG | The winged horse |
| **Mergen** | Pixel art: characters, animation, tile sets | The wise archer who never misses |
| **Akana** | Whiteboard: flowcharts, sketches, notes | Ak Ana, who rose from the endless water and inspired creation |
| **Ulukayın** | Pages: magazines, brochures, CMYK PDF for print | The world tree that joins earth and sky |
| **Bitig** | PDF: edit text, sign, merge, redact | The Old Turkic word for "writing, book" |
| **Korkut** | Music: patterns, piano roll, mixer, VST3 | Dede Korkut, the legendary father of the kopuz lute |
| **Alaz** | Converter: images, documents, PDF, sound and video in bulk | Alaz Khan, the spirit of fire, which turns whatever it touches into something else |
| **Tepegöz** | Video: cutting, titles, color, MP4 | The one-eyed giant of the Dede Korkut stories |

<table>
<tr>
<td width="50%"><img src="docs/ekran/duzenle.jpg" alt="Ayzıt: a mountain lake photo before and after editing, side by side"></td>
<td width="50%"><img src="docs/ekran/studyo.jpg" alt="Ülgen: a cut-out coffee cup over city lights, with poster text"></td>
</tr>
<tr>
<td><img src="docs/ekran/video.jpg" alt="Tepegöz: a video title over a lake, with clips and music on the timeline"></td>
<td><img src="docs/ekran/tasarim.jpg" alt="Umay: a concert poster with templates on the left"></td>
</tr>
</table>

## Why try it?

- **Your files stay with you.** Background removal, object removal, upscaling and automatic masks use AI models that run on your computer. No account, no uploads.
- **Your originals are safe.** Photo edits are saved in a small file next to the photo. Bitig always saves your PDF as a new file.
- **It opens common formats.** RAW photos, PSD, SVG, PPTX, PDF, MIDI and `.excalidraw`.
- **It is free and open source.** GPL-3.0, no paid version.

## Install

Paste this into PowerShell:

```powershell
irm https://raw.githubusercontent.com/Armone0/tayf/main/install.ps1 | iex
```

[The script](install.ps1) downloads the latest release, checks its SHA-256 hash and installs it for your user only. It does not ask for administrator rights.

Or install it by hand:

1. Open the [latest release](https://github.com/Armone0/tayf/releases/latest) and download the file that ends in `-windows.zip`. It is about 500 MB because the AI models are included. You do not need Python.
2. Extract the zip to a folder.
3. Run `Tayf.exe`.

Later versions: **Help > Check for updates**.

> Windows may warn you because the app is not digitally signed. To continue, choose **More info > Run anyway**, or run Tayf from source instead.

<details>
<summary>Run from source</summary>

Tested on Windows with Python 3.13.

```powershell
git clone https://github.com/Armone0/tayf.git
cd tayf
pip install -r requirements.txt
python uygulama.py
```

Three features need models that you download once: background removal (179 MB), object removal (93 MB) and click-to-select (45 MB). Everything else works without them.

```powershell
curl.exe -L -o tayf/model/isnet-general-use.onnx https://github.com/danielgatis/rembg/releases/download/v0.0.0/isnet-general-use.onnx
curl.exe -L -o tayf/model/nesne.onnx https://huggingface.co/opencv/inpainting_lama/resolve/main/inpainting_lama_2025jan.onnx
curl.exe -L -o tayf/model/tikla-kodlayici.onnx https://huggingface.co/Acly/MobileSAM/resolve/0d3b403339b4674a82493d5e97964dd78089ddc8/mobile_sam_image_encoder.onnx
curl.exe -L -o tayf/model/tikla-cozucu.onnx https://huggingface.co/Acly/MobileSAM/resolve/0d3b403339b4674a82493d5e97964dd78089ddc8/sam_mask_decoder_single.onnx
```

</details>

## Contribute

Bug reports, ideas and code are welcome, in English or Turkish. Open an [issue](https://github.com/Armone0/tayf/issues) or start a [discussion](https://github.com/Armone0/tayf/discussions). Small tasks are labeled [good first issue](https://github.com/Armone0/tayf/labels/good%20first%20issue). The [contributing guide](CONTRIBUTING.md), the [changelog](CHANGELOG.md) and the code comments are in Turkish.

## Credits and license

Tayf is licensed under [GPL-3.0](LICENSE). The libraries, models, recordings and photos it uses are listed in [the credits](docs/credits.md). The code was written with the help of [Claude Code](https://claude.com/claude-code).
