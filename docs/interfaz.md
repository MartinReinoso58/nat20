# Interfaz de Nat20

Una página web local para armar personajes y ver su hoja, con todas las cuentas
hechas por el motor. Todo en español, con el selector de reglas 2014 / 2024
siempre arriba a la derecha.

## Cómo se abre (Windows)

1. Una sola vez: doble clic en **`Crear icono en el escritorio.bat`** (en la
   carpeta de Nat20). Aparece el ícono **Nat20** en el escritorio.
2. Cada vez: doble clic en el ícono **Nat20**. Se abre el navegador con Nat20.
   La primera vez tarda unos minutos porque instala lo que necesita (uv y
   Python), sin pedir nada.
3. Para cerrar Nat20, cerrá la ventana negra minimizada que dice "Nat20".

También se puede abrir con doble clic en **`Abrir Nat20.bat`**. Con la consola:
`uv run nat20-bridge --abrir` (abre el navegador en `http://127.0.0.1:8020/`;
si ya está abierto, solo abre la página).

## Pantallas

* **Inicio**: los personajes guardados (abrir, borrar) y "Nuevo personaje".
* **Creador paso a paso** (al tocar "Nuevo personaje"): reglas y nombre,
  raza/especie, clase (con nivel y subclase), trasfondo, características
  (matriz estándar con desplegables, a mano o compra por puntos con contador
  de 27), elecciones, conjuros (si lanza), equipo y revisión con lo que falta.
  Cada opción muestra al lado su ficha: tamaño, velocidad, visión, bonos,
  competencias, lo que se elige y los rasgos (de clase y subclase, por nivel).
  Las cajas de arriba (CA, PG...) se recalculan en cada paso. Al final, "Ver
  la hoja completa".
* **Subir de nivel** (botón en la hoja): elegir la clase (o una nueva, con
  aviso si no cumple el requisito de multiclase de 13), puntos de golpe
  (promedio, tirada de Nat20 o el número de tu dado), qué gana en ese nivel
  (rasgos y subclase si toca), elecciones nuevas, conjuros y resumen. Se
  puede cancelar y vuelve todo como estaba.
* **Laboratorio** (arriba, "Laboratorio"): elegir el grupo entre los
  personajes guardados de las reglas activas y los enemigos (buscador de
  monstruos con VD, PG y CA, cantidad con − y +). Muestra la dificultad del
  encuentro según las reglas de la edición. Dos modos:
  * **Simular**: el mismo combate muchas veces (hasta 500, con tope de
    rondas). Da porcentaje de victorias, derrotas y sin terminar, rondas en
    promedio, un gráfico de cuántas rondas duró y, por personaje, daño por
    ronda y por combate, acierto, cuántas veces cae o muere y PG al final.
    Con la misma semilla sale siempre lo mismo.
  * **Combate a la vista**: orden de iniciativa con barras de vida y lo que
    pasa narrado en español. En el turno de un personaje: elegir objetivo,
    atacar con cada arma, lanzar un conjuro (con el espacio), Esquivar,
    Correr, Destrabarse, "Turno automático" o "Terminar turno". Los
    monstruos juegan solos ("Jugar hasta mi turno"). Los muertos pierden el
    turno solos.
* **Compendio** (arriba, "Compendio"): todo el contenido de las reglas
  activas en secciones (razas o especies, clases, subclases, trasfondos,
  dotes, conjuros, objetos, monstruos y estados). Buscador sin tildes y
  filtros: conjuros por nivel, clase y escuela; objetos por tipo (armas,
  armaduras, mágicos, equipo); monstruos por desafío y tipo; dotes por tipo;
  subclases por clase. Cada ficha muestra sus datos en español (tiempo,
  alcance, componentes, duración y clases de un conjuro; daño, propiedades,
  CA, rareza y sintonía de un objeto; el bloque de un monstruo con ataques
  ya calculados) y su descripción. Cada ficha tiene su dirección
  (`#compendio/monstruos/goblin`) y se puede volver con "Atrás".
