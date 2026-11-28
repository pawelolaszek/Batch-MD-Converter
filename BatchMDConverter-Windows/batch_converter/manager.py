"""
ConversionManager - Folder scanner, queue coordinator, and background execution worker.
Replicates the functionality of macOS ConversionManager.swift.
"""

from __future__ import annotations

import os
import shutil
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, List

from PySide6.QtCore import QObject, Signal, QThread

from batch_converter.converter import FileConverter, FileCategory, ConversionError


@dataclass
class ConversionItem:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    source_path: Path = Path()
    target_md_path: Path = Path()
    category: str = FileCategory.UNSUPPORTED
    is_existing_md: bool = False
    status: str = "pending"  # pending, processing, completed, skipped, failed
    detailed_progress: str = "Pending"
    error_message: Optional[str] = None
    character_count: int = 0
    duration: float = 0.0

    @property
    def status_title(self) -> str:
        if self.status == "pending":
            return "Waiting"
        elif self.status == "processing":
            return "Processing"
        elif self.status == "completed":
            return "Done"
        elif self.status == "skipped":
            return f"Skipped: {self.error_message or 'Already exists'}"
        elif self.status == "failed":
            return f"Failed: {self.error_message or 'Unknown error'}"
        return self.status.capitalize()


class ConversionWorker(QThread):
    """Background worker thread for asynchronous batch conversion."""

    item_started = Signal(int, str)  # (index, filename)
    item_progress = Signal(int, str)  # (index, step_description)
    item_finished = Signal(int, object)  # (index, ConversionItem)
    overall_progress = Signal(int, int, float)  # (processed_count, total_count, percentage)
    batch_finished = Signal(int, int, int, int)  # (success, skipped, failed, total)

    def __init__(
        self,
        items: List[ConversionItem],
        overwrite_existing: bool,
        export_to_duplicate_folder: bool,
        parent=None,
    ):
        super().__init__(parent)
        self.items = items
        self.overwrite_existing = overwrite_existing
        self.export_to_duplicate_folder = export_to_duplicate_folder
        self._is_cancelled = False
        self.converter = FileConverter()

    def cancel(self):
        self._is_cancelled = True

    def is_cancelled(self) -> bool:
        return self._is_cancelled

    def run(self):
        total = len(self.items)
        success_count = 0
        skipped_count = 0
        failed_count = 0
        processed_count = 0

        for index, item in enumerate(self.items):
            if self._is_cancelled:
                break

            self.item_started.emit(index, item.source_path.name)
            item.status = "processing"
            item.detailed_progress = "Analyzing file..."
            start_time = time.time()

            # 1. Check if target exists and overwrite is disabled
            if item.target_md_path.exists() and not self.overwrite_existing:
                item.status = "skipped"
                item.detailed_progress = "Skipped (already exists)"
                item.error_message = "Target .md already exists"
                skipped_count += 1
                processed_count += 1
                self.item_finished.emit(index, item)
                self.overall_progress.emit(processed_count, total, processed_count / total)
                continue

            # 2. Ensure target directory exists
            try:
                item.target_md_path.parent.mkdir(parents=True, exist_ok=True)
            except Exception as e:
                item.status = "failed"
                item.error_message = f"Cannot create folder: {e}"
                item.detailed_progress = f"Error: {e}"
                failed_count += 1
                processed_count += 1
                self.item_finished.emit(index, item)
                self.overall_progress.emit(processed_count, total, processed_count / total)
                continue

            # 3. Handle existing MD file in duplicate folder mode
            if item.is_existing_md:
                self.item_progress.emit(index, "Copying to extract folder...")
                try:
                    shutil.copy2(item.source_path, item.target_md_path)
                    char_count = len(item.target_md_path.read_text(encoding="utf-8", errors="ignore"))
                    duration = time.time() - start_time
                    item.status = "completed"
                    item.character_count = char_count
                    item.duration = duration
                    item.detailed_progress = f"Copied to extract folder ({char_count:,} chars)"
                    success_count += 1
                except Exception as e:
                    item.status = "failed"
                    item.error_message = str(e)
                    item.detailed_progress = f"Error: {e}"
                    failed_count += 1

                processed_count += 1
                self.item_finished.emit(index, item)
                self.overall_progress.emit(processed_count, total, processed_count / total)
                continue

            # 4. Convert document, PDF, image, or video
            try:
                def on_progress(step: str):
                    self.item_progress.emit(index, step)

                md_content = self.converter.convert(
                    item.source_path,
                    on_progress=on_progress,
                    cancel_check=self.is_cancelled,
                )

                if self._is_cancelled:
                    break

                # Write Markdown file in UTF-8
                with open(item.target_md_path, "w", encoding="utf-8") as f:
                    f.write(md_content)

                duration = time.time() - start_time
                item.status = "completed"
                item.character_count = len(md_content)
                item.duration = duration
                dest_name = (
                    f"{item.target_md_path.name} (extract)"
                    if self.export_to_duplicate_folder
                    else item.target_md_path.name
                )
                item.detailed_progress = (
                    f"Saved {dest_name} ({len(md_content):,} chars, {duration:.1f}s)"
                )
                success_count += 1

            except Exception as e:
                item.status = "failed"
                item.error_message = str(e)
                item.detailed_progress = f"Error: {e}"
                failed_count += 1

            processed_count += 1
            self.item_finished.emit(index, item)
            self.overall_progress.emit(processed_count, total, processed_count / total)

        self.batch_finished.emit(success_count, skipped_count, failed_count, total)


