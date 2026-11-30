<template>
  <div class="dashboard">
    <StateBlock
      v-if="loading && !nodes.length"
      variant="loading"
      title="正在读取分析数据"
      description="正在同步当前棋谱、等级分与节点分析。"
    />
    <StateBlock
      v-else-if="error && !nodes.length"
      variant="error"
      title="暂时无法读取棋谱"
      :description="error"
      @retry="emit('retry')"
    />
    <StateBlock
      v-else-if="!nodes.length"
      variant="empty"
      title="等待棋谱"
      description="请在 KaTrain 中加载 SGF 棋谱，并等待分析产生节点数据。"
    />

    <template v-else>
      <div class="notice error" v-if="error" role="status">
        <span>更新失败：{{ error }}</span>
        <span>当前仍显示上次成功读取的数据。</span>
      </div>

      <section class="player-summary" aria-label="对局双方">
        <RankCard
          v-if="meta && rank"
          :name="meta.black_name"
          :info="rank.black"
          player="B"
          :active="playerFilter === 'B'"
          @select="setFilter(playerFilter === 'B' ? 'all' : 'B')"
        />
        <RankCard
          v-if="meta && rank"
          :name="meta.white_name"
          :info="rank.white"
          player="W"
          :active="playerFilter === 'W'"
          @select="setFilter(playerFilter === 'W' ? 'all' : 'W')"
        />
      </section>

      <div class="analysis-toolbar">
        <div class="segmented" role="group" aria-label="棋手筛选">
          <button
            v-for="option in filterOptions"
            :key="option.value"
            type="button"
            :class="{ active: playerFilter === option.value }"
            :aria-pressed="playerFilter === option.value"
            @click="setFilter(option.value)"
          >
            {{ option.label }}
          </button>
        </div>

        <label class="threshold-control">
          <span>失误阈值</span>
          <input v-model.number="threshold" type="range" min="0" max="15" step="0.5" />
          <output class="numeric">≥ {{ threshold.toFixed(1) }} 目</output>
        </label>

        <span class="mistake-count">{{ mistakeCount }} 处失误</span>
      </div>

      <Panel title="恶手分布" description="按手数查看失分，点击节点查看该手着手前的局面与推荐着。">
        <template #actions>
          <span class="panel-meta numeric">{{ mistakeCount }} 处</span>
        </template>
        <MistakeAxis
          :nodes="nodes"
          :total-moves="meta?.total_moves || 0"
          :current-depth="currentDepth"
          :player-filter="playerFilter"
          :threshold="threshold"
          @navigate="openReview"
        />
      </Panel>

      <div class="analysis-grid">
        <Panel title="目差与胜率" description="两条曲线跟随当前棋手筛选同步变化。">
          <TrendChart :nodes="nodes" :current-depth="currentDepth" :player-filter="playerFilter" />
        </Panel>

        <Panel title="恶手列表" description="按失分从高到低排列，点击后在网页内复盘。">
          <MistakeTable
            :nodes="nodes"
            :current-depth="currentDepth"
            :player-filter="playerFilter"
            :threshold="threshold"
            @navigate="openReview"
          />
        </Panel>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import type { GameMeta, GameNode, RankInfo } from '../types'
import { filterMistakes, type PlayerFilter } from '../utils/analysis'
import Panel from '../components/Panel.vue'
import RankCard from '../components/RankCard.vue'
import StateBlock from '../components/StateBlock.vue'
import MistakeAxis from '../components/MistakeAxis.vue'
import MistakeTable from '../components/MistakeTable.vue'
import TrendChart from '../components/TrendChart.vue'

const props = defineProps<{
  meta: GameMeta | null
  nodes: GameNode[]
  rank: RankInfo | null
  currentDepth: number
  loading: boolean
  error: string
  playerFilter: PlayerFilter
}>()

const emit = defineEmits<{
  openReview: [depths: number[], depth: number]
  setFilter: [filter: PlayerFilter]
  retry: []
}>()

const threshold = ref(5)
const filterOptions: { value: PlayerFilter; label: string }[] = [
  { value: 'all', label: '全部' },
  { value: 'B', label: '黑棋' },
  { value: 'W', label: '白棋' },
]
const mistakeDepths = computed(() => filterMistakes(props.nodes, threshold.value, props.playerFilter)
  .map((node) => Math.max(0, node.depth - 1))
  .sort((a, b) => a - b))
const mistakeCount = computed(() => mistakeDepths.value.length)

function setFilter(filter: PlayerFilter) {
  emit('setFilter', filter)
}

function openReview(depth: number) {
  emit('openReview', mistakeDepths.value, Math.max(0, depth - 1))
}
</script>

<style scoped>
.dashboard {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: var(--space-5);
}

.notice {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-4);
  padding: var(--space-3) var(--space-4);
  border-radius: var(--radius-md);
  font-size: var(--text-sm);
}

.notice.error {
  background: var(--color-danger-soft);
  color: var(--color-danger);
}

.notice span:last-child {
  color: var(--color-text-secondary);
  font-size: var(--text-xs);
}

.player-summary {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--space-4);
}

.analysis-toolbar {
  display: flex;
  align-items: center;
  gap: var(--space-5);
  padding: var(--space-3) var(--space-4);
  background: var(--color-surface);
  border: var(--border-width) solid var(--color-border);
  border-radius: var(--radius-md);
}

.segmented {
  display: inline-flex;
  flex: 0 0 auto;
  gap: 2px;
  padding: 3px;
  background: var(--color-surface-hover);
  border-radius: var(--radius-md);
}

.segmented button {
  min-width: 56px;
  min-height: 34px;
  padding: 0 var(--space-3);
  border: 0;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--color-text-secondary);
  font-size: var(--text-sm);
  cursor: pointer;
}

.segmented button.active {
  background: var(--color-surface);
  box-shadow: 0 1px 3px rgba(38, 40, 38, 0.1);
  color: var(--color-accent);
  font-weight: 600;
}

.threshold-control {
  display: flex;
  min-width: 0;
  flex: 1;
  align-items: center;
  gap: var(--space-3);
  color: var(--color-text-secondary);
  font-size: var(--text-xs);
  white-space: nowrap;
}

.threshold-control input {
  width: min(180px, 100%);
  accent-color: var(--color-warning);
}

.threshold-control output {
  min-width: 72px;
  color: var(--color-warning);
  font-weight: 600;
}

.mistake-count,
.panel-meta {
  color: var(--color-text-secondary);
  font-size: var(--text-xs);
  white-space: nowrap;
}

.analysis-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.15fr) minmax(0, 0.85fr);
  gap: var(--space-5);
  align-items: start;
}

@media (max-width: 1100px) {
  .analysis-toolbar {
    align-items: flex-start;
    flex-wrap: wrap;
    gap: var(--space-3) var(--space-4);
  }

  .threshold-control {
    flex-basis: 100%;
    order: 3;
  }

  .threshold-control input {
    flex: 1;
  }

  .mistake-count {
    margin-left: auto;
  }

  .analysis-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 640px) {
  .player-summary {
    grid-template-columns: 1fr;
  }

  .notice {
    align-items: flex-start;
    flex-direction: column;
    gap: 2px;
  }
}
</style>
