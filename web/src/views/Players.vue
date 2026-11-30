<template>
  <div class="players-page">
    <StateBlock
      v-if="loading"
      variant="loading"
      title="正在读取棋手库"
      description="正在同步已保存的棋手与对局统计。"
    />
    <StateBlock
      v-else-if="error"
      variant="error"
      title="暂时无法读取棋手库"
      :description="error"
      @retry="loadPlayers"
    />
    <StateBlock
      v-else-if="!players.length"
      variant="empty"
      title="还没有保存棋手信息"
      description="在仪表盘加载棋谱后，点击右上角“保存棋手”即可建立棋手档案。"
    />

    <Panel v-else title="棋手列表" :description="`共 ${players.length} 位棋手，当前显示 ${filteredPlayers.length} 位`">
      <template #actions>
        <div class="view-toggle" role="group" aria-label="展示方式">
          <button type="button" :class="{ active: viewMode === 'table' }" :aria-pressed="viewMode === 'table'" @click="viewMode = 'table'">表格</button>
          <button type="button" :class="{ active: viewMode === 'cards' }" :aria-pressed="viewMode === 'cards'" @click="viewMode = 'cards'">卡片</button>
        </div>
      </template>

      <div class="toolbar">
        <label class="search-field">
          <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7" /><path d="m20 20-4-4" /></svg>
          <span class="visually-hidden">搜索棋手</span>
          <input v-model="search" type="search" placeholder="搜索棋手名称" />
          <button v-if="search" type="button" aria-label="清空搜索" @click="search = ''">×</button>
        </label>

        <label class="select-field">
          <span>排序</span>
          <select v-model="sortKey">
            <option value="games-desc">对局数从多到少</option>
            <option value="elo-desc">ELO 从高到低</option>
            <option value="elo-asc">ELO 从低到高</option>
            <option value="name-asc">名称从 A 到 Z</option>
            <option value="rank-asc">段位排序</option>
            <option value="newest">最近创建</option>
          </select>
        </label>

        <label class="select-field">
          <span>段位</span>
          <select v-model="rankFilter">
            <option value="all">全部段位</option>
            <option value="professional">职业</option>
            <option value="amateur">业余</option>
            <option value="kyu">级位</option>
            <option value="none">暂无段位</option>
          </select>
        </label>

        <label class="select-field">
          <span>ELO</span>
          <select v-model="eloFilter">
            <option value="all">全部范围</option>
            <option value="under-500">低于 500</option>
            <option value="500-999">500–999</option>
            <option value="1000-1999">1000–1999</option>
            <option value="2000-plus">2000 及以上</option>
            <option value="none">暂无 ELO</option>
          </select>
        </label>
      </div>

      <div v-if="filteredPlayers.length && viewMode === 'table'" class="table-wrap">
        <table>
          <thead>
            <tr>
              <th scope="col">棋手</th>
              <th scope="col">段位</th>
              <th scope="col">最新 ELO</th>
              <th scope="col">对局数</th>
              <th scope="col">创建时间</th>
              <th scope="col"><span class="visually-hidden">查看详情</span></th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="player in filteredPlayers" :key="player.id" @click="openPlayer(player.id)">
              <td class="player-cell">
                <RouterLink :to="`/players/${player.id}`" class="player-link" @click.stop>
                  <span class="avatar" aria-hidden="true">{{ player.name[0] }}</span>
                  <span class="player-name">{{ player.name }}</span>
                </RouterLink>
              </td>
              <td :class="{ muted: !player.latest_rank }">{{ player.latest_rank || '暂无段位' }}</td>
              <td><span v-if="player.latest_elo" class="elo-badge numeric">{{ player.latest_elo }}</span><span v-else class="muted">-</span></td>
              <td class="numeric">{{ player.total_games }} 局</td>
              <td class="muted numeric">{{ formatDate(player.created_at) }}</td>
              <td class="action-cell"><span aria-hidden="true">→</span></td>
            </tr>
          </tbody>
        </table>
      </div>

      <div v-else-if="filteredPlayers.length" class="player-grid">
        <RouterLink
          v-for="player in filteredPlayers"
          :key="player.id"
          class="player-card"
          :to="`/players/${player.id}`"
          :aria-label="`查看 ${player.name} 的详情`"
        >
          <div class="card-top">
            <span class="avatar" aria-hidden="true">{{ player.name[0] }}</span>
            <span class="elo-badge" v-if="player.latest_elo"><strong class="numeric">{{ player.latest_elo }}</strong><span>ELO</span></span>
          </div>
          <h2>{{ player.name }}</h2>
          <p :class="{ muted: !player.latest_rank }">{{ player.latest_rank || '暂无段位' }}</p>
          <div class="card-foot"><span class="numeric">{{ player.total_games }} 局对局</span><span>查看详情 →</span></div>
        </RouterLink>
      </div>

      <div v-else class="empty-filter">
        <h2>没有符合条件的棋手</h2>
        <p>试试清空搜索或放宽段位、ELO 筛选条件。</p>
        <button class="button button-secondary" type="button" @click="resetFilters">清空筛选</button>
      </div>
    </Panel>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink, useRouter } from 'vue-router'
