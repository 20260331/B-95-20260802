<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { usePracticeStore } from '@/stores/practice'
import type { PracticeAnswer } from '@/types'
import QuestionRenderer from '@/components/QuestionRenderer.vue'

const route = useRoute()
const router = useRouter()
const practiceStore = usePracticeStore()

const subjectId = computed(() => Number(route.params.subjectId))

const loading = ref(true)
const showAnswers = ref(false)
const result = ref<{
  correct_count: number
  total_count: number
  details: PracticeAnswer[]
} | null>(null)

const accuracy = computed(() => {
  if (!result.value || result.value.total_count === 0) return 0
  return Math.round((result.value.correct_count / result.value.total_count) * 100)
})

const accuracyColor = computed(() => {
  if (accuracy.value >= 80) return 'var(--success-color)'
  if (accuracy.value >= 60) return 'var(--warning-color)'
  return 'var(--error-color)'
})

onMounted(async () => {
  try {
    result.value = await practiceStore.submitPractice()
  } finally {
    loading.value = false
  }
})

function toggleAnswers() {
  showAnswers.value = !showAnswers.value
}

function goHome() {
  practiceStore.reset()
  router.push('/')
}

function practiceAgain() {
  practiceStore.reset()
  router.push(`/practice/${subjectId.value}`)
}

function isQuestionCorrect(questionId: number): boolean {
  const detail = result.value?.details.find(d => d.question_id === questionId)
  return detail?.is_correct ?? false
}
</script>

<template>
  <div class="min-h-screen bg-[var(--bg-secondary)]">
    <!-- Header -->
    <header class="bg-white border-b border-[var(--border-color)]">
      <div class="max-w-3xl mx-auto px-4 h-16 flex items-center justify-between">
        <h1 class="text-lg font-semibold text-[var(--text-primary)]">练习结果</h1>
        <button
          @click="toggleAnswers"
          :class="[
            'px-4 py-2 rounded-lg text-sm font-medium transition-all',
            showAnswers
              ? 'bg-[var(--accent-color)] text-white'
              : 'bg-[var(--bg-secondary)] text-[var(--text-secondary)] hover:bg-[var(--bg-tertiary)]'
          ]"
        >
          {{ showAnswers ? '隐藏答案' : '显示答案' }}
        </button>
      </div>
    </header>

    <!-- Main -->
    <main class="max-w-3xl mx-auto px-4 py-8">
      <!-- Loading -->
      <div v-if="loading" class="text-center py-16">
        <div class="w-12 h-12 border-2 border-[var(--accent-color)] border-t-transparent rounded-full animate-spin mx-auto mb-4"></div>
        <p class="text-[var(--text-secondary)]">计算结果中...</p>
      </div>

      <template v-else-if="result">
        <!-- Score Card -->
        <div class="bg-white rounded-2xl border border-[var(--border-color)] p-8 mb-8 text-center">
          <div class="relative w-32 h-32 mx-auto mb-6">
            <svg class="w-32 h-32 transform -rotate-90">
              <circle
                cx="64"
                cy="64"
                r="56"
                stroke="var(--bg-secondary)"
                stroke-width="8"
                fill="none"
              />
              <circle
                cx="64"
                cy="64"
                r="56"
                :stroke="accuracyColor"
                stroke-width="8"
                fill="none"
                stroke-linecap="round"
                :stroke-dasharray="351.86"
                :stroke-dashoffset="351.86 * (1 - accuracy / 100)"
                class="transition-all duration-1000"
              />
            </svg>
            <div class="absolute inset-0 flex items-center justify-center">
              <span class="text-3xl font-bold" :style="{ color: accuracyColor }">{{ accuracy }}%</span>
            </div>
          </div>

          <h2 class="text-xl font-semibold text-[var(--text-primary)] mb-2">
            {{ accuracy >= 80 ? '太棒了！🎉' : accuracy >= 60 ? '继续加油！💪' : '再接再厉！📚' }}
          </h2>
          <p class="text-[var(--text-secondary)]">
            共 {{ result.total_count }} 题，答对 {{ result.correct_count }} 题
          </p>

          <!-- Actions -->
          <div class="flex gap-4 mt-8">
            <button
              @click="goHome"
              class="flex-1 py-3 rounded-xl border border-[var(--border-color)] text-[var(--text-secondary)] font-medium hover:bg-[var(--bg-secondary)] transition-all"
            >
              返回首页
            </button>
            <button
              @click="practiceAgain"
              class="flex-1 py-3 rounded-xl bg-[var(--accent-color)] text-white font-medium hover:bg-[var(--accent-hover)] transition-all"
            >
              再练一次
            </button>
          </div>
        </div>

        <!-- Questions Review -->
        <div class="space-y-6">
          <h3 class="text-lg font-semibold text-[var(--text-primary)]">题目回顾</h3>

          <div
            v-for="(question, index) in practiceStore.questions"
            :key="question.id"
            class="bg-white rounded-2xl border border-[var(--border-color)] p-6"
          >
            <!-- Question number & status -->
            <div class="flex items-center gap-3 mb-4">
              <span class="text-sm font-medium text-[var(--text-tertiary)]">第 {{ index + 1 }} 题</span>
              <span
                :class="[
                  'px-2 py-0.5 text-xs font-medium rounded-full',
                  isQuestionCorrect(question.id)
                    ? 'bg-[var(--success-color)]/10 text-[var(--success-color)]'
                    : 'bg-[var(--error-color)]/10 text-[var(--error-color)]'
                ]"
              >
                {{ isQuestionCorrect(question.id) ? '正确' : '错误' }}
              </span>
            </div>

            <QuestionRenderer
              :question="question"
              :userAnswer="practiceStore.answers.get(question.id)"
              :showAnswer="showAnswers"
            />
          </div>
        </div>
      </template>
    </main>
  </div>
</template>
