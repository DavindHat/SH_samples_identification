"""Тесты детектора зон СВ на синтетике."""
from __future__ import annotations

import cv2
import numpy as np
import pytest

from sh_analyzer.contracts.config import Config
from sh_analyzer.detect.spots import detect_spots, warmth
from synthetic import MM_PER_PX, make_scan


@pytest.fixture()
def scan():
    img = make_scan("tests/_tmp_spot_scan.png", n_samples=1, zones_per_sample=4, seed=7)
    bgr = cv2.imread(str(img))
    mask = np.zeros(bgr.shape[:2], dtype=np.uint8)
    H, W = bgr.shape[:2]
    mask[int(H * 0.2):int(H * 0.8), int(W * 0.15):int(W * 0.95)] = 255
    return bgr, mask


def test_warmth_positive_on_hot_spots(scan):
    bgr, mask = scan
    w = warmth(bgr)
    inside = w[mask > 0]
    assert float(inside.max()) > 0  # тёплые пятна дают положительную "теплоту"


def test_detect_spots_finds_zones(scan):
    bgr, mask = scan
    cfg = Config()
    spots, _dbg = detect_spots(bgr, mask, cfg, MM_PER_PX)
    assert len(spots) >= 2  # часть мелких пятен может слиться/отсеяться


def test_no_spots_on_uniform():
    bgr = np.full((400, 600, 3), (60, 55, 45), dtype=np.uint8)
    mask = np.ones((400, 600), dtype=np.uint8) * 255
    cfg = Config()
    spots, _ = detect_spots(bgr, mask, cfg, MM_PER_PX)
    assert len(spots) == 0
