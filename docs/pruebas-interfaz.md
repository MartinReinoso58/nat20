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
