<template>
  <div class="settings-page">
    <div class="settings-stack">
      <Panel title="复盘偏好" description="影响恶手判定、关键手高亮与桌面联动，保存后立即生效。">
        <div class="pref-rows">
          <label class="pref-row">
            <span class="pref-label">
              <strong>失误阈值</strong>
              <small>目数损失达到该值的着手被记为恶手；关键手与走势红点也按此缩放。</small>
            </span>
            <span class="pref-control">
              <input v-model.number="settings.mistakeThreshold" type="range" min="0" max="15" step="0.5" />
              <output class="numeric">≥ {{ settings.mistakeThreshold.toFixed(1) }} 目</output>
            </span>
          </label>
          <label class="pref-row">
            <span class="pref-label">
              <strong>KaTrain 联动</strong>
              <small>开启后网页复盘翻手会同步桌面端局面；关闭则只浏览保存的数据。</small>
            </span>
            <span class="pref-control">
              <input v-model="settings.syncKaTrain" type="checkbox" />
            </span>
          </label>
        </div>
      </Panel>

      <Panel title="棋盘外观" description="选择古风棋盘与棋子质感，设置会自动保存在本机。">
        <div class="settings-grid">
          <div class="theme-list" role="radiogroup" aria-label="棋盘风格">
            <button
              v-for="item in themeList"
              :key="item.id"
              class="theme-option"
              :class="{ active: settings.boardTheme === item.id }"
              type="button"
              role="radio"
              :aria-checked="settings.boardTheme === item.id"
              @click="settings.boardTheme = item.id"
            >
              <span class="theme-swatch" :style="{ background: `radial-gradient(circle at 35% 30%, ${item.surface}, ${item.surfaceEdge})` }">
                <span class="swatch-stone black"></span>
                <span class="swatch-stone white"></span>
              </span>
              <span class="theme-copy">
                <strong>{{ item.label }}</strong>
                <small>{{ item.description }}</small>
              </span>
              <span class="theme-check" aria-hidden="true">{{ settings.boardTheme === item.id ? '✓' : '' }}</span>
            </button>
          </div>

          <div class="preview-panel">
            <div class="preview-heading">
              <div><h2>实时预览</h2><p>{{ currentTheme.label }} · 13 路示意棋盘</p></div>
              <span class="saved-badge">已自动保存</span>
            </div>
            <GoBoard :position="samplePosition" />
            <div class="feature-row">
              <span>渐变高光</span><span>温润投影</span><span>古风纹理</span>
            </div>
          </div>
        </div>
      </Panel>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import type { SnapshotPosition } from '../types'
import { boardThemes } from '../utils/boardTheme'
import { settings } from '../composables/useSettings'
import GoBoard from '../components/GoBoard.vue'
import Panel from '../components/Panel.vue'

const themeList = Object.values(boardThemes)
const currentTheme = computed(() => boardThemes[settings.boardTheme])

const samplePosition = computed<SnapshotPosition>(() => {
  const size = 13
  const board: SnapshotPosition['board'] = Array.from({ length: size }, () => Array(size).fill(null))
  const placements: [number, number, 'B' | 'W'][] = [
    [3, 3, 'B'], [4, 3, 'W'], [5, 3, 'B'], [6, 3, 'W'], [7, 3, 'B'], [8, 3, 'W'], [9, 3, 'B'],
    [3, 4, 'W'], [4, 4, 'B'], [5, 4, 'W'], [6, 4, 'B'], [7, 4, 'W'], [8, 4, 'B'], [9, 4, 'W'],
    [3, 5, 'B'], [4, 5, 'W'], [5, 5, 'B'], [6, 5, 'W'], [7, 5, 'B'], [8, 5, 'W'], [9, 5, 'B'],
    [3, 6, 'W'], [4, 6, 'B'], [5, 6, 'W'], [6, 6, 'B'], [7, 6, 'W'], [8, 6, 'B'], [9, 6, 'W'],
    [3, 7, 'B'], [4, 7, 'W'], [5, 7, 'B'], [6, 7, 'W'], [7, 7, 'B'], [8, 7, 'W'], [9, 7, 'B'],
    [2, 2, 'B'], [10, 2, 'W'], [2, 10, 'W'], [10, 10, 'B'],
  ]
  for (const [x, y, stone] of placements) board[size - 1 - y][x] = stone
  return {
    board,
    to_move: 'W',
    last_move: { x: 9, y: 4, gtp: 'J9', player: 'W' },
    last_capture: [{ x: 8, y: 4, player: 'B' }],
    captured: { B: 2, W: 3 },
  }
})
</script>

