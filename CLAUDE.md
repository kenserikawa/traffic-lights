# Semáforos de Madrid y España

Dos mapas interactivos de semáforos, en español, pensados primero para móvil. Son HTML, CSS y JavaScript sin framework, sin dependencias y sin compilación. Los servía hasta ahora un artefacto de claude.ai; `servidor.py` añade los datos en directo.

## Comandos

- Arrancar: `python3 servidor.py` (solo biblioteca estándar). Madrid en http://localhost:8000 y España en http://localhost:8000/espana
- Probar: `python3 pruebas/probar.py` (antes: `pip install -r requirements-dev.txt && playwright install chromium`). No usa internet.
- Regenerar datos: `python3 scripts/preparar_cruces.py`, `preparar_viario.py`, `preparar_espana.py`. Sin argumentos usan `fuentes/`.

Variables de `servidor.py`: `PUERTO`, `HOST` (por defecto solo este equipo), `TESELAS` (mapa base de España; vacío = viario propio) y `DATOS_URL`.

## Estructura

- `web/index.html`: mapa de Madrid. `web/espana.html`: mapa de España. Cada uno lleva dentro su CSS y su script.
- `web/*.csv`: datos generados. No editar a mano; cambia el script y regenera.
- `fuentes/`: originales. No modificar.
- `scripts/`: de `fuentes/` a `web/`. `pruebas/`: prueba de navegador con datos de ejemplo y XML reales (`pruebas/muestras/`: `pm.xml` y los `-vacio` son del 23/12/2026; `EstadosCruces.xml` del 06/03/2026 y `CrucesNoComunican.xml` del 30/12/2025, de archive.org).

`web/espana.html` nació copiando funciones de `web/index.html` (lector CSV, teselas, viario, rótulos, gestos). Ya son independientes: si arreglas algo compartido, hazlo en los dos.

## Reglas que no hay que romper

- **Las fases rojo, ámbar y verde son SIMULADAS.** No hay ninguna fuente pública conocida del estado real. La interfaz debe decirlo siempre. En Madrid solo son reales las averías, los cruces sin conexión y el tráfico.
- **Punto no es semáforo ni cruce.** Cero puntos en OpenStreetMap no significa que un municipio no tenga semáforos.
- **No sumar ni comparar inventarios oficiales.** Madrid cuenta cruces, València y Zaragoza reguladores, Málaga solo acústicos, Barcelona elementos de todo tipo (aquí se filtran las ópticas).
- **Mantener la atribución** a OpenStreetMap (ODbL), IGN y los ayuntamientos.
- Los valores que vienen de ficheros se pintan con `textContent`, nunca como HTML.

## Interfaz

- En móvil: cabecera, mapa y ficha apilados. Desde 760 px (o con el móvil en horizontal), panel a la izquierda y mapa a toda la altura. Nada tapa el mapa salvo la leyenda y el zoom, así que `fit()` y `go()` no compensan paneles.
- En móvil el panel de abajo se pliega y deja el título (`pliega()`): el resumen empieza plegado y la ficha de un semáforo, abierta. Plegado, el aviso de color simulado sigue en el mapa: en la leyenda (Madrid) o junto a la atribución (España).
- Color con sentido: rojo, ámbar y verde solo para la fase; azules, naranja y rojo para el tráfico. Los controles son neutros (`--field`, `--press`), sin bordes; lo que flota sobre el mapa lleva `--lift`.
- `luz()` dibuja la cabeza del semáforo (dos focos para peatones) y su ciclo; `fila()`, las listas; `ico()`, los iconos del `<svg>` del principio. Averiado, sin conexión y semáforo usan el mismo símbolo en el mapa, la leyenda y el pie.
- El mapa base es siempre blanco o casi negro, también en España: `base()` pasa las teselas a gris y en oscuro las invierte, con modos de mezcla y no con `ctx.filter`, que no va en todos los Safari.
- `ubica()` centra el mapa en el usuario al abrir (si da permiso y no ha movido ya el mapa) y con el botón `#yo`; si está fuera de la zona, lo dice y no se mueve. Su punto es morado (`--yo`) para no confundirse con tráfico ni fases. Solo va con HTTPS o en localhost.
- Al abrir una ficha desde una lista el foco va a su título (`foco()`), y al cerrarla, al mapa. Controles de 44 px como mínimo.

