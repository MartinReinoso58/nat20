"use strict";
// El mapa de combate de la partida. Lo dibuja el navegador, pero todo lo que
// cuenta (mover, ver, atacar, el daño) lo decide el servidor: acá solo se
// pide y se muestra lo que llega en el estado (paredes invisibles y enemigos
// fuera de la vista ni siquiera llegan).

const MP = {
  e: null,            // estado del mapa que llegó
  zoom: 36,           // píxeles por casilla
  modo: "mover",      // mover | pared | borrar | zona | poner | objetivo | area
  sel: null,          // id de la ficha elegida
  acciones: null,     // botonera de la ficha elegida
  accion: null,       // acción que se está apuntando
  pared: { tipo: "pared", desde: null },
  zona: { forma: "circulo", pies: 20, ancho: 5 },
  poner: null,        // { tipo, slug?, de?, nombre? }
  raton: null,        // casilla/punto bajo el ratón
  arrastre: null,
  img: null, imgClave: "",
  retratos: new Map(),
  monstruos: null,
  particulas: [], climaTipo: "", relampago: 0,
};

const TIPOS_PARED = [
  ["pared", "Pared", "Frena la vista y el paso. La ven todos."],
  ["invisible", "Pared invisible", "Frena la vista y el paso, pero los jugadores no la ven."],
  ["vidrio", "Vidrio", "Se ve a través, pero no se pasa."],
  ["velo", "Velo", "Se pasa, pero no se ve a través (cortina, niebla mágica)."],
  ["puerta", "Puerta", "Se abre y se cierra con un clic."],
];
const COLOR_PARED = { pared: "#3b2a1a", invisible: "#8e44ad", vidrio: "#5dade2", velo: "#7f8c8d", puerta: "#c0712b" };
const FORMAS = [["circulo", "Círculo"], ["cubo", "Cuadrado"], ["cono", "Cono"], ["linea", "Línea"]];

// ------------------------------------------------------------------ armado

function armarMapa(caja) {
  const lienzo = el("canvas", { class: "mapa-lienzo", "aria-label": "Mapa de combate" });
  const clima = el("canvas", { class: "mapa-clima", "aria-hidden": "true" });
  caja.replaceChildren(
    el("div", { class: "mapa-cabeza" },
      el("h2", { text: "Mapa" }),
      el("div", { class: "mapa-herramientas", id: "mapa-herr" }),
      el("span", { class: "mapa-zoom" },
        el("button", { type: "button", class: "boton chico sec", text: "−", "aria-label": "Alejar", onclick: () => zoom(-6) }),
        el("button", { type: "button", class: "boton chico sec", text: "+", "aria-label": "Acercar", onclick: () => zoom(6) }))),
    el("div", { class: "mapa-cuerpo" },
      el("div", { class: "mapa-marco", id: "mapa-marco" }, el("div", { class: "mapa-capas" }, lienzo, clima)),
      el("aside", { class: "mapa-lado", id: "mapa-lado" })),
    el("p", { class: "ayuda mapa-pista", id: "mapa-pista" }));
  lienzo.addEventListener("mousedown", alApretar);
  lienzo.addEventListener("mousemove", alMover);
  lienzo.addEventListener("mouseup", alSoltar);
  lienzo.addEventListener("mouseleave", () => { MP.raton = null; dibujar(); });
  lienzo.addEventListener("contextmenu", (ev) => { ev.preventDefault(); cancelar(); });
  document.addEventListener("keydown", (ev) => { if (ev.key === "Escape") cancelar(); });
  requestAnimationFrame(animarClima);
}

function zoom(d) { MP.zoom = Math.max(16, Math.min(80, MP.zoom + d)); dibujar(); }

function cancelar() {
  if (MP.modo === "pared" && MP.pared.desde) MP.pared.desde = null;
  else if (["objetivo", "area", "poner"].includes(MP.modo)) { MP.modo = "mover"; MP.accion = null; MP.poner = null; }
  pintarHerramientas(); pista(); dibujar();
}

// Llamado por sala.js con cada novedad.
function pintarMapa(estado) {
  const caja = document.getElementById("mapa");
  if (!caja || !estado.mapa) return;
  if (!caja.querySelector(".mapa-lienzo")) armarMapa(caja);
  const antes = MP.e;
  MP.e = estado.mapa;
  MP.soyMaster = estado.soy_master;
  MP.yo = estado.yo;
  MP.gente = estado.gente;
  if (MP.sel && !MP.e.fichas.some((f) => f.id === MP.sel)) { MP.sel = null; MP.acciones = null; }
  if (MP.imgClave !== MP.e.img) cargarImagen();
  // No se redibuja un campo mientras alguien escribe en él (un botón con foco sí).
  const a = document.activeElement;
  const escribe = (id) => a && /^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName) && a.type !== "radio" && a.type !== "checkbox"
    && document.getElementById(id)?.contains(a);
  if (!escribe("mapa-herr")) pintarHerramientas();
  if (!escribe("mapa-lado")) pintarLado();
  if (!antes || antes.clima.tipo !== MP.e.clima.tipo) MP.particulas = [];
  pista();
  dibujar();
}

function cargarImagen() {
  MP.imgClave = MP.e.img;
  if (!MP.e.img) { MP.img = null; return; }
  const i = new Image();
  i.onload = () => { if (MP.imgClave === MP.e.img) { MP.img = i; dibujar(); } };
  i.src = `/sala/mapa/imagen?v=${encodeURIComponent(MP.e.img)}`;
}

// ------------------------------------------------------------------ herramientas

