"""
Diagnóstico del filtro de nubosidad.
Genera:
  - Tabla CSV con columnas de comparación (medida vs clear-sky, kt, CV, flag)
  - Gráfico con datos ACEPTADOS (verde) y RECHAZADOS (rojo) sobre la curva clear-sky
"""
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from pathlib import Path

from ghi_pvlib import calcular_ghi_clearsky, FECHA_MEDICION, ZONA_HORARIA, DESFASE_HORAS_MEDIDA

RESULTADOS_DIR = Path(__file__).resolve().parent / "resultados"
RESULTADOS_DIR.mkdir(exist_ok=True)


def main():
    # Leer CSV de detección (generado por filtro_nubosidad.py)
    df = pd.read_csv(RESULTADOS_DIR / "datos_con_deteccion_nubosidad.csv", parse_dates=["TIMESTAMP"])

    # Solo filas con sol (clearsky calculado, no NaN)
    df_sol = df[df["clearsky_GHI_W/m2"].notna()].copy()

    # Hora de visualización: timestamp logger + desfase
    df_sol["hora_solar"] = df_sol["TIMESTAMP"] + pd.Timedelta(hours=DESFASE_HORAS_MEDIDA)

    # --- Tabla diagnóstico ---
    tabla = df_sol[["hora_solar", "R_FCREF_Avg", "clearsky_GHI_W/m2",
                    "kt_indice_claridad", "cv_ventana", "is_clearsky"]].copy()
    tabla.columns = ["Hora_solar", "Medida_W/m2", "Clearsky_W/m2",
                     "kt", "CV_ventana", "Cielo_despejado"]
    tabla["kt"] = tabla["kt"].round(4)
    tabla["CV_ventana"] = tabla["CV_ventana"].round(4)
    tabla["Medida_W/m2"] = tabla["Medida_W/m2"].round(2)
    tabla["Clearsky_W/m2"] = tabla["Clearsky_W/m2"].round(2)

    out_tabla = RESULTADOS_DIR / "diagnostico_filtro.csv"
    tabla.to_csv(out_tabla, index=False)
    print(f"Tabla guardada: {out_tabla}")
    print(f"  Registros con sol: {len(tabla)}")
    print(f"  Aceptados:  {tabla['Cielo_despejado'].sum()}")
    print(f"  Rechazados: {(~tabla['Cielo_despejado']).sum()}")
    print()
    print("Muestra de datos RECHAZADOS durante irradiancia alta (> 400 W/m²):")
    rechazados_altos = tabla[(~tabla["Cielo_despejado"]) & (tabla["Clearsky_W/m2"] > 400)]
    print(rechazados_altos[["Hora_solar", "Medida_W/m2", "Clearsky_W/m2",
                             "kt", "CV_ventana"]].head(15).to_string(index=False))
    print()
    print("Muestra de datos ACEPTADOS durante irradiancia alta (> 400 W/m²):")
    aceptados_altos = tabla[tabla["Cielo_despejado"] & (tabla["Clearsky_W/m2"] > 400)]
    print(aceptados_altos[["Hora_solar", "Medida_W/m2", "Clearsky_W/m2",
                            "kt", "CV_ventana"]].head(15).to_string(index=False))

    # --- Gráfico diagnóstico: aceptados (verde) + rechazados (rojo) ---
    ghi_est = calcular_ghi_clearsky(FECHA_MEDICION, freq="1min")
    ts_est = pd.to_datetime(ghi_est["TIMESTAMP"])
    if ts_est.dt.tz is not None:
        ts_est = ts_est.dt.tz_convert(ZONA_HORARIA).dt.tz_localize(None)
    ghi_est["TIMESTAMP"] = ts_est

    aceptados = tabla[tabla["Cielo_despejado"]]
    rechazados = tabla[~tabla["Cielo_despejado"]]

    fig, ax = plt.subplots(figsize=(14, 6))
    ax.plot(ghi_est["TIMESTAMP"], ghi_est["GHI_W/m2"],
            label="GHI estimada (clear-sky)", color="C0", linewidth=1.5, alpha=0.9, zorder=1)
    ax.scatter(rechazados["Hora_solar"], rechazados["Medida_W/m2"],
               s=3, alpha=0.5, color="red", label="Rechazados (nubosidad)", zorder=2)
    ax.scatter(aceptados["Hora_solar"], aceptados["Medida_W/m2"],
               s=3, alpha=0.7, color="green", label="Aceptados (cielo despejado)", zorder=3)

    ax.set_ylabel("GHI (W/m²)")
    ax.set_xlabel("Hora (solar)")
    ax.set_title(f"Diagnóstico filtro de nubosidad — {FECHA_MEDICION}")
    ax.legend(loc="upper right")
    ax.grid(True, alpha=0.3)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
    ax.xaxis.set_major_locator(mdates.HourLocator(interval=2))
    plt.xticks(rotation=25)
    plt.tight_layout()

    out_graf = RESULTADOS_DIR / "diagnostico_filtro.png"
    plt.savefig(out_graf, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"\nGráfico guardado: {out_graf}")


if __name__ == "__main__":
    main()
