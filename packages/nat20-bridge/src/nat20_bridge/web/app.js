"use strict";
// Interfaz de Nat20: página sin compilar que habla con el bridge local (/v1/...).
// Todo el cálculo lo hace el motor; acá solo se arma el personaje y se muestra.

const S = {
  modos: null,      // GET /v1/modos
  catalogo: null,   // GET /v1/interfaz/catalogo (de la edición en juego)
  pj: null,         // personaje abierto, como se guarda
  elecc: null,      // POST /v1/interfaz/elecciones
  hoja: null,       // POST /v1/interfaz/hoja
  tab: "construccion",
  timer: null,
  timerGuardar: null,
  pedido: 0,
};

const CARS = ["str", "dex", "con", "int", "wis", "cha"];
const CAR_ES = { str: "Fuerza", dex: "Destreza", con: "Constitución", int: "Inteligencia", wis: "Sabiduría", cha: "Carisma" };
const CAR_CORTA = { str: "FUE", dex: "DES", con: "CON", int: "INT", wis: "SAB", cha: "CAR" };
const MATRIZ = [15, 14, 13, 12, 10, 8];
const DANIO_ES = { acid: "ácido", bludgeoning: "contundente", cold: "frío", fire: "fuego", force: "fuerza",
  lightning: "relámpago", necrotic: "necrótico", piercing: "perforante", poison: "veneno", psychic: "psíquico",
  radiant: "radiante", slashing: "cortante", thunder: "trueno" };

// ------------------------------------------------------------------ utilidades

async function api(metodo, ruta, cuerpo) {
  const opts = { method: metodo, headers: {} };
  if (cuerpo !== undefined) {
    opts.headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(cuerpo);
  }
  const r = await fetch(ruta, opts);
  if (r.status === 204) return null;
  let datos = null;
  try { datos = await r.json(); } catch (e) { datos = null; }
  if (!r.ok) {
    const det = datos && datos.detail;
    const err = new Error(typeof det === "string" ? det : explicarRechazo(det, r.status));
    err.status = r.status;
    throw err;
  }
  return datos;
}

// Un pedido que el motor no pudo ni leer (falta un dato o tiene otro tipo):
// decir qué dato y qué le pasa, en vez de un «rechazó el pedido» sin causa.
const CAMPOS_ES = {
  species_slug: "la raza", classes: "la clase y el nivel", class_slug: "la clase", level: "el nivel",
  subclass_slug: "la subclase", extra_subclass_slugs: "las subclases de la multiclase", background_slug: "el trasfondo",
  ability_scores: "las características", str: "la Fuerza", dex: "la Destreza", con: "la Constitución",
  int: "la Inteligencia", wis: "la Sabiduría", cha: "el Carisma", equipment: "el equipo", attuned_items: "los objetos sintonizados",
  selected_choices: "las elecciones", hp_mode: "la forma de sacar los PG", hp_rolls: "las tiradas de PG",
  name: "el nombre", nombre: "el nombre", spells_known: "los conjuros", hp_current: "los PG actuales",
  hp_max: "los PG máximos puestos a mano", ac: "la CA puesta a mano", base_speed: "la velocidad puesta a mano",
  ajustes: "los valores puestos a mano", personajes: "el grupo", monstruos: "los enemigos", veces: "la cantidad de simulaciones",
  rondas: "las rondas", cantidad: "la cantidad", datos: "los datos del personaje", build: "la construcción del personaje",
};
function explicarRechazo(det, status) {
  if (!Array.isArray(det) || !det.length) {
    return status >= 500 ? "Nat20 tuvo un error interno al calcular. Probá de nuevo; si sigue, avisá qué estabas haciendo."
      : `El motor rechazó el pedido (código ${status}).`;
  }
  const partes = det.slice(0, 3).map((x) => {
    const loc = (x.loc || []).filter((k) => k !== "body" && typeof k === "string");
    const campo = CAMPOS_ES[loc[loc.length - 1]] || CAMPOS_ES[loc[0]] || loc.join(".") || "un dato";
    const ctx = x.ctx || {};
    const t = x.type || "";
    let que = "no tiene un valor válido";
    if (t === "missing" || ((t === "string_type" || t === "dict_type") && x.input == null)) que = "falta elegirlo";
    else if (t.startsWith("int_") || t === "int_type") que = "tiene que ser un número entero";
    else if (t === "greater_than_equal" || t === "greater_than") que = `es demasiado bajo (mínimo ${ctx.ge ?? ctx.gt})`;
    else if (t === "less_than_equal" || t === "less_than") que = `es demasiado alto (máximo ${ctx.le ?? ctx.lt})`;
    else if (t === "too_long") que = `tiene demasiados (máximo ${ctx.max_length})`;
    else if (t === "too_short") que = `faltan (mínimo ${ctx.min_length})`;
    else if (t === "literal_error" || t === "enum") que = "no es una de las opciones";
    else if (t.endsWith("_type")) que = "tiene un dato de otro tipo";
    return `${campo.charAt(0).toUpperCase()}${campo.slice(1)}: ${que}`;
  });
  return partes.join(". ") + ".";
}

function el(tag, attrs, ...hijos) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") n.className = v;
    else if (k === "text") n.textContent = v;
    else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
    else if (k === "value") n.value = v;
    else n.setAttribute(k, v === true ? "" : v);
  }
  for (const h of hijos.flat()) {
    if (h === null || h === undefined || h === false) continue;
    n.append(h instanceof Node ? h : document.createTextNode(String(h)));
  }
  return n;
}

// Primero lo que empieza con lo buscado, después lo que lo contiene.
// Sin tildes ni mayúsculas, para que "campeon" encuentre "Campeón".
function normal(t) { return t.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, ""); }

function filtrarYOrdenar(lista, q, extra, tope) {
  q = normal(q || "");
  const ok = extra || (() => true);
  const out = lista.filter((o) => ok(o) && (!q || normal(o.nombre).includes(q) || o.slug.includes(q.replace(/ /g, "-"))));
  if (q) out.sort((a, b) => (normal(b.nombre).startsWith(q) - normal(a.nombre).startsWith(q)));
  return out.slice(0, tope || 80);
}

function signo(n) { return n >= 0 ? `+${n}` : `${n}`; }
function mod(v) { return Math.floor((v - 10) / 2); }

function aviso(texto) {
  const a = document.getElementById("aviso");
  a.textContent = texto;
  a.hidden = false;
  clearTimeout(aviso._t);
  aviso._t = setTimeout(() => { a.hidden = true; }, 3500);
}

function opcionesSelect(lista, actual, vacio) {
  const opts = [];
  if (vacio !== undefined) opts.push(el("option", { value: "", text: vacio }));
  let esta = false;
  for (const o of lista) {
    if (o.slug === actual) esta = true;
    opts.push(el("option", { value: o.slug, text: o.nombre, selected: o.slug === actual }));
  }
  if (actual && !esta) opts.unshift(el("option", { value: actual, text: `${actual} (no existe en estas reglas)`, selected: true }));
  return opts;
}

function nombreDe(lista, slug) {
  const x = (lista || []).find((o) => o.slug === slug);
  return x ? x.nombre : slug;
}

function traducirError(msg) {
  // Los mensajes del motor están en inglés; los más comunes, en castellano.
  const reglas = [
    [/needs (\w+) level (\d+); the build has (\d+)/, (m) => `La subclase necesita nivel ${m[2]} de clase (tiene ${m[3]}).`],
    [/two suits of armor|more than one suit of armor|armor.*at most one/i, () => "Solo se puede llevar puesta una armadura."],
    [/Shield/i, () => null],
    [/Expertise in (\w+) needs proficiency/, (m) => `Para tener pericia en una habilidad primero hay que ser competente en ella (${m[1]}).`],
    [/repeats skill picks/, () => "Elegiste la misma habilidad dos veces."],
    [/would raise (\w+) to (\d+); these increases stop at (\d+)/, (m) => `Una mejora llevaría ${({ strength: "Fuerza", dexterity: "Destreza", constitution: "Constitución", intelligence: "Inteligencia", wisdom: "Sabiduría", charisma: "Carisma" })[m[1]] || m[1]} a ${m[2]}, y no puede pasar de ${m[3]}. Elegí otra característica.`],
    [/feat '([\w-]+)' is not repeatable/, (m) => `La dote «${nombreDe(S.catalogo.dotes, m[1])}» está elegida dos veces (puede venir del trasfondo o de la raza).`],
    [/repeats Magic Initiate spells/, () => "Un conjuro está elegido en dos «Iniciado en la magia»: cada conjuro va una sola vez."],
    [/repeats Magic Initiate spell lists/, () => "Dos «Iniciado en la magia» usan la misma lista de conjuros: cada uno tiene que ser de una lista distinta."],
    [/attune/i, () => "Hay un problema de sintonía: como mucho 3 objetos, y solo los que la piden."],
  ];
  for (const [re, f] of reglas) {
    const m = msg.match(re);
    if (m) { const t = f(m); if (t) return t; }
  }
  return msg;
}

// ------------------------------------------------------------------ arranque y navegación

async function cargarModos() {
  S.modos = await api("GET", "/v1/modos");
  pintarReglas();
}

async function cargarCatalogo() {
  S.catalogo = await api("GET", "/v1/interfaz/catalogo");
  // Las fichas guardadas del creador pueden haber cambiado (contenido propio, reglas).
  if (typeof C !== "undefined" && C.fichas) C.fichas.clear();
}

function pintarReglas() {
  document.querySelectorAll("[data-edicion]").forEach((b) => {
    b.classList.toggle("activo", S.modos && b.dataset.edicion === S.modos.edicion);
  });
  // Algunos nombres cambian en 2024 (Razas → Especies).
  document.querySelectorAll("[data-alt]").forEach((a) => {
    a.dataset.orig = a.dataset.orig || a.textContent;
    a.textContent = S.modos && S.modos.edicion === "2024" ? a.dataset.alt : a.dataset.orig;
  });
}

async function cambiarEdicion(ed, silencioso) {
  if (S.modos && S.modos.edicion === ed) return;
  try {
    S.modos = await api("PUT", "/v1/modos", { edicion: ed });
  } catch (e) {
    aviso(e.message || "No pude cambiar las reglas.");  // p. ej. hay una partida online abierta
    pintarReglas();
    throw e;
  }
  pintarReglas();
  await cargarCatalogo();
  if (!silencioso) aviso(`Ahora se juega con las reglas ${ed}.`);
}

async function navegar() {
  const h = location.hash || "#inicio";
  document.title = "Nat20";
  S.nav = (S.nav || 0) + 1;  // cada pantalla nueva invalida lo que la anterior tenía en curso
  clearTimeout(S.timer);
  S.pedido = (S.pedido || 0) + 1;  // lo que quedó calculando de la pantalla anterior ya no pinta
  document.querySelectorAll("[data-nav]").forEach((a) => a.classList.toggle("activo", h.split("/")[0] === `#${a.dataset.nav}`));
  const consulta = h.startsWith("#compendio/") ? h.split("/")[1] : "";
  document.querySelectorAll("[data-consulta]").forEach((a) => a.classList.toggle("activo", a.dataset.consulta === consulta));
  if (h.startsWith("#pj/")) return abrirPersonaje(h.slice(4));
  if (h.startsWith("#crear/")) return abrirPersonaje(h.slice(7), "crear");
  if (h.startsWith("#subir/")) return abrirPersonaje(h.slice(7), "subir");
  if (h === "#nuevo") return nuevoPersonaje();
  if (h === "#lab") return vistaLaboratorio();
  if (h === "#compendio" || h.startsWith("#compendio/")) return vistaCompendio(h.slice(11));
  if (h === "#propio" || h.startsWith("#propio/")) return vistaPropio(h.slice(8));
  if (h.startsWith("#imprimir/")) return vistaImprimir(h.slice(10));
  if (h === "#buscar" || h.startsWith("#buscar/")) return vistaBuscar(h.slice(8));
  if (h === "#ayuda" || h.startsWith("#ayuda/")) return vistaAyuda(h.slice(7));
  return vistaInicio();
}

