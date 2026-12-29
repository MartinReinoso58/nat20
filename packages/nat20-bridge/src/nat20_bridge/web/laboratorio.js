"use strict";
// Laboratorio de pruebas: armar un grupo con los personajes guardados, elegir
// enemigos y, o pelear turno a turno a la vista, o simular muchas veces y ver
// estadísticas. Todo lo resuelve el motor (/v1/laboratorio/...).

const L = {
  grupo: new Set(),     // ids de personajes elegidos
  enemigos: [],         // [{slug, nombre, cantidad, vd}]
  monstruos: null,      // catálogo de monstruos de la edición
  combate: null,        // id del combate a la vista
  log: [],
  datos: new Map(),     // id → personaje guardado completo
  edicion: null,
};

async function vistaLaboratorio() {
  if (!(await salirDelPersonaje())) return;
  S.pj = null;
  if (L.edicion !== S.modos.edicion) {
    L.monstruos = null; L.enemigos = []; L.grupo.clear(); L.edicion = S.modos.edicion;
  }
  const vista = document.getElementById("vista");
  vista.replaceChildren(el("section", { class: "laboratorio" },
    el("div", { class: "bienvenida" }, el("h1", { text: "Laboratorio de pruebas" }),
      el("p", { text: "Elegí tu grupo y los enemigos. Podés pelear turno a turno o simular el mismo combate muchas veces para ver qué tan seguido ganan." })),
    el("div", { class: "lab-grilla" },
      el("div", { class: "bloque lab-grupo" }, el("h2", { text: "Grupo" }), el("div", { class: "lab-lista-grupo" }, el("p", { class: "ayuda", text: "Cargando…" }))),
      el("div", { class: "bloque lab-enemigos" }, el("h2", { text: "Enemigos" }), el("div", { class: "lab-enemigos-cont" }))),
    el("div", { class: "bloque lab-acciones" },
      el("p", { class: "lab-dificultad ayuda" }),
      el("div", { class: "campos" },
        el("label", { class: "campo" }, "Simulaciones", el("input", { type: "number", min: 1, max: 500, value: 100, class: "lab-veces" })),
        el("label", { class: "campo" }, "Rondas como máximo", el("input", { type: "number", min: 1, max: 30, value: 15, class: "lab-rondas" }))),
      el("div", { class: "acciones" },
        el("button", { type: "button", class: "boton", text: "Combate a la vista", onclick: empezarCombate }),
        el("button", { type: "button", class: "boton sec", text: "Simular", onclick: simularLab })),
      el("p", { class: "error-motor lab-error", hidden: true })),
    el("div", { class: "lab-resultado" })));
  await Promise.all([pintarGrupoLab(), cargarMonstruos()]);
  pintarEnemigosLab();
  dificultadLab();
  if (L.combate) {
    // Volvió al laboratorio con un combate a medias: retomarlo.
    try {
      const r = await api("GET", `/v1/laboratorio/combate/${L.combate}`);
      pintarCombateLab(r.vista);
    } catch (e) {
      L.combate = null;
    }
  }
}

async function pintarGrupoLab() {
  const cont = document.querySelector(".lab-lista-grupo");
  const { personajes } = await api("GET", "/v1/personajes");
  const mios = personajes.filter((p) => (p.edicion || S.modos.edicion) === S.modos.edicion);
  if (!mios.length) {
    cont.replaceChildren(el("p", { class: "ayuda", text: `No hay personajes con reglas ${S.modos.edicion}. Armá uno con «Nuevo personaje».` }));
    return;
  }
  cont.replaceChildren(...mios.map((p) => el("label", { class: "lab-pj" },
    el("input", { type: "checkbox", checked: L.grupo.has(p.id), onchange: (e) => {
      if (e.target.checked) { if (L.grupo.size >= 8) { e.target.checked = false; aviso("Como mucho 8 personajes."); return; } L.grupo.add(p.id); } else L.grupo.delete(p.id);
      dificultadLab();
    } }),
    el("span", {}, el("b", { text: p.nombre }), el("small", { class: "ayuda", text: ` ${p.resumen || ""}` })))));
  const otros = personajes.length - mios.length;
  if (otros) cont.append(el("p", { class: "ayuda", text: `${otros} personaje(s) de las otras reglas no se muestran.` }));
}

async function cargarMonstruos() {
  if (!L.monstruos) L.monstruos = await api("GET", "/v1/laboratorio/monstruos");
}

