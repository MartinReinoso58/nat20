"use strict";
// La partida online: entrada, mesa, dados y chat. Todo lo escrito por otra
// persona se pone como texto (textContent), nunca como HTML.

const V = { estado: null, registro: [], ultimo: 0, corriendo: 0, codigo: "", hojaPid: null };
const vista = document.getElementById("vista");

function el(tag, attrs, ...hijos) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "text") n.textContent = v;
    else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
    else if (k === "value") n.value = v;
    else n.setAttribute(k, v === true ? "" : v);
  }
  n.append(...hijos.flat().filter((h) => h !== null && h !== undefined));
  return n;
}

async function api(metodo, ruta, cuerpo) {
  const opts = { method: metodo, headers: {} };
  if (cuerpo !== undefined) { opts.headers["Content-Type"] = "application/json"; opts.body = JSON.stringify(cuerpo); }
  let r;
  try { r = await fetch(ruta, opts); }
  catch { const e = new Error("No hay conexión con la partida."); e.status = 0; throw e; }
  let datos = null;
  try { datos = await r.json(); } catch { /* sin cuerpo */ }
  if (!r.ok) {
    const e = new Error(datos && typeof datos.detail === "string" ? datos.detail : "Algo salió mal. Probá de nuevo.");
    e.status = datos && datos.detail ? r.status : 0;  // sin respuesta de Nat20: contesta el camino, no la partida
    throw e;
  }
  return datos;
}

let timerAviso;
function aviso(texto) {
  const a = document.getElementById("aviso");
  a.textContent = texto; a.hidden = false;
  clearTimeout(timerAviso); timerAviso = setTimeout(() => { a.hidden = true; }, 5000);
}
const hacer = (f) => async (...a) => { try { await f(...a); } catch (e) { aviso(e.message); } };
const signo = (n) => (n >= 0 ? `+${n}` : `${n}`);

// ------------------------------------------------------------------ entrada

function pantallaMensaje(titulo, texto) {
  document.getElementById("salir").hidden = true;
  vista.replaceChildren(el("section", { class: "panel-sala entrada" }, el("h1", { text: titulo }), el("p", { text: texto })));
}

async function pantallaEntrada() {
  V.corriendo++;
  document.getElementById("salir").hidden = true;
  document.getElementById("conexion").textContent = "";
  let inv = null, error = "";
  if (V.codigo) {
    try { inv = await api("POST", "/sala/invitacion", { codigo: V.codigo }); } catch (e) { error = e.message; }
  }
  pintarEntrada(inv, error, Boolean(inv && inv.lugares > 0));
}

function pintarEntrada(inv, errorInicial, nuevo) {
  const nombre = el("input", { id: "nombre", autocomplete: "username", maxlength: 24, required: true });
  const clave = el("input", { id: "clave", type: "password", required: true, minlength: nuevo ? 8 : null,
    autocomplete: nuevo ? "new-password" : "current-password" });
  const error = el("p", { class: "error", role: "alert", text: errorInicial });
  const boton = el("button", { class: "boton", text: nuevo ? "Crear usuario y entrar" : "Entrar" });
  const form = el("form", { class: "panel-sala entrada", onsubmit: async (ev) => {
    ev.preventDefault(); boton.disabled = true; error.textContent = "";
    try {
      await api("POST", nuevo ? "/sala/registrar" : "/sala/entrar", { nombre: nombre.value, clave: clave.value, codigo: V.codigo });
      entrarASala();
    } catch (e) { error.textContent = e.message; boton.disabled = false; }
  } },
    el("h1", { text: inv ? inv.campana : "Entrar a la partida" }),
    inv ? el("p", { text: `Reglas ${inv.edicion}. ${inv.lugares > 0 ? `Quedan ${inv.lugares} lugares de 8.` : "La partida está completa: solo entra quien ya tiene usuario."}` }) : null,
    el("label", { for: "nombre", text: "Usuario" }), nombre,
    el("label", { for: "clave", text: nuevo ? "Contraseña (8 caracteres o más, que no uses en otro lado)" : "Contraseña" }), clave,
    boton, error,
    inv && inv.lugares > 0 ? el("button", { type: "button", class: "cambiar", text: nuevo ? "Ya tengo usuario" : "Es mi primera vez",
      onclick: () => pintarEntrada(inv, "", !nuevo) }) : null,
    nuevo ? null : el("p", { class: "ayuda", text: "¿Te olvidaste la contraseña? Quien hostea te puede dar una nueva." }));
  vista.replaceChildren(form);
  nombre.focus();
}

