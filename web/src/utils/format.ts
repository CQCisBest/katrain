export function formatValue(value: number | null | undefined, suffix = ''): string {
  if (typeof value !== 'number' || !Number.isFinite(value)) return '-'
  return `${Number.isInteger(value) ? value : value.toFixed(1)}${suffix}`
}

export function formatNumber(value: number | null | undefined): string {
  return typeof value === 'number' && Number.isFinite(value) ? new Intl.NumberFormat('zh-CN').format(value) : '-'
}

export function lossClass(value: number | null | undefined): string {
  if (!value) return ''
  if (value >= 10) return 'loss-high'
  if (value >= 5) return 'loss-mid'
  return 'loss-low'
}

const GTP_COLUMNS = 'ABCDEFGHJKLMNOPQRSTUVWXYZ'

export function toGtp(x: number, y: number): string {
  return `${GTP_COLUMNS[x] || String(x + 1)}${y + 1}`
}