function pintarEnemigosLab() {
  const cont = document.querySelector(".lab-enemigos-cont");
  if (!cont) return;
  const res = el("div", { class: "resultados" });
  let q = "";
  const pintarRes = () => {
    const base = q.trim() ? L.monstruos : [...L.monstruos].sort((x, y) => normal(x.nombre).localeCompare(normal(y.nombre), "es"));
    const lista = filtrarYOrdenar(base, q.trim(), null, 5000);
    res.replaceChildren(...lista.map((m) => el("div", { class: "resultado" },
      el("span", {}, m.nombre, " ", el("small", { text: `VD ${m.vd} · PG ${m.pg} · CA ${m.ca}` })),
      el("button", { type: "button", class: "boton chico", text: "Agregar", onclick: () => {
        const ya = L.enemigos.find((x) => x.slug === m.slug);
        if (ya) ya.cantidad = Math.min(12, ya.cantidad + 1); else L.enemigos.push({ ...m, cantidad: 1 });
        pintarElegidos(); dificultadLab();
      } }))));
  };
  const elegidos = el("div", { class: "mis-items" });
  const pintarElegidos = () => {
    elegidos.replaceChildren(...(L.enemigos.length ? L.enemigos.map((m) => el("div", { class: "mi-item" },
      el("span", {}, m.nombre, " ", el("small", { class: "ayuda", text: `VD ${m.vd}` })),
      el("span", { class: "cantidad" },
        el("button", { type: "button", class: "boton chico sec", text: "−", "aria-label": `Uno menos de ${m.nombre}`, onclick: () => {
          m.cantidad -= 1; if (m.cantidad <= 0) L.enemigos = L.enemigos.filter((x) => x !== m); pintarElegidos(); dificultadLab();
        } }),
        el("b", { text: ` ${m.cantidad} ` }),
        el("button", { type: "button", class: "boton chico sec", text: "+", "aria-label": `Uno más de ${m.nombre}`, onclick: () => {
          m.cantidad = Math.min(12, m.cantidad + 1); pintarElegidos(); dificultadLab();
        } }))))
      : [el("p", { class: "ayuda", text: "Todavía no hay enemigos. Buscá abajo (por ejemplo «goblin» u «orco»)." })]));
  };
  const buscar = el("input", { type: "search", placeholder: "Buscar monstruo…", oninput: (e) => { q = e.target.value; pintarRes(); } });
  pintarRes(); pintarElegidos();
  cont.replaceChildren(elegidos, el("div", { class: "buscador" }, buscar), res);
  dificultadLab();
}

async function datosPersonaje(id) {
  if (!L.datos.has(id)) L.datos.set(id, await api("GET", `/v1/personajes/${id}`));
  return L.datos.get(id);
}

async function grupoParaMotor() {
  L.datos.clear(); // siempre lo último guardado
  const out = [];
  for (const id of L.grupo) {
    const p = await datosPersonaje(id);
    out.push({ nombre: p.nombre, datos: p.datos });
  }
  return out;
}

async function dificultadLab() {
  const caja = document.querySelector(".lab-dificultad");
  if (!caja) return;
  if (!L.grupo.size || !L.enemigos.length) { caja.textContent = "Elegí al menos un personaje y un enemigo."; return; }
  try {
    const niveles = [];
    for (const id of L.grupo) {
      const p = await datosPersonaje(id);
      niveles.push(Object.values(p.datos.build.classes || {}).reduce((a, n) => a + n, 0) || 1);
    }
    const r = await api("POST", "/v1/encounter/difficulty", {
      party_levels: niveles, edition: S.modos.edicion,
      monsters: L.enemigos.flatMap((m) => Array(m.cantidad).fill(m.slug)),
    });
    caja.textContent = `Dificultad según las reglas ${r.edition}: ${r.difficulty_es} (${r.adjusted_xp} PX ajustados).`;
  } catch (e) {
    caja.textContent = "";
  }
}

function errorLab(msg) {
  const n = document.querySelector(".lab-error");
  if (!n) return;
  n.hidden = !msg;
  n.textContent = msg ? `No se pudo: ${traducirError(msg)}` : "";
}

function pedidoLab() {
  if (!L.grupo.size) { errorLab("elegí al menos un personaje del grupo."); return null; }
  if (!L.enemigos.length) { errorLab("agregá al menos un enemigo."); return null; }
  errorLab("");
  return { monstruos: L.enemigos.map((m) => ({ slug: m.slug, cantidad: m.cantidad })) };
}