async function iniciar() {
  const buscador = document.querySelector(".buscador-general");
  if (buscador) {
    const campo = buscador.querySelector("input");
    let espera = null;
    const ir = () => { const q = campo.value.trim(); location.hash = q ? `#buscar/${encodeURIComponent(q)}` : "#buscar"; };
    buscador.addEventListener("submit", (e) => { e.preventDefault(); clearTimeout(espera); ir(); });
    campo.addEventListener("input", () => { clearTimeout(espera); espera = setTimeout(ir, 300); });
  }
  const dados = document.querySelector(".boton-dados");
  if (dados) dados.addEventListener("click", () => abrirDados());
  document.querySelectorAll("[data-edicion]").forEach((b) => {
    b.addEventListener("click", async () => {
      if (S.pj && document.querySelector("#vista .hoja")) {
        // En la hoja o el creador: lo que no existe en las otras reglas se ajusta.
        try { await cambiarReglasCreador(b.dataset.edicion); } catch { return; }
        return;
      }
      try { await cambiarEdicion(b.dataset.edicion); } catch { return; }
      if (S.pj) {
        S.pj.edicion = S.modos.edicion;
        pintarHoja();
        recalcular();
      } else {
        navegar();
      }
    });
  });
  try {
    await cargarModos();
    await cargarCatalogo();
  } catch (e) {
    document.getElementById("vista").textContent = "No pude hablar con el motor de Nat20. Cerrá esta pestaña y abrí Nat20 de nuevo desde el ícono.";
    return;
  }
  // Recién con el catálogo cargado se puede navegar: antes, un cambio de
  // dirección encontraba S.catalogo vacío.
  window.addEventListener("hashchange", navegar);
  navegar();
}

// ------------------------------------------------------------------ inicio

async function vistaInicio() {
  if (!(await salirDelPersonaje())) return;
  S.pj = null;
  const vista = document.getElementById("vista");
  vista.replaceChildren(document.getElementById("tpl-inicio").content.cloneNode(true));
  const lista = vista.querySelector(".lista-personajes");
  const { personajes } = await api("GET", "/v1/personajes");
  if (!personajes.length) {
    lista.append(el("p", { class: "vacio", text: "Todavía no hay personajes. Tocá «Nuevo personaje» para armar el primero." }));
    return;
  }
  for (const p of personajes) {
    lista.append(el("article", { class: "tarjeta" },
      el("div", { class: "tarjeta-cabeza" }, retratoChico(p.retrato, p.nombre), el("h3", { text: p.nombre })),
      el("p", { text: p.resumen || "Sin terminar" }),
      el("p", {}, el("span", { class: "etiqueta", text: `Reglas ${p.edicion || "?"}` })),
      el("div", { class: "acciones" },
        el("a", { class: "boton chico", href: `#pj/${p.id}`, text: "Abrir" }),
        el("button", {
          class: "boton chico peligro", type: "button", text: "Borrar",
          onclick: async () => {
            if (!confirm(`¿Borrar a ${p.nombre}? No se puede deshacer.`)) return;
            await api("DELETE", `/v1/personajes/${p.id}`);
            vistaInicio();
          },
        }),
      ),
    ));
  }
}

function personajeVacio() {
  const c = S.catalogo;
  const especie = (c.especies.find((e) => e.slug === "human") || c.especies[0] || {}).slug;
  const clase = (c.clases.find((e) => e.slug === "fighter") || c.clases[0] || {}).slug;
  return {
    nombre: "Nuevo personaje",
    edicion: S.modos.edicion,
    resumen: "",
    datos: {
      build: {
        species_slug: especie,
        classes: { [clase]: 1 },
        subclass_slug: null,
        extra_subclass_slugs: [],
        background_slug: null,
        ability_scores: { str: 15, dex: 14, con: 13, int: 12, wis: 10, cha: 8 },
        equipment: [],
        attuned_items: [],
      },
      elecciones: {},
      mejoras: {},
      puntos_raza: {},
      puntos_trasfondo: {},
      conjuros: [],
      conjuros_clase: {},
      iniciados: {},
      hp_current: null,
      hp_tiradas: {},
      ajustes: {},
      notas: "",
    },
  };
}

async function nuevoPersonaje() {
  const nav = S.nav;
  const vacio = personajeVacio();
  vacio.datos.sin_tocar = true;  // si sale sin cambiar nada, se borra (ver salirDelPersonaje)
  const p = await api("POST", "/v1/personajes", vacio);
  if (nav === S.nav) location.replace(`#crear/${p.id}`);
}

// ------------------------------------------------------------------ hoja

async function abrirPersonaje(id, creador) {
  if (!(await salirDelPersonaje())) return;
  // Una subida de nivel que quedó a medias (se fue a otra pantalla) no sigue.
  if (typeof C !== "undefined" && creador !== "subir") C.subida = null;
  const nav = S.nav;
  let p;
  try {
    p = await api("GET", `/v1/personajes/${id}`);
  } catch (e) {
    if (nav !== S.nav) return;
    aviso("No encontré ese personaje.");
    location.replace("#inicio");
    return;
  }
  if (nav !== S.nav) return;
  const base = personajeVacio().datos;
  p.datos = Object.assign(base, p.datos || {});
  p.datos.build = Object.assign(base.build, p.datos.build || {});
  if (p.edicion && p.edicion !== S.modos.edicion) {
    await cambiarEdicion(p.edicion, true);
    if (nav !== S.nav) return;
    aviso(`Cambié las reglas a ${p.edicion}, que son las de este personaje.`);
  }
  p.edicion = S.modos.edicion;
  S.pj = p;
  S.elecc = null;
  S.hoja = null;
  const vista = document.getElementById("vista");
  vista.replaceChildren(document.getElementById("tpl-hoja").content.cloneNode(true));
  vista.querySelector(".hoja-cabecera").prepend(cajaRetrato());
  const nombre = vista.querySelector(".nombre-pj");
  nombre.value = p.nombre;
  nombre.addEventListener("input", () => { S.pj.nombre = nombre.value || "Sin nombre"; programarGuardar(); });
  vista.querySelectorAll("[data-tab]").forEach((b) => b.addEventListener("click", () => mostrarTab(b.dataset.tab)));
  mostrarTab(creador ? "construccion" : S.tab);
  pintarHoja();
  if (creador) iniciarCreador(creador);
  else vista.querySelector(".hoja-cabecera").append(botonSubirNivel(),
    el("a", { class: "boton chico sec boton-imprimir", href: `#imprimir/${p.id}`, text: "Imprimir / PDF" }));
  await recalcular(true);
  if (creador && nav === S.nav) irAPaso(C.paso);
}

// ---- imagen del personaje

function retratoChico(src, nombre) {
  return src ? el("img", { class: "retrato chico", src, alt: "" })
    : el("span", { class: "retrato chico vacio", "aria-hidden": "true", text: (nombre || "?").trim().charAt(0).toUpperCase() });
}

// La imagen se achica en el navegador (cuadrada, 320 px) antes de guardarla.
function achicarImagen(archivo, lado = 320) {
  return new Promise((ok, mal) => {
    const lector = new FileReader();
    lector.onerror = () => mal(new Error("no se pudo leer"));
    lector.onload = () => {
      const img = new Image();
      img.onerror = () => mal(new Error("no es una imagen"));
      img.onload = () => {
        const corte = Math.min(img.width, img.height);
        const lienzo = document.createElement("canvas");
        lienzo.width = lienzo.height = lado;
        const ctx = lienzo.getContext("2d");
        ctx.fillStyle = "#fffdf8";
        ctx.fillRect(0, 0, lado, lado);
        ctx.drawImage(img, (img.width - corte) / 2, (img.height - corte) / 2, corte, corte, 0, 0, lado, lado);
        ok(lienzo.toDataURL("image/jpeg", 0.85));
      };
      img.src = lector.result;
    };
    lector.readAsDataURL(archivo);
  });
}

function cajaRetrato() {
  const caja = el("div", { class: "caja-retrato" });
  const elegir = el("input", { type: "file", accept: "image/png,image/jpeg,image/webp,image/gif", hidden: true,
    onchange: async (e) => {
      const f = e.target.files && e.target.files[0];
      e.target.value = "";
      if (!f) return;
      try { S.pj.retrato = await achicarImagen(f); } catch { aviso("No pude abrir esa imagen. Probá con un JPG o PNG."); return; }
      pintar(); programarGuardar();
    } });
  const pintar = () => {
    const p = S.pj;
    caja.replaceChildren(
      el("button", { type: "button", class: "retrato-boton", title: p.retrato ? "Cambiar la imagen" : "Subir una imagen del personaje",
        "aria-label": p.retrato ? "Cambiar la imagen del personaje" : "Subir una imagen del personaje", onclick: () => elegir.click() },
        p.retrato ? el("img", { class: "retrato", src: p.retrato, alt: "" }) : el("span", { class: "retrato vacio", text: "+ Imagen" })),
      p.retrato ? el("button", { type: "button", class: "enlace-chico", text: "Quitar",
        onclick: () => { p.retrato = null; pintar(); programarGuardar(); } }) : "",
      elegir);
  };
  pintar();
  return caja;
}

function mostrarTab(tab) {
  S.tab = tab;
  document.querySelectorAll("[data-tab]").forEach((b) => b.classList.toggle("activo", b.dataset.tab === tab));
  document.querySelectorAll("[data-panel]").forEach((p) => { p.hidden = p.dataset.panel !== tab; });
}

function panel(nombre) { return document.querySelector(`[data-panel="${nombre}"]`); }

function pintarHoja() {
  if (!S.pj || !document.querySelector("#vista .hoja")) return;
  pintarConstruccion();
  pintarEquipo();
  pintarConjuros();
  pintarNotas();
  pintarCalculado();
}

function cambio(inmediato) {
  if (!S.pj) return;
  clearTimeout(S.timer);
  S.timer = setTimeout(() => recalcular(), inmediato ? 0 : 350);
}

// ---- lo que se manda al motor

function largoCar(c) { return c; } // el motor acepta FUE/DES… como str/dex en inglés corto

function tokens() {
  const d = S.pj.datos;
  const t = [];
  if (!S.elecc) return (d._tokens || []).slice();
  for (const e of S.elecc.elecciones) {
    if (e.motor === false) continue; // idiomas y herramientas: solo para la hoja
    const validos = new Set(e.opciones.map((o) => o.valor));
    const vals = (d.elecciones[e.id] || []).filter((v) => validos.has(v)).slice(0, e.cantidad);
    for (const v of vals) if (!t.includes(v)) t.push(v);
  }
  for (const ini of S.elecc.iniciados || []) {
    const tok = tokenIniciado(ini);
    if (tok) t.push(tok);
  }
  for (const m of S.elecc.mejoras) {
    const x = d.mejoras[m.id];
    if (!x) continue;
    if (x.modo === "dote" && x.dote) t.push(`feat:${m.clase}:${m.nivel}:${x.dote}`);
    else if (x.modo === "+2" && x.a) t.push(`asi:${m.clase}:${m.nivel}:${largoCar(x.a)}+2`);
    else if (x.modo === "+1" && x.a && x.b && x.a !== x.b) t.push(`asi:${m.clase}:${m.nivel}:${x.a}+1,${x.b}+1`);
  }
  // Los puntos a repartir se mandan recién cuando están todos puestos: a
  // medio repartir el motor los rechaza, y la pantalla ya muestra cuántos faltan.
  const suma = (o) => Object.values(o || {}).reduce((x, v) => x + (v > 0 ? v : 0), 0);
  if (S.elecc.puntos_raza) {
    const pts = Object.entries(d.puntos_raza || {}).filter(([, v]) => v > 0);
    if (pts.length && suma(d.puntos_raza) === S.elecc.puntos_raza.puntos) t.push("species:" + pts.map(([k, v]) => `${k}+${v}`).join(","));
  }
  if (S.elecc.trasfondo) {
    const pts = Object.entries(d.puntos_trasfondo || {}).filter(([, v]) => v > 0);
    if (pts.length && suma(d.puntos_trasfondo) === S.elecc.trasfondo.puntos) t.push("background:" + pts.map(([k, v]) => `${k}+${v}`).join(","));
  }
  d._tokens = t;
  return t;
}

