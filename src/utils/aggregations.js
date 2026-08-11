/**
 * Funciones puras de agregación sobre arreglos de features GeoJSON. No
 * dependen de Vue ni de componentes; reciben datos y devuelven estructuras
 * simples listas para alimentar tarjetas y gráficos.
 */

import { calcularCuantiles, asignarClase } from './quantiles'

function valoresValidos(features, campo) {
  return features
    .map((f) => f.properties[campo])
    .filter((v) => v !== null && v !== undefined)
}

export function calcularMetricasResumen(features) {
  const totalVeredas = features.length
  const totalMunicipios = new Set(features.map((f) => f.properties.MUNICIPIO)).size
  const totalDepartamentos = new Set(features.map((f) => f.properties.DEPARTAMENTO)).size

  const viviendasSinEnergia = features.reduce((acc, f) => acc + f.properties.VSS_GIRASOLE, 0)

  const hectareasValidas = valoresValidos(features, 'CULTIVOS_ILICITOS_HA')
  const hectareasCultivosIlicitos = hectareasValidas.reduce((a, b) => a + b, 0)

  const veredasAreasProtegidas = features.filter((f) => f.properties.AREA_PROTEGIDA_PRESENCIA).length
  const veredasConsejos = features.filter((f) => f.properties.CONSEJO_COMUNITARIO_PRESENCIA).length
  const veredasResguardos = features.filter((f) => f.properties.RESGUARDO_INDIGENA_PRESENCIA).length

  const veredasConDistribucion = features.filter(
    (f) => f.properties.DISTRIBUCION_ENERGIA_PRESENCIA === 'SI'
  ).length
  const veredasSinDistribucion = features.filter(
    (f) => f.properties.DISTRIBUCION_ENERGIA_PRESENCIA === 'NO'
  ).length
  const veredasDistribucionNoDisponible = features.filter(
    (f) => f.properties.DISTRIBUCION_ENERGIA_PRESENCIA === null
  ).length

  const distanciasValidas = valoresValidos(features, 'DISTANCIA_PROMEDIO_VIVIENDAS_VIAS')
  const distanciaPromedio = distanciasValidas.length
    ? distanciasValidas.reduce((a, b) => a + b, 0) / distanciasValidas.length
    : null

  const densidadesValidas = valoresValidos(features, 'DENSIDAD')
  const densidadPromedio = densidadesValidas.length
    ? densidadesValidas.reduce((a, b) => a + b, 0) / densidadesValidas.length
    : null

  return {
    totalVeredas,
    totalMunicipios,
    totalDepartamentos,
    viviendasSinEnergia,
    hectareasCultivosIlicitos,
    veredasAreasProtegidas,
    veredasConsejos,
    veredasResguardos,
    veredasConDistribucion,
    veredasSinDistribucion,
    veredasDistribucionNoDisponible,
    distanciaPromedio,
    densidadPromedio,
  }
}

/** Agrupa y suma/cuenta un campo numérico por una categoría textual. */
export function agruparYSumar(features, campoCategoria, campoValor) {
  const mapa = new Map()
  features.forEach((f) => {
    const categoria = f.properties[campoCategoria]
    const valor = f.properties[campoValor]
    if (valor === null || valor === undefined) return
    mapa.set(categoria, (mapa.get(categoria) || 0) + valor)
  })
  const entradas = [...mapa.entries()].sort((a, b) => b[1] - a[1])
  return { categorias: entradas.map((e) => e[0]), valores: entradas.map((e) => e[1]) }
}

/** Cuenta veredas por categoría textual (por ejemplo, veredas por municipio). */
export function agruparYContar(features, campoCategoria) {
  const mapa = new Map()
  features.forEach((f) => {
    const categoria = f.properties[campoCategoria]
    mapa.set(categoria, (mapa.get(categoria) || 0) + 1)
  })
  const entradas = [...mapa.entries()].sort((a, b) => b[1] - a[1])
  return { categorias: entradas.map((e) => e[0]), valores: entradas.map((e) => e[1]) }
}

