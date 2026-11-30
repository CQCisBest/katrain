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
        <RouterLink :to="`/players/${route.params.id}`" class="button button-secondary" title="返回棋手档案">返回</RouterLink>
        <button class="button button-secondary" type="button" :disabled="loading || refreshing || analysisRunning" @click="refreshPage">{{ refreshing ? '刷新中…' : '刷新' }}</button>
        <button class="button button-primary" type="button" :disabled="!currentSnapshot || analysisRunning || isLiveView" @click="analyzeCurrentPosition">{{ analysisRunning && analysisKind === 'main' ? '分析中…' : '分析当前局面' }}</button>
        <button class="button button-secondary" type="button" :disabled="downloading" @click="downloadSgf">{{ downloading ? '下载中…' : '下载 SGF' }}</button>
        <button class="button button-secondary delete-button" type="button" :disabled="deleting || loading" @click="deleteCurrentGame">{{ deleting ? '删除中…' : '删除棋谱' }}</button>
      </div>
    </div>

    <StateBlock v-if="loading && !detail" variant="loading" title="正在读取历史棋谱" description="正在还原对局信息与保存的分析。" />
    <StateBlock v-else-if="error && !detail" variant="error" title="无法加载历史棋谱" :description="error" @retry="refreshPage" />

    <template v-else-if="detail">
      <div v-if="downloadError" class="notice error" role="alert">{{ downloadError }}</div>
      <div v-if="deleteError" class="notice error" role="alert">{{ deleteError }}</div>
      <div v-if="error" class="notice error" role="alert">{{ error }} <button class="text-button" type="button" @click="refreshPage">重试</button></div>

      <div class="review-layout">
        <section class="board-column" aria-label="历史复盘棋盘">
          <section class="board-stage" aria-label="历史复盘棋盘">
            <div class="board-stage-header">
              <div>
                <strong>{{ isLiveView ? 'KaTrain 当前局面' : '当前局面' }}</strong>
                <span v-if="isLiveView" class="live-badge">桌面实时</span>
                <span>{{ boardSizeText }}<template v-if="position"> · {{ position.to_move === 'B' ? '黑棋' : '白棋' }}行棋</template></span>
              </div>
              <div class="board-toggles">
                <label><input v-model="showPolicy" type="checkbox" /> 策略点</label>
                <label><input v-model="showLabels" type="checkbox" /> 数值</label>
                <label title="展示引擎预测的领地与死子"><input v-model="showTerritory" type="checkbox" /> 领地 / 死子</label>
              </div>
            </div>

            <GoBoard v-if="position" :position="position" :marks="marks" :show-territory="showTerritory" :move-numbers="variationMoveNumbers" :interactive="!isLiveView" @board-click="handleBoardClick" />
            <div v-if="snapshotLoading && position" class="board-loading" role="status"><span class="spinner" aria-hidden="true"></span>正在读取局面…</div>
            <StateBlock v-else-if="snapshotLoading" variant="loading" title="正在还原局面" description="正在读取该手的棋盘与保存的分析。" />
            <StateBlock v-else-if="!position" variant="error" title="无法读取这一手" :description="snapshotError || '该手没有可用的棋盘数据。'" @retry="loadSnapshot(depth)" />

            <div v-if="variationError" class="notice error variation-error" role="alert">{{ variationError }}</div>
            <div v-if="variationLoading" class="variation-loading" role="status">正在计算并分析试下局面…</div>
            <div v-if="analysisRunning || analysisError" class="analysis-progress" :class="{ error: analysisError }" role="status">
              <span v-if="analysisRunning" class="spinner" aria-hidden="true"></span>
              <div>
                <strong>{{ analysisProgressTitle }}</strong>
                <span v-if="analysisRunning">引擎访问 {{ formatNumber(analysisJob?.progress?.visits) }} · 候选数 {{ formatNumber(analysisJob?.progress?.candidates) }}</span>
                <span v-else>{{ analysisError }}</span>
              </div>
            </div>

            <div v-if="variation" class="variation-controls">
              <button class="button button-secondary" type="button" @click="exitVariation">退出试下</button>
              <button class="button button-secondary" type="button" :disabled="analysisRunning || !variationStep" @click="reanalyzeVariation">{{ analysisRunning && analysisKind === 'variation' ? '重新分析…' : '重新分析此变化' }}</button>
              <button class="icon-button" type="button" aria-label="回到快照位置" :disabled="variationStep === 0" @click="selectVariationStep(0)">⇤</button>
              <span class="numeric">试下 {{ variationStep }} / {{ variation.steps.length }}</span>
              <button class="icon-button" type="button" aria-label="返回试下前" :disabled="variationStep === 0" @click="selectVariationStep(variationStep - 1)">←</button>
              <button class="icon-button" type="button" aria-label="显示试下结果" :disabled="variationStep >= variation.steps.length" @click="selectVariationStep(variationStep + 1)">→</button>
              <button class="button button-secondary" type="button" :disabled="analysisRunning || variationStep >= 20" @click="extendVariation('pass')">停一手</button>
            </div>
          </section>

          <div class="playback-panel">
            <div class="playback-buttons">
              <button class="icon-button" type="button" aria-label="第一手" :disabled="depth <= 0" @click="selectDepth(0)"><span>⇤</span></button>
              <button class="button button-secondary" type="button" :disabled="depth <= 0" @click="moveBy(-10)">−10</button>
              <button class="button button-secondary" type="button" :disabled="depth <= 0" @click="moveBy(-1)">上一手</button>
              <span class="position-count numeric">{{ depth }}</span>
              <button class="button button-secondary" type="button" :disabled="depth >= totalMoves" @click="moveBy(1)">下一手</button>
              <button class="button button-secondary" type="button" :disabled="depth >= totalMoves" @click="moveBy(10)">+10</button>
              <button class="icon-button" type="button" aria-label="最后一手" :disabled="depth >= totalMoves" @click="selectDepth(totalMoves)"><span>⇥</span></button>
              <span class="desktop-sync-status" :class="desktopSyncState" :title="desktopSyncError || '历史复盘会自动同步到 KaTrain 桌面'" role="status"><i aria-hidden="true"></i>{{ desktopSyncState === 'syncing' ? '桌面同步中' : desktopSyncState === 'synced' ? '桌面已同步' : desktopSyncState === 'error' ? '桌面同步失败' : '等待同步' }}</span>
              <button v-if="desktopSyncState === 'error'" class="text-button desktop-sync-retry" type="button" @click="retryDesktopSync">重试</button>
            </div>
            <input class="depth-slider" type="range" min="0" :max="totalMoves" :value="depth" aria-label="跳转到手数" @input="selectDepth(Number(($event.target as HTMLInputElement).value))" />
            <div class="mistake-navigation">
              <button class="button button-secondary" type="button" :disabled="!hasPreviousKeyMove" @click="jumpKeyMove(-1)">上一关键手</button>
              <span>{{ keyMovePositionText }}</span>
              <button class="button button-secondary" type="button" :disabled="!hasNextKeyMove" @click="jumpKeyMove(1)">下一关键手</button>
              <button class="button button-primary follow-button" type="button" :class="{ active: followingAnalysis }" :disabled="isLiveView" :aria-pressed="followingAnalysis" title="历史页没有实时桌面节点；开启后会在逐手导航时自动分析尚无评估的局面" @click="toggleFollowAnalysis"><i v-if="notedDepths.has(depth)" class="note-indicator" title="当前手已有笔记" aria-label="当前手已有笔记"></i>{{ followingAnalysis ? '跟随分析中' : '跟随分析' }}</button>
            </div>
          </div>
        </section>

        <aside class="analysis-column" aria-label="保存的对局分析">
          <section class="position-card" aria-label="当前局面与评估">
            <div class="position-card-heading">
              <div>
                <span class="section-kicker">当前局面</span>
                <h2>{{ positionTitle }}</h2>
                <p>{{ positionSubtitle }}</p>
              </div>
              <span class="analysis-state" :class="evaluationStateClass"><i aria-hidden="true"></i>{{ analysisStatusText }}</span>
            </div>

            <div class="context-players">
              <div class="context-player" :class="{ active: position?.to_move === 'B' }">
                <span class="stone black" aria-hidden="true"></span>
                <div class="player-copy"><strong :title="detail.black_name || '黑方'">{{ detail.black_name || '黑方' }}</strong><span>{{ playerRank('B') }}<template v-if="playerElo('B')"> · ELO {{ playerElo('B') }}</template></span></div>
                <span class="capture-count numeric">提 {{ formatNumber(displayCaptured.B) }}</span>
              </div>
              <div class="context-player" :class="{ active: position?.to_move === 'W' }">
                <span class="stone white" aria-hidden="true"></span>
                <div class="player-copy"><strong :title="detail.white_name || '白方'">{{ detail.white_name || '白方' }}</strong><span>{{ playerRank('W') }}<template v-if="playerElo('W')"> · ELO {{ playerElo('W') }}</template></span></div>
                <span class="capture-count numeric">提 {{ formatNumber(displayCaptured.W) }}</span>
              </div>
            </div>

            <template v-if="currentSnapshot">
              <div class="evaluation-block">
                <div class="evaluation-label"><span>{{ evaluationLabel }}</span><strong class="numeric">{{ formatValue(blackWinrate, '%') }}</strong></div>
                <div v-if="blackWinrate !== null" class="winrate-bar" :aria-label="`黑方胜率 ${formatValue(blackWinrate, '%')}`">
                  <span class="black-winrate" :style="{ width: `${blackWinrate}%` }"></span>
                  <span class="white-winrate" :style="{ width: `${100 - blackWinrate}%` }"></span>
                </div>
                <div v-else class="evaluation-empty">当前没有可用的胜率评估</div>
                <div v-if="blackWinrate !== null" class="winrate-scale numeric"><span>黑 {{ formatValue(blackWinrate, '%') }}</span><span>白 {{ formatValue(100 - blackWinrate, '%') }}</span></div>
              </div>
              <div class="evaluation-metrics">
                <div><span>黑方目差</span><strong class="numeric">{{ formatValue(currentSnapshot.analysis.before?.score_lead) }}</strong></div>
                <div><span>行棋方胜率</span><strong class="numeric">{{ formatValue(currentSnapshot.analysis.before?.winrate_pct_for_mover, '%') }}</strong></div>
                <div><span>引擎访问</span><strong class="numeric">{{ formatNumber(currentSnapshot.analysis.before?.visits) }}</strong></div>
              </div>
              <div v-if="recommendation || currentSnapshot.next_move" class="comparison-grid" :class="{ single: !recommendation || !currentSnapshot.next_move }">
                <button v-if="recommendation" class="comparison-card recommended" type="button" :disabled="analysisRunning || isLiveView" @click="previewCandidate(recommendation)"><span>引擎推荐</span><strong class="numeric">{{ recommendation.move }}</strong><b class="numeric">{{ formatValue(recommendation.winrate_pct_for_mover, '%') }}</b></button>
                <button v-if="currentSnapshot.next_move" class="comparison-card actual" type="button" :class="{ matched: isActualRecommended, bad: isBadActual }" :disabled="analysisRunning || isLiveView" @click="previewMove(currentSnapshot.next_move?.gtp)"><span>{{ isBadActual ? '实际下一手 · 恶手' : '实际下一手' }}</span><strong class="numeric">{{ currentSnapshot.next_move.gtp }}</strong><b class="numeric">{{ formatValue(currentSnapshot.next_move.winrate_pct_for_mover, '%') }}</b></button>
              </div>
              <p v-if="comparisonDescription" class="comparison-insight" :class="{ positive: isActualRecommended }">{{ comparisonDescription }}</p>
            </template>
            <p v-else class="comparison-insight">{{ positionInsight }}</p>
          </section>

          <section class="analysis-workspace">
            <div class="analysis-tabs" role="tablist" aria-label="历史分析视图">
              <button id="history-tab-candidates" type="button" role="tab" aria-controls="history-panel-candidates" :aria-selected="activeTab === 'candidates'" :class="{ active: activeTab === 'candidates' }" @click="activeTab = 'candidates'">着法</button>
              <button id="history-tab-mistakes" type="button" role="tab" aria-controls="history-panel-mistakes" :aria-selected="activeTab === 'mistakes'" :class="{ active: activeTab === 'mistakes' }" @click="activeTab = 'mistakes'">关键手</button>
              <button id="history-tab-notes" type="button" role="tab" aria-controls="history-panel-notes" :aria-selected="activeTab === 'notes'" :class="{ active: activeTab === 'notes' }" @click="activeTab = 'notes'">笔记</button>
              <button id="history-tab-chart" type="button" role="tab" aria-controls="history-panel-chart" :aria-selected="activeTab === 'chart'" :class="{ active: activeTab === 'chart' }" @click="activeTab = 'chart'">走势</button>
            </div>

            <div class="analysis-content">
              <section v-if="activeTab === 'candidates'" id="history-panel-candidates" role="tabpanel" aria-labelledby="history-tab-candidates">
                <div class="section-heading"><div><h3>推荐选点</h3><p>包含实际落子；点击后自动加载变化并分析</p></div><span class="subtle-badge">{{ selectionPoints.length }} 着</span></div>
                <div v-if="!selectionPoints.length" class="analysis-empty"><strong>当前手没有可用的候选着</strong><span>可继续逐手查看，或点击“分析当前局面”按需调用引擎。</span></div>
                <template v-else>
                  <div class="candidate-head" aria-hidden="true"><span>#</span><span>着法</span><span>胜率</span><span>目差</span><span>失分</span><span class="candidate-visits">访问</span><span></span></div>
                  <div class="candidate-list">
                    <button v-for="(point, index) in selectionPoints" :key="point.move" class="candidate-row" type="button" :class="{ actual: point.isActual, recommended: point.move === recommendation?.move, bad: point.isActual && isBadActual, selected: point.move === selectedCandidateMove }" :disabled="analysisRunning || isLiveView" @click="previewCandidate(point)">
                      <span class="candidate-order numeric">{{ point.isEngineCandidate ? index + 1 : '实' }}</span>
                      <span class="candidate-move"><strong class="numeric">{{ point.move }}</strong><small v-if="point.move === recommendation?.move">推荐</small><small v-if="point.isActual" :class="{ 'actual-label': !isBadActual, 'bad-label': isBadActual }">{{ isBadActual ? '恶手' : '实际' }}</small></span>
                      <span class="numeric">{{ formatValue(point.winrate_pct_for_mover, '%') }}</span>
                      <span class="numeric">{{ formatValue(point.score_lead_for_mover) }}</span>
                      <span class="numeric candidate-loss" :class="lossClass(point.points_lost)">{{ formatValue(point.points_lost, ' 目') }}</span>
                      <span class="numeric candidate-visits">{{ point.isEngineCandidate ? formatNumber(point.visits) : '-' }}</span>
                      <span class="candidate-chevron" aria-hidden="true">›</span>
                    </button>
                  </div>
                  <div v-if="selectedCandidate || variation" class="variation-detail">
                    <div class="variation-detail-heading"><div><span>正在试下</span><strong class="numeric">{{ variationLabel || selectedCandidate?.move }}</strong></div><button v-if="variation || variationLoading" class="text-button" type="button" @click="exitVariation">返回主线</button></div>
                    <div v-if="selectedCandidate" class="variation-metrics">
                      <div><span>胜率</span><strong class="numeric">{{ formatValue(selectedCandidate.winrate_pct_for_mover, '%') }}</strong></div>
                      <div><span>目差</span><strong class="numeric">{{ formatValue(selectedCandidate.score_lead_for_mover) }}</strong></div>
                      <div><span>失分</span><strong class="numeric" :class="lossClass(selectedCandidate.points_lost)">{{ formatValue(selectedCandidate.points_lost, ' 目') }}</strong></div>
                    </div>
                    <div class="pv-heading"><span>后续变化</span><span v-if="variation" class="numeric">{{ variationStep }} / {{ variation.steps.length }}</span></div>
                    <div class="pv-sequence">
                      <button v-for="(step, index) in pvSteps" :key="`${step.move}-${index}`" type="button" class="pv-step" :class="{ active: variation && variationStep === index + 1 }" :disabled="!variation" @click="selectVariationStep(index + 1)"><small class="numeric">{{ step.number }}</small><i class="stone" :class="step.player === 'B' ? 'black' : 'white'" aria-hidden="true"></i><strong class="numeric">{{ step.move }}</strong></button>
                      <span v-if="!pvSteps.length" class="inline-empty">该候选没有后续变化。</span>
                    </div>
                    <div v-if="variation" class="variation-transport">
                      <span>试下不会写入历史主线</span>
                      <div><button class="icon-button" type="button" aria-label="回到变化起点" :disabled="variationStep === 0" @click="selectVariationStep(0)">⇤</button><button class="icon-button" type="button" aria-label="变化上一步" :disabled="variationStep === 0" @click="selectVariationStep(variationStep - 1)">←</button><button class="icon-button" type="button" aria-label="变化下一步" :disabled="variationStep >= variation.steps.length" @click="selectVariationStep(variationStep + 1)">→</button></div>
                    </div>
                  </div>
                </template>
              </section>

              <section v-else-if="activeTab === 'mistakes'" id="history-panel-mistakes" role="tabpanel" aria-labelledby="history-tab-mistakes">
                <div class="section-heading"><div><h3>关键手</h3><p>根据逐手快照重建胜率波动与失分</p></div><span class="subtle-badge">{{ historyLoading ? '重建中' : `${historyNodes.length} 手` }}</span></div>
                <div class="key-move-summary"><div><strong class="numeric">{{ allKeyMoves.length }}</strong><span>全部关键手</span></div><div><strong class="numeric">{{ keyMoveStats.high }}</strong><span>严重转折</span></div><div><strong class="numeric">{{ formatValue(keyMoveStats.maxSwing, '%') }}</strong><span>最大胜率损失</span></div></div>
                <div class="key-move-filters">
                  <div class="segmented-control" aria-label="按行棋方筛选"><button type="button" :class="{ active: keyMovePlayer === 'all' }" :aria-pressed="keyMovePlayer === 'all'" @click="keyMovePlayer = 'all'">全部</button><button type="button" :class="{ active: keyMovePlayer === 'B' }" :aria-pressed="keyMovePlayer === 'B'" @click="keyMovePlayer = 'B'">黑方</button><button type="button" :class="{ active: keyMovePlayer === 'W' }" :aria-pressed="keyMovePlayer === 'W'" @click="keyMovePlayer = 'W'">白方</button></div>
                  <label class="check-filter"><input v-model="severeOnly" type="checkbox" />仅严重</label>
                </div>
                <div v-if="historyDataError" class="history-data-note">{{ historyDataError }}</div>
                <div class="mistake-table-head" aria-hidden="true"><span>手数</span><span>着法 / 推荐</span><span>失分</span><span>胜率损失</span><span></span></div>
                <div class="key-move-list">
                  <button v-for="node in keyMoves" :key="node.depth" type="button" class="key-move-row" :class="{ current: depth === node.depth - 1, [keyMoveLevel(node) || 'low']: true }" @click="selectDepth(node.depth - 1)"><span class="key-move-number numeric">{{ node.depth }}</span><i class="stone" :class="node.player === 'B' ? 'black' : 'white'" aria-hidden="true"></i><span class="key-move-copy"><strong class="numeric">{{ node.gtp }}</strong><small>推荐 {{ node.top_move || '-' }}</small></span><span class="key-move-loss numeric">{{ formatValue(node.points_lost, ' 目') }}</span><span class="key-move-swing numeric">{{ formatValue(Math.abs(node.wr_lost ?? 0), '%') }}</span><i v-if="notedDepths.has(node.depth - 1)" class="note-indicator" title="该手已有笔记" aria-label="该手已有笔记"></i><span v-else></span></button>
                  <div v-if="!keyMoves.length" class="inline-empty">当前筛选下没有关键手。</div>
                </div>
              </section>

              <section v-else-if="activeTab === 'notes'" id="history-panel-notes" role="tabpanel" aria-labelledby="history-tab-notes">
                <div class="section-heading"><div><h3>复盘笔记</h3><p>内容自动保存在本机，无需手动提交</p></div><span class="subtle-badge">{{ notedDepths.size }} 手已记</span></div>
                <div class="note-section"><div class="note-heading"><label for="history-game-note">本局总结</label><span role="status">{{ gameNoteStatus }}</span></div><textarea id="history-game-note" v-model="gameNote" rows="5" placeholder="记录本局策略、胜负原因和后续训练方向…" @input="scheduleGameNoteSave"></textarea></div>
                <div class="note-section"><div class="note-heading"><label for="history-review-note">当前手笔记</label><span role="status">{{ noteStatus }}</span></div><textarea id="history-review-note" v-model="note" rows="8" :placeholder="`记录第 ${depth} 手的想法、疑问或替代方案…`" @input="scheduleMoveNoteSave"></textarea></div>
                <p class="local-note">笔记只存储在当前浏览器中，不会上传或写入棋谱。</p>
              </section>

              <section v-else id="history-panel-chart" role="tabpanel" aria-labelledby="history-tab-chart">
                <div class="section-heading"><div><h3>全局走势</h3><p>点击曲线跳转，红点标记会改变局势的关键手</p></div><span class="subtle-badge">{{ historyLoading ? `${hydratedCount} / ${totalMoves}` : `${historyNodes.length} 手` }}</span></div>
                <div v-if="historyDataError" class="history-data-note">{{ historyDataError }}</div>
                <ReviewChart v-if="historyNodes.length" :nodes="historyNodes" :current-depth="depth" :mistake-depths="chartMistakeDepths" @select="selectDepth" />
                <div v-else class="inline-empty">暂无可绘制走势的逐手快照。</div>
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
import { RouterLink, useRoute, useRouter } from 'vue-router'
import {
  cancelSavedGameAnalysis,
  deleteSavedGame,
  fetchSavedGameAnalysis,
  fetchSavedGameDetail,
  fetchSavedGameReview,
  fetchSavedGameSgf,
  fetchSavedGameSnapshot,
  fetchLiveGameSnapshot,
  navigateTo,
  startSavedGameAnalysis,
} from '../api'
import GoBoard from '../components/GoBoard.vue'
import ReviewChart from '../components/ReviewChart.vue'
import StateBlock from '../components/StateBlock.vue'
import { useReviewNotes } from '../composables/useReviewNotes'
import type { BoardMarker, GameNode, GameSnapshot, GameVariation, HistoryAnalysisJob, LiveGameSnapshot, SavedGameDetail, SnapshotPosition } from '../types'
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

