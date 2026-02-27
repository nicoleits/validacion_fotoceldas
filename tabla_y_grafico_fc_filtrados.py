"""
Tabla resumen y gráfico de todos los sensores FC filtrados (sin nubosidad).
Usa datos_sin_nubosidad.csv generado por filtro_nubosidad.py.
"""
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from pathlib import Path

from ghi_pvlib import FECHA_MEDICION
from config import label_sensor

RESULTADOS_DIR = Path(__file__).resolve().parent / "resultados"
RESULTADOS_DIR.mkdir(exist_ok=True)

# Sensores válidos (excluir FC5, FC12-15 por estar desconectados/inoperativos)
SENSORES_VALIDOS = ["FCREF", "FC1", "FC2", "FC3", "FC4",
                    "FC6", "FC7", "FC8", "FC9", "FC10", "FC11"]


def col_avg(sensor: str) -> str:
    return f"R_{sensor}_Avg"


def main():
    df = pd.read_csv(RESULTADOS_DIR / "datos_sin_nubosidad.csv", parse_dates=["TIMESTAMP"])

    cols_avg = [col_avg(s) for s in SENSORES_VALIDOS if col_avg(s) in df.columns]

    # ── Tabla resumen estadístico ─────────────────────────────────────────────
    filas = []
    for col in cols_avg:
        s = df[col].dropna()
        sensor = col.replace("R_", "").replace("_Avg", "")
        filas.append({
            "Sensor":    label_sensor(sensor),
            "N":         len(s),
            "Media (W/m²)":   round(s.mean(), 2),
            "Mediana (W/m²)": round(s.median(), 2),
            "Mín (W/m²)":     round(s.min(), 2),
            "Máx (W/m²)":     round(s.max(), 2),
            "Std (W/m²)":     round(s.std(), 2),
            "CV (%)":         round(100 * s.std() / s.mean(), 2) if s.mean() > 1 else None,
        })
    tabla = pd.DataFrame(filas)
    out_tabla = RESULTADOS_DIR / "tabla_fc_filtrados.csv"
    tabla.to_csv(out_tabla, index=False)
    print("TABLA RESUMEN — SENSORES FC FILTRADOS (cielo despejado)")
    print("=" * 70)
    print(tabla.to_string(index=False))
    print(f"\nGuardado: {out_tabla}")

    # ── Gráfico de series temporales ─────────────────────────────────────────
    # Colores diferenciados
    cmap = plt.get_cmap("tab10")
    colores = {s: cmap(i) for i, s in enumerate(SENSORES_VALIDOS)}

    fig, ax = plt.subplots(figsize=(14, 7))
    for col in cols_avg:
        sensor = col.replace("R_", "").replace("_Avg", "")
        ax.scatter(df["TIMESTAMP"], df[col], s=2, alpha=0.6,
                   color=colores[sensor], label=label_sensor(sensor), zorder=2)

    ax.set_ylabel("Irradiancia (W/m²)")
    ax.set_xlabel("Hora (solar)")
    ax.set_title(f"Sensores FC — datos filtrados")
    ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1), ncol=1, fontsize=9, borderaxespad=0)
    ax.grid(True, alpha=0.3)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
    ax.xaxis.set_major_locator(mdates.HourLocator(interval=2))
    plt.xticks(rotation=25)
    plt.tight_layout()

    out_graf = RESULTADOS_DIR / "grafico_fc_filtrados.png"
    plt.savefig(out_graf, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"Guardado: {out_graf}")


if __name__ == "__main__":
    main()
