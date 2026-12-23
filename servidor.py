#!/usr/bin/env python3
"""Sirve el mapa sobre OpenStreetMap con averías, cruces sin conexión y tráfico del Ayuntamiento.
Uso:  python3 servidor.py   y abre http://localhost:8000
Solo expone el mapa y sus datos, y pide cada XML municipal como mucho una vez cada 5 minutos."""
import http.server, json, os, threading, time, urllib.request

BASE = os.environ.get("DATOS_URL", "https://informo.madrid.es/informo/tmadrid/")
DATOS = {"/estado.xml": "EstadosCruces.xml", "/nocom.xml": "CrucesNoComunican.xml", "/trafico.xml": "pm.xml"}
# Mapa base. Para mucho tráfico, OpenStreetMap pide usar otro proveedor: cambia aquí la dirección.
TESELAS = os.environ.get("TESELAS", "https://tile.openstreetmap.org/{z}/{x}/{y}.png")
PUERTO = int(os.environ.get("PUERTO", "8000"))
HOST = os.environ.get("HOST", "127.0.0.1")  # pon 0.0.0.0 para abrirlo a tu red
FICHEROS = {"/": ("index.html", "text/html"), "/index.html": ("index.html", "text/html"),
            "/cruces.csv": ("cruces.csv", "text/csv"), "/viario.csv": ("viario.csv", "text/csv"), "/viario-madrid.csv": ("viario.csv", "text/csv"),
            "/espana": ("espana.html", "text/html"),
            **{f"/{n}.csv": (f"{n}.csv", "text/csv") for n in ("municipios", "puntos", "turnos", "limites", "oficial")}}
AQUI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")
cache = {}
candados = {r: threading.Lock() for r in DATOS}

def dato(ruta):
    with candados[ruta]:
        t, xml = cache.get(ruta, (0.0, None))
        if xml is None or time.time() - t > 290:
            pet = urllib.request.Request(BASE + DATOS[ruta], headers={"User-Agent": "mapa-semaforos/1.1"})
            with urllib.request.urlopen(pet, timeout=20) as r:
                xml = r.read().strip()
            # el Ayuntamiento indica que un fichero vacío significa «sin incidencias»
            cache[ruta] = (time.time(), xml or b"<vacio/>")
        return cache[ruta][1]

def puntos_madrid():
    """La cabecera y la fila de Madrid de puntos.csv, para que su mapa no descargue los de todo el país."""
    with open(os.path.join(AQUI, "puntos.csv"), "rb") as f:
        return b"".join(l for l in f if l.startswith((b"ine,", b"28079,")))

class Mapa(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        ruta = self.path.split("?")[0]
        try:
            if ruta in DATOS:
                return self.envia(200, dato(ruta), "text/xml", "")
            if ruta == "/config.json":
                return self.envia(200, json.dumps({"servidor": True, "teselas": TESELAS}).encode(), "application/json")
            if ruta == "/puntos-madrid.csv":
                return self.envia(200, puntos_madrid(), "text/csv")
            if ruta in FICHEROS:
                nombre, tipo = FICHEROS[ruta]
                with open(os.path.join(AQUI, nombre), "rb") as f:
                    return self.envia(200, f.read(), tipo)
            self.envia(404, b"No encontrado", "text/plain")
        except OSError as e:
            print("Error:", e)
            self.envia(502, "No se pudo leer el dato".encode(), "text/plain")

    def envia(self, codigo, cuerpo, tipo, juego="; charset=utf-8"):
        self.send_response(codigo)
        self.send_header("Content-Type", tipo + juego)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        self.end_headers()
        self.wfile.write(cuerpo)

if __name__ == "__main__":
    print(f"Madrid: http://localhost:{PUERTO}   España: http://localhost:{PUERTO}/espana")
    http.server.ThreadingHTTPServer((HOST, PUERTO), Mapa).serve_forever()
