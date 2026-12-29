"use strict";
// Panel de quien hostea: campañas, abrir la partida y el link para los amigos.

const vista = document.getElementById("vista");
let R = null, timer = null, pintado = "";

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
  const r = await fetch(ruta, opts);
  const datos = await r.json().catch(() => null);
  if (!r.ok) {
    const e = new Error(datos && typeof datos.detail === "string" ? datos.detail : "Algo salió mal.");
    e.status = r.status;
    throw e;
  }
  return datos;
}

let timerAviso;
function aviso(t) {
  const a = document.getElementById("aviso");
  a.textContent = t; a.hidden = false;
  clearTimeout(timerAviso); timerAviso = setTimeout(() => { a.hidden = true; }, 6000);
}

const hacer = (f) => async (ev) => {
  if (ev) ev.preventDefault();
  try { const r = await f(ev); if (r && r.campanas) { R = r; pintar(true); } } catch (e) { aviso(e.message); }
};

const ESTADOS = {
  bajando: "Preparando la conexión. La primera vez baja un programa de 56 MB y puede tardar unos minutos…",
  conectando: "Conectando por internet. Suele tardar unos segundos; como mucho, un minuto y medio…",
  local: "La partida está abierta solo en esta computadora.",
};

function pintar(siempre) {
  const foto = JSON.stringify(R);
  if (!siempre && (foto === pintado || /^(INPUT|SELECT)$/.test(document.activeElement.tagName))) return;
  pintado = foto;
  if (!R.anfitrion) return vista.replaceChildren(pedirNombre());
  const abierta = R.campanas.find((c) => c.id === R.abierta);
  vista.replaceChildren(...(abierta ? [partidaAbierta(abierta)] : [...R.campanas.map(campana), nueva(), nombrePropio()]));
}

function pedirNombre() {
  const n = el("input", { maxlength: 24, required: true, placeholder: "Tu usuario", "aria-label": "Tu usuario" });
  return el("form", { class: "caja-host", onsubmit: hacer(() => api("PUT", "/v1/sala/anfitrion", { nombre: n.value })) },
    el("h2", { text: "¿Con qué nombre jugás?" }), el("p", { class: "ayuda", text: "Es el que van a ver tus amigos." }),
    el("div", { class: "fila-host" }, n, el("button", { class: "boton", text: "Seguir" })));
}

function nombrePropio() {
  return el("p", { class: "ayuda" }, `Jugás como ${R.anfitrion}. `, el("button", { type: "button", class: "boton chico sec", text: "Cambiar nombre",
    onclick: () => vista.replaceChildren(pedirNombre()) }));
}

function nueva() {
  const n = el("input", { maxlength: 60, required: true, placeholder: "Nombre de la campaña", "aria-label": "Nombre de la campaña" });
  const e = el("select", { "aria-label": "Reglas" }, el("option", { value: "2014", text: "Reglas 2014" }), el("option", { value: "2024", text: "Reglas 2024" }));
  const primera = !R.campanas.length;
  // Crear ya abre la partida: el link es lo que se vino a buscar.
  return el("form", { class: "caja-host", onsubmit: hacer(async (ev) => {
    const boton = ev.target.querySelector("button");
    boton.disabled = true;
    try {
      const antes = new Set(R.campanas.map((c) => c.id));
      R = await api("POST", "/v1/sala/campanas", { nombre: n.value, edicion: e.value });
      pintar(true);  // si abrir falla, la campaña ya creada queda a la vista
      return await api("POST", "/v1/sala/abrir", { campana: R.campanas.find((c) => !antes.has(c.id)).id });
    } finally { boton.disabled = false; }
  }) },
    el("h2", { text: primera ? "Empezá tu primera partida" : "Campaña nueva" }),
    el("p", { class: "ayuda", text: "Ponele un nombre y tocá el botón. Después aparece el link para mandarles a tus amigos." }),
    el("div", { class: "fila-host" }, n, e, el("button", { class: "boton", text: "Crear y abrir partida" })));
}

