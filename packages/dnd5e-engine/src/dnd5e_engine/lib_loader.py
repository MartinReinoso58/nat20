"""The asset-loader seam — where the engine gets its rules content.

The engine ships no rules data. Every typed entity it resolves is fetched
through the process-wide ``AssetLoader`` returned by ``get_lib_loader``, which
defaults to the bundled SRD 5.2 corpus (``BundledAssetLoader``).

The engine is edition-agnostic: it resolves whatever typed content it is handed.
To drive it from a different corpus, implement the ``AssetLoader`` protocol and
install it once at startup with ``configure_lib_loader``; pass ``None`` to
revert to the bundled corpus. Install it before opening any combat.
"""

from __future__ import annotations

import os

from dnd5e_srd_data.loader import AssetLoader, BundledAssetLoader, Edition

#: Variable de entorno que elige la edición del corpus por defecto
#: (``NAT20_EDITION=2014``). Sin ella el motor usa 2024, como el original.
EDITION_ENV_VAR = "NAT20_EDITION"

_LIB_LOADER: AssetLoader | None = None


def get_lib_loader() -> AssetLoader:
    global _LIB_LOADER
    if _LIB_LOADER is None:
        edition: Edition = "2014" if os.environ.get(EDITION_ENV_VAR) == "2014" else "2024"
        _LIB_LOADER = BundledAssetLoader(edition=edition)
    return _LIB_LOADER


def current_edition() -> str:
    """Edición de reglas activa: ``"2014"`` o ``"2024"``. La define el loader
    instalado (``BundledAssetLoader(edition=...)``); un loader sin el atributo
    (homebrew, pruebas) cuenta como 2024."""
    edition = getattr(get_lib_loader(), "edition", "2024")
    return edition if edition in ("2014", "2024") else "2024"


def is_2014() -> bool:
    return current_edition() == "2014"


def set_lib_loader_for_tests(loader: AssetLoader | None) -> None:
    """Inject a loader (MemoryAssetLoader in tests); None reverts to lazy default."""
    global _LIB_LOADER
    _LIB_LOADER = loader


def configure_lib_loader(loader: AssetLoader | None) -> None:
    """Public host seam: install a custom AssetLoader (e.g. a homebrew
    overlay). ``None`` reverts to the lazy bundled default. Hosts must
    call this before start_combat; swapping mid-combat is unsupported. A host
    may change an overlay's contents between combats (``replace_overlay``)
    while the installed loader object stays the same."""
    global _LIB_LOADER
    _LIB_LOADER = loader


__all__ = [
    "EDITION_ENV_VAR",
    "configure_lib_loader",
    "current_edition",
    "get_lib_loader",
    "is_2014",
    "set_lib_loader_for_tests",
]