function pintarHerramientas() {
  const h = document.getElementById("mapa-herr");
  if (!h || !MP.e) return;
  const boton = (modo, texto, titulo) => el("button", { type: "button", title: titulo,
    class: `boton chico ${MP.modo === modo ? "" : "sec"}`, text: texto,
    onclick: () => { MP.modo = modo; MP.accion = null; MP.pared.desde = null; pintarHerramientas(); pintarLado(); pista(); dibujar(); } });
  const hijos = [boton("mover", "✋ Mover", "Elegí una ficha y tocá a dónde va")];
  hijos.push(boton("zona", "◎ Marcar zona", "Marcá un área en el mapa"));
  if (MP.soyMaster) {
    hijos.push(boton("pared", "▮ Paredes", "Dibujá paredes de esquina a esquina"),
      boton("borrar", "✕ Borrar pared", "Tocá una pared para sacarla"));
  }
  const c = MP.e.combate;
  if (MP.soyMaster) {
    hijos.push(c.activo
      ? el("button", { type: "button", class: "boton chico peligro", text: "Terminar combate", onclick: hacer(() => api("DELETE", "/sala/mapa/combate")) })
      : el("button", { type: "button", class: "boton chico", text: "⚔ Empezar combate", title: "Tira la iniciativa de todas las fichas", onclick: hacer(() => api("POST", "/sala/mapa/combate")) }));
  }
  const miTurno = c.activo && MP.e.fichas.some((f) => f.id === c.turno_de && f.mia);
  if (c.activo && (MP.soyMaster || miTurno)) {
    hijos.push(el("button", { type: "button", class: "boton chico", text: "Terminar turno →", onclick: hacer(() => api("POST", "/sala/mapa/combate/turno")) }));
  }
  h.replaceChildren(...hijos);
}

function pista() {
  const p = document.getElementById("mapa-pista");
  if (!p || !MP.e) return;
  const t = {
    mover: MP.sel ? "Tocá una casilla para mover la ficha elegida, o arrastrala. Las puertas se abren tocándolas." : "Tocá una de tus fichas para elegirla y ver sus botones.",
    pared: MP.pared.desde ? "Tocá la siguiente esquina. Clic derecho o Esc para terminar la pared." : "Tocá una esquina de casilla para empezar la pared.",
    borrar: "Tocá una pared para sacarla.",
    zona: "Tocá el mapa para marcar la zona. Si tenés una ficha elegida, los conos y las líneas salen de ella.",
    poner: `Tocá la casilla donde va ${MP.poner ? MP.poner.nombre : "la ficha"}.`,
    objetivo: MP.accion ? `${MP.accion.nombre}: tocá a quién va dirigida. Esc para cancelar.` : "",
    area: MP.accion ? `${MP.accion.nombre}: tocá dónde va el área. Esc para cancelar.` : "",
  }[MP.modo] || "";
  const clima = MP.e.clima.tipo !== "despejado" ? ` · Clima: ${MP.e.clima.nombre}${MP.e.clima.vision ? `, se ve hasta ${MP.e.clima.vision} pies` : ""}.` : "";
  p.textContent = t + clima;
}

// ------------------------------------------------------------------ panel del costado

function pintarLado() {
  const lado = document.getElementById("mapa-lado");
  if (!lado || !MP.e) return;
  const partes = [];
  const c = MP.e.combate;
  if (c.activo) partes.push(ordenDeTurnos());
  const f = MP.e.fichas.find((x) => x.id === MP.sel);
  if (f) partes.push(fichaElegida(f));
  if (MP.modo === "pared" && MP.soyMaster) partes.push(opcionesPared());
  if (MP.modo === "zona") partes.push(opcionesZona());
  if (MP.soyMaster) partes.push(panelMaster());
  else if (!MP.e.fichas.some((x) => x.mia && x.tipo === "pj")) partes.push(ponerMiPersonaje());
  lado.replaceChildren(...partes);
}

function ordenDeTurnos() {
  const c = MP.e.combate;
  const porId = new Map(MP.e.fichas.map((f) => [f.id, f]));
  return el("section", { class: "mapa-bloque" }, el("h3", { text: `Ronda ${c.ronda}` }),
    el("ol", { class: "orden-turnos" }, c.orden.map((id) => {
      const f = porId.get(id);
      return el("li", { class: id === c.turno_de ? "ahora" : "" }, el("button", { type: "button", class: "enlace",
        text: f ? f.nombre : "?", onclick: () => elegir(id) }));
    })));
}

function fichaElegida(f) {
  const caja = el("section", { class: "mapa-bloque" }, el("h3", { text: f.nombre }));
  const datos = [];
  if (f.pg !== null) datos.push(`PG ${f.pg}/${f.pg_max}`, `CA ${f.ca}`);
  else datos.push(f.salud);
  datos.push(`Velocidad ${f.vel} pies${f.corre ? " (corre)" : ""}`);
  if (MP.e.combate.activo && f.mia) datos.push(`Movió ${f.movido} pies`);
  caja.append(el("p", { class: "ayuda", text: datos.join(" · ") }));
  if (f.estados) caja.append(el("p", {}, el("b", { text: f.estados })));
  if (f.mia) {
    const fila = el("div", { class: "fila" });
    if (MP.e.combate.activo) fila.append(el("button", { type: "button", class: "boton chico sec", text: "Carrera", title: "Duplica tu movimiento en este turno", onclick: hacer(() => api("POST", `/sala/mapa/fichas/${f.id}/correr`)) }));
    fila.append(el("input", { type: "text", maxlength: 120, value: f.estados, placeholder: "Estados (derribado…)", "aria-label": "Estados",
      onchange: hacer((ev) => api("PATCH", `/sala/mapa/fichas/${f.id}`, { estados: ev.target.value })) }));
    caja.append(fila);
    caja.append(botonera(f));
  }
  if (MP.soyMaster) {
    const num = (campo, max) => el("input", { type: "number", min: 0, max, value: f[campo] ?? 0, "aria-label": campo.toUpperCase(),
      onchange: hacer((ev) => api("PATCH", `/sala/mapa/fichas/${f.id}`, { [campo]: Math.max(0, Math.trunc(Number(ev.target.value)) || 0) })) });
    caja.append(el("div", { class: "fila" },
      el("label", {}, "PG ", num("pg", f.pg_max || 9999)),
      f.tipo !== "pj" ? el("label", {}, "CA ", num("ca", 40)) : null,
      el("label", {}, el("input", { type: "checkbox", checked: f.oculto, onchange: hacer((ev) => api("PATCH", `/sala/mapa/fichas/${f.id}`, { oculto: ev.target.checked })) }), " Oculta"),
      el("button", { type: "button", class: "boton chico peligro", text: "Sacar del mapa", onclick: hacer(async () => { await api("DELETE", `/sala/mapa/fichas/${f.id}`); MP.sel = null; }) })));
  }
  return caja;
}

