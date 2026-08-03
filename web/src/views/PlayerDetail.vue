<template>
  <div class="detail-page" v-if="data">
    <header class="detail-header">
      <button class="back" @click="$router.push('/players')">← 棋手库</button>
      <div class="player-hero">
        <div class="avatar">
          <span class="avatar-text">{{ data.player.name[0] }}</span>
        </div>
        <div class="hero-info">
          <div class="name">{{ data.player.name }}</div>
          <div class="sub">共 {{ data.player.total_games }} 局</div>
        </div>
        <div class="hero-stats" v-if="stats.peakElo">
          <div class="hs-item">
            <span class="hs-val">{{ stats.peakElo }}</span>
            <span class="hs-lbl">最高 ELO</span>
          </div>
          <div class="hs-item">
            <span class="hs-val">{{ stats.latestRank }}</span>
            <span class="hs-lbl">最近段位</span>
          </div>
          <div class="hs-item">
            <span class="hs-val">{{ stats.avgLoss.toFixed(1) }}</span>
            <span class="hs-lbl">平均失分</span>
          </div>
        </div>
      </div>
    </header>

    <section class="trend-section" v-if="trend.length">
      <div class="section-head">
        <h3>ELO 变化趋势</h3>
        <span class="sub-text">按时间排序</span>
      </div>
      <div ref="trendChart" class="trend-chart"></div>
    </section>

    <section class="history-section">
      <div class="section-head">
        <h3>对局历史</h3>
        <span class="sub-text">{{ data.games.length }} 局</span>
      </div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>日期</th>
              <th></th>
              <th>对手</th>
              <th>结果</th>
              <th class="r">ELO</th>
              <th>段位</th>
              <th class="r">失分</th>
              <th class="r">一选率</th>
              <th class="r">手数</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="g in data.games" :key="g.id">
              <td class="muted">{{ g.game_date || '-' }}</td>
              <td><span class="stone" :class="g.color === 'B' ? 'black' : 'white'"></span></td>
              <td>{{ g.opponent_name }}</td>
              <td>{{ g.game_result || '-' }}</td>
              <td class="r mono" :class="eloClass(g.estimated_elo)">{{ g.estimated_elo || '-' }}</td>
              <td class="muted">{{ g.rank_label || '-' }}</td>
              <td class="r mono">{{ g.avg_points_lost?.toFixed(1) }}</td>
              <td class="r mono">{{ g.top1_match_rate?.toFixed(0) }}%</td>
              <td class="r muted">{{ g.analyzed_moves }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </div>
  <div class="empty" v-else>加载中...</div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, nextTick, watch } from 'vue'
import { useRoute } from 'vue-router'
import { fetchPlayerDetail, fetchPlayerTrend } from '../api'
import * as echarts from 'echarts'

const route = useRoute()
const data = ref<any>(null)
const trend = ref<any[]>([])
const trendChart = ref<HTMLDivElement>()
let chart: echarts.ECharts | null = null

const stats = computed(() => {
  if (!data.value) return { peakElo: 0, latestRank: '-', avgLoss: 0 }
  const games = data.value.games as any[]
  if (!games.length) return { peakElo: 0, latestRank: '-', avgLoss: 0 }
  const elos = games.map((g: any) => g.estimated_elo).filter(Boolean) as number[]
  const losses = games.map((g: any) => g.avg_points_lost).filter(Boolean) as number[]
  return {
    peakElo: elos.length ? Math.max(...elos) : 0,
    latestRank: games[0]?.rank_label || '-',
    avgLoss: losses.length ? losses.reduce((a: number, b: number) => a + b, 0) / losses.length : 0,
  }
})

function eloClass(elo: number) {
  if (!elo) return ''
  if (elo >= 2000) return 'elo-high'
  if (elo >= 1500) return 'elo-mid'
  return 'elo-low'
}

function initChart() {
  if (!trendChart.value || !trend.value.length) return
  if (chart) chart.dispose()
  chart = echarts.init(trendChart.value)

  const dates = trend.value.map((t: any) => t.game_date || '?')
  const elos = trend.value.map((t: any) => t.estimated_elo)
  const ranks = trend.value.map((t: any) => t.rank_label || '')
  const opponents = trend.value.map((t: any) => t.opponent_name || '')
  const colors = trend.value.map((t: any) => t.color === 'B' ? '#e5e7eb' : '#111')

  chart.setOption({
    backgroundColor: 'transparent',
    grid: { left: 60, right: 30, top: 20, bottom: 36 },
    xAxis: {
      type: 'category',
      data: dates,
      axisLine: { lineStyle: { color: '#374151' } },
      axisLabel: { color: '#6b7280', fontSize: 11, rotate: dates.length > 6 ? 30 : 0 },
    },
    yAxis: {
      type: 'value',
      name: 'ELO',
      axisLabel: { color: '#6b7280', fontSize: 11 },
      splitLine: { lineStyle: { color: 'rgba(255,255,255,0.04)' } },
      nameTextStyle: { color: '#6b7280', fontSize: 10 },
    },
    tooltip: {
      trigger: 'axis',
      backgroundColor: 'rgba(17,24,39,0.97)',
      borderColor: '#374151',
      borderWidth: 1,
      padding: [12, 16],
      textStyle: { color: '#e5e7eb', fontSize: 13 },
      formatter: (ps: any[]) => {
        const i = ps[0].dataIndex
        return `<b>${dates[i]}</b><br/>
          ELO <span style="color:#34d399;font-weight:700">${elos[i]}</span><br/>
          段位: ${ranks[i]}<br/>
          vs ${opponents[i]} (${trend.value[i].color === 'B' ? '执黑' : '执白'})`
      },
    },
    series: [{
      type: 'line',
      data: elos,
      smooth: true,
      symbol: 'circle',
      symbolSize: 10,
      lineStyle: { color: '#34d399', width: 2.5 },
      itemStyle: { color: '#34d399', borderColor: '#0f1923', borderWidth: 2 },
      areaStyle: {
        color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
          { offset: 0, color: 'rgba(52,211,153,0.18)' },
          { offset: 1, color: 'rgba(52,211,153,0)' },
        ]),
      },
      label: {
        show: elos.length <= 10,
        position: 'top',
        color: '#6b7280',
        fontSize: 10,
        formatter: (p: any) => p.value,
      },
    }, {
      type: 'line',
      data: elos,
      showSymbol: false,
      lineStyle: { width: 0 },
      areaStyle: { opacity: 0 },
      markLine: elos.length > 1 ? {
        silent: true,
        symbol: 'none',
        data: [{ type: 'average' as const, name: '平均 ELO' }],
        lineStyle: { color: 'rgba(96,165,250,0.4)', type: 'dashed', width: 1.5 },
        label: { color: '#60a5fa', fontSize: 10, formatter: '平均 {c}' },
      } : {},
    }],
  })

  window.addEventListener('resize', () => chart?.resize())
}

