"""
Módulo Transform del Pipeline ETL.

Responsable de la limpieza, normalización, validación de integridad referencial
y cálculo de métricas comerciales derivadas sobre los datasets extraídos:
- Eliminación de duplicados
- Estandarización de fechas al formato ISO `YYYY-MM-DD`
- Normalización de textos (espacios, capitalización y acrónimos)
- Filtrado y registro en logs de registros inválidos o huérfanos
- Cálculo de `ingreso_total`, `costo_total`, `ganancia_neta` y `margen_porcentaje`
"""

from __future__ import annotations

import logging
import re
from typing import Dict

import numpy as np
import pandas as pd

logger = logging.getLogger("etl.transform")

ACRONYM_MAP = {
    "dtf": "DTF",
    "uv": "UV",
    "xl": "XL",
    "3d": "3D",
    "aaa": "AAA",
    "a4": "A4",
    "1l": "1L",
    "1kg": "1Kg",
    "500ml": "500ml",
    "750ml": "750ml",
    "60cm": "60cm",
    "30cm": "30cm",
    "100m": "100m",
    "5000m": "5000m",
    "38x42cm": "38x42cm",
    "x10": "x10",
    "x36": "x36",
    "x100": "x100",
    "a+b": "A+B",
}

CANAL_CANONICAL_MAP = {
    "tienda online": "Tienda Online",
    "local comercial": "Local Comercial",
    "mayorista / corporativo": "Mayorista / Corporativo",
    "instagram / whatsapp": "Instagram / WhatsApp",
    "marketplace": "Marketplace",
}

CATEGORIA_CANONICAL_MAP = {
    "indumentaria estampada": "Indumentaria Estampada",
    "accesorios personalizados": "Accesorios Personalizados",
    "básicos premium": "Básicos Premium",
    "basicos premium": "Básicos Premium",
    "corporativo & merch": "Corporativo & Merch",
    "sublimación & regalería": "Sublimación & Regalería",
    "sublimacion & regaleria": "Sublimación & Regalería",
}


def normalize_id(series: pd.Series) -> pd.Series:
    """Limpia espacios y estandariza identificadores en mayúsculas."""
    cleaned = series.astype("string").str.strip().str.upper()
    return cleaned.replace({"": pd.NA, "NAN": pd.NA, "NONE": pd.NA})


def normalize_display_text(value: object) -> str | None:
    """Normaliza un texto eliminando espacios múltiples y restaurando acrónimos comerciales."""
    if pd.isna(value):
        return None
    raw = re.sub(r"\s+", " ", str(value).strip())
    if not raw:
        return None

    words = raw.title().split(" ")
    normalized_words = []
    for word in words:
        clean_key = word.lower().strip("()")
        if clean_key in ACRONYM_MAP:
            prefix = "(" if word.startswith("(") else ""
            suffix = ")" if word.endswith(")") else ""
            normalized_words.append(f"{prefix}{ACRONYM_MAP[clean_key]}{suffix}")
        elif word.lower() in ("de", "y", "en", "con", "x"):
            normalized_words.append(word.lower())
        else:
            normalized_words.append(word)
    return " ".join(normalized_words)


def parse_mixed_dates(series: pd.Series) -> pd.Series:
    """
    Parsea una serie con fechas en múltiples formatos ('YYYY-MM-DD', 'DD/MM/YYYY',
    'YYYY/MM/DD', 'DD-MM-YYYY') y las devuelve estandarizadas como 'YYYY-MM-DD'.
    Los valores inválidos quedan como NaT/NaN.
    """
    raw = series.astype("string").str.strip()
    parsed = pd.Series(pd.NaT, index=series.index, dtype="datetime64[ns]")

    formats = ["%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d", "%d-%m-%Y"]
    for fmt in formats:
        mask = parsed.isna() & raw.notna()
        if not mask.any():
            break
        parsed.loc[mask] = pd.to_datetime(raw.loc[mask], format=fmt, errors="coerce")

    return parsed.dt.strftime("%Y-%m-%d")


