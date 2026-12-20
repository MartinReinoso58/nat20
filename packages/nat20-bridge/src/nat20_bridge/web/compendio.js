"use strict";
// Compendio: todo el contenido de las reglas activas para consultar. A la
// izquierda la lista con buscador y filtros; a la derecha la ficha. La
// dirección queda en #compendio/<seccion>/<slug> para poder volver o enlazar.

const K = {
  extra: null,        // monstruos y estados (/v1/interfaz/compendio)
  edicion: null,
  fichas: new Map(),  // "edición/tipo/slug" → ficha
  q: "",
  filtros: {},
};

const ESCUELAS = { abj: "Abjuración", con: "Conjuración", div: "Adivinación", enc: "Encantamiento", evo: "Evocación", ill: "Ilusión", nec: "Nigromancia", trs: "Transmutación" };
const CATEGORIAS_DOTE = { origin: "De origen", general: "General", fighting_style: "Estilo de combate", epic_boon: "Don épico" };

// Cada sección: de dónde sale la lista, qué tipo de ficha pide y sus filtros.
const SECCIONES = {
  razas: { titulo: () => S.modos.edicion === "2014" ? "Razas" : "Especies", tipo: "especie", lista: () => S.catalogo.especies },
  clases: { titulo: () => "Clases", tipo: "clase", lista: () => S.catalogo.clases },
  subclases: {
    titulo: () => "Subclases", tipo: "subclase",
    lista: () => S.catalogo.clases.flatMap((c) => c.subclases.map((s) => ({ ...s, clase: c.slug, detalle: c.nombre }))),
    filtros: () => [["clase", "Clase", S.catalogo.clases.map((c) => [c.slug, c.nombre])]],
  },
  trasfondos: { titulo: () => "Trasfondos", tipo: "trasfondo", lista: () => S.catalogo.trasfondos },
  dotes: {
    titulo: () => "Dotes", tipo: "dote",
    lista: () => S.catalogo.dotes.map((d) => ({ ...d, detalle: CATEGORIAS_DOTE[d.categoria] || d.categoria })),
    filtros: () => [["categoria", "Tipo", Object.entries(CATEGORIAS_DOTE).filter(([k]) => S.catalogo.dotes.some((d) => d.categoria === k))]],
  },
  conjuros: {
    titulo: () => "Conjuros", tipo: "conjuro",
    lista: () => S.catalogo.conjuros.map((c) => ({ ...c, detalle: `${c.nivel ? `Nv ${c.nivel}` : "Truco"} · ${ESCUELAS[c.escuela] || c.escuela}${c.concentracion ? " · C" : ""}${c.ritual ? " · R" : ""}` })),
    filtros: () => [
      ["nivel", "Nivel", [["0", "Trucos"], ...[1, 2, 3, 4, 5, 6, 7, 8, 9].map((n) => [String(n), `Nivel ${n}`])]],
      ["clases", "Clase", S.catalogo.clases.map((c) => [c.slug, c.nombre])],
      ["escuela", "Escuela", Object.entries(ESCUELAS)],
    ],
    orden: (a, b) => a.nivel - b.nivel || a.nombre.localeCompare(b.nombre, "es"),
  },
  objetos: {
    titulo: () => "Objetos", tipo: "objeto",
    lista: () => S.catalogo.objetos.map((o) => ({ ...o, clase_obj: o.magico ? "magico" : o.tipo, detalle: `${{ weapon: "arma", armor: "armadura", magic_item: "mágico", item: "equipo" }[o.tipo] || o.tipo}${o.magico && o.tipo !== "magic_item" ? " mágica" : ""}${o.sintonia ? " · sintonía" : ""}` })),
    filtros: () => [["clase_obj", "Tipo", [["weapon", "Armas"], ["armor", "Armaduras"], ["magico", "Mágicos"], ["item", "Equipo"]]]],
  },
  monstruos: {
    titulo: () => "Monstruos", tipo: "monstruo",
    lista: () => K.extra.monstruos.map((m) => ({ ...m, rango: rangoVD(m.cr), detalle: `VD ${m.vd} · ${m.tipo}` })),
    filtros: () => [
      ["rango", "Desafío", [["a", "VD 0 a 1"], ["b", "VD 2 a 4"], ["c", "VD 5 a 10"], ["d", "VD 11 a 16"], ["e", "VD 17 o más"]]],
      ["tipo", "Tipo", [...new Set(K.extra.monstruos.map((m) => m.tipo))].sort().map((t) => [t, t])],
    ],
    orden: (a, b) => a.cr - b.cr || a.nombre.localeCompare(b.nombre, "es"),
  },
  estados: { titulo: () => "Estados", tipo: "estado", lista: () => K.extra.estados },
};

function rangoVD(cr) { return cr <= 1 ? "a" : cr <= 4 ? "b" : cr <= 10 ? "c" : cr <= 16 ? "d" : "e"; }

