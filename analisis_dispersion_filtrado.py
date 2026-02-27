"""
Análisis de dispersión entre sensores con datos filtrados (cielo despejado).
- Tabla de desvío vs FCREF: bias, RMSE, correlación.
- Clasificación de cada sensor: Normal / Sobreestimación / Subestimación / Falla parcial / Falla total.
- Boxplot de diferencias (sensor - FCREF) para ver distribución y valores anómalos.
- Boxplot de valores absolutos por sensor para comparar niveles.
"""
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
from pathlib import Path

from config import label_sensor

RESULTADOS_DIR = Path(__file__).resolve().parent / "resultados"
RESULTADOS_DIR.mkdir(exist_ok=True)

SENSORES = ["FCREF", "FC1", "FC2", "FC3", "FC4",
            "FC6", "FC7", "FC8", "FC9", "FC10", "FC11"]

# Umbrales de clasificación
UMBRAL_BIAS_PCT     = 5.0   # |bias %| > 5 % → sobreestimación o subestimación sistemática
UMBRAL_RMSE_PCT     = 5.0   # RMSE % > 5 % → falla parcial (alta dispersión)
UMBRAL_MEDIA_REL    = 0.20  # media sensor / media FCREF < 20 % → falla total

# Umbral de valor atípico según fabricante: desviación > 4 % de la media de FCREF
UMBRAL_OUTLIER_PCT  = 4.0


def col(sensor): return f"R_{sensor}_Avg"


# Umbral de outliers para clasificar como falla por sobreestimación/subestimación
UMBRAL_OUTLIERS_FALLA_PCT = 15.0  # outliers % > 15 % → falla por sobre/subestimación


def clasificar(bias_pct, rmse_pct, media_rel, outliers_pct):
    if media_rel < UMBRAL_MEDIA_REL:
        return "⚠ Falla total"
    if rmse_pct > UMBRAL_RMSE_PCT:
        return "⚠ Falla parcial / alta dispersión"
    if outliers_pct > UMBRAL_OUTLIERS_FALLA_PCT:
        if bias_pct > 0:
            return "↑ Falla por sobreestimación"
        else:
            return "↓ Falla por subestimación"
    if bias_pct > UMBRAL_BIAS_PCT:
        return "↑ Sobreestimación sistemática"
    if bias_pct < -UMBRAL_BIAS_PCT:
        return "↓ Subestimación sistemática"
    return "✓ Normal"


