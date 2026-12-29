"""El camino por internet hasta la PC del que hostea (túnel gratis de Cloudflare).

``cloudflared`` abre una conexión *hacia afuera* y Cloudflare da una dirección
``https://….trycloudflare.com`` que llega solo al puerto de la sala. No hay que
tocar el router ni abrir puertos. La dirección cambia cada vez.

El programa se baja una sola vez, de la página oficial, en una versión fija, y
no se ejecuta si su huella SHA-256 no es la esperada.
"""

from __future__ import annotations

import contextlib
import hashlib
import http.client
import platform
import re
import shutil
import subprocess  # nosec B404
import threading
import time
import urllib.request
from collections import deque
from collections.abc import Callable, Iterable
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
#: Segundos para conectar antes de probar por el otro camino, o de avisar.
ESPERA: float = 45.0
_CORTADO: Final = "Se cortó la conexión por internet. Tocá «Reintentar»."
_BLOQUEADO: Final = (
    "Algo en esta computadora o en la red (el antivirus, el firewall o el router) no deja "
    "salir la conexión de la partida. Tocá «Reintentar»; si sigue igual, probá con otra red, "
    "como la del celular."
)


class TunelError(Exception):
    pass


def _huella(path: Path) -> str:
    with path.open("rb") as fh:
        return hashlib.file_digest(fh, "sha256").hexdigest()


def _anotar(carpeta: Path, lineas: Iterable[str]) -> None:
    """Deja el motivo de la última falla en un archivo, para poder ayudar."""
    with contextlib.suppress(OSError):
        (carpeta / "ultima-falla.txt").write_text("\n".join(lineas) + "\n", encoding="utf-8")


def _bajar(url: str, destino: Path, avance: Callable[[int], None]) -> None:
    try:
        with (
            urllib.request.urlopen(url, timeout=30) as r,  # nosec B310
            destino.open("wb") as fh,
        ):
            total, hecho, ultimo = int(r.headers.get("Content-Length") or 0), 0, -1
            while parte := r.read(256 * 1024):
                fh.write(parte)
                hecho += len(parte)
                if total and hecho * 100 // total != ultimo:
                    ultimo = hecho * 100 // total
                    avance(ultimo)
        if hecho < total:
            raise http.client.IncompleteRead(b"", total - hecho)  # noqa: TRY301
    except (OSError, http.client.HTTPException):
        # Windows completa sus certificados a medida que los pide un programa
        # suyo, y Python no los pide: su curl llega donde Python no. Revisa el
        # certificado igual, y después se compara la huella del archivo.
        curl = shutil.which("curl")
        if curl is None:
            raise
        subprocess.run(  # nosec B603
            [curl, "-fsSL", "--proto", "=https", "--max-time", "900", "-o", str(destino), url],
            check=True,
            capture_output=True,
        )


def conseguir_programa(carpeta: Path, avance: Callable[[int], None] = lambda _: None) -> Path:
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
        _bajar(_BASE + archivo, parcial, avance)
    except (OSError, http.client.HTTPException, subprocess.SubprocessError) as exc:
        parcial.unlink(missing_ok=True)
        _anotar(carpeta, [f"No se pudo bajar: {exc!r}"])
        raise TunelError(
            "No pude bajar el programa que conecta por internet. Revisá la conexión y el "
            "antivirus, y tocá «Reintentar»."
        ) from exc
    if _huella(parcial) != huella:
        parcial.unlink(missing_ok=True)
        raise TunelError("El programa bajado no es el original, así que no lo usé.")
    parcial.chmod(0o755)
    _acomodar(parcial, destino)
    return destino


def _acomodar(parcial: Path, destino: Path) -> None:
    """Renombra; en Windows el antivirus puede tener el archivo tomado un rato."""
    for _ in range(20):
        try:
            parcial.replace(destino)
        except PermissionError:
            time.sleep(0.5)
        else:
            return
    parcial.replace(destino)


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
            programa = conseguir_programa(
                self.carpeta,
                lambda n: self.avisar("bajando", str(n)) if not self._cerrado else None,
            )
            # Una configuración propia vacía: la que pudiera tener el usuario
            # en su carpeta personal cambia (o impide) este tipo de túnel.
            config = self.carpeta / "sala.yml"
            config.write_text("{}\n", encoding="utf-8")
            # Hay redes que cortan el camino habitual (QUIC): se prueba el otro.
            for protocolo in ("auto", "http2"):
                self._seguir(programa, config, protocolo)
                if self._cerrado:
                    return
            self.avisar("error", _BLOQUEADO)
        except (TunelError, OSError) as exc:
            if self._cerrado:
                return
            if isinstance(exc, TunelError):
                self.avisar("error", str(exc))
            else:
                _anotar(self.carpeta, [f"No se pudo ejecutar: {exc!r}"])
                self.avisar(
                    "error",
                    "Windows no dejó abrir el programa que conecta por internet. "
                    "Puede ser el antivirus.",
                )

    def _seguir(self, programa: Path, config: Path, protocolo: str) -> None:
        """Corre ``cloudflared`` hasta que termine. Vuelve sin más si no llegó a
        conectar en ``ESPERA`` segundos; si termina por otra cosa, lo explica."""
        with self._candado:
            if self._cerrado:
                return
            proceso = self._proceso = subprocess.Popen(  # nosec B603
                [
                    str(programa),
                    "--config",
                    str(config),
                    "tunnel",
                    "--no-autoupdate",
                    "--protocol",
                    protocolo,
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
        self.avisar("conectando", "")
        vencido = threading.Event()

        def vencer() -> None:
            vencido.set()
            proceso.kill()

        reloj = threading.Timer(ESPERA, vencer)
        reloj.daemon = True
        reloj.start()
        host, conectado = "", False
        ultimas: deque[str] = deque(maxlen=60)
        assert proceso.stderr is not None
        for linea in proceso.stderr:
            ultimas.append(linea.rstrip())
            m = _DIRECCION.search(linea)
            if m and m.group(1) != "api.trycloudflare.com":
                host = m.group(1)
            if host and _CONECTADO in linea:
                reloj.cancel()
                conectado = True
                self.avisar("lista", host)
        reloj.cancel()
        proceso.wait()
        if self._cerrado:
            return
        _anotar(self.carpeta, ultimas)
        if conectado:
            raise TunelError(_CORTADO)
        if not vencido.is_set():
            raise TunelError(_motivo("\n".join(ultimas)))


def _motivo(texto: str) -> str:
    """Por qué ``cloudflared`` se cerró sin conectar, dicho para cualquiera."""
    if re.search(r"\b429\b|too many requests|error code: 1015", texto, re.IGNORECASE):
        return (
            "Cloudflare no da más links por un rato, porque se pidieron muchos seguidos. "
            "Esperá unos minutos y tocá «Reintentar»."
        )
    if re.search(r"no such host|failed to request quick tunnel|i/o timeout", texto, re.IGNORECASE):
        return "No pude hablar con Cloudflare. Revisá tu conexión a internet y tocá «Reintentar»."
    return "El programa que conecta por internet se cerró. Tocá «Reintentar»."


__all__ = ["DESCARGAS", "Tunel", "TunelError", "conseguir_programa"]