// Iniciado en la magia: el token completo solo cuando están las cuatro elecciones.
function tokenIniciado(ini) {
  const x = (S.pj.datos.iniciados || {})[ini.id];
  if (!x || !x.lista) return null;
  const L = ini.listas.find((l) => l.clase === x.lista);
  if (!L) return null;
  const car = L.caracteristica || x.car;
  const trucos = (x.trucos || []).filter((s) => L.trucos.some((o) => o.slug === s));
  if (!car || trucos.length !== 2 || trucos[0] === trucos[1] || !L.nivel1.some((o) => o.slug === x.conjuro)) return null;
  if (ini.tipo === "strixhaven") return `strixhaven-initiate:${ini.college}:${car}:${trucos.join(",")}:${x.conjuro}`;
  return `magic-initiate:${L.clase}:${car}:${trucos.join(",")}:${x.conjuro}`;
}

function pintarIniciado(ini, k) {
  const d = S.pj.datos;
  d.iniciados = d.iniciados || {};
  const x = d.iniciados[ini.id] || (d.iniciados[ini.id] = { lista: "", car: "", trucos: [], conjuro: "" });
  // Lista fija (trasfondo 2024) o que dejó de valer: se corrige sola.
  const unica = ini.listas.length === 1 ? ini.listas[0].clase : "";
  if ((unica && x.lista !== unica) || (x.lista && !ini.listas.some((l) => l.clase === x.lista))) {
    x.lista = unica; x.trucos = []; x.conjuro = "";
  }
  // Cada Iniciado en la magia usa una lista distinta.
  const ajenos = Object.entries(d.iniciados).filter(([id]) => id !== ini.id && (S.elecc.iniciados || []).some((i) => i.id === id)).map(([, o]) => o);
  const otras = new Set(ajenos.map((o) => o.lista).filter(Boolean));
  // Y ningún conjuro se repite entre ellos.
  const usados = new Set(ajenos.flatMap((o) => [...(o.trucos || []), o.conjuro]).filter(Boolean));
  const L = ini.listas.find((l) => l.clase === x.lista);
  const sel = (valor, opciones, vacio, alCambiar, deshab) => el("select", { onchange: (e) => { alCambiar(e.target.value); pintarElecciones(); cambio(true); } },
    el("option", { value: "", text: vacio }),
    opciones.map((o) => el("option", { value: o.slug, text: o.nombre, selected: valor === o.slug, disabled: deshab ? deshab(o.slug) : false })));
  const fila = el("div", { class: "mejora" },
    sel(x.lista, ini.listas.map((l) => ({ slug: l.clase, nombre: `Lista de ${l.nombre.toLowerCase()}` })), "— elegí la lista —",
      (v) => { x.lista = v; x.trucos = []; x.conjuro = ""; }, (c) => otras.has(c) && c !== x.lista));
  if (L) {
    if (!L.caracteristica) {
      fila.append(sel(x.car, [{ slug: "int", nombre: "Inteligencia" }, { slug: "wis", nombre: "Sabiduría" }, { slug: "cha", nombre: "Carisma" }],
        "— característica —", (v) => { x.car = v; }));
    }
    for (let i = 0; i < 2; i++) {
      fila.append(sel(x.trucos[i] || "", L.trucos, `— truco ${i + 1} —`, (v) => { x.trucos[i] = v; },
        (s) => x.trucos[1 - i] === s || (usados.has(s) && x.trucos[i] !== s)));
    }
    fila.append(sel(x.conjuro, L.nivel1, "— conjuro de nivel 1 —", (v) => { x.conjuro = v; },
      (s) => usados.has(s) && x.conjuro !== s));
  }
  const listo = !!tokenIniciado(ini);
  return el("div", { class: "eleccion" },
    el("h3", {}, ini.tipo === "strixhaven" ? `${ini.titulo}: característica, dos trucos y un conjuro de nivel 1`
      : `Iniciado en la magia${k ? ` (${k + 1})` : ""}${ini.origen === "trasfondo" ? " (del trasfondo)" : ""}: lista, dos trucos y un conjuro de nivel 1`, cuenta(listo ? 1 : 0, 1)),
    L && L.caracteristica ? el("p", { class: "ayuda", text: `Lanza con ${CAR_ES[L.caracteristica]}.` }) : null,
    fila);
}

function buildParaMotor() {
  const b = S.pj.datos.build;
  // Lo que se manda va siempre con el tipo que el motor espera: un dato
  // viejo o vacío (un número a medio escribir) no tiene que trabar la hoja.
  const entero = (v, def, min, max) => { const n = Math.round(Number(v)); return Number.isFinite(n) && v !== "" && v !== null ? Math.max(min, Math.min(max, n)) : def; };
  const textos = (l) => (Array.isArray(l) ? l : []).filter((x) => typeof x === "string" && x);
  b.equipment = textos(b.equipment);
  const clases = Object.fromEntries(Object.entries(b.classes || {}).filter(([k]) => k).map(([k, n]) => [k, entero(n, 1, 1, 20)]));
  const out = {
    species_slug: b.species_slug || "",
    classes: clases,
    background_slug: b.background_slug || null,
    ability_scores: Object.fromEntries(CARS.map((c) => [c, entero((b.ability_scores || {})[c], 10, 1, 30)])),
    equipment: b.equipment,
    attuned_items: textos(b.attuned_items).filter((s) => b.equipment.includes(s)),
    selected_choices: tokens(),
  };
  // Cada subclase solo cuenta desde su nivel; multiclase: una por clase.
  const subs = subclasesValidas();
  out.subclass_slug = subs[0] || null;
  out.extra_subclass_slugs = subs.slice(1);
  const tiradas = tiradasParaMotor();
  if (tiradas) { out.hp_mode = "rolled"; out.hp_rolls = tiradas; }
  return out;
}

// Puntos de golpe tirados al subir de nivel. El motor pide una tirada por
// cada nivel después del primero (de cada clase); los niveles sin tirada
// guardada usan el promedio fijo (mitad del dado + 1).
function tiradasParaMotor() {
  const d = S.pj.datos;
  const t = d.hp_tiradas || {};
  if (!Object.values(t).some((v) => v && v.length)) return null;
  const out = {};
  Object.entries(d.build.classes).forEach(([slug, nivel], i) => {
    const info = S.catalogo.clases.find((x) => x.slug === slug);
    const dado = info ? parseInt(info.dado_golpe.slice(1), 10) : 8;
    const hacen = i === 0 ? nivel - 1 : nivel;
    const propias = (t[slug] || []).slice(0, hacen).map((v) => Math.max(1, Math.min(dado, v | 0)));
    while (propias.length < hacen) propias.push(dado / 2 + 1);
    out[slug] = propias;
  });
  return out;
}

// Subclases: ``subclass_slug`` guarda la de la primera clase que tenga una y
// ``extra_subclass_slugs`` las de las demás (multiclase: una por clase).
function claseDeSubclase(sub) {
  const c = S.catalogo.clases.find((x) => x.subclases.some((s) => s.slug === sub));
  return c ? c.slug : null;
}

function mapaSubclases(b) {
  const m = {};
  for (const s of [b.subclass_slug, ...(b.extra_subclass_slugs || [])]) {
    if (!s) continue;
    const clase = claseDeSubclase(s);
    if (clase && clase in b.classes && !(clase in m)) m[clase] = s;
  }
  return m;
}

function subclaseDe(b, clase) {
  return mapaSubclases(b)[clase] || null;
}

function ponerSubclase(b, clase, sub) {
  const m = mapaSubclases(b);
  if (sub) m[clase] = sub; else delete m[clase];
  const orden = Object.keys(b.classes).filter((x) => m[x]).map((x) => m[x]);
  b.subclass_slug = orden[0] || null;
  b.extra_subclass_slugs = orden.slice(1);
}

function subclasesValidas() {
  const b = S.pj.datos.build;
  const m = mapaSubclases(b);
  return Object.entries(b.classes).filter(([slug, nivel]) => {
    const info = S.catalogo.clases.find((x) => x.slug === slug);
    return m[slug] && info && nivel >= (info.nivel_subclase || 1);
  }).map(([slug]) => m[slug]);
}

const RANGOS_AJUSTE = { hp_max: [1, 9999], ac: [1, 40], base_speed: [0, 500] };
function ajustesParaMotor() {
  const a = S.pj.datos.ajustes || {};
  const out = {};
  // Enteros dentro de lo que el motor acepta; un valor imposible se ignora
  // (y se avisa en la hoja) en vez de trabar todas las cuentas.
  S.ajusteMalo = [];
  for (const [k, [min, max]] of Object.entries(RANGOS_AJUSTE)) {
    if (a[k] === undefined || a[k] === null || a[k] === "") continue;
    const n = Math.round(Number(a[k]));
    if (Number.isFinite(n) && n >= min && n <= max) out[k] = n; else S.ajusteMalo.push(`${CAMPOS_ES[k]} (${a[k]}; va de ${min} a ${max})`);
  }
  if (a.nota) out.nota = a.nota;
  return Object.keys(out).length ? out : null;
}

async function recalcular(primera) {
  if (!S.pj) return;
  const n = ++S.pedido;
  const d = S.pj.datos;
  try {
    S.elecc = await api("POST", "/v1/interfaz/elecciones", buildParaMotor());
  } catch (e) {
    S.elecc = null;
  }
  if (n !== S.pedido || !S.pj) return;
  pintarElecciones();
  const errorBox = document.querySelector(".error-motor");
  try {
    S.hoja = await api("POST", "/v1/interfaz/hoja", {
      name: S.pj.nombre || "Sin nombre",
      build: buildParaMotor(),
      spells_known: (d.conjuros || []).filter((x) => typeof x === "string"),
      // el motor lo limita al máximo (ver pintarCalculado)
      hp_current: Number.isFinite(d.hp_current) ? Math.max(0, Math.round(d.hp_current)) : null,
      ajustes: ajustesParaMotor(),
    });
    if (n !== S.pedido || !S.pj || !errorBox) return;
    errorBox.hidden = !(S.ajusteMalo || []).length;
    if (!errorBox.hidden) errorBox.textContent = `En «Ajustes a mano (modo edición)», más abajo, no se ${S.ajusteMalo.length > 1 ? "usan" : "usa"} ${S.ajusteMalo.join(" ni ")}: el valor no es válido. Corregilo o dejá el casillero vacío para que lo calcule el motor.`;
  } catch (e) {
    if (n !== S.pedido || !S.pj || !errorBox) return;
    errorBox.hidden = false;
    errorBox.textContent = "El motor no acepta esto todavía: " + traducirError(e.message);
  }
  pintarCalculado();
  if (typeof refrescarCreador === "function") refrescarCreador();
  if (!primera) programarGuardar();
}

// ---- guardar

// Compra por puntos (PHB): de 8 a 15, 27 puntos; 14 cuesta 7 y 15 cuesta 9.
const COSTO_PUNTOS = { 8: 0, 9: 1, 10: 2, 11: 3, 12: 4, 13: 5, 14: 7, 15: 9 };
function compraPorPuntos(valores) {
  const fuera = CARS.filter((c) => !(valores[c] in COSTO_PUNTOS));
  const usados = CARS.reduce((a, c) => a + (COSTO_PUNTOS[valores[c]] ?? 0), 0);
  let texto = `Compra por puntos: ${usados} de 27`;
  if (usados > 27) texto += ` (te pasaste por ${usados - 27})`;
  else if (usados < 27) texto += ` (te quedan ${27 - usados})`;
  else if (!fuera.length) texto += " ✓";
  if (fuera.length) {
    texto += `. Sin contar ${fuera.map((c) => `${CAR_ES[c]} ${valores[c]}`).join(", ")}: con puntos se compra de 8 a 15, antes de los bonos.`;
  }
  return el("p", { class: `ayuda${usados > 27 || fuera.length ? " alerta" : ""}`, "data-k": "compra", text: texto });
}
function costoTexto(v) {
  return v in COSTO_PUNTOS ? `Cuesta ${COSTO_PUNTOS[v]}` : "Fuera de 8 a 15";
}

