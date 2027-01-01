"""Radares fijos de OpenStreetMap (ODbL) en los países donde avisar de ellos es legal, más Francia
(la app los convierte allí en zonas de varios km). Un país que falle conserva los datos del fichero anterior.
Uso: python3 radares.py radares.json [anterior.json]   ->  {"ES": [[id, lat, lon, límite, carretera, rumbo o -1], …], …}
     Los que van con id negativo son de listas oficiales y faltan en OpenStreetMap (ver oficiales()).
     python3 radares.py --dgt dgt.xml radares_dgt.json  ->  {"dgt-GUID_…": rumbo, …} (va dentro de la app, en assets)"""
import collections, json, math, os, re, sys, time, urllib.parse, urllib.request, zlib

SERVIDORES = ["https://overpass-api.de/api/interpreter", "https://overpass.private.coffee/api/interpreter"]
# Radares Anunciados (ODbL 1.0) reúne cada 6 h las listas de cada administración. La de la DGT ya la baja la app
OFICIALES = "https://geiserx.github.io/radares-anunciados-ha/feed.geojson"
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

def giro(a, b):
    return abs((a - b + 540) % 360 - 180)

def calzadas(puntos):
    """Carreteras a menos de 30 m de cada punto: [(metros, rumbo, nombres), …], o None si el servidor no contesta"""
    out = []
    for i in range(0, len(puntos), 50):
        q = {"locations": [{"lat": a, "lon": b, "radius": 30} for a, b in puntos[i:i + 50]], "costing": "auto", "verbose": True}
        r = None
        for intento in range(4):
            try:
                r = json.load(urllib.request.urlopen(urllib.request.Request("https://valhalla1.openstreetmap.de/locate", json.dumps(q).encode(),
                    {"Content-Type": "application/json", "User-Agent": "MotoRutas (github.com/ruben120395-alt)"}), timeout=60))
                break
            except Exception as e:
                print("Valhalla", e)
                time.sleep(10 * (intento + 1))
        out += [[(e["distance"], e["heading"], e["edge_info"].get("names") or []) for e in x.get("edges") or [] if e["edge"]["classification"]["classification"] != "service_other"]
                for x in r] if r else [None] * len(puntos[i:i + 50])
        time.sleep(1)  # norma de uso: una consulta por segundo
    return out

def rumbo(cerca):
    """El de la calzada más cercana, o -1 si es de doble sentido o la de enfrente está casi igual de cerca.
    Comprobado el 30-12-2026 contra los radares de la DGT: coinciden 220 de 222"""
    if not cerca:
        return -1
    d, h, _ = min(cerca)
    return round(h) % 360 if all(giro(g, h) < 60 for q, g, _ in cerca if q <= d + 5) else -1

def con_rumbo(radares, antes):
    """Añade el rumbo, preguntando solo por los nuevos o los que se han movido"""
    sabidos = {(r[0], r[1], r[2]): r[5] for r in antes if len(r) > 5}
    nuevos = [r for r in radares if (r[0], r[1], r[2]) not in sabidos]
    for r, c in zip(nuevos, calzadas([(r[1], r[2]) for r in nuevos])):
        if c is not None:  # si no contesta, se queda sin rumbo y se pregunta mañana
            sabidos[r[0], r[1], r[2]] = rumbo(c)
    return [r[:5] + [sabidos[r[0], r[1], r[2]]] if (r[0], r[1], r[2]) in sabidos else r[:5] for r in radares]

def metros(a, b):
    return math.hypot((b[1] - a[1]) * math.cos(math.radians(a[0])), b[0] - a[0]) * 111200

