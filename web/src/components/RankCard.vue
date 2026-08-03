<template>
  <div class="rank-card" :class="{ active }" :style="{ borderColor: active ? accentColor : 'rgba(255,255,255,0.06)' }" @click="$emit('select')">
    <div class="stone" :class="color === '#222' ? 'black' : 'white'"></div>
    <div class="info">
      <div class="name" v-if="name">{{ name }}</div>
      <div class="name muted" v-else>未命名</div>
      <div class="rank-text" v-if="info && info.label !== '--'">
        {{ info.label }}
        <span class="elo" v-if="info.elo">ELO {{ info.elo }}</span>
      </div>
      <div class="rank-text muted" v-else>等待分析...</div>
      <div class="stats" v-if="info && info.stats">{{ info.stats }}</div>
    </div>
    <div class="check" v-if="active">✓</div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import type { RankItem } from '../types'

const props = defineProps<{
  name: string
  info: RankItem
  color: string
  active: boolean
}>()

defineEmits<{ select: [] }>()

const accentColor = computed(() =>
  props.color === '#222' ? '#60a5fa' : '#34d399'
)
</script>

<style scoped>
.rank-card {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 20px;
  background: linear-gradient(135deg, rgba(255,255,255,0.04), rgba(255,255,255,0.01));
  border: 1px solid;
  border-radius: 14px;
  backdrop-filter: blur(10px);
  transition: all 0.25s;
  cursor: pointer;
  user-select: none;
  position: relative;
}
.rank-card:hover {
  background: linear-gradient(135deg, rgba(255,255,255,0.06), rgba(255,255,255,0.02));
}
.rank-card.active {
  border-color: v-bind(accentColor);
  box-shadow: 0 0 20px rgba(96,165,250,0.08);
}
.stone {
  width: 36px; height: 36px;
  border-radius: 50%;
  flex-shrink: 0;
}
.stone.black { background: radial-gradient(circle at 40% 40%, #555, #111); }
.stone.white { background: radial-gradient(circle at 40% 40%, #fff, #ccc); border: 1px solid rgba(0,0,0,0.1); }
.name { font-size: 15px; font-weight: 600; color: #e5e7eb; }
.name.muted { color: #6b7280; }
.rank-text { font-size: 22px; font-weight: 700; color: #f9fafb; line-height: 1.3; }
.rank-text.muted { font-size: 14px; font-weight: 400; color: #6b7280; }
.elo { font-size: 13px; font-weight: 400; color: #9ca3af; margin-left: 8px; }
.stats {
  font-size: 12px;
  color: #6b7280;
  margin-top: 4px;
}
.check {
  position: absolute;
  top: 12px;
  right: 14px;
  font-size: 14px;
  color: v-bind(accentColor);
  font-weight: 700;
}
</style>
