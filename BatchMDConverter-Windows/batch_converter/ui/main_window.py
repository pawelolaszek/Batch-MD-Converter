"""
MainWindow - Main application window and user interface for Batch MD Converter.
Faithfully recreates the macOS ContentView.swift interface using PySide6 (Qt6).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Optional, List

from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QFont, QColor
from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QLineEdit,
    QCheckBox,
    QProgressBar,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QFileDialog,
    QFrame,
    QStackedWidget,
    QAbstractItemView,
)

from batch_converter.converter import FileCategory
from batch_converter.manager import ConversionManager, ConversionItem
from batch_converter.ui.preview_dialog import PreviewDialog, reveal_in_file_manager
from batch_converter.ui.styles import MODERN_STYLE


class MainWindow(QMainWindow):
    """Main window for Batch MD Converter."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Batch MD Converter")
        self.resize(1000, 720)
        self.setMinimumSize(920, 640)

        self.manager = ConversionManager()
        self.search_text = ""
        self.selected_category_filter: Optional[str] = None
        self.filter_buttons: dict[str, QPushButton] = {}

        self.setStyleSheet(MODERN_STYLE)

        self._init_ui()
        self._connect_signals()

    def _init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        self.main_layout = QVBoxLayout(central_widget)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(0)

        # 1. Header Section
        self._create_header_section()

        # 2. Toolbar & Options Section
        self._create_toolbar_section()

        # 3. Progress Section (hidden until needed)
        self._create_progress_section()

        # 4. Main Content Area (Stacked: Empty state vs Items Table)
        self._create_content_area()

    # MARK: - Header Section

    def _create_header_section(self):
        header = QFrame()
        header.setObjectName("headerContainer")
        h_layout = QHBoxLayout(header)
        h_layout.setContentsMargins(20, 14, 20, 14)
        h_layout.setSpacing(14)

        icon_label = QLabel("✨")
        icon_label.setStyleSheet("font-size: 26px;")
        h_layout.addWidget(icon_label)

        title_layout = QVBoxLayout()
        title_layout.setSpacing(3)

        title_label = QLabel("Batch MD Converter")
        title_label.setObjectName("headerTitle")
        title_layout.addWidget(title_label)

        sub_label = QLabel(
            "Recursively converts documents, PDFs, images (OCR), and videos (Speech + OCR) to Markdown."
        )
        sub_label.setObjectName("headerSubtitle")
        title_layout.addWidget(sub_label)

        h_layout.addLayout(title_layout, 1)

        # Quick reveal buttons
        self.btn_open_source = QPushButton("📁 Source Folder")
        self.btn_open_source.setVisible(False)
        self.btn_open_source.clicked.connect(self._open_source_folder)
        h_layout.addWidget(self.btn_open_source)

        self.btn_open_extract = QPushButton("📂 Extract Folder")
        self.btn_open_extract.setVisible(False)
        self.btn_open_extract.clicked.connect(self._open_extract_folder)
        h_layout.addWidget(self.btn_open_extract)

        self.main_layout.addWidget(header)

    # MARK: - Toolbar & Options

    def _create_toolbar_section(self):
        toolbar = QFrame()
        toolbar.setObjectName("toolbarContainer")
        t_layout = QVBoxLayout(toolbar)
        t_layout.setContentsMargins(20, 12, 20, 12)
        t_layout.setSpacing(10)

        # Row 1: Folder Picker Bar
        row1 = QHBoxLayout()
        row1.setSpacing(10)

        self.folder_display = QLabel("No folder selected")
        self.folder_display.setObjectName("folderPathBox")
        row1.addWidget(self.folder_display, 1)

        self.btn_choose_folder = QPushButton("📁 Choose Folder...")
        self.btn_choose_folder.clicked.connect(self._choose_folder)
        row1.addWidget(self.btn_choose_folder)

        self.btn_rescan = QPushButton("🔄 Rescan")
        self.btn_rescan.setEnabled(False)
        self.btn_rescan.clicked.connect(self._rescan_folder)
        row1.addWidget(self.btn_rescan)

        self.btn_convert = QPushButton("▶ Convert to MD")
        self.btn_convert.setObjectName("primaryButton")
        self.btn_convert.setEnabled(False)
        self.btn_convert.clicked.connect(self._toggle_conversion)
        row1.addWidget(self.btn_convert)

        t_layout.addLayout(row1)

        # Destination Mirror Banner (Extract Folder)
        self.banner_frame = QFrame()
        self.banner_frame.setObjectName("destinationBanner")
        self.banner_frame.setVisible(False)
        b_layout = QHBoxLayout(self.banner_frame)
        b_layout.setContentsMargins(10, 6, 10, 6)

        b_text_layout = QVBoxLayout()
        b_text_layout.setSpacing(2)
        b_title = QLabel("Destination: Separate duplicate folder structure (no source files overwritten)")
        b_title.setObjectName("bannerTitle")
        self.banner_path_label = QLabel("")
        self.banner_path_label.setObjectName("bannerSubtitle")
        b_text_layout.addWidget(b_title)
        b_text_layout.addWidget(self.banner_path_label)
        b_layout.addLayout(b_text_layout, 1)

        b_open_btn = QPushButton("Open in Explorer" if sys.platform == "win32" else "Open in Finder")
        b_open_btn.setStyleSheet("background: transparent; border: none; color: #60a5fa; text-decoration: underline;")
        b_open_btn.clicked.connect(self._open_extract_folder)
        b_layout.addWidget(b_open_btn)

        t_layout.addWidget(self.banner_frame)

        # Options Row 1: Core Toggles & Category filters
        row2 = QHBoxLayout()
        row2.setSpacing(14)

        self.chk_duplicate = QCheckBox("Create duplicate folder with suffix 'MD extract'")
        self.chk_duplicate.setToolTip(
            "Does not modify the source folder. Creates a mirror folder suffixed with 'MD extract' "
            "copying the whole folder structure with only MD files."
        )
        self.chk_duplicate.toggled.connect(self._on_duplicate_toggled)
        row2.addWidget(self.chk_duplicate)

        row2.addWidget(self._create_divider())

        self.chk_subfolders = QCheckBox("Include Subfolders")
        self.chk_subfolders.setChecked(True)
        self.chk_subfolders.toggled.connect(self._on_subfolders_toggled)
        row2.addWidget(self.chk_subfolders)

        self.chk_overwrite = QCheckBox("Overwrite Existing .md")
        self.chk_overwrite.toggled.connect(self._on_overwrite_toggled)
        row2.addWidget(self.chk_overwrite)

        row2.addWidget(self._create_divider())

        row2.addWidget(QLabel("Convert:"))

        self.chk_docs = QCheckBox("Docs")
        self.chk_docs.setChecked(True)
        self.chk_docs.toggled.connect(self._on_type_toggle)
        row2.addWidget(self.chk_docs)

        self.chk_pdfs = QCheckBox("PDFs")
        self.chk_pdfs.setChecked(True)
        self.chk_pdfs.toggled.connect(self._on_type_toggle)
        row2.addWidget(self.chk_pdfs)

        self.chk_images = QCheckBox("Images")
        self.chk_images.setChecked(True)
        self.chk_images.toggled.connect(self._on_type_toggle)
        row2.addWidget(self.chk_images)

        self.chk_videos = QCheckBox("Videos")
        self.chk_videos.setChecked(True)
        self.chk_videos.toggled.connect(self._on_type_toggle)
        row2.addWidget(self.chk_videos)

        row2.addStretch()
        t_layout.addLayout(row2)

        # Options Row 2: Custom Suffix
        row3 = QHBoxLayout()
        row3.setSpacing(10)

        self.chk_suffix = QCheckBox("Add filter suffix for search/cleanup:")
        self.chk_suffix.toggled.connect(self._on_suffix_toggled)
        row3.addWidget(self.chk_suffix)

        self.txt_suffix = QLineEdit("_converted")
        self.txt_suffix.setMaximumWidth(140)
        self.txt_suffix.setEnabled(False)
        self.txt_suffix.textChanged.connect(self._on_suffix_text_changed)
        row3.addWidget(self.txt_suffix)

        self.suffix_example_label = QLabel("Example: filename_converted.md")
        self.suffix_example_label.setStyleSheet("color: #888899; font-style: italic;")
        self.suffix_example_label.setVisible(False)
        row3.addWidget(self.suffix_example_label)

        row3.addStretch()
        t_layout.addLayout(row3)

        self.main_layout.addWidget(toolbar)

    # MARK: - Progress Section

    def _create_progress_section(self):
        self.progress_container = QFrame()
        self.progress_container.setObjectName("progressContainer")
        self.progress_container.setVisible(False)
        p_layout = QVBoxLayout(self.progress_container)
        p_layout.setContentsMargins(20, 12, 20, 12)
        p_layout.setSpacing(8)

        # Header: File Name & Step + Count
        p_top = QHBoxLayout()
        info_col = QVBoxLayout()
        info_col.setSpacing(2)

        self.progress_title = QLabel("Analyzing...")
        self.progress_title.setStyleSheet("font-size: 14px; font-weight: bold; color: #ffffff;")
        info_col.addWidget(self.progress_title)

        self.progress_step = QLabel("Please wait...")
        self.progress_step.setStyleSheet("font-size: 11px; color: #9a9ab0;")
        info_col.addWidget(self.progress_step)

        p_top.addLayout(info_col, 1)

        self.progress_ratio_label = QLabel("0 / 0 files (0%)")
        self.progress_ratio_label.setStyleSheet("font-family: Consolas, monospace; color: #a0a0b5; font-size: 13px;")
        p_top.addWidget(self.progress_ratio_label)

        p_layout.addLayout(p_top)

        # Linear Progress Bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        p_layout.addWidget(self.progress_bar)

        # Badges Row: Found, Converted, Skipped, Failed
        badges_row = QHBoxLayout()
        badges_row.setSpacing(12)

        self.badge_found = QLabel("Found: 0")
        self.badge_found.setProperty("class", "metricBadge")
        self.badge_found.setStyleSheet("color: #d0d0e0; font-weight: bold; padding: 3px 8px; background: #23232d; border-radius: 4px;")
        badges_row.addWidget(self.badge_found)

        self.badge_converted = QLabel("Converted: 0")
        self.badge_converted.setStyleSheet("color: #22c55e; font-weight: bold; padding: 3px 8px; background: #23232d; border-radius: 4px;")
        badges_row.addWidget(self.badge_converted)

        self.badge_skipped = QLabel("Skipped: 0")
        self.badge_skipped.setStyleSheet("color: #f97316; font-weight: bold; padding: 3px 8px; background: #23232d; border-radius: 4px;")
        badges_row.addWidget(self.badge_skipped)

        self.badge_failed = QLabel("Failed: 0")
        self.badge_failed.setStyleSheet("color: #ef4444; font-weight: bold; padding: 3px 8px; background: #23232d; border-radius: 4px;")
        badges_row.addWidget(self.badge_failed)

        badges_row.addStretch()
        p_layout.addLayout(badges_row)

        self.main_layout.addWidget(self.progress_container)

    # MARK: - Content Area

    def _create_content_area(self):
        self.content_stack = QStackedWidget()

        # Page 0: Empty Folder Placeholder
        self.page_empty_folder = self._create_empty_folder_view()
        self.content_stack.addWidget(self.page_empty_folder)

        # Page 1: Empty Items Placeholder (after scanning empty dir)
        self.page_empty_items = self._create_empty_items_view()
        self.content_stack.addWidget(self.page_empty_items)

        # Page 2: Items Table with Search & Filter
        self.page_table_container = self._create_table_view()
        self.content_stack.addWidget(self.page_table_container)

        self.main_layout.addWidget(self.content_stack, 1)

    def _create_empty_folder_view(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setAlignment(Qt.AlignCenter)
        layout.setSpacing(16)

        icon = QLabel("📂")
        icon.setStyleSheet("font-size: 64px; color: #555566;")
        layout.addWidget(icon, 0, Qt.AlignCenter)

        title = QLabel("Select a Folder to Begin")
        title.setStyleSheet("font-size: 20px; font-weight: 600; color: #ffffff;")
        layout.addWidget(title, 0, Qt.AlignCenter)

        desc = QLabel(
            "Choose a folder containing documents, PDFs, images, or videos.\n"
            "All files in the folder and its subfolders will be scanned and converted to Markdown files."
        )
        desc.setStyleSheet("color: #888899; font-size: 13px; line-height: 1.5;")
        desc.setAlignment(Qt.AlignCenter)
        layout.addWidget(desc, 0, Qt.AlignCenter)

        btn = QPushButton("📁 Select Folder...")
        btn.setObjectName("primaryButton")
        btn.setStyleSheet("padding: 10px 24px; font-size: 14px;")
        btn.clicked.connect(self._choose_folder)
        layout.addWidget(btn, 0, Qt.AlignCenter)

        return widget

    def _create_empty_items_view(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setAlignment(Qt.AlignCenter)
        layout.setSpacing(12)

        icon = QLabel("🔍")
        icon.setStyleSheet("font-size: 52px; color: #555566;")
        layout.addWidget(icon, 0, Qt.AlignCenter)

        title = QLabel("No Convertable Files Found")
        title.setStyleSheet("font-size: 16px; font-weight: 600; color: #ffffff;")
        layout.addWidget(title, 0, Qt.AlignCenter)

        desc = QLabel(
            "The selected folder does not contain any supported documents, PDFs, images, or videos,\n"
            "or all matching file categories are currently disabled."
        )
        desc.setStyleSheet("color: #888899; font-size: 12px;")
        desc.setAlignment(Qt.AlignCenter)
        layout.addWidget(desc, 0, Qt.AlignCenter)

        btn = QPushButton("🔄 Rescan Folder")
        btn.clicked.connect(self._rescan_folder)
        layout.addWidget(btn, 0, Qt.AlignCenter)

        return widget

    def _create_table_view(self) -> QWidget:
        widget = QWidget()
        v_layout = QVBoxLayout(widget)
        v_layout.setContentsMargins(0, 0, 0, 0)
        v_layout.setSpacing(0)

        # Filter & Search Header
        filter_bar = QFrame()
        filter_bar.setStyleSheet("background-color: #171720; padding: 8px 16px; border-bottom: 1px solid #282833;")
        fb_layout = QHBoxLayout(filter_bar)
        fb_layout.setContentsMargins(12, 6, 12, 6)

        # Search field
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("🔍 Search files...")
        self.search_edit.setMaximumWidth(280)
        self.search_edit.textChanged.connect(self._on_search_changed)
        fb_layout.addWidget(self.search_edit)

        fb_layout.addStretch()

        # Category Filter Pills
        pills = ["All", "Document", "PDF", "Image", "Video", "Text"]
        for pill in pills:
            btn = QPushButton(pill)
            btn.setProperty("class", "filterPill")
            if pill == "All":
                btn.setProperty("class", "filterPillActive")
            btn.clicked.connect(lambda checked=False, p=pill: self._on_filter_pill_clicked(p))
            fb_layout.addWidget(btn)
            self.filter_buttons[pill] = btn

        v_layout.addWidget(filter_bar)

        # Table Widget
        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["Type", "File Name", "Relative Path", "Status", "Actions"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)

        v_layout.addWidget(self.table, 1)

        return widget

    def _create_divider(self) -> QFrame:
        div = QFrame()
        div.setFrameShape(QFrame.VLine)
        div.setFrameShadow(QFrame.Sunken)
        div.setStyleSheet("color: #3b3b4f; max-width: 1px;")
        return div

    # MARK: - Signals & Events

    def _connect_signals(self):
        self.manager.items_changed.connect(self._refresh_ui_items)
        self.manager.conversion_state_changed.connect(self._on_conversion_state_changed)

    # MARK: - Folder Selection & Scanning

    def _choose_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Folder to Scan & Convert")
        if folder:
            self.manager.selected_folder = Path(folder)
            self.folder_display.setText(folder)
            self.btn_rescan.setEnabled(True)
            self.btn_open_source.setVisible(True)
            self._update_banner()
            self.manager.scan_folder()

    def _rescan_folder(self):
        self._update_banner()
        self.manager.scan_folder()

    def _update_banner(self):
        if self.manager.export_to_duplicate_folder and self.manager.extract_folder:
            self.banner_frame.setVisible(True)
            self.banner_path_label.setText(str(self.manager.extract_folder))
            self.btn_open_extract.setVisible(True)
        else:
            self.banner_frame.setVisible(False)
            self.btn_open_extract.setVisible(False)

    def _open_source_folder(self):
        if self.manager.selected_folder and self.manager.selected_folder.exists():
            reveal_in_file_manager(self.manager.selected_folder)

    def _open_extract_folder(self):
        if self.manager.extract_folder and self.manager.extract_folder.exists():
            reveal_in_file_manager(self.manager.extract_folder)

    # MARK: - Options Handlers

    def _on_duplicate_toggled(self, checked: bool):
        self.manager.export_to_duplicate_folder = checked
        self._update_banner()
        self.manager.scan_folder()

    def _on_subfolders_toggled(self, checked: bool):
        self.manager.include_subfolders = checked
        self.manager.scan_folder()

    def _on_overwrite_toggled(self, checked: bool):
        self.manager.overwrite_existing = checked

    def _on_type_toggle(self):
        self.manager.process_documents = self.chk_docs.isChecked()
        self.manager.process_pdfs = self.chk_pdfs.isChecked()
        self.manager.process_images = self.chk_images.isChecked()
        self.manager.process_videos = self.chk_videos.isChecked()
        self.manager.scan_folder()

    def _on_suffix_toggled(self, checked: bool):
        self.manager.add_custom_suffix = checked
        self.txt_suffix.setEnabled(checked)
        self.suffix_example_label.setVisible(checked)
        self._update_suffix_example()
        self.manager.refresh_target_paths()

    def _on_suffix_text_changed(self, text: str):
        self.manager.custom_suffix = text
        self._update_suffix_example()
        self.manager.refresh_target_paths()

    def _update_suffix_example(self):
        sfx = self.txt_suffix.text().strip() or "_converted"
        self.suffix_example_label.setText(f"Example: filename{sfx}.md")

    # MARK: - Search & Filters

    def _on_search_changed(self, text: str):
        self.search_text = text.lower()
        self._populate_table()

    def _on_filter_pill_clicked(self, category_name: str):
        for name, btn in self.filter_buttons.items():
            if name == category_name:
                btn.setProperty("class", "filterPillActive")
            else:
                btn.setProperty("class", "filterPill")
            btn.style().unpolish(btn)
            btn.style().polish(btn)

        self.selected_category_filter = None if category_name == "All" else category_name
        self._populate_table()

    # MARK: - Refresh UI & Table

    def _refresh_ui_items(self):
        total_items = len(self.manager.items)
        self.btn_convert.setEnabled(total_items > 0)

        if not self.manager.selected_folder:
            self.content_stack.setCurrentIndex(0)
        elif total_items == 0:
            self.content_stack.setCurrentIndex(1)
        else:
            self.content_stack.setCurrentIndex(2)
            self._populate_table()

        self._update_badges()

    def _populate_table(self):
        items = self.manager.items
        filtered: List[tuple[int, ConversionItem]] = []

        for original_idx, item in enumerate(items):
            # Category match
            if self.selected_category_filter and item.category != self.selected_category_filter:
                continue

            # Search match
            if self.search_text:
                source_name = item.source_path.name.lower()
                source_path = str(item.source_path).lower()
                if self.search_text not in source_name and self.search_text not in source_path:
                    continue

            filtered.append((original_idx, item))

        self.table.setRowCount(len(filtered))

        for row, (orig_idx, item) in enumerate(filtered):
            # Column 0: Category
            icon = FileCategory.ICONS.get(item.category, "📄")
            cat_text = f"{icon} {item.category}"
            if item.is_existing_md:
                cat_text = "📝 Existing MD"
            col0 = QTableWidgetItem(cat_text)
            self.table.setItem(row, 0, col0)

            # Column 1: File Names
            col1_text = f"{item.source_path.name}  →  {item.target_md_path.name}"
            col1 = QTableWidgetItem(col1_text)
            self.table.setItem(row, 1, col1)

            # Column 2: Relative Path
            rel_str = self.manager.relative_path(item.source_path, self.manager.selected_folder)
            col2 = QTableWidgetItem(rel_str)
            col2.setForeground(QColor("#9a9ab0"))
            self.table.setItem(row, 2, col2)

            # Column 3: Status
            status_text = self._get_status_display(item)
            col3 = QTableWidgetItem(status_text)
            self.table.setItem(row, 3, col3)

            # Column 4: Actions (Preview & Reveal)
            actions_widget = QWidget()
            a_layout = QHBoxLayout(actions_widget)
            a_layout.setContentsMargins(4, 2, 4, 2)
            a_layout.setSpacing(6)

            if item.status == "completed":
                preview_btn = QPushButton("👁")
                preview_btn.setToolTip("Preview Markdown")
                preview_btn.setFixedSize(28, 24)
                preview_btn.clicked.connect(lambda ch=False, it=item: self._show_preview(it))
                a_layout.addWidget(preview_btn)

            reveal_btn = QPushButton("📁")
            reveal_btn.setToolTip("Reveal in Explorer" if sys.platform == "win32" else "Reveal in Finder")
            reveal_btn.setFixedSize(28, 24)
            reveal_btn.clicked.connect(lambda ch=False, it=item: reveal_in_file_manager(
                it.target_md_path if it.target_md_path.exists() else it.source_path
            ))
            a_layout.addWidget(reveal_btn)

            self.table.setCellWidget(row, 4, actions_widget)

    def _get_status_display(self, item: ConversionItem) -> str:
        if item.status == "pending":
            return "⏳ Waiting"
        elif item.status == "processing":
            return f"⚙ {item.detailed_progress}"
        elif item.status == "completed":
            return f"✓ Done ({item.character_count:,} chars)"
        elif item.status == "skipped":
            return f"⏭ Skipped: {item.error_message or 'Exists'}"
        elif item.status == "failed":
            return f"❌ Failed: {item.error_message or 'Error'}"
        return item.status

    def _show_preview(self, item: ConversionItem):
        dialog = PreviewDialog(item, self)
        dialog.exec()

    # MARK: - Conversion Execution

    def _toggle_conversion(self):
        if self.manager.is_converting:
            self.manager.cancel_conversion()
        else:
            self.progress_container.setVisible(True)
            self.progress_bar.setValue(0)
            self.progress_title.setText("Starting Batch Conversion...")
            self.progress_step.setText("Initializing worker...")

            self.manager.start_conversion(
                on_item_started=self._on_item_started,
                on_item_progress=self._on_item_progress,
                on_item_finished=self._on_item_finished,
                on_overall_progress=self._on_overall_progress,
                on_batch_finished=self._on_batch_finished,
            )

    def _on_conversion_state_changed(self, is_converting: bool):
        if is_converting:
            self.btn_convert.setText("⏹ Cancel")
            self.btn_convert.setObjectName("cancelButton")
            self.btn_choose_folder.setEnabled(False)
            self.btn_rescan.setEnabled(False)
        else:
            self.btn_convert.setText("▶ Convert to MD")
            self.btn_convert.setObjectName("primaryButton")
            self.btn_choose_folder.setEnabled(True)
            self.btn_rescan.setEnabled(True)

        self.btn_convert.style().unpolish(self.btn_convert)
        self.btn_convert.style().polish(self.btn_convert)

    def _on_item_started(self, index: int, filename: str):
        self.progress_title.setText(f"Converting: {filename}")
        self._update_table_row_status(index)

    def _on_item_progress(self, index: int, step: str):
        self.progress_step.setText(step)
        self._update_table_row_status(index)

    def _on_item_finished(self, index: int, item: ConversionItem):
        self._update_table_row_status(index)
        self._update_badges()

    def _on_overall_progress(self, processed: int, total: int, pct: float):
        percent_int = int(pct * 100)
        self.progress_bar.setValue(percent_int)
        self.progress_ratio_label.setText(f"{processed} / {total} files ({percent_int}%)")

    def _on_batch_finished(self, success: int, skipped: int, failed: int, total: int):
        self.progress_title.setText("✓ Batch Conversion Complete")
        dest_text = (
            f"All Markdown files written to extract folder: {self.manager.extract_folder.name}"
            if self.manager.export_to_duplicate_folder and self.manager.extract_folder
            else "Finished processing all selected files."
        )
        self.progress_step.setText(dest_text)
        self._update_badges()
        self._populate_table()

    def _update_table_row_status(self, original_index: int):
        # Find row in table
        if original_index < len(self.manager.items):
            item = self.manager.items[original_index]
            for r in range(self.table.rowCount()):
                cell = self.table.item(r, 1)
                if cell and item.source_path.name in cell.text():
                    self.table.setItem(r, 3, QTableWidgetItem(self._get_status_display(item)))
                    break

    def _update_badges(self):
        items = self.manager.items
        found = len(items)
        converted = sum(1 for it in items if it.status == "completed")
        skipped = sum(1 for it in items if it.status == "skipped")
        failed = sum(1 for it in items if it.status == "failed")

        self.badge_found.setText(f"Found: {found}")
        self.badge_converted.setText(f"Converted: {converted}")
        self.badge_skipped.setText(f"Skipped: {skipped}")
        self.badge_failed.setText(f"Failed: {failed}")
