"""Табличные модели и экспорт результатов (CSV / XLSX).

Записи строк и базовый экспорт берутся из ``sh_analyzer.store.reports`` —
единого источника формата отчётов для pipeline, CLI и GUI. Здесь только
Qt-модели поверх pandas и расширенный XLSX-отчёт с листом метаданных.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
from PySide6.QtCore import QAbstractTableModel, Qt
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import QAbstractItemView, QHeaderView, QTableView

from ..contracts.result import ScanResult
from ..store.reports import export_csv, export_xlsx, sample_records, zone_records
from .theme import WARN

__all__ = [
    "PandasModel",
    "export_csv",
    "export_xlsx_full",
    "make_table_view",
    "result_to_records",
    "summary_records",
]


def result_to_records(res: ScanResult) -> list[dict]:
    """Плоские строки зон для таблиц и экспорта (алиас store.reports.zone_records)."""
    return zone_records(res)


def summary_records(res: ScanResult) -> list[dict]:
    """Сводка по образцам (алиас store.reports.sample_records)."""
    return sample_records(res)


class PandasModel(QAbstractTableModel):
    """Read-only модель поверх DataFrame."""

    def __init__(self, df: pd.DataFrame, parent=None):
        super().__init__(parent)
        self._df = df if len(df) else pd.DataFrame(columns=["—"])

    def rowCount(self, parent=None):  # noqa: N802
        return len(self._df)

    def columnCount(self, parent=None):  # noqa: N802
        return len(self._df.columns)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.EditRole):
            v = self._df.iat[index.row(), index.column()]
            return "" if pd.isna(v) else str(v)
        if role == Qt.ItemDataRole.ForegroundRole:
            col = self._df.columns[index.column()]
            if col == "Флаги" and self._df.iat[index.row(), index.column()]:
                return QBrush(QColor(WARN))
        return None

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):  # noqa: N802
        if role != Qt.ItemDataRole.DisplayRole:
            return None
        if orientation == Qt.Orientation.Horizontal:
            return str(self._df.columns[section])
        return str(section + 1)


def make_table_view(df: pd.DataFrame) -> QTableView:
    tv = QTableView()
    model = PandasModel(df, tv)
    tv.setModel(model)
    tv.setAlternatingRowColors(True)
    tv.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    tv.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    tv.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    tv.verticalHeader().setVisible(False)
    tv.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    tv.horizontalHeader().setStretchLastSection(True)
    return tv


def export_xlsx_full(res: ScanResult, path: str | Path) -> Path:
    """Полный XLSX-отчёт (лист «Сводка», «Зоны», «Метаданные»).

    Алиас ``store.reports.export_xlsx`` — единая реализация для pipeline/CLI/GUI.
    """
    return export_xlsx(res, path)
