"""El camino por internet hasta la PC del que hostea (túnel gratis de Cloudflare).

``cloudflared`` abre una conexión *hacia afuera* y Cloudflare da una dirección
``https://….trycloudflare.com`` que llega solo al puerto de la sala. No hay que
tocar el router ni abrir puertos. La dirección cambia cada vez.

El programa se baja una sola vez, de la página oficial, en una versión fija, y
no se ejecuta si su huella SHA-256 no es la esperada.
"""

from __future__ import annotations

import hashlib
import platform
import re
import shutil
import subprocess  # nosec B404
import threading
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Final

VERSION: Final = "2026.12.2"
_BASE: Final = f"https://github.com/cloudflare/cloudflared/releases/download/{VERSION}/"
#: (sistema, procesador) -> (archivo, SHA-256)
DESCARGAS: Final = {
    ("Windows", "AMD64"): (
        "cloudflared-windows-amd64.exe",
        "6957105acaf646bd45a85f651057bde93738a7124dc41d6324f8abfe530a7264",
    ),
    ("Linux", "x86_64"): (
        "cloudflared-linux-amd64",
        "758796d8fdea3c095a6899865e50a7a80b99d12d63a6e0e881ac14dcb1da51c2",
    ),
}
_DIRECCION = re.compile(r"https://([a-z0-9-]+\.trycloudflare\.com)")
_CONECTADO = "Registered tunnel connection"


class TunelError(Exception):
    pass


def _huella(path: Path) -> str:
    with path.open("rb") as fh:
        return hashlib.file_digest(fh, "sha256").hexdigest()


def conseguir_programa(carpeta: Path) -> Path:
    """La ruta de ``cloudflared``: el ya bajado, uno nuevo, o el instalado."""
    pedido = DESCARGAS.get((platform.system(), platform.machine()))
    if pedido is None:
        instalado = shutil.which("cloudflared")
        if instalado:
            return Path(instalado)
        raise TunelError("En esta computadora hay que instalar cloudflared a mano.")
    archivo, huella = pedido
    destino = carpeta / f"{VERSION}-{archivo}"
    if destino.exists() and _huella(destino) == huella:
        return destino
    carpeta.mkdir(parents=True, exist_ok=True)
    parcial = destino.with_suffix(".parcial")
    try:
        with (
            urllib.request.urlopen(_BASE + archivo, timeout=60) as r,  # nosec B310
            parcial.open("wb") as fh,
        ):
            shutil.copyfileobj(r, fh)
    except OSError as exc:
        parcial.unlink(missing_ok=True)
        raise TunelError(
            "No pude bajar el programa que conecta por internet. Revisá la conexión."
        ) from exc
    if _huella(parcial) != huella:
        parcial.unlink(missing_ok=True)
        raise TunelError("El programa bajado no es el original, así que no lo usé.")
    parcial.chmod(0o755)
    parcial.replace(destino)
    return destino


class Tunel:
    """Un ``cloudflared`` andando. ``avisar(estado, dato)`` se llama desde otro
    hilo con ``bajando``, ``conectando``, ``lista`` (dato: el host) o ``error``."""

    def __init__(self, puerto: int, carpeta: Path, avisar: Callable[[str, str], None]) -> None:
        self.puerto = puerto
        self.carpeta = carpeta
        self.avisar = avisar
        self._proceso: subprocess.Popen[str] | None = None
        self._cerrado = False
        self._candado = threading.Lock()

    def abrir(self) -> None:
        threading.Thread(target=self._correr, daemon=True).start()

    def cerrar(self) -> None:
        with self._candado:
            self._cerrado = True
            proceso = self._proceso
        if proceso is not None and proceso.poll() is None:
            proceso.terminate()
            try:
                proceso.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proceso.kill()

    def _correr(self) -> None:
        try:
            self.avisar("bajando", "")
            programa = conseguir_programa(self.carpeta)
            # Una configuración propia vacía: la que pudiera tener el usuario
            # en su carpeta personal cambia (o impide) este tipo de túnel.
            config = self.carpeta / "sala.yml"
            config.write_text("{}\n", encoding="utf-8")
            self._seguir(programa, config)
        except (TunelError, OSError) as exc:
            if not self._cerrado:
                texto = str(exc) if isinstance(exc, TunelError) else "No pude abrir la conexión."
                self.avisar("error", texto)

    def _seguir(self, programa: Path, config: Path) -> None:
        with self._candado:
            if self._cerrado:
                return
            self._proceso = subprocess.Popen(  # nosec B603
                [
                    str(programa),
                    "--config",
                    str(config),
                    "tunnel",
                    "--no-autoupdate",
                    "--url",
                    f"http://127.0.0.1:{self.puerto}",
                ],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            proceso = self._proceso
        self.avisar("conectando", "")
        host = ""
        assert proceso.stderr is not None
        for linea in proceso.stderr:
            m = _DIRECCION.search(linea)
            if m and m.group(1) != "api.trycloudflare.com":
                host = m.group(1)
            if host and _CONECTADO in linea:
                self.avisar("lista", host)
        if not self._cerrado:
            raise TunelError("Se cortó la conexión por internet. Tocá «Reintentar».")


__all__ = ["DESCARGAS", "Tunel", "TunelError", "conseguir_programa"]
