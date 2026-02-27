"""
Gráfico: GHI estimada (pvlib clear-sky) y referencia (R_FCREF_Avg) juntos.
Sin filtro: se muestran todos los datos de la referencia para ver alineación.
"""
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from pathlib import Path

from ghi_pvlib import calcular_ghi_clearsky, FECHA_MEDICION, ZONA_HORARIA, DESFASE_HORAS_MEDIDA
from load_dat import load_dat, DAT_FILE

RESULTADOS_DIR = Path(__file__).resolve().parent / "resultados"
RESULTADOS_DIR.mkdir(exist_ok=True)


def main():
    # GHI estimada: clear-sky todo el día (1 min)
    ghi_est = calcular_ghi_clearsky(FECHA_MEDICION, freq="1min")
    ts_est = pd.to_datetime(ghi_est["TIMESTAMP"])
    if ts_est.dt.tz is not None:
        ts_est = ts_est.dt.tz_convert(ZONA_HORARIA).dt.tz_localize(None)
    ghi_est["TIMESTAMP"] = ts_est

    # Referencia: todos los datos del .dat
    df = load_dat(DAT_FILE)
    t_ref_raw = pd.to_datetime(df["TIMESTAMP"])
    t_ref = t_ref_raw + pd.Timedelta(hours=DESFASE_HORAS_MEDIDA)
    ghi_ref = df["R_FCREF_Avg"]

    fig, ax = plt.subplots(figsize=(14, 6))
    ax.plot(ghi_est["TIMESTAMP"], ghi_est["GHI_W/m2"], label="GHI estimada (clear-sky pvlib)", color="C0", linewidth=1.5, alpha=0.9)
    ax.scatter(t_ref_raw, ghi_ref, s=2, alpha=0.3, color="gray", label="Referencia sin desfase", zorder=1)
    ax.scatter(t_ref, ghi_ref, s=2, alpha=0.7, color="C1", label=f"Referencia con desfase ({DESFASE_HORAS_MEDIDA:+.2f} h)", zorder=2)

    ax.set_ylabel("GHI (W/m²)")
    ax.set_xlabel("Hora")
    ax.set_title(f"GHI estimada y referencia — {FECHA_MEDICION}")
    ax.legend(loc="upper right")
    ax.grid(True, alpha=0.3)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
    ax.xaxis.set_major_locator(mdates.HourLocator(interval=2))
    plt.xticks(rotation=25)
    plt.tight_layout()

    out = RESULTADOS_DIR / "grafico_ghi_estimada_y_referencia.png"
    plt.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"Guardado: {out}")


if __name__ == "__main__":
    main()
