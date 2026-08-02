import { createRouter, createWebHistory } from 'vue-router'
import type { RouteRecordRaw } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const routes: RouteRecordRaw[] = [
  {
    path: '/login',
    name: 'Login',
    component: () => import('@/views/LoginView.vue'),
    meta: { requiresAuth: false }
  },
  {
    path: '/',
    name: 'Home',
    component: () => import('@/views/HomeView.vue'),
    meta: { requiresAuth: true }
  },
  {
    path: '/subjects/:id',
    name: 'Subject',
    component: () => import('@/views/SubjectView.vue'),
    meta: { requiresAuth: true }
  },
  {
    path: '/subjects/:subjectId/questions/new',
    name: 'NewQuestion',
    component: () => import('@/views/QuestionFormView.vue'),
    meta: { requiresAuth: true }
  },
  {
    path: '/subjects/:subjectId/questions/:id/edit',
    name: 'EditQuestion',
    component: () => import('@/views/QuestionFormView.vue'),
    meta: { requiresAuth: true }
  },
  {
    path: '/practice/:subjectId',
    name: 'Practice',
    component: () => import('@/views/PracticeView.vue'),
    meta: { requiresAuth: true }
  },
  {
    path: '/practice/:subjectId/result',
    name: 'PracticeResult',
    component: () => import('@/views/PracticeResultView.vue'),
    meta: { requiresAuth: true }
  },
  {
    path: '/stats',
    name: 'Stats',
    component: () => import('@/views/StatsView.vue'),
    meta: { requiresAuth: true }
  }
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

router.beforeEach((to, _from, next) => {
  const authStore = useAuthStore()
  
  if (to.meta.requiresAuth && !authStore.isAuthenticated) {
    next({ name: 'Login' })
  } else if (to.name === 'Login' && authStore.isAuthenticated) {
    next({ name: 'Home' })
  } else {
    next()
  }
})

export default router