// ------------------------------------------------------------------ la mesa

function entrarASala() {
  V.registro = []; V.ultimo = 0; V.estado = null; V.hojaPid = null;
  document.getElementById("salir").hidden = false;
  armarSala();
  seguir(++V.corriendo);
}

async function seguir(turno) {
  const punto = document.getElementById("conexion");
  let fallas = 0;
  while (turno === V.corriendo) {
    try {
      const e = await api("GET", `/sala/estado?desde=${V.estado ? V.estado.version : 0}&registro=${V.ultimo}`);
      if (turno !== V.corriendo) return;
      fallas = 0; punto.textContent = "● Conectado";
      V.estado = e;
      V.registro.push(...e.registro.filter((f) => f.id > V.ultimo));
      if (V.registro.length) V.ultimo = V.registro[V.registro.length - 1].id;
      pintarSala(e.registro.length > 0);
    } catch (err) {
      if (turno !== V.corriendo) return;
      if (err.status === 401) return pantallaEntrada();
      if (err.status === 503) return pantallaMensaje("La partida está cerrada", "Cuando la abran de nuevo, pedí el link nuevo para entrar.");
      fallas++; punto.textContent = "○ Reconectando…";
      await new Promise((ok) => setTimeout(ok, Math.min(1000 * fallas, 8000)));
    }
  }
}

function armarSala() {
  const motivo = el("input", { type: "text", id: "motivo", placeholder: "¿Para qué? (opcional)", maxlength: 80, "aria-label": "Motivo de la tirada" });
  const dados = el("input", { type: "text", id: "dados", placeholder: "Otros dados: 2d6+3", maxlength: 60, "aria-label": "Dados" });
  const texto = el("input", { type: "text", placeholder: "Escribí un mensaje…", maxlength: 1000, "aria-label": "Mensaje" });
  vista.replaceChildren(el("div", { class: "sala" },
    el("section", { class: "panel-sala", id: "mapa" }),
    el("div", {},
      el("section", { class: "panel-sala" }, el("h2", { text: "La mesa" }), el("div", { class: "gente", id: "gente" })),
      el("section", { class: "panel-sala", id: "mi-pj" }),
      el("section", { class: "panel-sala", id: "notas" })),
    el("div", {},
      el("section", { class: "panel-sala" }, el("h2", { text: "Dados y chat" }),
        el("div", { class: "registro", id: "registro", "aria-live": "polite" }),
        el("form", { class: "fila", onsubmit: hacer(async (ev) => {
          ev.preventDefault(); if (!texto.value.trim()) return;
          await api("POST", "/sala/decir", { texto: texto.value }); texto.value = "";
        }) }, texto, el("button", { class: "boton chico", text: "Enviar" })),
        el("div", { class: "dados" }, [4, 6, 8, 10, 12, 20, 100].map((c) =>
          el("button", { type: "button", class: "boton chico sec", text: `d${c}`, onclick: () => tirar(`1d${c}`) }))),
        el("form", { class: "fila", onsubmit: (ev) => { ev.preventDefault(); if (dados.value.trim()) tirar(dados.value); } },
          dados, motivo, el("button", { class: "boton chico", text: "Tirar" })),
        el("div", { class: "fila" },
          el("select", { id: "modo", "aria-label": "Ventaja o desventaja" }, el("option", { value: "normal", text: "Normal" }),
            el("option", { value: "ventaja", text: "Con ventaja" }), el("option", { value: "desventaja", text: "Con desventaja" })),
          el("label", {}, el("input", { type: "checkbox", id: "secreta" }), " Tirada secreta (la ve solo el máster)"))),
      el("section", { class: "panel-sala", id: "tiradas", hidden: true }))));
}

