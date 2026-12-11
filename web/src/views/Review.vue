<template>
  <div class="review-page">
    <div class="review-toolbar">
      <div class="toolbar-status">
        <span class="status-dot" aria-hidden="true"></span>
        <strong class="numeric">{{ depth }} / {{ snapshot?.total_moves || 0 }}</strong>
        <span>{{ displayPosition?.to_move === 'B' ? '黑棋' : '白棋' }}行棋</span>
      </div>
      <div class="toolbar-actions">
        <details class="display-menu">
          <summary><span aria-hidden="true">◉</span> 显示</summary>
          <div class="display-options">
            <label><input v-model="showPolicy" type="checkbox" /> 策略点</label>
            <label><input v-model="showLabels" type="checkbox" /> 数值标签</label>
            <label><input v-model="showTerritory" type="checkbox" /> 领地 / 死子</label>
          </div>
        </details>
        <button
          class="sync-toggle"
          type="button"
          :class="{ active: syncEnabled }"
          :aria-pressed="syncEnabled"
          title="控制网页复盘是否同步到 KaTrain 桌面端"
          @click="emit('toggleSync')"
        >
          <span class="status-dot" aria-hidden="true"></span>
          {{ syncEnabled ? '联动' : '仅网页' }}
        </button>
        <button class="toolbar-icon-button" type="button" title="刷新分析数据" aria-label="刷新分析数据" :disabled="loading" @click="emit('refresh')">
          <span aria-hidden="true">↻</span>
        </button>
        <button class="toolbar-icon-button" type="button" :class="{ active: showTree }" :aria-pressed="showTree" title="着法树" aria-label="显示或隐藏着法树" @click="toggleTree">
          <span aria-hidden="true">⑂</span>
        </button>
        <button class="toolbar-icon-button" type="button" title="保存棋手" aria-label="保存棋手" :disabled="saving || !nodes.length" @click="emit('save')">
          <span aria-hidden="true">↓</span>
        </button>
        <RouterLink to="/settings" class="toolbar-icon-button" title="棋盘设置" aria-label="棋盘设置">
          <span aria-hidden="true">⚙</span>
        </RouterLink>
      </div>
    </div>

    <StateBlock v-if="reviewLoading && !snapshot" variant="loading" title="正在还原局面" description="正在读取棋盘、实际着法与推荐选点。" />
    <StateBlock v-else-if="reviewError && !snapshot" variant="error" title="复盘加载失败" :description="reviewError" @retry="emit('retryReview')" />
    <StateBlock v-else-if="!snapshot" variant="empty" title="暂无复盘局面" description="请在 KaTrain 中加载 SGF 棋谱，分析数据会自动同步到本页。" />

    <template v-else>
      <div class="notice error" v-if="reviewError" role="status">{{ reviewError }}</div>
      <div class="notice warning" v-if="insertMode" role="status">KaTrain 处于插入模式，桌面联动暂不可用；网页复盘不受影响。</div>
      <div class="notice" :class="archiveHint.includes('失败') ? 'error' : 'info'" v-if="archiveHint" role="status">{{ archiveHint }}</div>

      <div class="review-layout">
        <section class="board-column" aria-label="复盘棋盘">
          <section class="board-stage" aria-label="复盘棋盘">
            <div class="board-stage-header">
              <div>
                <strong>当前局面</strong>
                <span>{{ snapshot.board_size[0] }} × {{ snapshot.board_size[1] }} · {{ displayPosition?.to_move === 'B' ? '黑棋' : '白棋' }}行棋</span>
              </div>
              <div class="board-toggles">
                <label><input v-model="showPolicy" type="checkbox" /> 策略点</label>
                <label><input v-model="showLabels" type="checkbox" /> 数值</label>
                <label title="展示引擎预测的领地与死子"><input v-model="showTerritory" type="checkbox" /> 领地 / 死子</label>
              </div>
            </div>
            <GoBoard v-if="displayPosition" :position="displayPosition" :marks="marks" :show-territory="showTerritory" :move-numbers="variationMoveNumbers" interactive @board-click="handleBoardClick" />
            <div class="board-hint">点击候选圆点播放推荐变化；点击空白交叉点可直接试下。</div>
            <div class="board-legend">
              <span><i class="legend-dot recommended"></i>推荐着</span>
              <span><i class="legend-dot actual"></i>恶手（实际着）</span>
              <span><i class="legend-dot policy"></i>策略 / 候选</span>
              <span v-if="snapshot.next_move?.gtp === 'pass'" class="pass-badge">实际下一手：停一手</span>
            </div>
            <div v-if="variation" class="variation-controls">
              <button class="button button-secondary" type="button" @click="exitVariation">退出试下</button>
              <button class="icon-button" type="button" aria-label="变化上一步" :disabled="variationStep <= 0" @click="selectVariationStep(variationStep - 1)">←</button>
              <span class="numeric">变化 {{ variationStep }} / {{ variation.steps.length }}</span>
              <button class="icon-button" type="button" aria-label="变化下一步" :disabled="variationStep >= variation.steps.length" @click="selectVariationStep(variationStep + 1)">→</button>
              <button class="button button-secondary" type="button" :disabled="variationLoading || variation.moves.length >= 20" @click="extendVariation('pass')">停一手</button>
            </div>
            <div v-if="variationLoading" class="variation-loading" role="status">正在计算试下局面…</div>
            <div v-if="variationError" class="notice error variation-error" role="status">{{ variationError }}</div>
            <div class="board-caption">
              <span>{{ displayLastMoveText }}</span>
              <span>黑提 {{ displayCaptured.B }} · 白提 {{ displayCaptured.W }}</span>
            </div>
            <div v-if="showTree" class="tree-drawer" aria-label="着法树">
              <div class="tree-drawer-head">
                <strong>着法树</strong>
                <span class="tree-hint">主线节点跳转；分支节点试下该变化。</span>
                <button class="text-button" type="button" :disabled="treeLoading" @click="loadGameTree(true)">刷新</button>
                <button class="text-button" type="button" @click="showTree = false">收起</button>
              </div>
              <div class="tree-drawer-body">
                <div v-if="treeLoading" class="tree-loading" role="status">正在读取着法树…</div>
                <div v-else-if="treeError" class="tree-loading" role="status">{{ treeError }}</div>
                <MoveTree v-else :root="gameTree" :current-depth="depth" @select-mainline="emit('select', $event)" @preview-branch="previewTreeBranch" />
              </div>
            </div>
          </section>

          <div class="playback-panel">
            <div class="playback-buttons">
              <button class="icon-button" type="button" aria-label="第一手" :disabled="depth <= 0" @click="emit('select', 0)"><span>⇤</span></button>
              <button class="button button-secondary" type="button" :disabled="depth <= 0" @click="moveBy(-10)">−10</button>
              <button class="button button-secondary" type="button" :disabled="depth <= 0" @click="moveBy(-1)">上一手</button>
              <span class="position-count numeric">{{ depth }}</span>
              <button class="button button-secondary" type="button" :disabled="depth >= snapshot.total_moves" @click="moveBy(1)">下一手</button>
              <button class="button button-secondary" type="button" :disabled="depth >= snapshot.total_moves" @click="moveBy(10)">+10</button>
              <button class="icon-button" type="button" aria-label="最后一手" :disabled="depth >= snapshot.total_moves" @click="emit('select', snapshot.total_moves)"><span>⇥</span></button>
            </div>
            <input
              class="depth-slider"
              type="range"
              min="0"
              :max="snapshot.total_moves"
              :value="depth"
              aria-label="跳转到手数"
              @input="emit('select', Number(($event.target as HTMLInputElement).value))"
            />
            <div class="mistake-navigation">
              <button class="button button-secondary" type="button" :disabled="!hasPreviousKeyMove" @click="jumpKeyMove(-1)">上一关键手</button>
              <span>{{ keyMovePositionText }}</span>
              <button class="button button-secondary" type="button" :disabled="!hasNextKeyMove" @click="jumpKeyMove(1)">下一关键手</button>
              <button class="button button-primary follow-button" type="button" :class="{ active: followingLive }" @click="emit('follow')">
                {{ followingLive ? '正在跟随 KaTrain' : `跟随 KaTrain（${liveDepth} 手）` }}
              </button>
            </div>
          </div>
        </section>

        <aside class="analysis-column" aria-label="着法分析工作台">
          <section class="position-card" aria-label="当前局面与评估">
            <div class="position-card-heading">
              <div>
                <span class="section-kicker">当前局面</span>
                <h2>{{ pagePositionTitle }}</h2>
                <p>{{ positionSubtitle }}</p>
              </div>
              <span class="analysis-state" :class="variation && variationStep > 0 ? 'partial' : snapshot.analysis.status">
                <i aria-hidden="true"></i>{{ variation && variationStep > 0 ? '试下变化' : statusText }}
              </span>
            </div>

            <div class="context-players">
              <div class="context-player" :class="{ active: displayPosition?.to_move === 'B' }">
                <span class="stone black" aria-hidden="true"></span>
                <div class="player-copy">
                  <strong :title="meta?.black_name || '黑方'">{{ meta?.black_name || '黑方' }}</strong>
                  <span :title="`${rank?.black.label || '段位未知'} ${rank?.black.elo ? `· ELO ${rank.black.elo}` : ''}`">{{ rank?.black.label || '段位未知' }}<template v-if="rank?.black.elo"> · {{ rank.black.elo }}</template></span>
                </div>
                <span class="capture-count numeric">提 {{ displayCaptured.B }}</span>
              </div>
              <div class="context-player" :class="{ active: displayPosition?.to_move === 'W' }">
                <span class="stone white" aria-hidden="true"></span>
                <div class="player-copy">
                  <strong :title="meta?.white_name || '白方'">{{ meta?.white_name || '白方' }}</strong>
                  <span :title="`${rank?.white.label || '段位未知'} ${rank?.white.elo ? `· ELO ${rank.white.elo}` : ''}`">{{ rank?.white.label || '段位未知' }}<template v-if="rank?.white.elo"> · {{ rank.white.elo }}</template></span>
                </div>
                <span class="capture-count numeric">提 {{ displayCaptured.W }}</span>
              </div>
            </div>

            <div class="evaluation-block">
              <div class="evaluation-label">
                <span>{{ variation && variationStep > 0 ? '主线黑方胜率' : '黑方胜率' }}</span>
                <strong class="numeric">{{ formatValue(blackWinrate, '%') }}</strong>
              </div>
              <div class="winrate-bar" :aria-label="`黑方胜率 ${formatValue(blackWinrate, '%')}`">
                <span class="black-winrate" :style="{ width: `${blackWinrate}%` }"></span>
                <span class="white-winrate" :style="{ width: `${100 - blackWinrate}%` }"></span>
              </div>
              <div class="winrate-scale numeric">
                <span>黑 {{ formatValue(blackWinrate, '%') }}</span>
                <span>白 {{ formatValue(100 - blackWinrate, '%') }}</span>
              </div>
            </div>

            <div class="evaluation-metrics">
              <div><span>黑方目差</span><strong class="numeric">{{ formatValue(snapshot.analysis.before?.score_lead) }}</strong></div>
              <div><span>行棋方胜率</span><strong class="numeric">{{ formatValue(snapshot.analysis.before?.winrate_pct_for_mover, '%') }}</strong></div>
              <div><span>着手后</span><strong class="numeric" :title="afterTitle">{{ afterSummary }}</strong></div>
              <div><span>引擎访问</span><strong class="numeric">{{ formatNumber(snapshot.analysis.before?.visits || 0) }}</strong></div>
            </div>

            <div v-if="recommendation || snapshot.next_move" class="comparison-grid" :class="{ single: !recommendation || !snapshot.next_move }">
              <button v-if="recommendation" class="comparison-card recommended" type="button" @click="previewCandidate(recommendation)">
                <span>引擎推荐</span>
                <strong class="numeric">{{ recommendation.move }}</strong>
                <b class="numeric">{{ formatValue(recommendation.winrate_pct_for_mover, '%') }}</b>
              </button>
              <button v-if="snapshot.next_move" class="comparison-card actual" :class="{ matched: isActualRecommended, bad: isBadActual }" type="button" @click="previewMove(snapshot.next_move?.gtp)">
                <span>{{ isBadActual ? '实际下一手 · 恶手' : '实际下一手' }}</span>
                <strong class="numeric">{{ snapshot.next_move.gtp }}</strong>
                <b class="numeric">{{ formatValue(snapshot.next_move.winrate_pct_for_mover, '%') }}</b>
              </button>
            </div>
            <p v-if="comparisonDescription" class="comparison-insight" :class="{ positive: isActualRecommended }">{{ comparisonDescription }}</p>
          </section>

          <section class="analysis-workspace">
            <div class="analysis-tabs" role="tablist" aria-label="分析视图">
              <button id="tab-candidates" type="button" role="tab" aria-controls="panel-candidates" :aria-selected="activeTab === 'candidates'" :class="{ active: activeTab === 'candidates' }" @click="activeTab = 'candidates'">着法</button>
              <button id="tab-analysis" type="button" role="tab" aria-controls="panel-analysis" :aria-selected="activeTab === 'analysis'" :class="{ active: activeTab === 'analysis' }" @click="activeTab = 'analysis'">分析</button>
              <button id="tab-notes" type="button" role="tab" aria-controls="panel-notes" :aria-selected="activeTab === 'notes'" :class="{ active: activeTab === 'notes' }" @click="activeTab = 'notes'">笔记</button>
            </div>

            <div class="analysis-content">
              <section v-if="activeTab === 'candidates'" id="panel-candidates" role="tabpanel" aria-labelledby="tab-candidates">
                <CandidateWorkbench
                  :points="selectionPoints"
                  :recommendation-move="recommendation?.move"
                  :is-bad-actual="isBadActual"
                  :selected-move="selectedCandidateMove"
                  :selected-candidate="selectedCandidate"
                  :variation="variation"
                  :variation-step="variationStep"
                  :variation-loading="variationLoading"
                  :variation-label="variationLabel"
                  :pv-steps="pvSteps"
                  subtitle="包含实际落子；胜率与目差均为行棋方走该着之后的视角"
                  transport-hint="试下不会写入 KaTrain 棋树"
                  @preview="previewCandidate"
                  @exit-variation="exitVariation"
                  @step-variation="selectVariationStep"
                />
              </section>

              <section v-else-if="activeTab === 'analysis'" id="panel-analysis" role="tabpanel" aria-labelledby="tab-analysis">
                <div class="analysis-panel">
                  <div class="analysis-summary">
                    <RankCard v-if="meta && rank" :name="meta.black_name" :info="rank.black" player="B" :active="playerFilter === 'B'" @select="setFilter(playerFilter === 'B' ? 'all' : 'B')" />
                    <RankCard v-if="meta && rank" :name="meta.white_name" :info="rank.white" player="W" :active="playerFilter === 'W'" @select="setFilter(playerFilter === 'W' ? 'all' : 'W')" />
                  </div>

                  <div class="analysis-filter-bar">
                    <div class="segmented-control" role="group" aria-label="棋手筛选">
                      <button v-for="option in filterOptions" :key="option.value" type="button" :class="{ active: playerFilter === option.value }" :aria-pressed="playerFilter === option.value" @click="setFilter(option.value)">
                        {{ option.label }}
                      </button>
                    </div>
                    <label class="threshold-control">
                      <span>失误阈值</span>
                      <input v-model.number="threshold" type="range" min="0" max="15" step="0.5" />
                      <output class="numeric">≥ {{ threshold.toFixed(1) }} 目</output>
                    </label>
                  </div>

                  <Panel title="恶手分布" description="点击节点跳转到该手着手前的复盘局面。">
                    <template #actions><span class="analysis-count numeric">{{ mistakeDepths.length }} 处</span></template>
                    <MistakeAxis :nodes="nodes" :total-moves="meta?.total_moves || 0" :current-depth="depth" :player-filter="playerFilter" :threshold="threshold" @navigate="openAnalysisDepth" />
                  </Panel>

                  <Panel title="全局走势" description="点击曲线跳转到对应手数，红点为关键手。">
                    <ReviewChart :nodes="nodes" :current-depth="depth" :mistake-depths="chartMistakeDepths" @select="emit('select', $event)" />
                  </Panel>

                  <Panel title="恶手列表" description="按失分从高到低排列。">
                    <MistakeTable :nodes="nodes" :current-depth="depth" :player-filter="playerFilter" :threshold="threshold" @navigate="openAnalysisDepth" />
                  </Panel>
                </div>
              </section>

              <section v-else-if="activeTab === 'notes'" id="panel-notes" role="tabpanel" aria-labelledby="tab-notes">
                <NotesPanel :store="notesStore" :depth="depth" id-prefix="review" />
              </section>
            </div>
          </section>
        </aside>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'
