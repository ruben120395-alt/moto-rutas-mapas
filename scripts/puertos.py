"""Puertos de montaña por los que pasa una carretera (OpenStreetMap, ODbL), con su altitud. Los de senderos no salen.
La app lleva una copia dentro (assets/puertos.geojson): cambian muy poco.
Uso: puertos.py zonas | puertos.py zona europe/andorra | puertos.py puertos.geojson *.json (junta los países)"""
import json, math, os, re, subprocess, sys
import xml.etree.ElementTree as E

ZONAS = [f"europe/{p}" for p in """spain portugal andorra france italy switzerland liechtenstein austria germany slovenia croatia bosnia-herzegovina
montenegro albania macedonia serbia kosovo greece bulgaria romania slovakia czech-republic poland norway sweden great-britain
ireland-and-northern-ireland iceland""".split()] + ["africa/morocco", "africa/canary-islands"]
# 1 = se ve desde lejos; 3 = solo de cerca
CLASES = {"motorway": 1, "trunk": 1, "primary": 1, "secondary": 1, "tertiary": 2, "unclassified": 3}

def cerca(a, b):
    return math.hypot(a[0] - b[0], (a[1] - b[1]) * math.cos(math.radians(a[0]))) * 111 < 1

def zona(z):
    run = lambda c: subprocess.run(c, shell=True, check=True)
    run(f"curl -sSfL --retry 10 --retry-all-errors --retry-delay 60 -o z.pbf https://download.geofabrik.de/{z}-latest.osm.pbf")
    run("osmium tags-filter -R -O -o p.osm.pbf z.pbf n/mountain_pass=yes && osmium getparents -O -o w.osm z.pbf -I p.osm.pbf && osmium cat -O -o p.osm p.osm.pbf")
    os.remove("z.pbf")
    etiquetas = lambda x: {t.get("k"): t.get("v") for t in x.findall("tag")}
    clase = {}
    for w in E.parse("w.osm").getroot().findall("way"):
        c = CLASES.get(etiquetas(w).get("highway"))
        for n in w.findall("nd") if c else []:
            clase[n.get("ref")] = min(clase.get(n.get("ref"), 9), c)
    out = []
    for n in sorted((n for n in E.parse("p.osm").getroot().findall("node") if n.get("id") in clase), key=lambda n: clase[n.get("id")]):
        t = etiquetas(n); la, lo = float(n.get("lat")), float(n.get("lon"))
        ele = re.match(r"\d+", t.get("ele", ""))
        if t.get("name"):
            out.append((la, lo, t["name"].split(";")[0], int(ele[0]) if ele else None, clase[n.get("id")]))
    return out

if __name__ == "__main__":
    if sys.argv[1] == "zonas":
        print(json.dumps(ZONAS))
    elif sys.argv[1] == "zona":
        r = zona(sys.argv[2])
        print(sys.argv[2], len(r), sum(p[3] is None for p in r), "sin altitud")
        json.dump(r, open(sys.argv[2].replace("/", "-") + ".json", "w"))
    else:
        assert len(sys.argv) - 2 == len(ZONAS), "falta algún país"
        puntos = []
        # Autovías y fronteras: el mismo puerto en cada sentido o en los dos países
        for p in (p for f in sys.argv[2:] for p in json.load(open(f))):
            if not any(o[2] == p[2] and cerca(o, p) for o in puntos):
                puntos.append(p)
        print(len(puntos), "puertos")
        json.dump({"type": "FeatureCollection", "features": [
            {"type": "Feature", "properties": {"t": n + (f"\n{e} m" if e else ""), "r": c}, "geometry": {"type": "Point", "coordinates": [round(lo, 4), round(la, 4)]}}
            for la, lo, n, e, c in puntos]}, open(sys.argv[1], "w"), separators=(",", ":"), ensure_ascii=False)
