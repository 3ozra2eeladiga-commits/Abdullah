# Карта трасс для лыжных туров: tools/ski/{dombay,arkhyz}.json (OpenStreetMap, Overpass) → js/ski.js
# Высоты точек — open-meteo elevation API. Запуск: python3 sites/magtur-new/tools/ski_build.py
import json,math,os,urllib.request,urllib.parse
D=os.path.dirname(os.path.abspath(__file__));ROOT=os.path.dirname(D)
def elev(pts):
  out=[]
  for i in range(0,len(pts),90):
    ch=pts[i:i+90];q=urllib.parse.urlencode({'latitude':','.join(f'{a:.5f}' for a,b in ch),'longitude':','.join(f'{b:.5f}' for a,b in ch)})
    out+=json.load(urllib.request.urlopen('https://api.open-meteo.com/v1/elevation?'+q,timeout=30))['elevation']
  return out
def dist(a,b): return math.hypot((b[0]-a[0])*111.2,(b[1]-a[1])*111.2*math.cos(math.radians(a[0])))
def simp(pts,eps):
  if len(pts)<3: return pts
  a,b=pts[0],pts[-1];dm,ix=0,0
  for i,p in enumerate(pts[1:-1],1):
    # расстояние точки до отрезка (в градусах, приблизительно)
    x,y=p[1]-a[1],p[0]-a[0];dx,dy=b[1]-a[1],b[0]-a[0];L=dx*dx+dy*dy or 1e-12
    t=max(0,min(1,(x*dx+y*dy)/L));d=math.hypot(x-t*dx,y-t*dy)
    if d>dm: dm,ix=d,i
  return simp(pts[:ix+1],eps)[:-1]+simp(pts[ix:],eps) if dm>eps else [a,b]
DIFF={'novice':0,'easy':1,'intermediate':2,'advanced':3,'expert':3,'freeride':4}
res={}
for key in ('dombay','arkhyz'):
  E=json.load(open(os.path.join(D,'ski',key+'.json')))['elements']
  P=[e for e in E if e['tags'].get('piste:type')=='downhill' and 'geometry' in e]
  L=[e for e in E if e['tags'].get('aerialway') in ('gondola','chair_lift','cable_car','drag_lift','t-bar','platter','magic_carpet','mixed_lift') and 'geometry' in e]
  ends=[];[ends.extend([(e['geometry'][0]['lat'],e['geometry'][0]['lon']),(e['geometry'][-1]['lat'],e['geometry'][-1]['lon'])]) for e in P+L]
  h=elev(ends)
  lat=[p['lat'] for e in P for p in e['geometry']];lon=[p['lon'] for e in P for p in e['geometry']]
  la0,la1,lo0,lo1=min(lat),max(lat),min(lon),max(lon);k=math.cos(math.radians((la0+la1)/2))
  W=1000;sc=W/((lo1-lo0)*k);H=round((la1-la0)*sc)
  xy=lambda p:[round((p[1]-lo0)*k*sc,1),round((la1-p[0])*sc,1)]
  pis,lif=[],[]
  for i,e in enumerate(P):
    g=[(p['lat'],p['lon']) for p in e['geometry']];h0,h1=h[2*i],h[2*i+1]
    if h0<h1: g=g[::-1];h0,h1=h1,h0  # всегда сверху вниз
    ln=sum(dist(a,b) for a,b in zip(g,g[1:]))
    if ln<0.08: continue
    pis.append({'n':e['tags'].get('name',''),'d':DIFF.get(e['tags'].get('piste:difficulty'),1),'l':round(ln,2),'t':round(h0),'b':round(h1),'p':[xy(p) for p in simp(g,0.00004)]})
  off=2*len(P)
  m=.002
  for j,e in enumerate(L):
    g=[(p['lat'],p['lon']) for p in e['geometry']]
    if not all(la0-m<=a<=la1+m and lo0-m<=b<=lo1+m for a,b in (g[0],g[-1])): continue  # подъёмник вне зоны трасс
    lif.append({'n':e['tags'].get('name',''),'k':e['tags']['aerialway'],'t':round(max(h[off+2*j],h[off+2*j+1])),'b':round(min(h[off+2*j],h[off+2*j+1])),'p':[xy(g[0]),xy(g[-1])]})
  res[key]={'w':W,'h':H,'pistes':pis,'lifts':lif,'top':max(p['t'] for p in pis),'bottom':min(p['b'] for p in pis),'km':round(sum(p['l'] for p in pis)),'nl':len(lif)}
  print(key,len(pis),'трасс',res[key]['km'],'км',res[key]['bottom'],'–',res[key]['top'],'м',len(lif),'подъёмников',W,'x',H)
open(os.path.join(ROOT,'js','ski.js'),'w').write('/* Трассы курортов (© участники OpenStreetMap; высоты — open-meteo). Собрано tools/ski_build.py */\nvar SKI='+json.dumps(res,ensure_ascii=False,separators=(',',':'))+';\n')
print(os.path.getsize(os.path.join(ROOT,'js','ski.js'))//1024,'КБ')
