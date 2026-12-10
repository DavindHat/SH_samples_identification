"""Тесты детектора образцов на синтетике."""
from __future__ import annotations

import cv2
import numpy as np
import pytest

from sh_analyzer.contracts.config import Config
from sh_analyzer.detect.samples import detect_samples
from synthetic import MM_PER_PX, make_scan


@pytest.fixture()
def scan_bgr(tmp_path):
    p = make_scan(tmp_path / "scan.png", n_samples=2, zones_per_sample=3)
    return cv2.imread(str(p))


def test_detect_two_samples(scan_bgr):
    cfg = Config()
    cfg.scale.auto_ruler = False
    regions, _warns = detect_samples(scan_bgr, cfg, MM_PER_PX)
    assert len(regions) == 2


def test_sample_areas_sane(scan_bgr):
    cfg = Config()
    regions, _ = detect_samples(scan_bgr, cfg, MM_PER_PX)
    for r in regions:
        assert r.mask.dtype in (np.uint8, bool)
        assert r.area_px > 0
        area_mm2 = r.area_px * MM_PER_PX * MM_PER_PX
        assert 500 < area_mm2 < 5000  # грубая проверка порядка величины


def test_no_samples_on_blank(tmp_path):
    blank = np.full((600, 900, 3), 235, dtype=np.uint8)
    cfg = Config()
    regions, _ = detect_samples(blank, cfg, MM_PER_PX)
    assert len(regions) == 0
