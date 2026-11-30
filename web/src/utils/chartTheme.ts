export const chartTheme = {
  text: '#70756f',
  muted: '#92978f',
  border: '#cfd3ca',
  grid: '#eceee8',
  surface: '#ffffff',
  accent: '#456a7a',
  winrate: '#5f8278',
  warning: '#b47a32',
  danger: '#a94f4f',
  blackStone: '#202220',
  whiteStone: '#ffffff',
  tooltip: {
    backgroundColor: '#ffffff',
    borderColor: '#d7dbd2',
    textStyle: { color: '#262826', fontSize: 12 },
    extraCssText: 'border-radius:8px;box-shadow:0 12px 32px rgba(38,40,38,0.12);',
  },
}

export function escapeHtml(value: string): string {
  return value.replace(/[&<>"']/g, (character) => ({
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#39;',
  })[character]!)
}
