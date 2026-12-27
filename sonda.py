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

def dec(t):
    out=[];la=lo=0;i=0
    while i<len(t):
        v=[]
        for _ in 0,1:
            r_=sh=0
            while True:
                b=ord(t[i])-63;i+=1;r_|=(b&31)<<sh;sh+=5
                if b<32:break
            v.append(~(r_>>1) if r_&1 else r_>>1)
        la+=v[0];lo+=v[1];out.append((lo/1e6,la/1e6))
    return out
def sale(c):
    k=next((i for i,x in enumerate(c) if math.hypot((x[0]-c[0][0])*83000,(x[1]-c[0][1])*111000)>25),1); return rumbo(c[0],c[k])
def val(n,a,b,h=None,ver=False,**op):
    t=time.time(); s={"lat":a[1],"lon":a[0]}
    if h is not None: s.update(heading=h,heading_tolerance=45)
    q={"locations":[s,{"lat":b[1],"lon":b[0]}],"costing":"motorcycle","costing_options":{"motorcycle":{"use_trails":0,"exclude_unpaved":True,**op}},"language":"es-ES","units":"kilometers"}
    try:
        j=json.loads(urllib.request.urlopen(urllib.request.Request("https://valhalla1.openstreetmap.de/route",json.dumps(q).encode(),{"User-Agent":"MotoRutas (github.com/ruben120395-alt)","Content-Type":"application/json"}),timeout=40).read())
        l=j["trip"]["legs"][0]; print(f"VAL {n:24s} {time.time()-t:.2f}s {l['summary']['length']} km {l['summary']['time']:.0f}s sale a {sale(dec(l['shape']))}º")
        if ver: print(json.dumps({k:v for k,v in j["trip"].items() if k!="legs"})[:600]); [print("  ",{k:v for k,v in m.items() if "instruction" not in k}) for m in l["maneuvers"][:9]]
    except Exception as e: print("VAL",n,f"{time.time()-t:.2f}s",repr(e),getattr(e,'read',lambda:b'')()[:300])
    time.sleep(1.1)
def osrm(n,a,b,h=None):
    t=time.time()
    try:
        j=json.loads(urllib.request.urlopen(urllib.request.Request(f"https://routing.openstreetmap.de/routed-car/route/v1/driving/{a[0]},{a[1]};{b[0]},{b[1]}?overview=full&geometries=geojson"+(f"&bearings={h},45;" if h is not None else ""),headers={"User-Agent":"MotoRutas"}),timeout=40).read())
        r_=j["routes"][0]; print(f"OSRM {n:24s} {time.time()-t:.2f}s {r_['distance']} m sale a {sale(r_['geometry']['coordinates'])}º")
    except Exception as e: print("OSRM",n,f"{time.time()-t:.2f}s",repr(e),getattr(e,'read',lambda:b'')()[:300])
    time.sleep(1.1)
P=(("bcn",(2.1510,41.3950),(2.1700,41.3870),(127,307)),("toses",(2.0170,42.3190),(1.9900,42.3560),(116,296)),("vic",(2.2540,41.9300),(2.2870,41.9500),(15,195)))
for n,a,b,hs in P:
    for h in (None,)+hs: val(f"{n} h={h}",a,b,h,ver=(n=="vic" and h==15))
    for h in (None,)+hs: osrm(f"{n} h={h}",a,b,h)
for n,b in (("15 km",(2.42,41.99)),("60 km",(2.82,41.98)),("150 km",(1.12,42.41))): val("vic "+n,(2.2540,41.9300),b,15); osrm("vic "+n,(2.2540,41.9300),b,15)
for i in range(6): val("bcn repetida",P[0][1],P[0][2],127)
for i in range(3): r("BRouter bcn",P[0][1],P[0][2])
