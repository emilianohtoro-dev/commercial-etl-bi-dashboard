"""
Módulo Load del Pipeline ETL.

Responsable de:
1. Gestionar la conexión a PostgreSQL leyendo `DATABASE_URL` desde `.env`.
2. Crear automáticamente la base de datos destino (`commercial_bi`) si aún no existe.
3. Decodificar mensajes de error de `libpq`/`psycopg2` en Windows en español (CP1252/Latin-1).
4. Inicializar el esquema relacional (`sql/schema.sql`).
5. Realizar la carga idempotente (`UPSERT`: `INSERT ... ON CONFLICT DO UPDATE`)
   de `dim_productos`, `fact_inventario_insumos` y `fact_ventas` dentro de una
   transacción atómica para evitar duplicados en ejecuciones repetidas.
"""

from __future__ import annotations

import logging
import os
import sys
import tempfile
from pathlib import Path
from typing import Dict
from urllib.parse import quote_plus

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine, make_url

logger = logging.getLogger("etl.load")

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SCHEMA_PATH = PROJECT_ROOT / "sql" / "schema.sql"


def decode_pg_exception(exc: BaseException) -> str:
    """
    Decodifica errores de conexión de psycopg2/libpq en Windows cuando el servidor
    PostgreSQL devuelve mensajes en español codificados en Windows-1252 (CP1252),
    lo cual provoca un `UnicodeDecodeError` en lugar de mostrar el mensaje original.
    """
    candidates = [exc, getattr(exc, "__cause__", None), getattr(exc, "__context__", None)]
    for item in candidates:
        if isinstance(item, UnicodeDecodeError) and isinstance(item.object, (bytes, bytearray)):
            decoded = bytes(item.object).decode("cp1252", errors="replace").strip()
            return decoded
    return str(exc).strip()


def get_database_url() -> str:
    """Obtiene la URL de conexión a PostgreSQL desde variables de entorno (.env)."""
    load_dotenv(PROJECT_ROOT / ".env", override=True)

    db_url = os.getenv("DATABASE_URL", "").strip()
    if db_url:
        if db_url.startswith("postgres://"):
            db_url = db_url.replace("postgres://", "postgresql+psycopg2://", 1)
        elif db_url.startswith("postgresql://"):
            db_url = db_url.replace("postgresql://", "postgresql+psycopg2://", 1)
        return db_url

    host = os.getenv("DB_HOST", "localhost")
    port = os.getenv("DB_PORT", "5432")
    name = os.getenv("DB_NAME", "commercial_bi")
    user = os.getenv("DB_USER", "postgres")
    password = os.getenv("DB_PASSWORD", "postgres")
    return f"postgresql+psycopg2://{user}:{password}@{host}:{port}/{name}"


def get_db_engine(
    database_url: str | None = None,
    connect_timeout: int | None = None,
) -> Engine:
    """Crea y devuelve una instancia de SQLAlchemy Engine configurada según el motor."""
    url = database_url or get_database_url()
    parsed = make_url(url)

    if parsed.drivername.startswith("postgresql"):
        connect_args: dict[str, object] = {"client_encoding": "utf8"}
        if connect_timeout is not None:
            connect_args["connect_timeout"] = connect_timeout
    elif parsed.drivername.startswith("sqlite"):
        connect_args = {"check_same_thread": False}
    else:
        connect_args = {}

    return create_engine(
        url,
        pool_pre_ping=True,
        future=True,
        connect_args=connect_args,
    )


def save_database_url_to_env(
    password: str,
    user: str = "postgres",
    host: str = "localhost",
    port: int | str = 5432,
    db_name: str = "commercial_bi",
) -> str:
    """Guarda la URL de conexión PostgreSQL con la contraseña codificada en el archivo `.env`."""
    encoded_pwd = quote_plus(password)
    new_url = f"postgresql+psycopg2://{user}:{encoded_pwd}@{host}:{port}/{db_name}"
    env_content = (
        "# Variables de entorno para conexión a PostgreSQL\n"
        f"DATABASE_URL={new_url}\n\n"
        f"DB_HOST={host}\n"
        f"DB_PORT={port}\n"
        f"DB_NAME={db_name}\n"
        f"DB_USER={user}\n"
        f"DB_PASSWORD={password}\n"
    )
    (PROJECT_ROOT / ".env").write_text(env_content, encoding="utf-8")
    os.environ["DATABASE_URL"] = new_url
    return new_url


