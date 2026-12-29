"use strict";
// Creador paso a paso: guía para armar un personaje nuevo. Usa la misma hoja
// (app.js) por debajo: cada paso muestra solo lo que toca elegir, con la ficha
// de cada opción al lado, y las cajas de arriba se recalculan en vivo.

const C = { paso: 0, fichas: new Map(), modo: "crear" };

function pasosCreador() {
  if (C.modo === "subir") return pasosSubir();
  const ed = S.modos.edicion;
  const pasos = [
    { id: "reglas", titulo: "Reglas y nombre" },
    { id: "raza", titulo: ed === "2014" ? "Raza" : "Especie" },
    { id: "clase", titulo: "Clase" },
    { id: "trasfondo", titulo: "Trasfondo" },
    { id: "caracteristicas", titulo: "Características" },
    { id: "elecciones", titulo: "Elecciones" },
  ];
  const lanza = S.hoja ? S.hoja.conjuros_clase.some((cc) => cc.trucos > 0 || cc.cantidad > 0) : true;
  if (lanza) pasos.push({ id: "conjuros", titulo: "Conjuros" });
  pasos.push({ id: "equipo", titulo: "Equipo" }, { id: "revision", titulo: "Revisión" });
  return pasos;
}

async function ficha(tipo, slug) {
  const k = `${S.modos.edicion}/${tipo}/${slug}`;
  if (!C.fichas.has(k)) C.fichas.set(k, api("GET", `/v1/interfaz/ficha/${tipo}/${encodeURIComponent(slug)}`).catch(() => null));
  return C.fichas.get(k);
}

function iniciarCreador(modo) {
  C.paso = 0;
  C.modo = modo === "subir" ? "subir" : "crear";
  if (C.modo === "subir") iniciarSubida();
  const hoja = document.querySelector(".hoja");
  hoja.classList.add("modo-creador");
  hoja.querySelector(".pestanas").hidden = true;
  const barra = el("ol", { class: "pasos" });
  const cont = el("div", { class: "panel", "data-panel": "creador" });
  const pie = el("div", { class: "pie-creador" });
  hoja.querySelector(".pestanas").after(barra, cont);
  hoja.append(pie);
  irAPaso(0);
}

function irAPaso(i) {
  if (!S.pj || !document.querySelector("#vista .hoja")) return;
  const pasos = pasosCreador();
  C.paso = Math.max(0, Math.min(i, pasos.length - 1));
  C.ids = pasos.map((p) => p.id).join(",");
  const paso = pasos[C.paso];
  const barra = document.querySelector(".pasos");
  if (!barra) return;
  barra.replaceChildren(...pasos.map((p, k) => el("li", { class: k === C.paso ? "activo" : k < C.paso ? "hecho" : "" },
    el("button", { type: "button", onclick: () => irAPaso(k) }, el("span", { class: "num", text: String(k + 1) }), p.titulo))));
  // Qué paneles de la hoja se ven en este paso.
  const verPanel = { caracteristicas: "construccion", elecciones: "construccion", conjuros: "conjuros", equipo: "equipo" }[paso.id];
  document.querySelectorAll(".modo-creador [data-panel]").forEach((p) => {
    p.hidden = !(p.dataset.panel === "creador" || p.dataset.panel === verPanel);
  });
  const constr = panel("construccion");
  if (constr) constr.dataset.solo = paso.id === "caracteristicas" ? "caracteristicas" : paso.id === "elecciones" ? "elecciones" : "";
  pintarPaso(paso);
  const pie = document.querySelector(".pie-creador");
  pie.replaceChildren(
    el("button", { type: "button", class: "boton sec", text: "← Anterior", disabled: C.paso === 0, onclick: () => irAPaso(C.paso - 1) }),
    el("span", { class: "ayuda", text: `Paso ${C.paso + 1} de ${pasos.length}` }),
    el("span", { class: "acciones-pie" },
      C.modo === "subir" ? el("button", { type: "button", class: "boton sec", text: "Cancelar la subida", onclick: cancelarSubida }) : null,
      C.paso < pasos.length - 1
        ? el("button", { type: "button", class: "boton", text: "Siguiente →", disabled: paso.id === "subir-clase" && !C.subida.clase, onclick: () => irAPaso(C.paso + 1) })
        : el("button", { type: "button", class: "boton", text: C.modo === "subir" ? "Terminar y guardar" : "Ver la hoja completa", onclick: terminarCreador })));
  window.scrollTo({ top: 0 });
}

async function terminarCreador() {
  if (C.subida) C.subida.terminada = true;
  await guardarAhora(true);
  location.hash = `#pj/${S.pj.id}`;
}

// Vuelve a pintar el paso actual (después de un recálculo, por ejemplo).
function refrescarCreador() {
  if (!document.querySelector(".modo-creador")) return;
  const pasos = pasosCreador();
  const ids = pasos.map((p) => p.id);
  if (ids.join(",") !== C.ids) {
    // Apareció o desapareció el paso de conjuros: seguir en el mismo paso.
    const actual = (C.ids || "").split(",")[C.paso];
    const k = ids.indexOf(actual);
    irAPaso(k >= 0 ? k : Math.min(C.paso, ids.length - 1));
    return;
  }
  const paso = pasos[Math.min(C.paso, pasos.length - 1)];
  if (["revision", "caracteristicas"].includes(paso.id)) pintarPaso(paso);
}

