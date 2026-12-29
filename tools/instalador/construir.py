"""Arma el instalador de Nat20 para Windows (se corre en Linux, con ``uv`` y
``makensis``: ``apt install nsis``).

    python3 tools/instalador/construir.py --contenido srd
    python3 tools/instalador/construir.py --contenido completo

``srd`` lleva solo el contenido de los SRD 5.1 y 5.2 (CC-BY-4.0), que se puede
repartir a cualquiera con la atribución incluida. ``completo`` suma lo cargado
desde los libros (``license_tag: uso-personal``).

Adentro va todo: Python de la Python Software Foundation (paquete ``python`` de
NuGet, versión y SHA-256 fijos), las librerías en las versiones de ``uv.lock``
y Nat20. Se arma desde los archivos de git, así que no entra nada de la PC de
nadie (personajes, contenido propio, partidas).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import tomllib
import urllib.request
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
AQUI = Path(__file__).resolve().parent
PYTHON = "3.13.17"
PYTHON_SHA256 = "dce409744b088f94c6e37ba41f8100c384c27e029e843237364c602d30d475e5"
PAQUETES = {
    "nat20_bridge": "packages/nat20-bridge",
    "dnd5e_engine": "packages/dnd5e-engine",
    "dnd5e_srd_data": "packages/dnd5e-srd-data",
}
#: Cargados a mano pero que también están en el SRD 5.1: se quedan. Sin el
#: acólito, las reglas 2014 no tendrían ningún trasfondo.
TAMBIEN_SRD = {("backgrounds", "acolyte"), ("feats", "grappler")}


def correr(*orden: str | Path) -> str:
    return subprocess.run(
        [str(o) for o in orden], cwd=RAIZ, check=True, stdout=subprocess.PIPE, text=True
    ).stdout


def poner_python(destino: Path, cache: Path) -> None:
    nupkg = cache / f"python.{PYTHON}.nupkg"
    if not nupkg.exists():
        cache.mkdir(parents=True, exist_ok=True)
        url = f"https://api.nuget.org/v3-flatcontainer/python/{PYTHON}/{nupkg.name}"
        with urllib.request.urlopen(url, timeout=120) as r:
            nupkg.write_bytes(r.read())
    if hashlib.sha256(nupkg.read_bytes()).hexdigest() != PYTHON_SHA256:
        raise SystemExit(f"{nupkg} no es el Python esperado")
    sobra = ("include/", "libs/", "Lib/site-packages/", "Lib/ensurepip/", "Lib/venv/")
    with zipfile.ZipFile(nupkg) as z:
        for info in z.infolist():
            nombre = info.filename.removeprefix("tools/")
            if info.is_dir() or nombre == info.filename or nombre.startswith(sobra):
                continue
            salida = destino / nombre
            if not salida.resolve().is_relative_to(destino.resolve()):
                raise SystemExit(f"ruta rara en el paquete de Python: {info.filename}")
            salida.parent.mkdir(parents=True, exist_ok=True)
            salida.write_bytes(z.read(info))


def poner_librerias(destino: Path, trabajo: Path) -> None:
    lista = trabajo / "librerias.txt"
    lista.write_text(
        correr("uv", "export", "-q", "--package", "nat20-bridge", "--no-dev", "--no-emit-workspace")
    )
    correr(
        "uv", "pip", "install", "-q", "--require-hashes", "--no-deps", "--only-binary", ":all:",
        "--no-binary", "lark-parser",
        "--python-platform", "x86_64-pc-windows-msvc", "--python-version", "3.13",
        "--target", destino, "-r", lista,
    )  # fmt: skip
    shutil.rmtree(destino / "bin", ignore_errors=True)
    (destino / ".lock").unlink(missing_ok=True)


def poner_nat20(destino: Path) -> None:
    for modulo, carpeta in PAQUETES.items():
        base = f"{carpeta}/src/{modulo}/"
        for ruta in correr("git", "ls-files", "-z", base).split("\0"):
            if ruta:
                salida = destino / modulo / ruta.removeprefix(base)
                salida.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(RAIZ / ruta, salida)
        # Nat20 pregunta su propia versión con importlib.metadata.
        proyecto = tomllib.loads((RAIZ / carpeta / "pyproject.toml").read_text())["project"]
        info = destino / f"{modulo}-{proyecto['version']}.dist-info"
        info.mkdir()
        (info / "METADATA").write_text(
            f"Metadata-Version: 2.1\nName: {proyecto['name']}\nVersion: {proyecto['version']}\n"
        )


def _json(ruta: Path) -> dict:
    return json.loads(ruta.read_text(encoding="utf-8"))


def _guardar(ruta: Path, datos: dict) -> None:
    ruta.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")


def _cambiar(ruta: Path, viejo: str, nuevo: str) -> None:
    texto = ruta.read_text(encoding="utf-8")
    if texto.count(viejo) != 1:
        raise SystemExit(f"{ruta.name} cambió: revisar solo_srd() en construir.py ({viejo!r})")
    ruta.write_text(texto.replace(viejo, nuevo), encoding="utf-8")


def solo_srd(nat20: Path) -> int:
    """Saca lo cargado desde los libros y lo que lo nombra. Devuelve cuántos."""
    datos = nat20 / "dnd5e_srd_data"
    fuera: dict[str, set[str]] = {}
    for ruta in (datos / "canonical_2014").rglob("*.json"):
        grupo = ruta.parent.name
        etiqueta = _json(ruta)["provenance"]["license_tag"]
        if etiqueta != "CC-BY-4.0" and (grupo, ruta.stem) not in TAMBIEN_SRD:
            fuera.setdefault(grupo, set()).add(ruta.stem)
            ruta.unlink()
    for ruta in (datos / "canonical_2014" / "classes").glob("*.json"):
        clase = _json(ruta)
        clase["subclass_identifiers"] = [
            s for s in clase["subclass_identifiers"] if s not in fuera["subclasses"]
        ]
        for eleccion in clase.get("feature_choices", []):
            eleccion["pool"] = [
                o
                for o in eleccion["pool"]
                if o["slug"] not in fuera["feats" if o.get("ref_type") == "feat" else "features"]
            ]
        _guardar(ruta, clase)

    listas = _json(datos / "listas_conjuros.json")
    de_2014 = listas["2014"]
    de_2014["listas"] = {
        clase: [s for s in slugs if s not in fuera["spells"]]
        for clase, slugs in de_2014["listas"].items()
        if clase not in fuera["classes"]
    }
    for slug in fuera["classes"] | fuera["subclasses"]:
        de_2014["cantidades"].pop(slug, None)
    _guardar(datos / "listas_conjuros.json", listas)

    for archivo, clave in (
        ("explicaciones_es.json", None),
        ("descripciones_es.json", None),
        ("textos_es.json", "nombres"),
    ):
        todo = _json(datos / archivo)
        for grupo, textos in (todo[clave] if clave else todo).get("2014", {}).items():
            for slug in fuera.get(grupo, ()):
                textos.pop(slug, None)
        _guardar(datos / archivo, todo)

    # Sin su versión 2014, estos conjuros caerían a la del SRD 5.2: en 2014 no van.
    caerian = sorted(
        s for s in fuera["spells"] if (datos / "canonical/spells" / f"{s}.json").exists()
    )
    _cambiar(
        datos / "loader.py",
        '            "arcane-vigor",\n',
        '            "arcane-vigor",\n' + "".join(f'            "{s}",\n' for s in caerian),
    )

    puente = nat20 / "nat20_bridge"
    consulta = puente / "consulta.py"  # maniobras del Maestro de batalla
    _cambiar(consulta, "_MANIOBRAS: list[tuple[str, str, str, str]] = [", "_LIBROS = [")
    _cambiar(
        consulta,
        "\n\ndef maniobras()",
        "\n_MANIOBRAS: list[tuple[str, str, str, str]] = []\n\n\ndef maniobras()",
    )
    texto = consulta.read_text(encoding="utf-8")
    inicio, fin = texto.index("_LIBROS = ["), texto.index("_MANIOBRAS: list")
    consulta.write_text(texto[:inicio] + texto[fin:], encoding="utf-8")
    _cambiar(
        puente / "web" / "creador.js",
        "Manual del Jugador 2014 y sus libros (Xanathar, Tasha, Mordenkainen, Eberron…).",
        "Reglas básicas de 2014 (SRD 5.1).",
    )
    return sum(map(len, fuera.values()))


def poner_licencias(origen: Path, contenido: str) -> None:
    licencias = origen / "licencias"
    licencias.mkdir()
    for nombre in ("LICENSE", "LICENSES.md", "NOTICE"):
        shutil.copyfile(RAIZ / nombre, licencias / nombre)
    for carpeta in PAQUETES.values():
        for nombre in ("LICENSE", "NOTICE"):
            if (RAIZ / carpeta / nombre).exists():
                shutil.copyfile(
                    RAIZ / carpeta / nombre, licencias / f"{Path(carpeta).name}-{nombre}"
                )
    shutil.copyfile(origen / "python" / "LICENSE.txt", licencias / "python-LICENSE.txt")
    que = {
        "srd": "Trae las reglas de los SRD 5.1 (2014) y 5.2 (2024).",
        "completo": "Trae los SRD 5.1 y 5.2 y contenido cargado para uso personal.",
    }[contenido]
    (origen / "LEEME.txt").write_text(
        f"""Nat20

