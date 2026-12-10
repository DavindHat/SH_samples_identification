"""Тесты модуля core.geometry."""
from __future__ import annotations

import numpy as np

from sh_analyzer.core.geometry import (
    area_px_to_mm2,
    mm_to_px,
    px_to_mm,
    reading_order,
    sample_basis,
    to_frame,
)


def test_mm_px_roundtrip():
    s = 25.4 / 300.0
    assert abs(px_to_mm(mm_to_px(10.0, s), s) - 10.0) < 0.01


def test_area_conversion():
    s = 0.1
    assert abs(area_px_to_mm2(100, s) - 1.0) < 1e-12


def test_mm_to_px_min_one():
    assert mm_to_px(0.0, 0.1) == 1


def test_sample_basis_returns_orthonormal():
    mask = np.zeros((400, 600), dtype=np.uint8)
    mask[100:300, 150:450] = 255
    c, e_short, e_long, tilt = sample_basis(mask, mode="sample")
    assert len(c) == 2
    n1 = float(np.hypot(*e_short))
    n2 = float(np.hypot(*e_long))
    assert abs(n1 - 1.0) < 1e-6 and abs(n2 - 1.0) < 1e-6
    assert abs(float(e_short @ e_long)) < 1e-6
    assert e_long[1] <= 0  # "вверх" по изображению


def test_sample_basis_empty_raises():
    import pytest

    with pytest.raises(ValueError):
        sample_basis(np.zeros((50, 50), dtype=np.uint8))


def test_to_frame_center_is_origin():
    mask = np.zeros((400, 600), dtype=np.uint8)
    mask[100:300, 150:450] = 255
    c, e_short, e_long, _tilt = sample_basis(mask, mode="scan")
    pts = to_frame([c], c, e_short, e_long, 0.1)
    assert np.allclose(pts, [[0.0, 0.0]], atol=1e-9)


def test_reading_order_top_to_bottom_left_to_right():
    h = 900
    m_low = np.zeros((h, 500), dtype=np.uint8)
    m_low[500:800, 100:200] = 255
    m_high_right = np.zeros((h, 500), dtype=np.uint8)
    m_high_right[100:400, 300:450] = 255
    m_high_left = np.zeros((h, 500), dtype=np.uint8)
    m_high_left[100:400, 20:120] = 255
    ordered = reading_order([m_low, m_high_right, m_high_left], h)
    assert ordered[0] is m_high_left   # верхняя строка, левее
    assert ordered[1] is m_high_right  # верхняя строка, правее
    assert ordered[2] is m_low         # нижняя строка
