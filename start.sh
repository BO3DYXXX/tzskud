#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -x ".venv/bin/python" ]; then
  echo "[TZ Studio] Создание виртуального окружения..."
  python3 -m venv .venv
  .venv/bin/python -m pip install -r requirements.txt
fi

echo "[TZ Studio] Запуск сервера..."
.venv/bin/python run.py "$@"