import { fetchPlayers } from '../api'
import type { PlayerListItem } from '../types'
import Panel from '../components/Panel.vue'
import StateBlock from '../components/StateBlock.vue'

type SortKey = 'games-desc' | 'elo-desc' | 'elo-asc' | 'name-asc' | 'rank-asc' | 'newest'
type RankFilter = 'all' | 'professional' | 'amateur' | 'kyu' | 'none'
type EloFilter = 'all' | 'under-500' | '500-999' | '1000-1999' | '2000-plus' | 'none'

const router = useRouter()
const players = ref<PlayerListItem[]>([])
const loading = ref(true)
const error = ref('')
const search = ref('')
const sortKey = ref<SortKey>('games-desc')
const rankFilter = ref<RankFilter>('all')
const eloFilter = ref<EloFilter>('all')
const viewMode = ref<'table' | 'cards'>('table')

const filteredPlayers = computed(() => {
  const query = search.value.trim().toLocaleLowerCase()
  const result = players.value.filter((player) => {
    if (query && !player.name.toLocaleLowerCase().includes(query)) return false
    if (!matchesRank(player, rankFilter.value)) return false
    return matchesElo(player.latest_elo, eloFilter.value)
  })
  return result.sort((a, b) => comparePlayers(a, b, sortKey.value) || a.id - b.id)
})

async function loadPlayers() {
  loading.value = true
  error.value = ''
  try {
    players.value = await fetchPlayers()
  } catch (reason) {
    players.value = []
    error.value = reason instanceof Error ? reason.message : '无法连接 KaTrain API'
  } finally {
    loading.value = false
  }
}

function matchesRank(player: PlayerListItem, filter: RankFilter) {
  const rank = player.latest_rank || ''
  if (filter === 'all') return true
  if (filter === 'none') return !rank
  if (filter === 'professional') return rank.includes('职业')
  if (filter === 'amateur') return rank.includes('业余')
  return rank.includes('级位')
}

function matchesElo(elo: number | null, filter: EloFilter) {
  if (filter === 'all') return true
  if (filter === 'none') return !elo
  if (!elo) return false
  if (filter === 'under-500') return elo < 500
  if (filter === '500-999') return elo >= 500 && elo < 1000
  if (filter === '1000-1999') return elo >= 1000 && elo < 2000
  return elo >= 2000
}

function comparePlayers(a: PlayerListItem, b: PlayerListItem, key: SortKey) {
  if (key === 'games-desc') return b.total_games - a.total_games
  if (key === 'elo-desc') return (b.latest_elo || 0) - (a.latest_elo || 0)
  if (key === 'elo-asc') return (a.latest_elo || 0) - (b.latest_elo || 0)
  if (key === 'name-asc') return a.name.localeCompare(b.name, 'zh-CN')
  if (key === 'rank-asc') return (a.latest_rank || '暂无段位').localeCompare(b.latest_rank || '暂无段位', 'zh-CN')
  return b.created_at.localeCompare(a.created_at)
}

function formatDate(value: string) {
  return value ? value.slice(0, 10) : '-'
}

function resetFilters() {
  search.value = ''
  rankFilter.value = 'all'
  eloFilter.value = 'all'
}

function openPlayer(id: number) {
  router.push(`/players/${id}`)
}

onMounted(loadPlayers)
</script>