interface AnalysisContext {
  recordId: number
  depth: number
  moves: string[]
  kind: 'main' | 'variation'
  variationVersion: number
}

const route = useRoute()
const router = useRouter()
const detail = ref<SavedGameDetail | null>(null)
const snapshot = ref<GameSnapshot | null>(null)
const liveSnapshot = ref<LiveGameSnapshot | null>(null)
const loading = ref(true)
const refreshing = ref(false)
const snapshotLoading = ref(false)
const error = ref('')
const snapshotError = ref('')
const downloadError = ref('')
const deleteError = ref('')
const downloading = ref(false)
const deleting = ref(false)
const depth = ref(0)
const showPolicy = ref(true)
const showLabels = ref(true)
const showTerritory = ref(false)
const activeTab = ref<'candidates' | 'mistakes' | 'notes' | 'chart'>('candidates')
const selectedCandidateMove = ref('')
const keyMovePlayer = ref<ReviewPlayerFilter>('all')
const severeOnly = ref(false)
const followingAnalysis = ref(false)
const desktopSyncState = ref<'idle' | 'syncing' | 'synced' | 'error'>('idle')
const desktopSyncError = ref('')
const variation = ref<GameVariation | null>(null)
const variationStep = ref(0)
const variationError = ref('')
const variationLabel = ref('')
const analysisRunning = ref(false)
const analysisJob = ref<HistoryAnalysisJob | null>(null)
const analysisError = ref('')
const analysisKind = ref<AnalysisContext['kind'] | null>(null)
const trialSnapshot = ref<GameSnapshot | null>(null)
const trialVariationKey = ref('')
const historyNodes = ref<GameNode[]>([])
const historyLoading = ref(false)
const historyDataError = ref('')
const {
  note,
  noteStatus,
  gameNote,
  gameNoteStatus,
  notedDepths,
  scheduleMoveNoteSave,
  scheduleGameNoteSave,
} = useReviewNotes(() => detail.value ? String(detail.value.id) : '', () => depth.value, 'goreview.history')

