import urllib.request, urllib.parse, json, time
def g(n,u):
    t=time.time()
    try:
        b=urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"MotoRutas (github.com/ruben120395-alt)"}),timeout=30).read().decode()
        j=json.loads(b.removeprefix("callback(").rstrip(")"))
    except Exception as e: j=repr(e)
    print(f"{n} {time.time()-t:.2f}s", json.dumps(j,ensure_ascii=False)[:1500]); return j
C="https://www.cartociudad.es/geocoder/api/geocoder/"
for q in ("Carrer de Mallorca 401 Barcelona","carrer mallorca 401","Gran Via 28 Madrid","Calle Alcalá 45, Madrid","Calle Ledesma 10 Bilbao","carrer aragó 25","Vielha"):
    Q=urllib.parse.quote(q); print("=====",q)
    j=g("carto",C+f"candidates?q={Q}&limit=5")
    if isinstance(j,list) and j and not j[0].get("lat"): 
        a=j[0]; g("carto find",C+"find?"+urllib.parse.urlencode({"q":a["address"],"type":a["type"],"id":a["id"],"portal":a.get("portalNumber") or ""}))
    j=g("photon",f"https://photon.komoot.io/api/?limit=3&lat=41.39&lon=2.17&q={Q}")
