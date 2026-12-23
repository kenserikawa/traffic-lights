"""Prueba los dos mapas en un navegador sin internet: datos municipales de ejemplo y mapa base falso.
Uso: python3 pruebas/probar.py   (capturas en pruebas/capturas/)"""
import base64, csv, itertools, math, os, re, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path
from xml.sax.saxutils import escape
from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parent.parent
CAP = RAIZ / "pruebas/capturas"; CAP.mkdir(exist_ok=True)
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8/5+hHgAHggJ/PchI7wAAAABJRU5ErkJggg==")
tmp = Path(tempfile.mkdtemp())
(tmp/"EstadosCruces.xml").write_text("<estados><cruce><codigo>5072</codigo><nombre>LOPEZ HOYOS - CARTAGENA</nombre><fecha>23/12/2026 06:40:00</fecha><estado>destellos</estado></cruce><cruce><codigo>21001</codigo><nombre>INVENTADA - NADA</nombre><fecha>x</fecha><estado>apagado</estado></cruce></estados>")
(tmp/"CrucesNoComunican.xml").write_text("<cruces><cruce><codigo>4010</codigo><nombre>SERRANO - GOYA</nombre></cruce></cruces>")
coma = lambda v: str(v).replace(".", ",")
with open(RAIZ/"fuentes/cruces_11-2026.csv", encoding="utf-8-sig") as f:
    filas = list(csv.DictReader(f, delimiter=";"))
(tmp/"pm.xml").write_text("<pms><fecha_hora>23/12/2026 07:05:00</fecha_hora>" + "".join(
    f"<pm><idelem>{i}</idelem><descripcion>a</descripcion><intensidad>{i}</intensidad><nivelServicio>{-1 if i%9==0 else i%4}</nivelServicio><st_x>{coma(x['utm_x'])}</st_x><st_y>{coma(x['utm_y'])}</st_y></pm>"
    for i, x in enumerate(filas[::2])) + "</pms>")

NOMBRE = next(k for k in filas[0] if "VELAZQUEZ - GOYA" in {re.sub(r"\s+", " ", (f[k] or "").strip()) for f in filas})

with open(RAIZ/"web/cruces.csv", encoding="utf-8") as f: CRUCES = sum(1 for _ in csv.DictReader(f))

# XML reales del Ayuntamiento (ver CLAUDE.md) y un fichero de averías con todos los cruces, con el nombre a 60 caracteres como el real
MUESTRAS = RAIZ / "pruebas/muestras"
real = lambda n: (MUESTRAS/n).read_text(encoding="utf-8-sig")
with open(RAIZ/"web/cruces.csv", encoding="utf-8") as f:
    todos = "<estados>" + "".join(f"<cruce><codigo>{int(c['distrito'])*1000+1}</codigo><nombre>{escape(c['nombre'][:60].ljust(60))}</nombre><estado>c{c['id']}</estado></cruce>" for c in csv.DictReader(f)) + "</estados>"

# Medidores inventados sobre el punto de un medidor real de la calle Sepúlveda
SITIO = re.search(r"<descripcion>SEPULVEDA N-S.*?(<st_x>.*?</st_y>)", real("pm.xml"), re.S)[1]
medidores = lambda *m: "<pms><fecha_hora>01/02/2020 07:05:00</fecha_hora>" + "".join(f"<pm><descripcion>{d}</descripcion><intensidad>9</intensidad><error>{'S' if 'AVERIADO' in d else 'N'}</error><nivelServicio>{v}</nivelServicio>{SITIO}</pm>" for d, v in m) + "</pms>"
TRAMOS = """()=>{const T=est=>semaforos.tramos().filter(t=>t.est==est).map(t=>({v:t.v,lado:t.lado,este:t.lado*t.p[0][2],
  largo:t.p.slice(1).reduce((s,q,i)=>s+Math.hypot(q[0]-t.p[i][0],q[1]-t.p[i][1]),0)}));
  return{asignados:semaforos.asignados(),tramos:T(false),estimados:T(true)}}"""

fallos = []
def comprueba(nombre, ok):
    print("ok   " if ok else "FALLO", nombre)
    if not ok: fallos.append(nombre)

