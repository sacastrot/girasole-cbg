# -*- coding: utf-8 -*-
"""
Configuración centralizada del preprocesamiento de datos de Girasole.

Este archivo concentra todos los parámetros que un desarrollador podría
necesitar ajustar sin tener que modificar la lógica del script principal
(`preprocess_data.py`).
"""

from pathlib import Path

# ---------------------------------------------------------------------------
# Rutas
# ---------------------------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DATA_DIR = BASE_DIR / "data" / "raw"
OUTPUT_DATA_DIR = BASE_DIR / "public" / "data"

# ---------------------------------------------------------------------------
# Proyectos
# ---------------------------------------------------------------------------
# Cada proyecto define:
#   id                    -> identificador técnico usado en manifest.json y GeoJSON
#   nombre                -> nombre visible en la interfaz
#   archivo_csv_sufijo    -> el nombre del CSV cambia de fecha en cada entrega
#                            (por ejemplo "280726_VEREDAS_..."); en vez de un
#                            nombre exacto, se busca cualquier archivo dentro
#                            de data/raw/ que TERMINE con este sufijo.
#   archivo_salida        -> nombre del GeoJSON generado en public/data/
#   veredas_esperadas     -> número de registros esperado (validación informativa)
#
# Para agregar un nuevo proyecto en el futuro, agregue una nueva entrada a
# esta lista; el script y el dashboard ya están diseñados para soportar
# múltiples proyectos sin cambios adicionales.

PROYECTOS = [
    {
        "id": "choco-biogeografico",
        "nombre": "Chocó Biogeográfico",
        "archivo_csv_sufijo": "_VEREDAS_ISA_FUND_BANCOLOMBIA_CBG_UPME_SCORED_WITH_GEOMETRY.csv",
        "archivo_salida": "choco-biogeografico.geojson",
        "veredas_esperadas": 185,
    },
]

TOTAL_VEREDAS_ESPERADAS = 185

# ---------------------------------------------------------------------------
# Lectura de CSV
# ---------------------------------------------------------------------------

CSV_SEPARADOR = ";"
CSV_DECIMAL = "."
CSV_ENCODING = "utf-8-sig"

COLUMNA_GEOMETRIA = "geometry"
COLUMNA_CODIGO_VEREDA = "VER_CCDGO"

COLUMNAS_ESPERADAS = [
    "VER_CCDGO",
    "DEPARTAMENTO",
    "MUNICIPIO",
    "VEREDA",
    "ISA",
    "FUNDACION",
    "CBG",
    "ECP",
    "UPME",
    "VSS_GIRASOLE",
    "OPERADOR_ZNI",
    "BUFFER_DISTRIBUCION_PORCENTAJE",
    "BUFFER_DISTRIBUCION_PORCENTAJE_TECHOS_DENTRO",
    "BUFFER_DISTRIBUCION_PORCENTAJE_TECHOS_FUERA",
    "PDET",
    "ZOMAC",
    "CULTIVOS_ILICITOS_HA",
    "CULTIVOS_ILICITOS_PORCENTAJE",
    "RUNAP_CATEGORIA",
    "RUNAP_NOMBRE",
    "CONSEJO_COMUNITARIO",
    "RESGUARDO_INDIGENA",
    "NIVEL_SEGURIDAD",
    "DISTANCIA_PROMEDIO_VIVIENDAS_VIAS",
    "DISTANCIA_MINIMA_VIVIENDAS_VIAS",
    "DISTANCIA_MAXIMA_VIVIENDAS_VIAS",
    "DENSIDAD",
    "INFLUENCIA_PUNTAJE",
    "VSS_PUNTAJE",
    "DISTRIBUCION_PUNTAJE",
    "TERRITORIO_PUNTAJE",
    "RUNAP_PUNTAJE",
    "ETNICO_PUNTAJE",
    "SEGURIDAD_PUNTAJE",
    "DISTANCIA_PUNTAJE",
    "puntaje",
    "geometry",
]

# Columnas obsoletas de la versión anterior de Girasole. Si aparecen, el
# archivo no corresponde al esquema de Chocó Biogeográfico.
COLUMNAS_OBSOLETAS = ["LONGITUD_LINEAS_DISTRIBUCION", "ISA_AID", "VER_CNMBR", "LONGITUD_EPM"]

# Columnas que contienen "NO" (ausencia) o una representación textual de
# diccionario Python.
COLUMNAS_DICCIONARIO = [
    "RUNAP_CATEGORIA",
    "RUNAP_NOMBRE",
    "CONSEJO_COMUNITARIO",
    "RESGUARDO_INDIGENA",
]

