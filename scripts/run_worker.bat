@echo off
REM Запуск воркера очереди Huey (выполняет задачи, поставленные из GUI/inbox).
REM Можно запустить несколько копий этого скрипта параллельно.
setlocal
cd /d "%~dp0.."
if not exist .venv\Scripts\activate.bat (
    echo ОШИБКА: окружение не создано. Сначала запустите scripts\make_env.bat
    pause
    exit /b 1
)
call .venv\Scripts\activate.bat
echo Запуск Huey worker (Ctrl+C - остановка)...
huey_consumer sh_analyzer.queue.task.huey
endlocal
