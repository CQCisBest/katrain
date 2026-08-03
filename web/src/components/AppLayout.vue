<template>
  <div class="app-layout">
    <!-- 侧边栏触发区 -->
    <div
      class="sidebar-trigger"
      @mouseenter="sidebarOpen = true"
      @mouseleave="sidebarOpen = false"
    ></div>

    <!-- 侧边栏 -->
    <aside class="sidebar" :class="{ open: sidebarOpen }"
      @mouseenter="sidebarOpen = true"
      @mouseleave="sidebarOpen = false"
    >
      <div class="sidebar-inner">
        <div class="logo">
          <span class="logo-icon">♟</span>
          <span class="logo-text" v-show="sidebarOpen">GoReview</span>
        </div>

        <nav class="menu">
          <router-link to="/" class="menu-item" active-class="active">
            <span class="icon">📊</span>
            <span class="label" v-show="sidebarOpen">仪表盘</span>
          </router-link>
          <router-link to="/players" class="menu-item" active-class="active">
            <span class="icon">👥</span>
            <span class="label" v-show="sidebarOpen">棋手库</span>
          </router-link>
        </nav>

        <div class="sidebar-footer" v-show="sidebarOpen">
          <button class="save-btn" @click="$emit('save')" :disabled="saving">
            {{ saving ? '...' : '💾 保存棋手' }}
          </button>
        </div>
      </div>
    </aside>

    <!-- 主内容区 -->
    <main class="main-content">
      <div class="save-msg" v-if="saveMsg">{{ saveMsg }}</div>
      <router-view
        :meta="meta"
        :nodes="nodes"
        :rank="rank"
        :current-depth="currentDepth"
        :loading="loading"
        :error="error"
        :player-filter="playerFilter"
        @navigate="(d: number) => $emit('navigate', d)"
        @toggle-filter="(p: string) => $emit('toggleFilter', p)"
      />
    </main>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import type { GameNode, GameMeta, RankInfo } from '../types'

defineProps<{
  meta: GameMeta | null
  nodes: GameNode[]
  rank: RankInfo | null
  currentDepth: number
  loading: boolean
  error: string
  playerFilter: 'all' | 'B' | 'W'
  saving: boolean
  saveMsg: string
}>()

defineEmits<{
  navigate: [depth: number]
  toggleFilter: [player: string]
  save: []
}>()

const sidebarOpen = ref(false)
</script>

<style scoped>
.app-layout {
  display: flex;
  min-height: 100vh;
  position: relative;
}

/* 左上角触发区 */
.sidebar-trigger {
  position: fixed;
  top: 0;
  left: 0;
  width: 16px;
  height: 100vh;
  z-index: 90;
}

/* 侧边栏 */
.sidebar {
  position: fixed;
  top: 0;
  left: 0;
  height: 100vh;
  z-index: 100;
  width: 56px;
  background: linear-gradient(180deg, rgba(15,25,35,0.98) 0%, rgba(17,24,39,0.98) 100%);
  border-right: 1px solid rgba(255,255,255,0.06);
  backdrop-filter: blur(20px);
  transition: width 0.25s cubic-bezier(0.4, 0, 0.2, 1);
  overflow: hidden;
  display: flex;
  flex-direction: column;
}
.sidebar.open { width: 200px; }

.sidebar-inner {
  display: flex;
  flex-direction: column;
  height: 100%;
  padding: 16px 0;
}

.logo {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 16px;
  margin-bottom: 28px;
}
.logo-icon {
  font-size: 22px;
  flex-shrink: 0;
}
.logo-text {
  font-size: 18px;
  font-weight: 700;
  white-space: nowrap;
  background: linear-gradient(135deg, #60a5fa, #a78bfa);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
}

.menu {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 0 8px;
}
.menu-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 14px;
  border-radius: 10px;
  text-decoration: none;
  color: #9ca3af;
  font-size: 14px;
  font-weight: 500;
  transition: all 0.15s;
  white-space: nowrap;
}
.menu-item:hover {
  background: rgba(255,255,255,0.06);
  color: #e5e7eb;
}
.menu-item.active {
  background: rgba(96,165,250,0.12);
  color: #60a5fa;
}
.icon {
  font-size: 18px;
  flex-shrink: 0;
  width: 24px;
  text-align: center;
}
.label {
  overflow: hidden;
}

.sidebar-footer {
  padding: 0 14px 10px;
}
.save-btn {
  width: 100%;
  background: rgba(52,211,153,0.1);
  border: 1px solid rgba(52,211,153,0.3);
  color: #34d399;
  padding: 8px 12px;
  border-radius: 10px;
  font-size: 13px;
  cursor: pointer;
  transition: all 0.15s;
  white-space: nowrap;
}
.save-btn:hover { background: rgba(52,211,153,0.2); }
.save-btn:disabled { opacity: 0.4; cursor: not-allowed; }

.main-content {
  flex: 1;
  margin-left: 56px;
  padding: 24px 28px;
  max-width: 1160px;
  transition: margin-left 0.25s cubic-bezier(0.4, 0, 0.2, 1);
}
.sidebar.open ~ .main-content {
  margin-left: 200px;
}

.save-msg {
  text-align: center;
  font-size: 13px;
  color: #34d399;
  margin-bottom: 16px;
  padding: 6px 0;
}
</style>
