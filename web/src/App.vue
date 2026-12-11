<template>
  <div class="app-shell" :class="{ 'sidebar-collapsed': sidebarCollapsed }">
    <aside class="sidebar">
      <RouterLink to="/review" class="brand" aria-label="GoReview 在线复盘">
        <span class="brand-mark" aria-hidden="true">
          <img src="/logo.svg" alt="" />
        </span>
        <span class="brand-copy">
          <strong>GoReview</strong>
          <small>棋谱分析工作台</small>
        </span>
      </RouterLink>

      <nav class="main-nav" aria-label="主导航">
        <RouterLink to="/review" class="nav-link" :class="{ active: isReview }" active-class="active">
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M4 13h6V4H4v9Zm0 7h6v-4H4v4Zm10 0h6v-9h-6v9Zm0-16v4h6V4h-6Z" />
          </svg>
          <span>复盘工作台</span>
        </RouterLink>
        <RouterLink to="/players" class="nav-link" active-class="active">
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2m20 0v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75M13 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0Z" />
          </svg>
          <span>棋手库</span>
        </RouterLink>
        <RouterLink to="/settings" class="nav-link" active-class="active">
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M12 15.5a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7Zm8.4-3.1a8.4 8.4 0 0 0-.1-1.2l2-1.6-2-3.4-2.4 1a8.3 8.3 0 0 0-1-.6L14.5 2h-4l-.4 2.6a8.3 8.3 0 0 0-1 .6l-2.4-1-2 3.4 2 1.6a8.4 8.4 0 0 0 0 2.4l-2 1.6 2 3.4 2.4-1a8.3 8.3 0 0 0 1 .6l.4 2.6h4l.4-2.6a8.3 8.3 0 0 0 1-.6l2.4 1 2-3.4-2-1.6c.1-.4.1-.8.1-1.2Z" />
          </svg>
          <span>设置</span>
        </RouterLink>
      </nav>

      <button
        class="sidebar-collapse"
        type="button"
        :aria-expanded="!sidebarCollapsed"
        :title="sidebarCollapsed ? '展开侧栏' : '折叠侧栏'"
        @click="toggleSidebar"
      >
        <svg class="collapse-icon" viewBox="0 0 24 24" aria-hidden="true">
          <path d="M11.5 17.5 6 12l5.5-5.5M18 17.5 12.5 12l5.5-5.5" />
        </svg>
      </button>

      <div class="sidebar-status" :class="{ error }">
        <span class="status-dot" aria-hidden="true"></span>
        <span>{{ error ? '接口连接异常' : 'KaTrain 已连接' }}</span>
      </div>
    </aside>

    <div class="workspace">
      <header class="topbar" v-if="!isReview && !isHistoricalReview">
        <div class="page-heading">
          <span class="eyebrow">{{ pageEyebrow }}</span>
          <h1>{{ pageTitle }}</h1>
          <p>{{ pageSubtitle }}</p>
        </div>
      </header>

      <div class="save-toast" v-if="saveMsg" role="status" aria-live="polite">
        {{ saveMsg }}
      </div>

      <main class="content" :class="{ 'review-content': isReview || isHistoricalReview }">
        <router-view
          v-bind="gameViewProps"
          @open-review="openReview"
          @set-filter="setPlayerFilter"
          @close="closeReview"
          @select="selectReviewDepth"
          @follow="followLive"
          @toggle-sync="toggleSync"
          @retry-review="loadReview(reviewDepth)"
          @refresh="refresh()"
          @save="savePlayers"
          @retry="refresh()"
        />
      </main>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { fetchAll, fetchArchiveStatus, fetchGameSnapshot, navigateTo, savePlayers as apiSavePlayers, updateReviewSession } from './api'
import type { GameMeta, GameNode, GameSnapshot, RankInfo } from './types'
import { filterMistakes } from './utils/analysis'
import { settings } from './composables/useSettings'

