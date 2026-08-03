import { createRouter, createWebHashHistory } from 'vue-router'

const router = createRouter({
  history: createWebHashHistory(),
  routes: [
    {
      path: '/',
      name: 'dashboard',
      component: () => import('./views/Dashboard.vue'),
    },
    {
      path: '/players',
      name: 'players',
      component: () => import('./views/Players.vue'),
    },
    {
      path: '/players/:id',
      name: 'player-detail',
      component: () => import('./views/PlayerDetail.vue'),
    },
  ],
})

export default router