async function simularLab() {
  const base = pedidoLab();
  if (!base) return;
  const res = document.querySelector(".lab-resultado");
  const veces = Math.max(1, Math.min(500, parseInt(document.querySelector(".lab-veces").value, 10) || 100));
  const rondas = Math.max(1, Math.min(30, parseInt(document.querySelector(".lab-rondas").value, 10) || 15));
  res.replaceChildren(el("div", { class: "bloque" }, el("p", { class: "ayuda", text: `Simulando ${veces} combates…` })));
  try {
    const r = await api("POST", "/v1/laboratorio/simular", { ...base, personajes: await grupoParaMotor(), veces, rondas });
    res.replaceChildren(resultadoSimulacion(r));
  } catch (e) {
    res.replaceChildren();
    errorLab(e.message);
  }
}

function resultadoSimulacion(r) {
  const caja = (num, txt, clase) => el("div", { class: `caja ${clase || ""}` }, el("span", { class: "caja-num", text: num }), el("span", { class: "caja-et", text: txt }));
  const maxH = Math.max(...Object.values(r.histograma_rondas));
  const tabla = el("table", { class: "tabla" },
    el("tr", {}, ["Personaje", "Daño por ronda", "Daño por combate", "Acierto", "Cae", "Muere", "PG al final"].map((t) => el("th", { text: t }))),
    r.personajes.map((p) => el("tr", {},
      el("td", { text: p.nombre }), el("td", { text: p.danio_por_ronda }), el("td", { text: p.danio_total }),
      el("td", { text: p.acierto === null ? "–" : `${p.acierto}%` }), el("td", { text: `${p.cae}%` }), el("td", { text: `${p.muere}%` }),
      el("td", { text: `${p.pg_final} / ${p.pg_max}` }))));
  // Lo que gastó cada uno, en promedio por combate.
  const conGastos = r.personajes.filter((p) => (p.recursos || []).length || p.curacion);
  const gastos = conGastos.length ? el("div", {},
    el("h3", { text: "Qué gastó cada uno (promedio por combate)", style: "margin-top:1rem" }),
    el("ul", { class: "lista-gastos" }, conGastos.map((p) => el("li", {},
      el("b", { text: `${p.nombre}: ` }),
      [...(p.recursos || []).map((x) => `${x.nombre} ×${x.por_pelea}`),
        ...(p.curacion ? [`curó ${p.curacion} PG`] : [])].join(" · ")))))
    : null;
  return el("div", { class: "bloque" },
    el("h2", { text: `Resultado de ${r.veces} combates` }),
    el("div", { class: "cajas" },
      caja(`${r.victorias}%`, "Ganan", "bien"), caja(`${r.derrotas}%`, "Pierden", "mal"),
      caja(`${r.sin_terminar}%`, "Sin terminar"), caja(r.rondas_promedio, "Rondas en promedio")),
    tabla,
    gastos,
    el("h3", { text: "Cuántas rondas duró", style: "margin-top:1rem" }),
    el("div", { class: "histograma", role: "img", "aria-label": "Cantidad de combates según cuántas rondas duraron" },
      Object.entries(r.histograma_rondas).map(([ronda, n]) => el("div", { class: "barra-h", title: `${n} combates de ${ronda} rondas` },
        el("span", { class: "barra-n", text: String(n) }),
        el("span", { class: "barra-v", style: `height:${Math.max(4, Math.round(120 * n / maxH))}px` }),
        el("span", { class: "barra-x", text: ronda })))),
    el("p", { class: "ayuda", text: `Estrategia automática: cada personaje ataca al enemigo con menos vida con su mejor arma, o con magia si no tiene armas o si su característica mágica es más alta que Fuerza y Destreza (primero conjuros con espacio, después trucos). Gasta sus recursos como un jugador: Furia, Oleada de acción, Nuevas energías, Ráfaga de golpes, Golpe divino y curas a quien quede a la mitad de sus PG, hasta que se le acaban. Semilla ${r.semilla} · ${r.segundos} s.` }));
}

// ---- combate a la vista

async function empezarCombate() {
  const base = pedidoLab();
  if (!base) return;
  try {
    const r = await api("POST", "/v1/laboratorio/combate", { ...base, personajes: await grupoParaMotor() });
    L.combate = r.combate;
    L.log = r.narracion.slice();
    pintarCombateLab(r.vista);
  } catch (e) {
    errorLab(e.message);
  }
}