function pintarPaso(paso) {
  if (!S.pj) return;  // se está yendo a otra pantalla
  if (paso.id.startsWith("subir-")) return pintarPasoSubir(paso);
  const cont = panel("creador");
  const d = S.pj.datos;
  const b = d.build;
  const c = S.catalogo;
  const intro = (t) => el("p", { class: "ayuda intro", text: t });
  if (paso.id === "reglas") {
    const tarjeta = (ed, titulo, texto) => el("button", {
      type: "button", class: `tarjeta-opcion${S.modos.edicion === ed ? " elegida" : ""}`,
      onclick: () => cambiarReglasCreador(ed),
    }, el("b", { text: titulo }), el("span", { text: texto }));
    const nombre = el("input", { type: "text", maxlength: 60, value: S.pj.nombre === "Nuevo personaje" ? "" : S.pj.nombre,
      placeholder: "Por ejemplo: Tordek", "aria-label": "Nombre del personaje",
      oninput: (e) => {
        S.pj.nombre = e.target.value || "Nuevo personaje";
        const n = document.querySelector(".nombre-pj"); if (n) n.value = S.pj.nombre;
        programarGuardar();
      } });
    cont.replaceChildren(el("div", { class: "bloque" },
      el("h2", { text: "¿Con qué reglas jugás?" }),
      intro("Se puede cambiar después, pero conviene elegirlas primero: cambian las razas, las clases y las cuentas."),
      el("div", { class: "opciones-reglas" },
        tarjeta("2014", "Reglas 2014", "Manual del Jugador 2014 y sus libros (Xanathar, Tasha, Mordenkainen, Eberron…). Razas con bonos de característica."),
        tarjeta("2024", "Reglas 2024", "Manual del Jugador 2024 (SRD 5.2). Especies sin bonos; el trasfondo da las mejoras y una dote de origen.")),
      el("h2", { text: "Nombre", style: "margin-top:1rem" }),
      el("label", { class: "campo" }, "Cómo se llama tu personaje", nombre)));
    return;
  }
  if (paso.id === "raza") {
    cont.replaceChildren(selectorConFicha("especie", c.especies, b.species_slug, (slug) => {
      b.species_slug = slug; d.puntos_raza = {}; pintarConstruccion(); cambio(true);
    }, S.modos.edicion === "2014" ? "Elegí la raza. A la derecha ves lo que da." : "Elegí la especie. A la derecha ves lo que da."));
    return;
  }
  if (paso.id === "clase") {
    const [slug, nivel] = Object.entries(b.classes)[0] || [];
    const info = c.clases.find((x) => x.slug === slug);
    const nivelInput = el("input", { type: "number", min: 1, max: 20, value: nivel || 1, "aria-label": "Nivel",
      onchange: (e) => {
        const v = Math.max(1, Math.min(20, parseInt(e.target.value, 10) || 1));
        b.classes = { [slug]: v }; e.target.value = v; pintarConstruccion(); cambio(true); pintarPaso(paso);
      } });
    const extra = el("div", { class: "bloque" },
      el("h2", { text: "Nivel" }),
      el("div", { class: "campos" }, el("label", { class: "campo" }, "Nivel de personaje", nivelInput)),
      Object.keys(b.classes).length > 1 ? el("p", { class: "ayuda", text: "Este personaje tiene multiclase: para cambiar las otras clases usá la hoja completa." }) : null,
      el("p", { class: "ayuda", text: "Para multiclase, terminá el creador y usá «+ Sumar otra clase» en la hoja." }));
    const partes = [selectorConFicha("clase", c.clases, slug, (nuevo) => {
      const resto = Object.entries(b.classes).filter(([s]) => s !== slug && s !== nuevo);
      b.classes = Object.fromEntries([[nuevo, nivel || 1], ...resto]);
      ponerSubclase(b, nuevo, subclaseDe(b, nuevo));
      pintarConstruccion(); cambio(true); pintarPaso(paso);
    }, "Elegí la clase. A la derecha: dado de golpe, competencias y rasgos por nivel."), extra];
    if (info && info.subclases.length) {
      if ((nivel || 1) >= (info.nivel_subclase || 1)) {
        partes.push(selectorConFicha("subclase", info.subclases, subclaseDe(b, slug), (s) => {
          ponerSubclase(b, slug, s); pintarConstruccion(); cambio(true);
        }, `Subclase (desde nivel ${info.nivel_subclase}).`));
      } else {
        partes.push(el("div", { class: "bloque" }, el("p", { class: "ayuda", text: `La subclase se elige desde nivel ${info.nivel_subclase}.` })));
      }
    }
    cont.replaceChildren(...partes);
    return;
  }
  if (paso.id === "trasfondo") {
    cont.replaceChildren(selectorConFicha("trasfondo", c.trasfondos, b.background_slug, (slug) => {
      b.background_slug = slug; d.puntos_trasfondo = {}; pintarConstruccion(); cambio(true);
    }, S.modos.edicion === "2014" ? "El trasfondo da habilidades, herramientas o idiomas." : "El trasfondo da habilidades, una herramienta, mejoras de característica y una dote de origen."));
    return;
  }
  if (paso.id === "caracteristicas") {
    cont.replaceChildren(el("div", { class: "bloque" },
      el("h2", { text: "Matriz estándar" }),
      intro("Repartí la matriz estándar (15, 14, 13, 12, 10, 8): si elegís un valor que ya tiene otra característica, se intercambian. O usá la compra por puntos (27 puntos, de 8 a 15). Los valores van sin los bonos: esos se suman solos y se ven en «Final». Abajo se pueden poner a mano."),
      el("div", { class: "matriz" }, ...matrizEstandar())));
    return;
  }
  if (paso.id === "elecciones") {
    cont.replaceChildren(intro("Todo lo que tu combinación pide elegir. Cada elección dice cuántas faltan; cuando está completa dice «listo»."));
    return;
  }
  if (paso.id === "conjuros") {
    cont.replaceChildren(intro("Elegí los trucos y conjuros. El contador dice cuántos le corresponden."));
    return;
  }
  if (paso.id === "equipo") {
    cont.replaceChildren(intro("Agregá armas, armadura y objetos. La armadura y el escudo cuentan como puestos. Se puede dejar para después."));
    return;
  }
  if (paso.id === "revision") {
    cont.replaceChildren(revisionCreador());
  }
}

