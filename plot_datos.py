"""
Gráficos de validación de fallas: Avg, Max/Min y Std.
Genera un archivo PNG por cada tipo de gráfico y además el combinado.
"""
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from pathlib import Path

from load_dat import load_dat, DAT_FILE
from config import label_col

# Cargar datos
df = load_dat(DAT_FILE)
t = df["TIMESTAMP"]

# Columnas por sufijo
cols_avg = [c for c in df.columns if c.endswith("_Avg")]
cols_max = [c for c in df.columns if c.endswith("_Max")]
cols_min = [c for c in df.columns if c.endswith("_Min")]
cols_std = [c for c in df.columns if c.endswith("_Std")]

resultados_dir = Path(__file__).resolve().parent / "resultados"
resultados_dir.mkdir(exist_ok=True)


def short_label(name: str) -> str:
    return label_col(name)


def fmt_ax(ax, xlabel=False):
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%m-%d %H:%M"))
    ax.xaxis.set_major_locator(mdates.AutoDateLocator())
    if xlabel:
        ax.set_xlabel("Fecha / hora")
        plt.setp(ax.get_xticklabels(), rotation=25, ha="right")
    else:
        plt.setp(ax.get_xticklabels(), visible=False)
    ax.grid(True, alpha=0.3)


# ── 1. Gráfico _Avg ───────────────────────────────────────────────────────────
fig, ax = plt.subplots(figsize=(12, 5))
for col in cols_avg:
    ax.plot(t, df[col], label=short_label(col), alpha=0.8)
ax.set_ylabel("Irradiancia (W/m²)")
ax.set_title("Irradiancia promedio Fotoceldas de Referencia")
ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1), ncol=1, fontsize=9, borderaxespad=0)
fmt_ax(ax, xlabel=True)
plt.tight_layout()
out_avg = resultados_dir / "grafico_avg.png"
plt.savefig(out_avg, dpi=300, bbox_inches="tight")
plt.close()
print(f"Guardado: {out_avg}")

# ── 2. Gráfico _Max / _Min ────────────────────────────────────────────────────
fig, ax = plt.subplots(figsize=(12, 5))
for col in cols_max:
    ax.plot(t, df[col], label=short_label(col) + " Max", alpha=0.8, linestyle="-")
for col in cols_min:
    ax.plot(t, df[col], label=short_label(col) + " Min", alpha=0.8, linestyle="--")
ax.set_ylabel("W/m²")
ax.set_title("Máximo y Mínimo (_Max / _Min) — CR1000X")
ax.legend(loc="upper right", ncol=4, fontsize=7)
fmt_ax(ax, xlabel=True)
plt.tight_layout()
out_maxmin = resultados_dir / "grafico_max_min.png"
plt.savefig(out_maxmin, dpi=150, bbox_inches="tight")
plt.close()
print(f"Guardado: {out_maxmin}")

# ── 3. Gráfico _Std ───────────────────────────────────────────────────────────
fig, ax = plt.subplots(figsize=(12, 5))
for col in cols_std:
    ax.plot(t, df[col], label=short_label(col), alpha=0.8)
ax.set_ylabel("Irradiancia (W/m²)")
ax.set_title("Desviación estándar Fotoceldas de Referencia")
ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1), ncol=1, fontsize=9, borderaxespad=0)
fmt_ax(ax, xlabel=True)
plt.tight_layout()
out_std = resultados_dir / "grafico_std.png"
plt.savefig(out_std, dpi=150, bbox_inches="tight")
plt.close()
print(f"Guardado: {out_std}")

# ── 4. Combinado (original) ───────────────────────────────────────────────────
fig, axes = plt.subplots(3, 1, figsize=(12, 10), sharex=True)
fig.suptitle("Validación fallas — CR1000X", fontsize=14)

ax1 = axes[0]
for col in cols_avg:
    ax1.plot(t, df[col], label=short_label(col), alpha=0.8)
ax1.set_ylabel("W/m²")
ax1.set_title("Promedio (_Avg)")
ax1.legend(loc="upper right", ncol=4, fontsize=8)
ax1.grid(True, alpha=0.3)

ax2 = axes[1]
for col in cols_max:
    ax2.plot(t, df[col], label=short_label(col) + " Max", alpha=0.8, linestyle="-")
for col in cols_min:
    ax2.plot(t, df[col], label=short_label(col) + " Min", alpha=0.8, linestyle="--")
ax2.set_ylabel("W/m²")
ax2.set_title("Máximo y Mínimo (_Max / _Min)")
ax2.legend(loc="upper right", ncol=4, fontsize=7)
ax2.grid(True, alpha=0.3)

ax3 = axes[2]
for col in cols_std:
    ax3.plot(t, df[col], label=short_label(col), alpha=0.8)
ax3.set_ylabel("W/m²")
ax3.set_xlabel("Fecha / hora")
ax3.set_title("Desv. estándar (_Std)")
ax3.legend(loc="upper right", ncol=4, fontsize=8)
ax3.grid(True, alpha=0.3)

for ax in axes:
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%m-%d %H:%M"))
    ax.xaxis.set_major_locator(mdates.AutoDateLocator())
plt.xticks(rotation=25)
plt.tight_layout()
out_combined = resultados_dir / "graficos_validacion_fallas.png"
plt.savefig(out_combined, dpi=150, bbox_inches="tight")
plt.close()
print(f"Guardado: {out_combined}")
