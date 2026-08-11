# -*- coding: utf-8 -*-
"""
Preprocesamiento de datos de Girasole para el Dashboard Chocó Biogeográfico.

Este script:

1. Busca en data/raw/ el CSV cuyo nombre termine con el sufijo esperado
   (el nombre completo cambia de fecha en cada entrega).
2. Valida exhaustivamente cada columna según las reglas de negocio,
   incluyendo el puntaje de priorización YA CALCULADO externamente (este
   script no recalcula ningún puntaje, solo lo valida y lo transporta).
3. Interpreta las columnas tipo diccionario (RUNAP_CATEGORIA, RUNAP_NOMBRE,
   CONSEJO_COMUNITARIO, RESGUARDO_INDIGENA) y genera campos derivados.
4. Repara y simplifica las geometrías (ya entregadas en EPSG:4326),
   usando EPSG:9377 únicamente como paso intermedio para simplificar con
   una tolerancia métrica.
5. Genera un GeoJSON por proyecto y un manifest.json en public/data/.

El script se ejecuta únicamente en el equipo de desarrollo. GitHub Pages
solo sirve los archivos estáticos ya generados en public/data/.

Uso:
    python scripts/preprocess_data.py
"""

from __future__ import annotations

import ast
import glob
import json
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely import wkt as shapely_wkt
from shapely.validation import make_valid

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config  # noqa: E402


class ValidationError(Exception):
    """Error de validación de datos que detiene el proceso por completo."""


# ---------------------------------------------------------------------------
# Utilidades de reporte
# ---------------------------------------------------------------------------

def _falla(mensaje: str, *, archivo: str = None, fila: int = None,
           codigo: str = None, vereda: str = None, columna: str = None,
           valor=None) -> None:
    """Construye un mensaje de error uniforme y lanza ValidationError."""
    partes = [mensaje]
    if archivo is not None:
        partes.append(f"Archivo: {archivo}")
    if fila is not None:
        partes.append(f"Fila (0-indexada en el CSV, sin encabezado): {fila}")
    if codigo is not None:
        partes.append(f"VER_CCDGO: {codigo}")
    if vereda is not None:
        partes.append(f"VEREDA: {vereda}")
    if columna is not None:
        partes.append(f"Columna: {columna}")
    if valor is not None or valor == 0:
        partes.append(f"Valor encontrado: {valor!r}")
    raise ValidationError("\n  ".join(partes))


def _contexto_fila(df: pd.DataFrame, idx: int) -> dict:
    fila = df.loc[idx]
    return {
        "codigo": fila.get(config.COLUMNA_CODIGO_VEREDA),
        "vereda": fila.get("VEREDA"),
    }


# ---------------------------------------------------------------------------
# Localización y lectura del CSV
# ---------------------------------------------------------------------------

def _encontrar_archivo_csv(proyecto: dict) -> Path:
    patron = str(config.RAW_DATA_DIR / f"*{proyecto['archivo_csv_sufijo']}")
    coincidencias = sorted(glob.glob(patron))

    if not coincidencias:
        _falla(
            "No se encontró ningún archivo CSV en data/raw/ que termine con "
            f"el sufijo esperado para el proyecto '{proyecto['nombre']}'.",
            archivo=f"*{proyecto['archivo_csv_sufijo']}",
        )

    if len(coincidencias) > 1:
        nombres = ", ".join(Path(c).name for c in coincidencias)
        _falla(
            "Se encontraron varios archivos CSV que coinciden con el sufijo "
            f"esperado para el proyecto '{proyecto['nombre']}'. Conserve "
            "únicamente el más reciente en data/raw/ y elimine los demás "
            "para evitar procesar por error una versión desactualizada.",
            valor=nombres,
        )

    return Path(coincidencias[0])


