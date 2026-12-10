@echo off
chcp 65001 >nul
REM ============================================================
REM  SH Analyzer - починка pydantic в .venv (без Rust и антивируса)
REM  Применять при ошибках:
REM    ImportError: cannot import name 'ArgsKwargs' from 'pydantic_core._pydantic_core'
REM    ModuleNotFoundError: No module named 'pydantic_core._pydantic_core'
REM    ERROR: Failed building wheel for pydantic-core
REM  Решение: ставим ТОЛЬКО готовые бинарные wheels (--only-binary),
REM  pip никогда не пытается собирать pydantic-core из исходников.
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
pip cache purge >nul 2>&1

echo [3/3] Устанавливаем согласованную пару БИНАРНЫМИ wheels ...
pip install --no-cache-dir --force-reinstall --only-binary=:all: "pydantic==2.9.2" "pydantic-core==2.23.4" "pydantic-settings>=2.6,<3"
if errorlevel 1 (
    echo.
    echo ОШИБКА: установка не удалась даже в бинарном режиме.
    echo   1) Убедитесь, что Python 64-битный и версии 3.10-3.12
    echo      ^(.venv\Scripts\python -c "import sys; print(sys.version)"^).
    echo   2) Возможна блокировка файла _pydantic_core.pyd антивирусом:
    echo      откройте "Безопасность Windows" -> "Защита от вирусов" ->
    echo      "Журнал защиты" и восстановите/разрешите файл, либо добавьте
    echo      папку проекта в исключения. Отключать антивирус НЕ требуется.
    echo   3) Крайний случай: rmdir /s /q .venv и заново scripts\make_env.bat
    pause
    exit /b 1
)

echo.
echo Проверка:
python -c "import pydantic, pydantic_core; print('OK: pydantic', pydantic.VERSION, '/ pydantic-core', pydantic_core.__version__)"
if errorlevel 1 (
    echo ОШИБКА: пакеты по-прежнему не импортируются.
    echo   Скорее всего антивирус удалил _pydantic_core.pyd сразу после установки.
    echo   Добавьте папку проекта ^(особенно .venv\Lib\site-packages^) в исключения
    echo   Windows Defender, затем повторите запуск этого скрипта.
    pause
    exit /b 1
)

echo.
echo Готово. Теперь можно запускать GUI: scripts\run_gui.bat
pause
endlocal
