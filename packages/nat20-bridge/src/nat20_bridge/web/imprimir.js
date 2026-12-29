"use strict";
// Hoja para imprimir o guardar en PDF: todo el personaje en una o dos hojas
// A4, sin pestañas ni botones. El PDF lo hace el navegador ("Guardar como
// PDF" en la ventana de imprimir).

async function vistaImprimir(id) {
  if (!(await salirDelPersonaje())) return;
  S.pj = null;
  const nav = S.nav;
  const vista = document.getElementById("vista");
  vista.replaceChildren(el("p", { class: "cargando", text: "Armando la hoja…" }));
  let p;
  try {
    p = await api("GET", `/v1/personajes/${id}`);
  } catch (e) {
    if (nav !== S.nav) return;
    vista.replaceChildren(el("p", { class: "error-motor", text: "No encontré ese personaje." }));
    return;
  }
  const base = personajeVacio().datos;
  p.datos = Object.assign(base, p.datos || {});
  p.datos.build = Object.assign(base.build, p.datos.build || {});
  if (nav !== S.nav) return;
  if (p.edicion && p.edicion !== S.modos.edicion) await cambiarEdicion(p.edicion, true);
  if (nav !== S.nav) return;
  const n = S.pedido;
  // El cálculo usa las mismas funciones que la hoja; no se guarda nada.
  S.pj = p;
  try {
    S.elecc = await api("POST", "/v1/interfaz/elecciones", buildParaMotor());
    S.hoja = await api("POST", "/v1/interfaz/hoja", {
      name: p.nombre || "Sin nombre", build: buildParaMotor(),
      spells_known: (p.datos.conjuros || []).filter((x) => typeof x === "string"),
      hp_current: Number.isFinite(p.datos.hp_current) ? Math.max(0, Math.round(p.datos.hp_current)) : null,
      ajustes: ajustesParaMotor(),
    });
  } catch (e) {
    if (S.pj === p) S.pj = null;
    if (nav !== S.nav) return;
    vista.replaceChildren(el("div", { class: "bloque" },
      el("p", { class: "error-motor", text: `El motor no acepta este personaje todavía: ${traducirError(e.message)}` }),
      el("a", { class: "boton sec", href: `#pj/${id}`, text: "Volver a la hoja" })));
    return;
  }
  if (n !== S.pedido || nav !== S.nav) { if (S.pj === p) S.pj = null; return; }  // se fue a otra pantalla
  migrarConjuros();
  const hoja = hojaImpresa(p, S.hoja, S.elecc);
  S.pj = null;
  vista.replaceChildren(
    el("div", { class: "no-imprimir barra-imprimir" },
      el("a", { class: "boton sec", href: `#pj/${id}`, text: "← Volver a la hoja" }),
      el("label", { class: "chico-check" }, el("input", { type: "checkbox", checked: true, onchange: (e) => {
        document.querySelector(".hoja-impresa").classList.toggle("sin-textos", !e.target.checked);
      } }), " Con la descripción de rasgos y dotes"),
      el("button", { type: "button", class: "boton", text: "Imprimir o guardar en PDF", onclick: () => window.print() }),
      el("p", { class: "ayuda", text: "Para el PDF, en la ventana de imprimir elegí «Guardar como PDF» como impresora." })),
    hoja);
  document.title = `${p.nombre} · Nat20`;
}

