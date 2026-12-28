"""Datos de las partidas online: usuarios, campañas y quién es quién.

Todo vive en ``sala.json``, en la carpeta de datos del que hostea. Las
contraseñas se guardan con scrypt y sal: el archivo no permite leerlas.

Nada de acá se llama desde varios hilos a la vez: las rutas que lo usan son
``async`` y corren en un solo hilo (lo pesado, scrypt, se hace antes, aparte).
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import tempfile
import unicodedata
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final

#: Personas por campaña, contando al que hostea.
MAX_PERSONAS: Final = 8
MAX_CAMPANAS: Final = 50
MAX_REGISTRO: Final = 500
CLAVE_MINIMA: Final = 8
CLAVE_MAXIMA: Final = 200

_NOMBRE = re.compile(r"^[\w][\w .\-]{1,23}$")
_N, _R, _P = 2**14, 8, 1


class SalaError(Exception):
    """Algo que se le explica a la persona tal cual (con su código HTTP)."""

    def __init__(self, texto: str, codigo: int = 409) -> None:
        super().__init__(texto)
        self.texto = texto
        self.codigo = codigo


def ahora() -> str:
    return datetime.now(UTC).isoformat()


def limpiar_nombre(nombre: str) -> str:
    limpio = " ".join(unicodedata.normalize("NFKC", nombre).split())
    if not _NOMBRE.match(limpio):
        raise SalaError(
            "El usuario tiene que tener entre 2 y 24 letras o números "
            "(también valen espacios, puntos y guiones).",
            422,
        )
    return limpio


def revisar_clave(clave: str) -> None:
    if not CLAVE_MINIMA <= len(clave) <= CLAVE_MAXIMA:
        raise SalaError(f"La contraseña tiene que tener al menos {CLAVE_MINIMA} caracteres.", 422)


def cifrar_clave(clave: str) -> str:
    sal = secrets.token_bytes(16)
    h = hashlib.scrypt(clave.encode(), salt=sal, n=_N, r=_R, p=_P)
    return f"scrypt${sal.hex()}${h.hex()}"


#: Se compara contra esto cuando el usuario no existe, para tardar lo mismo.
CLAVE_FALSA: Final = cifrar_clave(secrets.token_hex(16))


def clave_correcta(clave: str, guardada: str | None) -> bool:
    try:
        _, sal, h = (guardada or CLAVE_FALSA).split("$")
        esperado = bytes.fromhex(h)
        prueba = hashlib.scrypt(clave.encode(), salt=bytes.fromhex(sal), n=_N, r=_R, p=_P)
    except ValueError:
        return False
    return hmac.compare_digest(prueba, esperado) and guardada is not None


def escribir_json(path: Path, datos: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(datos, fh, ensure_ascii=False, indent=1)
    Path(tmp).replace(path)


class SalaStore:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.usuarios: dict[str, dict[str, Any]] = {}
        self.campanas: dict[str, dict[str, Any]] = {}
        self.anfitrion: str | None = None
        if not path.exists():
            return
        try:
            leido = json.loads(path.read_text(encoding="utf-8"))
            self.usuarios = dict(leido["usuarios"])
            self.campanas = dict(leido["campanas"])
            self.anfitrion = leido["anfitrion"]
        except (OSError, ValueError, KeyError, TypeError):
            # No pisar un archivo que no se pudo leer: queda una copia al lado.
            self.usuarios, self.campanas, self.anfitrion = {}, {}, None
            path.replace(path.with_suffix(f".roto-{secrets.token_hex(3)}.json"))

    def guardar(self) -> None:
        escribir_json(
            self.path,
            {
                "anfitrion": self.anfitrion,
                "usuarios": self.usuarios,
                "campanas": self.campanas,
            },
        )

    # ── usuarios ─────────────────────────────────────────────────────────────

    def buscar_usuario(self, nombre: str) -> dict[str, Any] | None:
        clave = " ".join(unicodedata.normalize("NFKC", nombre).split()).casefold()
        return next((u for u in self.usuarios.values() if u["nombre"].casefold() == clave), None)

    def _usuario_nuevo(self, nombre: str, clave: str | None) -> dict[str, Any]:
        limpio = limpiar_nombre(nombre)
        if self.buscar_usuario(limpio) is not None:
            raise SalaError("Ese usuario ya existe. Si es tuyo, entrá con tu contraseña.")
        uid = secrets.token_hex(6)
        self.usuarios[uid] = {"id": uid, "nombre": limpio, "clave": clave, "creado": ahora()}
        return self.usuarios[uid]

    def nombrar_anfitrion(self, nombre: str) -> dict[str, Any]:
        """El usuario del que hostea: entra desde su propia PC, sin contraseña."""
        if self.anfitrion is None:
            u = self._usuario_nuevo(nombre, None)
            self.anfitrion = u["id"]
        else:
            u = self.usuarios[self.anfitrion]
            limpio = limpiar_nombre(nombre)
            otro = self.buscar_usuario(limpio)
            if otro is not None and otro is not u:
                raise SalaError("Ese nombre ya lo usa otra persona.")
            u["nombre"] = limpio
        self.guardar()
        return u

    # ── campañas ─────────────────────────────────────────────────────────────

    def campana(self, cid: str) -> dict[str, Any]:
        c = self.campanas.get(cid)
        if c is None:
            raise SalaError("No encontré esa campaña.", 404)
        return c

    def crear_campana(self, nombre: str, edicion: str) -> dict[str, Any]:
        if self.anfitrion is None:
            raise SalaError("Primero elegí tu nombre.", 422)
        if len(self.campanas) >= MAX_CAMPANAS:
            raise SalaError("Hay demasiadas campañas guardadas. Borrá alguna que no uses.")
        limpio = " ".join(nombre.split())[:60]
        if not limpio:
            raise SalaError("Poné un nombre para la campaña.", 422)
        cid = secrets.token_hex(6)
        self.campanas[cid] = {
            "id": cid,
            "nombre": limpio,
            "edicion": edicion,
            "invitacion": secrets.token_urlsafe(9),
            "miembros": {self.anfitrion: "master"},
            "mesa": {},
            "registro": [],
            "proximo": 1,
            "notas": "",
            "notas_master": "",
            "creada": ahora(),
        }
        self.guardar()
        return self.campanas[cid]

    def borrar_campana(self, cid: str) -> None:
        self.campana(cid)
        del self.campanas[cid]
        self.guardar()

    def sumar(self, c: dict[str, Any], uid: str) -> None:
        if uid in c["miembros"]:
            return
        self.revisar_lugar(c)
        c["miembros"][uid] = "jugador"
        self.guardar()

    @staticmethod
    def revisar_lugar(c: dict[str, Any]) -> None:
        if len(c["miembros"]) >= MAX_PERSONAS:
            raise SalaError(f"La partida está completa: ya son {MAX_PERSONAS} personas.")

    def registrar(self, c: dict[str, Any], nombre: str, clave_cifrada: str) -> dict[str, Any]:
        """Usuario nuevo que entra con la invitación. Revisa el lugar antes."""
        self.revisar_lugar(c)
        u = self._usuario_nuevo(nombre, clave_cifrada)
        c["miembros"][u["id"]] = "jugador"
        self.guardar()
        return u

    def sacar(self, c: dict[str, Any], uid: str) -> None:
        if uid == self.anfitrion:
            raise SalaError("No se puede sacar a quien hostea la partida.")
        if uid not in c["miembros"]:
            raise SalaError("Esa persona no está en la campaña.", 404)
        era_master = c["miembros"].pop(uid) == "master"
        c["mesa"].pop(uid, None)
        # Con la invitación vieja podría volver a entrar.
        c["invitacion"] = secrets.token_urlsafe(9)
        if era_master and self.anfitrion is not None:
            c["miembros"][self.anfitrion] = "master"
        self.guardar()

    def nombrar_master(self, c: dict[str, Any], uid: str) -> None:
        if uid not in c["miembros"]:
            raise SalaError("Esa persona no está en la campaña.", 404)
        c["miembros"] = {u: "master" if u == uid else "jugador" for u in c["miembros"]}
        self.guardar()

    def anotar(self, c: dict[str, Any], uid: str, tipo: str, **datos: Any) -> dict[str, Any]:
        fila = {"id": c["proximo"], "tipo": tipo, "uid": uid, "hora": ahora(), **datos}
        fila["nombre"] = self.usuarios[uid]["nombre"]
        c["proximo"] += 1
        c["registro"] = [*c["registro"], fila][-MAX_REGISTRO:]
        self.guardar()
        return fila


__all__ = ["MAX_PERSONAS", "SalaError", "SalaStore", "cifrar_clave", "clave_correcta"]
