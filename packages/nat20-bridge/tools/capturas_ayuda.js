// Capturas de la Ayuda: abre Nat20, prepara cada pantalla, marca el botón de
// cada paso con un recuadro y una flecha, y guarda la imagen en web/ayuda/.
//
//   node packages/nat20-bridge/tools/capturas_ayuda.js http://127.0.0.1:8021/
//
// Necesita un Nat20 corriendo (mejor con una carpeta de datos vacía) y
// Playwright instalado. Los textos y qué marcar están en web/ayuda/ayuda.json.
const path = require("path");
const fs = require("fs");
const { chromium } = require("playwright");

const BASE = process.argv[2] || "http://127.0.0.1:8021/";
const CARPETA = path.join(__dirname, "..", "src", "nat20_bridge", "web", "ayuda");
const AYUDA = JSON.parse(fs.readFileSync(path.join(CARPETA, "ayuda.json"), "utf8"));

async function marcar(p, selector) {
  const caja = await p.locator(selector).first().boundingBox();
  if (!caja) throw new Error(`no encontré ${selector}`);
  await p.evaluate(({ x, y, width, height }) => {
    document.querySelectorAll(".marca-ayuda").forEach((n) => n.remove());
    const sc = { x: window.scrollX, y: window.scrollY };
    const r = document.createElement("div");
    r.className = "marca-ayuda";
    Object.assign(r.style, { position: "absolute", left: `${x + sc.x - 6}px`, top: `${y + sc.y - 6}px`, width: `${width + 12}px`,
      height: `${height + 12}px`, border: "4px solid #e8262e", borderRadius: "10px", boxShadow: "0 0 0 4000px rgba(0,0,0,.25)",
      zIndex: 9998, pointerEvents: "none" });
    document.body.append(r);
    // La flecha apunta al recuadro desde abajo a la derecha (o desde arriba si no entra).
    const abajo = y + height + 110 < window.innerHeight;
    const f = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    f.setAttribute("class", "marca-ayuda");
    f.setAttribute("width", "120"); f.setAttribute("height", "100");
    const fx = Math.min(x + Math.min(width, 260) / 2, window.innerWidth - 130);
    Object.assign(f.style, { position: "absolute", left: `${fx + sc.x}px`, top: `${(abajo ? y + height + 8 : y - 108) + sc.y}px`,
      zIndex: 9999, pointerEvents: "none", transform: abajo ? "" : "scaleY(-1)" });
    f.innerHTML = '<defs><marker id="pm" markerWidth="10" markerHeight="10" refX="5" refY="5" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="#e8262e"/></marker></defs>'
      + '<path d="M100,95 Q60,60 12,10" stroke="#e8262e" stroke-width="7" fill="none" marker-end="url(#pm)" stroke-linecap="round"/>';
    document.body.append(f);
  }, caja);
}

async function crearDemo(p) {
  return p.evaluate(async () => {
    // Un personaje como los que arma el creador, con los valores por defecto.
    const pj = personajeVacio();
    pj.nombre = "Lia Brasaviva";
    Object.assign(pj.datos.build, { species_slug: "human", classes: { wizard: 5 }, background_slug: "sage",
      subclass_slug: "school-of-evocation", ability_scores: { str: 8, dex: 14, con: 14, int: 15, wis: 12, cha: 10 },
      equipment: ["dagger", "quarterstaff"] });
    pj.datos.conjuros_clase = { wizard: ["fire-bolt", "mage-hand", "light", "magic-missile", "shield", "fireball", "misty-step"] };
    pj.datos.conjuros = pj.datos.conjuros_clase.wizard.slice();
    const r = await fetch("/v1/personajes", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(pj) });
    return (await r.json()).id;
  });
}

async function preparar(p, tema, pid) {
  const espera = async () => { await p.waitForTimeout(500); await p.waitForLoadState("networkidle"); };
  const ir = async (h) => { await p.goto(BASE + h); await espera(); };
  if (tema === "inicio" || tema === "online") return ir("#inicio");
  if (tema === "crear") return ir("#inicio");
  if (tema === "hoja") return ir(`#pj/${pid}`);
  if (tema === "conjuros") { await ir(`#pj/${pid}`); await p.click("[data-tab=conjuros]"); await p.waitForSelector(".clases-conjuros .mis-items"); return espera(); }
  if (tema === "equipo") { await ir(`#pj/${pid}`); await p.click("[data-tab=equipo]"); return espera(); }
  if (tema === "consultar") { await ir("#compendio/conjuros/fireball"); return espera(); }
  if (tema === "dados") {
    await ir("#inicio");
    if (!(await p.locator("#panel-dados:not([hidden])").count())) await p.click(".boton-dados");
    await p.click(".dado.d20");
    return espera();
  }
  if (tema === "laboratorio") return ir("#lab");
  if (tema === "archivo") return ir("#propio");
}