function botonera(f) {
  const caja = el("div", { class: "botonera" });
  if (!MP.acciones || MP.acciones.fid !== f.id) {
    caja.append(el("p", { class: "ayuda", text: "Cargando botones…" }));
    api("GET", `/sala/mapa/fichas/${f.id}/acciones`).then((r) => {
      MP.acciones = { fid: f.id, lista: r.acciones };
      if (MP.sel === f.id) pintarLado();
    }).catch((e) => aviso(e.message));
    return caja;
  }
  const lista = MP.acciones.lista;
  if (!lista.length) { caja.append(el("p", { class: "ayuda", text: "No tiene ataques ni conjuros que se usen en el mapa." })); return caja; }
  const grupos = new Map();
  for (const a of lista) { if (!grupos.has(a.grupo)) grupos.set(a.grupo, []); grupos.get(a.grupo).push(a); }
  for (const [g, acciones] of grupos) {
    caja.append(el("h4", { text: g }), el("div", { class: "botones-accion" }, acciones.map((a) => el("button", {
      type: "button", class: `boton-accion${MP.accion && MP.accion.id === a.id ? " activo" : ""}`, title: describir(a),
      onclick: () => apuntar(a),
    }, el("b", { text: a.nombre }), el("small", { text: resumen(a) })))));
  }
  return caja;
}

function resumen(a) {
  const p = [];
  if (a.tipo === "ataque") p.push(`${a.bono >= 0 ? "+" : ""}${a.bono} para pegar`);
  if (a.tipo === "salvacion") p.push(`CD ${a.cd}`);
  if (a.danio) p.push(a.tipo === "cura" ? `cura ${a.danio}` : a.danio);
  if (a.area) p.push(`${({ circulo: "círculo", cubo: "cubo", cono: "cono", linea: "línea" })[a.area.forma]} de ${a.area.pies} pies`);
  else if (a.alcance) p.push(`${a.alcance} pies`);
  return p.join(" · ");
}

function describir(a) {
  const CAR = { str: "Fuerza", dex: "Destreza", con: "Constitución", int: "Inteligencia", wis: "Sabiduría", cha: "Carisma" };
  if (a.tipo === "ataque") return `Tira 1d20${a.bono >= 0 ? "+" : ""}${a.bono} contra la CA; si pega, ${a.danio} de daño ${a.tipo_danio || ""}.`;
  if (a.tipo === "salvacion") return `Cada blanco tira salvación de ${CAR[a.salvacion] || a.salvacion} contra CD ${a.cd}${a.danio ? `; ${a.danio} de daño ${a.tipo_danio || ""}${a.mitad ? ", la mitad si se salva" : ""}` : ""}.`;
  if (a.tipo === "cura") return `Cura ${a.danio}.`;
  return `${a.danio} de daño ${a.tipo_danio || ""}, sin tirada.`;
}

function apuntar(a) {
  MP.accion = a;
  MP.modo = a.area ? "area" : "objetivo";
  pintarHerramientas(); pintarLado(); pista(); dibujar();
}

function opcionesPared() {
  return el("section", { class: "mapa-bloque" }, el("h3", { text: "Tipo de pared" }),
    ...TIPOS_PARED.map(([k, t, d]) => el("label", { class: "opcion-radio" },
      el("input", { type: "radio", name: "tipo-pared", checked: MP.pared.tipo === k, onchange: () => { MP.pared.tipo = k; } }),
      el("span", { class: "muestra", style: `background:${COLOR_PARED[k]}` }), el("span", {}, el("b", { text: t }), el("small", { text: ` ${d}` })))),
    el("button", { type: "button", class: "boton chico peligro", text: "Borrar todas las paredes", onclick: hacer(async () => {
      if (confirm("¿Borrar todas las paredes del mapa?")) await api("DELETE", "/sala/mapa/paredes");
    }) }));
}

function opcionesZona() {
  const z = MP.zona;
  const mias = MP.e.zonas.filter((x) => x.mia);
  return el("section", { class: "mapa-bloque" }, el("h3", { text: "Marcar zona" }),
    el("div", { class: "fila" },
      el("select", { "aria-label": "Forma", onchange: (ev) => { z.forma = ev.target.value; dibujar(); } },
        FORMAS.map(([k, t]) => el("option", { value: k, text: t, selected: z.forma === k }))),
      el("label", {}, "Tamaño ", el("input", { type: "number", min: 5, max: 500, step: 5, value: z.pies, onchange: (ev) => { z.pies = Math.max(5, Number(ev.target.value) || 5); dibujar(); } }), " pies")),
    mias.length ? el("div", {}, el("h4", { text: "Marcas puestas" }), ...mias.map((x) => el("div", { class: "fila" },
      el("span", { text: `${x.nombre || ({ circulo: "Círculo", cubo: "Cuadrado", cono: "Cono", linea: "Línea" })[x.forma]} (${x.pies} pies)` }),
      el("button", { type: "button", class: "boton chico sec", text: "Borrar", onclick: hacer(() => api("DELETE", `/sala/mapa/zonas/${x.id}`)) })))) : null);
}

