import type { GameRecord } from '../types'

export interface ColorStats {
  games: number
  wins: number
  losses: number
  winRate: number | null
  avgLoss: number
  avgTop1: number
}

export interface OpponentStats {
  name: string
  games: number
  wins: number
  losses: number
  avgLoss: number
}

export interface PlayerInsight {
  title: string
  description: string
  tone: 'positive' | 'warning' | 'neutral'
}

export interface PlayerInsightsData {
  totalGames: number
  recentSummary: {
    games: number
    wins: number
    losses: number
    avgLoss: number
    avgTop1: number
    eloChange: number | null
  }
  colorStats: Record<'B' | 'W', ColorStats>
  opponents: OpponentStats[]
  eloStats: {
    peak: number
    average: number
    volatility: number
    maxDrawdown: number
    change: number
  }
  advice: PlayerInsight[]
}

function average(values: (number | null)[]) {
  const available = values.filter((value): value is number => typeof value === 'number' && Number.isFinite(value))
  return available.length ? available.reduce((total, value) => total + value, 0) / available.length : 0
}

function resultFor(record: GameRecord): 'win' | 'loss' | null {
  const result = (record.game_result || '').replace(/\s/g, '').toUpperCase()
  if (!result) return null
  if (result.startsWith(`${record.color}+`)) return 'win'
  const opponent = record.color === 'B' ? 'W' : 'B'
  if (result.startsWith(`${opponent}+`)) return 'loss'
  return null
}

function colorStats(games: GameRecord[], color: 'B' | 'W'): ColorStats {
  const selected = games.filter((game) => game.color === color)
  const results = selected.map(resultFor)
  const wins = results.filter((result) => result === 'win').length
  const losses = results.filter((result) => result === 'loss').length
  return {
    games: selected.length,
    wins,
    losses,
    winRate: wins + losses ? wins / (wins + losses) : null,
    avgLoss: average(selected.map((game) => game.avg_points_lost)),
    avgTop1: average(selected.map((game) => game.top1_match_rate)),
  }
}

export function calculatePlayerInsights(games: GameRecord[]): PlayerInsightsData {
  const chronological = [...games].sort((a, b) => {
    const dateCompare = (a.game_date || a.created_at.slice(0, 10)).localeCompare(b.game_date || b.created_at.slice(0, 10))
    return dateCompare || a.created_at.localeCompare(b.created_at)
  })
  const recent = chronological.slice(-5)
  const recentResults = recent.map(resultFor)
  const elos = chronological
    .map((game) => game.estimated_elo)
    .filter((elo): elo is number => typeof elo === 'number' && elo > 0)
  const eloAverage = average(elos)
  const variance = average(elos.map((elo) => (elo - eloAverage) ** 2))
  let peak = 0
  let maxDrawdown = 0
  for (const elo of elos) {
    peak = Math.max(peak, elo)
    maxDrawdown = Math.max(maxDrawdown, peak - elo)
  }

  const opponentMap = new Map<string, GameRecord[]>()
  for (const game of chronological) {
    const name = game.opponent_name || '未知对手'
    const list = opponentMap.get(name) || []
    list.push(game)
    opponentMap.set(name, list)
  }
  const opponents = [...opponentMap.entries()].map(([name, records]) => {
    const results = records.map(resultFor)
    return {
      name,
      games: records.length,
      wins: results.filter((result) => result === 'win').length,
      losses: results.filter((result) => result === 'loss').length,
      avgLoss: average(records.map((record) => record.avg_points_lost)),
    }
  }).sort((a, b) => b.games - a.games || b.avgLoss - a.avgLoss).slice(0, 5)

  const black = colorStats(chronological, 'B')
  const white = colorStats(chronological, 'W')
  const advice: PlayerInsight[] = []
  if (chronological.length < 5) {
    advice.push({ title: '先积累样本', description: '至少保存 5 局后，系统才能较稳定地判断执子倾向与薄弱环节。', tone: 'neutral' })
  } else {
    if (average(chronological.map((game) => game.avg_points_lost)) >= 5) {
      advice.push({ title: '优先减少大失误', description: '平均失分偏高，建议先复盘失分超过 5 目的节点，检查候选着比较与局势判断。', tone: 'warning' })
    }
    if (average(chronological.map((game) => game.top1_match_rate)) < 25) {
      advice.push({ title: '加强首选着训练', description: '一选率偏低，可在复盘中逐手对比引擎首选着，重点观察中盘接触战。', tone: 'warning' })
    }
    if (black.games >= 3 && white.games >= 3 && black.winRate !== null && white.winRate !== null) {
      const difference = black.winRate - white.winRate
      if (Math.abs(difference) >= 0.15) {
        const weaker = difference < 0 ? '黑棋' : '白棋'
        advice.push({ title: `重点改善${weaker}表现`, description: `黑白胜率差异超过 15 个百分点，建议单独回顾${weaker}对局并总结共同问题。`, tone: 'warning' })
      }
    }
    if (maxDrawdown >= 100) {
      advice.push({ title: '关注等级分回撤', description: `历史最大回撤为 ${Math.round(maxDrawdown)} ELO，建议对照回撤区间检查状态波动与对手变化。`, tone: 'neutral' })
    }
    const wins = chronological.map(resultFor).filter((result) => result === 'win').length
    const decisive = chronological.map(resultFor).filter((result) => result !== null).length
    if (decisive >= 5 && wins / decisive >= 0.6) {
      advice.push({ title: '保持当前节奏', description: '近期胜率表现稳定，可逐步提高复盘频率，巩固优势局面的判断。', tone: 'positive' })
    }
  }

  return {
    totalGames: chronological.length,
    recentSummary: {
      games: recent.length,
      wins: recentResults.filter((result) => result === 'win').length,
      losses: recentResults.filter((result) => result === 'loss').length,
      avgLoss: average(recent.map((game) => game.avg_points_lost)),
      avgTop1: average(recent.map((game) => game.top1_match_rate)),
      eloChange: elos.length >= 2 ? elos[elos.length - 1] - elos[0] : null,
    },
    colorStats: { B: black, W: white },
    opponents,
    eloStats: {
      peak: Math.max(0, ...elos),
      average: eloAverage,
      volatility: Math.sqrt(variance),
      maxDrawdown,
      change: elos.length >= 2 ? elos[elos.length - 1] - elos[0] : 0,
    },
    advice,
  }
}
