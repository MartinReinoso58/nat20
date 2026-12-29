"use strict";
// Contenido propio y modos: los interruptores de homebrew y de modo edición,
// tu contenido propio (copiado de algo oficial y cambiado) y tus cambios a lo
// oficial. Usa /v1/modos, /v1/homebrew/... y /v1/ediciones/...

const CATEGORIAS = {
  species: { nombre: "Raza / especie", seccion: "razas", lista: () => S.catalogo.especies },
  classes: { nombre: "Clase", seccion: "clases", lista: () => S.catalogo.clases },
  subclasses: { nombre: "Subclase", seccion: "subclases", lista: () => S.catalogo.clases.flatMap((c) => c.subclases) },
  backgrounds: { nombre: "Trasfondo", seccion: "trasfondos", lista: () => S.catalogo.trasfondos },
  feats: { nombre: "Dote", seccion: "dotes", lista: () => S.catalogo.dotes },
  spells: { nombre: "Conjuro", seccion: "conjuros", lista: () => S.catalogo.conjuros.filter((c) => !c.repetido) },
  items: { nombre: "Objeto", seccion: "objetos", lista: () => S.catalogo.objetos },
  monsters: { nombre: "Monstruo", seccion: "monstruos", lista: () => (K.extra ? K.extra.monstruos : []) },
  conditions: { nombre: "Estado", seccion: "estados", lista: () => (K.extra ? K.extra.estados : []), soloEdicion: true },
  features: { nombre: "Rasgo", lista: () => [], soloPropio: true },
};
const SECCION_A_CATEGORIA = Object.fromEntries(Object.entries(CATEGORIAS).filter(([, c]) => c.seccion).map(([k, c]) => [c.seccion, k]));

// Nombres en español de los campos que se pueden cambiar con el formulario.
const CAMPOS = {
  name: "Nombre", description: "Descripción", hp: "Puntos de golpe", hp_dice: "Dados de golpe", ac: "CA",
  cr: "Desafío (VD)", proficiency_bonus: "Bono de competencia", alignment: "Alineamiento",
  creature_type: "Tipo de criatura", creature_size: "Tamaño", legendary_resistance_uses: "Resistencias legendarias por día",
  legendary_action_uses: "Acciones legendarias por ronda", level: "Nivel", school: "Escuela", ritual: "Ritual",
  concentration: "Concentración", weight: "Peso (lb)", cost_gp: "Precio (po)", rarity: "Rareza",
  requires_attunement: "Requiere sintonía", magical_bonus: "Bono mágico", base_ac: "CA base",
  dex_bonus_max: "Destreza máxima a la CA", stealth_disadvantage: "Desventaja en Sigilo", strength_min: "Fuerza mínima",
  spellcasting_ability: "Característica para conjuros", magical: "Mágico", repeatable: "Repetible", category: "Categoría", hit_die: "Dado de golpe",
  ability_scores: "Características", movement: "Velocidad (pies)", senses: "Sentidos (pies)",
  str: "Fuerza", dex: "Destreza", con: "Constitución", int: "Inteligencia", wis: "Sabiduría", cha: "Carisma",
  walk: "caminar", fly: "volar", swim: "nadar", climb: "trepar", burrow: "excavar", hover: "flota",
  darkvision: "visión en la oscuridad", blindsight: "vista ciega", tremorsense: "sentir vibraciones",
  truesight: "visión verdadera", passive_perception: "Percepción pasiva",
};
const NO_EDITABLES = new Set(["slug", "foundry_uuid", "entry_kind", "item_kind", "provenance", "review", "class_identifier"]);

async function vistaPropio(ruta) {
  if (!(await salirDelPersonaje())) return;
  S.pj = null;
  const [modo, a, b] = (ruta || "").split("/");
  const nav = S.nav;
  const poner = (nodo) => { if (nav === S.nav) document.getElementById("vista").replaceChildren(nodo); };
  if (!K.extra || K.edicion !== S.modos.edicion) { K.extra = await api("GET", "/v1/interfaz/compendio"); K.edicion = S.modos.edicion; K.filtros = {}; }
  if (modo === "copiar") return poner(await pantallaCopiar(a, b));
  if (modo === "editar") return poner(await pantallaEditar({ tipo: "propio", slug: a }));
  if (modo === "oficial") return poner(await pantallaEditar({ tipo: "oficial", categoria: a, slug: b }));
  poner(await pantallaPropio());
}

