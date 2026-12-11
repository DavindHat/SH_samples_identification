"""Главное окно приложения sh-analyzer GUI."""
from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import Qt, QThread, QTimer, Signal
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ..contracts.config import Config
from ..contracts.result import ScanResult
from ..core.imaging import IMAGE_EXT
from ..settings import get_settings
from .bridge import QueueBridge
from .config_editor import ConfigEditorDialog, InlineConfigPanel
from .history_tab import HistoryTab
from .results import export_csv, export_xlsx_full, result_to_records
from .results_tab import ResultsTab
from .scan_gallery import ScanGallery

IMAGE_FILTER = "Изображения (*.jpg *.jpeg *.png *.tif *.tiff *.bmp);;Все файлы (*)"
#: допустимые расширения сканов (множество из ядра приложения)
IMAGE_EXTS = set(IMAGE_EXT)


class _JsonLoaderWorker(QThread):
    """Загрузка JSON-результата вне UI-потока."""

    done = Signal(object, str)  # ScanResult | None, текст ошибки

    def __init__(self, path: str, parent=None):
        super().__init__(parent)
        self.path = path

    def run(self):
        try:
            data = json.loads(Path(self.path).read_text(encoding="utf-8"))
            self.done.emit(ScanResult.model_validate(data), "")
        except Exception as e:  # noqa: BLE001
            self.done.emit(None, f"{type(e).__name__}: {e}")


