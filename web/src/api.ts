import type {
  CurrentResponse,
  DeleteSavedGameResponse,
  GameMeta,
  GameNode,
  GameSnapshot,
  GameVariation,
  HistoryAnalysisJob,
  LiveGameSnapshot,
  NavigateResponse,
  PlayerDetail,
  PlayerListItem,
  PlayerTrend,
  RankInfo,
  ReviewSessionResponse,
  SavePlayersResponse,
  SavedGameDetail,
  SavedGameReview,
} from './types'

const BASE = '/api/game'

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(url, init)
  } catch {
    throw new Error('无法连接 KaTrain API')
  }

  if (!response.ok) {
    let message = `请求失败（${response.status}）`
    try {
      const data = await response.json() as { error?: string; detail?: string }
      if (data.error || data.detail) message = data.error || data.detail || message
    } catch {}
    throw new Error(message)
  }
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}

export async function fetchMeta(): Promise<GameMeta | null> {
  const data = await request<Partial<GameMeta>>(`${BASE}/meta`)
  return Object.keys(data).length ? data as GameMeta : null
}

export async function fetchNodes(): Promise<GameNode[]> {
  return request<GameNode[]>(`${BASE}/nodes`)
}

export async function fetchRank(): Promise<RankInfo> {
  return request<RankInfo>(`${BASE}/rank`)
}

export async function fetchCurrent(): Promise<CurrentResponse> {
  return request<CurrentResponse>(`${BASE}/current`)
}

export async function fetchGameSnapshot(depth: number): Promise<GameSnapshot> {
  return request<GameSnapshot>(`${BASE}/snapshot?depth=${depth}`)
}

export async function fetchLiveGameSnapshot(): Promise<LiveGameSnapshot> {
  return request<LiveGameSnapshot>(`${BASE}/live-snapshot`)
}

export async function fetchGameVariation(depth: number, moves: string[]): Promise<GameVariation> {
  const query = encodeURIComponent(moves.join(','))
  return request<GameVariation>(`${BASE}/variation?depth=${depth}&moves=${query}`)
}

export async function navigateTo(depth: number, options: { gameId?: string; recordId?: number; focus?: boolean; review?: boolean } = {}): Promise<NavigateResponse> {
  return request<NavigateResponse>(`${BASE}/navigate`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      depth,
      game_id: options.gameId,
      record_id: options.recordId,
      focus: options.focus ?? false,
      review: options.review ?? true,
    }),
  })
}

export async function updateReviewSession(action: 'start' | 'heartbeat' | 'stop', gameId?: string): Promise<ReviewSessionResponse> {
  return request<ReviewSessionResponse>(`${BASE}/review/session`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ action, game_id: gameId }),
    keepalive: action === 'stop',
  })
}

export async function fetchAll() {
  const [meta, nodes, rank, current] = await Promise.all([
    fetchMeta(), fetchNodes(), fetchRank(), fetchCurrent(),
  ])
  return { meta, nodes, rank, currentDepth: current.depth, gameId: current.game_id, insertMode: current.insert_mode }
}

const PLAYER_BASE = '/api/players'

export async function savePlayers(): Promise<SavePlayersResponse> {
  return request<SavePlayersResponse>(`${PLAYER_BASE}/save`, { method: 'POST' })
}

export async function fetchPlayers(): Promise<PlayerListItem[]> {
  return request<PlayerListItem[]>(PLAYER_BASE)
}

export async function fetchPlayerDetail(id: number): Promise<PlayerDetail | null> {
  return request<PlayerDetail | null>(`${PLAYER_BASE}/${id}`)
}

export async function fetchPlayerTrend(id: number): Promise<PlayerTrend[]> {
  return request<PlayerTrend[]>(`${PLAYER_BASE}/${id}/trend`)
}

export async function fetchSavedGameDetail(recordId: number): Promise<SavedGameDetail> {
  return request<SavedGameDetail>(`${PLAYER_BASE}/games/${recordId}`)
}

export async function fetchSavedGameReview(recordId: number): Promise<SavedGameReview> {
  return request<SavedGameReview>(`${PLAYER_BASE}/games/${recordId}/review`)
}

export async function deleteSavedGame(recordId: number): Promise<DeleteSavedGameResponse> {
  return request<DeleteSavedGameResponse>(`${PLAYER_BASE}/games/${recordId}`, { method: 'DELETE' })
}

export async function fetchSavedGameSnapshot(recordId: number, depth: number): Promise<GameSnapshot> {
  return request<GameSnapshot>(`${PLAYER_BASE}/games/${recordId}/snapshot?depth=${depth}`)
}

export async function fetchSavedGameVariation(recordId: number, depth: number, moves: string[]): Promise<GameVariation> {
  const query = encodeURIComponent(moves.join(','))
  return request<GameVariation>(`${PLAYER_BASE}/games/${recordId}/variation?depth=${depth}&moves=${query}`)
}

export async function startSavedGameAnalysis(recordId: number, depth: number, moves: string[], visits?: number): Promise<HistoryAnalysisJob> {
  return request<HistoryAnalysisJob>(`${PLAYER_BASE}/games/${recordId}/analyze`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ depth, moves, visits }),
  })
}

export async function fetchSavedGameAnalysis(recordId: number, jobId: string): Promise<HistoryAnalysisJob> {
  return request<HistoryAnalysisJob>(`${PLAYER_BASE}/games/${recordId}/analysis/${encodeURIComponent(jobId)}`)
}

export async function cancelSavedGameAnalysis(recordId: number, jobId: string): Promise<void> {
  await request<HistoryAnalysisJob | null>(`${PLAYER_BASE}/games/${recordId}/analysis/${encodeURIComponent(jobId)}`, { method: 'DELETE' })
}

export async function fetchSavedGameSgf(recordId: number): Promise<Blob> {
  let response: Response
  try {
    response = await fetch(`${PLAYER_BASE}/games/${recordId}/sgf`)
  } catch {
    throw new Error('无法连接 KaTrain API')
  }
  if (!response.ok) {
    let message = `下载失败（${response.status}）`
    try {
      const data = await response.json() as { error?: string }
      if (data.error) message = data.error
    } catch {}
    throw new Error(message)
  }
  return response.blob()
}
