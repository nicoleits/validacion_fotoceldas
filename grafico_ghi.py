"""
Gráfico: GHI calculada (pvlib clear-sky) y datos filtrados (referencia sin nubosidad).
Todo en hora local (America/Santiago).
"""
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from pathlib import Path

from ghi_pvlib import calcular_ghi_clearsky, FECHA_MEDICION, ZONA_HORARIA
from load_dat import load_dat, DAT_FILE

RESULTADOS_DIR = Path(__file__).resolve().parent / "resultados"
RESULTADOS_DIR.mkdir(exist_ok=True)


def _a_naive_local(ts: pd.DatetimeIndex, tz: str) -> pd.DatetimeIndex:
    """Convierte a hora local naive (para eje del gráfico)."""
    if ts.tz is None:
        return ts.tz_localize(tz, ambiguous="infer").tz_localize(None)
    return ts.tz_convert(tz).tz_localize(None)


def main():
    # GHI calculada: clear-sky en hora local (pvlib usa ZONA_HORARIA)
    ghi_calc = calcular_ghi_clearsky(FECHA_MEDICION, freq="1min")
    ts_calc = pd.DatetimeIndex(pd.to_datetime(ghi_calc["TIMESTAMP"]))
    if ts_calc.tz is None:
        ts_calc = ts_calc.tz_localize(ZONA_HORARIA)
    ghi_calc["TIMESTAMP"] = _a_naive_local(ts_calc, ZONA_HORARIA)

    # Datos filtrados: filtro_nubosidad ya guarda en hora local; usar tal cual
    df_filtrado = pd.read_csv(RESULTADOS_DIR / "datos_sin_nubosidad.csv", parse_dates=["TIMESTAMP"])
    ghi_filt = df_filtrado["R_FCREF_Avg"]

    fig, ax = plt.subplots(figsize=(12, 5))
    ax.plot(ghi_calc["TIMESTAMP"], ghi_calc["GHI_W/m2"], label="GHI calculada (clear-sky pvlib)", color="C0", alpha=0.9)
    ax.scatter(df_filtrado["TIMESTAMP"], ghi_filt, s=4, alpha=0.7, color="C1", label="Referencia filtrada (R_FCREF_Avg)", zorder=2)

    ax.set_ylabel("GHI (W/m²)")
    ax.set_xlabel("Hora")
    ax.set_title(f"GHI calculada vs medida filtrada")
    ax.legend(loc="upper right")
    ax.grid(True, alpha=0.3)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
    ax.xaxis.set_major_locator(mdates.HourLocator(interval=2))
    plt.xticks(rotation=25)
    plt.tight_layout()

    out = RESULTADOS_DIR / "grafico_ghi_calculada_vs_filtrada.png"
    plt.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"Guardado: {out}")


if __name__ == "__main__":
    main()
