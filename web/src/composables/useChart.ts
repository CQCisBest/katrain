import { nextTick, onBeforeUnmount, onMounted, ref, shallowRef, watch, type Ref } from 'vue'
import * as echarts from 'echarts'
import type { EChartsOption } from 'echarts'

export function useChart(option: Ref<EChartsOption>, setup?: (chart: echarts.ECharts) => void) {
  const chartRef = ref<HTMLDivElement>()
  const chart = shallowRef<echarts.ECharts | null>(null)
  let observer: ResizeObserver | null = null

  function render() {
    if (!chartRef.value) return
    if (chart.value && chart.value.getDom() !== chartRef.value) {
      observer?.disconnect()
      chart.value.dispose()
      chart.value = null
    }
    if (!chart.value) {
      chart.value = echarts.init(chartRef.value)
      observer = new ResizeObserver(() => chart.value?.resize())
      observer.observe(chartRef.value)
      setup?.(chart.value)
    }
    chart.value.setOption(option.value, true)
  }

  watch(option, async () => {
    await nextTick()
    render()
  }, { deep: true })
  onMounted(render)
  onBeforeUnmount(() => {
    observer?.disconnect()
    chart.value?.dispose()
    chart.value = null
  })

  return { chartRef, chart, render }
}
