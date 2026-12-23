"""Turnos simulados de cada semáforo de España -> web/turnos.csv
Uso: python3 scripts/preparar_turnos.py spain-latest.osm.pbf canary-islands-latest.osm.pbf   (necesita openpyxl y osmium)

Los extractos salen de https://download.geofabrik.de (1,5 GB, © OpenStreetMap, ODbL) y no se guardan en el repositorio.

Método, el habitual para generar programas de semáforos (como netconvert, de SUMO):
1. Se juntan los semáforos de cada cruce y se mira en qué calle está cada uno.
2. Dos calles son compatibles si una es la continuación de la otra, o si son paralelas y no se tocan. El resto se cortan.
3. Las compatibles comparten turno; cada una de las demás tiene el suyo, y los turnos van uno detrás de otro.
4. El verde se reparte según la importancia de cada calle. En Madrid, según el tráfico medido (web/index.html).
Es una simulación: no se conoce el programa real de ningún cruce."""
import collections as C, csv, math, re, sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent; WEB = RAIZ/'web'
JUNTAR = 70       # metros; lo que mejor cuadra con los cruces oficiales de Madrid (de 2.103, 86 partidos y 42 grupos que juntan varios)
AMBAR, ROJO, MINIMO, MAXIMO = 3, 3, 12, 6      # segundos de ámbar, de rojo para todos y de verde mínimo; turnos como mucho
LETRAS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-_.:;!*+'   # un carácter por dato; los tiempos van de 2 en 2 segundos
CLASE = {'motorway': 0, 'trunk': 0, 'primary': 1, 'secondary': 2, 'tertiary': 3, 'unclassified': 4, 'residential': 4, 'living_street': 4, 'road': 4, 'busway': 4, 'service': 5}
PESO = [1, 1, 1, .8, .5, .35]
PLAZA = re.compile(r'^(plaza|plaça|praza|glorieta|rotonda|plazuela|puerta|rond-point)\b', re.I)


def vias(pbf, ids):
    """{nodo: [(calle, clase, es rotonda, eje en radianes)]} de las calles para vehículos que pasan por cada semáforo."""
    import osmium
    usos, faltan = [], set()
    for w in osmium.FileProcessor(pbf, osmium.osm.WAY).with_filter(osmium.filter.KeyFilter('highway')):
        c = CLASE.get(w.tags['highway'].removesuffix('_link'))
        if c is None: continue
        n = [x.ref for x in w.nodes]
        for i, r in enumerate(n):
            if r in ids:
                a, b = n[max(0, i-1)], n[min(len(n)-1, i+1)]
                if a != b:
                    usos.append((r, a, b, w.tags.get('name') or w.tags.get('ref') or '', c, w.tags.get('junction') in ('roundabout', 'circular'))); faltan |= {a, b}
    P = {}
    for n in osmium.FileProcessor(pbf, osmium.osm.NODE).with_filter(osmium.filter.IdFilter(faltan)):
        P[n.id] = (n.lon, n.lat)
    R = C.defaultdict(list)
    for r, a, b, nombre, c, rot in usos:
        if a in P and b in P:
            (x0, y0), (x1, y1) = P[a], P[b]
            R[r].append((nombre, c, rot, math.atan2(y1-y0, (x1-x0)*math.cos(math.radians(y0)))))
    return R


