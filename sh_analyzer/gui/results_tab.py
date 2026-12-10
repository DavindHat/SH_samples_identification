"""Вкладка результатов: просмотр overlay-изображения + таблицы зон/сводки."""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import pandas as pd
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QLabel,
    QScrollArea,
    QSplitter,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ..contracts.result import ScanResult
from .results import make_table_view, result_to_records, summary_records


def _bgr_to_qpixmap(img: np.ndarray) -> QPixmap:
    rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    h, w, ch = rgb.shape
    qimg = QImage(rgb.data, w, h, ch * w, QImage.Format.Format_RGB888).copy()
    return QPixmap.fromImage(qimg)


class ZoomLabel(QLabel):
    """Метка с зумом колесом мыши и панорамированием перетаскиванием."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumSize(300, 200)
        self._pixmap: QPixmap | None = None
        self._scale = 1.0
        self._drag_pos: tuple[float, float, int, int] | None = None

    def set_image(self, img: np.ndarray | None) -> None:
        if img is None:
            self.setText("Нет изображения")
            self._pixmap = None
            return
        self._pixmap = _bgr_to_qpixmap(img)
        self._fit_width()

    def _fit_width(self) -> None:
        if self._pixmap is None:
            return
        area = self.parent()
        w = area.width() - 24 if isinstance(area, QScrollArea) else self.width()
        self._scale = max(0.05, min(1.0, w / max(1, self._pixmap.width())))
        self._render()

    def _render(self) -> None:
        if self._pixmap is None:
            return
        size = self._pixmap.size() * self._scale
        self.setPixmap(self._pixmap.scaled(size, Qt.AspectRatioMode.KeepAspectRatio,
                                           Qt.TransformationMode.SmoothTransformation))

    def wheelEvent(self, event):  # noqa: N802
        if self._pixmap is None:
            return
        factor = 1.25 if event.angleDelta().y() > 0 else 0.8
        self._scale = max(0.05, min(8.0, self._scale * factor))
        self._render()
        event.accept()

    def mousePressEvent(self, event):  # noqa: N802
        if self._pixmap is not None and event.button() == Qt.MouseButton.LeftButton:
            scroll = self._scroll()
            if scroll:
                self._drag_pos = (event.globalPosition().x(), event.globalPosition().y(),
                                  scroll.horizontalScrollBar().value(),
                                  scroll.verticalScrollBar().value())
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):  # noqa: N802
        if self._drag_pos is not None:
            scroll = self._scroll()
            if scroll:
                dx = event.globalPosition().x() - self._drag_pos[0]
                dy = event.globalPosition().y() - self._drag_pos[1]
                scroll.horizontalScrollBar().setValue(int(self._drag_pos[2] - dx))
                scroll.verticalScrollBar().setValue(int(self._drag_pos[3] - dy))
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):  # noqa: N802
        self._drag_pos = None
        super().mouseReleaseEvent(event)

    def _scroll(self) -> QScrollArea | None:
        p = self.parent()
        while p is not None and not isinstance(p, QScrollArea):
            p = p.parent()
        return p


class ResultsTab(QWidget):
    """Просмотр результата анализа: overlay + таблицы «Зоны» и «Сводка по образцам»."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.result: ScanResult | None = None

        self.image_label = ZoomLabel()
        self.image_label.setText("Результатов пока нет.\nВыберите скан на вкладке «Анализ» "
                                 "или откройте запись из вкладки «История».")
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.image_label)

        self.zones_table = make_table_view(pd.DataFrame())
        self.summary_table = make_table_view(pd.DataFrame())
        tables = QTabWidget()
        tables.addTab(self.zones_table, "Зоны СВ")
        tables.addTab(self.summary_table, "Сводка по образцам")

        self.info_label = QLabel("")
        self.info_label.setProperty("dim", True)
        self.info_label.setWordWrap(True)

        right = QWidget()
        rlay = QVBoxLayout(right)
        rlay.setContentsMargins(0, 0, 0, 0)
        rlay.addWidget(self.info_label)
        rlay.addWidget(tables, 1)

        split = QSplitter(Qt.Orientation.Horizontal)
        split.addWidget(scroll)
        split.addWidget(right)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 2)

        lay = QVBoxLayout(self)
        lay.addWidget(split, 1)

    def show_result(self, res: ScanResult, overlay_path: str | Path | None = None) -> None:
        """Показать результат: overlay (или исходный скан) и таблицы зон/сводки."""
        self.result = res
        from .results import PandasModel

        self.zones_table.setModel(PandasModel(pd.DataFrame(result_to_records(res)),
                                              self.zones_table))
        self.summary_table.setModel(PandasModel(pd.DataFrame(summary_records(res)),
                                                self.summary_table))
        self.zones_table.resizeColumnsToContents()
        self.summary_table.resizeColumnsToContents()

        warnings = "; ".join(res.warnings) if res.warnings else "нет"
        self.info_label.setText(
            f"{Path(res.file).name}   ·   масштаб {res.mm_per_px:.6f} мм/px ({res.scale_source})"
            f"   ·   образцов: {res.n_samples}   ·   зон СВ: {res.n_zones}   ·   предупреждения: {warnings}"
        )

        img = None
        candidates = []
        if overlay_path:
            candidates.append(Path(overlay_path))
        if res.artifacts.get("overlay"):
            candidates.append(Path(res.artifacts["overlay"]))
        candidates.append(Path(res.file))
        for c in candidates:
            if c.exists():
                img = cv2.imdecode(np.fromfile(str(c), dtype=np.uint8), cv2.IMREAD_COLOR)
                if img is not None:
                    break
        self.image_label.set_image(img)
