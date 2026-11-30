import type {
  BoardMarker,
  GameSnapshot,
  GameVariation,
  SnapshotActualMove,
  SnapshotCandidate,
} from '../types'

export interface ReviewSelectionPoint extends SnapshotCandidate {
  isActual: boolean
  isBad: boolean
  isEngineCandidate: boolean
}

export function isBadActualMove(actual: SnapshotActualMove | null | undefined): boolean {
  if (!actual) return false
  const loss = actual.points_lost ?? 0
  const swing = Math.abs(actual.winrate_lost_pct ?? 0)
  return swing >= 10 || (loss >= 5 && swing >= 3)
}

export function isActualRecommended(snapshot: GameSnapshot | null | undefined): boolean {
  return Boolean(snapshot?.analysis.recommendation && snapshot.next_move?.gtp === snapshot.analysis.recommendation.move)
}

export function buildSelectionPoints(snapshot: GameSnapshot | null | undefined): ReviewSelectionPoint[] {
  if (!snapshot) return []
  const actual = snapshot.next_move
  const recommendation = snapshot.analysis.recommendation
  const bad = isBadActualMove(actual)
  const points: ReviewSelectionPoint[] = snapshot.analysis.candidates.map((candidate) => {
    const isActual = actual?.gtp === candidate.move
    return {
      ...candidate,
      winrate_pct: isActual && actual ? actual.winrate_pct ?? candidate.winrate_pct : candidate.winrate_pct,
      winrate_pct_for_mover: isActual && actual ? actual.winrate_pct_for_mover ?? candidate.winrate_pct_for_mover : candidate.winrate_pct_for_mover,
      points_lost: isActual && actual ? actual.points_lost : candidate.points_lost,
      winrate_lost_pct: isActual && actual ? actual.winrate_lost_pct : candidate.winrate_lost_pct,
      isActual,
      isBad: isActual && bad,
      isEngineCandidate: true,
    }
  })
  const byMove = new Map(points.map((point) => [point.move, point]))
  if (recommendation && !byMove.has(recommendation.move)) {
    const point: ReviewSelectionPoint = {
      ...recommendation,
      isActual: actual?.gtp === recommendation.move,
      isBad: actual?.gtp === recommendation.move && bad,
      isEngineCandidate: true,
    }
    points.push(point)
    byMove.set(point.move, point)
  }
  if (actual) {
    const existing = byMove.get(actual.gtp)
    if (existing) {
      existing.winrate_pct = actual.winrate_pct ?? existing.winrate_pct
      existing.winrate_pct_for_mover = actual.winrate_pct_for_mover ?? existing.winrate_pct_for_mover
      existing.points_lost = actual.points_lost
      existing.winrate_lost_pct = actual.winrate_lost_pct
      existing.isActual = true
      existing.isBad = bad
    } else {
      const point: ReviewSelectionPoint = {
        move: actual.gtp,
        x: actual.x,
        y: actual.y,
        player: actual.player,
        order: snapshot.analysis.candidates.length,
        visits: 0,
        score_lead: null,
        score_lead_for_mover: null,
        winrate_pct: actual.winrate_pct,
        winrate_pct_for_mover: actual.winrate_pct_for_mover,
        points_lost: actual.points_lost,
        relative_points_lost: null,
        winrate_lost_pct: actual.winrate_lost_pct,
        pv: [],
        isActual: true,
        isBad: bad,
        isEngineCandidate: false,
      }
      points.push(point)
      byMove.set(point.move, point)
    }
  }
  const priority = (point: ReviewSelectionPoint) => point.move === recommendation?.move ? 0 : point.move === actual?.gtp ? 1 : 2
  return points
    .map((point, index) => ({ point, index }))
    .sort((left, right) => priority(left.point) - priority(right.point) || left.index - right.index)
    .map(({ point }) => point)
}

