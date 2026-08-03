<template>
  <div class="app">
    <!-- 左上角固定悬浮菜单 -->
    <div class="floating-menu">
      <button
        class="menu-trigger"
        @click.stop="menuOpen = !menuOpen"
        @mouseenter="openMenu"
      >☰</button>
      <nav
        class="menu-dropdown"
        v-show="menuOpen"
        @mouseenter="cancelClose"
        @mouseleave="delayClose"
      >
        <router-link to="/" class="menu-item" active-class="active" @click="menuOpen = false">
          <span class="icon">📊</span> 仪表盘
        </router-link>
        <router-link to="/players" class="menu-item" active-class="active" @click="menuOpen = false">
          <span class="icon">👥</span> 棋手库
        </router-link>
        <div class="divider" v-if="isDashboard"></div>
        <button
          v-if="isDashboard"
          class="menu-save"
          @click="savePlayers(); menuOpen = false"
          :disabled="saving || !nodes.length"
        >
          {{ saving ? '保存中...' : '💾 保存棋手信息' }}
        </button>
      </nav>
    </div>

    <div class="save-msg" v-if="saveMsg">{{ saveMsg }}</div>

    <router-view
      :meta="meta"
      :nodes="nodes"
      :rank="rank"
      :current-depth="currentDepth"
      :loading="loading"
      :error="error"
      :player-filter="playerFilter"
      @navigate="handleNavigate"
      @toggle-filter="toggleFilter"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRoute } from 'vue-router'
import { fetchAll, navigateTo, savePlayers as apiSavePlayers } from './api'
import type { GameNode, GameMeta, RankInfo } from './types'

const route = useRoute()
const isDashboard = computed(() => route.path === '/')

const meta = ref<GameMeta | null>(null)
const nodes = ref<GameNode[]>([])
const rank = ref<RankInfo | null>(null)
const currentDepth = ref(0)
const loading = ref(true)
const error = ref('')
const playerFilter = ref<'all' | 'B' | 'W'>('all')
const saving = ref(false)
const saveMsg = ref('')
const menuOpen = ref(false)

let timer: ReturnType<typeof setInterval> | null = null
let closeTimer: ReturnType<typeof setTimeout> | null = null

function openMenu() {
  if (closeTimer) { clearTimeout(closeTimer); closeTimer = null }
  menuOpen.value = true
}
function delayClose() {
  closeTimer = setTimeout(() => { menuOpen.value = false }, 200)
}
function cancelClose() {
  if (closeTimer) { clearTimeout(closeTimer); closeTimer = null }
}

function toggleFilter(player: 'B' | 'W') {
  playerFilter.value = playerFilter.value === player ? 'all' : player
}

async function refresh() {
  try {
    const data = await fetchAll()
    meta.value = data.meta
    nodes.value = data.nodes
    rank.value = data.rank
    currentDepth.value = data.currentDepth
    loading.value = false
    error.value = ''
  } catch (e: any) {
    error.value = '无法连接 KaTrain API'
    loading.value = false
  }
}

async function handleNavigate(depth: number) {
  await navigateTo(depth)
  currentDepth.value = depth
}

async function savePlayers() {
  saving.value = true
  try {
    const res = await apiSavePlayers()
    if (res.ok) {
      saveMsg.value = `已保存: ${res.saved.join(', ')}`
    } else {
      saveMsg.value = '保存失败'
    }
  } catch {
    saveMsg.value = '保存失败'
  }
  saving.value = false
  setTimeout(() => { saveMsg.value = '' }, 3000)
}

onMounted(() => {
  refresh()
  timer = setInterval(refresh, 2000)
})

onUnmounted(() => {
  if (timer) clearInterval(timer)
})
</script>

<style>
* { margin: 0; padding: 0; box-sizing: border-box; }
body {
  background: #0f1923;
  color: #e0e0e0;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
}
.app {
  max-width: 1200px;
  margin: 0 auto;
  padding: 20px;
}

/* 左上角固定悬浮菜单 */
.floating-menu {
  position: fixed;
  top: 12px;
  left: 12px;
  z-index: 1000;
}
.menu-trigger {
  width: 38px; height: 38px;
  background: rgba(17,24,39,0.9);
  border: 1px solid rgba(255,255,255,0.12);
  color: #d1d5db;
  font-size: 20px;
  border-radius: 10px;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all 0.15s;
  backdrop-filter: blur(8px);
}
.menu-trigger:hover { background: rgba(255,255,255,0.1); color: #fff; border-color: rgba(96,165,250,0.4); }
.menu-dropdown {
  position: absolute;
  top: 44px;
  left: 0;
  background: rgba(17,24,39,0.97);
  border: 1px solid rgba(255,255,255,0.1);
  border-radius: 12px;
  padding: 6px;
  min-width: 180px;
  backdrop-filter: blur(16px);
  box-shadow: 0 8px 32px rgba(0,0,0,0.5);
}
.menu-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 14px;
  border-radius: 8px;
  text-decoration: none;
  color: #d1d5db;
  font-size: 14px;
  font-weight: 500;
  transition: all 0.1s;
}
.menu-item:hover { background: rgba(255,255,255,0.06); color: #fff; }
.menu-item.active { background: rgba(96,165,250,0.15); color: #60a5fa; }
.icon { font-size: 16px; }
.divider {
  height: 1px;
  margin: 4px 10px;
  background: rgba(255,255,255,0.08);
}
.menu-save {
  width: 100%;
  background: transparent;
  border: none;
  color: #34d399;
  font-size: 13px;
  font-weight: 500;
  padding: 10px 14px;
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.1s;
  text-align: left;
}
.menu-save:hover { background: rgba(52,211,153,0.1); }
.menu-save:disabled { opacity: 0.4; cursor: not-allowed; }

.save-msg {
  text-align: center;
  font-size: 13px;
  color: #34d399;
  margin-bottom: 16px;
  padding: 4px 0;
}
</style>