import { fetchGameTree, fetchGameVariation } from '../api'
import CandidateWorkbench from '../components/CandidateWorkbench.vue'
import GoBoard from '../components/GoBoard.vue'
import MistakeAxis from '../components/MistakeAxis.vue'
import MistakeTable from '../components/MistakeTable.vue'
import MoveTree from '../components/MoveTree.vue'
import NotesPanel from '../components/NotesPanel.vue'
import Panel from '../components/Panel.vue'
import RankCard from '../components/RankCard.vue'
import ReviewChart from '../components/ReviewChart.vue'
import StateBlock from '../components/StateBlock.vue'
import type { BoardMarker, GameMeta, GameNode, GameSnapshot, GameTreeNode, GameVariation, RankInfo, SnapshotCandidate } from '../types'
import { filterMistakes, type PlayerFilter } from '../utils/analysis'
import { formatNumber, formatValue, toGtp } from '../utils/format'
import { useReviewShortcuts } from '../composables/useReviewShortcuts'
import { settings } from '../composables/useSettings'
import {
  actualComparisonDescription,
  buildReviewMarks,
  buildSelectionPoints,
  buildVariationMoveNumbers,
  isActualRecommended as checkActualRecommended,
  isBadActualMove,
  type ReviewSelectionPoint,
} from '../utils/reviewPresentation'
import { useReviewNotes } from '../composables/useReviewNotes'

