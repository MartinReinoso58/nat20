# Cargar contenido propio desde un archivo

En **Contenido propio › Cargar desde un archivo** se sube un archivo con una
clase, una raza, un conjuro, un objeto, un monstruo… Nat20 muestra qué trae,
avisa en castellano qué está mal (con el número de renglón) y recién al tocar
**Cargar** lo guarda, cada cosa en su sección y marcada como contenido propio.

Sirven dos formas:

* **La plantilla** (`.txt`, `.md` o Word `.docx`): se escribe a mano. El ejemplo
  completo es [`cartomante.txt`](../packages/nat20-bridge/src/nat20_bridge/web/plantillas/cartomante.txt),
  que se baja desde la misma pantalla y trae una cosa de cada tipo.
* **El paquete** (`.json`): lo escribe **Guardar en un archivo para compartir**.
  Quien lo recibe lo sube igual que el otro.

Un PDF no se puede: su texto viene sin orden. Tampoco archivos de otros
programas; el formato de Nivel20 no se pudo confirmar.

## La plantilla

Arriba, si se quiere, `Nombre:`, `Autor:` y `Reglas:` (`2014`, `2024` o
`ambas`). Después cada cosa empieza con su título en mayúsculas y abajo van sus
datos, uno por renglón; lo demás es la descripción. Los rasgos van debajo de su
dueño: `RASGO nivel 3: Nombre`.

| Título | Obligatorio | Opcional |
|---|---|---|
| `CLASE` | Dado de golpe, Salvaciones | Característica principal, Armaduras, Armas, Herramientas, Habilidades, Conjuros, Cuántos conjuros, Trucos, Lista de conjuros, Nivel de subclase, Mejoras de característica, Dinero inicial |
| `SUBCLASE` | De la clase | Conjuros, Cuántos conjuros, Trucos, Lista de conjuros |
| `RAZA` | | Tamaño, Tipo, Velocidad, Vuelo, Nado, Trepar, Visión en la oscuridad, Características, Idiomas, Habilidades, Resistencias, Armas, Herramientas |
| `TRASFONDO` | | Habilidades, Herramientas, Idiomas, Características, Dote |
| `DOTE` | | Requisito, Nivel mínimo, Repetible |
| `CONJURO` / `TRUCO` | Nivel (solo conjuro), Escuela, Alcance | Clases, Lanzamiento, Componentes, Duración, Ritual, Ataque, Salvación, Área, Cura, A niveles superiores |
| `ARMA` / `ARMADURA` | Base (una oficial) | Bono, Daño extra, Rareza, Sintonía, Peso, Precio, CA, Bono a salvaciones, Bono a conjuros |
| `OBJETO` | | Lo mismo que un arma |
| `MONSTRUO` | CA, PG, Desafío, Características | Tamaño, Tipo, Alineamiento, Velocidad, Salvaciones, Habilidades, Resistencias, Inmunidades, Vulnerabilidades, Inmunidad a estados, Visión en la oscuridad, Idiomas |
| `RASGO` (de clase o raza) | | Usos, Igual que (un rasgo oficial) |
| `ACCIÓN`, `ACCIÓN ADICIONAL`, `REACCIÓN`, `ACCIÓN LEGENDARIA` (de monstruo) | | Ataque, Salvación, Área, Recarga, Usos por día, Costo |

El motor aplica solo lo que está en los datos (dados, salvaciones, usos,
bonos). Lo que un rasgo dice con palabras queda escrito en la hoja, para que lo
apliquen el jugador o el director.

## Si algo ya existe

Una cosa con el mismo nombre que otra tuya no se pisa, salvo que se marque
**Reemplazar**. Antes de guardar queda una copia de lo anterior en
`homebrew.antes-de-importar.json`, en la carpeta de datos.

## Por dentro

`POST /v1/contenido/revisar`, `/cargar` y `/exportar` (`routes_contenido.py`);
`plantilla.py` lee el texto y `paquete.py` revisa, carga y exporta. No están
entre las rutas que ve quien juega online en una sala ajena.

El archivo es de otra persona y se trata como datos: nada se ejecuta. Hay topes
de tamaño, cantidad, anidado, dados y cuentas; los nombres internos no pueden
salir de su carpeta; un Word con entidades se rechaza; todo pasa por el esquema
del corpus y se arma un personaje de prueba con cada clase, subclase, raza,
trasfondo y arma. Lo que falla no se carga y lo demás sí.