def leer_csv(proyecto: dict) -> pd.DataFrame:
    ruta = _encontrar_archivo_csv(proyecto)

    df = pd.read_csv(
        ruta,
        sep=config.CSV_SEPARADOR,
        decimal=config.CSV_DECIMAL,
        encoding=config.CSV_ENCODING,
        dtype={config.COLUMNA_CODIGO_VEREDA: str},
    )

    columnas_faltantes = [c for c in config.COLUMNAS_ESPERADAS if c not in df.columns]
    if columnas_faltantes:
        _falla(
            "Faltan columnas obligatorias en el archivo.",
            archivo=ruta.name,
            columna=", ".join(columnas_faltantes),
        )

    columnas_obsoletas_presentes = [c for c in config.COLUMNAS_OBSOLETAS if c in df.columns]
    if columnas_obsoletas_presentes:
        _falla(
            "El archivo contiene columnas obsoletas que no corresponden al "
            "esquema de Chocó Biogeográfico: " + ", ".join(columnas_obsoletas_presentes),
            archivo=ruta.name,
        )

    df[config.COLUMNA_CODIGO_VEREDA] = df[config.COLUMNA_CODIGO_VEREDA].astype(str).str.strip()

    if df[config.COLUMNA_CODIGO_VEREDA].isna().any() or (df[config.COLUMNA_CODIGO_VEREDA] == "").any():
        _falla(
            "Existen registros con VER_CCDGO vacío o nulo.",
            archivo=ruta.name,
        )

    duplicados = df[df[config.COLUMNA_CODIGO_VEREDA].duplicated(keep=False)]
    if not duplicados.empty:
        codigos = ", ".join(sorted(duplicados[config.COLUMNA_CODIGO_VEREDA].unique()))
        _falla(
            "Existen códigos VER_CCDGO duplicados dentro del mismo archivo.",
            archivo=ruta.name,
            valor=codigos,
        )

    conteo_esperado = proyecto["veredas_esperadas"]
    if len(df) != conteo_esperado:
        print(
            f"Aviso: el archivo {ruta.name} tiene {len(df)} registros; se "
            f"esperaban {conteo_esperado}. Se continúa el proceso, pero "
            "verifique la fuente de datos.",
            file=sys.stderr,
        )

    return df


def validar_unicidad_entre_proyectos(dataframes: dict[str, pd.DataFrame]) -> None:
    codigo_a_proyecto: dict[str, str] = {}
    for proyecto_id, df in dataframes.items():
        for codigo in df[config.COLUMNA_CODIGO_VEREDA]:
            if codigo in codigo_a_proyecto and codigo_a_proyecto[codigo] != proyecto_id:
                _falla(
                    "El código VER_CCDGO aparece repetido en más de un "
                    "proyecto. Cada vereda debe pertenecer a un único "
                    "proyecto.",
                    codigo=codigo,
                    valor=f"proyectos '{codigo_a_proyecto[codigo]}' y '{proyecto_id}'",
                )
            codigo_a_proyecto[codigo] = proyecto_id


# ---------------------------------------------------------------------------
# Validaciones de contenido
# ---------------------------------------------------------------------------

def _es_vacio(valor) -> bool:
    if valor is None:
        return True
    if isinstance(valor, float) and np.isnan(valor):
        return True
    if isinstance(valor, str) and valor.strip() == "":
        return True
    return False


def validar_binarias_si_no(df: pd.DataFrame, proyecto: dict, archivo: str) -> None:
    for columna in config.COLUMNAS_BINARIAS_SI_NO:
        for idx, valor in df[columna].items():
            if _es_vacio(valor) or str(valor).strip() not in config.VALORES_BINARIOS_SI_NO:
                ctx = _contexto_fila(df, idx)
                _falla(
                    f"Valor inválido en columna binaria '{columna}'. Se "
                    "esperaba exactamente 'SI' o 'NO'.",
                    archivo=archivo, fila=idx, columna=columna,
                    valor=valor, **ctx,
                )


def validar_banderas_influencia(df: pd.DataFrame, proyecto: dict, archivo: str) -> dict[str, pd.Series]:
    """Valida ISA, FUNDACION, CBG, ECP, UPME y OPERADOR_ZNI ('0'/'1') y
    devuelve un diccionario de Series booleanas."""
    resultado = {}
    columnas = config.COLUMNAS_INFLUENCIA + [config.COLUMNA_OPERADOR_ZNI]
    for columna in columnas:
        valores_booleanos = []
        for idx, valor in df[columna].items():
            texto = str(valor).strip() if not _es_vacio(valor) else None
            if texto not in config.VALORES_BINARIOS_0_1:
                ctx = _contexto_fila(df, idx)
                _falla(
                    f"Valor inválido en la bandera '{columna}'. Se esperaba "
                    "exactamente '0' o '1'.",
                    archivo=archivo, fila=idx, columna=columna,
                    valor=valor, **ctx,
                )
            valores_booleanos.append(texto == "1")
        resultado[columna] = pd.Series(valores_booleanos, index=df.index)
    return resultado


def validar_nivel_seguridad(df: pd.DataFrame, proyecto: dict, archivo: str) -> None:
    columna = "NIVEL_SEGURIDAD"
    for idx, valor in df[columna].items():
        if _es_vacio(valor) or str(valor).strip() not in config.NIVELES_SEGURIDAD_VALIDOS:
            ctx = _contexto_fila(df, idx)
            _falla(
                "Valor inválido en NIVEL_SEGURIDAD. Valores permitidos: "
                + ", ".join(config.NIVELES_SEGURIDAD_VALIDOS),
                archivo=archivo, fila=idx, columna=columna,
                valor=valor, **ctx,
            )


