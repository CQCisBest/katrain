<template>
  <div class="detail-page">
    <RouterLink to="/players" class="breadcrumb">
      <span aria-hidden="true">←</span> 返回棋手库
    </RouterLink>

    <StateBlock
      v-if="loading"
      variant="loading"
      title="正在读取棋手档案"
      description="正在同步棋手信息、等级分趋势与对局历史。"
    />
    <StateBlock
      v-else-if="error || !data"
      variant="error"
      title="无法加载棋手档案"
      :description="error || '未找到该棋手。'"
      @retry="loadPlayer"
    />

    <template v-else>
      <section class="player-hero" aria-label="棋手摘要">
        <span class="avatar" aria-hidden="true">{{ data.player.name[0] }}</span>
        <div class="identity">
          <span class="eyebrow">棋手档案</span>
          <h2>{{ data.player.name }}</h2>
          <p>共 {{ data.player.total_games }} 局对局</p>
        </div>
        <div class="hero-stats">
          <div class="stat">
            <strong class="numeric">{{ stats.peakElo || '-' }}</strong>
            <span>最高 ELO</span>
          </div>
          <div class="stat">
            <strong>{{ stats.latestRank }}</strong>
            <span>最近段位</span>
          </div>
          <div class="stat">
            <strong class="numeric">{{ formatNumber(stats.avgLoss, '', 1) }}</strong>
            <span>平均失分</span>
          </div>
        </div>
      </section>

      <PlayerInsights v-if="insights" :insights="insights" />

      <Panel title="ELO 变化趋势" description="按对局保存顺序展示；同日对局标注第 N 局。">
        <div v-if="trend.length" ref="chartRef" class="trend-chart"></div>
        <div v-else class="inline-empty">暂无趋势数据</div>
      </Panel>

      <Panel title="对局历史" :description="`${data.games.length} 局已保存记录`">
        <div v-if="actionError" class="notice error" role="alert">{{ actionError }}</div>
        <div ref="tableRef" class="table-wrap">
          <table>
            <thead>
              <tr>
                <th scope="col">日期</th>
                <th scope="col">棋手</th>
                <th scope="col">对手</th>
                <th scope="col">结果</th>
                <th scope="col">ELO</th>
                <th scope="col">段位</th>
                <th scope="col">失分</th>
                <th scope="col">一选率</th>
                <th scope="col">手数</th>
                <th scope="col">终局盘面</th>
                <th scope="col">操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="game in data.games" :key="game.id" :data-game-id="game.id">
                <td class="muted numeric">{{ game.game_date || '-' }}</td>
                <td><span class="stone" :class="game.color === 'B' ? 'black' : 'white'" :title="game.color === 'B' ? '执黑' : '执白'"></span></td>
                <td>{{ game.opponent_name }}</td>
                <td>{{ game.game_result || '-' }}</td>
                <td class="numeric" :class="eloClass(game.estimated_elo)">{{ formatNumber(game.estimated_elo) }}</td>
                <td class="muted">{{ game.rank_label || '-' }}</td>
                <td class="numeric">{{ formatNumber(game.avg_points_lost, '', 1) }}</td>
                <td class="numeric">{{ formatNumber(game.top1_match_rate, '%', 0) }}</td>
                <td class="numeric muted">{{ formatNumber(game.analyzed_moves) }}</td>
                <td class="final-board-cell">
                  <div v-if="finalBoards[game.id]?.loading" class="board-loading" role="status">
                    <span class="spinner" aria-hidden="true"></span>
                    <span>加载终局…</span>
                  </div>
                  <RouterLink
                    v-else-if="finalBoards[game.id]?.position"
                    :to="finalReviewLink(game)"
                    class="mini-board-link"
                    :aria-label="`查看 ${game.game_date || '该局'} 终局盘面`"
                  >
                    <GoBoard :position="finalBoards[game.id].position!" />
                  </RouterLink>
                  <div v-else-if="finalBoards[game.id]?.error" class="board-error" role="status">
                    <span>{{ finalBoards[game.id].error }}</span>
                    <button class="text-button" type="button" @click="loadFinalBoard(game)">重试</button>
                  </div>
                  <span v-else class="muted">滚动到此处加载</span>
                </td>
                <td class="action-cell">
                  <div class="game-actions">
                    <RouterLink :to="finalReviewLink(game)" class="button button-secondary">查看终局</RouterLink>
                    <RouterLink :to="reviewLink(game)" class="button button-primary">重新复盘</RouterLink>
                    <button class="button button-secondary" type="button" :disabled="downloading[game.id]" @click="downloadSgf(game)">
                      {{ downloading[game.id] ? '下载中…' : '下载 SGF' }}
                    </button>
                    <button class="button button-secondary delete-button" type="button" :disabled="deleting[game.id]" @click="deleteGame(game)">
                      {{ deleting[game.id] ? '删除中…' : '删除' }}
                    </button>
                  </div>
                </td>
              </tr>
              <tr v-if="!data.games.length">
                <td colspan="11" class="empty-cell">暂无对局记录</td>
              </tr>
            </tbody>
          </table>
        </div>
      </Panel>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch, type Ref } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import type { EChartsOption } from 'echarts'
