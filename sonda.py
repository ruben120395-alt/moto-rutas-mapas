import urllib.request, json, time, math
def rumbo(a,b):
    dx=(b[0]-a[0])*math.cos(math.radians(a[1])); dy=b[1]-a[1]; return round(math.degrees(math.atan2(dx,dy))%360)
def r(n,a,b,extra=""):
    t=time.time()
    try:
        j=json.loads(urllib.request.urlopen(urllib.request.Request(f"https://brouter.de/brouter?lonlats={a[0]},{a[1]}|{b[0]},{b[1]}&profile=car-fast&alternativeidx=0&format=geojson{extra}",headers={"User-Agent":"MotoRutas"}),timeout=60).read())
        f=j["features"][0]; c=f["geometry"]["coordinates"]; k=next((i for i,x in enumerate(c) if math.hypot((x[0]-c[0][0])*83000,(x[1]-c[0][1])*111000)>25),1)
        print(f"{n:28s} {time.time()-t:.2f}s  {f['properties']['track-length']} m  sale a {rumbo(c[0],c[k])}º"); return c
    except Exception as e: print(n,f"{time.time()-t:.2f}s",repr(e),getattr(e,'read',lambda:b'')()[:200])
    finally: time.sleep(1)
# Barcelona (Eixample), carretera de montaña (Collada de Toses) y nacional (N-II Igualada)
for n,a,b in (("bcn",(2.1510,41.3950),(2.1700,41.3870)),("toses",(2.0170,42.3190),(1.9900,42.3560)),("vic",(2.2540,41.9300),(2.2870,41.9500))):
    c=r(n+" sin rumbo",a,b)
    for h in (0,90,180,270): r(f"{n} heading={h}",a,b,f"&heading={h}")
    r(f"{n} direction=180",a,b,"&direction=180")
for n,b in (("15 km",(2.42,41.99)),("60 km",(2.82,41.98)),("150 km",(1.12,42.41))): r("vic "+n,(2.2540,41.9300),b)
