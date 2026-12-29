"""Errores ya avisados y todavía sin arreglar: la prueba existe y hoy falla.

Cuando uno se arregla, su prueba pasa y la corrida avisa («XPASS(strict)»):
ahí se borra el renglón de acá, y desde entonces la prueba cuida que no vuelva.
La clave es el nombre de la prueba, con o sin su parámetro.
"""

CONOCIDOS: dict[str, str] = {
    "test_archivo_no_traba_nat20[cuenta]": "22. una cuenta en los usos cuelga Nat20",
    "test_archivo_no_traba_nat20[espacios]": "22. un renglón con miles de espacios cuelga Nat20",
    "test_archivo_raro_da_un_mensaje": "23. algunos archivos raros dan error interno en vez de un mensaje",
    "test_letra_invalida_da_un_mensaje": "23. algunos archivos raros dan error interno en vez de un mensaje",
}
