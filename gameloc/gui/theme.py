from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QVBoxLayout, QWidget


APP_STYLESHEET = """
QWidget {
    background-color: #111412;
    color: #e2e7e3;
    font-size: 10pt;
}
QWidget#mainFrame {
    background-color: #111412;
}
QMenuBar, QMenu {
    background-color: #171b19;
    color: #e2e7e3;
}
QMenuBar::item, QMenu::item {
    padding: 7px 12px;
    background-color: transparent;
}
QMenuBar::item:selected, QMenu::item:selected {
    background-color: #29352d;
    color: #c4d2c8;
}
QTabWidget::pane {
    border: none;
    background-color: #111412;
}
QTabBar::tab {
    background-color: #191e1b;
    color: #a7b0aa;
    padding: 11px 16px;
    margin-right: 4px;
    border: none;
}
QTabBar::tab:selected {
    background-color: #29352d;
    color: #c4d2c8;
}
QTabBar::tab:hover:!selected {
    background-color: #222925;
    color: #e2e7e3;
}
QPushButton {
    background-color: #222825;
    color: #e2e7e3;
    border: none;
    padding: 9px 14px;
}
QPushButton:hover {
    background-color: #303833;
}
QPushButton:pressed {
    background-color: #39443d;
}
QPushButton:focus {
    background-color: #303833;
}
QPushButton:disabled {
    background-color: #191e1b;
    color: #737d76;
}
QPushButton[variant="primary"] {
    background-color: #536d5b;
    color: #f0f4f1;
}
QPushButton[variant="primary"]:hover {
    background-color: #647f6c;
}
QPushButton[variant="primary"]:pressed {
    background-color: #435b4b;
}
QPushButton[variant="danger"] {
    background-color: #563d3f;
    color: #f1e7e7;
}
QPushButton[variant="danger"]:hover {
    background-color: #69494b;
}
QLineEdit, QPlainTextEdit, QSpinBox, QComboBox {
    background-color: #191e1b;
    color: #e2e7e3;
    selection-background-color: #526b59;
    selection-color: #f4f7f5;
    border: none;
    padding: 7px 9px;
}
QLineEdit:focus, QPlainTextEdit:focus, QSpinBox:focus, QComboBox:focus {
    background-color: #202722;
}
QComboBox::drop-down, QSpinBox::up-button, QSpinBox::down-button {
    border: none;
    background-color: #222825;
    width: 22px;
}
QComboBox QAbstractItemView {
    background-color: #191e1b;
    color: #e2e7e3;
    selection-background-color: #35483a;
    border: none;
}
QTableView, QTableWidget {
    background-color: #151917;
    alternate-background-color: #191e1b;
    color: #dce2dd;
    selection-background-color: #34483a;
    selection-color: #f0f4f1;
    gridline-color: transparent;
    border: none;
}
QTableView::item, QTableWidget::item {
    padding: 6px;
    border: none;
}
QTableView::item:hover, QTableWidget::item:hover {
    background-color: #242d27;
}
QHeaderView::section, QTableCornerButton::section {
    background-color: #1d231f;
    color: #aeb8b1;
    padding: 8px;
    border: none;
}
QCheckBox {
    spacing: 8px;
}
QCheckBox::indicator {
    width: 16px;
    height: 16px;
    background-color: #252c27;
    border: none;
}
QCheckBox::indicator:checked {
    background-color: #718b78;
}
QProgressBar {
    background-color: #1a201c;
    color: #dce2dd;
    border: none;
    text-align: center;
    height: 12px;
}
QProgressBar::chunk {
    background-color: #718b78;
    border: none;
}
QGroupBox {
    background-color: #151917;
    color: #c6d0c9;
    border: none;
    margin-top: 12px;
    padding-top: 8px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 5px;
}
QSplitter::handle {
    background-color: #1b201c;
    border: none;
}
QScrollBar:vertical {
    background-color: #111412;
    width: 10px;
    margin: 0;
    border: none;
}
QScrollBar:horizontal {
    background-color: #111412;
    height: 10px;
    margin: 0;
    border: none;
}
QScrollBar::handle:vertical, QScrollBar::handle:horizontal {
    background-color: #343d37;
    min-width: 24px;
    min-height: 24px;
    border: none;
}
QScrollBar::handle:vertical:hover, QScrollBar::handle:horizontal:hover {
    background-color: #4a5a4f;
}
QScrollBar::add-line, QScrollBar::sub-line {
    width: 0;
    height: 0;
    border: none;
}
QToolTip {
    background-color: #252c27;
    color: #edf1ee;
    padding: 6px;
    border: none;
}
QStatusBar {
    background-color: #151917;
    color: #9da8a0;
    padding: 5px 10px;
    border: none;
}
"""


class CornerFrame(QWidget):
    """Frame the workspace with only four L-shaped corner marks."""

    def __init__(self, content, parent=None):
        super().__init__(parent)
        self.setObjectName("mainFrame")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(0)
        layout.addWidget(content)

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setPen(QPen(QColor("#596a5d"), 1.5))
        inset, length = 7, 22
        left, top = inset, inset
        right, bottom = self.width() - inset - 1, self.height() - inset - 1
        painter.drawLine(left, top, left + length, top)
        painter.drawLine(left, top, left, top + length)
        painter.drawLine(right - length, top, right, top)
        painter.drawLine(right, top, right, top + length)
        painter.drawLine(left, bottom - length, left, bottom)
        painter.drawLine(left, bottom, left + length, bottom)
        painter.drawLine(right - length, bottom, right, bottom)
        painter.drawLine(right, bottom - length, right, bottom)
        painter.end()


def apply_theme(app):
    app.setStyle("Fusion")
    app.setStyleSheet(APP_STYLESHEET)