U = "http://127.0.0.1:8099"
srv = subprocess.Popen([sys.executable, str(RAIZ/"servidor.py")], env={**os.environ, "HOST": "127.0.0.1", "DATOS_URL": tmp.as_uri()+"/", "PUERTO": "8099"}, stderr=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
try:
    for _ in range(50):
        try: urllib.request.urlopen(U + "/config.json"); break
        except OSError: time.sleep(.1)
    with sync_playwright() as p:
        nav = p.chromium.launch()
        def abre(ruta, ancho, tema="light", servidor=True, xml={}, desplegar=True):
            g = nav.new_page(viewport={"width": ancho, "height": 760}, color_scheme=tema)
            g.on("pageerror", lambda e: comprueba(f"error de JavaScript en {ruta}: {e}", False))
            g.route("**/fonts.g*/**", lambda r: r.abort())
            g.route("**/tile.openstreetmap.org/**", lambda r: r.fulfill(body=PNG, content_type="image/png"))
            if not servidor: g.route("**/config.json", lambda r: r.fulfill(status=404))
            for n in xml: g.route(f"**/{n}.xml", lambda r: r.fulfill(body=xml[r.request.url.split("/")[-1][:-4]], content_type="text/xml; charset=utf-8"))
            g.goto(U + ruta); g.wait_for_selector("#msg", state="detached"); g.wait_for_timeout(1200)
            if desplegar: despliega(g)
            return g
        def despliega(g):
            if g.evaluate("document.body.classList.contains('plegado')"): g.click("#info .pli"); g.wait_for_timeout(300)
        def busca(g, q): g.fill("#q", q); g.locator("#hits button").first.click(); g.wait_for_timeout(700)

        teselas = []; nav_teselas = lambda r: teselas.append(r.url) if "tile." in r.url else None
        for tema in ("light", "dark"):
            g = abre("/", 390, tema)
            g.on("request", nav_teselas); g.reload(); g.wait_for_selector("#leyc:not([hidden])", state="attached"); g.wait_for_timeout(500)
            c = g.evaluate("[...document.querySelectorAll('#leyc i:not(.e)')].map(i=>getComputedStyle(i).backgroundColor.match(/\\d+/g).slice(0,3).map(Number))")
            frio = lambda q: q[2] > q[1] > q[0]; calido = lambda q: q[0] > q[1] > q[2]
            comprueba(f"Tráfico, tema {tema}: azules, naranja y rojo", len(c) == 5 and frio(c[0]) and frio(c[1]) and calido(c[2]) and calido(c[3]) and c[2][1] > c[3][1] + 50)
            comprueba(f"Tráfico, tema {tema}: sin medidor no se confunde con fluido", frio(c[4]) and sum(abs(a - b) for a, b in zip(c[4], c[0])) > 100)
        comprueba("Madrid: no pide teselas", not teselas)
        g = abre("/", 390); pie = g.inner_text("footer")
        comprueba("Madrid: recuento de cruces", f"{CRUCES:,} cruces".replace(",", ".") in pie)
        comprueba("Madrid: 2 averías, 1 sin situar", "Averías: 2" in pie and "INVENTADA" in pie)
        comprueba("Madrid: 1 cruce sin conexión", "Sin conexión: 1" in pie)
        comprueba("Madrid: tráfico cargado", "1.116 medidores" in pie)
        busca(g, "velazquez goya"); ficha = g.inner_text("#info")
        comprueba("Madrid: tráfico cercano y fase simulada en la ficha", "Tráfico cercano" in ficha and "Ciclo simulado" in ficha and "No es el estado real" in ficha)
        g.screenshot(path=CAP/"madrid-servidor.png")
        CHICOS = "[...document.querySelectorAll('button,select,input,summary')].filter(e=>e.offsetParent&&(e.offsetHeight<44||e.offsetWidth<44)).length"
        comprueba("Madrid: todos los controles miden 44 px o más", g.evaluate(CHICOS) == 0)
        g.fill("#q", "goya"); g.keyboard.press("ArrowDown"); g.keyboard.press("ArrowDown"); segundo = g.evaluate("document.activeElement==document.querySelectorAll('#hits button')[1]")
        g.keyboard.press("Enter"); comprueba("Madrid, teclado: flechas y Entrar abren la ficha y le dan el foco", segundo and g.evaluate("document.activeElement.tagName") == "H2" and not g.is_visible("#hits"))
        g.get_by_role("button", name="Cerrar").click(); foco = g.evaluate("document.activeElement.id"); despliega(g); comprueba("Madrid: al cerrar la ficha vuelve el estado de los datos", foco == "map" and g.is_visible("#inc"))
        g = abre("/", 390, xml={"estado": real("EstadosCruces.xml"), "nocom": real("CrucesNoComunican.xml"), "trafico": real("pm.xml")}); pie = g.text_content("#inc")
        comprueba("Madrid, XML reales: todo situado", "Averías: 1 " in pie and "Sin conexión: 2 " in pie and "Sin situar" not in pie)
        comprueba("Madrid, XML reales: tráfico", re.search(r"Tráfico: 4\.\d{3} medidores", pie))
        t = g.evaluate(TRAMOS)
        comprueba(f"Madrid, XML reales: medidores asignados a una calle ({t['asignados']})", t["asignados"] >= .95 * (int(re.search(r"Tráfico: ([\d.]+)", pie)[1].replace(".", "")) - int(re.search(r"(\d+) con error, sin usar", pie)[1])))
        comprueba("Madrid, XML reales: ningún tramo pasa de 300 m", t["tramos"] and max(x["largo"] for x in t["tramos"]) <= 300.5)
        comprueba("Madrid, XML reales: hay tramos estimados y ninguno pasa de 1 km por lado", t["estimados"] and max(x["largo"] for x in t["estimados"]) <= 1000.5)
        comprueba("Madrid, móvil: leyenda plegada con la hora a la vista", not g.is_visible("#leyc") and "Tráfico real" in g.inner_text("#leyt"))
        comprueba("Madrid, móvil: se puede tocar con el dedo", g.locator("#leyt").bounding_box()["height"] >= 44)
        g.click("#leyt"); comprueba("Madrid, móvil: al tocarla se despliega", g.is_visible("#leyc"))
        comprueba("Madrid: la leyenda no tapa el zoom", g.evaluate("document.querySelector('#ley').getBoundingClientRect().right <= document.querySelector('.zoom').getBoundingClientRect().left"))
        def mide(*m):
            g = abre("/", 390, xml={"trafico": medidores(*m)}); return g.evaluate(TRAMOS)["tramos"], g
        C = g.evaluate("semaforos.cruces()"); dos = [c for c in C if c["car"][0] and c["car"][1]]; print("      cruces con dos calles medidas:", len(dos), "· con una:", sum(bool(c["car"][0]) != bool(c["car"][1]) for c in C))
        comprueba("Fase: hay cruces con las dos calles medidas", len(dos) > 500)
        comprueba("Fase: las fases suman el ciclo y nadie baja de 12 s", all(sum(v for _, v, _ in c["turnos"]) + (7 if c["turnos"][1][2] == 0 else 5 * len(c["turnos"])) == c["c"] and min(v for _, v, _ in c["turnos"]) >= 12 for c in C))
        comprueba("Fase: la calle más cargada recibe más verde", all((c["turnos"][0][1] - c["turnos"][1][1]) * (c["car"][0]["y"] - c["car"][1]["y"]) >= 0 for c in dos if c["car"][0]["y"] + c["car"][1]["y"] > .02))
        def cruce(*m):
            """Ficha de Velázquez - Goya con medidores (calle, desplazamiento en metros, intensidad, error) junto al cruce."""
            x, y = next((float(f["utm_x"]), float(f["utm_y"])) for f in filas if re.fullmatch(r"\s*VELAZQUEZ\s*-\s*GOYA\s*", f[NOMBRE]))
            g = abre("/", 390, xml={"trafico": "<pms><fecha_hora>01/02/2020 07:05:00</fecha_hora>" + "".join(f"<pm><descripcion>{d}</descripcion><intensidad>{i}</intensidad><intensidadSat>2000</intensidadSat><error>{e}</error><nivelServicio>0</nivelServicio><st_x>{coma(x+dx)}</st_x><st_y>{coma(y+dy)}</st_y></pm>" for d, dx, dy, i, e in m) + "</pms>"})
            busca(g, "velazquez goya"); return g.inner_text("#info")
        V, G = ("VELAZQUEZ S-N", 5, 70), ("GOYA E-O", 70, -5)
        t = cruce((*V, 900, "N"), (*G, 300, "N")); comprueba("Fase: la ficha dice las dos cargas y la hora", "45 %" in t and "15 %" in t and "07:05" in t and "No es el estado real" in t)
        t = cruce((*V, 900, "N"), (*G, 300, "S")); comprueba("Fase: un medidor con error no cuenta", "ajustado solo con una" in t and "15 %" not in t)
        t = cruce(("ALCALA E-O", 0, -900, 900, "N")); comprueba("Fase: sin medidores en sus calles, reparto fijo", "reparto fijo" in t)
        t, g = mide(("SEPULVEDA N-S (A-B)", 0), ("SEPULVEDA S-N (B-A)", 3)); t.sort(key=lambda x: x["v"])
        comprueba("Tráfico: dos sentidos, cada uno a la derecha de su marcha", [x["v"] for x in t] == [0, 3] and t[0]["este"] < 0 < t[1]["este"])
        comprueba("Tráfico: la leyenda da la fecha si la medición no es de hoy", "01/02/2020" in g.inner_text("#ley") and "07:05" in g.inner_text("#ley"))
        g.route("**/trafico.xml", lambda r: r.fulfill(status=502)); g.evaluate("semaforos.auto()"); g.wait_for_timeout(500)
        comprueba("Tráfico: si falla la actualización se conserva y se avisa", len(g.evaluate(TRAMOS)["tramos"]) == 2 and "No se ha podido actualizar" in g.inner_text("#ley"))
        t, g = mide(("SEPULVEDA", 1)); e = g.evaluate(TRAMOS)["estimados"]
        comprueba("Tráfico: lo estimado hereda el nivel del medidor y no pasa de 1 km por lado", e and {x["v"] for x in e} == {1} and sum(x["largo"] for x in e) <= 1701)
        comprueba("Tráfico: sin sentido, una línea", [(x["v"], x["lado"]) for x in t] == [(1, 0)])
        t, g = mide(("SEPULVEDA N-S", 1), ("SEPULVEDA N-S", 2)); comprueba("Tráfico: mismo sitio y sentido, el peor nivel", [(x["v"], x["lado"]) for x in t] == [(2, 0)])
        t, g = mide(("SEPULVEDA N-S AVERIADO", 3)); comprueba("Tráfico: un medidor con error no colorea la calle y se dice", t == [] and g.evaluate(TRAMOS)["estimados"] == [] and "1 con error, sin usar" in g.text_content("#inc"))
        t, g = mide(("(CARRIL BUS) SEPULVEDA N-S", 3)); comprueba("Tráfico: el carril bus no colorea la calle", t == [] and g.evaluate(TRAMOS)["estimados"] == [])
        g = abre("/", 390, xml={"estado": real("EstadosCruces-vacio.xml"), "nocom": real("CrucesNoComunican-vacio.xml")}); pie = g.text_content("#inc")
        comprueba("Madrid, XML reales vacíos: sin incidencias", "Averías: ninguna" in pie and "Sin conexión: ninguna" in pie)
        g = abre("/", 390, xml={"estado": todos})
        comprueba("Madrid: cada cruce se empareja consigo mismo", g.evaluate("document.querySelectorAll('#inc details')[0].querySelectorAll('button').length") == CRUCES)
        g = abre("/", 390, servidor=False)
        comprueba("Madrid sin tráfico: nada coloreado y se dice", g.evaluate(TRAMOS)["tramos"] == [] and "Sin datos de tráfico" in g.inner_text("#ley"))
        g.set_input_files("#file", {"name": "descarga.xml", "mimeType": "text/xml", "buffer": real("CrucesNoComunican.xml").encode()}); g.wait_for_timeout(500)
        comprueba("Madrid: carga manual distingue sin conexión de averías", "Sin conexión: 2" in g.text_content("#inc"))
        g = abre("/", 390, servidor=False); q = g.evaluate("semaforos.puntos()")
        comprueba("Madrid: están todos los semáforos y pasos de OpenStreetMap", len(q) == 14326 and "OpenStreetMap" in g.inner_text("#info"))
        busca(g, "velazquez goya"); comprueba("Madrid: la ficha del cruce cuenta sus semáforos", "En OpenStreetMap:" in g.inner_text("#info"))
        g.evaluate("document.querySelector('#info .top button').click()"); g.select_option("#dis", "2"); g.wait_for_timeout(300)
        for _ in range(5): g.click("#zi")
        g.wait_for_timeout(300); caja = g.locator("#map").bounding_box()
        def solo(o, Q): return o.get("cruce") is None and 20 < o["x"] < 300 and 90 < o["y"] < caja["height"] - 40 and all(k.get("cruce") is None or abs(k["x"]-o["x"]) + abs(k["y"]-o["y"]) > 20 for k in Q)
        Q = g.evaluate("semaforos.puntos()"); o = next((o for o in Q if solo(o, Q)), None)
        for _ in range(12):
            if o: break
            g.focus("#map")
            for _ in range(5): g.keyboard.press("ArrowRight")
            g.wait_for_timeout(200); Q = g.evaluate("semaforos.puntos()"); o = next((o for o in Q if solo(o, Q)), None)
        if o: g.mouse.click(caja["x"] + o["x"], caja["y"] + o["y"]); g.wait_for_timeout(300)
        porcruce = {}
        for k in q:
            if k.get("cruce"): porcruce.setdefault(k["cruce"], {}).setdefault(k["eje"], set()).add(k["fase"])
        comprueba("Madrid: cada punto tiene color y los de una calle van a la vez", all(k["fase"] in "rav" for k in q) and all(len(f) == 1 for e in porcruce.values() for f in e.values()))
        comprueba("Madrid: nunca hay verde en las dos calles de un cruce", sum(len(e) == 2 for e in porcruce.values()) > 800 and not any(len(e) == 2 and "r" not in e[0] | e[1] for e in porcruce.values()))
        # calles de nombre distinto que se cortan a más de 35 grados: nunca comparten turno, en ningún cruce de la ciudad
        def rumbo(P): t = [2*math.atan2(k["u"][1], k["u"][0]) for k in P]; return math.atan2(sum(map(math.sin, t)), sum(map(math.cos, t)))/2
        cruza, malas, G = 0, [], {}
        for k in q:
            if k.get("calle") and k.get("u") and not re.match(r"(Plaza|Glorieta|Puerta|Plazuela)\b", k["calle"]): G.setdefault(k["grupo"], {}).setdefault(k["calle"], []).append(k)
        for c, calles in G.items():
            for a, b in itertools.combinations(calles, 2):
                d = abs(rumbo(calles[a]) - rumbo(calles[b])) % math.pi
                if math.degrees(min(d, math.pi - d)) > 35:
                    cruza += 1
                    if {k["eje"] for k in calles[a]} & {k["eje"] for k in calles[b]}: malas.append((c, a, b))
        comprueba(f"Madrid: {cruza} parejas de calles que se cortan y ninguna comparte turno {malas[:3]}", cruza > 2000 and not malas)
        rey = next(c for c in g.evaluate("semaforos.cruces()") if c["id"] == "208")
        comprueba("Madrid: la plaza de Cristo Rey tiene cuatro turnos", len(rey["turnos"]) == 4 and any(len(c) == 2 for c in rey["calles"]))
        comprueba("Madrid: la leyenda plegada dice que el color es simulado", not g.is_visible("#leyc") and "color simulado" in g.inner_text("#leyt"))
        comprueba("Madrid: un semáforo sin cruce oficial cerca también se puede tocar", o and "Punto de OpenStreetMap" in g.inner_text("#info") and "simulados" in g.inner_text("#info"))
        g = abre("/", 390, "dark", servidor=False); busca(g, "velazquez goya")
        comprueba("Madrid sin servidor: ciclo simulado", "Ciclo simulado" in g.inner_text("#info"))
        g.screenshot(path=CAP/"madrid-artefacto.png")
        for tema in ("light", "dark"):
            for ancho in (390, 1200):
                g = abre("/", ancho, tema, servidor=False)
                g.set_input_files("#file", {"name": "pm.xml", "mimeType": "text/xml", "buffer": real("pm.xml").encode()}); g.wait_for_timeout(500)
                if tema == "light": comprueba(f"Leyenda a {ancho} px: {'abierta' if ancho > 760 else 'plegada'}", g.is_visible("#leyc") == (ancho > 760))
                g.screenshot(path=CAP/f"madrid-trafico-{ancho}-{tema}.png")
                busca(g, "velazquez goya"); g.screenshot(path=CAP/f"madrid-trafico-{ancho}-{tema}-cerca.png")
        g = abre("/espana", 390, servidor=False)
        comprueba("España: 102.903 puntos", "102.903 puntos en 1.183 municipios" in g.inner_text("#info"))
        g.screenshot(path=CAP/"espana.png")
        comprueba("España: el filtro de comunidad se lee entero", g.evaluate("(()=>{const s=document.querySelector('#com'),e=document.createElement('span');e.style.cssText='position:absolute;font:'+getComputedStyle(s).font;e.textContent=s.selectedOptions[0].text;document.body.append(e);const c=getComputedStyle(s),w=e.offsetWidth;e.remove();return w<=s.clientWidth-parseFloat(c.paddingLeft)-parseFloat(c.paddingRight)})()"))
        # panel plegable en móvil
        esp = g
        for ruta, texto in (("/", "simulados"), ("/espana", "Al acercarte")):
            g = abre(ruta, 390, servidor=False, desplegar=False); alto = lambda: g.locator("footer").bounding_box()["height"]; a = alto(); m = g.locator("#map").bounding_box()["height"]
            comprueba(f"Móvil {ruta}: el panel empieza plegado y deja el título ({a:.0f} px)", a < 90 and g.is_visible("#info h2") and texto not in g.inner_text("#info"))
            comprueba(f"Móvil {ruta}: plegado, sigue diciendo que el color es simulado", "simulado" in g.inner_text("main"))
            g.click("#info .pli"); g.wait_for_timeout(300)
            comprueba(f"Móvil {ruta}: al tocarlo se despliega y al repetir se pliega", texto in g.inner_text("#info") and g.locator("#map").bounding_box()["height"] < m and (g.click("#info .pli"), alto() == a)[1])
            g = abre(ruta, 1200, servidor=False, desplegar=False); comprueba(f"Ancho {ruta}: el panel no se pliega", texto in g.inner_text("#info") and not g.is_visible("#info .pli"))
        g = esp
        # turnos de España: reglas en casos simples y fichero completo
        sys.path.insert(0, str(RAIZ/"scripts")); import preparar_turnos as pt
        def T(*L): return pt.turnos([(i, x, y, [(n, 3, False, math.radians(a))]) for i, (x, y, n, a) in enumerate(L)], 0, 0)[1]
        t = T((20, 0, "A", 0), (-20, 0, "A", 0), (0, 20, "B", 90), (0, -20, "B", 90)); comprueba("Turnos: en una cruz, cada calle el suyo", t[0] == t[1] != t[2] == t[3])
        t = T((20, 0, "A", 0), (-20, 0, "A2", 5), (0, 20, "B", 90), (20, 20, "C", 45)); comprueba("Turnos: la que cambia de nombre sigue junta y las que cortan van aparte", t[0] == t[1] and len({t[0], t[2], t[3]}) == 3)
        t = T((-25, 0, "A", 0), (-25, 10, "B", 90), (25, 10, "C", 88)); comprueba("Turnos: dos paralelas comparten el suyo", t[1] == t[2] != t[0])
        def solapan(E): return any(a < c + d and c < a + b for (a, b), (c, d) in itertools.combinations([(i, v + pt.AMBAR) for i, v in E], 2))
        E = [pt.reparto(c) for k in range(2, 7) for c in itertools.combinations_with_replacement(range(6), k)]
        comprueba("Turnos: los verdes no se solapan, caben en el ciclo y duran 12 s o más", not any(solapan(e) or min(v for _, v in e) < 12 or e[-1][0] + e[-1][1] + 6 != c for c, e in E))
        tur, pun = ({r["ine"]: r for r in csv.DictReader(open(RAIZ/"web"/f, newline="", encoding="utf-8"))} for f in ("turnos.csv", "puntos.csv"))
        comprueba("Turnos: hay uno para cada punto de España", tur.keys() == pun.keys() and all(len(tur[i][k]) == len(pun[i]["clase"]) for i in pun for k in ("inicio", "verde", "turno")))
        busca(g, "valladolid"); comprueba("España: ficha de Valladolid", "3.657 puntos" in g.inner_text("#info"))
        g.select_option("#modo", "barcelona"); g.wait_for_timeout(1500)
        comprueba("España: inventario de Barcelona", "30.954" in g.inner_text("#info"))
        g.screenshot(path=CAP/"barcelona.png")
        comprueba("Sin desbordamiento horizontal en móvil", g.evaluate("document.documentElement.scrollWidth") <= 390)
        for k, dudosa in (("barcelona", False), ("malaga", False), ("zaragoza", True), ("bizkaia", True)):
            g.select_option("#modo", k); g.wait_for_timeout(300)
            comprueba(f"España: {k} {'avisa' if dudosa else 'no avisa'} de licencia sin confirmar", ("Licencia sin confirmar" in g.inner_text("#info")) == dudosa)

        # geolocalización: Puerta del Sol, Valladolid y fuera de los mapas
        def desde(ruta, lat, lon, permiso=True):
            c = nav.new_context(viewport={"width": 390, "height": 760}, geolocation={"latitude": lat, "longitude": lon, "accuracy": 20}, permissions=["geolocation"] if permiso else [])
            g = c.new_page(); g.on("pageerror", lambda e: comprueba(f"error de JavaScript con ubicación: {e}", False))
            g.route("**/fonts.g*/**", lambda r: r.abort()); g.route("**/config.json", lambda r: r.fulfill(status=404))
            g.goto(U + ruta); g.wait_for_selector("#msg", state="detached"); g.wait_for_timeout(1000); return g
        # proporción de píxeles morados en el centro del mapa
        MORADO = """()=>{const c=document.getElementById('map'),k=c.width/c.clientWidth,d=c.getContext('2d').getImageData(c.width/2-5*k,c.height/2-5*k,10*k,10*k).data;let n=0;for(let i=0;i<d.length;i+=4)if(d[i]>100&&d[i+2]>190&&d[i+1]<150)n++;return n/(d.length/4)}"""
        for ruta, nombre, lat, lon in (("/", "Madrid", 40.4169, -3.7035), ("/espana", "España", 41.6523, -4.7245)):
            g = desde(ruta, lat, lon); comprueba(f"{nombre}: se abre centrado en el usuario", g.evaluate(MORADO) > .9)
            g.click("#zr"); g.wait_for_timeout(200); antes = g.evaluate(MORADO); g.click("#yo"); g.wait_for_timeout(500)
            comprueba(f"{nombre}: el botón vuelve a la ubicación", antes < .9 and g.evaluate(MORADO) > .9)
            g = desde(ruta, 48.85, 2.35); comprueba(f"{nombre}: desde fuera avisa y no se mueve", "fuera" in g.inner_text("#pos") and g.evaluate(MORADO) == 0)
            g = desde(ruta, lat, lon, False); mudo = g.inner_text("#pos") == ""; g.click("#yo"); g.wait_for_timeout(300)
            comprueba(f"{nombre}: sin permiso solo avisa al pulsar el botón", mudo and "permiso" in g.inner_text("#pos"))

        # el mapa base no lleva color: teselas azules de prueba, y se mide la captura (los puntos sí son de color)
        AZUL = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGNYdfkDAASYAm4/MewZAAAAAElFTkSuQmCC")
        for tema in ("light", "dark"):
            g = abre("/espana", 390, tema); g.route("**/tile.openstreetmap.org/**", lambda r: r.fulfill(body=AZUL, content_type="image/png"))
            busca(g, "valladolid"); g.wait_for_timeout(600)
            color, luz = g.evaluate("""async b=>{const i=new Image();i.src='data:image/png;base64,'+b;await i.decode();const c=document.createElement('canvas');c.width=i.width;c.height=i.height;const x=c.getContext('2d');x.drawImage(i,0,0);const d=x.getImageData(0,0,c.width,c.height).data;let n=0,l=[];for(let k=0;k<d.length;k+=4){const p=[d[k],d[k+1],d[k+2]];if(p[2]-p[0]>25&&p[2]>=p[1])n++;l.push(p[1])}l.sort((a,b)=>a-b);return[n/l.length,l[l.length>>1]]}""", base64.b64encode(g.locator("main").screenshot()).decode())
            comprueba(f"España, tema {tema}: mapa base sin color ({color:.3f}) y {'claro' if tema == 'light' else 'oscuro'} ({luz})", color < .02 and (luz > 180 if tema == "light" else luz < 90))

        # GitHub Pages: sitio estático en una subcarpeta y XML directos del Ayuntamiento (aquí, muestras)
        subprocess.run([sys.executable, str(RAIZ/"scripts/preparar_pages.py"), str(tmp/"sitio/traffic-lights")], check=True, stdout=subprocess.DEVNULL)
        est = subprocess.Popen([sys.executable, "-m", "http.server", "8098", "--bind", "127.0.0.1", "-d", str(tmp/"sitio")], stderr=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
        try:
            for _ in range(50):
                try: urllib.request.urlopen("http://127.0.0.1:8098/"); break
                except OSError: time.sleep(.1)
            g = nav.new_page(viewport={"width": 390, "height": 760}); malas = []
            g.on("pageerror", lambda e: comprueba(f"error de JavaScript en Pages: {e}", False))
            g.on("response", lambda r: malas.append(r.url) if r.status >= 400 else None)
            g.route("**/fonts.g*/**", lambda r: r.abort())
            g.route("**/tile.openstreetmap.org/**", lambda r: r.fulfill(body=PNG, content_type="image/png"))
            xml = {"EstadosCruces": "", "CrucesNoComunican": real("CrucesNoComunican.xml"), "pm": real("pm.xml")}
            g.route("https://informo.madrid.es/**", lambda r: r.fulfill(body=xml[r.request.url.split("/")[-1][:-4]], content_type="application/xml", headers={"access-control-allow-origin": "*"}))
            g.goto("http://127.0.0.1:8098/traffic-lights/"); g.wait_for_selector("#leyc:not([hidden])", state="attached"); pie = g.text_content("#inc")
            comprueba("Pages, Madrid: datos directos y fichero vacío sin incidencias", "Averías: ninguna" in pie and "Sin conexión: 2" in pie and re.search(r"Tráfico: 4\.\d{3} medidores", pie) and "No se ha podido" not in pie)
            g.goto("http://127.0.0.1:8098/traffic-lights/"); g.wait_for_selector("#msg", state="detached"); g.wait_for_timeout(1000)
            comprueba("Pages: Madrid con todos los semáforos", g.evaluate("semaforos.puntos().length") == 14326)
            g.goto("http://127.0.0.1:8098/traffic-lights/espana.html"); g.wait_for_selector("#msg", state="detached"); g.select_option("#modo", "madrid"); g.wait_for_timeout(1000)
            a = g.get_by_text("Abrir el mapa detallado de Madrid")
            comprueba("Pages, España: enlaza al mapa de Madrid público", a.evaluate("a=>a.href") == "http://127.0.0.1:8098/traffic-lights/")
            comprueba(f"Pages: no falta ningún fichero {malas}", not malas)
        finally: est.terminate()
        nav.close()
finally:
    srv.terminate()
sys.exit(f"{len(fallos)} fallos" if fallos else 0)
