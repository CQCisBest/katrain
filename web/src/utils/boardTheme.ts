export type BoardThemeName = 'wood' | 'paper' | 'ink'

export interface BoardTheme {
  id: BoardThemeName
  label: string
  description: string
  surface: string
  surfaceEdge: string
  texture: string
  grid: string
  coordinate: string
  star: string
  blackHighlight: string
  blackMid: string
  blackShadow: string
  blackStroke: string
  whiteHighlight: string
  whiteMid: string
  whiteShade: string
  whiteStroke: string
  lastMove: string
  capture: string
}

export const boardThemes: Record<BoardThemeName, BoardTheme> = {
  wood: {
    id: 'wood',
    label: '榧木',
    description: '温润榧木色与经典棋具质感',
    surface: '#e3c783',
    surfaceEdge: '#c49a55',
    texture: '#a77b3e',
    grid: '#6f5734',
    coordinate: '#806943',
    star: '#574329',
    blackHighlight: '#5b605d',
    blackMid: '#222724',
    blackShadow: '#080b0a',
    blackStroke: '#111512',
    whiteHighlight: '#ffffff',
    whiteMid: '#f1eadb',
    whiteShade: '#c9bda5',
    whiteStroke: '#a89b82',
    lastMove: '#b47a32',
    capture: '#a94f4f',
  },
  paper: {
    id: 'paper',
    label: '宣纸',
    description: '米白宣纸、淡墨网格与朱砂标记',
    surface: '#f3ead6',
    surfaceEdge: '#d8c8a5',
    texture: '#c7b58f',
    grid: '#8a7654',
    coordinate: '#9b8865',
    star: '#6f5c3d',
    blackHighlight: '#626862',
    blackMid: '#252a26',
    blackShadow: '#090c0a',
    blackStroke: '#181c18',
    whiteHighlight: '#fffdf6',
    whiteMid: '#eee6d4',
    whiteShade: '#cfc3ac',
    whiteStroke: '#b3a68b',
    lastMove: '#b6543f',
    capture: '#a94f4f',
  },
  ink: {
    id: 'ink',
    label: '墨玉',
    description: '深墨绿石盘与玉石般黑白棋子',
    surface: '#28322f',
    surfaceEdge: '#18211e',
    texture: '#53615a',
    grid: '#8d9a8f',
    coordinate: '#9eaaa0',
    star: '#c0c8bd',
    blackHighlight: '#747d78',
    blackMid: '#272e2b',
    blackShadow: '#070a09',
    blackStroke: '#050806',
    whiteHighlight: '#fffef8',
    whiteMid: '#e2dfd2',
    whiteShade: '#a9a99d',
    whiteStroke: '#858b81',
    lastMove: '#d0a35b',
    capture: '#d67565',
  },
}

const STORAGE_KEY = 'goreview.boardTheme'

export function loadBoardTheme(): BoardThemeName {
  try {
    const value = localStorage.getItem(STORAGE_KEY)
    return value && value in boardThemes ? value as BoardThemeName : 'wood'
  } catch {
    return 'wood'
  }
}

export function saveBoardTheme(theme: BoardThemeName) {
  try {
    localStorage.setItem(STORAGE_KEY, theme)
  } catch {}
}
