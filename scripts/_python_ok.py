"""Проверка совместимости интерпретатора Python для SH Analyzer.

Использование:  python scripts/_python_ok.py [требуемая_макс_версия]
Код возврата 0 — окружение подходит, 1 — нет. В venv проверяется базовый
интерпретатор (sys._base_executable), т.к. pip скачивает wheels именно под него.
"""
import os
import struct
import sys

MAX_MINOR = int(sys.argv[1]) if len(sys.argv) > 1 else 12  # по умолчанию 3.12
MIN_MINOR = 10

base = getattr(sys, "_base_executable", None) or sys.executable
try:
    import tomllib
except ImportError:
    tomllib = None

spec = ""
if tomllib and os.path.isfile("pyproject.toml"):
    with open("pyproject.toml", "rb") as fh:
        spec = tomllib.load(fh).get("project", {}).get("requires-python", "")

bits = struct.calcsize("P") * 8
ver = sys.version_info
print(f"Интерпретатор : {base}")
print(f"Версия        : {ver.major}.{ver.minor}.{ver.micro}")
print(f"Разрядность   : {bits} bit")
if spec:
    print(f"Требование    : {spec} (проверяем 3.{MIN_MINOR}..3.{MAX_MINOR}, 64-bit)")

problems = []
if bits != 64:
    problems.append("Нужен 64-битный Python.")
if not (ver.major == 3 and MIN_MINOR <= ver.minor <= MAX_MINOR):
    problems.append(
        f"Поддерживается только Python 3.{MIN_MINOR}–3.{MAX_MINOR} (для более новых версий\n"
        "  нет готовых бинарных pydantic-core/numpy/opencv — pip попытается собрать их из\n"
        "  исходников, что требует Rust и обычно заканчивается ошибкой)."
    )

if problems:
    print("\nОШИБКА: этот Python не подходит:")
    for p in problems:
        print("  - " + p)
    print("\nЧто сделать:\n"
          "  1) Скачайте установщик Python 3.12.x amd64 с https://www.python.org/downloads/\n"
          "     (или 'py -3.12' если он уже установлен).\n"
          "  2) Удалите текущее окружение:  rmdir /s /q .venv\n"
          "  3) Создайте заново:            py -3.12 -m venv .venv\n"
          "  4) Повторите установку:        scripts\\make_env.bat")
    raise SystemExit(1)

print("OK: Python подходит для SH Analyzer.")
