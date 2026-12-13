# 📊 Commercial ETL & BI Dashboard

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-14%2B-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-1.32%2B-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)
![Plotly](https://img.shields.io/badge/Plotly-5.20%2B-3F4F75?style=for-the-badge&logo=plotly&logoColor=white)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0%2B-D71F00?style=for-the-badge&logo=sqlalchemy&logoColor=white)
![Pandas](https://img.shields.io/badge/Pandas-2.1%2B-150458?style=for-the-badge&logo=pandas&logoColor=white)

### 🚀 Probar el Dashboard en Vivo (1 Clic — Sin Instalación)

[![Abrir Dashboard en Vivo](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://emilianohtoro-dev-commercial-etl-bi-dashboa-appdashboard-rmi4dy.streamlit.app/)

> **[👉 Haz clic aquí para abrir el Commercial BI Dashboard interactivo en vivo](https://emilianohtoro-dev-commercial-etl-bi-dashboa-appdashboard-rmi4dy.streamlit.app/)**  
> *No requiere instalación ni configuración: al abrirlo, el pipeline ETL (`Extract → Transform → Load`) se ejecuta automáticamente sobre los datos crudos del repositorio en un Data Warehouse SQLite embebido (y se conecta en vivo a PostgreSQL cuando `DATABASE_URL` está configurado en `.env` o Streamlit Secrets).*

Pipeline **ETL en Python** conectado a **PostgreSQL** y tablero interactivo de **Business Intelligence en Streamlit + Plotly** diseñado para la gestión comercial, análisis de rentabilidad y control de stock de un comercio de **Indumentaria y Productos Personalizados** (estampado DTF, bordado corporativo, sublimación y accesorios).

---

## 🎯 1. Problema de Negocio

Las PyMEs y comercios de producción personalizada suelen operar con planillas dispersas para registrar sus **ventas multicanal** (Tienda Online, Local Comercial, Mayorista/Corporativo, Marketplace e Instagram/WhatsApp), su **catálogo de costos** y el **stock de insumos críticos** (rollos de film DTF, tintas, prendas lisas, tazas, gorras y packaging).

Esta fragmentación genera tres problemas operativos graves:
1. **Desconocimiento del margen real por producto y canal:** Las promociones o descuentos mayoristas erosionan la ganancia neta sin visibilidad inmediata sobre qué artículos sostienen la rentabilidad del negocio.
2. **Falta de previsión ante picos estacionales:** La demanda se dispara en meses clave (**julio** por invierno/Día del Amigo y **diciembre** por fiestas y pedidos corporativos de fin de año) y durante los **viernes y sábados**, generando cuellos de botella operativos.
3. **Quiebres de stock silenciosos (`stock_actual <= stock_minimo`):** Quedarse sin un insumo base (ej. *Tinta DTF Blanca* o *Bolsas Tote de Lienzo*) frena líneas enteras de producción de alto margen.

Este proyecto resuelve el problema implementando un **Data Warehouse relacional en PostgreSQL**, un **pipeline ETL idempotente** con auditoría de calidad de datos y un **Dashboard ejecutivo en tiempo real**.

---

## 🏗️ 2. Arquitectura de la Solución

```mermaid
flowchart LR
    subgraph Fuentes["1. Fuentes Crudas (data/raw/)"]
        CSV1["ventas.csv\n(18 meses + suciedad)"]
        CSV2["productos_costos.csv\n(Catálogo y costos)"]
        CSV3["insumos_stock.csv\n(Inventario materia prima)"]
    end

    subgraph ETL["2. Pipeline ETL en Python (src/)"]
        EXT["Extract\nsrc/etl/extract.py"]
        TRN["Transform\nsrc/etl/transform.py\n• Deduplicación\n• Fechas ISO YYYY-MM-DD\n• Normalización de strings\n• Cálculo de márgenes y alertas"]
        LOD["Load (Idempotente)\nsrc/etl/load.py\n• SQLAlchemy + psycopg2\n• UPSERT (ON CONFLICT)"]
        LOG["Logging & Auditoría\nlogs/etl_pipeline.log"]
    end

    subgraph DWH["3. Base de Datos PostgreSQL (sql/schema.sql)"]
        DIM[("dim_productos\nPK: id_producto")]
        FV[("fact_ventas\nPK: id_venta\nFK: id_producto")]
        FI[("fact_inventario_insumos\nPK: id_insumo\nFK: id_producto_asociado")]
    end

    subgraph BI["4. Capa de Visualización BI (app/)"]
        ST["Streamlit + Plotly\napp/dashboard.py\n• KPIs Financieros\n• Rentabilidad por Producto\n• Estacionalidad Mensual/Semanal\n• Alerta de Quiebres de Stock"]
    end

    CSV1 & CSV2 & CSV3 --> EXT
    EXT --> TRN --> LOD
    EXT & TRN & LOD -.-> LOG
    LOD --> DIM & FV & FI
    DIM --> FV & FI
    DIM & FV & FI --> ST
```

---

## 📁 3. Estructura del Proyecto

```text
commercial-etl-bi-dashboard/
├── app/
│   └── dashboard.py            # Aplicación interactiva Streamlit conectada a PostgreSQL
├── data/
│   └── raw/                    # Archivos CSV crudos generados con suciedad controlada
│       ├── insumos_stock.csv
│       ├── productos_costos.csv
│       └── ventas.csv
├── sql/
│   └── schema.sql              # Script DDL PostgreSQL (Tablas, PKs, FKs, CHECKs e Índices)
├── src/
│   ├── __init__.py
│   ├── generate_data.py        # Generador de datos sintéticos (18 meses de operación)
│   ├── run_etl.py              # Orquestador principal del pipeline ETL
│   └── etl/
│       ├── __init__.py
│       ├── extract.py          # Lectura y validación estructural de CSVs
│       ├── transform.py        # Limpieza, normalización y reglas de negocio
│       └── load.py             # Carga transaccional e idempotente (UPSERT) en PostgreSQL
├── .env.example                # Plantilla de variables de entorno (DATABASE_URL)
├── .gitignore
├── requirements.txt            # Dependencias del stack Python 3.11+
└── README.md
```

---

## ⚙️ 4. Funcionamiento Interno de Cada Módulo (Cómo funciona todo)

1. **Generador de Datos Sintéticos (`src/generate_data.py`):**
   - Simula **18 meses de operación diaria** (`2025-01-01` a `2026-06-30`) mediante una distribución de Poisson modulada por factores estacionales (**+55% en julio**, **+85% en diciembre** y **+45% los viernes y sábados**) y pesos por canal de venta (*Tienda Online*, *Local Comercial*, *Mayorista / Corporativo*, *Instagram / WhatsApp* y *Marketplace*).
   - Inyecta **anomalías intencionales** para poner a prueba el ETL: fechas en 4 formatos mezclados (`YYYY-MM-DD`, `DD/MM/YYYY`, `YYYY/MM/DD`, `DD-MM-YYYY`), valores nulos, filas duplicadas, textos con espacios/mayúsculas inconsistentes, cantidades o costos negativos y claves de producto inexistentes (`PROD-999`).

2. **Extracción (`src/etl/extract.py`):**
   - Lee `productos_costos.csv`, `insumos_stock.csv` y `ventas.csv` desde `data/raw/`.
   - Verifica la existencia de los archivos y valida que todas las columnas requeridas estén presentes antes de iniciar el procesamiento, registrando en `logs/etl_pipeline.log` el conteo exacto de filas crudas extraídas.

3. **Transformación y Reglas de Negocio (`src/etl/transform.py`):**
   - **Normalización de Textos y Acrónimos:** Limpia espacios sobrantes, estandariza categorías y canales a nombres canónicos y preserva acrónimos técnicos (`DTF`, `UV`, `XL`, `3D`, `AAA`).
   - **Estandarización de Fechas:** Parsea secuencialmente múltiples formatos de fecha y los convierte al estándar ISO `YYYY-MM-DD`.
   - **Deduplicación e Integridad Referencial:** Elimina duplicados por clave primaria (`id_producto`, `id_insumo`, `id_venta`) y descarta registros con claves foráneas huérfanas, fechas inválidas o montos/cantidades `<= 0`, dejando trazabilidad detallada por causa de descarte en el log.
   - **Cálculo de Columnas Derivadas:**
     - En **Productos (`dim_productos`)**: calcula `margen_lista_pct`.
     - En **Ventas (`fact_ventas`)**: cruza con `dim_productos` para obtener `costo_unitario` y calcula `ingreso_total`, `costo_total`, `ganancia_neta` y `margen_porcentaje`.
     - En **Insumos (`fact_inventario_insumos`)**: evalúa `en_quiebre` (`stock_actual <= stock_minimo`), clasifica el `nivel_criticidad` (*Crítico Sin Stock*, *Alto < 50% Mín*, *Alerta Bajo Mínimo*, *Preventivo*, *Óptimo*) y estima `unidades_a_reponer` y `costo_total_reposicion`.

4. **Carga Idempotente en PostgreSQL (`src/etl/load.py` & `sql/schema.sql`):**
   - Lee `DATABASE_URL` desde `.env` y verifica si la base de datos `commercial_bi` existe en el servidor PostgreSQL; si no existe, la crea automáticamente (`CREATE DATABASE "commercial_bi" ENCODING 'UTF8'`).
   - Ejecuta el DDL `sql/schema.sql` para crear las tablas `dim_productos`, `fact_inventario_insumos` y `fact_ventas` con sus restricciones `PRIMARY KEY`, `FOREIGN KEY`, `CHECK` e índices analíticos.
   - Realiza la carga mediante **`INSERT INTO ... ON CONFLICT (pk) DO UPDATE SET ...` (UPSERT)** en lotes transaccionales. Esto garantiza **idempotencia total**: si el pipeline se ejecuta múltiples veces, actualiza los registros existentes sin duplicar filas ni romper claves foráneas.

5. **Orquestación (`src/run_etl.py`) y Dashboard BI (`app/dashboard.py`):**
   - `src/run_etl.py` coordina `Extract → Transform → Load`, emite métricas de auditoría en consola y archivo, y soporta el flag `--dry-run` para validar calidad de datos sin impactar la base.
   - `app/dashboard.py` consulta **directamente PostgreSQL en vivo** mediante SQLAlchemy (`JOIN` entre tablas de hechos y dimensión) y despliega un tablero ejecutivo en modo oscuro (`Streamlit + Plotly`) con filtros dinámicos por rango de fechas, categoría y canal de venta.

---

## 🛠️ 5. Stack Tecnológico

| Capa | Tecnología | Propósito |
| :--- | :--- | :--- |
| **Lenguaje** | Python 3.11+ | Tipado moderno, procesamiento de datos y orquestación |
| **Procesamiento ETL** | `pandas`, `numpy` | Limpieza vectorial, normalización de fechas/textos y KPIs derivados |
| **Base de Datos & ORM** | PostgreSQL, `sqlalchemy`, `psycopg2-binary` | Almacenamiento relacional e inserción idempotente (`ON CONFLICT DO UPDATE`) |
| **Configuración** | `python-dotenv` | Gestión segura de credenciales mediante `.env` |
| **Calidad & Observabilidad** | `logging` (estándar Python) | Trazabilidad por etapa y auditoría de registros descartados |
| **Dashboard BI** | `streamlit`, `plotly` | Visualización interactiva conectada en vivo a PostgreSQL |

---

## 🚀 6. Instrucciones Paso a Paso para Ejecutar en Local

### Paso 1: Clonar o abrir el directorio del proyecto y crear el entorno virtual

```bash
cd commercial-etl-bi-dashboard
python -m venv .venv

# Activar en Windows (PowerShell)
.\.venv\Scripts\Activate.ps1

# Activar en Linux / macOS
source .venv/bin/activate
```

### Paso 2: Instalar dependencias

```bash
pip install -r requirements.txt
```

### Paso 3: Configurar PostgreSQL y variables de entorno

1. Crea una base de datos vacía en tu instancia local de PostgreSQL:
   ```sql
   CREATE DATABASE commercial_bi;
   ```
2. Copia el archivo `.env.example` a `.env` y ajusta tus credenciales:
   ```bash
   cp .env.example .env
   ```
   Contenido de `.env`:
   ```env
   DATABASE_URL=postgresql+psycopg2://postgres:tu_password@localhost:5432/commercial_bi
   ```

### Paso 4: Generar los datos sintéticos crudos (`data/raw/`)

```bash
python src/generate_data.py
```
> Genera 18 meses de historial comercial (`2025-01-01` a `2026-06-30`) con ~5.790 registros de ventas, 22 registros de productos y 29 de insumos, incluyendo anomalías intencionales (fechas en formatos mixtos, duplicados, nulos, cantidades negativas y claves huérfanas).

### Paso 5: Ejecutar el Pipeline ETL

Para validar la extracción y transformación en seco (sin requerir conexión activa a PostgreSQL):
```bash
python src/run_etl.py --dry-run
```

Para ejecutar el flujo completo **Extract → Transform → Load** hacia PostgreSQL:
```bash
python src/run_etl.py
```
> El módulo `load.py` ejecuta automáticamente `sql/schema.sql` y realiza `UPSERT` idempotente sobre `dim_productos`, `fact_inventario_insumos` y `fact_ventas`. Puedes correr `python src/run_etl.py` múltiples veces sin duplicar filas.

### Paso 6: Lanzar el Dashboard Interactivo

```bash
streamlit run app/dashboard.py
```

---

## 🔍 7. Auditoría de Calidad de Datos (Etapa Transform)

Durante la ejecución de `src/run_etl.py`, el pipeline limpia y audita automáticamente la "suciedad" inyectada en `data/raw/`:

| Tabla Destino | Filas Crudas | Duplicados Eliminados | Inválidos Descartados | Filas Limpias | Reglas Aplicadas |
| :--- | :---: | :---: | :---: | :---: | :--- |
| `dim_productos` | 22 | 1 | 3 | **18** | Normalización de nombres/categorías, descarte de costos nulos o negativos y cálculo de `margen_lista_pct`. |
| `fact_inventario_insumos` | 29 | 1 | 3 | **25** | Estandarización de fechas a `YYYY-MM-DD`, validación de FK contra `dim_productos`, descarte de stocks negativos y etiquetado de criticidad. |
| `fact_ventas` | 5.793 | 30 | 54 | **5.709** | Conversión multiformato de fechas a `YYYY-MM-DD`, descarte de cantidades/precios `<= 0` o productos huérfanos (`PROD-999`), y cálculo de `ingreso_total`, `costo_total`, `ganancia_neta` y `margen_porcentaje`. |

---

## 💡 8. Principales Insights Comerciales del Dashboard

1. **Rentabilidad por Producto y Categoría:**
   - **Productos Estrella (Mayor Margen %):** Los artículos personalizados de bajo costo de materia prima y alto valor percibido —como el *Pack x10 Stickers UV DTF Troquelados* (~69% de margen) y la *Tote Bag Lienzo Estampada* (~65% de margen)— lideran el margen porcentual, mientras que la *Remera Oversize Estampada DTF* y el *Buzo Hoodie Canguro Personalizado* traccionan el mayor volumen de ganancia neta absoluta en pesos.
   - **Productos a Revisar (Menor Margen %):** El *Delantal Gastronómico Jean y Cuero* y la *Camisa Oxford Bordada Empresas* presentan márgenes comprimidos (~34%–38%) debido a descuentos promocionales agresivos y altos costos de confección, evidenciando oportunidad de renegociación de insumos o ajuste de precio de lista.

2. **Estacionalidad Marcada:**
   - **Picos Mensuales:** La serie temporal muestra dos picos claros de facturación y ganancia neta: **julio** (+55% impulsado por indumentaria de invierno y Día del Amigo) y **diciembre** (+85% por campañas navideñas y *Welcome Kits* corporativos).
   - **Concentración Semanal:** El mapa de calor Día vs. Canal revela que los **viernes y sábados** concentran ~45% más volumen diario que los días lunes a miércoles, con fuerte tracción en *Tienda Online* y *Local Comercial*.

3. **Alertas Críticas de Quiebre de Stock (`stock_actual <= stock_minimo`):**
   - Se detectan **13 insumos en estado de quiebre**, incluyendo **2 insumos agotados (`stock_actual = 0`)**: *Tinta DTF Blanca Alta Densidad 1L* (`INS-002`) y *Bolsa Tote Lienzo Crudo 38x42cm* (`INS-012`).
   - El tablero calcula automáticamente las unidades sugeridas de compra y el **Costo Total Estimado de Reposición** para restablecer el nivel operativo antes de los picos de demanda.
   - **Resumen Global tras Transformación (18 meses):** Facturación Total de **`$339,730,313.28`**, Ganancia Neta de **`$187,802,313.28`** y Margen Ponderado Global de **`55.28%`** sobre **5.709 transacciones válidas**.
