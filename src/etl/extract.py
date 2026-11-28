"""
Módulo Extract del Pipeline ETL.

Responsable de leer los archivos CSV crudos desde `data/raw/`, validar la
existencia de archivos y columnas requeridas, y registrar en los logs el
volumen de registros extraídos.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Dict

import pandas as pd

logger = logging.getLogger("etl.extract")

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_RAW_DIR = PROJECT_ROOT / "data" / "raw"

EXPECTED_FILES: Dict[str, list[str]] = {
    "productos_costos": [
        "id_producto",
        "nombre",
        "categoria",
        "costo_unitario",
        "precio_lista",
    ],
    "insumos_stock": [
        "id_insumo",
        "nombre_insumo",
        "id_producto_asociado",
        "stock_actual",
        "stock_minimo",
        "costo_reposicion",
        "fecha_actualizacion",
    ],
    "ventas": [
        "fecha",
        "id_venta",
        "id_producto",
        "cantidad",
        "precio_unitario",
        "canal_venta",
    ],
}


def extract_csv(file_path: Path, required_columns: list[str]) -> pd.DataFrame:
    """Lee un archivo CSV crudo, valida sus columnas y registra la cantidad de filas."""
    if not file_path.exists():
        raise FileNotFoundError(
            f"No se encontró el archivo requerido: {file_path}. "
            "Ejecuta primero `python src/generate_data.py`."
        )

    df = pd.read_csv(file_path, encoding="utf-8")
    missing_cols = set(required_columns) - set(df.columns)
    if missing_cols:
        raise ValueError(
            f"El archivo {file_path.name} no contiene las columnas esperadas: {sorted(missing_cols)}"
        )

    logger.info(
        "[EXTRACT] Archivo '%s' leído exitosamente -> %d filas, %d columnas.",
        file_path.name,
        len(df),
        len(df.columns),
    )
    return df


def extract_all(raw_dir: Path = DEFAULT_RAW_DIR) -> Dict[str, pd.DataFrame]:
    """Extrae todos los datasets crudos desde `data/raw/`."""
    logger.info("Iniciando etapa EXTRACT desde: %s", raw_dir)
    extracted: Dict[str, pd.DataFrame] = {}

    for dataset_name, req_cols in EXPECTED_FILES.items():
        csv_path = raw_dir / f"{dataset_name}.csv"
        extracted[dataset_name] = extract_csv(csv_path, req_cols)

    total_rows = sum(len(df) for df in extracted.values())
    logger.info(
        "Etapa EXTRACT finalizada. Total de registros crudos leídos: %d",
        total_rows,
    )
    return extracted
