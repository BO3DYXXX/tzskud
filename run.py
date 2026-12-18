"""Cross-platform launcher for TZ Studio (Windows / macOS / Linux)."""

from __future__ import annotations

import argparse
import socket
import threading
import time
import webbrowser

import uvicorn


def _get_lan_ip() -> str | None:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except OSError:
        return None


def _open_browser_delayed(url: str) -> None:
    time.sleep(1.1)
    webbrowser.open(url)


def main() -> None:
    parser = argparse.ArgumentParser(description="TZ Studio — Генератор ТЗ СКУД")
    parser.add_argument("--host", default="0.0.0.0", help="Host to bind (default: 0.0.0.0 for LAN access)")
    parser.add_argument("--port", type=int, default=8000, help="HTTP port (default: 8000)")
    parser.add_argument("--no-browser", action="store_true", help="Do not open browser automatically")
    args = parser.parse_args()

    url = f"http://127.0.0.1:{args.port}"
    print(f"TZ Studio запущен локально: {url}")
    if args.host == "0.0.0.0":
        lan_ip = _get_lan_ip()
        if lan_ip:
            print(f"Доступ в локальной сети: http://{lan_ip}:{args.port}")
    elif args.host != "127.0.0.1":
        print(f"Доступ по адресу: http://{args.host}:{args.port}")

    if not args.no_browser:
        threading.Thread(target=_open_browser_delayed, args=(url,), daemon=True).start()

    uvicorn.run("app.main:app", host=args.host, port=args.port, reload=False)


if __name__ == "__main__":
    main()
