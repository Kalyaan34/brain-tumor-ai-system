export const LABELS = {
  glioma: 'Glioma',
  meningioma: 'Meningioma',
  notumor: 'No tumour',
  pituitary: 'Pituitary tumour',
}

/** Probability as a percentage; avoids showing a misleading 100.0% or 0.0%. */
export const pct = (v) => {
  if (v >= 0.9995) return '>99.9%'
  if (v > 0 && v < 0.0005) return '<0.1%'
  return `${(v * 100).toFixed(1)}%`
}
