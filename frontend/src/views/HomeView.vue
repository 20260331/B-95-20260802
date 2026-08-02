<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useSubjectStore } from '@/stores/subject'
import SubjectCard from '@/components/SubjectCard.vue'
import CreateSubjectModal from '@/components/CreateSubjectModal.vue'

const router = useRouter()
const authStore = useAuthStore()
const subjectStore = useSubjectStore()

const showCreateModal = ref(false)

onMounted(() => {
  subjectStore.fetchSubjects()
})

function handleLogout() {
  authStore.logout()
  router.push('/login')
}

function handleSubjectClick(id: number) {
  router.push(`/subjects/${id}`)
}

function handlePractice(id: number) {
  router.push(`/practice/${id}`)
}

function handleStats() {
  router.push('/stats')
}
</script>

<template>
  <div class="min-h-screen bg-[var(--bg-secondary)]">
    <!-- Header -->
    <header class="bg-white border-b border-[var(--border-color)] sticky top-0 z-10">
      <div class="max-w-6xl mx-auto px-4 h-16 flex items-center justify-between">
        <div class="flex items-center gap-3">
          <div class="w-10 h-10 rounded-xl bg-[var(--accent-color)]/10 flex items-center justify-center">
            <svg class="w-5 h-5 text-[var(--accent-color)]" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253" />
            </svg>
          </div>
          <span class="text-lg font-semibold text-[var(--text-primary)]">题库练习</span>
        </div>

        <div class="flex items-center gap-3">
          <button
            @click="handleStats"
            class="px-4 py-2 text-sm text-[var(--text-secondary)] hover:text-[var(--text-primary)] hover:bg-[var(--bg-secondary)] rounded-lg transition-all"
          >
            <span class="flex items-center gap-2">
              <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" />
              </svg>
              统计
            </span>
          </button>
          <div class="h-5 w-px bg-[var(--border-color)]"></div>
          <span class="text-sm text-[var(--text-secondary)]">{{ authStore.user?.username }}</span>
          <button
            @click="handleLogout"
            class="px-3 py-1.5 text-sm text-[var(--error-color)] hover:bg-red-50 rounded-lg transition-all"
          >
            退出
          </button>
        </div>
      </div>
    </header>

    <!-- Main -->
    <main class="max-w-6xl mx-auto px-4 py-8">
      <!-- Title & Actions -->
      <div class="flex items-center justify-between mb-8">
        <div>
          <h1 class="text-2xl font-semibold text-[var(--text-primary)]">我的科目</h1>
          <p class="text-[var(--text-secondary)] mt-1">选择要练习的科目开始答题</p>
        </div>
        <button
          @click="showCreateModal = true"
          class="px-4 py-2.5 bg-[var(--accent-color)] text-white text-sm font-medium rounded-xl hover:bg-[var(--accent-hover)] transition-all flex items-center gap-2"
        >
          <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4" />
          </svg>
          添加科目
        </button>
      </div>

      <!-- Loading -->
      <div v-if="subjectStore.loading" class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        <div v-for="i in 3" :key="i" class="bg-white rounded-2xl p-6 animate-pulse">
          <div class="w-12 h-12 bg-[var(--bg-secondary)] rounded-xl mb-4"></div>
          <div class="h-5 bg-[var(--bg-secondary)] rounded w-1/3 mb-2"></div>
          <div class="h-4 bg-[var(--bg-secondary)] rounded w-2/3"></div>
        </div>
      </div>

      <!-- Empty State -->
      <div v-else-if="subjectStore.subjects.length === 0" class="text-center py-16">
        <div class="w-20 h-20 mx-auto mb-6 rounded-2xl bg-[var(--bg-tertiary)] flex items-center justify-center">
          <svg class="w-10 h-10 text-[var(--text-tertiary)]" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 012-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2M7 7h10" />
          </svg>
        </div>
        <h3 class="text-lg font-medium text-[var(--text-primary)] mb-2">还没有科目</h3>
        <p class="text-[var(--text-secondary)] mb-6">点击上方按钮添加你的第一个科目</p>
        <button
          @click="showCreateModal = true"
          class="px-6 py-2.5 bg-[var(--accent-color)] text-white text-sm font-medium rounded-xl hover:bg-[var(--accent-hover)] transition-all"
        >
          添加科目
        </button>
      </div>

      <!-- Subject Grid -->
      <div v-else class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        <SubjectCard
          v-for="subject in subjectStore.subjects"
          :key="subject.id"
          :subject="subject"
          @click="handleSubjectClick(subject.id)"
          @practice="handlePractice(subject.id)"
        />
      </div>
    </main>

    <!-- Create Modal -->
    <CreateSubjectModal
      v-model:open="showCreateModal"
      @created="subjectStore.fetchSubjects()"
    />
  </div>
</template>
