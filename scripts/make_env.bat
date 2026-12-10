@echo off
REM ============================================================
REM  SH Analyzer - первичная настройка окружения (Windows)
REM  Требуется Python 3.10+ (в PATH или py launcher)
REM ============================================================
setlocal
cd /d "%~dp0.."

echo [1/4] Создание виртуального окружения .venv ...
py -3 -m venv .venv 2>nul || python -m venv .venv
if errorlevel 1 (
    echo ОШИБКА: не найден Python 3.10+. Установите его с python.org и повторите.
    pause
    exit /b 1
)

call .venv\Scripts\activate.bat

echo [2/4] Установка зависимостей (включая GUI - PySide6) ...
python -m pip install --upgrade pip
pip install -e ".[gui]"
if errorlevel 1 (
    echo ОШИБКА: установка зависимостей не удалась.
    pause
    exit /b 1
)
REM pydantic и pydantic-core должны стоять строго согласованной парой,
REM иначе GUI падает с ImportError: cannot import name 'ArgsKwargs'...
pip install "pydantic==2.11.7" "pydantic-core==2.33.2"

echo [3/4] Файл настроек .env ...
if not exist .env copy .env.example .env >nul
if not exist logs mkdir logs

echo [4/4] Проверка установки ...
python -c "import sh_analyzer, PySide6; print('OK: sh_analyzer + PySide6', PySide6.__version__)"
if errorlevel 1 (
    echo ОШИБКА: пакеты не импортируются.
    pause
    exit /b 1
)

echo.
echo Готово. Запуск интерфейса: scripts\run_gui.bat
pause
endlocal