def validar_vss_girasole(df: pd.DataFrame, proyecto: dict, archivo: str) -> pd.Series:
    columna = "VSS_GIRASOLE"
    valores = []
    for idx, valor in df[columna].items():
        ctx = _contexto_fila(df, idx)
        if _es_vacio(valor):
            _falla(
                "VSS_GIRASOLE no puede estar vacío ni ser nulo.",
                archivo=archivo, fila=idx, columna=columna,
                valor=valor, **ctx,
            )
        try:
            numero = float(valor)
        except (TypeError, ValueError):
            _falla(
                "VSS_GIRASOLE debe ser un número entero. Se encontró un "
                "valor no numérico.",
                archivo=archivo, fila=idx, columna=columna,
                valor=valor, **ctx,
            )
        if numero != int(numero):
            _falla(
                "VSS_GIRASOLE no admite valores decimales.",
                archivo=archivo, fila=idx, columna=columna,
                valor=valor, **ctx,
            )
        if numero < 0:
            _falla(
                "VSS_GIRASOLE no admite valores negativos.",
                archivo=archivo, fila=idx, columna=columna,
                valor=valor, **ctx,
            )
        valores.append(int(numero))
    return pd.Series(valores, index=df.index, dtype="Int64")


def _validar_columna_no_negativa_con_faltantes(
    df: pd.DataFrame, proyecto: dict, columna: str, archivo: str, *, limite_superior: float = None
) -> pd.Series:
    """
    Valida columnas donde -1 o vacío significan 'No disponible' y cualquier
    otro valor negativo detiene el proceso. Devuelve una Serie con float o
    NaN para los valores no disponibles.
    """
    resultado = []
    for idx, valor in df[columna].items():
        ctx = _contexto_fila(df, idx)
        if _es_vacio(valor):
            resultado.append(np.nan)
            continue
        try:
            numero = float(valor)
        except (TypeError, ValueError):
            _falla(
                f"La columna '{columna}' contiene un valor no numérico.",
                archivo=archivo, fila=idx, columna=columna,
                valor=valor, **ctx,
            )
        if numero == -1:
            resultado.append(np.nan)
            continue
        if numero < 0:
            _falla(
                f"La columna '{columna}' contiene un valor negativo no "
                "permitido (solo se acepta -1 para 'No disponible').",
                archivo=archivo, fila=idx, columna=columna,
                valor=valor, **ctx,
            )
        if limite_superior is not None and numero > limite_superior:
            _falla(
                f"La columna '{columna}' supera el límite máximo permitido "
                f"({limite_superior}).",
                archivo=archivo, fila=idx, columna=columna,
                valor=valor, **ctx,
            )
        resultado.append(numero)
    return pd.Series(resultado, index=df.index, dtype="float64")


def validar_porcentajes(df: pd.DataFrame, proyecto: dict, archivo: str) -> dict[str, pd.Series]:
    columnas = [
        "BUFFER_DISTRIBUCION_PORCENTAJE",
        "BUFFER_DISTRIBUCION_PORCENTAJE_TECHOS_DENTRO",
        "BUFFER_DISTRIBUCION_PORCENTAJE_TECHOS_FUERA",
        "CULTIVOS_ILICITOS_PORCENTAJE",
        "DENSIDAD",
    ]
    return {
        col: _validar_columna_no_negativa_con_faltantes(df, proyecto, col, archivo, limite_superior=100)
        for col in columnas
    }


def validar_puntajes(df: pd.DataFrame, proyecto: dict, archivo: str) -> dict[str, pd.Series]:
    """Valida (sin recalcular) el puntaje de priorización y sus 8
    componentes, ya calculados externamente. Rango válido: 0 a 100."""
    columnas = config.COLUMNAS_COMPONENTES_PUNTAJE + [config.COLUMNA_PUNTAJE_FINAL]
    return {
        col: _validar_columna_no_negativa_con_faltantes(df, proyecto, col, archivo, limite_superior=100)
        for col in columnas
    }


