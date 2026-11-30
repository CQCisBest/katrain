<template>
  <button class="rank-card" :class="{ active }" type="button" :aria-pressed="active" @click="$emit('select')">
    <span class="stone" :class="player === 'B' ? 'black' : 'white'" aria-hidden="true"></span>
    <span class="info">
      <span class="name">{{ name || '未命名' }}</span>
      <span class="rank-line">
        <strong v-if="info.label !== '--'">{{ info.label }}</strong>
        <span v-else>等待分析</span>
        <span class="elo numeric" v-if="info.elo">ELO {{ info.elo }}</span>
      </span>
      <span class="stats" v-if="info.stats">{{ info.stats }}</span>
    </span>
    <span class="selected-label" v-if="active">已筛选</span>
  </button>
</template>

<script setup lang="ts">
import type { RankItem } from '../types'

defineProps<{
  name: string
  info: RankItem
  player: 'B' | 'W'
  active: boolean
}>()

defineEmits<{ select: [] }>()
</script>

<style scoped>
.rank-card {
  position: relative;
  display: flex;
  min-width: 0;
  min-height: 116px;
  align-items: center;
  gap: var(--space-4);
  padding: var(--space-5);
  overflow: hidden;
  text-align: left;
  background: var(--color-surface);
  border: var(--border-width) solid var(--color-border);
  border-radius: var(--radius-lg);
  cursor: pointer;
  transition: border-color 0.15s ease, background 0.15s ease;
}

.rank-card:hover {
  background: var(--color-surface-subtle);
  border-color: var(--color-border-strong);
}

.rank-card.active {
  background: var(--color-accent-soft);
  border-color: var(--color-accent);
}

.stone {
  display: inline-block;
  flex: 0 0 40px;
  width: 40px;
  height: 40px;
  border-radius: 50%;
}

.stone.black {
  background: radial-gradient(circle at 35% 30%, #4b4e4a, #111 75%);
  box-shadow: 0 3px 7px rgba(38, 40, 38, 0.2);
}

.stone.white {
  background: radial-gradient(circle at 35% 30%, #fff, #e4e6df 80%);
  border: 1px solid var(--color-border-strong);
  box-shadow: 0 3px 7px rgba(38, 40, 38, 0.1);
}

.info {
  display: flex;
  min-width: 0;
  flex: 1;
  flex-direction: column;
}

.name {
  overflow: hidden;
  color: var(--color-text-secondary);
  font-size: var(--text-sm);
  font-weight: 500;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.rank-line {
  display: flex;
  align-items: baseline;
  gap: var(--space-2);
  margin-top: 2px;
  color: var(--color-text);
}

.rank-line strong {
  font-size: var(--text-xl);
  font-weight: 650;
  letter-spacing: -0.025em;
}

.rank-line > span:not(.elo) {
  color: var(--color-text-tertiary);
  font-size: var(--text-md);
}

.elo {
  color: var(--color-text-secondary);
  font-size: var(--text-xs);
  white-space: nowrap;
}

.stats {
  margin-top: var(--space-1);
  overflow: hidden;
  color: var(--color-text-secondary);
  font-size: var(--text-xs);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.selected-label {
  position: absolute;
  top: var(--space-3);
  right: var(--space-3);
  color: var(--color-accent);
  font-size: var(--text-xs);
  font-weight: 600;
}
</style>
