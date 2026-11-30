<template>
  <div class="review-page">
    <div class="review-toolbar">
      <div class="toolbar-actions">
        <details class="display-menu">
          <summary>显示</summary>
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
          {{ syncEnabled ? '联动已开启' : '仅网页复盘' }}
        </button>
        <RouterLink to="/settings" class="button button-secondary">棋盘设置</RouterLink>
      </div>
    </div>

    <StateBlock v-if="reviewLoading && !snapshot" variant="loading" title="正在还原局面" description="正在读取棋盘、实际着法与推荐选点。" />
    <StateBlock v-else-if="reviewError && !snapshot" variant="error" title="复盘加载失败" :description="reviewError" @retry="emit('retryReview')" />
    <StateBlock v-else-if="!snapshot" variant="empty" title="暂无复盘局面" description="请先从对局分析页选择一手或一个失误节点。" />

    <template v-else>
      <div class="notice error" v-if="reviewError" role="status">{{ reviewError }}</div>
      <div class="notice warning" v-if="insertMode" role="status">KaTrain 处于插入模式，桌面联动暂不可用；网页复盘不受影响。</div>

      <div class="review-layout">
        <section class="board-column" aria-label="复盘棋盘">
          <section class="board-stage" aria-label="复盘棋盘">
            <div class="board-stage-header">
              <div>
                <strong>当前局面</strong>
                <span>{{ snapshot.board_size[0] }} × {{ snapshot.board_size[1] }} · {{ displayPosition.to_move === 'B' ? '黑棋' : '白棋' }}行棋</span>
              </div>
              <div class="board-toggles">
                <label><input v-model="showPolicy" type="checkbox" /> 策略点</label>
                <label><input v-model="showLabels" type="checkbox" /> 数值</label>
                <label title="展示引擎预测的领地与死子"><input v-model="showTerritory" type="checkbox" /> 领地 / 死子</label>
              </div>
            </div>
            <GoBoard :position="displayPosition" :marks="marks" :show-territory="showTerritory" :move-numbers="variationMoveNumbers" interactive @board-click="handleBoardClick" />
            <div class="board-hint">点击候选圆点播放推荐变化；点击空白交叉点可直接试下。</div>
            <div class="board-legend">
              <span><i class="legend-dot recommended"></i>推荐着</span>
              <span><i class="legend-dot actual"></i>实际下一手</span>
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
              <div class="context-player" :class="{ active: displayPosition.to_move === 'B' }">
                <span class="stone black" aria-hidden="true"></span>
                <div class="player-copy">
                  <strong :title="meta?.black_name || '黑方'">{{ meta?.black_name || '黑方' }}</strong>
                  <span :title="`${rank?.black.label || '段位未知'} ${rank?.black.elo ? `· ELO ${rank.black.elo}` : ''}`">{{ rank?.black.label || '段位未知' }}<template v-if="rank?.black.elo"> · {{ rank.black.elo }}</template></span>
                </div>
                <span class="capture-count numeric">提 {{ displayCaptured.B }}</span>
              </div>
              <div class="context-player" :class="{ active: displayPosition.to_move === 'W' }">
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
              <button id="tab-mistakes" type="button" role="tab" aria-controls="panel-mistakes" :aria-selected="activeTab === 'mistakes'" :class="{ active: activeTab === 'mistakes' }" @click="activeTab = 'mistakes'">关键手</button>
              <button id="tab-notes" type="button" role="tab" aria-controls="panel-notes" :aria-selected="activeTab === 'notes'" :class="{ active: activeTab === 'notes' }" @click="activeTab = 'notes'">笔记</button>
              <button id="tab-chart" type="button" role="tab" aria-controls="panel-chart" :aria-selected="activeTab === 'chart'" :class="{ active: activeTab === 'chart' }" @click="activeTab = 'chart'">走势</button>
            </div>

            <div class="analysis-content">
              <section v-if="activeTab === 'candidates'" id="panel-candidates" role="tabpanel" aria-labelledby="tab-candidates">
                <div class="section-heading">
                  <div><h3>推荐选点</h3><p>包含实际落子；胜率与目差均为行棋方走该着之后的视角</p></div>
                  <span class="subtle-badge">{{ selectionPoints.length }} 着</span>
                </div>

                <div class="candidate-head" aria-hidden="true">
                  <span>#</span><span>着法</span><span>胜率</span><span>目差</span><span>失分</span><span class="candidate-visits">访问</span><span></span>
                </div>
                <div class="candidate-list">
                  <button
                    v-for="(point, index) in selectionPoints"
                    :key="point.move"
                    type="button"
                    class="candidate-row"
                    :class="{ actual: point.isActual, recommended: point.move === recommendation?.move, bad: point.isActual && isBadActual, selected: point.move === selectedCandidateMove }"
                    @click="previewCandidate(point)"
                  >
                    <span class="candidate-order numeric">{{ point.isEngineCandidate ? index + 1 : '实' }}</span>
                    <span class="candidate-move">
                      <strong class="numeric">{{ point.move }}</strong>
                      <small v-if="point.move === recommendation?.move">推荐</small>
                      <small v-if="point.isActual" :class="{ 'actual-label': !isBadActual, 'bad-label': isBadActual }" :title="isBadActual ? '失分达到 5 目且局势仍有变化，或胜率损失达到 10 个百分点' : '实际落子'">{{ isBadActual ? '恶手' : '实际' }}</small>
                    </span>
                    <span class="numeric">{{ formatValue(point.winrate_pct_for_mover, '%') }}</span>
                    <span class="numeric">{{ formatValue(point.score_lead_for_mover) }}</span>
                    <span class="numeric candidate-loss" :class="lossClass(point.points_lost)">{{ formatValue(point.points_lost, ' 目') }}</span>
                    <span class="numeric candidate-visits">{{ point.isEngineCandidate ? formatNumber(point.visits) : '—' }}</span>
                    <span class="candidate-chevron" aria-hidden="true">›</span>
                  </button>
                  <div v-if="!selectionPoints.length" class="inline-empty">当前没有可用的推荐选点。</div>
                </div>

                <div v-if="selectedCandidate || variation" class="variation-detail">
                  <div class="variation-detail-heading">
                    <div>
                      <span>正在试下</span>
                      <strong class="numeric">{{ variationLabel || selectedCandidate?.move }}</strong>
                    </div>
                    <button v-if="variation" class="text-button" type="button" @click="exitVariation">返回主线</button>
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
                      @click="selectVariationStep(index + 1)"
                    >
                      <small class="numeric">{{ step.number }}</small>
                      <i class="stone" :class="step.player === 'B' ? 'black' : 'white'" aria-hidden="true"></i>
                      <strong class="numeric">{{ step.move }}</strong>
                    </button>
                    <span v-if="!pvSteps.length" class="inline-empty">该候选没有后续变化。</span>
                  </div>
                  <div v-if="variation" class="variation-transport">
                    <span>试下不会写入 KaTrain 棋树</span>
                    <div>
                      <button class="icon-button" type="button" aria-label="回到变化起点" :disabled="variationStep === 0" @click="selectVariationStep(0)">⇤</button>
                      <button class="icon-button" type="button" aria-label="变化上一步" :disabled="variationStep <= 0" @click="selectVariationStep(variationStep - 1)">←</button>
                      <button class="icon-button" type="button" aria-label="变化下一步" :disabled="variationStep >= variation.steps.length" @click="selectVariationStep(variationStep + 1)">→</button>
                    </div>
                  </div>
                </div>
              </section>

              <section v-else-if="activeTab === 'mistakes'" id="panel-mistakes" role="tabpanel" aria-labelledby="tab-mistakes">
                <div class="section-heading">
                  <div><h3>关键手</h3><p>以胜率波动为主，过滤胜率已定后的目差噪声</p></div>
                </div>
                <div class="key-move-summary">
                  <div><strong class="numeric">{{ allKeyMoves.length }}</strong><span>全部关键手</span></div>
                  <div><strong class="numeric">{{ keyMoveStats.high }}</strong><span>严重转折</span></div>
                  <div><strong class="numeric">{{ formatValue(keyMoveStats.maxSwing, '%') }}</strong><span>最大胜率损失</span></div>
                </div>
                <div class="key-move-filters">
                  <div class="segmented-control" aria-label="按行棋方筛选">
                    <button type="button" :class="{ active: keyMovePlayer === 'all' }" :aria-pressed="keyMovePlayer === 'all'" @click="keyMovePlayer = 'all'">全部</button>
                    <button type="button" :class="{ active: keyMovePlayer === 'B' }" :aria-pressed="keyMovePlayer === 'B'" @click="keyMovePlayer = 'B'">黑方</button>
                    <button type="button" :class="{ active: keyMovePlayer === 'W' }" :aria-pressed="keyMovePlayer === 'W'" @click="keyMovePlayer = 'W'">白方</button>
                  </div>
                  <label class="check-filter"><input v-model="severeOnly" type="checkbox" />仅严重</label>
                </div>
                <div class="key-move-list">
                  <button
                    v-for="node in keyMoves"
                    :key="node.depth"
                    type="button"
                    class="key-move-row"
                    :class="{ current: depth === node.depth - 1, [keyMoveLevel(node) || 'low']: true }"
                    @click="emit('select', Math.max(0, node.depth - 1))"
                  >
                    <span class="key-move-number numeric">{{ node.depth }}</span>
                    <i class="stone" :class="node.player === 'B' ? 'black' : 'white'" aria-hidden="true"></i>
                    <span class="key-move-copy"><strong class="numeric">{{ node.gtp }}</strong><small>推荐 {{ node.top_move || '—' }}</small></span>
                    <span class="key-move-loss numeric" :title="`失分 ${formatValue(node.points_lost, ' 目')}`">{{ formatValue(node.points_lost, ' 目') }}</span>
                    <span class="key-move-swing numeric" :title="`胜率损失 ${formatValue(Math.abs(node.wr_lost ?? 0), '%')}`">−{{ formatValue(Math.abs(node.wr_lost ?? 0), '%') }}</span>
                    <i v-if="notedDepths.has(node.depth - 1)" class="note-indicator" title="该手已有笔记" aria-label="该手已有笔记"></i>
                    <span v-else></span>
                  </button>
                  <div v-if="!keyMoves.length" class="inline-empty">当前筛选下没有关键手。</div>
                </div>
              </section>

              <section v-else-if="activeTab === 'notes'" id="panel-notes" role="tabpanel" aria-labelledby="tab-notes">
                <div class="section-heading">
                  <div><h3>复盘笔记</h3><p>内容自动保存在本机，无需手动提交</p></div>
                  <span class="subtle-badge">{{ notedDepths.size }} 手已记</span>
                </div>
                <div class="note-section">
                  <div class="note-heading"><label for="game-note">本局总结</label><span role="status">{{ gameNoteStatus }}</span></div>
                  <textarea id="game-note" v-model="gameNote" rows="5" placeholder="记录本局策略、胜负原因和后续训练方向…" @input="scheduleGameNoteSave"></textarea>
                </div>
                <div class="note-section">
                  <div class="note-heading"><label for="review-note">当前手笔记</label><span role="status">{{ noteStatus }}</span></div>
                  <textarea id="review-note" v-model="note" rows="8" :placeholder="`记录第 ${depth} 手的想法、疑问或替代方案…`" @input="scheduleMoveNoteSave"></textarea>
                </div>
                <p class="local-note">笔记只存储在当前浏览器中，不会上传或写入棋谱。</p>
              </section>

              <section v-else id="panel-chart" role="tabpanel" aria-labelledby="tab-chart">
                <div class="section-heading">
                  <div><h3>全局走势</h3><p>点击曲线跳转，红点标记会改变局势的关键手</p></div>
                </div>
                <ReviewChart :nodes="nodes" :current-depth="depth" :mistake-depths="chartMistakeDepths" @select="emit('select', $event)" />
              </section>
            </div>
          </section>
        </aside>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'