def validar_distancias(df: pd.DataFrame, proyecto: dict, archivo: str) -> dict[str, pd.Series]:
    columnas = [
        "DISTANCIA_PROMEDIO_VIVIENDAS_VIAS",
        "DISTANCIA_MINIMA_VIVIENDAS_VIAS",
        "DISTANCIA_MAXIMA_VIVIENDAS_VIAS",
    ]
    series = {
        col: _validar_columna_no_negativa_con_faltantes(df, proyecto, col, archivo)
        for col in columnas
    }

    minima = series["DISTANCIA_MINIMA_VIVIENDAS_VIAS"]
    promedio = series["DISTANCIA_PROMEDIO_VIVIENDAS_VIAS"]
    maxima = series["DISTANCIA_MAXIMA_VIVIENDAS_VIAS"]

    for idx in df.index:
        v_min, v_prom, v_max = minima[idx], promedio[idx], maxima[idx]
        if pd.isna(v_min) or pd.isna(v_prom) or pd.isna(v_max):
            continue
        if not (v_min <= v_prom <= v_max):
            ctx = _contexto_fila(df, idx)
            _falla(
                "Inconsistencia entre distancias: se esperaba "
                "DISTANCIA_MINIMA <= DISTANCIA_PROMEDIO <= DISTANCIA_MAXIMA.",
                archivo=archivo, fila=idx,
                columna="DISTANCIA_*_VIVIENDAS_VIAS",
                valor=f"min={v_min}, prom={v_prom}, max={v_max}", **ctx,
            )

    return series


def validar_cultivos_ilicitos_ha(df: pd.DataFrame, proyecto: dict, archivo: str) -> pd.Series:
    return _validar_columna_no_negativa_con_faltantes(df, proyecto, "CULTIVOS_ILICITOS_HA", archivo)


# ---------------------------------------------------------------------------
# Columnas tipo diccionario
# ---------------------------------------------------------------------------

def _parsear_valor_diccionario(valor, *, proyecto: dict, idx: int, columna: str, df: pd.DataFrame, archivo: str):
    ctx = _contexto_fila(df, idx)
    if _es_vacio(valor):
        _falla(
            f"La columna '{columna}' no admite valores vacíos o nulos. Use "
            f"'{config.MARCADOR_AUSENCIA_DICCIONARIO}' para indicar ausencia "
            "de la categoría.",
            archivo=archivo, fila=idx, columna=columna,
            valor=valor, **ctx,
        )

    texto = str(valor).strip()

    if texto.upper() == config.MARCADOR_AUSENCIA_DICCIONARIO:
        return None

    if texto in ("0", "-1"):
        _falla(
            f"La columna '{columna}' no admite el valor '{texto}'. En este "
            f"esquema, la ausencia se representa con "
            f"'{config.MARCADOR_AUSENCIA_DICCIONARIO}', no con 0 ni -1.",
            archivo=archivo, fila=idx, columna=columna,
            valor=valor, **ctx,
        )

    try:
        resultado = ast.literal_eval(texto)
    except (ValueError, SyntaxError):
        _falla(
            f"No fue posible interpretar el contenido de '{columna}' como "
            f"'{config.MARCADOR_AUSENCIA_DICCIONARIO}' o como un diccionario "
            "Python.",
            archivo=archivo, fila=idx, columna=columna,
            valor=valor, **ctx,
        )

    if not isinstance(resultado, dict):
        _falla(
            f"El contenido de '{columna}' no es un diccionario válido.",
            archivo=archivo, fila=idx, columna=columna,
            valor=valor, **ctx,
        )
    return resultado


