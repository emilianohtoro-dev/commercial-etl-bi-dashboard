"""
Generador de Datos Sintéticos Realistas para 'Commercial ETL & BI Dashboard'.

Simula 18 meses de operación de un comercio de indumentaria y productos personalizados,
generando tres archivos CSV en `data/raw/`:
1. `productos_costos.csv`
2. `insumos_stock.csv`
3. `ventas.csv`

Introduce intencionalmente anomalías y suciedad controlada (fechas heterogéneas,
valores nulos, duplicados, textos desnormalizados, valores negativos y claves huérfanas)
para demostrar la robustez de la etapa de Transformación del pipeline ETL.
"""

from __future__ import annotations

import logging
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

# Configuración de logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("generate_data")

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw"


def format_date_dirty(d: date, rng: np.random.Generator) -> str:
    """Devuelve una fecha en distintos formatos para simular fuentes heterogéneas."""
    choice = rng.random()
    if choice < 0.72:
        return d.strftime("%Y-%m-%d")
    if choice < 0.85:
        return d.strftime("%d/%m/%Y")
    if choice < 0.94:
        return d.strftime("%Y/%m/%d")
    return d.strftime("%d-%m-%Y")


def mess_string(text: str, rng: np.random.Generator) -> str:
    """Introduce espacios adicionales o cambios de mayúsculas/minúsculas aleatorios."""
    choice = rng.random()
    if choice < 0.75:
        return text
    if choice < 0.83:
        return f"  {text.lower()} "
    if choice < 0.91:
        return f"{text.upper()}   "
    return f" {text}  "


def generate_productos_costos(rng: np.random.Generator) -> pd.DataFrame:
    """Genera el catálogo de productos con costos, precios de lista y suciedad controlada."""
    catalog = [
        ("PROD-001", "Remera Oversize Estampada DTF", "Indumentaria Estampada", 6800.0, 16500.0),
        ("PROD-002", "Buzo Hoodie Canguro Personalizado", "Indumentaria Estampada", 15200.0, 36900.0),
        ("PROD-003", "Remera Básica Algodón Peinado 24/1", "Básicos Premium", 5200.0, 12900.0),
        ("PROD-004", "Chomba Piqué Bordada Corporativa", "Corporativo & Merch", 11500.0, 24500.0),
        ("PROD-005", "Campera Rompevientos Sublimada", "Indumentaria Estampada", 19800.0, 44900.0),
        ("PROD-006", "Gorra Trucker Bordada 3D", "Accesorios Personalizados", 4100.0, 10500.0),
        ("PROD-007", "Gorra Dad Hat Gabardina Bordada", "Accesorios Personalizados", 4600.0, 11800.0),
        ("PROD-008", "Tote Bag Lienzo Estampada", "Accesorios Personalizados", 2400.0, 6900.0),
        ("PROD-009", "Taza Cerámica Importada Sublimada", "Sublimación & Regalería", 2100.0, 5800.0),
        ("PROD-010", "Botella Térmica Acero Grabado Láser", "Sublimación & Regalería", 8900.0, 21900.0),
        ("PROD-011", "Vaso Térmico Coffee 500ml Personalizado", "Sublimación & Regalería", 6400.0, 15400.0),
        ("PROD-012", "Delantal Gastronómico Jean y Cuero", "Corporativo & Merch", 12800.0, 26500.0),
        ("PROD-013", "Remera Dry-Fit Deportiva Full Print", "Indumentaria Estampada", 6100.0, 14900.0),
        ("PROD-014", "Pack Corporativo Welcome Kit (Taza + Cuaderno + Remera)", "Corporativo & Merch", 14500.0, 34000.0),
        ("PROD-015", "Mousepad XL Gamer Sublimado", "Sublimación & Regalería", 4800.0, 11900.0),
        ("PROD-016", "Buzo Crewneck Rústico Minimal", "Básicos Premium", 13400.0, 28900.0),
        ("PROD-017", "Camisa Oxford Bordada Empresas", "Corporativo & Merch", 16900.0, 32500.0),
        ("PROD-018", "Pack x10 Stickers UV DTF Troquelados", "Accesorios Personalizados", 1500.0, 4900.0),
    ]

    rows = []
    for prod_id, nombre, categoria, costo, precio in catalog:
        rows.append(
            {
                "id_producto": mess_string(prod_id, rng),
                "nombre": mess_string(nombre, rng),
                "categoria": mess_string(categoria, rng),
                "costo_unitario": costo,
                "precio_lista": precio,
            }
        )

    # Inyectar suciedad intencional en productos_costos.csv
    # 1. Duplicado exacto / sucio de PROD-001
    rows.append(
        {
            "id_producto": "  prod-001 ",
            "nombre": "REMERA OVERSIZE ESTAMPADA DTF  ",
            "categoria": "indumentaria estampada",
            "costo_unitario": 6800.0,
            "precio_lista": 16500.0,
        }
    )
    # 2. Registro con costo nulo (inválido)
    rows.append(
        {
            "id_producto": "PROD-901",
            "nombre": "Producto Experimental Sin Costo",
            "categoria": "Sublimación & Regalería",
            "costo_unitario": np.nan,
            "precio_lista": 9500.0,
        }
    )
    # 3. Registro con costo negativo (inválido)
    rows.append(
        {
            "id_producto": "PROD-902",
            "nombre": "Muestra Defectuosa",
            "categoria": "Básicos Premium",
            "costo_unitario": -1200.0,
            "precio_lista": 8000.0,
        }
    )
    # 4. Registro con id_producto nulo
    rows.append(
        {
            "id_producto": None,
            "nombre": "Item Huérfano",
            "categoria": "Accesorios Personalizados",
            "costo_unitario": 3000.0,
            "precio_lista": 7000.0,
        }
    )

    return pd.DataFrame(rows)