<style scoped>
.players-page { min-width: 0; }
.toolbar { display: flex; align-items: center; flex-wrap: wrap; gap: var(--space-3); margin-bottom: var(--space-4); }
.search-field { display: flex; min-width: 220px; flex: 1; align-items: center; gap: var(--space-2); padding: 0 var(--space-3); background: var(--color-surface-subtle); border: var(--border-width) solid var(--color-border); border-radius: var(--radius-md); }
.search-field:focus-within { border-color: var(--color-accent); }
.search-field svg { width: 16px; height: 16px; fill: none; stroke: var(--color-text-tertiary); stroke-width: 1.7; stroke-linecap: round; }
.search-field input { width: 100%; min-height: 40px; border: 0; background: transparent; color: var(--color-text); outline: none; }
.search-field button { border: 0; background: transparent; color: var(--color-text-secondary); font-size: var(--text-lg); cursor: pointer; }
.select-field { display: flex; align-items: center; gap: var(--space-2); color: var(--color-text-secondary); font-size: var(--text-xs); white-space: nowrap; }
.select-field select { min-height: 40px; padding: 0 var(--space-3); background: var(--color-surface); border: var(--border-width) solid var(--color-border); border-radius: var(--radius-md); color: var(--color-text); }
.view-toggle { display: inline-flex; gap: 2px; padding: 3px; background: var(--color-surface-hover); border-radius: var(--radius-md); }
.view-toggle button { min-height: 32px; padding: 0 var(--space-3); border: 0; border-radius: var(--radius-sm); background: transparent; color: var(--color-text-secondary); font-size: var(--text-xs); cursor: pointer; }
.view-toggle button.active { background: var(--color-surface); box-shadow: 0 1px 3px rgba(38,40,38,0.1); color: var(--color-accent); font-weight: 600; }
.table-wrap { max-height: 620px; overflow: auto; }
table { width: 100%; min-width: 760px; border-collapse: separate; border-spacing: 0; font-size: var(--text-sm); }
th { position: sticky; top: 0; z-index: 2; padding: var(--space-3); background: var(--color-surface-subtle); color: var(--color-text-secondary); font-weight: 500; text-align: left; white-space: nowrap; }
td { padding: var(--space-3); border-top: var(--border-width) solid var(--color-border); white-space: nowrap; }
tbody tr { cursor: pointer; }
tbody tr:hover { background: var(--color-surface-subtle); }
.player-cell { position: sticky; left: 0; z-index: 1; background: var(--color-surface); }
tbody tr:hover .player-cell { background: var(--color-surface-subtle); }
.player-link { display: inline-flex; align-items: center; gap: var(--space-3); }
.avatar { display: grid; width: 36px; height: 36px; flex: 0 0 36px; place-items: center; background: var(--color-accent-soft); border-radius: var(--radius-md); color: var(--color-accent); font-weight: 650; }
.player-name { font-weight: 600; }
.elo-badge { display: inline-flex; align-items: baseline; gap: 4px; padding: 3px 8px; background: var(--color-success-soft); border-radius: var(--radius-sm); color: var(--color-success); font-weight: 650; }
.elo-badge span { font-size: 10px; }
.muted { color: var(--color-text-secondary); }
.action-cell { color: var(--color-accent); text-align: right; }
.player-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: var(--space-4); }
.player-card { display: flex; min-width: 0; min-height: 210px; flex-direction: column; padding: var(--space-5); background: var(--color-surface); border: var(--border-width) solid var(--color-border); border-radius: var(--radius-lg); transition: border-color 0.15s ease, box-shadow 0.15s ease; }
.player-card:hover { border-color: var(--color-border-strong); box-shadow: 0 8px 22px rgba(38,40,38,0.06); }
.card-top { display: flex; align-items: flex-start; justify-content: space-between; gap: var(--space-3); }
.player-card h2 { margin: var(--space-4) 0 0; font-size: var(--text-md); }
.player-card p { margin: 2px 0 0; color: var(--color-text-secondary); font-size: var(--text-sm); }
.card-foot { display: flex; justify-content: space-between; gap: var(--space-3); margin-top: auto; padding-top: var(--space-4); color: var(--color-text-secondary); font-size: var(--text-xs); }
.card-foot span:last-child { color: var(--color-accent); font-weight: 600; }
.empty-filter { display: flex; min-height: 260px; align-items: center; justify-content: center; flex-direction: column; text-align: center; }
.empty-filter h2 { margin: 0; font-size: var(--text-md); }
.empty-filter p { margin: var(--space-2) 0 var(--space-4); color: var(--color-text-secondary); font-size: var(--text-sm); }
@media (max-width: 720px) {
  .toolbar { align-items: stretch; flex-direction: column; }
  .search-field { min-width: 0; flex-basis: auto; }
  .select-field { justify-content: space-between; }
  .select-field select { flex: 1; }
  .player-grid { grid-template-columns: 1fr; }
}
</style>
