#!/usr/bin/env python3
"""Prepara la web estática para GitHub Pages, sin servidor.py.
Uso:  python3 scripts/preparar_pages.py <carpeta de salida>   (la carpeta no debe existir)
El navegador pide los XML directamente al Ayuntamiento, que permite leerlos desde otras webs (CORS)."""
import json, shutil, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from servidor import puntos_madrid

WEB = Path(__file__).resolve().parent.parent / "web"
BASE = "https://informo.madrid.es/informo/tmadrid/"
CONFIG = {
    "servidor": True,
    # Para uso ligero. Con muchas visitas, OpenStreetMap pide usar otro proveedor.
    "teselas": "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
    "datos": {"ave": BASE + "EstadosCruces.xml", "com": BASE + "CrucesNoComunican.xml", "tra": BASE + "pm.xml"},
    "madrid": "./",
}
# Pages sirve espana.html también como /espana
FICHEROS = ["index.html", "espana.html", "cruces.csv", "viario.csv", "municipios.csv", "puntos.csv", "turnos.csv", "limites.csv", "oficial.csv"]

if len(sys.argv) != 2:
    sys.exit(__doc__)
salida = Path(sys.argv[1])
salida.mkdir(parents=True)
for nombre in FICHEROS:
    shutil.copy(WEB / nombre, salida / nombre)
shutil.copy(WEB / "viario.csv", salida / "viario-madrid.csv")
(salida / "puntos-madrid.csv").write_bytes(puntos_madrid())
(salida / "config.json").write_text(json.dumps(CONFIG, indent=2), encoding="utf-8")
print(f"{len(FICHEROS) + 3} ficheros en {salida}")
