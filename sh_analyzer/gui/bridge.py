"""Мост между GUI и очередью Huey.

GUI общается с очередью только через этот модуль:
  * ``QueueBridge.enqueue`` / ``enqueue_batch`` — постановка задач (в рабочем потоке);
  * ``QueueBridge.poll_finished`` — выборка завершённых задач (неблокирующе,
    читает журнал истории SQLite, куда воркер пишет статусы и результаты);
  * ``QueueBridge.cancel`` — удаление задачи из очереди;
  * ``start_local_worker_async`` — опциональный запуск воркера Huey subprocess'ом.
"""
from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

from PySide6.QtCore import QObject, QThread, Signal

from ..contracts.config import Config
from ..settings import get_settings


class _EnqueueWorker(QThread):
    """Постановка задач в очередь вне UI-потока (SqliteHuey может блокироваться воркером)."""

    done = Signal(str, list)  # op_id, [(path, task_id | None, error | None), ...]

    def __init__(self, op_id: str, paths: list[str], cfg_dict: dict, out_dir: str, parent=None):
        super().__init__(parent)
        self.op_id = op_id
        self.paths = paths
        self.cfg_dict = cfg_dict
        self.out_dir = out_dir

    def run(self):  # noqa: D102
        from ..queue.task import enqueue_scan

        results = []
        for p in self.paths:
            try:
                cfg = Config.model_validate(self.cfg_dict)
                tid = enqueue_scan(p, cfg, self.out_dir)
                results.append((p, tid, None))
            except Exception as e:  # noqa: BLE001
                results.append((p, None, f"{type(e).__name__}: {e}"))
            time.sleep(0.03)
        self.done.emit(self.op_id, results)


class _LocalRunWorker(QThread):
    """Синхронный анализ списка сканов в рабочем потоке (без воркера Huey)."""

    done = Signal(str, list)  # op_id, [(path, result_dict | None, error | None), ...]

    def __init__(self, op_id: str, paths: list[str], cfg_dict: dict, out_dir: str, parent=None):
        super().__init__(parent)
        self.op_id = op_id
        self.paths = paths
        self.cfg_dict = cfg_dict
        self.out_dir = out_dir

    def run(self):  # noqa: D102
        from ..contracts.config import Config
        from ..pipeline import analyze_scan

        results = []
        for p in self.paths:
            try:
                cfg = Config.model_validate(self.cfg_dict)
                res = analyze_scan(p, cfg, self.out_dir)
                results.append((p, res.model_dump(mode="json"), None))
            except Exception as e:  # noqa: BLE001
                results.append((p, None, f"{type(e).__name__}: {e}"))
        self.done.emit(self.op_id, results)


