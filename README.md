# Semáforos de Madrid y España

## Empezar

Necesitas Python 3 y conexión a internet.

    python3 servidor.py

- Madrid: http://localhost:8000
- España: http://localhost:8000/espana

## Seguir con Claude Code

    cd semaforos
    git init && git add . && git commit -m "Punto de partida"
    claude

Claude Code lee `CLAUDE.md` al arrancar: ahí están la estructura, las reglas, lo que falta por verificar y los siguientes pasos. Primer mensaje recomendado:

> Lee CLAUDE.md, arranca el servidor y comprueba que los tres XML reales del Ayuntamiento se leen bien. Guarda una muestra de cada uno en pruebas/, dime cuántos cruces quedan sin situar y arregla el emparejamiento si hace falta.

## Pruebas

    python3 -m venv .venv && source .venv/bin/activate
    pip install -r requirements-dev.txt
    playwright install chromium
    python3 pruebas/probar.py

## Datos y licencias

| Fichero en `fuentes/` | Origen | Licencia |
|---|---|---|
| `cruces_MM-AAAA.csv` (no está en git; lo descarga `scripts/actualizar_cruces.py`) | Ayuntamiento de Madrid, [cruces semaforizados](https://datos.madrid.es/dataset/300275-0-cruces-semaforizados/downloads) | CC BY 4.0, según el Excel |
| `Semaforos-Espana-auditado.xlsx` | Recopilación de Instict, 23/12/2026; cada fuente en su hoja «Fuentes» | OpenStreetMap: ODbL. Resto: la de cada fuente |
| `madrid.graphml.gz` | Calles de OpenStreetMap, vía github.com/jaimetuesta/madrid-gps-routing (commit 87f517b) | Datos: ODbL. El repositorio no declara licencia propia; no se incluye su código |
| `es-atlas-municipios.json` | Límites del IGN, paquete npm es-atlas 0.6.0 | MIT, en `es-atlas-LICENSE` |

**Licencia sin confirmar:** los inventarios de Zaragoza, Girona, Irun, Sant Boi, Las Palmas y Bizkaia (en `web/oficial.csv`) no indican su licencia en la recopilación. Que estén aquí no significa que se puedan reutilizar: consulta a la fuente original antes de hacerlo. Los de Madrid, Barcelona, València, Málaga, Pamplona y Rivas figuran con licencia Creative Commons de atribución.

## GitHub Pages

Cada push a `master` publica la web (`.github/workflows/pages.yml`). `scripts/preparar_pages.py` genera la versión estática, y el navegador lee los XML directamente del Ayuntamiento, sin `servidor.py`.

Cada día, `.github/workflows/actualizar.yml` descarga los cruces de Madrid y los comprueba; si han cambiado (el Ayuntamiento los renueva cada mes), los guarda y vuelve a publicar. Si los datos no cuadran, falla y la web se queda como estaba. El resto de los datos no se actualiza solo.
