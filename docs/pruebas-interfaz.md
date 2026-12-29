# Pruebas de la interfaz (2026-12-20)

## Prueba masiva (rutas de la interfaz, en el proceso)

Arma personajes como la página: pide las elecciones, elige como un usuario
(mantiene lo elegido, no repite habilidades ni dotes, pericia solo en
habilidades con competencia), pide la hoja y repite cuatro vueltas.

* Cada raza × cada clase × 3 niveles al azar, con subclase, trasfondo,
  características y equipo al azar.
* Cada subclase en todos los niveles desde que se habilita.
* 1.500 multiclases de 2 o 3 clases.

| Reglas | Personajes | Hoja aceptada | Fallos |
|---|---|---|---|
| 2014 | 7.982 | 7.976 | 6, todos del probador: una mejora de +2 que pasaba de 20 (la página ahora lo explica en castellano) |
| 2024 | 2.220 | 2.220 | 0 (la primera vuelta encontró 3 problemas, arreglados abajo) |

Ningún error interno (500) en ningún caso.

Arreglado por lo que encontraron:

* Motor: la resistencia a elección del hechicero dracónico 2024 (Afinidad
  elemental) se rechazaba; ahora se acepta desde nivel 6.
* Interfaz: ofrecía dotes que el personaje ya tenía (la del trasfondo, por
  ejemplo Alerta del Criminal en el humano 2024), dotes con requisito de nivel
  o de otra dote antes de tiempo y, en 2014, los dones del DM en las mejoras.

## Prueba en el navegador

Un probador hace clic como una persona: raza, trasfondo, clase, nivel,
multiclase, subclase, completa todas las elecciones, agrega equipo y
conjuros, recorre las pestañas, cambia de reglas, vuelve al inicio y borra.
36 personajes en varias tandas: ningún error de la página; todos quedaron
guardados; borrar funciona. Lo que el motor rechaza (dos armaduras) se
muestra arriba en rojo, como corresponde.

## Arranque

* El motor arranca en ~1 segundo (con todo ya instalado).
* Abrir Nat20 cuando ya está abierto solo abre la página y sale (no rompe
  nada ni deja dos motores).

## Rendimiento (en la máquina de pruebas, 4 núcleos)

| Qué | Tiempo |
|---|---|
| Abrir la página de inicio con 300 personajes guardados | 0,37 s |
| Recalcular la hoja al cambiar el nivel (hasta verlo en pantalla) | 0,05 s (peor 0,08 s) |
| Cambiar de reglas 2014/2024 | 0,28 s |
| Catálogo completo (325 KB) | 0,19 s |
| Hoja de un mago 12 / guerrero 3 en el motor | 12 ms |
| Guardar un personaje con 500 guardados | 20 ms |
| Lista de 500 personajes | 2 ms |
| Memoria de la página | 10 MB |

## Parte 1: conjuros, idiomas, herramientas e Iniciado en la magia (2026-12-20)

* Uso real en el navegador: bardo 3 humano variante sabio (2014) con Iniciado
  en la magia de mago, y clérigo 5 alto elfo acólito (2024). Todo se completa,
  los contadores llegan a "2 de 2 / 6 de 6" y "4 de 4 / 9 de 9", y al recargar
  la página queda igual.
* Errores encontrados y arreglados:
  * Al entrar directo a un personaje antes de que cargara el catálogo, la
    página fallaba (se navegaba antes de tiempo).
  * El humano variante, kenku, hombre lagarto, tortuga, cambiante, centauro y
    cambiaformas de Mordenkainen/Volo/Eberron, forjado y leonino no ofrecían
    sus habilidades a elección (el leonino tenía Percepción fija).
  * El trasfondo ofrecía idiomas que ya se sabían (Común).
  * Se podía gastar una elección de habilidad en una que ya daba el
    trasfondo.
  * La iniciativa no sumaba Alerta ni Aprendiz de todo.
  * El acólito 2024 dejaba elegir cualquier lista para su Iniciado en la
    magia (es de clérigo).
  * Dos Iniciados en la magia podían repetir lista o conjuro.
  * Faltaban las armaduras en competencias; los botones "Completo" parecían
    activos.
