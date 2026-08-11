/**
 * Configuración estática de los proyectos disponibles en el dashboard.
 * El número real de veredas se obtiene en tiempo de ejecución desde
 * public/data/manifest.json; aquí solo se define la identidad de cada
 * proyecto y su archivo de datos asociado.
 *
 * Actualmente solo existe el proyecto Chocó Biogeográfico. La pantalla de
 * inicio y el resto del dashboard están diseñados para soportar múltiples
 * proyectos: para agregar uno nuevo, basta con añadir una entrada aquí y su
 * entrada correspondiente en scripts/config.py.
 */
export const PROYECTOS = [
  {
    id: 'choco-biogeografico',
    nombre: 'Chocó Biogeográfico',
    archivoDatos: 'choco-biogeografico.geojson',
    descripcion:
      'Proyectos de electrificación rural en la región del Chocó Biogeográfico, en alianza con ISA Impact y Fundación Bancolombia',
    acento: 'girasole-orange',
  },
]

export const UMBRAL_INICIAL = 35
export const UMBRAL_MINIMO = 0
export const UMBRAL_MAXIMO = 1000

export function obtenerProyectoPorId(id) {
  return PROYECTOS.find((p) => p.id === id) || null
}