def ensure_database_exists(database_url: str | None = None) -> None:
    """
    Verifica si la base de datos destino (ej. `commercial_bi`) existe en el servidor
    PostgreSQL; si no existe, se conecta a la base `postgres` y la crea automáticamente.
    Si falla por contraseña en una terminal interactiva, solicita la contraseña y actualiza `.env`.
    """
    raw_url = database_url or get_database_url()
    parsed_url = make_url(raw_url)
    target_db = parsed_url.database

    if not target_db or not parsed_url.drivername.startswith("postgresql"):
        return

    def _try_ensure(url_obj) -> None:
        admin_url = url_obj.set(database="postgres")
        admin_engine = create_engine(
            admin_url,
            isolation_level="AUTOCOMMIT",
            future=True,
            connect_args={"client_encoding": "utf8"},
        )
        try:
            with admin_engine.connect() as conn:
                exists = conn.execute(
                    text("SELECT 1 FROM pg_database WHERE datname = :dbname"),
                    {"dbname": target_db},
                ).scalar()

                if not exists:
                    safe_db_name = target_db.replace('"', '""')
                    conn.execute(text(f'CREATE DATABASE "{safe_db_name}" ENCODING \'UTF8\''))
                    logger.info(
                        "[LOAD] Base de datos '%s' no existía y fue creada automáticamente en PostgreSQL.",
                        target_db,
                    )
                else:
                    logger.info("[LOAD] Base de datos '%s' detectada en PostgreSQL.", target_db)
        finally:
            admin_engine.dispose()

    try:
        _try_ensure(parsed_url)
    except Exception as exc:
        readable_msg = decode_pg_exception(exc)
        if sys.stdin is not None and sys.stdin.isatty() and "password" in readable_msg.lower():
            print("\n" + "=" * 72)
            print(f"ATENCIÓN: La contraseña en .env fue rechazada por PostgreSQL ({parsed_url.host}:{parsed_url.port}).")
            try:
                user_pwd = input(
                    f"Ingresa la contraseña real de tu usuario PostgreSQL '{parsed_url.username}' y presiona Enter: "
                ).strip()
            except EOFError:
                user_pwd = ""

            if user_pwd:
                # Probar en el puerto configurado y también en 5432/5433 (ya que tienes PostgreSQL 14 y 18 instalados)
                ports_to_try = [parsed_url.port or 5432]
                for p in (5432, 5433):
                    if p not in ports_to_try:
                        ports_to_try.append(p)

                for port_candidate in ports_to_try:
                    try:
                        new_url_str = save_database_url_to_env(
                            password=user_pwd,
                            user=parsed_url.username or "postgres",
                            host=parsed_url.host or "localhost",
                            port=port_candidate,
                            db_name=target_db,
                        )
                        _try_ensure(make_url(new_url_str))
                        logger.info(
                            "[LOAD] Contraseña guardada exitosamente en .env (puerto %s).",
                            port_candidate,
                        )
                        return
                    except Exception as retry_exc:
                        readable_msg = decode_pg_exception(retry_exc)

        raise RuntimeError(
            f"No fue posible conectar a PostgreSQL ({parsed_url.host}:{parsed_url.port} "
            f"con usuario '{parsed_url.username}').\n"
            f"Detalle del servidor: {readable_msg}\n"
            f"Solución: Edita el archivo `.env` y coloca la contraseña real de tu usuario PostgreSQL en `DATABASE_URL`."
        ) from None


def initialize_schema(engine: Engine, schema_path: Path = DEFAULT_SCHEMA_PATH) -> None:
    """Ejecuta el script DDL `sql/schema.sql` para asegurar que las tablas e índices existan."""
    if not schema_path.exists():
        raise FileNotFoundError(f"No se encontró el archivo DDL: {schema_path}")

    ddl_script = schema_path.read_text(encoding="utf-8")
    statements = [
        stmt.strip()
        for stmt in ddl_script.split(";")
        if stmt.strip()
        and not all(line.strip().startswith("--") for line in stmt.strip().splitlines())
    ]

    try:
        with engine.begin() as conn:
            for statement in statements:
                conn.execute(text(statement))
    except Exception as exc:
        readable_msg = decode_pg_exception(exc)
        raise RuntimeError(
            f"Error al inicializar el esquema en PostgreSQL: {readable_msg}"
        ) from None

    logger.info("[LOAD] Esquema relacional verificado/creado desde '%s'.", schema_path.name)


def _to_python_scalar(val: object) -> object:
    """Convierte escalares NumPy/Pandas a tipos nativos Python para compatibilidad DBAPI/SQLite."""
    if pd.isna(val):
        return None
    if hasattr(val, "item"):
        return val.item()
    return val