async function pasoCombate(ruta, cuerpo) {
  try {
    const r = await api("POST", `/v1/laboratorio/combate/${L.combate}/${ruta}`, cuerpo);
    L.log.push(...r.narracion);
    pintarCombateLab(r.vista);
    return r.vista;
  } catch (e) {
    if (e.status === 404) { aviso("Ese combate ya no existe."); L.combate = null; vistaLaboratorio(); return null; }
    aviso(`El motor no lo permite: ${traducirMotivo(e.message)}`);
    return null;
  }
}

function traducirMotivo(m) {
  return ({ no_action_economy: "no le quedan acciones para eso este turno.", target_invalid: "ese objetivo no vale.",
    out_of_range: "está fuera de alcance.", no_llega: "se acercó, pero no le alcanzó el movimiento para llegar a pegarle.",
    insufficient_movement: "no le alcanza el movimiento.", sin_lugar: "no hay lugar libre para acercarse.", speed_zero: "su velocidad es 0.", no_spellcasting: "no puede lanzar ese conjuro.", combat_ended: "el combate terminó.",
    action_unavailable: "esa acción no está disponible." })[m] || (S.catalogo.motivos || {})[m] || m;
}

async function hastaMiTurno() {
  if (L.jugando) return;  // un segundo clic no arranca otro bucle
  L.jugando = true;
  try {
    for (let i = 0; i < 60; i++) {
      if (!document.querySelector(".laboratorio")) return;  // se fue a otra pantalla
      const v = await pasoCombate("auto");
      if (!v || v.terminado || v.es_personaje) return;
    }
  } finally {
    L.jugando = false;
  }
}

async function terminarCombateLab() {
  if (!L.combate) return;
  try {
    const r = await api("POST", `/v1/laboratorio/combate/${L.combate}/terminar`);
    aviso(r.texto);
  } catch (e) { /* ya no existía */ }
  L.combate = null;
  vistaLaboratorio();
}

function pintarCombateLab(v) {
  const res = document.querySelector(".lab-resultado");
  if (!res) return;
  const actual = v.orden.find((f) => f.id === v.actual);
  const vivos = (bando) => v.orden.filter((f) => f.bando === bando && !f.muerto && f.pg > 0);
  const orden = el("ol", { class: "orden" }, v.orden.map((f) => el("li", { class: `fila-ini ${f.bando}${f.id === v.actual ? " actual" : ""}${f.muerto || f.pg <= 0 ? " caido" : ""}` },
    el("span", { class: "ini", text: f.iniciativa ?? "" }),
    el("span", { class: "quien" }, el("b", { text: f.nombre }), f.estados.length ? el("small", { class: "ayuda", text: ` ${f.estados.join(", ")}` }) : null),
    el("span", { class: "vida" }, el("span", { class: "vida-barra", style: `width:${Math.max(0, Math.min(100, Math.round(100 * f.pg / (f.pg_max || 1))))}%` })),
    el("span", { class: "pg", text: `${f.pg}/${f.pg_max}` }))));
  const log = el("div", { class: "log", "aria-live": "polite" }, L.log.slice(-200).map((t) => el("p", { class: t.startsWith("──") ? "ronda" : "", text: t })));
  let mando;
  if (v.terminado) {
    mando = el("div", {}, el("p", { class: v.ganaron ? "ok-creador" : "alerta", text: v.ganaron ? "¡Ganaron los personajes!" : "El combate terminó." }),
      el("button", { type: "button", class: "boton", text: "Cerrar el combate", onclick: terminarCombateLab }));
  } else if (v.es_personaje && actual && actual.pg > 0) {
    mando = accionesPersonaje(v, actual, vivos("enemigo"));
  } else {
    mando = el("div", { class: "acciones" },
      el("button", { type: "button", class: "boton", text: actual && actual.bando === "pj" ? "Seguir (está caído)" : `Turno de ${actual ? actual.nombre : "…"}`, onclick: () => pasoCombate("auto") }),
      el("button", { type: "button", class: "boton sec", text: "Jugar hasta mi turno", onclick: hastaMiTurno }));
  }
  res.replaceChildren(el("div", { class: "bloque combate-lab" },
    el("div", { class: "combate-cabecera" }, el("h2", { text: `Ronda ${v.ronda}` }),
      el("button", { type: "button", class: "boton chico peligro", text: "Terminar combate", onclick: terminarCombateLab })),
    el("div", { class: "combate-grilla" },
      el("div", {}, el("h3", { text: "Iniciativa" }), orden),
      el("div", {}, el("h3", { text: actual ? `Turno de ${actual.nombre}` : "" }), mando, el("h3", { text: "Qué pasó", style: "margin-top:1rem" }), log))));
  const lg = res.querySelector(".log");
  if (lg) lg.scrollTop = lg.scrollHeight;
}

