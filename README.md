# Dashboard Chocó Biogeográfico

Dashboard interno de la **Dirección de Proyectos de ISA Interconexión Eléctrica S.A.
Colombia** para consultar el área de influencia del programa **Chocó
Biogeográfico** (alianza de ISA, Fundación Bancolombia, Ecopetrol y el Plan
de expansión ISA — UPME), analizar las condiciones territoriales,
energéticas, sociales y de accesibilidad de las veredas involucradas, y
consultar el **puntaje de priorización de electrificación rural** (ya
calculado externamente) con apoyo de **ISA Impact**.

Uso interno. Sitio estático, sin backend ni base de datos, publicable en
GitHub Pages.

> **Nota de esta versión:** este proyecto es una adaptación del Dashboard
> plan de expansión ISA original (proyectos Nordeste, Aguaclara, Oriental y
> Amanecer) al nuevo esquema de datos de Chocó Biogeográfico. La estructura
> general del dashboard (pestañas, filtros, geovisor, ficha veredal) se
> mantiene; lo que cambió es la base de datos de origen: se agregaron
> columnas de alianzas/aliados y el puntaje de priorización ya viene
> calculado (este proyecto no lo recalcula). Ver la sección 21 para el
> detalle completo de diferencias.

---

## 1. Descripción del proyecto

El dashboard permite:

- Consultar el área de influencia del programa Chocó Biogeográfico.
- Analizar características territoriales, energéticas, sociales y de
  accesibilidad de las veredas del programa.
- Visualizar las veredas en un geovisor interactivo (Leaflet + OpenStreetMap).
- Consultar la ficha individual de cada vereda, incluyendo sus alianzas
  (ISA, Fundación Bancolombia, Chocó Biogeográfico, Ecopetrol, Plan de
  expansión ISA) y el detalle de su puntaje de priorización.
- Filtrar interactiva y globalmente la información del proyecto, incluyendo
  por aliado/área de influencia y por operador de Zona No Interconectada.
- Consultar el **puntaje de priorización de electrificación rural**, ya
  calculado en la fuente de datos, con su tabla, rankings y distribución.

Los datos de origen (CSV con geometrías WKT, ya en EPSG:4326) se procesan
**una sola vez, en el equipo de desarrollo**, con un script de Python. El
resultado son archivos GeoJSON y un manifiesto JSON estáticos que el sitio
publicado consume directamente, sin backend ni servicios externos de pago.

La pantalla de inicio está diseñada para soportar múltiples proyectos (como
en la versión original); actualmente solo existe el proyecto **Chocó
Biogeográfico**, mostrado como única tarjeta.

## 2. Tecnologías utilizadas

**Front-end**

- Vue.js 3 (Composition API) + Vite
- Tailwind CSS (modo oscuro por clase)
- Leaflet (geovisor) + OpenStreetMap
- ECharts (gráficos, con importación parcial para reducir el tamaño del bundle)
- TanStack Table para Vue (tabla de priorización)

**Preprocesamiento (solo en desarrollo)**

- Python 3.11+
- pandas, GeoPandas, Shapely, PyProj, NumPy

**Despliegue**

- GitHub Pages (sitio estático)
- GitHub Actions (despliegue automático)

## 3. Requisitos previos

- Node.js 20 o superior y npm.
- Python 3.11 o superior con `pip`.
- El CSV real de origen de Chocó Biogeográfico (ver sección 5; este
  repositorio ya incluye una copia funcional para que pueda probar de
  inmediato, pero en producción reemplácelo por la versión más reciente).
- Git y una cuenta de GitHub con permisos sobre el repositorio de destino.

## 4. Estructura de carpetas

```text
dashboard-choco-biogeografico/
├── .github/workflows/deploy-pages.yml   Workflow de despliegue en GitHub Pages
├── data/raw/                            Aquí se ubica el CSV real de origen (no versionado)
├── scripts/
│   ├── config.py                        Parámetros del preprocesamiento
│   └── preprocess_data.py               Script de preprocesamiento geoespacial
├── public/
│   ├── assets/                          Logo de Girasole (assets/logo-girasole.png)
│   └── data/                            GeoJSON + manifest.json generados
├── src/
│   ├── components/
│   │   ├── common/                      Encabezado, pestañas, tarjetas, estados
│   │   ├── filters/                     Filtros globales (incluye Influencia y Operador ZNI)
│   │   ├── charts/                      Envoltorio base de ECharts
│   │   ├── map/                         Geovisor y leyenda
│   │   ├── home/                        Selección de proyecto
│   │   ├── summary/                     Resumen General
│   │   ├── village/                     Análisis Veredal (mapa, buscador, ficha)
│   │   └── prioritization/              ISA Impact (umbral, tabla de priorización)
│   ├── composables/                     Estado centralizado y utilidades de Vue
│   ├── config/                          Configuración estática de proyectos
│   ├── services/                        Acceso a datos con caché en memoria
│   ├── utils/                           Funciones puras: formato, filtros, agregaciones, gráficos
│   ├── views/                           HomeView y DashboardView
│   ├── App.vue, main.js, style.css
├── .env.example
├── .gitignore
├── index.html
├── package.json
├── postcss.config.js
├── tailwind.config.js
├── vite.config.js
├── requirements.txt
└── README.md
```

