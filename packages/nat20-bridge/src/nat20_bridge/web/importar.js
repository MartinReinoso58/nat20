"use strict";
// Cargar contenido propio desde un archivo y guardarlo en uno para compartir.
// El archivo lo lee el motor (/v1/contenido/...): acá solo se muestra lo que
// trae, siempre como texto, y se elige si cargarlo.

const ESTADO_ARCHIVO = {
  nueva: "nuevo",
  igual: "ya lo tenés igual",
  distinta: "ya tenés uno distinto con ese nombre",
};
const PLURALES = {
  species: ["raza", "razas"], classes: ["clase", "clases"], subclasses: ["subclase", "subclases"],
  backgrounds: ["trasfondo", "trasfondos"], feats: ["dote", "dotes"], spells: ["conjuro", "conjuros"],
  items: ["objeto", "objetos"], monsters: ["monstruo", "monstruos"], features: ["rasgo", "rasgos"],
};
const MAX_ARCHIVO = 5 * 1024 * 1024;

function leerArchivo(archivo) {
  return new Promise((listo, mal) => {
    const r = new FileReader();
    r.onload = () => listo(String(r.result).replace(/^[^,]*,?/, ""));
    r.onerror = () => mal(new Error("No pude leer el archivo."));
    r.readAsDataURL(archivo);
  });
}

function contarTipos(entradas) {
  const n = {};
  for (const e of entradas) n[e.categoria] = (n[e.categoria] || 0) + 1;
  return Object.keys(PLURALES).filter((k) => n[k]).map((k) => `${n[k]} ${PLURALES[k][n[k] === 1 ? 0 : 1]}`).join(", ");
}

function bloqueCargarArchivo() {
  const panel = el("div", { class: "archivo-panel", "aria-live": "polite" });
  const elegir = el("input", { type: "file", accept: ".txt,.md,.docx,.json", hidden: true, onchange: (e) => {
    const archivo = e.target.files[0];
    e.target.value = "";
    if (archivo) revisarArchivo(archivo, panel);
  } });
  const zona = el("div", { class: "archivo-zona" },
    el("p", {}, el("b", { text: "Arrastrá el archivo hasta acá" }), " o"),
    el("button", { type: "button", class: "boton", text: "Elegir archivo", onclick: () => elegir.click() }), elegir,
    el("p", { class: "ayuda", text: "Sirven los de texto (.txt, .md), Word (.docx) y los que guarda Nat20 (.json)." }));
  const marcar = (si) => (e) => { e.preventDefault(); zona.classList.toggle("encima", si); };
  zona.addEventListener("dragover", marcar(true));
  zona.addEventListener("dragleave", marcar(false));
  zona.addEventListener("drop", (e) => {
    marcar(false)(e);
    if (e.dataTransfer.files[0]) revisarArchivo(e.dataTransfer.files[0], panel);
  });
  return el("div", { class: "bloque" }, el("h2", { text: "Cargar desde un archivo" }),
    el("p", { class: "ayuda" }, "Escribí tu clase, raza, conjuro, objeto o monstruo en un archivo y subilo: cada cosa queda en su sección. Antes de guardar vas a ver qué trae. Para saber cómo se escribe, ",
      el("a", { href: "plantillas/cartomante.txt", download: "Ejemplo Cartomante.txt", text: "bajá el ejemplo del Cartomante" }), " y cambiale lo que quieras."),
    zona, panel);
}

async function revisarArchivo(archivo, panel) {
  const mal = (texto) => panel.replaceChildren(el("p", { class: "error-motor", text: texto }));
  if (archivo.size > MAX_ARCHIVO) return mal("El archivo es demasiado grande (el máximo es 5 MB).");
  panel.replaceChildren(el("p", { class: "cargando", text: `Revisando «${archivo.name}»…` }));
  try {
    const pedido = { nombre: archivo.name, contenido: await leerArchivo(archivo) };
    mostrarRevision(await api("POST", "/v1/contenido/revisar", pedido), pedido, panel);
  } catch (e) { mal(e.message); }
}

function filaArchivo(e) {
  const problemas = (lista, clase) => lista.map((t) => el("li", { class: clase, text: errorValidacion(t) }));
  const rasgos = e.rasgos.length ? `Rasgos: ${e.rasgos.join(", ")}` : "";
  return el("li", { class: `archivo-cosa${e.errores.length ? " con-error" : ""}` },
    el("div", {}, el("b", { text: e.nombre }),
      el("span", { class: "ayuda", text: ` · ${e.edicion === "ambas" ? "reglas 2014 y 2024" : `reglas ${e.edicion}`}` }),
      el("span", { class: `archivo-estado ${e.errores.length ? "mal" : e.estado}`, text: e.errores.length ? "no se va a cargar" : ESTADO_ARCHIVO[e.estado] })),
    e.descripcion ? el("p", { class: "ayuda", text: e.descripcion }) : null,
    rasgos ? el("p", { class: "ayuda", text: rasgos }) : null,
    e.errores.length || e.avisos.length ? el("ul", { class: "archivo-problemas" }, problemas(e.errores, "mal"), problemas(e.avisos, "ojo")) : null);
}

