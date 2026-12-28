"""Precio medio semanal de gasolina 95 y diésel en cada país de la UE, con impuestos, en €/L.
Fuente: Weekly Oil Bulletin, Comisión Europea (se puede reutilizar citándola).
Uso: python3 medias.py medias.json   (o medias.py medias.json boletin.xlsx, para probar)"""
import datetime, io, json, re, sys, urllib.request
import openpyxl

URL = "https://energy.ec.europa.eu/document/download/264c2d0f-f161-4ea3-a777-78faae59bea0_en"
PAISES = {"austria": "AT", "belgium": "BE", "bulgaria": "BG", "croatia": "HR", "cyprus": "CY", "czechia": "CZ", "czechrepublic": "CZ",
          "denmark": "DK", "estonia": "EE", "finland": "FI", "france": "FR", "germany": "DE", "greece": "GR", "hungary": "HU",
          "ireland": "IE", "italy": "IT", "latvia": "LV", "lithuania": "LT", "luxembourg": "LU", "malta": "MT", "netherlands": "NL",
          "thenetherlands": "NL", "poland": "PL", "portugal": "PT", "romania": "RO", "slovakia": "SK", "slovenia": "SI", "spain": "ES",
          "sweden": "SE"}

def norm(v):
    return re.sub(r"[^a-z0-9]", "", str(v or "").lower())

def numero(v):
    if isinstance(v, str):  # "1.649,00" o "1,649.00"
        v = re.sub(r"[.,](?=\d{3}\b)", "", v.strip()).replace(",", ".")
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    v = v / 1000 if v > 100 else v  # viene por 1.000 litros
    return round(v, 3) if 0.5 < v < 4 else None

def leer(datos):
    for hoja in openpyxl.load_workbook(io.BytesIO(datos), data_only=True):
        filas = list(hoja.iter_rows(values_only=True))
        g95 = diesel = fecha = None
        out = {}
        for fila in filas:
            for i, v in enumerate(fila):
                n = norm(v)
                if g95 is None and "eurosuper95" in n: g95 = i
                if diesel is None and ("gasoilautomobile" in n or "automotivegasoil" in n or "diesel" in n): diesel = i
                if isinstance(v, str) and re.fullmatch(r"\d{4}-\d\d-\d\d", v.strip()): v = datetime.datetime.fromisoformat(v.strip())
                if isinstance(v, datetime.datetime) and (fecha is None or v > fecha): fecha = v
            pais = next((PAISES[norm(v)] for v in fila[:3] if norm(v) in PAISES), None)
            if pais and g95 is not None and diesel is not None:
                p = {"G95": numero(fila[g95]), "DIESEL": numero(fila[diesel])}
                out[pais] = {k: v for k, v in p.items() if v}
        if len(out) >= 20 and fecha:
            return fecha, out
        print(hoja.title, fecha, g95, diesel, len(out), *filas[:12], sep="\n")  # para ver qué ha cambiado
    raise SystemExit("El boletín ha cambiado de formato")

if len(sys.argv) > 2:
    datos = open(sys.argv[2], "rb").read()
else:
    req = urllib.request.Request(URL, headers={"User-Agent": "MotoRutas (github.com/ruben120395-alt)"})
    datos = urllib.request.urlopen(req, timeout=60).read()
fecha, paises = leer(datos)
# Mejor no publicar nada que comparar con precios viejos (en Navidad y verano se saltan alguna semana)
if (datetime.datetime.now() - fecha).days > 35:
    raise SystemExit(f"Boletín viejo: {fecha:%Y-%m-%d}")
json.dump({"fecha": f"{fecha:%Y-%m-%d}", "paises": paises}, open(sys.argv[1], "w"))
print(f"{fecha:%Y-%m-%d}", len(paises), "países", {k: paises.get(k) for k in ("ES", "FR", "AT", "SI", "IT", "DE")})