let requestVersion = 0
let snapshotRequestVersion = 0
let variationRequestVersion = 0
let analysisRequestVersion = 0
let hydrationVersion = 0
let detailMetadataVersion = 0
let desktopSyncVersion = 0
let desktopSyncTimer: ReturnType<typeof setTimeout> | null = null
let desktopSyncQueue: Promise<void> = Promise.resolve()
let livePollTimer: ReturnType<typeof setInterval> | null = null
let livePollVersion = 0
let liveSnapshotKey = ''
let analysisTimer: ReturnType<typeof setTimeout> | null = null
let activeAnalysisJob: { recordId: number; jobId: string } | null = null
const snapshotCache = new Map<number, GameSnapshot>()
const snapshotRequests = new Map<number, Promise<GameSnapshot>>()
const snapshotCacheVersion = ref(0)

const record = computed(() => detail.value!)
const savedTotalMoves = computed(() => {
  const value = detail.value?.total_moves
  return typeof value === 'number' && Number.isFinite(value) ? Math.max(0, Math.floor(value)) : 0
})
const totalMoves = computed(() => Math.max(savedTotalMoves.value, liveSnapshot.value?.total_moves ?? 0))
const isLiveView = computed(() => Boolean(liveSnapshot.value))
const currentSnapshot = computed(() => {
  if (liveSnapshot.value?.depth === depth.value) return liveSnapshot.value
  const value = snapshot.value
  return value && value.depth === depth.value && value.total_moves === savedTotalMoves.value ? value : null
})
const viewingVariation = computed(() => Boolean(variation.value && variationStep.value > 0))
const variationLoading = computed(() => analysisRunning.value && analysisKind.value === 'variation')
const isFinalView = computed(() => depth.value >= totalMoves.value)
const finalPosition = computed(() => {
  const value = detail.value?.final_position
  return isSnapshotPosition(value) ? value : null
})
const position = computed<SnapshotPosition | null>(() => {
  if (variation.value && variationStep.value > 0) return variation.value.steps[variationStep.value - 1]?.position || null
  if (currentSnapshot.value?.depth === depth.value) return currentSnapshot.value.position
  if (isFinalView.value && finalPosition.value) return finalPosition.value
  return null
})
const boardSizeText = computed(() => {
  const size = detail.value?.board_size || currentSnapshot.value?.board_size
  return size && size.length === 2 ? `${size[0]} × ${size[1]}` : '棋盘规格未知'
})
const playerName = computed(() => record.value.color === 'B' ? detail.value?.black_name : detail.value?.white_name)
const opponentName = computed(() => record.value.color === 'B' ? detail.value?.white_name : detail.value?.black_name)
const positionTitle = computed(() => {
  if (variation.value && variationStep.value > 0) return `试下变化 · ${variationLabel.value || variation.value.moves[variationStep.value - 1]}`
  if (isLiveView.value) return 'KaTrain 当前局面'
  if (depth.value === 0) return '初始局面'
  if (isFinalView.value) return '终局盘面'
  return `第 ${depth.value} 手后`
})
const positionSubtitle = computed(() => {
  if (!position.value) return '等待局面数据'
  const player = position.value.to_move === 'B' ? '黑棋' : '白棋'
  if (variation.value && variationStep.value > 0) return `试下 ${variationStep.value} / ${variation.value.steps.length} · ${player}行棋`
  if (isLiveView.value) return `桌面第 ${depth.value} / ${totalMoves.value} 手 · ${player}行棋`
  return `第 ${depth.value} / ${totalMoves.value} 手 · ${player}行棋`
})
const displayCaptured = computed(() => position.value?.captured || { B: null, W: null })
const recommendation = computed(() => currentSnapshot.value?.analysis.recommendation || null)
const isBadActual = computed(() => isBadActualMove(currentSnapshot.value?.next_move))
const isActualRecommended = computed(() => checkActualRecommended(currentSnapshot.value))
const comparisonDescription = computed(() => actualComparisonDescription(currentSnapshot.value))
const selectionPoints = computed<ReviewSelectionPoint[]>(() => buildSelectionPoints(currentSnapshot.value))
const selectedCandidate = computed<ReviewSelectionPoint | null>(() => selectionPoints.value.find((point) => point.move === selectedCandidateMove.value) || null)
const blackWinrate = computed(() => {
  const value = currentSnapshot.value?.analysis.before?.winrate_pct
  return typeof value === 'number' && Number.isFinite(value) ? Math.max(0, Math.min(100, value)) : null
})
const trialSnapshotAtEnd = computed(() => {
  const current = trialSnapshot.value
  return current && variation.value && variationStep.value === variation.value.steps.length
    && trialVariationKey.value === variation.value.moves.join(',')
    ? current
    : null
})
const evaluationLabel = computed(() => '当前局面的黑方胜率')
const evaluationStateClass = computed(() => {
  if (analysisRunning.value) return 'partial'
  if (viewingVariation.value) return trialSnapshotAtEnd.value ? 'complete' : analysisError.value ? 'unavailable' : 'partial'
  if (analysisError.value && analysisKind.value === 'main') return 'unavailable'
  return currentSnapshot.value?.analysis.status || 'unavailable'
})
const analysisStatusText = computed(() => {
  if (analysisRunning.value) return analysisKind.value === 'variation' ? '试下分析中' : '引擎分析中'
  if (viewingVariation.value) return trialSnapshotAtEnd.value ? '试下已评估' : analysisError.value ? '试下分析失败' : '试下未评估'
  if (!currentSnapshot.value) return snapshotLoading.value ? '正在读取' : '暂无分析'
  return ({ complete: '分析完成', partial: '分析未完成', unavailable: '当前手暂无分析' })[currentSnapshot.value.analysis.status]
})
const positionInsight = computed(() => {
  if (snapshotLoading.value) return '正在读取当前手保存的评估。'
  if (analysisError.value && analysisKind.value === 'main') return analysisError.value
  return '当前手没有可用的评估数据，可点击“分析当前局面”按需调用引擎。'
})
const analysisProgressTitle = computed(() => {
  if (!analysisRunning.value) return '按需引擎分析失败'
  return analysisKind.value === 'variation' ? '正在分析试下局面末端' : '正在分析当前局面'
})
const allKeyMoves = computed(() => filterKeyMoves(historyNodes.value))
const keyMoves = computed(() => filterKeyMoves(historyNodes.value, keyMovePlayer.value, severeOnly.value))
const keyMoveStats = computed(() => ({
  high: allKeyMoves.value.filter((node) => keyMoveLevel(node) === 'high').length,
  maxSwing: Math.max(0, ...allKeyMoves.value.map((node) => Math.abs(node.wr_lost ?? 0))),
}))
const navigationDepths = computed(() => allKeyMoves.value.map((node) => Math.max(0, node.depth - 1)).sort((a, b) => a - b))
const chartMistakeDepths = computed(() => navigationDepths.value)
const keyMoveIndex = computed(() => navigationDepths.value.indexOf(depth.value))
const hasPreviousKeyMove = computed(() => navigationDepths.value.some((target) => target < depth.value))
const hasNextKeyMove = computed(() => navigationDepths.value.some((target) => target > depth.value))
const keyMovePositionText = computed(() => {
  if (!navigationDepths.value.length) return '暂无关键手'
  if (keyMoveIndex.value >= 0) return `关键手 ${keyMoveIndex.value + 1} / ${navigationDepths.value.length}`
  return `${navigationDepths.value.filter((target) => target < depth.value).length} / ${navigationDepths.value.length}`
})
const hydratedCount = computed(() => {
  snapshotCacheVersion.value
  return [...snapshotCache.keys()].filter((targetDepth) => targetDepth > 0).length
})
const pvSteps = computed(() => {
  const current = currentSnapshot.value
  if (!current) return []
  if (variation.value) {
    return variation.value.steps.map((step, index) => ({
      move: step.move.gtp,
      number: depth.value + index + 1,
      player: step.move.player,
    }))
  }
  const candidate = selectedCandidate.value
  if (!candidate) return []
  return candidate.pv.map((move, index) => ({
    move,
    number: depth.value + index + 1,
    player: index % 2 === 0 ? current.position.to_move : current.position.to_move === 'B' ? 'W' : 'B',
  }))
})
const variationMoveNumbers = computed(() => variation.value
  ? buildVariationMoveNumbers(variation.value, variationStep.value, depth.value)
  : [])
