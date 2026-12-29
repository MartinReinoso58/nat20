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
  razas: { titulo: () => S.modos.edicion === "2014" ? "Razas" : "Especies", tipo: "especie", lista: () => S.catalogo.especies, familias: (o) => familiaDe(o), unidad: "variantes" },
  clases: { titulo: () => "Clases", tipo: "clase", lista: () => S.catalogo.clases, conSubclases: true },
  subclases: {
    titulo: () => "Subclases", tipo: "subclase",
    lista: () => S.catalogo.clases.flatMap((c) => c.subclases.map((s) => ({ ...s, clase: c.slug, detalle: c.nombre }))),
    filtros: () => [["clase", "Clase", S.catalogo.clases.map((c) => [c.slug, c.nombre])]],
    familias: (o) => o.detalle, unidad: "subclases",
  },
  trasfondos: { titulo: () => "Trasfondos", tipo: "trasfondo", lista: () => S.catalogo.trasfondos },
  dotes: {
    titulo: () => "Dotes", tipo: "dote",
    lista: () => S.catalogo.dotes.map((d) => ({ ...d, detalle: CATEGORIAS_DOTE[d.categoria] || d.categoria })),
    filtros: () => [["categoria", "Tipo", Object.entries(CATEGORIAS_DOTE).filter(([k]) => S.catalogo.dotes.some((d) => d.categoria === k))]],
    // Con 2024, en grupos por tipo; con 2014 (casi todas generales), por libro.
    familias: (o) => S.modos.edicion === "2024" ? o.detalle : (o.libro ? libroCorto(o.libro) : "Otras"), unidad: "dotes",
  },
  conjuros: {
    titulo: () => "Conjuros", tipo: "conjuro",
    lista: () => S.catalogo.conjuros.filter((c) => !c.repetido).map((c) => ({ ...c, detalle: `${c.nivel ? `Nv ${c.nivel}` : "Truco"} · ${ESCUELAS[c.escuela] || c.escuela}${c.concentracion ? " · C" : ""}${c.ritual ? " · R" : ""}` })),
    filtros: () => [
      ["nivel", "Nivel", [["0", "Trucos"], ...[1, 2, 3, 4, 5, 6, 7, 8, 9].map((n) => [String(n), `Nivel ${n}`])]],
      ["clases", "Clase", S.catalogo.clases.filter((c) => c.lanzador).map((c) => [c.slug, c.nombre])],
      ["escuela", "Escuela", Object.entries(ESCUELAS)],
    ],
    ordenes: [["nivel", "Por nivel", (o) => o.nivel, (k) => (k ? `Nivel ${k}` : "Trucos")], ["escuela", "Por escuela", (o) => ESCUELAS[o.escuela] || o.escuela]],
  },
  objetos: {
    titulo: () => "Objetos", tipo: "objeto",
    lista: () => S.catalogo.objetos.map((o) => ({ ...o, clase_obj: grupoObjeto(o), sub_obj: subtipoObjeto(o), detalle: tipoObjeto(o) })),
    filtros: () => [
      ["clase_obj", "Tipo", GRUPOS_EQUIPO],
      ["sub_obj", "Clase", [...SUBTIPOS_EQUIPO.arma, ...SUBTIPOS_EQUIPO.armadura]],
      ["rareza", "Rareza", SUBTIPOS_EQUIPO.magico],
    ],
    ordenes: [
      ["tipo", "Por tipo", (o) => GRUPOS_EQUIPO.findIndex(([g]) => g === o.clase_obj), (k) => (GRUPOS_EQUIPO[k] || [0, "Otros"])[1]],
      ["rareza", "Por rareza", (o) => (o.rareza ? SUBTIPOS_EQUIPO.magico.findIndex(([r]) => r === o.rareza) : 99), (k, l) => (l[0].rareza ? nombreSubtipo("magico", l[0].rareza) : "Sin magia")],
    ],
  },
  monstruos: {
    titulo: () => "Monstruos", tipo: "monstruo",
    lista: () => K.extra.monstruos.map((m) => ({ ...m, rango: rangoVD(m.cr), detalle: `VD ${m.vd} · ${m.tipo}` })),
    filtros: () => [
      ["rango", "Desafío", [["a", "VD 0 a 1"], ["b", "VD 2 a 4"], ["c", "VD 5 a 10"], ["d", "VD 11 a 16"], ["e", "VD 17 o más"]]],
      ["tipo", "Tipo", [...new Set(K.extra.monstruos.map((m) => m.tipo))].sort().map((t) => [t, t])],
    ],
    ordenes: [["vd", "Por valor de desafío", (o) => o.cr, (k, l) => `VD ${l[0].vd}`], ["tipo", "Por tipo", (o) => o.tipo]],
  },
  estados: { titulo: () => "Estados", tipo: "estado", lista: () => K.extra.estados },
  opciones: {
    titulo: () => "Maniobras y opciones", tipo: "opcion",
    lista: () => K.extra.opciones,
    filtros: () => [["tipo", "Tipo", [...new Set(K.extra.opciones.map((o) => o.tipo))].sort().map((t) => [t, t])]],
    ordenes: [["tipo", "Por tipo", (o) => o.tipo]],
  },
  reglas: { titulo: () => "Reglas", tipo: "regla", lista: () => K.extra.reglas },
};

