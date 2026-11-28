# Batch MD Converter — Windows Edition

A complete, native-style desktop port of the **Batch MD Converter** macOS application for Windows (also fully cross-platform for macOS and Linux).

Built with **Python 3.9+** and **PySide6 (Qt6)**, this application provides 100% feature parity with the macOS SwiftUI/AppKit original, while utilizing Windows-native features like File Explorer integration and customizable AI extraction pipelines.

---

## ✨ Features (100% Feature Parity with macOS Version)

| Feature | macOS SwiftUI Implementation | Windows PySide6 Implementation |
| :--- | :--- | :--- |
| **User Interface** | SwiftUI window (950×680) | PySide6 Fluent-styled QMainWindow |
| **Folder Selection** | `NSOpenPanel` | `QFileDialog.getExistingDirectory` |
| **Reveal in File Manager** | `NSWorkspace.activateFileViewerSelecting` | Windows `explorer.exe /select,"path"` |
| **Clipboard Support** | `NSPasteboard` | `QGuiApplication.clipboard()` with 2s visual confirmation |
| **Mirror "MD Extract" Mode** | Preserves folder tree in `<Folder> MD extract` | Full mirror directory replication in `<Folder> MD extract` |
| **Search & Filtering** | Real-time text search + Category pills | Instant text filter + Dynamic category filter pills |
| **Live Progress Bar** | ProgressView + badge counters | QProgressBar + live Found/Converted/Skipped/Failed metrics |
| **Markdown Preview Modal** | `MarkdownPreviewView` sheet | `PreviewDialog` with monospaced viewer & copy button |
| **Documents (.docx, .rtf)** | Cocoa `NSAttributedString` | `python-docx` + `striprtf` (with XML & regex fallbacks) |
| **PDF Extraction** | `PDFKit` + Vision OCR fallback | `pypdf` page text + scanned image OCR fallback |
| **Image OCR** | Apple `Vision` | Windows Media OCR / Tesseract / EasyOCR |
| **Video Processing** | `AVFoundation` + `SFSpeechRecognizer` | `faster-whisper` (Audio Speech) + OpenCV (Screen OCR) |
| **Plain Text / Code** | Multi-encoding fallback | Multi-encoding (`utf-8`, `utf-8-sig`, `cp1252`, `latin-1`, `utf-16`) |

---

## 🚀 Quick Start (Running on Windows)

### Method 1: Double-Click Launcher
Double-click [`run_app.bat`](file:///Users/pawelolaszek/Documents/Xcode/Batch%20MD%20Converter/BatchMDConverter-Windows/run_app.bat). It automatically creates a `.venv`, installs requirements, and opens the application.

### Method 2: Manual Terminal Run
Open PowerShell or Command Prompt in the `BatchMDConverter-Windows` directory:
```bash
# 1. Create and activate a virtual environment
python -m venv .venv
.venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Launch application
python main.py
```

*(You can also pass a folder directly as a command-line argument: `python main.py "C:\Users\Name\Documents"`)*

---

## 📦 Building a Standalone Windows Executable (`.exe`)

You can generate a self-contained **`BatchMDConverter.exe`** that runs without requiring users to install Python:

### One-Click Build
Double-click [`build_windows_exe.bat`](file:///Users/pawelolaszek/Documents/Xcode/Batch%20MD%20Converter/BatchMDConverter-Windows/build_windows_exe.bat).

### Manual PyInstaller Command
```bash
.venv\Scripts\activate
pip install pyinstaller
pyinstaller --noconfirm --onedir --windowed --name "BatchMDConverter" --add-data "batch_converter;batch_converter" main.py
```
The compiled executable will be placed in:
`dist\BatchMDConverter\BatchMDConverter.exe`

---

## 🧠 Optional AI Extensions (Speech & OCR)

The application works immediately out-of-the-box for Documents, PDFs, Text, and Code. To enable advanced AI transcription and OCR:

1. **Local Speech-to-Text for Videos**:
   ```bash
   pip install faster-whisper
   ```
   Uses OpenAI's Whisper model completely offline on your CPU or GPU to transcribe spoken dialogue with high accuracy and automatic punctuation.

2. **Video Frame On-Screen Text OCR**:
   ```bash
   pip install opencv-python-headless
   ```
   Samples video frames every 2 seconds across video duration, extracts visible on-screen text with timestamps (`### [01:23]`), and deduplicates identical screens.

3. **Tesseract OCR (for Scanned PDFs and Images)**:
   ```bash
   pip install pytesseract
   ```
   *(Download the Windows Tesseract installer from UB-Mannheim if not already present on system).*

---

## 📂 Codebase Structure

```
BatchMDConverter-Windows/
├── batch_converter/
│   ├── __init__.py
│   ├── converter.py         # Multi-modal extraction engine (FileConverter)
│   ├── manager.py           # Background scan & conversion worker (ConversionManager)
│   └── ui/
│       ├── __init__.py
│       ├── main_window.py   # Primary Qt6 application window (ContentView)
│       ├── preview_dialog.py# Markdown preview modal (MarkdownPreviewView)
│       └── styles.py        # Dark/Fluent modern styling sheet
├── main.py                  # Desktop application entry point
├── requirements.txt         # Core dependencies
├── run_app.bat              # One-click Windows runner
├── build_windows_exe.bat    # One-click Windows standalone EXE compiler
└── README_WINDOWS.md        # Documentation
```