const marks = computed<BoardMarker[]>(() => {
  const current = currentSnapshot.value
  if (!current || viewingVariation.value) return []
  return buildReviewMarks(current, showPolicy.value, showLabels.value, formatValue)
})

function playerRank(color: 'B' | 'W') {
  if (color === 'B') return detail.value?.black_rank_label || (detail.value?.color === 'B' ? detail.value.rank_label : null) || '-'
  return detail.value?.white_rank_label || (detail.value?.color === 'W' ? detail.value.rank_label : null) || '-'
}

function playerElo(color: 'B' | 'W') {
  const value = color === 'B' ? detail.value?.black_estimated_elo : detail.value?.white_estimated_elo
  if (typeof value === 'number' && Number.isFinite(value)) return value
  return detail.value?.color === color && typeof detail.value.estimated_elo === 'number' && Number.isFinite(detail.value.estimated_elo)
    ? detail.value.estimated_elo
    : null
}

watch(() => [route.params.id, route.params.recordId, route.query.depth], () => void loadDetail(), { immediate: true })

function desktopSyncMessage(status: string) {
  return ({
    record_not_found: '未找到该历史棋谱',
    invalid_sgf: '历史棋谱格式无效',
    invalid_depth: '目标手数超出棋谱范围',
    insert_mode: 'KaTrain 正在插入模式，请先退出',
    game_changed: 'KaTrain 当前棋谱已变化，请重试',
    no_game: 'KaTrain 尚未加载棋谱',
    timeout: 'KaTrain 响应超时，请重试',
  } as Record<string, string>)[status] || '无法同步到 KaTrain'
}

