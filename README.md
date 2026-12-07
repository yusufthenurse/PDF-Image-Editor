# PDF Image Editor | PDF Görsel Editörü

![Version](https://img.shields.io/badge/version-1.0.0-2563eb)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![GUI](https://img.shields.io/badge/GUI-Tkinter-0f766e)
![Offline](https://img.shields.io/badge/operation-offline-64748b)

**Place, resize and overlay JPG/PNG images on PDF pages — without rasterizing the original document.**

PDF belgelerinin istediğiniz sayfasına JPG ve PNG görsellerini eklemenizi, fareyle konumlandırmanızı ve boyutlandırmanızı sağlayan çevrimdışı masaüstü uygulaması.

[English](#english) · [Türkçe](#türkçe) · [Version history](#version-history--sürüm-geçmişi) · [Roadmap](#roadmap--yol-haritası)

## English

### Features

- Open and preview multi-page PDFs; navigate directly to any page.
- Import multiple JPG, JPEG and PNG files, including transparent PNGs.
- Drag images to position them and resize using four corner handles.
- Lock aspect ratio or enter exact X/Y coordinates, width and height in PDF points.
- Reorder overlays and delete selected images; zoom, scroll and fit pages to the window.
- Handle rotated pages and correct JPEG EXIF orientation.
- Open password-protected PDFs when the password and editing permissions allow it.
- Export to a new PDF without overwriting the source or rasterizing existing pages. Existing selectable text is not intentionally flattened.
- Work locally without uploading documents to a server.

### Installation

Python 3.10+ and Tkinter are required. The application is intended for Windows and Linux; the interface and export smoke tests were run on Linux. Windows and macOS are not independently verified.

```bash
# Download/clone the repository, then run inside its directory:
python -m pip install -r requirements.txt
python pdf_gorsel_editoru.py
```

On Ubuntu/Debian, install Tkinter if it is missing:

```bash
sudo apt install python3-tk
python3 -m pip install -r requirements.txt
python3 pdf_gorsel_editoru.py
```

A virtual environment is recommended if the system Python restricts package installation.

### How to use

1. Click **PDF aç** (Open PDF) and select a document.
2. Navigate to the desired page.
3. Click **Görsel ekle** (Add image) and select one or more images.
4. Drag an image or resize it using the blue handles. Use the right-hand panel for precise placement.
5. Click **PDF olarak kaydet** (Save as PDF) and choose a different filename.

The v1.0.0 interface is in Turkish. Coordinates use the visible page's top-left corner; 72 PDF points = 1 inch.

## Türkçe

### Özellikler

- Çok sayfalı PDF ön izlemesi, sayfa numarasıyla doğrudan geçiş.
- Birden fazla JPG/JPEG/PNG ekleme ve şeffaf PNG desteği.
- Fareyle sürükleme, dört köşeden boyutlandırma ve en-boy oranını koruma.
- X, Y, genişlik ve yükseklik değerlerini PDF puanı (pt) cinsinden elle girme.
- Eklenen görselleri öne/arkaya taşıma, silme, yakınlaştırma ve pencereye sığdırma.
- Döndürülmüş sayfalara görsel ekleme ve JPEG EXIF yönünü düzeltme.
- Parola ve düzenleme izni uygun olduğunda şifreli PDF açma.
- Kaynak PDF'nin üzerine yazmadan yeni PDF oluşturma; mevcut sayfaları rasterleştirmeme.
- İnternete belge yüklemeden yerel çalışma.

### Kurulum ve kullanım

Python 3.10 veya üzeri ve Tkinter gereklidir. Depoyu indirdikten sonra proje klasöründe terminal/CMD açın:

```bash
python -m pip install -r requirements.txt
python pdf_gorsel_editoru.py
```

Linux'ta Tkinter eksikse `sudo apt install python3-tk` komutunu kullanabilirsiniz. `python` yerine gerekirse `python3` yazın.

1. **PDF aç** ile kaynak belgeyi seçin.
2. Hedef sayfaya geçin ve **Görsel ekle** ile dosyaları seçin.
3. Görselleri sürükleyerek yerleştirin, mavi köşe tutamaçlarıyla boyutlandırın.
4. İsterseniz sağ panelden X/Y ve boyutları sayısal olarak belirleyin.
5. **PDF olarak kaydet** ile farklı isimde bir PDF oluşturun.

Koordinat başlangıcı görüntülenen sayfanın sol üst köşesidir. 1 cm yaklaşık 28,35 pt'dir.

## Keyboard shortcuts / Klavye kısayolları

| Shortcut | Action / İşlem |
|---|---|
| `Ctrl + O` | Open PDF / PDF aç |
| `Ctrl + I` | Add images / Görsel ekle |
| `Ctrl + S` | Save as PDF / PDF kaydet |
| `Delete` | Delete selected image / Seçili görseli sil |
| `Ctrl + Mouse wheel` | Zoom / Yakınlaştırma |

## Version history / Sürüm geçmişi

| Version | Date | Status | Notes |
|---|---|---|---|
| **v1.0.0** | 2026-12-07 | Initial version / İlk sürüm | PDF preview, image placement, resizing, layering, PDF export |

The initial application's v1.0 designation is normalized to `v1.0.0` for versioning. This table documents the local project version; it does not imply a published GitHub release or tag.

See [CHANGELOG.md](CHANGELOG.md) for details.

## Roadmap / Yol haritası

The following versions are proposals, not released features. / Aşağıdaki sürümler plan önerisidir; henüz yayımlanmamıştır.

| Proposed version | Planned features / Planlanan özellikler |
|---|---|
| v1.1.0 | Image rotation, opacity, cropping / Görsel döndürme, şeffaflık, kırpma |
| v1.2.0 | Undo/redo, batch placement / Geri al-yinele, toplu görsel ekleme |
| v2.0.0 | English UI, packaged desktop builds / İngilizce arayüz, masaüstü paketleri |

## Development / Geliştirme

```text
PDF-Image-Editor/
├── pdf_gorsel_editoru.py    # Tkinter application / Uygulama
├── requirements.txt        # Dependencies / Bağımlılıklar
├── README.md
├── CHANGELOG.md
├── .gitignore
└── tests/
    └── test_editor.py
```

Run the headless export tests / Dışa aktarma testlerini çalıştırın:

```bash
python -m unittest discover -s tests -v
```

Built with [Python](https://www.python.org/), [Tkinter](https://docs.python.org/3/library/tkinter.html), [PyMuPDF](https://github.com/pymupdf/PyMuPDF) and [Pillow](https://github.com/python-pillow/Pillow).

## Notes / Önemli notlar

- Editing a digitally signed PDF can invalidate its signature. / Elektronik imzalı PDF'lerin düzenlenmesi imzayı geçersiz kılabilir.
- Large PDFs or images may require substantial memory. / Büyük PDF ve görseller yüksek bellek kullanabilir.
- The project does not include an installer or editable session format in v1.0.0. / İlk sürüm kurulum paketi veya düzenlenebilir proje kaydı içermez.
- No project license has been selected. Review the upstream dependencies' licensing terms (especially PyMuPDF) before public distribution or commercial use. / Proje lisansı henüz belirlenmemiştir. Yayımlama veya ticari kullanım öncesinde bağımlılıkların, özellikle PyMuPDF'nin, lisans koşullarını inceleyin.

## Author / Geliştirici

[@yusufthenurse](https://github.com/yusufthenurse)