function resumen() {
  const b = S.pj.datos.build;
  const c = S.catalogo;
  const subs = mapaSubclases(b);
  const clases = Object.entries(b.classes).map(([s, n]) => {
    const sub = subs[s] ? (c.clases.find((x) => x.slug === s)?.subclases || []).find((x) => x.slug === subs[s]) : null;
    return `${nombreDe(c.clases, s)} ${n}${sub ? ` (${sub.nombre})` : ""}`;
  }).join(" / ");
  return `${nombreDe(c.especies, b.species_slug)} · ${clases}`;
}

function programarGuardar() {
  // Durante una subida de nivel no se guarda nada hasta terminarla: así,
  // cancelar, recargar o salir deja el personaje como estaba.
  if (subiendoNivel()) {
    const est = document.querySelector(".estado-guardado");
    if (est) est.textContent = "Se guarda al terminar la subida";
    return;
  }
  if (S.pj) delete S.pj.datos.sin_tocar;
  const est = document.querySelector(".estado-guardado");
  if (est) est.textContent = "Guardando…";
  clearTimeout(S.timerGuardar);
  S.timerGuardar = setTimeout(guardarAhora, 700);
}

function subiendoNivel() {
  return typeof C !== "undefined" && C.modo === "subir" && C.subida && !C.subida.terminada && !!S.pj;
}

// Guarda lo pendiente. Los guardados van en fila (uno espera al anterior) y
// la promesa termina cuando el servidor ya tiene la última versión, así quien
// lee después (Inicio, la hoja) no ve datos viejos. Con forzar, guarda
// aunque no haya cambios programados.
function guardarAhora(forzar) {
  if ((!S.timerGuardar && !forzar) || !S.pj) return S.enCurso || Promise.resolve();
  clearTimeout(S.timerGuardar);
  S.timerGuardar = null;
  const p = S.pj;
  delete p.datos.sin_tocar;
  p.resumen = resumen();
  const cuerpo = JSON.stringify({ nombre: p.nombre, edicion: p.edicion, resumen: p.resumen, datos: p.datos, retrato: p.retrato || null });
  const previo = S.enCurso || Promise.resolve();
  const este = previo.then(async () => {
    const est = () => (S.pj === p ? document.querySelector(".estado-guardado") : null);
    try {
      await api("PUT", `/v1/personajes/${p.id}`, JSON.parse(cuerpo));
      if (est()) est().textContent = "✓ Guardado";
    } catch (e) {
      // Se reintenta solo; mientras tanto, se avisa arriba.
      if (est()) est().textContent = "No se pudo guardar: reintentando…";
      aviso("No pude guardar el personaje. Lo vuelvo a intentar en unos segundos.");
      if (S.pj === p && !S.timerGuardar) S.timerGuardar = setTimeout(guardarAhora, 4000);
    }
  });
  S.enCurso = este;
  este.finally(() => { if (S.enCurso === este) S.enCurso = null; });
  return este;
}

// Antes de cambiar de pantalla: espera el guardado. Devuelve false si
// mientras tanto ya se fue a otra pantalla.
async function salirDelPersonaje() {
  const n = S.nav;
  const pj = S.pj;
  const destino = location.hash;
  // Salir de una subida de nivel: si ya llegó a «Listo», se guarda; si no, se avisa que no quedó.
  if (subiendoNivel() && !destino.startsWith(`#subir/${pj.id}`)) {
    const pasos = typeof pasosSubir === "function" ? pasosSubir() : [];
    if (pasos.length && C.paso === pasos.length - 1) {
      C.subida.terminada = true;
      await guardarAhora(true);
      aviso(`Subida de nivel guardada: ${pj.nombre}.`);
    } else {
      aviso("La subida de nivel quedó sin terminar, así que no se guardó.");
    }
  }
  // Un personaje nuevo que no se tocó no queda guardado vacío.
  if (pj && pj.datos.sin_tocar && !S.timerGuardar && !destino.endsWith(`/${pj.id}`)) {
    try { await api("DELETE", `/v1/personajes/${pj.id}`); } catch { /* ya no estaba */ }
    S.pj = null;
  }
  await guardarAhora();
  return n === S.nav;
}
window.addEventListener("beforeunload", (e) => {
  guardarAhora();
  if (S.enCurso) { e.preventDefault(); e.returnValue = ""; }  // todavía guardando
});

// ------------------------------------------------------------------ pestaña Construcción

function pintarConstruccion() {
  if (!S.pj) return;  // se está yendo a otra pantalla
  const p = panel("construccion");
  const d = S.pj.datos;
  const b = d.build;
  const c = S.catalogo;

  const especie = el("select", { onchange: (e) => { b.species_slug = e.target.value; d.puntos_raza = {}; cambio(true); } },
    opcionesSelect(c.especies, b.species_slug, "— elegí —"));
  const trasfondo = el("select", { onchange: (e) => { b.background_slug = e.target.value || null; d.puntos_trasfondo = {}; cambio(true); } },
    opcionesSelect(c.trasfondos, b.background_slug, "— sin trasfondo —"));

  const filasClase = el("div", {});
  const pintarClases = () => {
    filasClase.replaceChildren();
    const entradas = Object.entries(b.classes);
    entradas.forEach(([slug, nivel], i) => {
      const sel = el("select", {
        onchange: (e) => {
          const nuevo = {};
          for (const [s, n] of Object.entries(b.classes)) nuevo[s === slug ? e.target.value : s] = n;
          b.classes = nuevo;
          pintarClases(); cambio(true);
        },
      }, opcionesSelect(c.clases.filter((x) => x.slug === slug || !(x.slug in b.classes)), slug));
      const niv = el("input", {
        type: "number", min: 1, max: 20, value: nivel,
        onchange: (e) => {
          let v = Math.max(1, Math.min(20, parseInt(e.target.value, 10) || 1));
          const otros = Object.entries(b.classes).filter(([s]) => s !== slug).reduce((a, [, n]) => a + n, 0);
          v = Math.min(v, 20 - otros);
          b.classes[slug] = v; e.target.value = v;
          pintarClases(); cambio(true);
        },
      });
      const fila = el("div", { class: "fila-clase" },
        el("label", { class: "campo" }, i === 0 ? "Clase" : "Otra clase (multiclase)", sel),
        el("label", { class: "campo" }, "Nivel", niv));
      const info = c.clases.find((x) => x.slug === slug);
      if (info && info.subclases.length) {
        const habilitada = nivel >= (info.nivel_subclase || 1);
        const sub = el("select", {
          disabled: !habilitada,
          onchange: (e) => { ponerSubclase(b, slug, e.target.value || null); pintarClases(); cambio(true); },
        }, opcionesSelect(info.subclases, subclaseDe(b, slug),
          habilitada ? "— elegí subclase —" : `desde nivel ${info.nivel_subclase}`));
        fila.append(el("label", { class: "campo" }, "Subclase", sub));
      }
      if (i > 0) {
        fila.append(el("button", { type: "button", class: "boton chico peligro", text: "Quitar",
          onclick: () => { delete b.classes[slug]; pintarClases(); cambio(true); } }));
      }
      filasClase.append(fila);
    });
    const total = entradas.reduce((a, [, n]) => a + n, 0);
    if (total < 20) {
      filasClase.append(el("button", {
        type: "button", class: "boton chico sec", text: "+ Sumar otra clase",
        onclick: () => {
          const libre = c.clases.find((x) => !(x.slug in b.classes));
          if (libre) { b.classes[libre.slug] = 1; pintarClases(); cambio(true); }
        },
      }));
    }
    filasClase.append(el("p", { class: "ayuda", text: `Nivel de personaje: ${total}` }));
  };
  pintarClases();

  // Características base
  const stats = el("div", { class: "stats" });
  for (const car of CARS) {
    stats.append(el("div", { class: "stat" },
      el("label", { text: CAR_ES[car] }),
      el("input", {
        type: "number", min: 1, max: 30, value: b.ability_scores[car],
        "aria-label": CAR_ES[car],
        oninput: (e) => {
          b.ability_scores[car] = Math.max(1, Math.min(30, parseInt(e.target.value, 10) || 10));
          const n = document.querySelector('[data-k="compra"]');
          if (n) n.replaceWith(compraPorPuntos(b.ability_scores));
          const costo = document.querySelector(`[data-costo="${car}"]`);
          if (costo) costo.textContent = costoTexto(b.ability_scores[car]);
          cambio();
        },
        // Al salir del casillero se ve el valor que se está usando (vacío = 10, tope 30).
        onchange: (e) => { e.target.value = b.ability_scores[car]; },
      }),
      el("span", { class: "final", "data-costo": car, text: costoTexto(b.ability_scores[car]) }),
      el("span", { class: "final", "data-final": car }),
    ));
  }
  const botonMatriz = el("button", {
    type: "button", class: "boton chico sec", text: "Usar matriz estándar (15, 14, 13, 12, 10, 8)",
    onclick: () => { CARS.forEach((car, i) => { b.ability_scores[car] = MATRIZ[i]; }); pintarConstruccion(); cambio(true); },
  });

  // Ajustes a mano
  const a = d.ajustes || (d.ajustes = {});
  // Con mínimo y máximo, y sin que la rueda del mouse cambie el número sin
  // querer (así se cargaban ceros sin escribirlos).
  const campoAjuste = (k, et) => el("label", { class: "campo" }, et,
    el("input", { type: "number", value: a[k] ?? "", placeholder: "lo calcula el motor", step: 1,
      min: RANGOS_AJUSTE[k][0], max: RANGOS_AJUSTE[k][1],
      onwheel: (e) => e.target.blur(),
      oninput: (e) => { a[k] = e.target.value === "" ? null : Number(e.target.value); cambio(); } }));
  const ajustes = el("details", { class: "bloque", "data-seccion": "ajustes" },
    el("summary", {}, el("b", { text: "Ajustes a mano (modo edición)" })),
    el("p", { class: "ayuda", text: "Para una regla de tu mesa o un objeto que el motor no conoce. Dejalo vacío y lo calcula el motor. Solo se usa con el modo edición prendido." }),
    el("div", { class: "campos" },
      campoAjuste("hp_max", "Puntos de golpe máximos"),
      campoAjuste("ac", "Clase de armadura"),
      campoAjuste("base_speed", "Velocidad (pies)"),
      el("label", { class: "campo" }, "Nota", el("input", { type: "text", value: a.nota || "",
        oninput: (e) => { a.nota = e.target.value; cambio(); } }))));

  p.replaceChildren(
    el("div", { class: "bloque", "data-seccion": "origen" },
      el("h2", { text: "Origen" }),
      el("div", { class: "campos" },
        el("label", { class: "campo" }, S.modos.edicion === "2014" ? "Raza" : "Especie", especie),
        el("label", { class: "campo" }, "Trasfondo", trasfondo))),
    el("div", { class: "bloque", "data-seccion": "clase" }, el("h2", { text: "Clase" }), filasClase),
    el("div", { class: "bloque", "data-seccion": "caracteristicas" },
      el("h2", { text: "Características" }),
      el("p", { class: "ayuda", text: "Poné los valores base, sin los bonos de raza ni de mejoras: esos se suman solos abajo." }),
      stats, el("p", {}, botonMatriz), compraPorPuntos(b.ability_scores)),
    el("div", { class: "bloque elecciones", "data-seccion": "elecciones" },
      el("h2", { text: "Elecciones" }),
      el("div", { class: "lista-elecciones" }, el("p", { class: "ayuda", text: "Calculando…" }))),
    ajustes,
  );
  pintarElecciones();
}

// Una opción con requisito (nivel, pacto, otra invocación, un truco): ¿lo cumple?
function cumpleRequisito_(o) {
  if (!o.requisito) return true;
  const trucoOk = !o.truco || (S.pj.datos.conjuros || []).includes(o.truco);
  return o.cumple !== false && trucoOk;
}