function scheduleDesktopSync(target: number) {
  if (!detail.value) return
  if (desktopSyncTimer) clearTimeout(desktopSyncTimer)
  const version = ++desktopSyncVersion
  const recordId = record.value.id
  desktopSyncState.value = 'syncing'
  desktopSyncError.value = ''
  desktopSyncTimer = setTimeout(() => {
    desktopSyncTimer = null
    desktopSyncQueue = desktopSyncQueue.then(() => syncDesktop(recordId, target, version))
  }, 120)
}

async function syncDesktop(recordId: number, target: number, version: number) {
  if (version !== desktopSyncVersion || detail.value?.id !== recordId || depth.value !== target) return
  try {
    const result = await navigateTo(target, { recordId, review: true })
    if (version !== desktopSyncVersion || detail.value?.id !== recordId || depth.value !== target) return
    if (!result.ok) throw new Error(desktopSyncMessage(result.status))
    desktopSyncState.value = 'synced'
    await refreshLiveSnapshot(true)
  } catch (reason) {
    if (version !== desktopSyncVersion || detail.value?.id !== recordId || depth.value !== target) return
    desktopSyncState.value = 'error'
    desktopSyncError.value = reason instanceof Error ? reason.message : '无法同步到 KaTrain'
  }
}

function retryDesktopSync() {
  scheduleDesktopSync(depth.value)
}

function liveSnapshotKeyFor(snapshot: LiveGameSnapshot) {
  const board = snapshot.position.board.flat().map((stone) => stone || '.').join('')
  return `${snapshot.depth}:${snapshot.position.last_move?.gtp || ''}:${snapshot.analysis.before?.visits || 0}:${snapshot.analysis.candidates.length}:${board}`
}

function applyLiveSnapshot(snapshot: LiveGameSnapshot, force = false) {
  if (!detail.value || snapshot.archive_record_id !== detail.value.id) return
  const key = liveSnapshotKeyFor(snapshot)
  if (!force && key === liveSnapshotKey) return
  liveSnapshotKey = key
  if (variation.value) exitVariation()
  liveSnapshot.value = snapshot
  depth.value = snapshot.depth
  snapshotError.value = ''
}

async function refreshLiveSnapshot(force = false) {
  if (!detail.value || document.hidden) return
  const recordId = record.value.id
  const version = livePollVersion
  try {
    const snapshot = await fetchLiveGameSnapshot()
    if (version !== livePollVersion || detail.value?.id !== recordId) return
    applyLiveSnapshot(snapshot, force)
  } catch {}
}

function pollLiveSnapshot() {
  if (!detail.value || document.hidden || desktopSyncState.value === 'syncing' || desktopSyncTimer) return
  void refreshLiveSnapshot()
}

function startLivePolling() {
  stopLivePolling()
  if (!document.hidden) livePollTimer = setInterval(pollLiveSnapshot, 1000)
}

function stopLivePolling() {
  if (livePollTimer) clearInterval(livePollTimer)
  livePollTimer = null
}

function handleVisibilityChange() {
  if (document.hidden) stopLivePolling()
  else startLivePolling()
}

async function loadDetail(preserveDepth = false) {
  const version = ++requestVersion
  stopLivePolling()
  livePollVersion += 1
  liveSnapshot.value = null
  liveSnapshotKey = ''
  desktopSyncVersion += 1
  if (desktopSyncTimer) {
    clearTimeout(desktopSyncTimer)
    desktopSyncTimer = null
  }
  desktopSyncState.value = 'idle'
  desktopSyncError.value = ''
  snapshotRequestVersion += 1
  hydrationVersion += 1
  detailMetadataVersion += 1
  const recordId = Number(route.params.recordId)
  const previousDepth = depth.value
  const keepDetail = preserveDepth && detail.value?.id === recordId
  loading.value = !keepDetail
  error.value = ''
  snapshotError.value = ''
  downloadError.value = ''
  deleteError.value = ''
  followingAnalysis.value = false
  if (!keepDetail) {
    detail.value = null
    depth.value = 0
  }
  if (!keepDetail) snapshot.value = null
  snapshotCache.clear()
  snapshotCacheVersion.value += 1
  snapshotRequests.clear()
  historyNodes.value = []
  historyDataError.value = ''
  historyLoading.value = false
  exitVariation()
  if (!Number.isInteger(recordId) || recordId <= 0) {
    error.value = '对局编号无效。'
    loading.value = false
    return
  }
  try {
    const result = await fetchSavedGameDetail(recordId)
    if (version !== requestVersion) return
    detail.value = result
    const savedTotal = Number.isFinite(result.total_moves) ? Math.max(0, Math.floor(result.total_moves!)) : 0
    const requested = route.query.depth
    const requestedDepth = preserveDepth ? previousDepth : requested === 'final' ? savedTotal : Number(requested ?? 0)
    depth.value = Number.isFinite(requestedDepth) ? Math.max(0, Math.min(savedTotal, Math.floor(requestedDepth))) : 0
    loading.value = false
    scheduleDesktopSync(depth.value)
    startLivePolling()
    await loadSnapshot(depth.value)
    void hydrateSnapshots()
  } catch (reason) {
    if (version !== requestVersion) return
    error.value = reason instanceof Error ? reason.message : '历史棋谱加载失败'
    loading.value = false
  }
}