function mostrarRevision(rev, pedido, panel) {
  const sanas = rev.entradas.filter((e) => !e.errores.length);
  const distintas = sanas.filter((e) => e.estado === "distinta");
  const nuevas = sanas.filter((e) => e.estado === "nueva");
  const malas = rev.entradas.length - sanas.length;
  const grupos = Object.keys(PLURALES).map((k) => {
    const cosas = rev.entradas.filter((e) => e.categoria === k);
    return cosas.length ? [el("h3", { text: `${CATEGORIAS[k].nombre} (${cosas.length})` }), el("ul", { class: "archivo-lista" }, cosas.map(filaArchivo))] : [];
  }).flat();
  const raras = rev.entradas.filter((e) => !PLURALES[e.categoria]);
  if (raras.length) grupos.push(el("h3", { text: "Sin reconocer" }), el("ul", { class: "archivo-lista" }, raras.map(filaArchivo)));
  const reemplazar = el("input", { type: "checkbox", onchange: () => pintarBoton() });
  const boton = el("button", { type: "button", class: "boton", onclick: () => cargarArchivo({ ...pedido, reemplazar: reemplazar.checked }, panel, boton) });
  const pintarBoton = () => {
    const n = nuevas.length + (reemplazar.checked ? distintas.length : 0);
    boton.textContent = n ? `Cargar ${n === 1 ? "1 cosa" : `${n} cosas`}` : "No hay nada nuevo para cargar";
    boton.disabled = !n;
  };
  pintarBoton();
  panel.replaceChildren(...[
    el("div", { class: "archivo-resumen" },
      el("h3", { text: rev.nombre }), rev.autor ? el("p", { class: "ayuda", text: `De ${rev.autor}` }) : null,
      el("p", { text: `Trae ${contarTipos(rev.entradas) || "cosas que no reconozco"}.` }),
      malas ? el("p", { class: "error-motor", text: `${malas === 1 ? "1 cosa tiene" : `${malas} cosas tienen`} un problema y no se ${malas === 1 ? "va" : "van"} a cargar. Corregí el archivo y volvé a subirlo; lo demás se puede cargar igual.` }) : null,
      rev.avisos.length ? el("ul", { class: "archivo-problemas" }, rev.avisos.map((t) => el("li", { class: "ojo", text: t }))) : null),
    ...grupos,
    distintas.length ? el("label", { class: "chico-check archivo-reemplazar" }, reemplazar,
      ` Reemplazar lo que ya tengo con ese nombre (${distintas.map((e) => e.nombre).join(", ")}). Si no lo marcás, queda lo tuyo.`) : null,
    el("div", { class: "acciones" }, boton,
      el("button", { type: "button", class: "boton sec", text: "Cancelar", onclick: () => panel.replaceChildren() })),
  ].filter(Boolean));
  panel.scrollIntoView({ block: "nearest" });
}

async function cargarArchivo(pedido, panel, boton) {
  boton.disabled = true;
  try {
    const r = await api("POST", "/v1/contenido/cargar", pedido);
    await refrescarContenido();
    const n = r.cargadas.length;
    aviso(`Listo: ${n === 1 ? "se cargó 1 cosa" : `se cargaron ${n} cosas`}. Ya están en su sección y en tu contenido propio.`);
    navegar();
  } catch (e) {
    boton.disabled = false;
    panel.append(el("p", { class: "error-motor", text: `No se pudo cargar: ${errorValidacion(e.message)}` }));
  }
}

function bloqueGuardarArchivo(entradas) {
  // Los rasgos van solos con su clase o su raza.
  const cosas = entradas.filter((e) => e.category !== "features");
  if (!cosas.length) return null;
  const marcas = cosas.map((e) => el("input", { type: "checkbox", value: e.slug, checked: true }));
  const nombre = el("input", { type: "text", maxlength: 120, value: "Mi contenido" });
  const autor = el("input", { type: "text", maxlength: 120, placeholder: "Opcional" });
  const error = el("p", { class: "error-motor", hidden: true });
  const poner = (si) => marcas.forEach((m) => { m.checked = si; });
  return el("details", { class: "bloque" }, el("summary", {}, el("b", { text: "Guardar en un archivo para compartir" })),
    el("p", { class: "ayuda", text: "Quien reciba el archivo lo sube en su Nat20 y le queda todo cargado. Si elegís una clase, van también sus subclases, sus rasgos y sus conjuros." }),
    el("div", { class: "campos" }, el("label", { class: "campo" }, "Nombre", nombre), el("label", { class: "campo" }, "Autor", autor)),
    el("p", {}, el("button", { type: "button", class: "boton sec chico", text: "Marcar todo", onclick: () => poner(true) }), " ",
      el("button", { type: "button", class: "boton sec chico", text: "Desmarcar todo", onclick: () => poner(false) })),
    el("div", { class: "archivo-elegir" }, cosas.map((e, i) => el("label", { class: "chico-check" }, marcas[i], ` ${e.name} `,
      el("small", { class: "ayuda", text: (CATEGORIAS[e.category] || {}).nombre || e.category })))),
    error,
    el("button", { type: "button", class: "boton", text: "Guardar archivo", onclick: async () => {
      error.hidden = true;
      try {
        const slugs = marcas.filter((m) => m.checked).map((m) => m.value);
        const paquete = await api("POST", "/v1/contenido/exportar", { slugs, nombre: nombre.value.trim() || "Mi contenido", autor: autor.value.trim() });
        const url = URL.createObjectURL(new Blob([JSON.stringify(paquete, null, 1)], { type: "application/json" }));
        el("a", { href: url, download: `${paquete.nombre.replace(/[\\/:*?"<>|]/g, " ").trim() || "Nat20"}.json` }).click();
        setTimeout(() => URL.revokeObjectURL(url), 10000);
        aviso("Archivo guardado en tus descargas.");
      } catch (e) { error.hidden = false; error.textContent = e.message; }
    } }));
}