# Marcador textual de ausencia en las columnas tipo diccionario. A
# diferencia de la versión anterior de Girasole (que usaba 0), este esquema
# usa el texto "NO".
MARCADOR_AUSENCIA_DICCIONARIO = "NO"

# Claves de resumen que no deben tratarse como categorías/nombres reales
CLAVES_RESUMEN_RUNAP_CATEGORIA = {"total_percentage", "count"}
CLAVES_RESUMEN_CONSEJO = {"total_percentage", "total_consejos"}
CLAVES_RESUMEN_RESGUARDO = {"total_percentage", "total_resguardos"}

# ---------------------------------------------------------------------------
# Validación de variables binarias y categóricas
# ---------------------------------------------------------------------------

# PDET y ZOMAC usan "SI"/"NO"
VALORES_BINARIOS_SI_NO = {"SI", "NO"}
COLUMNAS_BINARIAS_SI_NO = ["PDET", "ZOMAC"]

# ISA, FUNDACION, CBG, ECP, UPME y OPERADOR_ZNI son banderas de
# influencia/operación en formato "0"/"1". No son excluyentes entre sí: una
# misma vereda puede tener varias en 1 simultáneamente.
VALORES_BINARIOS_0_1 = {"0", "1"}
COLUMNAS_INFLUENCIA = ["ISA", "FUNDACION", "CBG", "ECP", "UPME"]
COLUMNA_OPERADOR_ZNI = "OPERADOR_ZNI"

# Etiquetas visibles de cada bandera de influencia, según lo indicado por
# la Dirección de Proyectos.
ETIQUETAS_INFLUENCIA = {
    "ISA": "Área de influencia de ISA",
    "FUNDACION": "Área de influencia de Fundación Bancolombia",
    "CBG": "Chocó Biogeográfico",
    "ECP": "Área de influencia de Ecopetrol",
    "UPME": "Plan de expansión ISA",
}
ETIQUETA_OPERADOR_ZNI = "Operador de Zona No Interconectada asignado"

NIVELES_SEGURIDAD_VALIDOS = ["MUY BAJO", "BAJO", "MEDIO", "ALTO"]

# ---------------------------------------------------------------------------
# Puntaje de priorización (ya calculado externamente; este proyecto NO lo
# recalcula, solo lo valida y lo transporta al GeoJSON de salida).
# ---------------------------------------------------------------------------

COLUMNAS_COMPONENTES_PUNTAJE = [
    "INFLUENCIA_PUNTAJE",
    "VSS_PUNTAJE",
    "DISTRIBUCION_PUNTAJE",
    "TERRITORIO_PUNTAJE",
    "RUNAP_PUNTAJE",
    "ETNICO_PUNTAJE",
    "SEGURIDAD_PUNTAJE",
    "DISTANCIA_PUNTAJE",
]
COLUMNA_PUNTAJE_FINAL = "puntaje"

# Etiquetas visibles de cada componente, en el mismo orden que
# COLUMNAS_COMPONENTES_PUNTAJE, usadas en el gráfico de la ficha veredal.
ETIQUETAS_COMPONENTES_PUNTAJE = [
    "Influencia",
    "Viviendas sin energía",
    "Distribución de energía",
    "Territorio",
    "Áreas protegidas",
    "Étnico",
    "Seguridad",
    "Distancia vial",
]

# ---------------------------------------------------------------------------
# Procesamiento geoespacial
# ---------------------------------------------------------------------------
# El CSV de Chocó Biogeográfico ya entrega la geometría en EPSG:4326
# (longitud/latitud), a diferencia del esquema anterior que usaba EPSG:9377.
# Para simplificar geometrías se necesita una unidad métrica, así que se usa
# EPSG:9377 únicamente como paso intermedio de cálculo, y se vuelve a
# EPSG:4326 para el archivo final.

CRS_ORIGEN = "EPSG:4326"
CRS_SIMPLIFICACION = "EPSG:9377"
CRS_SALIDA = "EPSG:4326"

# Tolerancia de simplificación de geometría, en metros, aplicada en
# CRS_SIMPLIFICACION (una unidad proyectada métrica). Ajustar aquí si se
# requiere más o menos detalle en los polígonos finales.
SIMPLIFY_TOLERANCE_METERS = 20

# ---------------------------------------------------------------------------
# Versionado del esquema de datos
# ---------------------------------------------------------------------------

VERSION_ESQUEMA = "2.0.0"