function ponerMiPersonaje() {
  const yo = (MP.gente || []).find((g) => g.uid === MP.yo);
  if (!yo || !yo.personaje || !yo.personaje.listo) return el("section", { class: "mapa-bloque" }, el("p", { class: "ayuda", text: "Elegí tu personaje en «Mi personaje» para ponerlo en el mapa." }));
  return el("section", { class: "mapa-bloque" }, el("button", { type: "button", class: "boton chico", text: `Poner a ${yo.personaje.nombre} en el mapa`,
    onclick: () => { MP.poner = { tipo: "pj", de: MP.yo, nombre: yo.personaje.nombre }; MP.modo = "poner"; pintarHerramientas(); pista(); } }));
}

function panelMaster() {
  const e = MP.e;
  const caja = el("section", { class: "mapa-bloque" }, el("h3", { text: "Máster" }));
  // Poner fichas
  const enMapa = new Set(e.fichas.filter((f) => f.tipo === "pj").map((f) => f.de));
  const pjs = (MP.gente || []).filter((g) => g.personaje && g.personaje.listo && !enMapa.has(g.uid));
  const buscar = el("input", { type: "search", placeholder: "Buscar monstruo (goblin, lobo…)", "aria-label": "Buscar monstruo" });
  const res = el("div", { class: "mapa-res" });
  const pintarRes = () => {
    const q = buscar.value.trim().toLowerCase();
    if (!q || !MP.monstruos) { res.replaceChildren(); return; }
    const sin = (t) => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
    res.replaceChildren(...MP.monstruos.filter((m) => sin(m.nombre).includes(sin(q))).slice(0, 12).map((m) => el("button", { type: "button", class: "enlace",
      text: `${m.nombre} (VD ${m.vd})`, onclick: () => { MP.poner = { tipo: "monstruo", slug: m.slug, nombre: m.nombre }; MP.modo = "poner"; pintarHerramientas(); pista(); } })));
  };
  buscar.addEventListener("input", async () => {
    if (!MP.monstruos) { try { MP.monstruos = (await api("GET", "/v1/interfaz/compendio")).monstruos; } catch (err) { aviso(err.message); } }
    pintarRes();
  });
  caja.append(el("h4", { text: "Poner fichas" }),
    pjs.length ? el("div", { class: "fila" }, pjs.map((g) => el("button", { type: "button", class: "boton chico sec", text: `+ ${g.personaje.nombre}`,
      onclick: () => { MP.poner = { tipo: "pj", de: g.uid, nombre: g.personaje.nombre }; MP.modo = "poner"; pintarHerramientas(); pista(); } }))) : "",
    buscar, res,
    el("button", { type: "button", class: "boton chico sec", text: "+ Otra ficha (objeto, PNJ…)", onclick: () => {
      const nombre = prompt("Nombre de la ficha:", "PNJ"); if (!nombre) return;
      MP.poner = { tipo: "otro", nombre }; MP.modo = "poner"; pintarHerramientas(); pista();
    } }));
  // Clima
  caja.append(el("h4", { text: "Clima" }), el("div", { class: "fila" },
    el("select", { "aria-label": "Clima", onchange: hacer((ev) => api("PUT", "/sala/mapa/clima", { tipo: ev.target.value })) },
      Object.entries(CLIMAS_ES).map(([k, t]) => el("option", { value: k, text: t, selected: e.clima.tipo === k }))),
    el("label", { title: "0 = sin límite" }, "Se ve hasta ", el("input", { type: "number", min: 0, max: 1000, step: 5, value: e.clima.vision,
      onchange: hacer((ev) => api("PUT", "/sala/mapa/clima", { tipo: e.clima.tipo, vision: Math.max(0, Number(ev.target.value) || 0) })) }), " pies")));
  // Imagen y tamaño
  const archivo = el("input", { type: "file", accept: "image/png,image/jpeg,image/webp", hidden: true, onchange: hacer(async (ev) => {
    const f = ev.target.files[0]; if (!f) return;
    aviso("Subiendo el mapa…");
    const { url, ancho, alto } = await achicarMapa(f);
    await api("PUT", "/sala/mapa/imagen", { imagen: url });
    // Las casillas de alto siguen la forma del dibujo, para que no se estire.
    const filas = Math.max(5, Math.min(80, Math.round(e.cols * alto / ancho)));
    if (filas !== e.filas) await api("PATCH", "/sala/mapa", { filas });
    aviso("Mapa cargado. Ajustá las casillas para que coincidan con la cuadrícula del dibujo.");
  }) });
  const lado = (campo) => el("input", { type: "number", min: 5, max: 80, value: e[campo], "aria-label": campo,
    onchange: hacer((ev) => api("PATCH", "/sala/mapa", { [campo]: Math.max(5, Math.min(80, Number(ev.target.value) || 5)) })) });
  caja.append(el("h4", { text: "Mapa" }), el("div", { class: "fila" },
    el("button", { type: "button", class: "boton chico", text: e.img ? "Cambiar imagen" : "Subir imagen", onclick: () => archivo.click() }), archivo,
    e.img ? el("button", { type: "button", class: "boton chico sec", text: "Sacar imagen", onclick: hacer(() => api("PATCH", "/sala/mapa", { quitar_imagen: true })) }) : ""),
  el("div", { class: "fila" }, el("label", {}, "Casillas de ancho ", lado("cols")), el("label", {}, "de alto ", lado("filas"))));
  return caja;
}

