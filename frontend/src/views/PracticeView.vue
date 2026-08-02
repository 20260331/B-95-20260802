<script setup lang="ts">
import { onMounted, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { usePracticeStore } from '@/stores/practice'
import QuestionRenderer from '@/components/QuestionRenderer.vue'

const route = useRoute()
const router = useRouter()
const practiceStore = usePracticeStore()

const subjectId = computed(() => Number(route.params.subjectId))

onMounted(async () => {
  await practiceStore.startPractice(subjectId.value)
})

function handleAnswer(answer: string | string[]) {
  if (practiceStore.currentQuestion) {
    practiceStore.setAnswer(practiceStore.currentQuestion.id, answer)
  }
}

function handleNext() {
  if (practiceStore.isLast) {
    // 提交答案并跳转结果页
    router.push(`/practice/${subjectId.value}/result`)
  } else {
    practiceStore.goToNext()
  }
}

function handlePrev() {
  practiceStore.goToPrev()
}

function handleQuit() {
  if (confirm('确定退出练习吗？当前进度将不会保存。')) {
    practiceStore.reset()
    router.push(`/subjects/${subjectId.value}`)
  }
}
</script>

<template>
  <div class="min-h-screen bg-[var(--bg-secondary)] flex flex-col">
    <!-- Header -->
    <header class="bg-white border-b border-[var(--border-color)]">
      <div class="max-w-3xl mx-auto px-4 h-16 flex items-center justify-between">
        <button
          @click="handleQuit"
          class="text-sm text-[var(--text-secondary)] hover:text-[var(--error-color)] transition-all"
        >
          退出练习
        </button>
        <div class="text-center">
          <span class="text-sm text-[var(--text-secondary)]">
            {{ practiceStore.currentIndex + 1 }} / {{ practiceStore.totalQuestions }}
          </span>
        </div>
        <div class="w-16"></div>
      </div>
      <!-- Progress bar -->
      <div class="h-1 bg-[var(--bg-secondary)]">
        <div 
          class="h-full bg-[var(--accent-color)] transition-all duration-300"
          :style="{ width: `${practiceStore.progress}%` }"
        ></div>
      </div>
    </header>

    <!-- Main -->
    <main class="flex-1 flex flex-col">
      <!-- Loading -->
      <div v-if="practiceStore.loading" class="flex-1 flex items-center justify-center">
        <div class="text-center">
          <div class="w-12 h-12 border-2 border-[var(--accent-color)] border-t-transparent rounded-full animate-spin mx-auto mb-4"></div>
          <p class="text-[var(--text-secondary)]">加载题目中...</p>
        </div>
      </div>

      <!-- Question -->
      <div v-else-if="practiceStore.currentQuestion" class="flex-1 max-w-3xl w-full mx-auto px-4 py-8">
        <QuestionRenderer
          :question="practiceStore.currentQuestion"
          :userAnswer="practiceStore.answers.get(practiceStore.currentQuestion.id)"
          :showAnswer="false"
          @answer="handleAnswer"
        />
      </div>
    </main>

    <!-- Footer -->
    <footer class="bg-white border-t border-[var(--border-color)] py-4">
      <div class="max-w-3xl mx-auto px-4 flex items-center justify-between">
        <button
          @click="handlePrev"
          :disabled="practiceStore.isFirst"
          class="px-6 py-2.5 rounded-xl border border-[var(--border-color)] text-[var(--text-secondary)] font-medium hover:bg-[var(--bg-secondary)] disabled:opacity-50 disabled:cursor-not-allowed transition-all"
        >
          上一题
        </button>

        <!-- Question navigator dots -->
        <div class="flex items-center gap-1.5">
          <button
            v-for="(q, index) in practiceStore.questions"
            :key="index"
            @click="practiceStore.goToQuestion(index)"
            :class="[
              'w-2.5 h-2.5 rounded-full transition-all',
              index === practiceStore.currentIndex
                ? 'bg-[var(--accent-color)] scale-125'
                : practiceStore.answers.has(q.id)
                  ? 'bg-[var(--success-color)]'
                  : 'bg-[var(--border-color)] hover:bg-[var(--border-hover)]'
            ]"
          />
        </div>

        <button
          @click="handleNext"
          class="px-6 py-2.5 rounded-xl bg-[var(--accent-color)] text-white font-medium hover:bg-[var(--accent-hover)] transition-all"
        >
          {{ practiceStore.isLast ? '提交答案' : '下一题' }}
        </button>
      </div>
    </footer>
  </div>
</template>