import { deleteSavedGame, fetchPlayerDetail, fetchPlayerTrend, fetchSavedGameDetail, fetchSavedGameSgf } from '../api'
import type { GameRecord, PlayerDetail, PlayerTrend, SnapshotPosition } from '../types'
import { chartTheme, escapeHtml } from '../utils/chartTheme'
import { calculatePlayerInsights } from '../utils/playerInsights'
import { useChart } from '../composables/useChart'
import Panel from '../components/Panel.vue'
import PlayerInsights from '../components/PlayerInsights.vue'
import StateBlock from '../components/StateBlock.vue'
import GoBoard from '../components/GoBoard.vue'

interface FinalBoardState {
  loading: boolean
  error: string
  position: SnapshotPosition | null
}

const route = useRoute()
const router = useRouter()
const data = ref<PlayerDetail | null>(null)
const trend = ref<PlayerTrend[]>([])
const loading = ref(true)
const error = ref('')
const actionError = ref('')
const tableRef = ref<HTMLElement | null>(null)
const finalBoards = reactive<Record<number, FinalBoardState>>({})
const downloading = reactive<Record<number, boolean>>({})
const deleting = reactive<Record<number, boolean>>({})
let requestVersion = 0
const finalBoardVersions: Record<number, number> = {}
let boardObserver: IntersectionObserver | null = null

const stats = computed(() => {
  const games = data.value?.games || []
  const elos = games.map((game) => game.estimated_elo).filter((elo): elo is number => typeof elo === 'number' && elo > 0)
  const losses = games.map((game) => game.avg_points_lost).filter((loss): loss is number => typeof loss === 'number')
  return {
    peakElo: elos.length ? Math.max(...elos) : 0,
    latestRank: games[0]?.rank_label || '-',
    avgLoss: losses.length ? losses.reduce((total, value) => total + value, 0) / losses.length : null,
  }
})

const insights = computed(() => data.value ? calculatePlayerInsights(data.value.games) : null)