function accionesPersonaje(v, actual, enemigos) {
  const o = v.opciones || { armas: [], conjuros: [], espacios: {} };
  const selObjetivo = el("select", { "aria-label": "Objetivo" }, enemigos.map((f) => el("option", { value: f.id, text: `${f.nombre} (${f.pg} PG)` })));
  const objetivo = () => selObjetivo.value;
  const yo = actual.id;
  const armas = (o.armas.length ? o.armas : [{ slug: "unarmed-strike", nombre: "Golpe sin armas", distancia: false }]).map((a) =>
    el("button", { type: "button", class: "boton chico", text: `Atacar con ${a.nombre}`, onclick: async () => {
      let r = await pasoCombateSilencioso("accion", { actor_id: yo, intent_type: "attack", target_id: objetivo(), weapon_id: a.slug });
      if (r === "out_of_range" && !a.distancia) {
        // Acercarse lo que dé el movimiento y, si llega, atacar.
        const mov = await pasoCombateSilencioso("acercarse", { actor_id: yo, target_id: objetivo() });
        if (mov === "") r = await pasoCombateSilencioso("accion", { actor_id: yo, intent_type: "attack", target_id: objetivo(), weapon_id: a.slug });
        else r = mov;
        if (r === "out_of_range") r = "no_llega";
      }
      if (r) aviso(`El motor no lo permite: ${traducirMotivo(r)}`);
    } }));
  const selConjuro = el("select", { "aria-label": "Conjuro" }, o.conjuros.map((c) => el("option", { value: c.slug, text: c.nivel ? `${c.nombre} (nivel ${c.nivel})` : `${c.nombre} (truco)` })));
  const selNivel = el("select", { "aria-label": "Nivel del espacio" },
    el("option", { value: "", text: "espacio: el más bajo" }),
    Object.entries(o.espacios).filter(([, n]) => n > 0).map(([k, n]) => el("option", { value: k, text: `nivel ${k} (${n})` })));
  const lanzar = el("button", { type: "button", class: "boton chico", text: "Lanzar", onclick: async () => {
    const c = o.conjuros.find((x) => x.slug === selConjuro.value);
    const cuerpo = { actor_id: yo, intent_type: "cast_spell", spell_id: selConjuro.value, target_id: objetivo() };
    if (c && c.nivel) cuerpo.slot_level = parseInt(selNivel.value, 10) || c.nivel;
    const r = await pasoCombateSilencioso("accion", cuerpo);
    if (r) aviso(`El motor no lo permite: ${traducirMotivo(r)}`);
  } });
  const simple = (t, tipo) => el("button", { type: "button", class: "boton chico sec", text: t, onclick: async () => {
    const r = await pasoCombateSilencioso("accion", { actor_id: yo, intent_type: tipo });
    if (r) aviso(`El motor no lo permite: ${traducirMotivo(r)}`);
  } });
  return el("div", { class: "mando" },
    el("label", { class: "campo" }, "Objetivo", selObjetivo),
    el("p", { class: "ayuda", text: v.ataques_restantes ? `Ataques que le quedan en esta acción: ${v.ataques_restantes}` : "" }),
    el("div", { class: "acciones" }, armas),
    o.conjuros.length ? el("div", { class: "acciones" }, selConjuro, selNivel, lanzar) : null,
    el("div", { class: "acciones" }, simple("Esquivar", "dodge"), simple("Correr", "dash"), simple("Destrabarse", "disengage")),
    el("div", { class: "acciones" },
      el("button", { type: "button", class: "boton sec", text: "Jugar este turno en automático", onclick: () => pasoCombate("auto") }),
      el("button", { type: "button", class: "boton", text: "Terminar turno", onclick: () => pasoCombate("accion", { actor_id: yo, intent_type: "pass" }) })));
}

// Como pasoCombate pero devuelve el motivo del rechazo ("" si anduvo) sin avisar.
async function pasoCombateSilencioso(ruta, cuerpo) {
  try {
    const r = await api("POST", `/v1/laboratorio/combate/${L.combate}/${ruta}`, cuerpo);
    L.log.push(...r.narracion);
    pintarCombateLab(r.vista);
    return r.fallo || "";
  } catch (e) {
    return e.message || "rechazado";
  }
}