async function refreshPage() {
  if (refreshing.value || loading.value || analysisRunning.value) return
  refreshing.value = true
  await loadDetail(true)
  refreshing.value = false
}

async function ensureSnapshot(targetDepth: number): Promise<GameSnapshot> {
  const cached = snapshotCache.get(targetDepth)
  if (cached) return cached
  const pending = snapshotRequests.get(targetDepth)
  if (pending) return pending
  const recordId = record.value.id
  const version = requestVersion
  const request = (async () => {
    const result = await fetchSavedGameSnapshot(recordId, targetDepth)
    if (version !== requestVersion || detail.value?.id !== recordId) throw new Error('历史棋谱请求已取消')
    if (result.depth !== targetDepth || result.total_moves !== savedTotalMoves.value) {
      throw new Error(`第 ${targetDepth} 手的数据不一致，请重新打开该棋谱`)
    }
    snapshotCache.set(targetDepth, result)
    snapshotCacheVersion.value += 1
    rebuildHistoryNodes()
    if (targetDepth === depth.value) snapshot.value = result
    return result
  })()
  snapshotRequests.set(targetDepth, request)
  try {
    return await request
  } finally {
    if (snapshotRequests.get(targetDepth) === request) snapshotRequests.delete(targetDepth)
  }
}

async function loadSnapshot(targetDepth: number) {
  if (!detail.value || targetDepth !== depth.value) return
  if (targetDepth > savedTotalMoves.value) {
    snapshot.value = null
    snapshotLoading.value = false
    return
  }
  const version = ++snapshotRequestVersion
  const cached = snapshotCache.get(targetDepth)
  snapshot.value = cached || null
  snapshotError.value = ''
  if (cached) {
    snapshotLoading.value = false
    return
  }
  snapshotLoading.value = true
  try {
    const result = await ensureSnapshot(targetDepth)
    if (version !== snapshotRequestVersion || targetDepth !== depth.value) return
    snapshot.value = result
  } catch (reason) {
    if (version !== snapshotRequestVersion || targetDepth !== depth.value) return
    snapshotError.value = reason instanceof Error ? reason.message : '该手局面加载失败'
  } finally {
    if (version === snapshotRequestVersion) snapshotLoading.value = false
  }
}

function rebuildHistoryNodes() {
  const snapshots = [...snapshotCache.entries()].sort(([left], [right]) => left - right)
  const byDepth = new Map(snapshots)
  const nodes: GameNode[] = []
  for (const [snapshotDepth, current] of snapshots) {
    if (snapshotDepth <= 0) continue
    const move = current.move || current.position.last_move
    if (!move) continue
    const previous = byDepth.get(snapshotDepth - 1)
    const winrate = current.analysis.before?.winrate_pct ?? current.move?.winrate_pct ?? null
    const previousWinrate = previous?.analysis.before?.winrate_pct ?? null
    let winrateLost = current.move?.winrate_lost_pct ?? null
    if (winrateLost === null && previousWinrate !== null && winrate !== null) {
      winrateLost = Math.round((move.player === 'B' ? previousWinrate - winrate : winrate - previousWinrate) * 10) / 10
    }
    const topMove = previous?.analysis.recommendation
    nodes.push({
      depth: snapshotDepth,
      player: move.player,
      gtp: move.gtp,
      score: current.analysis.before?.score_lead ?? null,
      winrate,
      points_lost: current.move?.points_lost ?? null,
      wr_lost: winrateLost,
      top_move: topMove && topMove.move !== move.gtp ? topMove.move : '',
    })
  }
  historyNodes.value = nodes
}

async function hydrateSnapshots() {
  if (!detail.value) return
  if (!detail.value.has_review) {
    historyDataError.value = '该对局没有保存的逐手分析快照，无法重建走势与关键手。'
    return
  }
  const version = ++hydrationVersion
  const recordId = record.value.id
  const requestGeneration = requestVersion
  historyLoading.value = true
  historyDataError.value = ''
  try {
    const review = await fetchSavedGameReview(recordId)
    if (version !== hydrationVersion || requestGeneration !== requestVersion || detail.value?.id !== recordId) return
    if (review.total_moves !== savedTotalMoves.value) throw new Error('整局复盘手数与棋谱信息不一致')
    for (const item of review.snapshots) {
      if (item.depth >= 0 && item.depth <= savedTotalMoves.value && item.total_moves === savedTotalMoves.value) {
        snapshotCache.set(item.depth, item)
      }
    }
    snapshotCacheVersion.value += 1
    rebuildHistoryNodes()
    const current = snapshotCache.get(depth.value)
    if (current) snapshot.value = current
  } catch (reason) {
    if (version === hydrationVersion && requestGeneration === requestVersion) {
      historyDataError.value = reason instanceof Error ? reason.message : '整局复盘数据读取失败'
    }
  } finally {
    if (version === hydrationVersion && requestGeneration === requestVersion) historyLoading.value = false
  }
}

function selectDepth(target: number) {
  if (!detail.value) return
  const next = Math.max(0, Math.min(totalMoves.value, Math.round(target)))
  if (next === depth.value) {
    if (variation.value) exitVariation()
    return
  }
  depth.value = next
  liveSnapshot.value = null
  liveSnapshotKey = ''
  exitVariation()
  snapshotError.value = ''
  scheduleDesktopSync(next)
  void loadSnapshot(next)
}

function handleBoardClick(point: { x: number; y: number }) {
  if (isLiveView.value || !currentSnapshot.value || currentSnapshot.value.depth !== depth.value || analysisRunning.value) return
  const currentPosition = position.value
  if (!currentPosition) return
  if (!variation.value) {
    const candidate = currentSnapshot.value.analysis.candidates.find((item) => item.x === point.x && item.y === point.y)
    if (candidate) {
      previewCandidate(candidate)
      return
    }
  }
  const row = currentPosition.board.length - 1 - point.y
  if (currentPosition.board[row]?.[point.x]) {
    variationError.value = '该交叉点已有棋子，请选择空点试下。'
    return
  }
  const columns = 'ABCDEFGHJKLMNOPQRSTUVWXYZ'
  extendVariation(`${columns[point.x] || String(point.x + 1)}${point.y + 1}`)
}

function previewCandidate(point: { move: string; pv: string[] }) {
  if (isLiveView.value || !currentSnapshot.value || analysisRunning.value) return
  const moves = point.pv?.length ? point.pv.slice(0, 20) : [point.move]
  beginVariationAnalysis(moves, point.move)
}

function previewMove(move?: string) {
  if (isLiveView.value || !move || !currentSnapshot.value || analysisRunning.value) return
  const point = selectionPoints.value.find((item) => item.move === move)
  if (point) previewCandidate(point)
  else beginVariationAnalysis([move], move)
}

function extendVariation(move: string) {
  if (!variation.value || analysisRunning.value) {
    if (!variation.value) beginVariationAnalysis([move], '自由试下')
    return
  }
  const prefix = variation.value.moves.slice(0, variationStep.value)
  if (prefix.length >= 20) {
    variationError.value = '试下变化最多支持 20 手。'
    return
  }
  beginVariationAnalysis([...prefix, move], variationLabel.value || '自由试下')
}

function beginVariationAnalysis(moves: string[], label: string) {
  if (!currentSnapshot.value || !moves.length || moves.length > 20 || analysisRunning.value) return
  stopAnalysis()
  variationRequestVersion += 1
  variation.value = null
  variationStep.value = 0
  variationError.value = ''
  variationLabel.value = label
  selectedCandidateMove.value = label === '自由试下' ? '' : label
  activeTab.value = 'candidates'
  void startAnalysis('variation', moves)
}

