# Batch MD Converter

A native macOS desktop app (plus a cross-platform Windows/Python port) that recursively scans folders and batch-converts documents, PDFs, images, videos, and plain-text/code files into structured Markdown (`.md`).

## Features

- **Multi-Format Extraction**:
  - **Documents** (`.docx`, `.doc`, `.rtf`, `.rtfd`, `.odt`): Extracts text via `NSAttributedString`.
  - **PDFs** (`.pdf`): Extracts page text with `PDFKit` and automatically falls back to Apple `Vision` OCR (`VNRecognizeTextRequest`) on scanned pages without a text layer.
  - **Images** (`.png`, `.jpg`, `.jpeg`, `.tiff`, `.heic`, `.webp`, `.bmp`, `.gif`): Runs accurate multi-language OCR using `Vision`.
  - **Videos** (`.mov`, `.mp4`, `.m4v`, `.avi`, `.mkv`, `.webm`, `.flv`, `.wmv`): Transcribes spoken audio with `AVFoundation` + `Speech` (`SFSpeechRecognizer`) and samples video frames for on-screen text OCR.
  - **Plain Text & Code** (`.txt`, `.csv`, `.json`, `.xml`, `.html`, `.swift`, `.py`, `.js`, `.ts`, etc.): Reads files with multi-encoding fallback.
- **Flexible Output Modes**:
  - Save `.md` files next to originals or mirror the folder hierarchy into a `<Folder> MD extract` sibling directory.
  - Optional custom filename suffix (e.g., `_converted`), subfolder recursion toggle, and overwrite control.
- **Interactive Queue & Preview**:
  - Filter files in real time by search query or file category.
  - Built-in Markdown preview sheet (`MarkdownPreviewView`) with one-click copy to clipboard and Reveal in Finder.
- **Windows / Cross-Platform Port**:
  - Includes a full Python 3.9+ / PySide6 port in [`BatchMDConverter-Windows/`](BatchMDConverter-Windows/README_WINDOWS.md).

## Project Structure

```text
Batch MD Converter/
├── Batch MD Converter/              # macOS SwiftUI / AppKit source
│   ├── MyApp.swift                  # App entry point (950×680 window)
│   ├── ContentView.swift            # Main queue, filters, and toolbar UI
│   ├── ConversionManager.swift      # Folder scanning, batch queue, and state
│   ├── FileConverter.swift          # Actor-based extraction, OCR, and speech engine
│   ├── MarkdownPreviewView.swift    # Generated Markdown preview sheet
│   └── Info.plist                   # Speech recognition & file permissions
├── Batch MD Converter.xcodeproj/    # Xcode project
└── BatchMDConverter-Windows/        # Python + PySide6 desktop port for Windows
```

## Getting Started

### macOS (Xcode)
1. Open `Batch MD Converter.xcodeproj` in Xcode.
2. Select the **Batch MD Converter** scheme (`My Mac`) and press **Run** (`⌘R`).
3. Click **Choose Folder...**, configure category toggles and output options, then click **Convert to MD**.

> **Note:** Converting video audio uses macOS Speech Recognition, which prompts for permission on first use.

### Windows / Python Port
See [`BatchMDConverter-Windows/README_WINDOWS.md`](BatchMDConverter-Windows/README_WINDOWS.md) for setup, virtual environment scripts (`run_app.bat`), and standalone `.exe` packaging (`build_windows_exe.bat`).
