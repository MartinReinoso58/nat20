"""Errores ya avisados y todavía sin arreglar: la prueba existe y hoy falla.

Cuando uno se arregla, su prueba pasa y la corrida avisa («XPASS(strict)»):
ahí se borra el renglón de acá, y desde entonces la prueba cuida que no vuelva.
La clave es el nombre de la prueba, con o sin su parámetro.
"""

CONOCIDOS = {
    "test_quitar_equipo_deja_volver_a_agregarlo": "0. arreglado en la PC de Martin, falta subirlo a la rama",
    "test_compendio_filtros": "17. el compendio ofrece filtros que no dejan nada",
    "test_cancelar_la_subida[1500]": "1. cancelar la subida después de 1 s deja el nivel subido",
    "test_salir_a_mitad_de_la_subida_no_sube": "2. recargar o salir a mitad de la subida deja el nivel subido",
    "test_terminar_enseguida_no_pierde_el_ultimo_cambio": "3. se lee el personaje antes de que termine de guardarse",
    "test_nombre_nuevo_se_ve_al_volver_a_inicio": "3. se lee el personaje antes de que termine de guardarse",
    "test_guardado_que_falla_se_reintenta_o_se_avisa": "4. un guardado fallido no se reintenta y queda «Guardando…»",
    "test_cambiar_reglas_arriba_en_el_creador": "5. cambiar 2014/2024 arriba deja raza y listas de la otra edición",
    "test_cambiar_reglas_en_la_hoja": "5. cambiar 2014/2024 arriba deja raza y listas de la otra edición",
    "test_repartir_puntos_no_muestra_error_en_ingles": "6. error en inglés con los puntos a medio repartir",
    "test_buscar_equipo_sin_elegir_grupo": "7. el buscador de equipo solo mira el grupo abierto",
    "test_jugar_hasta_mi_turno_no_juega_mi_turno[2]": "8. doble clic en «Jugar hasta mi turno» juega también el turno propio",
    "test_dos_armas_iguales": "9. no se pueden llevar dos objetos iguales",
    "test_pg_actuales_no_pasan_del_maximo": "10. PG actuales por encima del máximo",
    "test_bajar_de_nivel_no_deja_pg_de_mas": "10. PG actuales por encima del máximo",
    "test_subir_sin_elegir_clase_no_muestra_null": "11. subir de nivel sin elegir clase muestra null y NaN",
    "test_laboratorio_lista_todos_los_monstruos": "12. la lista de monstruos se corta en 60 sin avisar",
    "test_contenido_propio_editado_se_ve_en_el_creador": "13. el creador muestra la ficha vieja de lo recién editado",
    "test_irse_mientras_cambian_las_reglas": "14. error de JavaScript al salir mientras cambian las reglas",
    "test_entra_en_un_celular": "15. en un celular la página queda más ancha que la pantalla",
    "test_salir_del_creador_sin_tocar_nada_no_deja_basura": "16. queda guardado un «Nuevo personaje» vacío",
}