def procesar_columnas_diccionario(df: pd.DataFrame, proyecto: dict, archivo: str) -> pd.DataFrame:
    runap_categorias_col = []
    runap_nombres_col = []
    consejos_col = []
    resguardos_col = []
    cantidad_consejos_col = []
    cantidad_resguardos_col = []
    runap_total_pct_col = []
    consejo_total_pct_col = []
    resguardo_total_pct_col = []

    for idx in df.index:
        runap_cat = _parsear_valor_diccionario(
            df.at[idx, "RUNAP_CATEGORIA"], proyecto=proyecto, idx=idx,
            columna="RUNAP_CATEGORIA", df=df, archivo=archivo,
        )
        runap_nom = _parsear_valor_diccionario(
            df.at[idx, "RUNAP_NOMBRE"], proyecto=proyecto, idx=idx,
            columna="RUNAP_NOMBRE", df=df, archivo=archivo,
        )
        consejo = _parsear_valor_diccionario(
            df.at[idx, "CONSEJO_COMUNITARIO"], proyecto=proyecto, idx=idx,
            columna="CONSEJO_COMUNITARIO", df=df, archivo=archivo,
        )
        resguardo = _parsear_valor_diccionario(
            df.at[idx, "RESGUARDO_INDIGENA"], proyecto=proyecto, idx=idx,
            columna="RESGUARDO_INDIGENA", df=df, archivo=archivo,
        )

        # RUNAP_CATEGORIA -> lista normalizada + total
        if runap_cat is None:
            runap_categorias_col.append([])
            runap_total_pct_col.append(0.0)
        else:
            categorias = [
                {"nombre": k, "porcentaje": v}
                for k, v in runap_cat.items()
                if k not in config.CLAVES_RESUMEN_RUNAP_CATEGORIA
            ]
            runap_categorias_col.append(categorias)
            runap_total_pct_col.append(float(runap_cat.get("total_percentage", 0.0)))

        # RUNAP_NOMBRE -> lista normalizada (claves tupla -> objetos)
        if runap_nom is None:
            runap_nombres_col.append([])
        else:
            nombres = []
            for clave, porcentaje in runap_nom.items():
                if isinstance(clave, tuple) and len(clave) == 2:
                    nombre_area, categoria_area = clave
                    nombres.append({
                        "nombre": nombre_area,
                        "categoria": categoria_area,
                        "porcentaje": porcentaje,
                    })
            runap_nombres_col.append(nombres)

        # CONSEJO_COMUNITARIO
        if consejo is None:
            consejos_col.append([])
            cantidad_consejos_col.append(0)
            consejo_total_pct_col.append(0.0)
        else:
            lista = [
                {"nombre": k, "porcentaje": v}
                for k, v in consejo.items()
                if k not in config.CLAVES_RESUMEN_CONSEJO
            ]
            consejos_col.append(lista)
            cantidad_consejos_col.append(int(consejo.get("total_consejos", 0)))
            consejo_total_pct_col.append(float(consejo.get("total_percentage", 0.0)))

        # RESGUARDO_INDIGENA
        if resguardo is None:
            resguardos_col.append([])
            cantidad_resguardos_col.append(0)
            resguardo_total_pct_col.append(0.0)
        else:
            lista = [
                {"nombre": k, "porcentaje": v}
                for k, v in resguardo.items()
                if k not in config.CLAVES_RESUMEN_RESGUARDO
            ]
            resguardos_col.append(lista)
            cantidad_resguardos_col.append(int(resguardo.get("total_resguardos", 0)))
            resguardo_total_pct_col.append(float(resguardo.get("total_percentage", 0.0)))

    df = df.copy()
    df["_runap_categorias"] = runap_categorias_col
    df["_runap_nombres"] = runap_nombres_col
    df["_consejos_comunitarios"] = consejos_col
    df["_resguardos_indigenas"] = resguardos_col
    df["_cantidad_consejos"] = cantidad_consejos_col
    df["_cantidad_resguardos"] = cantidad_resguardos_col
    df["_runap_total_porcentaje"] = runap_total_pct_col
    df["_consejo_total_porcentaje"] = consejo_total_pct_col
    df["_resguardo_total_porcentaje"] = resguardo_total_pct_col
    return df


# ---------------------------------------------------------------------------
# Procesamiento geoespacial
# ---------------------------------------------------------------------------

def _extraer_componentes_poligonales(geom):
    if geom is None or geom.is_empty:
        return None
    if geom.geom_type in ("Polygon", "MultiPolygon"):
        return geom
    if geom.geom_type == "GeometryCollection":
        poligonos = [g for g in geom.geoms if g.geom_type in ("Polygon", "MultiPolygon")]
        if not poligonos:
            return None
        if len(poligonos) == 1:
            return poligonos[0]
        from shapely.ops import unary_union
        return unary_union(poligonos)
    return None