* **Contenido propio** (arriba, "Contenido propio"):
  * **Modos**: prender o apagar el modo homebrew (usar tu contenido) y el
    modo edición (usar tus cambios a lo oficial y los ajustes a mano).
  * **Crear algo propio**: elegir el tipo (raza, clase, subclase,
    trasfondo, dote, conjuro, objeto o monstruo), buscar algo oficial
    parecido, ponerle nombre y en qué reglas aparece (2014, 2024 o las dos),
    y cambiarlo en un formulario con los campos en castellano (PG, CA,
    características, velocidad, sentidos, VD, nivel, escuela, rareza,
    sintonía, bono mágico, descripción...). Lo demás se cambia en
    "Avanzado: todo en JSON". Lista con prender/apagar y borrar.
  * **Cambios a lo oficial**: cambiar algo de los libros sin copiarlo (se
    guarda solo la diferencia, por reglas). El formulario marca en rojo lo
    cambiado con el valor oficial al lado. "Volver al libro" lo quita.
  * Desde cualquier ficha del Compendio: "Copiar como propio", "Cambiar lo
    oficial" o "Editar (es tuyo)". Lo propio aparece en el creador, la hoja,
    el compendio y el laboratorio; si el motor no acepta un valor (PG
    negativos, texto donde va un número) lo dice en castellano y no guarda.
* **Imprimir / PDF** (botón en la cabecera de la hoja): la hoja entera en
  A4, sin pestañas ni botones: cajas (CA, PG, velocidad, iniciativa,
  competencia, percepción pasiva, dados de golpe), características con sus
  salvaciones, habilidades, ataques, competencias, defensas y sentidos,
  conjuros por clase con CD y bono de ataque, equipo, rasgos y dotes con su
  texto y notas. Se puede sacar el texto de los rasgos para que entre en una
  sola hoja. "Imprimir o guardar en PDF" abre la ventana de imprimir del
  navegador; ahí se elige «Guardar como PDF».
* **Hoja**, con cajas fijas arriba (CA, PG, velocidad, iniciativa, bono de
  competencia, percepción pasiva) y pestañas:
  * **Construcción**: raza/especie, trasfondo, clase, nivel, subclase
    (en multiclase, cada clase elige la suya al llegar a su nivel; se guarda
    en `subclass_slug` + `extra_subclass_slugs`)
    (se habilita en su nivel), multiclase, características base (con botón de
    matriz estándar), y **Elecciones**: todo lo que la combinación pide
    elegir (habilidades, pericia, estilos de combate, invocaciones, puntos de
    raza 2014, mejora de trasfondo 2024, mejoras de característica o dote, el
    +1 de las medias dotes, la dote del humano variante, idiomas y
    herramientas a elección, Iniciado en la magia con su lista, trucos y
    conjuro; Iniciado de Strixhaven con la característica, dos trucos de su
    facultad y un conjuro de nivel 1 de sus dos listas). Cada elección dice cuántas faltan. No deja gastar una elección
    en algo que ya se tiene (una habilidad del trasfondo, el Común de la
    raza). Abajo, "Ajustes a mano" (modo edición).
  * **Características**: valores y modificadores, competencias (idiomas,
    herramientas, armaduras, armas), salvaciones y habilidades con su bono
    (competencia y pericia marcadas).
  * **Combate**: ataques con arma (bono y daño), PG actuales y máximos,
    dados de golpe, resistencias, sentidos y movimiento.
  * **Rasgos y dotes**: con su descripción.
  * **Conjuros**: espacios de conjuro y, por cada clase lanzadora, cuántos
    trucos y conjuros conoce o prepara (con contador; avisa si se pasa), un
    buscador con la lista de esa clase hasta el nivel de conjuro que alcanza
    (casilla para otras listas: Secretos mágicos y similares) y los conjuros
    que dan dotes y rasgos (Iniciado en la magia).
  * **Equipo**: buscador de los objetos de la edición; armadura y escudo
    cuentan como puestos; casilla de sintonía en los que la piden.
  * **Notas**: texto libre.

Cada cambio se recalcula en el motor y se guarda solo. Si el motor no acepta
la construcción (por ejemplo, dos armaduras) lo dice arriba en rojo.

