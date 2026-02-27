"""
Pipeline completo de validación de fotoceldas de referencia.

Pasos:
  1. Cargar datos brutos (.dat)
  2. Generar gráficos exploratorios (Avg, Max/Min, Std)
  3. Análisis de desviación estándar y CV
  4. Filtro de nubosidad (pvlib clear-sky)
  5. Tabla y gráfico de sensores filtrados
  6. Análisis de dispersión vs FCREF (boxplots + tabla)
  7. Generar informe Word

Ejecutar:
    python pipeline.py
"""
import sys
import warnings
import traceback
from pathlib import Path
from datetime import datetime

import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.transforms import blended_transform_factory
from matplotlib.patches import Patch

warnings.filterwarnings("ignore")

# ── Rutas ─────────────────────────────────────────────────────────────────────
BASE_DIR      = Path(__file__).resolve().parent
RESULTADOS_DIR = BASE_DIR / "resultados"
RESULTADOS_DIR.mkdir(exist_ok=True)

# ── Imports del proyecto ──────────────────────────────────────────────────────
sys.path.insert(0, str(BASE_DIR))
from load_dat        import load_dat, DAT_FILE
from config          import label_col, label_sensor, NOMBRE_SENSOR
from ghi_pvlib       import calcular_ghi_clearsky, FECHA_MEDICION, ZONA_HORARIA, DESFASE_HORAS_MEDIDA
from filtro_nubosidad import filtrar_nubosidad
from analisis_std_cv  import analisis_std_cv

# ── Parámetros de análisis ────────────────────────────────────────────────────
SENSORES_VALIDOS     = ["FCREF", "FC1", "FC2", "FC3", "FC4",
                        "FC6",   "FC7", "FC8", "FC9", "FC10", "FC11"]
UMBRAL_BIAS_PCT      = 5.0
UMBRAL_RMSE_PCT      = 5.0
UMBRAL_MEDIA_REL     = 0.20
UMBRAL_OUTLIER_PCT   = 4.0
UMBRAL_OUTLIERS_FALLA_PCT = 15.0


# ══════════════════════════════════════════════════════════════════════════════
# UTILIDADES
# ══════════════════════════════════════════════════════════════════════════════

def paso(n, texto):
    print(f"\n{'='*70}")
    print(f"  PASO {n}: {texto}")
    print(f"{'='*70}")


def fmt_ax(ax, xlabel=False):
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%m-%d %H:%M"))
    ax.xaxis.set_major_locator(mdates.AutoDateLocator())
    if xlabel:
        ax.set_xlabel("Fecha / hora")
        plt.setp(ax.get_xticklabels(), rotation=25, ha="right")
    else:
        plt.setp(ax.get_xticklabels(), visible=False)
    ax.grid(True, alpha=0.3)


def clasificar(bias_pct, rmse_pct, media_rel, outliers_pct):
    if media_rel < UMBRAL_MEDIA_REL:
        return "⚠ Falla total"
    if rmse_pct > UMBRAL_RMSE_PCT:
        return "⚠ Falla parcial / alta dispersión"
    if outliers_pct > UMBRAL_OUTLIERS_FALLA_PCT:
        return "↑ Falla por sobreestimación" if bias_pct >= 0 else "↓ Falla por subestimación"
    if bias_pct > UMBRAL_BIAS_PCT:
        return "↑ Sobreestimación sistemática"
    if bias_pct < -UMBRAL_BIAS_PCT:
        return "↓ Subestimación sistemática"
    return "✓ Normal"


COLORES_CLASIF = {
    "✓ Normal":                          "#4CAF50",
    "↑ Sobreestimación sistemática":     "#FF9800",
    "↓ Subestimación sistemática":       "#2196F3",
    "↑ Falla por sobreestimación":       "#E53935",
    "↓ Falla por subestimación":         "#1565C0",
    "⚠ Falla parcial / alta dispersión": "#F44336",
    "⚠ Falla total":                     "#9C27B0",
}