const CLIMAS_ES = { despejado: "Despejado", nublado: "Nublado", lluvia: "Lluvia", tormenta: "Tormenta", granizo: "Granizo", nieve: "Nieve", ceniza: "Lluvia de ceniza", niebla: "Niebla" };

// Achica la imagen antes de subirla (hasta 2400 px de lado, JPEG).
function achicarMapa(archivo) {
  return new Promise((ok, mal) => {
    const lector = new FileReader();
    lector.onerror = () => mal(new Error("No pude leer la imagen."));
    lector.onload = () => {
      const i = new Image();
      i.onerror = () => mal(new Error("Esa imagen no se puede abrir."));
      i.onload = () => {
        const esc = Math.min(1, 2400 / Math.max(i.width, i.height));
        const c = document.createElement("canvas");
        c.width = Math.round(i.width * esc); c.height = Math.round(i.height * esc);
        c.getContext("2d").drawImage(i, 0, 0, c.width, c.height);
        let calidad = 0.85, url = c.toDataURL("image/jpeg", calidad);
        while (url.length > 3_000_000 && calidad > 0.4) { calidad -= 0.1; url = c.toDataURL("image/jpeg", calidad); }
        ok({ url, ancho: c.width, alto: c.height });
      };
      i.src = lector.result;
    };
    lector.readAsDataURL(archivo);
  });
}

// ------------------------------------------------------------------ ratón

function punto(ev) {
  const r = ev.target.getBoundingClientRect();
  const x = (ev.clientX - r.left) / MP.zoom, y = (ev.clientY - r.top) / MP.zoom;
  return { x, y, cx: Math.floor(x), cy: Math.floor(y), ex: Math.round(x), ey: Math.round(y) };
}

function fichaEn(cx, cy) {
  // La de arriba primero (la última dibujada).
  return [...MP.e.fichas].reverse().find((f) => cx >= f.x && cx < f.x + f.tam && cy >= f.y && cy < f.y + f.tam);
}

function paredCerca(p, tipo) {
  let mejor = null, dist = 0.35;
  for (const w of MP.e.paredes) {
    if (tipo && w.tipo !== tipo) continue;
    const d = distSegmento(p.x, p.y, w.x1, w.y1, w.x2, w.y2);
    if (d < dist) { dist = d; mejor = w; }
  }
  return mejor;
}

function distSegmento(px, py, x1, y1, x2, y2) {
  const dx = x2 - x1, dy = y2 - y1, l = dx * dx + dy * dy;
  const t = l ? Math.max(0, Math.min(1, ((px - x1) * dx + (py - y1) * dy) / l)) : 0;
  return Math.hypot(px - (x1 + t * dx), py - (y1 + t * dy));
}

function alApretar(ev) {
  if (!MP.e || ev.button !== 0) return;
  const p = punto(ev);
  if (MP.modo === "mover") {
    const f = fichaEn(p.cx, p.cy);
    if (f && f.mia) MP.arrastre = { fid: f.id, x0: p.cx, y0: p.cy, movio: false };
  }
}

function alMover(ev) {
  if (!MP.e) return;
  MP.raton = punto(ev);
  if (MP.arrastre && (MP.raton.cx !== MP.arrastre.x0 || MP.raton.cy !== MP.arrastre.y0)) MP.arrastre.movio = true;
  dibujar();
}

const alSoltar = hacer(async (ev) => {
  if (!MP.e || ev.button !== 0) return;
  const p = punto(ev);
  const arr = MP.arrastre; MP.arrastre = null;
  if (arr && arr.movio) { await moverA(arr.fid, p); return; }
  const f = fichaEn(p.cx, p.cy);
  switch (MP.modo) {
    case "mover": {
      const puerta = paredCerca(p, "puerta");
      if (puerta && !f) { await api("POST", `/sala/mapa/puertas/${puerta.id}`); return; }
      if (f) { elegir(f.id); return; }
      const sel = MP.e.fichas.find((x) => x.id === MP.sel);
      if (sel && sel.mia) await moverA(sel.id, p);
      return;
    }
    case "pared": {
      const esq = { x: p.ex, y: p.ey };
      if (!MP.pared.desde) { MP.pared.desde = esq; pista(); dibujar(); return; }
      if (esq.x === MP.pared.desde.x && esq.y === MP.pared.desde.y) return;
      await api("POST", "/sala/mapa/paredes", { tipo: MP.pared.tipo, x1: MP.pared.desde.x, y1: MP.pared.desde.y, x2: esq.x, y2: esq.y });
      MP.pared.desde = esq;  // sigue desde la última esquina
      return;
    }
    case "borrar": {
      const w = paredCerca(p);
      if (w) await api("DELETE", `/sala/mapa/paredes/${w.id}`);
      return;
    }
    case "zona": {
      const sel = MP.e.fichas.find((x) => x.id === MP.sel && x.mia);
      const o = sel ? centroFicha(sel) : { x: p.x, y: p.y };
      await api("POST", "/sala/mapa/zonas", { forma: MP.zona.forma, ox: o.x, oy: o.y, dx: medio(p.x), dy: medio(p.y), pies: MP.zona.pies, ancho: MP.zona.ancho, por: sel ? sel.id : "" });
      return;
    }
    case "poner": {
      const datos = { ...MP.poner, x: p.cx, y: p.cy };
      delete datos.nombre;
      if (MP.poner.tipo === "otro") datos.nombre = MP.poner.nombre;
      const r = await api("POST", "/sala/mapa/fichas", datos);
      MP.modo = "mover"; MP.poner = null; MP.sel = r.id; MP.acciones = null;
      pintarHerramientas(); pista();
      return;
    }
    case "objetivo": {
      if (!f) return;
      await actuar({ objetivos: [f.id] });
      return;
    }
    case "area": {
      await actuar({ punto: { x: medio(p.x), y: medio(p.y) } });
      return;
    }
    default:
  }
});

