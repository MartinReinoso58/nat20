"""Errores ya avisados y todavía sin arreglar: la prueba existe y hoy falla.

Cuando uno se arregla, su prueba pasa y la corrida avisa («XPASS(strict)»):
ahí se borra el renglón de acá, y desde entonces la prueba cuida que no vuelva.
La clave es el nombre de la prueba, con o sin su parámetro.
"""

CONOCIDOS: dict[str, str] = {
    "test_un_area_no_delata_a_los_ocultos": "31. un área nombra a los enemigos ocultos que alcanza",
}
