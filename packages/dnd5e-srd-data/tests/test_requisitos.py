from dnd5e_srd_data.loader import BundledAssetLoader
from dnd5e_srd_data.requisitos import REQUISITOS_2014, requisito

L14 = BundledAssetLoader(edition="2014")


def test_cada_requisito_es_de_una_opcion_que_se_elige() -> None:
    opciones = set()
    for clase in ("warlock", "artificer"):
        doc = L14.get_class(clase)
        assert doc is not None
        opciones |= {o.slug for c in doc.feature_choices for o in c.pool}
    assert set(REQUISITOS_2014) <= opciones
    pactos = {r.pacto for r in REQUISITOS_2014.values() if r.pacto}
    assert pactos <= opciones


def test_requisito_cumplido() -> None:
    cadenas = requisito("2014", "chains-of-carceri")
    assert cadenas is not None
    assert cadenas.texto == "nivel 15 de brujo y Pacto de la Cadena"
    assert not cadenas.cumplido(15, [], [])
    assert not cadenas.cumplido(14, ["pact-of-the-chain"], [])
    assert cadenas.cumplido(15, ["pact-of-the-chain"], [])
    agonica = requisito("2014", "agonizing-blast")
    assert agonica is not None
    assert not agonica.cumplido(2, [], ["mage-hand"])
    assert agonica.cumplido(2, [], ["eldritch-blast"])


def test_sin_requisito() -> None:
    assert requisito("2014", "devils-sight") is None
    assert requisito("2024", "chains-of-carceri") is None