// El mapa vive en la partida: abre una sin internet, con un mago, goblins,
// paredes y clima, y devuelve la página ya adentro como máster.
async function prepararMapa(b) {
  const api = async (metodo, ruta, cuerpo) => {
    const r = await fetch(new URL(ruta, BASE), { method: metodo, headers: { "content-type": "application/json", origin: BASE.replace(/\/$/, "") },
      body: cuerpo ? JSON.stringify(cuerpo) : undefined });
    return r.json();
  };
  await api("PUT", "/v1/sala/anfitrion", { nombre: "Martin" });
  const res = await api("POST", "/v1/sala/campanas", { nombre: "Ayuda: la cripta", edicion: "2014" });
  const cid = res.campanas[res.campanas.length - 1].id;
  await api("POST", "/v1/sala/abrir", { campana: cid, internet: false });
  const { url } = await api("POST", "/v1/sala/entrar");
  const p = await b.newPage({ viewport: { width: 1280, height: 900 }, deviceScaleFactor: 1 });
  await p.goto(url);
  await p.waitForSelector("#mapa .mapa-lienzo");
  const sala = (metodo, ruta, cuerpo) => p.evaluate(async ([m, r, c]) => {
    const x = await fetch(r, { method: m, headers: { "content-type": "application/json" }, body: c ? JSON.stringify(c) : undefined });
    return x.json();
  }, [metodo, ruta, cuerpo]);
  // Los personajes de quien hostea se guardan en su Nat20, no en la partida.
  const pj = await api("POST", "/v1/personajes", { nombre: "Lia Brasaviva", edicion: "2014", resumen: "", datos: { build: {
    species_slug: "human", classes: { wizard: 5 }, ability_scores: { str: 8, dex: 14, con: 14, int: 15, wis: 12, cha: 10 }, equipment: ["dagger"] },
    conjuros: ["fire-bolt", "fireball", "burning-hands", "magic-missile"] } });
  await sala("PUT", "/sala/mesa", { pid: pj.id });
  const yo = (await sala("GET", "/sala/estado")).yo;
  await sala("PATCH", "/sala/mapa", { cols: 24, filas: 16 });
  const lia = await sala("POST", "/sala/mapa/fichas", { tipo: "pj", de: yo, x: 3, y: 7 });
  for (const [x, y] of [[13, 6], [14, 8], [19, 3]]) await sala("POST", "/sala/mapa/fichas", { tipo: "monstruo", slug: "goblin", x, y });
  for (const w of [[0, 4, 9, 4, "pared"], [9, 4, 9, 6, "pared"], [9, 8, 9, 12, "pared"], [9, 6, 9, 8, "puerta"], [17, 0, 17, 10, "invisible"], [0, 12, 9, 12, "pared"]]) {
    await sala("POST", "/sala/mapa/paredes", { x1: w[0], y1: w[1], x2: w[2], y2: w[3], tipo: w[4] });
  }
  await sala("PUT", "/sala/mapa/clima", { tipo: "lluvia" });
  await p.waitForTimeout(1500);
  return { p, lia: lia.id, cid, pj: pj.id };
}

(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1280, height: 820 }, deviceScaleFactor: 1 });
  await p.goto(BASE); await p.waitForLoadState("networkidle");
  const pid = await crearDemo(p);
  let mapa = null;
  for (const tema of AYUDA.temas) {
    for (const [i, paso] of tema.pasos.entries()) {
      if (!paso.imagen) continue;
      if (tema.id === "mapa") {
        if (!mapa) mapa = await prepararMapa(b);
        const mp = mapa.p;
        const boton = (t) => mp.click(`.mapa-herramientas button:has-text("${t}")`);
        if (i === 0 || i === 1 || i === 4) await boton("Mover");
        if (i === 2) {
          await boton("Mover");
          await mp.evaluate((id) => elegir(id), mapa.lia);
          await mp.waitForSelector("#mapa-lado .boton-accion");
        }
        if (i === 3) await boton("Paredes");
        await mp.waitForTimeout(600);
        await mp.locator(paso.marca).first().scrollIntoViewIfNeeded();
        await marcar(mp, paso.marca);
        await mp.screenshot({ path: path.join(CARPETA, paso.imagen) });
        await mp.evaluate(() => document.querySelectorAll(".marca-ayuda").forEach((n) => n.remove()));
        console.log("ok", paso.imagen);
        continue;
      }
      await preparar(p, tema.id, pid);
      if (tema.id === "crear" && i > 0) {
        await p.click("a.boton.grande"); await p.waitForSelector(".pasos"); await p.waitForTimeout(600);
        if (i === 3) { for (let k = 0; k < 4; k++) { await p.click("text=Siguiente →"); await p.waitForTimeout(500); } }
      }
      await p.locator(paso.marca).first().scrollIntoViewIfNeeded();
      await marcar(p, paso.marca);
      await p.screenshot({ path: path.join(CARPETA, paso.imagen) });
      console.log("ok", paso.imagen);
    }
  }
  await p.evaluate((id) => fetch(`/v1/personajes/${id}`, { method: "DELETE" }), pid);
  if (mapa) {
    await fetch(new URL("/v1/sala/cerrar", BASE), { method: "POST", headers: { origin: BASE.replace(/\/$/, "") } });
    await fetch(new URL(`/v1/sala/campanas/${mapa.cid}`, BASE), { method: "DELETE", headers: { origin: BASE.replace(/\/$/, "") } });
    await fetch(new URL(`/v1/personajes/${mapa.pj}`, BASE), { method: "DELETE", headers: { origin: BASE.replace(/\/$/, "") } });
  }
  await b.close();
})();