// Las áreas se apoyan en medias casillas (centro o esquina), como en la mesa.
function medio(v) { return Math.round(v * 2) / 2; }

async function moverA(fid, p) {
  const f = MP.e.fichas.find((x) => x.id === fid);
  if (!f || (f.x === p.cx && f.y === p.cy)) return;
  const r = await api("PATCH", `/sala/mapa/fichas/${fid}`, { x: p.cx, y: p.cy });
  if (r && r.pies) aviso(`${f.nombre} se movió ${r.pies} pies.`);
}

async function actuar(cuerpo) {
  const a = MP.accion, fid = MP.sel;
  MP.modo = "mover"; MP.accion = null;
  pintarHerramientas(); pista();
  const r = await api("POST", `/sala/mapa/fichas/${fid}/actuar`, { accion: a.id, ...cuerpo });
  aviso([r.texto, ...r.lineas].join(" "));
}

function elegir(id) {
  if (MP.sel !== id) MP.acciones = null;
  MP.sel = id;
  pintarLado(); pista(); dibujar();
}

// ------------------------------------------------------------------ dibujo

function centroFicha(f) { return { x: f.x + f.tam / 2, y: f.y + f.tam / 2 }; }

// Las mismas cuentas que el servidor (mapa.area), para mostrar el área antes de tirar.
function celdasArea(forma, o, d, tam, ancho) {
  const out = [];
  const dx = d.x - o.x, dy = d.y - o.y, largo = Math.hypot(dx, dy) || 1, ux = dx / largo, uy = dy / largo;
  const medioCono = Math.atan(0.5);
  for (let y = 0; y < MP.e.filas; y++) for (let x = 0; x < MP.e.cols; x++) {
    const cx = x + 0.5, cy = y + 0.5;
    let dentro;
    if (forma === "circulo") dentro = Math.hypot(cx - d.x, cy - d.y) <= tam + 1e-9;
    else if (forma === "cubo") dentro = Math.abs(cx - d.x) <= tam / 2 + 1e-9 && Math.abs(cy - d.y) <= tam / 2 + 1e-9;
    else {
      const vx = cx - o.x, vy = cy - o.y, t = vx * ux + vy * uy, lado = Math.abs(vx * uy - vy * ux);
      if (forma === "cono") { const dd = Math.hypot(vx, vy); dentro = dd > 0.5 && dd <= tam + 0.5 && Math.atan2(lado, t) <= medioCono + 0.02; }
      else dentro = t > 0 && t <= tam + 1e-9 && lado <= Math.max(ancho, 1) / 2 + 1e-9;
    }
    if (dentro) out.push([x, y]);
  }
  return out;
}

function dibujar() {
  const c = document.querySelector(".mapa-lienzo");
  if (!c || !MP.e) return;
  const e = MP.e, z = MP.zoom;
  const w = e.cols * z, h = e.filas * z;
  const dpr = window.devicePixelRatio || 1;
  for (const lienzo of [c, document.querySelector(".mapa-clima")]) {
    if (lienzo.width !== Math.round(w * dpr) || lienzo.height !== Math.round(h * dpr)) {
      lienzo.width = Math.round(w * dpr); lienzo.height = Math.round(h * dpr);
      lienzo.style.width = `${w}px`; lienzo.style.height = `${h}px`;
    }
  }
  const g = c.getContext("2d");
  g.setTransform(dpr, 0, 0, dpr, 0, 0);
  g.clearRect(0, 0, w, h);
  // Fondo
  if (MP.img) g.drawImage(MP.img, 0, 0, w, h);
  else { g.fillStyle = "#efe6d2"; g.fillRect(0, 0, w, h); }
  if (["nublado", "tormenta", "ceniza"].includes(e.clima.tipo)) { g.fillStyle = e.clima.tipo === "ceniza" ? "rgba(90,80,70,.25)" : "rgba(60,70,90,.18)"; g.fillRect(0, 0, w, h); }
  // Cuadrícula
  g.strokeStyle = "rgba(60,40,20,.22)"; g.lineWidth = 1;
  g.beginPath();
  for (let x = 0; x <= e.cols; x++) { g.moveTo(x * z + 0.5, 0); g.lineTo(x * z + 0.5, h); }
  for (let y = 0; y <= e.filas; y++) { g.moveTo(0, y * z + 0.5); g.lineTo(w, y * z + 0.5); }
  g.stroke();
  // Zonas
  for (const zona of e.zonas) pintarCeldas(g, zona.celdas, zona.color || "#d9822b", 0.28);
  // Vista previa del área o de la zona
  previa(g);
  // Alcance de la acción elegida
  const sel = e.fichas.find((f) => f.id === MP.sel);
  if (sel && MP.accion && MP.accion.alcance && !(MP.accion.area && ["cono", "linea"].includes(MP.accion.area.forma))) {
    const r = (MP.accion.alcance / e.pies + sel.tam / 2) * z, cc = centroFicha(sel);
    g.setLineDash([6, 5]); g.strokeStyle = "rgba(180,40,40,.7)"; g.lineWidth = 2;
    g.beginPath(); g.arc(cc.x * z, cc.y * z, r, 0, Math.PI * 2); g.stroke(); g.setLineDash([]);
  }
  // Paredes
  for (const p of e.paredes) pintarPared(g, p);
  if (MP.modo === "pared" && MP.pared.desde && MP.raton) {
    g.strokeStyle = COLOR_PARED[MP.pared.tipo]; g.lineWidth = 4; g.setLineDash([8, 6]);
    g.beginPath(); g.moveTo(MP.pared.desde.x * z, MP.pared.desde.y * z); g.lineTo(MP.raton.ex * z, MP.raton.ey * z); g.stroke(); g.setLineDash([]);
  }
  if (MP.modo === "pared" && MP.raton) { g.fillStyle = "#b33a3a"; g.beginPath(); g.arc(MP.raton.ex * z, MP.raton.ey * z, 4, 0, Math.PI * 2); g.fill(); }
  // Niebla de guerra: lo que tus fichas no ven
  if (e.vision) {
    g.fillStyle = "rgba(15,12,10,.78)";
    for (let y = 0; y < e.filas; y++) for (let x = 0; x < e.cols; x++) if (e.vision[y * e.cols + x] === "0") g.fillRect(x * z, y * z, z + 0.5, z + 0.5);
  }
  // Fichas
  for (const f of e.fichas) pintarFicha(g, f);
  // Arrastre
  if (MP.arrastre && MP.arrastre.movio && MP.raton) {
    const f = e.fichas.find((x) => x.id === MP.arrastre.fid);
    if (f) {
      const pies = Math.max(Math.abs(MP.raton.cx - f.x), Math.abs(MP.raton.cy - f.y)) * e.pies;
      g.globalAlpha = 0.55; pintarFicha(g, { ...f, x: MP.raton.cx, y: MP.raton.cy }); g.globalAlpha = 1;
      etiqueta(g, `${pies} pies`, (MP.raton.cx + 0.5) * z, MP.raton.cy * z - 4);
    }
  }
}