def upsert_table(
    engine: Engine,
    table_name: str,
    df: pd.DataFrame,
    primary_key: str,
    timestamp_col: str,
    batch_size: int = 1000,
) -> int:
    """
    Realiza una carga idempotente (UPSERT) en PostgreSQL usando
    `INSERT INTO ... ON CONFLICT (pk) DO UPDATE SET ...`.
    """
    if df.empty:
        logger.warning("[LOAD] DataFrame para '%s' está vacío. Se omite la carga.", table_name)
        return 0

    columns = list(df.columns)
    col_names_sql = ", ".join(columns)
    bind_params_sql = ", ".join(f":{col}" for col in columns)

    update_cols = [col for col in columns if col != primary_key]
    update_set_sql = ", ".join(f"{col} = EXCLUDED.{col}" for col in update_cols)
    update_set_sql += f", {timestamp_col} = CURRENT_TIMESTAMP"

    upsert_sql = text(
        f"""
        INSERT INTO {table_name} ({col_names_sql})
        VALUES ({bind_params_sql})
        ON CONFLICT ({primary_key})
        DO UPDATE SET {update_set_sql};
        """
    )

    raw_records = df.to_dict(orient="records")
    records = [
        {k: _to_python_scalar(v) for k, v in row.items()}
        for row in raw_records
    ]
    total_loaded = 0

    with engine.begin() as conn:
        for start in range(0, len(records), batch_size):
            batch = records[start : start + batch_size]
            conn.execute(upsert_sql, batch)
            total_loaded += len(batch)

    logger.info(
        "[LOAD] Tabla '%s' actualizada de forma idempotente -> %d registros procesados (UPSERT).",
        table_name,
        total_loaded,
    )
    return total_loaded


def load_all(
    transformed_datasets: Dict[str, pd.DataFrame],
    engine: Engine | None = None,
    schema_path: Path = DEFAULT_SCHEMA_PATH,
) -> Dict[str, int]:
    """
    Orquesta la creación de la base de datos (si no existe), creación de esquema
    y carga idempotente de todas las tablas respetando la integridad referencial.
    """
    logger.info("Iniciando etapa LOAD en PostgreSQL...")
    if engine is None:
        ensure_database_exists()
        db_engine = get_db_engine()
    else:
        db_engine = engine

    initialize_schema(db_engine, schema_path=schema_path)

    counts: Dict[str, int] = {}
    counts["dim_productos"] = upsert_table(
        engine=db_engine,
        table_name="dim_productos",
        df=transformed_datasets["dim_productos"],
        primary_key="id_producto",
        timestamp_col="actualizado_en",
    )
    counts["fact_inventario_insumos"] = upsert_table(
        engine=db_engine,
        table_name="fact_inventario_insumos",
        df=transformed_datasets["fact_inventario_insumos"],
        primary_key="id_insumo",
        timestamp_col="cargado_en",
    )
    counts["fact_ventas"] = upsert_table(
        engine=db_engine,
        table_name="fact_ventas",
        df=transformed_datasets["fact_ventas"],
        primary_key="id_venta",
        timestamp_col="cargado_en",
    )

    logger.info("Etapa LOAD finalizada con éxito: %s", counts)
    return counts


def get_demo_sqlite_path() -> Path:
    """Devuelve la ruta del Data Warehouse SQLite embebido en el directorio temporal del sistema."""
    return Path(tempfile.gettempdir()) / "commercial_bi_demo.db"


def bootstrap_sqlite_demo_warehouse(db_path: Path | None = None) -> Engine:
    """
    Inicializa y puebla un Data Warehouse SQLite embebido ejecutando el pipeline ETL real
    (`extract_all` -> `transform_all` -> `load_all`) si aún no contiene datos.
    Permite ejecutar el dashboard en modo 1-clic en Streamlit Cloud sin PostgreSQL externo.
    """
    target_path = db_path or get_demo_sqlite_path()
    target_path.parent.mkdir(parents=True, exist_ok=True)
    sqlite_url = f"sqlite:///{target_path.as_posix()}"
    engine = get_db_engine(sqlite_url)

    needs_etl = True
    try:
        with engine.connect() as conn:
            row_count = conn.execute(text("SELECT COUNT(*) FROM fact_ventas")).scalar()
            if row_count and int(row_count) > 0:
                needs_etl = False
    except Exception:
        needs_etl = True

    if needs_etl:
        from src.etl.extract import extract_all
        from src.etl.transform import transform_all

        logger.info("[LOAD] Inicializando Data Warehouse SQLite demo en: %s", target_path)
        raw_data = extract_all()
        clean_data = transform_all(raw_data)
        load_all(clean_data, engine=engine)

    return engine
