"""
Batch MD Converter - Windows & Cross-Platform Desktop Entry Point.
"""

from __future__ import annotations

import sys
from pathlib import Path

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from batch_converter.ui.main_window import MainWindow


def main():
    # Enable high-DPI scaling
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    app = QApplication(sys.argv)
    app.setApplicationName("Batch MD Converter")
    app.setOrganizationName("BatchMDConverter")

    window = MainWindow()

    # Optional: pass folder as CLI argument
    if len(sys.argv) > 1:
        initial_folder = Path(sys.argv[1])
        if initial_folder.exists() and initial_folder.is_dir():
            window.manager.selected_folder = initial_folder
            window.folder_display.setText(str(initial_folder))
            window.btn_rescan.setEnabled(True)
            window.btn_open_source.setVisible(True)
            window._update_banner()
            window.manager.scan_folder()

    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