## 5. Ubicación esperada del CSV de origen

Copie el CSV real dentro de `data/raw/`. El nombre completo cambia de fecha
en cada entrega (por ejemplo, empieza con `280726_...`), así que el script
busca cualquier archivo que **termine** con este sufijo:

```text
_VEREDAS_ISA_FUND_BANCOLOMBIA_CBG_UPME_SCORED_WITH_GEOMETRY.csv
```

Por ejemplo, todos estos nombres son válidos:

```text
data/raw/280726_VEREDAS_ISA_FUND_BANCOLOMBIA_CBG_UPME_SCORED_WITH_GEOMETRY.csv
data/raw/150926_VEREDAS_ISA_FUND_BANCOLOMBIA_CBG_UPME_SCORED_WITH_GEOMETRY.csv
```

**Importante:** deje un único archivo con ese sufijo en `data/raw/` en cada
ejecución. Si el script encuentra más de uno, se detiene y le pide conservar
únicamente el más reciente, para evitar procesar por error una versión
desactualizada.

Este archivo **no se versiona** en git (ver `.gitignore`) porque contiene
información interna. `data/raw/.gitkeep` mantiene la carpeta en el
repositorio. Este repositorio se entrega con una copia funcional del CSV ya
ubicada correctamente, para que pueda ejecutar el proyecto de inmediato.

## 6. Creación de entorno virtual de Python

**Windows (PowerShell)**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

## 7. Instalación de dependencias Python

```powershell
pip install -r requirements.txt
```

(mismo comando en macOS/Linux, con el entorno virtual activado)

## 8. Ejecución del preprocesamiento

Con el CSV ya ubicado en `data/raw/`:

```powershell
python scripts/preprocess_data.py
```

```bash
python3 scripts/preprocess_data.py
```

El script valida exhaustivamente los datos (ver sección 17) y, si todo es
correcto, genera los archivos estáticos en `public/data/`. Si encuentra un
problema, se detiene sin generar archivos parciales e imprime el archivo, la
fila, el código de vereda y la columna afectada.

## 9. Archivos generados

```text
public/data/manifest.json                Metadatos del proyecto (nombre, veredas, CRS, versión)
public/data/choco-biogeografico.geojson  Veredas con toda su información y el puntaje ya calculado
```

Este repositorio se entrega con estos archivos ya generados a partir del
CSV real, de modo que el dashboard funciona de inmediato con
`npm run dev`, sin necesidad de ejecutar Python primero. Vuelva a ejecutar
el script cuando reciba una nueva versión de los datos.

## 10. Instalación de dependencias Node

```powershell
npm install
```

## 11. Ejecución local

```powershell
npm run dev
```

Abra `http://localhost:5173`. En desarrollo local no es necesario configurar
`VITE_BASE_PATH`.

## 12. Compilación

```powershell
npm run build
```

Genera el sitio estático completo en `dist/`. Puede previsualizarlo con:

```powershell
npm run preview
```

## 13. Configuración de VITE_BASE_PATH

Antes de compilar para GitHub Pages, copie `.env.example` como `.env` y
defina el nombre exacto del repositorio:

```powershell
Copy-Item .env.example .env
```

```bash
cp .env.example .env
```

Edite `.env`:

```text
VITE_BASE_PATH=/nombre-del-repositorio/
```

Todas las rutas a datos, assets y el logo respetan automáticamente esta base
mediante `import.meta.env.BASE_URL`.

## 14. Despliegue en GitHub Pages (manual)

1. Configure `VITE_BASE_PATH` como se indica en la sección 13.
2. Ejecute `npm run build`.
3. Publique el contenido de `dist/` en la rama o mecanismo que su
   organización use para GitHub Pages (por ejemplo, con `gh-pages` o subiendo
   `dist/` a la rama configurada en Settings → Pages).
