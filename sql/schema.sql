-- =============================================================================
-- Commercial ETL & BI Dashboard - Esquema Relacional PostgreSQL (DDL)
-- =============================================================================

-- 1. Tabla de Dimensión: Productos y Costos
CREATE TABLE IF NOT EXISTS dim_productos (
    id_producto VARCHAR(20) PRIMARY KEY,
    nombre VARCHAR(150) NOT NULL,
    categoria VARCHAR(80) NOT NULL,
    costo_unitario NUMERIC(12, 2) NOT NULL CHECK (costo_unitario >= 0),
    precio_lista NUMERIC(12, 2) NOT NULL CHECK (precio_lista >= 0),
    margen_lista_pct NUMERIC(6, 2) NOT NULL,
    actualizado_en TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 2. Tabla de Hechos: Ventas Comerciales
CREATE TABLE IF NOT EXISTS fact_ventas (
    id_venta VARCHAR(30) PRIMARY KEY,
    fecha DATE NOT NULL,
    id_producto VARCHAR(20) NOT NULL,
    cantidad INTEGER NOT NULL CHECK (cantidad > 0),
    precio_unitario NUMERIC(12, 2) NOT NULL CHECK (precio_unitario > 0),
    costo_unitario NUMERIC(12, 2) NOT NULL CHECK (costo_unitario >= 0),
    canal_venta VARCHAR(50) NOT NULL,
    ingreso_total NUMERIC(14, 2) NOT NULL,
    costo_total NUMERIC(14, 2) NOT NULL,
    ganancia_neta NUMERIC(14, 2) NOT NULL,
    margen_porcentaje NUMERIC(6, 2) NOT NULL,
    cargado_en TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_ventas_producto
        FOREIGN KEY (id_producto)
        REFERENCES dim_productos (id_producto)
        ON UPDATE CASCADE
        ON DELETE RESTRICT
);

-- 3. Tabla de Hechos: Inventario de Insumos y Alertas de Stock
CREATE TABLE IF NOT EXISTS fact_inventario_insumos (
    id_insumo VARCHAR(20) PRIMARY KEY,
    nombre_insumo VARCHAR(150) NOT NULL,
    id_producto_asociado VARCHAR(20) NOT NULL,
    stock_actual INTEGER NOT NULL CHECK (stock_actual >= 0),
    stock_minimo INTEGER NOT NULL CHECK (stock_minimo >= 0),
    costo_reposicion NUMERIC(12, 2) NOT NULL CHECK (costo_reposicion >= 0),
    en_quiebre BOOLEAN NOT NULL DEFAULT FALSE,
    nivel_criticidad VARCHAR(30) NOT NULL,
    unidades_a_reponer INTEGER NOT NULL DEFAULT 0 CHECK (unidades_a_reponer >= 0),
    costo_total_reposicion NUMERIC(14, 2) NOT NULL DEFAULT 0 CHECK (costo_total_reposicion >= 0),
    fecha_actualizacion DATE NOT NULL,
    cargado_en TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_insumos_producto
        FOREIGN KEY (id_producto_asociado)
        REFERENCES dim_productos (id_producto)
        ON UPDATE CASCADE
        ON DELETE RESTRICT
);

-- Índices para optimización de consultas analíticas del Dashboard BI
CREATE INDEX IF NOT EXISTS idx_fact_ventas_fecha ON fact_ventas (fecha);
CREATE INDEX IF NOT EXISTS idx_fact_ventas_producto ON fact_ventas (id_producto);
CREATE INDEX IF NOT EXISTS idx_fact_ventas_canal ON fact_ventas (canal_venta);
CREATE INDEX IF NOT EXISTS idx_fact_insumos_producto ON fact_inventario_insumos (id_producto_asociado);
CREATE INDEX IF NOT EXISTS idx_fact_insumos_quiebre ON fact_inventario_insumos (en_quiebre);
