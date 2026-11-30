import { createRouter, createWebHashHistory } from 'vue-router'

const router = createRouter({
  history: createWebHashHistory(),
  routes: [
    {
      path: '/',
      redirect: '/review',
    },
    {
      path: '/review',
      name: 'review-live',
      component: () => import('./views/Review.vue'),
    },
    {
      path: '/review/:depth',
      name: 'review',
      component: () => import('./views/Review.vue'),
    },
    {
      path: '/analysis',
      name: 'analysis',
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
    {
      path: '/players/:id/games/:recordId',
      name: 'historical-review',
      component: () => import('./views/HistoricalReview.vue'),
    },
    {
      path: '/settings',
      name: 'settings',
      component: () => import('./views/Settings.vue'),
    },
  ],
})

export default router