def generate_insumos_stock(rng: np.random.Generator) -> pd.DataFrame:
    """Genera el inventario de insumos asociados a productos con alertas de quiebre y suciedad."""
    base_date = date(2026, 6, 28)
    insumos_raw = [
        # Insumos en quiebre crítico o alerta (stock_actual <= stock_minimo)
        ("INS-001", "Rollo Film DTF 60cm x 100m", "PROD-001", 2, 8, 95000.0),
        ("INS-002", "Tinta DTF Blanca Alta Densidad 1L", "PROD-001", 0, 6, 48000.0),
        ("INS-003", "Polvo Poliamida Termoadhesivo 1Kg", "PROD-002", 3, 5, 36000.0),
        ("INS-004", "Prenda Lisa Buzo Frisa Invisible Negro L", "PROD-002", 14, 30, 11800.0),
        ("INS-005", "Prenda Lisa Remera Oversize 24/1 Negra", "PROD-001", 45, 40, 4800.0),
        ("INS-006", "Prenda Lisa Remera Básica Algodón Blanco", "PROD-003", 18, 25, 4200.0),
        ("INS-007", "Chomba Piqué Lisa Azul Marino", "PROD-004", 9, 15, 9200.0),
        ("INS-008", "Hilo Bordado Poliéster Madeira Cono 5000m", "PROD-004", 24, 12, 6500.0),
        ("INS-009", "Entretela Recortable Bordado Rollo", "PROD-006", 5, 4, 22000.0),
        ("INS-010", "Gorra Trucker Lisa Frente Blanco", "PROD-006", 11, 25, 2900.0),
        ("INS-011", "Gorra Dad Hat Gabardina Pre-lavada", "PROD-007", 28, 20, 3400.0),
        ("INS-012", "Bolsa Tote Lienzo Crudo 38x42cm", "PROD-008", 0, 40, 1750.0),
        ("INS-013", "Taza Cerámica AAA Sublimable Caja x36", "PROD-009", 3, 6, 49000.0),
        ("INS-014", "Papel Sublimación Secado Rápido A4 Pack x100", "PROD-009", 19, 10, 8200.0),
        ("INS-015", "Botella Acero Inoxidable Doble Capa 750ml", "PROD-010", 7, 15, 6900.0),
        ("INS-016", "Vaso Térmico Polímero Bicapa 500ml", "PROD-011", 32, 20, 4400.0),
        ("INS-017", "Tela Jean Rígido 12 Onzas (Metro)", "PROD-012", 42, 25, 7800.0),
        ("INS-018", "Herrajes y Correas Cuero Delantal (Kit)", "PROD-012", 6, 12, 3900.0),
        ("INS-019", "Remera Dry-Fit Blanca Sublimable", "PROD-013", 55, 30, 4300.0),
        ("INS-020", "Caja Packaging Kraft Rígida Welcome Kit", "PROD-014", 8, 20, 2600.0),
        ("INS-021", "Plancha Neoprene Base Antideslizante XL", "PROD-015", 22, 15, 3300.0),
        ("INS-022", "Buzo Rústico Peinado Liso Melange", "PROD-016", 19, 15, 10600.0),
        ("INS-023", "Camisa Oxford Lisa Corte Slim", "PROD-017", 15, 12, 13900.0),
        ("INS-024", "Film UV DTF A+B Rollo 30cm", "PROD-018", 1, 4, 68000.0),
        ("INS-025", "Corte Tela Silver Impermeable Rompevientos", "PROD-005", 34, 20, 12400.0),
    ]

    rows = []
    for ins_id, nombre, prod_id, stock_act, stock_min, costo_rep in insumos_raw:
        offset_days = int(rng.integers(0, 12))
        fecha_act = base_date - timedelta(days=offset_days)
        rows.append(
            {
                "id_insumo": mess_string(ins_id, rng),
                "nombre_insumo": mess_string(nombre, rng),
                "id_producto_asociado": mess_string(prod_id, rng),
                "stock_actual": stock_act,
                "stock_minimo": stock_min,
                "costo_reposicion": costo_rep,
                "fecha_actualizacion": format_date_dirty(fecha_act, rng),
            }
        )

    # Inyectar suciedad intencional en insumos_stock.csv
    # 1. Fila duplicada de INS-001
    rows.append(
        {
            "id_insumo": " ins-001 ",
            "nombre_insumo": "ROLLO FILM DTF 60CM X 100M",
            "id_producto_asociado": "prod-001",
            "stock_actual": 2,
            "stock_minimo": 8,
            "costo_reposicion": 95000.0,
            "fecha_actualizacion": "28/06/2026",
        }
    )
    # 2. Stock negativo inválido
    rows.append(
        {
            "id_insumo": "INS-901",
            "nombre_insumo": "Tinta Sublimación Cyan (Error Conteo)",
            "id_producto_asociado": "PROD-009",
            "stock_actual": -12,
            "stock_minimo": 5,
            "costo_reposicion": 18000.0,
            "fecha_actualizacion": "2026-06-25",
        }
    )
    # 3. Producto asociado inexistente (FK huérfana)
    rows.append(
        {
            "id_insumo": "INS-902",
            "nombre_insumo": "Etiqueta Tejida Descontinuada",
            "id_producto_asociado": "PROD-999",
            "stock_actual": 50,
            "stock_minimo": 20,
            "costo_reposicion": 1200.0,
            "fecha_actualizacion": "2026-06-20",
        }
    )
    # 4. Valores nulos en stock_actual
    rows.append(
        {
            "id_insumo": "INS-903",
            "nombre_insumo": "Bolsa Polipropileno Cierre Adhesivo",
            "id_producto_asociado": "PROD-003",
            "stock_actual": np.nan,
            "stock_minimo": 100,
            "costo_reposicion": 950.0,
            "fecha_actualizacion": "fecha_invalida",
        }
    )

    return pd.DataFrame(rows)


