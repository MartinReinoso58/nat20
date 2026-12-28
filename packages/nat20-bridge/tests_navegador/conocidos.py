"""Errores ya avisados y todavía sin arreglar: la prueba existe y hoy falla.

Cuando uno se arregla, su prueba pasa y la corrida avisa («XPASS(strict)»):
ahí se borra el renglón de acá, y desde entonces la prueba cuida que no vuelva.
La clave es el nombre de la prueba, con o sin su parámetro.
"""

CONOCIDOS = {
    "test_cambiar_reglas_arriba_en_el_creador": "5. cambiar 2014/2024 arriba deja raza y listas de la otra edición",
    "test_cambiar_reglas_en_la_hoja": "5. cambiar 2014/2024 arriba deja raza y listas de la otra edición",
    "test_repartir_puntos_no_muestra_error": "6. error en rojo con los puntos a medio repartir",
    "test_buscar_equipo_sin_elegir_grupo": "7. el buscador de equipo solo mira el grupo abierto",
    "test_dos_armas_iguales": "9. no se pueden llevar dos objetos iguales",
    "test_pg_actuales_no_pasan_del_maximo": "10. PG actuales por encima del máximo",
    "test_bajar_de_nivel_no_deja_pg_de_mas": "10. PG actuales por encima del máximo",
    "test_subir_sin_elegir_clase_no_muestra_null": "11. subir de nivel sin elegir clase muestra null y NaN",
    "test_laboratorio_lista_todos_los_monstruos": "12. la lista de monstruos se corta en 60 sin avisar",
    "test_contenido_propio_editado_se_ve_en_el_creador": "13. el creador muestra la ficha vieja de lo recién editado",
    "test_irse_mientras_cambian_las_reglas": "14. error de JavaScript al salir mientras cambian las reglas",
    "test_salir_del_creador_sin_tocar_nada_no_deja_basura": "16. queda guardado un «Nuevo personaje» vacío",
    "test_entra_en_un_celular[#compendio]": "15. en un celular el compendio es más ancho que la pantalla",
    "test_salir_con_la_subida_completa_avisa": "18. irse desde «Listo» pierde la subida sin avisar",
    "test_buscador_general_no_come_letras": "19. el buscador general borra letras mientras se escribe",
    "test_dados": "20. el panel de dados muestra «null»",
    "test_compendio_orden": "21. al ordenar por grupos se cortan en 300 sin avisar, y Bárbaro va después de Brujo",
}