## Cómo funciona

- Proyección Mercator escalada para que una unidad sea un metro en Madrid; `z` son píxeles por metro. `px(lon)` y `py(lat)` convierten.
- La página pide `config.json`. Si responde `{"servidor": true}`, España usa teselas y Madrid relee los XML cada 5 minutos. Si da 404, funciona como artefacto: viario propio y carga manual de XML.
- Actualización diaria: `.github/workflows/actualizar.yml` ejecuta `scripts/actualizar_cruces.py`, que regenera `web/cruces.csv` y cambia el mes y el recuento en `web/index.html`; si cambias esos textos, ajusta `textos()`. El CSV original no está en git, y las pruebas necesitan `fuentes/cruces_11-2026.csv`.
- GitHub Pages: `scripts/preparar_pages.py` genera el sitio y un `config.json` con `datos` (direcciones de los XML, que admiten CORS) y `madrid` (enlace desde España). Las rutas deben ser relativas: la web cuelga de `/traffic-lights/`.
- `DUDOSA` en `web/espana.html`: inventarios con licencia sin confirmar; la ficha lo avisa. Quita uno solo si se confirma su licencia, y actualiza también el README.
- `trazado` en los CSV: enteros en grados × 1e5, longitud y latitud alternas; el primer par es absoluto y el resto, diferencias.
- Tráfico (Madrid): `tramos()` asigna cada medidor de `pm.xml` a la calle más cercana (20 m como máximo) y colorea hasta 150 m a cada lado; de ahí a 1 km, si no hay otro medidor antes, el color es estimado (`est`, más apagado) y pasa a las líneas de la misma calle que siguen de frente (`sigue()`). Colores `--t0` a `--t3`: dos azules (fluido, lento), naranja (retenciones) y rojo (congestión). Lo que no se mide lleva el azul tenue de `--road` y la leyenda lo llama «Sin medidor»: no debe confundirse con fluido. La leyenda (`#ley`) empieza plegada por debajo de 760 px. El mapa base de Madrid es siempre el viario propio, en blanco o casi negro, con los rótulos por encima del tráfico. Si la línea tiene medidores de los dos sentidos («N-S», «E-O» en el nombre), dibuja dos, cada una a la derecha de su marcha; si no, una. No cuentan los de carril bus ni los que el Ayuntamiento marca con `<error>S</error>`. Cada punto lleva el color simulado que verían los coches de su calle (`luces()`): los que no tienen cruce oficial cerca forman uno propio con sus vecinos. La leyenda dice «color simulado» también plegada. En un cruce averiado de verdad no se simula. `window.semaforos` existe para las pruebas.
- Madrid enseña a la vez los cruces oficiales y todos los semáforos y pasos de OpenStreetMap (`puntos-madrid.csv`: la fila de Madrid de `puntos.csv`; no está en git, la saca `puntos_madrid()` en `servidor.py`, también para Pages). `puntos()` asigna cada uno al cruce oficial más cercano (60 m como máximo): tocarlo abre ese cruce o, si no hay, una ficha con un solo ciclo. Un cruce oficial solo lleva punto propio si OpenStreetMap no tiene los suyos. No agrupar los puntos en ninguno de los dos mapas: se quieren ver todos.
- `puntos.csv`: una fila por municipio. `clase`: a/b semáforo, c/d paso de peatones; la segunda letra de cada pareja es el otro sentido. `fase`: un carácter por punto, código − 35 = desfase en segundos.
- `viario.csv`, `clase`: 0 autovía, 1 su enlace, 2 principal, 3 secundaria, 4 terciaria, 5 resto. Solo calles para vehículos, noviembre de 2025. España la pide como `viario-madrid.csv`; el servidor sirve el mismo fichero.
- Simulación de Madrid: ciclo de 70, 90 o 120 s según la hora; `cargas()` busca por nombre los medidores de cada calle del cruce (250 m como máximo) y `plan()` reparte el verde según intensidad / saturación, o usa un reparto fijo si no los hay (ver `docs/superpowers/specs/2026-12-23-fase-estimada-design.md`); con onda verde a 50 km/h en la calle principal. España: ciclo de 90 s, o de 120 con cuatro turnos o más.
- Turnos (los dos mapas): las calles que se cortan nunca tienen verde a la vez. No fiarse del nombre oficial del cruce, que en las plazas solo trae la plaza: se mira en qué calle está cada semáforo. Comparten turno dos calles si una es la continuación de la otra o si son paralelas y no se tocan; el resto, uno cada una (seis como mucho). Es el método de netconvert (SUMO), con reparto y ciclo de Webster donde hay medidores. En Madrid lo hace `turnos()` en `web/index.html` (y `ejes()` suma al cruce los semáforos pegados aunque pasen de 60 m); en España, `scripts/preparar_turnos.py`, que escribe `turnos.csv`. Son las mismas reglas en dos lenguajes: si cambias una, cambia la otra.
- `turnos.csv`: misma fila y mismo orden que `puntos.csv`; un carácter por punto en cada columna. `inicio` y `verde`: posición en `LETRAS` × 2 segundos. `turno`: (turnos del cruce − 1) × 6 + turno. Regenerarlo pide los extractos de Geofabrik (1,5 GB, no están en git) y `pip install osmium openpyxl`. La columna `fase` de `puntos.csv` ya no se usa.