async function pantallaPropio() {
  S.modos = await api("GET", "/v1/modos");
  const [{ entradas }, { ediciones }] = await Promise.all([api("GET", "/v1/homebrew/detalle"), api("GET", "/v1/ediciones")]);
  const interruptor = (clave, titulo, texto) => el("label", { class: "interruptor" },
    el("input", { type: "checkbox", checked: !!S.modos[clave], onchange: async (e) => {
      await api("PUT", "/v1/modos", { [clave]: e.target.checked });
      await refrescarContenido();
      aviso(`${titulo}: ${e.target.checked ? "prendido" : "apagado"}.`);
      navegar();
    } }),
    el("span", {}, el("b", { text: titulo }), el("small", { class: "ayuda", text: texto })));
  const ed = S.modos.edicion;
  const propias = entradas.map((e) => el("tr", { class: e.en_uso ? "" : "apagada" },
    el("td", {}, el("a", { href: `#propio/editar/${e.slug}`, text: e.name })),
    el("td", { text: (CATEGORIAS[e.category] || {}).nombre || e.category }),
    el("td", { text: e.edicion === "ambas" ? "2014 y 2024" : e.edicion }),
    el("td", {}, el("label", { class: "chico-check" }, el("input", { type: "checkbox", checked: e.activo, onchange: async (ev) => {
      await api("PATCH", `/v1/homebrew/${e.slug}`, { activo: ev.target.checked }); await refrescarContenido(); navegar();
    } }), " activo")),
    el("td", { class: "ayuda", text: e.en_uso ? "en uso" : !S.modos.homebrew ? "modo homebrew apagado" : !e.activo ? "apagado" : `no es de ${ed}` }),
    el("td", {}, el("button", { type: "button", class: "boton chico peligro", text: "Borrar", onclick: async () => {
      if (!confirm(`¿Borrar «${e.name}»? No se puede deshacer.`)) return;
      await api("DELETE", `/v1/homebrew/${e.slug}`); await refrescarContenido(); aviso("Borrado."); navegar();
    } }))));
  const cambios = ediciones.map((c) => el("tr", { class: c.activo && S.modos.edicion_contenido ? "" : "apagada" },
    el("td", {}, el("a", { href: `#propio/oficial/${c.category}/${c.slug}`, text: nombreOficial(c.category, c.slug) })),
    el("td", { text: (CATEGORIAS[c.category] || {}).nombre || c.category }),
    el("td", { text: c.edicion }),
    el("td", {}, el("label", { class: "chico-check" }, el("input", { type: "checkbox", checked: c.activo, onchange: async (ev) => {
      await api("PATCH", `/v1/ediciones/${c.category}/${c.slug}`, { activo: ev.target.checked, edicion: c.edicion }); await refrescarContenido(); navegar();
    } }), " activo")),
    el("td", { class: "ayuda", text: c.nota || Object.keys(c.parche).map((k) => CAMPOS[k] || k).join(", ") }),
    el("td", {}, el("button", { type: "button", class: "boton chico peligro", text: "Volver al libro", onclick: async () => {
      if (!confirm("¿Quitar este cambio y volver a lo oficial?")) return;
      await api("DELETE", `/v1/ediciones/${c.category}/${c.slug}?edicion=${c.edicion}`); await refrescarContenido(); aviso("Vuelve a ser como el libro."); navegar();
    } }))));
  return el("section", { class: "propio" },
    el("div", { class: "bienvenida" }, el("h1", { text: "Contenido propio" }),
      el("p", { text: "Tus razas, clases, conjuros, objetos y monstruos, y tus reglas de la casa sobre lo oficial. Nunca se toca el contenido de los libros: se guarda aparte y se puede apagar." })),
    el("div", { class: "bloque" }, el("h2", { text: "Modos" }),
      interruptor("homebrew", "Modo homebrew", `Usar tu contenido propio (${S.modos.contenido_propio_en_uso} de ${S.modos.contenido_propio} en uso con las reglas ${ed}).`),
      interruptor("edicion_contenido", "Modo edición", `Usar tus cambios a lo oficial (${S.modos.ediciones} en ${ed}) y los ajustes a mano de los personajes. Apagado, todo se juega como dice el libro.`)),
    bloqueCargarArchivo(),
    el("div", { class: "bloque" }, el("h2", { text: "Crear algo propio" }),
      el("p", { class: "ayuda", text: "Elegí algo oficial parecido, copialo con otro nombre y cambiá lo que quieras. También se puede, desde el Compendio, tocar «Copiar como propio» en cualquier ficha." }),
      selectorOficial("Copiar", (cat, slug) => { location.hash = `#propio/copiar/${cat}/${slug}`; }, (k) => !CATEGORIAS[k].soloEdicion)),
    el("div", { class: "bloque" }, el("h2", { text: `Tu contenido propio (${entradas.length})` }),
      entradas.length ? el("table", { class: "tabla" }, el("tr", {}, ["Nombre", "Tipo", "Reglas", "", "Estado", ""].map((t) => el("th", { text: t }))), propias)
        : el("p", { class: "ayuda", text: "Todavía no creaste nada." })),
    bloqueGuardarArchivo(entradas),
    el("div", { class: "bloque" }, el("h2", { text: "Cambios a lo oficial (reglas de la casa)" }),
      el("p", { class: "ayuda", text: "Cambiá algo oficial sin copiarlo (un goblin con más vida, una armadura con otra CA). Se guarda solo lo que cambiaste, para cada edición de reglas por separado." }),
      selectorOficial("Cambiar", (cat, slug) => { location.hash = `#propio/oficial/${cat}/${slug}`; }, (k) => !CATEGORIAS[k].soloPropio, true),
      ediciones.length ? el("table", { class: "tabla" }, el("tr", {}, ["Qué", "Tipo", "Reglas", "", "Qué cambia", ""].map((t) => el("th", { text: t }))), cambios)
        : el("p", { class: "ayuda", text: "Sin cambios: todo es como en los libros." })));
}

