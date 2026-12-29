"""Abre Nat20 desde la copia instalada (la usa el ícono del instalador)."""

import os
import sys
import traceback
from pathlib import Path

AQUI = Path(__file__).resolve().parent


def main() -> None:
    sys.path[:0] = [str(AQUI / "nat20"), str(AQUI / "librerias")]
    if os.name == "nt":
        os.system("title Nat20")
        for salida in (sys.stdout, sys.stderr):
            salida.reconfigure(encoding="utf-8", errors="replace")
    print("Nat20 se abre solo en el navegador (la primera vez tarda un poco más).")
    print("No cierres esta ventana mientras lo uses. Para cerrar Nat20, cerrala.\n")
    sys.argv = ["nat20", "--edicion", "2014", "--abrir", *sys.argv[1:]]
    from nat20_bridge.cli import main as abrir

    abrir()


if __name__ == "__main__":
    try:
        main()
    except (Exception, SystemExit) as exc:
        if isinstance(exc, SystemExit) and not exc.code:
            raise
        traceback.print_exc()
        print("\nAlgo salió mal al abrir Nat20.")
        print("Sacale una foto a esta ventana y mandásela a quien te pasó Nat20.")
        input("Enter para cerrar. ")
        sys.exit(1)
