"""Генератор синтетических сканов для тестов.

Изображение имитирует реальный скан: светлая подложка, слева полоса линейки
с тёмными штрихами, правее — тёмные прямоугольные образцы (металлизированная
плёнка) с яркими тёплыми пятнами (зоны самовосстановления).
"""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

DPI = 300.0
MM_PER_PX = 25.4 / DPI


def make_scan(
    path: str | Path,
    *,
    width_mm: float = 120.0,
    height_mm: float = 80.0,
    n_samples: int = 2,
    zones_per_sample: int = 3,
    dpi: float = DPI,
    seed: int = 42,
) -> Path:
    """Сгенерировать PNG-скан; вернуть путь к нему."""
    rng = np.random.default_rng(seed)
    s = 25.4 / dpi  # мм/px
    W = int(width_mm / s)
    H = int(height_mm / s)

    img = np.full((H, W, 3), 235, dtype=np.uint8)  # BGR, светлая подложка

    # --- Полоса линейки слева ---
    ruler_w = int(W * 0.08)
    img[:, :ruler_w] = 250
    tick_h = max(2, int(0.2 / s))
    for x in range(0, ruler_w - 2, max(1, int(1.0 / s))):  # штрихи каждые ~1 мм
        cv2.line(img, (x, 0), (x, tick_h * 3), (20, 20, 20), 1)

    # --- Образцы: тёмные прямоугольники ---
    left0 = int(ruler_w + (W - ruler_w) * 0.06)
    area_w = W - left0 - int(W * 0.04)
    step = max(1, area_w // max(n_samples, 1))
    sm_w = int(step * 0.7)
    sm_h = int(H * 0.55)
    y0 = (H - sm_h) // 2
    centers: list[tuple[int, int]] = []
    for i in range(n_samples):
        x0 = left0 + i * step
        x1 = min(x0 + sm_w, W - 2)
        img[y0:y0 + sm_h, x0:x1] = (60, 55, 45)  # сине-серая металлизация
        centers.append(((x0 + x1) // 2, y0 + sm_h // 2))

    # --- Зоны СВ: тёплые (R > B) яркие пятна ---
    r_px = max(2, int(0.4 / s))  # диаметр ~0.8 мм
    for cx, cy in centers:
        for _ in range(zones_per_sample):
            zx = int(rng.integers(cx - sm_w // 3, cx + sm_w // 3))
            zy = int(rng.integers(y0 + sm_h // 4, y0 + 3 * sm_h // 4))
            color = (40, 140, 235)  # тёплое: R сильно больше B
            cv2.circle(img, (zx, zy), r_px, color, -1)

    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    ok = cv2.imwrite(str(p), img)
    assert ok, f"Не удалось записать {p}"
    return p
