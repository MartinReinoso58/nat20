from __future__ import annotations

import argparse
import contextlib
import json
import os
import socket
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

import uvicorn

from nat20_bridge import app as app_mod
from nat20_bridge.app import create_app, huella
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


def _cerrar_si_es_viejo(url: str, data_dir: Path) -> bool:
    """Si en el puerto hay un Nat20 de otra versión (quedó abierto de antes de
    actualizar), lo cierra para arrancar el nuevo. True si quedó libre."""
    try:
        # Con una simulación pesada en marcha puede tardar en contestar.
        with urllib.request.urlopen(url + "v1/health", timeout=20) as r:
            otra = json.loads(r.read()).get("huella")
    except (OSError, ValueError):
        sys.stderr.write(
            "Hay un Nat20 abierto que no contesta: cerrá su ventana negra y abrí de nuevo.\n"
        )
        return False
    if otra == huella():
        return False
    sys.stderr.write("Hay un Nat20 de otra versión abierto: lo cierro para abrir el nuevo.\n")
    try:
        clave = (data_dir / ".clave-apagar").read_text(encoding="utf-8").strip()
        pedido = urllib.request.Request(
            url + "v1/apagar", method="POST", headers={"x-nat20-clave": clave}
        )
        urllib.request.urlopen(pedido, timeout=20).close()
    except OSError:
        sys.stderr.write("No pude cerrarlo: cerrá la ventana negra de Nat20 y abrilo de nuevo.\n")
        return False
    host, puerto = url.split("//")[1].rstrip("/").split(":")
    for _ in range(40):
        if not _en_uso(host, int(puerto)):
            return True
        time.sleep(0.25)
    return False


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
    if _en_uso(args.host, args.port) and not _cerrar_si_es_viejo(url, args.data_dir):
        # Ya hay un Nat20 de esta misma versión abierto: solo mostrarlo.
        if args.abrir:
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
    # Sin registro de cada pedido: en Windows, un clic en la ventana negra la
    # pausa, y con el registro prendido el servidor se queda esperando.
    _servir(app, args.host, args.port)


def _servir(app: object, host: str, port: int) -> None:  # pragma: no cover
    """Arranca el servidor y lo deja a mano para que /v1/apagar lo cierre con
    el apagado normal (en Windows, un corte a la fuerza termina con error y la
    ventana negra queda mostrando «Algo salió mal»)."""
    servidor = uvicorn.Server(uvicorn.Config(app, host=host, port=port, access_log=False))  # type: ignore[arg-type]
    app_mod.SERVIDOR = servidor
    # Como uvicorn.run: Ctrl+C cierra limpio, y si no llegó a arrancar
    # (puerto ocupado) sale con error.
    with contextlib.suppress(KeyboardInterrupt):
        servidor.run()
    if not servidor.started:
        sys.exit(3)
