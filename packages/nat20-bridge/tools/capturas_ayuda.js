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
}

(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1280, height: 820 }, deviceScaleFactor: 1 });
  await p.goto(BASE); await p.waitForLoadState("networkidle");
  const pid = await crearDemo(p);
  for (const tema of AYUDA.temas) {
    for (const [i, paso] of tema.pasos.entries()) {
      if (!paso.imagen) continue;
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
  await b.close();
})();