function pintarCeldas(g, celdas, color, alfa) {
  const z = MP.zoom;
  g.fillStyle = color; g.globalAlpha = alfa;
  for (const [x, y] of celdas) g.fillRect(x * z, y * z, z, z);
  g.globalAlpha = 1;
}

function previa(g) {
  if (!MP.raton) return;
  const sel = MP.e.fichas.find((f) => f.id === MP.sel);
  let forma, pies, ancho = 5;
  if (MP.modo === "area" && MP.accion && MP.accion.area) ({ forma, pies } = MP.accion.area), (ancho = MP.accion.area.ancho || 5);
  else if (MP.modo === "zona") ({ forma, pies, ancho } = MP.zona);
  else return;
  const d = { x: medio(MP.raton.x), y: medio(MP.raton.y) };
  const o = sel && (MP.modo === "area" || sel.mia) ? centroFicha(sel) : d;
  const celdas = celdasArea(forma, o, d, pies / MP.e.pies, ancho / MP.e.pies);
  pintarCeldas(g, celdas, "#e67e22", 0.38);
  g.fillStyle = "#b33a3a"; g.beginPath(); g.arc(d.x * MP.zoom, d.y * MP.zoom, 4, 0, Math.PI * 2); g.fill();
}

function pintarPared(g, p) {
  const z = MP.zoom;
  g.strokeStyle = COLOR_PARED[p.tipo] || "#333";
  g.lineWidth = p.tipo === "puerta" ? 6 : 4;
  g.lineCap = "round";
  if (p.tipo === "invisible") g.setLineDash([4, 6]);
  if (p.tipo === "velo") g.setLineDash([2, 4]);
  if (p.tipo === "vidrio") g.globalAlpha = 0.8;
  g.beginPath();
  if (p.tipo === "puerta" && p.abierta) {
    // Abierta: solo las bisagras.
    const dx = (p.x2 - p.x1) * 0.15, dy = (p.y2 - p.y1) * 0.15;
    g.moveTo(p.x1 * z, p.y1 * z); g.lineTo((p.x1 + dx) * z, (p.y1 + dy) * z);
    g.moveTo(p.x2 * z, p.y2 * z); g.lineTo((p.x2 - dx) * z, (p.y2 - dy) * z);
  } else { g.moveTo(p.x1 * z, p.y1 * z); g.lineTo(p.x2 * z, p.y2 * z); }
  g.stroke();
  g.setLineDash([]); g.globalAlpha = 1;
}

