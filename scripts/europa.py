"""Precios de gasolineras fuera de España, en el mismo JSON que la API del Ministerio (ListaEESSPrecio).
Precios siempre en euros por litro (Noruega se convierte con el cambio del BCE).
Uso: python3 europa.py europa.json"""
import csv, gzip, io, json, os, sys, urllib.request, zipfile, xml.etree.ElementTree as ET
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
    g95, g98, diesel = (v if v and 0.5 < v < 5 else None for v in (g95, g98, diesel))  # Eslovenia pone 0,001 si no hay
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
    # Cada cadena publica sus precios por ley, en coronas. Sin clave: OK, Shell, OIL!, Q8 y F24.
    # Circle K/INGO, Go'on y Uno-X piden autorización: no están
    eur = a_euros("DKK", 0.134)
    out, fallos = [], []
    for cadena in (dk_ok, dk_shell, dk_oil, dk_q8):
        try:
            out += cadena(eur)
        except Exception as e:
            fallos.append(f"{cadena.__name__}: {e}")
    if fallos:
        print("Dinamarca:", fallos)
    return out

def dk_shell(eur):
    out = []
    for e in json.loads(get("https://shellpumpepriser.geoapp.me/v1/prices")):
        pr = {}
        for x in e["prices"]:
            k = "diesel" if "diesel" in x["fuelType"].lower() else {"95": "g95", "98": "g98"}.get(x["octane"])
            if k and x["price"]:
                v = float(x["price"]) * eur
                pr[k] = min(v, pr.get(k, v))
        co = e.get("coordinates") or {}
        if pr and co.get("latitude"):
            out.append(estacion("DK", e["stationId"], float(co["latitude"]), float(co["longitude"]), "Shell",
                                " ".join(filter(None, (e["street"], e["houseNumber"]))), e["city"], **pr))
    return out

def dk_oil(eur):
    st = {}
    for tipo, k in (("95E10", "g95"), ("DieselB7", "diesel")):
        for e in json.loads(get(f"https://apim-fuel-prices-prod.azure-api.net/Oil-FuelPrices/prices?fuelType={tipo}&limit=1000")):
            if e.get(tipo) and e.get("gps"):
                st.setdefault(e["station_id"], (e, {}))[1][k] = e[tipo] * eur
    out = []
    for i, (e, pr) in st.items():
        try:
            lat, lon = (float(x.split()[0]) for x in e["gps"].split(","))
        except (ValueError, IndexError):
            continue
        out.append(estacion("DK", f"oil{i}", lat, lon, "OIL!", e["address"], "", **pr))
    return out

def dk_q8(eur):
    # No da coordenadas: están en dk_q8.json, sacadas de la dirección con OpenStreetMap (Nominatim)
    sitios = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "dk_q8.json"), encoding="utf-8"))
    out = []
    for e in json.loads(get("https://beta.q8.dk/Station/GetStationPrices?page=1&pageSize=2000"))["data"]["stationsPrices"]:
        x = {p["productName"]: p["price"] * eur for p in e["products"] if p.get("price")}
        at = sitios.get(e["address"])
        if at:
            out.append(estacion("DK", f"q8{e['stationId']}", at[0], at[1], e["stationName"], e["address"].removesuffix(" Danmark"), "",
                                g95=x.get("GoEasy 95 E10") or x.get("GoEasy 95 Extra E5"), diesel=x.get("GoEasy Diesel")))
    return out

def eslovenia():
    base = "https://goriva.si/api/v1/"
    marcas = {m["pk"]: m["name"].split(",")[0] for m in json.loads(get(base + "franchise/?format=json"))}
    out, url = [], base + "search/?format=json"
    while url:
        d = json.loads(get(url))
        for e in d["results"]:
            pr = e["prices"]
            if e.get("lat") and e.get("lng"):
                out.append(estacion("SI", e["pk"], e["lat"], e["lng"], e["name"] or marcas.get(e["franchise"]), e["address"], "",
                                    pr.get("95"), pr.get("98") or pr.get("100"), pr.get("dizel")))
        url = d["next"]
    return out

def croacia():
    d = json.loads(gzip.decompress(get("https://mzoe-gor.hr/data.gz")))
    # Tipos del ministerio: 1-2 gasolina 95, 5-6 gasolina 100, 7-8 diésel (con y sin aditivos: vale el más barato)
    tipo = {1: "g95", 2: "g95", 5: "g98", 6: "g98", 7: "diesel", 8: "diesel"}
    comb = {g["id"]: tipo.get(g["vrsta_goriva_id"]) for g in d["gorivos"]}
    out = []
    for e in d["postajas"]:
        try:
            lat, lon = sorted((float(e["lat"]), float(e["long"])), reverse=True)  # vienen cambiadas; en Croacia lat > lon siempre
        except (TypeError, ValueError):
            continue
        pr = {}
        for c_ in e["cjenici"]:
            k, v = comb.get(c_["gorivo_id"]), c_["cijena"]
            if k and v and v > 0.5:
                pr[k] = min(v, pr.get(k, v))
        if pr and 42 < lat < 47 and 13 < lon < 20:
            out.append(estacion("HR", e["id"], lat, lon, e["naziv"], e["adresa"], e["mjesto"], **pr))
    return out

def dk_ok(eur):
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
    for nombre, fn in (("Francia", francia), ("Italia", italia), ("Noruega", noruega), ("Dinamarca", dinamarca),
                       ("Eslovenia", eslovenia), ("Croacia", croacia)):
        try:
            r = fn()
            lista += r
            resumen[nombre] = len(r)
        except Exception as e:  # un país caído no impide publicar los demás
            resumen[nombre] = f"ERROR {e}"
    print(json.dumps(resumen, ensure_ascii=False))
    assert len(lista) > 15000, "Muy pocas gasolineras: no se publica"
    json.dump({"ListaEESSPrecio": lista, "Resumen": resumen}, open(sys.argv[1], "w", encoding="utf-8"), ensure_ascii=False)
