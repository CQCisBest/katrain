import type { GameNode } from '../types'

export type PlayerFilter = 'all' | 'B' | 'W'
export type LossLevel = 'high' | 'mid' | 'low'

export function filterMistakes(nodes: GameNode[], threshold: number, playerFilter: PlayerFilter): GameNode[] {
  return nodes.filter((node) => {
    if (node.points_lost === null || node.points_lost < threshold) return false
    return playerFilter === 'all' || node.player === playerFilter
  })
}

export function lossLevel(points: number): LossLevel {
  if (points >= 10) return 'high'
  if (points >= 5) return 'mid'
  return 'low'
}

export function lossColor(points: number): string {
  if (points >= 10) return '#a94f4f'
  if (points >= 5) return '#b47a32'
  return '#8b7a4e'
}

export function formatWinrateLoss(value: number | null): string {
  if (value === null || Math.abs(value) <= 0.5) return '-'
  return `${value > 0 ? '-' : '+'}${Math.abs(value).toFixed(0)}%`
}
