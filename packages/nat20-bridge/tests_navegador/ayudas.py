"""Pasos que repiten varias pruebas del navegador."""

from __future__ import annotations

from typing import Any


def abrir(pag: Any, hash_: str) -> None:
    """Abre una pantalla desde cero y espera a que esté calculada."""
    pag.goto("about:blank")
    pag.goto(f"/{hash_}")
    if hash_.startswith(("#pj/", "#crear/", "#subir/")):
        esperar_calculo(pag)
    else:
        pag.wait_for_load_state("networkidle")


def esperar_calculo(pag: Any) -> None:
    pag.wait_for_function("document.querySelector('[data-k=ca]')?.textContent !== '–'")
    pag.wait_for_load_state("networkidle")


def esperar_guardado(pag: Any) -> None:
    pag.wait_for_function(
        "document.querySelector('.estado-guardado')?.textContent === '✓ Guardado'"
    )


def pestana(pag: Any, nombre: str) -> None:
    pag.locator(f"[data-tab={nombre}]").click()


def paso(pag: Any, titulo: str) -> None:
    pag.locator(".pasos button", has_text=titulo).click()


def panel(pag: Any, nombre: str) -> Any:
    return pag.locator(f"[data-panel={nombre}]")


def guardado_lento(pag: Any, ms: int = 300) -> None:
    """Demora cada guardado, para ver si algo lee lo viejo mientras tanto."""
    pag.evaluate(
        """(ms) => { const f = window.fetch; window.fetch = async (u, o) => {
        if (o && o.method === "PUT" && String(u).includes("/personajes/")) await new Promise((r) => setTimeout(r, ms));
        return f(u, o); }; }""",
        ms,
    )


def buscar_equipo(pag: Any, grupo: str, texto: str) -> Any:
    """Abre un grupo de «Agregar equipo», busca y devuelve los resultados."""
    eq = panel(pag, "equipo")
    eq.locator(".pestanias-equipo").get_by_role("button", name=grupo, exact=True).click()
    eq.locator("input[type=search]").fill(texto)
    return eq.locator(".resultado")
