"use strict";
// Ayuda: cada pantalla explicada botón por botón, con capturas y flechas.
// Las capturas se generan con tools/capturas_ayuda.js (ver docs/ayuda.md).

async function vistaAyuda(ruta) {
  if (!(await salirDelPersonaje())) return;
  S.pj = null;
  const vista = document.getElementById("vista");
  let datos;
  try {
    datos = await (await fetch("ayuda/ayuda.json?v=1")).json();
  } catch {
    vista.replaceChildren(el("p", { class: "error-motor", text: "No pude abrir la ayuda." }));
    return;
  }
  const actual = datos.temas.find((t) => t.id === ruta) || datos.temas[0];
  vista.replaceChildren(el("section", { class: "ayuda-pantalla" },
    el("div", { class: "bienvenida" }, el("h1", { text: "Ayuda" }), el("p", { text: datos.intro })),
    el("div", { class: "ayuda-grilla" },
      el("nav", { class: "ayuda-temas bloque" }, datos.temas.map((t) =>
        el("a", { href: `#ayuda/${t.id}`, class: t.id === actual.id ? "activo" : "", text: t.titulo }))),
      el("article", { class: "ayuda-tema" },
        el("h2", { text: actual.titulo }),
        el("p", { class: "ayuda-intro", text: actual.intro }),
        ...actual.pasos.map((p, i) => el("figure", { class: "bloque ayuda-paso" },
          el("figcaption", {}, el("span", { class: "ayuda-num", text: String(i + 1) }), el("b", { text: p.titulo }), el("p", { text: p.texto })),
          p.imagen ? el("img", { src: `ayuda/${p.imagen}`, alt: p.titulo, loading: "lazy" }) : null))))));
  window.scrollTo(0, 0);
}
