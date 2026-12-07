@echo off
chcp 65001 >nul
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [TZ Studio] Создание виртуального окружения...
    python -m venv .venv
    .venv\Scripts\python.exe -m pip install -r requirements.txt
)

echo [TZ Studio] Запуск сервера...
.venv\Scripts\python.exe run.py %*