class ConversionManager(QObject):
    """Central state manager for folder scanning, batch conversion, and progress tracking."""

    items_changed = Signal()
    scan_state_changed = Signal(bool)
    conversion_state_changed = Signal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.selected_folder: Optional[Path] = None
        self.export_to_duplicate_folder: bool = False
        self.add_custom_suffix: bool = False
        self.custom_suffix: str = "_converted"
        self.include_subfolders: bool = True
        self.overwrite_existing: bool = False

        self.process_documents: bool = True
        self.process_pdfs: bool = True
        self.process_images: bool = True
        self.process_videos: bool = True

        self.is_scanning: bool = False
        self.is_converting: bool = False
        self.items: List[ConversionItem] = []

        self.worker: Optional[ConversionWorker] = None

    @property
    def extract_folder(self) -> Optional[Path]:
        if not self.selected_folder:
            return None
        return self.selected_folder.parent / f"{self.selected_folder.name} MD extract"

    def relative_path(self, path: Path, base_path: Path) -> str:
        try:
            return str(path.resolve().relative_to(base_path.resolve()))
        except ValueError:
            return path.name

    def destination_md_path(self, file_path: Path, is_existing_md: bool) -> Path:
        suffix = (
            self.custom_suffix.strip()
            if self.add_custom_suffix and self.custom_suffix.strip()
            else ""
        )

        if self.export_to_duplicate_folder and self.extract_folder and self.selected_folder:
            rel = self.relative_path(file_path, self.selected_folder)
            target = self.extract_folder / rel
            if is_existing_md:
                return target
            else:
                base_name = target.stem
                new_file_name = f"{base_name}{suffix}.md"
                return target.parent / new_file_name
        else:
            if is_existing_md:
                return file_path
            else:
                base_name = file_path.stem
                new_file_name = f"{base_name}{suffix}.md"
                return file_path.parent / new_file_name

    def refresh_target_paths(self):
        if self.is_converting:
            return
        for item in self.items:
            item.target_md_path = self.destination_md_path(item.source_path, item.is_existing_md)
        self.items_changed.emit()

    def scan_folder(self):
        """Scans the selected folder recursively or flatly and populates self.items."""
        if not self.selected_folder or not self.selected_folder.exists():
            return

        self.is_scanning = True
        self.scan_state_changed.emit(True)

        discovered: List[ConversionItem] = []
        folder = self.selected_folder.resolve()

        # Ignore hidden folders / OS metadata dirs
        ignored_dir_names = {
            ".git", ".svn", "$recycle.bin", "system volume information",
            "node_modules", ".idea", ".vscode", "__pycache__"
        }

        if self.include_subfolders:
            walker = os.walk(folder)
        else:
            # Only top-level
            walker = [next(os.walk(folder))]

        for root_dir, dirs, files in walker:
            # In-place filter out ignored dirs
            dirs[:] = [d for d in dirs if not d.startswith(".") and d.lower() not in ignored_dir_names]

            root_path = Path(root_dir)
            for fname in files:
                if fname.startswith("."):
                    continue

                file_path = root_path / fname
                ext = file_path.suffix.lower().lstrip(".")
                is_md = ext in ("md", "markdown")

                # Handle Markdown files
                if is_md:
                    if self.export_to_duplicate_folder:
                        target = self.destination_md_path(file_path, is_existing_md=True)
                        discovered.append(
                            ConversionItem(
                                source_path=file_path,
                                target_md_path=target,
                                category=FileCategory.TEXT,
                                is_existing_md=True,
                            )
                        )
                    continue

                category = FileConverter.get_category(file_path)

                # Filter by active toggles
                if category == FileCategory.DOCUMENT and not self.process_documents:
                    continue
                if category == FileCategory.PDF and not self.process_pdfs:
                    continue
                if category == FileCategory.IMAGE and not self.process_images:
                    continue
                if category == FileCategory.VIDEO and not self.process_videos:
                    continue
                if category == FileCategory.TEXT and not self.process_documents:
                    continue
                if category == FileCategory.UNSUPPORTED:
                    continue

                target = self.destination_md_path(file_path, is_existing_md=False)
                discovered.append(
                    ConversionItem(
                        source_path=file_path,
                        target_md_path=target,
                        category=category,
                        is_existing_md=False,
                    )
                )

        self.items = discovered
        self.is_scanning = False
        self.scan_state_changed.emit(False)
        self.items_changed.emit()

    def start_conversion(
        self,
        on_item_started=None,
        on_item_progress=None,
        on_item_finished=None,
        on_overall_progress=None,
        on_batch_finished=None,
    ):
        if not self.items or self.is_converting:
            return

        self.is_converting = True
        self.conversion_state_changed.emit(True)

        self.worker = ConversionWorker(
            items=self.items,
            overwrite_existing=self.overwrite_existing,
            export_to_duplicate_folder=self.export_to_duplicate_folder,
        )

        if on_item_started:
            self.worker.item_started.connect(on_item_started)
        if on_item_progress:
            self.worker.item_progress.connect(on_item_progress)
        if on_item_finished:
            self.worker.item_finished.connect(on_item_finished)
        if on_overall_progress:
            self.worker.overall_progress.connect(on_overall_progress)

        def handle_finished(succ, skip, fail, tot):
            self.is_converting = False
            self.conversion_state_changed.emit(False)
            if on_batch_finished:
                on_batch_finished(succ, skip, fail, tot)

        self.worker.batch_finished.connect(handle_finished)
        self.worker.start()

    def cancel_conversion(self):
        if self.worker and self.is_converting:
            self.worker.cancel()
            self.is_converting = False
            self.conversion_state_changed.emit(False)