/** Promedio de un campo numérico por categoría, excluyendo valores faltantes. */
export function agruparYPromediar(features, campoCategoria, campoValor) {
  const sumas = new Map()
  const conteos = new Map()
  features.forEach((f) => {
    const categoria = f.properties[campoCategoria]
    const valor = f.properties[campoValor]
    if (valor === null || valor === undefined) return
    sumas.set(categoria, (sumas.get(categoria) || 0) + valor)
    conteos.set(categoria, (conteos.get(categoria) || 0) + 1)
  })
  const categorias = [...sumas.keys()]
  const valores = categorias.map((c) => (sumas.get(c) / conteos.get(c)).toFixed(2))
  const combinado = categorias
    .map((c, i) => [c, valores[i]])
    .sort((a, b) => b[1] - a[1])
  return { categorias: combinado.map((e) => e[0]), valores: combinado.map((e) => e[1]) }
}

const ETIQUETAS_TRIESTADO = { SI: 'Sí', NO: 'No', NO_DISPONIBLE: 'No disponible' }
export const COLORES_TRIESTADO = ['#1959B8', '#94A0AF', '#DDE3EA']

/** Distribución Sí / No / No disponible de un campo de presencia tri-estado. */
export function contarTriEstado(features, campoPresencia) {
  let si = 0
  let no = 0
  let noDisponible = 0
  features.forEach((f) => {
    const v = f.properties[campoPresencia]
    if (v === 'SI') si++
    else if (v === 'NO') no++
    else noDisponible++
  })
  return {
    categorias: [ETIQUETAS_TRIESTADO.SI, ETIQUETAS_TRIESTADO.NO, ETIQUETAS_TRIESTADO.NO_DISPONIBLE],
    valores: [si, no, noDisponible],
  }
}

export const COLORES_BOOLEANO = ['#1959B8', '#DDE3EA']

/** Distribución Sí / No de una variable binaria textual (PDET, ZOMAC). */
export function contarSiNo(features, campo) {
  let si = 0
  let no = 0
  features.forEach((f) => {
    if (f.properties[campo] === 'SI') si++
    else no++
  })
  return { categorias: ['Sí', 'No'], valores: [si, no] }
}

/** Distribución Sí / No de un campo de presencia booleana. */
export function contarBooleano(features, campoPresencia) {
  let si = 0
  let no = 0
  features.forEach((f) => {
    if (f.properties[campoPresencia]) si++
    else no++
  })
  return { categorias: ['Sí', 'No'], valores: [si, no] }
}

/**
 * Cuenta veredas por categoría de zona protegida (RUNAP). Una vereda puede
 * aportar a varias categorías; se cuenta una vez por cada categoría presente.
 */
export function contarCategoriasRunap(features) {
  const mapa = new Map()
  features.forEach((f) => {
    f.properties.runapCategorias.forEach((c) => {
      mapa.set(c.nombre, (mapa.get(c.nombre) || 0) + 1)
    })
  })
  const entradas = [...mapa.entries()].sort((a, b) => b[1] - a[1])
  return { categorias: entradas.map((e) => e[0]), valores: entradas.map((e) => e[1]) }
}

const ORDEN_SEGURIDAD = ['MUY BAJO', 'BAJO', 'MEDIO', 'ALTO']
export const COLORES_SEGURIDAD = {
  'MUY BAJO': '#1E9E5A',
  BAJO: '#7CB518',
  MEDIO: '#F2A900',
  ALTO: '#D64545',
}

/** Distribución de veredas por nivel de seguridad, en orden lógico fijo. */
export function contarPorNivelSeguridad(features) {
  const conteos = Object.fromEntries(ORDEN_SEGURIDAD.map((n) => [n, 0]))
  features.forEach((f) => {
    conteos[f.properties.NIVEL_SEGURIDAD] = (conteos[f.properties.NIVEL_SEGURIDAD] || 0) + 1
  })
  const presentes = ORDEN_SEGURIDAD.filter((n) => conteos[n] > 0)
  return {
    categorias: presentes,
    valores: presentes.map((n) => conteos[n]),
    colores: presentes.map((n) => COLORES_SEGURIDAD[n]),
  }
}