* Revisión de todo junto: motor 5188 pruebas, datos 325, bridge 174 (3
  nuevas), ruff y mypy sin errores nuevos, barrido masivo 2024 2216/2220 (los
  4 restantes son del propio barrido, que pide subir una característica de
  20), navegador al azar sin errores de JavaScript.

## Partes 2 y 3: creador paso a paso y subir de nivel (2026-12-20)

* Uso real: enano de las colinas guerrero 3 campeón soldado (2014) armado
  entero con el creador (31 PG, Espada larga +4, todo elegido); humano
  variante pasado a reglas 2024 en el primer paso (vuelve solo a algo válido)
  y armado como alto elfo mago sabio con sus conjuros; subida de guerrero 3 a
  4 con promedio (40 PG) y con tirada (36 + tirada), mejora de característica,
  multiclase a mago con aviso de requisito y cancelación (vuelve a como
  estaba).
* Las 310 fichas (268 de 2014 y 42 de 2024) responden sin error ni marcado de
  Foundry.
* Errores encontrados y arreglados: la búsqueda fallaba sin filtro extra y
  cortaba la lista en 80 (había 110 razas); el orden alfabético ponía
  "Bárbaro" después de "Brujo"; si aparecía o desaparecía el paso de conjuros
  la barra de pasos quedaba vieja; la tirada de PG se guardaba en el nivel
  equivocado; el aviso de multiclase nombraba requisitos que sí se cumplían.
* Revisión de todo junto: motor 5188, datos 325, bridge 175, ruff y mypy
  bien; barrido masivo 2014 7977/7982 y 2024 2216/2220 (los que faltan son
  del propio barrido, que pide subir una característica de 20); navegador al
  azar por el creador y la hoja sin errores de JavaScript.

## Parte 4: laboratorio de pruebas (2026-12-20)

* Uso real en el navegador: guerrero 5 y maga 5 contra 4 goblins. Dificultad
  2014 "fácil" (500 PX ajustados); 100 simulaciones en unos 5 s con 100 % de
  victorias y 3,4 rondas en promedio; combate a la vista jugado turno a turno
  hasta "¡Ganaron los personajes!", sin errores de JavaScript.
* Errores encontrados y arreglados: la maga sin armas pegaba con el puño (ahora
  usa sus trucos, y también los prefiere si su característica mágica es mejor
  que Fuerza y Destreza); se repetían renglones de "no pudo atacar"; las
  simulaciones nunca terminaban antes del tope (ahora paran cuando cae un
  bando); el daño de un ataque de oportunidad se anotaba a otro; quedaban
  renglones en inglés ("moves 5 ft"); el turno podía quedar en un goblin
  muerto (ahora se salta solo).
* Pruebas nuevas del bridge: 7 (monstruos, simulación con misma semilla,
  combate entero sin turnos de muertos y narrado en español, acción imposible,
  combate inexistente).
* Revisión de todo junto: bridge 182, partes 1 a 3 en el navegador otra vez y
  navegador al azar sin errores de JavaScript.

## Parte 5: compendio (2026-12-20)

* Las 3.753 fichas (2.453 de 2014 y 1.300 de 2024, de todos los tipos)
  responden sin error y sin marcado de Foundry (enlaces, tiradas, consultas
  y entidades HTML). En el bloque de los monstruos se calculan los ataques
  (bono al golpe, alcance y daño con modificador) y las CD de salvación.
* Uso real en el navegador: las 9 secciones con tres fichas cada una;
  búsqueda "bola de fuego"; filtro conjuros de mago de nivel 3 (46);
  objetos mágicos (1.038); cambio a 2024 estando en una ficha que no existe
  en esas reglas (avisa sin error); estados de 2024; celular a 420 px.
* Errores encontrados y arreglados: enlaces con etiqueta (`{tail}`), consultas
  `[[lookup]]`, fórmulas `[[ceil(...)]]`, `&amp;Reference` y huecos como
  `{monster}` quedaban en los textos; al ir a otra pantalla mientras la hoja
  se recalculaba saltaba un error de JavaScript (ahora se descarta el cálculo
  viejo); el combate del laboratorio se perdía al ir y volver (ahora se
  retoma); "Jugar hasta mi turno" seguía si uno se iba a otra pantalla.
* Revisión de todo junto: bridge 183, partes 1 a 4 otra vez en el navegador
  y navegador al azar, sin errores de JavaScript.