function chips(opciones, elegidos, cantidad, usadosAfuera, alCambiar) {
  const box = el("div", { class: "chips" });
  const lleno = elegidos.length >= cantidad;
  for (const o of opciones) {
    const si = elegidos.includes(o.valor);
    const cumple = cumpleRequisito_(o);
    box.append(el("button", {
      type: "button", class: `chip${si ? " si" : ""}${si && !cumple ? " sin-requisito" : ""}`,
      text: o.requisito ? `${o.nombre} (pide ${o.requisito})` : o.nombre,
      disabled: !si && (lleno || usadosAfuera.has(o.valor) || !cumple),
      title: usadosAfuera.has(o.valor) ? "Ya la tenés o la elegiste en otra parte"
        : !cumple ? `Todavía no: pide ${o.requisito}.` : null,
      onclick: () => {
        const nuevo = si ? elegidos.filter((v) => v !== o.valor) : [...elegidos, o.valor];
        alCambiar(nuevo);
      },
    }));
  }
  return box;
}

function cuenta(n, total) {
  return el("span", { class: `cuenta${n === total ? " ok" : ""}`, text: n === total ? "✓ listo" : `${n} de ${total}` });
}

function repartoPuntos(titulo, puntos, tope, permitidas, fijos, valores, alCambiar) {
  const usados = Object.values(valores).reduce((a, v) => a + (v || 0), 0);
  const fila = el("div", { class: "chips" });
  for (const car of CARS) {
    if (!permitidas.includes(car)) continue;
    const v = valores[car] || 0;
    fila.append(el("span", { class: "chip", style: "cursor:default" },
      `${CAR_CORTA[car]} ${v ? "+" + v : ""} `,
      el("button", { type: "button", class: "boton chico sec", text: "−", disabled: v <= 0,
        onclick: () => { valores[car] = v - 1; alCambiar(); } }),
      " ",
      el("button", { type: "button", class: "boton chico sec", text: "+", disabled: v >= tope || usados >= puntos,
        onclick: () => { valores[car] = v + 1; alCambiar(); } })));
  }
  const fijosTxt = Object.entries(fijos || {}).map(([k, v]) => `${CAR_CORTA[k]} +${v}`).join(", ");
  return el("div", { class: "eleccion" },
    el("h3", {}, titulo, cuenta(usados, puntos)),
    fijosTxt ? el("p", { class: "ayuda", text: `Fijos: ${fijosTxt}. Repartí los otros puntos (máximo +${tope} por característica).` })
      : el("p", { class: "ayuda", text: `Repartí ${puntos} puntos (máximo +${tope} por característica).` }),
    fila);
}

function pintarElecciones() {
  const cont = document.querySelector(".lista-elecciones");
  if (!cont || !S.pj) return;
  const d = S.pj.datos;
  const E = S.elecc;
  if (!E) { cont.replaceChildren(el("p", { class: "ayuda", text: "Elegí raza y clase para ver qué hay que decidir." })); return; }
  const filas = [];

  if (E.puntos_raza) {
    const r = E.puntos_raza;
    const fijos = Object.keys(r.fijos || {});
    if (r.puntos > 0) {
      filas.push(repartoPuntos("Raza: puntos de característica a elección", r.puntos, r.tope,
        CARS.filter((c) => !fijos.includes(c)), r.fijos, d.puntos_raza, () => { pintarElecciones(); cambio(); }));
    } else if (fijos.length) {
      filas.push(el("div", { class: "eleccion" }, el("h3", { text: "Raza: bonos de característica" }),
        el("p", { class: "ayuda", text: Object.entries(r.fijos).map(([k, v]) => `${CAR_ES[k]} +${v}`).join(", ") + " (se suman solos)." })));
    }
  }
  if (E.trasfondo) {
    const t = E.trasfondo;
    filas.push(repartoPuntos("Trasfondo: mejora de características", t.puntos, t.tope, t.opciones, null,
      d.puntos_trasfondo, () => { pintarElecciones(); cambio(); }));
  }

  // Todo lo elegido en otras elecciones, para no repetir una habilidad.
  const todos = new Map();
  for (const e of E.elecciones) for (const v of d.elecciones[e.id] || []) todos.set(v, e.id);

  // Los idiomas que ya sabe no están entre las opciones: se muestran aparte,
  // antes de la primera elección de idioma (o al final si no hay ninguna).
  const sabidos = (E.competencias && E.competencias.idiomas) || [];
  let faltanSabidos = sabidos.length > 0;
  const mostrarSabidos = () => {
    if (!faltanSabidos) return;
    faltanSabidos = false;
    filas.push(el("div", { class: "eleccion", "data-k": "idiomas-sabidos" },
      el("h3", { text: "Idiomas que ya sabe" }),
      el("div", { class: "chips" }, sabidos.map((n) => el("span", { class: "chip si", style: "cursor:default", text: n }))),
      el("p", { class: "ayuda", text: "Vienen con el personaje: no gastan elecciones." })));
  };

  for (const e of E.elecciones) {
    if (e.opciones.some((o) => o.valor.startsWith("idioma:"))) mostrarSabidos();
    const validos = new Set(e.opciones.map((o) => o.valor));
    const elegidos = (d.elecciones[e.id] || []).filter((v) => validos.has(v)).slice(0, e.cantidad);
    const afuera = new Set([...todos].filter(([, id]) => id !== e.id).map(([v]) => v));
    // Una dote que ya tiene (por el trasfondo, la raza u otra elección) no se repite.
    if (S.hoja || (E.dotes_fijas || []).length) {
      const repetibles = new Set(S.catalogo.dotes.filter((f) => f.repetible).map((f) => f.slug));
      const propias = new Set([...(S.hoja ? S.hoja.dotes.map((f) => f.slug) : []), ...(E.dotes_fijas || [])]
        .filter((f) => !repetibles.has(f)));
      for (const o of e.opciones) {
        const slug = o.valor.startsWith("species-feat:") ? o.valor.slice(13) : o.valor;
        if (propias.has(slug) && !elegidos.includes(o.valor)) afuera.add(o.valor);
      }
    }
    // Habilidades que ya da algo fijo (trasfondo, raza, clase): no se gastan
    // elecciones en ellas.
    if (S.hoja && e.opciones.some((o) => o.valor.startsWith("skill:"))) {
      const elegidasEnTodo = new Set([...todos.keys()].filter((v) => v.startsWith("skill:")).map((v) => v.slice(6)));
      for (const o of e.opciones) {
        const hab = o.valor.slice(6);
        if (o.valor.startsWith("skill:") && !elegidos.includes(o.valor)
          && S.hoja.member.skill_proficiencies.includes(hab) && !elegidasEnTodo.has(hab)) afuera.add(o.valor);
      }
    }
    // Pericia: solo en habilidades en las que ya es competente.
    if (S.hoja && e.opciones.some((o) => o.valor.startsWith("expertise:"))) {
      const comp = new Set(S.hoja.member.skill_proficiencies);
      for (const o of e.opciones) {
        const hab = o.valor.slice("expertise:".length);
        if (!comp.has(hab) && !elegidos.includes(o.valor)) afuera.add(o.valor);
      }
    }
    let control;
    if (e.opciones.length > 24) {
      // Listas largas (dotes): un desplegable por elección.
      control = el("div", { class: "chips" });
      for (let i = 0; i < e.cantidad; i++) {
        control.append(el("select", {
          onchange: (ev) => {
            const nuevo = elegidos.slice(); nuevo[i] = ev.target.value;
            d.elecciones[e.id] = nuevo.filter(Boolean); pintarElecciones(); cambio(true);
          },
        }, el("option", { value: "", text: "— elegí —" }),
        opcionesAgrupadas(e.opciones.map((o) => ({ ...o, dote: doteDeValor(o.valor) })),
          (o) => el("option", { value: o.valor, text: o.requisito ? `${o.nombre} (pide ${o.requisito})` : o.nombre, selected: elegidos[i] === o.valor,
            disabled: elegidos[i] !== o.valor && (afuera.has(o.valor) || elegidos.includes(o.valor) || !cumpleRequisito_(o)) }))));
      }
    } else {
      control = chips(e.opciones, elegidos, e.cantidad, afuera, (nuevo) => {
        d.elecciones[e.id] = nuevo; pintarElecciones(); cambio(true);
      });
    }
    // Una elección opcional (rasgos de Tasha) nunca queda «pendiente».
    const marca = e.opcional ? el("span", { class: "cuenta ok", text: elegidos.length ? `${elegidos.length} elegido(s)` : "opcional" }) : cuenta(elegidos.length, e.cantidad);
    const malos = elegidos.filter((v) => { const o = e.opciones.find((x) => x.valor === v); return o && !cumpleRequisito_(o); });
    filas.push(el("div", { class: "eleccion" }, el("h3", {}, e.titulo, marca),
      e.opcional ? el("p", { class: "ayuda", text: "Rasgos del Caldero de Tasha que se suman o reemplazan a otros de la clase, si tu mesa los usa. No hace falta elegir ninguno." }) : "",
      control,
      malos.length ? el("p", { class: "aviso-chico", text: `Elegida sin cumplir el requisito: ${malos.map((v) => e.opciones.find((x) => x.valor === v).nombre).join(", ")}.` }) : ""));
  }

  mostrarSabidos();

  (E.iniciados || []).forEach((ini, k) => filas.push(pintarIniciado(ini, k)));

  for (const m of E.mejoras) {
    const x = d.mejoras[m.id] || (d.mejoras[m.id] = { modo: "" });
    const carSel = (k) => el("select", { onchange: (ev) => { x[k] = ev.target.value; cambio(true); } },
      el("option", { value: "", text: "—" }),
      CARS.map((c) => el("option", { value: c, text: CAR_ES[c], selected: x[k] === c })));
    const fila = el("div", { class: "mejora" },
      el("select", { onchange: (ev) => { x.modo = ev.target.value; pintarElecciones(); cambio(true); } },
        el("option", { value: "", text: "— sin elegir —", selected: !x.modo }),
        el("option", { value: "+2", text: "+2 a una característica", selected: x.modo === "+2" }),
        el("option", { value: "+1", text: "+1 a dos características", selected: x.modo === "+1" }),
        el("option", { value: "dote", text: "Una dote", selected: x.modo === "dote" })));
    if (x.modo === "+2") fila.append(carSel("a"));
    if (x.modo === "+1") fila.append(carSel("a"), carSel("b"));
    if (x.modo === "dote") {
      fila.append(el("select", { onchange: (ev) => { x.dote = ev.target.value; cambio(true); } },
        el("option", { value: "", text: "— elegí una dote —" }),
        opcionesAgrupadas(dotesParaMejora(m).map((f) => ({ ...f, dote: f })), (f) => el("option", { value: f.slug,
          text: f.requisito ? `${f.nombre} (${f.requisito})` : f.nombre, selected: x.dote === f.slug,
          disabled: x.dote !== f.slug && !doteDisponible(f, m) }))));
    }
    const listo = (x.modo === "+2" && x.a) || (x.modo === "+1" && x.a && x.b && x.a !== x.b) || (x.modo === "dote" && x.dote);
    filas.push(el("div", { class: "eleccion" }, el("h3", {}, m.titulo, cuenta(listo ? 1 : 0, 1)), fila));
  }

  if (!filas.length) filas.push(el("p", { class: "ayuda", text: "No hay nada para elegir con esta combinación." }));
  cont.replaceChildren(...filas);
  // En la hoja (no en el creador, que ya tiene su revisión): avisar si a un
  // personaje guardado le falta elegir algo, por ejemplo tras una corrección
  // de reglas que cambió una habilidad fija por una a elegir.
  const avisoE = document.querySelector(".aviso-elecciones");
  if (avisoE) {
    const faltan = E.elecciones.filter((e) => !e.opcional && e.motor !== false
      && (d.elecciones[e.id] || []).filter((v) => e.opciones.some((o) => o.valor === v)).length < e.cantidad).map((e) => e.titulo);
    const enCreador = !!document.querySelector(".modo-creador");
    avisoE.hidden = enCreador || !faltan.length;
    avisoE.textContent = faltan.length ? `Le falta elegir: ${faltan.slice(0, 4).join("; ")}${faltan.length > 4 ? "…" : ""}. Se elige en la pestaña «Construcción».` : "";
  }
}