# ══════════════════════════════════════════════════════════════════════════════
# PASOS DEL PIPELINE
# ══════════════════════════════════════════════════════════════════════════════

def paso1_cargar(log):
    paso(1, "Carga de datos brutos")
    df = load_dat(DAT_FILE)
    print(f"  Registros cargados : {len(df)}")
    print(f"  Columnas           : {len(df.columns)}")
    csv = RESULTADOS_DIR / "datos_cargados.csv"
    df.to_csv(csv, index=False)
    print(f"  Guardado           : {csv.name}")
    log["n_total"] = len(df)
    log["fecha_medicion"] = FECHA_MEDICION
    return df


def paso2_graficos_exploratorios(df):
    paso(2, "Gráficos exploratorios (Avg / Max-Min / Std)")
    t = df["TIMESTAMP"]
    cols_avg = [c for c in df.columns if c.endswith("_Avg")]
    cols_max = [c for c in df.columns if c.endswith("_Max")]
    cols_min = [c for c in df.columns if c.endswith("_Min")]
    cols_std = [c for c in df.columns if c.endswith("_Std")]

    def save_plot(cols_list, title, ylabel, out, extra_cols=None, linestyles=None):
        fig, ax = plt.subplots(figsize=(13, 5))
        for i, c in enumerate(cols_list):
            ls = linestyles[i] if linestyles else "-"
            ax.plot(t, df[c], label=label_col(c), alpha=0.8, linestyle=ls)
        if extra_cols:
            for i, c in enumerate(extra_cols[0]):
                ax.plot(t, df[c], label=label_col(c) + " Min", alpha=0.8, linestyle="--")
        ax.set_ylabel(ylabel)
        ax.set_title(title)
        ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1), ncol=1, fontsize=8, borderaxespad=0)
        fmt_ax(ax, xlabel=True)
        plt.tight_layout()
        plt.savefig(RESULTADOS_DIR / out, dpi=150, bbox_inches="tight")
        plt.close()
        print(f"  Guardado: {out}")

    save_plot(cols_avg, "Irradiancia promedio — Fotoceldas de Referencia", "W/m²", "grafico_avg.png")
    # Max/Min juntos
    fig, ax = plt.subplots(figsize=(13, 5))
    for c in cols_max:
        ax.plot(t, df[c], label=label_col(c) + " Max", alpha=0.8, linestyle="-")
    for c in cols_min:
        ax.plot(t, df[c], label=label_col(c) + " Min", alpha=0.8, linestyle="--")
    ax.set_ylabel("W/m²")
    ax.set_title("Máximo y Mínimo — Fotoceldas de Referencia")
    ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1), ncol=1, fontsize=7, borderaxespad=0)
    fmt_ax(ax, xlabel=True)
    plt.tight_layout()
    plt.savefig(RESULTADOS_DIR / "grafico_max_min.png", dpi=150, bbox_inches="tight")
    plt.close()
    print("  Guardado: grafico_max_min.png")

    save_plot(cols_std, "Desviación estándar — Fotoceldas de Referencia", "W/m²", "grafico_std.png")


def paso3_analisis_std_cv(df):
    paso(3, "Análisis de desviación estándar y CV")
    tabla_std, tabla_cv = analisis_std_cv(df)
    tabla_std.to_csv(RESULTADOS_DIR / "distribucion_desviacion_estandar_por_sensor.csv", index=False)
    tabla_cv.to_csv(RESULTADOS_DIR / "coeficiente_variacion_por_sensor.csv", index=False)
    print(f"  Sensores analizados: {len(tabla_std)}")
    print("  Guardado: distribucion_desviacion_estandar_por_sensor.csv")
    print("  Guardado: coeficiente_variacion_por_sensor.csv")
    return tabla_std, tabla_cv


