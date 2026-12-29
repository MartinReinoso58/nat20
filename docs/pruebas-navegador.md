# Pruebas de la interfaz en el navegador

`packages/nat20-bridge/tests_navegador/` abre Nat20 en un navegador de verdad y
hace clic como un jugador. Cada corrida usa un puerto libre y una carpeta de
datos temporal: no toca los personajes guardados. Una prueba también falla si
la página da un error de JavaScript o el motor un error interno.

Desde `packages/nat20-bridge` (menos de un minuto):

```bash
uv run --with playwright --with pytest-xdist pytest tests_navegador \
  -o pythonpath="src tests_navegador" -n 4 -q
```

* Usa el Chromium de `/opt/pw-browsers` si está; si no, `NAT20_CHROMIUM=ruta` o
  el que instala `playwright install chromium`.
* No agrega dependencias al proyecto y no corre con las pruebas comunes.
* `NAT20_AZAR=45` suma clics al azar por toda la interfaz (45 s por semilla).

| Archivo | Qué usa |
|---|---|
| `test_creador.py` | armar un personaje entero, matriz, puntos, idiomas, cambio de reglas, guardado |
| `test_hoja.py` | conjuros y equipo (listas completas y filtros), imagen, PG, subir de nivel, multiclase |
| `test_pantallas.py` | inicio, combate, simulación, compendio, contenido propio, impresión, celular |
| `test_online.py` | partida entre dos: entrar, chat, dados, personajes; sin salir a internet |
| `test_azar.py` | clics al azar (solo si se pide) |

`conocidos.py` lista los errores avisados y sin arreglar. Al arreglar uno, su
prueba pasa y la corrida lo marca `XPASS(strict)`: se borra su renglón y la
prueba queda cuidando que no vuelva.