def transform_productos(df_raw: pd.DataFrame) -> pd.DataFrame:
    """Limpia y valida la tabla de dimensión `dim_productos`."""
    initial_count = len(df_raw)
    df = df_raw.copy()

    # 1. Normalización de strings
    df["id_producto"] = normalize_id(df["id_producto"])
    df["nombre"] = df["nombre"].apply(normalize_display_text)
    df["categoria"] = (
        df["categoria"]
        .astype("string")
        .str.strip()
        .str.lower()
        .map(CATEGORIA_CANONICAL_MAP)
        .fillna(df["categoria"].apply(normalize_display_text))
    )

    # 2. Conversión numérica
    df["costo_unitario"] = pd.to_numeric(df["costo_unitario"], errors="coerce")
    df["precio_lista"] = pd.to_numeric(df["precio_lista"], errors="coerce")

    # 3. Filtrado de registros inválidos (IDs nulos, costos/precios nulos o <= 0)
    valid_mask = (
        df["id_producto"].notna()
        & df["nombre"].notna()
        & df["categoria"].notna()
        & df["costo_unitario"].notna()
        & (df["costo_unitario"] > 0)
        & df["precio_lista"].notna()
        & (df["precio_lista"] > 0)
    )
    invalid_count = int((~valid_mask).sum())
    df = df.loc[valid_mask].copy()

    # 4. Eliminación de duplicados por clave primaria
    before_dedup = len(df)
    df = df.drop_duplicates(subset=["id_producto"], keep="first").copy()
    duplicates_removed = before_dedup - len(df)

    # 5. Columna derivada: margen sobre precio de lista (%)
    df["costo_unitario"] = df["costo_unitario"].round(2)
    df["precio_lista"] = df["precio_lista"].round(2)
    df["margen_lista_pct"] = (
        ((df["precio_lista"] - df["costo_unitario"]) / df["precio_lista"]) * 100.0
    ).round(2)

    df = df.sort_values("id_producto").reset_index(drop=True)

    logger.info(
        "[TRANSFORM] dim_productos -> Entrada: %d | Inválidos descartados: %d | "
        "Duplicados eliminados: %d | Salida limpia: %d",
        initial_count,
        invalid_count,
        duplicates_removed,
        len(df),
    )
    return df[
        [
            "id_producto",
            "nombre",
            "categoria",
            "costo_unitario",
            "precio_lista",
            "margen_lista_pct",
        ]
    ]


def transform_insumos(df_raw: pd.DataFrame, df_productos: pd.DataFrame) -> pd.DataFrame:
    """Limpia, valida y enriquece la tabla `fact_inventario_insumos`."""
    initial_count = len(df_raw)
    df = df_raw.copy()
    valid_product_ids = set(df_productos["id_producto"].unique())

    # 1. Normalización de strings y fechas
    df["id_insumo"] = normalize_id(df["id_insumo"])
    df["nombre_insumo"] = df["nombre_insumo"].apply(normalize_display_text)
    df["id_producto_asociado"] = normalize_id(df["id_producto_asociado"])
    df["fecha_actualizacion"] = parse_mixed_dates(df["fecha_actualizacion"])

    # 2. Conversión numérica
    df["stock_actual"] = pd.to_numeric(df["stock_actual"], errors="coerce")
    df["stock_minimo"] = pd.to_numeric(df["stock_minimo"], errors="coerce")
    df["costo_reposicion"] = pd.to_numeric(df["costo_reposicion"], errors="coerce")

    # 3. Validación de reglas de negocio e integridad referencial
    valid_mask = (
        df["id_insumo"].notna()
        & df["nombre_insumo"].notna()
        & df["id_producto_asociado"].isin(valid_product_ids)
        & df["stock_actual"].notna()
        & (df["stock_actual"] >= 0)
        & df["stock_minimo"].notna()
        & (df["stock_minimo"] >= 0)
        & df["costo_reposicion"].notna()
        & (df["costo_reposicion"] >= 0)
        & df["fecha_actualizacion"].notna()
    )
    invalid_count = int((~valid_mask).sum())
    df = df.loc[valid_mask].copy()

    # 4. Eliminación de duplicados
    before_dedup = len(df)
    df = df.drop_duplicates(subset=["id_insumo"], keep="first").copy()
    duplicates_removed = before_dedup - len(df)

    # 5. Tipado y cálculo de indicadores de quiebre y reposición
    df["stock_actual"] = df["stock_actual"].astype(int)
    df["stock_minimo"] = df["stock_minimo"].astype(int)
    df["costo_reposicion"] = df["costo_reposicion"].round(2)
    df["en_quiebre"] = df["stock_actual"] <= df["stock_minimo"]

    conditions = [
        df["stock_actual"] == 0,
        df["stock_actual"] <= (df["stock_minimo"] * 0.5),
        df["stock_actual"] <= df["stock_minimo"],
        df["stock_actual"] <= (df["stock_minimo"] * 1.25),
    ]
    choices = [
        "Crítico (Sin Stock)",
        "Alto (Stock < 50% Mín)",
        "Alerta (Bajo Mínimo)",
        "Preventivo",
    ]
    df["nivel_criticidad"] = np.select(conditions, choices, default="Óptimo")

    # Unidades recomendadas a reponer para alcanzar un stock objetivo seguro (1.5x stock_minimo)
    target_stock = np.ceil(df["stock_minimo"] * 1.5).astype(int)
    df["unidades_a_reponer"] = np.where(
        df["en_quiebre"],
        np.maximum(1, target_stock - df["stock_actual"]),
        0,
    )
    df["costo_total_reposicion"] = (
        df["unidades_a_reponer"] * df["costo_reposicion"]
    ).round(2)

    df = df.sort_values("id_insumo").reset_index(drop=True)

    logger.info(
        "[TRANSFORM] fact_inventario_insumos -> Entrada: %d | Inválidos descartados: %d | "
        "Duplicados eliminados: %d | Salida limpia: %d (En quiebre: %d)",
        initial_count,
        invalid_count,
        duplicates_removed,
        len(df),
        int(df["en_quiebre"].sum()),
    )

    return df[
        [
            "id_insumo",
            "nombre_insumo",
            "id_producto_asociado",
            "stock_actual",
            "stock_minimo",
            "costo_reposicion",
            "en_quiebre",
            "nivel_criticidad",
            "unidades_a_reponer",
            "costo_total_reposicion",
            "fecha_actualizacion",
        ]
    ]


