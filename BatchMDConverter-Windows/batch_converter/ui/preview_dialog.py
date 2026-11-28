"""
PreviewDialog - Modal viewer for inspecting converted Markdown files.
Matches the functionality and layout of macOS MarkdownPreviewView.swift.
"""

from __future__ import annotations

import os
import sys
import subprocess
from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QClipboard, QFont, QGuiApplication
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTextEdit,
    QFrame,
)

from batch_converter.manager import ConversionItem


def reveal_in_file_manager(path: Path | str):
    """Cross-platform file manager reveal."""
    p = str(Path(path).resolve())
    if sys.platform == "win32":
        # Windows Explorer
        os.system(f'explorer /select,"{p}"')
    elif sys.platform == "darwin":
        # macOS Finder
        subprocess.run(["open", "-R", p], check=False)
    else:
        # Linux
        parent = str(Path(p).parent)
        subprocess.run(["xdg-open", parent], check=False)


class PreviewDialog(QDialog):
    """Dialog showing the Markdown text of a converted file."""

    def __init__(self, item: ConversionItem, parent=None):
        super().__init__(parent)
        self.item = item
        self.setWindowTitle(f"Preview: {item.target_md_path.name}")
        self.setMinimumSize(750, 520)
        self.resize(850, 600)

        self._setup_ui()
        self._load_content()

    def _setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Header Bar
        header = QFrame()
        header.setStyleSheet("background-color: #16161a; padding: 12px 16px; border-bottom: 1px solid #2a2a35;")
        h_layout = QHBoxLayout(header)
        h_layout.setContentsMargins(12, 10, 12, 10)

        # Title info
        info_layout = QVBoxLayout()
        info_layout.setSpacing(3)

        self.title_label = QLabel(self.item.target_md_path.name)
        self.title_label.setStyleSheet("font-size: 15px; font-weight: bold; color: #ffffff;")
        self.path_label = QLabel(str(self.item.target_md_path))
        self.path_label.setStyleSheet("font-size: 11px; color: #9a9ab0;")

        info_layout.addWidget(self.title_label)
        info_layout.addWidget(self.path_label)
        h_layout.addLayout(info_layout, 1)

        # Buttons: Copy, Reveal, Done
        self.copy_btn = QPushButton("📋 Copy")
        self.copy_btn.clicked.connect(self._copy_to_clipboard)

        self.reveal_btn = QPushButton("📁 Reveal in Explorer" if sys.platform == "win32" else "📁 Reveal")
        self.reveal_btn.clicked.connect(self._reveal)

        self.done_btn = QPushButton("Done")
        self.done_btn.setDefault(True)
        self.done_btn.clicked.connect(self.accept)

        h_layout.addWidget(self.copy_btn)
        h_layout.addWidget(self.reveal_btn)
        h_layout.addWidget(self.done_btn)

        main_layout.addWidget(header)

        # Content Area
        self.text_edit = QTextEdit()
        self.text_edit.setObjectName("markdownPreviewText")
        self.text_edit.setReadOnly(True)
        font = QFont("Consolas" if sys.platform == "win32" else "Menlo", 11)
        font.setStyleHint(QFont.Monospace)
        self.text_edit.setFont(font)

        main_layout.addWidget(self.text_edit, 1)

    def _load_content(self):
        target = self.item.target_md_path
        if target.exists():
            try:
                content = target.read_text(encoding="utf-8", errors="replace")
                self.text_edit.setPlainText(content)
            except Exception as e:
                self.text_edit.setPlainText(f"*[Error reading file: {e}]*")
        else:
            self.text_edit.setPlainText("*[Markdown file not found on disk]*")

    def _copy_to_clipboard(self):
        clipboard = QGuiApplication.clipboard()
        clipboard.setText(self.text_edit.toPlainText(), QClipboard.Clipboard)
        self.copy_btn.setText("✓ Copied!")
        QTimer.singleShot(2000, lambda: self.copy_btn.setText("📋 Copy"))

    def _reveal(self):
        target = self.item.target_md_path if self.item.target_md_path.exists() else self.item.source_path
        reveal_in_file_manager(target)