const route = useRoute()
const router = useRouter()
const isReview = computed(() => route.path === '/review' || /^\/review\/\d+/.test(route.path))
const isHistoricalReview = computed(() => /^\/players\/\d+\/games\/\d+/.test(route.path))
const isSettings = computed(() => route.path === '/settings')
const needsGameData = computed(() => isReview.value)
const pageTitle = computed(() => {
  if (isReview.value) return '复盘工作台'
  if (isHistoricalReview.value) return '历史复盘'
  if (isSettings.value) return '设置'
  if (/^\/players\/\d+/.test(route.path)) return '棋手详情'
  return '棋手库'
})
const pageEyebrow = computed(() => {
  if (isReview.value) return '网页复盘'
  if (isHistoricalReview.value) return '历史对局'
  if (isSettings.value) return '偏好设置'
  return '棋手数据'
})
const pageSubtitle = computed(() => {
  if (isReview.value) return '棋盘、分析与桌面联动'
  if (isHistoricalReview.value) return '逐手回看保存的棋谱、分析与终局盘面'
  if (isSettings.value) return '个性化棋盘外观与复盘体验'
  if (/^\/players\/\d+/.test(route.path)) return '等级分趋势与历史对局'
  return '管理已保存的棋手与对局记录'
})

const meta = ref<GameMeta | null>(null)
const nodes = ref<GameNode[]>([])
const rank = ref<RankInfo | null>(null)
const currentDepth = ref(0)
const loading = ref(true)
const refreshing = ref(false)
const error = ref('')
const playerFilter = ref<'all' | 'B' | 'W'>('all')
const saving = ref(false)
const saveMsg = ref('')
const reviewDepths = ref<number[]>([])
const reviewDepth = ref(0)
const reviewSnapshot = ref<GameSnapshot | null>(null)
const reviewLoading = ref(false)
const reviewError = ref('')
const syncKaTrain = computed({
  get: () => settings.syncKaTrain,
  set: (value: boolean) => { settings.syncKaTrain = value },
})
const followingLive = ref(false)
const insertMode = ref(false)
const sidebarCollapsed = ref(localStorage.getItem('goreview.sidebarCollapsed') === 'true')
const archiveHint = ref('')

const reviewViewProps = computed(() => isReview.value ? {
  meta: meta.value,
  nodes: nodes.value,
  rank: rank.value,
  depths: reviewDepths.value,
  depth: reviewDepth.value,
  snapshot: reviewSnapshot.value,
  reviewLoading: reviewLoading.value,
  reviewError: reviewError.value,
  liveDepth: currentDepth.value,
  syncEnabled: syncKaTrain.value,
  followingLive: followingLive.value,
  insertMode: insertMode.value,
  loading: loading.value,
  error: error.value,
  saving: saving.value,
  playerFilter: playerFilter.value,
  archiveHint: archiveHint.value,
} : {})
const gameViewProps = computed(() => isReview.value ? reviewViewProps.value : {
  meta: meta.value,
  nodes: nodes.value,
  rank: rank.value,
  currentDepth: currentDepth.value,
  loading: loading.value,
  error: error.value,
  playerFilter: playerFilter.value,
})

let timer: ReturnType<typeof setInterval> | null = null
let reviewHeartbeat: ReturnType<typeof setInterval> | null = null
let saveMsgTimer: ReturnType<typeof setTimeout> | null = null
let requestVersion = 0
let reviewRequestVersion = 0
let hasRefreshed = false
let pollCycles = 0

async function updateArchiveHint() {
  try {
    const status = await fetchArchiveStatus()
    if (status.busy) archiveHint.value = '自动保存中…'
    else if (status.ok === false) archiveHint.value = status.error || '自动保存失败'
    else archiveHint.value = ''
  } catch {
    archiveHint.value = ''
  }
}

function setPlayerFilter(filter: 'all' | 'B' | 'W') {
  playerFilter.value = filter
}

function toggleSidebar() {
  sidebarCollapsed.value = !sidebarCollapsed.value
  localStorage.setItem('goreview.sidebarCollapsed', String(sidebarCollapsed.value))
}