4. En GitHub, active Pages con origen "GitHub Actions" o la rama
   correspondiente, según el método elegido.

## 15. Despliegue mediante GitHub Actions

El workflow `.github/workflows/deploy-pages.yml` automatiza el despliegue:

1. Se ejecuta en cada `push` a `main` (o manualmente desde la pestaña
   Actions).
2. Instala dependencias, compila el sitio con
   `VITE_BASE_PATH=/<nombre-del-repositorio>/` (tomado automáticamente del
   nombre del repositorio) y publica `dist/` con `actions/deploy-pages`.
3. Requiere que, en Settings → Pages, la fuente esté configurada como
   **GitHub Actions**.

Los archivos generados por el preprocesamiento de Python (`public/data/*`)
deben existir en el repositorio para que el workflow los incluya en la
compilación; este proyecto no ejecuta Python en GitHub Actions. Ya se
incluyen en este repositorio; vuelva a generarlos localmente y haga commit
cuando actualice los datos.

## 16. Ubicación del logo

Copie el logo real con este nombre exacto:

```text
public/assets/logo-girasole.png
```

Si el archivo no existe, el encabezado muestra el texto alternativo "GS"
sin romper el diseño ni mostrar íconos de imagen rota. Vea también
`public/assets/README.md`.

## 17. Reglas de validación

El script `scripts/preprocess_data.py` valida, entre otras reglas:

- `VER_CCDGO` único dentro del archivo.
- `PDET`, `ZOMAC` únicamente `SI` o `NO`.
- `ISA`, `FUNDACION`, `CBG`, `ECP`, `UPME`, `OPERADOR_ZNI` únicamente `0` o
  `1` (no son excluyentes entre sí; una vereda puede tener varias en 1).
- `NIVEL_SEGURIDAD` únicamente `MUY BAJO`, `BAJO`, `MEDIO` o `ALTO`.
- `VSS_GIRASOLE` entero, no negativo, no vacío.
- Porcentajes (incluyendo `DENSIDAD`) entre 0 y 100; `-1` o vacío significa
  "No disponible".
- Distancias no negativas; `-1` o vacío significa "No disponible";
  `DISTANCIA_MINIMA ≤ DISTANCIA_PROMEDIO ≤ DISTANCIA_MAXIMA`.
- `RUNAP_CATEGORIA`, `RUNAP_NOMBRE`, `CONSEJO_COMUNITARIO`,
  `RESGUARDO_INDIGENA`: deben ser el texto `"NO"` (ausencia) o un
  diccionario Python interpretado con `ast.literal_eval` (nunca `eval`); no
  admiten vacíos, nulos, `-1` ni `0`.
- El puntaje de priorización y sus 8 componentes (`INFLUENCIA_PUNTAJE`,
  `VSS_PUNTAJE`, `DISTRIBUCION_PUNTAJE`, `TERRITORIO_PUNTAJE`,
  `RUNAP_PUNTAJE`, `ETNICO_PUNTAJE`, `SEGURIDAD_PUNTAJE`,
  `DISTANCIA_PUNTAJE`, `puntaje`) se **validan pero no se recalculan**:
  deben estar entre 0 y 100, o ser `-1`/vacío para "No disponible".
- Geometrías: se repara con `make_valid` cuando son inválidas, se conservan
  solo componentes poligonales. El CSV ya entrega la geometría en
  EPSG:4326; se proyecta temporalmente a EPSG:9377 solo para simplificar
  con una tolerancia métrica, y se vuelve a EPSG:4326 para el archivo final.

Cualquier incumplimiento detiene el proceso e imprime el archivo, la fila, el
`VER_CCDGO`, la `VEREDA`, la columna y el valor encontrado.

## 18. Parámetro de simplificación

La tolerancia de simplificación geométrica se define en
`scripts/config.py`:

```python
SIMPLIFY_TOLERANCE_METERS = 20
```

Auméntela para geometrías más livianas (menor detalle) o redúzcala para
mayor fidelidad (archivos más pesados). Se aplica proyectando temporalmente
a EPSG:9377 (unidades métricas) con `preserve_topology=True`, y luego se
vuelve a EPSG:4326.

## 19. Umbral de ISA Impact

En la pestaña **ISA Impact**, el umbral mínimo de viviendas sin energía:

- Inicia en **25**, con rango de **0 a 500** y paso de 1.
- Una vereda es elegible (se muestra en esta pestaña) cuando
  `VSS_GIRASOLE > umbral`.
- **El puntaje de priorización ya viene calculado en los datos de origen.**
  Este umbral es únicamente un filtro visual sobre qué veredas se muestran;
  no recalcula ni normaliza ningún puntaje.