function nombreOficial(cat, slug) {
  const c = CATEGORIAS[cat];
  const o = c && c.lista().find((x) => x.slug === slug);
  return o ? o.nombre : slug;
}

// Tipo + buscador de algo oficial (o propio, para copiar) + botón.
function selectorOficial(textoBoton, alElegir, filtroCat, soloOficial) {
  let cat = "monsters";
  let elegido = null;
  const res = el("div", { class: "resultados" });
  const buscar = el("input", { type: "search", placeholder: "Buscar por nombre…", oninput: () => pintar() });
  const pintar = () => {
    const q = buscar.value.trim();
    const todos = q ? CATEGORIAS[cat].lista() : [...CATEGORIAS[cat].lista()].sort((x, y) => x.nombre.localeCompare(y.nombre, "es"));
    const lista = filtrarYOrdenar(todos, q, (o) => !soloOficial || !o.slug.startsWith("hb-"), 5000);
    res.replaceChildren(...lista.map((o) => el("div", { class: `resultado${elegido === o.slug ? " elegido" : ""}` },
      el("span", { text: o.nombre }),
      el("button", { type: "button", class: "boton chico", text: textoBoton, onclick: () => alElegir(cat, o.slug) }))));
    if (!lista.length) res.append(el("p", { class: "ayuda", text: "Nada con ese nombre." }));
  };
  const tipo = el("select", { onchange: (e) => { cat = e.target.value; pintar(); } },
    Object.entries(CATEGORIAS).filter(([k]) => filtroCat(k) && CATEGORIAS[k].lista().length)
      .map(([k, c]) => el("option", { value: k, text: c.nombre, selected: k === cat })));
  pintar();
  return el("div", { class: "selector-oficial" }, el("div", { class: "campos" }, el("label", { class: "campo" }, "Tipo", tipo), el("label", { class: "campo" }, "Buscar", buscar)), res);
}

async function pantallaCopiar(cat, slug) {
  const c = CATEGORIAS[cat];
  const origen = c ? c.lista().find((o) => o.slug === slug) : null;
  if (!origen) return el("div", { class: "bloque" }, el("p", { class: "error-motor", text: "No encontré eso con estas reglas." }), el("a", { href: "#propio", class: "boton sec", text: "Volver" }));
  const nombre = el("input", { type: "text", value: `${origen.nombre.replace(/ \(.*\)$/, "")} (propio)`, class: "nombre-propio" });
  const edicion = el("select", {}, [["ambas", "2014 y 2024"], ["2014", "Solo 2014"], ["2024", "Solo 2024"]].map(([v, t]) => el("option", { value: v, text: t, selected: v === S.modos.edicion })));
  const error = el("p", { class: "error-motor", hidden: true });
  return el("section", { class: "propio" },
    el("div", { class: "bloque" }, el("h2", { text: `Copiar «${origen.nombre}» como ${c.nombre.toLowerCase()} propio` }),
      el("div", { class: "campos" }, el("label", { class: "campo" }, "Nombre nuevo", nombre), el("label", { class: "campo" }, "Aparece con las reglas", edicion)),
      error,
      el("div", { class: "acciones" },
        el("button", { type: "button", class: "boton", text: "Crear y editar", onclick: async () => {
          try {
            const r = await api("POST", `/v1/homebrew/${cat}/desde/${slug}`, { nombre: nombre.value.trim() || origen.nombre, edicion: edicion.value });
            if (!S.modos.homebrew) await api("PUT", "/v1/modos", { homebrew: true });
            await refrescarContenido();
            aviso(S.modos.homebrew ? "Creado." : "Creado. Prendí el modo homebrew para que se use.");
            location.hash = `#propio/editar/${r.slug}`;
          } catch (e) { error.hidden = false; error.textContent = `No se pudo: ${traducirError(e.message)}`; }
        } }),
        el("a", { href: "#propio", class: "boton sec", text: "Cancelar" }))));
}