// Una lista larga de dotes en un desplegable, en grupos: con reglas 2024 por
// tipo (origen, generales, estilos de combate, dones épicos); con 2014, por
// libro (el Manual primero). Dentro de cada grupo, en orden alfabético.
const TIPOS_DOTE = { origin: "Dotes de origen", general: "Dotes generales", fighting_style: "Estilos de combate", epic_boon: "Dones épicos" };
function doteDeValor(valor) {
  const slug = String(valor).replace(/^species-feat:|^feat:/, "");
  return S.catalogo.dotes.find((f) => f.slug === slug) || null;
}
function opcionesAgrupadas(lista, opcion) {
  const sinDotes = lista.every((o) => !o.dote);
  const alfa = (x, y) => normal(x.nombre).localeCompare(normal(y.nombre), "es");
  if (sinDotes) return [...lista].sort(alfa).map(opcion);
  const porTipo = S.modos.edicion === "2024";
  const clave = (o) => !o.dote ? "~" : porTipo ? Object.keys(TIPOS_DOTE).indexOf(o.dote.categoria) + 10 : ordenLibro(o.dote.libro);
  const titulo = (o) => !o.dote ? "Otras" : porTipo ? (TIPOS_DOTE[o.dote.categoria] || "Otras") : (o.dote.libro ? libroCorto(o.dote.libro) : "Otras");
  return agrupar(lista, clave).map(([, os]) => el("optgroup", { label: `${titulo(os[0])} (${os.length})` }, ...os.sort(alfa).map(opcion)));
}

// Las dotes que tiene sentido ofrecer en una mejora de característica.
function dotesParaMejora(m) {
  return S.catalogo.dotes.filter((f) => {
    if (f.slug === "ability-score-improvement") return false; // ya es la opción +2 / +1+1
    // 2014: los dones (dracónicos, sobrenaturales) los da el DM, no una mejora.
    if (S.modos.edicion === "2014" && f.categoria === "epic_boon") return false;
    return true;
  });
}

function doteDisponible(f, m) {
  if (f.nivel_minimo && f.nivel_minimo > m.nivel_personaje) return false;
  const fijas = (S.elecc && S.elecc.dotes_fijas) || [];
  if (!S.hoja) return !fijas.includes(f.slug) || f.repetible;
  const propias = new Set([...S.hoja.dotes.map((d) => d.slug), ...S.hoja.rasgos.map((r) => r.slug), ...fijas]);
  if (!f.repetible && propias.has(f.slug)) return false;
  return f.requiere.every((r) => propias.has(r));
}

// ------------------------------------------------------------------ valores calculados

const TEXTO_SIN_COMPETENCIA = "Lleva armadura o escudo sin competencia: desventaja en pruebas, salvaciones y ataques de Fuerza y Destreza, y no puede lanzar conjuros.";
function pintarCalculado() {
  const H = S.hoja;
  if (!H || !S.pj || !document.querySelector("#vista .hoja")) return;
  const m = H.member;
  const set = (k, v) => { const n = document.querySelector(`[data-k="${k}"]`); if (n) n.textContent = v; };
  set("ca", m.ac);
  // Armadura o escudo sin competencia: el motor lo marca y la hoja lo avisa.
  const avisoArm = document.querySelector(".aviso-armadura");
  if (avisoArm) {
    avisoArm.hidden = !m.untrained_armor;
    avisoArm.textContent = m.untrained_armor ? `⚠ ${TEXTO_SIN_COMPETENCIA}` : "";
  }
  document.querySelectorAll(".mis-items .aviso-chico").forEach((n) => { n.hidden = !m.untrained_armor; });
  // Si bajó el máximo (bajó de nivel, cambió la Constitución), los actuales no lo pasan.
  if (S.pj && S.pj.datos.hp_current != null && S.pj.datos.hp_current >= m.hp_max) S.pj.datos.hp_current = null;
  set("pg", `${Math.min(m.hp_current ?? m.hp_max, m.hp_max)}/${m.hp_max}`);
  set("vel", `${m.base_speed} pies`);
  set("ini", signo(H.iniciativa));
  set("comp", signo(H.bono_competencia));
  set("pp", H.percepcion_pasiva);
  const res = document.querySelector(".resumen-pj");
  if (res) res.textContent = `${resumen()} · Reglas ${H.edicion}`;
  const subir = document.querySelector(".hoja-cabecera a.boton-subir");
  if (subir && typeof botonSubirNivel === "function") subir.replaceWith(botonSubirNivel());
  for (const c of H.caracteristicas) {
    const n = document.querySelector(`[data-final="${c.slug}"]`);
    if (n) n.textContent = `Final ${c.valor} (${signo(c.mod)})`;
  }
  pintarHabilidades();
  pintarCombate();
  pintarRasgos();
  pintarEspacios();
  pintarConjurosClases();
  pintarCompetencias();
}

function pintarHabilidades() {
  const H = S.hoja;
  const p = panel("habilidades");
  const cars = el("div", { class: "stats" }, H.caracteristicas.map((c) =>
    el("div", { class: "stat" }, el("label", { text: c.nombre }),
      el("span", { class: "caja-num", text: signo(c.mod) }),
      el("span", { class: "final", text: `${c.valor}` }))));
  const salv = el("table", { class: "tabla" },
    el("tr", {}, el("th", { text: "" }), el("th", { text: "Tirada de salvación" })),
    H.salvaciones.map((s) => el("tr", {},
      el("td", { class: "num", text: signo(s.bono) }),
      el("td", {}, el("span", { class: `punto${s.competente ? " si" : ""}` }), s.nombre))));
  const hab = el("table", { class: "tabla" },
    el("tr", {}, el("th", { text: "" }), el("th", { text: "Habilidad" }), el("th", { text: "" })),
    H.habilidades.map((h) => el("tr", {},
      el("td", { class: "num", text: signo(h.bono) }),
      el("td", {}, el("span", { class: `punto${h.pericia ? " doble" : h.competente ? " si" : ""}`,
        title: h.pericia ? "Pericia" : h.competente ? "Competente" : "" }), h.nombre),
      el("td", { class: "ayuda", text: CAR_CORTA[h.caracteristica] }))));
  p.replaceChildren(
    el("div", { class: "bloque" }, el("h2", { text: "Características" }), cars),
    el("div", { class: "bloque competencias" }),
    el("div", { class: "dos-col" },
      el("div", { class: "bloque" }, el("h2", { text: "Salvaciones" }), salv),
      el("div", { class: "bloque" }, el("h2", { text: "Habilidades" }),
        el("p", { class: "ayuda" }, el("span", { class: "punto si" }), "competente   ", el("span", { class: "punto doble" }), "pericia (doble bono)"), hab)));
}

// Idiomas y herramientas: lo fijo más lo elegido (no van al motor).
function pintarCompetencias() {
  const cont = document.querySelector(".competencias");
  if (!cont || !S.elecc) return;
  const d = S.pj.datos;
  const comp = S.elecc.competencias || { idiomas: [], herramientas: [] };
  const idiomas = [...comp.idiomas], herr = [...comp.herramientas];
  for (const e of S.elecc.elecciones) {
    for (const v of d.elecciones[e.id] || []) {
      const o = e.opciones.find((x) => x.valor === v);
      if (!o) continue;
      // Las que van al motor solo suman acá si son herramientas (githyanki).
      if (e.motor !== false) { if (v.startsWith("tool:")) herr.push(o.nombre); continue; }
      (v.startsWith("idioma:") ? idiomas : herr).push(o.nombre);
    }
  }
  const m = S.hoja ? S.hoja.member : null;
  const armas = m ? m.weapon_proficiencies.map((w) => ({ simple_melee: "armas sencillas cuerpo a cuerpo", simple_ranged: "armas sencillas a distancia",
    martial_melee: "armas marciales cuerpo a cuerpo", martial_ranged: "armas marciales a distancia" })[w] || nombreDe(S.catalogo.armas, w)) : [];
  const armaduras = (S.hoja && S.hoja.armaduras || []).map((a) => ({ light: "ligeras", medium: "intermedias", heavy: "pesadas", shield: "escudos" })[a]);
  const fila = (t, arr) => el("p", {}, el("b", { text: `${t}: ` }), arr.length ? [...new Set(arr)].join(", ") : "ninguna");
  cont.replaceChildren(el("h2", { text: "Competencias" }),
    fila("Idiomas", idiomas), fila("Herramientas", herr), fila("Armaduras", armaduras), fila("Armas", armas),
    el("p", { class: "ayuda", text: "Los idiomas y herramientas a elección se eligen en Construcción." }));
}

function pintarCombate() {
  const H = S.hoja;
  const m = H.member;
  const d = S.pj.datos;
  const p = panel("combate");
  const ataques = H.ataques.length
    ? el("table", { class: "tabla" },
      el("tr", {}, el("th", { text: "Arma" }), el("th", { text: "Ataque" }), el("th", { text: "Daño" }), el("th", { text: "" })),
      H.ataques.map((a) => el("tr", {},
        el("td", { text: a.nombre }),
        el("td", { class: "num", text: signo(a.bono) }),
        el("td", { text: a.danio }),
        el("td", { class: "ayuda", text: a.competente ? CAR_CORTA[a.caracteristica] : `${CAR_CORTA[a.caracteristica]}, sin competencia` }))))
    : el("p", { class: "ayuda", text: "Sin armas. Agregalas en la pestaña Equipo." });
  const lista = (arr) => (arr && arr.length ? arr.map((x) => DANIO_ES[x] || x).join(", ") : "ninguna");
  const sentidos = Object.entries(m.senses || {}).filter(([, v]) => v).map(([k, v]) => `${({ darkvision: "Visión en la oscuridad", blindsight: "Vista ciega", tremorsense: "Sentir vibraciones", truesight: "Visión verdadera" })[k] || k} ${v} pies`);
  const movs = Object.entries(m.movement_modes || {}).filter(([, v]) => v).map(([k, v]) => `${({ climb: "trepar", swim: "nadar", fly: "volar", burrow: "excavar" })[k] || k} ${v} pies`);
  const dados = Object.entries(H.dados_golpe).map(([k, v]) => `${v}d${k}`).join(" + ");
  p.replaceChildren(
    el("div", { class: "bloque" }, el("h2", { text: "Ataques" }),
      ataques,
      H.ataques_extra ? el("p", { class: "ayuda", text: `Ataque adicional: ${H.ataques_extra + 1} ataques por acción de Atacar.` }) : null),
    el("div", { class: "dos-col" },
      el("div", { class: "bloque" }, el("h2", { text: "Puntos de golpe" }),
        el("div", { class: "campos" },
          el("label", { class: "campo" }, "Actuales",
            el("input", { type: "number", min: 0, max: m.hp_max, value: m.hp_current,
              onchange: (e) => {
                const v = parseInt(e.target.value, 10);
                // Entre 0 y el máximo; vacío o el máximo = sin daño.
                d.hp_current = Number.isNaN(v) || v >= m.hp_max ? null : Math.max(0, v);
                e.target.value = d.hp_current ?? m.hp_max;
                cambio(true);
              } })),
          el("div", { class: "campo" }, "Máximos", el("b", { text: m.hp_max })),
          el("div", { class: "campo" }, "Dados de golpe", el("b", { text: dados || "–" })))),
      el("div", { class: "bloque" }, el("h2", { text: "Defensas y sentidos" }),
        el("p", {}, el("b", { text: "Resistencias: " }), lista(m.damage_resistances)),
        el("p", {}, el("b", { text: "Inmunidades: " }), lista([...(m.damage_immunities || []), ...(m.condition_immunities || [])])),
        el("p", {}, el("b", { text: "Sentidos: " }), sentidos.join(", ") || "normales"),
        el("p", {}, el("b", { text: "Movimiento: " }), [`caminar ${m.base_speed} pies`, ...movs].join(", ")),
        H.desventaja_sigilo ? el("p", { class: "ayuda", text: "La armadura da desventaja en Sigilo." }) : null)));
}

