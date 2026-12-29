"""Errores ya avisados y todavía sin arreglar: la prueba existe y hoy falla.

Cuando uno se arregla, su prueba pasa y la corrida avisa («XPASS(strict)»):
ahí se borra el renglón de acá, y desde entonces la prueba cuida que no vuelva.
La clave es el nombre de la prueba, con o sin su parámetro.
"""

CONOCIDOS: dict[str, str] = {
    "test_sin_ficha_no_ve_a_los_enemigos": "26. un jugador sin ficha en el mapa ve todo",
    "test_el_registro_no_nombra_a_los_ocultos": "27. el registro nombra a los enemigos ocultos",
    "test_quien_llega_en_pleno_combate_tiene_turno": "28. quien llega en pleno combate no tiene turno",
    "test_sacar_al_que_tiene_el_turno_no_gasta_el_del_siguiente": "29. sacar una ficha le gasta el movimiento a la siguiente",
    "test_muchas_zonas_no_traban_la_partida": "30. muchas zonas grandes traban la partida",
}
