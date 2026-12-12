"""Run slow work (scan, search, build) off the GUI thread."""
import traceback

from PySide6.QtCore import QThread, Signal


class Task(QThread):
    progress = Signal(int, int)
    done = Signal(object)
    failed = Signal(str)

    def __init__(self, fn, parent=None):
        super().__init__(parent)
        self.fn = fn

    def run(self):
        try:
            self.done.emit(self.fn(lambda i, n: self.progress.emit(i, n)))
        except Exception:
            self.failed.emit(traceback.format_exc())
