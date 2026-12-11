export const chartTheme = {
  text: '#69737c',
  muted: '#98a1a9',
  border: '#cdd4da',
  grid: '#edf0f2',
  surface: '#ffffff',
  accent: '#3f6f64',
  winrate: '#789b8d',
  warning: '#b47a32',
  danger: '#b3564d',
  blackStone: '#1d2225',
  whiteStone: '#ffffff',
  tooltip: {
    backgroundColor: '#ffffff',
    borderColor: '#e3e7eb',
    textStyle: { color: '#20262b', fontSize: 12 },
    extraCssText: 'border-radius:7px;box-shadow:0 10px 28px rgba(24,32,39,0.14);',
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