class QueueBridge(QObject):
    """Одноразовый мост к очереди Huey для главного окна."""

    enqueued = Signal(str, list)      # op_id, [(path, task_id, error)]
    localDone = Signal(str, list)     # op_id, [(path, result_dict, error)] — «Обработать сейчас»
    taskFinished = Signal(dict)       # строка журнала истории (done/error)
    workerStarted = Signal(bool, str)

    POLL_INTERVAL_MS = 1500

    def __init__(self, parent=None):
        super().__init__(parent)
        self._seen: set[str] = set()
        self._primed = False
        self._timer = None
        self._enqueue_threads: list[_EnqueueWorker] = []
        self._local_threads: list[_LocalRunWorker] = []
        self._worker_proc: subprocess.Popen | None = None

    # ---------- постановка задач ----------

    def enqueue(self, path: str | Path, cfg: Config, out_dir: str | Path, op_id: str = "") -> None:
        self._start_enqueue([str(path)], cfg.model_dump(), str(out_dir), op_id or str(path))

    def enqueue_batch(self, paths: list[str | Path], cfg: Config,
                      out_dir: str | Path, op_id: str = "") -> None:
        if not paths:
            return
        self._start_enqueue([str(p) for p in paths], cfg.model_dump(), str(out_dir),
                            op_id or f"batch:{len(paths)}")

    def _start_enqueue(self, paths: list[str], cfg_dict: dict, out_dir: str, op_id: str) -> None:
        w = _EnqueueWorker(op_id, paths, cfg_dict, out_dir, parent=self)
        w.done.connect(self._on_enqueue_done)
        self._enqueue_threads.append(w)
        w.start()

    def _on_enqueue_done(self, op_id: str, results: list) -> None:
        threads = [t for t in self._enqueue_threads if t.isFinished()]
        for t in threads:
            t.deleteLater()
            self._enqueue_threads.remove(t)
        self.enqueued.emit(op_id, results)

    # ---------- синхронный запуск («Обработать сейчас») ----------

    def run_local(self, paths: list[str | Path], cfg: Config,
                  out_dir: str | Path, op_id: str = "") -> None:
        """Анализ сканов в фоновом потоке этого процесса (без воркера Huey)."""
        if not paths:
            return
        w = _LocalRunWorker(op_id or f"local:{len(paths)}",
                            [str(p) for p in paths], cfg.model_dump(),
                            str(out_dir), parent=self)
        w.done.connect(self._on_local_done)
        self._local_threads.append(w)
        w.start()

    def _on_local_done(self, op_id: str, results: list) -> None:
        for t in [t for t in self._local_threads if t.isFinished()]:
            t.deleteLater()
            self._local_threads.remove(t)
        self.localDone.emit(op_id, results)

    # ---------- отслеживание завершения ----------

    def start_polling(self) -> None:
        from PySide6.QtCore import QTimer

        if self._timer is None:
            self._timer = QTimer(self)
            self._timer.setInterval(self.POLL_INTERVAL_MS)
            self._timer.timeout.connect(self.poll_finished)
        if not self._timer.isActive():
            self._timer.start()
        self.poll_finished()

    def stop_polling(self) -> None:
        if self._timer is not None:
            self._timer.stop()

    def poll_finished(self) -> None:
        """Проверить журнал/папку результатов и послать сигнал по новым завершённым задачам."""
        try:
            from ..queue.task import list_history

            rows = list_history(limit=300)
        except Exception:  # noqa: BLE001
            return
        try:
            from .history_tab import HistoryTab

            rows = HistoryTab._merge_file_results(rows)
        except Exception:  # noqa: BLE001
            pass
        if not self._primed:
            # При старте не считаем «новыми» уже завершённые ранее задачи
            self._seen = {r["task_id"] for r in rows if r.get("status") != "queued"}
            self._primed = True
        for r in rows:
            tid = r.get("task_id") or ""
            status = r.get("status")
            if status in ("done", "error") and tid not in self._seen:
                self._seen.add(tid)
                self.taskFinished.emit(r)

    # ---------- управление задачами ----------

    def cancel(self, task_id: str) -> bool:
        try:
            from ..queue.task import cancel_task

            return cancel_task(task_id)
        except Exception:  # noqa: BLE001
            return False

    def pending_count(self) -> int:
        try:
            from ..queue.task import huey

            return int(huey.pending_count())
        except Exception:  # noqa: BLE001
            return 0

    def result_ready(self, task_id: str) -> bool:
        try:
            from ..queue.task import huey

            return huey.result_ready(task_id)
        except Exception:  # noqa: BLE001
            return False

    # ---------- локальный воркер (опция) ----------

    @property
    def worker_running(self) -> bool:
        proc = self._worker_proc
        return proc is not None and proc.poll() is None

    def start_local_worker_async(self, workers: int | None = None) -> None:
        """Запустить `huey_consumer` отдельным процессом (best effort, Windows-safe)."""
        if self.worker_running:
            self.workerStarted.emit(True, "Воркер уже запущен")
            return

        def _run():
            s = get_settings()
            n = workers or max(1, int(s.workers))
            cmd = [sys.executable, "-m", "huey.bin.huey_consumer",
                   "sh_analyzer.queue.task.huey", "--workers", str(n), "--no-monitor"]
            flags = 0x08 if sys.platform == "win32" else 0  # CREATE_NO_WINDOW
            try:
                proc = subprocess.Popen(cmd, creationflags=flags)
                self._worker_proc = proc
                self.workerStarted.emit(True, f"Воркер Huey запущен (pid {proc.pid}, {n} пот.)")
            except Exception as e:  # noqa: BLE001
                self.workerStarted.emit(False, f"Не удалось запустить воркер: {e}")

        import threading

        threading.Thread(target=_run, daemon=True).start()
