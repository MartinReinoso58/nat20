"use strict";
// Lanzador de dados: un panel que se abre desde «🎲 Dados» en cualquier
// pantalla. Botones para cada dado, cantidad, modificador, ventaja y
// desventaja, una fórmula libre (por ejemplo 2d6+3) y el historial.

const DADOS = { abierto: false, historial: [], cantidad: 1, mod: 0, modo: "normal" };

function tirarDado(caras) {
  // Sin sesgo: se descartan los valores que no reparten parejo.
  const tope = Math.floor(0x100000000 / caras) * caras;
  const buf = new Uint32Array(1);
  do { crypto.getRandomValues(buf); } while (buf[0] >= tope);
  return (buf[0] % caras) + 1;
}

// "2d6+1d4-1" → [{n:2,caras:6,signo:1}, {n:1,caras:4,signo:1}, {fijo:-1}]
function leerFormula(texto) {
  // Dos números separados solo por espacio ("2d6 6") no se pegan: no es una fórmula.
  if (/\d\s+\d/.test(texto)) return null;
  const limpio = texto.toLowerCase().replace(/\s+/g, "").replace(/^\+/, "");
  if (!limpio || !/^[+-]?(\d*d\d+|\d+)([+-](\d*d\d+|\d+))*$/.test(limpio)) return null;
  const partes = [];
  for (const m of limpio.matchAll(/([+-]?)(\d*)d(\d+)|([+-]?)(\d+)/g)) {
    if (m[3]) {
      const n = Number(m[2] || 1), caras = Number(m[3]);
      if (n < 1 || n > 100 || caras < 2 || caras > 1000) return null;
      partes.push({ n, caras, signo: m[1] === "-" ? -1 : 1 });
    } else if (m[5]) partes.push({ fijo: Number(m[5]) * (m[4] === "-" ? -1 : 1) });
  }
  return partes.length ? partes : null;
}

function tirarFormula(texto, modo = "normal") {
  const partes = leerFormula(texto);
  if (!partes) return null;
  let total = 0;
  let usado = "normal";
  const detalle = [];
  for (const p of partes) {
    if (p.fijo !== undefined) { total += p.fijo; detalle.push(p.fijo >= 0 ? `+${p.fijo}` : `${p.fijo}`); continue; }
    // Ventaja/desventaja: solo para un d20 solo.
    if (p.caras === 20 && p.n === 1 && modo !== "normal") {
      const a = tirarDado(20), b = tirarDado(20);
      const v = modo === "ventaja" ? Math.max(a, b) : Math.min(a, b);
      total += p.signo * v;
      usado = modo;
      detalle.push(`d20 [${a}, ${b}] → ${v}`);
      continue;
    }
    const tiradas = Array.from({ length: p.n }, () => tirarDado(p.caras));
    total += p.signo * tiradas.reduce((x, y) => x + y, 0);
    detalle.push(`${p.signo < 0 ? "−" : ""}${p.n}d${p.caras} [${tiradas.join(", ")}]`);
  }
  return { formula: texto, total, detalle: detalle.join(" "), modo: usado };
}

function formulaDe(caras) {
  const mod = DADOS.mod ? (DADOS.mod > 0 ? `+${DADOS.mod}` : `${DADOS.mod}`) : "";
  return `${DADOS.cantidad}d${caras}${mod}`;
}

function anotarTirada(r) {
  if (!r) { aviso("No entiendo esa fórmula. Probá algo como 2d6+3 o 1d20-1."); return; }
  DADOS.historial.unshift({ ...r, hora: new Date().toLocaleTimeString("es-AR", { hour: "2-digit", minute: "2-digit", second: "2-digit" }) });
  DADOS.historial = DADOS.historial.slice(0, 30);
  pintarDados();
}

function abrirDados() {
  DADOS.abierto = !DADOS.abierto;
  let panel = document.getElementById("panel-dados");
  if (!DADOS.abierto) { if (panel) panel.hidden = true; return; }
  if (!panel) {
    panel = el("aside", { id: "panel-dados", class: "panel-dados", role: "dialog", "aria-label": "Lanzador de dados" });
    document.body.append(panel);
    document.addEventListener("keydown", (e) => { if (e.key === "Escape" && DADOS.abierto) abrirDados(); });
  }
  panel.hidden = false;
  pintarDados();
}

function pintarDados() {
  const panel = document.getElementById("panel-dados");
  if (!panel || panel.hidden) return;
  const ultimo = DADOS.historial[0];
  const formula = el("input", { type: "text", class: "dados-formula", placeholder: "Fórmula: 2d6+3", "aria-label": "Fórmula de dados" });
  const tirarLibre = () => anotarTirada(tirarFormula(formula.value || "1d20", DADOS.modo));
  formula.addEventListener("keydown", (e) => { if (e.key === "Enter") tirarLibre(); });
  const numero = (etiqueta, campo, min, max) => el("label", { class: "campo dados-num" }, etiqueta,
    el("input", { type: "number", min, max, value: DADOS[campo],
      onchange: (e) => { DADOS[campo] = Math.max(min, Math.min(max, parseInt(e.target.value, 10) || 0)) || (campo === "cantidad" ? 1 : 0); pintarDados(); } }));
  panel.replaceChildren(
    el("div", { class: "dados-cabeza" }, el("h2", { text: "🎲 Dados" }),
      el("button", { type: "button", class: "boton chico sec", text: "Cerrar", onclick: () => abrirDados() })),
    el("div", { class: "dados-opciones" }, numero("Cantidad", "cantidad", 1, 100), numero("Modificador", "mod", -50, 50)),
    filtroChips("d20", [["normal", "Normal"], ["ventaja", "Con ventaja"], ["desventaja", "Con desventaja"]], DADOS.modo,
      (v) => { DADOS.modo = v; pintarDados(); }),
    el("div", { class: "dados-botones" }, [4, 6, 8, 10, 12, 20, 100].map((c) => el("button", {
      type: "button", class: `dado d${c}`, text: `d${c}`, title: `Tirar ${formulaDe(c)}`,
      onclick: () => anotarTirada(tirarFormula(formulaDe(c), c === 20 && DADOS.cantidad === 1 ? DADOS.modo : "normal")) }))),
    el("div", { class: "dados-libre" }, formula, el("button", { type: "button", class: "boton chico", text: "Tirar", onclick: tirarLibre })),
    ultimo ? el("div", { class: "dados-resultado", "aria-live": "polite" },
      el("span", { class: "dados-total", text: String(ultimo.total) }),
      el("span", {}, el("b", { text: ultimo.formula }), ultimo.modo !== "normal" ? ` (${ultimo.modo})` : "", el("br"), el("small", { text: ultimo.detalle })))
      : el("p", { class: "ayuda", text: "Tocá un dado para tirarlo." }),
    DADOS.historial.length > 1 ? el("details", { class: "dados-historial" }, el("summary", {}, `Tiradas anteriores (${DADOS.historial.length - 1})`),
      el("ul", {}, DADOS.historial.slice(1).map((r) => el("li", {}, el("b", { text: String(r.total) }), ` · ${r.formula} · ${r.detalle} `, el("small", { text: r.hora }))))) : "",
  );
}
