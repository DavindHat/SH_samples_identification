"""Фоновая генерация миниатюр (QRunnable) для галереи сканов."""
from __future__ import annotations

from PySide6.QtCore import QObject, QRunnable, Signal


class ThumbnailSignals(QObject):
    """Сигналы задачи (живут столько же, сколько сам ``QRunnable``)."""

    ready = Signal(str, str, object)  # cache_key, path, QPixmap | None


class ThumbnailTask(QRunnable):
    """Считает миниатюру файла в пуле потоков и отдаёт результат в UI-поток.

    ``autoDelete`` остаётся включённым: экземпляр задачи (и его ``signals``)
    удерживается ссылающимся на него объектом ``QThreadPool`` до завершения run().
    """

    def __init__(self, path: str, box: int, key: str):
        super().__init__()
        self.path = path
        self.box = box
        self.key = key
        self.signals = ThumbnailSignals()

    def run(self) -> None:  # вызывается в рабочем потоке
        from .thumbnails import thumbnail_pixmap

        try:
            pm = thumbnail_pixmap(self.path, self.box)
        except Exception:  # noqa: BLE001 — превью не должно ронять приложение
            pm = None
        self.signals.ready.emit(self.key, self.path, pm)