const tirar = hacer(async (dados, motivo) => {
  const campo = document.getElementById("motivo");
  await api("POST", "/sala/tirar", { dados, motivo: motivo || campo.value,
    modo: document.getElementById("modo").value, secreta: document.getElementById("secreta").checked });
  campo.value = "";
});

function pintarSala(hayNuevas) {
  const e = V.estado;
  document.title = document.getElementById("titulo").textContent = e.campana.nombre;
  // No se redibuja lo que se está escribiendo: se actualiza en la próxima novedad.
  const escribiendo = (id) => {
    const a = document.activeElement;
    return a && /^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName) && document.getElementById(id).contains(a);
  };
  if (!escribiendo("gente")) document.getElementById("gente").replaceChildren(...e.gente.map(persona));
  if (!escribiendo("mi-pj")) pintarMiPersonaje();
  if (!escribiendo("notas")) pintarNotas();
  if (hayNuevas) pintarRegistro();
  if (typeof pintarMapa === "function") pintarMapa(e);
}

function persona(g) {
  const e = V.estado, p = g.personaje, yo = g.uid === e.yo;
  const puede = yo || e.soy_master;
  const acciones = el("span", { class: "der" });
  if ((e.soy_master || e.soy_anfitrion) && g.rol !== "master") {
    acciones.append(el("button", { type: "button", class: "boton chico sec", text: "Hacer máster", onclick: hacer(async () => {
      if (confirm(`¿${g.nombre} pasa a ser máster?`)) await api("POST", "/sala/master", { uid: g.uid });
    }) }));
  }
  if ((e.soy_master || e.soy_anfitrion) && !g.anfitrion && !yo) {
    acciones.append(el("button", { type: "button", class: "boton chico peligro", text: "Sacar", onclick: hacer(async () => {
      if (confirm(`¿Sacar a ${g.nombre} de la campaña? El link de invitación cambia.`)) await api("POST", "/sala/sacar", { uid: g.uid });
    }) }));
  }
  const caja = el("div", { class: `persona${yo ? " yo" : ""}` },
    el("div", { class: "arriba" },
      el("span", { class: `punto${g.conectado ? " si" : ""}`, title: g.conectado ? "Conectado" : "Desconectado" }),
      el("strong", { text: g.nombre }),
      g.rol === "master" ? el("span", { class: "etiqueta", text: "Máster" }) : null,
      g.anfitrion ? el("span", { class: "etiqueta", text: "Hostea" }) : null, acciones));
  if (!p) {
    if (g.rol !== "master") caja.append(el("p", { class: "pj-linea ayuda", text: "Todavía no eligió personaje." }));
    return caja;
  }
  if (p.retrato) caja.classList.add("con-retrato");
  if (p.retrato) caja.append(el("img", { class: "retrato chico", src: `/sala/retrato/${g.uid}?v=${p.retrato}`, alt: "" }));
  caja.append(el("p", { class: "pj-linea" }, el("strong", { text: p.nombre }), ` ${p.resumen}`));
  if (!p.listo) { caja.append(el("p", { class: "ayuda", text: "El personaje está a medio armar." })); return caja; }
  const pct = Math.round(100 * p.pg / Math.max(1, p.pg_max));
  const barra = el("div"); barra.style.width = `${pct}%`; if (pct <= 33) barra.className = "mal";
  const guardar = (campo) => hacer(async (ev) => {
    const v = campo === "estados" ? ev.target.value : Math.max(0, Math.trunc(Number(ev.target.value)) || 0);
    ev.target.blur();
    await api("PATCH", `/sala/mesa/${g.uid}`, { [campo]: v });
  });
  const num = (campo) => el("input", { type: "number", min: 0, max: campo === "pg" ? p.pg_max : 9999, value: p[campo], onchange: guardar(campo) });
  caja.append(el("div", { class: "barra-pg" }, barra), el("div", { class: "datos-pj" },
    el("label", {}, "PG ", puede ? num("pg") : el("b", { text: p.pg }), ` / ${p.pg_max}`),
    puede ? el("label", {}, "Temporales ", num("pg_temp")) : p.pg_temp ? el("span", { text: `+${p.pg_temp} temporales` }) : null,
    el("span", { text: `CA ${p.ca}` }), el("span", { text: `Iniciativa ${signo(p.iniciativa)}` }), el("span", { text: `Percepción ${p.percepcion}` }),
    puede ? el("input", { class: "estados", type: "text", maxlength: 200, value: p.estados, placeholder: "Estados (envenenado…)", "aria-label": "Estados", onchange: guardar("estados") })
      : p.estados ? el("b", { text: p.estados }) : null));
  return caja;
}

