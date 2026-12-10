"""Быстрая самопроверка окружения (без GUI): запускать из venv на Windows.
Использование:  .venv/Scripts/python scripts/_smoke.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

checks = []


def check(name, fn):
    try:
        fn()
        checks.append((name, "OK", ""))
    except Exception as e:  # noqa: BLE001
        checks.append((name, "FAIL", f"{type(e).__name__}: {e}"))


check("pydantic + pydantic-core", lambda: (
    __import__("pydantic"),
    __import__("pydantic_core._pydantic_core", fromlist=["ArgsKwargs"]),
))
check("pydantic_settings", lambda: __import__("pydantic_settings"))
check("numpy/opencv/scipy", lambda: (
    __import__("numpy"), __import__("cv2"), __import__("scipy")))
check("huey", lambda: __import__("huey"))
check("pandas/openpyxl", lambda: (__import__("pandas"), __import__("openpyxl")))
check("matplotlib", lambda: __import__("matplotlib"))
check("watchdog", lambda: __import__("watchdog"))
check("sh_analyzer.contracts.config.Config", lambda: __import__(
    "sh_analyzer.contracts.config", fromlist=["Config"]).Config())
check("sh_analyzer.pipeline.analyze_scan", lambda: __import__(
    "sh_analyzer.pipeline", fromlist=["analyze_scan"]).analyze_scan)
check("sh_analyzer.queue.task.huey", lambda: __import__(
    "sh_analyzer.queue.task", fromlist=["huey"]).huey)
try:
    import PySide6
    check("PySide6", lambda: PySide6.__version__)
except ImportError:
    checks.append(("PySide6 (GUI)", "MISSING", "pip install PySide6 или -e \".[gui]\""))

w = max(len(c[0]) for c in checks)
bad = 0
for name, st, msg in checks:
    if st != "OK":
        bad += 1
    print(f"[{st:6}] {name:<{w}} {msg}")
print(f"\nPython: {sys.version.split()[0]}")
import pydantic, pydantic_core
print(f"pydantic={pydantic.VERSION} pydantic-core={pydantic_core.__version__}")
sys.exit(1 if bad else 0)
