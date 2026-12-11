<script setup lang="ts">
import { formatNumber, formatValue, lossClass } from '../utils/format'
import { badMoveRuleText, type ReviewSelectionPoint } from '../utils/reviewPresentation'
import type { GameVariation } from '../types'

const props = defineProps<{
  points: ReviewSelectionPoint[]
  recommendationMove?: string
  isBadActual: boolean
  selectedMove: string
  selectedCandidate: ReviewSelectionPoint | null
  variation: GameVariation | null
  variationStep: number
  variationLoading: boolean
  variationLabel: string
  disabled?: boolean
  subtitle: string
  transportHint: string
  pvSteps: { move: string; number: number; player: 'B' | 'W' }[]
  emptyTitle?: string
  emptyDescription?: string
}>()

const emit = defineEmits<{
  preview: [point: ReviewSelectionPoint]
  exitVariation: []
  stepVariation: [step: number]
}>()
</script>

<template>
  <div class="section-heading">
    <div><h3>推荐选点</h3><p>{{ subtitle }}</p></div>
    <span class="subtle-badge">{{ points.length }} 着</span>
  </div>
  <div v-if="emptyTitle && !points.length" class="analysis-empty">
    <strong>{{ emptyTitle }}</strong><span>{{ emptyDescription }}</span>
  </div>
  <template v-else>
    <div class="candidate-head" aria-hidden="true">
      <span>#</span><span>着法</span><span>胜率</span><span>目差</span><span>失分</span><span class="candidate-visits">访问</span><span></span>
    </div>
    <div class="candidate-list">
      <button
        v-for="(point, index) in points"
        :key="point.move"
        type="button"
        class="candidate-row"
        :class="{ actual: point.isActual, recommended: point.move === recommendationMove, bad: point.isActual && isBadActual, selected: point.move === selectedMove }"
        :disabled="disabled"
        @click="emit('preview', point)"
      >
        <span class="candidate-order numeric">{{ point.isEngineCandidate ? index + 1 : '实' }}</span>
        <span class="candidate-move">
          <strong class="numeric">{{ point.move }}</strong>
          <small v-if="point.move === recommendationMove">推荐</small>
          <small v-if="point.isActual" :class="{ 'actual-label': !isBadActual, 'bad-label': isBadActual }" :title="isBadActual ? badMoveRuleText() : '实际落子'">{{ isBadActual ? '恶手' : '实际' }}</small>
        </span>
        <span class="numeric">{{ formatValue(point.winrate_pct_for_mover, '%') }}</span>
        <span class="numeric">{{ formatValue(point.score_lead_for_mover) }}</span>
        <span class="numeric candidate-loss" :class="lossClass(point.points_lost)">{{ formatValue(point.points_lost, ' 目') }}</span>
        <span class="numeric candidate-visits">{{ point.isEngineCandidate ? formatNumber(point.visits) : '—' }}</span>
        <span class="candidate-chevron" aria-hidden="true">›</span>
      </button>
      <div v-if="!points.length" class="inline-empty">当前没有可用的推荐选点。</div>
    </div>

    <div v-if="selectedCandidate || variation || variationLoading" class="variation-detail">
      <div class="variation-detail-heading">
        <div>
          <span>{{ variationLoading && !variation ? '正在加载变化' : '正在试下' }}</span>
          <strong class="numeric">{{ variationLabel || selectedCandidate?.move }}</strong>
        </div>
        <button v-if="variation || variationLoading" class="text-button" type="button" @click="emit('exitVariation')">返回主线</button>
      </div>
      <div v-if="selectedCandidate" class="variation-metrics">
        <div><span>胜率</span><strong class="numeric">{{ formatValue(selectedCandidate.winrate_pct_for_mover, '%') }}</strong></div>
        <div><span>目差</span><strong class="numeric">{{ formatValue(selectedCandidate.score_lead_for_mover) }}</strong></div>
        <div><span>失分</span><strong class="numeric" :class="lossClass(selectedCandidate.points_lost)">{{ formatValue(selectedCandidate.points_lost, ' 目') }}</strong></div>
      </div>
      <div class="pv-heading"><span>后续变化</span><span v-if="variation" class="numeric">{{ variationStep }} / {{ variation.steps.length }}</span></div>
      <div class="pv-sequence">
        <button
          v-for="(step, index) in pvSteps"
          :key="`${step.move}-${index}`"
          type="button"
          class="pv-step"
          :class="{ active: variation && variationStep === index + 1 }"
          :disabled="!variation"
          @click="emit('stepVariation', index + 1)"
        >
          <small class="numeric">{{ step.number }}</small>
          <i class="stone" :class="step.player === 'B' ? 'black' : 'white'" aria-hidden="true"></i>
          <strong class="numeric">{{ step.move }}</strong>
        </button>
        <span v-if="!pvSteps.length" class="inline-empty">该候选没有后续变化。</span>
      </div>
      <div v-if="variation" class="variation-transport">
        <span>{{ transportHint }}</span>
        <div>
          <button class="icon-button" type="button" aria-label="回到变化起点" :disabled="variationStep === 0" @click="emit('stepVariation', 0)">⇤</button>
          <button class="icon-button" type="button" aria-label="变化上一步" :disabled="variationStep <= 0" @click="emit('stepVariation', variationStep - 1)">←</button>
          <button class="icon-button" type="button" aria-label="变化下一步" :disabled="variationStep >= variation.steps.length" @click="emit('stepVariation', variationStep + 1)">→</button>
        </div>
      </div>
    </div>
  </template>
</template>