const props = defineProps<{
  meta: GameMeta | null
  nodes: GameNode[]
  rank: RankInfo | null
  depths: number[]
  depth: number
  snapshot: GameSnapshot | null
  reviewLoading: boolean
  reviewError: string
  liveDepth: number
  syncEnabled: boolean
  followingLive: boolean
  insertMode: boolean
  loading: boolean
  error: string
  saving: boolean
  playerFilter: PlayerFilter
  archiveHint?: string
}>()

const emit = defineEmits<{
  close: []
  select: [depth: number]
  follow: []
  toggleSync: []
  retryReview: []
  setFilter: [filter: PlayerFilter]
  refresh: []
  save: []
}>()

const showPolicy = ref(true)
const showLabels = ref(true)
const showTerritory = ref(false)
const activeTab = ref<'candidates' | 'analysis' | 'notes'>('candidates')
const selectedCandidateMove = ref('')
const threshold = computed({
  get: () => settings.mistakeThreshold,
  set: (value: number) => { settings.mistakeThreshold = value },
})
const filterOptions: { value: PlayerFilter; label: string }[] = [
  { value: 'all', label: '全部' },
  { value: 'B', label: '黑棋' },
  { value: 'W', label: '白棋' },
]
const notesStore = useReviewNotes(() => props.snapshot?.game_id || '', () => props.depth)
const variation = ref<GameVariation | null>(null)
const variationStep = ref(0)
const variationLoading = ref(false)
const variationError = ref('')
const variationLabel = ref('')