const pintarMiPersonaje = hacer(async () => {
  const e = V.estado, caja = document.getElementById("mi-pj");
  const yo = e.gente.find((g) => g.uid === e.yo);
  const { personajes } = await api("GET", "/v1/personajes?corta=1");
  if (V.estado !== e || caja.contains(document.activeElement)) return;
  const pid = yo.personaje ? yo.personaje.pid : "";
  const base = e.url_nat20 || "/app/";
  const elegir = el("select", { "aria-label": "Mi personaje", onchange: hacer(async (ev) => {
    const v = ev.target.value; ev.target.blur();
    if (v) await api("PUT", "/sala/mesa", { pid: v }); else await api("DELETE", "/sala/mesa");
  }) }, el("option", { value: "", text: "Sin personaje" }),
    personajes.map((p) => el("option", { value: p.id, text: `${p.nombre}${p.resumen ? ` (${p.resumen})` : ""}` })));
  elegir.value = pid;
  const destino = e.url_nat20 ? "_blank" : null;
  caja.replaceChildren(el("h2", { text: "Mi personaje" }), el("div", { class: "fila" }, elegir,
    el("a", { class: "boton chico", href: `${base}#nuevo`, target: destino, rel: "noopener", text: "+ Armar uno nuevo" }),
    pid ? el("a", { class: "boton chico sec", href: `${base}#pj/${pid}`, target: destino, rel: "noopener", text: "Ver la hoja" }) : null));
  if (!e.soy_anfitrion) caja.append(el("p", {}, el("button", { type: "button", class: "boton chico sec", text: "Cambiar mi contraseña", onclick: (ev) => ev.target.parentNode.replaceWith(cambiarClave()) })));
  pintarTiradas(yo);
});

function cambiarClave() {
  const actual = el("input", { type: "password", required: true, placeholder: "Contraseña actual", "aria-label": "Contraseña actual", autocomplete: "current-password" });
  const nueva = el("input", { type: "password", required: true, minlength: 8, placeholder: "Nueva (8 o más)", "aria-label": "Contraseña nueva", autocomplete: "new-password" });
  const form = el("form", { class: "fila", onsubmit: hacer(async (ev) => {
    ev.preventDefault();
    await api("POST", "/sala/clave", { actual: actual.value, nueva: nueva.value });
    form.remove(); aviso("Contraseña cambiada.");
  }) }, actual, nueva, el("button", { class: "boton chico", text: "Guardar" }));
  return form;
}

const pintarTiradas = hacer(async (yo) => {
  const caja = document.getElementById("tiradas"), p = yo.personaje;
  if (!p || !p.listo) { caja.hidden = true; V.hojaPid = null; return; }
  const clave = JSON.stringify([p.pid, p.nombre, p.resumen, p.pg_max, p.ca]);
  if (V.hojaPid === clave) return;
  const h = await api("GET", `/sala/hoja/${yo.uid}`);
  V.hojaPid = clave;
  const b = (nombre, bono, motivo) => el("button", { type: "button", onclick: () => tirar(`1d20${signo(bono)}`, motivo || nombre) },
    el("span", { text: nombre }), el("b", { text: signo(bono) }));
  // «1d8+3 cortante + 1d6 fuego» -> «1d8+3+1d6»
  const danio = (t) => t.split(" + ").map((x) => x.trim().split(" ")[0]).join("+");
  caja.replaceChildren(el("h2", { text: `Tiradas de ${h.nombre}` }),
    h.ataques.length ? el("h3", { text: "Ataques" }) : null,
    ...h.ataques.map((a) => el("div", { class: "fila" }, el("span", { text: a.nombre }),
      el("button", { type: "button", class: "boton chico", text: `Atacar ${signo(a.bono)}`, onclick: () => tirar(`1d20${signo(a.bono)}`, `Ataque: ${a.nombre}`) }),
      a.danio ? el("button", { type: "button", class: "boton chico sec", text: `Daño ${a.danio}`, onclick: () => tirar(danio(a.danio), `Daño: ${a.nombre}`) }) : null)),
    el("h3", { text: "Pruebas y salvaciones" }),
    el("div", { class: "tiradas-hoja" }, b("Iniciativa", h.iniciativa),
      h.caracteristicas.map((c) => b(c.nombre, c.mod)), h.salvaciones.map((s) => b(`Salvación de ${s.nombre}`, s.bono)), h.habilidades.map((s) => b(s.nombre, s.bono))));
  for (const n of [...caja.childNodes]) if (n.nodeType === 3) n.remove();
  caja.hidden = false;
});