// Poner un valor de la matriz. Si ya lo tenía otra característica, esa se queda
// con el valor de la matriz que sobra (con todo repartido, es un intercambio).
function ponerDeMatriz(valores, car, valor) {
  const antes = valores[car];
  const otra = CARS.find((c) => c !== car && valores[c] === valor);
  valores[car] = valor;
  if (!otra) return;
  const usados = CARS.filter((c) => c !== otra).map((c) => valores[c]);
  valores[otra] = MATRIZ.find((v) => !usados.includes(v)) ?? antes;
}

// Asignar la matriz estándar con desplegables: cada valor se usa una vez.
function matrizEstandar() {
  const b = S.pj.datos.build;
  return CARS.map((car) => {
    return el("label", { class: "campo" }, CAR_ES[car],
      el("select", { onchange: (e) => {
        ponerDeMatriz(b.ability_scores, car, Number(e.target.value)); pintarConstruccion(); pintarPaso({ id: "caracteristicas" }); cambio(true);
      } }, MATRIZ.map((v) => el("option", { value: v, text: String(v), selected: b.ability_scores[car] === v })),
      MATRIZ.includes(b.ability_scores[car]) ? null : el("option", { value: b.ability_scores[car], text: `${b.ability_scores[car]} (a mano)`, selected: true })));
  });
}

async function cambiarReglasCreador(ed) {
  if (S.modos.edicion === ed) return;
  const antes = S.modos.edicion;
  const pj = S.pj;
  await cambiarEdicion(ed);
  if (!pj || S.pj !== pj) return;  // ya se fue a otra pantalla
  pj.edicion = ed;
  ajustarAlCatalogo(antes);
  pintarHoja();
  await recalcular();
  if (S.pj === pj && document.querySelector(".modo-creador")) irAPaso(C.paso);
}

const _POR_EDICION = ["species_slug", "background_slug", "classes", "subclass_slug", "extra_subclass_slugs"];

// Tras cambiar de reglas, lo que no existe en la otra edición vuelve a algo
// válido. Lo que tenía con las reglas de antes se recuerda, así al volver a
// esas reglas recupera su raza, clase y trasfondo.
function ajustarAlCatalogo(edicionAntes) {
  const c = S.catalogo;
  const d = S.pj.datos;
  const b = d.build;
  d.por_edicion = d.por_edicion || {};
  if (edicionAntes) {
    d.por_edicion[edicionAntes] = JSON.parse(JSON.stringify({
      build: Object.fromEntries(_POR_EDICION.map((k) => [k, b[k]])),
      puntos_raza: d.puntos_raza || {}, puntos_trasfondo: d.puntos_trasfondo || {},
    }));
  }
  const guardado = d.por_edicion[S.modos.edicion];
  if (guardado) {
    Object.assign(b, JSON.parse(JSON.stringify(guardado.build)));
    d.puntos_raza = guardado.puntos_raza; d.puntos_trasfondo = guardado.puntos_trasfondo;
  }
  if (!c.especies.some((x) => x.slug === b.species_slug)) {
    b.species_slug = (c.especies.find((x) => x.slug === "human") || c.especies[0]).slug;
    d.puntos_raza = {};
  }
  const clases = Object.entries(b.classes).filter(([s]) => c.clases.some((x) => x.slug === s));
  b.classes = clases.length ? Object.fromEntries(clases) : { fighter: 1 };
  if (b.background_slug && !c.trasfondos.some((x) => x.slug === b.background_slug)) { b.background_slug = null; d.puntos_trasfondo = {}; }
  const subs = c.clases.flatMap((x) => x.subclases.map((s) => s.slug));
  if (b.subclass_slug && !subs.includes(b.subclass_slug)) b.subclass_slug = null;
  b.extra_subclass_slugs = (b.extra_subclass_slugs || []).filter((s) => subs.includes(s));
}