const recommendation = computed(() => props.snapshot?.analysis.recommendation || null)
const isBadActual = computed(() => isBadActualMove(props.snapshot?.next_move))
const selectionPoints = computed<ReviewSelectionPoint[]>(() => buildSelectionPoints(props.snapshot))
const selectedCandidate = computed<ReviewSelectionPoint | null>(() => {
  if (!props.snapshot) return null
  return selectionPoints.value.find((point) => point.move === selectedCandidateMove.value) || null
})
const blackWinrate = computed(() => Math.max(0, Math.min(100, props.snapshot?.analysis.before?.winrate_pct ?? 50)))
const afterSummary = computed(() => {
  const after = props.snapshot?.analysis.after
  if (!after) return '-'
  return `${formatValue(after.winrate_pct_for_mover, '%')}${after.score_lead !== null && after.score_lead !== undefined ? ` · ${formatValue(after.score_lead)} 目` : ''}`
})
const afterTitle = computed(() => {
  const after = props.snapshot?.analysis.after
  if (!after) return '实际落子后的引擎评估'
  return `实际落子后：行棋方视角胜率 ${formatValue(after.winrate_pct_for_mover, '%')}，黑方目差 ${formatValue(after.score_lead)}，访问 ${formatNumber(after.visits)}`
})
const pagePositionTitle = computed(() => {
  if (variation.value && variationStep.value > 0) return `试下变化 · ${variationLabel.value || variation.value.moves[variationStep.value - 1]}`
  if (props.depth === 0) return '初始局面'
  return props.snapshot?.next_move ? `第 ${props.depth + 1} 手着手前` : `第 ${props.depth} 手后`
})
const displayPosition = computed(() => {
  if (variation.value && variationStep.value > 0) return variation.value.steps[variationStep.value - 1]?.position || null
  return props.snapshot?.position || null
})
const positionSubtitle = computed(() => {
  if (!displayPosition.value) return '等待局面数据'
  const player = displayPosition.value.to_move === 'B' ? '黑棋' : '白棋'
  if (variation.value && variationStep.value > 0) return `试下 ${variationStep.value} / ${variation.value.steps.length} · ${player}行棋`
  return `第 ${props.depth} / ${props.snapshot?.total_moves || 0} 手 · ${player}行棋`
})
const displayCaptured = computed(() => displayPosition.value?.captured || { B: 0, W: 0 })
const variationMoveNumbers = computed(() => variation.value
  ? buildVariationMoveNumbers(variation.value, variationStep.value, props.depth)
  : [])
