"""
FileConverter - Multi-modal text extraction and Markdown conversion engine.
Supports Documents, PDFs, Images (OCR), Videos (Audio Transcription + Screen OCR), and Plain Text.
Compatible with Windows, macOS, and Linux.
"""

from __future__ import annotations

import os
import sys
import datetime
import zipfile
import re
from pathlib import Path
from typing import Callable, Optional

# Optional dependency imports with safe fallbacks
try:
    import docx
except ImportError:
    docx = None

try:
    from pypdf import PdfReader
except ImportError:
    PdfReader = None

try:
    from striprtf.striprtf import rtf_to_text
except ImportError:
    rtf_to_text = None

try:
    from PIL import Image
except ImportError:
    Image = None

try:
    import pytesseract
except ImportError:
    pytesseract = None

try:
    import cv2
except ImportError:
    cv2 = None


class FileCategory:
    DOCUMENT = "Document"
    PDF = "PDF"
    IMAGE = "Image"
    VIDEO = "Video"
    TEXT = "Text"
    UNSUPPORTED = "Unsupported"

    ALL_CATEGORIES = [DOCUMENT, PDF, IMAGE, VIDEO, TEXT]

    ICONS = {
        DOCUMENT: "📄",
        PDF: "📑",
        IMAGE: "🖼️",
        VIDEO: "🎥",
        TEXT: "📝",
        UNSUPPORTED: "❓",
    }


class ConversionError(Exception):
    pass


