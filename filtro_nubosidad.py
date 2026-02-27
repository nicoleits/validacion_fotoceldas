"""
Compara irradiancia calculada (pvlib clear-sky) con la medida por la referencia (R_FCREF_Avg),
detecta periodos con nubosidad y filtra los datos para dejar solo cielo despejado.
"""
import pandas as pd
import numpy as np
from pathlib import Path
from pvlib.clearsky import detect_clearsky

from load_dat import load_dat, DAT_FILE
from ghi_pvlib import calcular_ghi_clearsky, FECHA_MEDICION, ZONA_HORARIA, MEDIDA_EN_UTC, DESFASE_HORAS_MEDIDA

RESULTADOS_DIR = Path(__file__).resolve().parent / "resultados"
COL_REF = "R_FCREF_Avg"


def timestamps_a_local(series: pd.DatetimeIndex, tz: str) -> pd.DatetimeIndex:
    """Lleva los timestamps a hora local. Si MEDIDA_EN_UTC, se asume que vienen en UTC."""
    if series.tz is not None:
        return series.tz_convert(tz)
    if MEDIDA_EN_UTC:
        return series.tz_localize("UTC", ambiguous="infer").tz_convert(tz)
    return series.tz_localize(tz, ambiguous="infer")


def filtrar_nubosidad(
    df: pd.DataFrame,
    col_medida: str = COL_REF,
    tz: str = ZONA_HORARIA,
    # Criterio 1: índice de claridad (aplica en todo el día con sol)
    kt_min: float = 0.90,
    kt_max: float = 1.10,  # sensor mide ~4-5% encima del modelo Ineichen → necesita margen superior
    ghi_min_clearsky: float = 50.0,
    # Criterio 2: variabilidad en ventana deslizante (solo aplica cuando hay mucho sol)
    ventana_variabilidad: str = "5min",   # ventana más larga para capturar flancos de nubes
    cv_max: float = 0.03,                 # más estricto en alta irradiancia
    ghi_cv_threshold: float = 300.0,      # aplica CV desde 300 W/m²
):
    """
    Filtro de nubosidad con doble criterio:
    1. kt = medida/clearsky en [kt_min, kt_max]: siempre activo cuando hay sol (clearsky > ghi_min_clearsky).
    2. CV en ventana deslizante <= cv_max: solo activo cuando clearsky > ghi_cv_threshold (irradiancia alta).
       Así no se penalizan los datos de mañana/tarde donde la irradiancia baja tiene variabilidad natural alta.
    """
    # Timestamps medidos (hora local del logger, sin desfase)
    times_medida = timestamps_a_local(pd.DatetimeIndex(df["TIMESTAMP"]), tz)
    df = df.copy()
    df["TIMESTAMP"] = times_medida

    # Clear-sky en el instante solar correcto: hora_logger + DESFASE = hora solar real
    times_clearsky = times_medida + pd.Timedelta(hours=DESFASE_HORAS_MEDIDA)

    # Clear-sky GHI (1 min para buena interpolación)
    fecha_inicio = times_clearsky.min().date()
    cs_df = calcular_ghi_clearsky(fecha_inicio.isoformat(), freq="1min")
    if cs_df["TIMESTAMP"].dt.tz is None:
        cs_df["TIMESTAMP"] = cs_df["TIMESTAMP"].dt.tz_localize(tz)
    clearsky_series = cs_df.set_index("TIMESTAMP")["GHI_W/m2"]

    # Interpolar clear-sky al instante solar de cada medida
    clearsky_en_medida = clearsky_series.reindex(times_clearsky).interpolate(method="time")
    cvals = clearsky_en_medida.values
    mvals = df[col_medida].values

    df["clearsky_GHI_W/m2"] = cvals

    # --- Criterio 1: índice de claridad (todo el día con sol) ---
    valid = np.isfinite(cvals) & np.isfinite(mvals) & (cvals >= ghi_min_clearsky)
    with np.errstate(divide="ignore", invalid="ignore"):
        kt_vals = np.where(cvals > 0, mvals / cvals, np.nan)
    df["kt_indice_claridad"] = kt_vals
    cond_kt = (kt_vals >= kt_min) & (kt_vals <= kt_max) & valid

    # --- Criterio 2: variabilidad (solo cuando clearsky >= ghi_cv_threshold) ---
    s_medida = pd.Series(mvals, index=times_medida)
    rolling_mean = s_medida.rolling(ventana_variabilidad, center=True, min_periods=3).mean()
    rolling_std  = s_medida.rolling(ventana_variabilidad, center=True, min_periods=3).std()
    cv_series = (rolling_std / rolling_mean.replace(0, np.nan)).abs().fillna(0.0)
    df["cv_ventana"] = cv_series.values

    # CV solo penaliza cuando irradiancia es alta; si es baja, se ignora el CV
    alta_irradiancia = cvals >= ghi_cv_threshold
    cond_cv = ~alta_irradiancia | (cv_series.values <= cv_max)  # pasa si NO es alta irradiancia O si CV es bajo

    # Combinar ambos criterios
    is_clearsky_full = pd.Series(cond_kt & cond_cv, index=times_medida)
    df["is_clearsky"] = is_clearsky_full.values

    df_filtrado = df[df["is_clearsky"]].copy()
    cols_drop = ["clearsky_GHI_W/m2", "is_clearsky", "kt_indice_claridad", "cv_ventana"]
    df_filtrado = df_filtrado.drop(columns=[c for c in cols_drop if c in df_filtrado.columns])
    # Guardar TIMESTAMP en hora solar (logger + desfase) para que el gráfico alinee con clear-sky
    ts_export = df_filtrado["TIMESTAMP"] + pd.Timedelta(hours=DESFASE_HORAS_MEDIDA)
    df_filtrado["TIMESTAMP"] = ts_export.dt.tz_localize(None) if ts_export.dt.tz is not None else ts_export

    n_total = len(df)
    n_clearsky = int(is_clearsky_full.sum())
    n_nubosidad = n_total - n_clearsky
    resumen = {
        "n_total": n_total,
        "n_clearsky": n_clearsky,
        "n_nubosidad": n_nubosidad,
        "pct_clearsky": 100.0 * n_clearsky / n_total if n_total else 0,
        "pct_filtrado": 100.0 * n_nubosidad / n_total if n_total else 0,
    }
    return df, df_filtrado, resumen