def agrupa(P):
    """Une una y otra vez las parejas de vecinos más próximos, por su centro, hasta que no quedan a menos de JUNTAR."""
    G = [[x, y, 1, [i]] for i, (x, y) in enumerate(P)]
    while True:
        R = C.defaultdict(list); v = []
        for i, g in enumerate(G): R[g[0]//JUNTAR, g[1]//JUNTAR].append(i)
        for i, (x, y, _, _) in enumerate(G):
            a, b = x//JUNTAR, y//JUNTAR
            d, k = min(((math.hypot(G[k][0]-x, G[k][1]-y), k) for u in (-1, 0, 1) for w in (-1, 0, 1) for k in R.get((a+u, b+w), ()) if k != i), default=(JUNTAR, -1))
            v.append(k if d < JUNTAR else -1)
        N = []
        for i, g in enumerate(G):
            k = v[i]
            if k < 0 or v[k] != i: N.append(g)
            elif i < k: h = G[k]; n = g[2]+h[2]; N.append([(g[0]*g[2]+h[0]*h[2])/n, (g[1]*g[2]+h[1]*h[2])/n, n, g[3]+h[3]])
        if len(N) == len(G): return [(g[0], g[1], g[3]) for g in G]
        G = N


def eje(A):
    return math.atan2(sum(math.sin(2*a) for a in A), sum(math.cos(2*a) for a in A))/2

def angulo(a, b):
    d = abs(a-b) % math.pi
    return math.degrees(min(d, math.pi-d))


class Calle:
    """Los semáforos de una calle en un cruce: puntos (índice, x, y) y ejes."""
    def __init__(self, nombre): self.nombre, self.P, self.A, self.c = nombre, [], [], 9
    def suma(self, i, x, y, a, c): self.P.append((i, x, y)); self.A.append(a); self.c = min(self.c, c)
    def cierra(self, cx, cy):
        self.e = eje(self.A); self.x = sum(p[1] for p in self.P)/len(self.P); self.y = sum(p[2] for p in self.P)/len(self.P)
        L = [((x-cx)/d, (y-cy)/d) for _, x, y in self.P if (d := math.hypot(x-cx, y-cy)) > 8]
        self.h = (sum(u for u, _ in L)/len(L), sum(v for _, v in L)/len(L)) if L else (0, 0)

def compatibles(a, b):
    g = angulo(a.e, b.e)
    if g >= 30: return False
    if math.hypot(*a.h) > .6 and math.hypot(*b.h) > .6 and a.h[0]*b.h[0]+a.h[1]*b.h[1] < -.5: return True   # una a cada lado del cruce
    return g < 20 and abs((b.x-a.x)*math.sin(a.e)-(b.y-a.y)*math.cos(a.e)) > 12                              # paralelas que no se tocan


def turnos(puntos, cx, cy):
    """puntos: [(índice, x, y, [(calle, clase, rotonda, eje)])]. Devuelve ([clase de cada turno], {índice: turno})."""
    por, resto, sin = {}, [], []
    for i, x, y, V in puntos:
        if not V: sin.append((i, x, y)); continue
        # si el semáforo está en el propio cruce de varias calles, lleva el color de la principal; las otras también tienen turno
        for k, (nombre, c, rot, a) in enumerate(sorted(V, key=lambda v: v[1])):
            if nombre and not rot and not PLAZA.match(nombre): por.setdefault(nombre, Calle(nombre)).suma(i if k == 0 else -1, x, y, a, c)
            elif k == 0: resto.append((i, x, y, a, c))
    S = [[c] for c in por.values()]
    for c in por.values(): c.cierra(cx, cy)
    L = list(por.values())
    for _, a, b in sorted(((angulo(a.e, b.e), i, j) for i, a in enumerate(L) for j, b in enumerate(L) if i < j and compatibles(a, b))):
        s, t = next(s for s in S if L[a] in s), next(s for s in S if L[b] in s)
        if s is not t and all(compatibles(u, v) for u in s for v in t): s += t; S.remove(t)
    ejeS = lambda s: eje([a for c in s for a in c.A])
    while len(S) > MAXIMO:
        _, i, j = min((angulo(ejeS(a), ejeS(b)), i, j) for i, a in enumerate(S) for j, b in enumerate(S) if i < j)
        S[i] += S.pop(j)
    # calles sin nombre y calzadas de plazas y rotondas: con la más paralela o, si cortan a todas, en turno propio
    for i, x, y, a, c in resto:
        s = min(S, key=lambda s: angulo(ejeS(s), a), default=None)
        if s is None or angulo(ejeS(s), a) >= 40 and len(S) < MAXIMO: s = [Calle('')]; S.append(s)
        s[0].suma(i, x, y, a, c)
    S.sort(key=lambda s: (min(c.c for c in s), -sum(len(c.P) for c in s)))
    T = {i: k for k, s in enumerate(S) for c in s for i, _, _ in c.P if i >= 0}
    situados = [(x, y, T[i]) for i, x, y, V in puntos if i in T]
    for i, x, y in sin: T[i] = min(situados, key=lambda p: math.hypot(p[0]-x, p[1]-y))[2] if situados else 0
    return [min(c.c for c in s) for s in S] or [4], T


def reparto(clases):
    """Ciclo y [(inicio, verde)] de cada turno, en segundos pares. Con una sola calle, el resto del ciclo es de los peatones."""
    k = len(clases); ciclo = 90 if k < 4 else 120
    if k == 1: return ciclo, [(0, 54)]
    libre = ciclo-k*(MINIMO+AMBAR+ROJO); W = [PESO[c] for c in clases]
    V = [MINIMO+int(libre*w/sum(W))//2*2 for w in W]; V[0] += ciclo-k*(AMBAR+ROJO)-sum(V)
    return ciclo, [(sum(V[:i])+i*(AMBAR+ROJO), v) for i, v in enumerate(V)]


def main(pbfs):
    import openpyxl
    origen = RAIZ/'fuentes'/'Semaforos-Espana-auditado.xlsx'
    F = [r for r in openpyxl.load_workbook(origen, data_only=True, read_only=True)['Puntos OSM'].iter_rows(min_row=4, values_only=True) if r[0]]
    ids = {int(r[4]) for r in F}; V = {}
    for f in pbfs: V.update(vias(f, ids))
    print(f'{len(ids)} semáforos, {len(V)} en una calle')
    B = C.defaultdict(list)
    # mismo orden que puntos.csv: por longitud, latitud y tipo dentro de cada municipio
    for r in F: B[r[0]].append((float(r[6]), float(r[5]), r[7] == 'traffic_signals', int(r[4])))
    filas, cuenta, ng = [], C.Counter(), 0
    for ine, P in B.items():
        P.sort(key=lambda p: p[:3]); M = [(x*math.cos(math.radians(y))*111320, y*111320) for x, y, _, _ in P]
        ini, ver, tur = (['']*len(P) for _ in range(3))
        for cx, cy, I in agrupa(M):
            ng += 1; clases, T = turnos([(i, *M[i], V.get(P[i][3], [])) for i in I], cx, cy)
            ciclo, E = reparto(clases); cuenta[len(E)] += 1; desfase = ng*37 % (ciclo//2)*2
            for i in I:
                a, v = E[T[i]]; ini[i] = LETRAS[(a+desfase) % ciclo//2]; ver[i] = LETRAS[v//2]; tur[i] = LETRAS[(len(E)-1)*MAXIMO+T[i]]
        filas.append((ine, ''.join(ini), ''.join(ver), ''.join(tur)))
    with open(WEB/'turnos.csv', 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['ine', 'inicio', 'verde', 'turno']); w.writerows(filas)
    print('cruces', ng, 'por número de turnos', sorted(cuenta.items()))


if __name__ == '__main__':
    if len(sys.argv) < 2: sys.exit(__doc__)
    main(sys.argv[1:])
