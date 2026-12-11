"""Вкладка «История»: журнал задач (SQLite) + результаты из папки вывода.

Список строится из двух источников: журнал очереди (data/index.db) и JSON-файлы
в папке результатов. Второй источник гарантирует, что готовые результаты видны в
интерфейсе даже если GUI и воркер используют разные БД/рабочие папки.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..contracts.result import ScanResult
from .theme import ERR, OK, TEXT_DIM

_STATUS_RU = {"queued": "в очереди", "done": "готово", "error": "ошибка"}
_STATUS_COLOR = {"queued": TEXT_DIM, "done": OK, "error": ERR}

_COLS = ["Дата", "Файл", "Статус", "Образцов", "Зон", "мм/px", "Overlay", "Ошибка"]


class HistoryTab(QWidget):
    """Список задач очереди; двойной клик открывает результат на вкладке «Результаты»."""

    def __init__(self, on_open_result, parent=None):
        super().__init__(parent)
        self.on_open_result = on_open_result  # callable(ScanResult | None, overlay_path|None, row)
        self._rows: list[dict] = []

        self.table = QTableWidget(0, len(_COLS))
        self.table.setHorizontalHeaderLabels(_COLS)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        hh.setStretchLastSection(True)
        self.table.setColumnWidth(1, 260)
        self.table.doubleClicked.connect(self._open_selected)

        self.btn_refresh = QPushButton("Обновить")
        self.btn_refresh.clicked.connect(self.reload)
        self.btn_open = QPushButton("Открыть результат")
        self.btn_open.clicked.connect(self._open_selected)
        self.btn_folder = QPushButton("Папка результатов")
        self.btn_folder.clicked.connect(self._open_folder)
        self.btn_export = QPushButton("Экспорт всех зон в CSV")
        self.btn_export.clicked.connect(self._export_all)
        self.btn_cancel = QPushButton("Отменить задачу")
        self.btn_cancel.setToolTip("Удалить из очереди задачу, ещё не начатую воркером.")
        self.btn_cancel.clicked.connect(self._cancel_selected)
        self.btn_clear = QPushButton("Очистить журнал")
        self.btn_clear.setToolTip(
            "Удалить записи из журнала истории (файлы результатов не трогаются).\n"
            "Записи, найденные в папке результатов, останутся в списке, пока лежат файлы.")
        self.btn_clear.clicked.connect(self._clear_history)
        self.lbl_hint = QLabel("Двойной клик по строке — открыть результат. "
                               "Список обновляется автоматически каждые 4 с.")
        self.lbl_hint.setProperty("dim", True)

        btns = QHBoxLayout()
        for b in (self.btn_refresh, self.btn_open, self.btn_folder, self.btn_export,
                  self.btn_cancel, self.btn_clear):
            btns.addWidget(b)
        btns.addStretch(1)
        btns.addWidget(self.lbl_hint)

        lay = QVBoxLayout(self)
        lay.addLayout(btns)
        lay.addWidget(self.table, 1)

        self._timer = QTimer(self)
        self._timer.setInterval(4000)
        self._timer.timeout.connect(self.reload)
        self._timer.start()
        self.reload()

    def reload(self) -> None:
        try:
            from ..queue.task import list_history

            self._rows = list_history(limit=300)
        except Exception as e:  # noqa: BLE001
            logging.getLogger(__name__).warning("Журнал очереди недоступен: %s", e)
            self._rows = []
        self._rows = self._merge_file_results(self._rows)
        self.table.setRowCount(len(self._rows))
        for i, r in enumerate(self._rows):
            status = r.get("status") or ""
            cells = [
                (r.get("created_at") or "")[:19].replace("T", " "),
                Path(r.get("file") or "").name,
                _STATUS_RU.get(status, status),
                "" if r.get("n_samples") is None else str(r["n_samples"]),
                "" if r.get("n_zones") is None else str(r["n_zones"]),
                "" if r.get("mm_per_px") is None else f"{r['mm_per_px']:.5f}",
                "есть" if r.get("overlay_path") else "",
                (r.get("error") or "")[:120],
            ]
            for j, text in enumerate(cells):
                it = QTableWidgetItem(text)
                if j == 2:
                    c = _STATUS_COLOR.get(status, TEXT_DIM)
                    it.setForeground(QBrush(QColor(c)))
                it.setData(Qt.ItemDataRole.UserRole, r.get("task_id"))
                self.table.setItem(i, j, it)

    @staticmethod
    def _merge_file_results(rows: list[dict]) -> list[dict]:
        """Добавить результаты из папки вывода, отсутствующие в журнале очереди."""
        try:
            from ..settings import get_settings
            from ..store.results_index import list_result_files

            file_rows = list_result_files(get_settings().results_dir, limit=300)
        except Exception as e:  # noqa: BLE001
            logging.getLogger(__name__).warning("Не удалось прочитать папку результатов: %s", e)
            return rows
        done_names = {Path(r.get("file") or "").name.lower()
                      for r in rows if r.get("status") == "done"}
        done_jsons = set()
        for r in rows:
            if r.get("status") == "done":
                out_dir = r.get("out_dir") or ""
                stem = Path(r.get("file") or "").stem
                done_jsons.add((out_dir, f"{stem}.json"))
        merged = list(rows)
        for fr in file_rows:
            key = (fr.get("out_dir", ""), Path(fr.get("file") or "").stem + ".json")
            name = Path(fr.get("file") or "").name.lower()
            if name in done_names or key in done_jsons:
                continue
            merged.append(fr)
            done_names.add(name)
        merged.sort(key=lambda r: r.get("finished_at") or r.get("created_at") or "",
                    reverse=True)
        return merged[:400]

    def _selected_row(self) -> dict | None:
        items = self.table.selectedItems()
        if not items:
            return None
        tid = items[0].data(Qt.ItemDataRole.UserRole)
        for r in self._rows:
            if r.get("task_id") == tid:
                return r
        return None

    def _open_selected(self) -> None:
        r = self._selected_row()
        if not r:
            return
        res = r.get("_result")  # строка из папки результатов (results_index)
        if res is None and r.get("result_json"):
            try:
                res = ScanResult.model_validate(json.loads(r["result_json"]))
            except Exception as e:  # noqa: BLE001
                logging.getLogger(__name__).warning("Не удалось прочитать result_json: %s", e)
                res = None
        if res is None and r.get("out_dir"):
            # страховка: попробовать JSON рядом с папкой результата
            stem = Path(r.get("file") or "").stem
            p = Path(r["out_dir"]) / f"{stem}.json"
            if p.exists():
                try:
                    res = ScanResult.model_validate(json.loads(p.read_text(encoding="utf-8")))
                except Exception:  # noqa: BLE001
                    res = None
        self.on_open_result(res, r.get("overlay_path"), r)

    def _open_folder(self) -> None:
        r = self._selected_row()
        folder = Path(r["out_dir"]) if r and r.get("out_dir") else Path("data/results")
        folder.mkdir(parents=True, exist_ok=True)
        try:
            from PySide6.QtCore import QUrl
            from PySide6.QtGui import QDesktopServices

            QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder.resolve())))
        except Exception:  # noqa: BLE001
            pass

    def _cancel_selected(self) -> None:
        r = self._selected_row()
        if not r:
            self.lbl_hint.setText("Выберите строку задачи.")
            return
        if str(r.get("task_id", "")).startswith("file:"):
            self.lbl_hint.setText("Это запись из папки результатов — отменять нечего.")
            return
        if r.get("status") != "queued":
            self.lbl_hint.setText("Отменить можно только задачу со статусом «в очереди».")
            return
        from PySide6.QtWidgets import QMessageBox

        from ..queue.task import cancel_task

        if cancel_task(r["task_id"]):
            self.lbl_hint.setText(f"Задача отменена: {Path(r.get('file') or '').name}")
        else:
            QMessageBox.information(
                self, "Не удалось отменить",
                "Задача уже могла быть взята воркером в работу — отмена невозможна.")
        self.reload()

    def _clear_history(self) -> None:
        from PySide6.QtWidgets import QMessageBox

        if QMessageBox.question(
                self, "Очистить журнал",
                "Удалить все записи из журнала истории?\n"
                "Файлы результатов (JSON/PNG/XLSX) удалены не будут.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return
        try:
            from ..queue.task import clear_history

            clear_history()
            self.lbl_hint.setText("Журнал истории очищен.")
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, "Ошибка", f"Не удалось очистить журнал:\n{e}")
        self.reload()

    def _export_all(self) -> None:
        """Собрать зоны всех завершённых задач и сохранить в CSV."""
        rows = []
        for r in self._rows:
            if r.get("status") != "done":
                continue
            res = r.get("_result")
            if res is None and r.get("result_json"):
                try:
                    res = ScanResult.model_validate(json.loads(r["result_json"]))
                except Exception:  # noqa: BLE001
                    continue
            if res is None:
                continue
            from .results import result_to_records

            rows.extend(result_to_records(res))
        if not rows:
            return
        from PySide6.QtWidgets import QFileDialog

        fn, _ = QFileDialog.getSaveFileName(self, "Экспорт зон", "zones_history.csv",
                                            "CSV (*.csv)")
        if not fn:
            return
        from .results import export_csv

        export_csv(rows, fn)
        self.lbl_hint.setText(f"Экспортировано строк: {len(rows)} → {fn}")
