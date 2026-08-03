<template>
  <div class="mistake-table">
    <div class="header">恶手列表 <span class="count">({{ visible.length }})</span></div>
    <div class="controls">
      <div class="threshold">
        <input type="range" min="0" max="15" step="0.5" v-model.number="threshold" />
        <span class="val">≥ {{ threshold }} 目</span>
      </div>
    </div>
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th></th>
            <th>手</th>
            <th>坐标</th>
            <th>失分</th>
            <th>胜率</th>
            <th>推荐</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="m in visible"
            :key="m.depth"
            :class="{ current: m.depth === currentDepth }"
            @click="emit('navigate', m.depth)"
          >
            <td><span class="stone" :class="m.player === 'B' ? 'black' : 'white'"></span></td>
            <td class="depth-col">{{ m.depth }}</td>
            <td>{{ m.gtp }}</td>
            <td :class="lossClass(m.points_lost ?? 0)">{{ (m.points_lost ?? 0).toFixed(1) }}目</td>
            <td :class="wrClass(m.wr_lost ?? 0)">{{ wrText(m.wr_lost ?? 0) }}</td>
            <td class="rec-col">{{ m.top_move || '-' }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import type { GameNode } from '../types'

const props = defineProps<{
  nodes: GameNode[]
  currentDepth: number
  playerFilter: 'all' | 'B' | 'W'
}>()
const emit = defineEmits<{ navigate: [depth: number] }>()

const threshold = ref(5)

const visible = computed(() =>
  props.nodes
    .filter(n => {
      if (!n.points_lost || n.points_lost <= threshold.value) return false
      if (props.playerFilter === 'B') return n.player === 'B'
      if (props.playerFilter === 'W') return n.player === 'W'
      return true
    })
    .sort((a, b) => (b.points_lost ?? 0) - (a.points_lost ?? 0))
)

function lossClass(pts: number): string {
  if (pts >= 10) return 'loss-high'
  if (pts >= 5) return 'loss-mid'
  return 'loss-low'
}
function wrClass(v: number): string {
  return Math.abs(v) > 0.5 ? 'wr-bad' : ''
}
function wrText(v: number): string {
  return Math.abs(v) > 0.5 ? `${v > 0 ? '-' : '+'}${Math.abs(v).toFixed(0)}%` : '-'
}
</script>

<style scoped>
.mistake-table {
  background: rgba(255,255,255,0.03);
  border: 1px solid rgba(255,255,255,0.06);
  border-radius: 12px;
  padding: 16px;
}
.header { font-size: 13px; font-weight: 600; color: #d1d5db; margin-bottom: 8px; }
.count { font-weight: 400; color: #6b7280; }
.threshold { display: flex; align-items: center; gap: 6px; margin-bottom: 10px; }
.threshold input { width: 100px; accent-color: #f97316; }
.val { font-size: 11px; color: #6b7280; }
.controls { display: flex; align-items: center; gap: 12px; margin-bottom: 10px; }
.table-wrap { max-height: 320px; overflow-y: auto; }
table { width: 100%; border-collapse: collapse; font-size: 12px; }
th { color: #6b7280; font-weight: 500; text-align: left; padding: 6px 8px; border-bottom: 1px solid rgba(255,255,255,0.06); }
td { padding: 5px 8px; color: #d1d5db; border-bottom: 1px solid rgba(255,255,255,0.03); }
tr { cursor: pointer; transition: background 0.15s; }
tr:hover { background: rgba(255,255,255,0.04); }
tr.current { background: rgba(96,165,250,0.1); }
.stone {
  display: inline-block;
  width: 14px; height: 14px;
  border-radius: 50%;
  vertical-align: middle;
}
.stone.black { background: radial-gradient(circle at 40% 40%, #444, #111); }
.stone.white { background: radial-gradient(circle at 40% 40%, #fff, #ccc); border: 1px solid rgba(0,0,0,0.15); }
.depth-col { font-weight: 600; color: #e5e7eb; }
.loss-high { color: #ef4444; font-weight: 600; }
.loss-mid { color: #f97316; font-weight: 600; }
.loss-low { color: #eab308; }
.wr-bad { color: #f87171; font-weight: 600; }
.rec-col { color: #6b7280; }
</style>