def oficiales(osm, antes):
    """Los de Cataluña y Navarra que no tienen ninguno de OpenStreetMap a menos de 600 m (lo que la app avisa antes) y caen en la carretera que dicen
    (la lista catalana trae puntos mal puestos). Si la lista o Valhalla fallan, se queda lo de ayer"""
    try:
        datos = json.load(urllib.request.urlopen(urllib.request.Request(OFICIALES, headers={"User-Agent": "MotoRutas (github.com/ruben120395-alt)"}), timeout=60))
        todos = [[-zlib.crc32(f["id"].encode()), f["geometry"]["coordinates"][1], f["geometry"]["coordinates"][0], p["maxspeed"] or 0, p["road_ref"]]
                 for f in datos["features"] for p in [f["properties"]]
                 if p["source"] in ("sct", "navarra") and p["kind"] in ("fixed", "section") and p.get("road_ref")]
        assert len(todos) > 150, f"solo {len(todos)} radares oficiales"
        faltan = [r for r in todos if all(metros(r[1:3], o[1:3]) > 600 for o in osm)]
        cerca = calzadas([r[1:3] for r in faltan])
        assert None not in cerca, "Valhalla no contesta"
        return [r for r, c in zip(faltan, cerca) if any(r[4] in nombres for _, _, nombres in c)]
    except Exception as e:
        print("Listas oficiales:", e, "· se conserva lo anterior")
        return [r[:5] for r in antes if r[0] < 0 and all(metros(r[1:3], o[1:3]) > 600 for o in osm)]

def dgt(xml):
    """La DGT da el punto y si crece la kilometración. Vale el rumbo de la calzada si además cuadra con los km de otros radares de esa carretera"""
    s = open(xml, encoding="utf8").read()
    num = lambda b, k: [float(x) for x in re.findall(k + r">([\d.\-]+)<", b)]
    fijos, puntos = [], collections.defaultdict(list)
    for b in re.findall(r"<_0:predefinedLocation id=.*?</_0:predefinedLocation>\s*</_0:predefinedLocation>", s, re.S):
        sitios = list(zip(num(b, "latitude"), num(b, "longitude")))
        if len(sitios) == 2:
            sitios.reverse()  # en los de tramo, el final va antes
        km = [m / 1000 for m in num(b, "referencePointDistance")]
        via = re.search(r"roadNumber>\s*([^<]+?)\s*<", b)[1]
        puntos[via] += zip(km, sitios)
        if len(sitios) == 1:
            fijos.append((re.search(r'id="([^"]+)"', b)[1], sitios[0], via, km[0], "positive" in re.search(r"directionRelative>\w+", b)[0]))
    def crece(p, via, km):
        """Hacia dónde suben los km, según el punto conocido más cercano de la misma carretera (hasta 40 km)"""
        c = [(metros(p, q), q, k) for k, q in puntos[via] if abs(k - km) > 1 and 0.6 < metros(p, q) / 1000 / abs(k - km) < 1.05]
        if not c or min(c)[0] > 40000:
            return None
        _, q, k = min(c)
        return (math.degrees(math.atan2((q[1] - p[1]) * math.cos(math.radians(p[0])), q[0] - p[0])) + (0 if k > km else 180)) % 360
    out = {}
    for (id, p, via, km, sube), c in zip(fijos, calzadas([f[1] for f in fijos])):
        h, k = rumbo(c), crece(p, via, km)
        if h >= 0 and k is not None and giro(h, k if sube else k + 180) <= 90:
            out["dgt-" + id] = h
    print(len(out), "con rumbo de", len(fijos), "radares fijos")
    return out

if __name__ == "__main__" and sys.argv[1] == "--dgt":
    json.dump(dgt(sys.argv[2]), open(sys.argv[3], "w"), separators=(",", ":"))
elif __name__ == "__main__":
    antes = json.load(open(sys.argv[2])) if len(sys.argv) > 2 and os.path.exists(sys.argv[2]) else {}
    datos = {}
    for iso in PAISES:
        r = pais(iso)
        # Una respuesta a medias no debe borrar radares buenos
        if r is None or len(r) < len(antes.get(iso, [])) * 0.7:
            print(iso, "sin datos nuevos, se conserva lo anterior"); r = antes.get(iso, [])
        if iso == "ES":
            r = [x for x in r if x[0] > 0]
            r += oficiales(r, antes.get(iso, []))
        # En Francia son zonas de varios km, sin punto ni sentido
        datos[iso] = r if iso == "FR" else con_rumbo(r, antes.get(iso, []))
        print(iso, len(r), "con rumbo", sum(len(x) > 5 and x[5] >= 0 for x in datos[iso]))
    assert len(datos["ES"]) > 500, "Muy pocos radares en España: no se publica"
    json.dump(datos, open(sys.argv[1], "w"), separators=(",", ":"), ensure_ascii=False)