function hojaImpresa(p, H, E) {
  const d = p.datos;
  const b = d.build;
  const m = H.member;
  const c = S.catalogo;
  const clases = Object.entries(b.classes).map(([s, nv]) => `${nombreDe(c.clases, s)} ${nv}`).join(" / ");
  const subsPj = Object.values(mapaSubclases(b));
  const sub = subsPj.length ? { nombre: c.clases.flatMap((x) => x.subclases).filter((x) => subsPj.includes(x.slug)).map((x) => x.nombre).join(" / ") } : null;
  const caja = (num, txt) => el("div", { class: "i-caja" }, el("b", { text: String(num) }), el("span", { text: txt }));
  const dados = Object.entries(H.dados_golpe).map(([k, v]) => `${v}d${k}`).join(" + ");
  const salv = new Map(H.salvaciones.map((s) => [s.nombre, s]));

  // Competencias: lo fijo más lo elegido a mano (igual que en la hoja).
  const comp = (E && E.competencias) || { idiomas: [], herramientas: [] };
  const idiomas = [...comp.idiomas], herr = [...comp.herramientas];
  for (const e of (E && E.elecciones) || []) {
    if (e.motor !== false) continue;
    for (const v of d.elecciones[e.id] || []) {
      const o = e.opciones.find((x) => x.valor === v);
      if (o) (v.startsWith("idioma:") ? idiomas : herr).push(o.nombre);
    }
  }
  const armas = m.weapon_proficiencies.map((w) => ({ simple_melee: "sencillas cuerpo a cuerpo", simple_ranged: "sencillas a distancia",
    martial_melee: "marciales cuerpo a cuerpo", martial_ranged: "marciales a distancia" })[w] || nombreDe(c.armas, w));
  const armaduras = (H.armaduras || []).map((a) => ({ light: "ligeras", medium: "intermedias", heavy: "pesadas", shield: "escudos" })[a] || a);
  const lista = (arr) => (arr.length ? [...new Set(arr)].join(", ") : "ninguna");
  const sentidos = Object.entries(m.senses || {}).filter(([, v]) => v).map(([k, v]) => `${({ darkvision: "visión en la oscuridad", blindsight: "vista ciega", tremorsense: "sentir vibraciones", truesight: "visión verdadera" })[k] || k} ${v} pies`);

  const caracteristicas = el("div", { class: "i-cars" }, H.caracteristicas.map((x) => {
    const s = salv.get(x.nombre);
    return el("div", { class: "i-car" }, el("span", { class: "i-car-n", text: x.nombre }), el("b", { text: signo(x.mod) }),
      el("span", { text: String(x.valor) }),
      s ? el("small", { text: `Salv. ${signo(s.bono)}${s.competente ? " ●" : ""}` }) : null);
  }));
  const habilidades = el("ul", { class: "i-hab" }, H.habilidades.map((h) => el("li", {},
    el("span", { class: "i-marca", text: h.pericia ? "◆" : h.competente ? "●" : "○" }),
    el("b", { text: signo(h.bono) }), ` ${h.nombre} `, el("small", { text: CAR_CORTA[h.caracteristica] }))));
  const ataques = H.ataques.length
    ? el("table", { class: "i-tabla" }, el("tr", {}, ["Arma", "Ataque", "Daño"].map((t) => el("th", { text: t }))),
      H.ataques.map((a) => el("tr", {}, el("td", { text: a.nombre }), el("td", { text: signo(a.bono) }), el("td", { text: a.danio }))))
    : el("p", { text: "Sin armas." });

  // Conjuros: espacios y lista por clase, más los de dotes y rasgos.
  const espacios = [
    ...Object.entries(m.spell_slots || {}).map(([nv, k]) => `nivel ${nv}: ${k}`),
    ...Object.entries(m.pact_slots || {}).map(([nv, k]) => `pacto nivel ${nv}: ${k}`),
  ];
  const porClase = d.conjuros_clase || {};
  const bloquesConjuros = H.conjuros_clase.filter((cc) => (porClase[cc.clase] || []).length).map((cc) => {
    const sps = porClase[cc.clase].map(infoConjuro).sort((x, y) => x.nivel - y.nivel || x.nombre.localeCompare(y.nombre));
    const porNivel = new Map();
    for (const sp of sps) porNivel.set(sp.nivel, [...(porNivel.get(sp.nivel) || []), sp.nombre]);
    const car = H.caracteristicas.find((x) => x.slug === cc.caracteristica);
    const magia = car ? ` · ${CAR_ES[cc.caracteristica]} · CD ${8 + H.bono_competencia + car.mod} · ataque ${signo(H.bono_competencia + car.mod)}` : "";
    return el("div", { class: "i-conj" },
      el("h4", { text: `${cc.nombre}${magia}` }),
      [...porNivel].map(([nv, nombres]) => el("p", {}, el("b", { text: nv === 0 ? "Trucos: " : `Nivel ${nv}: ` }), nombres.join(", "))));
  });
  const deDotes = Object.entries(H.conjuros_de_dotes || {});
  if (deDotes.length) {
    bloquesConjuros.push(el("div", { class: "i-conj" }, el("h4", { text: "De dotes y rasgos" }),
      el("p", { text: deDotes.map(([s, car]) => `${infoConjuro(s).nombre} (${CAR_ES[car] || car})`).join(", ") })));
  }
  const porSlug = new Map(c.objetos.map((o) => [o.slug, o]));
  const equipo = b.equipment.map((s) => `${(porSlug.get(s) || { nombre: s }).nombre}${(b.attuned_items || []).includes(s) ? " (sintonizado)" : ""}`);
  const rasgo = (r) => el("div", { class: "i-rasgo" }, el("b", { text: r.nombre }), el("p", { class: "i-texto", text: r.descripcion || "" }));

  return el("article", { class: "hoja-impresa" },
    el("header", { class: "i-cabecera" },
      p.retrato ? el("img", { class: "i-retrato", src: p.retrato, alt: "" }) : null,
      el("div", { style: "flex:1" }, el("h1", { text: p.nombre }),
        el("p", { text: [nombreDe(c.especies, b.species_slug), clases, sub ? sub.nombre : null, nombreDe(c.trasfondos, b.background_slug)].filter(Boolean).join(" · ") })),
      el("p", { class: "i-reglas", text: `D&D 5e · reglas ${H.edicion}` })),
    el("div", { class: "i-cajas" },
      caja(m.ac, "CA"), caja(`${m.hp_current ?? m.hp_max}/${m.hp_max}`, "Puntos de golpe"), caja(`${m.base_speed} pies`, "Velocidad"),
      caja(signo(H.iniciativa), "Iniciativa"), caja(signo(H.bono_competencia), "Competencia"),
      caja(H.percepcion_pasiva, "Percepción pasiva"), caja(dados || "–", "Dados de golpe")),
    caracteristicas,
    el("div", { class: "i-columnas" },
      el("section", {}, el("h3", { text: "Habilidades" }), habilidades,
        el("p", { class: "i-leyenda", text: "● competente  ◆ pericia" })),
      el("section", {},
        el("h3", { text: "Ataques" }), ataques,
        H.ataques_extra ? el("p", { text: `${H.ataques_extra + 1} ataques por acción de Atacar.` }) : null,
        el("h3", { text: "Competencias" }),
        el("p", {}, el("b", { text: "Idiomas: " }), lista(idiomas)),
        el("p", {}, el("b", { text: "Herramientas: " }), lista(herr)),
        el("p", {}, el("b", { text: "Armaduras: " }), lista(armaduras)),
        el("p", {}, el("b", { text: "Armas: " }), lista(armas)),
        el("h3", { text: "Defensas y sentidos" }),
        el("p", {}, el("b", { text: "Resistencias: " }), lista((m.damage_resistances || []).map((x) => DANIO_ES[x] || x))),
        el("p", {}, el("b", { text: "Inmunidades: " }), lista([...(m.damage_immunities || []), ...(m.condition_immunities || [])].map((x) => DANIO_ES[x] || x))),
        el("p", {}, el("b", { text: "Sentidos: " }), sentidos.join(", ") || "normales"),
        H.desventaja_sigilo ? el("p", { text: "Desventaja en Sigilo por la armadura." }) : null)),
    espacios.length || bloquesConjuros.length ? el("section", { class: "i-bloque" }, el("h3", { text: "Conjuros" }),
      espacios.length ? el("p", {}, el("b", { text: "Espacios: " }), espacios.join(" · ")) : null, bloquesConjuros) : null,
    el("section", { class: "i-bloque" }, el("h3", { text: "Equipo" }), el("p", { text: equipo.join(", ") || "Sin equipo." })),
    el("section", { class: "i-bloque i-rasgos" }, el("h3", { text: "Rasgos" }), el("div", { class: "i-lista" }, H.rasgos.map(rasgo)),
      H.dotes.length ? [el("h3", { text: "Dotes" }), el("div", { class: "i-lista" }, H.dotes.map(rasgo))] : null),
    d.notas ? el("section", { class: "i-bloque" }, el("h3", { text: "Notas" }), el("p", { class: "i-texto", text: d.notas })) : null,
    el("footer", { class: "i-pie", text: `Hecho con Nat20 · ${new Date().toLocaleDateString("es-AR")}` }));
}
