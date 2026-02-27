# Pipeline de Validación de Fotoceldas de Referencia

Herramienta de análisis automatizado para validar fotoceldas de referencia (RC) a partir de datos registrados por un datalogger Campbell CR1000X. Realiza limpieza por nubosidad, análisis estadístico, análisis de dispersión y genera un informe Word con todos los resultados.

---

## Requisitos

- Python 3.10 o superior
- Entorno virtual `.venv` (incluido en el proyecto)

### Instalar dependencias (primera vez)

```bash
python -m venv .venv
source .venv/bin/activate        # Linux / macOS
# .venv\Scripts\activate         # Windows

pip install pandas matplotlib pvlib python-docx itables
```

---

## Estructura de carpetas

```
validacion_fallas/
├── datos/                        # Archivos .dat del logger (entrada)
│   └── 20260225_CR1000X_Validacion_Fallas.dat
├── resultados/                   # Todos los archivos generados (salida)
├── pipeline.py                   # ← Script principal (ejecutar este)
├── config.py                     # Nombres reales de los sensores
├── ghi_pvlib.py                  # Parámetros del sitio y fecha
├── load_dat.py                   # Carga del archivo .dat
├── filtro_nubosidad.py           # Filtro de cielo despejado
├── analisis_std_cv.py            # Análisis de Std y CV
├── analisis_dispersion_filtrado.py
├── tabla_y_grafico_fc_filtrados.py
├── plot_datos.py
└── README.md
```

---

## Uso

### Ejecución completa (recomendado)

```bash
cd validacion_fallas
source .venv/bin/activate
python pipeline.py
```

El pipeline completo tarda aproximadamente **10 segundos** y genera todos los archivos en `resultados/`.

### Ejecución de scripts individuales

Si solo se necesita regenerar una parte específica:

| Script | Qué hace |
|---|---|
| `python load_dat.py` | Carga el `.dat` y guarda `datos_cargados.csv` |
| `python plot_datos.py` | Gráficos de Avg, Max/Min y Std |
| `python filtro_nubosidad.py` | Aplica el filtro de nubosidad |
| `python tabla_y_grafico_fc_filtrados.py` | Gráfico y tabla de sensores filtrados |
| `python analisis_dispersion_filtrado.py` | Boxplots y tabla de dispersión |
| `python analisis_std_cv.py` | Tablas de Std y CV por sensor |

---

## Archivos generados en `resultados/`

| Archivo | Descripción |
|---|---|
| `datos_cargados.csv` | DataFrame completo cargado desde el `.dat` |
| `datos_sin_nubosidad.csv` | Datos filtrados, solo cielo despejado |
| `datos_con_deteccion_nubosidad.csv` | Todos los datos con columnas auxiliares (kt, CV, flag) |
| `grafico_avg.png` | Irradiancia promedio de todos los sensores |
| `grafico_max_min.png` | Máximos y mínimos por sensor |
| `grafico_std.png` | Desviación estándar por sensor |
| `grafico_fc_filtrados.png` | Sensores en condiciones de cielo despejado |
| `boxplot_diferencias.png` | Dispersión de diferencias vs FCREF (todos los sensores) |
| `boxplot_diferencias_sin_falla.png` | Ídem, excluyendo sensores con falla total |
| `boxplot_valores_absolutos.png` | Distribución de irradiancia absoluta por sensor |
| `tabla_fc_filtrados.csv` | Estadísticos descriptivos de sensores filtrados |
| `dispersion_filtrada_vs_fcref.csv` | Bias, RMSE, correlación y clasificación por sensor |
| `distribucion_desviacion_estandar_por_sensor.csv` | Distribución de Std por sensor |
| `coeficiente_variacion_por_sensor.csv` | CV por sensor |
| `informe_validacion_YYYY-MM-DD.docx` | Informe Word con tablas y figuras |

---

## Configuración para nuevas campañas

### 1. Cambiar el archivo de datos

Reemplazar el archivo `.dat` en la carpeta `datos/` y actualizar la ruta en `load_dat.py`:

```python
# load_dat.py
DAT_FILE = DAT_DIR / "nombre_nuevo_archivo.dat"
```

### 2. Cambiar la fecha de medición y coordenadas del sitio

Esta seccion debe ser evaluada antes de ejecutar el proyecto, ya que es específica del lugar y del montaje experimental
Editar `ghi_pvlib.py`:

```python
FECHA_MEDICION    = "2026-02-24"        # Fecha del día medido (YYYY-MM-DD)
LATITUD           = -23.70486876161704  # Latitud del sitio
LONGITUD          = -70.42303787395285  # Longitud del sitio
ALTITUD_M         = 50                 # Altitud en metros
ZONA_HORARIA      = "America/Santiago" # Zona horaria del sitio
MEDIDA_EN_UTC     = False              # True si el logger registra en UTC
DESFASE_HORAS_MEDIDA = 0.75           # Desfase entre hora del logger y hora solar real
```

### 3. Actualizar nombres de los sensores

Editar `config.py`:

```python
NOMBRE_SENSOR = {
    "FCREF": "FCREF",
    "FC1":   "1RC111",   # ← cambiar por el nombre real del instrumento
    "FC2":   "1RC117",
    # ...
}
```

### 4. Cambiar sensores descartados

Editar `load_dat.py`:

```python
SENSORES_DESCARTADOS = {"FC12", "FC13", "FC14", "FC15"}  # sensores sin instalar o inoperativos
```

### 5. Ajustar umbrales de clasificación

Editar los parámetros al inicio de `pipeline.py` o `analisis_dispersion_filtrado.py`:

```python
UMBRAL_BIAS_PCT           = 5.0    # |Bias%| > 5% → sobreestimación/subestimación
UMBRAL_RMSE_PCT           = 5.0    # RMSE% > 5% → falla parcial
UMBRAL_OUTLIER_PCT        = 4.0    # Umbral del fabricante para outliers (%)
UMBRAL_OUTLIERS_FALLA_PCT = 15.0   # Outliers% > 15% → falla por sobre/subestimación
```

---

## Criterios de clasificación de sensores

| Criterio | Umbral | Clasificación |
|---|---|---|
| Media sensor < 20% de FCREF | — | ⚠ Falla total |
| RMSE% | > 5% | ⚠ Falla parcial / alta dispersión |
| Outliers% con bias positivo | > 15% | ↑ Falla por sobreestimación |
| Outliers% con bias negativo | > 15% | ↓ Falla por subestimación |
| Bias% | > +5% | ↑ Sobreestimación sistemática |
| Bias% | < −5% | ↓ Subestimación sistemática |
| Ninguno de los anteriores | — | ✓ Normal |

Los umbrales de Bias% y RMSE% están alineados con la clase B de la norma **IEC 61724-1** para monitoreo de sistemas fotovoltaicos.
