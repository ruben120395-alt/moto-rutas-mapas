"""Radares fijos de OpenStreetMap (ODbL) en los países donde avisar de ellos es legal, más Francia
(la app los convierte allí en zonas de varios km). Un país que falle conserva los datos del fichero anterior.
Uso: python3 radares.py radares.json [anterior.json]   ->  {"ES": [[id, lat, lon, límite, carretera], …], …}"""
import json, os, re, sys, time, urllib.parse, urllib.request

SERVIDORES = ["https://overpass-api.de/api/interpreter", "https://overpass.private.coffee/api/interpreter"]
# Fuera, porque está prohibido: DE, CH, LI, IE, SK, BA, MK, CY, TR. Fuera, porque las fuentes no se ponen de acuerdo: PL, CZ, BG, RO, bálticos
PAISES = ["ES", "PT", "IT", "AT", "BE", "NL", "LU", "GR", "FR", "AD", "GB", "DK", "SE", "NO", "FI", "SI", "HR", "HU", "RS"]

def consulta(q):
    for intento in range(8):
        url = SERVIDORES[intento % 2]
        try:
            req = urllib.request.Request(url, urllib.parse.urlencode({"data": q}).encode(),
                                         {"User-Agent": "MotoRutas (github.com/ruben120395-alt)"})
            d = json.load(urllib.request.urlopen(req, timeout=240))
            if d.get("elements") and "runtime error" not in d.get("remark", ""):
                return d["elements"]
        except Exception as e:
            print(url, e)
        time.sleep(20)
    return None

def pais(iso):
    nodos = consulta(f'[out:json][timeout:180];area["ISO3166-1"="{iso}"][admin_level=2]->.a;node["highway"="speed_camera"](area.a);out;')
    if nodos is None:
        return None
    out = []
    for n in nodos:
        t = n.get("tags", {})
        limite = re.match(r"\d+", t.get("maxspeed", ""))
        kmh = round(int(limite[0]) * (1.609 if "mph" in t["maxspeed"] or iso == "GB" else 1)) if limite else 0
        out.append([n["id"], n["lat"], n["lon"], kmh, t.get("ref", "")])
    return out

if __name__ == "__main__":
    antes = json.load(open(sys.argv[2])) if len(sys.argv) > 2 and os.path.exists(sys.argv[2]) else {}
    datos = {}
    for iso in PAISES:
        r = pais(iso)
        # Una respuesta a medias no debe borrar radares buenos
        if r is None or len(r) < len(antes.get(iso, [])) * 0.7:
            print(iso, "sin datos nuevos, se conserva lo anterior"); r = antes.get(iso, [])
        datos[iso] = r
        print(iso, len(r))
    assert len(datos["ES"]) > 500, "Muy pocos radares en España: no se publica"
    json.dump(datos, open(sys.argv[1], "w"), separators=(",", ":"), ensure_ascii=False)
