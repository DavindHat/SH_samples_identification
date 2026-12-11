"""Генерация миниатюр сканов для галереи главного окна.

Файлы читаются побайтово (``Path.read_bytes`` + ``cv2.imdecode``), поэтому кириллические
пути и пути с пробелами работают так же, как в остальном коде приложения.
Миниатюра вписывается в квадрат ``THUMB_BOX``×``THUMB_BOX`` с сохранением пропорций.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import cv2
import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap
from PySide6.QtWidgets import QGraphicsDropShadowEffect

from ..core.imaging import IMAGE_EXT

#: Сторона квадрата, в который вписывается миниатюра (лог. пиксели).
THUMB_BOX = 128


def _read_image(path: Path) -> np.ndarray | None:
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if not data:
        return None
    try:
        return cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_COLOR)
    except Exception:  # noqa: BLE001
        return None


def make_thumbnail_image(path: str | Path, box: int = THUMB_BOX) -> QImage | None:
    """Миниатюра скана, вписанная в квадрат ``box``×``box`` (пропорции сохраняются)."""
    p = Path(path)
    if not p.is_file():
        return None
    img = _read_image(p)
    if img is None or img.size == 0:
        return None

    h, w = img.shape[:2]
    scale = box / float(max(h, w))
    if scale < 1.0:
        interp = cv2.INTER_AREA
        new_w, new_h = max(1, int(round(w * scale))), max(1, int(round(h * scale)))
        img = cv2.resize(img, (new_w, new_h), interpolation=interp)

    rgb = np.ascontiguousarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
    h, w = rgb.shape[:2]
    qimg = QImage(rgb.data, w, h, 3 * w, QImage.Format.Format_RGB888).copy()
    return qimg


def thumbnail_pixmap(path: str | Path, box: int = THUMB_BOX, border: str = "#3c414a") -> QPixmap:
    """Пикмапа миниатюры фиксированного размера ``box``×``box`` на «подложке».

    Если файл не читается — возвращается заглушка с подписью, чтобы плитка не ломалась.
    """
    size = box + 2  # + рамка
    pm = QPixmap(size, size)
    pm.fill(QColor(border))
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

    img = make_thumbnail_image(path, box)
    if img is None or img.isNull():
        painter.fillRect(1, 1, size - 2, size - 2, QColor("#2b2e34"))
        painter.setPen(QColor("#9aa1ad"))
        painter.drawText(pm.rect(), Qt.AlignmentFlag.AlignCenter, "нет\nпревью")
    else:
        thumb = QPixmap.fromImage(img)
        x = 1 + (box - thumb.width()) // 2
        y = 1 + (box - thumb.height()) // 2
        painter.fillRect(1, 1, size - 2, size - 2, QColor("#17181b"))
        painter.drawPixmap(x, y, thumb)
    painter.end()
    return pm


def add_shadow(widget, radius: int = 14, opacity: int = 120) -> None:
    """Мягкая тень под плиткой (визуально отделяет её от фона)."""
    eff = QGraphicsDropShadowEffect(widget)
    eff.setBlurRadius(radius)
    eff.setColor(QColor(0, 0, 0, opacity))
    eff.setOffset(0, 2)
    widget.setGraphicsEffect(eff)


def cache_key(path: str | Path, box: int = THUMB_BOX) -> str:
    """Ключ кэша миниатюр: путь + mtime + размер + требуемый размер."""
    p = Path(path)
    try:
        st = p.stat()
        stamp = f"{st.st_mtime_ns}|{st.st_size}"
    except OSError:
        stamp = "?"
    raw = f"{str(p).lower()}|{stamp}|{box}".encode("utf-8")
    return hashlib.sha1(raw).hexdigest()[:24]


def is_supported(path: str | Path) -> bool:
    return Path(path).suffix.lower() in IMAGE_EXT