async function refresh(initial = false) {
  if (refreshing.value) return
  const version = ++requestVersion
  refreshing.value = true
  if (initial || !hasRefreshed) loading.value = true
  try {
    const data = await fetchAll()
    if (version !== requestVersion) return
    meta.value = data.meta
    nodes.value = data.nodes
    rank.value = data.rank
    currentDepth.value = data.currentDepth
    insertMode.value = Boolean(data.insertMode)
    error.value = ''
    hasRefreshed = true
    if (isReview.value && ++pollCycles % 5 === 0) void updateArchiveHint()
    if (followingLive.value && isReview.value && data.currentDepth !== reviewDepth.value) {
      router.push(`/review/${data.currentDepth}`)
    }
    if (route.path === '/review') {
      if (data.currentDepth > 0) router.replace(`/review/${data.currentDepth}`)
      else if (!reviewSnapshot.value) void loadReview(0, { sync: false })
    }
    if (isReview.value && reviewDepths.value.length <= 1 && data.nodes.length) {
      reviewDepths.value = filterMistakes(data.nodes, 5, 'all')
        .map((node) => Math.max(0, node.depth - 1))
        .sort((a, b) => a - b)
    }
  } catch (reason) {
    if (version !== requestVersion) return
    error.value = reason instanceof Error ? reason.message : '无法连接 KaTrain API'
  } finally {
    if (version === requestVersion) {
      loading.value = false
      refreshing.value = false
    }
  }
}

function stopPolling() {
  if (timer) clearInterval(timer)
  timer = null
}

function startPolling() {
  stopPolling()
  if (needsGameData.value && !document.hidden) {
    timer = setInterval(() => refresh(), 2000)
  }
}

function handleVisibilityChange() {
  if (document.hidden) {
    stopPolling()
  } else if (needsGameData.value) {
    refresh()
    startPolling()
  }
}

function closeReview() {
  reviewRequestVersion += 1
  followingLive.value = false
}

async function loadReview(depth: number, options: { sync?: boolean; silent?: boolean } = {}) {
  const version = ++reviewRequestVersion
  reviewDepth.value = depth
  reviewError.value = ''
  if (!options.silent) reviewLoading.value = true
  try {
    const snapshot = await fetchGameSnapshot(depth)
    if (version !== reviewRequestVersion) return
    reviewSnapshot.value = snapshot
    void startReviewSession(snapshot.game_id)
    if (syncKaTrain.value && options.sync !== false && depth !== currentDepth.value) {
      const result = await navigateTo(depth, { gameId: snapshot.game_id, focus: false, review: true })
      if (version !== reviewRequestVersion) return
      if (result.ok && result.depth !== null) {
        currentDepth.value = result.depth
        insertMode.value = false
      } else {
        insertMode.value = result.status === 'insert_mode'
        reviewError.value = result.status === 'insert_mode'
          ? 'KaTrain 正处于插入模式，网页局面已更新，但桌面联动被拒绝。'
          : result.error || 'KaTrain 局面同步失败，网页仍可继续复盘。'
      }
    }
  } catch (reason) {
    if (version !== reviewRequestVersion) return
    reviewError.value = reason instanceof Error ? reason.message : '复盘加载失败'
  } finally {
    if (version === reviewRequestVersion) reviewLoading.value = false
  }
}

function openReview(depths: number[], depth: number) {
  followingLive.value = false
  reviewDepths.value = [...depths]
  router.push(`/review/${depth}`)
}

function selectReviewDepth(depth: number) {
  const total = reviewSnapshot.value?.total_moves ?? meta.value?.total_moves ?? depth
  const target = Math.max(0, Math.min(total, Math.round(depth)))
  followingLive.value = false
  if (target === reviewDepth.value) {
    void loadReview(target, { sync: true })
  } else {
    router.push(`/review/${target}`)
  }
}

function followLive() {
  followingLive.value = true
  if (currentDepth.value === reviewDepth.value) {
    void loadReview(currentDepth.value, { sync: false })
  } else {
    router.push(`/review/${currentDepth.value}`)
  }
}

function toggleSync() {
  syncKaTrain.value = !syncKaTrain.value
  if (syncKaTrain.value && isReview.value) {
    void loadReview(reviewDepth.value, { sync: true })
  }
}

