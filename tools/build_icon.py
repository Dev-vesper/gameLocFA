from __future__ import annotations

import os
from io import BytesIO
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image
from PySide6.QtCore import QByteArray, QBuffer, QIODevice, QSize, Qt
from PySide6.QtGui import QGuiApplication, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer


ROOT = Path(__file__).resolve().parent.parent
SVG_PATH = ROOT / "assets" / "GameLocStudio.svg"
ICO_PATH = ROOT / "assets" / "GameLocStudio.ico"
SIZES = (16, 24, 32, 48, 64, 128, 256)


def render_icon(size: int, renderer: QSvgRenderer) -> Image.Image:
    image = QImage(QSize(size, size), QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    renderer.render(painter)
    painter.end()

    encoded = QByteArray()
    buffer = QBuffer(encoded)
    if not buffer.open(QIODevice.OpenModeFlag.WriteOnly):
        raise OSError("Could not open an in-memory image buffer.")
    if not image.save(buffer, "PNG"):
        raise OSError("Could not render the SVG to PNG.")
    buffer.close()
    return Image.open(BytesIO(bytes(encoded))).convert("RGBA")


def main() -> None:
    app = QGuiApplication([])
    renderer = QSvgRenderer(str(SVG_PATH))
    if not renderer.isValid():
        raise ValueError(f"Invalid SVG icon: {SVG_PATH}")

    largest = render_icon(max(SIZES), renderer)
    largest.save(ICO_PATH, format="ICO", sizes=[(size, size) for size in SIZES])
    print(f"Created {ICO_PATH}")
    app.quit()


if __name__ == "__main__":
    main()
