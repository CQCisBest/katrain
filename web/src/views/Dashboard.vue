<template>
  <div class="dashboard">
    <div class="status-bar" v-if="loading">
      <span class="status">⏳ 分析中...</span>
    </div>
    <div class="status-bar" v-if="error">
      <span class="status error">{{ error }}</span>
    </div>
    <div class="status-bar" v-if="!loading && !error && nodes.length">
      <span class="status">{{ nodes.length }} 步已分析</span>
    </div>

    <template v-if="rank && meta">
      <section class="rank-section">
        <RankCard
          :name="meta.black_name"
          :info="rank.black"
          color="#222"
          :active="playerFilter === 'B'"
          @select="$emit('toggleFilter', 'B')"
        />
        <RankCard
          :name="meta.white_name"
          :info="rank.white"
          color="#eee"
          :active="playerFilter === 'W'"
          @select="$emit('toggleFilter', 'W')"
        />
      </section>

      <section class="axis-section" v-if="nodes.length">
        <MistakeAxis
          :nodes="nodes"
          :total-moves="meta.total_moves"
          :current-depth="currentDepth"
          :player-filter="playerFilter"
          @navigate="(d: number) => $emit('navigate', d)"
        />
      </section>

      <section class="main-section" v-if="nodes.length">
        <TrendChart :nodes="nodes" :current-depth="currentDepth" />
        <MistakeTable
          :nodes="nodes"
          :current-depth="currentDepth"
          :player-filter="playerFilter"
          @navigate="(d: number) => $emit('navigate', d)"
        />
      </section>
    </template>

    <div class="empty" v-if="!loading && !error && !nodes.length">
      <p>请在 KaTrain 中加载 SGF 棋谱并等待分析完成。</p>
    </div>
  </div>
</template>

<script setup lang="ts">
import type { GameNode, GameMeta, RankInfo } from '../types'
import RankCard from '../components/RankCard.vue'
import MistakeAxis from '../components/MistakeAxis.vue'
import TrendChart from '../components/TrendChart.vue'
import MistakeTable from '../components/MistakeTable.vue'

defineProps<{
  meta: GameMeta | null
  nodes: GameNode[]
  rank: RankInfo | null
  currentDepth: number
  loading: boolean
  error: string
  playerFilter: 'all' | 'B' | 'W'
}>()

defineEmits<{
  navigate: [depth: number]
  toggleFilter: [player: 'B' | 'W']
}>()
</script>

<style scoped>
.dashboard { width: 100%; }
.status-bar { text-align: center; margin-bottom: 16px; }
.status { font-size: 13px; color: #60a5fa; }
.status.error { color: #ef4444; }
.rank-section {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 20px;
  margin-bottom: 24px;
}
.axis-section {
  background: rgba(255,255,255,0.03);
  border: 1px solid rgba(255,255,255,0.06);
  border-radius: 12px;
  padding: 20px;
  margin-bottom: 24px;
}
.main-section {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 20px;
}
.empty {
  text-align: center;
  padding: 80px 0;
  color: #6b7280;
  font-size: 15px;
}
</style>
