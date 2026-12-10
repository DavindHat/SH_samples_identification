@echo off
chcp 65001 >nul
REM ============================================================
REM  SH Analyzer - первичная настройка окружения (Windows)
REM  Требуется Python 3.10-3.12 (64-бит), в PATH или через py launcher.
REM  Все бинарные зависимости ставятся готовыми wheels (--only-binary),
REM  локальная компиляция (Rust/MSVC) НЕ требуется.
REM ============================================================
setlocal
cd /d "%~dp0.."

echo [1/5] Создание виртуального окружения .venv ...
py -3 -m venv .venv 2>nul || python -m venv .venv
if errorlevel 1 (
    echo ОШИБКА: не найден Python 3.10+. Установите его с python.org и повторите.
    pause
    exit /b 1
)

call .venv\Scripts\activate.bat

echo [2/5] Обновление pip ...
python -m pip install --upgrade pip

echo [3/5] Установка зависимостей ТОЛЬКО бинарными wheels (включая GUI - PySide6) ...
pip install --only-binary=:all: -e ".[gui]"
if errorlevel 1 (
    echo Повторяем без флага only-binary ^(для редких платформ^)...
    pip install -e ".[gui]"
    if errorlevel 1 (
        echo ОШИБКА: установка зависимостей не удалась.
        echo Если ошибка "Failed building wheel for pydantic-core" - запустите scripts\fix_pydantic.bat
        pause
        exit /b 1
    )
)
REM pydantic и pydantic-core должны стоять строго согласованной парой,
REM иначе GUI падает с ImportError/ModuleNotFoundError по _pydantic_core.
pip install --no-cache-dir --only-binary=:all: "pydantic==2.9.2" "pydantic-core==2.23.4"
if errorlevel 1 (
    echo ОШИБКА: не удалось установить пару pydantic бинарно. Запустите scripts\fix_pydantic.bat
    pause
    exit /b 1
)

echo [4/5] Файл настроек .env ...
if not exist .env copy .env.example .env >nul
if not exist logs mkdir logs

echo [5/5] Проверка установки ...
python scripts\_smoke.py
if errorlevel 1 (
    echo ОШИБКА: пакеты не импортируются.
    echo   1) Запустите scripts\fix_pydantic.bat
    echo   2) Проверьте "Журнал защиты" Windows Defender - файл _pydantic_core.pyd
    echo      мог быть заблокирован; добавьте папку проекта в исключения и повторите.
    pause
    exit /b 1
)

echo.
echo Готово. Запуск интерфейса: scripts\run_gui.bat
pause
endlocal
