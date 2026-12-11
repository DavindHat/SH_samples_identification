"""Работоспособность галереи сканов (иконки-миниатюры вместо списка).

Тесты выполняются с offscreen-платформой Qt; реальные изображения генерируются
через cv2 во временной папке.
"""
from __future__ import annotations

import os
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import cv2
import numpy as np
import pytest

pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication  # noqa: E402

from sh_analyzer.gui.scan_gallery import ScanGallery, ScanTile  # noqa: E402
from sh_analyzer.gui.thumbnails import (  # noqa: E402
    THUMB_BOX,
    cache_key,
    is_supported,
    make_thumbnail_image,
    thumbnail_pixmap,
)


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    yield app


@pytest.fixture()
def scans(tmp_path):
    """Несколько тестовых изображений, в т.ч. с кириллическим именем."""
    files = []
    for i, name in enumerate(["образец_1.png", "scan_2.jpg", "скан три.bmp"]):
        img = np.full((300, 500, 3), 40 + i * 60, dtype=np.uint8)
        cv2.rectangle(img, (60, 60), (440, 240), (200, 120, 40), -1)
        p = tmp_path / name
        ok, buf = cv2.imencode(p.suffix, img)
        assert ok
        p.write_bytes(buf.tobytes())
        files.append(p)
    return files


# ---------------------------------------------------------------- thumbnails
def test_make_thumbnail_keeps_aspect(qapp, scans):
    qimg = make_thumbnail_image(scans[0], box=THUMB_BOX)
    assert qimg is not None and not qimg.isNull()
    assert max(qimg.width(), qimg.height()) <= THUMB_BOX
    assert abs(qimg.width() / qimg.height() - 500 / 300) < 0.05


def test_thumbnail_pixmap_fixed_size_and_placeholder(qapp, scans, tmp_path):
    pm = thumbnail_pixmap(scans[1])
    assert pm.width() == THUMB_BOX + 2 and pm.height() == THUMB_BOX + 2
    # нечитаемый файл -> заглушка, а не исключение
    broken = tmp_path / "broken.png"
    broken.write_bytes(b"not an image")
    pm2 = thumbnail_pixmap(broken)
    assert not pm2.isNull()
    assert make_thumbnail_image(tmp_path / "нет-такого-файла.png") is None


def test_cache_key_and_support(qapp, scans):
    assert cache_key(scans[0]) == cache_key(scans[0])
    assert cache_key(scans[0]) != cache_key(scans[0], box=64)
    assert is_supported(scans[0])
    assert not is_supported(tmp := scans[0].with_suffix(".txt"))


# ------------------------------------------------------------------ gallery
def _wait_thumbs(g: ScanGallery, timeout: float = 5.0):
    app = QApplication.instance()
    deadline = time.time() + timeout
    while time.time() < deadline:
        app.processEvents()
        if g.tiles and all(t.thumb_label.pixmap() is not None
                           and not t.thumb_label.pixmap().isNull() for t in g.tiles):
            return True
        time.sleep(0.02)
    return False


def test_add_scans_creates_tiles_with_names(qapp, scans):
    g = ScanGallery()
    try:
        assert g.add_scans(scans) == len(scans)
        assert g.count() == len(scans)
        assert g.paths() == [str(s) for s in scans]
        # дубликаты пропускаются
        assert g.add_scan(scans[0]) is None
        assert g.count() == len(scans)
        # подпись = имя файла
        first = g.tiles[0]
        assert isinstance(first, ScanTile)
        assert first.name_label.text() == scans[0].name
        assert first.info_label.text()  # размер файла подписан
        # миниатюра появляется (фон. поток) — дождаться или пересчитать синхронно
        first.refresh_thumbnail_sync()
        pm = first.thumb_label.pixmap()
        assert pm is not None and not pm.isNull()
        assert pm.width() == THUMB_BOX + 2
    finally:
        g.deleteLater()


def test_background_thumbnails_ready(qapp, scans):
    g = ScanGallery()
    try:
        g.add_scans(scans[:2])
        assert _wait_thumbs(g), "миниатюры не были получены из фонового потока"
    finally:
        g.deleteLater()


def test_selection_removal_clear(qapp, scans):
    g = ScanGallery()
    try:
        g.add_scans(scans)
        a, b, c = g.tiles
        g.handle_tile_press(a, ctrl=False, shift=False)
        assert a.selected and not b.selected
        g.handle_tile_press(c, ctrl=True, shift=False)   # Ctrl — множественное
        assert a.selected and c.selected
        g.select_range_to(b)                             # Shift — расширение диапазона
        assert all(t.selected for t in g.tiles)
        assert g.selected_paths() == g.paths()
        assert g.current_path() == str(c)  # якорь (последний клик) — «текущий» скан

        # Ctrl+клик по выделенной плитке снимает её с выделения
        g.handle_tile_press(b, ctrl=True, shift=False)
        assert not b.selected and a.selected and c.selected

        # одиночный клик сбрасывает предыдущее выделение
        g.handle_tile_press(a, ctrl=False, shift=False)
        assert a.selected and not c.selected

        assert g.remove_selected() == len(scans)
        assert g.count() == 0 and g.paths() == []
        assert g.current_path() is None

        g.add_scans(scans)
        g.clear()
        assert g.count() == 0
    finally:
        g.deleteLater()


# -------------------------------------------------------------- main window
def test_main_window_uses_gallery(qapp, scans, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    from sh_analyzer.gui.main_window import MainWindow

    win = MainWindow()
    try:
        gl = win.file_list
        assert isinstance(gl, ScanGallery)
        assert not hasattr(gl, "addItem"), "галерея не должна вести себя как QListWidget"

        # кнопки «Добавить файлы/папку» ведут в галерею через _add_file_item
        for p in scans:
            win._add_file_item(p)
        win._add_file_item(scans[0])  # дубликат
        assert gl.count() == len(scans)
        assert win.lbl_gallery_count.text() == f"сканов: {len(scans)}"

        # drag&drop путей (файлы + папка)
        win._on_urls_dropped([str(scans[1]), str(tmp_path)])
        assert gl.count() == len(scans)  # всё уже добавлено, дубликаты пропущены

        # удаление выбранных
        gl.handle_tile_press(gl.tiles[0], ctrl=False, shift=False)
        win._remove_selected()
        assert gl.count() == len(scans) - 1

        # предпросмотр по двойному клику
        activated: list[str] = []
        gl.scanActivated.connect(lambda p: activated.append(p))
        gl.tiles[0].doubleClicked.emit(gl.tiles[0])
        assert activated == [gl.paths()[0]]

        # очередь: пути берутся из галереи
        assert set(win.file_list.paths()) == {str(s) for s in scans[1:]}
    finally:
        win.deleteLater()
