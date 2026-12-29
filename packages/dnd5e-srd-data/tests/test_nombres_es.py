from dnd5e_srd_data.nombres import nombre_es, nombres_es


def test_nombres_basicos() -> None:
    assert nombre_es("spells", "fireball") == "Bola de fuego"
    assert nombre_es("monsters", "owlbear") == "Oso lechuza"
    assert nombre_es("conditions", "prone") == "Derribado"
    assert nombre_es("skills", "arcana") == "Conocimiento Arcano"
    assert nombre_es("damage_types", "lightning") == "relámpago"


def test_sin_traduccion_devuelve_default() -> None:
    assert nombre_es("spells", "no-existe") is None
    assert nombre_es("grupo-raro", "x", "x") == "x"


def test_todos_los_conjuros_del_srd_2014_tienen_nombre() -> None:
    assert len(nombres_es()["spells"]) >= 319
