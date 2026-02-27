"""
Análisis de desviación estándar y coeficiente de variación por sensor.
Genera tablas de distribución de Std y CV y las guarda en resultados/.
"""
import pandas as pd
import numpy as np
from pathlib import Path

from load_dat import load_dat, DAT_FILE

RESULTADOS_DIR = Path(__file__).resolve().parent / "resultados"
RESULTADOS_DIR.mkdir(exist_ok=True)


# Sensores a descartar del análisis (ej. no operativos)
SENSORES_DESCARTADOS = {"FC12", "FC13", "FC14", "FC15"}


def nombre_sensor(col: str) -> str:
    """R_FCREF_Std -> FCREF, R_FC1_Avg -> FC1."""
    return col.replace("R_", "").replace("_Avg", "").replace("_Std", "").replace("_Max", "").replace("_Min", "")


def analisis_std_cv(df: pd.DataFrame):
    cols_std = [c for c in df.columns if c.endswith("_Std") and nombre_sensor(c) not in SENSORES_DESCARTADOS]
    cols_avg = [c for c in df.columns if c.endswith("_Avg") and nombre_sensor(c) not in SENSORES_DESCARTADOS]

    # --- Tabla 1: Distribución de la desviación estándar por sensor ---
    # (estadísticos de la columna _Std a lo largo del tiempo + hora de mín y máx)
    filas_std = []
    for col in cols_std:
        s = df[col].dropna()
        nombre = nombre_sensor(col)
        idx_min = df[col].idxmin()
        idx_max = df[col].idxmax()
        t_min = df.loc[idx_min, "TIMESTAMP"]
        t_max = df.loc[idx_max, "TIMESTAMP"]
        hora_std_min = (t_min.iloc[0] if isinstance(t_min, pd.Series) else t_min)
        hora_std_max = (t_max.iloc[0] if isinstance(t_max, pd.Series) else t_max)
        filas_std.append({
            "Sensor": nombre,
            "N": len(s),
            "Std_mín": s.min(),
            "Hora_Std_mín": pd.Timestamp(hora_std_min).strftime("%Y-%m-%d %H:%M:%S"),
            "Std_max": s.max(),
            "Hora_Std_max": pd.Timestamp(hora_std_max).strftime("%Y-%m-%d %H:%M:%S"),
            "Std_media": s.mean(),
            "Std_mediana": s.median(),
            "Std_P25": s.quantile(0.25),
            "Std_P75": s.quantile(0.75),
            "Std_P95": s.quantile(0.95),
        })
    tabla_std = pd.DataFrame(filas_std)

    # --- Tabla 2: Coeficiente de variación por sensor ---
    # CV = (desv. estándar del promedio temporal / media del promedio) * 100
    # Usamos la serie _Avg en el tiempo: media y std de esa serie -> CV = std/media*100
    filas_cv = []
    for col in cols_avg:
        nombre = nombre_sensor(col)
        avg_serie = df[col].dropna()
        media_avg = avg_serie.mean()
        std_avg = avg_serie.std()
        # CV en %; si media ≈ 0 no tiene sentido (evitar div por cero / CV explosivo)
        if abs(media_avg) >= 1e-6:
            cv_pct = 100.0 * std_avg / abs(media_avg)
        else:
            cv_pct = np.nan
        filas_cv.append({
            "Sensor": nombre,
            "Media_Avg_W/m2": round(media_avg, 6),
            "Std_Avg_W/m2": round(std_avg, 6),
            "CV_%": round(cv_pct, 2) if not np.isnan(cv_pct) else None,
        })
    tabla_cv = pd.DataFrame(filas_cv)

    return tabla_std, tabla_cv


def main():
    df = load_dat(DAT_FILE)
    tabla_std, tabla_cv = analisis_std_cv(df)

    # Guardar CSV
    path_std = RESULTADOS_DIR / "distribucion_desviacion_estandar_por_sensor.csv"
    path_cv = RESULTADOS_DIR / "coeficiente_variacion_por_sensor.csv"
    tabla_std.to_csv(path_std, index=False, decimal=",")
    tabla_cv.to_csv(path_cv, index=False, decimal=",")

    # Resumen en consola
    print("=" * 60)
    print("DISTRIBUCIÓN DE LA DESVIACIÓN ESTÁNDAR POR SENSOR")
    print("(Estadísticos de la columna _Std a lo largo del proceso)")
    print("=" * 60)
    print(tabla_std.to_string(index=False))
    print()
    print("=" * 60)
    print("COEFICIENTE DE VARIACIÓN POR SENSOR")
    print("(CV% = 100 * std(serie_Avg) / |media(serie_Avg)|)")
    print("=" * 60)
    print(tabla_cv.to_string(index=False))
    print()
    print(f"Tablas guardadas en:\n  {path_std}\n  {path_cv}")

    # Recomendaciones
    print()
    print("=" * 60)
    print("RECOMENDACIONES DE ANÁLISIS")
    print("=" * 60)
    print("""
1) Desviación estándar (Std) en cada intervalo (5 s):
   - Std_media alta → mayor variabilidad dentro del intervalo en ese sensor.
   - Std_max o Std_P95 altos → picos de dispersión; revisar posibles fallas o sombras.
   - Compare sensores: similares condiciones deberían dar Std parecidas; diferencias pueden indicar suciedad o falla.

2) Coeficiente de variación (CV %):
   - Mide dispersión relativa del promedio temporal: CV = 100 * std(Avg) / |media(Avg)|.
   - CV alto con media baja puede deberse a irradiancia cercana a cero (ej. noche); interprételo con la columna Media_Avg_W/m2.
   - Bajo irradiancia estable, CV similar entre sensores indica consistencia; CV mucho mayor en un sensor sugiere revisión.

3) Próximos pasos sugeridos:
   - Filtrar por irradiancia (ej. solo Media_Avg > 50 W/m²) para comparar CV en condiciones de día.
   - Cruzar con R_FCREF (referencia): desvíos sistemáticos Avg_sensor vs Avg_FCREF pueden indicar calibración o falla.
   - Analizar por tramos horarios si el proceso tiene fases distintas.
""")


if __name__ == "__main__":
    main()
