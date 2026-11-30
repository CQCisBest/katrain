<template>
  <div class="mistake-table">
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th scope="col">棋手</th>
            <th scope="col">手</th>
            <th scope="col">坐标</th>
            <th scope="col">失分</th>
            <th scope="col">胜率</th>
            <th scope="col">推荐</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="move in visible"
            :key="move.depth"
            :class="{ current: move.depth === currentDepth }"
            :aria-current="move.depth === currentDepth ? 'true' : undefined"
            tabindex="0"
            @click="emit('navigate', move.depth)"
            @keydown.enter.prevent="emit('navigate', move.depth)"
            @keydown.space.prevent="emit('navigate', move.depth)"
          >
            <td><span class="stone" :class="move.player === 'B' ? 'black' : 'white'" aria-hidden="true"></span></td>
            <td class="numeric depth-col">{{ move.depth }}</td>
            <td class="numeric">{{ move.gtp }}</td>
            <td class="numeric" :class="`loss-${lossLevel(move.points_lost ?? 0)}`">{{ (move.points_lost ?? 0).toFixed(1) }} 目</td>
            <td class="numeric" :class="{ 'wr-bad': Math.abs(move.wr_lost ?? 0) > 0.5 }">{{ formatWinrateLoss(move.wr_lost) }}</td>
            <td class="rec-col">{{ move.top_move || '-' }}</td>
          </tr>
          <tr v-if="!visible.length">
            <td colspan="6" class="empty-cell">当前筛选下没有达到阈值的失误。</td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import type { GameNode } from '../types'
import { filterMistakes, formatWinrateLoss, lossLevel, type PlayerFilter } from '../utils/analysis'

const props = defineProps<{
  nodes: GameNode[]
  currentDepth: number
  playerFilter: PlayerFilter
  threshold: number
}>()

const emit = defineEmits<{ navigate: [depth: number] }>()

const visible = computed(() => filterMistakes(props.nodes, props.threshold, props.playerFilter)
  .slice()
  .sort((a, b) => (b.points_lost ?? 0) - (a.points_lost ?? 0)))
</script>

<style scoped>
.mistake-table {
  min-width: 0;
}

.table-wrap {
  max-height: 344px;
  overflow: auto;
}

table {
  width: 100%;
  min-width: 480px;
  border-collapse: collapse;
  font-size: var(--text-xs);
}

th {
  position: sticky;
  top: 0;
  z-index: 1;
  padding: var(--space-2) var(--space-3);
  background: var(--color-surface-subtle);
  color: var(--color-text-secondary);
  font-weight: 500;
  text-align: left;
  white-space: nowrap;
}

td {
  padding: var(--space-3);
  border-top: var(--border-width) solid var(--color-border);
  color: var(--color-text);
  white-space: nowrap;
}

tbody tr {
  cursor: pointer;
  transition: background 0.15s ease;
}

tbody tr:hover,
tbody tr.current {
  background: var(--color-accent-soft);
}

.stone {
  display: inline-block;
  width: 13px;
  height: 13px;
  border-radius: 50%;
  vertical-align: middle;
}

.stone.black { background: var(--color-black-stone); }
.stone.white { background: var(--color-white-stone); border: 1px solid var(--color-border-strong); }
.depth-col { font-weight: 650; }
.loss-high { color: var(--color-danger); font-weight: 650; }
.loss-mid { color: var(--color-warning); font-weight: 650; }
.loss-low { color: #8b7a4e; }
.wr-bad { color: var(--color-danger); font-weight: 600; }
.rec-col { color: var(--color-text-secondary); }
.empty-cell {
  padding: var(--space-6) var(--space-3);
  color: var(--color-text-secondary);
  text-align: center;
  cursor: default;
}
</style>
