<template>
  <div class="trend-chart">
    <div class="header">走势图</div>
    <div ref="chartRef" class="chart"></div>
  </div>
</template>

<script setup lang="ts">
import { ref, watch, onMounted, onUnmounted } from 'vue'
import * as echarts from 'echarts'
import type { GameNode } from '../types'

const props = defineProps<{
  nodes: GameNode[]
  currentDepth: number
}>()

const chartRef = ref<HTMLDivElement>()
let chart: echarts.ECharts | null = null

function buildOption() {
  const depths = props.nodes.map(n => n.depth)
  const scores = props.nodes.map(n => n.score ?? null)
  const winrates = props.nodes.map(n => n.winrate ?? null)

  return {
    backgroundColor: 'transparent',
    grid: { left: 48, right: 48, top: 10, bottom: 24 },
    legend: {
      data: ['目差', '胜率'],
      bottom: 0,
      textStyle: { color: '#9ca3af', fontSize: 11 },
    },
    xAxis: {
      type: 'value' as const,
      axisLabel: { color: '#6b7280', fontSize: 10 },
      splitLine: { show: false },
    },
    yAxis: [
      {
        type: 'value' as const,
        name: '目',
        nameTextStyle: { color: '#60a5fa', fontSize: 10 },
        axisLabel: { color: '#6b7280', fontSize: 10 },
        splitLine: { lineStyle: { color: 'rgba(255,255,255,0.04)' } },
      },
      {
        type: 'value' as const,
        name: '%',
        min: 0, max: 100,
        nameTextStyle: { color: '#34d399', fontSize: 10 },
        axisLabel: { color: '#6b7280', fontSize: 10 },
        splitLine: { show: false },
      },
    ],
    series: [
      {
        name: '目差',
        type: 'line' as const,
        data: depths.map((d, i) => [d, scores[i]]),
        smooth: true,
        symbol: 'none',
        lineStyle: { color: '#60a5fa', width: 1.5 },
        areaStyle: { color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
          { offset: 0, color: 'rgba(96,165,250,0.1)' },
          { offset: 1, color: 'rgba(96,165,250,0)' },
        ])},
      },
      {
        name: '胜率',
        type: 'line' as const,
        yAxisIndex: 1,
        data: depths.map((d, i) => [d, winrates[i]]),
        smooth: true,
        symbol: 'none',
        lineStyle: { color: '#34d399', width: 1.5 },
        areaStyle: { color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
          { offset: 0, color: 'rgba(52,211,153,0.1)' },
          { offset: 1, color: 'rgba(52,211,153,0)' },
        ])},
      },
    ],
  }
}

watch([() => props.nodes], () => {
  if (chart) chart.setOption(buildOption(), true)
}, { deep: true })

onMounted(() => {
  if (chartRef.value) {
    chart = echarts.init(chartRef.value)
    chart.setOption(buildOption())
    window.addEventListener('resize', () => chart?.resize())
  }
})

onUnmounted(() => { chart?.dispose() })
</script>

<style scoped>
.trend-chart {
  background: rgba(255,255,255,0.03);
  border: 1px solid rgba(255,255,255,0.06);
  border-radius: 12px;
  padding: 16px;
}
.header {
  font-size: 13px;
  font-weight: 600;
  color: #d1d5db;
  margin-bottom: 4px;
}
.chart { width: 100%; height: 220px; }
</style>