function selectorConFicha(tipo, lista, actual, alElegir, ayuda) {
  const caja = el("div", { class: "bloque selector-ficha" });
  const resultados = el("div", { class: "opciones-lista", role: "listbox" });
  const fichaCaja = el("div", { class: "ficha" }, el("p", { class: "ayuda", text: "Elegí una opción para ver qué da." }));
  let elegido = actual;
  let q = "";
  // Filtro por libro y orden, como en Consultar. Se recuerdan por tipo.
  S.selFiltro = S.selFiltro || {};
  const F = S.selFiltro[tipo] = S.selFiltro[tipo] || { libro: "", orden: "alfa", abiertas: new Set() };
  const libros = [...new Set(lista.map((o) => o.libro).filter(Boolean))].sort((a, b) => ordenLibro(a).localeCompare(ordenLibro(b), "es"));
  if (!libros.includes(F.libro)) F.libro = "";
  const alfa = (x, y) => normal(x.nombre).localeCompare(normal(y.nombre), "es");
  const pintarLista = () => {
    const nq = normal(q.trim());
    const filas = filtrarYOrdenar(lista, q.trim(), (o) => !F.libro || o.libro === F.libro, 1000)
      .sort((x, y) => (nq ? normal(y.nombre).startsWith(nq) - normal(x.nombre).startsWith(nq) : 0) || alfa(x, y));
    const boton = (o) => el("button", {
      type: "button", role: "option", class: `opcion${o.slug === elegido ? " elegida" : ""}`, "aria-selected": o.slug === elegido ? "true" : "false",
      onclick: () => { elegido = o.slug; pintarLista(); mostrarFicha(o.slug); alElegir(o.slug); },
    }, el("span", { text: o.nombre }),
    o.libro && libros.length > 1 && F.orden !== "libro" && !normal(o.nombre).includes(normal(libroCorto(o.libro))) ? el("small", { class: "ayuda", text: ` ${libroCorto(o.libro)}` }) : "",
    o.subclases && o.subclases.length ? el("small", { class: "ayuda", text: ` · ${o.subclases.length} ${o.subclases.length === 1 ? "subclase" : "subclases"}` }) : "");
    if (F.orden === "libro" && libros.length > 1) {
      // Por libro: un título por libro, el Manual primero.
      const grupos = agrupar(filas, (o) => ordenLibro(o.libro));
      resultados.replaceChildren(...grupos.flatMap(([, os]) => [
        el("h4", { class: "comp-grupo", text: `${os[0].libro ? libroCorto(os[0].libro) : "Sin libro"} (${os.length})` }), ...os.map(boton)]));
    } else if (tipo === "especie" && typeof familiaDe === "function") {
      // Razas agrupadas por familia: "Elfo" se abre y muestra todos los elfos.
      const orden = agrupar(filas, familiaDe);
      resultados.replaceChildren(...orden.map(([fam, os]) => os.length === 1 ? boton(os[0])
        : el("details", { class: "comp-familia", open: F.abiertas.has(fam) || !!q.trim() || !!F.libro || os.some((o) => o.slug === elegido) },
          el("summary", { text: `${fam} · ${os.length} variantes`,
            // El clic llega antes de abrir o cerrar. Se recuerda porque el paso se
            // vuelve a dibujar cuando contesta el motor, y la familia se cerraba sola.
            onclick: (e) => { if (e.currentTarget.parentElement.open) F.abiertas.delete(fam); else F.abiertas.add(fam); } }),
          ...os.map(boton))));
    } else {
      resultados.replaceChildren(...filas.map(boton));
    }
    if (!filas.length) resultados.append(el("p", { class: "ayuda", style: "padding:.5rem", text: "No hay resultados." }));
  };
  const filtros = libros.length > 1 ? el("div", { class: "comp-filtros selector-filtros" },
    el("label", { class: "campo" }, "Libro",
      el("select", { "aria-label": "Libro", onchange: (e) => { F.libro = e.target.value; pintarLista(); } },
        el("option", { value: "", text: "Todos" }),
        libros.map((l) => el("option", { value: l, text: libroCorto(l), selected: F.libro === l })))),
    el("label", { class: "campo" }, "Ordenar",
      el("select", { "aria-label": "Ordenar", onchange: (e) => { F.orden = e.target.value; pintarLista(); } },
        el("option", { value: "alfa", text: tipo === "especie" ? "Alfabético, por familia" : "Alfabético", selected: F.orden !== "libro" }),
        el("option", { value: "libro", text: "Por libro", selected: F.orden === "libro" })))) : "";
  const mostrarFicha = async (slug) => {
    if (!slug) return;
    fichaCaja.replaceChildren(el("p", { class: "ayuda", text: "Cargando…" }));
    const f = await ficha(tipo, slug);
    if (elegido !== slug) return;
    fichaCaja.replaceChildren(...(f ? pintarFicha(f) : [el("p", { class: "ayuda", text: "No hay ficha para esto." })]));
  };
  const buscar = el("input", { type: "search", placeholder: "Buscar…", "aria-label": "Buscar",
    oninput: (e) => { q = e.target.value; pintarLista(); } });
  pintarLista();
  mostrarFicha(elegido);
  caja.append(el("p", { class: "ayuda intro", text: ayuda }),
    el("div", { class: "selector-grilla" }, el("div", { class: "selector-col" }, buscar, filtros, resultados), fichaCaja));
  setTimeout(() => { const n = resultados.querySelector(".elegida"); if (n) n.scrollIntoView({ block: "nearest" }); }, 0);
  return caja;
}

