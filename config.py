"""
Configuración central del proyecto: nombres reales de los sensores.
Importar NOMBRE_SENSOR y usar label_sensor() en todos los scripts.
"""

# Mapeo FC-code → nombre real del instrumento
NOMBRE_SENSOR: dict[str, str] = {
    "FCREF": "FCREF",
    "FC1":   "1RC111",
    "FC2":   "1RC117",
    "FC3":   "1RC118",
    "FC4":   "1RC602",
    "FC5":   "1RC603",   # descartado (NaN)
    "FC6":   "1RC608",
    "FC7":   "1RC609",
    "FC8":   "1RC612",
    "FC9":   "2RC401",
    "FC10":  "2RC702",
    "FC11":  "1RC410",
    "FC12":  "FC12",
    "FC13":  "FC13",
    "FC14":  "FC14",
    "FC15":  "FC15",
}


def label_sensor(fc_code: str) -> str:
    """Devuelve el nombre real a partir del código FC (ej. 'FC1' → '1RC111')."""
    return NOMBRE_SENSOR.get(fc_code, fc_code)


def label_col(col_name: str) -> str:
    """
    Convierte un nombre de columna del DataFrame (ej. 'R_FC1_Avg') al nombre
    real del sensor (ej. '1RC111').
    """
    fc = col_name.replace("R_", "").replace("_Avg", "").replace("_Max", "").replace("_Min", "").replace("_Std", "")
    return label_sensor(fc)
