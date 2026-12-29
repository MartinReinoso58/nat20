"""Inicio, laboratorio, compendio, contenido propio e impresión."""

from __future__ import annotations

import contextlib
import re

import pytest
from ayudas import abrir, esperar_calculo, guardado_lento, panel, pestana
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import expect


def test_inicio_abrir_y_borrar(pagina, crear, motor):
    crear("Uno")
    crear("Dos")
    abrir(pagina, "#inicio")
    expect(pagina.locator(".tarjeta")).to_have_count(2)
    pagina.on("dialog", lambda d: d.accept())
    pagina.locator(".tarjeta", has_text="Uno").get_by_role("button", name="Borrar").click()
    expect(pagina.locator(".tarjeta")).to_have_count(1)
    assert [p["nombre"] for p in motor.get("/v1/personajes").json()["personajes"]] == ["Dos"]


def test_nombre_nuevo_se_ve_al_volver_a_inicio(pagina, crear):
    abrir(pagina, f"#pj/{crear('Viejo')}")
    guardado_lento(pagina)
    pagina.locator(".nombre-pj").fill("Nuevo")
    pagina.locator("nav [data-nav=inicio]").click()
    expect(pagina.locator(".tarjeta h3")).to_have_text("Nuevo")


def test_salir_del_creador_sin_tocar_nada_no_deja_basura(pagina, motor):
    abrir(pagina, "#inicio")
    pagina.get_by_role("link", name="+ Nuevo personaje").click()
    esperar_calculo(pagina)
    with pagina.expect_response(lambda r: r.request.method == "DELETE"):
        pagina.locator("nav [data-nav=inicio]").click()
    assert motor.get("/v1/personajes").json()["personajes"] == []


@pytest.mark.parametrize("edicion", ["2014", "2024"])
def test_combate_a_la_vista_hasta_el_final(pagina, crear, motor, edicion):
    motor.put("/v1/modos", json={"edicion": edicion})
    crear("Rurik", edicion, classes={"fighter": 5}, equipment=["longsword"])
    abrir(pagina, "#lab")
    pagina.locator(".lab-pj input").check()
    pagina.get_by_placeholder("Buscar monstruo…").fill("goblin")
    pagina.locator(".lab-enemigos .resultado button").first.click()
    expect(pagina.locator(".lab-dificultad")).to_contain_text("Dificultad")
    pagina.get_by_role("button", name="Combate a la vista").click()
    expect(pagina.locator(".combate-lab")).to_be_visible()
    cerrar = pagina.get_by_role("button", name="Cerrar el combate")
    seguir = pagina.get_by_role("button", name=re.compile("Jugar (este turno|hasta mi turno)"))
    for _ in range(80):
        expect(cerrar.or_(seguir)).to_be_visible()
        if cerrar.count():
            break
        # La pantalla se vuelve a dibujar en cada turno: el botón puede irse antes del clic.
        with contextlib.suppress(PlaywrightError):
            seguir.click(timeout=700)
    pagina.get_by_role("button", name="Cerrar el combate").click()
    expect(pagina.locator(".combate-lab")).to_have_count(0)


def test_simular(pagina, crear):
    crear("Rurik", classes={"fighter": 5}, equipment=["longsword"])
    abrir(pagina, "#lab")
    pagina.locator(".lab-pj input").check()
    pagina.get_by_placeholder("Buscar monstruo…").fill("goblin")
    pagina.locator(".lab-enemigos .resultado button").first.click()
    pagina.locator(".lab-veces").fill("10")
    pagina.get_by_role("button", name="Simular", exact=True).click()
    expect(pagina.get_by_text("Resultado de 10 combates")).to_be_visible(timeout=30000)


def test_laboratorio_lista_todos_los_monstruos(pagina, motor):
    total = len(motor.get("/v1/laboratorio/monstruos").json())
    abrir(pagina, "#lab")
    n = pagina.locator(".lab-enemigos .resultado").count()
    assert n == total or "más" in pagina.locator(".lab-enemigos").inner_text(), (
        f"{n} de {total}, sin aviso"
    )