function pintarRasgos() {
  const H = S.hoja;
  const p = panel("rasgos");
  const det = (r) => el("details", { class: "rasgo" }, el("summary", { text: r.nombre }), el("p", { text: r.descripcion || "Sin descripción." }));
  p.replaceChildren(
    el("div", { class: "bloque" }, el("h2", { text: "Rasgos" }),
      H.rasgos.length ? H.rasgos.map(det) : el("p", { class: "ayuda", text: "Sin rasgos." })),
    el("div", { class: "bloque" }, el("h2", { text: "Dotes" }),
      H.dotes.length ? H.dotes.map(det) : el("p", { class: "ayuda", text: "Sin dotes." })));
}

// ------------------------------------------------------------------ conjuros

function nivelMaximoConjuro() {
  if (!S.hoja) return 0;
  const m = S.hoja.member;
  const niveles = [...Object.keys(m.spell_slots || {}), ...Object.keys(m.pact_slots || {})].map(Number);
  return niveles.length ? Math.max(...niveles) : 0;
}

function pintarEspacios() {
  const cont = document.querySelector(".espacios-cont");
  if (!cont || !S.hoja) return;
  const m = S.hoja.member;
  const filas = [];
  for (const [n, c] of Object.entries(m.spell_slots || {})) filas.push(el("div", { class: "espacio" }, el("b", { text: c }), el("span", { text: `nivel ${n}` })));
  for (const [n, c] of Object.entries(m.pact_slots || {})) filas.push(el("div", { class: "espacio" }, el("b", { text: c }), el("span", { text: `pacto, nivel ${n}` })));
  cont.replaceChildren(filas.length ? el("div", { class: "espacios" }, filas)
    : el("p", { class: "ayuda", text: "Este personaje no tiene espacios de conjuro." }));
}

// Conjuros elegidos por clase: { clase: [slugs] }. d.conjuros es la unión, lo que va al motor.
function conjurosPorClase() {
  const d = S.pj.datos;
  if (!d.conjuros_clase) d.conjuros_clase = {};
  return d.conjuros_clase;
}

function sincronizarConjuros() {
  const d = S.pj.datos;
  const union = [];
  for (const lista of Object.values(conjurosPorClase())) for (const s of lista) if (!union.includes(s)) union.push(s);
  d.conjuros = union;
}

// Personajes guardados antes de las listas por clase: sus conjuros pasan a la primera clase lanzadora.
function migrarConjuros() {
  const d = S.pj.datos;
  if (d.conjuros_clase || !(d.conjuros || []).length || !S.hoja) return;
  const primera = (S.hoja.conjuros_clase[0] || {}).clase || "otros";
  d.conjuros_clase = { [primera]: d.conjuros.slice() };
}

function infoConjuro(slug) {
  return S.catalogo.conjuros.find((x) => x.slug === slug) || { slug, nombre: slug, nivel: 0, clases: [] };
}

function nombreNivel(n) { return n === 0 ? "Trucos" : `Nivel ${n}`; }

// Junta una lista en grupos [clave, elementos], ordenados por clave.
function agrupar(lista, clave) {
  const m = new Map();
  for (const o of lista) { const k = clave(o); if (!m.has(k)) m.set(k, []); m.get(k).push(o); }
  // Números por valor; textos en orden alfabético español (sin tener en cuenta tildes).
  return [...m].sort((a, b) => (typeof a[0] === "number" && typeof b[0] === "number")
    ? a[0] - b[0] : normal(String(a[0])).localeCompare(normal(String(b[0])), "es"));
}

// Botones para elegir uno (clase, nivel...): [valor, texto].
function filtroChips(etiqueta, opciones, actual, alElegir) {
  return el("div", { class: "chips filtro-chips", role: "group", "aria-label": etiqueta },
    el("span", { class: "ayuda", text: `${etiqueta}:` }),
    opciones.map(([v, t]) => el("button", { type: "button", class: `chip${v === actual ? " si" : ""}`,
      "aria-pressed": v === actual ? "true" : "false", text: t, onclick: () => alElegir(v) })));
}

// Libro de origen, corto. El manual va primero y lo propio al final.
const LIBRO_CORTO = {
  "Manual del Jugador": "Manual del Jugador",
  "Guía de Xanathar para todo": "Xanathar",
  "Caldero de Tasha para todo": "Tasha",
  "El tesoro de los dragones de Fizban": "Fizban",
  "Strixhaven: un plan de estudios caótico": "Strixhaven",
};
function libroCorto(l) { return LIBRO_CORTO[l] || l; }
function ordenLibro(l) { return `${l === "Manual del Jugador" ? 0 : l === "Contenido propio" ? 2 : 1}${l || ""}`; }

// ¿Ese conjuro es de la lista de la clase? También los que suma la subclase
// (patrón del brujo) y los de la marca de dragón.
function deSuLista(cc, sp) {
  const extra = (S.elecc && S.elecc.competencias && S.elecc.competencias.conjuros_extra) || [];
  return sp.clases.includes(cc.lista) || (cc.ampliada || []).includes(sp.slug) || extra.includes(sp.slug);
}

function cuentaConjuros(cc, lista) {
  let trucos = 0, otros = 0;
  // Los que da la subclase no cuentan en el límite.
  const regalo = new Set(cc.de_subclase || []);
  for (const s of new Set(lista)) { if (regalo.has(s)) continue; if (infoConjuro(s).nivel === 0) trucos++; else otros++; }
  return { trucos, otros };
}

function pintarConjuros() {
  if (!S.pj) return;  // se está yendo a otra pantalla
  const p = panel("conjuros");
  S.busq = S.busq || { q: "", clase: "", nivel: "", libro: "", otras: false };
  p.replaceChildren(
    el("div", { class: "bloque" }, el("h2", { text: "Espacios de conjuro" }), el("div", { class: "espacios-cont" })),
    el("div", { class: "clases-conjuros" }),
  );
  pintarEspacios();
  pintarConjurosClases();
}

function pintarConjurosClases(desdeArriba) {
  const cont = document.querySelector(".clases-conjuros");
  if (!cont || !S.hoja) return;
  migrarConjuros();
  const H = S.hoja;
  const porClase = conjurosPorClase();
  const bloques = [];
  const lanzadoras = H.conjuros_clase.filter((cc) => cc.trucos > 0 || cc.cantidad > 0);
  for (const cc of lanzadoras) {
    const mios = porClase[cc.clase] || [];
    const n = cuentaConjuros(cc, mios);
    const palabra = cc.modo === "conocidos" ? "Conocidos" : "Preparados";
    const lista = el("div", { class: "mis-items" });
    const regalo = cc.de_subclase || [];
    const ordenados = mios.filter((x) => !regalo.includes(x)).map(infoConjuro).sort((a, b) => (a.nivel - b.nivel) || a.nombre.localeCompare(b.nombre));
    if (!ordenados.length) lista.append(el("p", { class: "ayuda", text: "Todavía no elegiste conjuros para esta clase." }));
    for (const [nivel, delNivel] of agrupar(ordenados, (sp) => sp.nivel)) {
     lista.append(el("h3", { class: "grupo", text: nombreNivel(nivel) }));
     for (const sp of delNivel) {
      const fuera = !deSuLista(cc, sp);
      const alto = sp.nivel > cc.nivel_maximo;
      lista.append(el("div", { class: "mi-item" },
        el("span", {}, sp.nombre, " ", sp.libro ? el("small", { class: "ayuda", text: libroCorto(sp.libro) }) : null,
          fuera ? el("small", { class: "alerta", text: " · no es de esta lista" }) : null,
          alto ? el("small", { class: "alerta", text: " · todavía no lo puede lanzar" }) : null),
        el("button", { type: "button", class: "boton chico peligro", text: "Quitar",
          onclick: () => { porClase[cc.clase] = mios.filter((x) => x !== sp.slug); sincronizarConjuros(); pintarConjurosClases(); cambio(true); } })));
    }
    }
    const contador = (txt, a, b) => el("span", { class: `contador${a > b ? " pasado" : a === b ? " lleno" : ""}` }, `${txt}: ${a} de ${b}`);
    bloques.push(el("div", { class: "bloque" },
      el("h2", { text: `${cc.nombre}` }),
      el("p", { class: "contadores" },
        cc.trucos ? contador("Trucos", n.trucos, cc.trucos) : null,
        cc.cantidad ? contador(palabra, n.otros, cc.cantidad) : null,
        el("span", { class: "ayuda", text: `Hasta nivel ${cc.nivel_maximo} · ${CAR_ES[cc.caracteristica] || ""}` })),
      cc.modo === "preparados" ? el("p", { class: "ayuda", text: "Prepara cada día: la cantidad depende de la característica y del nivel." }) : null,
      lista,
      regalo.length ? el("div", { class: "mis-items" },
        el("h3", { class: "grupo", text: `${cc.modo === "conocidos" ? "Los conoce" : "Siempre preparados"} por ${cc.subclase} (no cuentan en el límite)` }),
        regalo.map(infoConjuro).sort((a, b) => (a.nivel - b.nivel) || a.nombre.localeCompare(b.nombre, "es")).map((sp) => el("div", { class: "mi-item" },
          el("span", {}, sp.nombre, " ", el("small", { class: "ayuda", text: sp.nivel === 0 ? "truco" : `nivel ${sp.nivel}` }))))) : ""));
  }
  if (!lanzadoras.length) {
    const lanzara = H.conjuros_clase.length;
    bloques.push(el("div", { class: "bloque" }, el("p", { class: "ayuda",
      text: lanzara ? "Esta clase todavía no lanza conjuros en este nivel." : "Este personaje no lanza conjuros por su clase." })));
  }
  if (lanzadoras.length) bloques.push(buscadorConjuros(lanzadoras));
  const deSubclases = new Set(lanzadoras.flatMap((cc) => cc.de_subclase || []));
  const deDotes = Object.entries(H.conjuros_de_dotes || {}).filter(([sl]) => !deSubclases.has(sl));
  if (deDotes.length) {
    bloques.push(el("div", { class: "bloque" }, el("h2", { text: "Conjuros de dotes y rasgos" }),
      el("div", { class: "mis-items" }, deDotes.map(([s, car]) => el("div", { class: "mi-item" },
        el("span", {}, infoConjuro(s).nombre, " ", el("small", { class: "ayuda", text: `${infoConjuro(s).nivel === 0 ? "truco" : "nivel " + infoConjuro(s).nivel} · ${CAR_ES[car] || car}` })))))));
  }
  // Agregar o quitar no vuelve la lista arriba; cambiar un filtro, sí.
  const antes = cont.querySelector(".resultados");
  const scroll = antes && !desdeArriba ? antes.scrollTop : 0;
  cont.replaceChildren(...bloques);
  const res = cont.querySelector(".resultados");
  if (res) res.scrollTop = scroll;
}