def paso4_filtro_nubosidad(df, log):
    paso(4, "Filtro de nubosidad (pvlib clear-sky)")
    df_flags, df_filtrado, resumen = filtrar_nubosidad(df)
    df_export = df_flags.copy()
    df_export["TIMESTAMP"] = df_export["TIMESTAMP"].dt.tz_localize(None) if df_export["TIMESTAMP"].dt.tz else df_export["TIMESTAMP"]
    df_export.to_csv(RESULTADOS_DIR / "datos_con_deteccion_nubosidad.csv", index=False)
    df_filtrado.to_csv(RESULTADOS_DIR / "datos_sin_nubosidad.csv", index=False)
    print(f"  Total registros  : {resumen['n_total']}")
    print(f"  Cielo despejado  : {resumen['n_clearsky']} ({resumen['pct_clearsky']:.1f} %)")
    print(f"  Con nubosidad    : {resumen['n_nubosidad']} ({resumen['pct_filtrado']:.1f} %)")
    log.update(resumen)
    return df_filtrado


def paso5_grafico_filtrado(df_filtrado):
    paso(5, "Gráfico sensores filtrados (cielo despejado)")
    cmap = plt.get_cmap("tab10")
    colores = {s: cmap(i) for i, s in enumerate(SENSORES_VALIDOS)}
    fig, ax = plt.subplots(figsize=(14, 6))
    for s in SENSORES_VALIDOS:
        c = f"R_{s}_Avg"
        if c in df_filtrado.columns:
            ax.scatter(df_filtrado["TIMESTAMP"], df_filtrado[c], s=2, alpha=0.6,
                       color=colores[s], label=label_sensor(s), zorder=2)
    ax.set_ylabel("Irradiancia (W/m²)")
    ax.set_xlabel("Hora (solar)")
    ax.set_title(f"Sensores FC — datos filtrados (cielo despejado) — {FECHA_MEDICION}")
    ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1), ncol=1, fontsize=8, markerscale=4)
    ax.grid(True, alpha=0.3)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
    ax.xaxis.set_major_locator(mdates.HourLocator(interval=2))
    plt.xticks(rotation=25)
    plt.tight_layout()
    plt.savefig(RESULTADOS_DIR / "grafico_fc_filtrados.png", dpi=150, bbox_inches="tight")
    plt.close()
    print("  Guardado: grafico_fc_filtrados.png")

    # Tabla resumen
    filas = []
    for s in SENSORES_VALIDOS:
        c = f"R_{s}_Avg"
        if c in df_filtrado.columns:
            vals = df_filtrado[c].dropna()
            filas.append({
                "Sensor": label_sensor(s), "N": len(vals),
                "Media (W/m²)": round(vals.mean(), 2), "Mediana (W/m²)": round(vals.median(), 2),
                "Mín (W/m²)": round(vals.min(), 2),   "Máx (W/m²)": round(vals.max(), 2),
                "Std (W/m²)": round(vals.std(), 2),
                "CV (%)": round(100 * vals.std() / vals.mean(), 2) if vals.mean() > 1 else None,
            })
    tabla = pd.DataFrame(filas)
    tabla.to_csv(RESULTADOS_DIR / "tabla_fc_filtrados.csv", index=False)
    print("  Guardado: tabla_fc_filtrados.csv")
    return tabla