function pintarNotas() {
  const e = V.estado, caja = document.getElementById("notas");
  if (!e.soy_master) {
    caja.replaceChildren(el("h2", { text: "Notas de la campaña" }), el("p", { class: "notas-leer", text: e.notas || "El máster todavía no escribió nada." }));
    return;
  }
  const area = (campo) => el("textarea", { maxlength: 20000, value: e[campo] || "", onchange: hacer(async (ev) => {
    await api("PUT", "/sala/notas", { [campo]: ev.target.value }); aviso("Notas guardadas.");
  }) });
  caja.replaceChildren(el("h2", { text: "Notas de la campaña" }), el("label", {}, "Las ven todos", area("notas")),
    el("label", {}, "Solo para el máster", area("notas_master")));
}

function pintarRegistro() {
  const caja = document.getElementById("registro");
  const abajo = caja.scrollHeight - caja.scrollTop - caja.clientHeight < 60 || !caja.childElementCount;
  V.registro = V.registro.slice(-300);
  caja.replaceChildren(...V.registro.map((f) => {
    const hora = el("span", { class: "hora", text: new Date(f.hora).toLocaleTimeString("es", { hour: "2-digit", minute: "2-digit" }) });
    const quien = el("strong", { text: f.personaje ? `${f.personaje} (${f.nombre})` : f.nombre });
    if (f.tipo === "chat") return el("p", {}, hora, quien, `: ${f.texto}`);
    if (f.tipo === "mapa") return el("p", { class: "aviso-mapa" }, hora, f.texto);
    if (f.tipo === "accion") return el("div", { class: "accion-mapa" }, el("p", {}, hora, el("strong", { text: f.texto })),
      el("ul", {}, (f.lineas || []).map((l) => el("li", { text: l }))));
    const partes = f.detalle.map((d) => ("fijo" in d ? signo(d.fijo)
      : `${d.signo < 0 ? "-" : ""}${d.dado} [${d.caras.join(", ")}]${d.modo ? ` ${d.modo}, descarta ${d.descartado}` : ""}`)).join(" ");
    return el("p", { class: `tirada${f.secreta ? " secreta" : ""}` }, hora, quien, f.motivo ? ` ${f.motivo}: ` : ": ",
      el("span", { class: "total", text: f.total }), " ", el("small", { text: `${partes}${f.secreta ? " · secreta" : ""}` }));
  }));
  if (abajo) caja.scrollTop = caja.scrollHeight;
}

// ------------------------------------------------------------------ arranque

document.getElementById("salir").addEventListener("click", hacer(async () => { await api("POST", "/sala/salir"); pantallaEntrada(); }));

(async function iniciar() {
  const datos = new URLSearchParams(location.hash.slice(1));
  try { V.codigo = datos.get("invitacion") || sessionStorage.getItem("invitacion") || ""; if (V.codigo) sessionStorage.setItem("invitacion", V.codigo); }
  catch { V.codigo = datos.get("invitacion") || ""; }
  const pase = datos.get("pase");
  if (pase) {
    history.replaceState(null, "", "/");
    try { await api("POST", "/sala/pase", { pase }); } catch (e) { aviso(e.message); }
  }
  entrarASala();  // si no hay sesión, el primer pedido lleva a la pantalla de entrada
})();
