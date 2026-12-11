"""Индекс файлов результатов в папке вывода (data/results).

Журнал истории (queue.task) виден только тому процессу, который знает путь к
index_db. Если GUI и воркер запущены из разных рабочих папок, пути расходятся,
и GUI «не видит» готовые результаты, хотя файлы лежат в results-папке.

Этот модуль сканирует саму папку результатов: для каждого <stem>.json читает
ScanResult и возвращает строки, совместимые с вкладкой «История». Работает без
БД — по файловой системе.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from ..contracts.result import ScanResult

IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp")


def _result_jsons(results_dir: Path) -> list[Path]:
    if not results_dir.is_dir():
        return []
    return sorted(
        (p for p in results_dir.glob("*.json")),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )


def result_row_from_json(p: Path) -> dict | None:
    """Строка журнала из JSON-файла результата; None, если файл нечитаем."""
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        res = ScanResult.model_validate(data)
    except Exception:  # noqa: BLE001
        return None
    stem = p.stem
    overlay = p.with_name(f"{stem}_overlay.png")
    if not overlay.exists():
        # pipeline пишет overlay рядом с json; на случай ручного копирования — поиск по маске
        cand = list(p.parent.glob(f"{stem}*overlay*.png"))
        overlay = cand[0] if cand else None
    xlsx = p.with_name(f"{stem}_report.xlsx")
    mtime = datetime.fromtimestamp(p.stat().st_mtime)
    return {
        "task_id": f"file:{p.name}",
        "source": "files",
        "status": "done",
        "file": res.file or str(p),
        "out_dir": str(p.parent),
        "created_at": mtime.isoformat(timespec="seconds"),
        "finished_at": mtime.isoformat(timespec="seconds"),
        "n_samples": res.n_samples,
        "n_zones": res.n_zones,
        "mm_per_px": res.mm_per_px,
        "overlay_path": str(overlay) if overlay else "",
        "xlsx_path": str(xlsx) if xlsx.exists() else "",
        "error": "",
        "_result": res,  # не сериализуется; используется вкладкой «История»
    }


def list_result_files(results_dir: str | Path, limit: int = 300) -> list[dict]:
    """Последние результаты из папки (по времени файла), без БД."""
    rows: list[dict] = []
    for p in _result_jsons(Path(results_dir))[:limit]:
        row = result_row_from_json(p)
        if row is not None:
            rows.append(row)
    return rows


def find_scan_for_stem(stem: str, search_dirs: list[Path]) -> Path | None:
    """Найти исходный скан по имени базового файла в типичных папках."""
    for d in search_dirs:
        if not d.is_dir():
            continue
        for ext in IMAGE_EXTS:
            cand = d / f"{stem}{ext}"
            if cand.exists():
                return cand
    return None
