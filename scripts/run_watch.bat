@echo off
REM Слежение за папкой входящих сканов (inbox): новые файлы автоматически
REM ставятся в очередь Huey и архивируются. Требует запущенного run_worker.bat
setlocal
cd /d "%~dp0.."
if not exist .venv\Scripts\activate.bat (
    echo ОШИБКА: окружение не создано. Сначала запустите scripts\make_env.bat
    pause
    exit /b 1
)
call .venv\Scripts\activate.bat
sh-analyzer watch
endlocal
