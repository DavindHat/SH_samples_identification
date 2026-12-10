"""Табличные модели и экспорт результатов (CSV / XLSX)."""
from __future__ import annotations

from pathlib import Path

import pandas as pd
from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import QAbstractItemView, QHeaderView, QTableView
from PySide6.QtWidgets import QAbstractTableModel

from ..contracts.result import ScanResult
from .theme import WARN


def result_to_records(res: ScanResult) -> list[dict]:
    """Плоские строки зон для таблиц и экспорта."""
    rows = []
    for sm in res.samples:
        for z in sm.zones:
            rows.append({
                "Файл": Path(res.file).name,
                "Образец": sm.index,
                "Зона": z.id,
                "X, мм": round(z.x_mm, 3),
                "Y, мм": round(z.y_mm, 3),
                "Площадь, мм²": round(z.area_mm2, 4),
                "D экв., мм": round(z.d_eq_mm, 3),
                "Круглость": round(z.circularity, 3) if z.circularity is not None else "",
                "Макс. ширина, мм": round(z.max_width_mm, 3) if z.max_width_mm is not None else "",
                "Solidity": round(z.solidity, 3) if z.solidity is not None else "",
                "n событий": z.n_events,
                "Confidence": round(z.confidence, 2),
                "Флаги": "; ".join(z.flags),
            })
    return rows


def summary_records(res: ScanResult) -> list[dict]:
    rows = []
    for sm in res.samples:
        rows.append({
            "Файл": Path(res.file).name,
            "Образец": sm.index,
            "Центр, px": f"{sm.centroid_px[0]},{sm.centroid_px[1]}",
            "Наклон, °": sm.tilt_deg,
            "Площадь, мм²": sm.area_mm2,
            "Активная, мм²": sm.active_area_mm2,
            "Зон СВ": sm.n_zones,
            "Σ зон, мм²": sm.total_zone_area_mm2,
            "Доля зон": sm.zone_area_fraction,
            "Предупреждения": "; ".join(sm.warnings),
        })
    return rows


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


def export_csv(records: list[dict], path: str | Path) -> Path:
    p = Path(path)
    pd.DataFrame(records).to_csv(p, index=False, encoding="utf-8-sig")
    return p


def export_xlsx(records: list[dict], path: str | Path, sheet: str = "Зоны") -> Path:
    p = Path(path)
    with pd.ExcelWriter(p, engine="openpyxl") as xw:
        pd.DataFrame(records).to_excel(xw, sheet_name=sheet, index=False)
    return p


def export_xlsx_full(res: ScanResult, path: str | Path) -> Path:
    """XLSX с листами «Сводка», «Зоны» и метаданными."""
    p = Path(path)
    meta = pd.DataFrame(
        {
            "параметр": ["файл", "sha256", "мм/px", "источник масштаба",
                         "образцов", "зон", "проанализировано"],
            "значение": [res.file, res.sha256[:16], res.mm_per_px, res.scale_source,
                         res.n_samples, res.n_zones,
                         res.analyzed_at.isoformat(timespec="seconds")],
        }
    )
    with pd.ExcelWriter(p, engine="openpyxl") as xw:
        pd.DataFrame(summary_records(res)).to_excel(xw, sheet_name="Сводка", index=False)
        pd.DataFrame(result_to_records(res)).to_excel(xw, sheet_name="Зоны", index=False)
        meta.to_excel(xw, sheet_name="Метаданные", index=False)
    return p
