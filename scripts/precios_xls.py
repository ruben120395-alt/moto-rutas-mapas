"""Convierte el Excel oficial del Geoportal de Gasolineras al mismo JSON que da la API REST del Ministerio.
Uso: python3 precios_xls.py preciosEESS_es.xls gasolineras.json"""
import json, sys, unicodedata, re
import pandas as pd

def norm(s):
    s = unicodedata.normalize("NFD", str(s))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]", "", s.lower())

def leer(path):
    try:
        raw = pd.read_excel(path, header=None, dtype=str)
    except Exception:
        raw = pd.read_html(path, header=None)[0].astype(str)  # a veces el .xls es una tabla HTML
    # La cabecera es la primera fila que contiene "Latitud"
    for i in range(min(20, len(raw))):
        if any(norm(v) == "latitud" for v in raw.iloc[i].tolist()):
            df = raw.iloc[i + 1:].copy()
            df.columns = [norm(c) for c in raw.iloc[i].tolist()]
            return df
    raise SystemExit("No encuentro la fila de cabecera con 'Latitud'")

# Columnas del Excel (normalizadas) -> nombre en el JSON de la API
CAMPOS = {
    "latitud": "Latitud", "longitud": "Longitud (WGS84)", "rotulo": "Rótulo", "direccion": "Dirección",
    "municipio": "Municipio", "horario": "Horario",
    "preciogasolina95e5": "Precio Gasolina 95 E5", "preciogasolina98e5": "Precio Gasolina 98 E5",
    "preciogasoleoa": "Precio Gasoleo A",
}

def numero(v, dec=3):
    v = str(v).strip().replace(",", ".")
    try:
        return f"{float(v):.{dec}f}".replace(".", ",")
    except ValueError:
        return ""

df = leer(sys.argv[1])
lista = []
for n, fila in enumerate(df.to_dict("records")):
    e = {"IDEESS": f"xls{n}"}
    for col, nombre in CAMPOS.items():
        v = fila.get(col)
        if v is None or str(v) == "nan":
            continue
        if col.startswith("precio"):
            e[nombre] = numero(v)
        elif col in ("latitud", "longitud"):
            e[nombre] = numero(v, 6)  # 3 decimales serían ~100 m de error
        else:
            e[nombre] = str(v)
    if e.get("Latitud") and e.get("Longitud (WGS84)"):
        lista.append(e)
assert len(lista) > 5000, f"Solo {len(lista)} gasolineras: el Excel ha cambiado de formato"
json.dump({"Fecha": "", "ListaEESSPrecio": lista, "ResultadoConsulta": "OK"},
          open(sys.argv[2], "w", encoding="utf-8"), ensure_ascii=False)
print(len(lista), "gasolineras desde el Excel")