import { fetchGameVariation } from '../api'
import GoBoard from '../components/GoBoard.vue'
import ReviewChart from '../components/ReviewChart.vue'
import StateBlock from '../components/StateBlock.vue'
import type { BoardMarker, GameMeta, GameNode, GameSnapshot, GameVariation, RankInfo, SnapshotCandidate } from '../types'
import { filterKeyMoves, keyMoveLevel, type ReviewPlayerFilter } from '../utils/reviewInsights'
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
}>()

const emit = defineEmits<{
  close: []
  select: [depth: number]
  follow: []
  toggleSync: []
  retryReview: []
}>()

const showPolicy = ref(true)
const showLabels = ref(true)
const showTerritory = ref(false)
const activeTab = ref<'candidates' | 'mistakes' | 'notes' | 'chart'>('candidates')
const selectedCandidateMove = ref('')
const keyMovePlayer = ref<ReviewPlayerFilter>('all')
const severeOnly = ref(false)
const {
  note,
  noteStatus,
  gameNote,
  gameNoteStatus,
  notedDepths,
  scheduleMoveNoteSave,
  scheduleGameNoteSave,
} = useReviewNotes(() => props.snapshot?.game_id || '', () => props.depth)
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
const pagePositionTitle = computed(() => {
  if (variation.value && variationStep.value > 0) return `试下变化 · ${variationLabel.value || variation.value.moves[variationStep.value - 1]}`
  if (props.depth === 0) return '初始局面'
  return props.snapshot?.next_move ? `第 ${props.depth + 1} 手着手前` : `第 ${props.depth} 手后`
})
const displayPosition = computed(() => {
  if (variation.value && variationStep.value > 0) return variation.value.steps[variationStep.value - 1].position
  return props.snapshot!.position
})
const positionSubtitle = computed(() => {
  const player = displayPosition.value.to_move === 'B' ? '黑棋' : '白棋'
  if (variation.value && variationStep.value > 0) return `试下 ${variationStep.value} / ${variation.value.steps.length} · ${player}行棋`
  return `第 ${props.depth} / ${props.snapshot?.total_moves || 0} 手 · ${player}行棋`
})
const displayCaptured = computed(() => displayPosition.value.captured)
const variationMoveNumbers = computed(() => variation.value
  ? buildVariationMoveNumbers(variation.value, variationStep.value, props.depth)
  : [])