const displayLastMoveText = computed(() => {
  const move = displayPosition.value?.last_move
  if (!move) return '初始局面'
  return `${variation.value && variationStep.value > 0 ? '试下' : '上一手'}：${move.player === 'B' ? '黑棋' : '白棋'} ${move.gtp}`
})
const statusText = computed(() => ({
  complete: '分析完成',
  partial: '分析进行中',
  unavailable: '暂无分析',
})[props.snapshot?.analysis.status || 'unavailable'])
const isActualRecommended = computed(() => checkActualRecommended(props.snapshot))
const comparisonDescription = computed(() => actualComparisonDescription(props.snapshot))
const mistakeDepths = computed(() => filterMistakes(props.nodes, threshold.value, props.playerFilter)
  .map((node) => Math.max(0, node.depth - 1))
  .sort((a, b) => a - b))
const navigationDepths = computed(() => {
  const depths = mistakeDepths.value
  return depths.length ? depths : [...props.depths].sort((a, b) => a - b)
})
const chartMistakeDepths = computed(() => navigationDepths.value)
const keyMoveIndex = computed(() => navigationDepths.value.indexOf(props.depth))
const hasPreviousKeyMove = computed(() => navigationDepths.value.some((depth) => depth < props.depth))
const hasNextKeyMove = computed(() => navigationDepths.value.some((depth) => depth > props.depth))
const keyMovePositionText = computed(() => {
  if (!navigationDepths.value.length) return '暂无关键手'
  if (keyMoveIndex.value >= 0) return `关键手 ${keyMoveIndex.value + 1} / ${navigationDepths.value.length}`
  return `${navigationDepths.value.filter((depth) => depth < props.depth).length} / ${navigationDepths.value.length}`
})
const pvSteps = computed(() => {
  if (!props.snapshot) return []
  if (variation.value && variationLabel.value === (selectedCandidate.value?.move || variationLabel.value)) {
    return variation.value.steps.map((step, index) => ({
      move: step.move.gtp,
      number: props.depth + index + 1,
      player: step.move.player,
    }))
  }
  const candidate = selectedCandidate.value
  if (!candidate) return []
  return candidate.pv.map((move, index) => ({
    move,
    number: props.depth + index + 1,
    player: index % 2 === 0 ? props.snapshot!.position.to_move : props.snapshot!.position.to_move === 'B' ? 'W' : 'B',
  }))
})
const marks = computed<BoardMarker[]>(() => {
  const snapshot = props.snapshot
  if (!snapshot || (variation.value && variationStep.value > 0)) return []
  return buildReviewMarks(snapshot, showPolicy.value, showLabels.value)
})

