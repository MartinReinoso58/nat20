from __future__ import annotations

import argparse
import os
import socket
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

import uvicorn

from nat20_bridge.app import create_app
from nat20_bridge.state import DEFAULT_MAX_COMBATS, BridgeState


def _at_least_one(text: str) -> int:
    try:
        value = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"must be a whole number, got {text!r}") from None
    if value < 1:
        raise argparse.ArgumentTypeError(f"must be at least 1, got {value}")
    return value


def _en_uso(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.5)
        return sock.connect_ex((host, port)) == 0


def _abrir_cuando_este(url: str) -> None:
    """Abre el navegador en la interfaz apenas el bridge contesta."""
    for _ in range(120):
        try:
            with urllib.request.urlopen(url + "v1/health", timeout=1):
                break
        except OSError:
            time.sleep(0.5)
    webbrowser.open(url)


def main() -> None:
    parser = argparse.ArgumentParser(prog="nat20-bridge")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8020)
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path.home() / ".nat20-bridge",
        help="where homebrew.json persists",
    )
    parser.add_argument(
        "--max-combats",
        type=_at_least_one,
        default=DEFAULT_MAX_COMBATS,
        help="how many combats stay live; starting one more ends the least recently used",
    )
    parser.add_argument(
        "--edicion",
        choices=("2014", "2024"),
        default="2014" if os.environ.get("NAT20_EDITION") == "2014" else "2024",
        help="reglas al arrancar la primera vez (después se cambia con PUT /v1/modos)",
    )
    parser.add_argument(
        "--abrir",
        action="store_true",
        help="abre la interfaz en el navegador (si Nat20 ya está abierto, solo la abre)",
    )
    args = parser.parse_args()
    url = f"http://{'127.0.0.1' if args.host in ('0.0.0.0', '') else args.host}:{args.port}/"
    if args.abrir and _en_uso(args.host, args.port):
        webbrowser.open(url)
        return
    if args.abrir:
        threading.Thread(target=_abrir_cuando_este, args=(url,), daemon=True).start()
    args.data_dir.mkdir(parents=True, exist_ok=True)
    state = BridgeState(
        homebrew_path=args.data_dir / "homebrew.json",
        max_combats=args.max_combats,
        default_edition=args.edicion,
    )
    app = create_app(state)
    uvicorn.run(app, host=args.host, port=args.port)  # pragma: no cover