async function startReviewSession(gameId = meta.value?.game_id) {
  if (!gameId) return
  try {
    await updateReviewSession('start', gameId)
  } catch {}
  if (reviewHeartbeat) clearInterval(reviewHeartbeat)
  reviewHeartbeat = setInterval(() => {
    void updateReviewSession('heartbeat', gameId).catch(() => {})
  }, 10000)
}

function stopReviewSession() {
  if (reviewHeartbeat) clearInterval(reviewHeartbeat)
  reviewHeartbeat = null
  const gameId = meta.value?.game_id || reviewSnapshot.value?.game_id
  if (gameId) void updateReviewSession('stop', gameId).catch(() => {})
}

async function savePlayers() {
  saving.value = true
  try {
    const result = await apiSavePlayers()
    saveMsg.value = result.ok ? `已保存：${result.saved.join('、')}` : result.error || '保存失败'
  } catch (reason) {
    saveMsg.value = reason instanceof Error ? reason.message : '保存失败'
  } finally {
    saving.value = false
    if (saveMsgTimer) clearTimeout(saveMsgTimer)
    saveMsgTimer = setTimeout(() => { saveMsg.value = '' }, 3000)
  }
}

watch(needsGameData, (needed) => {
  if (needed) refresh()
  startPolling()
})

watch([() => route.path, () => route.params.depth], ([path, depth]) => {
  if (!isReview.value) return
  if (path === '/review') {
    if (currentDepth.value > 0) router.replace(`/review/${currentDepth.value}`)
    else if (hasRefreshed) void loadReview(0, { sync: false })
    else reviewLoading.value = true
    return
  }
  const value = Number(depth)
  if (!Number.isFinite(value) || value < 0) {
    router.push('/analysis')
    return
  }
  if (!reviewDepths.value.length) reviewDepths.value = [value]
  void loadReview(value, { sync: value !== currentDepth.value })
}, { immediate: true })

watch(isReview, (active) => {
  if (!active) stopReviewSession()
})

watch(() => meta.value?.game_id, (gameId, previousId) => {
  if (isReview.value && previousId && gameId && previousId !== gameId) closeReview()
})

onMounted(() => {
  refresh(true)
  startPolling()
  document.addEventListener('visibilitychange', handleVisibilityChange)
})

onUnmounted(() => {
  stopPolling()
  stopReviewSession()
  reviewRequestVersion += 1
  document.removeEventListener('visibilitychange', handleVisibilityChange)
  if (saveMsgTimer) clearTimeout(saveMsgTimer)
})
</script>

<style>
/* 注册为可插值的长度，侧栏宽度动画期间棋盘尺寸变量同步过渡 */
@property --sidebar-width {
  syntax: "<length>";
  inherits: true;
  initial-value: 168px;
}

.app-shell {
  min-height: 100vh;
  transition: --sidebar-width 0.26s cubic-bezier(0.4, 0, 0.2, 1);
}

.sidebar {
  position: fixed;
  inset: 0 auto 0 0;
  z-index: 20;
  display: flex;
  flex-direction: column;
  width: var(--sidebar-width);
  padding: var(--space-5) var(--space-4);
  overflow: hidden;
  background: var(--color-surface);
  border-right: var(--border-width) solid var(--color-border);
  transition: width 0.26s cubic-bezier(0.4, 0, 0.2, 1), padding 0.26s cubic-bezier(0.4, 0, 0.2, 1);
}

.brand {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  min-height: 44px;
  margin-bottom: var(--space-7);
  transition: gap 0.26s cubic-bezier(0.4, 0, 0.2, 1), margin-bottom 0.26s cubic-bezier(0.4, 0, 0.2, 1);
}

.brand-mark {
  display: block;
  flex: 0 0 36px;
  width: 36px;
  height: 36px;
  overflow: hidden;
  border-radius: var(--radius-md);
  box-shadow: 0 2px 6px rgba(38, 40, 38, 0.18);
}

.brand-mark img {
  display: block;
  width: 100%;
  height: 100%;
}

.brand-copy {
  display: flex;
  min-width: 0;
  flex-direction: column;
}

.brand-copy strong {
  font-size: var(--text-md);
  letter-spacing: -0.02em;
}

