<template>
  <div class="mistake-axis">
    <div class="header-bar">
      <span class="label">恶手分布</span>
      <div class="threshold">
        <label>阈值</label>
        <input type="range" min="0" max="15" step="0.5" v-model.number="threshold" />
        <span class="val">{{ threshold }}目</span>
      </div>
      <span class="count">{{ filtered.length }} 处</span>
    </div>
    <div ref="chartRef" class="chart"></div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch, onMounted, onUnmounted } from 'vue'
import * as echarts from 'echarts'
import type { GameNode } from '../types'

const props = defineProps<{
  nodes: GameNode[]
  totalMoves: number
  currentDepth: number
  playerFilter: 'all' | 'B' | 'W'
}>()

const emit = defineEmits<{ navigate: [depth: number] }>()

const threshold = ref(5)
const chartRef = ref<HTMLDivElement>()
let chart: echarts.ECharts | null = null

const filtered = computed(() =>
  props.nodes.filter(n => {
    if (!n.points_lost || n.points_lost <= threshold.value) return false
    if (props.playerFilter === 'B') return n.player === 'B'
    if (props.playerFilter === 'W') return n.player === 'W'
    return true
  })
)

function lossColor(pts: number): string {
  if (pts >= 10) return '#ef4444'
  if (pts >= 5) return '#f97316'
  if (pts >= 2) return '#eab308'
  return '#94a3b8'
}

function buildOption() {
  const bData: any[] = []
  const wData: any[] = []

  for (const m of filtered.value) {
    const y = m.points_lost ?? 0
    const d = {
      value: [m.depth, y],
      depth: m.depth,
      gtp: m.gtp,
      pts: m.points_lost,
      wr: m.wr_lost ?? 0,
      top: m.top_move,
    }
    if (m.player === 'B') bData.push(d)
    else wData.push(d)
  }

  return {
    backgroundColor: 'transparent',
    grid: { left: 44, right: 16, top: 8, bottom: 32 },
    xAxis: {
      type: 'value' as const,
      min: 1,
      max: props.totalMoves,
      name: '手数',
      nameTextStyle: { color: '#6b7280', fontSize: 10 },
      axisLine: { lineStyle: { color: '#374151' } },
      axisLabel: { color: '#9ca3af', fontSize: 10 },
      splitLine: { show: false },
    },
    yAxis: {
      type: 'value' as const,
      name: '失分 (目)',
      nameTextStyle: { color: '#6b7280', fontSize: 10 },
      axisLabel: { color: '#6b7280', fontSize: 10 },
      splitLine: { lineStyle: { color: 'rgba(255,255,255,0.04)' } },
    },
    tooltip: {
      trigger: 'item' as const,
      backgroundColor: 'rgba(17,24,39,0.95)',
      borderColor: '#374151',
      textStyle: { color: '#e5e7eb', fontSize: 12 },
      formatter: (p: any) => {
        const d = p.data
        const color = d.pts >= 10 ? '#ef4444' : d.pts >= 5 ? '#f97316' : '#eab308'
        return `<b>第${d.depth}手 ${d.gtp}</b><br/>
          失<span style="color:${color}">${d.pts}目</span>  | 
          胜率<span style="color:#f87171">${d.wr > 0 ? '-' : '+'}${Math.abs(d.wr)}%</span><br/>
          ${d.top ? '推荐 ' + d.top : ''}`
      },
    },
    series: [
      ...(bData.length > 0 ? [{
        name: '黑棋',
        type: 'scatter' as const,
        data: bData,
        symbolSize: 14,
        itemStyle: {
          color: (p: any) => lossColor(p.data.pts),
          borderColor: '#111',
          borderWidth: 2,
          opacity: 0.9,
        },
        emphasis: {
          scale: 1.5,
          itemStyle: { shadowBlur: 12, shadowColor: 'rgba(239,68,68,0.4)' },
        },
      }] : []),
      ...(wData.length > 0 ? [{
        name: '白棋',
        type: 'scatter' as const,
        data: wData,
        symbolSize: 14,
        itemStyle: {
          color: (p: any) => lossColor(p.data.pts),
          borderColor: '#eee',
          borderWidth: 2,
          opacity: 0.9,
        },
        emphasis: {
          scale: 1.5,
          itemStyle: { shadowBlur: 12, shadowColor: 'rgba(239,68,68,0.4)' },
        },
      }] : []),
    ],
  }
}

function handleClick(params: any) {
  if (params.data && params.data.depth) {
    emit('navigate', params.data.depth)
  }
}

watch([filtered, () => props.playerFilter], () => {
  if (chart) chart.setOption(buildOption(), true)
}, { deep: true })

onMounted(() => {
  if (chartRef.value) {
    chart = echarts.init(chartRef.value)
    chart.setOption(buildOption())
    chart.on('click', handleClick)
    window.addEventListener('resize', () => chart?.resize())
  }
})

onUnmounted(() => { chart?.dispose() })
</script>

<style scoped>
.mistake-axis { width: 100%; }
.header-bar {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 8px;
  flex-wrap: wrap;
}
.label { font-size: 13px; font-weight: 600; color: #d1d5db; }
.threshold {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 11px;
  color: #6b7280;
}
.threshold input { width: 80px; accent-color: #f97316; }
.val { color: #f97316; font-weight: 600; min-width: 36px; }
.count { font-size: 12px; color: #6b7280; margin-left: auto; }
.chart { width: 100%; height: 280px; }
</style>
