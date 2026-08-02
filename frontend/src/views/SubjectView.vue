<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api } from '@/api'
import type { Subject, Question } from '@/types'

const route = useRoute()
const router = useRouter()

const subject = ref<Subject | null>(null)
const questions = ref<Question[]>([])
const loading = ref(true)

const subjectId = computed(() => Number(route.params.id))

onMounted(async () => {
  try {
    const [subjectRes, questionsRes] = await Promise.all([
      api.get(`/api/subjects/${subjectId.value}`),
      api.get(`/api/questions?subject_id=${subjectId.value}`)
    ])
    subject.value = subjectRes.data
    questions.value = questionsRes.data
  } finally {
    loading.value = false
  }
})

function goBack() {
  router.push('/')
}

function addQuestion() {
  router.push(`/subjects/${subjectId.value}/questions/new`)
}

function editQuestion(id: number) {
  router.push(`/subjects/${subjectId.value}/questions/${id}/edit`)
}

async function deleteQuestion(id: number) {
  if (!confirm('确定删除这道题目吗？')) return
  await api.delete(`/api/questions/${id}`)
  questions.value = questions.value.filter(q => q.id !== id)
}

function startPractice() {
  router.push(`/practice/${subjectId.value}`)
}

function getTypeLabel(type: string) {
  const labels: Record<string, string> = {
    single: '单选题',
    multiple: '多选题',
    boolean: '判断题',
    fill: '填空题',
    essay: '简答题'
  }
  return labels[type] || type
}
</script>

<template>
  <div class="min-h-screen bg-[var(--bg-secondary)]">
    <!-- Header -->
    <header class="bg-white border-b border-[var(--border-color)] sticky top-0 z-10">
      <div class="max-w-4xl mx-auto px-4 h-16 flex items-center gap-4">
        <button
          @click="goBack"
          class="w-10 h-10 rounded-xl hover:bg-[var(--bg-secondary)] flex items-center justify-center transition-all"
        >
          <svg class="w-5 h-5 text-[var(--text-secondary)]" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 19l-7-7 7-7" />
          </svg>
        </button>
        <div class="flex-1">
          <h1 class="text-lg font-semibold text-[var(--text-primary)]">{{ subject?.name || '加载中...' }}</h1>
          <p class="text-sm text-[var(--text-secondary)]">{{ questions.length }} 道题目</p>
        </div>
        <button
          v-if="questions.length > 0"
          @click="startPractice"
          class="px-4 py-2 bg-[var(--accent-color)] text-white text-sm font-medium rounded-xl hover:bg-[var(--accent-hover)] transition-all"
        >
          开始练习
        </button>
      </div>
    </header>

    <!-- Main -->
    <main class="max-w-4xl mx-auto px-4 py-8">
      <!-- Loading -->
      <div v-if="loading" class="space-y-4">
        <div v-for="i in 3" :key="i" class="bg-white rounded-xl p-6 animate-pulse">
          <div class="h-4 bg-[var(--bg-secondary)] rounded w-1/4 mb-3"></div>
          <div class="h-5 bg-[var(--bg-secondary)] rounded w-3/4"></div>
        </div>
      </div>

      <!-- Empty State -->
      <div v-else-if="questions.length === 0" class="text-center py-16">
        <div class="w-20 h-20 mx-auto mb-6 rounded-2xl bg-[var(--bg-tertiary)] flex items-center justify-center">
          <svg class="w-10 h-10 text-[var(--text-tertiary)]" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8.228 9c.549-1.165 2.03-2 3.772-2 2.21 0 4 1.343 4 3 0 1.4-1.278 2.575-3.006 2.907-.542.104-.994.54-.994 1.093m0 3h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
          </svg>
        </div>
        <h3 class="text-lg font-medium text-[var(--text-primary)] mb-2">还没有题目</h3>
        <p class="text-[var(--text-secondary)] mb-6">添加一些题目开始练习吧</p>
        <button
          @click="addQuestion"
          class="px-6 py-2.5 bg-[var(--accent-color)] text-white text-sm font-medium rounded-xl hover:bg-[var(--accent-hover)] transition-all"
        >
          添加题目
        </button>
      </div>

      <!-- Question List -->
      <div v-else class="space-y-4">
        <!-- Add Button -->
        <button
          @click="addQuestion"
          class="w-full p-4 border-2 border-dashed border-[var(--border-color)] rounded-xl text-[var(--text-secondary)] hover:border-[var(--accent-color)] hover:text-[var(--accent-color)] hover:bg-[var(--accent-color)]/5 transition-all flex items-center justify-center gap-2"
        >
          <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4" />
          </svg>
          添加题目
        </button>

        <!-- Questions -->
        <div
          v-for="(question, index) in questions"
          :key="question.id"
          class="bg-white rounded-xl border border-[var(--border-color)] p-6 hover:shadow-sm transition-all"
        >
          <div class="flex items-start justify-between gap-4">
            <div class="flex-1">
              <div class="flex items-center gap-2 mb-2">
                <span class="text-sm font-medium text-[var(--text-tertiary)]">{{ index + 1 }}.</span>
                <span class="px-2 py-0.5 text-xs rounded-full bg-[var(--bg-secondary)] text-[var(--text-secondary)]">
                  {{ getTypeLabel(question.type) }}
                </span>
              </div>
              <p class="text-[var(--text-primary)] line-clamp-2">{{ question.content }}</p>
            </div>
            <div class="flex items-center gap-2">
              <button
                @click="editQuestion(question.id)"
                class="w-8 h-8 rounded-lg hover:bg-[var(--bg-secondary)] flex items-center justify-center transition-all"
              >
                <svg class="w-4 h-4 text-[var(--text-secondary)]" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
                </svg>
              </button>
              <button
                @click="deleteQuestion(question.id)"
                class="w-8 h-8 rounded-lg hover:bg-red-50 flex items-center justify-center transition-all"
              >
                <svg class="w-4 h-4 text-[var(--error-color)]" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                </svg>
              </button>
            </div>
          </div>
        </div>
      </div>
    </main>
  </div>
</template>