function pintarFicha(f) {
  const datos = [];
  const fila = (t, v) => { if (v !== null && v !== undefined && v !== "" && !(Array.isArray(v) && !v.length)) datos.push(el("li", {}, el("b", { text: `${t}: ` }), Array.isArray(v) ? v.join(", ") : String(v))); };
  if (f.tipo === "especie") {
    fila("Tamaño", f.tamano);
    fila("Velocidad", `${f.velocidad} pies` + Object.entries(f.movimiento).map(([k, v]) => `, ${k} ${v} pies`).join(""));
    fila("Visión en la oscuridad", f.vision_oscuridad ? `${f.vision_oscuridad} pies` : null);
    const bonos = Object.entries(f.caracteristicas_fijas).map(([k, v]) => `${k} +${v}`);
    if (f.puntos) bonos.push(`${f.puntos} punto${f.puntos > 1 ? "s" : ""} a repartir (máx. +${f.tope} cada una)`);
    fila("Características", bonos);
    fila("Habilidades", f.habilidades);
    fila("Resistencias", f.resistencias);
    fila("Armas", f.armas);
    fila("Herramientas", f.herramientas);
    fila("Idiomas", f.idiomas);
    fila("A elección", f.a_eleccion);
  } else if (f.tipo === "clase") {
    fila("Dado de golpe", f.dado_golpe);
    fila("Característica principal", f.caracteristica_principal);
    fila("Salvaciones", f.salvaciones);
    fila("Armaduras", f.armaduras.length ? f.armaduras : ["ninguna"]);
    fila("Armas", f.armas);
    fila("Herramientas", f.herramientas);
    fila("A elección", f.a_eleccion);
    fila("Conjuros", f.conjuros ? `${f.conjuros.tipo}${f.conjuros.caracteristica ? " · " + f.conjuros.caracteristica : ""}` : "no lanza");
    fila("Subclase", f.nivel_subclase ? `desde nivel ${f.nivel_subclase}` : null);
  } else if (f.tipo === "trasfondo") {
    fila("Habilidades", f.habilidades);
    fila("Herramientas", f.herramientas);
    // En 2024 los idiomas son de origen (Común y dos más), no del trasfondo.
    if (S.modos.edicion === "2014") fila("Idiomas", f.idiomas_a_eleccion ? [...f.idiomas, `${f.idiomas_a_eleccion} a elección`] : f.idiomas);
    if (f.mejora) fila("Mejora de características", `${f.mejora.puntos} puntos entre ${f.mejora.caracteristicas.join(", ")} (máx. +${f.mejora.tope})`);
    if (f.dote && !f.dote.descripcion) fila("Dote", f.dote.nombre);
  }
  // Fichas del compendio: pares etiqueta/valor ya armados en el motor.
  for (const [t, v] of f.datos || []) fila(t, v);
  const secciones = (f.secciones || []).flatMap((s) => [el("h4", { text: s.titulo }),
    ...s.filas.map((r) => el("details", { class: "rasgo", open: s.filas.length <= 6 }, el("summary", {}, r.nombre), el("p", { text: r.descripcion || "Sin descripción." })))]);
  const rasgos = (f.rasgos || []).map((r) => el("details", { class: "rasgo" },
    el("summary", {}, r.nivel ? el("span", { class: "etiqueta", text: `Nv ${r.nivel}` }) : null, " ", r.nombre),
    el("p", { text: r.descripcion || "Sin descripción." })));
  return [
    el("h3", { text: f.nombre }),
    f.subtitulo ? el("p", { class: "subtitulo-ficha", text: f.subtitulo }) : null,
    datos.length ? el("ul", { class: "datos-ficha" }, datos) : null,
    f.dote && f.dote.descripcion ? el("details", { class: "rasgo" }, el("summary", {}, `Dote: ${f.dote.nombre}`), el("p", { text: f.dote.descripcion })) : null,
    rasgos.length ? el("h4", { text: f.tipo === "especie" ? "Rasgos" : "Rasgos por nivel" }) : null,
    ...rasgos,
    ...secciones,
    f.descripcion && f.datos ? el("div", { class: "texto-ficha" }, el("h4", { text: "Descripción" }), el("p", { text: f.descripcion })) : null,
    f.descripcion && !f.datos ? el("details", { class: "rasgo" }, el("summary", {}, "Texto completo"), el("p", { text: f.descripcion })) : null,
  ].filter(Boolean);
}