// El editor: formulario con los campos simples y, aparte, todo en JSON.
async function pantallaEditar(meta) {
  let entrada, oficial = null, categoria, titulo, guardada = null;
  try {
    if (meta.tipo === "propio") {
      const r = await api("GET", `/v1/homebrew/entrada/${meta.slug}`);
      entrada = r.raw; categoria = r.category;
      titulo = `${r.name} · ${(CATEGORIAS[categoria] || {}).nombre || categoria} propio`;
    } else {
      const r = await api("GET", `/v1/ediciones/${meta.categoria}/${meta.slug}`);
      entrada = r.editada; oficial = r.oficial; categoria = meta.categoria; guardada = r.guardada;
      titulo = `${nombreOficial(categoria, meta.slug)} · cambios a lo oficial (reglas ${r.edicion})`;
    }
  } catch (e) {
    return el("div", { class: "bloque" }, el("p", { class: "error-motor", text: "No encontré eso." }), el("a", { href: "#propio", class: "boton sec", text: "Volver" }));
  }
  const campos = [];
  const fila = (ruta, valor, original) => {
    const etiqueta = ruta.map((k) => CAMPOS[k] || k).join(" · ");
    let input;
    if (typeof valor === "boolean") input = el("input", { type: "checkbox", checked: valor });
    else if (ruta[0] === "description") input = el("textarea", { rows: 8, value: valor ?? "" });
    else input = el("input", { type: typeof valor === "number" || valor === null ? "number" : "text", step: "any", value: valor ?? "" });
    input.dataset.ruta = JSON.stringify(ruta);
    input.dataset.tipo = typeof valor === "boolean" ? "bool" : typeof valor === "number" || valor === null ? "num" : "txt";
    const distinto = original !== undefined && JSON.stringify(original) !== JSON.stringify(valor);
    campos.push(el("label", { class: `campo${input.dataset.tipo === "bool" ? " check" : ""}${ruta[0] === "description" ? " ancho" : ""}${distinto ? " cambiado" : ""}` },
      etiqueta + (distinto ? ` (oficial: ${original === null || original === undefined ? "nada" : original})` : ""), input));
  };
  for (const [k, v] of Object.entries(entrada)) {
    if (NO_EDITABLES.has(k) || k === "description") continue;
    const orig = oficial ? oficial[k] : undefined;
    if (v === null || ["string", "number", "boolean"].includes(typeof v)) {
      if (CAMPOS[k] || typeof v !== "string" || v.length < 60) fila([k], v, orig);
    } else if (typeof v === "object" && !Array.isArray(v) && Object.values(v).every((x) => x === null || ["string", "number", "boolean"].includes(typeof x)) && CAMPOS[k]) {
      for (const [k2, v2] of Object.entries(v)) fila([k, k2], v2, orig ? orig[k2] : undefined);
    }
  }
  if ("description" in entrada) fila(["description"], entrada.description, oficial ? oficial.description : undefined);
  const json = el("textarea", { class: "json", rows: 18, spellcheck: "false", value: JSON.stringify(entrada, null, 2) });
  const nota = meta.tipo === "oficial" ? el("input", { type: "text", value: guardada ? guardada.nota : "", placeholder: "Por qué (opcional): «goblins de la campaña»" }) : null;
  const error = el("p", { class: "error-motor", hidden: true });
  const form = el("div", { class: "form-propio" }, campos);

  const leerFormulario = () => {
    const out = JSON.parse(JSON.stringify(entrada));
    form.querySelectorAll("[data-ruta]").forEach((inp) => {
      const ruta = JSON.parse(inp.dataset.ruta);
      let v = inp.dataset.tipo === "bool" ? inp.checked : inp.value;
      if (inp.dataset.tipo === "num") v = v === "" ? null : Number(v);
      let obj = out;
      for (const k of ruta.slice(0, -1)) obj = obj[k];
      obj[ruta[ruta.length - 1]] = v;
    });
    return out;
  };
  const guardar = async (nueva) => {
    error.hidden = true;
    try {
      if (meta.tipo === "propio") {
        const cambios = {};
        for (const [k, v] of Object.entries(nueva)) if (JSON.stringify(v) !== JSON.stringify(entrada[k])) cambios[k] = v;
        for (const k of Object.keys(entrada)) if (!(k in nueva)) cambios[k] = null;
        if (!Object.keys(cambios).length) { aviso("No cambiaste nada."); return; }
        await api("PATCH", `/v1/homebrew/${meta.slug}`, { cambios });
      } else {
        await api("PUT", `/v1/ediciones/${categoria}/${meta.slug}`, { entrada: nueva, nota: nota.value, edicion: S.modos.edicion });
        if (!S.modos.edicion_contenido) await api("PUT", "/v1/modos", { edicion_contenido: true });
      }
      await refrescarContenido();
      aviso("Guardado.");
      navegar();
    } catch (e) {
      error.hidden = false;
      error.textContent = `No se pudo guardar: ${errorValidacion(e.message)}`;
    }
  };
  const seccion = SECCIONES_DE(categoria);
  return el("section", { class: "propio" },
    el("p", {}, el("a", { href: "#propio", text: "← Contenido propio" })),
    el("div", { class: "bloque" }, el("h2", { text: titulo }),
      el("p", { class: "ayuda", text: meta.tipo === "oficial" ? "Cambiá lo que quieras: se guarda solo la diferencia con el libro. Los campos cambiados se marcan con lo oficial al lado." : "Cambiá lo que quieras. El motor revisa que todo tenga sentido antes de guardar." }),
      form,
      nota ? el("label", { class: "campo" }, "Nota", nota) : null,
      error,
      el("div", { class: "acciones" },
        el("button", { type: "button", class: "boton", text: "Guardar", onclick: () => guardar(leerFormulario()) }),
        seccion ? el("a", { class: "boton sec", href: `#compendio/${seccion}/${meta.slug}`, text: "Ver en el compendio" }) : null)),
    el("details", { class: "bloque avanzado" }, el("summary", { text: "Avanzado: todo en JSON" }),
      el("p", { class: "ayuda", text: "Para cambiar lo que el formulario no muestra (acciones, rasgos, daño de un arma). El slug no se puede cambiar." }),
      json,
      el("button", { type: "button", class: "boton sec", text: "Guardar el JSON", onclick: () => {
        let nueva;
        try { nueva = JSON.parse(json.value); } catch (e) { error.hidden = false; error.textContent = "El JSON tiene un error de escritura."; return; }
        guardar(nueva);
      } })));
}