def paso6_dispersion(df_filtrado, log):
    paso(6, "Análisis de dispersión vs FCREF")
    ref = df_filtrado["R_FCREF_Avg"].values
    media_ref = np.nanmean(ref)
    umbral_wm2 = (UMBRAL_OUTLIER_PCT / 100) * media_ref

    filas, diffs = [], {}
    for s in SENSORES_VALIDOS:
        c = f"R_{s}_Avg"
        if c not in df_filtrado.columns:
            continue
        vals = df_filtrado[c].values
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
        mask      = np.isfinite(vals) & np.isfinite(ref)
        corr      = float(np.corrcoef(vals[mask], ref[mask])[0, 1]) if mask.sum() > 1 else np.nan
        outliers_pct = 100 * np.sum(np.abs(diff_ok) > umbral_wm2) / len(diff_ok) if len(diff_ok) else np.nan
        clasif    = clasificar(bias_pct, rmse_pct, media_rel, outliers_pct)
        nombre    = label_sensor(s)
        filas.append({"Sensor": nombre, "Media_W/m2": round(media_s, 2),
                      "Bias_W/m2": round(bias, 2), "Bias_%": round(bias_pct, 2),
                      "Std_diff_W/m2": round(std_diff, 2), "RMSE_W/m2": round(rmse, 2),
                      "RMSE_%": round(rmse_pct, 2), "Correlación": round(corr, 4),
                      "Outliers_%": round(outliers_pct, 2), "Clasificación": clasif})
        diffs[nombre] = pd.Series(diff_ok, name=nombre)

    tabla = pd.DataFrame(filas)
    tabla.to_csv(RESULTADOS_DIR / "dispersion_filtrada_vs_fcref.csv", index=False)
    print("  Guardado: dispersion_filtrada_vs_fcref.csv")

    clasif_map = {r["Sensor"]: r["Clasificación"] for _, r in tabla.iterrows()}

    def boxplot_diffs(sensores_lista, outfile, titulo):
        data = [diffs[s].dropna().values for s in sensores_lista if s in diffs]
        fig, ax = plt.subplots(figsize=(14, 6))
        bp = ax.boxplot(data, tick_labels=sensores_lista, patch_artist=True,
                        flierprops=dict(marker=".", markersize=2, alpha=0.4, color="gray"),
                        medianprops=dict(color="black", linewidth=2),
                        whiskerprops=dict(linewidth=1.2), capprops=dict(linewidth=1.2))
        for patch, lbl in zip(bp["boxes"], sensores_lista):
            c = clasif_map.get(lbl, "✓ Normal")
            patch.set_facecolor(COLORES_CLASIF.get(c, "#9E9E9E"))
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
        plt.savefig(RESULTADOS_DIR / outfile, dpi=150, bbox_inches="tight")
        plt.close()
        print(f"  Guardado: {outfile}")

    sensores_plot = [label_sensor(s) for s in SENSORES_VALIDOS if s != "FCREF"]
    boxplot_diffs(sensores_plot, "boxplot_diferencias.png",
                  "Dispersión de diferencias por sensor vs referencia (cielo despejado)")
    sensores_sin_falla = [s for s in sensores_plot if s != label_sensor("FC6")]
    boxplot_diffs(sensores_sin_falla, "boxplot_diferencias_sin_falla.png",
                  "Dispersión de diferencias por sensor vs referencia — sin 1RC608")

    # Boxplot valores absolutos
    data_abs, labels_abs = [], []
    for s in SENSORES_VALIDOS:
        c = f"R_{s}_Avg"
        if c in df_filtrado.columns:
            data_abs.append(df_filtrado[c].dropna().values)
            labels_abs.append(label_sensor(s))
    fig, ax2 = plt.subplots(figsize=(14, 6))
    bp2 = ax2.boxplot(data_abs, tick_labels=labels_abs, patch_artist=True,
                      flierprops=dict(marker=".", markersize=2, alpha=0.3, color="gray"),
                      medianprops=dict(color="black", linewidth=2),
                      whiskerprops=dict(linewidth=1.2), capprops=dict(linewidth=1.2))
    for patch, lbl in zip(bp2["boxes"], labels_abs):
        c = clasif_map.get(lbl, "✓ Normal")
        patch.set_facecolor(COLORES_CLASIF.get(c, "#4CAF50"))
        patch.set_alpha(0.7)
    ax2.set_ylabel("Irradiancia (W/m²)")
    ax2.set_title("Distribución de valores absolutos por sensor")
    ax2.grid(True, axis="y", alpha=0.3)
    leyenda = [Patch(facecolor=v, alpha=0.7, label=k) for k, v in COLORES_CLASIF.items()]
    ax2.legend(handles=leyenda, fontsize=8, loc="upper left", bbox_to_anchor=(1.01, 1), borderaxespad=0)
    plt.tight_layout()
    plt.savefig(RESULTADOS_DIR / "boxplot_valores_absolutos.png", dpi=150, bbox_inches="tight")
    plt.close()
    print("  Guardado: boxplot_valores_absolutos.png")

    log["media_ref"] = round(media_ref, 2)
    log["umbral_wm2"] = round(umbral_wm2, 2)
    return tabla