Para abrirlo: ícono Nat20 del escritorio. Se abre en el navegador y queda una
ventana minimizada; para cerrar Nat20, cerrá esa ventana.
Tus personajes se guardan en la carpeta .nat20-bridge de tu usuario.

{que}
This work includes material from the System Reference Document 5.1 and 5.2 by
Wizards of the Coast LLC, licensed under the Creative Commons Attribution 4.0
International License (https://creativecommons.org/licenses/by/4.0/legalcode).
Las demás atribuciones y licencias están en la carpeta licencias.
Proyecto independiente, sin relación con Wizards of the Coast.
""",
        encoding="utf-8-sig",
        newline="\r\n",
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--contenido", choices=("srd", "completo"), required=True)
    parser.add_argument("--salida", type=Path, default=RAIZ / "dist")
    parser.add_argument("--trabajo", type=Path, default=RAIZ / "build" / "instalador")
    args = parser.parse_args()

    origen = args.trabajo.resolve() / args.contenido
    shutil.rmtree(origen, ignore_errors=True)
    origen.mkdir(parents=True)
    poner_python(origen / "python", args.trabajo / "cache")
    poner_librerias(origen / "librerias", args.trabajo)
    poner_nat20(origen / "nat20")
    if args.contenido == "srd":
        print(f"Sacadas {solo_srd(origen / 'nat20')} entradas de los libros")
    shutil.copyfile(AQUI / "lanzar.py", origen / "lanzar.py")
    shutil.copyfile(origen / "nat20/nat20_bridge/web/nat20.ico", origen / "nat20.ico")
    poner_licencias(origen, args.contenido)

    proyecto = tomllib.loads((RAIZ / "packages/nat20-bridge/pyproject.toml").read_text())
    version = proyecto["project"]["version"]
    args.salida.mkdir(parents=True, exist_ok=True)
    nombre = "Instalar Nat20.exe" if args.contenido == "srd" else "Instalar Nat20 (completo).exe"
    exe = args.salida.resolve() / nombre
    correr(
        "makensis", "-V2", "-INPUTCHARSET", "UTF8",
        f"-DVERSION={version}", f"-DORIGEN={origen}", f"-DSALIDA={exe}", AQUI / "nat20.nsi",
    )  # fmt: skip
    print(f"{exe} ({exe.stat().st_size / 1e6:.0f} MB)")
    print("SHA-256", hashlib.sha256(exe.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
