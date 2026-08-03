import type { GameNode, GameMeta, RankInfo } from './types'

const BASE = '/api/game'

export async function fetchMeta(): Promise<GameMeta> {
  const res = await fetch(`${BASE}/meta`)
  return res.json()
}

export async function fetchNodes(): Promise<GameNode[]> {
  const res = await fetch(`${BASE}/nodes`)
  return res.json()
}

export async function fetchRank(): Promise<RankInfo> {
  const res = await fetch(`${BASE}/rank`)
  return res.json()
}

export async function fetchCurrent(): Promise<{ depth: number }> {
  const res = await fetch(`${BASE}/current`)
  return res.json()
}

export async function navigateTo(depth: number): Promise<boolean> {
  const res = await fetch(`${BASE}/navigate`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ depth }),
  })
  const data = await res.json()
  return data.ok
}

export async function fetchAll() {
  const [meta, nodes, rank, current] = await Promise.all([
    fetchMeta(), fetchNodes(), fetchRank(), fetchCurrent(),
  ])
  return { meta, nodes, rank, currentDepth: current.depth }
}

// ── 棋手数据库 ──

const PLAYER_BASE = '/api/players'

export async function savePlayers(): Promise<{ ok: boolean; saved: string[]; error?: string }> {
  const res = await fetch(`${PLAYER_BASE}/save`, { method: 'POST' })
  return res.json()
}

export async function fetchPlayers(): Promise<any[]> {
  const res = await fetch(PLAYER_BASE)
  return res.json()
}

export async function fetchPlayerDetail(id: number): Promise<any> {
  const res = await fetch(`${PLAYER_BASE}/${id}`)
  return res.json()
}

export async function fetchPlayerTrend(id: number): Promise<any[]> {
  const res = await fetch(`${PLAYER_BASE}/${id}/trend`)
  return res.json()
}
