"""
Orquestador Principal del Pipeline ETL ('Commercial ETL & BI Dashboard').

Ejecuta secuencialmente las etapas:
1. Extract (`src/etl/extract.py`): lectura de CSV crudos desde `data/raw/`.
2. Transform (`src/etl/transform.py`): limpieza, normalización y cálculo de KPIs comerciales.
3. Load (`src/etl/load.py`): creación de esquema y carga idempotente (UPSERT) en PostgreSQL.

Uso:
    python src/run_etl.py
    python src/run_etl.py --dry-run
"""

from __future__ import annotations

import argparse
import logging
import sys
import time
from pathlib import Path

# Asegurar que la raíz del proyecto esté en sys.path al ejecutar `python src/run_etl.py`
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.etl.extract import extract_all
from src.etl.transform import transform_all


def configure_logging() -> None:
    """Configura el sistema de logging estándar de Python hacia consola y archivo."""
    log_dir = PROJECT_ROOT / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "etl_pipeline.log"

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)-14s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)
    root_logger.handlers.clear()

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)

    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setFormatter(formatter)
    root_logger.addHandler(file_handler)


def parse_args() -> argparse.Namespace:
    """Parsea argumentos de línea de comandos."""
    parser = argparse.ArgumentParser(
        description="Orquestador del Pipeline ETL Comercial hacia PostgreSQL."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Ejecuta Extract y Transform validando la calidad de datos sin insertar en PostgreSQL.",
    )
    return parser.parse_args()


def run_pipeline(dry_run: bool = False) -> int:
    """Ejecuta el flujo completo ETL y registra métricas de resumen."""
    configure_logging()
    logger = logging.getLogger("etl.runner")

    start_time = time.perf_counter()
    logger.info("=" * 72)
    logger.info("INICIANDO PIPELINE ETL - COMMERCIAL ETL & BI DASHBOARD")
    logger.info("=" * 72)

    try:
        # 1. EXTRACT
        raw_data = extract_all()

        # 2. TRANSFORM
        clean_data = transform_all(raw_data)

        df_ventas = clean_data["fact_ventas"]
        df_insumos = clean_data["fact_inventario_insumos"]

        facturacion_total = float(df_ventas["ingreso_total"].sum())
        ganancia_neta = float(df_ventas["ganancia_neta"].sum())
        margen_global = (ganancia_neta / facturacion_total * 100.0) if facturacion_total else 0.0
        insumos_quiebre = int(df_insumos["en_quiebre"].sum())

        logger.info("-" * 72)
        logger.info(
            "RESUMEN DE CALIDAD Y MÉTRICAS TRANSFORMADAS:\n"
            "  • Productos limpios:           %d\n"
            "  • Insumos auditados:           %d (En quiebre de stock: %d)\n"
            "  • Ventas válidas:              %d\n"
            "  • Facturación Total:           $%s\n"
            "  • Ganancia Neta Total:         $%s\n"
            "  • Margen Ponderado Global:     %.2f%%",
            len(clean_data["dim_productos"]),
            len(df_insumos),
            insumos_quiebre,
            len(df_ventas),
            f"{facturacion_total:,.2f}",
            f"{ganancia_neta:,.2f}",
            margen_global,
        )
        logger.info("-" * 72)

        # 3. LOAD
        if dry_run:
            logger.info(
                "Modo --dry-run activado: se omitió la carga en PostgreSQL tras validar Extract & Transform."
            )
        else:
            from src.etl.load import load_all

            load_all(clean_data)

        elapsed = time.perf_counter() - start_time
        logger.info("=" * 72)
        logger.info("PIPELINE ETL FINALIZADO CON ÉXITO EN %.2f SEGUNDOS.", elapsed)
        logger.info("=" * 72)
        return 0

    except Exception as exc:
        logger.exception("Error crítico durante la ejecución del pipeline ETL: %s", exc)
        return 1


if __name__ == "__main__":
    args = parse_args()
    sys.exit(run_pipeline(dry_run=args.dry_run))
