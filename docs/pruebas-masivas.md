# Pruebas masivas (2026-12-19)

`tools/pruebas_masivas.py` arma miles de casos al azar y los hace correr por el
motor real, en 2014 y en 2024. Cada caso termina en **ok**, **rechazado** (el
motor dijo que no con un motivo, lo esperado en un caso al azar) o **error**
(una excepción inesperada o una regla básica rota: un bug).

```bash
uv run python tools/pruebas_masivas.py --casos 10000 --procesos 4
uv run python tools/pruebas_masivas.py --repro combates:2024:11   # repetir un caso
```

## Qué prueba cada área

| Área | Cada caso |
|---|---|
| personajes | raza, clase (a veces multiclase), subclase, trasfondo, características y equipo al azar; revisa nivel, PG, CA, características y espacios de conjuro |
| combates | 1 a 4 personajes contra 1 a 4 monstruos de VD acorde, hasta 12 rondas, con acciones al azar (atacar, moverse, conjuros, objetos, dotes, esquivar, agarrar...) |
| conjuros | un lanzador lanza un conjuro (recorriendo todos) en su primer turno, con nivel de espacio al azar |
| objetos | un personaje se equipa un objeto (recorriendo todos), lo sintoniza si hace falta y lo usa o ataca con él |
| monstruos | cada monstruo pelea varias veces contra un grupo de su nivel |
| modos | secuencias de crear contenido propio, editar lo oficial, prender y apagar modos y ajustar personajes, sobre el bridge real |
| dados | tiradas, pruebas de característica y descansos |

En todos los combates se revisa que nadie tenga PG negativos ni por encima del
máximo, que ningún daño sea negativo y que el combate no se trabe.

## Resultado: 140.000 casos, 0 errores

10.000 casos por área y por edición.

| Área | 2014 | 2024 |
|---|---|---|
| personajes | 9.491 ok, 509 rechazados | 9.296 ok, 704 rechazados |
| combates | 10.000 ok | 9.995 ok, 5 rechazados |
| conjuros | 9.669 ok, 331 rechazados | 9.397 ok, 603 rechazados |
| objetos | 9.468 ok, 532 rechazados | 9.235 ok, 765 rechazados |
| monstruos | 9.996 ok, 4 rechazados | 9.975 ok, 25 rechazados |
| modos | 10.000 ok | 10.000 ok |
| dados | 10.000 ok | 10.000 ok |

Los rechazos son a propósito: el probador a veces pide una subclase antes del
nivel en que se elige, y el motor la rechaza bien (por ejemplo, clérigo 2014
en nivel 1, mago y druida 2014 en nivel 2, el resto en nivel 3; en 2024 todas en
nivel 3).

## Errores que aparecieron y se arreglaron

* **Daño negativo**: un arma con dado bajo y modificador negativo (1d4 − 2)
  hacía "−1 de daño", o sea, curaba. Ahora el daño nunca baja de 0.
* **Monstruos 2024 que trababan el combate**: el elemental de aire, la saga
  nocturna, el diablo de la fosa, el homúnculo y varias criaturas de
  invocación tiraban un error en su turno, y como el turno nunca terminaba el
  combate quedaba trabado. Arreglado:
  * datos de Foundry incompletos: la salvación de Asesino fantasmal (Sabiduría)
    y la del Mordisco del diablo de la fosa (Constitución);
  * fórmulas con `@mod` sin característica en un bloque de estadísticas: usa
    Fuerza, como Foundry;
  * partes de daño vacías: suman 0 en vez de romper;
  * red de seguridad: si una acción de un monstruo no se puede resolver, se
    registra y el turno termina igual.
* **Criaturas de invocación solas** (objeto animado, insecto gigante, espíritu
  dracónico...): sus números salen del conjuro que las invoca. El bridge ahora
  las rechaza con un mensaje claro si se las pone solas en un combate.
* **Estallido hechicero (2024)**: los dados que explotan con límite
  (`1d8x@mod=8`) no se entendían. Ahora se tiran bien.

## Lo que el motor todavía no sabe resolver

Unas 500 acciones de 140.000 casos (0,36 %). No traban nada: el motor contesta
que no sabe resolver esa acción y el combate sigue. Casi todas son objetos que
se usan fuera de combate o fórmulas propias de Foundry:

* 2014: usar la **red** como objeto (no como arma), cadena, candado, agujero
  portátil, flautas de las cloacas, sombrero de disfraz, armas del berserker,
  bastón de curación, collar de cuentas de oración.
* 2024: bastón del poder y bastón de los magos al atacar, sombrero de muchos
  conjuros, yelmo de brillantez, bastón de golpes, orbe del dragón, collar de
  cuentas de oración, bastón de curación, Bola de fuego de explosión retardada
  y Tsunami, y algunas tiradas al moverse por terreno con una prueba (2024).
