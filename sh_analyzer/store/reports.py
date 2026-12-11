"""Экспорт результатов анализа в CSV / XLSX (используется pipeline, CLI и GUI).

CSV пишется в кодировке utf-8-sig — Excel на Windows корректно открывает кириллицу.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from ..contracts.result import ScanResult


def zone_records(res: ScanResult) -> list[dict]:
    """Плоские строки зон СВ для таблиц и экспорта."""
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
                "Макс. ширина, мм": (round(z.max_width_mm, 3)
                                     if z.max_width_mm is not None else ""),
                "Solidity": round(z.solidity, 3) if z.solidity is not None else "",
                "n событий": z.n_events,
                "Confidence": round(z.confidence, 2),
                "Флаги": "; ".join(z.flags),
            })
    return rows


def sample_records(res: ScanResult) -> list[dict]:
    """Строки сводки по образцам."""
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


def export_csv(records: list[dict], path: str | Path) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(records).to_csv(p, index=False, encoding="utf-8-sig")
    return p


def export_xlsx(res: ScanResult, path: str | Path) -> Path:
    """XLSX с листами «Сводка», «Зоны» и «Метаданные»."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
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
        pd.DataFrame(sample_records(res)).to_excel(xw, sheet_name="Сводка", index=False)
        pd.DataFrame(zone_records(res)).to_excel(xw, sheet_name="Зоны", index=False)
        meta.to_excel(xw, sheet_name="Метаданные", index=False)
    return p