- El valor inicial puede ajustarse en `src/config/projects.js`
  (`UMBRAL_INICIAL`, `UMBRAL_MINIMO`, `UMBRAL_MAXIMO`).

## 20. Filtro de Influencia y Operador ZNI

- **Influencia** (selección múltiple): agrupa `ISA`, `FUNDACION`, `CBG`,
  `ECP` y `UPME`. Como una vereda puede tener varias de estas banderas
  activas a la vez, la coincidencia dentro de este filtro es "cualquiera de
  las seleccionadas" (OR), igual que Departamento o Municipio.
- **Operador ZNI** (selección única Sí/No): corresponde a
  `OPERADOR_ZNI`.
- Las etiquetas visibles de cada bandera están centralizadas en
  `src/utils/filtering.js` (`OPCIONES_INFLUENCIA`) y en
  `scripts/config.py` (`ETIQUETAS_INFLUENCIA`), por si necesita ajustarlas.

## 21. Diferencias frente al Dashboard plan de expansión ISA original

Esta versión reemplaza el esquema de datos de los proyectos Nordeste,
Aguaclara, Oriental y Amanecer por el esquema de Chocó Biogeográfico. La
estructura del dashboard (pestañas, filtros, geovisor, ficha veredal, tabla
de priorización) se mantiene; lo que cambió:

| Aspecto | Versión original | Esta versión (Chocó Biogeográfico) |
| --- | --- | --- |
| Fuente de datos | 4 CSV, uno por proyecto | 1 CSV, nombre con fecha variable |
| CRS de origen | EPSG:9377 | EPSG:4326 (ya no requiere reproyección inicial) |
| `ISA_AID` | `SI`/`NO` | Reemplazada por `ISA` (`0`/`1`), agrupada en el filtro "Influencia" |
| Nuevas columnas | — | `FUNDACION`, `CBG`, `ECP`, `UPME`, `OPERADOR_ZNI`, `DENSIDAD` |
| Columna eliminada | `LONGITUD_LINEAS_DISTRIBUCION` | Ya no existe; se quitó de la ficha veredal |
| Ausencia en columnas tipo diccionario | `0` | `"NO"` |
| Puntaje de priorización | Se calculaba en el dashboard (normalización min-máx) | **Ya viene calculado** en 9 columnas (`*_PUNTAJE` + `puntaje`); el dashboard solo lo muestra |
| Clasificación Alta/Media/Baja | Sí, con umbrales fijos | Eliminada; el puntaje real no llega a 100, así que solo se muestra el valor numérico |
| Panel de metodología de cálculo | Sí | Eliminado (no hay cálculo que explicar) |
| Pantalla de inicio | 4 tarjetas de proyecto | 1 tarjeta (Chocó Biogeográfico); lista para agregar más proyectos |

## 22. Solución de problemas frecuentes

**"No se encontró ningún archivo CSV en data/raw/ que termine con el sufijo esperado"**
Verifique que el CSV esté en `data/raw/` y que su nombre termine exactamente
con `_VEREDAS_ISA_FUND_BANCOLOMBIA_CBG_UPME_SCORED_WITH_GEOMETRY.csv`.

**"Se encontraron varios archivos CSV que coinciden con el sufijo esperado"**
Deje un único archivo en `data/raw/` (el más reciente) y elimine las
versiones anteriores.

**El script se detiene con un error de validación**
Lea el mensaje completo: indica el archivo, la fila, el `VER_CCDGO`, la
`VEREDA`, la columna y el valor problemático. Corrija el dato en el CSV de
origen y vuelva a ejecutar el script.

**El sitio publicado muestra un error al cargar los datos**
Confirme que `public/data/manifest.json` y `public/data/choco-biogeografico.geojson`
existen y que `VITE_BASE_PATH` coincide exactamente con el nombre del
repositorio (incluyendo barras al inicio y al final).

**El logo no aparece**
Confirme que el archivo está en `public/assets/logo-girasole.png`. Si no
existe, el texto alternativo "GS" es el comportamiento esperado, no un
error.

**El mapa no muestra el mosaico base de OpenStreetMap**
Verifique la conexión a internet del navegador y que no exista un proxy o
firewall corporativo bloqueando `tile.openstreetmap.org`. Los polígonos de
las veredas se renderizan igualmente aunque el mosaico base no cargue.

**Errores de permisos en PowerShell al activar el entorno virtual**
Ejecute PowerShell como administrador y, si es necesario,
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` antes de activar el
entorno virtual.
