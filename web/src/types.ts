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
  game_id?: string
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

export interface Player {
  id: number
  name: string
  total_games: number
  created_at: string
}

export interface PlayerListItem extends Player {
  latest_elo: number | null
  latest_rank: string | null
}

export interface GameRecord {
  id: number
  player_id: number
  opponent_name: string
  color: 'B' | 'W'
  game_date: string | null
  estimated_elo: number | null
  rank_label: string | null
  avg_points_lost: number | null
  top1_match_rate: number | null
  analyzed_moves: number | null
  game_result: string | null
  sgf_filename: string | null
  created_at: string
}

export interface SavedGameDetail extends GameRecord {
  black_name: string | null
  white_name: string | null
  black_rank_label: string | null
  white_rank_label: string | null
  black_estimated_elo: number | null
  white_estimated_elo: number | null
  total_moves: number | null
  board_size: number[] | null
  has_review: boolean
  final_position: SnapshotPosition | null
}

export interface SavedGameReview {
  version: number
  game_id: string
  board_size: number[]
  total_moves: number
  snapshots: GameSnapshot[]
}

export interface DeleteSavedGameResponse {
  record_ids: number[]
  player_ids: number[]
  players: { id: number; name: string; total_games: number }[]
}

export interface PlayerDetail {
  player: Player
  games: GameRecord[]
}

export interface PlayerTrend {
  game_date: string | null
  estimated_elo: number | null
  rank_label: string | null
  opponent_name: string | null
  color: 'B' | 'W'
}

export interface SavePlayersResponse {
  ok: boolean
  saved: string[]
  error?: string
}

export interface NavigateResponse {
  ok: boolean
  status: string
  depth: number | null
  game_id?: string | null
  record_id?: number | null
  history?: boolean
  error?: string
}

export interface CurrentResponse {
  depth: number
  game_id?: string | null
  archive_record_id?: number | null
  insert_mode?: boolean
}

export interface LiveGameSnapshot extends GameSnapshot {
  archive_record_id: number | null
  live: true
}

export interface ReviewSessionResponse {
  ok: boolean
  status: string
  expires_at?: number
}

export interface SnapshotMove {
  x: number | null
  y: number | null
  gtp: string
  player: 'B' | 'W'
}

export interface SnapshotPosition {
  board: ('B' | 'W' | null)[][]
  to_move: 'B' | 'W'
  last_move: SnapshotMove | null
  last_capture: { x: number; y: number; player: 'B' | 'W' }[]
  captured: Record<'B' | 'W', number>
  ownership?: number[] | null
  ownership_exact?: boolean
}

export interface SnapshotRoot {
  score_lead: number | null
  winrate_pct: number | null
  winrate_pct_for_mover: number | null
  player: 'B' | 'W'
  visits: number
}

export interface SnapshotCandidate {
  move: string
  x: number | null
  y: number | null
  player: 'B' | 'W'
  order: number
  visits: number
  score_lead: number | null
  score_lead_for_mover: number | null
  winrate_pct: number | null
  winrate_pct_for_mover: number | null
  points_lost: number | null
  relative_points_lost: number | null
  winrate_lost_pct: number | null
  pv: string[]
}

export interface SnapshotPolicyPoint {
  move: string
  x: number | null
  y: number | null
  probability: number
}

export interface BoardMarker {
  id: string
  x: number | null
  y: number | null
  kind: 'policy' | 'candidate' | 'recommended' | 'actual'
  tone?: 'success' | 'danger' | 'neutral'
  opacity?: number
  radius?: number
  winrate?: number | null
  visits?: number | null
  loss?: number | null
}

export interface SnapshotActualMove extends SnapshotMove {
  winrate_pct: number | null
  winrate_pct_for_mover: number | null
  points_lost: number | null
  winrate_lost_pct: number | null
}

export interface GameSnapshot {
  game_id: string
  depth: number
  total_moves: number
  board_size: [number, number]
  position: SnapshotPosition
  move: SnapshotActualMove | null
  next_move: SnapshotActualMove | null
  analysis: {
    context_depth: number
    completed: boolean
    status: 'complete' | 'partial' | 'unavailable'
    before: SnapshotRoot | null
    after: SnapshotRoot | null
    recommendation: SnapshotCandidate | null
    candidates: SnapshotCandidate[]
    policy: {
      available: boolean
      points: SnapshotPolicyPoint[]
    }
  }
}

export interface GameVariation {
  game_id: string
  depth: number
  moves: string[]
  base_position: SnapshotPosition | null
  steps: {
    move: SnapshotMove
    position: SnapshotPosition
  }[]
}

export interface HistoryAnalysisResult {
  snapshot: GameSnapshot
  base_snapshot: GameSnapshot
  variation: GameVariation
  source: 'engine'
}

export interface HistoryAnalysisJob {
  job_id: string
  status: 'queued' | 'running' | 'complete' | 'error' | 'cancelled'
  progress?: {
    visits: number
    candidates: number
  }
  result?: HistoryAnalysisResult
  error?: string
  warning?: string
}

export interface GameTreeNode {
  number: number | null
  gtp: string | null
  player: 'B' | 'W' | null
  winrate: number | null
  visits: number | null
  mainline: boolean
  children: GameTreeNode[]
  truncated?: boolean
}

export type RefreshCallback = (data: {
  meta: GameMeta | null
  nodes: GameNode[]
  rank: RankInfo
  currentDepth: number
}) => void
