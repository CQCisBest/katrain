<template>
  <div class="mistake-axis">
    <div ref="chartRef" class="chart"></div>
  </div>
</template>

<script setup lang="ts">
import { computed, type Ref } from 'vue'
import type { EChartsOption } from 'echarts'
import type { GameNode } from '../types'
import { filterMistakes, lossColor, type PlayerFilter } from '../utils/analysis'
import { chartTheme, escapeHtml } from '../utils/chartTheme'
import { useChart } from '../composables/useChart'

const props = defineProps<{
  nodes: GameNode[]
  totalMoves: number
  currentDepth: number
  playerFilter: PlayerFilter
  threshold: number
}>()

const emit = defineEmits<{ navigate: [depth: number] }>()

type MistakePoint = {
  value: [number, number]
  depth: number
  gtp: string
  points: number
  winrateLoss: number | null
  topMove: string
}

function buildSeries(player: 'B' | 'W') {
  return filterMistakes(props.nodes, props.threshold, props.playerFilter)
    .filter((node) => node.player === player)
    .map((node): MistakePoint => ({
      value: [node.depth, node.points_lost ?? 0],
      depth: node.depth,
      gtp: node.gtp,
      points: node.points_lost ?? 0,
      winrateLoss: node.wr_lost,
      topMove: node.top_move,
    }))
}

const option = computed<EChartsOption>(() => {
  const blackData = buildSeries('B')
  const whiteData = buildSeries('W')
  const currentMark = props.currentDepth > 0 ? [{ xAxis: props.currentDepth }] : []

  return {
    backgroundColor: 'transparent',
    grid: { left: 52, right: 24, top: 20, bottom: 44 },
    tooltip: {
      trigger: 'item',
      ...chartTheme.tooltip,
      formatter: (params: unknown) => {
        const point = (params as { data?: MistakePoint }).data
        if (!point) return ''
        const winrate = point.winrateLoss === null ? '-' : `${point.winrateLoss > 0 ? '-' : '+'}${Math.abs(point.winrateLoss).toFixed(1)}%`
        const recommendation = point.topMove ? `<br/>推荐着法：${escapeHtml(point.topMove)}` : ''
        return `<b>第 ${point.depth} 手 · ${escapeHtml(point.gtp)}</b><br/>
          失分：${point.points.toFixed(1)} 目<br/>
          胜率变化：${winrate}${recommendation}`
      },
    },
    xAxis: {
      type: 'value',
      min: 1,
      max: Math.max(props.totalMoves, 1),
      name: '手数',
      nameLocation: 'middle',
      nameGap: 28,
      nameTextStyle: { color: chartTheme.text, fontSize: 10 },
      axisLabel: { color: chartTheme.text, fontSize: 10 },
      axisLine: { lineStyle: { color: chartTheme.border } },
      splitLine: { show: false },
    },
    yAxis: {
      type: 'value',
      name: '失分（目）',
      nameTextStyle: { color: chartTheme.text, fontSize: 10 },
      axisLabel: { color: chartTheme.text, fontSize: 10 },
      splitLine: { lineStyle: { color: chartTheme.grid } },
    },
    series: [
      {
        name: '黑棋',
        type: 'scatter',
        data: blackData,
        symbolSize: 13,
        itemStyle: {
          color: (params: unknown) => lossColor((params as { data: MistakePoint }).data.points),
          borderColor: chartTheme.blackStone,
          borderWidth: 2,
        },
        emphasis: { scale: 1.35 },
        markLine: {
          silent: true,
          symbol: 'none',
          label: { show: false },
          lineStyle: { color: chartTheme.muted, type: 'dashed', width: 1 },
          data: currentMark,
        },
      },
      {
        name: '白棋',
        type: 'scatter',
        data: whiteData,
        symbolSize: 13,
        itemStyle: {
          color: (params: unknown) => lossColor((params as { data: MistakePoint }).data.points),
          borderColor: chartTheme.whiteStone,
          borderWidth: 2,
        },
        emphasis: { scale: 1.35 },
      },
    ],
  }
})

function handleClick(params: unknown) {
  const point = (params as { data?: MistakePoint }).data
  if (point) emit('navigate', point.depth)
}

const { chartRef } = useChart(option as Ref<EChartsOption>, (chart) => {
  chart.on('click', handleClick)
})
</script>

<style scoped>
.mistake-axis {
  min-width: 0;
}

.chart {
  width: 100%;
  height: 300px;
}
</style>
