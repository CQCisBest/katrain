import type { GameNode } from '../types'
import { settings } from '../composables/useSettings'

export type ReviewPlayerFilter = 'all' | 'B' | 'W'
export type KeyMoveLevel = 'high' | 'mid' | 'low'

export function keyMoveLevel(node: GameNode, threshold = settings.mistakeThreshold): KeyMoveLevel | null {
  const swing = Math.abs(node.wr_lost ?? 0)
  const loss = Math.max(0, node.points_lost ?? 0)
  const winrate = node.winrate ?? 100
  const meaningfulScoreLoss = loss >= threshold * 2 && winrate < 99.5 && swing >= 1

  if (swing < 3 && !meaningfulScoreLoss) return null
  if (swing >= 10 || (loss >= threshold * 4 && winrate < 95)) return 'high'
  if (swing >= 5 || (loss >= threshold * 2.4 && winrate < 99)) return 'mid'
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