let variationRequestVersion = 0

watch(() => [props.snapshot?.game_id, props.depth], () => {
  selectedCandidateMove.value = recommendation.value?.move || ''
  variationRequestVersion += 1
  variation.value = null
  variationStep.value = 0
  variationLoading.value = false
  variationError.value = ''
  variationLabel.value = ''
}, { immediate: true })

watch(recommendation, (value) => {
  if (!selectionPoints.value.some((point) => point.move === selectedCandidateMove.value)) {
    selectedCandidateMove.value = value?.move || ''
  }
})

const showTree = ref(false)
const gameTree = ref<GameTreeNode | null>(null)
const treeLoading = ref(false)
const treeError = ref('')
let pendingTreePreview: { baseDepth: number; moves: string[]; label: string } | null = null

async function loadGameTree(force = false) {
  if (gameTree.value && !force) return
  treeLoading.value = true
  treeError.value = ''
  try {
    gameTree.value = await fetchGameTree()
  } catch (reason) {
    treeError.value = reason instanceof Error ? reason.message : '着法树加载失败'
    gameTree.value = null
  } finally {
    treeLoading.value = false
  }
}

function toggleTree() {
  showTree.value = !showTree.value
  if (showTree.value) void loadGameTree(true)
}

function startTreePreview(payload: { baseDepth: number; moves: string[]; label: string }) {
  selectedCandidateMove.value = payload.label
  activeTab.value = 'candidates'
  void loadVariation(payload.moves, payload.label)
}