class MainWindow(QMainWindow):
    #: сторона квадрата миниатюры в галерее сканов (px)
    THUMB_BOX = 128

    def __init__(self):
        super().__init__()
        self.setWindowTitle("SH Analyzer — анализ зон самовосстановления")
        self.resize(1280, 800)

        self.settings = get_settings()
        self.cfg = self._load_config()
        self.out_dir = Path(self.settings.results_dir)
        self._task_files: dict[str, str] = {}   # task_id -> путь к скану
        self._current_result: ScanResult | None = None
        self._loader: _JsonLoaderWorker | None = None

        self.bridge = QueueBridge(self)
        self.bridge.enqueued.connect(self._on_enqueued)
        self.bridge.localDone.connect(self._on_local_done)
        self.bridge.taskFinished.connect(self._on_task_finished)
        self.bridge.workerStarted.connect(self._on_worker_started)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_analysis_tab(), "Анализ")
        self.results_tab = ResultsTab()
        self.tabs.addTab(self.results_tab, "Результаты")
        self.history_tab = HistoryTab(self._open_from_history)
        self.tabs.addTab(self.history_tab, "История")
        self.setCentralWidget(self.tabs)

        self._build_menu()
        self._build_statusbar()

        self.bridge.start_polling()
        self._refresh_queue_status()

        # Автообновление предпросмотра: свежие результаты из папки появляются в интерфейсе
        self._rescan_timer = QTimer(self)
        self._rescan_timer.setInterval(5000)
        self._rescan_timer.timeout.connect(self._autorefresh_results)
        self._rescan_timer.start()

    def _autorefresh_results(self) -> None:
        """Если пользователь ещё ничего не открыл — показать самый свежий результат из папки."""
        if self.results_tab.result is not None:
            return
        try:
            from ..store.results_index import list_result_files

            rows = list_result_files(self.out_dir, limit=1)
        except Exception:  # noqa: BLE001
            return
        if rows:
            r = rows[0]
            res = r.get("_result")
            if res is not None:
                self.results_tab.show_result(res, r.get("overlay_path") or None)

    # ---------------- конфигурация ----------------

    def _load_config(self) -> Config:
        p = Path(self.settings.config_path)
        if p.exists():
            try:
                return Config.from_yaml(p)
            except Exception as e:  # noqa: BLE001
                QMessageBox.warning(self, "Конфиг", f"Не удалось прочитать {p}:\n{e}\n"
                                                   "Используются значения по умолчанию.")
        return Config()

    def open_config_editor(self) -> None:
        dlg = ConfigEditorDialog(self.cfg, self, config_path=Path(self.settings.config_path))
        if dlg.exec():
            self.cfg = dlg.result_cfg or self.cfg
            self.inline_panel.load(self.cfg)
            self.lbl_config.setText(f"конфиг: {'изменён (не сохранён)' if dlg.config_path is None else dlg.config_path}")
            if dlg.config_path:
                self.settings.config_path = dlg.config_path

    # ---------------- вкладка «Анализ» ----------------

    def _build_analysis_tab(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)

        files_box = QGroupBox("Сканы для анализа")
        flay = QVBoxLayout(files_box)

        # галерея вместо списка: плитки-иконки с миниатюрами и подписью имени файла
        self.file_list = ScanGallery(thumb_box=self.THUMB_BOX)
        self.file_list.scanActivated.connect(self._show_scan_by_path)
        self.file_list.urlsDropped.connect(self._on_urls_dropped)
        self.file_list.countChanged.connect(self._on_scan_count_changed)

        row = QHBoxLayout()
        b1 = QPushButton("Добавить файлы…")
        b1.clicked.connect(self._add_files)
        b2 = QPushButton("Добавить папку…")
        b2.clicked.connect(self._add_folder)
        b3 = QPushButton("Удалить выбранные")
        b3.clicked.connect(self._remove_selected)
        b4 = QPushButton("Очистить")
        b4.clicked.connect(self.file_list.clear)
        for b in (b1, b2, b3, b4):
            row.addWidget(b)
        row.addStretch(1)
        self.lbl_gallery_count = QLabel("сканов: 0")
        self.lbl_gallery_count.setProperty("dim", True)
        row.addWidget(self.lbl_gallery_count)
        flay.addLayout(row)
        flay.addWidget(self.file_list, 1)
        hint = QLabel("Можно перетаскивать файлы/папки прямо в галерею. "
                      "Клик — выделение (Ctrl/Shift — несколько), двойной клик — предпросмотр, "
                      "Delete — убрать выбранные.")
        hint.setProperty("dim", True)
        hint.setWordWrap(True)
        flay.addWidget(hint)
        lay.addWidget(files_box, 2)

        mid = QHBoxLayout()
        cfg_box = QGroupBox("Настройки (см. также полный редактор)")
        cl = QVBoxLayout(cfg_box)
        self.inline_panel = InlineConfigPanel(self.cfg, self.open_config_editor)
        cl.addWidget(self.inline_panel)
        self.lbl_config = QLabel(f"конфиг: {self.settings.config_path}")
        self.lbl_config.setProperty("dim", True)
        cl.addWidget(self.lbl_config)
        mid.addWidget(cfg_box, 3)

        out_box = QGroupBox("Результаты")
        ol = QVBoxLayout(out_box)
        orow = QHBoxLayout()
        self.out_edit = QLineEdit(str(self.out_dir))
        btn_out = QPushButton("…")
        btn_out.setFixedWidth(32)
        btn_out.clicked.connect(self._pick_out_dir)
        orow.addWidget(self.out_edit, 1)
        orow.addWidget(btn_out)
        ol.addLayout(orow)
        self.btn_run_now = QPushButton("Обработать сейчас")
        self.btn_run_now.clicked.connect(self._run_now)
        self.btn_enqueue = QPushButton("Поставить в очередь Huey")
        self.btn_enqueue.setObjectName("primary")
        self.btn_enqueue.clicked.connect(self._enqueue_all)
        self.btn_open_results = QPushButton("Открыть папку результатов")
        self.btn_open_results.clicked.connect(self._open_results_folder)
        ol.addWidget(self.btn_run_now)
        ol.addWidget(self.btn_enqueue)
        ol.addWidget(self.btn_open_results)
        mid.addWidget(out_box, 2)
        lay.addLayout(mid)

        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setVisible(False)
        lay.addWidget(self.progress)
        return page

    # drag&drop
    def _drag_enter(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def _drop_event(self, event) -> None:
        if event.mimeData().hasUrls():
            self._on_urls_dropped([url.toLocalFile() for url in event.mimeData().urls()])
            event.acceptProposedAction()

    def _on_urls_dropped(self, paths: list) -> None:
        """Файлы/папки, брошенные прямо в галерею сканов."""
        for raw in paths:
            p = Path(raw)
            if p.is_dir():
                self._add_dir_files(p)
            elif p.is_file() and p.suffix.lower() in IMAGE_EXTS:
                self._add_file_item(p)

    def _on_scan_count_changed(self, n: int) -> None:
        self.lbl_gallery_count.setText(f"сканов: {n}")

    def _add_files(self) -> None:
        fn, _ = QFileDialog.getOpenFileNames(self, "Выберите сканы", "", IMAGE_FILTER)
        for f in fn:
            self._add_file_item(Path(f))

    def _add_folder(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "Папка со сканами", str(Path("data/scans")))
        if d:
            self._add_dir_files(Path(d))

    def _add_dir_files(self, d: Path) -> None:
        for p in sorted(d.iterdir()):
            if p.is_file() and p.suffix.lower() in IMAGE_EXTS:
                self._add_file_item(p)

    def _add_file_item(self, p: Path) -> None:
        # галерея сама пропускает дубликаты; плитка появляется с миниатюрой и подписью
        self.file_list.add_scan(p)

    def _remove_selected(self) -> None:
        self.file_list.remove_selected()

    def _pick_out_dir(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "Папка результатов", self.out_edit.text())
        if d:
            self.out_edit.setText(d)

    def _open_results_folder(self) -> None:
        d = Path(self.out_edit.text() or ".")
        d.mkdir(parents=True, exist_ok=True)
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices

        QDesktopServices.openUrl(QUrl.fromLocalFile(str(d.resolve())))

    # ---------------- синхронный запуск («Обработать сейчас») ----------------

    def _run_now(self) -> None:
        paths = [self.file_list.item(i).data(Qt.ItemDataRole.UserRole)
                 for i in range(self.file_list.count())]
        paths = [p for p in paths if p]
        if not paths:
            QMessageBox.information(self, "Нет файлов", "Добавьте сканы в список.")
            return
        cfg = self.inline_panel.apply(self.cfg)
        self.cfg = cfg
        self.out_dir = Path(self.out_edit.text() or self.settings.results_dir)
        self.progress.setVisible(True)
        self.btn_run_now.setEnabled(False)
        self.btn_enqueue.setEnabled(False)
        self._local_expected = len(paths)
        self._local_done = 0
        self.status_label.setText(f"Локальный анализ: 0/{len(paths)}…")
        self.bridge.run_local(paths, cfg, self.out_dir)

    def _on_local_done(self, op_id: str, results: list) -> None:
        self.progress.setVisible(False)
        self.btn_run_now.setEnabled(True)
        self.btn_enqueue.setEnabled(True)
        ok = 0
        errors: list[str] = []
        last_good = None
        for path, res_dict, error in results:
            if res_dict is not None:
                ok += 1
                last_good = res_dict
            else:
                errors.append(f"{Path(path).name}: {error}")
        total = len(results)
        if errors:
            self.status_label.setText(
                f"Локальный анализ: готово {ok}/{total}, ошибок {len(errors)}")
            QMessageBox.warning(self, "Ошибки анализа", "\n".join(errors[:8]))
        else:
            self.status_label.setText(f"Локальный анализ завершён: {ok}/{total} файл(ов)")
        # Показать последний успешный результат на вкладке «Результаты»
        if last_good is not None:
            try:
                self.results_tab.show_result(ScanResult.model_validate(last_good))
                self.tabs.setCurrentIndex(1)
            except Exception:  # noqa: BLE001
                pass
        self.history_tab.reload()

    # ---------------- запуск через очередь ----------------

    def _enqueue_all(self) -> None:
        paths = self.file_list.paths()
        if not paths:
            QMessageBox.information(self, "Нет файлов", "Добавьте сканы в галерею.")
            return
        cfg = self.inline_panel.apply(self.cfg)
        self.cfg = cfg
        self.out_dir = Path(self.out_edit.text() or self.settings.results_dir)
        self.progress.setVisible(True)
        self.status_label.setText(f"Постановка в очередь: {len(paths)} файл(ов)…")
        if len(paths) == 1:
            self.bridge.enqueue(paths[0], cfg, self.out_dir)
        else:
            self.bridge.enqueue_batch(paths, cfg, self.out_dir)

    def _on_enqueued(self, op_id: str, results: list) -> None:
        self.progress.setVisible(False)
        ok = err = 0
        for path, tid, error in results:
            if tid:
                self._task_files[tid] = path
                ok += 1
            else:
                err += 1
                self.status_label.setText(f"Ошибка очереди: {error}")
        if ok:
            self.status_label.setText(
                f"В очереди задач: отправлено {ok}" + (f", ошибок {err}" if err else ""))
            if self.chk_auto_worker.isChecked():
                self._start_worker()

    def _on_task_finished(self, row: dict) -> None:
        tid = row.get("task_id")
        name = Path(row.get("file") or "?").name
        if row.get("status") == "done":
            self.status_label.setText(f"Готово: {name} "
                                      f"({row.get('n_samples')} образцов, {row.get('n_zones')} зон)")
            self._refresh_queue_status()
            # Автооткрытие первого готового результата, если пользователь ещё ничего не смотрит
            if self.results_tab.result is None and row.get("result_json"):
                try:
                    res = ScanResult.model_validate(json.loads(row["result_json"]))
                    self.results_tab.show_result(res)
                    self.tabs.setCurrentIndex(1)
                except Exception:  # noqa: BLE001
                    pass
        else:
            self.status_label.setText(f"Ошибка анализа {name}: {(row.get('error') or '')[:120]}")
        self._task_files.pop(tid, None)

    def _show_selected_file(self) -> None:
        p = self.file_list.current_path()
        if not p:
            return
        self._show_scan_by_path(p)

    def _show_scan_by_path(self, path: str | Path) -> None:
        """Двойной клик по плитке галереи / «Открыть предпросмотр»."""
        p = Path(path)
        if p.exists():
            self.results_tab.show_result(_preview_result(p))

    # ---------------- воркер ----------------

    def _start_worker(self) -> None:
        self.bridge.start_local_worker_async(int(self.settings.workers))

    def _on_worker_started(self, ok: bool, msg: str) -> None:
        self.status_label.setText(msg)
        if ok:
            self.chk_auto_worker.setEnabled(False)
            self.chk_auto_worker.setText("Воркер Huey запущен")

    def _refresh_queue_status(self) -> None:
        try:
            from ..queue.task import queue_counts

            c = queue_counts()
            self.queue_label.setText(
                f"Очередь ({get_settings().queue_backend}): в работе/ожидает {c.get('queued', 0)}, "
                f"готово {c.get('done', 0)}, ошибок {c.get('error', 0)}")
        except Exception:  # noqa: BLE001
            self.queue_label.setText("Очередь: нет данных")

    # ---------------- история ----------------

    def _open_from_history(self, res, overlay_path, row) -> None:
        if res is not None:
            self.results_tab.show_result(res, overlay_path)
        elif overlay_path and Path(overlay_path).exists():
            self.results_tab.show_result(_preview_result(Path(row.get("file") or ".")),
                                         overlay_path)
        else:
            QMessageBox.information(self, "Нет результата",
                                    "Для этой задачи результат отсутствует "
                                    "(возможно, ошибка или старая запись).")
            return
        self.tabs.setCurrentIndex(1)

    # ---------------- меню / статус ----------------

    def _build_menu(self) -> None:
        m_file = self.menuBar().addMenu("Файл")
        act_add = QAction("Добавить файлы…", self)
        act_add.setShortcut(QKeySequence("Ctrl+O"))
        act_add.triggered.connect(self._add_files)
        act_dir = QAction("Добавить папку…", self)
        act_dir.triggered.connect(self._add_folder)
        act_quit = QAction("Выход", self)
        act_quit.setShortcut(QKeySequence("Ctrl+Q"))
        act_quit.triggered.connect(self.close)
        for a in (act_add, act_dir):
            m_file.addAction(a)
        m_file.addSeparator()
        m_file.addAction(act_quit)

        m_run = self.menuBar().addMenu("Запуск")
        act_run = QAction("Поставить всё в очередь", self)
        act_run.setShortcut(QKeySequence("Ctrl+R"))
        act_run.triggered.connect(self._enqueue_all)
        m_run.addAction(act_run)
        m_run.addSeparator()
        self.act_worker = QAction("Запустить локальный воркер Huey", self)
        self.act_worker.triggered.connect(self._start_worker)
        m_run.addAction(self.act_worker)

        m_res = self.menuBar().addMenu("Результаты")
        act_csv = QAction("Сохранить зоны в CSV…", self)
        act_csv.triggered.connect(self._save_csv)
        act_xlsx = QAction("Сохранить отчёт XLSX…", self)
        act_xlsx.triggered.connect(self._save_xlsx)
        act_json = QAction("Открыть JSON результата…", self)
        act_json.triggered.connect(self._load_json)
        for a in (act_csv, act_xlsx, act_json):
            m_res.addAction(a)

        m_cfg = self.menuBar().addMenu("Конфигурация")
        act_cfg = QAction("Редактор конфигурации…", self)
        act_cfg.setShortcut(QKeySequence("Ctrl+,"))
        act_cfg.triggered.connect(self.open_config_editor)
        m_cfg.addAction(act_cfg)

        m_help = self.menuBar().addMenu("Справка")
        act_about = QAction("О программе", self)
        act_about.triggered.connect(self._about)
        m_help.addAction(act_about)

    def _build_statusbar(self) -> None:
        sb = self.statusBar()
        self.status_label = QLabel("Готов. Не забудьте запустить воркер: "
                                   "scripts\\run_worker.bat или меню «Запуск».")
        self.queue_label = QLabel("")
        self.chk_auto_worker = QCheckBox("Автозапуск воркера при постановке задач")
        self.chk_auto_worker.setChecked(False)
        sb.addWidget(self.status_label, 1)
        sb.addPermanentWidget(self.chk_auto_worker)
        sb.addPermanentWidget(self.queue_label)

    # ---------------- экспорт ----------------

    def _require_result(self) -> ScanResult | None:
        res = self.results_tab.result
        if res is None:
            QMessageBox.information(self, "Нет данных",
                                    "Сначала откройте результат (вкладка «Результаты» или «История»).")
        return res

    def _save_csv(self) -> None:
        res = self._require_result()
        if res is None:
            return
        fn, _ = QFileDialog.getSaveFileName(self, "Сохранить зоны", 
                                            str(Path(res.file).stem) + "_zones.csv",
                                            "CSV (*.csv)")
        if fn:
            export_csv(result_to_records(res), fn)
            self.status_label.setText(f"Сохранено: {fn}")

    def _save_xlsx(self) -> None:
        res = self._require_result()
        if res is None:
            return
        fn, _ = QFileDialog.getSaveFileName(self, "Сохранить отчёт",
                                           str(Path(res.file).stem) + "_report.xlsx",
                                           "Excel (*.xlsx)")
        if fn:
            export_xlsx_full(res, fn)
            self.status_label.setText(f"Сохранено: {fn}")

    def _load_json(self) -> None:
        fn, _ = QFileDialog.getOpenFileName(self, "JSON результата", "", "JSON (*.json)")
        if not fn or self._loader is not None:
            return
        self.status_label.setText("Загрузка JSON…")
        w = _JsonLoaderWorker(fn, self)
        w.done.connect(self._on_json_loaded)
        self._loader = w
        w.start()

    def _on_json_loaded(self, res, error: str) -> None:
        if self._loader is not None:
            self._loader.deleteLater()
            self._loader = None
        if res is not None:
            self.results_tab.show_result(res)
            self.tabs.setCurrentIndex(1)
            self.status_label.setText(f"Загружен результат: {Path(res.file).name}")
        else:
            QMessageBox.critical(self, "Ошибка загрузки", error)

    def _about(self) -> None:
        from ..version import __version__

        QMessageBox.about(
            self, "О программе",
            f"<b>SH Analyzer {__version__}</b><br>"
            "Анализ зон самовосстановления металлизированной плёнки по сканам.<br><br>"
            "Обработка выполняется очередью <b>Huey</b> (отдельный процесс-воркер).<br>"
            "Интерфейс: PySide6, тёмная тема.")


def _preview_result(path: Path) -> ScanResult:
    """Псевдо-результат только для предпросмотра исходного изображения."""
    return ScanResult(file=str(path), n_samples=0, n_zones=0)