def generate_ventas(rng: np.random.Generator) -> pd.DataFrame:
    """
    Genera 18 meses de ventas diarias (2025-01-01 a 2026-06-30) con:
    - Picos estacionales en julio (invierno / Día del Amigo) y diciembre (Navidad / corporativo fin de año)
    - Incremento de actividad los viernes y sábados
    - Suciedad intencional (duplicados, fechas malformadas, nulos, cantidades negativas, textos sucios)
    """
    start_date = date(2025, 1, 1)
    end_date = date(2026, 6, 30)
    total_days = (end_date - start_date).days + 1

    # Productos base y su peso relativo de demanda + precio lista base
    product_specs = [
        ("PROD-001", 16500.0, 0.13),
        ("PROD-002", 36900.0, 0.09),
        ("PROD-003", 12900.0, 0.11),
        ("PROD-004", 24500.0, 0.06),
        ("PROD-005", 44900.0, 0.04),
        ("PROD-006", 10500.0, 0.08),
        ("PROD-007", 11800.0, 0.05),
        ("PROD-008", 6900.0, 0.07),
        ("PROD-009", 5800.0, 0.08),
        ("PROD-010", 21900.0, 0.05),
        ("PROD-011", 15400.0, 0.05),
        ("PROD-012", 26500.0, 0.02),
        ("PROD-013", 14900.0, 0.04),
        ("PROD-014", 34000.0, 0.03),
        ("PROD-015", 11900.0, 0.03),
        ("PROD-016", 28900.0, 0.03),
        ("PROD-017", 32500.0, 0.02),
        ("PROD-018", 4900.0, 0.02),
    ]
    prod_ids = [p[0] for p in product_specs]
    base_prices = {p[0]: p[1] for p in product_specs}
    weights = np.array([p[2] for p in product_specs], dtype=float)
    weights = weights / weights.sum()

    channels = [
        "Tienda Online",
        "Local Comercial",
        "Mayorista / Corporativo",
        "Instagram / WhatsApp",
        "Marketplace",
    ]
    channel_weights = [0.34, 0.24, 0.16, 0.15, 0.11]

    rows = []
    sale_counter = 10001

    for day_idx in range(total_days):
        current_date = start_date + timedelta(days=day_idx)
        month = current_date.month
        weekday = current_date.weekday()  # 0=Lunes ... 6=Domingo

        # Multiplicador estacional mensual
        month_factor = 1.0
        if month == 12:
            month_factor = 1.85  # Pico fuerte de Navidad y pedidos corporativos de fin de año
        elif month == 7:
            month_factor = 1.55  # Pico de invierno y Día del Amigo
        elif month in (6, 11):
            month_factor = 1.25  # Pre-temporada / CyberMonday / Día del Padre
        elif month in (1, 2):
            month_factor = 0.80  # Baja estacional de verano

        # Multiplicador por día de la semana (viernes y sábados con mayor volumen)
        if weekday in (4, 5):  # Viernes y Sábado
            weekday_factor = 1.45
        elif weekday == 6:  # Domingo (principalmente online)
            weekday_factor = 0.85
        else:
            weekday_factor = 1.0

        # Crecimiento orgánico suave a lo largo de los 18 meses
        growth_factor = 1.0 + (day_idx / total_days) * 0.18

        expected_orders = 8.0 * month_factor * weekday_factor * growth_factor
        num_orders = max(2, int(rng.poisson(expected_orders)))

        for _ in range(num_orders):
            id_venta = f"VTA-{sale_counter}"
            sale_counter += 1

            prod_id = str(rng.choice(prod_ids, p=weights))
            canal = str(rng.choice(channels, p=channel_weights))

            # Cantidad depende del canal (mayoristas compran lotes más grandes)
            if canal == "Mayorista / Corporativo":
                cantidad = int(rng.choice([5, 8, 10, 12, 15, 20, 25], p=[0.25, 0.2, 0.2, 0.15, 0.1, 0.06, 0.04]))
                price_multiplier = rng.uniform(0.86, 0.94)  # Descuento mayorista
            else:
                cantidad = int(rng.choice([1, 2, 3, 4, 5, 6], p=[0.48, 0.26, 0.13, 0.07, 0.04, 0.02]))
                price_multiplier = rng.uniform(0.95, 1.08)

            # Ajuste leve en productos de baja rentabilidad (ej. PROD-012 y PROD-017 con promociones agresivas)
            if prod_id in ("PROD-012", "PROD-017"):
                price_multiplier *= 0.78

            precio_unitario = round(base_prices[prod_id] * price_multiplier, 2)

            rows.append(
                {
                    "fecha": format_date_dirty(current_date, rng),
                    "id_venta": mess_string(id_venta, rng),
                    "id_producto": mess_string(prod_id, rng),
                    "cantidad": cantidad,
                    "precio_unitario": precio_unitario,
                    "canal_venta": mess_string(canal, rng),
                }
            )

    # -------------------------------------------------------------------------
    # Inyectar suciedad intencional en ventas.csv (~90 registros anómalos)
    # -------------------------------------------------------------------------
    # 1. Filas duplicadas (30 duplicados de ventas existentes)
    duplicate_indices = rng.choice(len(rows), size=30, replace=False)
    for idx in duplicate_indices:
        dup_row = dict(rows[int(idx)])
        dup_row["canal_venta"] = f"  {str(dup_row['canal_venta']).upper()} "
        rows.append(dup_row)

    # 2. Cantidades negativas o cero (15 registros)
    for i in range(15):
        rows.append(
            {
                "fecha": "2025-09-15",
                "id_venta": f"VTA-ERR-QTY-{i+1:02d}",
                "id_producto": "PROD-001",
                "cantidad": int(rng.choice([-5, -2, -1, 0])),
                "precio_unitario": 16500.0,
                "canal_venta": "Tienda Online",
            }
        )

    # 3. Precios unitarios nulos o negativos (15 registros)
    for i in range(15):
        rows.append(
            {
                "fecha": "18/11/2025",
                "id_venta": f"VTA-ERR-PRC-{i+1:02d}",
                "id_producto": "PROD-002",
                "cantidad": 2,
                "precio_unitario": np.nan if i % 2 == 0 else -4500.0,
                "canal_venta": "Local Comercial",
            }
        )

    # 4. Fechas inválidas o nulas (12 registros)
    for i in range(12):
        rows.append(
            {
                "fecha": "2025-13-45" if i % 2 == 0 else None,
                "id_venta": f"VTA-ERR-DATE-{i+1:02d}",
                "id_producto": "PROD-003",
                "cantidad": 1,
                "precio_unitario": 12900.0,
                "canal_venta": "Marketplace",
            }
        )

    # 5. Producto inexistente / nulo (12 registros)
    for i in range(12):
        rows.append(
            {
                "fecha": "2026-03-10",
                "id_venta": f"VTA-ERR-PROD-{i+1:02d}",
                "id_producto": "PROD-999" if i % 2 == 0 else None,
                "cantidad": 3,
                "precio_unitario": 10500.0,
                "canal_venta": "Instagram / WhatsApp",
            }
        )

    df_ventas = pd.DataFrame(rows)
    # Mezclar orden para que los errores y duplicados estén distribuidos en el archivo
    shuffled_idx = rng.permutation(len(df_ventas))
    return df_ventas.iloc[shuffled_idx].reset_index(drop=True)


def main() -> None:
    """Punto de entrada principal para generar los 3 archivos CSV en data/raw/."""
    RAW_DATA_DIR.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed=42)

    logger.info("Iniciando generación de datos sintéticos en: %s", RAW_DATA_DIR)

    df_productos = generate_productos_costos(rng)
    productos_path = RAW_DATA_DIR / "productos_costos.csv"
    df_productos.to_csv(productos_path, index=False, encoding="utf-8")
    logger.info("Generado %s (%d filas)", productos_path.name, len(df_productos))

    df_insumos = generate_insumos_stock(rng)
    insumos_path = RAW_DATA_DIR / "insumos_stock.csv"
    df_insumos.to_csv(insumos_path, index=False, encoding="utf-8")
    logger.info("Generado %s (%d filas)", insumos_path.name, len(df_insumos))

    df_ventas = generate_ventas(rng)
    ventas_path = RAW_DATA_DIR / "ventas.csv"
    df_ventas.to_csv(ventas_path, index=False, encoding="utf-8")
    logger.info("Generado %s (%d filas)", ventas_path.name, len(df_ventas))

    logger.info("Generación de datos sintéticos completada con éxito.")


if __name__ == "__main__":
    main()
