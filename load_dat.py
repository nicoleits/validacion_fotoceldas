"""
Carga archivos .dat en formato TOA5 (CR1000X) a un DataFrame de pandas.
Las columnas de FC12-FC15 se eliminan en la carga por ser sensores inoperativos.
"""
import pandas as pd
from pathlib import Path

# Ruta al archivo
DAT_DIR = Path(__file__).resolve().parent / "datos"
DAT_FILE = DAT_DIR / "20260225_CR1000X_Validacion_Fallas.dat"

# Sensores descartados: se eliminan todas sus columnas al cargar
SENSORES_DESCARTADOS = {"FC12", "FC13", "FC14", "FC15"}


def load_dat(filepath: Path | str) -> pd.DataFrame:
    """
    Lee un .dat TOA5 (Campbell CR1000X).
    - Línea 0: metadatos
    - Línea 1: nombres de columnas
    - Líneas 2-3: unidades / tipo de estadístico (se omiten)
    - Línea 4+: datos

    Las columnas correspondientes a SENSORES_DESCARTADOS se eliminan
    automáticamente antes de devolver el DataFrame.
    """
    filepath = Path(filepath)
    df = pd.read_csv(
        filepath,
        skiprows=[0, 2, 3],  # omitir metadatos, unidades y fila Avg/Max/Min/Std
        header=0,
        parse_dates=["TIMESTAMP"],
        na_values=["NAN", "NaN", ""],
    )
    # Eliminar columnas de sensores descartados (cualquier sufijo: _Avg, _Max, _Min, _Std)
    cols_descartar = [
        c for c in df.columns
        if any(f"_{s}_" in c or c.startswith(f"R_{s}_") for s in SENSORES_DESCARTADOS)
    ]
    df.drop(columns=cols_descartar, inplace=True)
    return df


if __name__ == "__main__":
    df = load_dat(DAT_FILE)
    print("DataFrame cargado:")
    print(df.shape)
    print()
    print(df.dtypes.head(10))
    print()
    print(df.head())

    # Guardar CSV en resultados/
    resultados_dir = Path(__file__).resolve().parent / "resultados"
    resultados_dir.mkdir(exist_ok=True)
    csv_path = resultados_dir / "datos_cargados.csv"
    df.to_csv(csv_path, index=False)
    print(f"\nGuardado: {csv_path}")