## Parte 6: contenido propio y modos (2026-12-20)

* Uso real en el navegador: copiar el goblin como "Goblin Jefe" (25 PG,
  CA 17, Fuerza 14), verlo en el compendio y elegirlo en el laboratorio;
  cambiar el orco oficial a 30 PG desde su ficha (el formulario marca
  "oficial: 15"); apagar el modo edición (vuelve a 15) y prenderlo; PG -5
  (no guarda y avisa en castellano); JSON roto (avisa); apagar el goblin
  propio (desaparece del compendio); borrarlo y volver el orco al libro.
  Copias de un conjuro, un objeto, una raza y una clase, y una hoja armada
  con la raza, la clase y la espada propias (el motor las usa).
* Errores encontrados y arreglados: los errores del esquema llegaban en
  inglés; la lista para elegir salía desordenada; lo copiado decía "SRD"
  como origen (ahora "tu contenido propio").
* Revisión de todo junto: bridge 184, partes 1 a 5 otra vez en el
  navegador, sin errores de JavaScript (el único aviso de la consola es el
  422 buscado a propósito).

## Parte 7: imprimir y guardar en PDF (2026-12-20)

* Uso real: guerrero 5 y maga 5 (con conjuros) desde su hoja a "Imprimir /
  PDF", guardados como PDF A4 con el navegador: 2 páginas con el texto de
  los rasgos (la maga, 3) y 1 página sin el texto. Personaje de reglas 2024
  abierto con las reglas 2014 puestas (cambia solo); personaje que no existe
  (avisa); "Volver a la hoja".
* Errores encontrados y arreglados: los rasgos de la hoja venían sin limpiar
  del marcado de Foundry y cortados en 1.500 letras (ahora limpios, 1.941
  rasgos de 2014 y 243 de 2024 revisados sin marcado); el fondo beige salía
  en el PDF.
* Prueba nueva de saltar rápido entre todas las pantallas (120 saltos al
  azar con cambios de reglas y botones, tres veces): aparecieron 4 errores de
  JavaScript (una pantalla vieja que terminaba de cargar encima de la nueva)
  y quedaron arreglados; después, 0 errores.
* Revisión final de todo junto: bridge 184; partes 1 a 7 en el navegador;
  navegador al azar por el creador; saltos al azar. El motor y los datos no
  cambiaron en las partes 4 a 7 (sus pruebas, 5.188 y 325, pasaron con la
  parte 3).
* Después, en el combate a la vista: "Atacar con" un arma cuerpo a cuerpo
  con el objetivo lejos fallaba con "no puede moverse" (el motor no mueve
  nada si el camino entero no entra en el movimiento). Ahora el personaje se
  acerca lo que le dé el movimiento (ruta nueva `.../acercarse`, también en
  el turno automático) y el motivo de no poder moverse sale en castellano.
  Un 1 natural se narra como tal.

## Arreglos pedidos después ("Arregla eso primero", 2026-12-21)

* **Iniciado de Strixhaven** en pantalla (elegir colegio, trucos y conjuro).
* **Multiclase con una subclase por clase**: motor (`extra_subclass_slugs`),
  hoja, creador, subir de nivel, laboratorio, resumen e impresión.
* **Simulación que gasta recursos**: Furia, curas, Nuevas energías, conjuros
  con espacio, Golpe divino, Oleada de acción y Ráfaga de golpes; el resultado
  muestra qué gastó cada uno. Errores del motor encontrados y arreglados de
  paso: los paladines de nivel 2 a 4 nunca podían usar Golpe divino (el turno
  se cerraba tras su único ataque); Proyectil mágico 2014 tiraba un dardo y
  Rayo abrasador (2014 y 2024) un rayo.
* **Descripciones del SRD en español** (SRD 5.1 y 5.2.1 en español,
  CC-BY-4.0) en el compendio, el creador, la hoja y la impresión; párrafos y
  tablas con su renglón; nombres de 2024 según el SRD 5.2.1.
* Verificación: motor 5.201, datos 325 y bridge 189 pruebas sin fallas; ruff y
  mypy limpios; 3.753 fichas y 2.184 rasgos sin marcado suelto; navegador
  (partes 1 a 7, multiclase, Strixhaven, 240 saltos al azar y clics al azar
  en el creador) sin errores de JavaScript.