export function actualComparisonDescription(snapshot: GameSnapshot | null | undefined): string {
  const recommendation = snapshot?.analysis.recommendation
  if (!recommendation) return ''
  if (isActualRecommended(snapshot)) return '实际下一手与引擎推荐一致。'
  const actual = snapshot?.next_move
  if (!actual) return '点击推荐着查看引擎变化。'
  const actualWinrate = actual.winrate_pct_for_mover
  const bestWinrate = recommendation.winrate_pct_for_mover
  if (actualWinrate === null || actualWinrate === undefined || bestWinrate === null || bestWinrate === undefined) {
    return '比较推荐着与实际下一手的胜率。'
  }
  return `实际下一手比推荐着${actualWinrate < bestWinrate ? '低' : '高'} ${Math.abs(actualWinrate - bestWinrate).toFixed(1)} 个百分点。`
}

export function buildReviewMarks(
  snapshot: GameSnapshot,
  showPolicy: boolean,
  showLabels: boolean,
  formatValue: (value: number | null | undefined, suffix?: string) => string,
): BoardMarker[] {
  const result: BoardMarker[] = []
  if (showPolicy && snapshot.analysis.policy.available) {
    for (const point of snapshot.analysis.policy.points) {
      result.push({
        id: `policy-${point.move}`,
        x: point.x,
        y: point.y,
        kind: 'policy',
        tone: 'neutral',
        opacity: 0.1 + Math.min(1, point.probability * 4) * 0.28,
        radius: 0.12 + Math.sqrt(point.probability) * 0.24,
      })
    }
  }
  const topVisits = Math.max(1, ...snapshot.analysis.candidates.map((candidate) => candidate.visits))
  snapshot.analysis.candidates.slice(0, 6).forEach((candidate, index) => {
    if (candidate.order === 0) return
    const loss = candidate.points_lost ?? 0
    result.push({
      id: `candidate-${candidate.move}`,
      x: candidate.x,
      y: candidate.y,
      kind: 'candidate',
      tone: loss >= 5 ? 'danger' : loss >= 1 ? 'neutral' : 'success',
      opacity: 0.24 + Math.min(1, candidate.visits / topVisits) * 0.22,
      radius: 0.2 + Math.min(1, candidate.visits / topVisits) * 0.14,
      label: showLabels && index < 3 && candidate.move !== snapshot.next_move?.gtp
        ? formatValue(candidate.winrate_pct_for_mover, '%')
        : undefined,
    })
  })
  const recommendation = snapshot.analysis.recommendation
  if (recommendation) {
    result.push({
      id: 'recommendation',
      x: recommendation.x,
      y: recommendation.y,
      kind: 'recommended',
      tone: 'success',
      radius: 0.46,
      label: showLabels
        ? `${isActualRecommended(snapshot) ? '推荐=实际' : '推荐'} ${formatValue(recommendation.winrate_pct_for_mover, '%')}`
        : undefined,
    })
  }
  if (snapshot.next_move && !isActualRecommended(snapshot)) {
    result.push({
      id: 'actual-next',
      x: snapshot.next_move.x,
      y: snapshot.next_move.y,
      kind: 'actual',
      tone: 'danger',
      radius: 0.42,
      label: showLabels ? `实际 ${formatValue(snapshot.next_move.winrate_pct_for_mover, '%')}` : undefined,
    })
  }
  return result
}

export function buildVariationMoveNumbers(variation: GameVariation, step: number, baseDepth: number) {
  const visible = new Map<string, { x: number; y: number; number: number }>()
  variation.steps.slice(0, step).forEach((variationStep, index) => {
    const move = variationStep.move
    if (move.x !== null && move.y !== null) {
      visible.set(`${move.x},${move.y}`, { x: move.x, y: move.y, number: baseDepth + index + 1 })
    }
    for (const captured of variationStep.position.last_capture) visible.delete(`${captured.x},${captured.y}`)
  })
  return [...visible.values()]
}