const chartOption = computed<EChartsOption>(() => {
  const dates = trend.value.map((item) => item.game_date || '?')
  const elos = trend.value.map((item) => item.estimated_elo)
  const ranks = trend.value.map((item) => item.rank_label || '-')
  const opponents = trend.value.map((item) => item.opponent_name || '-')
  const dateCounts = new Map<string, number>()
  for (const date of dates) dateCounts.set(date, (dateCounts.get(date) || 0) + 1)
  const dateSequencesByDate = new Map<string, number>()
  const dateSequences = dates.map((date) => {
    const sequence = (dateSequencesByDate.get(date) || 0) + 1
    dateSequencesByDate.set(date, sequence)
    return sequence
  })
  const chartDates = dates.map((date, index) =>
    dateCounts.get(date)! > 1 ? `${date}\n第${dateSequences[index]}局` : date,
  )

  return {
    backgroundColor: 'transparent',
    grid: { left: 60, right: 30, top: 24, bottom: 48 },
    tooltip: {
      trigger: 'axis',
      ...chartTheme.tooltip,
      formatter: (params: unknown) => {
        const index = (params as { dataIndex: number }[])[0]?.dataIndex
        if (index === undefined) return ''
        const dateLabel = dateCounts.get(dates[index])! > 1
          ? `${dates[index]} · 第${dateSequences[index]}局`
          : dates[index]
        const item = trend.value[index]
        return `<b>${escapeHtml(dateLabel)}</b><br/>
          ELO：<span style="color:${chartTheme.accent};font-weight:700">${elos[index]}</span><br/>
          段位：${escapeHtml(ranks[index])}<br/>
          对手：${escapeHtml(opponents[index])}（${item.color === 'B' ? '执黑' : '执白'}）`
      },
    },
    xAxis: {
      type: 'category',
      data: chartDates,
      axisLine: { lineStyle: { color: chartTheme.border } },
      axisLabel: { color: chartTheme.text, fontSize: 11, rotate: chartDates.length > 6 ? 30 : 0 },
    },
    yAxis: {
      type: 'value',
      name: 'ELO',
      nameTextStyle: { color: chartTheme.text, fontSize: 10 },
      axisLabel: { color: chartTheme.text, fontSize: 11 },
      splitLine: { lineStyle: { color: chartTheme.grid } },
    },
    series: [{
      name: 'ELO',
      type: 'line',
      data: elos,
      smooth: true,
      symbol: 'circle',
      symbolSize: 9,
      lineStyle: { color: chartTheme.accent, width: 2.5 },
      itemStyle: { color: chartTheme.accent, borderColor: chartTheme.surface, borderWidth: 2 },
      areaStyle: {
        color: {
          type: 'linear', x: 0, y: 0, x2: 0, y2: 1,
          colorStops: [
            { offset: 0, color: 'rgba(69,106,122,0.14)' },
            { offset: 1, color: 'rgba(69,106,122,0)' },
          ],
        },
      },
      label: {
        show: elos.length <= 10,
        position: 'top',
        color: chartTheme.text,
        fontSize: 10,
        formatter: '{c}',
      },
      markLine: elos.length > 1 ? {
        silent: true,
        symbol: 'none',
        data: [{ type: 'average', name: '平均 ELO' }],
        lineStyle: { color: 'rgba(69,106,122,0.45)', type: 'dashed', width: 1.5 },
        label: {
          show: true,
          position: 'insideEndTop',
          color: chartTheme.accent,
          fontSize: 10,
          padding: [3, 6],
          borderRadius: 4,
          backgroundColor: 'rgba(255,255,255,0.92)',
          formatter: '平均 {c}',
        },
      } : undefined,
    }],
  }
})

const { chartRef, render: renderChart } = useChart(chartOption as Ref<EChartsOption>)

async function loadPlayer() {
  const id = Number(route.params.id)
  const version = ++requestVersion
  loading.value = true
  error.value = ''
  data.value = null
  trend.value = []
  actionError.value = ''
  Object.keys(finalBoardVersions).forEach((id) => {
    finalBoardVersions[Number(id)] += 1
  })
  boardObserver?.disconnect()
  boardObserver = null
  Object.keys(finalBoards).forEach((id) => delete finalBoards[Number(id)])
  Object.keys(downloading).forEach((id) => delete downloading[Number(id)])
  try {
    const [detail, history] = await Promise.all([fetchPlayerDetail(id), fetchPlayerTrend(id)])
    if (version !== requestVersion) return
    data.value = detail
    trend.value = history
    if (!detail) error.value = '未找到该棋手。'
  } catch (reason) {
    if (version !== requestVersion) return
    error.value = reason instanceof Error ? reason.message : '无法连接 KaTrain API'
  } finally {
    if (version === requestVersion) loading.value = false
  }
  if (version === requestVersion && data.value && trend.value.length) {
    await nextTick()
    renderChart()
    observeFinalBoards()
  }
}

function eloClass(elo: number | null) {
  if (elo === null) return ''
  if (elo >= 2000) return 'elo-high'
  if (elo >= 1500) return 'elo-mid'
  return 'elo-low'
}

function formatNumber(value: number | null | undefined, suffix = '', digits?: number) {
  if (value === null || value === undefined || !Number.isFinite(value)) return '-'
  const text = digits === undefined
    ? new Intl.NumberFormat('zh-CN', { maximumFractionDigits: 1 }).format(value)
    : value.toFixed(digits)
  return `${text}${suffix}`
}

function reviewLink(game: GameRecord) {
  return { name: 'historical-review', params: { id: String(route.params.id), recordId: String(game.id) }, query: { depth: 0 } }
}

function finalReviewLink(game: GameRecord) {
  return { name: 'historical-review', params: { id: String(route.params.id), recordId: String(game.id) }, query: { depth: 'final' } }
}

