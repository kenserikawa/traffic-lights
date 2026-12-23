#!/usr/bin/env python3
"""Descarga los cruces del portal de datos abiertos de Madrid, los comprueba y regenera web/cruces.csv.
Uso: python3 scripts/actualizar_cruces.py
Si algo no cuadra termina con error y no toca web/. También pone el mes y el recuento en web/index.html."""
import csv, io, json, re, subprocess, sys, urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
API = "https://datos.madrid.es/api/3/action/package_show?id=300275-0-cruces-semaforizados"
COLUMNAS = {"id", "distrito", "descripcion", "fecha_inst", "longitud", "latitud"}
CAMBIO_MAXIMO = 0.05  # si el número de cruces varía más de un 5 %, que lo mire una persona
MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()


def baja(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=60) as r:
        return r.read()


def comprueba(filas, antes):
    """Devuelve el motivo por el que los datos no valen, o None."""
    if not filas or not COLUMNAS <= set(filas[0]):
        return "faltan columnas o no hay filas"
    if abs(len(filas) - antes) > antes * CAMBIO_MAXIMO:
        return f"había {antes} cruces y ahora vienen {len(filas)}"
    if len({f["id"] for f in filas}) != len(filas):
        return "hay identificadores repetidos"
    for f in filas:
        try:
            bien = 1 <= int(f["distrito"]) <= 21 and int(f["id"]) > 0 and f["descripcion"].strip() \
                and -3.95 < float(f["longitud"]) < -3.45 and 40.25 < float(f["latitud"]) < 40.70
        except (TypeError, ValueError, AttributeError):
            bien = False
        if not bien:
            return f"cruce con datos no válidos: {f}"


def textos(html, mes, total):
    """Cambia el mes de los datos y el recuento. Falla si la página ya no tiene esos textos."""
    fecha = rf"(?:{'|'.join(MESES)}) de \d{{4}}"
    for patron, nuevo in ((rf"(Cruces: Ayuntamiento de Madrid, ){fecha}", mes),
                          (rf"(con los datos municipales de ){fecha}", mes),
                          (r"(Mapa interactivo de los )[\d.]+(?= cruces)", f"{total:,}".replace(",", "."))):
        html, n = re.subn(patron, lambda m: m[1] + nuevo, html)
        if n != 1:
            sys.exit(f"web/index.html: se esperaba una coincidencia de {patron!r} y hay {n}")
    return html


def main():
    recursos = json.loads(baja(API))["result"]["resources"]
    url = next((r["url"] for r in recursos if r["format"].upper() == "CSV"), "")
    nombre = re.fullmatch(r"https://datos\.madrid\.es/.*/(cruces_(0[1-9]|1[0-2])-(20\d\d)\.csv)", url)
    if not nombre:
        sys.exit(f"dirección de descarga inesperada: {url!r}")
    datos = baja(url)
    filas = list(csv.DictReader(io.StringIO(datos.decode("utf-8-sig")), delimiter=";"))
    with open(RAIZ / "web/cruces.csv", encoding="utf-8", newline="") as f:
        antes = sum(1 for _ in csv.DictReader(f))
    if motivo := comprueba(filas, antes):
        sys.exit(f"{nombre[1]}: {motivo}. No se cambia nada.")
    pagina = RAIZ / "web/index.html"
    html = textos(pagina.read_text(encoding="utf-8"), f"{MESES[int(nombre[2]) - 1]} de {nombre[3]}", len(filas))
    origen = RAIZ / "fuentes" / nombre[1]
    origen.write_bytes(datos)
    subprocess.run([sys.executable, str(RAIZ / "scripts/preparar_cruces.py"), str(origen)], check=True)
    pagina.write_text(html, encoding="utf-8")
    print(f"{nombre[1]}: antes {antes}, ahora {len(filas)}")


if __name__ == "__main__":
    main()