/**
 * Distribución tri-estado de un campo por municipio (por ejemplo, cultivos
 * ilícitos por municipio). Devuelve series aptas para barras apiladas.
 */
export function contarTriEstadoPorMunicipio(features, campoPresencia) {
  const municipios = [...new Set(features.map((f) => f.properties.MUNICIPIO))]
  const conteos = { SI: [], NO: [], NO_DISPONIBLE: [] }

  municipios.forEach((municipio) => {
    const deMunicipio = features.filter((f) => f.properties.MUNICIPIO === municipio)
    conteos.SI.push(deMunicipio.filter((f) => f.properties[campoPresencia] === 'SI').length)
    conteos.NO.push(deMunicipio.filter((f) => f.properties[campoPresencia] === 'NO').length)
    conteos.NO_DISPONIBLE.push(
      deMunicipio.filter((f) => f.properties[campoPresencia] === null).length
    )
  })

  return {
    categorias: municipios,
    series: [
      { nombre: 'Sí', data: conteos.SI, color: COLORES_TRIESTADO[0] },
      { nombre: 'No', data: conteos.NO, color: COLORES_TRIESTADO[1] },
      { nombre: 'No disponible', data: conteos.NO_DISPONIBLE, color: COLORES_TRIESTADO[2] },
    ],
  }
}

/**
 * Cuenta veredas por cada bandera de influencia/aliado (ISA, Fundación
 * Bancolombia, Chocó Biogeográfico, Ecopetrol, Plan de expansión ISA). Una
 * vereda puede contarse en varias barras a la vez, porque las banderas no
 * son excluyentes entre sí.
 */
export function contarInfluencia(features) {
  const campos = [
    { propiedad: 'ISA', etiqueta: 'ISA' },
    { propiedad: 'FUNDACION', etiqueta: 'Fundación Bancolombia' },
    { propiedad: 'CBG', etiqueta: 'Chocó Biogeográfico' },
    { propiedad: 'ECP', etiqueta: 'Ecopetrol' },
    { propiedad: 'UPME', etiqueta: 'Plan de expansión ISA' },
  ]
  return {
    categorias: campos.map((c) => c.etiqueta),
    valores: campos.map((c) => features.filter((f) => f.properties[c.propiedad]).length),
  }
}

/**
 * Distribución de un campo numérico (por ejemplo DENSIDAD o
 * PUNTAJE_PRIORIZACION) en 4 grupos por cuartil, calculados sobre los
 * valores realmente presentes en las veredas recibidas (sin excluir por
 * filtros adicionales). Los valores faltantes se excluyen del cálculo.
 */
export function contarPorCuartiles(
  features,
  campo,
  etiquetas = ['Q1 (más bajo)', 'Q2', 'Q3', 'Q4 (más alto)']
) {
  const valores = valoresValidos(features, campo)
  if (!valores.length) return { categorias: [], valores: [] }

  const { cortes, numClases } = calcularCuantiles(valores, 4)
  const conteos = new Array(Math.max(numClases, 1)).fill(0)
  valores.forEach((v) => {
    const clase = asignarClase(v, cortes)
    conteos[clase] = (conteos[clase] || 0) + 1
  })
  return { categorias: cortes.slice(0, conteos.length), valores: conteos }
}

/** Top N veredas por puntaje de priorización (ya calculado), de mayor a menor. */
export function topVeredasPorPuntaje(features, n = 10) {
  const conPuntaje = features
    .map((f) => ({
      nombre: f.properties.VEREDA,
      municipio: f.properties.MUNICIPIO,
      puntaje: f.properties.PUNTAJE_PRIORIZACION ?? 0,
    }))
    .sort((a, b) => b.puntaje - a.puntaje)
    .slice(0, n)

  return {
    categorias: conPuntaje.map((v) => `${v.nombre} (${v.municipio})`),
    valores: conPuntaje.map((v) => Number(v.puntaje.toFixed(1))),
  }
}