function analyzeCurrentPosition() {
  if (isLiveView.value || !currentSnapshot.value) return
  exitVariation()
  void startAnalysis('main', [])
}

function reanalyzeVariation() {
  if (!variation.value || !variationStep.value || analysisRunning.value) return
  const prefix = variation.value.moves.slice(0, variationStep.value)
  if (!prefix.length) return
  void startAnalysis('variation', prefix)
}

async function startAnalysis(kind: AnalysisContext['kind'], moves: string[]) {
  if (isLiveView.value || !detail.value || !currentSnapshot.value || moves.length > 20) return
  stopAnalysis()
  const context: AnalysisContext = {
    recordId: record.value.id,
    depth: depth.value,
    moves: [...moves],
    kind,
    variationVersion: variationRequestVersion,
  }
  const version = ++analysisRequestVersion
  analysisKind.value = kind
  analysisRunning.value = true
  trialSnapshot.value = null
  trialVariationKey.value = ''
  try {
    const job = await startSavedGameAnalysis(context.recordId, context.depth, context.moves)
    if (!isAnalysisCurrent(context, version)) {
      if (job.status === 'queued' || job.status === 'running') void cancelRemoteAnalysis(context.recordId, job.job_id)
      return
    }
    analysisJob.value = job
    activeAnalysisJob = { recordId: context.recordId, jobId: job.job_id }
    if (job.status === 'queued' || job.status === 'running') void pollAnalysis(context, version)
    else handleAnalysisStatus(job, context, version)
  } catch (reason) {
    if (!isAnalysisCurrent(context, version)) return
    failAnalysis(formatAnalysisError(reason, '无法启动引擎分析任务'))
  }
}

async function pollAnalysis(context: AnalysisContext, version: number) {
  if (!isAnalysisCurrent(context, version)) return
  try {
    const job = await fetchSavedGameAnalysis(context.recordId, activeAnalysisJob?.jobId || analysisJob.value?.job_id || '')
    if (!isAnalysisCurrent(context, version)) {
      if (job.status === 'queued' || job.status === 'running') void cancelRemoteAnalysis(context.recordId, job.job_id)
      return
    }
    analysisJob.value = job
    if (job.status === 'queued' || job.status === 'running') {
      analysisTimer = setTimeout(() => {
        analysisTimer = null
        void pollAnalysis(context, version)
      }, 800)
    } else {
      handleAnalysisStatus(job, context, version)
    }
  } catch (reason) {
    if (!isAnalysisCurrent(context, version)) return
    failAnalysis(formatAnalysisError(reason, '读取引擎分析进度失败'))
  }
}

function handleAnalysisStatus(job: HistoryAnalysisJob, context: AnalysisContext, version: number) {
  if (!isAnalysisCurrent(context, version)) return
  if (job.status === 'error') {
    failAnalysis(`引擎分析失败：${job.error || '任务未完成，请确认 KaTrain 引擎已启动后重试'}`)
    return
  }
  if (job.status === 'cancelled') {
    failAnalysis('引擎分析任务已取消，可重新发起分析。')
    return
  }
  if (job.status !== 'complete') return
  const message = applyAnalysisResult(job, context)
  if (message) {
    failAnalysis(message)
    return
  }
  analysisRunning.value = false
  activeAnalysisJob = null
  if (context.kind === 'main') void refreshDetailMetadata(context.recordId)
}

async function refreshDetailMetadata(recordId: number) {
  const version = ++detailMetadataVersion
  const requestGeneration = requestVersion
  try {
    const result = await fetchSavedGameDetail(recordId)
    if (version !== detailMetadataVersion || requestGeneration !== requestVersion || detail.value?.id !== recordId) return
    detail.value = result
  } catch {}
}

function applyAnalysisResult(job: HistoryAnalysisJob, context: AnalysisContext): string | null {
  const result = job.result
  if (!result) return '引擎分析失败：任务已完成，但没有返回评估结果。'
  if (context.kind === 'main') {
    const base = result.base_snapshot
    if (base.depth !== context.depth || base.total_moves !== totalMoves.value) return '引擎分析失败：返回的局面与当前手数不一致。'
    snapshotCache.set(context.depth, base)
    snapshotCacheVersion.value += 1
    snapshot.value = base
    rebuildHistoryNodes()
    return null
  }
  const analyzedVariation = result.variation
  if (analyzedVariation.depth !== context.depth || analyzedVariation.moves.join(',') !== context.moves.join(',')) {
    return '引擎分析失败：返回的试下变化与当前请求不一致。'
  }
  if (!isSnapshotPosition(result.snapshot.position)) return '引擎分析失败：试下末端没有可用的棋盘数据。'
  variation.value = analyzedVariation
  variationStep.value = analyzedVariation.steps.length
  trialSnapshot.value = result.snapshot
  trialVariationKey.value = analyzedVariation.moves.join(',')
  variationError.value = ''
  return null
}

function isAnalysisCurrent(context: AnalysisContext, version: number) {
  return version === analysisRequestVersion
    && Boolean(detail.value && detail.value.id === context.recordId && depth.value === context.depth)
    && (context.kind !== 'variation' || context.variationVersion === variationRequestVersion)
}

function failAnalysis(message: string) {
  clearAnalysisTimer()
  const job = activeAnalysisJob
  activeAnalysisJob = null
  analysisRunning.value = false
  analysisError.value = message
  if (job) void cancelRemoteAnalysis(job.recordId, job.jobId)
}

function stopAnalysis() {
  analysisRequestVersion += 1
  clearAnalysisTimer()
  const job = activeAnalysisJob
  activeAnalysisJob = null
  analysisRunning.value = false
  analysisJob.value = null
  analysisError.value = ''
  analysisKind.value = null
  trialSnapshot.value = null
  trialVariationKey.value = ''
  if (job) void cancelRemoteAnalysis(job.recordId, job.jobId)
}

function clearAnalysisTimer() {
  if (analysisTimer) clearTimeout(analysisTimer)
  analysisTimer = null
}

async function cancelRemoteAnalysis(recordId: number, jobId: string) {
  try {
    await cancelSavedGameAnalysis(recordId, jobId)
  } catch {}
}

function formatAnalysisError(reason: unknown, fallback: string): string {
  const message = reason instanceof Error ? reason.message : ''
  if (/无法连接|网络|fetch/i.test(message)) return '无法连接 KaTrain 服务，请确认服务与引擎已启动后重试。'
  return `引擎分析失败：${message || fallback}`
}

function exitVariation() {
  variationRequestVersion += 1
  stopAnalysis()
  variation.value = null
  variationStep.value = 0
  variationError.value = ''
  variationLabel.value = ''
}

function selectVariationStep(step: number) {
  if (variation.value && step >= 0 && step <= variation.value.steps.length) variationStep.value = step
}

function moveBy(delta: number) {
  selectDepth(depth.value + delta)
}

function jumpKeyMove(direction: -1 | 1) {
  const candidates = direction > 0
    ? navigationDepths.value.filter((target) => target > depth.value).sort((a, b) => a - b)
    : navigationDepths.value.filter((target) => target < depth.value).sort((a, b) => b - a)
  if (candidates[0] !== undefined) selectDepth(candidates[0])
}

function toggleFollowAnalysis() {
  if (isLiveView.value || !detail.value) return
  followingAnalysis.value = !followingAnalysis.value
  if (!followingAnalysis.value) return
  if (variation.value) exitVariation()
  if (currentSnapshot.value?.analysis.status === 'unavailable' && !analysisRunning.value) {
    void startAnalysis('main', [])
  }
}

watch(() => [currentSnapshot.value?.game_id, depth.value], () => {
  selectedCandidateMove.value = recommendation.value?.move || ''
}, { immediate: true })

watch(recommendation, (value) => {
  if (!selectionPoints.value.some((point) => point.move === selectedCandidateMove.value)) {
    selectedCandidateMove.value = value?.move || ''
  }
})