function previewTreeBranch(payload: { baseDepth: number; moves: string[]; label: string }) {
  if (payload.baseDepth === props.depth) {
    startTreePreview(payload)
    return
  }
  pendingTreePreview = payload
  emit('select', payload.baseDepth)
}

watch([() => props.depth, () => props.snapshot], ([depthValue, snapshot]) => {
  if (!pendingTreePreview || !snapshot || pendingTreePreview.baseDepth !== depthValue) return
  const payload = pendingTreePreview
  pendingTreePreview = null
  startTreePreview(payload)
})

async function loadVariation(moves: string[], label: string) {
  if (!props.snapshot) return
  const version = ++variationRequestVersion
  variationLoading.value = true
  variationError.value = ''
  variation.value = null
  variationStep.value = 0
  variationLabel.value = label
  try {
    const result = await fetchGameVariation(props.depth, moves)
    if (version !== variationRequestVersion || result.game_id !== props.snapshot.game_id || result.depth !== props.depth) return
    variation.value = result
    variationStep.value = result.steps.length
  } catch (reason) {
    if (version !== variationRequestVersion) return
    variationError.value = reason instanceof Error ? reason.message : '试下变化加载失败'
  } finally {
    if (version === variationRequestVersion) variationLoading.value = false
  }
}

function previewCandidate(candidate: SnapshotCandidate) {
  selectedCandidateMove.value = candidate.move
  activeTab.value = 'candidates'
  const moves = candidate.pv.length ? candidate.pv.slice(0, 20) : [candidate.move]
  void loadVariation(moves, candidate.move)
}

function previewMove(move?: string) {
  if (!move || !props.snapshot) return
  const candidate = props.snapshot.analysis.candidates.find((item) => item.move === move)
  if (candidate) {
    previewCandidate(candidate)
  } else {
    selectedCandidateMove.value = move
    activeTab.value = 'candidates'
    void loadVariation([move], move)
  }
}

function handleBoardClick(point: { x: number; y: number }) {
  const position = displayPosition.value
  if (!props.snapshot || !position || variationLoading.value) return
  if (!variation.value) {
    const candidate = props.snapshot.analysis.candidates.find((item) => item.x === point.x && item.y === point.y)
    if (candidate) {
      previewCandidate(candidate)
      return
    }
  }
  const row = position.board.length - 1 - point.y
  if (position.board[row]?.[point.x]) {
    variationError.value = '该交叉点已有棋子，请选择空点试下。'
    return
  }
  extendVariation(toGtp(point.x, point.y))
}

function extendVariation(move: string) {
  const prefix = variation.value?.moves.slice(0, variationStep.value) || []
  if (prefix.length >= 20) {
    variationError.value = '试下变化最多支持 20 手。'
    return
  }
  activeTab.value = 'candidates'
  void loadVariation([...prefix, move], variationLabel.value || '自由试下')
}

