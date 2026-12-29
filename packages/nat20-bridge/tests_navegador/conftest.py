"""Pruebas de la interfaz en un navegador de verdad (ver docs/pruebas-navegador.md).

Cada corrida levanta su propio Nat20 en un puerto libre y con una carpeta de
datos temporal: nunca toca los personajes guardados. Cualquier error de
JavaScript o error interno del motor (5xx) hace fallar la prueba.
"""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from conocidos import CONOCIDOS

sync_api = pytest.importorskip("playwright.sync_api")

CHROMIUM_LOCAL = Path("/opt/pw-browsers/chromium")


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    for item in items:
        motivo = CONOCIDOS.get(item.name) or CONOCIDOS.get(item.name.split("[")[0])
        if motivo:
            item.add_marker(pytest.mark.xfail(reason=motivo, strict=True))


@pytest.fixture(scope="session")
def datos(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return tmp_path_factory.mktemp("datos")


@pytest.fixture(scope="session")
def servidor(datos: Path) -> Iterator[str]:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        puerto = s.getsockname()[1]
    registro = (datos / "motor.log").open("w")
    # Cada proceso de pruebas abre la partida en puertos propios: si los comparten, la
    # pantalla de una partida cerrada termina hablando con la partida de otra prueba.
    desde = 20000 + 200 * int(os.environ.get("PYTEST_XDIST_WORKER", "gw0")[2:])
    arranque = (
        "from nat20_bridge import cli, sala_host; "
        f"sala_host.PUERTOS = range({desde}, {desde + 200}); cli.main()"
    )
    proc = subprocess.Popen(
        [
            sys.executable,
            "-c",
            arranque,
            "--port",
            str(puerto),
            "--data-dir",
            str(datos),
            "--edicion",
            "2014",
        ],
        stdout=registro,
        stderr=subprocess.STDOUT,
    )
    url = f"http://127.0.0.1:{puerto}"
    try:
        for _ in range(150):
            if proc.poll() is not None:
                break
            try:
                if httpx.get(f"{url}/v1/modos", timeout=2, trust_env=False).status_code == 200:
                    break
            except httpx.TransportError:
                time.sleep(0.2)
        else:
            pytest.fail("Nat20 no arrancó a tiempo")
        if proc.poll() is not None:
            pytest.fail(
                "Nat20 no arrancó:\n" + (datos / "motor.log").read_text(encoding="utf-8")[-3000:]
            )
        yield url
    finally:
        proc.terminate()
        proc.wait(10)
        registro.close()


@pytest.fixture(scope="session")
def navegador() -> Iterator[Any]:
    ruta = os.environ.get("NAT20_CHROMIUM") or (
        str(CHROMIUM_LOCAL) if CHROMIUM_LOCAL.exists() else None
    )
    with sync_api.sync_playwright() as p:
        b = p.chromium.launch(executable_path=ruta)
        yield b
        b.close()


@pytest.fixture
def motor(servidor: str) -> Iterator[httpx.Client]:
    """El motor sin pasar por la página. Cada prueba empieza limpia, en 2014."""
    with httpx.Client(base_url=servidor, timeout=60, trust_env=False) as c:
        for p in c.get("/v1/personajes").json()["personajes"]:
            c.delete(f"/v1/personajes/{p['id']}")
        c.put("/v1/modos", json={"edicion": "2014", "homebrew": True, "edicion_contenido": True})
        yield c


@pytest.fixture
def pagina(navegador: Any, servidor: str, motor: httpx.Client) -> Iterator[Any]:
    ctx = navegador.new_context(base_url=servidor, viewport={"width": 1280, "height": 900})
    pag = ctx.new_page()
    pag.set_default_timeout(8000)
    errores: list[str] = []
    pag.on("pageerror", lambda e: errores.append(f"JavaScript: {e.stack or e}"))
    pag.on(
        "response", lambda r: errores.append(f"{r.status} en {r.url}") if r.status >= 500 else None
    )
    pag.errores = errores
    yield pag
    ctx.close()
    assert not errores, "\n".join(errores)


@pytest.fixture
def crear(motor: httpx.Client) -> Callable[..., str]:
    """Guarda un personaje directamente y devuelve su id."""

    def _crear(
        nombre: str = "Prueba",
        edicion: str = "2014",
        datos: dict[str, Any] | None = None,
        **build: Any,
    ) -> str:
        base: dict[str, Any] = {
            "species_slug": "human",
            "classes": {"fighter": 1},
            "subclass_slug": None,
            "extra_subclass_slugs": [],
            "background_slug": None,
            "ability_scores": {"str": 15, "dex": 14, "con": 13, "int": 12, "wis": 10, "cha": 8},
            "equipment": [],
            "attuned_items": [],
        }
        base.update(build)
        r = motor.post(
            "/v1/personajes",
            json={
                "nombre": nombre,
                "edicion": edicion,
                "resumen": "",
                "datos": {"build": base, **(datos or {})},
            },
        )
        r.raise_for_status()
        return str(r.json()["id"])

    return _crear