watch([depth, () => currentSnapshot.value?.analysis.status], () => {
  if (!isLiveView.value && followingAnalysis.value && !variation.value && !analysisRunning.value && currentSnapshot.value?.analysis.status === 'unavailable') {
    void startAnalysis('main', [])
  }
})

function handleKeydown(event: KeyboardEvent) {
  const target = event.target
  if (target instanceof Element && target.matches('input, textarea, select, [contenteditable="true"]')) return
  if (!detail.value) return
  if (event.key === 'Escape' && (variation.value || analysisKind.value === 'variation')) {
    event.preventDefault()
    exitVariation()
  } else if (event.key === 'ArrowLeft') {
    event.preventDefault()
    if (variation.value) selectVariationStep(variationStep.value - (event.shiftKey ? 10 : 1))
    else moveBy(event.shiftKey ? -10 : -1)
  } else if (event.key === 'ArrowRight') {
    event.preventDefault()
    if (variation.value) selectVariationStep(variationStep.value + (event.shiftKey ? 10 : 1))
    else moveBy(event.shiftKey ? 10 : 1)
  } else if (event.key === 'Home') {
    event.preventDefault()
    selectDepth(0)
  } else if (event.key === 'End') {
    event.preventDefault()
    selectDepth(totalMoves.value)
  } else if (event.key.toLowerCase() === 'n') {
    event.preventDefault()
    jumpKeyMove(1)
  } else if (event.key.toLowerCase() === 'p') {
    event.preventDefault()
    jumpKeyMove(-1)
  } else if (event.key.toLowerCase() === 'f') {
    event.preventDefault()
    toggleFollowAnalysis()
  }
}

async function deleteCurrentGame() {
  if (!detail.value || deleting.value) return
  const confirmed = window.confirm(`确定删除“${playerName.value || '棋手'} 对 ${opponentName.value || '对手'}”的历史棋谱吗？黑方和白方记录将一起删除，且无法恢复。`)
  if (!confirmed) return
  deleting.value = true
  deleteError.value = ''
  exitVariation()
  try {
    const result = await deleteSavedGame(record.value.id)
    snapshotCache.clear()
    snapshotRequests.clear()
    detail.value = null
    snapshot.value = null
    const playerId = Number(route.params.id)
    if (result.players.some((player) => player.id === playerId)) {
      await router.push({ name: 'player-detail', params: { id: String(playerId) } })
    } else {
      await router.push({ name: 'players' })
    }
  } catch (reason) {
    deleteError.value = reason instanceof Error ? reason.message : '历史棋谱删除失败'
  } finally {
    deleting.value = false
  }
}

async function downloadSgf() {
  if (!detail.value || downloading.value) return
  downloading.value = true
  downloadError.value = ''
  let url = ''
  try {
    const blob = await fetchSavedGameSgf(record.value.id)
    url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    const sourceName = (record.value.sgf_filename || `game-${record.value.id}.sgf`).split(/[\\/]/).pop() || `game-${record.value.id}.sgf`
    link.href = url
    link.download = (/\.sgf$/i.test(sourceName) ? sourceName : `${sourceName}.sgf`).replace(/[<>:"/\\|?*\u0000-\u001f]/g, '_')
    document.body.appendChild(link)
    link.click()
    link.remove()
  } catch (reason) {
    downloadError.value = reason instanceof Error ? reason.message : 'SGF 下载失败'
  } finally {
    if (url) setTimeout(() => URL.revokeObjectURL(url), 1000)
    downloading.value = false
  }
}

function isSnapshotPosition(value: unknown): value is SnapshotPosition {
  if (!value || typeof value !== 'object') return false
  const candidate = value as Partial<SnapshotPosition>
  return Array.isArray(candidate.board)
    && Array.isArray(candidate.board[0])
    && (candidate.to_move === 'B' || candidate.to_move === 'W')
    && Array.isArray(candidate.last_capture)
    && Boolean(candidate.captured)
}

function formatValue(value: number | null | undefined, suffix = '') {
  if (typeof value !== 'number' || !Number.isFinite(value)) return '-'
  return `${Number.isInteger(value) ? value : value.toFixed(1)}${suffix}`
}

function formatNumber(value: number | null | undefined) {
  return typeof value === 'number' && Number.isFinite(value) ? new Intl.NumberFormat('zh-CN').format(value) : '-'
}

function lossClass(value: number | null | undefined) {
  if (!value) return ''
  if (value >= 10) return 'loss-high'
  if (value >= 5) return 'loss-mid'
  return 'loss-low'
}

onMounted(() => {
  document.addEventListener('keydown', handleKeydown)
  document.addEventListener('visibilitychange', handleVisibilityChange)
})
onBeforeUnmount(() => {
  document.removeEventListener('keydown', handleKeydown)
  document.removeEventListener('visibilitychange', handleVisibilityChange)
  stopLivePolling()
  livePollVersion += 1
  requestVersion += 1
  snapshotRequestVersion += 1
  variationRequestVersion += 1
  hydrationVersion += 1
  detailMetadataVersion += 1
  desktopSyncVersion += 1
  if (desktopSyncTimer) {
    clearTimeout(desktopSyncTimer)
    desktopSyncTimer = null
  }
  stopAnalysis()
})
</script>

<style scoped>
.review-toolbar {
  gap: 4px;
}

.live-badge {
  display: inline-flex;
  align-items: center;
  margin-left: 6px;
  padding: 2px 6px;
  border-radius: var(--radius-pill);
  background: var(--color-success-soft);
  color: var(--color-success);
  font-size: 10px;
  font-weight: 650;
}

.review-toolbar .toolbar-actions {
  min-width: 0;
  flex-wrap: wrap;
  justify-content: flex-end;
}

.delete-button {
  color: var(--color-danger);
}

.board-loading {
  position: absolute;
  top: var(--space-2);
  right: var(--space-2);
  z-index: 8;
  display: flex;
  align-items: center;
  gap: var(--space-2);
  padding: 6px 10px;
  border: var(--border-width) solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface);
  box-shadow: var(--shadow-overlay);
  color: var(--color-accent);
  font-size: var(--text-xs);
}

.analysis-progress {
  position: absolute;
  top: 8px;
  left: 50%;
  z-index: 9;
  display: flex;
  width: max-content;
  max-width: calc(100% - 24px);
  align-items: center;
  gap: var(--space-2);
  padding: 6px 10px;
  border: var(--border-width) solid var(--color-border);
  border-radius: 8px;
  background: var(--color-surface);
  box-shadow: var(--shadow-overlay);
  color: var(--color-accent);
  font-size: var(--text-xs);
  transform: translateX(-50%);
}

.analysis-progress.error {
  color: var(--color-danger);
}

.analysis-progress > div {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 1px;
}

.analysis-progress strong {
  font-size: var(--text-xs);
}

.evaluation-empty {
  margin-top: var(--space-2);
  color: var(--color-text-tertiary);
  font-size: var(--text-xs);
}

.history-data-note {
  margin-bottom: var(--space-2);
  padding: var(--space-2);
  border-radius: var(--radius-sm);
  background: var(--color-warning-soft);
  color: var(--color-warning);
  font-size: 10px;
  line-height: 1.5;
}

.mistake-table-head,
.key-move-row {
  grid-template-columns: 28px 18px minmax(0, 1fr) 52px 58px 10px;
  gap: var(--space-1);
}

.mistake-table-head {
  padding: 0 4px 5px;
  color: var(--color-text-tertiary);
  font-size: 9px;
  text-align: right;
}

.mistake-table-head span:nth-child(2) {
  text-align: left;
}

@media (max-width: 560px) {
  .review-toolbar .toolbar-actions {
    justify-content: flex-start;
  }

  .mistake-table-head,
  .key-move-row {
    grid-template-columns: 24px 16px minmax(0, 1fr) 44px 50px 8px;
    gap: 4px;
  }
}
</style>
