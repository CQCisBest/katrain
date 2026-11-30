<template>
  <div class="trend-chart">
    <div ref="chartRef" class="chart"></div>
  </div>
</template>

<script setup lang="ts">
import { computed, type Ref } from 'vue'
import type { EChartsOption } from 'echarts'
import type { GameNode } from '../types'
import type { PlayerFilter } from '../utils/analysis'
import { chartTheme } from '../utils/chartTheme'
import { useChart } from '../composables/useChart'

const props = defineProps<{
  nodes: GameNode[]
  currentDepth: number
  playerFilter: PlayerFilter
}>()

const visibleNodes = computed(() => props.nodes.filter((node) =>
  props.playerFilter === 'all' || node.player === props.playerFilter,
))

const option = computed<EChartsOption>(() => {
  const depths = visibleNodes.value.map((node) => node.depth)
  const scores = visibleNodes.value.map((node) => node.score)
  const winrates = visibleNodes.value.map((node) => node.winrate)
  const currentMark = props.currentDepth > 0 ? [{ xAxis: props.currentDepth }] : []

  return {
    backgroundColor: 'transparent',
    grid: { left: 64, right: 64, top: 44, bottom: 64 },
    legend: {
      data: ['目差', '胜率'],
      bottom: 0,
      icon: 'roundRect',
      itemWidth: 14,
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
        const score = scores[index]
        const winrate = winrates[index]
        return `<b>第 ${depths[index]} 手</b><br/>
          目差：${score === null ? '-' : score.toFixed(1)}<br/>
          胜率：${winrate === null ? '-' : `${winrate.toFixed(1)}%`}`
      },
    },
    xAxis: {
      type: 'value',
      min: 1,
      name: '手数',
      nameLocation: 'middle',
      nameGap: 28,
      nameTextStyle: { color: chartTheme.text, fontSize: 10 },
      axisLabel: { color: chartTheme.text, fontSize: 10 },
      axisLine: { lineStyle: { color: chartTheme.border } },
      splitLine: { show: false },
    },
    yAxis: [
      {
        type: 'value',
        name: '目差（目）',
        nameGap: 14,
        nameTextStyle: { color: chartTheme.accent, fontSize: 10 },
        axisLabel: { color: chartTheme.text, fontSize: 10 },
        splitLine: { lineStyle: { color: chartTheme.grid } },
      },
      {
        type: 'value',
        name: '胜率（%）',
        nameGap: 14,
        min: 0,
        max: 100,
        nameTextStyle: { color: chartTheme.winrate, fontSize: 10 },
        axisLabel: { color: chartTheme.text, fontSize: 10 },
        splitLine: { show: false },
      },
    ],
    series: [
      {
        name: '目差',
        type: 'line',
        data: depths.map((depth, index) => [depth, scores[index]]),
        smooth: true,
        symbol: 'none',
        lineStyle: { color: chartTheme.accent, width: 2 },
        areaStyle: {
          color: {
            type: 'linear', x: 0, y: 0, x2: 0, y2: 1,
            colorStops: [
              { offset: 0, color: 'rgba(69,106,122,0.12)' },
              { offset: 1, color: 'rgba(69,106,122,0)' },
            ],
          },
        },
        markLine: {
          silent: true,
          symbol: 'none',
          label: { show: false },
          lineStyle: { color: chartTheme.muted, type: 'dashed', width: 1 },
          data: currentMark,
        },
      },
      {
        name: '胜率',
        type: 'line',
        yAxisIndex: 1,
        data: depths.map((depth, index) => [depth, winrates[index]]),
        smooth: true,
        symbol: 'none',
        lineStyle: { color: chartTheme.winrate, width: 2 },
        areaStyle: {
          color: {
            type: 'linear', x: 0, y: 0, x2: 0, y2: 1,
            colorStops: [
              { offset: 0, color: 'rgba(95,130,120,0.1)' },
              { offset: 1, color: 'rgba(95,130,120,0)' },
            ],
          },
        },
      },
    ],
  }
})

const { chartRef } = useChart(option as Ref<EChartsOption>)
</script>

<style scoped>
.trend-chart {
  min-width: 0;
}

.chart {
  width: 100%;
  height: 300px;
}
</style>