def main():
    df = load_dat(DAT_FILE)
    df_con_flags, df_filtrado, resumen = filtrar_nubosidad(df)

    # Guardar: datos con columnas de clear-sky y flag (para inspección)
    df_export = df_con_flags.copy()
    df_export["TIMESTAMP"] = df_export["TIMESTAMP"].dt.tz_localize(None) if df_export["TIMESTAMP"].dt.tz is not None else df_export["TIMESTAMP"]
    df_export.to_csv(RESULTADOS_DIR / "datos_con_deteccion_nubosidad.csv", index=False)

    # Guardar: solo datos cielo despejado (sin columnas auxiliares)
    df_filtrado.to_csv(RESULTADOS_DIR / "datos_sin_nubosidad.csv", index=False)

    print("=" * 60)
    print("FILTRO DE NUBOSIDAD (referencia vs GHI clear-sky pvlib)")
    print("=" * 60)
    print("Criterio 1: kt = medida/clearsky en [0.90, 1.10] (todo el día con sol)")
    print("Criterio 2: CV en ventana 5 min <= 0.03 (solo cuando clearsky > 300 W/m²)")
    print(f"Total registros:     {resumen['n_total']}")
    print(f"Cielo despejado:     {resumen['n_clearsky']} ({resumen['pct_clearsky']:.1f} %)")
    print(f"Con nubosidad:       {resumen['n_nubosidad']} ({resumen['pct_filtrado']:.1f} %)")
    print()
    print("Archivos guardados en resultados/:")
    print("  - datos_con_deteccion_nubosidad.csv  (incluye clearsky_GHI_W/m2 e is_clearsky)")
    print("  - datos_sin_nubosidad.csv            (solo filas con cielo despejado)")


if __name__ == "__main__":
    main()