function buscadorConjuros(lanzadoras) {
  const B = S.busq;
  if (!lanzadoras.some((cc) => cc.clase === B.clase)) B.clase = lanzadoras[0].clase;
  const cc = lanzadoras.find((x) => x.clase === B.clase);
  const porClase = conjurosPorClase();
  const mios = porClase[cc.clase] || [];
  const n = cuentaConjuros(cc, mios);
  const res = el("div", { class: "resultados altos" });
  const niveles = [];
  for (let i = cc.trucos > 0 ? 0 : 1; i <= cc.nivel_maximo; i++) niveles.push(i);
  if (!niveles.includes(B.nivel)) B.nivel = "";
  const deLaClase = (s) => !s.repetido && !(cc.de_subclase || []).includes(s.slug) && (B.otras || deSuLista(cc, s)) && niveles.includes(s.nivel);
  const libros = [...new Set(S.catalogo.conjuros.filter(deLaClase).map((s) => s.libro).filter(Boolean))]
    .sort((a, b) => ordenLibro(a).localeCompare(ordenLibro(b)));
  if (!libros.includes(B.libro)) B.libro = "";
  const pintarRes = () => {
    const q = B.q.trim().toLowerCase();
    const lista = filtrarYOrdenar(S.catalogo.conjuros, q, (s) => !mios.includes(s.slug)
      && deLaClase(s)
      && (B.nivel === "" || s.nivel === B.nivel)
      && (!B.libro || s.libro === B.libro), 5000);
    const fila = (s) => {
      const lleno = s.nivel === 0 ? n.trucos >= cc.trucos : n.otros >= cc.cantidad;
      return el("div", { class: "resultado" },
        el("span", { text: s.nombre }),
        el("button", { type: "button", class: "boton chico", text: lleno ? "Completo" : "Agregar", disabled: lleno,
          title: lleno ? "Ya tiene todos los que le corresponden; quitá uno para cambiarlo" : null,
          onclick: () => { porClase[cc.clase] = [...mios, s.slug]; sincronizarConjuros(); pintarConjurosClases(); cambio(true); } }));
    };
    res.replaceChildren(...agrupar(lista, (s) => s.nivel).flatMap(([nivel, delNivel]) => [
      el("h3", { class: "grupo", text: `${nombreNivel(nivel)} (${delNivel.length})` }),
      ...agrupar(delNivel, (s) => ordenLibro(s.libro)).flatMap(([, delLibro]) => [
        delLibro[0].libro ? el("h4", { class: "grupo-libro", text: `${libroCorto(delLibro[0].libro)} (${delLibro.length})` }) : null,
        ...delLibro.map(fila)])]).filter(Boolean));
    if (!lista.length) res.append(el("p", { class: "ayuda", style: "padding:.5rem", text: "No hay resultados." }));
  };
  const buscar = el("input", { type: "search", placeholder: "Buscar conjuro…", value: B.q,
    oninput: (e) => { B.q = e.target.value; pintarRes(); } });
  const elegir = (campo) => (v) => { B[campo] = v; pintarConjurosClases(true); };
  const chipsClase = filtroChips("Clase", lanzadoras.map((x) => [x.clase, x.nombre]), B.clase, elegir("clase"));
  const chipsNivel = filtroChips("Nivel", [["", "Todos"], ...niveles.map((i) => [i, nombreNivel(i)])], B.nivel, elegir("nivel"));
  const chipsLibro = libros.length ? filtroChips("Libro", [["", "Todos"], ...libros.map((l) => [l, libroCorto(l)])], B.libro, elegir("libro")) : null;
  const otras = el("label", { class: "ayuda", style: "display:flex;gap:.3rem;align-items:center" },
    el("input", { type: "checkbox", checked: B.otras, onchange: (e) => { B.otras = e.target.checked; pintarConjurosClases(true); } }),
    "Incluir otras listas (Secretos mágicos y similares)");
  pintarRes();
  return el("div", { class: "bloque" }, el("h2", { text: "Agregar conjuros" }),
    el("p", { class: "ayuda", text: `Se muestran los de la lista de ${cc.nombre.toLowerCase()} que ya puede lanzar.` }),
    chipsClase, chipsNivel, chipsLibro, el("div", { class: "buscador" }, buscar, otras), res);
}

// ------------------------------------------------------------------ equipo

// Los cuatro grupos del equipo, como en el Manual: armas, armaduras, equipo de
// aventuras y, aparte, los objetos mágicos (también las armas y armaduras mágicas).
const GRUPOS_EQUIPO = [
  ["arma", "Armas"], ["armadura", "Armaduras y escudos"], ["aventura", "Equipo de aventuras"], ["magico", "Objetos mágicos"],
];
const SUBTIPOS_EQUIPO = {
  arma: [["simple_melee", "Sencillas cuerpo a cuerpo"], ["simple_ranged", "Sencillas a distancia"],
    ["martial_melee", "Marciales cuerpo a cuerpo"], ["martial_ranged", "Marciales a distancia"]],
  armadura: [["light", "Ligeras"], ["medium", "Intermedias"], ["heavy", "Pesadas"], ["shield", "Escudos"]],
  magico: [["common", "Comunes"], ["uncommon", "Poco comunes"], ["rare", "Raros"], ["very_rare", "Muy raros"],
    ["legendary", "Legendarios"], ["artifact", "Artefactos"]],
};
function grupoObjeto(o) {
  if (o.magico) return "magico";
  return { weapon: "arma", armor: "armadura" }[o.tipo] || "aventura";
}
function subtipoObjeto(o) {
  const g = grupoObjeto(o);
  return g === "magico" ? (o.rareza || "") : g === "aventura" ? "" : (o.categoria || "");
}
function nombreSubtipo(g, v) { return ((SUBTIPOS_EQUIPO[g] || []).find(([k]) => k === v) || [v, v || "Otros"])[1]; }

function pintarEquipo() {
  if (!S.pj) return;  // se está yendo a otra pantalla
  const p = panel("equipo");
  const b = S.pj.datos.build;
  b.equipment = b.equipment || [];
  const c = S.catalogo;
  const porSlug = new Map(c.objetos.map((o) => [o.slug, o]));
  const E = S.busqEq = S.busqEq || { grupo: "arma", sub: "", q: "" };
  const mis = el("div", { class: "mis-items" });
  const pintarMios = () => {
    mis.replaceChildren();
    if (!b.equipment.length) mis.append(el("p", { class: "ayuda", text: "Sin equipo todavía." }));
    // Un objeto repetido (dos dagas) se muestra una vez con la cantidad.
    const cuenta = new Map();
    for (const slug of b.equipment) cuenta.set(slug, (cuenta.get(slug) || 0) + 1);
    const mios = [...cuenta.keys()].map((slug) => ({ ...(porSlug.get(slug) || { slug, nombre: slug }), cantidad: cuenta.get(slug) }));
    for (const [g, titulo] of GRUPOS_EQUIPO) {
      const delGrupo = mios.filter((o) => grupoObjeto(o) === g);
      if (!delGrupo.length) continue;
      mis.append(el("h3", { class: "grupo", text: `${titulo} (${delGrupo.length})` }));
      for (const o of delGrupo) mis.append(filaMia(o));
    }
  };
  const filaMia = (o) => {
    const slug = o.slug;
    const fila = el("div", { class: "mi-item" },
      el("span", {}, o.nombre, o.cantidad > 1 ? el("b", { text: ` ×${o.cantidad}` }) : null, " ", el("small", { class: "ayuda", text: tipoObjeto(o) }),
        o.tipo === "armor" ? el("small", { class: "aviso-chico", hidden: !(S.hoja && S.hoja.member.untrained_armor),
          text: " · sin competencia: desventaja con Fuerza y Destreza, y no puede lanzar conjuros" }) : ""));
    const acciones = el("span", { style: "display:flex;gap:.6rem;align-items:center" });
    if (o.sintonia) {
      acciones.append(el("label", {},
        el("input", { type: "checkbox", checked: (b.attuned_items || []).includes(slug),
          onchange: (e) => {
            const set = new Set(b.attuned_items || []);
            if (e.target.checked) set.add(slug); else set.delete(slug);
            b.attuned_items = [...set]; cambio(true);
          } }), "sintonizado"));
    }
    acciones.append(el("button", { type: "button", class: "boton chico peligro",
      text: o.cantidad > 1 ? "Quitar uno" : "Quitar",
      onclick: () => {
        b.equipment.splice(b.equipment.lastIndexOf(slug), 1);
        if (!b.equipment.includes(slug)) b.attuned_items = (b.attuned_items || []).filter((x) => x !== slug);
        pintarMios(); pintarRes(); cambio(true);
      } }));
    fila.append(acciones);
    return fila;
  };
  const buscar = el("input", { type: "search", placeholder: "Buscar objeto… (espada, cota, poción)", value: E.q,
    oninput: (e) => { E.q = e.target.value; pintarRes(); } });
  const res = el("div", { class: "resultados altos" });
  const pintarRes = () => {
    // Al escribir se busca en todos los grupos; sin texto, en la pestaña elegida.
    const q = E.q.trim().toLowerCase();
    const lista = filtrarYOrdenar(c.objetos, q,
      (o) => q || (grupoObjeto(o) === E.grupo && (!E.sub || subtipoObjeto(o) === E.sub)), 5000);
    const orden = (SUBTIPOS_EQUIPO[E.grupo] || []).map(([k]) => k);
    const fila = (o) => el("div", { class: "resultado" },
      el("span", {}, o.nombre, " ", el("small", { text: tipoObjeto(o) })),
      el("button", { type: "button", class: "boton chico", text: b.equipment.includes(o.slug) ? "Agregar otro" : "Agregar",
        onclick: () => { b.equipment.push(o.slug); pintarMios(); pintarRes(); cambio(true); } }));
    const scroll = res.scrollTop;
    if (q) {
      res.replaceChildren(...GRUPOS_EQUIPO.flatMap(([g, titulo]) => {
        const objs = lista.filter((o) => grupoObjeto(o) === g);
        return objs.length ? [el("h3", { class: "grupo", text: `${titulo} (${objs.length})` }), ...objs.map(fila)] : [];
      }));
    } else {
      const grupos = agrupar(lista, subtipoObjeto).sort((x, y) => (orden.indexOf(x[0]) + 1 || 99) - (orden.indexOf(y[0]) + 1 || 99));
      const conTitulo = orden.length && !E.sub;
      res.replaceChildren(...grupos.flatMap(([sub, objs]) => [
        conTitulo ? el("h3", { class: "grupo", text: `${nombreSubtipo(E.grupo, sub)} (${objs.length})` }) : null,
        ...objs.map(fila)]).filter(Boolean));
    }
    res.scrollTop = scroll;
    if (!lista.length) res.append(el("p", { class: "ayuda", style: "padding:.5rem", text: "No hay resultados." }));
  };
  const elegir = (campo) => (v) => { E[campo] = v; if (campo === "grupo") E.sub = ""; res.scrollTop = 0; pintarEquipo(); };
  const subs = SUBTIPOS_EQUIPO[E.grupo];
  p.replaceChildren(
    el("div", { class: "bloque" }, el("h2", { text: "Lo que lleva" }),
      el("p", { class: "ayuda", text: "La armadura y el escudo que agregues cuentan como puestos (una armadura y un escudo como mucho). Los bonos de los objetos mágicos se aplican solos; los que piden sintonía, solo si marcás «sintonizado»." }),
      mis),
    el("div", { class: "bloque" }, el("h2", { text: "Agregar equipo" }),
      el("nav", { class: "pestanias-equipo" }, GRUPOS_EQUIPO.map(([g, t]) => el("button", {
        type: "button", class: g === E.grupo ? "activo" : "", "aria-pressed": g === E.grupo ? "true" : "false",
        text: t, onclick: () => elegir("grupo")(g) }))),
      subs ? filtroChips(E.grupo === "magico" ? "Rareza" : "Tipo", [["", "Todos"], ...subs], E.sub, elegir("sub")) : null,
      el("div", { class: "buscador" }, buscar), res));
  pintarMios();
  pintarRes();
}

const SINGULAR_EQUIPO = {
  simple_melee: "arma sencilla cuerpo a cuerpo", simple_ranged: "arma sencilla a distancia",
  martial_melee: "arma marcial cuerpo a cuerpo", martial_ranged: "arma marcial a distancia",
  light: "armadura ligera", medium: "armadura intermedia", heavy: "armadura pesada", shield: "escudo",
  common: "común", uncommon: "poco común", rare: "raro", very_rare: "muy raro", legendary: "legendario", artifact: "artefacto",
};
function tipoObjeto(o) {
  const g = grupoObjeto(o);
  let t;
  if (g === "magico") {
    const base = { weapon: "arma mágica", armor: o.categoria === "shield" ? "escudo mágico" : "armadura mágica" }[o.tipo] || "objeto mágico";
    t = o.rareza ? `${base} · ${SINGULAR_EQUIPO[o.rareza] || o.rareza}` : base;
  } else if (g === "aventura") t = "equipo de aventuras";
  else t = SINGULAR_EQUIPO[o.categoria] || (g === "arma" ? "arma" : "armadura");
  return `${t}${o.sintonia ? " · requiere sintonía" : ""}`;
}

// ------------------------------------------------------------------ notas

function pintarNotas() {
  if (!S.pj) return;  // se está yendo a otra pantalla
  const p = panel("notas");
  const d = S.pj.datos;
  p.replaceChildren(el("div", { class: "bloque" },
    el("h2", { text: "Notas" }),
    el("p", { class: "ayuda", text: "Historia, personalidad, idiomas, lo que quieras recordar." }),
    el("textarea", { value: d.notas || "", oninput: (e) => { d.notas = e.target.value; programarGuardar(); } })));
}

iniciar();