function gente(c) {
  return el("ul", {}, c.gente.map((g) => el("li", {}, `${g.nombre}${g.rol === "master" ? " (máster)" : ""}${g.conectado ? " · conectado" : ""} `,
    g.anfitrion ? null : el("button", { type: "button", class: "boton chico sec", text: "Darle otra contraseña", onclick: hacer(async () => {
      if (!confirm(`¿Darle otra contraseña a ${g.nombre}? La que tiene ahora deja de andar.`)) return;
      const { clave } = await api("POST", `/v1/sala/clave/${g.uid}`);
      const caja = el("div", { class: "caja-host" }, el("p", { text: `Contraseña nueva de ${g.nombre}. Pasásela en privado; no se vuelve a mostrar:` }),
        el("p", { class: "clave-nueva", text: clave }), el("button", { type: "button", class: "boton chico", text: "Listo", onclick: () => caja.remove() }));
      vista.parentNode.append(caja);
    }) }))));
}

function campana(c) {
  return el("section", { class: "caja-host" }, el("h2", { text: c.nombre }),
    el("p", {}, el("span", { class: "etiqueta", text: `Reglas ${c.edicion}` }), ` ${c.gente.length} de 8 personas`), gente(c),
    el("p", { class: "ayuda", text: "El link para tus amigos aparece cuando tocás «Abrir partida»." }),
    el("div", { class: "fila-host" },
      el("button", { type: "button", class: "boton", text: "Abrir partida", onclick: hacer(() => api("POST", "/v1/sala/abrir", { campana: c.id })) }),
      el("button", { type: "button", class: "boton chico peligro", text: "Borrar", onclick: hacer(async () => {
        if (confirm(`¿Borrar la campaña ${c.nombre}, con sus notas y su chat? No se puede deshacer.`)) return api("DELETE", `/v1/sala/campanas/${c.id}`);
      }) })));
}

function partidaAbierta(c) {
  const caja = el("section", { class: "caja-host" }, el("h2", { text: `${c.nombre}: partida abierta` }));
  if (R.link) {
    const campo = el("input", { class: "link-host", readonly: true, value: R.link, "aria-label": "Link para tus amigos", onclick: (ev) => ev.target.select() });
    caja.append(el("p", { text: "Mandales este link a tus amigos. Vale hasta que cierres la partida; la próxima vez va a ser otro." }),
      el("div", { class: "fila-host" }, campo, el("button", { type: "button", class: "boton", text: "Copiar link", onclick: hacer(async () => {
        try { await navigator.clipboard.writeText(R.link); aviso("Link copiado."); } catch { campo.select(); aviso("Apretá Ctrl+C para copiarlo."); }
      }) })),
      el("p", { class: "ayuda", text: "Mandalo solo a quienes van a jugar: con el link se puede ocupar un lugar. Si a alguien no le abre enseguida, que pruebe de nuevo en un minuto." }));
  } else if (R.conexion.estado === "error") {
    caja.append(el("p", { class: "error-host", text: R.conexion.error }),
      el("button", { type: "button", class: "boton", text: "Reintentar", onclick: hacer(() => api("POST", "/v1/sala/conectar")) }));
  } else {
    caja.append(el("p", {}, el("strong", { text: "Tu link va a aparecer acá. " }), ESTADOS[R.conexion.estado] || "",
      R.conexion.avance ? ` ${R.conexion.avance}%` : ""));
  }
  caja.append(el("h3", { text: `Personas (${c.gente.length} de 8)` }), gente(c), el("div", { class: "fila-host" },
    el("button", { type: "button", class: "boton", text: "Entrar a la partida", onclick: () => {
      const v = window.open("", "_blank");  // antes de esperar, o el navegador la bloquea
      api("POST", "/v1/sala/entrar").then(({ url }) => { if (v) v.location = url; else location.href = url; })
        .catch((e) => { if (v) v.close(); aviso(e.message); });
    } }),
    el("button", { type: "button", class: "boton peligro", text: "Cerrar partida", onclick: hacer(async () => {
      if (confirm("¿Cerrar la partida? Se desconectan todos. Lo que hicieron queda guardado.")) return api("POST", "/v1/sala/cerrar");
    }) })), el("p", { class: "ayuda", text: "Mientras juegan, dejá prendida la computadora y abierta la ventana negra de Nat20." }));
  return caja;
}

async function mirar() {
  clearTimeout(timer);
  try { R = await api("GET", "/v1/sala"); pintar(false); }
  catch (e) {
    // Con un Nat20 viejo todavía andando, la página es nueva pero el panel no existe.
    if (!R) vista.textContent = e.status === 404
      ? "Quedó abierta una versión anterior de Nat20. Cerrá su ventana negra y abrilo de nuevo desde el ícono."
      : "No pude hablar con Nat20. Abrilo de nuevo desde el ícono.";
  }
  timer = setTimeout(mirar, 2000);
}
mirar();
