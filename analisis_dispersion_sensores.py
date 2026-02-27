"""
Análisis de dispersión entre sensores.
Compara lecturas _Avg entre sensores: dispersión global en cada instante y desvío de cada sensor respecto a la referencia (FCREF).
"""
import pandas as pd
import numpy as np
from pathlib import Path

from load_dat import load_dat, DAT_FILE

RESULTADOS_DIR = Path(__file__).resolve().parent / "resultados"
RESULTADOS_DIR.mkdir(exist_ok=True)

SENSORES_DESCARTADOS = {"FC12", "FC13", "FC14", "FC15"}
COL_REF = "R_FCREF_Avg"  # referencia


def nombre_sensor(col: str) -> str:
    return col.replace("R_", "").replace("_Avg", "").replace("_Std", "").replace("_Max", "").replace("_Min", "")


def analisis_dispersion(df: pd.DataFrame):
    cols_avg = [c for c in df.columns if c.endswith("_Avg") and nombre_sensor(c) not in SENSORES_DESCARTADOS]
    if COL_REF not in cols_avg:
        cols_avg = [c for c in df.columns if c.endswith("_Avg") and nombre_sensor(c) not in SENSORES_DESCARTADOS]

    # Matriz de promedios: filas = tiempo, columnas = sensores
    mat = df[cols_avg].copy()

    # --- 1) Dispersión entre sensores en cada instante (std y rango entre sensores) ---
    std_entre_sensores = mat.std(axis=1)
    rango_entre_sensores = mat.max(axis=1) - mat.min(axis=1)

    resumen_dispersion = pd.DataFrame({
        "Metrica": [
            "Std_entre_sensores_media",
            "Std_entre_sensores_max",
            "Std_entre_sensores_mediana",
            "Rango_entre_sensores_media_W/m2",
            "Rango_entre_sensores_max_W/m2",
        ],
        "Valor": [
            std_entre_sensores.mean(),
            std_entre_sensores.max(),
            std_entre_sensores.median(),
            rango_entre_sensores.mean(),
            rango_entre_sensores.max(),
        ],
    })

    # --- 2) Por sensor: desvío respecto a la referencia (FCREF) ---
    ref = df[COL_REF].values
    filas = []
    for col in cols_avg:
        nombre = nombre_sensor(col)
        vals = df[col].values
        diff = vals - ref  # diferencia sensor - referencia
        diff_ok = diff[~(np.isnan(diff) | np.isnan(ref))]
        if len(diff_ok) == 0:
            filas.append({
                "Sensor": nombre,
                "Media_diferencia_vs_FCREF_W/m2": np.nan,
                "Std_diferencia_W/m2": np.nan,
                "RMSE_vs_FCREF_W/m2": np.nan,
                "Correlacion_con_FCREF": np.nan,
            })
            continue
        rmse = np.sqrt(np.nanmean(diff**2))
        corr = np.corrcoef(df[COL_REF].dropna(), df[col].reindex(df[COL_REF].dropna().index).dropna())[0, 1] if df[col].notna().sum() > 1 else np.nan
        filas.append({
            "Sensor": nombre,
            "Media_diferencia_vs_FCREF_W/m2": round(float(np.nanmean(diff)), 4),
            "Std_diferencia_W/m2": round(float(np.nanstd(diff)), 4),
            "RMSE_vs_FCREF_W/m2": round(float(rmse), 4),
            "Correlacion_con_FCREF": round(float(corr), 4) if not np.isnan(corr) else None,
        })
    tabla_vs_referencia = pd.DataFrame(filas)

    # --- 3) Dispersión por instante (serie temporal para posible gráfico) ---
    serie_dispersion = pd.DataFrame({
        "TIMESTAMP": df["TIMESTAMP"],
        "Std_entre_sensores": std_entre_sensores.values,
        "Rango_entre_sensores_W/m2": rango_entre_sensores.values,
    })

    return resumen_dispersion, tabla_vs_referencia, serie_dispersion


def main():
    df = load_dat(DAT_FILE)
    resumen, tabla_vs_ref, serie = analisis_dispersion(df)

    # Guardar CSVs
    resumen.to_csv(RESULTADOS_DIR / "dispersion_entre_sensores_resumen.csv", index=False, decimal=",")
    tabla_vs_ref.to_csv(RESULTADOS_DIR / "dispersion_sensor_vs_referencia.csv", index=False, decimal=",")
    serie.to_csv(RESULTADOS_DIR / "dispersion_serie_temporal.csv", index=False)

    print("=" * 60)
    print("DISPERSIÓN ENTRE SENSORES (resumen global)")
    print("(Std y rango de las lecturas _Avg entre todos los sensores en cada instante)")
    print("=" * 60)
    print(resumen.to_string(index=False))
    print()
    print("=" * 60)
    print("DISPERSIÓN POR SENSOR VS REFERENCIA (FCREF)")
    print("(Diferencia = sensor - FCREF; RMSE = raíz del error cuadrático medio)")
    print("=" * 60)
    print(tabla_vs_ref.to_string(index=False))
    print()
    print("Archivos guardados en resultados/:")
    print("  - dispersion_entre_sensores_resumen.csv")
    print("  - dispersion_sensor_vs_referencia.csv")
    print("  - dispersion_serie_temporal.csv")


if __name__ == "__main__":
    main()
