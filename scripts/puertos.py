"""Puertos de montaña por los que pasa una carretera (OpenStreetMap, ODbL), con su altitud. Los de senderos no salen.
La app lleva una copia dentro (assets/puertos.geojson): cambian muy poco.
Uso: python3 puertos.py puertos.geojson"""
import json, math, re, sys
from radares import consulta

PAISES = ["ES", "PT", "AD", "FR", "IT", "CH", "AT", "DE", "SI", "HR", "BA", "ME", "AL", "MK", "RS", "XK", "GR", "BG", "RO", "SK", "CZ", "PL",
          "NO", "SE", "GB", "IE", "IS", "TR", "MA"]
# 1 = se ve desde lejos; 3 = solo de cerca
CLASES = {"motorway": 1, "trunk": 1, "primary": 1, "secondary": 1, "tertiary": 2, "unclassified": 3}

def cerca(a, b):
    return math.hypot(a[0] - b[0], (a[1] - b[1]) * math.cos(math.radians(a[0]))) * 111 < 1

def pais(iso):
    r = consulta(f'[out:json][timeout:180];area["ISO3166-1"="{iso}"][admin_level=2]->.a;node["mountain_pass"="yes"]["name"](area.a)->.p;'
                 f'way(bn.p)["highway"~"^({"|".join(CLASES)})$"]->.w;.w out body;node.p(w.w);out;')
    if r is None:
        return None
    clase = {}
    for w in r:
        if w["type"] == "way":
            for n in w["nodes"]:
                clase[n] = min(clase.get(n, 9), CLASES[w["tags"]["highway"]])
    out = []
    for n in sorted((n for n in r if n["type"] == "node"), key=lambda n: clase[n["id"]]):
        t = n["tags"]
        ele = re.match(r"\d+", t.get("ele", ""))
        # Autovías: el mismo puerto en cada sentido
        if not any(o[2] == t["name"] and cerca(o, (n["lat"], n["lon"])) for o in out):
            out.append((n["lat"], n["lon"], t["name"], int(ele[0]) if ele else None, clase[n["id"]]))
    return out

if __name__ == "__main__":
    puntos = []
    for iso in PAISES:
        r = pais(iso)
        assert r, f"{iso}: sin datos"
        print(iso, len(r), sum(p[3] is None for p in r), "sin altitud")
        puntos += r
    json.dump({"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {"t": n + (f"\n{e} m" if e else ""), "r": c}, "geometry": {"type": "Point", "coordinates": [round(lo, 4), round(la, 4)]}}
        for la, lo, n, e, c in puntos]}, open(sys.argv[1], "w"), separators=(",", ":"), ensure_ascii=False)
