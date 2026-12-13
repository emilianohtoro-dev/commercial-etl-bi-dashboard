"""
Dashboard Interactivo de Gestión Comercial ('Commercial ETL & BI Dashboard').

Conectado directamente a PostgreSQL mediante SQLAlchemy (`DATABASE_URL` en `.env`).
Diseño Ejecutivo Dark BI con alto contraste y visualizaciones Plotly armonizadas:
1. KPIs Superiores (Facturación Total, Ganancia Neta, Margen Promedio %, Insumos en Quiebre)
2. Rentabilidad y Margen de Ganancia por Producto y Categoría
3. Análisis de Estacionalidad (Evolución Mensual + Desempeño Semanal y Mapa de Calor)
4. Alerta de Quiebres de Stock (`stock_actual <= stock_minimo`) con Criticidad y Costo de Reposición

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
# ESTILOS CSS EJECUTIVOS (HIGH-CONTRAST DARK BI THEME)
# =============================================================================
st.markdown(
    """
    <style>
        /* Fondo general y contenedores */
        .stApp {
            background-color: #0b0f19;
            color: #f1f5f9;
        }
        .block-container {
            padding-top: 1.5rem;
            padding-bottom: 2.5rem;
            max-width: 97%;
        }

        /* Sidebar estilizado */
        section[data-testid="stSidebar"] {
            background-color: #101624 !important;
            border-right: 1px solid #1e293b;
        }
        /* Etiquetas de Multiselect en sidebar: anchas, legibles y con color ejecutivo */
        span[data-baseweb="tag"] {
            background-color: #1e3a8a !important;
            border: 1px solid #3b82f6 !important;
            border-radius: 6px !important;
            color: #f8fafc !important;
            font-weight: 500 !important;
            max-width: 100% !important;
            margin: 2px 3px !important;
        }
        span[data-baseweb="tag"] span {
            max-width: 190px !important;
        }

        /* Encabezado principal */
        .bi-header {
            background: linear-gradient(135deg, #131b2e 0%, #0f172a 100%);
            border: 1px solid #1e293b;
            border-left: 5px solid #38bdf8;
            border-radius: 12px;
            padding: 18px 24px;
            margin-bottom: 20px;
            display: flex;
            flex-wrap: wrap;
            gap: 12px;
            justify-content: space-between;
            align-items: center;
            box-shadow: 0 8px 20px rgba(0, 0, 0, 0.35);
        }
        .bi-title {
            font-size: 1.75rem;
            font-weight: 800;
            color: #f8fafc;
            margin: 0;
            letter-spacing: -0.02em;
        }
        .bi-subtitle {
            font-size: 0.92rem;
            color: #94a3b8;
            margin-top: 4px;
        }
        .bi-badge-live {
            background-color: rgba(16, 185, 129, 0.15);
            border: 1px solid #10b981;
            color: #34d399;
            padding: 6px 14px;
            border-radius: 999px;
            font-size: 0.8rem;
            font-weight: 600;
            white-space: nowrap;
        }

        /* Tarjetas KPI Superiores */
        .kpi-card {
            background: linear-gradient(145deg, #151f36 0%, #101727 100%);
            border: 1px solid #24324d;
            border-radius: 14px;
            padding: 18px 20px;
            box-shadow: 0 6px 16px rgba(0, 0, 0, 0.3);
            transition: transform 0.15s ease, border-color 0.15s ease;
            height: 100%;
        }
        .kpi-card:hover {
            transform: translateY(-2px);
            border-color: #38bdf8;
        }
        .kpi-top {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 8px;
        }
        .kpi-label {
            font-size: 0.82rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            color: #94a3b8;
        }
        .kpi-icon {
            font-size: 1.25rem;
            background: rgba(56, 189, 248, 0.12);
            padding: 6px 9px;
            border-radius: 8px;
        }
        .kpi-value {
            font-size: clamp(1.25rem, 1.65vw, 1.85rem);
            white-space: nowrap;
            font-weight: 800;
            color: #ffffff;
            letter-spacing: -0.02em;
            margin-bottom: 10px;
            line-height: 1.15;
        }
        .kpi-pill {
            display: inline-block;
            font-size: 0.78rem;
            font-weight: 600;
            padding: 4px 10px;
            border-radius: 999px;
        }
        .pill-emerald {
            background-color: rgba(16, 185, 129, 0.16);
            color: #34d399;
            border: 1px solid rgba(16, 185, 129, 0.4);
        }
        .pill-cyan {
            background-color: rgba(56, 189, 248, 0.16);
            color: #38bdf8;
            border: 1px solid rgba(56, 189, 248, 0.4);
        }
        .pill-danger {
            background-color: rgba(239, 68, 68, 0.18);
            color: #f87171;
            border: 1px solid rgba(239, 68, 68, 0.45);
        }

        /* Tarjetas de Insight Destacado (Mayor / Menor Rentabilidad) */
        .insight-box {
            border-radius: 10px;
            padding: 13px 18px;
            margin-bottom: 14px;
            font-size: 0.9rem;
            line-height: 1.45;
        }
        .insight-best {
            background: linear-gradient(90deg, rgba(6, 78, 59, 0.55) 0%, rgba(19, 27, 46, 0.85) 100%);
            border: 1px solid #059669;
            border-left: 5px solid #10b981;
            color: #ecfdf5;
        }
        .insight-worst {
            background: linear-gradient(90deg, rgba(120, 53, 15, 0.55) 0%, rgba(19, 27, 46, 0.85) 100%);
            border: 1px solid #d97706;
            border-left: 5px solid #f59e0b;
            color: #fffbeb;
        }

        /* Encabezados de sección */
        .section-header {
            font-size: 1.22rem;
            font-weight: 700;
            color: #f8fafc;
            margin-top: 0.5rem;
            margin-bottom: 0.85rem;
            padding-bottom: 0.45rem;
            border-bottom: 1px solid #1e293b;
        }

        /* Encabezados de gráficos en HTML limpio (evita solapamientos con SVG/modebar) */
        .chart-header {
            margin-top: 8px;
            margin-bottom: 6px;
        }
        .chart-title {
            font-size: 1.02rem;
            font-weight: 700;
            color: #f8fafc;
            margin: 0;
        }
        .chart-subtitle {
            font-size: 0.82rem;
            color: #94a3b8;
            margin-top: 2px;
        }

        /* Tarjetas de resumen de stock sin quiebres de palabra */
        .stock-card {
            border-radius: 10px;
            padding: 14px 16px;
            height: 100%;
        }
        .stock-card-label {
            font-size: 0.78rem;
            font-weight: 700;
            text-transform: uppercase;
            white-space: nowrap;
        }
        .stock-card-metric {
            margin-top: 4px;
            white-space: nowrap;
        }
        .stock-card-value {
            font-size: clamp(1.15rem, 1.45vw, 1.5rem);
            font-weight: 800;
            color: #ffffff;
        }
        .stock-card-unit {
            font-size: 0.85rem;
            font-weight: 600;
            color: #cbd5e1;
        }

        /* Bordes redondeados para gráficos Plotly sin scrollbars internos */
        div[data-testid="stPlotlyChart"] {
            background-color: #131b2e;
            border: 1px solid #23304d;
            border-radius: 14px;
            overflow: hidden !important;
            box-shadow: 0 4px 14px rgba(0, 0, 0, 0.25);
            margin-bottom: 14px;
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


def render_chart_header(title: str, subtitle: str = "") -> None:
    """Renderiza el título y subtítulo de un gráfico en HTML limpio para evitar colisiones SVG."""
    subtitle_html = f'<div class="chart-subtitle">{subtitle}</div>' if subtitle else ""
    st.markdown(
        f"""
        <div class="chart-header">
            <div class="chart-title">{title}</div>
            {subtitle_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def apply_bi_chart_layout(
    fig: go.Figure,
    height: int = 420,
    margin: dict | None = None,
) -> go.Figure:
    """Aplica un tema oscuro ejecutivo uniforme y de alto contraste a todos los gráficos Plotly."""
    default_margin = dict(l=20, r=24, t=24, b=36)
    if margin:
        default_margin.update(margin)

    fig.update_layout(
        template="plotly_dark",
        autosize=True,
        paper_bgcolor="#131b2e",
        plot_bgcolor="#131b2e",
        font=dict(color="#e2e8f0", size=12, family="sans-serif"),
        height=height,
        margin=default_margin,
        hoverlabel=dict(
            bgcolor="#0f172a",
            bordercolor="#38bdf8",
            font=dict(color="#f8fafc", size=12),
        ),
    )
    fig.update_xaxes(
        gridcolor="#1e293b",
        zerolinecolor="#1e293b",
        tickfont=dict(color="#cbd5e1", size=11),
        title_font=dict(color="#94a3b8", size=12),
    )
    fig.update_yaxes(
        gridcolor="#1e293b",
        zerolinecolor="#1e293b",
        tickfont=dict(color="#cbd5e1", size=11),
        title_font=dict(color="#94a3b8", size=12),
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
                "label": f"🟢 PostgreSQL Online ({db_target})",
                "subtitle": "Gestión Comercial de Indumentaria & Productos Personalizados • Data Warehouse PostgreSQL",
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
            "label": "⚡ Demo Cloud (SQLite DWH · ETL en vivo)",
            "subtitle": "Gestión Comercial de Indumentaria & Productos Personalizados • Pipeline ETL en vivo sobre DWH embebido",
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


def render_kpi_card(
    label: str,
    value: str,
    pill_text: str,
    pill_class: str,
    icon: str,
    accent_color: str,
) -> str:
    """Genera el HTML de una tarjeta KPI ejecutiva de alto contraste."""
    return f"""
    <div class="kpi-card" style="border-top: 4px solid {accent_color};">
        <div class="kpi-top">
            <span class="kpi-label">{label}</span>
            <span class="kpi-icon">{icon}</span>
        </div>
        <div class="kpi-value">{value}</div>
        <span class="kpi-pill {pill_class}">{pill_text}</span>
    </div>
    """


def main() -> None:
    try:
        df_ventas, df_insumos, db_info = load_dashboard_data()
    except Exception as exc:
        st.error(f"Error inesperado al inicializar el Data Warehouse: {decode_pg_exception(exc)}")
        return

    st.markdown(
        f"""
        <div class="bi-header">
            <div>
                <h1 class="bi-title">📊 Commercial ETL &amp; BI Dashboard</h1>
                <div class="bi-subtitle">
                    {db_info['subtitle']}
                </div>
            </div>
            <div class="bi-badge-live">
                {db_info['label']}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if df_ventas.empty:
        st.warning(
            "El Data Warehouse está vacío. Ejecuta `python src/run_etl.py` para poblar la base de datos."
        )
        return

    # =========================================================================
    # BARRA LATERAL DE FILTROS
    # =========================================================================
    st.sidebar.markdown("## 🎛️ Panel de Control")
    st.sidebar.caption("Filtra dinámicamente las métricas del Data Warehouse.")

    min_date = df_ventas["fecha"].min().date()
    max_date = df_ventas["fecha"].max().date()

    date_selection = st.sidebar.date_input(
        "📅 Rango de Fechas",
        value=(min_date, max_date),
        min_value=min_date,
        max_value=max_date,
    )
    if isinstance(date_selection, tuple) and len(date_selection) == 2:
        start_date, end_date = date_selection
    else:
        start_date = end_date = (
            date_selection[0] if isinstance(date_selection, tuple) else date_selection
        )

    st.sidebar.markdown("---")
    all_categories = sorted(df_ventas["categoria"].dropna().unique().tolist())
    selected_categories = st.sidebar.multiselect(
        "🏷️ Categorías de Producto",
        options=all_categories,
        default=all_categories,
    )

    all_channels = sorted(df_ventas["canal_venta"].dropna().unique().tolist())
    selected_channels = st.sidebar.multiselect(
        "🛒 Canales de Venta",
        options=all_channels,
        default=all_channels,
    )

    st.sidebar.markdown("---")
    if st.sidebar.button("🔄 Actualizar Datos", use_container_width=True, type="primary"):
        st.cache_data.clear()
        st.rerun()

    if db_info.get("mode") == "sqlite_demo":
        with st.sidebar.expander("⚙️ Conectar PostgreSQL local", expanded=False):
            st.caption("Opcional para entorno local con PostgreSQL instalado.")
            with st.form("pg_credentials_form"):
                pg_user = st.text_input("Usuario PostgreSQL", value="postgres")
                pg_port = st.selectbox("Puerto", options=[5433, 5432], index=0)
                pg_password = st.text_input("Contraseña", type="password")
                submitted = st.form_submit_button(
                    "💾 Guardar en .env y Cargar ETL",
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
                            st.success("¡Conectado a PostgreSQL!")
                            st.rerun()
                        else:
                            st.error("No se pudo conectar. Verifica contraseña o puerto.")

    st.sidebar.markdown(
        f"""
        <div style="background:#151f36; border:1px solid #24324d; border-radius:10px; padding:12px; margin-top:12px; font-size:0.8rem; color:#94a3b8;">
            <b style="color:#f8fafc;">Resumen del Modelo Relacional</b><br>
            • <code>dim_productos</code>: {df_ventas['id_producto'].nunique()} activos<br>
            • <code>fact_ventas</code>: {len(df_ventas):,} registros<br>
            • <code>fact_inventario_insumos</code>: {len(df_insumos)} ítems
        </div>
        """,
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
    # 1. KPIs SUPERIORES (TARJETAS EJECUTIVAS DE ALTO CONTRASTE)
    # =========================================================================
    facturacion_total = float(df_v_filt["ingreso_total"].sum())
    ganancia_neta = float(df_v_filt["ganancia_neta"].sum())
    margen_promedio = (ganancia_neta / facturacion_total * 100.0) if facturacion_total > 0 else 0.0
    insumos_en_quiebre = int(df_i_filt["en_quiebre"].sum())
    total_insumos_cat = len(df_i_filt)
    costo_rep_total = float(
        df_i_filt.loc[df_i_filt["en_quiebre"], "costo_total_reposicion"].sum()
    )

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        st.markdown(
            render_kpi_card(
                label="Facturación Total",
                value=format_currency(facturacion_total),
                pill_text=f"▲ {len(df_v_filt):,} órdenes procesadas",
                pill_class="pill-cyan",
                icon="💰",
                accent_color="#38bdf8",
            ),
            unsafe_allow_html=True,
        )
    with k2:
        st.markdown(
            render_kpi_card(
                label="Ganancia Neta",
                value=format_currency(ganancia_neta),
                pill_text=f"▲ {int(df_v_filt['cantidad'].sum()):,} unidades vendidas",
                pill_class="pill-emerald",
                icon="📈",
                accent_color="#10b981",
            ),
            unsafe_allow_html=True,
        )
    with k3:
        st.markdown(
            render_kpi_card(
                label="Margen Promedio (%)",
                value=f"{margen_promedio:.2f}%",
                pill_text=f"✓ +{margen_promedio - 50.0:.2f} pp vs. meta (50%)",
                pill_class="pill-emerald" if margen_promedio >= 50.0 else "pill-danger",
                icon="🎯",
                accent_color="#a855f7",
            ),
            unsafe_allow_html=True,
        )
    with k4:
        st.markdown(
            render_kpi_card(
                label="Insumos en Quiebre de Stock",
                value=f"{insumos_en_quiebre} de {total_insumos_cat}",
                pill_text=f"⚠️ Reposición est.: {format_currency(costo_rep_total)}",
                pill_class="pill-danger" if insumos_en_quiebre > 0 else "pill-emerald",
                icon="🚨",
                accent_color="#ef4444" if insumos_en_quiebre > 0 else "#10b981",
            ),
            unsafe_allow_html=True,
        )

    st.markdown("<div style='height: 18px;'></div>", unsafe_allow_html=True)

    # =========================================================================
    # 2. MARGEN DE GANANCIA POR PRODUCTO Y CATEGORÍA
    # =========================================================================
    st.markdown(
        '<div class="section-header">🏷️ 1. Margen de Ganancia y Rentabilidad por Producto / Categoría</div>',
        unsafe_allow_html=True,
    )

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

    hl1, hl2 = st.columns(2)
    with hl1:
        st.markdown(
            f"""
            <div class="insight-box insight-best">
                🏆 <b>Producto Más Rentable (Margen %):</b> {most_profitable['producto']}
                <span style="color:#6ee7b7;">({most_profitable['categoria']})</span><br>
                Margen Neto: <b>{most_profitable['margen_pct']:.2f}%</b> &nbsp;|&nbsp;
                Ganancia Neta: <b>{format_currency(most_profitable['ganancia_neta'])}</b>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with hl2:
        st.markdown(
            f"""
            <div class="insight-box insight-worst">
                ⚠️ <b>Menor Margen % (Optimizar Costo/Precio):</b> {least_profitable['producto']}
                <span style="color:#fcd34d;">({least_profitable['categoria']})</span><br>
                Margen Neto: <b>{least_profitable['margen_pct']:.2f}%</b> &nbsp;|&nbsp;
                Ganancia Neta: <b>{format_currency(least_profitable['ganancia_neta'])}</b>
            </div>
            """,
            unsafe_allow_html=True,
        )

    prod_summary["producto_label"] = prod_summary["producto"].apply(
        lambda name: (
            "Pack Corporativo Welcome Kit"
            if str(name).startswith("Pack Corporativo Welcome Kit")
            else (f"{name[:34]}…" if len(str(name)) > 36 else str(name))
        )
    )

    render_chart_header(
        "Ranking de Ganancia Neta ($) y Margen (%) por Producto",
        "Ordenado por ganancia neta acumulada; el color indica el margen porcentual.",
    )
    max_ganancia = float(prod_summary["ganancia_neta"].max())
    fig_prod = px.bar(
        prod_summary,
        x="ganancia_neta",
        y="producto_label",
        orientation="h",
        color="margen_pct",
        color_continuous_scale=["#f59e0b", "#38bdf8", "#10b981"],
        text=prod_summary.apply(
            lambda r: f" {format_compact_currency(r['ganancia_neta'])} ({r['margen_pct']:.1f}%)",
            axis=1,
        ),
        custom_data=["producto", "categoria", "ingreso_total", "unidades", "margen_pct"],
        labels={
            "ganancia_neta": "Ganancia Neta ($)",
            "producto_label": "",
            "margen_pct": "Margen %",
        },
    )
    fig_prod.update_traces(
        textposition="outside",
        textfont=dict(color="#f1f5f9", size=11),
        cliponaxis=False,
        hovertemplate=(
            "<b>%{customdata[0]}</b><br>"
            "Categoría: %{customdata[1]}<br>"
            "Ganancia Neta: $%{x:,.0f}<br>"
            "Facturación: $%{customdata[2]:,.0f}<br>"
            "Margen: %{customdata[4]:.2f}%<br>"
            "Unidades: %{customdata[3]:,}<extra></extra>"
        ),
    )
    apply_bi_chart_layout(
        fig_prod,
        height=540,
        margin=dict(l=10, r=120, t=20, b=36),
    )
    fig_prod.update_xaxes(range=[0, max_ganancia * 1.22])
    fig_prod.update_coloraxes(
        colorbar=dict(title="Margen %", thickness=14, len=0.85)
    )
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

    render_chart_header(
        "Rentabilidad por Categoría: Ganancia Neta ($) vs. Margen (%)",
        "Barras muestran ganancia neta acumulada; la línea amarilla indica el margen porcentual promedio.",
    )
    fig_cat = go.Figure()
    fig_cat.add_trace(
        go.Bar(
            x=cat_summary["categoria_label"],
            y=cat_summary["ganancia_neta"],
            name="Ganancia Neta ($)",
            marker=dict(
                color=["#0ea5e9", "#10b981", "#6366f1", "#8b5cf6", "#f59e0b"][
                    : len(cat_summary)
                ],
                line=dict(width=0),
            ),
            text=cat_summary["ganancia_neta"].apply(format_compact_currency),
            textangle=0,
            textposition="inside",
            insidetextanchor="start",
            textfont=dict(color="#ffffff", size=12),
            customdata=cat_summary["categoria"],
            hovertemplate="<b>%{customdata}</b><br>Ganancia Neta: $%{y:,.0f}<extra></extra>",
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
            textfont=dict(color="#fde047", size=12),
            marker=dict(size=11, color="#facc15", line=dict(width=2, color="#0f172a")),
            line=dict(width=3, color="#facc15"),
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
            title="Ganancia Neta ($)",
            range=[0, float(cat_summary["ganancia_neta"].max()) * 1.22],
            showgrid=True,
            gridcolor="#1e293b",
        ),
        yaxis2=dict(
            title=dict(text="Margen (%)", standoff=14, font=dict(color="#facc15")),
            overlaying="y",
            side="right",
            range=[0, 85],
            dtick=20,
            ticksuffix="%",
            showgrid=False,
            tickfont=dict(color="#facc15"),
        ),
    )
    st.plotly_chart(fig_cat, use_container_width=True, config=PLOTLY_CONFIG)

    st.markdown("<div style='height: 12px;'></div>", unsafe_allow_html=True)

    # =========================================================================
    # 3. ESTACIONALIDAD (EVOLUCIÓN MENSUAL + DÍA DE LA SEMANA / HEATMAP)
    # =========================================================================
    st.markdown(
        '<div class="section-header">📅 2. Análisis de Estacionalidad y Comportamiento Semanal</div>',
        unsafe_allow_html=True,
    )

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

    fig_monthly = go.Figure()
    fig_monthly.add_trace(
        go.Scatter(
            x=monthly_df["periodo_mes"],
            y=monthly_df["ingreso_total"],
            mode="lines+markers",
            name="Facturación Mensual ($)",
            line=dict(color="#38bdf8", width=3.5, shape="spline"),
            marker=dict(size=8, color="#38bdf8", line=dict(width=2, color="#0b0f19")),
            fill="tozeroy",
            fillcolor="rgba(56, 189, 248, 0.14)",
        )
    )
    fig_monthly.add_trace(
        go.Scatter(
            x=monthly_df["periodo_mes"],
            y=monthly_df["ganancia_neta"],
            mode="lines+markers",
            name="Ganancia Neta Mensual ($)",
            line=dict(color="#10b981", width=3.5, shape="spline"),
            marker=dict(size=8, color="#10b981", line=dict(width=2, color="#0b0f19")),
            fill="tozeroy",
            fillcolor="rgba(16, 185, 129, 0.14)",
        )
    )
    render_chart_header(
        "Evolución Mensual de Facturación y Ganancia Neta",
        "Picos estacionales marcados en julio (invierno/Día del Amigo) y diciembre (fiestas/corporativo).",
    )
    apply_bi_chart_layout(
        fig_monthly,
        height=370,
        margin=dict(l=60, r=24, t=46, b=40),
    )
    fig_monthly.update_layout(
        hovermode="x unified",
        xaxis_title="Mes de Operación",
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

    render_chart_header(
        "Facturación y Volumen de Órdenes por Día de la Semana",
        "Mayor concentración comercial los viernes y sábados.",
    )
    fig_dow = px.bar(
        dow_df,
        x="dia_semana",
        y="ingreso_total",
        color="ingreso_total",
        color_continuous_scale=["#1e3a8a", "#0284c7", "#34d399"],
        text=dow_df.apply(
            lambda r: f"<b>{format_compact_currency(r['ingreso_total'])}</b><br>{int(r['ordenes']):,} órd.",
            axis=1,
        ),
        labels={
            "dia_semana": "",
            "ingreso_total": "Facturación ($)",
        },
    )
    fig_dow.update_traces(
        textposition="outside",
        textfont=dict(color="#f1f5f9", size=11),
        cliponaxis=False,
    )
    apply_bi_chart_layout(
        fig_dow,
        height=360,
        margin=dict(l=60, r=24, t=30, b=36),
    )
    fig_dow.update_yaxes(range=[0, max_dow_ingreso * 1.28])
    fig_dow.update_layout(coloraxis_showscale=False)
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

    text_matrix = [
        [format_compact_currency(val) for val in row]
        for row in heatmap_pivot.values
    ]

    render_chart_header(
        "Mapa de Calor: Facturación por Canal vs. Día de la Semana",
        "Distribución de ingresos acumulados por canal de venta y día.",
    )
    fig_heat = go.Figure(
        data=go.Heatmap(
            z=heatmap_pivot.values,
            x=list(heatmap_pivot.columns),
            y=list(heatmap_pivot.index),
            text=text_matrix,
            texttemplate="<b>%{text}</b>",
            textfont=dict(size=12, color="#ffffff"),
            xgap=4,
            ygap=4,
            colorscale=[
                [0.0, "#172554"],
                [0.35, "#0369a1"],
                [0.7, "#0d9488"],
                [1.0, "#10b981"],
            ],
            hovertemplate=(
                "Canal: <b>%{y}</b><br>"
                "Día: <b>%{x}</b><br>"
                "Facturación: <b>$%{z:,.0f}</b><extra></extra>"
            ),
            colorbar=dict(
                title=dict(text="Facturación", side="top"),
                thickness=14,
                len=0.9,
            ),
        )
    )
    apply_bi_chart_layout(
        fig_heat,
        height=370,
        margin=dict(l=165, r=80, t=24, b=42),
    )
    fig_heat.update_xaxes(tickangle=0)
    st.plotly_chart(fig_heat, use_container_width=True, config=PLOTLY_CONFIG)

    st.markdown("<div style='height: 12px;'></div>", unsafe_allow_html=True)

    # =========================================================================
    # 4. ALERTA DE QUIEBRES DE STOCK
    # =========================================================================
    st.markdown(
        '<div class="section-header">🚨 3. Monitor de Inventario y Alertas de Quiebre de Stock</div>',
        unsafe_allow_html=True,
    )

    sin_stock_count = int((df_i_filt["stock_actual"] == 0).sum())
    bajo_min_count = int(((df_i_filt["stock_actual"] > 0) & df_i_filt["en_quiebre"]).sum())
    optimo_count = int((~df_i_filt["en_quiebre"]).sum())
    inversion_reposicion = float(
        df_i_filt.loc[df_i_filt["en_quiebre"], "costo_total_reposicion"].sum()
    )

    s1, s2, s3, s4 = st.columns(4)
    with s1:
        st.markdown(
            f"""
            <div class="stock-card" style="background:#2a1215; border:1px solid #ef4444; border-left:5px solid #ef4444;">
                <div class="stock-card-label" style="color:#fca5a5;">🔴 Crítico (Stock = 0)</div>
                <div class="stock-card-metric">
                    <span class="stock-card-value">{sin_stock_count}</span>
                    <span class="stock-card-unit">insumos</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with s2:
        st.markdown(
            f"""
            <div class="stock-card" style="background:#2b1d0e; border:1px solid #f59e0b; border-left:5px solid #f59e0b;">
                <div class="stock-card-label" style="color:#fcd34d;">🟠 Bajo Stock Mínimo</div>
                <div class="stock-card-metric">
                    <span class="stock-card-value">{bajo_min_count}</span>
                    <span class="stock-card-unit">insumos</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with s3:
        st.markdown(
            f"""
            <div class="stock-card" style="background:#0d2821; border:1px solid #10b981; border-left:5px solid #10b981;">
                <div class="stock-card-label" style="color:#6ee7b7;">🟢 Stock Saludable</div>
                <div class="stock-card-metric">
                    <span class="stock-card-value">{optimo_count}</span>
                    <span class="stock-card-unit">insumos</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with s4:
        st.markdown(
            f"""
            <div class="stock-card" style="background:#151f36; border:1px solid #38bdf8; border-left:5px solid #38bdf8;">
                <div class="stock-card-label" style="color:#7dd3fc;">💳 Inversión Reposición</div>
                <div class="stock-card-metric">
                    <span class="stock-card-value">{format_currency(inversion_reposicion)}</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown("<div style='height: 12px;'></div>", unsafe_allow_html=True)

    only_stockout = st.toggle(
        "🔍 Mostrar únicamente insumos en quiebre de stock (stock_actual <= stock_minimo)",
        value=True,
    )

    df_stock_view = (
        df_i_filt.loc[df_i_filt["en_quiebre"]].copy()
        if only_stockout
        else df_i_filt.copy()
    )

    display_stock = df_stock_view[
        [
            "id_insumo",
            "nombre_insumo",
            "producto_asociado",
            "categoria",
            "stock_actual",
            "stock_minimo",
            "nivel_criticidad",
            "costo_reposicion",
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
            "nivel_criticidad": "Nivel de Criticidad",
            "costo_reposicion": "Costo Unitario ($)",
            "unidades_a_reponer": "Unid. a Reponer",
            "costo_total_reposicion": "Costo Total Reposición ($)",
            "fecha_actualizacion": "Actualizado",
        }
    )

    def highlight_stockout_dark(row: pd.Series) -> list[str]:
        """Resalta filas en modo oscuro con alto contraste según criticidad."""
        if row["Stock Actual"] == 0:
            return [
                "background-color: #3f1116; color: #fecaca; font-weight: 600;"
            ] * len(row)
        if row["Stock Actual"] <= row["Stock Mínimo"]:
            return [
                "background-color: #38230c; color: #fde68a;"
            ] * len(row)
        return ["background-color: #0f172a; color: #e2e8f0;"] * len(row)

    styled_table = display_stock.style.apply(highlight_stockout_dark, axis=1).format(
        {
            "Costo Unitario ($)": "${:,.2f}",
            "Costo Total Reposición ($)": "${:,.2f}",
        }
    )

    st.dataframe(
        styled_table,
        use_container_width=True,
        hide_index=True,
        height=430,
    )


if __name__ == "__main__":
    main()
