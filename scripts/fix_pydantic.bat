@echo off
chcp 65001 >nul
REM ============================================================
REM  SH Analyzer - починка рассогласованного pydantic в .venv
REM  Применять при ошибках:
REM    ImportError: cannot import name 'ArgsKwargs' from 'pydantic_core._pydantic_core'
REM    ModuleNotFoundError: No module named 'pydantic_core._pydantic_core'
REM ============================================================
setlocal
cd /d "%~dp0.."

if not exist .venv\Scripts\activate.bat (
    echo ОШИБКА: виртуальное окружение .venv не найдено. Сначала запустите scripts\make_env.bat
    pause
    exit /b 1
)
call .venv\Scripts\activate.bat

echo [1/3] Удаляем старые копии pydantic ...
pip uninstall -y pydantic pydantic-core pydantic-settings

echo [2/3] Чистим кэш pip ...
pip cache purge

echo [3/3] Устанавливаем согласованную пару пакетов ...
pip install --no-cache-dir --force-reinstall "pydantic==2.11.7" "pydantic-core==2.33.2" "pydantic-settings>=2.6,<3"
if errorlevel 1 (
    echo ОШИБКА: установка не удалась. Отключите антивирус на время установки и повторите.
    pause
    exit /b 1
)

echo.
echo Проверка:
python -c "import pydantic, pydantic_core; print('OK: pydantic', pydantic.VERSION, '/ pydantic-core', pydantic_core.__version__)"
if errorlevel 1 (
    echo ОШИБКА: пакеты по-прежнему не импортируются.
    echo   1) Удалите папку .venv целиком и выполните scripts\make_env.bat заново.
    echo   2) Добавьте папку проекта и .venv в исключения антивируса / Windows Defender.
    pause
    exit /b 1
)

echo.
echo Готово. Теперь можно запускать GUI: scripts\run_gui.bat
pause
endlocal