def transform_ventas(df_raw: pd.DataFrame, df_productos: pd.DataFrame) -> pd.DataFrame:
    """Limpia, valida y calcula métricas financieras en `fact_ventas`."""
    initial_count = len(df_raw)
    df = df_raw.copy()
    valid_product_ids = set(df_productos["id_producto"].unique())

    # 1. Normalización de identificadores, canales y fechas
    df["id_venta"] = normalize_id(df["id_venta"])
    df["id_producto"] = normalize_id(df["id_producto"])
    df["fecha"] = parse_mixed_dates(df["fecha"])

    raw_canal = (
        df["canal_venta"]
        .astype("string")
        .str.strip()
        .str.replace(r"\s+", " ", regex=True)
        .str.lower()
    )
    df["canal_venta"] = raw_canal.map(CANAL_CANONICAL_MAP).fillna(
        df["canal_venta"].apply(normalize_display_text)
    )

    # 2. Conversión numérica
    df["cantidad"] = pd.to_numeric(df["cantidad"], errors="coerce")
    df["precio_unitario"] = pd.to_numeric(df["precio_unitario"], errors="coerce")

    # 3. Eliminación de duplicados por id_venta antes de validar reglas
    before_dedup = len(df)
    df = df.dropna(subset=["id_venta"]).drop_duplicates(subset=["id_venta"], keep="first").copy()
    duplicates_removed = before_dedup - len(df)

    # 4. Conteo detallado de causas de descarte para auditoría en logs
    bad_date_mask = df["fecha"].isna()
    bad_prod_mask = ~df["id_producto"].isin(valid_product_ids)
    bad_qty_mask = df["cantidad"].isna() | (df["cantidad"] <= 0)
    bad_price_mask = df["precio_unitario"].isna() | (df["precio_unitario"] <= 0)
    bad_canal_mask = df["canal_venta"].isna()

    valid_mask = ~(
        bad_date_mask | bad_prod_mask | bad_qty_mask | bad_price_mask | bad_canal_mask
    )
    invalid_count = int((~valid_mask).sum())

    logger.info(
        "[TRANSFORM] Auditoría de descartes en ventas -> "
        "Fechas inválidas: %d | Productos huérfanos/nulos: %d | "
        "Cantidades <= 0 o nulas: %d | Precios <= 0 o nulos: %d",
        int(bad_date_mask.sum()),
        int(bad_prod_mask.sum()),
        int(bad_qty_mask.sum()),
        int(bad_price_mask.sum()),
    )

    df = df.loc[valid_mask].copy()
    df["cantidad"] = df["cantidad"].astype(int)
    df["precio_unitario"] = df["precio_unitario"].round(2)

    # 5. Cruce con dim_productos para incorporar costo_unitario y calcular métricas derivadas
    cost_lookup = df_productos.set_index("id_producto")["costo_unitario"]
    df["costo_unitario"] = df["id_producto"].map(cost_lookup).astype(float).round(2)

    df["ingreso_total"] = (df["cantidad"] * df["precio_unitario"]).round(2)
    df["costo_total"] = (df["cantidad"] * df["costo_unitario"]).round(2)
    df["ganancia_neta"] = (df["ingreso_total"] - df["costo_total"]).round(2)
    df["margen_porcentaje"] = (
        (df["ganancia_neta"] / df["ingreso_total"]) * 100.0
    ).round(2)

    df = df.sort_values(["fecha", "id_venta"]).reset_index(drop=True)

    logger.info(
        "[TRANSFORM] fact_ventas -> Entrada: %d | Duplicados eliminados: %d | "
        "Inválidos descartados: %d | Salida limpia: %d",
        initial_count,
        duplicates_removed,
        invalid_count,
        len(df),
    )

    return df[
        [
            "id_venta",
            "fecha",
            "id_producto",
            "cantidad",
            "precio_unitario",
            "costo_unitario",
            "canal_venta",
            "ingreso_total",
            "costo_total",
            "ganancia_neta",
            "margen_porcentaje",
        ]
    ]


def transform_all(raw_datasets: Dict[str, pd.DataFrame]) -> Dict[str, pd.DataFrame]:
    """Ejecuta todas las transformaciones respetando el orden de dependencias relacionales."""
    logger.info("Iniciando etapa TRANSFORM...")

    dim_productos = transform_productos(raw_datasets["productos_costos"])
    fact_inventario_insumos = transform_insumos(raw_datasets["insumos_stock"], dim_productos)
    fact_ventas = transform_ventas(raw_datasets["ventas"], dim_productos)

    logger.info("Etapa TRANSFORM completada exitosamente.")
    return {
        "dim_productos": dim_productos,
        "fact_inventario_insumos": fact_inventario_insumos,
        "fact_ventas": fact_ventas,
    }
