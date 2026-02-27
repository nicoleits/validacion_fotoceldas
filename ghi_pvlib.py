"""
Cálculo de GHI (irradiancia global horizontal) con pvlib para el día medido.
Genera la serie de clear-sky GHI para 24-02-2026 y la guarda en resultados/.
"""
import pandas as pd
from pathlib import Path
from pvlib import location as pvlib_location

RESULTADOS_DIR = Path(__file__).resolve().parent / "resultados"
RESULTADOS_DIR.mkdir(exist_ok=True)

# Fecha del día medido
FECHA_MEDICION = "2026-02-24"

# Ubicación del sitio de medición — Chile
LATITUD = -23.70486876161704
LONGITUD = -70.42303787395285
ALTITUD_M = 50
ZONA_HORARIA = "America/Santiago"
# Si True, los timestamps del dat/CSV del logger se interpretan como UTC y se convierten a hora local
MEDIDA_EN_UTC = False
# Desfase en horas: se SUMA a la hora del logger para obtener la hora solar real (0.75 = 45 min, logger atrasado)
DESFASE_HORAS_MEDIDA = 0.75


def calcular_ghi_clearsky(
    fecha: str,
    lat: float = LATITUD,
    lon: float = LONGITUD,
    altitud_m: float = ALTITUD_M,
    tz: str = ZONA_HORARIA,
    freq: str = "5min",
) -> pd.DataFrame:
    """
    Calcula GHI clear-sky (modelo Ineichen) para el día dado.
    Retorna DataFrame con TIMESTAMP, ghi, dni, dhi (W/m²).
    """
    location = pvlib_location.Location(
        latitude=lat,
        longitude=lon,
        tz=tz,
        altitude=altitud_m,
        name="Sitio",
    )
    times = pd.date_range(
        start=f"{fecha} 00:00:00",
        end=f"{fecha} 23:59:59",
        freq=freq,
        tz=tz,
    )
    clearsky = location.get_clearsky(times, model="ineichen")
    result = clearsky[["ghi", "dni", "dhi"]].copy()
    result = result.rename(columns={"ghi": "GHI_W/m2", "dni": "DNI_W/m2", "dhi": "DHI_W/m2"})
    result.index.name = "TIMESTAMP"
    result = result.reset_index()
    return result


def main():
    df_ghi = calcular_ghi_clearsky(FECHA_MEDICION)
    out = RESULTADOS_DIR / f"ghi_clearsky_{FECHA_MEDICION.replace('-', '')}.csv"
    df_ghi.to_csv(out, index=False)
    print(f"GHI clear-sky (pvlib, modelo Ineichen) para {FECHA_MEDICION}")
    print(f"Ubicación: lat={LATITUD}, lon={LONGITUD}, alt={ALTITUD_M} m, tz={ZONA_HORARIA}")
    print(f"Registros: {len(df_ghi)} (frecuencia 5 min)")
    print(f"GHI máxima: {df_ghi['GHI_W/m2'].max():.1f} W/m²")
    print(f"Guardado: {out}")
    print()
    print(df_ghi.head(10).to_string(index=False))
    print("...")
    print(df_ghi.tail(5).to_string(index=False))


if __name__ == "__main__":
    main()
