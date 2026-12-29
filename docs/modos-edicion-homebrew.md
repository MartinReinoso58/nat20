# Modo edición y modo homebrew

Dos interruptores para adaptar Nat20 a tu mesa sin tocar el contenido de los
libros. Los dos se guardan en la carpeta de datos del bridge (`--data-dir`,
por defecto `~/.nat20-bridge`) y se pueden prender o apagar en cualquier
momento con `PUT /v1/modos`. Conviene cambiarlos entre combates: un combate
que ya empezó no se recalcula.

```json
GET /v1/modos
{"edicion": "2014", "homebrew": true, "edicion_contenido": true,
 "contenido_propio": 3, "contenido_propio_en_uso": 2, "ediciones": 1}
```

* `edicion`: reglas en juego, `"2014"` o `"2024"`.
* `homebrew`: el motor usa tu contenido propio.
* `edicion_contenido`: el motor usa tus cambios a lo oficial y los ajustes a
  mano de los personajes. Apagado, todo se juega como dice el libro.

## Modo homebrew: contenido propio

Razas, clases, subclases, rasgos, trasfondos, dotes, conjuros, objetos y
monstruos propios. El motor los usa igual que los oficiales. Sus slugs
empiezan con `hb-`, así nunca pisan algo oficial.

La forma fácil es copiar algo oficial y cambiar solo lo que querés:

```json
POST /v1/homebrew/monsters/desde/goblin
{"nombre": "Goblin Jefe", "cambios": {"hp": 25, "ac": 16}, "edicion": "2014"}
```

Cada entrada guarda:

* `activo`: si se usa. Se puede apagar sin borrarla
  (`PATCH /v1/homebrew/hb-goblin-jefe {"activo": false}`).
* `edicion`: `"2014"`, `"2024"` o `"ambas"`. Solo aparece en esa edición.
* `creado_desde`: de qué entrada se copió.

También se puede importar una entrada entera (`POST /v1/homebrew/{categoría}`),
cambiarla (`PATCH ... {"cambios": {...}}`), listarlas
(`GET /v1/homebrew/detalle`) y borrarlas (`DELETE /v1/homebrew/{slug}`).

Para cargar muchas cosas juntas o compartirlas, ver
[Cargar contenido propio desde un archivo](contenido-desde-archivo.md).

## Modo edición: cambiar lo oficial

Para cambiar algo que ya existe (la regla de la casa de tu mesa: un monstruo
más duro, una dote distinta, una armadura que da otra CA) sin copiarlo:

```json
PUT /v1/ediciones/monsters/goblin
{"cambios": {"hp": 12}, "nota": "goblins de la campaña"}
```

* Se guarda solo lo que cambiaste (un "parche"), por edición de reglas: un
  cambio en 2014 no toca 2024. Si después se actualizan los datos oficiales,
  tu cambio se sigue aplicando encima.
* Los cambios se suman; con `"reemplazar": true` reemplazan a los anteriores.
  En vez de `cambios` se puede mandar la `entrada` entera ya editada y se
  guarda solo la diferencia.
* `GET /v1/ediciones/monsters/goblin` muestra la oficial y la editada lado a
  lado. `PATCH ... {"activo": false}` la apaga; `DELETE` la borra y vuelve al
  libro.
* Un cambio que no tiene sentido (texto donde va un número, cambiar el slug)
  se rechaza al guardarlo. El slug nunca cambia, así los personajes que usan
  esa entrada siguen andando.

## Modo edición: ajustes a mano de un personaje

Cualquier personaje que se manda al bridge (`/v1/party/validate`, o la
`party` de `/v1/combat`) acepta `ajustes`, valores que pisan lo que calcula
el motor:

```json
{"name": "Brom", "build": {...},
 "ajustes": {"hp_max": 50, "ac": 20, "base_speed": 40,
             "damage_resistances": ["fire"], "nota": "anillo de la campaña"}}
```

Campos: `hp_max`, `ac`, `base_speed`, y listas que se suman a las del
personaje: `damage_resistances`, `damage_immunities`,
`damage_vulnerabilities`, `condition_immunities`. Las características
(Fuerza, Destreza...) se cambian en la construcción (`build.ability_scores`),
para que el motor recalcule todo lo que depende de ellas.
