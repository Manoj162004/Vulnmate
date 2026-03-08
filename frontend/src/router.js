import { createRouter, createWebHashHistory } from 'vue-router'

const routes = [
  {
    path: '/',
    component: () => import('./views/Dashboard.vue'),
    meta: { title: 'Dashboard' },
  },
  {
    path: '/terminal',
    component: () => import('./views/TerminalView.vue'),
    meta: { title: 'Terminal' },
  },
  {
    path: '/proxy',
    component: () => import('./views/ProxyView.vue'),
    meta: { title: 'Proxy' },
  },
  {
    path: '/repeater',
    component: () => import('./views/RepeaterView.vue'),
    meta: { title: 'Repeater' },
  },
  {
    path: '/agents',
    component: () => import('./views/AgentsView.vue'),
    meta: { title: 'AI Agents' },
  },
  {
    path: '/findings',
    component: () => import('./views/FindingsView.vue'),
    meta: { title: 'Findings' },
  },
]

const router = createRouter({
  history: createWebHashHistory(),
  routes,
})

router.afterEach((to) => {
  document.title = `${to.meta.title || 'VulnMate'} — VulnMate`
})

export default router