function revisionCreador() {
  const pend = [...document.querySelectorAll(".lista-elecciones .eleccion")]
    .filter((x) => { const c = x.querySelector(".cuenta"); return c && !c.classList.contains("ok"); })
    .map((x) => x.querySelector("h3").firstChild.textContent);
  const conj = S.hoja ? S.hoja.conjuros_clase.filter((cc) => cc.trucos > 0 || cc.cantidad > 0) : [];
  const porClase = conjurosPorClase();
  for (const cc of conj) {
    const n = cuentaConjuros(cc, porClase[cc.clase] || []);
    if (n.trucos < cc.trucos) pend.push(`${cc.nombre}: faltan ${cc.trucos - n.trucos} truco(s)`);
    if (n.otros < cc.cantidad) pend.push(`${cc.nombre}: faltan ${cc.cantidad - n.otros} conjuro(s)`);
  }
  const b = S.pj.datos.build;
  if (!S.pj.nombre || S.pj.nombre === "Nuevo personaje") pend.push("Nombre (paso 1)");
  if (!b.background_slug) pend.push("Trasfondo sin elegir");
  const info = S.catalogo.clases.find((x) => x.slug === Object.keys(b.classes)[0]);
  if (info && info.subclases.length && Object.values(b.classes)[0] >= (info.nivel_subclase || 1) && !subclaseDe(b, info.slug)) pend.push("Subclase sin elegir");
  const error = document.querySelector(".error-motor");
  const errorTxt = error && !error.hidden ? error.textContent : "";
  const H = S.hoja;
  return el("div", { class: "bloque" },
    el("h2", { text: S.pj.nombre }),
    el("p", { class: "resumen-creador", text: `${resumen()} · Reglas ${S.modos.edicion}` }),
    H ? el("ul", { class: "datos-ficha" },
      el("li", {}, el("b", { text: "Características: " }), H.caracteristicas.map((c) => `${CAR_CORTA[c.slug]} ${c.valor} (${signo(c.mod)})`).join(" · ")),
      el("li", {}, el("b", { text: "Habilidades con competencia: " }), H.habilidades.filter((h) => h.competente).map((h) => `${h.nombre} ${signo(h.bono)}`).join(", ") || "ninguna"),
      el("li", {}, el("b", { text: "Ataques: " }), H.ataques.map((a) => `${a.nombre} ${signo(a.bono)}`).join(", ") || "sin armas")) : null,
    errorTxt ? el("p", { class: "error-motor", text: errorTxt }) : null,
    pend.length
      ? el("div", {}, el("p", {}, el("b", { text: "Falta completar:" })), el("ul", {}, pend.map((t) => el("li", { text: t }))),
        el("p", { class: "ayuda", text: "Podés tocar el paso arriba para completarlo, o seguir igual y terminarlo en la hoja." }))
      : el("p", { class: "ok-creador", text: "✓ Todo elegido. Tu personaje está listo." }));
}

// ------------------------------------------------------------------ subir de nivel

// Requisitos de multiclase (PHB 2014 y 2024): 13 en estas características,
// tanto en las clases que ya tiene como en la nueva. "o" = alcanza una.
const REQUISITO_MULTICLASE = {
  barbarian: [["str"]], bard: [["cha"]], cleric: [["wis"]], druid: [["wis"]],
  fighter: [["str", "dex"]], monk: [["dex"], ["wis"]], paladin: [["str"], ["cha"]],
  ranger: [["dex"], ["wis"]], rogue: [["dex"]], sorcerer: [["cha"]], warlock: [["cha"]],
  wizard: [["int"]], artificer: [["int"]],
};

function cumpleRequisito(slug) {
  const req = REQUISITO_MULTICLASE[slug];
  if (!req || !S.hoja) return true;
  const val = Object.fromEntries(S.hoja.caracteristicas.map((c) => [c.slug, c.valor]));
  return req.every((alguna) => alguna.some((c) => (val[c] || 0) >= 13));
}

function textoRequisito(slug) {
  const req = REQUISITO_MULTICLASE[slug];
  if (!req) return "";
  return req.map((alguna) => alguna.map((c) => `${CAR_ES[c]} 13`).join(" o ")).join(" y ");
}

function pasosSubir() {
  const pasos = [
    { id: "subir-clase", titulo: "Clase" },
    { id: "subir-pg", titulo: "Puntos de golpe" },
    { id: "subir-novedades", titulo: "Qué gana" },
    { id: "elecciones", titulo: "Elecciones" },
  ];
  const lanza = S.hoja ? S.hoja.conjuros_clase.some((cc) => cc.trucos > 0 || cc.cantidad > 0) : false;
  if (lanza) pasos.push({ id: "conjuros", titulo: "Conjuros" });
  pasos.push({ id: "subir-listo", titulo: "Listo" });
  return pasos;
}