function pintarFicha(g, f) {
  const z = MP.zoom, t = f.tam * z, x = f.x * z, y = f.y * z, r = t / 2 - 3;
  const cx = x + t / 2, cy = y + t / 2;
  const turno = MP.e.combate.turno_de === f.id;
  g.save();
  if (f.oculto) g.globalAlpha *= 0.5;
  g.beginPath(); g.arc(cx, cy, r, 0, Math.PI * 2);
  g.fillStyle = f.color || "#555"; g.fill();
  const img = f.retrato ? retrato(f) : null;
  if (img) { g.save(); g.beginPath(); g.arc(cx, cy, r - 2, 0, Math.PI * 2); g.clip(); g.drawImage(img, cx - r, cy - r, r * 2, r * 2); g.restore(); }
  else {
    g.fillStyle = "#fff"; g.font = `bold ${Math.max(10, r * 0.8)}px system-ui, sans-serif`; g.textAlign = "center"; g.textBaseline = "middle";
    g.fillText(iniciales(f.nombre), cx, cy + 1);
  }
  g.lineWidth = turno ? 4 : 2;
  g.strokeStyle = turno ? "#f1c40f" : MP.sel === f.id ? "#fff" : "rgba(0,0,0,.6)";
  g.beginPath(); g.arc(cx, cy, r, 0, Math.PI * 2); g.stroke();
  if (MP.sel === f.id) { g.setLineDash([4, 3]); g.strokeStyle = "#222"; g.beginPath(); g.arc(cx, cy, r + 3, 0, Math.PI * 2); g.stroke(); g.setLineDash([]); }
  // Barra de vida
  const pct = f.pg !== null && f.pg_max ? f.pg / f.pg_max : { "Sin heridas": 1, Herido: 0.66, "Muy herido": 0.3, Caído: 0 }[f.salud] ?? 1;
  g.fillStyle = "rgba(0,0,0,.55)"; g.fillRect(x + 3, y + t - 6, t - 6, 4);
  g.fillStyle = pct > 0.5 ? "#3c9a4c" : pct > 0.25 ? "#d4a017" : "#c0392b"; g.fillRect(x + 3, y + t - 6, (t - 6) * Math.max(0, pct), 4);
  if (f.salud === "Caído") { g.strokeStyle = "#c0392b"; g.lineWidth = 3; g.beginPath(); g.moveTo(x + 6, y + 6); g.lineTo(x + t - 6, y + t - 6); g.moveTo(x + t - 6, y + 6); g.lineTo(x + 6, y + t - 6); g.stroke(); }
  g.restore();
  if (z >= 28 || MP.sel === f.id) etiqueta(g, f.nombre, cx, y + t + 11);
}

function etiqueta(g, texto, x, y) {
  g.font = "600 11px system-ui, sans-serif"; g.textAlign = "center"; g.textBaseline = "middle";
  const w = g.measureText(texto).width + 8;
  g.fillStyle = "rgba(255,250,240,.9)"; g.fillRect(x - w / 2, y - 7, w, 14);
  g.fillStyle = "#2b2118"; g.fillText(texto, x, y);
}

function iniciales(n) { return n.split(/\s+/).filter(Boolean).slice(0, 2).map((p) => p[0]).join("").toUpperCase(); }

function retrato(f) {
  const clave = `${f.de}:${f.retrato}`;
  if (!MP.retratos.has(clave)) {
    const i = new Image();
    i.onload = () => dibujar();
    i.src = `/sala/retrato/${encodeURIComponent(f.de)}?v=${encodeURIComponent(f.retrato)}`;
    MP.retratos.set(clave, i);
  }
  const i = MP.retratos.get(clave);
  return i.complete && i.naturalWidth ? i : null;
}

// ------------------------------------------------------------------ clima animado

function animarClima(t) {
  requestAnimationFrame(animarClima);
  const c = document.querySelector(".mapa-clima");
  if (!c || !MP.e) return;
  const tipo = MP.e.clima.tipo;
  const g = c.getContext("2d");
  const w = c.width, h = c.height;
  g.clearRect(0, 0, w, h);
  if (tipo === "despejado" || tipo === "nublado") return;
  const conf = {
    lluvia: { n: 160, vy: 14, vx: 2, largo: 14, color: "rgba(170,190,230,.55)", grueso: 1.2 },
    tormenta: { n: 260, vy: 18, vx: 5, largo: 18, color: "rgba(170,190,230,.6)", grueso: 1.4 },
    granizo: { n: 110, vy: 11, vx: 1, largo: 0, color: "rgba(240,245,255,.9)", grueso: 3 },
    nieve: { n: 140, vy: 1.4, vx: 0.6, largo: 0, color: "rgba(255,255,255,.9)", grueso: 2.4 },
    ceniza: { n: 140, vy: 0.9, vx: 0.4, largo: 0, color: "rgba(80,75,70,.75)", grueso: 2.2 },
    niebla: { n: 0 },
  }[tipo];
  if (!conf) return;
  if (tipo === "niebla") {
    const fase = t / 4000;
    for (let i = 0; i < 6; i++) {
      const x = ((Math.sin(fase + i) + 1) / 2) * w, y = ((Math.cos(fase * 0.7 + i * 1.7) + 1) / 2) * h;
      const grad = g.createRadialGradient(x, y, 0, x, y, Math.max(w, h) / 2.5);
      grad.addColorStop(0, "rgba(230,230,230,.35)"); grad.addColorStop(1, "rgba(230,230,230,0)");
      g.fillStyle = grad; g.fillRect(0, 0, w, h);
    }
    return;
  }
  const n = Math.round(conf.n * Math.min(2, (w * h) / (1200 * 800)));
  while (MP.particulas.length < n) MP.particulas.push({ x: Math.random() * w, y: Math.random() * h, s: 0.6 + Math.random() * 0.8 });
  MP.particulas.length = n;
  g.strokeStyle = g.fillStyle = conf.color; g.lineWidth = conf.grueso;
  for (const p of MP.particulas) {
    p.y += conf.vy * p.s; p.x += conf.vx * p.s + (tipo === "nieve" || tipo === "ceniza" ? Math.sin((t / 600) + p.s * 10) * 0.5 : 0);
    if (p.y > h) { p.y = -10; p.x = Math.random() * w; }
    if (p.x > w) p.x = 0;
    if (conf.largo) { g.beginPath(); g.moveTo(p.x, p.y); g.lineTo(p.x - conf.vx, p.y - conf.largo * p.s); g.stroke(); }
    else { g.beginPath(); g.arc(p.x, p.y, conf.grueso * p.s, 0, Math.PI * 2); g.fill(); }
  }
  if (tipo === "tormenta") {
    if (MP.relampago <= 0 && Math.random() < 0.004) MP.relampago = 8;
    if (MP.relampago > 0) { g.fillStyle = `rgba(255,255,255,${MP.relampago / 20})`; g.fillRect(0, 0, w, h); MP.relampago--; }
  }
}
