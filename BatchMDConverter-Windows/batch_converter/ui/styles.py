"""
UI Stylesheet and Theme Definitions.
Modern Fluent / Native design system for Windows and cross-platform desktop.
"""

MODERN_STYLE = """
/* Global Window & Font */
QMainWindow, QDialog {
    background-color: #1e1e24;
    color: #f0f0f5;
    font-family: "Segoe UI", "SF Pro Text", -apple-system, system-ui, sans-serif;
    font-size: 13px;
}

QWidget {
    color: #e0e0e8;
    font-family: "Segoe UI", "SF Pro Text", -apple-system, system-ui, sans-serif;
}

/* Header Section */
#headerContainer {
    background-color: #16161a;
    border-bottom: 1px solid #2a2a35;
    padding: 10px 16px;
}

#headerTitle {
    font-size: 18px;
    font-weight: 700;
    color: #ffffff;
}

#headerSubtitle {
    font-size: 12px;
    color: #9a9ab0;
}

/* Toolbar Controls */
#toolbarContainer {
    background-color: #23232b;
    border-bottom: 1px solid #2e2e3a;
    padding: 12px 16px;
}

#folderPathBox {
    background-color: #18181f;
    border: 1px solid #363645;
    border-radius: 6px;
    padding: 6px 10px;
    color: #d0d0e0;
    font-family: "Consolas", "Courier New", monospace;
    font-size: 12px;
}

/* Buttons */
QPushButton {
    background-color: #2e2e3c;
    border: 1px solid #424255;
    border-radius: 6px;
    padding: 6px 14px;
    color: #f0f0f5;
    font-weight: 500;
}

QPushButton:hover {
    background-color: #3b3b4d;
    border-color: #55556d;
}

QPushButton:pressed {
    background-color: #272733;
}

QPushButton:disabled {
    background-color: #1c1c24;
    border-color: #282833;
    color: #666677;
}

/* Primary Action Button (Convert) */
QPushButton#primaryButton {
    background-color: #2563eb;
    border: 1px solid #3b82f6;
    color: #ffffff;
    font-weight: 600;
}

QPushButton#primaryButton:hover {
    background-color: #1d4ed8;
    border-color: #60a5fa;
}

QPushButton#primaryButton:pressed {
    background-color: #1e40af;
}

QPushButton#primaryButton:disabled {
    background-color: #1e3a5f;
    border-color: #28476f;
    color: #7b9cc4;
}

/* Danger / Cancel Button */
QPushButton#cancelButton {
    background-color: #dc2626;
    border: 1px solid #ef4444;
    color: #ffffff;
    font-weight: 600;
}

QPushButton#cancelButton:hover {
    background-color: #b91c1c;
}

/* Destination Banner */
#destinationBanner {
    background-color: #152742;
    border: 1px solid #1e3a8a;
    border-radius: 6px;
    padding: 8px 12px;
}

#bannerTitle {
    color: #60a5fa;
    font-weight: 600;
    font-size: 12px;
}

#bannerSubtitle {
    color: #93c5fd;
    font-family: "Consolas", monospace;
    font-size: 11px;
}

/* Toggles & Checkboxes */
QCheckBox {
    spacing: 7px;
    color: #d0d0e0;
}

QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border: 1px solid #4a4a5e;
    border-radius: 4px;
    background-color: #18181f;
}

QCheckBox::indicator:hover {
    border-color: #3b82f6;
}

QCheckBox::indicator:checked {
    background-color: #2563eb;
    border-color: #3b82f6;
    image: none;
}

/* Text Fields */
QLineEdit {
    background-color: #18181f;
    border: 1px solid #3a3a4c;
    border-radius: 6px;
    padding: 5px 10px;
    color: #ffffff;
}

QLineEdit:focus {
    border-color: #3b82f6;
}

/* Progress Section */
#progressContainer {
    background-color: #18181f;
    border-bottom: 1px solid #2e2e3a;
    padding: 12px 16px;
}

QProgressBar {
    border: 1px solid #363645;
    border-radius: 4px;
    background-color: #23232b;
    height: 8px;
    text-align: center;
}

QProgressBar::chunk {
    background-color: #3b82f6;
    border-radius: 3px;
}

/* Metric Badges */
.metricBadge {
    background-color: #242430;
    border: 1px solid #363645;
    border-radius: 4px;
    padding: 4px 8px;
    font-size: 12px;
}

/* Filter Pills */
QPushButton.filterPill {
    background-color: #242430;
    border: 1px solid #363645;
    border-radius: 12px;
    padding: 3px 12px;
    font-size: 12px;
}

QPushButton.filterPill:hover {
    background-color: #303040;
}

QPushButton.filterPillActive {
    background-color: #2563eb;
    border: 1px solid #3b82f6;
    border-radius: 12px;
    padding: 3px 12px;
    color: #ffffff;
    font-size: 12px;
    font-weight: 600;
}

/* File Items Table / List */
QTableWidget {
    background-color: #18181f;
    alternate-background-color: #1e1e26;
    border: none;
    gridline-color: #272733;
    selection-background-color: #2e3a50;
    selection-color: #ffffff;
}

QTableWidget::item {
    padding: 8px 10px;
    border-bottom: 1px solid #23232d;
}

QHeaderView::section {
    background-color: #15151c;
    border: none;
    border-bottom: 1px solid #2e2e3c;
    padding: 6px 10px;
    font-weight: 600;
    color: #a0a0b5;
    font-size: 12px;
}

/* Scrollbars */
QScrollBar:vertical {
    border: none;
    background: #18181f;
    width: 10px;
    margin: 0px;
}

QScrollBar::handle:vertical {
    background: #363648;
    min-height: 25px;
    border-radius: 5px;
}

QScrollBar::handle:vertical:hover {
    background: #4a4a60;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

/* Preview Dialog */
QTextEdit#markdownPreviewText {
    background-color: #141419;
    color: #e2e8f0;
    border: 1px solid #282833;
    border-radius: 6px;
    font-family: "Consolas", "Courier New", monospace;
    font-size: 13px;
    padding: 12px;
    line-height: 1.5;
}
"""
