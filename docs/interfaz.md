# Interfaz de Nat20 (etapa 1)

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
* **Hoja**, con cajas fijas arriba (CA, PG, velocidad, iniciativa, bono de
  competencia, percepción pasiva) y pestañas:
  * **Construcción**: raza/especie, trasfondo, clase, nivel, subclase
    (se habilita en su nivel), multiclase, características base (con botón de
    matriz estándar), y **Elecciones**: todo lo que la combinación pide
    elegir (habilidades, pericia, estilos de combate, invocaciones, puntos de
    raza 2014, mejora de trasfondo 2024, mejoras de característica o dote, el
    +1 de las medias dotes, la dote del humano variante). Cada elección dice
    cuántas faltan. Abajo, "Ajustes a mano" (modo edición).
  * **Características**: valores y modificadores, salvaciones y habilidades
    con su bono (competencia y pericia marcadas).
  * **Combate**: ataques con arma (bono y daño), PG actuales y máximos,
    dados de golpe, resistencias, sentidos y movimiento.
  * **Rasgos y dotes**: con su descripción.
  * **Conjuros**: espacios de conjuro y la lista de conocidos/preparados.
  * **Equipo**: buscador de los objetos de la edición; armadura y escudo
    cuentan como puestos; casilla de sintonía en los que la piden.
  * **Notas**: texto libre.

Cada cambio se recalcula en el motor y se guarda solo. Si el motor no acepta
la construcción (por ejemplo, dos armaduras) lo dice arriba en rojo.

Los personajes se guardan en `~/.nat20-bridge/personajes.json` (en Windows,
`C:\Users\<usuario>\.nat20-bridge\`). Cada uno recuerda con qué reglas se
armó: al abrirlo, Nat20 cambia a esas reglas.

## Qué no hace todavía

* No controla cuántos conjuros se conocen ni de qué lista, ni idiomas ni
  herramientas.
* Iniciado en la magia (2024) y Iniciado de Strixhaven no tienen su
  elección en pantalla todavía.
* Etapas siguientes propuestas: creador paso a paso, laboratorio de pruebas
  (combates y simulaciones), compendio, exportar a PDF, subir de nivel y
  pantalla de contenido propio.

## Para programar

La página está en `packages/nat20-bridge/src/nat20_bridge/web/` (HTML, CSS y
JavaScript sin compilar). Las rutas que usa están en `interfaz.py`:

| Ruta | Qué hace |
|---|---|
| `GET /v1/interfaz/catalogo` | Especies, clases con subclases, trasfondos, dotes, armas, armaduras, objetos, conjuros y habilidades, con nombre en español cuando lo hay. |
| `POST /v1/interfaz/elecciones` | Para una construcción (`build`), lo que hay que elegir y cuántas opciones. |
| `POST /v1/interfaz/hoja` | La hoja: lo del motor más bonos de habilidades/salvaciones, ataques con arma y rasgos con nombre. |
| `GET/POST /v1/personajes`, `GET/PUT/DELETE /v1/personajes/{id}` | Personajes guardados. |
