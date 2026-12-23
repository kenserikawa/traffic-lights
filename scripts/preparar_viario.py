"""Convierte un grafo de OSMnx (GraphML, datos © OpenStreetMap, ODbL) en web/viario.csv.
Uso: python3 scripts/preparar_viario.py [fuentes/madrid.graphml.gz]"""
import gzip,csv,sys,re,ast,collections,math
import xml.etree.ElementTree as ET
from pathlib import Path
RAIZ=Path(__file__).resolve().parent.parent;WEB=RAIZ/'web';FUENTES=RAIZ/'fuentes'
origen=str(sys.argv[1] if len(sys.argv)>1 else FUENTES/'madrid.graphml.gz')
ns='{http://graphml.graphdrawing.org/xmlns}'
r=ET.parse(gzip.open(origen) if origen.endswith('.gz') else origen).getroot();K={k.get('id'):k.get('attr.name') for k in r.iter(ns+'key')}
P={};E={}
CL={'motorway':0,'trunk':0,'motorway_link':1,'trunk_link':1,'primary':2,'primary_link':2,'secondary':3,'secondary_link':3,'tertiary':4,'tertiary_link':4}
one=lambda v:(ast.literal_eval(v)[0] if v and v.startswith('[') else v) or ''
for n in r.iter(ns+'node'):
    d={K[x.get('key')]:x.text for x in n};P[n.get('id')]=(float(d['x']),float(d['y']))
for e in r.iter(ns+'edge'):
    d={K[x.get('key')]:x.text for x in e};a,b=e.get('source'),e.get('target')
    g=[tuple(map(float,q.split())) for q in re.search(r'\((.*)\)',d['geometry']).group(1).split(',')] if 'geometry' in d else [P[a],P[b]]
    h=one(d.get('highway'));c=CL.get(h,5);t=1 if 'yes' in (d.get('tunnel') or '') or 'building_passage' in (d.get('tunnel') or '') else 0
    q=[(round(x*1e5),round(y*1e5)) for x,y in g];k=min(tuple(q),tuple(q[::-1]))
    E[k]=(c,t,one(d.get('name')) or (one(d.get('ref')) if c<2 else ''))
KX=math.cos(math.radians(40.42))*1.113
def simp(p,tol=1.6):
    if len(p)<3: return p
    (x0,y0),(x1,y1)=p[0],p[-1];dx,dy=(x1-x0)*KX,(y1-y0)*1.113;L=math.hypot(dx,dy);bi,bd=0,0
    for i in range(1,len(p)-1):
        ux,uy=(p[i][0]-x0)*KX,(p[i][1]-y0)*1.113;w=abs(ux*dy-uy*dx)/L if L else math.hypot(ux,uy)
        if w>bd: bi,bd=i,w
    return simp(p[:bi+1])[:-1]+simp(p[bi:]) if bd>tol else [p[0],p[-1]]
G=collections.defaultdict(list)
for g,a in E.items(): G[a].append(list(g))
out=[];np_=0
for (c,t,n),L in sorted(G.items()):
    ends=collections.defaultdict(set)
    for i,p in enumerate(L): ends[p[0]].add(i);ends[p[-1]].add(i)
    used=set()
    def ang(u,v,w): 
        a=math.atan2(v[1]-u[1],v[0]-u[0]);b=math.atan2(w[1]-v[1],w[0]-v[0]);d=abs(a-b)%(2*math.pi);return min(d,2*math.pi-d)
    for i in range(len(L)):
        if i in used: continue
        used.add(i);p=L[i][:]
        for _ in 0,1:
            while True:
                best=None
                for j in ends[p[-1]]:
                    if j in used: continue
                    q=L[j] if L[j][0]==p[-1] else L[j][::-1]
                    if len(q)<2: continue
                    w=ang(p[-2],p[-1],q[1])
                    if w<1.2 and (best is None or w<best[0]): best=(w,j,q)
                if not best: break
                used.add(best[1]);p+=best[2][1:]
            p.reverse()
        p=simp(p);np_+=len(p)
        s=[p[0][0],p[0][1]]
        for a,b in zip(p,p[1:]): s+=[b[0]-a[0],b[1]-a[1]]
        out.append((c,t,n,' '.join(map(str,s))))
w=csv.writer(open(WEB/'viario.csv','w',newline=''));w.writerow(['clase','tunel','calle','trazado']);w.writerows(out)
print(len(E),'tramos',len(out),'lineas',np_,'puntos')
