<template>
  <div class="players-page">
    <div class="page-header">
      <h2>棋手库</h2>
      <span class="count" v-if="players.length">{{ players.length }} 位棋手</span>
    </div>

    <div class="grid" v-if="players.length">
      <div
        class="player-card"
        v-for="p in players"
        :key="p.id"
        @click="$router.push(`/players/${p.id}`)"
      >
        <div class="card-top">
          <div class="avatar">
            <span class="avatar-text">{{ p.name[0] }}</span>
          </div>
          <div class="elo-badge" v-if="p.latest_elo">
            <span class="elo-num">{{ p.latest_elo }}</span>
            <span class="elo-label">ELO</span>
          </div>
        </div>
        <div class="card-body">
          <div class="name">{{ p.name }}</div>
          <div class="rank" v-if="p.latest_rank">{{ p.latest_rank }}</div>
          <div class="rank muted" v-else>暂无段位</div>
        </div>
        <div class="card-foot">
          <span class="stat">🏆 {{ p.total_games }} 局</span>
        </div>
      </div>
    </div>

    <div class="empty" v-else>
      <p>还没有保存棋手信息。</p>
      <p class="hint">在仪表盘加载棋谱后，打开左上角菜单 → 保存棋手信息。</p>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { fetchPlayers } from '../api'

const players = ref<any[]>([])

onMounted(async () => {
  try {
    players.value = await fetchPlayers()
  } catch {}
})
</script>

<style scoped>
.players-page { width: 100%; }
.page-header {
  display: flex;
  align-items: baseline;
  gap: 14px;
  margin-bottom: 28px;
}
.page-header h2 {
  font-size: 22px;
  font-weight: 700;
  color: #e5e7eb;
}
.count { font-size: 14px; color: #6b7280; }

.grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
  gap: 18px;
}

.player-card {
  background: linear-gradient(145deg, rgba(255,255,255,0.04), rgba(255,255,255,0.01));
  border: 1px solid rgba(255,255,255,0.06);
  border-radius: 16px;
  padding: 20px;
  cursor: pointer;
  transition: all 0.2s;
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.player-card:hover {
  background: linear-gradient(145deg, rgba(96,165,250,0.08), rgba(96,165,250,0.02));
  border-color: rgba(96,165,250,0.25);
  transform: translateY(-2px);
  box-shadow: 0 8px 24px rgba(0,0,0,0.3);
}

.card-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
}

.avatar {
  width: 52px; height: 52px;
  border-radius: 16px;
  background: linear-gradient(135deg, #3b82f6, #8b5cf6);
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 4px 12px rgba(59,130,246,0.25);
}
.avatar-text {
  font-size: 22px;
  font-weight: 700;
  color: #fff;
  text-shadow: 0 1px 2px rgba(0,0,0,0.2);
}

.elo-badge {
  display: flex;
  flex-direction: column;
  align-items: center;
  background: rgba(52,211,153,0.1);
  border: 1px solid rgba(52,211,153,0.2);
  border-radius: 10px;
  padding: 6px 10px;
}
.elo-num {
  font-size: 18px;
  font-weight: 700;
  color: #34d399;
}
.elo-label {
  font-size: 10px;
  color: #34d399;
  opacity: 0.7;
  text-transform: uppercase;
}

.card-body { flex: 1; }
.name {
  font-size: 16px;
  font-weight: 600;
  color: #e5e7eb;
  margin-bottom: 4px;
}
.rank {
  font-size: 14px;
  color: #f59e0b;
  font-weight: 600;
}
.rank.muted { color: #6b7280; font-weight: 400; font-size: 13px; }

.card-foot {
  padding-top: 4px;
  border-top: 1px solid rgba(255,255,255,0.04);
}
.stat {
  font-size: 12px;
  color: #6b7280;
}

.empty {
  text-align: center;
  padding: 100px 0;
  color: #6b7280;
  font-size: 15px;
}
.hint {
  margin-top: 8px;
  font-size: 13px;
  color: #4b5563;
}
</style>
