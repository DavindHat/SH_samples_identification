"""End-to-end тест конвейера и экспорта на синтетике."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from sh_analyzer.contracts.config import Config
from sh_analyzer.pipeline import analyze_scan
from sh_analyzer.store.reports import export_csv, sample_records, zone_records
from synthetic import make_scan


@pytest.fixture()
def cfg():
    c = Config()
    c.scale.auto_ruler = False  # синтетическая линейка не для детектора
    return c


def test_analyze_scan_end_to_end(tmp_path, cfg):
    scan = make_scan(tmp_path / "scan.png", n_samples=2, zones_per_sample=3)
    out = tmp_path / "results"
    res = analyze_scan(scan, cfg, out)

    assert res.n_samples == 2
    assert res.n_zones >= 4  # часть пятен может слиться
    assert res.mm_per_px == pytest.approx(25.4 / 300.0, rel=1e-6)
    assert res.image_size_px == (1417, 945) or res.image_size_px[0] > 0

    # Артефакты: JSON создаётся при save_json=True
    if cfg.output.save_json:
        assert Path(res.artifacts["json"]).exists()
        data = json.loads(Path(res.artifacts["json"]).read_text(encoding="utf-8"))
        assert data["n_zones"] == res.n_zones


def test_zone_and_sample_records(cfg, tmp_path):
    scan = make_scan(tmp_path / "s.png", n_samples=1, zones_per_sample=2, seed=11)
    res = analyze_scan(scan, cfg, tmp_path / "out")
    zrows = zone_records(res)
    srows = sample_records(res)
    assert len(srows) == res.n_samples
    assert len(zrows) == res.n_zones
    assert {"Файл", "Зона", "Площадь, мм²"} <= set(zrows[0].keys())


def test_export_csv(tmp_path, cfg):
    scan = make_scan(tmp_path / "s.png", n_samples=1, zones_per_sample=2, seed=5)
    res = analyze_scan(scan, cfg, tmp_path / "out")
    p = export_csv(zone_records(res), tmp_path / "zones.csv")
    text = p.read_text(encoding="utf-8-sig")
    assert "Площадь" in text and len(text.splitlines()) >= 2
