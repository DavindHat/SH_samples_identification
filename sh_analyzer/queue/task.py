"""Задача анализа скана для Huey + журнал истории (SQLite).

GUI добавляет задачи через enqueue_scan(); отдельный процесс воркера
(`huey_consumer sh_analyzer.queue.task.huey`) выполняет их и пишет результат
в JSON + в таблицу истории `jobs` (SH_INDEX_DB или data/index.db).
"""
from __future__ import annotations

import json
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path

from huey import crontab  # noqa: F401  (используется потребителем)

from ..contracts.config import Config
from ..logging_conf import get_logger
from ..settings import get_settings
from .app import get_huey

logger = get_logger(__name__)

huey = get_huey()

STATUS_QUEUED = "queued"
STATUS_DONE = "done"
STATUS_ERROR = "error"

_HISTORY_DDL = """
CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id TEXT UNIQUE,
    file TEXT NOT NULL,
    out_dir TEXT,
    config_path TEXT,
    status TEXT NOT NULL,
    n_samples INTEGER,
    n_zones INTEGER,
    mm_per_px REAL,
    result_json TEXT,
    overlay_path TEXT,
    error TEXT,
    created_at TEXT NOT NULL,
    finished_at TEXT
);
"""


def _db_path() -> Path:
    return Path(get_settings().index_db)


def _connect() -> sqlite3.Connection:
    p = _db_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(p), timeout=15.0)
    con.row_factory = sqlite3.Row
    con.execute(_HISTORY_DDL)
    return con


def history_add(task_id: str, file: str, out_dir: str, config_path: str | None) -> None:
    with _connect() as con:
        con.execute(
            "INSERT OR REPLACE INTO jobs (task_id, file, out_dir, config_path, status, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (task_id, str(file), str(out_dir), config_path, STATUS_QUEUED,
             datetime.now(timezone.utc).isoformat(timespec="seconds")),
        )


def history_finish(task_id: str, status: str, *, result=None, error: str | None = None) -> None:
    n_samples = n_zones = None
    mm_per_px = None
    result_json = None
    overlay_path = None
    if result is not None:
        n_samples = result.n_samples
        n_zones = result.n_zones
        mm_per_px = result.mm_per_px
        result_json = result.model_dump_json()
        overlay_path = result.artifacts.get("overlay")
    with _connect() as con:
        con.execute(
            "UPDATE jobs SET status=?, n_samples=?, n_zones=?, mm_per_px=?, result_json=?,"
            " overlay_path=?, error=?, finished_at=? WHERE task_id=?",
            (status, n_samples, n_zones, mm_per_px, result_json, overlay_path, error,
             datetime.now(timezone.utc).isoformat(timespec="seconds"), task_id),
        )


def list_history(limit: int = 200) -> list[dict]:
    """Последние задачи из журнала истории (для вкладки «История»)."""
    try:
        with _connect() as con:
            rows = con.execute(
                "SELECT * FROM jobs ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(r) for r in rows]
    except sqlite3.Error:
        return []


def get_history_row(task_id: str) -> dict | None:
    try:
        with _connect() as con:
            row = con.execute("SELECT * FROM jobs WHERE task_id=?", (task_id,)).fetchone()
        return dict(row) if row else None
    except sqlite3.Error:
        return None


def clear_history() -> int:
    """Удалить все записи журнала (файлы результатов не трогаются). Возвращает число."""
    with _connect() as con:
        n = con.execute("DELETE FROM jobs").rowcount
    logger.info("Журнал истории очищен (%d записей)", n)
    return n


def queue_counts() -> dict:
    """Приблизительная статистика очереди для статус-бара."""
    counts = {"queued": 0, "done": 0, "error": 0}
    try:
        with _connect() as con:
            for r in con.execute("SELECT status, COUNT(*) c FROM jobs GROUP BY status"):
                counts[r["status"]] = r["c"]
    except sqlite3.Error:
        pass
    return counts


def enqueue_scan(path: str | Path, cfg: Config | None = None,
                 out_dir: str | Path | None = None,
                 config_path: str | Path | None = None) -> str:
    """Поставить скан в очередь Huey. Возвращает task_id."""
    s = get_settings()
    out = Path(out_dir) if out_dir else s.results_dir
    cp = str(config_path) if config_path else (str(s.config_path) if Path(s.config_path).exists() else None)
    cfg_dict = (cfg or Config()).model_dump()
    task = analyze_task(str(path), cfg_dict, str(out), cp)
    history_add(task.id, str(path), str(out), cp)
    logger.info("Задача %s поставлена в очередь: %s", task.id, path)
    return task.id


@huey.task(name="analyze_scan")
def analyze_task(path: str, cfg_dict: dict, out_dir: str, config_path: str | None) -> dict:
    """Тело задачи: выполняется воркером Huey.

    `from .task import ...` в consumer-процессе гарантирует, что к моменту
    вызова декоратора атрибут функции уже существует; getattr — страховка.
    """
    t0 = time.perf_counter()
    task_id = getattr(analyze_task, "id", "") or ""
    try:
        from ..pipeline import analyze_scan

        cfg = Config.model_validate(cfg_dict)
        res = analyze_scan(path, cfg, out_dir)
        dt = time.perf_counter() - t0
        history_finish(task_id, STATUS_DONE, result=res)
        logger.info("Задача %s выполнена за %.1f с: %d образцов, %d зон",
                    task_id, dt, res.n_samples, res.n_zones)
        return json.loads(res.model_dump_json())
    except Exception as e:  # noqa: BLE001
        history_finish(task_id, STATUS_ERROR, error=str(e))
        logger.exception("Задача %s завершилась ошибкой", task_id)
        raise


def cancel_task(task_id: str) -> bool:
    """Отменить задачу, ещё не взятую воркером.

    Huey 2.x/3.x: ``revoke_by_id`` помечает задачу отозванной — потребитель её
    пропустит. Если задача уже выбрана из очереди (в работе), revoke не поможет:
    возвращаем False и ничего не меняем в журнале.
    """
    try:
        removed = bool(huey.revoke_by_id(task_id))
    except Exception:  # noqa: BLE001
        logger.exception("Не удалось отозвать задачу %s", task_id)
        return False
    if removed:
        history_finish(task_id, STATUS_ERROR, error="Отменено пользователем")
        logger.info("Задача %s отменена", task_id)
    return removed


def load_result_from_history(task_id: str):
    """Восстановить ScanResult из журнала истории."""
    from ..contracts.result import ScanResult

    row = get_history_row(task_id)
    if not row or not row.get("result_json"):
        return None
    return ScanResult.model_validate(json.loads(row["result_json"]))
