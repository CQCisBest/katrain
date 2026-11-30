import type { GameNode } from '../types'

export type ReviewPlayerFilter = 'all' | 'B' | 'W'
export type KeyMoveLevel = 'high' | 'mid' | 'low'

export function keyMoveLevel(node: GameNode): KeyMoveLevel | null {
  const swing = Math.abs(node.wr_lost ?? 0)
  const loss = Math.max(0, node.points_lost ?? 0)
  const winrate = node.winrate ?? 100
  const meaningfulScoreLoss = loss >= 10 && winrate < 99.5 && swing >= 1

  if (swing < 3 && !meaningfulScoreLoss) return null
  if (swing >= 10 || (loss >= 20 && winrate < 95)) return 'high'
  if (swing >= 5 || (loss >= 12 && winrate < 99)) return 'mid'
  return 'low'
}

export function filterKeyMoves(
  nodes: GameNode[],
  player: ReviewPlayerFilter = 'all',
  severeOnly = false,
): GameNode[] {
  return nodes.filter((node) => {
    if (player !== 'all' && node.player !== player) return false
    const level = keyMoveLevel(node)
    return level !== null && (!severeOnly || level === 'high')
  })
}