@pytest.mark.parametrize("edicion", ["2014", "2024"])
def test_compendio_secciones_y_fichas(pagina, motor, edicion):
    motor.put("/v1/modos", json={"edicion": edicion})
    abrir(pagina, "#compendio")
    for i in range(pagina.locator(".comp-secciones a").count()):
        seccion = pagina.locator(".comp-secciones a").nth(i)
        destino = seccion.get_attribute("href")
        seccion.click()
        # Hasta que la lista no sea la de esta sección, se ve la anterior.
        pagina.wait_for_selector(f'.comp-item[href^="{destino}/"]', state="attached")
        pagina.wait_for_load_state("networkidle")
        familia = pagina.locator(".comp-familia:not([open]) summary")
        if familia.count():
            familia.first.click()
        pagina.locator(".comp-item:visible").first.click()
        expect(pagina.locator(".comp-ficha h3")).to_be_visible()


def test_compendio_busca_sin_tildes(pagina):
    abrir(pagina, "#compendio/subclases")
    pagina.locator(".comp-buscar").fill("campeon")
    expect(pagina.locator(".comp-item").first).to_contain_text("Campeón")


def test_contenido_propio_editado_se_ve_en_el_creador(pagina, crear, motor):
    """Cambiar algo propio tiene que verse también en la ficha del creador."""
    r = motor.post(
        "/v1/homebrew/species/desde/hill-dwarf", json={"nombre": "Enano Raro", "edicion": "2014"}
    )
    slug = r.json()["slug"]
    try:
        abrir(pagina, f"#crear/{crear(species_slug=slug)}")
        pagina.locator(".pasos button", has_text="Raza").click()
        expect(pagina.locator(".ficha h3")).to_have_text("Enano Raro")
        expect(pagina.locator(".ficha")).to_contain_text("Velocidad: 25 pies")
        pid = pagina.url.split("/")[-1]
        pagina.evaluate("s => { location.hash = '#propio/editar/' + s }", slug)
        campo = pagina.locator(".form-propio .campo", has_text="caminar").locator("input")
        if not campo.count():
            campo = pagina.locator(".form-propio .campo", has_text="elocidad").first.locator(
                "input"
            )
        campo.fill("45")
        pagina.get_by_role("button", name="Guardar", exact=True).click()
        expect(pagina.locator("#aviso")).to_have_text("Guardado.")
        pagina.evaluate("p => { location.hash = '#crear/' + p }", pid)
        esperar_calculo(pagina)
        pagina.locator(".pasos button", has_text="Raza").click()
        expect(pagina.locator(".ficha")).to_contain_text("Velocidad: 45 pies")
    finally:
        motor.delete(f"/v1/homebrew/{slug}")


def test_imprimir(pagina, crear):
    pagina.add_init_script("window.print = () => { window.__imprimio = true; }")
    abrir(pagina, f"#imprimir/{crear('Para Imprimir', classes={'wizard': 3})}")
    expect(pagina.locator("#vista")).to_contain_text("Para Imprimir")


def test_personaje_que_no_existe(pagina):
    abrir(pagina, "#inicio")
    pagina.evaluate("location.hash = '#pj/noexiste'")
    expect(pagina.locator("#aviso")).to_contain_text("No encontré")
    expect(pagina.locator(".inicio")).to_be_visible()