function isSnapshotPosition(value: unknown): value is SnapshotPosition {
  if (!value || typeof value !== 'object') return false
  const position = value as Partial<SnapshotPosition>
  return Array.isArray(position.board)
    && Array.isArray(position.board[0])
    && (position.to_move === 'B' || position.to_move === 'W')
    && Array.isArray(position.last_capture)
    && Boolean(position.captured)
}

function observeFinalBoards() {
  boardObserver?.disconnect()
  const root = tableRef.value
  if (!root || !data.value?.games.length) return
  if (!('IntersectionObserver' in window)) {
    data.value.games.forEach((game) => void loadFinalBoard(game))
    return
  }
  boardObserver = new IntersectionObserver((entries) => {
    for (const entry of entries) {
      if (!entry.isIntersecting) continue
      const id = Number((entry.target as HTMLElement).dataset.gameId)
      const game = data.value?.games.find((item) => item.id === id)
      boardObserver?.unobserve(entry.target)
      if (game) void loadFinalBoard(game)
    }
  }, { root, rootMargin: '160px 0px', threshold: 0.01 })
  root.querySelectorAll<HTMLElement>('[data-game-id]').forEach((row) => boardObserver?.observe(row))
}

async function loadFinalBoard(game: GameRecord) {
  if (finalBoards[game.id]?.loading || finalBoards[game.id]?.position) return
  const version = (finalBoardVersions[game.id] || 0) + 1
  finalBoardVersions[game.id] = version
  finalBoards[game.id] = { loading: true, error: '', position: null }
  try {
    const detail = await fetchSavedGameDetail(game.id)
    if (version !== finalBoardVersions[game.id]) return
    if (!isSnapshotPosition(detail.final_position)) throw new Error('该局暂无可用的终局盘面')
    finalBoards[game.id] = { loading: false, error: '', position: detail.final_position }
  } catch (reason) {
    if (version !== finalBoardVersions[game.id]) return
    finalBoards[game.id] = {
      loading: false,
      error: reason instanceof Error ? reason.message : '终局盘面加载失败',
      position: null,
    }
  }
}

async function deleteGame(game: GameRecord) {
  if (deleting[game.id]) return
  const confirmed = window.confirm(`确定删除 ${game.game_date || '该日'} 对 ${game.opponent_name || '对手'} 的历史棋谱吗？黑方和白方记录将一起删除，且无法恢复。`)
  if (!confirmed) return
  deleting[game.id] = true
  actionError.value = ''
  try {
    const result = await deleteSavedGame(game.id)
    finalBoardVersions[game.id] = (finalBoardVersions[game.id] || 0) + 1
    delete finalBoards[game.id]
    delete downloading[game.id]
    const playerId = Number(route.params.id)
    if (result.players.some((player) => player.id === playerId)) await loadPlayer()
    else await router.push({ name: 'players' })
  } catch (reason) {
    actionError.value = reason instanceof Error ? reason.message : '历史棋谱删除失败'
  } finally {
    deleting[game.id] = false
  }
}

