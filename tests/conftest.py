"""Общие фикстуры pytest: sys.path для модуля synthetic, изоляция настроек."""
from __future__ import annotations

import os
import sys
from pathlib import Path

TESTS_DIR = Path(__file__).parent
if str(TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(TESTS_DIR))


import pytest  # noqa: E402


@pytest.fixture()
def isolated_env(tmp_path, monkeypatch):
    """Перенаправить все пути AppSettings во временную папку."""
    monkeypatch.setenv("SH_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("SH_INBOX_DIR", str(tmp_path / "data" / "inbox"))
    monkeypatch.setenv("SH_ARCHIVE_DIR", str(tmp_path / "data" / "archive"))
    monkeypatch.setenv("SH_RESULTS_DIR", str(tmp_path / "data" / "results"))
    monkeypatch.setenv("SH_GT_DIR", str(tmp_path / "data" / "gt"))
    monkeypatch.setenv("SH_QUEUE_DB", str(tmp_path / "data" / "queue.db"))
    monkeypatch.setenv("SH_INDEX_DB", str(tmp_path / "data" / "index.db"))
    monkeypatch.setenv("SH_LOG_FILE", str(tmp_path / "logs" / "test.log"))
    monkeypatch.delenv("SH_CONFIG_PATH", raising=False)
    from sh_analyzer import settings as settings_mod

    monkeypatch.setattr(settings_mod, "_settings", None)
    yield tmp_path
    os.environ.pop("SH_DATA_DIR", None)
