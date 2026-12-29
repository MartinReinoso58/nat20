"""Errores ya avisados y todavía sin arreglar: la prueba existe y hoy falla.

Cuando uno se arregla, su prueba pasa y la corrida avisa («XPASS(strict)»):
ahí se borra el renglón de acá, y desde entonces la prueba cuida que no vuelva.
La clave es el nombre de la prueba, con o sin su parámetro.
"""

_LAB = "43: en el laboratorio los monstruos no suman sus bonificadores"

CONOCIDOS: dict[str, str] = {
    "test_laboratorio_pega_como_dice_el_manual": _LAB,
    "test_todos_los_monstruos_llevan_su_bonificador": _LAB,
    "test_las_salvaciones_piden_la_cd_de_la_ficha": "44: la CD de los monstruos da siempre 8",
    "test_mapa_todos_llevan_su_bonificador": "45: el mapa no lee el bonificador especial de la ficha",
    "test_mapa_pide_la_cd_de_la_ficha[2024]": "46: el mapa usa la mejor característica para la CD",
}
