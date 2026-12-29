"""Razas, marcas de dragón y trasfondos 2014 cargados desde los libros."""

from dnd5e_srd_data import BundledAssetLoader
from dnd5e_srd_data.listas_conjuros import CONJUROS_DE_MARCA_2014, conjuros_de_especie

L14 = BundledAssetLoader(edition="2014")


def test_cada_marca_suma_sus_conjuros_de_nivel_1_a_5() -> None:
    marcas = {s for s in L14.list_slugs("species") if s.startswith("mark-of-")}
    assert set(CONJUROS_DE_MARCA_2014) == marcas
    for slugs in CONJUROS_DE_MARCA_2014.values():
        niveles = [spell.level for s in slugs if (spell := L14.get_spell(s)) is not None]
        assert niveles == [1, 1, 2, 2, 3, 3, 4, 4, 5]
    assert conjuros_de_especie("2024", "mark-of-storm-eberron") == ()


def test_todos_los_trasfondos_2014_tienen_equipo_y_monedas() -> None:
    oro = {}
    for slug in L14.list_slugs("backgrounds"):
        bg = L14.get_background(slug)
        assert bg is not None
        assert bg.starting_equipment, slug
        for cosa in bg.starting_equipment:
            assert not cosa["key"] or L14.get_item(cosa["key"]) is not None, cosa
        oro[slug] = int(bg.wealth)
    assert len(oro) == 32
    assert (oro["acolyte"], oro["noble"], oro["courtier"], oro["athlete-moot"]) == (15, 25, 5, 10)


def test_las_elecciones_del_trasfondo_no_repiten_lo_fijo() -> None:
    bg = L14.get_background("cloistered-scholar")
    assert bg is not None
    assert bg.skill_proficiencies == ["his"]
    assert bg.proficiency_choices[0]["pool"] == ["skills:arc", "skills:nat", "skills:rel"]
    # Sin elecciones, el campo no se escribe (los datos 2024 no cambian).
    otro = L14.get_background("acolyte")
    assert otro is not None
    assert "proficiency_choices" not in otro.model_dump()


def test_las_razas_de_mordenkainen_cuentan_como_su_pueblo() -> None:
    for slug, pueblo in {"eladrin": "elf", "duergar": "dwarf", "goblin": "goblinoid"}.items():
        especie = L14.get_species(f"{slug}-motm")
        assert especie is not None
        assert especie.creature_type.subtype == pueblo
    liebren = L14.get_species("harengon-motm")
    assert liebren is not None
    assert liebren.creature_type.value == "humanoid"
