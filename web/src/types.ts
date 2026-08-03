export interface GameNode {
  depth: number
  player: 'B' | 'W'
  gtp: string
  score: number | null
  winrate: number | null
  points_lost: number | null
  wr_lost: number | null
  top_move: string
}

export interface GameMeta {
  black_name: string
  white_name: string
  total_moves: number
  board_size: [number, number]
}

export interface RankItem {
  label: string
  elo: string
  stats: string
}

export interface RankInfo {
  black: RankItem
  white: RankItem
}

export type RefreshCallback = (data: {
  meta: GameMeta
  nodes: GameNode[]
  rank: RankInfo
  currentDepth: number
}) => void