async function downloadSgf(game: GameRecord) {
  if (downloading[game.id]) return
  downloading[game.id] = true
  actionError.value = ''
  let url = ''
  try {
    const blob = await fetchSavedGameSgf(game.id)
    url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    const sourceName = (game.sgf_filename || `game-${game.id}.sgf`).split(/[\\/]/).pop() || `game-${game.id}.sgf`
    const filename = /\.sgf$/i.test(sourceName) ? sourceName : `${sourceName}.sgf`
    link.href = url
    link.download = filename.replace(/[<>:"/\\|?*\u0000-\u001f]/g, '_')
    document.body.appendChild(link)
    link.click()
    link.remove()
  } catch (reason) {
    actionError.value = reason instanceof Error ? reason.message : 'SGF 下载失败'
  } finally {
    if (url) setTimeout(() => URL.revokeObjectURL(url), 1000)
    downloading[game.id] = false
  }
}

onMounted(loadPlayer)
onBeforeUnmount(() => {
  requestVersion += 1
  Object.keys(finalBoardVersions).forEach((id) => {
    finalBoardVersions[Number(id)] += 1
  })
  boardObserver?.disconnect()
})
watch(() => route.params.id, loadPlayer)
</script>

<style scoped>
.detail-page {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: var(--space-5);
}

.breadcrumb {
  display: inline-flex;
  min-height: 36px;
  align-items: center;
  align-self: flex-start;
  gap: var(--space-2);
  color: var(--color-text-secondary);
  font-size: var(--text-sm);
}

.breadcrumb:hover {
  color: var(--color-accent);
}

.player-hero {
  display: flex;
  align-items: center;
  gap: var(--space-4);
  padding: var(--space-5);
  background: var(--color-surface);
  border: var(--border-width) solid var(--color-border);
  border-radius: var(--radius-lg);
}

.avatar {
  display: grid;
  flex: 0 0 60px;
  width: 60px;
  height: 60px;
  place-items: center;
  background: var(--color-accent-soft);
  border-radius: var(--radius-lg);
  color: var(--color-accent);
  font-size: var(--text-xl);
  font-weight: 650;
}

.identity {
  min-width: 0;
}

.identity h2 {
  margin: 2px 0 0;
  font-size: var(--text-xl);
  font-weight: 650;
  letter-spacing: -0.025em;
}

.identity p {
  margin: var(--space-1) 0 0;
  color: var(--color-text-secondary);
  font-size: var(--text-sm);
}

.hero-stats {
  display: grid;
  flex: 0 0 auto;
  grid-template-columns: repeat(3, minmax(96px, 1fr));
  gap: var(--space-5);
  margin-left: auto;
}

.stat {
  display: flex;
  min-width: 0;
  flex-direction: column;
}

.stat strong {
  overflow: hidden;
  color: var(--color-text);
  font-size: var(--text-lg);
  font-weight: 650;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.stat span {
  margin-top: 2px;
  color: var(--color-text-secondary);
  font-size: var(--text-xs);
}

.trend-chart {
  width: 100%;
  height: 320px;
}

.inline-empty {
  display: grid;
  min-height: 180px;
  place-items: center;
  color: var(--color-text-secondary);
  font-size: var(--text-sm);
}

.table-wrap {
  max-height: 440px;
  overflow: auto;
}

table {
  width: 100%;
  min-width: 1320px;
  border-collapse: collapse;
  font-size: var(--text-xs);
}

th {
  position: sticky;
  top: 0;
  z-index: 1;
  padding: var(--space-3);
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

tbody tr:hover {
  background: var(--color-surface-subtle);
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
.muted { color: var(--color-text-secondary); }
.elo-high { color: var(--color-success); font-weight: 650; }
.elo-mid { color: var(--color-warning); font-weight: 650; }
.elo-low { color: var(--color-text-secondary); }
.empty-cell {
  padding: var(--space-6);
  color: var(--color-text-secondary);
  text-align: center;
}

.notice.error {
  margin-bottom: var(--space-3);
  padding: var(--space-3);
  border-radius: var(--radius-md);
  background: var(--color-danger-soft);
  color: var(--color-danger);
  font-size: var(--text-sm);
}

.final-board-cell {
  width: 150px;
  min-height: 122px;
  white-space: normal;
}

.mini-board-link {
  display: block;
  width: 138px;
  transition: transform 0.15s ease;
}

.mini-board-link:hover {
  transform: translateY(-2px);
}

.mini-board-link .go-board {
  max-height: none;
  filter: none;
}

.board-loading,
.board-error {
  display: flex;
  width: 132px;
  min-height: 112px;
  align-items: center;
  justify-content: center;
  flex-direction: column;
  gap: var(--space-2);
  color: var(--color-text-secondary);
  font-size: var(--text-xs);
  text-align: center;
}

.board-error {
  padding: var(--space-2);
  border-radius: var(--radius-md);
  background: var(--color-danger-soft);
  color: var(--color-danger);
}

.spinner {
  width: 20px;
  height: 20px;
  border: 2px solid var(--color-border);
  border-top-color: var(--color-accent);
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}

.text-button {
  padding: 2px 4px;
  border: 0;
  background: transparent;
  color: var(--color-accent);
  font-size: var(--text-xs);
  cursor: pointer;
}

.game-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2);
}

.delete-button {
  color: var(--color-danger);
}

.game-actions .button {
  min-height: 32px;
  padding: 0 10px;
  font-size: var(--text-xs);
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

@media (max-width: 900px) {
  .player-hero {
    align-items: flex-start;
    flex-wrap: wrap;
  }

  .hero-stats {
    width: 100%;
    margin-left: 0;
  }
}

@media (max-width: 480px) {
  .hero-stats {
    gap: var(--space-3);
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }

  .stat strong {
    font-size: var(--text-md);
  }
}
</style>