.brand-copy small {
  margin-top: 1px;
  color: var(--color-text-secondary);
  font-size: var(--text-xs);
}

.main-nav {
  display: flex;
  flex-direction: column;
  gap: var(--space-1);
}

/* 文字随侧栏宽度一起收放，避免折叠瞬间整块消失 */
.brand-copy,
.nav-link > span,
.sidebar-status > span:last-child {
  max-width: 132px;
  overflow: hidden;
  white-space: nowrap;
  opacity: 1;
  transition: max-width 0.26s cubic-bezier(0.4, 0, 0.2, 1), opacity 0.16s ease;
}

.nav-link {
  display: flex;
  min-height: 44px;
  align-items: center;
  gap: var(--space-3);
  padding: 0 var(--space-3);
  border-radius: var(--radius-md);
  color: var(--color-text-secondary);
  font-size: var(--text-base);
  font-weight: 500;
  transition: background 0.15s ease, color 0.15s ease, gap 0.26s cubic-bezier(0.4, 0, 0.2, 1),
    padding 0.26s cubic-bezier(0.4, 0, 0.2, 1);
}

.nav-link svg,
.button svg {
  width: 18px;
  height: 18px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.7;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.nav-link:hover {
  background: var(--color-surface-hover);
  color: var(--color-text);
}

.nav-link.active {
  background: var(--color-accent-soft);
  color: var(--color-accent);
}

.sidebar-collapse {
  display: flex;
  min-height: 38px;
  align-items: center;
  justify-content: center;
  gap: var(--space-2);
  margin-top: auto;
  padding: 0 var(--space-3);
  border: 0;
  border-radius: var(--radius-md);
  background: transparent;
  color: var(--color-text-secondary);
  font-size: var(--text-sm);
  cursor: pointer;
  transition: background 0.15s ease, color 0.15s ease;
}

.sidebar-collapse:hover {
  background: var(--color-surface-hover);
  color: var(--color-text);
}

.collapse-icon {
  width: 18px;
  height: 18px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.9;
  stroke-linecap: round;
  stroke-linejoin: round;
  flex: 0 0 auto;
  transition: transform 0.26s cubic-bezier(0.4, 0, 0.2, 1);
}

.sidebar-status {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  margin-top: 12px;
  padding-top: var(--space-4);
  border-top: var(--border-width) solid var(--color-border);
  color: var(--color-text-secondary);
  font-size: var(--text-xs);
}

.status-dot {
  display: inline-block;
  flex: 0 0 7px;
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--color-text-tertiary);
}

.sidebar-status:not(.error) .status-dot,
.analysis-status.ready .status-dot {
  background: var(--color-success);
}

.sidebar-status.error .status-dot,
.analysis-status.error .status-dot {
  background: var(--color-danger);
}

.workspace {
  min-width: 0;
  min-height: 100vh;
  margin-left: var(--sidebar-width);
  transition: margin-left 0.26s cubic-bezier(0.4, 0, 0.2, 1);
}

.app-shell.sidebar-collapsed {
  --sidebar-width: 68px;
}

.sidebar-collapsed .sidebar {
  padding: 16px 10px;
}

.sidebar-collapsed .brand {
  gap: 0;
  margin-bottom: 28px;
}

.sidebar-collapsed .brand-copy,
.sidebar-collapsed .nav-link > span,
.sidebar-collapsed .sidebar-status > span:last-child {
  max-width: 0;
  opacity: 0;
}

.sidebar-collapsed .main-nav {
  width: 100%;
}

.sidebar-collapsed .nav-link {
  gap: 0;
  justify-content: center;
  padding: 0;
}

.sidebar-collapsed .collapse-icon {
  transform: rotate(180deg);
}

.sidebar-collapsed .sidebar-status {
  justify-content: center;
}

.topbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-5);
  padding: var(--space-6) var(--space-6) var(--space-5);
  background: var(--color-surface);
  border-bottom: var(--border-width) solid var(--color-border);
}

.page-heading {
  min-width: 0;
}

.eyebrow {
  display: block;
  margin-bottom: var(--space-1);
  color: var(--color-accent);
  font-size: var(--text-xs);
  font-weight: 600;
  letter-spacing: 0.08em;
}

