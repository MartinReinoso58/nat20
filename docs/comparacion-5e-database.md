# Comparación del corpus 2014 con 5e-database

[5e-database](https://github.com/5e-bits/5e-database) (5e-bits, licencia MIT)
guarda el SRD 5.1 (2014) en JSON. Nat20 no copia nada de ahí: el script
`tools/comparar_5e_database.py` lee los dos lados y lista las diferencias de
mecánicas, y cada diferencia se revisó a mano contra el Manual de Monstruos, la
Guía del Dungeon Master y el Manual del Jugador.

## Cómo correrla

Desde `packages/dnd5e-srd-data`:

```bash
git clone --depth 1 https://github.com/5e-bits/5e-database.git /tmp/5e-database
uv run python -m tools.comparar_5e_database /tmp/5e-database
```

Compara conjuros (nivel, escuela, concentración, ritual, componentes, alcance),
monstruos (VD, PG, dados de golpe, CA, características, tamaño, tipo, bono de
competencia, velocidades, inmunidad a estados), armas y armaduras (costo, peso,
daño, propiedades, CA, fuerza mínima, sigilo) y la rareza de los objetos mágicos.

## Resultado (diciembre de 2026, 5e-database `a6212be`)

Los 319 conjuros, 315 monstruos, 237 armas y armaduras y 362 objetos mágicos de
5e-database están todos en Nat20.

### Corregido en Nat20 (el libro le da la razón a 5e-database)

Las correcciones viven en `tools/contenido_2014/correcciones_srd.py` y
`tools.regen_2014` las vuelve a aplicar al regenerar.

| Entrada | Antes | Ahora |
|---|---|---|
| Espectro | camina 30 | camina 0, vuela 50 (levitar) |
| Fuego fatuo | camina 30 | camina 0, vuela 50 (levitar) |
| Sacerdote | velocidad 30 | velocidad 25 |
| Dragón blanco anciano | excavar 30 | excavar 40 |
| Dragón azul joven | excavar 40 | excavar 20 |
| Balor | sin inmunidad a estados | inmune a envenenado |
| Espejo atrapavidas | poco común | muy raro |
| Periapto de cierre de heridas | raro | poco común |
| Vara de absorción | legendaria | muy rara |
| Bastón de curación | muy raro | raro |

### Se queda como está (el libro le da la razón a Nat20)

| Entrada | Nat20 | 5e-database | Por qué |
|---|---|---|---|
| Curar heridas en masa | evocación | conjuración | El Manual del Jugador corregido dice evocación |
| Curar en masa | evocación | conjuración | Ídem |
| Revivir | nigromancia | conjuración | El Manual del Jugador dice nigromancia |
| Dragón de latón adulto | excavar 30 | excavar 40 | Manual de Monstruos: 30 |
| Basilisco | CA 15 | CA 12 | Manual de Monstruos: 15 (armadura natural) |
| Cocodrilo | nadar 30 | nadar 20 | Manual de Monstruos: 30 |
| Fanático del culto | 33 PG | 22 PG | Manual de Monstruos: 33 (6d8 + 6) |
| Dríada | CA 16 | CA 11 | El libro dice "11 (16 con piel robliza)"; Nat20 usa 16 como Foundry |
| Avispa gigante | sin nado | nadar 50 | Manual de Monstruos: vuela 50, no nada |
| Bastón de enjambre de insectos | raro | muy raro | Guía del DM: raro |
| Bastón de la pitón | poco común | muy raro | Guía del DM: infrecuente |

El script además ignora tres cosas que son errores conocidos de 5e-database: la
inmunidad a "ensordecido" (aparece como "cegado" repetido), el tipo "enjambre"
(Nat20 guarda la bestia) y las formas de licántropos y vampiros (en Nat20 son
una sola entrada).