def procesar_geometrias(df: pd.DataFrame, proyecto: dict, archivo: str) -> tuple[gpd.GeoDataFrame, int]:
    geometrias_finales = []
    reparadas = 0

    for idx in df.index:
        ctx = _contexto_fila(df, idx)
        wkt_texto = df.at[idx, config.COLUMNA_GEOMETRIA]

        if _es_vacio(wkt_texto):
            _falla(
                "La geometría está vacía o nula.",
                archivo=archivo, fila=idx, columna="geometry", **ctx,
            )

        try:
            geom = shapely_wkt.loads(str(wkt_texto))
        except Exception:
            _falla(
                "No fue posible interpretar la geometría WKT.",
                archivo=archivo, fila=idx, columna="geometry", **ctx,
            )

        if geom is None or geom.is_empty:
            _falla(
                "La geometría interpretada está vacía.",
                archivo=archivo, fila=idx, columna="geometry", **ctx,
            )

        if not geom.is_valid:
            geom = make_valid(geom)
            reparadas += 1
            if geom is None or geom.is_empty or not geom.is_valid:
                _falla(
                    "No fue posible reparar la geometría inválida.",
                    archivo=archivo, fila=idx, columna="geometry", **ctx,
                )

        geom_poligonal = _extraer_componentes_poligonales(geom)
        if geom_poligonal is None or geom_poligonal.is_empty:
            _falla(
                "No fue posible obtener una geometría poligonal válida "
                "para esta vereda.",
                archivo=archivo, fila=idx, columna="geometry", **ctx,
            )

        geometrias_finales.append(geom_poligonal)

    # El CSV entrega la geometría en EPSG:4326 (grados). Se construye el
    # GeoDataFrame en ese CRS y se proyecta temporalmente a EPSG:9377 (una
    # unidad métrica) únicamente para poder simplificar con una tolerancia
    # en metros; luego se vuelve a EPSG:4326 para el archivo final.
    gdf = gpd.GeoDataFrame(df.copy(), geometry=geometrias_finales, crs=config.CRS_ORIGEN)

    gdf = gdf.to_crs(config.CRS_SIMPLIFICACION)
    gdf["geometry"] = gdf["geometry"].simplify(
        config.SIMPLIFY_TOLERANCE_METERS, preserve_topology=True
    )

    invalidas_post_simplificacion = ~gdf["geometry"].is_valid
    if invalidas_post_simplificacion.any():
        idx_invalida = gdf.index[invalidas_post_simplificacion][0]
        ctx = _contexto_fila(df, idx_invalida)
        _falla(
            "La geometría quedó inválida tras la simplificación.",
            archivo=archivo, fila=idx_invalida, columna="geometry", **ctx,
        )

    gdf = gdf.to_crs(config.CRS_SALIDA)

    invalidas_post_transformacion = ~gdf["geometry"].is_valid
    if invalidas_post_transformacion.any():
        idx_invalida = gdf.index[invalidas_post_transformacion][0]
        ctx = _contexto_fila(df, idx_invalida)
        _falla(
            "La geometría quedó inválida tras transformar de vuelta a "
            "EPSG:4326.",
            archivo=archivo, fila=idx_invalida, columna="geometry", **ctx,
        )

    return gdf, reparadas


# ---------------------------------------------------------------------------
# Construcción de campos derivados y GeoJSON
# ---------------------------------------------------------------------------

def _valor_o_none(serie: pd.Series, idx):
    valor = serie[idx]
    if pd.isna(valor):
        return None
    return float(valor)


def _estado_presencia_binaria(valor) -> str | None:
    """Traduce 0/None/positivo a 'NO'/'NO_DISPONIBLE'/'SI'."""
    if valor is None:
        return None
    if valor > 0:
        return "SI"
    return "NO"