@pytest.mark.parametrize("clics", [1, 2])
def test_jugar_hasta_mi_turno_no_juega_mi_turno(pagina, crear, motor, clics):
    """Ni con un clic ni con dos seguidos: el turno del jugador lo juega el jugador."""
    crear("Rurik", classes={"fighter": 5}, equipment=["longsword"])
    abrir(pagina, "#lab")
    pagina.locator(".lab-pj input").check()
    pagina.get_by_placeholder("Buscar monstruo…").fill("goblin")
    for _ in range(4):
        pagina.locator(".lab-enemigos .resultado button").first.click()
    pagina.get_by_role("button", name="Combate a la vista").click()
    hasta = pagina.get_by_role("button", name="Jugar hasta mi turno")
    pasar = pagina.get_by_role("button", name="Terminar turno")
    expect(hasta.or_(pasar)).to_be_visible()
    if pasar.count():
        pasar.click()
    hasta.wait_for()
    # Un «auto» que llega cuando ya le tocaba a Rurik le jugó el turno.
    jugados = pagina.evaluate(
        """async (clics) => {
      let jugados = 0, tocaba = false; const f = window.fetch;
      window.fetch = async (u, o) => {
        const r = await f(u, o);
        if (String(u).endsWith('/auto') && r.ok) {
          const { vista } = await r.clone().json();
          if (tocaba) jugados++;
          tocaba = vista.es_personaje && !vista.terminado;
        }
        return r;
      };
      const b = [...document.querySelectorAll('button')].find((x) => x.textContent === 'Jugar hasta mi turno');
      for (let i = 0; i < clics; i++) b.click();
      await new Promise((r) => setTimeout(r, 2000));
      window.fetch = f;
      return jugados;
    }""",
        clics,
    )
    assert jugados == 0


@pytest.mark.parametrize("ruta", ["#inicio", "#pj/", "#crear/", "#lab", "#compendio", "#propio"])
def test_entra_en_un_celular(pagina, crear, ruta):
    pagina.set_viewport_size({"width": 390, "height": 800})
    pid = crear(classes={"wizard": 3})
    abrir(pagina, ruta + (pid if ruta.endswith("/") else ""))
    assert pagina.evaluate("document.documentElement.scrollWidth") <= 390


def test_guardado_que_falla_se_reintenta_o_se_avisa(pagina, crear):
    """Si falla un guardado, arriba no puede quedar «Guardando…» para siempre."""
    abrir(pagina, f"#pj/{crear()}")
    pagina.route(
        "**/v1/personajes/*", lambda r: r.abort() if r.request.method == "PUT" else r.continue_()
    )
    pagina.locator(".nombre-pj").fill("Sin guardar")
    expect(pagina.locator("#aviso")).to_contain_text("No pude guardar")
    pagina.unroute("**/v1/personajes/*")
    pagina.wait_for_timeout(3000)
    expect(pagina.locator(".estado-guardado")).not_to_have_text("Guardando…")


@pytest.mark.parametrize("edicion", ["2014", "2024"])
def test_compendio_filtros(pagina, motor, edicion):
    """Cada opción de cada filtro deja algo, y entre todas no se pierde nada."""
    motor.put("/v1/modos", json={"edicion": edicion})
    vacios = []
    for seccion in ("conjuros", "objetos", "monstruos", "dotes", "subclases"):
        abrir(pagina, f"#compendio/{seccion}")
        cuenta = pagina.locator(".comp-cuenta")
        total = int(cuenta.inner_text().split()[0])
        filtros = pagina.locator(".comp-filtros label:not(:has-text('Ordenar')) select")
        for i in range(filtros.count()):
            filtro = filtros.nth(i)
            valores = [
                v for v in filtro.locator("option").evaluate_all("o => o.map(x => x.value)") if v
            ]
            suma = 0
            for v in valores:
                filtro.select_option(v)
                n = int(cuenta.inner_text().split()[0])
                if not n:
                    vacios.append(f"{seccion}/{v}")
                suma += n
            filtro.select_option("")
            if i == 0:  # nivel, tipo, desafío...: cada cosa cae en una sola opción
                assert suma == total, f"{seccion}: {suma} de {total}"
    assert not vacios


def test_buscador_general_no_come_letras(pagina):
    abrir(pagina, "#inicio")
    pagina.get_by_label("Buscar en todo").click()
    for trozo in ("bola", " ", "de", " ", "fuego"):
        pagina.keyboard.type(trozo, delay=50)
        pagina.wait_for_timeout(400)
    expect(pagina.get_by_label("Buscar en todo")).to_have_value("bola de fuego")
    expect(pagina.locator(".resultados-busqueda a").first).to_contain_text("Bola de fuego")