const UNA = { variantes: "variante", subclases: "subclase", dotes: "dote" };
function rangoVD(cr) { return cr <= 1 ? "a" : cr <= 4 ? "b" : cr <= 10 ? "c" : cr <= 16 ? "d" : "e"; }

async function vistaCompendio(ruta) {
  if (!(await salirDelPersonaje())) return;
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
      el("div", { class: "bienvenida" }, el("h1", { text: SECCIONES[sec].titulo() }),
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

function librosDe(sec) {
  const libros = [...new Set(SECCIONES[sec].lista().map((o) => o.libro).filter(Boolean))];
  return libros.sort((a, b) => ordenLibro(a).localeCompare(ordenLibro(b), "es"));
}

function pintarFiltrosCompendio(sec) {
  const cont = document.querySelector(".comp-filtros");
  const s = SECCIONES[sec];
  const filtros = (s.filtros || (() => []))();
  const libros = librosDe(sec);
  if (libros.length > 1) filtros.push(["libro", "Libro", libros.map((l) => [l, libroCorto(l)])]);
  K.filtros[sec] = K.filtros[sec] || {};
  K.orden = K.orden || {};
  const ordenes = [["alfa", "Alfabético"], ...(libros.length > 1 ? [["libro", "Por libro"]] : []), ...(s.ordenes || []).map(([k, t]) => [k, t])];
  cont.replaceChildren(...filtros.map(([campo, etiqueta, opciones]) => el("label", { class: "campo" }, etiqueta,
    el("select", { onchange: (e) => { K.filtros[sec][campo] = e.target.value; pintarListaCompendio(sec, null); } },
      el("option", { value: "", text: "Todos" }),
      opciones.map(([v, t]) => el("option", { value: v, text: t, selected: K.filtros[sec][campo] === v }))))),
  ...(ordenes.length > 1 ? [el("label", { class: "campo" }, "Ordenar",
    el("select", { onchange: (e) => { K.orden[sec] = e.target.value; pintarListaCompendio(sec, null); } },
      ordenes.map(([v, t]) => el("option", { value: v, text: t, selected: (K.orden[sec] || "alfa") === v }))))] : []));
}

// Familia de una raza: Elfo, Enano, Genasi... ("Elfo de los bosques" → "Elfo").
// Si no es de una familia conocida, su primera palabra.
const FAMILIAS_RAZA = [
  [/semielf|half-?elf/, "Semielfo"], [/semiorc|half-?orc/, "Semiorco"], [/\belf|elfo|eladrin/, "Elfo"], [/enan|dwarf|duergar/, "Enano"],
  [/median|halfling/, "Mediano"], [/gnom|gnome/, "Gnomo"], [/genasi/, "Genasi"], [/human|humano/, "Humano"],
  [/tiefling/, "Tiefling"], [/aasimar/, "Aasimar"], [/draconid|dragonborn/, "Dracónido"], [/cambiaform|shifter/, "Cambiaformas"],
];
function familiaDe(o) {
  const n = normal(o.nombre);
  for (const [re, fam] of FAMILIAS_RAZA) if (re.test(n)) return fam;
  return o.nombre.replace(/\s*\(.*\)\s*$/, "").split(/[\s,]+/)[0];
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
  const q = K.q.trim();
  const lista = filtrarYOrdenar(s.lista(), q, filtroCompendio(sec), 5000);
  const alfa = (a, b) => normal(a.nombre).localeCompare(normal(b.nombre), "es");
  // Siempre alfabético por defecto; si busca, primero lo que empieza igual.
  const nq = normal(q);
  lista.sort((a, b) => (q ? normal(b.nombre).startsWith(nq) - normal(a.nombre).startsWith(nq) : 0) || alfa(a, b));
  const elegido = slug ?? (location.hash.split("/")[2] || "");
  const cont = document.querySelector(".comp-resultados");
  document.querySelector(".comp-cuenta").textContent = `${lista.length} resultado${lista.length === 1 ? "" : "s"}`;
  const item = (o) => {
    const extra = [o.detalle, o.libro && (sec === "razas" || sec === "trasfondos" || sec === "clases") ? libroCorto(o.libro) : null].filter(Boolean).join(" · ");
    return el("a", { href: `#compendio/${sec}/${o.slug}`, class: `comp-item${o.slug === elegido ? " activo" : ""}` },
      el("span", { text: o.nombre }), extra ? el("small", { text: extra }) : null);
  };
  const modo = (K.orden && K.orden[sec]) || "alfa";
  const conf = modo === "libro" ? ["libro", "", (o) => ordenLibro(o.libro), (k, l) => libroCorto(l[0].libro)] : (s.ordenes || []).find(([k]) => k === modo);
  let hijos;
  if (conf) {
    const [, , clave, titulo] = conf;
    hijos = agrupar(lista, clave).flatMap(([k, l]) => [
      el("h4", { class: "comp-grupo", text: `${titulo ? titulo(k, l) : k} (${l.length})` }), ...l.map(item)]);
  } else if (s.conSubclases) {
    // Clases: cada una es una tarjeta que se abre y muestra sus subclases.
    hijos = lista.map((c) => {
      const subs = (c.subclases || []).filter((x) => !q || normal(x.nombre).includes(nq) || normal(c.nombre).includes(nq))
        .sort((a, b) => normal(a.nombre).localeCompare(normal(b.nombre), "es"));
      return el("details", { class: "comp-familia", open: !!q || c.slug === elegido },
        el("summary", {}, el("span", { text: c.nombre }), el("small", { text: ` · ${c.subclases.length} ${c.subclases.length === 1 ? "subclase" : "subclases"}` })),
        el("a", { href: `#compendio/clases/${c.slug}`, class: `comp-item${c.slug === elegido ? " activo" : ""}` },
          el("span", { text: `La clase: ${c.nombre}` }), el("small", { text: "dado de golpe, competencias y rasgos" })),
        ...subs.map((x) => el("a", { href: `#compendio/subclases/${x.slug}`, class: "comp-item" },
          el("span", { text: x.nombre }), x.libro ? el("small", { text: libroCorto(x.libro) }) : "")));
    });
  } else if (s.familias) {
    // Las de una misma familia (Elfo, Enano...; las subclases de una clase)
    // van en una tarjeta que se abre y muestra todas.
    const grupos = agrupar(lista, s.familias).sort((a, b) => normal(a[0]).localeCompare(normal(b[0]), "es"));
    hijos = grupos.map(([fam, l]) => l.length === 1 && s.unidad === "variantes" ? item(l[0])
      : el("details", { class: "comp-familia", open: !!q || grupos.length === 1 || l.some((o) => o.slug === elegido) },
        el("summary", {}, el("span", { text: fam }), el("small", { text: ` · ${l.length} ${l.length === 1 ? UNA[s.unidad] : s.unidad}` })), ...l.map(item)));
  } else {
    hijos = lista.slice(0, 400).map(item);
    if (lista.length > 400) hijos.push(el("p", { class: "ayuda", text: `Y ${lista.length - 400} más: escribí en el buscador para encontrarlos.` }));
  }
  cont.replaceChildren(...hijos);
  const activo = cont.querySelector(".comp-item.activo");
  if (activo && (activo.offsetTop < cont.scrollTop || activo.offsetTop > cont.scrollTop + cont.clientHeight - 40)) {
    cont.scrollTop = activo.offsetTop - 80;
  }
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
    caja.replaceChildren(...(sec === "clases" ? fichaClaseConSubclases(f, slug) : pintarFicha(f)), ...[botonesPropio(sec, slug)].filter(Boolean));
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


// ------------------------------------------------------------------ buscador general
// Busca en todas las secciones del compendio a la vez: #buscar/<texto>.

async function vistaBuscar(ruta) {
  if (!(await salirDelPersonaje())) return;
  const q = decodeURIComponent(ruta || "");
  if (!K.extra || K.edicion !== S.modos.edicion) {
    K.extra = await api("GET", "/v1/interfaz/compendio"); K.edicion = S.modos.edicion; K.filtros = {};
  }
  const vista = document.getElementById("vista");
  const campo = document.querySelector(".buscador-general input");
  // Mientras se escribe, el campo manda: no se pisa con la dirección (llega tarde).
  if (campo && campo.value !== q && document.activeElement !== campo) campo.value = q;
  const n = normal(q.trim());
  const grupos = n.length < 2 ? [] : Object.entries(SECCIONES).map(([sec, s]) => {
    const lista = s.lista().filter((o) => normal(o.nombre).includes(n))
      .sort((a, b) => normal(b.nombre).startsWith(n) - normal(a.nombre).startsWith(n) || a.nombre.localeCompare(b.nombre, "es"));
    return [sec, s, lista];
  }).filter(([, , l]) => l.length);
  const total = grupos.reduce((a, [, , l]) => a + l.length, 0);
  vista.replaceChildren(el("section", { class: "buscar" },
    el("h1", { text: q ? `Resultados para «${q}»` : "Buscar en todo" }),
    n.length < 2 ? el("p", { class: "ayuda", text: "Escribí al menos dos letras arriba, en «Buscar en todo»." })
      : el("p", { class: "ayuda", text: total ? `${total} resultado${total > 1 ? "s" : ""} con las reglas ${S.modos.edicion}.` : `No encontré nada con las reglas ${S.modos.edicion}.` }),
    ...grupos.map(([sec, s, lista]) => el("div", { class: "bloque" },
      el("h2", { text: `${s.titulo()} (${lista.length})` }),
      el("div", { class: "resultados-busqueda" }, lista.slice(0, 40).map((o) => el("a", { href: `#compendio/${sec}/${o.slug}` },
        o.nombre, o.detalle ? el("small", { text: ` · ${o.detalle}` }) : null))),
      lista.length > 40 ? el("p", { class: "ayuda", text: `Y ${lista.length - 40} más: afiná la búsqueda o mirá en ${s.titulo()}.` }) : null))));
}

// Ficha de clase con dos solapas: la clase y la lista de sus subclases.
function fichaClaseConSubclases(f, slug) {
  const clase = S.catalogo.clases.find((c) => c.slug === slug);
  const subs = clase ? clase.subclases.slice().sort((a, b) => normal(a.nombre).localeCompare(normal(b.nombre), "es")) : [];
  const cuerpo = el("div", {});
  const solapas = el("nav", { class: "pestanias-equipo" });
  const mostrar = (cual) => {
    solapas.querySelectorAll("button").forEach((b) => b.classList.toggle("activo", b.dataset.solapa === cual));
    cuerpo.replaceChildren(...(cual === "subclases"
      ? [el("p", { class: "ayuda", text: `Las subclases de ${f.nombre} con las reglas ${S.modos.edicion}. Tocá una para ver su ficha.` }),
        el("div", { class: "resultados-busqueda" }, subs.map((x) => el("a", { href: `#compendio/subclases/${x.slug}` },
          x.nombre, x.libro ? el("small", { text: ` · ${libroCorto(x.libro)}` }) : null)))]
      : pintarFicha(f).slice(1)));
  };
  solapas.append(
    el("button", { type: "button", "data-solapa": "rasgos", text: "La clase", onclick: () => mostrar("rasgos") }),
    el("button", { type: "button", "data-solapa": "subclases", text: `Subclases (${subs.length})`, onclick: () => mostrar("subclases") }));
  mostrar("rasgos");
  return [el("h3", { text: f.nombre }), solapas, cuerpo];
}
