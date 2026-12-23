"""Excel auditado -> municipios.csv, puntos.csv, limites.csv y oficial.csv en web/
Uso: python3 scripts/preparar_espana.py [fuentes/Semaforos-Espana-auditado.xlsx]   (necesita openpyxl)"""
import sys,json,csv,math,collections as C,re,statistics as st
import openpyxl
from pathlib import Path
RAIZ=Path(__file__).resolve().parent.parent;WEB=RAIZ/'web';FUENTES=RAIZ/'fuentes'
origen=sys.argv[1] if len(sys.argv)>1 else FUENTES/'Semaforos-Espana-auditado.xlsx'
D={}
for hoja in openpyxl.load_workbook(origen,data_only=True,read_only=True):
    filas=list(hoja.iter_rows(min_row=3,values_only=True))
    D[hoja.title]=(filas[0],[r for r in filas[1:] if any(c is not None for c in r)])
M=D['Municipios'][1];O=D['Puntos OSM'][1]
a=json.load(open(FUENTES/'es-atlas-municipios.json'));sc,tr=a['transform']['scale'],a['transform']['translate'];A=[]
for r in a['arcs']:
    x=y=0;p=[]
    for dx,dy in r: x+=dx;y+=dy;p.append((x*sc[0]+tr[0],y*sc[1]+tr[1]))
    A.append(p)
def rings(g): return g['arcs'] if g['type']=='Polygon' else [r for q in g['arcs'] for r in q] if g['type']=='MultiPolygon' else []
cen={}
for g in a['objects']['municipalities']['geometries']:
    best=max(rings(g),key=lambda r:sum(len(A[i if i>=0 else ~i]) for i in r),default=None)
    if best: P=[q for i in best for q in A[i if i>=0 else ~i]];cen[g['id']]=((min(p[0] for p in P)+max(p[0] for p in P))/2,(min(p[1] for p in P)+max(p[1] for p in P))/2)
arc=C.Counter(i if i>=0 else ~i for g in a['objects']['provinces']['geometries'] for r in rings(g) for i in r)
def enc(P):
    q=[(round(x*1e5),round(y*1e5)) for x,y in P];s=list(q[0])
    for u,v in zip(q,q[1:]): s+=[v[0]-u[0],v[1]-u[1]]
    return ' '.join(map(str,s))
W=lambda f,h,R:(lambda w:(w.writerow(h),w.writerows(R)))(csv.writer(open(WEB/f,'w',newline='')))
W('limites.csv',['tipo','trazado'],[('costa' if n==1 else 'provincia',enc(A[i])) for i,n in arc.items()])
B=C.defaultdict(list)
for r in O: B[r[0]].append((float(r[6]),float(r[5]),r[7]=='traffic_signals'))
rows=[];ng=0
KX,KY=math.cos(math.radians(40))*111320,111320
for ine,P in B.items():
    P.sort();G=C.defaultdict(list)
    for i,(x,y,_) in enumerate(P): G[int(x*KX//30),int(y*KY//30)].append(i)
    cl=['']*len(P);ph=['']*len(P);done=set()
    for i,(x,y,_) in enumerate(P):
        if i in done: continue
        a0,b0=int(x*KX//30),int(y*KY//30);k=[j for u in(-1,0,1) for v in(-1,0,1) for j in G.get((a0+u,b0+v),()) if j not in done and math.hypot((P[j][0]-x)*KX,(P[j][1]-y)*KY)<30]
        cx=sum(P[j][0] for j in k)/len(k);cy=sum(P[j][1] for j in k)/len(k);ref=None;ng+=1
        off=(ng*37)%90
        for j in k:
            done.add(j);dx,dy=(P[j][0]-cx)*KX,(P[j][1]-cy)*KY;t=math.degrees(math.atan2(dy,dx))%180 if math.hypot(dx,dy)>2 else None
            if ref is None and t is not None: ref=t
            ax=0 if t is None or min(abs(t-ref),180-abs(t-ref))<45 else 1
            cl[j]='abcd'[(0 if P[j][2] else 2)+ax];ph[j]=chr(35+off)
    rows.append((ine,''.join(cl),''.join(ph),enc([(p[0],p[1]) for p in P])))
W('puntos.csv',['ine','clase','fase','trazado'],rows)
cc=[r[0] for r in D['Comunidades'][1]];mi=0;out=[]
for r in M:
    P=B.get(r[0]);
    if P: c=(st.median(p[0] for p in P),st.median(p[1] for p in P))
    else: c=cen.get(r[0])
    if not c: mi+=1
    out.append((r[0],r[1],r[2],r[3],int(r[5]),int(r[6]),round(c[0],4) if c else '',round(c[1],4) if c else ''))
W('municipios.csv',['ine','municipio','provincia','comunidad','semaforos','pasos','lon','lat'],out)
of=[]
def add(capa,sheet,name,flt=None):
    h,R=D[sheet];i,j=h.index('Latitud'),h.index('Longitud');U=C.OrderedDict()
    for r in R:
        if flt and not flt(r): continue
        n=name(r) or '';k=(round(float(r[j]),5),round(float(r[i]),5));u=U.setdefault(k,[n,0]);u[1]+=1
    for (x,y),(n,c) in U.items(): of.append((capa,re.sub(r'\s+',' ',str(n)).strip(),c,x,y))
    print(capa,sheet,len(U),sum(u[1] for u in U.values()))
z=lambda *i:lambda r:' '.join(str(r[k]) for k in i if r[k] not in(None,''))
add('madrid','Madrid · cruces',z(3));add('barcelona','Barcelona · elementos',z(5),lambda r:re.search(r'\b1[123]-[12]00',r[3] or ''))
add('valencia','València · reguladores',z(4));add('zaragoza','Zaragoza · reguladores',z(3))
add('girona','Girona · símbolos',z());add('pamplona','Pamplona · semáforos',z(2));add('malaga','Málaga · acústicos',z(4));add('irun','Irun · semáforos',z(3));add('santboi','Sant Boi · semáforos',z());add('laspalmas','Las Palmas · semáforos',z(2));add('rivas','Rivas · semáforos',z(2));add('bizkaia','Bizkaia · general',z())
W('oficial.csv',['capa','nombre','registros','lon','lat'],of)
print('grupos',ng,'sin centro',mi,'oficial',len(of))
