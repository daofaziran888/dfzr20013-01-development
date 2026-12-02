import { createRouter, createWebHistory } from 'vue-router'

import Overview from '@/views/Overview.vue'
import RelayBoardView from '@/views/RelayBoardView.vue'
import WorkbenchView from '@/views/WorkbenchView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'overview', component: Overview },
    { path: '/shot_relay', name: 'shot_relay', component: RelayBoardView },
    { path: '/:moduleKey', name: 'module', component: WorkbenchView, props: true },
  ],
})

export default router
