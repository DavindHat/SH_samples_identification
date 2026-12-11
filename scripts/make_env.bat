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

REM --- [0] Выбор подходящего интерпретатора Python (нужен 3.10-3.12 x64).
REM     Для Python 3.13+ нет готовых бинарных pydantic-core/numpy/older wheels,
REM     pip полезёт собирать их из исходников (нужен Rust) и установка упадёт.
set "PYCMD="
for %%V in (3.12 3.11 3.10 3.13 3.14 3.15) do (
    if not defined PYCMD (
        py -%%V -c "import sys; raise SystemExit(0 if (3,10)<=sys.version_info[:2]<=(3,12) else 1)" >nul 2>&1 && set "PYCMD=py -%%V"
    )
)
if not defined PYCMD (
    python -c "import sys; raise SystemExit(0 if (3,10)<=sys.version_info[:2]<=(3,12) else 1)" >nul 2>&1 && set "PYCMD=python"
)
if defined PYCMD goto :have_py
echo Не найден Python 3.10-3.12 (64-бит). Найденные интерпретаторы проверяются ниже.
for %%V in (3 3.13 3.14 3.15) do (
    py -%%V -c "import sys; print(sys.version)" 2>nul && (
        echo   ^! py -%%V не поддерживается проектом
    )
)
echo.
echo Установите Python 3.12.x ^(64-бит^) с https://www.python.org/downloads/
echo ^(отметьте "Add python.exe to PATH"^) и запустите этот скрипт снова.
pause
exit /b 1
:have_py
echo Использую интерпретатор: %PYCMD%
%PYCMD% scripts\_python_ok.py
if errorlevel 1 (
    echo ОШИБКА: интерпретатор не подходит для проекта.
    pause
    exit /b 1
)

echo [1/5] Создание виртуального окружения .venv ...
if exist .venv rmdir /s /q .venv
%PYCMD% -m venv .venv
if errorlevel 1 (
    echo ОШИБКА: не удалось создать виртуальное окружение.
    echo Попробуйте вручную:  %PYCMD% -m venv .venv
    pause
    exit /b 1
)

call .venv\Scripts\activate.bat

echo [2/5] Обновление pip ...
python -m pip install --upgrade pip

echo [3/5] Установка зависимостей ТОЛЬКО бинарными wheels (включая GUI - PySide6) ...
pip install --only-binary=:all: -e ".[gui]"
if errorlevel 1 (
    echo ОШИБКА: установка зависимостей не удалась.
    echo Чаще всего причина - неподходящая версия Python ^(нужен 3.10-3.12 x64^):
    echo для более новых версий нет готовых wheels pydantic-core==2.23.4, и pip
    echo пытается собрать пакет из исходников ^(нужен Rust^).
    echo Проверьте:  .venv\Scripts\python -c "import sys; print(sys.version)"
    echo Затем выполните scripts\fix_pydantic.bat или пересоздайте .venv этим скриптом.
    pause
    exit /b 1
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