def main():
    df = pd.read_csv(RESULTADOS_DIR / "datos_sin_nubosidad.csv", parse_dates=["TIMESTAMP"])

    ref = df["R_FCREF_Avg"].values
    media_ref = np.nanmean(ref)

    # ── 1. Tabla de desvío vs FCREF ───────────────────────────────────────────
    filas = []
    diffs = {}  # sensor → serie diferencias (sensor - FCREF)
    for sensor in SENSORES:
        c = col(sensor)
        if c not in df.columns:
            continue
        vals = df[c].values
        diff = vals - ref
        diff_ok = diff[np.isfinite(diff) & np.isfinite(ref)]
        vals_ok  = vals[np.isfinite(vals)]

        media_s   = float(np.nanmean(vals_ok))
        media_rel = media_s / media_ref if media_ref > 0 else 0
        bias      = float(np.nanmean(diff_ok))
        bias_pct  = 100 * bias / media_ref if media_ref > 0 else np.nan
        std_diff  = float(np.nanstd(diff_ok))
        rmse      = float(np.sqrt(np.nanmean(diff_ok**2)))
        rmse_pct  = 100 * rmse / media_ref if media_ref > 0 else np.nan

        # Correlación solo con datos válidos
        mask = np.isfinite(vals) & np.isfinite(ref)
        corr = float(np.corrcoef(vals[mask], ref[mask])[0, 1]) if mask.sum() > 1 else np.nan

        # Porcentaje de outliers según fabricante: |diferencia| > 4 % de la media de FCREF
        umbral_outlier_wm2 = (UMBRAL_OUTLIER_PCT / 100) * media_ref
        outliers_pct = 100 * np.sum(np.abs(diff_ok) > umbral_outlier_wm2) / len(diff_ok) if len(diff_ok) > 0 else np.nan

        clasif = clasificar(bias_pct, rmse_pct, media_rel, outliers_pct)
        filas.append({
            "Sensor":             label_sensor(sensor),
            "Media_W/m2":         round(media_s, 2),
            "Bias_W/m2":          round(bias, 2),
            "Bias_%":             round(bias_pct, 2),
            "Std_diff_W/m2":      round(std_diff, 2),
            "RMSE_W/m2":          round(rmse, 2),
            "RMSE_%":             round(rmse_pct, 2),
            "Correlación":        round(corr, 4),
            "Outliers_%":         round(outliers_pct, 2),
            "Clasificación":      clasif,
        })
        diffs[label_sensor(sensor)] = pd.Series(diff_ok, name=label_sensor(sensor))

    tabla = pd.DataFrame(filas)
    out_tabla = RESULTADOS_DIR / "dispersion_filtrada_vs_fcref.csv"
    tabla.to_csv(out_tabla, index=False)

    print("=" * 80)
    print("ANÁLISIS DE DISPERSIÓN (datos filtrados, cielo despejado) vs FCREF")
    print("=" * 80)
    print(tabla.to_string(index=False))
    print(f"\nGuardado: {out_tabla}")

    # ── Configuración de colores ───────────────────────────────────────────────
    from matplotlib.patches import Patch
    colores_clasif = {
        "✓ Normal":                          "#4CAF50",
        "↑ Sobreestimación sistemática":     "#FF9800",
        "↓ Subestimación sistemática":       "#2196F3",
        "↑ Falla por sobreestimación":       "#E53935",
        "↓ Falla por subestimación":         "#1565C0",
        "⚠ Falla parcial / alta dispersión": "#F44336",
        "⚠ Falla total":                     "#9C27B0",
    }
    clasif_map = {r["Sensor"]: r["Clasificación"] for _, r in tabla.iterrows()}
    umbral_wm2 = (UMBRAL_OUTLIER_PCT / 100) * media_ref

    from matplotlib.transforms import blended_transform_factory

    def graficar_boxplot_diffs(sensores_lista, outfile, titulo):
        data = [diffs[s].dropna().values for s in sensores_lista if s in diffs]
        fig, ax = plt.subplots(figsize=(14, 6))
        bp = ax.boxplot(data, tick_labels=sensores_lista, patch_artist=True,
                        flierprops=dict(marker=".", markersize=2, alpha=0.4, color="gray"),
                        medianprops=dict(color="black", linewidth=2),
                        whiskerprops=dict(linewidth=1.2),
                        capprops=dict(linewidth=1.2))
        for patch, lbl in zip(bp["boxes"], sensores_lista):
            c = clasif_map.get(lbl, "✓ Normal")
            patch.set_facecolor(colores_clasif.get(c, "#9E9E9E"))
            patch.set_alpha(0.7)
        ax.axhline(0, color="black", linewidth=1, linestyle="--", alpha=0.6, label="Diferencia = 0")
        ax.axhline( umbral_wm2, color="red", linewidth=1.2, linestyle=":", alpha=0.9,
                   label=f"+{UMBRAL_OUTLIER_PCT}% fabricante (+{umbral_wm2:.0f} W/m²)")
        ax.axhline(-umbral_wm2, color="red", linewidth=1.2, linestyle=":", alpha=0.9,
                   label=f"−{UMBRAL_OUTLIER_PCT}% fabricante (−{umbral_wm2:.0f} W/m²)")
        ax.set_ylabel("Diferencia (sensor − FCREF) [W/m²]")
        ax.set_title(titulo)
        ax.legend(fontsize=8, loc="upper left", bbox_to_anchor=(1.01, 1), borderaxespad=0)
        ax.grid(True, axis="y", alpha=0.3)
        trans = blended_transform_factory(ax.transData, ax.transAxes)
        for i, lbl in enumerate(sensores_lista):
            row = tabla[tabla["Sensor"] == lbl]
            if len(row):
                b = row["Bias_W/m2"].values[0]
                ax.text(i + 1, -0.13, f"B={b:+.1f}", ha="center", va="top",
                        fontsize=10, color="black", transform=trans)
        plt.tight_layout()
        plt.savefig(outfile, dpi=150, bbox_inches="tight")
        plt.close()
        print(f"Guardado: {outfile}")

    # ── 2a. Todos los sensores (incluye 1RC608) ────────────────────────────────
    sensores_plot = [label_sensor(s) for s in SENSORES if s != "FCREF"]
    graficar_boxplot_diffs(
        sensores_plot,
        RESULTADOS_DIR / "boxplot_diferencias.png",
        "Dispersión de diferencias por sensor vs referencia (cielo despejado)",
    )

    # ── 2b. Sin 1RC608 (falla total) ──────────────────────────────────────────
    sensores_sin_falla = [s for s in sensores_plot if s != label_sensor("FC6")]
    graficar_boxplot_diffs(
        sensores_sin_falla,
        RESULTADOS_DIR / "boxplot_diferencias_sin_falla.png",
        "Dispersión de diferencias por sensor vs referencia — sin 1RC608 (cielo despejado)",
    )

    # ── 2b. Boxplot de valores absolutos por sensor ────────────────────────────
    data_abs = []
    labels_abs = []
    for sensor in SENSORES:
        c = col(sensor)
        if c in df.columns:
            data_abs.append(df[c].dropna().values)
            labels_abs.append(label_sensor(sensor))

    fig, ax2 = plt.subplots(figsize=(14, 6))
    bp2 = ax2.boxplot(data_abs, tick_labels=labels_abs, patch_artist=True,
                      flierprops=dict(marker=".", markersize=2, alpha=0.3, color="gray"),
                      medianprops=dict(color="black", linewidth=2),
                      whiskerprops=dict(linewidth=1.2),
                      capprops=dict(linewidth=1.2))

    for patch, lbl in zip(bp2["boxes"], labels_abs):
        c = clasif_map.get(lbl, "✓ Normal")
        patch.set_facecolor(colores_clasif.get(c, "#4CAF50"))
        patch.set_alpha(0.7)

    ax2.set_ylabel("Irradiancia (W/m²)")
    ax2.set_title("Distribución de valores absolutos por sensor")
    ax2.grid(True, axis="y", alpha=0.3)
    leyenda = [Patch(facecolor=v, alpha=0.7, label=k) for k, v in colores_clasif.items()]
    ax2.legend(handles=leyenda, fontsize=8, loc="upper left", bbox_to_anchor=(1.01, 1), borderaxespad=0)

    plt.tight_layout()
    out_abs = RESULTADOS_DIR / "boxplot_valores_absolutos.png"
    plt.savefig(out_abs, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"Guardado: {out_abs}")


if __name__ == "__main__":
    main()
