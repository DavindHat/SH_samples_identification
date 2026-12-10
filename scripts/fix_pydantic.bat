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
echo [1/4] Проверка интерпретатора .venv ...
REM Если .venv построен на Python 3.13+, готовых wheels pydantic-core==2.23.4
REM нет - сначала пересоздайте окружение: rmdir /s /q .venv и scripts\make_env.bat
.venv\Scripts\python scripts\_python_ok.py
if errorlevel 1 (
    echo.
    echo ОШИБКА: текущий .venv создан на неподдерживаемой версии Python.
    echo Решение: удалите окружение и создайте заново на Python 3.10-3.12 ^(64-бит^):
    echo     rmdir /s /q .venv
    echo     scripts\make_env.bat
    pause
    exit /b 1
)

call .venv\Scripts\activate.bat

echo [2/4] Удаляем старые копии pydantic ...
pip uninstall -y pydantic pydantic-core pydantic-settings

echo [3/4] Чистим кэш pip ...
pip cache purge >nul 2>&1

echo [4/4] Устанавливаем согласованную пару БИНАРНЫМИ wheels ...
pip install --no-cache-dir --force-reinstall --only-binary=:all: "pydantic==2.9.2" "pydantic-core==2.23.4" "pydantic-settings>=2.6,<3"
if errorlevel 1 (
    echo.
    echo ОШИБКА: установка не удалась даже в бинарном режиме.
    echo   1) Скорее всего .venv создан на Python 3.13+ ^(для него нет wheels
    echo      pydantic-core==2.23.4^). Проверьте:
    echo      .venv\Scripts\python -c "import sys; print(sys.version)"
    echo      Если версия выше 3.12 - выполните:  rmdir /s /q .venv  и затем
    echo      scripts\make_env.bat ^(он сам подберёт Python 3.10-3.12^).
    echo   2) Возможна блокировка файла _pydantic_core.pyd антивирусом:
    echo      откройте "Безопасность Windows" -> "Защита от вирусов" ->
    echo      "Журнал защиты" и восстановите/разрешите файл, либо добавьте
    echo      папку проекта в исключения. Отключать антивирус НЕ требуется.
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