function exitVariation() {
  variationRequestVersion += 1
  variation.value = null
  variationStep.value = 0
  variationLoading.value = false
  variationError.value = ''
  variationLabel.value = ''
}

function selectVariationStep(step: number) {
  if (variation.value && step >= 0 && step <= variation.value.steps.length) variationStep.value = step
}

function moveBy(delta: number) {
  emit('select', props.depth + delta)
}

function jumpKeyMove(direction: -1 | 1) {
  const candidates = direction > 0
    ? navigationDepths.value.filter((depth) => depth > props.depth).sort((a, b) => a - b)
    : navigationDepths.value.filter((depth) => depth < props.depth).sort((a, b) => b - a)
  if (candidates[0] !== undefined) emit('select', candidates[0])
}

function setFilter(filter: PlayerFilter) {
  emit('setFilter', filter)
}

function openAnalysisDepth(depth: number) {
  emit('select', Math.max(0, depth - 1))
}

useReviewShortcuts({
  inVariation: () => Boolean(variation.value),
  stepVariation: (delta) => {
    if (!variation.value) return
    selectVariationStep(Math.max(0, Math.min(variation.value.steps.length, variationStep.value + delta)))
  },
  moveBy,
  home: () => emit('select', 0),
  end: () => emit('select', props.snapshot?.total_moves || 0),
  jumpKeyMove,
  follow: () => emit('follow'),
  escape: () => {
    if (variation.value) exitVariation()
    else emit('close')
  },
})

onBeforeUnmount(() => {
  variationRequestVersion += 1
})
</script>

<style scoped>
.analysis-panel {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 12px;
}

.analysis-summary {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
}

.analysis-filter-bar {
  display: flex;
  min-width: 0;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 8px;
  border: var(--border-width) solid var(--color-border);
  border-radius: 7px;
  background: var(--color-surface-subtle);
}

.threshold-control {
  display: flex;
  min-width: 180px;
  flex: 1;
  align-items: center;
  gap: 8px;
  color: var(--color-text-secondary);
  font-size: 10px;
  white-space: nowrap;
}

.threshold-control input {
  width: 100%;
  accent-color: var(--color-warning);
}

.threshold-control output {
  min-width: 64px;
  color: var(--color-warning);
  font-weight: 600;
}

.analysis-count {
  color: var(--color-text-secondary);
  font-size: 10px;
}

.analysis-summary :deep(.rank-card) {
  min-height: 84px;
  align-items: flex-start;
  gap: 8px;
  padding: 10px;
  border-radius: 7px;
}

.analysis-summary :deep(.stone) {
  flex-basis: 24px;
  width: 24px;
  height: 24px;
}

.analysis-summary :deep(.name),
.analysis-summary :deep(.elo),
.analysis-summary :deep(.stats),
.analysis-summary :deep(.selected-label) {
  font-size: 9px;
}

.analysis-summary :deep(.rank-line) {
  gap: 5px;
}

.analysis-summary :deep(.rank-line strong) {
  font-size: 14px;
}

.analysis-summary :deep(.rank-line > span:not(.elo)) {
  font-size: 10px;
}

.analysis-panel :deep(.panel) {
  border-radius: 7px;
}

.analysis-panel :deep(.panel-heading) {
  min-height: 42px;
  padding: 8px 10px 6px;
}

.analysis-panel :deep(.panel-heading h2) {
  font-size: 13px;
}

.analysis-panel :deep(.panel-heading p) {
  margin-top: 2px;
  font-size: 10px;
}

.analysis-panel :deep(.panel-body) {
  padding: 10px;
}

.analysis-panel :deep(.chart) {
  height: 220px;
}

.analysis-panel :deep(.table-wrap) {
  max-height: 260px;
}

.analysis-panel :deep(table) {
  min-width: 0;
  font-size: 10px;
}

.analysis-panel :deep(th),
.analysis-panel :deep(td) {
  padding: 5px 6px;
}

@media (max-width: 560px) {
  .analysis-summary,
  .analysis-filter-bar {
    grid-template-columns: 1fr;
    flex-direction: column;
    align-items: stretch;
  }
}
</style>
