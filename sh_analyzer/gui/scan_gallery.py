"""Галерея сканов главного окна: плитки-иконки с миниатюрами и подписью имени файла.

Заменяет собой список ``QListWidget`` на вкладке «Анализ»: каждый добавленный скан
показывается плиткой — сверху миниатюра, снизу подпись с названием файла. Плитки
раскладываются по строкам (:class:`~.flow_layout.FlowLayout`) внутри прокручиваемой
области, которая растёт вместе с содержимым (скролл включается у вкладки).

Поддержаны одиночное и множественное выделение (Ctrl/Shift), удаление клавишей Delete,
крестик на выбранной плитке, контекстное меню и перетаскивание файлов/папок.
Миниатюры считаются в пуле фоновых потоков (:mod:`~.thumb_worker`), поэтому добавление
большой папки со сканами не блокирует интерфейс.
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QThreadPool, Signal
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import (
    QFrame,
    QLabel,
    QMenu,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from .flow_layout import FlowLayout
from .theme import ACCENT, BG_ALT, BORDER, ERR, SURFACE, TEXT, TEXT_DIM
from .thumbnails import THUMB_BOX, add_shadow, cache_key, thumbnail_pixmap
from .thumb_worker import ThumbnailTask


# =========================================================== плитка галереи ===
class ScanTile(QFrame):
    """Одна плитка: миниатюра скана + подпись с именем файла внизу."""

    clicked = Signal(object)          # ScanTile
    doubleClicked = Signal(object)    # ScanTile
    removeRequested = Signal(object)  # ScanTile

    def __init__(self, path: str | Path, gallery: "ScanGallery", thumb_box: int = THUMB_BOX):
        super().__init__()  # родитель назначается при добавлении в раскладку
        self.path = str(path)
        self.gallery = gallery
        self.thumb_box = int(thumb_box)
        self.selected = False
        self._pending = None  # удерживает фоновую задачу до появления превью

        self.setObjectName("ScanTile")
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(self.path)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(9, 9, 9, 7)
        lay.setSpacing(5)

        # --- миниатюра
        self.thumb_label = QLabel(self)
        self.thumb_label.setObjectName("TileThumb")
        self.thumb_label.setFixedSize(self.thumb_box + 2, self.thumb_box + 2)
        self.thumb_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.thumb_label.setText("…")
        lay.addWidget(self.thumb_label, 0, Qt.AlignmentFlag.AlignHCenter)

        # --- подпись: имя файла
        self.name_label = QLabel(Path(self.path).name, self)
        self.name_label.setObjectName("TileName")
        self.name_label.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        self.name_label.setWordWrap(True)
        self.name_label.setMaximumHeight(32)
        lay.addWidget(self.name_label, 0)

        # --- вторая строка подписи: размер файла
        self.info_label = QLabel(self._size_text(), self)
        self.info_label.setObjectName("TileInfo")
        self.info_label.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        lay.addWidget(self.info_label, 0)

        lay.addStretch(1)

        self.setFixedWidth(max(self.thumb_box + 28, 152))

        # крестик удаления — виден у выбранной плитки (создан до первой стилизации)
        self.btn_remove = QLabel("✕", self)
        self.btn_remove.setObjectName("TileRemove")
        self.btn_remove.setFixedSize(20, 20)
        self.btn_remove.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.btn_remove.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_remove.setVisible(False)
        self.btn_remove.raise_()

        add_shadow(self)
        self._apply_style()

    # ------------------------------------------------------------- содержимое
    def _size_text(self) -> str:
        try:
            size = Path(self.path).stat().st_size
        except OSError:
            return ""
        if size < 1024:
            return f"{size} Б"
        if size < 1024 * 1024:
            return f"{size / 1024:.0f} КБ"
        return f"{size / 1024 / 1024:.1f} МБ"

    def set_thumbnail(self, pixmap) -> None:
        """Показать готовую миниатюру (или заглушку, если файл не читается)."""
        if pixmap is None or pixmap.isNull():
            self.thumb_label.setText("нет\nпревью")
            return
        self.thumb_label.setText("")
        self.thumb_label.setPixmap(pixmap)

    def refresh_thumbnail_sync(self) -> None:
        """Синхронно пересчитать миниатюру (например, после изменения файла)."""
        self.set_thumbnail(thumbnail_pixmap(self.path, self.thumb_box))

    # ------------------------------------------------------------- выделение
    def setSelected(self, selected: bool) -> None:  # noqa: N802 - стиль Qt
        if self.selected == bool(selected):
            return
        self.selected = bool(selected)
        self._apply_style()

    def _apply_style(self) -> None:
        border = ACCENT if self.selected else BORDER
        bg = SURFACE if self.selected else BG_ALT
        # QSS собираем конкатенацией, без f-строк для «}», чтобы не путать скобки
        parts = [
            "QFrame#ScanTile { background-color: %s; border: 1px solid %s;" % (bg, border),
            " border-radius: 8px; }",
            "QFrame#ScanTile:hover { border: 1px solid %s; }" % ACCENT,
            "QLabel#TileThumb { background-color: #17181b; border: 1px solid %s;" % BORDER,
            " border-radius: 4px; color: %s; font-size: 8pt; }" % TEXT_DIM,
            "QLabel#TileName { color: %s; font-size: 9pt; border: none;" % TEXT,
            " background: transparent; }",
            "QLabel#TileInfo { color: %s; font-size: 8pt; border: none;" % TEXT_DIM,
            " background: transparent; }",
            "QLabel#TileRemove { background-color: %s; color: white; border: none;" % ERR,
            " border-radius: 10px; font-weight: bold; }",
        ]
        self.setStyleSheet("".join(parts))
        self.btn_remove.setVisible(self.selected)

    # ------------------------------------------------------------- события
    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            mods = event.modifiers()
            ctrl = bool(mods & Qt.KeyboardModifier.ControlModifier)
            shift = bool(mods & Qt.KeyboardModifier.ShiftModifier)
            self.gallery.handle_tile_press(self, ctrl=ctrl, shift=shift)
            self.clicked.emit(self)
        elif event.button() == Qt.MouseButton.RightButton:
            if not self.selected:
                self.gallery.select_only(self)
            self.gallery.show_context_menu(event.globalPosition())
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        self.doubleClicked.emit(self)
        super().mouseDoubleClickEvent(event)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self.btn_remove.move(self.width() - 25, 5)


# ================================================================== галерея ===
class ScanGallery(QWidget):
    """Прокручиваемая галерея плиток-сканов (миниатюра + имя файла под ней)."""

    scanActivated = Signal(str)   # двойной клик / «Открыть предпросмотр» -> путь к файлу
    urlsDropped = Signal(list)    # перетащенные пути (файлы и/или папки)
    countChanged = Signal(int)

    #: максимальная высота галереи, после которой она уходит в скролл
    MAX_HEIGHT = 520

    def __init__(self, parent=None, thumb_box: int = THUMB_BOX):
        super().__init__(parent)
        self.thumb_box = int(thumb_box)
        self.tiles: list[ScanTile] = []
        self._last_clicked: ScanTile | None = None
        self._pool = QThreadPool.globalInstance()
        self._thumbs: dict[str, object] = {}  # cache_key -> QPixmap

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        self.scroll = QScrollArea(self)
        self.scroll.setObjectName("ScanGallery")
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.scroll.setAcceptDrops(True)

        self.host = QWidget(self.scroll)
        self.host.setObjectName("ScanGalleryHost")
        # единственная раскладка хоста — вертикальная; flow вложен в неё
        host_lay = QVBoxLayout(self.host)
        host_lay.setContentsMargins(0, 0, 0, 0)
        host_lay.setSpacing(6)

        self.flow = FlowLayout(hspacing=10, vspacing=10)
        host_lay.addLayout(self.flow, 0)

        self.empty_hint = QLabel(
            "Пока пусто.\nДобавьте файлы или папку — сканы появятся здесь плитками с миниатюрами.",
            self.host,
        )
        self.empty_hint.setObjectName("GalleryHint")
        self.empty_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_hint.setWordWrap(True)
        self.empty_hint.setMinimumHeight(96)
        self.empty_hint.setProperty("dim", True)
        host_lay.addWidget(self.empty_hint, 0)
        host_lay.addStretch(1)

        self.scroll.setWidget(self.host)
        outer.addWidget(self.scroll, 1)

        # галерея растёт вместе с числом плиток, но не выше MAX_HEIGHT
        self.setMinimumHeight(140)
        self._update_height()

        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._update_hint()

    # ------------------------------------------------------- размеры / скролл
    def _content_height(self) -> int:
        width = max(self.scroll.viewport().width(), 320)
        h = self.flow.heightForWidth(width)
        if not h:
            h = self.flow.sizeHint().height()
        if not self.tiles:
            h = max(h, self.empty_hint.sizeHint().height() + 24)
        return int(h) + 4

    def _update_height(self) -> None:
        self.scroll.setFixedHeight(min(self.MAX_HEIGHT, max(140, self._content_height())))

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._update_height()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self._update_height()

    # ------------------------------------------------------------ drag & drop
    def dragEnterEvent(self, event) -> None:  # noqa: N802
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dragMoveEvent(self, event) -> None:  # noqa: N802
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:  # noqa: N802
        if event.mimeData().hasUrls():
            self.urlsDropped.emit([u.toLocalFile() for u in event.mimeData().urls()])
            event.acceptProposedAction()

    # ----------------------------------------------------------- публичный API
    def paths(self) -> list[str]:
        """Все пути в порядке добавления (замена обхода элементов списка)."""
        return [t.path for t in self.tiles]

    def selected_paths(self) -> list[str]:
        return [t.path for t in self.tiles if t.selected]

    def current_path(self) -> str | None:
        tile = self._focused_tile()
        return tile.path if tile is not None else None

    def has_path(self, path: str | Path) -> bool:
        key = str(Path(path))
        return any(t.path == key for t in self.tiles)

    def count(self) -> int:
        return len(self.tiles)

    def add_scan(self, path: str | Path) -> ScanTile | None:
        """Добавить скан плиткой; дубликаты пропускаются (как в старом списке)."""
        key = str(Path(path))
        if any(t.path == key for t in self.tiles):
            return None
        tile = ScanTile(key, self, self.thumb_box)
        tile.clicked.connect(lambda *_: self.setFocus())
        tile.doubleClicked.connect(self._on_activated)
        tile.removeRequested.connect(self.remove_tile)
        self.tiles.append(tile)
        self.flow.addWidget(tile)
        tile.show()
        self._update_hint()
        self._update_height()
        self._request_thumbnail(tile)
        self.countChanged.emit(len(self.tiles))
        return tile

    def add_scans(self, paths) -> int:
        added = 0
        for p in paths:
            if self.add_scan(p) is not None:
                added += 1
        return added

    def remove_tile(self, tile: ScanTile) -> None:
        if tile not in self.tiles:
            return
        self.tiles.remove(tile)
        self.flow.removeWidget(tile)
        tile.setParent(None)
        tile.deleteLater()
        if self._last_clicked is tile:
            self._last_clicked = None
        self._update_hint()
        self._update_height()
        self.countChanged.emit(len(self.tiles))

    def remove_selected(self) -> int:
        victims = [t for t in self.tiles if t.selected]
        for t in victims:
            self.remove_tile(t)
        return len(victims)

    def clear(self) -> None:
        for t in list(self.tiles):
            self.remove_tile(t)

    def select_all(self) -> None:
        for t in self.tiles:
            t.setSelected(True)

    def clear_selection(self) -> None:
        for t in self.tiles:
            t.setSelected(False)
        self._last_clicked = None

    # -------------------------------------------------------------- выделение
    def select_only(self, tile: ScanTile) -> None:
        anchor = self._last_clicked
        self.clear_selection()
        tile.setSelected(True)
        self._last_clicked = anchor if anchor in self.tiles else tile

    def handle_tile_press(self, tile: ScanTile, ctrl: bool, shift: bool) -> None:
        if shift and self._last_clicked in self.tiles:
            lo, hi = sorted((self.tiles.index(self._last_clicked), self.tiles.index(tile)))
            if not ctrl:
                anchor = self._last_clicked
                self.clear_selection()
                self._last_clicked = anchor
            for t in self.tiles[lo:hi + 1]:
                t.setSelected(True)
            return
        if ctrl:  # Ctrl+клик — добавить/убрать плитку из выделения
            tile.setSelected(not tile.selected)
            self._last_clicked = tile
            return
        self.clear_selection()
        tile.setSelected(True)
        self._last_clicked = tile

    def select_range_to(self, tile: ScanTile) -> None:
        """Расширить выделение от якоря до ``tile`` (клавиша Shift)."""
        anchor = self._last_clicked
        if anchor not in self.tiles:
            self.select_only(tile)
            self._last_clicked = tile
            return
        lo, hi = sorted((self.tiles.index(anchor), self.tiles.index(tile)))
        for t in self.tiles[lo:hi + 1]:
            t.setSelected(True)

    def _focused_tile(self) -> ScanTile | None:
        sel = [t for t in self.tiles if t.selected]
        if not sel:
            return None
        if self._last_clicked in sel:
            return self._last_clicked
        return sel[-1]

    def keyPressEvent(self, event) -> None:  # noqa: N802
        key = event.key()
        if key in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            self.remove_selected()
        elif key == Qt.Key.Key_A and event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.select_all()
        elif key == Qt.Key.Key_Escape:
            self.clear_selection()
        else:
            super().keyPressEvent(event)

    # ----------------------------------------------------- миниатюры в фоне
    def _request_thumbnail(self, tile: ScanTile) -> None:
        key = cache_key(tile.path, self.thumb_box)
        cached = self._thumbs.get(key)
        if cached is not None:
            tile.set_thumbnail(cached)
            return
        task = ThumbnailTask(tile.path, self.thumb_box, key)
        task.signals.ready.connect(self._on_thumbnail_ready)
        tile._pending = task  # ссылка на задачу живёт, пока превью не готово
        self._pool.start(task)

    def _on_thumbnail_ready(self, key: str, path: str, pixmap) -> None:
        if pixmap is not None and not pixmap.isNull():
            self._thumbs[key] = pixmap
        for t in self.tiles:
            if t.path == path:
                t.set_thumbnail(pixmap)
                t._pending = None

    # ---------------------------------------------------------------- прочее
    def _on_activated(self, tile: ScanTile) -> None:
        self.scanActivated.emit(tile.path)

    def _update_hint(self) -> None:
        self.empty_hint.setVisible(not self.tiles)

    def show_context_menu(self, pos) -> None:
        menu = QMenu(self)
        act_open = menu.addAction("Открыть предпросмотр")
        act_open.triggered.connect(self._activate_current)
        menu.addSeparator()
        act_sel_all = menu.addAction("Выделить всё")
        act_sel_all.setShortcut(QKeySequence.StandardKey.SelectAll)
        act_sel_all.triggered.connect(self.select_all)
        act_del = menu.addAction("Удалить выбранные")
        act_del.triggered.connect(self.remove_selected)
        act_clear = menu.addAction("Очистить галерею")
        act_clear.triggered.connect(self.clear)
        menu.exec(pos)

    def _activate_current(self) -> None:
        tile = self._focused_tile()
        if tile is not None:
            self.scanActivated.emit(tile.path)
