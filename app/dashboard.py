"""
Dashboard Interactivo de Gestión Comercial ('Commercial ETL & BI Dashboard').

Conectado directamente a PostgreSQL mediante SQLAlchemy (`DATABASE_URL` en `.env`),
con fallback automático a Data Warehouse SQLite embebido en entornos cloud.
Diseño Light Editorial SaaS (cobalto/periwinkle sobre blanco puro y tipografía tabular):
1. Tira segmentada de 4 KPIs superiores (Facturación, Ganancia Neta, Margen %, Quiebres)
2. Resumen operativo con barras de progreso (Líder, Margen a optimizar, Salud de stock)
3. Evolución mensual, rentabilidad por producto/categoría y estacionalidad semanal
4. Tabla de monitoreo de insumos con indicador visual de salud y costo de reposición

Ejecución:
    streamlit run app/dashboard.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from sqlalchemy import text

# Agregar raíz del proyecto al path para reutilizar configuración de base de datos
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.etl.load import (
    bootstrap_sqlite_demo_warehouse,
    decode_pg_exception,
    get_database_url,
    get_db_engine,
    save_database_url_to_env,
)
from src.run_etl import run_pipeline

# Configuración de página Streamlit
st.set_page_config(
    page_title="Commercial BI Dashboard | Indumentaria & Personalizados",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# =============================================================================
# ESTILOS CSS EDITORIAL SAAS (LIGHT MODE · COBALTO & PERIWINKLE)
# =============================================================================
st.markdown(
    """
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Plus+Jakarta+Sans:wght@600;700;800&display=swap');

        /* Lienzo principal y tipografía */
        .stApp {
            background-color: #FFFFFF;
            color: #0F172A;
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        }
        .block-container {
            padding-top: 1.4rem;
            padding-bottom: 2.5rem;
            max-width: 1220px;
        }

        /* Sidebar estilizado */
        section[data-testid="stSidebar"] {
            background-color: #F7F8FB !important;
            border-right: 1px solid #E5E7EB;
        }
        .sidebar-group-label {
            font-size: 0.72rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            color: #64748B;
            margin: 12px 0 4px 0;
        }
        /* Etiquetas Multiselect en sidebar */
        span[data-baseweb="tag"] {
            background-color: #EEF2FF !important;
            border: 1px solid #C7D2FE !important;
            border-radius: 6px !important;
            color: #3B5BDB !important;
            font-weight: 500 !important;
            max-width: 100% !important;
            margin: 2px 3px !important;
        }
        span[data-baseweb="tag"] span {
            max-width: 190px !important;
            color: #3B5BDB !important;
        }
        span[data-baseweb="tag"] svg {
            fill: #3B5BDB !important;
        }

        /* Botón primario estilo dark-ink */
        button[kind="primary"] {
            background-color: #0F172A !important;
            color: #FFFFFF !important;
            border: 1px solid #0F172A !important;
            border-radius: 8px !important;
            font-weight: 600 !important;
            transition: background-color 0.15s ease !important;
        }
        button[kind="primary"]:hover {
            background-color: #1E293B !important;
            border-color: #1E293B !important;
        }

        /* Encabezado editorial limpio */
        .page-header {
            display: flex;
            flex-wrap: wrap;
            justify-content: space-between;
            align-items: flex-end;
            gap: 12px;
            padding-bottom: 16px;
            margin-bottom: 18px;
            border-bottom: 1px solid #E5E7EB;
        }
        .page-title {
            font-family: 'Plus Jakarta Sans', 'Inter', sans-serif;
            font-size: clamp(1.6rem, 2.2vw, 2.15rem);
            font-weight: 700;
            color: #0F172A;
            letter-spacing: -0.03em;
            margin: 0;
            line-height: 1.15;
        }
        .page-subtitle {
            font-size: 0.9rem;
            color: #64748B;
            margin-top: 4px;
        }
        .status-pill {
            display: inline-flex;
            align-items: center;
            gap: 7px;
            background-color: #FFFFFF;
            border: 1px solid #E5E7EB;
            border-radius: 999px;
            padding: 6px 13px;
            font-size: 0.78rem;
            font-weight: 600;
            color: #334155;
            white-space: nowrap;
        }
        .status-dot {
            width: 7px;
            height: 7px;
            border-radius: 50%;
            display: inline-block;
        }

        /* Tira segmentada unificada de 4 KPIs */
        .kpi-strip {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 1px;
            background-color: #E5E7EB;
            border: 1px solid #E5E7EB;
            border-radius: 12px;
            overflow: hidden;
            margin-bottom: 22px;
        }
        .kpi-cell {
            background-color: #FFFFFF;
            padding: 18px 20px;
            box-sizing: border-box;
        }
        .kpi-label {
            font-size: 0.82rem;
            font-weight: 500;
            color: #64748B;
            margin-bottom: 6px;
        }
        .kpi-value {
            font-family: 'Plus Jakarta Sans', 'Inter', sans-serif;
            font-size: clamp(1.45rem, 1.8vw, 1.85rem);
            font-weight: 700;
            color: #0F172A;
            font-variant-numeric: tabular-nums;
            letter-spacing: -0.025em;
            line-height: 1.15;
            margin-bottom: 6px;
            white-space: nowrap;
        }
        .kpi-delta {
            font-size: 0.8rem;
            font-weight: 500;
            color: #64748B;
        }
        .kpi-delta-risk {
            color: #B91C1C;
            font-weight: 600;
        }

        /* Resumen operativo (3 tarjetas con barra de progreso) */
        .section-title {
            font-family: 'Plus Jakarta Sans', 'Inter', sans-serif;
            font-size: 0.98rem;
            font-weight: 600;
            color: #0F172A;
            margin: 4px 0 10px 0;
        }
        .ops-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
            gap: 14px;
            margin-bottom: 22px;
        }
        .ops-card {
            background-color: #FFFFFF;
            border: 1px solid #E5E7EB;
            border-radius: 12px;
            padding: 16px 18px;
            box-sizing: border-box;
            transition: border-color 0.15s ease;
        }
        .ops-card:hover {
            border-color: #CBD5E1;
        }
        .ops-top {
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 8px;
            margin-bottom: 10px;
        }
        .ops-tag {
            display: inline-flex;
            align-items: center;
            background-color: #F8FAFC;
            border: 1px solid #E5E7EB;
            border-radius: 6px;
            padding: 2px 8px;
            font-size: 0.75rem;
            font-weight: 500;
            color: #475569;
        }
        .ops-status {
            font-size: 0.76rem;
            font-weight: 600;
            white-space: nowrap;
        }
        .ops-headline {
            font-size: 0.96rem;
            font-weight: 600;
            color: #0F172A;
            margin-bottom: 12px;
            line-height: 1.3;
        }
        .ops-track {
            width: 100%;
            height: 6px;
            border-radius: 999px;
            overflow: hidden;
            margin-bottom: 10px;
        }
        .ops-fill {
            height: 100%;
            border-radius: 999px;
        }
        .ops-foot {
            display: flex;
            justify-content: space-between;
            align-items: center;
            font-size: 0.78rem;
            color: #64748B;
            font-variant-numeric: tabular-nums;
        }
        .ops-foot strong {
            color: #0F172A;
            font-weight: 600;
        }

        /* Encabezados de paneles / gráficos */
        .panel-header {
            display: flex;
            flex-wrap: wrap;
            justify-content: space-between;
            align-items: baseline;
            gap: 8px;
            margin: 6px 0 8px 0;
        }
        .panel-title {
            font-family: 'Plus Jakarta Sans', 'Inter', sans-serif;
            font-size: 1rem;
            font-weight: 600;
            color: #0F172A;
        }
        .panel-right-tag {
            font-size: 0.82rem;
            font-weight: 600;
            color: #3B5BDB;
        }
        .panel-hero {
            display: flex;
            align-items: baseline;
            gap: 8px;
            margin-bottom: 6px;
        }
        .panel-hero-val {
            font-family: 'Plus Jakarta Sans', 'Inter', sans-serif;
            font-size: 1.6rem;
            font-weight: 700;
            color: #0F172A;
            font-variant-numeric: tabular-nums;
            letter-spacing: -0.02em;
        }
        .panel-hero-cap {
            font-size: 0.85rem;
            color: #64748B;
        }

        /* Contenedores de gráficos Plotly en modo claro editorial */
        div[data-testid="stPlotlyChart"] {
            background-color: #FFFFFF;
            border: 1px solid #E5E7EB;
            border-radius: 12px;
            overflow: hidden !important;
            margin-bottom: 18px;
        }

        @media (prefers-reduced-motion: reduce) {
            *, *::before, *::after {
                transition: none !important;
                animation: none !important;
            }
        }
    </style>
    """,
    unsafe_allow_html=True,
)

DIAS_SEMANA_ORDEN = [
    "Lunes",
    "Martes",
    "Miércoles",
    "Jueves",
    "Viernes",
    "Sábado",
    "Domingo",
]
MAPA_DIAS = {
    0: "Lunes",
    1: "Martes",
    2: "Miércoles",
    3: "Jueves",
    4: "Viernes",
    5: "Sábado",
    6: "Domingo",
}

PLOTLY_CONFIG = {
    "displayModeBar": False,
    "responsive": True,
}


def render_panel_header(
    title: str,
    hero_value: str = "",
    hero_caption: str = "",
    right_tag: str = "",
) -> None:
    """Renderiza encabezado limpio estilo Editorial SaaS encima de cada panel o gráfico."""
    right_html = f'<span class="panel-right-tag">{right_tag}</span>' if right_tag else ""
    hero_html = ""
    if hero_value:
        cap_html = f'<span class="panel-hero-cap">{hero_caption}</span>' if hero_caption else ""
        hero_html = (
            f'<div class="panel-hero">'
            f'<span class="panel-hero-val">{hero_value}</span>'
            f"{cap_html}"
            f"</div>"
        )
    st.markdown(
        f'<div class="panel-header"><span class="panel-title">{title}</span>{right_html}</div>{hero_html}',
        unsafe_allow_html=True,
    )


def apply_bi_chart_layout(
    fig: go.Figure,
    height: int = 400,
    margin: dict | None = None,
) -> go.Figure:
    """Aplica tema claro editorial (fondo blanco, grilla sutil y tooltip oscuro #0F172A)."""
    default_margin = dict(l=20, r=24, t=24, b=36)
    if margin:
        default_margin.update(margin)

    fig.update_layout(
        template="plotly_white",
        autosize=True,
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        font=dict(color="#475569", size=12, family="Inter, sans-serif"),
        height=height,
        margin=default_margin,
        hoverlabel=dict(
            bgcolor="#0F172A",
            bordercolor="#0F172A",
            font=dict(color="#FFFFFF", size=12, family="Inter, sans-serif"),
        ),
    )
    fig.update_xaxes(
        showgrid=False,
        linecolor="#E5E7EB",
        zerolinecolor="#E5E7EB",
        tickfont=dict(color="#64748B", size=11),
        title_font=dict(color="#64748B", size=12),
    )
    fig.update_yaxes(
        gridcolor="#F1F5F9",
        zerolinecolor="#E5E7EB",
        tickfont=dict(color="#64748B", size=11),
        title_font=dict(color="#64748B", size=12),
    )
    return fig


def _get_configured_database_url() -> str:
    """Obtiene DATABASE_URL desde Streamlit Secrets (en la nube) o .env local."""
    secret_url = ""
    try:
        secret_url = str(st.secrets.get("DATABASE_URL", "")).strip()
    except Exception:
        secret_url = ""

    if secret_url:
        if secret_url.startswith("postgres://"):
            secret_url = secret_url.replace("postgres://", "postgresql+psycopg2://", 1)
        elif secret_url.startswith("postgresql://"):
            secret_url = secret_url.replace("postgresql://", "postgresql+psycopg2://", 1)
        return secret_url

    return get_database_url()


@st.cache_data(ttl=120, show_spinner="Cargando datos del Data Warehouse...")
def load_dashboard_data() -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """
    Consulta el Data Warehouse relacional:
    - Prioridad 1: PostgreSQL (`DATABASE_URL` en `.env` o `st.secrets`).
    - Prioridad 2: Fallback automático a Data Warehouse SQLite embebido ejecutando el pipeline ETL real.
    """
    query_ventas = text(
        """
        SELECT
            v.id_venta,
            v.fecha,
            v.id_producto,
            p.nombre AS producto,
            p.categoria,
            v.canal_venta,
            v.cantidad,
            v.precio_unitario,
            v.costo_unitario,
            v.ingreso_total,
            v.costo_total,
            v.ganancia_neta,
            v.margen_porcentaje
        FROM fact_ventas v
        INNER JOIN dim_productos p
            ON v.id_producto = p.id_producto
        ORDER BY v.fecha ASC;
        """
    )

    query_insumos = text(
        """
        SELECT
            i.id_insumo,
            i.nombre_insumo,
            i.id_producto_asociado,
            p.nombre AS producto_asociado,
            p.categoria,
            i.stock_actual,
            i.stock_minimo,
            i.costo_reposicion,
            i.en_quiebre,
            i.nivel_criticidad,
            i.unidades_a_reponer,
            i.costo_total_reposicion,
            i.fecha_actualizacion
        FROM fact_inventario_insumos i
        INNER JOIN dim_productos p
            ON i.id_producto_asociado = p.id_producto
        ORDER BY i.stock_actual ASC, i.costo_total_reposicion DESC;
        """
    )

    configured_url = _get_configured_database_url()
    db_target = configured_url.split("@")[-1] if "@" in configured_url else "PostgreSQL"

    df_ventas = pd.DataFrame()
    df_insumos = pd.DataFrame()
    db_info: dict = {}

    # Prioridad 1: Intentar conexión en vivo a PostgreSQL
    pg_error = ""
    try:
        pg_engine = get_db_engine(database_url=configured_url, connect_timeout=3)
        with pg_engine.connect() as conn:
            df_ventas = pd.read_sql(query_ventas, conn)
            df_insumos = pd.read_sql(query_insumos, conn)
        pg_engine.dispose()
        if not df_ventas.empty:
            db_info = {
                "mode": "postgres",
                "dot_color": "#10B981",
                "label": f"PostgreSQL Online ({db_target})",
                "subtitle": "Gestión comercial de indumentaria y productos personalizados • Data Warehouse PostgreSQL",
            }
    except Exception as exc:
        pg_error = decode_pg_exception(exc)

    # Prioridad 2: Fallback automático a DWH SQLite embebido (modo Demo Cloud 1-clic)
    if not db_info:
        demo_engine = bootstrap_sqlite_demo_warehouse()
        with demo_engine.connect() as conn:
            df_ventas = pd.read_sql(query_ventas, conn)
            df_insumos = pd.read_sql(query_insumos, conn)
        db_info = {
            "mode": "sqlite_demo",
            "dot_color": "#3B5BDB",
            "label": "Demo Cloud · ETL en vivo",
            "subtitle": "Gestión comercial de indumentaria y productos personalizados • Pipeline ETL sobre DWH embebido",
            "pg_error": pg_error,
        }

    df_ventas["fecha"] = pd.to_datetime(df_ventas["fecha"])
    for col in [
        "precio_unitario",
        "costo_unitario",
        "ingreso_total",
        "costo_total",
        "ganancia_neta",
        "margen_porcentaje",
    ]:
        df_ventas[col] = pd.to_numeric(df_ventas[col], errors="coerce")

    for col in [
        "stock_actual",
        "stock_minimo",
        "costo_reposicion",
        "unidades_a_reponer",
        "costo_total_reposicion",
    ]:
        df_insumos[col] = pd.to_numeric(df_insumos[col], errors="coerce")

    df_insumos["en_quiebre"] = df_insumos["stock_actual"] <= df_insumos["stock_minimo"]
    return df_ventas, df_insumos, db_info


def format_currency(value: float) -> str:
    """Formatea valores monetarios con separador de miles."""
    return f"${value:,.0f}"


def format_compact_currency(value: float) -> str:
    """Formatea montos en millones (M) o miles (k) para etiquetas de gráficos."""
    if abs(value) >= 1_000_000:
        return f"${value / 1_000_000:.1f}M"
    if abs(value) >= 1_000:
        return f"${value / 1_000:.0f}k"
    return f"${value:,.0f}"


def render_kpi_cell(
    label: str,
    value: str,
    delta_text: str,
    is_risk: bool = False,
) -> str:
    """Genera una celda compacta HTML dentro de la tira segmentada de KPIs."""
    delta_cls = "kpi-delta kpi-delta-risk" if is_risk else "kpi-delta"
    return (
        '<div class="kpi-cell">'
        f'<div class="kpi-label">{label}</div>'
        f'<div class="kpi-value">{value}</div>'
        f'<div class="{delta_cls}">{delta_text}</div>'
        "</div>"
    )


def render_ops_card(
    tag: str,
    status_text: str,
    status_color: str,
    headline: str,
    pct: float,
    fill_color: str,
    track_color: str,
    foot_left: str,
    foot_right: str,
) -> str:
    """Genera una tarjeta operativa limpia con barra de progreso."""
    clamped_pct = max(0.0, min(100.0, pct))
    return (
        '<div class="ops-card">'
        '<div class="ops-top">'
        f'<span class="ops-tag">{tag}</span>'
        f'<span class="ops-status" style="color:{status_color};">● {status_text}</span>'
        "</div>"
        f'<div class="ops-headline">{headline}</div>'
        f'<div class="ops-track" style="background-color:{track_color};">'
        f'<div class="ops-fill" style="width:{clamped_pct:.1f}%; background-color:{fill_color};"></div>'
        "</div>"
        f'<div class="ops-foot"><span>{foot_left}</span><strong>{foot_right}</strong></div>'
        "</div>"
    )


def main() -> None:
    try:
        df_ventas, df_insumos, db_info = load_dashboard_data()
    except Exception as exc:
        st.error(f"Error inesperado al inicializar el Data Warehouse: {decode_pg_exception(exc)}")
        return

    st.markdown(
        f'<div class="page-header">'
        f'<div>'
        f'<h1 class="page-title">Commercial ETL &amp; BI Dashboard</h1>'
        f'<div class="page-subtitle">{db_info["subtitle"]}</div>'
        f"</div>"
        f'<div class="status-pill">'
        f'<span class="status-dot" style="background-color:{db_info["dot_color"]};"></span>'
        f'{db_info["label"]}'
        f"</div>"
        f"</div>",
        unsafe_allow_html=True,
    )

    if df_ventas.empty:
        st.warning(
            "El Data Warehouse está vacío. Ejecuta `python src/run_etl.py` para poblar la base de datos."
        )
        return

    # =========================================================================
    # BARRA LATERAL DE FILTROS (ESTILO SAAS LIMPIO)
    # =========================================================================
    st.sidebar.markdown(
        '<div style="font-family:\'Plus Jakarta Sans\',sans-serif; font-size:1.05rem; font-weight:700; color:#0F172A; margin-bottom:2px;">Commercial BI</div>'
        '<div style="font-size:0.78rem; color:#64748B; margin-bottom:12px;">Filtros del Data Warehouse</div>',
        unsafe_allow_html=True,
    )

    st.sidebar.markdown('<div class="sidebar-group-label">Período</div>', unsafe_allow_html=True)
    min_date = df_ventas["fecha"].min().date()
    max_date = df_ventas["fecha"].max().date()

    date_selection = st.sidebar.date_input(
        "Rango de fechas",
        value=(min_date, max_date),
        min_value=min_date,
        max_value=max_date,
        label_visibility="collapsed",
    )
    if isinstance(date_selection, tuple) and len(date_selection) == 2:
        start_date, end_date = date_selection
    else:
        start_date = end_date = (
            date_selection[0] if isinstance(date_selection, tuple) else date_selection
        )

    st.sidebar.markdown('<div class="sidebar-group-label">Segmentación</div>', unsafe_allow_html=True)
    all_categories = sorted(df_ventas["categoria"].dropna().unique().tolist())
    selected_categories = st.sidebar.multiselect(
        "Categorías de producto",
        options=all_categories,
        default=all_categories,
    )

    all_channels = sorted(df_ventas["canal_venta"].dropna().unique().tolist())
    selected_channels = st.sidebar.multiselect(
        "Canales de venta",
        options=all_channels,
        default=all_channels,
    )

    st.sidebar.markdown('<div class="sidebar-group-label">Sincronización</div>', unsafe_allow_html=True)
    if st.sidebar.button("Actualizar datos", use_container_width=True, type="primary"):
        st.cache_data.clear()
        st.rerun()

    if db_info.get("mode") == "sqlite_demo":
        with st.sidebar.expander("Conectar PostgreSQL local", expanded=False):
            st.caption("Opcional para entorno local con PostgreSQL instalado.")
            with st.form("pg_credentials_form"):
                pg_user = st.text_input("Usuario PostgreSQL", value="postgres")
                pg_port = st.selectbox("Puerto", options=[5433, 5432], index=0)
                pg_password = st.text_input("Contraseña", type="password")
                submitted = st.form_submit_button(
                    "Guardar en .env y cargar ETL",
                    use_container_width=True,
                )
                if submitted:
                    if not pg_password:
                        st.warning("Ingresa tu contraseña.")
                    else:
                        save_database_url_to_env(
                            password=pg_password,
                            user=pg_user,
                            host="localhost",
                            port=pg_port,
                            db_name="commercial_bi",
                        )
                        with st.spinner("Ejecutando Pipeline ETL en PostgreSQL..."):
                            exit_code = run_pipeline(dry_run=False)
                        if exit_code == 0:
                            st.cache_data.clear()
                            st.success("Conectado a PostgreSQL.")
                            st.rerun()
                        else:
                            st.error("No se pudo conectar. Verifica contraseña o puerto.")

    st.sidebar.markdown(
        f'<div style="background:#FFFFFF; border:1px solid #E5E7EB; border-radius:10px; padding:12px 14px; margin-top:14px; font-size:0.78rem; color:#475569; line-height:1.55;">'
        f'<div style="font-weight:600; color:#0F172A; margin-bottom:4px;">Esquema Relacional</div>'
        f'<div><code>dim_productos</code> · {df_ventas["id_producto"].nunique()} activos</div>'
        f'<div><code>fact_ventas</code> · {len(df_ventas):,} registros</div>'
        f'<div><code>fact_inventario_insumos</code> · {len(df_insumos)} ítems</div>'
        f"</div>",
        unsafe_allow_html=True,
    )

    # Aplicación de filtros
    mask_ventas = (
        (df_ventas["fecha"].dt.date >= start_date)
        & (df_ventas["fecha"].dt.date <= end_date)
        & (df_ventas["categoria"].isin(selected_categories))
        & (df_ventas["canal_venta"].isin(selected_channels))
    )
    df_v_filt = df_ventas.loc[mask_ventas].copy()

    mask_insumos = df_insumos["categoria"].isin(selected_categories)
    df_i_filt = df_insumos.loc[mask_insumos].copy()

    if df_v_filt.empty:
        st.info("No hay transacciones de venta para la combinación de filtros seleccionada.")
        return

    # =========================================================================
    # 1. TIRA SEGMENTADA DE 4 KPIs SUPERIORES
    # =========================================================================
    facturacion_total = float(df_v_filt["ingreso_total"].sum())
    ganancia_neta = float(df_v_filt["ganancia_neta"].sum())
    margen_promedio = (ganancia_neta / facturacion_total * 100.0) if facturacion_total > 0 else 0.0
    insumos_en_quiebre = int(df_i_filt["en_quiebre"].sum())
    total_insumos_cat = len(df_i_filt)
    costo_rep_total = float(
        df_i_filt.loc[df_i_filt["en_quiebre"], "costo_total_reposicion"].sum()
    )

    kpi_strip_html = (
        '<div class="kpi-strip">'
        + render_kpi_cell(
            label="Facturación total",
            value=format_currency(facturacion_total),
            delta_text=f"{len(df_v_filt):,} órdenes procesadas",
        )
        + render_kpi_cell(
            label="Ganancia neta",
            value=format_currency(ganancia_neta),
            delta_text=f"{int(df_v_filt['cantidad'].sum()):,} unidades vendidas",
        )
        + render_kpi_cell(
            label="Margen promedio",
            value=f"{margen_promedio:.2f}%",
            delta_text=f"{margen_promedio - 50.0:+.2f} pp vs. meta (50%)",
            is_risk=margen_promedio < 50.0,
        )
        + render_kpi_cell(
            label="Insumos en quiebre",
            value=f"{insumos_en_quiebre} / {total_insumos_cat}",
            delta_text=f"Reposición est. {format_currency(costo_rep_total)}",
            is_risk=insumos_en_quiebre > 0,
        )
        + "</div>"
    )
    st.markdown(kpi_strip_html, unsafe_allow_html=True)

    # =========================================================================
    # 2. RESUMEN OPERATIVO (3 TARJETAS CON PROGRESO)
    # =========================================================================
    prod_summary = (
        df_v_filt.groupby(["id_producto", "producto", "categoria"], as_index=False)
        .agg(
            ingreso_total=("ingreso_total", "sum"),
            costo_total=("costo_total", "sum"),
            ganancia_neta=("ganancia_neta", "sum"),
            unidades=("cantidad", "sum"),
        )
    )
    prod_summary["margen_pct"] = (
        (prod_summary["ganancia_neta"] / prod_summary["ingreso_total"]) * 100.0
    ).round(2)
    prod_summary = prod_summary.sort_values("ganancia_neta", ascending=True)

    most_profitable = prod_summary.sort_values("margen_pct", ascending=False).iloc[0]
    least_profitable = prod_summary.sort_values("margen_pct", ascending=True).iloc[0]

    sin_stock_count = int((df_i_filt["stock_actual"] == 0).sum())
    bajo_min_count = int(((df_i_filt["stock_actual"] > 0) & df_i_filt["en_quiebre"]).sum())
    optimo_count = int((~df_i_filt["en_quiebre"]).sum())
    salud_stock_pct = (optimo_count / total_insumos_cat * 100.0) if total_insumos_cat > 0 else 100.0

    st.markdown('<div class="section-title">Resumen operativo</div>', unsafe_allow_html=True)
    ops_html = (
        '<div class="ops-grid">'
        + render_ops_card(
            tag="Producto líder",
            status_text="Destacado",
            status_color="#3B5BDB",
            headline=str(most_profitable["producto"]),
            pct=float(most_profitable["margen_pct"]),
            fill_color="#3B5BDB",
            track_color="#EEF2FF",
            foot_left=f"Ganancia {format_compact_currency(float(most_profitable['ganancia_neta']))}",
            foot_right=f"{most_profitable['margen_pct']:.1f}% margen",
        )
        + render_ops_card(
            tag="Revisar precio / costo",
            status_text="Atención",
            status_color="#B91C1C",
            headline=str(least_profitable["producto"]),
            pct=float(least_profitable["margen_pct"]),
            fill_color="#DC2626",
            track_color="#FEF2F2",
            foot_left=f"Ganancia {format_compact_currency(float(least_profitable['ganancia_neta']))}",
            foot_right=f"{least_profitable['margen_pct']:.1f}% margen",
        )
        + render_ops_card(
            tag="Stock de insumos",
            status_text="En vivo",
            status_color="#3B5BDB",
            headline=f"{optimo_count} de {total_insumos_cat} insumos óptimos",
            pct=salud_stock_pct,
            fill_color="#3B5BDB",
            track_color="#EEF2FF",
            foot_left=f"{sin_stock_count} agotados · {bajo_min_count} bajo mínimo",
            foot_right=f"{salud_stock_pct:.0f}%",
        )
        + "</div>"
    )
    st.markdown(ops_html, unsafe_allow_html=True)

    # =========================================================================
    # 3. EVOLUCIÓN MENSUAL (HERO CHART: PERIWINKLE + PICOS COBALTO + META)
    # =========================================================================
    df_v_filt["periodo_mes"] = df_v_filt["fecha"].dt.to_period("M").dt.to_timestamp()
    df_v_filt["dia_semana_num"] = df_v_filt["fecha"].dt.dayofweek
    df_v_filt["dia_semana"] = df_v_filt["dia_semana_num"].map(MAPA_DIAS)

    monthly_df = (
        df_v_filt.groupby("periodo_mes", as_index=False)
        .agg(
            ingreso_total=("ingreso_total", "sum"),
            ganancia_neta=("ganancia_neta", "sum"),
            ordenes=("id_venta", "count"),
        )
        .sort_values("periodo_mes")
    )

    peak_threshold = float(monthly_df["ingreso_total"].nlargest(min(2, len(monthly_df))).min())
    monthly_colors = [
        "#3B5BDB" if float(val) >= peak_threshold else "#BCC8F2"
        for val in monthly_df["ingreso_total"]
    ]
    avg_monthly = float(monthly_df["ingreso_total"].mean())

    render_panel_header(
        title="Evolución mensual de facturación y ganancia",
        hero_value=format_compact_currency(facturacion_total),
        hero_caption="acumulados en el período seleccionado",
        right_tag="Picos: julio y diciembre",
    )
    fig_monthly = go.Figure()
    fig_monthly.add_trace(
        go.Bar(
            x=monthly_df["periodo_mes"],
            y=monthly_df["ingreso_total"],
            name="Facturación mensual ($)",
            marker=dict(color=monthly_colors, cornerradius=4),
            hovertemplate="<b>%{x|%b %Y}</b><br>Facturación: $%{y:,.0f}<extra></extra>",
        )
    )
    fig_monthly.add_trace(
        go.Scatter(
            x=monthly_df["periodo_mes"],
            y=monthly_df["ganancia_neta"],
            mode="lines+markers",
            name="Ganancia neta ($)",
            line=dict(color="#0F172A", width=2.5),
            marker=dict(size=6, color="#0F172A", line=dict(width=1.5, color="#FFFFFF")),
            hovertemplate="<b>%{x|%b %Y}</b><br>Ganancia neta: $%{y:,.0f}<extra></extra>",
        )
    )
    fig_monthly.add_hline(
        y=avg_monthly,
        line_dash="dot",
        line_color="#3B5BDB",
        line_width=1.8,
        annotation_text=f"Promedio {format_compact_currency(avg_monthly)}",
        annotation_position="top left",
        annotation_font=dict(color="#3B5BDB", size=11, family="Inter, sans-serif"),
    )
    apply_bi_chart_layout(
        fig_monthly,
        height=370,
        margin=dict(l=58, r=24, t=46, b=38),
    )
    fig_monthly.update_layout(
        hovermode="x unified",
        xaxis_title=None,
        yaxis_title="Monto ($)",
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.06,
            xanchor="left",
            x=0,
            bgcolor="rgba(0,0,0,0)",
        ),
    )
    st.plotly_chart(fig_monthly, use_container_width=True, config=PLOTLY_CONFIG)

    # =========================================================================
    # 4. RENTABILIDAD POR PRODUCTO Y CATEGORÍA
    # =========================================================================
    prod_summary["producto_label"] = prod_summary["producto"].apply(
        lambda name: (
            "Pack Corporativo Welcome Kit"
            if str(name).startswith("Pack Corporativo Welcome Kit")
            else (f"{name[:34]}…" if len(str(name)) > 36 else str(name))
        )
    )

    render_panel_header(
        title="Rentabilidad por producto",
        right_tag="Ordenado por ganancia neta",
    )
    max_ganancia = float(prod_summary["ganancia_neta"].max())
    fig_prod = px.bar(
        prod_summary,
        x="ganancia_neta",
        y="producto_label",
        orientation="h",
        color="margen_pct",
        color_continuous_scale=["#DCE3F9", "#8FA3F0", "#3B5BDB"],
        text=prod_summary.apply(
            lambda r: f" {format_compact_currency(r['ganancia_neta'])} · {r['margen_pct']:.1f}%",
            axis=1,
        ),
        custom_data=["producto", "categoria", "ingreso_total", "unidades", "margen_pct"],
        labels={
            "ganancia_neta": "Ganancia neta ($)",
            "producto_label": "",
            "margen_pct": "Margen %",
        },
    )
    fig_prod.update_traces(
        textposition="outside",
        textfont=dict(color="#0F172A", size=11, family="Inter, sans-serif"),
        cliponaxis=False,
        hovertemplate=(
            "<b>%{customdata[0]}</b><br>"
            "Categoría: %{customdata[1]}<br>"
            "Ganancia neta: $%{x:,.0f}<br>"
            "Facturación: $%{customdata[2]:,.0f}<br>"
            "Margen: %{customdata[4]:.2f}%<br>"
            "Unidades: %{customdata[3]:,}<extra></extra>"
        ),
    )
    apply_bi_chart_layout(
        fig_prod,
        height=540,
        margin=dict(l=10, r=125, t=16, b=36),
    )
    fig_prod.update_xaxes(range=[0, max_ganancia * 1.32], showgrid=True, gridcolor="#F1F5F9")
    fig_prod.update_yaxes(showgrid=False)
    fig_prod.update_layout(coloraxis_showscale=False)
    st.plotly_chart(fig_prod, use_container_width=True, config=PLOTLY_CONFIG)

    cat_summary = (
        df_v_filt.groupby("categoria", as_index=False)
        .agg(
            ingreso_total=("ingreso_total", "sum"),
            ganancia_neta=("ganancia_neta", "sum"),
            unidades=("cantidad", "sum"),
        )
    )
    cat_summary["margen_pct"] = (
        (cat_summary["ganancia_neta"] / cat_summary["ingreso_total"]) * 100.0
    ).round(2)
    cat_summary = cat_summary.sort_values("ganancia_neta", ascending=False)

    cat_label_map = {
        "Indumentaria Estampada": "Indumentaria<br>Estampada",
        "Sublimación & Regalería": "Sublimación &<br>Regalería",
        "Corporativo & Merch": "Corporativo<br>& Merch",
        "Accesorios Personalizados": "Accesorios<br>Personalizados",
        "Básicos Premium": "Básicos<br>Premium",
    }
    cat_summary["categoria_label"] = cat_summary["categoria"].map(
        lambda c: cat_label_map.get(c, c.replace(" ", "<br>", 1))
    )

    cat_bar_colors = ["#3B5BDB", "#637BE8", "#8FA3F0", "#B4C2EE", "#DCE3F9"][: len(cat_summary)]
    cat_text_colors = ["#FFFFFF", "#FFFFFF", "#0F172A", "#0F172A", "#0F172A"][: len(cat_summary)]

    render_panel_header(
        title="Rentabilidad por categoría",
        right_tag="Ganancia ($) vs. Margen (%)",
    )
    fig_cat = go.Figure()
    fig_cat.add_trace(
        go.Bar(
            x=cat_summary["categoria_label"],
            y=cat_summary["ganancia_neta"],
            name="Ganancia neta ($)",
            marker=dict(color=cat_bar_colors, cornerradius=5),
            text=cat_summary["ganancia_neta"].apply(format_compact_currency),
            textangle=0,
            textposition="inside",
            insidetextanchor="start",
            textfont=dict(color=cat_text_colors, size=12, family="Inter, sans-serif"),
            customdata=cat_summary["categoria"],
            hovertemplate="<b>%{customdata}</b><br>Ganancia neta: $%{y:,.0f}<extra></extra>",
            yaxis="y1",
        )
    )
    fig_cat.add_trace(
        go.Scatter(
            x=cat_summary["categoria_label"],
            y=cat_summary["margen_pct"],
            name="Margen (%)",
            mode="lines+markers+text",
            text=cat_summary["margen_pct"].apply(lambda v: f"{v:.1f}%"),
            textposition="top center",
            textfont=dict(color="#0F172A", size=12, family="Inter, sans-serif"),
            marker=dict(size=10, color="#3B5BDB", line=dict(width=2, color="#FFFFFF")),
            line=dict(width=2.5, color="#0F172A"),
            customdata=cat_summary["categoria"],
            hovertemplate="<b>%{customdata}</b><br>Margen: %{y:.2f}%<extra></extra>",
            yaxis="y2",
        )
    )
    apply_bi_chart_layout(
        fig_cat,
        height=400,
        margin=dict(l=64, r=74, t=46, b=58),
    )
    fig_cat.update_layout(
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.04,
            xanchor="left",
            x=0,
            bgcolor="rgba(0,0,0,0)",
        ),
        xaxis=dict(tickangle=0),
        yaxis=dict(
            title="Ganancia neta ($)",
            range=[0, float(cat_summary["ganancia_neta"].max()) * 1.22],
            showgrid=True,
            gridcolor="#F1F5F9",
        ),
        yaxis2=dict(
            title=dict(text="Margen (%)", standoff=14, font=dict(color="#3B5BDB")),
            overlaying="y",
            side="right",
            range=[0, 85],
            dtick=20,
            ticksuffix="%",
            showgrid=False,
            tickfont=dict(color="#3B5BDB"),
        ),
    )
    st.plotly_chart(fig_cat, use_container_width=True, config=PLOTLY_CONFIG)

    # =========================================================================
    # 5. ESTACIONALIDAD SEMANAL Y MAPA DE CALOR
    # =========================================================================
    dow_df = (
        df_v_filt.groupby(["dia_semana_num", "dia_semana"], as_index=False)
        .agg(
            ingreso_total=("ingreso_total", "sum"),
            ganancia_neta=("ganancia_neta", "sum"),
            ordenes=("id_venta", "count"),
        )
        .sort_values("dia_semana_num")
    )
    max_dow_ingreso = float(dow_df["ingreso_total"].max())
    dow_peak_cutoff = float(dow_df["ingreso_total"].nlargest(min(2, len(dow_df))).min())
    dow_colors = [
        "#3B5BDB" if float(val) >= dow_peak_cutoff else "#BCC8F2"
        for val in dow_df["ingreso_total"]
    ]
    avg_dow = float(dow_df["ingreso_total"].mean())

    render_panel_header(
        title="Facturación y órdenes por día de la semana",
        right_tag="Concentración: viernes y sábado",
    )
    fig_dow = go.Figure(
        data=go.Bar(
            x=dow_df["dia_semana"],
            y=dow_df["ingreso_total"],
            marker=dict(color=dow_colors, cornerradius=5),
            text=dow_df.apply(
                lambda r: f"<b>{format_compact_currency(r['ingreso_total'])}</b><br>{int(r['ordenes']):,} órd.",
                axis=1,
            ),
            textposition="outside",
            textfont=dict(color="#0F172A", size=11, family="Inter, sans-serif"),
            cliponaxis=False,
            hovertemplate="<b>%{x}</b><br>Facturación: $%{y:,.0f}<extra></extra>",
        )
    )
    fig_dow.add_hline(
        y=avg_dow,
        line_dash="dot",
        line_color="#3B5BDB",
        line_width=1.6,
        annotation_text=f"Prom. {format_compact_currency(avg_dow)}",
        annotation_position="top left",
        annotation_font=dict(color="#3B5BDB", size=11),
    )
    apply_bi_chart_layout(
        fig_dow,
        height=360,
        margin=dict(l=60, r=24, t=30, b=36),
    )
    fig_dow.update_yaxes(range=[0, max_dow_ingreso * 1.28], title="Facturación ($)")
    st.plotly_chart(fig_dow, use_container_width=True, config=PLOTLY_CONFIG)

    heatmap_pivot = df_v_filt.pivot_table(
        index="canal_venta",
        columns="dia_semana",
        values="ingreso_total",
        aggfunc="sum",
        fill_value=0.0,
    ).reindex(
        columns=[d for d in DIAS_SEMANA_ORDEN if d in df_v_filt["dia_semana"].unique()]
    )

    render_panel_header(
        title="Facturación por canal y día de la semana",
        right_tag="Mapa de calor semanal",
    )
    fig_heat = go.Figure(
        data=go.Heatmap(
            z=heatmap_pivot.values,
            x=list(heatmap_pivot.columns),
            y=list(heatmap_pivot.index),
            xgap=4,
            ygap=4,
            colorscale=[
                [0.0, "#F4F6FC"],
                [0.35, "#DCE3F9"],
                [0.7, "#8FA3F0"],
                [1.0, "#3B5BDB"],
            ],
            hovertemplate=(
                "Canal: <b>%{y}</b><br>"
                "Día: <b>%{x}</b><br>"
                "Facturación: <b>$%{z:,.0f}</b><extra></extra>"
            ),
            colorbar=dict(
                title=dict(text="Facturación", side="top", font=dict(color="#475569")),
                thickness=14,
                len=0.9,
                tickfont=dict(color="#64748B"),
            ),
        )
    )
    # Anotaciones adaptativas para asegurar contraste WCAG AA en celdas claras y oscuras
    z_max = float(heatmap_pivot.values.max()) if heatmap_pivot.size else 1.0
    for row_idx, canal in enumerate(heatmap_pivot.index):
        for col_idx, dia in enumerate(heatmap_pivot.columns):
            val = float(heatmap_pivot.iloc[row_idx, col_idx])
            txt_color = "#FFFFFF" if (z_max > 0 and val / z_max >= 0.62) else "#0F172A"
            fig_heat.add_annotation(
                x=dia,
                y=canal,
                text=f"<b>{format_compact_currency(val)}</b>",
                showarrow=False,
                font=dict(size=12, color=txt_color, family="Inter, sans-serif"),
            )

    apply_bi_chart_layout(
        fig_heat,
        height=370,
        margin=dict(l=165, r=80, t=24, b=42),
    )
    fig_heat.update_xaxes(tickangle=0)
    st.plotly_chart(fig_heat, use_container_width=True, config=PLOTLY_CONFIG)

    # =========================================================================
    # 6. MONITOR DE INVENTARIO (ESTILO "ACCOUNTS TO WATCH")
    # =========================================================================
    render_panel_header(
        title="Insumos a monitorear",
        right_tag=f"{insumos_en_quiebre} en quiebre · {format_currency(costo_rep_total)} reposición",
    )

    only_stockout = st.toggle(
        "Mostrar únicamente insumos en quiebre de stock (stock_actual <= stock_minimo)",
        value=True,
    )

    df_stock_view = (
        df_i_filt.loc[df_i_filt["en_quiebre"]].copy()
        if only_stockout
        else df_i_filt.copy()
    )

    df_stock_view["salud_pct"] = (
        (
            df_stock_view["stock_actual"]
            / df_stock_view["stock_minimo"].clip(lower=1)
            * 100.0
        )
        .clip(0, 100)
        .round(0)
        .astype(int)
    )

    display_stock = df_stock_view[
        [
            "id_insumo",
            "nombre_insumo",
            "producto_asociado",
            "categoria",
            "stock_actual",
            "stock_minimo",
            "salud_pct",
            "nivel_criticidad",
            "unidades_a_reponer",
            "costo_total_reposicion",
            "fecha_actualizacion",
        ]
    ].rename(
        columns={
            "id_insumo": "ID",
            "nombre_insumo": "Insumo",
            "producto_asociado": "Producto Asociado",
            "categoria": "Categoría",
            "stock_actual": "Stock Actual",
            "stock_minimo": "Stock Mínimo",
            "salud_pct": "Salud (%)",
            "nivel_criticidad": "Estado",
            "unidades_a_reponer": "Unid. a Reponer",
            "costo_total_reposicion": "Costo Reposición ($)",
            "fecha_actualizacion": "Actualizado",
        }
    )

    def highlight_stockout_light(row: pd.Series) -> list[str]:
        """Resalta filas en modo claro editorial con contraste suave."""
        if row["Stock Actual"] == 0:
            return ["background-color: #FEF2F2; color: #991B1B; font-weight: 600;"] * len(row)
        if row["Stock Actual"] <= row["Stock Mínimo"]:
            return ["background-color: #EEF2FF; color: #1E3A8A;"] * len(row)
        return ["background-color: #FFFFFF; color: #0F172A;"] * len(row)

    styled_table = display_stock.style.apply(highlight_stockout_light, axis=1).format(
        {
            "Costo Reposición ($)": "${:,.2f}",
        }
    )

    st.dataframe(
        styled_table,
        use_container_width=True,
        hide_index=True,
        height=430,
        column_config={
            "Salud (%)": st.column_config.ProgressColumn(
                "Salud (%)",
                help="Porcentaje de stock actual respecto al stock mínimo requerido",
                format="%d%%",
                min_value=0,
                max_value=100,
            ),
        },
    )


if __name__ == "__main__":
    main()