function iniciarSubida() {
  const d = S.pj.datos;
  C.subida = { antes: JSON.parse(JSON.stringify(d)), clase: null, nivelAntes: totalNivel(d.build.classes) };
}

function totalNivel(clases) { return Object.values(clases).reduce((a, n) => a + n, 0); }

function cancelarSubida() {
  // Nada de la subida llegó al servidor (ver programarGuardar): alcanza con
  // volver a los datos de antes y abrir la hoja.
  clearTimeout(S.timerGuardar);
  S.timerGuardar = null;
  S.pj.datos = C.subida.antes;
  C.subida.terminada = true;
  location.hash = `#pj/${S.pj.id}`;
}

// Aplica la subida a la clase elegida (o la cambia si ya se había elegido otra).
function aplicarSubida(slug) {
  const d = S.pj.datos;
  const antes = C.subida.antes;
  d.build.classes = JSON.parse(JSON.stringify(antes.build.classes));
  d.hp_tiradas = JSON.parse(JSON.stringify(antes.hp_tiradas || {}));
  d.build.classes[slug] = (d.build.classes[slug] || 0) + 1;
  C.subida.clase = slug;
  C.subida.tirada = null;
  pintarConstruccion();
  cambio(true);
}

function pintarPasoSubir(paso) {
  if (!S.pj) return;
  const cont = panel("creador");
  const d = S.pj.datos;
  const c = S.catalogo;
  const sub = C.subida;
  const nuevoNivel = sub.nivelAntes + 1;
  if (paso.id !== "subir-clase" && !sub.clase) {
    cont.replaceChildren(el("div", { class: "bloque" },
      el("p", { text: "Primero elegí en qué clase sube, en el paso 1." }),
      el("button", { type: "button", class: "boton", text: "Ir al paso 1", onclick: () => irAPaso(0) })));
    return;
  }
  if (paso.id === "subir-clase") {
    if (sub.nivelAntes >= 20) {
      cont.replaceChildren(el("div", { class: "bloque" }, el("p", { text: "Este personaje ya está en nivel 20, el máximo." })));
      return;
    }
    const actuales = Object.keys(sub.antes.build.classes);
    const tarjeta = (slug, titulo, texto, ok) => el("button", {
      type: "button", class: `tarjeta-opcion${sub.clase === slug ? " elegida" : ""}`,
      onclick: () => { aplicarSubida(slug); irAPaso(C.paso); },
    }, el("b", { text: titulo }), el("span", { text: texto }), ok === false ? el("span", { class: "alerta", text: "No cumple el requisito de multiclase (se puede igual, avisale a tu DM)." }) : null);
    const propias = actuales.map((slug) => tarjeta(slug, `${nombreDe(c.clases, slug)} ${sub.antes.build.classes[slug] + 1}`, "Seguir en esta clase.", true));
    const otras = c.clases.filter((x) => !actuales.includes(x.slug));
    const nueva = el("select", { "aria-label": "Nueva clase", onchange: (e) => { if (e.target.value) { aplicarSubida(e.target.value); irAPaso(C.paso); } } },
      el("option", { value: "", text: "— elegí una clase nueva —" }),
      otras.map((x) => el("option", { value: x.slug, text: `${x.nombre} (pide ${textoRequisito(x.slug) || "nada"})`, selected: sub.clase === x.slug })));
    const actualesOk = actuales.every(cumpleRequisito);
    const elegidaNueva = sub.clase && !actuales.includes(sub.clase);
    cont.replaceChildren(el("div", { class: "bloque" },
      el("h2", { text: `Subir a nivel ${nuevoNivel}` }),
      el("p", { class: "ayuda intro", text: "Elegí en qué clase sube. Para multiclase, elegí una clase nueva abajo." }),
      el("div", { class: "opciones-reglas" }, propias),
      el("h3", { text: "Multiclase", style: "margin-top:1rem" }),
      el("p", { class: "ayuda", text: "Para tomar una clase nueva hace falta 13 en sus características principales y en las de las clases que ya tenés." }),
      el("div", { class: "campos" }, el("label", { class: "campo" }, "Clase nueva", nueva)),
      elegidaNueva && (!cumpleRequisito(sub.clase) || !actualesOk)
        ? el("p", { class: "alerta", text: `No cumple el requisito: ${[sub.clase, ...actuales].filter((s) => !cumpleRequisito(s)).map((s) => `${nombreDe(c.clases, s)} pide ${textoRequisito(s)}`).join(" · ")}. Se puede igual si tu DM lo permite.` })
        : null));
    return;
  }
  if (paso.id === "subir-pg") {
    const slug = sub.clase;
    const info = c.clases.find((x) => x.slug === slug);
    const dado = info ? parseInt(info.dado_golpe.slice(1), 10) : 8;
    const conMod = S.hoja ? S.hoja.caracteristicas.find((x) => x.slug === "con").mod : 0;
    const promedio = dado / 2 + 1;
    const guardarTirada = (v) => {
      sub.tirada = v;
      const t = d.hp_tiradas = JSON.parse(JSON.stringify(sub.antes.hp_tiradas || {}));
      if (v !== null) {
        // Los niveles anteriores sin tirada guardada quedan con el promedio.
        const esPrimera = Object.keys(d.build.classes)[0] === slug;
        const hacen = d.build.classes[slug] - (esPrimera ? 1 : 0);
        const previas = (t[slug] || []).slice(0, hacen - 1);
        while (previas.length < hacen - 1) previas.push(promedio);
        t[slug] = [...previas, v];
      }
      cambio(true);
      pintarPasoSubir(paso);
    };
    const tirar = () => guardarTirada(1 + Math.floor(Math.random() * dado));
    const elegido = sub.tirada;
    cont.replaceChildren(el("div", { class: "bloque" },
      el("h2", { text: "Puntos de golpe" }),
      el("p", { class: "ayuda intro", text: `Dado de golpe de ${nombreDe(c.clases, slug)}: d${dado}. Se suma el modificador de Constitución (${signo(conMod)}), con un mínimo de 1.` }),
      el("div", { class: "opciones-reglas" },
        el("button", { type: "button", class: `tarjeta-opcion${elegido === null ? " elegida" : ""}`, onclick: () => guardarTirada(null) },
          el("b", { text: `Promedio: +${Math.max(1, promedio + conMod)}` }), el("span", { text: `${promedio} fijo ${signo(conMod)} de Constitución.` })),
        el("button", { type: "button", class: `tarjeta-opcion${elegido !== null ? " elegida" : ""}`, onclick: tirar },
          el("b", { text: elegido !== null ? `Tirada: ${elegido} → +${Math.max(1, elegido + conMod)}` : `Tirar 1d${dado}` }),
          el("span", { text: elegido !== null ? "Tocá de nuevo para volver a tirar." : "Nat20 tira el dado por vos." }))),
      el("label", { class: "campo", style: "max-width:16rem;margin-top:.75rem" }, "O poné lo que sacaste con tu dado",
        el("input", { type: "number", min: 1, max: dado, value: elegido ?? "",
          onchange: (e) => { const v = parseInt(e.target.value, 10); guardarTirada(v >= 1 && v <= dado ? v : null); } })),
      S.hoja ? el("p", { class: "ayuda", text: `Puntos de golpe máximos ahora: ${S.hoja.member.hp_max}.` }) : null));
    return;
  }
  if (paso.id === "subir-novedades") {
    const slug = sub.clase;
    const nivelClase = d.build.classes[slug];
    const info = c.clases.find((x) => x.slug === slug);
    const caja = el("div", { class: "bloque" }, el("h2", { text: `${nombreDe(c.clases, slug)} nivel ${nivelClase}` }),
      el("p", { class: "ayuda", text: "Cargando…" }));
    cont.replaceChildren(caja);
    const partes = [];
    if (info && info.subclases.length && nivelClase >= (info.nivel_subclase || 1)) {
      const actual = subclaseDe(d.build, slug);
      if (!actual || nivelClase === info.nivel_subclase) {
        partes.push(selectorConFicha("subclase", info.subclases, actual, (s) => {
          ponerSubclase(d.build, slug, s); pintarConstruccion(); cambio(true); pintarPaso(paso);
        }, `En este nivel ${nombreDe(c.clases, slug)} elige subclase.`));
      }
    }
    const suya = subclaseDe(d.build, slug);
    Promise.all([ficha("clase", slug), suya ? ficha("subclase", suya) : null]).then(([fc, fs]) => {
      const nuevos = [
        ...((fc && fc.rasgos) || []).filter((r) => r.nivel === nivelClase),
        ...((fs && fs.clase === slug && fs.rasgos) || []).filter((r) => r.nivel === nivelClase),
      ];
      caja.replaceChildren(el("h2", { text: `${nombreDe(c.clases, slug)} nivel ${nivelClase}` }),
        el("p", { class: "ayuda intro", text: nuevos.length ? "Lo nuevo de este nivel:" : "Este nivel no trae rasgos nuevos de clase (puede traer espacios de conjuro o mejoras)." }),
        ...nuevos.map((r) => el("details", { class: "rasgo", open: true }, el("summary", {}, r.nombre), el("p", { text: r.descripcion || "" }))),
        S.hoja ? el("p", { class: "ayuda", text: `Bono de competencia: ${signo(S.hoja.bono_competencia)} · Puntos de golpe máximos: ${S.hoja.member.hp_max}` }) : null);
    });
    cont.append(...partes);
    return;
  }
  if (paso.id === "subir-listo") {
    cont.replaceChildren(revisionCreador());
    const h = cont.querySelector("h2");
    if (h) h.textContent = `${S.pj.nombre}: nivel ${totalNivel(d.build.classes)}`;
  }
}

function botonSubirNivel() {
  const total = totalNivel(S.pj.datos.build.classes);
  return el("a", { class: "boton chico boton-subir", href: `#subir/${S.pj.id}`, text: total >= 20 ? "Nivel 20" : `Subir a nivel ${total + 1}`,
    "aria-disabled": total >= 20 ? "true" : null, onclick: (e) => { if (total >= 20) e.preventDefault(); } });
}