# ══════════════════════════════════════════════════════════════════════════════
# INFORME WORD
# ══════════════════════════════════════════════════════════════════════════════

def paso7_informe(df, df_filtrado, tabla_std, tabla_cv, tabla_fc, tabla_disp, log):
    paso(7, "Generación de informe Word")
    try:
        import docx
        from docx import Document
        from docx.shared import Inches, Pt, RGBColor
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        from docx.enum.table import WD_TABLE_ALIGNMENT
        from docx.oxml.ns import qn
        from docx.oxml import OxmlElement
    except ImportError:
        print("  python-docx no instalado. Saltando informe.")
        return

    doc = Document()

    # Estilos base
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(11)

    def heading(text, level=1):
        h = doc.add_heading(text, level=level)
        h.style.font.name = "Calibri"
        return h

    def para(text, bold=False, italic=False, size=11):
        p = doc.add_paragraph()
        run = p.add_run(text)
        run.bold = bold
        run.italic = italic
        run.font.size = Pt(size)
        run.font.name = "Calibri"
        return p

    def insertar_imagen(nombre_archivo, ancho=6.0):
        ruta = RESULTADOS_DIR / nombre_archivo
        if ruta.exists():
            doc.add_picture(str(ruta), width=Inches(ancho))
            last = doc.paragraphs[-1]
            last.alignment = WD_ALIGN_PARAGRAPH.CENTER

    def tabla_word(df_tabla, encabezado=True):
        filas_n = len(df_tabla) + (1 if encabezado else 0)
        t = doc.add_table(rows=filas_n, cols=len(df_tabla.columns))
        t.style = "Table Grid"
        if encabezado:
            for j, col in enumerate(df_tabla.columns):
                cell = t.rows[0].cells[j]
                cell.text = str(col)
                cell.paragraphs[0].runs[0].bold = True
                cell.paragraphs[0].runs[0].font.size = Pt(9)
        for i, row in df_tabla.iterrows():
            row_idx = i + (1 if encabezado else 0)
            for j, val in enumerate(row):
                cell = t.rows[row_idx].cells[j]
                cell.text = str(val) if pd.notna(val) else "—"
                cell.paragraphs[0].runs[0].font.size = Pt(9)
        doc.add_paragraph()

    # ── Portada ───────────────────────────────────────────────────────────────
    doc.add_heading("Informe de Validación de Fotoceldas de Referencia", 0)
    para(f"Fecha de medición: {log.get('fecha_medicion', FECHA_MEDICION)}")
    para(f"Fecha del informe: {datetime.now().strftime('%Y-%m-%d')}")
    para(f"Zona horaria: {ZONA_HORARIA}")
    doc.add_page_break()

    # ── 1. Descripción general ────────────────────────────────────────────────
    heading("1. Descripción general")
    para(
        "En este informe se presenta la revisión de las Fotoceldas de Referencia (RC) "
        "evaluadas durante el proceso de validación. Las fotoceldas fueron puestas a prueba "
        "durante un día soleado con mediciones a 1 segundo de resolución, promediadas cada "
        "5 segundos. Se analizaron la desviación estándar de las mediciones y la dispersión "
        "de los datos entre fotoceldas, utilizando una referencia (FCREF) como patrón de comparación."
    )
    para(
        "El procedimiento consistió en: (1) limpieza de datos mediante un análisis de "
        "nubosidad basado en irradiancia teórica calculada con pvlib, (2) análisis estadístico "
        "de desviación estándar y coeficiente de variación, y (3) análisis de dispersión "
        "entre sensores con respecto a la referencia."
    )
    para(f"Total de registros cargados: {log.get('n_total', '—')}")
    para(f"Registros cielo despejado:   {log.get('n_clearsky', '—')} "
         f"({log.get('pct_clearsky', 0):.1f} %)")

    # ── 2. Metodología ────────────────────────────────────────────────────────
    heading("2. Metodología")

    heading("2.1 Cálculo de GHI teórica", level=2)
    para(
        "Se utilizó la librería pvlib con el modelo de cielo despejado Ineichen para calcular "
        f"la Irradiancia Global Horizontal (GHI) esperada el día {FECHA_MEDICION}, "
        "con las coordenadas del sitio: Latitud −23.70°, Longitud −70.42°, Altitud 50 m, "
        f"Zona horaria {ZONA_HORARIA}."
    )

    heading("2.2 Filtro de nubosidad", level=2)
    para(
        "Se aplicó un filtro de doble criterio para retener solo los instantes de cielo despejado:"
    )
    para("Criterio 1 — Índice de claridad (kt): se acepta un instante si 0.90 ≤ kt ≤ 1.10, "
         "donde kt = medida / GHI_clearsky. Aplica cuando GHI teórica > 50 W/m².", italic=True)
    para("Criterio 2 — Variabilidad en ventana deslizante: se acepta si el coeficiente de "
         "variación en una ventana de 5 minutos es ≤ 0.03 (3%). Este criterio solo se aplica "
         "cuando la GHI teórica supera los 300 W/m².", italic=True)

    heading("2.3 Análisis de dispersión", level=2)
    para(
        "Para cada sensor se calcularon las siguientes métricas respecto a FCREF: "
        "Bias (sesgo sistemático), desviación estándar de las diferencias, RMSE, "
        "correlación de Pearson y porcentaje de valores atípicos según criterio del fabricante "
        f"(umbral: ±{UMBRAL_OUTLIER_PCT}% de la media de FCREF = "
        f"±{log.get('umbral_wm2', '—')} W/m²)."
    )

    heading("2.4 Criterio de clasificación", level=2)
    clasif_df = pd.DataFrame([
        {"Condición": "Media sensor < 20% de FCREF",       "Clasificación": "⚠ Falla total"},
        {"Condición": f"RMSE% > {UMBRAL_RMSE_PCT}%",       "Clasificación": "⚠ Falla parcial / alta dispersión"},
        {"Condición": f"Outliers% > {UMBRAL_OUTLIERS_FALLA_PCT}% (bias ≥ 0)", "Clasificación": "↑ Falla por sobreestimación"},
        {"Condición": f"Outliers% > {UMBRAL_OUTLIERS_FALLA_PCT}% (bias < 0)", "Clasificación": "↓ Falla por subestimación"},
        {"Condición": f"Bias% > +{UMBRAL_BIAS_PCT}%",      "Clasificación": "↑ Sobreestimación sistemática"},
        {"Condición": f"Bias% < −{UMBRAL_BIAS_PCT}%",      "Clasificación": "↓ Subestimación sistemática"},
        {"Condición": "Ninguna de las anteriores",          "Clasificación": "✓ Normal"},
    ])
    tabla_word(clasif_df)

    # ── 3. Resultados ─────────────────────────────────────────────────────────
    heading("3. Resultados")

    heading("3.1 Irradiancia medida — todos los datos", level=2)
    para("La siguiente figura muestra la irradiancia promedio registrada por todos los sensores "
         "durante el período de medición completo.")
    insertar_imagen("grafico_avg.png", ancho=6.2)
    para("Figura 1. Irradiancia promedio (_Avg) de todos los sensores.", italic=True)

    heading("3.2 Desviación estándar", level=2)
    insertar_imagen("grafico_std.png", ancho=6.2)
    para("Figura 2. Desviación estándar (_Std) por sensor.", italic=True)
    para("Tabla 1. Distribución de la desviación estándar por sensor.")
    tabla_word(tabla_std[["Sensor", "Std_mín", "Std_max", "Std_media", "Std_mediana", "Std_P95"]]
               .round(3))

    heading("3.3 Datos filtrados (cielo despejado)", level=2)
    insertar_imagen("grafico_fc_filtrados.png", ancho=6.2)
    para("Figura 3. Series temporales de irradiancia de los sensores en condiciones de cielo despejado.", italic=True)
    para("Tabla 2. Estadísticos descriptivos de los sensores — datos filtrados.")
    tabla_word(tabla_fc)

    heading("3.4 Análisis de dispersión vs FCREF", level=2)
    para("Tabla 3. Métricas de dispersión por sensor respecto a FCREF (datos filtrados).")
    tabla_word(tabla_disp)
    doc.add_paragraph()

    insertar_imagen("boxplot_diferencias.png", ancho=6.2)
    para("Figura 4. Boxplot de diferencias (sensor − FCREF) para todos los sensores. "
         "Las líneas rojas punteadas indican el umbral del ±4% del fabricante.", italic=True)

    insertar_imagen("boxplot_diferencias_sin_falla.png", ancho=6.2)
    para("Figura 5. Boxplot de diferencias excluyendo 1RC608 (falla total). "
         "B= indica el bias promedio de cada sensor.", italic=True)

    insertar_imagen("boxplot_valores_absolutos.png", ancho=6.2)
    para("Figura 6. Distribución de valores absolutos de irradiancia por sensor.", italic=True)

    # ── 4. Conclusiones ───────────────────────────────────────────────────────
    heading("4. Conclusiones")

    fallas = tabla_disp[tabla_disp["Clasificación"] != "✓ Normal"]
    normales = tabla_disp[tabla_disp["Clasificación"] == "✓ Normal"]

    para(
        f"Del total de {len(tabla_disp) - 1} sensores evaluados (excluida la referencia FCREF), "
        f"{len(normales) - 1} presentaron comportamiento normal según los criterios de clasificación "
        f"aplicados, y {len(fallas)} presentaron algún tipo de anomalía:"
    )
    for _, r in fallas.iterrows():
        para(f"  • {r['Sensor']}: {r['Clasificación']} "
             f"(Bias={r['Bias_%']:+.2f}%, RMSE={r['RMSE_%']:.2f}%, "
             f"Outliers={r['Outliers_%']:.1f}%)", italic=True)

    para(
        "Los sensores con mejor desempeño, con bias inferior al 1% y sin valores atípicos según "
        "el criterio del fabricante, fueron: " +
        ", ".join(normales[normales["Bias_%"].abs() < 1.0]["Sensor"].tolist()) + "."
    )
    para(
        "Se recomienda mantener la frecuencia de muestreo de 5 segundos en futuras campañas de "
        "validación, ya que permite distinguir perturbaciones puntuales (sombreamiento por aves "
        "o transeúntes) de fallas reales del sensor."
    )

    # Guardar
    out_docx = RESULTADOS_DIR / f"informe_validacion_{FECHA_MEDICION}.docx"
    doc.save(out_docx)
    print(f"  Guardado: {out_docx.name}")


