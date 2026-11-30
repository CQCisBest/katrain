<template>
  <section class="insights" aria-label="棋手分析洞察">
    <Panel title="近期状态" description="最近 5 局的关键指标">
      <div class="metric-grid">
        <div class="metric"><span>近期战绩</span><strong>{{ insights.recentSummary.wins }} 胜 {{ insights.recentSummary.losses }} 负</strong></div>
        <div class="metric"><span>平均失分</span><strong class="numeric">{{ insights.recentSummary.avgLoss.toFixed(1) }} 目</strong></div>
        <div class="metric"><span>平均一选率</span><strong class="numeric">{{ insights.recentSummary.avgTop1.toFixed(0) }}%</strong></div>
        <div class="metric"><span>ELO 变化</span><strong class="numeric">{{ formatSigned(insights.recentSummary.eloChange) }}</strong></div>
      </div>
    </Panel>

    <div class="insight-grid">
      <Panel title="执子表现" description="分别统计黑棋与白棋表现">
        <div class="color-stats">
          <article v-for="color in colors" :key="color" class="color-card">
            <div class="color-title"><span class="stone" :class="color === 'B' ? 'black' : 'white'" aria-hidden="true"></span><strong>{{ color === 'B' ? '黑棋' : '白棋' }}</strong><span class="numeric">{{ insights.colorStats[color].games }} 局</span></div>
            <div class="color-metrics">
              <div><span>胜率</span><strong class="numeric">{{ formatPercent(insights.colorStats[color].winRate) }}</strong></div>
              <div><span>平均失分</span><strong class="numeric">{{ insights.colorStats[color].avgLoss.toFixed(1) }}</strong></div>
              <div><span>一选率</span><strong class="numeric">{{ insights.colorStats[color].avgTop1.toFixed(0) }}%</strong></div>
            </div>
          </article>
        </div>
      </Panel>

      <Panel title="主要对手" description="按交手次数排列">
        <div v-if="insights.opponents.length" class="table-wrap">
          <table>
            <thead><tr><th>对手</th><th>交手</th><th>战绩</th><th>平均失分</th></tr></thead>
            <tbody>
              <tr v-for="opponent in insights.opponents" :key="opponent.name">
                <td>{{ opponent.name }}</td>
                <td class="numeric">{{ opponent.games }}</td>
                <td class="numeric">{{ opponent.wins }}胜 {{ opponent.losses }}负</td>
                <td class="numeric">{{ opponent.avgLoss.toFixed(1) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-else class="inline-empty">暂无对手统计</div>
      </Panel>
    </div>

    <Panel title="等级分波动" description="基于已保存对局的估算 ELO">
      <div class="metric-grid">
        <div class="metric"><span>历史最高</span><strong class="numeric">{{ Math.round(insights.eloStats.peak) }}</strong></div>
        <div class="metric"><span>平均水平</span><strong class="numeric">{{ Math.round(insights.eloStats.average) }}</strong></div>
        <div class="metric"><span>波动程度</span><strong class="numeric">{{ Math.round(insights.eloStats.volatility) }}</strong></div>
        <div class="metric"><span>最大回撤</span><strong class="numeric">{{ Math.round(insights.eloStats.maxDrawdown) }}</strong></div>
      </div>
    </Panel>

    <Panel title="训练建议" description="根据当前样本自动生成">
      <div class="advice-list">
        <article v-for="item in insights.advice" :key="item.title" class="advice-item" :class="item.tone">
          <span class="advice-dot" aria-hidden="true"></span>
          <div><h3>{{ item.title }}</h3><p>{{ item.description }}</p></div>
        </article>
      </div>
    </Panel>
  </section>
</template>

<script setup lang="ts">
import type { PlayerInsightsData } from '../utils/playerInsights'
import Panel from './Panel.vue'

defineProps<{ insights: PlayerInsightsData }>()

const colors: ('B' | 'W')[] = ['B', 'W']

function formatPercent(value: number | null) {
  return value === null ? '-' : `${(value * 100).toFixed(0)}%`
}

function formatSigned(value: number | null) {
  if (value === null) return '-'
  return `${value > 0 ? '+' : ''}${Math.round(value)}`
}
</script>

<style scoped>
.insights { display: flex; min-width: 0; flex-direction: column; gap: var(--space-5); }
.metric-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: var(--space-3); }
.metric { display: flex; min-width: 0; flex-direction: column; gap: 3px; padding: var(--space-3); background: var(--color-surface-subtle); border-radius: var(--radius-md); }
.metric span { color: var(--color-text-secondary); font-size: var(--text-xs); }
.metric strong { overflow: hidden; font-size: var(--text-md); text-overflow: ellipsis; white-space: nowrap; }
.insight-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--space-5); align-items: start; }
.color-stats { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--space-3); }
.color-card { padding: var(--space-4); border: var(--border-width) solid var(--color-border); border-radius: var(--radius-md); }
.color-title { display: flex; align-items: center; gap: var(--space-2); }
.color-title > span:last-child { margin-left: auto; color: var(--color-text-secondary); font-size: var(--text-xs); }
.stone { display: inline-block; width: 16px; height: 16px; border-radius: 50%; }
.stone.black { background: var(--color-black-stone); }
.stone.white { background: var(--color-white-stone); border: 1px solid var(--color-border-strong); }
.color-metrics { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: var(--space-2); margin-top: var(--space-4); }
.color-metrics div { display: flex; min-width: 0; flex-direction: column; }
.color-metrics span { color: var(--color-text-secondary); font-size: 10px; }
.color-metrics strong { font-size: var(--text-sm); }
.table-wrap { overflow-x: auto; }
table { width: 100%; min-width: 360px; border-collapse: collapse; font-size: var(--text-xs); }
th { padding: var(--space-2); color: var(--color-text-secondary); font-weight: 500; text-align: left; white-space: nowrap; }
td { padding: var(--space-3) var(--space-2); border-top: var(--border-width) solid var(--color-border); white-space: nowrap; }
.inline-empty { display: grid; min-height: 120px; place-items: center; color: var(--color-text-secondary); font-size: var(--text-sm); }
.advice-list { display: flex; flex-direction: column; gap: var(--space-3); }
.advice-item { display: flex; gap: var(--space-3); padding: var(--space-4); background: var(--color-surface-subtle); border-radius: var(--radius-md); }
.advice-dot { width: 8px; height: 8px; flex: 0 0 8px; margin-top: 7px; border-radius: 50%; background: var(--color-text-tertiary); }
.advice-item.positive .advice-dot { background: var(--color-success); }
.advice-item.warning .advice-dot { background: var(--color-warning); }
.advice-item h3 { margin: 0; font-size: var(--text-sm); font-weight: 650; }
.advice-item p { margin: 3px 0 0; color: var(--color-text-secondary); font-size: var(--text-xs); }
.positive { color: var(--color-success); }
@media (max-width: 900px) { .insight-grid { grid-template-columns: 1fr; } }
@media (max-width: 640px) { .metric-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } .color-stats { grid-template-columns: 1fr; } }
</style>