def test_dados(pagina):
    abrir(pagina, "#inicio")
    pagina.locator(".boton-dados").click()
    dados = pagina.locator("#panel-dados")
    for formula, minimo, maximo in (("2d6+3", 5, 15), ("1d20 - 1", 0, 19), ("4d4", 4, 16)):
        dados.locator(".dados-formula").fill(formula)
        dados.locator(".dados-libre button").click()
        assert minimo <= int(dados.locator(".dados-total").inner_text()) <= maximo
    dados.locator(".dados-formula").fill("abc")
    dados.locator(".dados-libre button").click()
    expect(pagina.locator("#aviso")).to_contain_text("No entiendo esa fórmula")
    pagina.reload()
    pagina.locator(".boton-dados").click()
    expect(dados).not_to_contain_text("null", timeout=1000)


@pytest.mark.parametrize("edicion", ["2014", "2024"])
def test_compendio_alfabetico(pagina, motor, edicion):
    """Todo se abre en orden alfabético (pedido de Martin)."""
    motor.put("/v1/modos", json={"edicion": edicion})
    abrir(pagina, "#compendio/razas")
    secciones = pagina.locator(".comp-secciones a").evaluate_all(
        "a => a.map(x => x.hash.split('/')[1])"
    )
    assert len(secciones) == 11
    for seccion in secciones:
        abrir(pagina, f"#compendio/{seccion}")
        lista = ".comp-resultados > .comp-item > span, .comp-resultados summary > span"
        assert pagina.locator(lista).count() > 3
        assert pagina.locator(lista).evaluate_all("""(s) => {
          const n = s.map((x) => normal(x.textContent)), o = [...n].sort((a, b) => a.localeCompare(b, 'es'));
          return n.every((x, i) => x === o[i]); }"""), seccion


@pytest.mark.parametrize("seccion", ["objetos", "conjuros", "monstruos", "subclases"])
def test_compendio_orden(pagina, seccion):
    """Ordenado por libro, tipo, etc.: no se corta sin avisar y los grupos van en orden."""
    abrir(pagina, f"#compendio/{seccion}")
    total = int(pagina.locator(".comp-cuenta").inner_text().split()[0])
    orden = pagina.locator(".comp-filtros label", has_text="Ordenar").locator("select")
    for valor in orden.locator("option").evaluate_all("o => o.map(x => x.value)"):
        orden.select_option(valor)
        assert (
            pagina.locator(".comp-item").count() == total
            or pagina.locator(".comp-resultados .ayuda").count()
        ), f"{valor}: cortado sin aviso"
        if valor == "clase":
            assert pagina.locator(
                ".comp-grupo"
            ).evaluate_all("""(g) => {
              const n = g.map((x) => normal(x.textContent)); return n.join() === [...n].sort().join(); }""")


def test_ayuda(pagina):
    abrir(pagina, "#ayuda")
    temas = pagina.locator(".ayuda-temas a")
    for i in range(temas.count()):
        temas.nth(i).click()
        expect(pagina.locator(".ayuda-tema h2")).to_have_text(temas.nth(i).inner_text())
        fotos = pagina.locator(".ayuda-paso img")
        for k in range(fotos.count()):
            fotos.nth(k).scroll_into_view_if_needed()
            pagina.wait_for_function(
                "k => document.querySelectorAll('.ayuda-paso img')[k].naturalWidth > 0", arg=k
            )