<style scoped>
.settings-page { min-width: 0; }
.settings-stack { display: flex; flex-direction: column; gap: var(--space-5); }
.pref-rows { display: flex; flex-direction: column; gap: var(--space-4); }
.pref-row { display: flex; align-items: center; justify-content: space-between; gap: var(--space-5); }
.pref-label { display: flex; min-width: 0; flex-direction: column; gap: 2px; }
.pref-label strong { font-size: var(--text-sm); }
.pref-label small { color: var(--color-text-secondary); font-size: var(--text-xs); line-height: 1.5; }
.pref-control { display: flex; flex: 0 0 auto; align-items: center; gap: var(--space-3); }
.pref-control input[type="range"] { width: 180px; accent-color: var(--color-accent); }
.pref-control input[type="checkbox"] { width: 18px; height: 18px; accent-color: var(--color-accent); }
.pref-control output { min-width: 74px; color: var(--color-text-secondary); font-size: var(--text-xs); }
.settings-grid { display: grid; grid-template-columns: minmax(260px, 340px) minmax(0, 1fr); gap: var(--space-6); align-items: start; }
.theme-list { display: flex; flex-direction: column; gap: var(--space-3); }
.theme-option { display: flex; width: 100%; align-items: center; gap: var(--space-3); padding: var(--space-3); text-align: left; background: var(--color-surface); border: var(--border-width) solid var(--color-border); border-radius: var(--radius-md); cursor: pointer; }
.theme-option:hover { border-color: var(--color-border-strong); background: var(--color-surface-subtle); }
.theme-option.active { border-color: var(--color-accent); background: var(--color-accent-soft); }
.theme-swatch { position: relative; display: block; width: 58px; height: 58px; flex: 0 0 58px; border-radius: var(--radius-sm); box-shadow: inset 0 0 0 1px rgba(0,0,0,0.08); }
.swatch-stone { position: absolute; width: 22px; height: 22px; border-radius: 50%; box-shadow: 0 2px 4px rgba(0,0,0,0.25); }
.swatch-stone.black { top: 10px; left: 9px; background: radial-gradient(circle at 35% 30%, #666, #161916 70%); }
.swatch-stone.white { right: 8px; bottom: 8px; background: radial-gradient(circle at 35% 30%, #fff, #d8d0bd 75%); border: 1px solid rgba(0,0,0,0.12); }
.theme-copy { display: flex; min-width: 0; flex: 1; flex-direction: column; }
.theme-copy strong { font-size: var(--text-sm); }
.theme-copy small { margin-top: 2px; color: var(--color-text-secondary); font-size: var(--text-xs); line-height: 1.45; }
.theme-check { width: 18px; color: var(--color-accent); font-weight: 700; text-align: center; }
.preview-panel { min-width: 0; padding: var(--space-5); background: var(--color-surface-subtle); border: var(--border-width) solid var(--color-border); border-radius: var(--radius-lg); }
.preview-heading { display: flex; align-items: flex-start; justify-content: space-between; gap: var(--space-4); margin-bottom: var(--space-4); }
.preview-heading h2 { margin: 0; font-size: var(--text-md); }
.preview-heading p { margin: 2px 0 0; color: var(--color-text-secondary); font-size: var(--text-xs); }
.saved-badge { padding: 3px 8px; background: var(--color-success-soft); border-radius: var(--radius-pill); color: var(--color-success); font-size: 10px; white-space: nowrap; }
.preview-panel .go-board { max-height: 560px; }
.feature-row { display: flex; justify-content: center; flex-wrap: wrap; gap: var(--space-2); margin-top: var(--space-4); }
.feature-row span { padding: 4px 9px; background: var(--color-surface); border: var(--border-width) solid var(--color-border); border-radius: var(--radius-pill); color: var(--color-text-secondary); font-size: 10px; }
@media (max-width: 980px) { .settings-grid { grid-template-columns: 1fr; } .theme-list { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); } .theme-option { align-items: flex-start; flex-direction: column; } .theme-check { position: absolute; align-self: flex-end; } }
@media (max-width: 640px) { .theme-list { grid-template-columns: 1fr; } .theme-option { align-items: center; flex-direction: row; } .preview-panel { padding: var(--space-4); } }
</style>
