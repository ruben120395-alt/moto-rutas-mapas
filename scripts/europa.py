"""Precios de gasolineras fuera de España, en el mismo JSON que la API del Ministerio (ListaEESSPrecio).
Precios siempre en euros por litro (Noruega se convierte con el cambio del BCE).
Uso: python3 europa.py europa.json"""
import csv, io, json, sys, urllib.request, zipfile, xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

def get(url, timeout=180):
    req = urllib.request.Request(url, headers={"User-Agent": "MotoRutas (github.com/ruben120395-alt)"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()

def p(v):
    return f"{v:.3f}".replace(".", ",")

def c(v):
    return f"{v:.6f}".replace(".", ",")

def estacion(pais, id_, lat, lon, nombre, direccion, ciudad, g95=None, g98=None, diesel=None):
    e = {"IDEESS": f"{pais}{id_}", "Pais": pais, "Latitud": c(lat), "Longitud (WGS84)": c(lon),
         "Rótulo": nombre or "", "Dirección": direccion or "", "Municipio": ciudad or ""}
    if g95: e["Precio Gasolina 95 E5"] = p(g95)
    if g98: e["Precio Gasolina 98 E5"] = p(g98)
    if diesel: e["Precio Gasoleo A"] = p(diesel)
    return e

def francia():
    z = zipfile.ZipFile(io.BytesIO(get("https://donnees.roulez-eco.fr/opendata/instantane")))
    root = ET.fromstring(z.read(z.namelist()[0]))
    out = []
    for pdv in root.iter("pdv"):
        try:
            lat, lon = float(pdv.get("latitude")) / 100000, float(pdv.get("longitude")) / 100000
        except (TypeError, ValueError):
            continue
        pr = {x.get("nom"): float(x.get("valeur")) for x in pdv.iter("prix") if x.get("valeur")}
        g95 = pr.get("SP95") or pr.get("E10")  # en Francia la 95 suele venderse como E10
        if g95 or pr.get("SP98") or pr.get("Gazole"):
            out.append(estacion("FR", pdv.get("id"), lat, lon, "", pdv.findtext("adresse", "").strip(),
                                pdv.findtext("ville", "").strip(), g95, pr.get("SP98"), pr.get("Gazole")))
    return out

def italia():
    def filas(url):
        txt = get(url).decode("utf-8", errors="replace").splitlines()
        return list(csv.DictReader(txt[1:], delimiter="|"))  # la primera línea es "Estrazione del …"
    precios = {}
    for f in filas("https://www.mimit.gov.it/images/exportCSV/prezzo_alle_8.csv"):
        try:
            v = float(f["prezzo"])
        except (KeyError, ValueError):
            continue
        d = (f.get("descCarburante") or "").lower()
        tipo = "diesel" if d.startswith("gasolio") else "g98" if "98" in d else "g95" if d.startswith("benzina") else None
        if tipo:
            k = (f["idImpianto"], tipo)
            precios[k] = min(v, precios.get(k, v))  # el más barato: autoservicio
    out = []
    for f in filas("https://www.mimit.gov.it/images/exportCSV/anagrafica_impianti_attivi.csv"):
        try:
            lat, lon = float(f["Latitudine"]), float(f["Longitudine"])
        except (KeyError, ValueError, TypeError):
            continue
        i = f["idImpianto"]
        g95, g98, di = precios.get((i, "g95")), precios.get((i, "g98")), precios.get((i, "diesel"))
        if g95 or g98 or di:
            out.append(estacion("IT", i, lat, lon, f.get("Bandiera", ""), (f.get("Indirizzo") or "").strip(),
                                f.get("Comune", ""), g95, g98, di))
    return out

def noruega():
    eur = a_euros("NOK", 0.085)
    base = "https://drivstoffpriser.github.io/Drivstoffpriser-App/data/"
    st = {s["id"]: s for s in json.loads(get(base + "stations.json"))["stations"]}
    limite = datetime.now(timezone.utc) - timedelta(days=30)  # precios de usuarios: solo los recientes
    pr = {}
    for x in json.loads(get(base + "prices.json"))["prices"]:
        try:
            t = datetime.fromisoformat(x["updatedAt"]).replace(tzinfo=timezone.utc)
        except (KeyError, ValueError):
            continue
        if t >= limite:
            pr.setdefault(x["stationId"], {})[x["fuelType"]] = x["price"] * eur
    out = []
    for sid, f in pr.items():
        s = st.get(sid)
        if s:
            out.append(estacion("NO", sid, s["latitude"], s["longitude"], s.get("brand") or s.get("name"),
                                s.get("address"), s.get("city"), f.get("petrol95"), f.get("petrol98"), f.get("diesel")))
    return out

def a_euros(moneda, defecto):
    try:
        return json.loads(get(f"https://api.frankfurter.app/latest?from={moneda}&to=EUR"))["rates"]["EUR"]
    except Exception:
        return defecto  # cambio aproximado si el BCE no responde

def dinamarca():
    # Solo la cadena OK: API pública sin clave (precios en coronas danesas)
    eur = a_euros("DKK", 0.134)
    out = []
    for e in json.loads(get("https://mobility-prices.ok.dk/api/v1/fuel-prices"))["items"]:
        co = e.get("coordinates") or {}
        try:
            lat, lon = float(co["latitude"]), float(co["longitude"])
        except (KeyError, TypeError, ValueError):
            continue
        g95 = g98 = di = None
        for x in e.get("prices") or []:
            n, v = (x.get("product_name") or "").lower(), x.get("price")
            if not v:
                continue
            if "diesel" in n:
                di = v * eur
            elif "98" in n:
                g98 = v * eur
            elif "95" in n:
                g95 = v * eur
        if g95 or g98 or di:
            out.append(estacion("DK", e.get("facility_number"), lat, lon, "OK",
                                f"{e.get('street', '')} {e.get('house_number', '')}".strip(), e.get("city"), g95, g98, di))
    return out

if __name__ == "__main__":
    lista, resumen = [], {}
    for nombre, fn in (("Francia", francia), ("Italia", italia), ("Noruega", noruega), ("Dinamarca", dinamarca)):
        try:
            r = fn()
            lista += r
            resumen[nombre] = len(r)
        except Exception as e:  # un país caído no impide publicar los demás
            resumen[nombre] = f"ERROR {e}"
    print(json.dumps(resumen, ensure_ascii=False))
    assert len(lista) > 15000, "Muy pocas gasolineras: no se publica"
    json.dump({"ListaEESSPrecio": lista, "Resumen": resumen}, open(sys.argv[1], "w", encoding="utf-8"), ensure_ascii=False)
