@echo off
REM Запуск графического интерфейса SH Analyzer (без окна консоли).
REM Если нужно видеть ошибки в консоли - замените pythonw на python.
setlocal
cd /d "%~dp0.."
if not exist .venv\Scripts\activate.bat (
    echo ОШИБКА: окружение не создано. Сначала запустите scripts\make_env.bat
    pause
    exit /b 1
)
start "" .venv\Scripts\pythonw.exe -m sh_analyzer.gui
endlocal