onMounted(async () => {
  const id = Number(route.params.id)
  data.value = await fetchPlayerDetail(id)
  trend.value = await fetchPlayerTrend(id)
  await nextTick()
  initChart()
})

watch(() => route.params.id, async (id) => {
  data.value = await fetchPlayerDetail(Number(id))
  trend.value = await fetchPlayerTrend(Number(id))
  await nextTick()
  initChart()
})
</script>

<style scoped>
.detail-page { width: 100%; }
.detail-header {
  margin-bottom: 32px;
}
.back {
  background: rgba(255,255,255,0.06);
  border: 1px solid rgba(255,255,255,0.1);
  color: #9ca3af;
  padding: 7px 16px;
  border-radius: 8px;
  font-size: 13px;
  cursor: pointer;
  margin-bottom: 20px;
  transition: all 0.15s;
}
.back:hover { background: rgba(255,255,255,0.1); color: #e5e7eb; }

.player-hero {
  display: flex;
  align-items: center;
  gap: 20px;
  flex-wrap: wrap;
}
.avatar {
  width: 60px; height: 60px;
  border-radius: 18px;
  background: linear-gradient(135deg, #3b82f6, #8b5cf6);
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 4px 16px rgba(59,130,246,0.3);
  flex-shrink: 0;
}
.avatar-text {
  font-size: 26px;
  font-weight: 700;
  color: #fff;
}
.hero-info { flex: 1; min-width: 120px; }
.name { font-size: 22px; font-weight: 700; color: #f9fafb; }
.sub { font-size: 14px; color: #6b7280; margin-top: 2px; }

.hero-stats {
  display: flex;
  gap: 28px;
}
.hs-item {
  display: flex;
  flex-direction: column;
  align-items: center;
}
.hs-val {
  font-size: 20px;
  font-weight: 700;
  color: #34d399;
}
.hs-lbl {
  font-size: 11px;
  color: #6b7280;
  margin-top: 2px;
}

.section-head {
  display: flex;
  align-items: baseline;
  gap: 10px;
  margin-bottom: 14px;
}
.section-head h3 {
  font-size: 15px;
  font-weight: 600;
  color: #d1d5db;
}
.sub-text { font-size: 12px; color: #6b7280; }

.trend-section {
  background: rgba(255,255,255,0.03);
  border: 1px solid rgba(255,255,255,0.06);
  border-radius: 14px;
  padding: 24px;
  margin-bottom: 28px;
}
.trend-chart { width: 100%; height: 300px; }

.history-section {
  background: rgba(255,255,255,0.03);
  border: 1px solid rgba(255,255,255,0.06);
  border-radius: 14px;
  padding: 24px;
}

.table-wrap { max-height: 420px; overflow-y: auto; }
table { width: 100%; border-collapse: collapse; font-size: 13px; }
th {
  color: #6b7280;
  font-weight: 500;
  text-align: left;
  padding: 8px 10px;
  border-bottom: 1px solid rgba(255,255,255,0.06);
  white-space: nowrap;
}
th.r { text-align: right; }
td {
  padding: 8px 10px;
  color: #d1d5db;
  border-bottom: 1px solid rgba(255,255,255,0.03);
  white-space: nowrap;
}
td.r { text-align: right; }
td.muted { color: #6b7280; }
td.mono { font-family: 'SF Mono', 'Cascadia Code', monospace; font-size: 12px; }

tr:hover { background: rgba(255,255,255,0.02); }

.stone {
  display: inline-block;
  width: 14px; height: 14px;
  border-radius: 50%;
  vertical-align: middle;
}
.stone.black { background: radial-gradient(circle at 40% 40%, #444, #111); }
.stone.white { background: radial-gradient(circle at 40% 40%, #fff, #ccc); border: 1px solid rgba(0,0,0,0.2); }

.elo-high { color: #34d399; font-weight: 600; }
.elo-mid { color: #f59e0b; font-weight: 600; }
.elo-low { color: #6b7280; }

.empty { text-align: center; padding: 80px 0; color: #6b7280; }
</style>