@pytest.mark.parametrize(
    "ajustes", [{"hp_max": 0, "ac": 0, "base_speed": 0}, {"ac": 45}, {"hp_max": 0}]
)
def test_ajustes_a_mano_raros_no_traban_hoja_ni_laboratorio(pagina, crear, ajustes):
    """Pasó de verdad: con un 0 a mano, ni la hoja ni los combates andaban."""
    pid = crear("Torrick", datos={"ajustes": ajustes}, classes={"fighter": 3})
    abrir(pagina, f"#pj/{pid}")
    abrir(pagina, "#lab")
    pagina.locator(".lab-grupo input[type=checkbox], input[type=checkbox]").first.check()
    pagina.get_by_placeholder("Buscar monstruo…").fill("goblin")
    pagina.locator(".lab-enemigos .resultado button").first.click()
    pagina.locator(".lab-veces").fill("5")
    pagina.get_by_role("button", name="Simular", exact=True).click()
    expect(pagina.get_by_text("Resultado de 5 combates")).to_be_visible(timeout=30000)
    pagina.get_by_role("button", name="Combate a la vista").click()
    expect(pagina.get_by_role("button", name="Terminar combate")).to_be_visible()


@pytest.mark.parametrize(
    "malo",
    [
        {"species_slug": None},
        {"species_slug": "hb-borrada"},
        {"equipment": ["plate-armor", "chain-mail"]},
    ],
)
def test_laboratorio_dice_que_personaje_falla(motor, crear, malo):
    crear("Torrick", **malo)
    pj = motor.get("/v1/personajes").json()["personajes"][0]
    datos = motor.get(f"/v1/personajes/{pj['id']}").json()["datos"]
    pedido = {
        "personajes": [{"nombre": "Torrick", "datos": datos}],
        "monstruos": [{"slug": "goblin", "cantidad": 1}],
        "veces": 2,
    }
    r = motor.post("/v1/laboratorio/simular", json=pedido)
    assert r.status_code == 422, r.text
    assert "Torrick" in r.json()["detail"]
    assert "unknown" not in r.text
    assert "more than one" not in r.text


def test_atacar_no_cierra_el_turno(motor, crear):
    """Se ataca hasta gastar la acción y el turno sigue hasta «Terminar turno»."""
    pid = crear("Rurik", classes={"fighter": 5}, equipment=["longsword"])
    datos = motor.get(f"/v1/personajes/{pid}").json()["datos"]
    pedido = {
        "personajes": [{"nombre": "Rurik", "datos": datos}],
        "monstruos": [{"slug": "ogre", "cantidad": 3}],
    }
    r = motor.post("/v1/laboratorio/combate", json=pedido).json()
    ruta = f"/v1/laboratorio/combate/{r['combate']}"
    vista = r["vista"]
    while not vista["es_personaje"] and not vista["terminado"]:
        vista = motor.post(f"{ruta}/auto", json={}).json()["vista"]
    if vista["terminado"]:
        pytest.skip("los ogros ganaron antes de su primer turno")
    yo = vista["actual"]
    ogro = next(o["id"] for o in vista["orden"] if o["bando"] != "pj")
    motor.post(f"{ruta}/acercarse", json={"actor_id": yo, "target_id": ogro})
    golpe = {"actor_id": yo, "intent_type": "attack", "weapon_id": "longsword", "target_id": ogro}
    for quedan in (1, 0):
        r = motor.post(f"{ruta}/accion", json=golpe).json()
        assert r["fallo"] == ""
        assert r["vista"]["actual"] == yo
        assert r["vista"]["ataques_restantes"] == quedan
    assert motor.post(f"{ruta}/accion", json=golpe).json()["fallo"] == "no_action_economy"
    r = motor.post(f"{ruta}/accion", json={"actor_id": yo, "intent_type": "pass"}).json()
    assert r["vista"]["actual"] != yo


@pytest.mark.parametrize(("clase", "avisa"), [("wizard", True), ("fighter", False)])
def test_aviso_de_armadura_sin_competencia(pagina, crear, clase, avisa):
    abrir(pagina, f"#pj/{crear(classes={clase: 1}, equipment=['plate-armor'])}")
    aviso = pagina.locator(".aviso-armadura:not(.aviso-elecciones)")
    if avisa:
        expect(aviso).to_contain_text("sin competencia")
    else:
        expect(aviso).to_be_hidden()