const displayLastMoveText = computed(() => {
  const move = displayPosition.value.last_move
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
const allKeyMoves = computed(() => filterKeyMoves(props.nodes))
const keyMoves = computed(() => filterKeyMoves(props.nodes, keyMovePlayer.value, severeOnly.value))
const keyMoveStats = computed(() => ({
  high: allKeyMoves.value.filter((node) => keyMoveLevel(node) === 'high').length,
  maxSwing: Math.max(0, ...allKeyMoves.value.map((node) => Math.abs(node.wr_lost ?? 0))),
}))
const navigationDepths = computed(() => {
  const depths = allKeyMoves.value.map((node) => Math.max(0, node.depth - 1)).sort((a, b) => a - b)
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
  return buildReviewMarks(snapshot, showPolicy.value, showLabels.value, formatValue)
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
  if (!props.snapshot || variationLoading.value) return
  if (!variation.value) {
    const candidate = props.snapshot.analysis.candidates.find((item) => item.x === point.x && item.y === point.y)
    if (candidate) {
      previewCandidate(candidate)
      return
    }
  }
  const row = displayPosition.value.board.length - 1 - point.y
  if (displayPosition.value.board[row]?.[point.x]) {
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

function toGtp(x: number, y: number) {
  const columns = 'ABCDEFGHJKLMNOPQRSTUVWXYZ'
  return `${columns[x] || String(x + 1)}${y + 1}`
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

function handleKeydown(event: KeyboardEvent) {
  const target = event.target
  if (target instanceof Element && target.matches('input, textarea, select, [contenteditable="true"]')) return
  if (event.key === 'Escape') {
    event.preventDefault()
    if (variation.value) exitVariation()
    else emit('close')
  } else if (event.key === 'ArrowRight') {
    event.preventDefault()
    if (variation.value) selectVariationStep(Math.min(variation.value.steps.length, variationStep.value + 1))
    else moveBy(event.shiftKey ? 10 : 1)
  } else if (event.key === 'ArrowLeft') {
    event.preventDefault()
    if (variation.value) selectVariationStep(Math.max(0, variationStep.value - 1))
    else moveBy(event.shiftKey ? -10 : 1)
  } else if (event.key === 'Home') {
    event.preventDefault()
    emit('select', 0)
  } else if (event.key === 'End') {
    event.preventDefault()
    emit('select', props.snapshot?.total_moves || 0)
  } else if (event.key.toLowerCase() === 'n') {
    event.preventDefault()
    jumpKeyMove(1)
  } else if (event.key.toLowerCase() === 'p') {
    event.preventDefault()
    jumpKeyMove(-1)
  } else if (event.key.toLowerCase() === 'f') {
    event.preventDefault()
    emit('follow')
  }
}

function formatValue(value: number | null | undefined, suffix = '') {
  if (value === null || value === undefined) return '-'
  return `${Number.isInteger(value) ? value : value.toFixed(1)}${suffix}`
}

function formatNumber(value: number) {
  return new Intl.NumberFormat('zh-CN').format(value)
}

function lossClass(value: number | null | undefined) {
  if (!value) return ''
  if (value >= 10) return 'loss-high'
  if (value >= 5) return 'loss-mid'
  return 'loss-low'
}

onMounted(() => document.addEventListener('keydown', handleKeydown))
onBeforeUnmount(() => {
  document.removeEventListener('keydown', handleKeydown)
  variationRequestVersion += 1
})
</script>