.page-heading h1 {
  margin: 0;
  font-size: var(--text-title);
  font-weight: 650;
  letter-spacing: -0.035em;
  line-height: 1.25;
}

.page-heading p {
  margin: var(--space-1) 0 0;
  color: var(--color-text-secondary);
  font-size: var(--text-sm);
}

.topbar-actions {
  display: flex;
  flex: 0 0 auto;
  align-items: center;
  gap: var(--space-2);
}

.analysis-status {
  display: inline-flex;
  min-height: 36px;
  align-items: center;
  gap: var(--space-2);
  margin-right: var(--space-2);
  color: var(--color-text-secondary);
  font-size: var(--text-xs);
  white-space: nowrap;
}

.button {
  display: inline-flex;
  min-height: 36px;
  align-items: center;
  justify-content: center;
  gap: var(--space-2);
  padding: 0 var(--space-3);
  border: var(--border-width) solid transparent;
  border-radius: var(--radius-sm);
  font-size: var(--text-sm);
  font-weight: 600;
  cursor: pointer;
  transition: background 0.15s ease, border-color 0.15s ease;
}

.button-secondary {
  background: var(--color-surface);
  border-color: var(--color-border-strong);
  color: var(--color-text-secondary);
}

.button-secondary:hover:not(:disabled) {
  background: var(--color-surface-hover);
  color: var(--color-text);
}

.button-primary {
  background: var(--color-accent);
  color: var(--color-surface);
}

.button-primary:hover:not(:disabled) {
  background: color-mix(in srgb, var(--color-accent) 90%, #000);
}

.content {
  width: 100%;
  max-width: var(--content-max);
  margin: 0 auto;
  padding: var(--space-6);
}

.content.review-content {
  max-width: none;
  padding: 8px 12px 16px;
}

.save-toast {
  position: fixed;
  right: var(--space-6);
  bottom: var(--space-6);
  z-index: 30;
  max-width: min(420px, calc(100vw - 32px));
  padding: var(--space-3) var(--space-4);
  border: var(--border-width) solid var(--color-border-strong);
  border-radius: var(--radius-md);
  background: var(--color-surface);
  box-shadow: var(--shadow-overlay);
  color: var(--color-text);
  font-size: var(--text-sm);
}

@media (max-width: 1100px) {
  .topbar {
    align-items: flex-start;
    flex-direction: column;
  }

  .topbar-actions {
    width: 100%;
  }
}

@media (max-width: 900px) {
  .sidebar {
    position: sticky;
    inset: 0 0 auto;
    width: 100%;
    flex-direction: row;
    align-items: center;
    gap: var(--space-4);
    padding: var(--space-3) var(--space-4);
    border-right: 0;
    border-bottom: var(--border-width) solid var(--color-border);
  }

  .brand {
    min-height: auto;
    margin: 0;
  }

  .brand-copy small,
  .sidebar-status {
    display: none;
  }

  .main-nav {
    flex: 1;
    flex-direction: row;
    justify-content: flex-end;
  }

  .nav-link {
    min-height: 40px;
  }

  .workspace {
    margin-left: 0;
  }

  .app-shell.sidebar-collapsed {
    --sidebar-width: 0px;
  }

  .sidebar-collapse {
    display: none;
  }

  .topbar {
    padding: var(--space-5) var(--space-4);
  }

  .content {
    padding: var(--space-4);
  }
}

@media (max-width: 560px) {
  .sidebar {
    align-items: stretch;
    flex-direction: column;
    gap: var(--space-2);
  }

  .brand {
    align-self: flex-start;
  }

  .main-nav {
    justify-content: stretch;
  }

  .nav-link {
    flex: 1;
    justify-content: center;
  }

  .page-heading h1 {
    font-size: var(--text-xl);
  }

  .topbar-actions {
    flex-wrap: wrap;
  }

  .analysis-status {
    width: 100%;
    margin: 0 0 var(--space-1);
  }

  .button {
    flex: 1;
  }

  .save-toast {
    right: var(--space-4);
    bottom: var(--space-4);
    left: var(--space-4);
  }
}
</style>