Los personajes se guardan en `~/.nat20-bridge/personajes.json` (en Windows,
`C:\Users\<usuario>\.nat20-bridge\`). Cada uno recuerda con qué reglas se
armó: al abrirlo, Nat20 cambia a esas reglas.

## Qué no hace todavía

* Las tiradas de puntos de golpe se guardan por clase; si se cambia el nivel a
  mano en Construcción, los niveles sin tirada usan el promedio.
* Los idiomas y herramientas se muestran en la hoja pero el motor no los usa
  (no cambian nada en combate).
* Linaje personalizado (Tasha): la habilidad a elección no se ofrece porque
  es una alternativa a la visión en la oscuridad; se puede poner a mano.
* La iniciativa de la hoja suma Alerta y Aprendiz de todo; el combate del
  motor todavía solo suma Alerta.
* Descripciones: lo del SRD se muestra en castellano con el texto del SRD en
  español (5.1 para 2014, 5.2.1 para 2024; ambos CC-BY-4.0, ver
  `packages/dnd5e-srd-data/NOTICE` y `tools/descripciones_es.py`). Quedan en
  inglés las pocas entradas sin traducción (algunos objetos 2024, monstruos
  2014 sin texto de ambientación) y, en 2014, las acciones de monstruo cuyo
  texto traducido no coincide con los números de ese monstruo (la traducción
  2014 trae un solo texto por nombre). Si una entrada se cambia con el modo
  edición, se muestra lo que se escribió. En modo 2024 los nombres siguen la
  traducción del SRD 5.2.1 (por ejemplo "Oleada de acción"). Las listas del
  compendio muestran hasta 400 resultados a la vez: para el resto, el buscador
  o los filtros.
* Laboratorio: la estrategia automática ataca al enemigo con menos vida
  (con su mejor arma, o con magia si lanza conjuros mejor de lo que pega:
  primero un conjuro de daño con espacio, después un truco) y gasta sus
  recursos como un jugador: Furia al empezar, cura con Palabra de curación o
  Curar heridas a quien quede a la mitad de sus PG, Nuevas energías, Oleada de
  acción, Ráfaga de golpes y Golpe divino (2014) al impactar. Los conjuros de
  área solo se tiran si no agarran a un aliado. El resultado muestra qué gastó
  cada uno en promedio por combate y cuánto curó. No usa conjuros de control,
  invocaciones ni otros rasgos (Canalizar divinidad, maniobras…): para eso está
  el combate a la vista.
  Los enemigos son monstruos del compendio (no personajes contra
  personajes). El tablero es una grilla de 12 × 12 que no se dibuja.

## Para programar

La página está en `packages/nat20-bridge/src/nat20_bridge/web/` (HTML, CSS y
JavaScript sin compilar). Las rutas que usa están en `interfaz.py`:

| Ruta | Qué hace |
|---|---|
| `GET /v1/interfaz/catalogo` | Especies, clases con subclases, trasfondos, dotes, armas, armaduras, objetos, conjuros y habilidades, con nombre en español cuando lo hay. |
| `GET /v1/interfaz/ficha/{especie\|clase\|subclase\|trasfondo}/{slug}` | Ficha de una opción para el creador: datos armados desde el motor y rasgos con descripción sin marcado de Foundry. |
| `POST /v1/interfaz/elecciones` | Para una construcción (`build`), lo que hay que elegir y cuántas opciones; `competencias` (idiomas y herramientas fijos; sus elecciones van con `motor: false`) e `iniciados` (cada Iniciado en la magia con sus listas). |
| `POST /v1/interfaz/hoja` | La hoja: lo del motor más bonos de habilidades/salvaciones, iniciativa, armaduras, ataques con arma, rasgos con nombre y `conjuros_clase` (trucos, cantidad, modo conocidos/preparados y nivel máximo por clase). |
| `GET /v1/interfaz/compendio` | Monstruos (VD, tipo, PG, CA) y estados, para el compendio (lo demás sale del catálogo). |
| `GET /v1/interfaz/ficha/{conjuro\|objeto\|monstruo\|dote\|estado}/{slug}` | Ficha del compendio: `subtitulo`, `datos` (pares etiqueta/valor en español), `secciones` (acciones de monstruos) y `descripcion` sin marcado. |
| `#imprimir/{id}` (página) | Hoja para imprimir; usa `/v1/interfaz/elecciones` y `/v1/interfaz/hoja` como la hoja normal. |
| `GET /v1/laboratorio/monstruos` | Monstruos de la edición con nombre en español, VD, PG y CA. |
| `POST /v1/laboratorio/simular` | `personajes` (nombre + datos guardados), `monstruos` (slug + cantidad), `veces`, `rondas`, `semilla`: estadísticas de muchas peleas. |
| `POST /v1/laboratorio/combate` | Empieza un combate a la vista; devuelve `combate` (id), `narracion` y `vista` (orden, turno actual, opciones del personaje). |
| `GET /v1/laboratorio/combate/{id}`, `POST .../accion`, `POST .../auto`, `POST .../terminar` | Ver, hacer una acción (como un `PlayerIntent` del motor, con `actor_id`), jugar el turno de quien toque, cerrar. |
| `GET/POST /v1/personajes`, `GET/PUT/DELETE /v1/personajes/{id}` | Personajes guardados. |
- **Traducción**: todo lo que se ve está en español en las dos reglas, y
  `test_traduccion.py` falla si algo queda en inglés. Los datos del motor
  siguen en inglés: el español sale de `nombres_es.json` y
  `descripciones_es.json` (SRD) y de `textos_es.json` (tabla propia, a mano).
  Lo que edita el usuario se muestra tal cual. Los rechazos del motor los
  traduce `errores_es.py`.

## Para programar

La página está en `packages/nat20-bridge/src/nat20_bridge/web/` (HTML, CSS y
JavaScript sin compilar). Las rutas que usa están en `interfaz.py`:

| Ruta | Qué hace |
|---|---|
| `GET /v1/interfaz/catalogo` | Especies, clases con subclases, trasfondos, dotes, armas, armaduras, objetos, conjuros y habilidades, con nombre en español cuando lo hay. |
| `GET /v1/interfaz/ficha/{especie\|clase\|subclase\|trasfondo}/{slug}` | Ficha de una opción para el creador: datos armados desde el motor y rasgos con descripción sin marcado de Foundry. |
| `POST /v1/interfaz/elecciones` | Para una construcción (`build`), lo que hay que elegir y cuántas opciones; `competencias` (idiomas y herramientas fijos; sus elecciones van con `motor: false`) e `iniciados` (cada Iniciado en la magia con sus listas). |
| `POST /v1/interfaz/hoja` | La hoja: lo del motor más bonos de habilidades/salvaciones, iniciativa, armaduras, ataques con arma, rasgos con nombre y `conjuros_clase` (trucos, cantidad, modo conocidos/preparados y nivel máximo por clase). |
| `GET /v1/interfaz/compendio` | Monstruos (VD, tipo, PG, CA) y estados, para el compendio (lo demás sale del catálogo). |
| `GET /v1/interfaz/ficha/{conjuro\|objeto\|monstruo\|dote\|estado}/{slug}` | Ficha del compendio: `subtitulo`, `datos` (pares etiqueta/valor en español), `secciones` (acciones de monstruos) y `descripcion` sin marcado. |
| `#imprimir/{id}` (página) | Hoja para imprimir; usa `/v1/interfaz/elecciones` y `/v1/interfaz/hoja` como la hoja normal. |
| `GET /v1/laboratorio/monstruos` | Monstruos de la edición con nombre en español, VD, PG y CA. |
| `POST /v1/laboratorio/simular` | `personajes` (nombre + datos guardados), `monstruos` (slug + cantidad), `veces`, `rondas`, `semilla`: estadísticas de muchas peleas. |
| `POST /v1/laboratorio/combate` | Empieza un combate a la vista; devuelve `combate` (id), `narracion` y `vista` (orden, turno actual, opciones del personaje). |
| `GET /v1/laboratorio/combate/{id}`, `POST .../accion`, `POST .../auto`, `POST .../terminar` | Ver, hacer una acción (como un `PlayerIntent` del motor, con `actor_id`), jugar el turno de quien toque, cerrar. |
| `GET/POST /v1/personajes`, `GET/PUT/DELETE /v1/personajes/{id}` | Personajes guardados. |