## Datos municipales en directo (Madrid)

Base: https://informo.madrid.es/informo/tmadrid/ — se renuevan cada 5 minutos.

- `EstadosCruces.xml`: apagados o en destellos. Vacío significa sin incidencias.
- `CrucesNoComunican.xml`: sin conexión con el centro de control. Misma estructura que la de averías, con `estado` «no comunica».
- `pm.xml`: medidores de tráfico. `nivelServicio` 0 fluido, 1 lento, 2 retenciones, 3 congestión. Coordenadas UTM 30N con coma decimal. Se descartan los registros sin `descripcion` (M-30).

El `codigo` de los XML es distrito × 1000 + número y **no** coincide con el `id` del CSV. `match()` empareja por distrito y nombre completo (único en cada distrito) y, si no hay ninguno igual, por nombres de calle; lo que no encaja sale como «Sin situar en el mapa».

## Sin verificar

- `match()` solo se ha probado con 6 cruces reales distintos (copias de archive.org, 2016-2026; los 6 encajan). El 23/12/2026 las dos listas en directo estaban vacías.
- El reparto de verde según el tráfico no se ha contrastado con los tiempos reales de ningún cruce.
- El Excel de `fuentes/` lo recopiló otra herramienta (Instict). Se comprobó que los recuentos municipales cuadran y no hay nodos repetidos, pero no se contrastó cada fuente original.

## Pendiente

1. Vigilar si con más incidencias reales aparece algún «Sin situar en el mapa».
2. Histórico: guardar averías y tráfico cada 5 minutos para saber qué cruces fallan más y dónde hay más atascos.
3. Pedir al Ayuntamiento los planes de tiempos de los cruces para una simulación más fiel.
4. Buscar otras ciudades con averías o tráfico en directo.
5. Antes de publicarlo para mucha gente: otro proveedor de teselas para España (el de OpenStreetMap es para uso ligero) y un servidor de producción.

## Artefactos de claude.ai (privados de su dueño)

- Madrid: https://claude.ai/artifact/3qETZoQnfrWpaoToiWJSyA — `index.html`, `cruces.csv`, `puntos-madrid.csv`, `viario.csv`
- España: https://claude.ai/artifact/Xd8eya3pU1SvirJ6NzedJp — `espana.html` como `index.html`, `viario.csv` como `viario-madrid.csv`, y `municipios.csv`, `puntos.csv`, `turnos.csv`, `limites.csv`, `oficial.csv`

Los cambios locales no llegan a los artefactos solos. Allí no se pueden cargar teselas ni datos de otros sitios.
