"""CSV municipal de cruces -> web/cruces.csv
Uso: python3 scripts/preparar_cruces.py [fuentes/cruces_MM-AAAA.csv]"""
import csv,re,sys
from pathlib import Path
RAIZ=Path(__file__).resolve().parent.parent;WEB=RAIZ/'web';FUENTES=RAIZ/'fuentes'
origen=sys.argv[1] if len(sys.argv)>1 else FUENTES/'cruces_11-2026.csv'
R=list(csv.DictReader(open(origen,encoding='utf-8-sig'),delimiter=';'))
w=csv.writer(open(WEB/'cruces.csv','w',newline=''));w.writerow(['id','distrito','nombre','instalado','lon','lat'])
for x in R: w.writerow([x['id'],x['distrito'],re.sub(r'\s+',' ',x['descripcion']).strip(),x['fecha_inst'],round(float(x['longitud']),6),round(float(x['latitud']),6)])
print(len(R),'cruces')