async function vistaCompendio(ruta) {
  guardarAhora();
  S.pj = null;
  const [seccion = "razas", slug = ""] = (ruta || "").split("/");
  const sec = SECCIONES[seccion] ? seccion : "razas";
  if (K.edicion !== S.modos.edicion) {
    K.extra = null; K.filtros = {}; K.edicion = S.modos.edicion;
  }
  const nav = S.nav;
  if (!K.extra) K.extra = await api("GET", "/v1/interfaz/compendio");
  if (nav !== S.nav) return;
  const vista = document.getElementById("vista");
  const actual = vista.querySelector(".compendio");
  if (!actual || actual.dataset.seccion !== sec || actual.dataset.edicion !== S.modos.edicion) {
    if (!actual || actual.dataset.seccion !== sec) { K.q = ""; }
    vista.replaceChildren(el("section", { class: "compendio", "data-seccion": sec, "data-edicion": S.modos.edicion },
      el("div", { class: "bienvenida" }, el("h1", { text: "Compendio" }),
        el("p", { text: `Todo lo que trae Nat20 con las reglas ${S.modos.edicion}. Buscá y tocá un nombre para ver su ficha.` })),
      el("nav", { class: "comp-secciones" }, Object.entries(SECCIONES).map(([k, s]) =>
        el("a", { href: `#compendio/${k}`, class: k === sec ? "activo" : "", text: s.titulo() }))),
      el("div", { class: "comp-grilla" },
        el("div", { class: "bloque comp-lista" },
          el("input", { type: "search", class: "comp-buscar", placeholder: "Buscar…", value: K.q, oninput: (e) => { K.q = e.target.value; pintarListaCompendio(sec, slug); } }),
          el("div", { class: "comp-filtros" }),
          el("p", { class: "ayuda comp-cuenta" }),
          el("div", { class: "comp-resultados" })),
        el("div", { class: "bloque comp-ficha ficha" }, el("p", { class: "ayuda", text: "Elegí algo de la lista." })))));
    pintarFiltrosCompendio(sec);
  }
  pintarListaCompendio(sec, slug);
  await mostrarFichaCompendio(sec, slug);
}

function pintarFiltrosCompendio(sec) {
  const cont = document.querySelector(".comp-filtros");
  const filtros = (SECCIONES[sec].filtros || (() => []))();
  K.filtros[sec] = K.filtros[sec] || {};
  cont.replaceChildren(...filtros.map(([campo, etiqueta, opciones]) => el("label", { class: "campo" }, etiqueta,
    el("select", { onchange: (e) => { K.filtros[sec][campo] = e.target.value; pintarListaCompendio(sec, null); } },
      el("option", { value: "", text: "Todos" }),
      opciones.map(([v, t]) => el("option", { value: v, text: t, selected: K.filtros[sec][campo] === v }))))));
}

function filtroCompendio(sec) {
  const f = K.filtros[sec] || {};
  return (o) => Object.entries(f).every(([campo, v]) => {
    if (!v) return true;
    const x = o[campo];
    return Array.isArray(x) ? x.includes(v) : String(x) === v;
  });
}

function pintarListaCompendio(sec, slug) {
  const s = SECCIONES[sec];
  const lista = filtrarYOrdenar(s.lista(), K.q.trim(), filtroCompendio(sec), 5000);
  if (s.orden && !K.q.trim()) lista.sort(s.orden);
  const elegido = slug ?? (location.hash.split("/")[2] || "");
  const cont = document.querySelector(".comp-resultados");
  document.querySelector(".comp-cuenta").textContent = `${lista.length} resultado${lista.length === 1 ? "" : "s"}`;
  const visibles = lista.slice(0, 400);
  cont.replaceChildren(...visibles.map((o) => el("a", {
    href: `#compendio/${sec}/${o.slug}`, class: `comp-item${o.slug === elegido ? " activo" : ""}`,
  }, el("span", { text: o.nombre }), o.detalle ? el("small", { text: o.detalle }) : null)));
  const activo = cont.querySelector(".comp-item.activo");
  if (activo && (activo.offsetTop < cont.scrollTop || activo.offsetTop > cont.scrollTop + cont.clientHeight - 40)) {
    cont.scrollTop = activo.offsetTop - 80;
  }
  if (lista.length > visibles.length) cont.append(el("p", { class: "ayuda", text: `Y ${lista.length - visibles.length} más: escribí en el buscador para encontrarlos.` }));
}

async function fichaCompendio(tipo, slug) {
  const clave = `${S.modos.edicion}/${tipo}/${slug}`;
  if (!K.fichas.has(clave)) K.fichas.set(clave, await api("GET", `/v1/interfaz/ficha/${tipo}/${encodeURIComponent(slug)}`));
  return K.fichas.get(clave);
}

async function mostrarFichaCompendio(sec, slug) {
  const caja = document.querySelector(".comp-ficha");
  if (!caja) return;
  if (!slug) { caja.replaceChildren(el("p", { class: "ayuda", text: "Elegí algo de la lista." })); return; }
  if (!SECCIONES[sec].lista().some((o) => o.slug === slug)) {
    caja.replaceChildren(el("p", { class: "ayuda", text: `Eso no está en las reglas ${S.modos.edicion}. Elegí algo de la lista.` }));
    return;
  }
  caja.replaceChildren(el("p", { class: "ayuda", text: "Cargando…" }));
  try {
    const f = await fichaCompendio(SECCIONES[sec].tipo, slug);
    if (location.hash.split("/")[2] !== slug) return;  // ya eligió otra
    caja.replaceChildren(...pintarFicha(f), botonesPropio(sec, slug));
    if (window.innerWidth < 860) caja.scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (e) {
    caja.replaceChildren(el("p", { class: "error-motor", text: `No encontré esa ficha con las reglas ${S.modos.edicion}.` }));
  }
}

// Desde una ficha: copiarla como contenido propio o cambiar la oficial.
function botonesPropio(sec, slug) {
  const cat = SECCION_A_CATEGORIA[sec];
  if (!cat) return null;
  const propio = slug.startsWith("hb-");
  return el("div", { class: "acciones acciones-ficha" },
    propio ? el("a", { class: "boton chico", href: `#propio/editar/${slug}`, text: "Editar (es tuyo)" }) : null,
    CATEGORIAS[cat].soloEdicion ? null : el("a", { class: "boton chico sec", href: `#propio/copiar/${cat}/${slug}`, text: "Copiar como propio" }),
    propio ? null : el("a", { class: "boton chico sec", href: `#propio/oficial/${cat}/${slug}`, text: "Cambiar lo oficial" }));
}