def construir_geojson(
    gdf: gpd.GeoDataFrame,
    proyecto: dict,
    vss_valido: pd.Series,
    banderas: dict[str, pd.Series],
    porcentajes: dict[str, pd.Series],
    distancias: dict[str, pd.Series],
    cultivos_ha: pd.Series,
    puntajes: dict[str, pd.Series],
) -> dict:
    features = []

    for idx in gdf.index:
        fila = gdf.loc[idx]

        buffer_pct = _valor_o_none(porcentajes["BUFFER_DISTRIBUCION_PORCENTAJE"], idx)
        buffer_dentro = _valor_o_none(porcentajes["BUFFER_DISTRIBUCION_PORCENTAJE_TECHOS_DENTRO"], idx)
        buffer_fuera = _valor_o_none(porcentajes["BUFFER_DISTRIBUCION_PORCENTAJE_TECHOS_FUERA"], idx)
        cultivos_pct = _valor_o_none(porcentajes["CULTIVOS_ILICITOS_PORCENTAJE"], idx)
        densidad = _valor_o_none(porcentajes["DENSIDAD"], idx)

        dist_prom = _valor_o_none(distancias["DISTANCIA_PROMEDIO_VIVIENDAS_VIAS"], idx)
        dist_min = _valor_o_none(distancias["DISTANCIA_MINIMA_VIVIENDAS_VIAS"], idx)
        dist_max = _valor_o_none(distancias["DISTANCIA_MAXIMA_VIVIENDAS_VIAS"], idx)

        cultivos_ha_valor = _valor_o_none(cultivos_ha, idx)

        propiedades = {
            "proyectoId": proyecto["id"],
            "VER_CCDGO": fila[config.COLUMNA_CODIGO_VEREDA],
            "DEPARTAMENTO": fila["DEPARTAMENTO"],
            "MUNICIPIO": fila["MUNICIPIO"],
            "VEREDA": fila["VEREDA"],
            "ISA": bool(banderas["ISA"][idx]),
            "FUNDACION": bool(banderas["FUNDACION"][idx]),
            "CBG": bool(banderas["CBG"][idx]),
            "ECP": bool(banderas["ECP"][idx]),
            "UPME": bool(banderas["UPME"][idx]),
            "OPERADOR_ZNI": bool(banderas["OPERADOR_ZNI"][idx]),
            "BUFFER_DISTRIBUCION_PORCENTAJE": buffer_pct,
            "BUFFER_DISTRIBUCION_PORCENTAJE_TECHOS_DENTRO": buffer_dentro,
            "BUFFER_DISTRIBUCION_PORCENTAJE_TECHOS_FUERA": buffer_fuera,
            "PDET": fila["PDET"],
            "ZOMAC": fila["ZOMAC"],
            "VSS_GIRASOLE": int(vss_valido[idx]),
            "CULTIVOS_ILICITOS_HA": cultivos_ha_valor,
            "CULTIVOS_ILICITOS_PORCENTAJE": cultivos_pct,
            "CULTIVOS_ILICITOS_PRESENCIA": _estado_presencia_binaria(cultivos_ha_valor),
            "NIVEL_SEGURIDAD": fila["NIVEL_SEGURIDAD"],
            "DISTANCIA_PROMEDIO_VIVIENDAS_VIAS": dist_prom,
            "DISTANCIA_MINIMA_VIVIENDAS_VIAS": dist_min,
            "DISTANCIA_MAXIMA_VIVIENDAS_VIAS": dist_max,
            "DISTRIBUCION_ENERGIA_PRESENCIA": _estado_presencia_binaria(buffer_pct),
            "DENSIDAD": densidad,
            "runapCategorias": fila["_runap_categorias"],
            "runapNombres": fila["_runap_nombres"],
            "consejosComunitarios": fila["_consejos_comunitarios"],
            "resguardosIndigenas": fila["_resguardos_indigenas"],
            "CANTIDAD_CONSEJOS": int(fila["_cantidad_consejos"]),
            "CANTIDAD_RESGUARDOS": int(fila["_cantidad_resguardos"]),
            "RUNAP_TOTAL_PORCENTAJE": float(fila["_runap_total_porcentaje"]),
            "CONSEJO_TOTAL_PORCENTAJE": float(fila["_consejo_total_porcentaje"]),
            "RESGUARDO_TOTAL_PORCENTAJE": float(fila["_resguardo_total_porcentaje"]),
            "AREA_PROTEGIDA_PRESENCIA": bool(len(fila["_runap_categorias"]) > 0),
            "CONSEJO_COMUNITARIO_PRESENCIA": bool(len(fila["_consejos_comunitarios"]) > 0),
            "RESGUARDO_INDIGENA_PRESENCIA": bool(len(fila["_resguardos_indigenas"]) > 0),
            # Puntaje de priorización YA CALCULADO externamente (no se
            # recalcula en este proyecto).
            "INFLUENCIA_PUNTAJE": _valor_o_none(puntajes["INFLUENCIA_PUNTAJE"], idx),
            "VSS_PUNTAJE": _valor_o_none(puntajes["VSS_PUNTAJE"], idx),
            "DISTRIBUCION_PUNTAJE": _valor_o_none(puntajes["DISTRIBUCION_PUNTAJE"], idx),
            "TERRITORIO_PUNTAJE": _valor_o_none(puntajes["TERRITORIO_PUNTAJE"], idx),
            "RUNAP_PUNTAJE": _valor_o_none(puntajes["RUNAP_PUNTAJE"], idx),
            "ETNICO_PUNTAJE": _valor_o_none(puntajes["ETNICO_PUNTAJE"], idx),
            "SEGURIDAD_PUNTAJE": _valor_o_none(puntajes["SEGURIDAD_PUNTAJE"], idx),
            "DISTANCIA_PUNTAJE": _valor_o_none(puntajes["DISTANCIA_PUNTAJE"], idx),
            "PUNTAJE_PRIORIZACION": _valor_o_none(puntajes["puntaje"], idx),
        }

        features.append({
            "type": "Feature",
            "geometry": json.loads(gpd.GeoSeries([fila.geometry]).to_json())["features"][0]["geometry"],
            "properties": propiedades,
        })

    return {"type": "FeatureCollection", "features": features}