function SECCIONES_DE(cat) { return (CATEGORIAS[cat] || {}).seccion || null; }

// Después de cambiar contenido: catálogo, modos y listas de otras pantallas.
async function refrescarContenido() {
  S.modos = await api("GET", "/v1/modos");
  pintarReglas();
  await cargarCatalogo();
  K.extra = await api("GET", "/v1/interfaz/compendio");
  K.edicion = S.modos.edicion;
  K.fichas.clear();
  L.monstruos = null;
}

// Los errores del esquema llegan en inglés (pydantic): pasarlos a castellano.
function errorValidacion(msg) {
  if (!/validation error/.test(msg || "")) return traducirError(msg);
  const lineas = msg.split("\n").map((l) => l.trim()).filter((l) => l && !/validation error|errors.pydantic/.test(l));
  const out = [];
  for (let i = 0; i < lineas.length; i += 2) {
    const ruta = lineas[i].split(".").map((k) => CAMPOS[k] || k).join(" · ");
    const m = (lineas[i + 1] || "").replace(/\s*\[type=.*$/, "");
    let t = m;
    let x;
    if ((x = m.match(/greater than or equal to (\S+)/))) t = `tiene que ser al menos ${x[1]}`;
    else if ((x = m.match(/greater than (\S+)/))) t = `tiene que ser mayor que ${x[1]}`;
    else if ((x = m.match(/less than or equal to (\S+)/))) t = `tiene que ser como mucho ${x[1]}`;
    else if (/valid integer/.test(m)) t = "tiene que ser un número entero";
    else if (/valid number/.test(m)) t = "tiene que ser un número";
    else if (/valid boolean/.test(m)) t = "tiene que ser sí o no";
    else if ((x = m.match(/Input should be (.*)$/))) t = `tiene que ser ${x[1].replace(/ or /g, " o ")}`;
    else if (/Field required/.test(m)) t = "falta";
    else if (/Extra inputs/.test(m)) t = "no es un campo que exista";
    out.push(`«${ruta}» ${t}`);
  }
  return out.join("; ") || msg;
}