# ══════════════════════════════════════════════════════════════════════════════
# MAIN
# ══════════════════════════════════════════════════════════════════════════════

def main():
    log = {}
    print("\n" + "█" * 70)
    print("  PIPELINE DE VALIDACIÓN DE FOTOCELDAS DE REFERENCIA")
    print("█" * 70)
    t0 = datetime.now()

    try:
        df            = paso1_cargar(log)
        paso2_graficos_exploratorios(df)
        tabla_std, tabla_cv = paso3_analisis_std_cv(df)
        df_filtrado   = paso4_filtro_nubosidad(df, log)
        tabla_fc      = paso5_grafico_filtrado(df_filtrado)
        tabla_disp    = paso6_dispersion(df_filtrado, log)
        paso7_informe(df, df_filtrado, tabla_std, tabla_cv, tabla_fc, tabla_disp, log)
    except Exception:
        print("\n⚠  Error en el pipeline:")
        traceback.print_exc()
        sys.exit(1)

    elapsed = (datetime.now() - t0).total_seconds()
    print(f"\n{'█'*70}")
    print(f"  Pipeline completado en {elapsed:.1f} s")
    print(f"  Resultados en: {RESULTADOS_DIR}")
    print(f"{'█'*70}\n")


if __name__ == "__main__":
    main()
