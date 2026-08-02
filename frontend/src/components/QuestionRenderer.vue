<script setup lang="ts">
import { computed } from 'vue'
import type { Question, QuestionOption } from '@/types'

const props = defineProps<{
  question: Question
  userAnswer?: string | string[]
  showAnswer: boolean
}>()

const emit = defineEmits<{
  (e: 'answer', answer: string | string[]): void
}>()

const needsOptions = computed(() => ['single', 'multiple', 'boolean'].includes(props.question.type))

function isSelected(optionId: string): boolean {
  if (!props.userAnswer) return false
  if (Array.isArray(props.userAnswer)) {
    return props.userAnswer.includes(optionId)
  }
  return props.userAnswer === optionId
}

function isCorrect(optionId: string): boolean {
  if (Array.isArray(props.question.answer)) {
    return props.question.answer.includes(optionId)
  }
  return props.question.answer === optionId
}

function handleOptionClick(optionId: string) {
  if (props.showAnswer) return

  if (props.question.type === 'multiple') {
    const current = (props.userAnswer as string[]) || []
    if (current.includes(optionId)) {
      emit('answer', current.filter(id => id !== optionId))
    } else {
      emit('answer', [...current, optionId])
    }
  } else {
    emit('answer', optionId)
  }
}

function handleTextAnswer(value: string) {
  emit('answer', value)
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
  <div class="space-y-6">
    <!-- Question header -->
    <div>
      <span class="inline-block px-3 py-1 text-xs font-medium rounded-full bg-[var(--bg-secondary)] text-[var(--text-secondary)] mb-4">
        {{ getTypeLabel(question.type) }}
      </span>
      <h2 class="text-xl font-medium text-[var(--text-primary)] leading-relaxed">
        {{ question.content }}
      </h2>
    </div>

    <!-- Options (for choice questions) -->
    <div v-if="needsOptions" class="space-y-3">
      <button
        v-for="option in (question.options as QuestionOption[])"
        :key="option.id"
        @click="handleOptionClick(option.id)"
        :disabled="showAnswer"
        :class="[
          'w-full p-4 rounded-xl border-2 text-left transition-all flex items-center gap-4',
          showAnswer
            ? isCorrect(option.id)
              ? 'border-[var(--success-color)] bg-[var(--success-color)]/5'
              : isSelected(option.id)
                ? 'border-[var(--error-color)] bg-[var(--error-color)]/5'
                : 'border-[var(--border-color)]'
            : isSelected(option.id)
              ? 'border-[var(--accent-color)] bg-[var(--accent-color)]/5'
              : 'border-[var(--border-color)] hover:border-[var(--border-hover)]',
          showAnswer ? 'cursor-default' : 'cursor-pointer'
        ]"
      >
        <!-- Option indicator -->
        <span :class="[
          'w-8 h-8 rounded-lg flex items-center justify-center text-sm font-medium transition-all',
          showAnswer
            ? isCorrect(option.id)
              ? 'bg-[var(--success-color)] text-white'
              : isSelected(option.id)
                ? 'bg-[var(--error-color)] text-white'
                : 'bg-[var(--bg-secondary)] text-[var(--text-secondary)]'
            : isSelected(option.id)
              ? 'bg-[var(--accent-color)] text-white'
              : 'bg-[var(--bg-secondary)] text-[var(--text-secondary)]'
        ]">
          {{ option.id }}
        </span>

        <!-- Option text -->
        <span class="flex-1 text-[var(--text-primary)]">{{ option.text }}</span>

        <!-- Result icon -->
        <svg v-if="showAnswer && isCorrect(option.id)" class="w-5 h-5 text-[var(--success-color)]" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7" />
        </svg>
        <svg v-else-if="showAnswer && isSelected(option.id) && !isCorrect(option.id)" class="w-5 h-5 text-[var(--error-color)]" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" />
        </svg>
      </button>
    </div>

    <!-- Text answer (for fill/essay) -->
    <div v-else>
      <textarea
        :value="(userAnswer as string) || ''"
        @input="handleTextAnswer(($event.target as HTMLTextAreaElement).value)"
        :disabled="showAnswer"
        :placeholder="question.type === 'fill' ? '请输入答案' : '请输入你的回答...'"
        :rows="question.type === 'essay' ? 6 : 2"
        :class="[
          'w-full px-4 py-3 rounded-xl border-2 bg-white text-[var(--text-primary)] placeholder:text-[var(--text-tertiary)] focus:outline-none transition-all resize-none',
          showAnswer
            ? 'border-[var(--border-color)] bg-[var(--bg-secondary)]'
            : 'border-[var(--border-color)] focus:border-[var(--accent-color)] focus:ring-2 focus:ring-[var(--accent-color)]/10'
        ]"
      />

      <!-- Show correct answer -->
      <div v-if="showAnswer && question.answer" class="mt-4 p-4 rounded-xl bg-[var(--success-color)]/5 border border-[var(--success-color)]/20">
        <p class="text-sm font-medium text-[var(--success-color)] mb-2">参考答案</p>
        <p class="text-[var(--text-primary)]">{{ question.answer }}</p>
      </div>
    </div>

    <!-- Explanation -->
    <div v-if="showAnswer && question.explanation" class="p-4 rounded-xl bg-[var(--bg-secondary)] border border-[var(--border-color)]">
      <p class="text-sm font-medium text-[var(--text-secondary)] mb-2">💡 解析</p>
      <p class="text-[var(--text-primary)]">{{ question.explanation }}</p>
    </div>
  </div>
</template>
