<template>
  <div class="review-chart-shell">
    <div class="chart-toolbar">
      <span class="current-marker-label"><i aria-hidden="true"></i>当前手</span>
      <div class="chart-modes" role="group" aria-label="走势图显示模式">
        <button type="button" :class="{ active: mode === 'both' }" :aria-pressed="mode === 'both'" @click="mode = 'both'">双轴</button>
        <button type="button" :class="{ active: mode === 'winrate' }" :aria-pressed="mode === 'winrate'" @click="mode = 'winrate'">胜率</button>
        <button type="button" :class="{ active: mode === 'score' }" :aria-pressed="mode === 'score'" @click="mode = 'score'">目差</button>
      </div>
    </div>
    <div ref="chartRef" class="review-chart" role="img" aria-label="全局目差与胜率曲线，点击可跳转到对应手数"></div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, type Ref } from 'vue'
import type { EChartsOption } from 'echarts'
import type { GameNode } from '../types'
import { chartTheme } from '../utils/chartTheme'
import { useChart } from '../composables/useChart'

const props = defineProps<{
  nodes: GameNode[]
  currentDepth: number
  mistakeDepths: number[]
}>()

const emit = defineEmits<{ select: [depth: number] }>()
const mode = ref<'both' | 'winrate' | 'score'>('both')

const option = computed<EChartsOption>(() => {
  const depths = props.nodes.map((node) => node.depth)
  const scores = props.nodes.map((node) => node.score)
  const winrates = props.nodes.map((node) => node.winrate)
  const mistakeSet = new Set(props.mistakeDepths.map((depth) => depth + 1))
  const mistakes = props.nodes
    .filter((node) => mistakeSet.has(node.depth) && node.winrate !== null)
    .map((node) => [node.depth, node.winrate])
  const maxDepth = Math.max(1, ...depths)
  const showScore = mode.value !== 'winrate'
  const showWinrate = mode.value !== 'score'
  const scoreAxis = {
    type: 'value' as const,
    axisLabel: { color: chartTheme.text, fontSize: 11 },
    splitLine: { show: showScore, lineStyle: { color: chartTheme.grid } },
  }
  const winrateAxis = {
    type: 'value' as const,
    min: 0,
    max: 100,
    axisLabel: { color: chartTheme.text, fontSize: 11 },
    splitLine: { show: false },
  }
  const legendData = [
    ...(showScore ? ['目差'] : []),
    ...(showWinrate ? ['胜率', '失误'] : []),
  ]

  return {
    backgroundColor: 'transparent',
    grid: { left: 46, right: mode.value === 'both' ? 38 : 16, top: 30, bottom: 28 },
    legend: {
      data: legendData,
      top: 0,
      icon: 'roundRect',
      itemWidth: 12,
      itemHeight: 3,
      textStyle: { color: chartTheme.text, fontSize: 11 },
    },
    tooltip: {
      trigger: 'axis',
      ...chartTheme.tooltip,
      formatter: (params: unknown) => {
        const items = params as { dataIndex: number; seriesName: string; value: [number, number | null] }[]
        const first = items[0]
        if (!first) return ''
        const index = first.dataIndex
        return `<b>第 ${depths[index]} 手</b><br/>目差：${scores[index] ?? '-'}<br/>胜率：${winrates[index] ?? '-'}%`
      },
    },
    xAxis: {
      type: 'value',
      min: 0,
      max: maxDepth,
      axisLabel: { color: chartTheme.text, fontSize: 11 },
      axisLine: { lineStyle: { color: chartTheme.border } },
      splitLine: { show: false },
    },
    yAxis: mode.value === 'both' ? [scoreAxis, winrateAxis] : showScore ? scoreAxis : winrateAxis,
    series: [
      ...(showScore ? [{
        name: '目差',
        type: 'line' as const,
        data: depths.map((depth, index) => [depth, scores[index]]),
        smooth: true,
        symbol: 'none',
        lineStyle: { color: chartTheme.accent, width: 2 },
        markLine: {
          silent: true,
          symbol: 'none',
          label: { show: false },
          lineStyle: { color: chartTheme.muted, type: 'dashed' as const, width: 1 },
          data: [{ xAxis: props.currentDepth }],
        },
      }] : []),
      ...(showWinrate ? [{
        name: '胜率',
        type: 'line' as const,
        yAxisIndex: mode.value === 'both' ? 1 : 0,
        data: depths.map((depth, index) => [depth, winrates[index]]),
        smooth: true,
        symbol: 'none',
        lineStyle: { color: chartTheme.winrate, width: 2 },
        ...(mode.value === 'winrate' ? {
          markLine: {
            silent: true,
            symbol: 'none',
            label: { show: false },
            lineStyle: { color: chartTheme.muted, type: 'dashed' as const, width: 1 },
            data: [{ xAxis: props.currentDepth }],
          },
        } : {}),
      }] : []),
      ...(showWinrate ? [{
        name: '失误',
        type: 'scatter' as const,
        yAxisIndex: mode.value === 'both' ? 1 : 0,
        data: mistakes,
        symbolSize: 7,
        itemStyle: { color: chartTheme.danger, borderColor: '#fff', borderWidth: 1.5 },
      }] : []),
    ],
  }
})

function handleClick(params: unknown) {
  const value = (params as { data?: [number, number | null] }).data
  if (value && Number.isFinite(value[0])) emit('select', value[0])
}

const { chartRef } = useChart(option as Ref<EChartsOption>, (chart) => {
  chart.on('click', handleClick)
})
</script>

<style scoped>
.review-chart-shell {
  display: flex;
  width: 100%;
  height: 100%;
  min-height: 220px;
  flex-direction: column;
}
.chart-toolbar {
  display: flex;
  flex: 0 0 auto;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 4px;
}
.current-marker-label {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  color: var(--color-text-tertiary);
  font-size: 10px;
}
.current-marker-label i {
  width: 12px;
  border-top: 1px dashed var(--color-text-tertiary);
}
.chart-modes {
  display: inline-flex;
  gap: 2px;
  padding: 2px;
  border-radius: 5px;
  background: var(--color-surface-hover);
}
.chart-modes button {
  min-height: 24px;
  padding: 0 8px;
  border: 0;
  border-radius: 4px;
  background: transparent;
  color: var(--color-text-secondary);
  font-size: 10px;
  cursor: pointer;
}
.chart-modes button.active {
  background: var(--color-surface);
  color: var(--color-accent);
  box-shadow: 0 1px 3px rgba(38, 40, 38, 0.08);
  font-weight: 600;
}
.review-chart {
  width: 100%;
  min-height: 0;
  flex: 1;
}
</style>