def test_conjuro_repetido_sale_una_vez(pagina, crear):
    abrir(pagina, "#compendio/conjuros")
    pagina.locator(".comp-buscar").fill("castigo marcador")
    expect(pagina.locator(".comp-item")).to_have_count(1)
    # Un personaje que ya lo tenía con el otro nombre lo sigue viendo.
    pid = crear(classes={"paladin": 5}, datos={"conjuros": ["shining-smite"]})
    abrir(pagina, f"#pj/{pid}")
    pestana(pagina, "conjuros")
    expect(panel(pagina, "conjuros")).to_contain_text("Castigo")


@pytest.mark.parametrize("edicion", ["2014", "2024"])
def test_todos_los_monstruos_de_la_lista_pueden_pelear(motor, crear, edicion):
    """Los que solo entran por un conjuro no tienen que ofrecerse."""
    motor.put("/v1/modos", json={"edicion": edicion})
    crear("Rurik", edicion=edicion)
    pid = motor.get("/v1/personajes").json()["personajes"][0]["id"]
    datos = motor.get(f"/v1/personajes/{pid}").json()["datos"]
    mal = {}
    for m in motor.get("/v1/laboratorio/monstruos").json():
        r = motor.post(
            "/v1/laboratorio/combate",
            json={
                "personajes": [{"nombre": "Rurik", "datos": datos}],
                "monstruos": [{"slug": m["slug"], "cantidad": 1}],
            },
        )
        if r.status_code != 200:
            mal[m["slug"]] = r.json()["detail"]
        else:
            motor.post(f"/v1/laboratorio/combate/{r.json()['combate']}/terminar")
    assert not mal, mal


def test_conjuros_de_la_subclase_van_aparte(pagina, crear):
    pid = crear(classes={"cleric": 1}, subclass_slug="life-domain")
    abrir(pagina, f"#pj/{pid}")
    pestana(pagina, "conjuros")
    grupo = panel(pagina, "conjuros").locator(".mis-items", has_text="no cuentan en el límite")
    expect(grupo).to_contain_text("Bendición")
    expect(grupo).to_contain_text("Curar heridas")


def test_la_hoja_avisa_si_falta_elegir(pagina, crear):
    """Un personaje viejo con un trasfondo que ahora pide elegir una habilidad."""
    abrir(pagina, f"#pj/{crear(background_slug='cloistered-scholar')}")
    expect(pagina.locator(".aviso-elecciones")).to_contain_text("Trasfondo: habilidades")
    expect(pagina.locator(".aviso-armadura:not(.aviso-elecciones)")).to_be_hidden()


def test_si_cae_todo_el_grupo_es_derrota(motor, crear):
    """Ocho ogros contra un mago de nivel 1, en 2014 y en 2024."""
    for edicion in ("2014", "2024"):
        motor.put("/v1/modos", json={"edicion": edicion})
        pid = crear("Pobre", edicion=edicion, classes={"wizard": 1})
        datos = motor.get(f"/v1/personajes/{pid}").json()["datos"]
        pedido = {
            "personajes": [{"nombre": "Pobre", "datos": datos}],
            "monstruos": [{"slug": "ogre", "cantidad": 8}],
        }
        r = motor.post("/v1/laboratorio/simular", json=pedido | {"veces": 10}).json()
        assert r["victorias"] == 0, r
        assert r["derrotas"] == 100, f"{edicion}: {r['derrotas']}, sin terminar {r['sin_terminar']}"
        r = motor.post("/v1/laboratorio/combate", json=pedido).json()
        vista = r["vista"]
        for _ in range(300):
            if vista["terminado"]:
                break
            vista = motor.post(f"/v1/laboratorio/combate/{r['combate']}/auto", json={}).json()[
                "vista"
            ]
        assert vista["terminado"]
        assert not vista["ganaron"]