def _escribir_json_atomico(ruta: Path, datos: dict, *, minificar: bool = False) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_path = tempfile.mkstemp(dir=str(ruta.parent), suffix=".tmp")
    try:
        with open(fd, "w", encoding="utf-8") as f:
            if minificar:
                json.dump(datos, f, ensure_ascii=False, separators=(",", ":"))
            else:
                json.dump(datos, f, ensure_ascii=False, indent=2)
        Path(temp_path).replace(ruta)
    except Exception:
        Path(temp_path).unlink(missing_ok=True)
        raise


# ---------------------------------------------------------------------------
# Orquestación principal
# ---------------------------------------------------------------------------

def procesar_proyecto(proyecto: dict, df: pd.DataFrame, archivo: str) -> tuple[dict, int]:
    validar_binarias_si_no(df, proyecto, archivo)
    banderas = validar_banderas_influencia(df, proyecto, archivo)
    validar_nivel_seguridad(df, proyecto, archivo)
    vss_valido = validar_vss_girasole(df, proyecto, archivo)
    porcentajes = validar_porcentajes(df, proyecto, archivo)
    distancias = validar_distancias(df, proyecto, archivo)
    cultivos_ha = validar_cultivos_ilicitos_ha(df, proyecto, archivo)
    puntajes = validar_puntajes(df, proyecto, archivo)

    df = procesar_columnas_diccionario(df, proyecto, archivo)

    gdf, reparadas = procesar_geometrias(df, proyecto, archivo)

    geojson = construir_geojson(
        gdf, proyecto, vss_valido, banderas, porcentajes, distancias, cultivos_ha, puntajes
    )

    return geojson, reparadas


def main() -> int:
    print("Iniciando preprocesamiento de datos de Girasole (Chocó Biogeográfico)...\n")

    try:
        dataframes: dict[str, pd.DataFrame] = {}
        archivos: dict[str, str] = {}
        for proyecto in config.PROYECTOS:
            ruta = _encontrar_archivo_csv(proyecto)
            archivos[proyecto["id"]] = ruta.name
            dataframes[proyecto["id"]] = leer_csv(proyecto)

        validar_unicidad_entre_proyectos(dataframes)

        resumen_proyectos = []
        total_veredas = 0

        for proyecto in config.PROYECTOS:
            df = dataframes[proyecto["id"]]
            archivo = archivos[proyecto["id"]]
            geojson, reparadas = procesar_proyecto(proyecto, df, archivo)

            ruta_salida = config.OUTPUT_DATA_DIR / proyecto["archivo_salida"]
            _escribir_json_atomico(ruta_salida, geojson, minificar=True)

            n_veredas = len(geojson["features"])
            total_veredas += n_veredas

            resumen_proyectos.append({
                "id": proyecto["id"],
                "nombre": proyecto["nombre"],
                "archivo": proyecto["archivo_salida"],
                "archivo_origen": archivo,
                "veredas": n_veredas,
                "reparadas": reparadas,
            })

        manifest = {
            "generadoEn": datetime.now(timezone.utc).isoformat(),
            "crsOrigen": config.CRS_ORIGEN,
            "crsSalida": config.CRS_SALIDA,
            "toleranciaSimplificacionMetros": config.SIMPLIFY_TOLERANCE_METERS,
            "versionEsquema": config.VERSION_ESQUEMA,
            "totalVeredas": total_veredas,
            "proyectos": [
                {
                    "id": r["id"],
                    "nombre": r["nombre"],
                    "archivo": r["archivo"],
                    "veredas": r["veredas"],
                }
                for r in resumen_proyectos
            ],
        }
        _escribir_json_atomico(config.OUTPUT_DATA_DIR / "manifest.json", manifest)

    except ValidationError as error:
        print("\nError de validación. El preprocesamiento se detuvo.\n", file=sys.stderr)
        print(str(error), file=sys.stderr)
        return 1
    except Exception as error:  # noqa: BLE001
        print(f"\nError inesperado durante el preprocesamiento: {error}", file=sys.stderr)
        return 1

    print("Preprocesamiento completado correctamente.\n")
    for r in resumen_proyectos:
        print(f"Proyecto: {r['nombre']}")
        print(f"Archivo de origen: {r['archivo_origen']}")
        print(f"Veredas procesadas: {r['veredas']}")
        print(f"Geometrías reparadas: {r['reparadas']}")
        print(f"Archivo generado: public/data/{r['archivo']}\n")

    print(f"Total de veredas procesadas: {total_veredas}")
    print(f"CRS de salida: {config.CRS_SALIDA}")
    print(f"Tolerancia de simplificación: {config.SIMPLIFY_TOLERANCE_METERS} metros")

    return 0


if __name__ == "__main__":
    sys.exit(main())