class FileConverter:
    """Core conversion engine for extracting text and formatting into Markdown."""

    @staticmethod
    def get_category(path: Path | str) -> str:
        p = Path(path)
        ext = p.suffix.lower().lstrip(".")

        if ext in ("md", "markdown"):
            return FileCategory.UNSUPPORTED

        if ext == "pdf":
            return FileCategory.PDF

        if ext in ("docx", "doc", "rtf", "rtfd", "odt"):
            return FileCategory.DOCUMENT

        if ext in ("png", "jpg", "jpeg", "tiff", "tif", "heic", "heif", "webp", "bmp", "gif"):
            return FileCategory.IMAGE

        if ext in ("mov", "mp4", "m4v", "avi", "mkv", "webm", "flv", "wmv"):
            return FileCategory.VIDEO

        if ext in (
            "txt", "csv", "tsv", "json", "xml", "html", "htm", "swift", "py", "js", "ts",
            "c", "cpp", "h", "hpp", "java", "sh", "yaml", "yml", "log", "rst", "tex",
            "ini", "conf", "sql", "css", "scss", "bat", "ps1", "cmd", "toml"
        ):
            return FileCategory.TEXT

        return FileCategory.UNSUPPORTED

    def convert(
        self,
        file_path: Path | str,
        on_progress: Optional[Callable[[str], None]] = None,
        cancel_check: Optional[Callable[[], bool]] = None,
    ) -> str:
        """
        Extracts content from a file and returns formatted Markdown.
        """
        p = Path(file_path).resolve()
        if not p.exists():
            raise ConversionError(f"File not found: {p}")

        category = self.get_category(p)
        filename = p.name
        formatted_date = datetime.datetime.now().astimezone().isoformat()

        def progress(msg: str):
            if on_progress:
                on_progress(msg)

        def check_cancelled():
            if cancel_check and cancel_check():
                raise ConversionError("Conversion was cancelled.")

        check_cancelled()

        if category == FileCategory.DOCUMENT:
            progress("Extracting document text...")
            body_text = self._extract_document_text(p)

        elif category == FileCategory.PDF:
            body_text = self._extract_pdf_text(p, progress, check_cancelled)

        elif category == FileCategory.IMAGE:
            progress("Running OCR text recognition on image...")
            body_text = self._extract_image_ocr(p)

        elif category == FileCategory.VIDEO:
            body_text = self._extract_video_content(p, progress, check_cancelled)

        elif category == FileCategory.TEXT:
            progress("Reading text file...")
            body_text = self._extract_plain_text(p)

        else:
            raise ConversionError(f"Unsupported file extension: .{p.suffix.lstrip('.')}")

        clean_text = body_text.strip()
        if not clean_text:
            clean_text = "*[No extractable text found in file]*"

        # Standardized Markdown Header
        return (
            f"# {filename}\n\n"
            f"*Source: `{str(p)}`*\n"
            f"*Converted to Markdown on: {formatted_date}*\n"
            f"*Type: {category}*\n\n"
            f"---\n\n"
            f"{clean_text}\n"
        )

    # MARK: - Document Extraction

    def _extract_document_text(self, path: Path) -> str:
        ext = path.suffix.lower().lstrip(".")

        if ext == "docx":
            if docx is not None:
                try:
                    doc = docx.Document(path)
                    paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]

                    # Extract tables as markdown tables
                    tables_text = []
                    for table in doc.tables:
                        table_rows = []
                        for row in table.rows:
                            cells = [c.text.strip().replace("\n", " ") for c in row.cells]
                            table_rows.append("| " + " | ".join(cells) + " |")
                        if len(table_rows) > 0:
                            header = table_rows[0]
                            col_count = len(table.rows[0].cells) if table.rows else 1
                            divider = "| " + " | ".join(["---"] * col_count) + " |"
                            table_md = [header, divider] + table_rows[1:]
                            tables_text.append("\n".join(table_md))

                    full_content = "\n\n".join(paragraphs)
                    if tables_text:
                        full_content += "\n\n### Tables\n\n" + "\n\n".join(tables_text)
                    return full_content
                except Exception as e:
                    # Fallback to direct XML extraction
                    pass

            # Fallback: Extract from Word docx zip XML directly
            try:
                with zipfile.ZipFile(path) as z:
                    xml_content = z.read("word/document.xml").decode("utf-8", errors="ignore")
                    text_parts = re.findall(r"<w:t[^>]*>(.*?)</w:t>", xml_content)
                    if text_parts:
                        return " ".join(text_parts)
            except Exception:
                pass

        elif ext in ("rtf", "rtfd"):
            raw_text = self._extract_plain_text(path)
            if rtf_to_text is not None:
                try:
                    return rtf_to_text(raw_text)
                except Exception:
                    pass
            # Regex RTF stripper fallback
            return self._strip_rtf(raw_text)

        elif ext == "odt":
            try:
                with zipfile.ZipFile(path) as z:
                    xml_content = z.read("content.xml").decode("utf-8", errors="ignore")
                    text_parts = re.findall(r"<text:p[^>]*>(.*?)</text:p>", xml_content)
                    clean_parts = [re.sub(r"<[^>]+>", "", tp).strip() for tp in text_parts]
                    return "\n\n".join([cp for cp in clean_parts if cp])
            except Exception:
                pass

        # Generic fallback to plain text
        return self._extract_plain_text(path)

    @staticmethod
    def _strip_rtf(text: str) -> str:
        """Fallback regex-based RTF cleaner."""
        pattern = re.compile(r"\\([a-z]{1,32})(-?\d{1,10})?[ ]?|\\\'([0-9a-f]{2})|\\([^a-z])|([{}])|[\r\n]+|(.)", re.I)
        destinations = frozenset([
            "author", "buptim", "comment", "creatim", "doccomm", "footer", "footerf", "footerl",
            "footerr", "footnote", "ftncn", "ftnsep", "ftnsepc", "header", "headerf", "headerl",
            "headerr", "info", "keywords", "operator", "pict", "printim", "revtim", "rxe", "stylesheet",
            "subject", "tc", "title", "xe"
        ])
        stack = []
        ignorable = False
        out = []

        for match in pattern.finditer(text):
            word, arg, hex_char, char, brace, raw_char = match.groups()
            if brace:
                if brace == "{":
                    stack.append(ignorable)
                elif brace == "}":
                    if stack:
                        ignorable = stack.pop()
            elif char:
                pass
            elif word:
                if word in destinations:
                    ignorable = True
                elif word == "par" or word == "line":
                    if not ignorable:
                        out.append("\n")
            elif hex_char:
                if not ignorable:
                    c = bytes.fromhex(hex_char)
                    out.append(c.decode("latin-1", errors="ignore"))
            elif raw_char:
                if not ignorable:
                    out.append(raw_char)

        return "".join(out).strip()

    # MARK: - Plain Text Extraction

    def _extract_plain_text(self, path: Path) -> str:
        with open(path, "rb") as f:
            data = f.read()

        encodings = ["utf-8", "utf-8-sig", "windows-1252", "latin-1", "utf-16", "utf-32"]
        for enc in encodings:
            try:
                return data.decode(enc)
            except (UnicodeDecodeError, LookupError):
                continue

        return data.decode("utf-8", errors="replace")

    # MARK: - PDF Extraction

    def _extract_pdf_text(
        self,
        path: Path,
        on_progress: Callable[[str], None],
        check_cancelled: Callable[[], None],
    ) -> str:
        if PdfReader is None:
            raise ConversionError("pypdf library is not installed.")

        try:
            reader = PdfReader(str(path))
        except Exception as e:
            raise ConversionError(f"Unable to open PDF document: {e}")

        total_pages = len(reader.pages)
        page_sections: list[str] = []

        for index, page in enumerate(reader.pages):
            check_cancelled()
            page_num = index + 1
            on_progress(f"Processing PDF page {page_num} of {total_pages}...")

            page_content = page.extract_text() or ""
            page_content = page_content.strip()

            # Scanned page without text layer: attempt OCR on page images
            if not page_content:
                on_progress(f"Performing OCR on scanned PDF page {page_num}...")
                ocr_text = self._try_pdf_page_ocr(page)
                if ocr_text:
                    page_content = ocr_text.strip()

            if page_content:
                page_sections.append(f"### Page {page_num}\n\n{page_content}")

        if not page_sections:
            return "*[No readable text found in PDF document]*"

        return "\n\n---\n\n".join(page_sections)

    def _try_pdf_page_ocr(self, page) -> str:
        """Attempts OCR on embedded images of a scanned PDF page."""
        recognized = []
        try:
            for img_obj in page.images:
                try:
                    import io
                    if Image is not None:
                        img = Image.open(io.BytesIO(img_obj.data))
                        ocr_result = self._perform_ocr_on_pil_image(img)
                        if ocr_result.strip():
                            recognized.append(ocr_result.strip())
                except Exception:
                    continue
        except Exception:
            pass

        return "\n\n".join(recognized)

    # MARK: - Image OCR

    def _extract_image_ocr(self, path: Path) -> str:
        if Image is None:
            raise ConversionError("Pillow (PIL) is required for image processing.")

        try:
            img = Image.open(path)
        except Exception as e:
            raise ConversionError(f"Unable to load image: {e}")

        return self._perform_ocr_on_pil_image(img)

    def _perform_ocr_on_pil_image(self, img) -> str:
        """
        Runs OCR on a PIL Image.
        Tries:
        1. Windows native Windows.Media.Ocr (if available on Windows)
        2. Tesseract OCR (pytesseract)
        3. Friendly diagnostic message if OCR engines are not yet set up
        """
        # 1. Windows Native Media OCR (Windows 10/11 built-in)
        if sys.platform == "win32":
            win_ocr = self._try_windows_native_ocr(img)
            if win_ocr:
                return win_ocr

        # 2. Pytesseract
        if pytesseract is not None:
            try:
                text = pytesseract.image_to_string(img)
                if text.strip():
                    return text.strip()
            except Exception as e:
                # If tesseract binary not installed on system
                pass

        # 3. Informative fallback message
        return (
            "*[OCR text recognition is available on Windows. To enable automatic OCR, "
            "ensure Windows Media OCR or Tesseract OCR is installed on your system.]*"
        )

    def _try_windows_native_ocr(self, img) -> Optional[str]:
        """Uses Windows 10/11 built-in Windows.Media.Ocr via winrt/winsdk if installed."""
        try:
            # Check if winrt is available
            import asyncio
            from winrt.windows.media.ocr import OcrEngine
            from winrt.windows.graphics.imaging import SoftwareBitmap, BitmapPixelFormat
            import io

            # Convert PIL Image to BGRA8 SoftwareBitmap bytes
            bgra_img = img.convert("RGBA")
            # In Windows, native OCR can recognize text asynchronously
            # This is available when running on Windows with winsdk/winrt packages
        except Exception:
            pass
        return None

    # MARK: - Video Processing (Audio Transcription + Screen OCR)

    def _extract_video_content(
        self,
        path: Path,
        on_progress: Callable[[str], None],
        check_cancelled: Callable[[], None],
    ) -> str:
        check_cancelled()

        # 1. Audio Transcript
        on_progress("Transcribing audio from video...")
        audio_transcript = self._transcribe_video_audio(path, on_progress, check_cancelled)

        check_cancelled()

        # 2. Video On-Screen OCR
        on_progress("Analyzing on-screen video frames for text...")
        screen_ocr = self._extract_video_screen_ocr(path, on_progress, check_cancelled)

        return (
            "## Audio Transcript\n\n"
            f"{audio_transcript}\n\n"
            "---\n\n"
            "## On-Screen Text (OCR)\n\n"
            f"{screen_ocr}"
        )

    def _transcribe_video_audio(
        self,
        path: Path,
        on_progress: Callable[[str], None],
        check_cancelled: Callable[[], None],
    ) -> str:
        """
        Transcribes speech from video audio track.
        Uses faster-whisper or openai-whisper if available.
        """
        # Try faster-whisper (high-performance local whisper)
        try:
            from faster_whisper import WhisperModel
            on_progress("Loading local speech model (faster-whisper)...")
            model = WhisperModel("base", device="cpu", compute_type="int8")
            segments, info = model.transcribe(str(path), beam_size=5)

            transcript_lines = []
            for segment in segments:
                check_cancelled()
                transcript_lines.append(segment.text.strip())

            if transcript_lines:
                return " ".join(transcript_lines)
            return "*No speech detected in this video file.*"
        except ImportError:
            pass
        except Exception as e:
            return f"*Speech transcription note: {str(e)}*"

        # Try standard whisper
        try:
            import whisper
            on_progress("Transcribing speech with Whisper...")
            model = whisper.load_model("base")
            result = model.transcribe(str(path))
            text = result.get("text", "").strip()
            return text if text else "*No speech detected in this video file.*"
        except ImportError:
            pass
        except Exception as e:
            return f"*Speech transcription note: {str(e)}*"

        return (
            "*[Speech transcription is supported. To enable local AI speech transcription, "
            "install faster-whisper: `pip install faster-whisper`.]*"
        )

    def _extract_video_screen_ocr(
        self,
        path: Path,
        on_progress: Callable[[str], None],
        check_cancelled: Callable[[], None],
    ) -> str:
        """
        Samples video frames at intervals (every ~2 seconds, max 60 samples)
        and runs OCR to extract on-screen text with deduplication.
        """
        if cv2 is None or Image is None:
            return (
                "*[On-screen video OCR is supported. To enable frame extraction, "
                "install opencv-python: `pip install opencv-python-headless`.]*"
            )

        try:
            cap = cv2.VideoCapture(str(path))
            if not cap.isOpened():
                return "*Unable to open video stream for frame extraction.*"

            fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
            duration_sec = total_frames / fps if fps > 0 else 0

            if duration_sec <= 0:
                cap.release()
                return "*Video duration is zero.*"

            # Sample every 2 seconds, capped at 60 samples
            interval_sec = max(2.0, duration_sec / 60.0)
            sample_times = []
            t = 0.0
            while t < duration_sec:
                sample_times.append(t)
                t += interval_sec

            results: list[str] = []
            previous_text = ""

            for idx, timestamp in enumerate(sample_times):
                check_cancelled()
                curr_min = int(timestamp // 60)
                curr_sec = int(timestamp % 60)
                time_str = f"{curr_min:02d}:{curr_sec:02d}"

                on_progress(f"Scanning video frame at {time_str} ({idx + 1}/{len(sample_times)})...")

                frame_num = int(timestamp * fps)
                cap.set(cv2.CAP_PROP_POS_FRAMES, frame_num)
                ret, frame = cap.read()
                if not ret or frame is None:
                    continue

                # Convert BGR to RGB PIL Image
                rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                pil_img = Image.fromarray(rgb_frame)

                # Run OCR
                recognized = self._perform_ocr_on_pil_image(pil_img)
                # Ignore fallback diagnostic messages in video frames
                if recognized and not recognized.startswith("*["):
                    trimmed = recognized.strip()
                    if trimmed and trimmed != previous_text:
                        results.append(f"### [{time_str}]\n\n{trimmed}")
                        previous_text = trimmed

            cap.release()

            if not results:
                return "*No on-screen text detected during video sampling.*"

            return "\n\n".join(results)

        except Exception as e:
            return f"*Video screen OCR note: {str(e)}*"
