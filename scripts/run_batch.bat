@echo off
REM Пакетная обработка папки со сканами без GUI (синхронно).
REM Использование: run_batch.bat <папка_со_сканами> [папка_результатов]
setlocal
cd /d "%~dp0.."
if not exist .venv\Scripts\activate.bat (
    echo ОШИБКА: окружение не создано. Сначала запустите scripts\make_env.bat
    pause
    exit /b 1
)
call .venv\Scripts\activate.bat
if "%~1"=="" (
    echo Использование: run_batch.bat ^<папка_со_сканами^> [папка_результатов]
    echo Пример: run_batch.bat data\scans data\results
    pause
    exit /b 1
)
if "%~2"=="" (set OUT=data\results) else (set OUT=%~2)
sh-analyzer batch "%~1" --out "%OUT%"
pause
endlocal
