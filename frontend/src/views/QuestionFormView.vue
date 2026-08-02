<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api } from '@/api'
import type { QuestionType, QuestionOption } from '@/types'

const route = useRoute()
const router = useRouter()

const isEdit = computed(() => !!route.params.id && route.name === 'EditQuestion')
const subjectId = computed(() => Number(route.params.subjectId))
const questionId = computed(() => isEdit.value ? Number(route.params.id) : null)

const loading = ref(false)
const saving = ref(false)
const error = ref('')

// Form data
const type = ref<QuestionType>('single')
const content = ref('')
const options = ref<QuestionOption[]>([
  { id: 'A', text: '' },
  { id: 'B', text: '' },
  { id: 'C', text: '' },
  { id: 'D', text: '' }
])
const answer = ref<string | string[]>('')
const explanation = ref('')

const typeOptions = [
  { value: 'single', label: '单选题' },
  { value: 'multiple', label: '多选题' },
  { value: 'boolean', label: '判断题' },
  { value: 'fill', label: '填空题' },
  { value: 'essay', label: '简答题' }
]

const needsOptions = computed(() => ['single', 'multiple', 'boolean'].includes(type.value))

onMounted(async () => {
  if (isEdit.value && questionId.value) {
    loading.value = true
    try {
      const response = await api.get(`/api/questions/${questionId.value}`)
      const q = response.data
      type.value = q.type
      content.value = q.content
      if (q.options) options.value = q.options
      answer.value = q.answer
      explanation.value = q.explanation || ''
    } finally {
      loading.value = false
    }
  }
})

function handleTypeChange() {
  if (type.value === 'boolean') {
    options.value = [
      { id: 'A', text: '正确' },
      { id: 'B', text: '错误' }
    ]
    answer.value = ''
  } else if (['single', 'multiple'].includes(type.value)) {
    options.value = [
      { id: 'A', text: '' },
      { id: 'B', text: '' },
      { id: 'C', text: '' },
      { id: 'D', text: '' }
    ]
    answer.value = type.value === 'multiple' ? [] : ''
  } else {
    answer.value = ''
  }
}

function toggleMultipleAnswer(optionId: string) {
  const arr = answer.value as string[]
  const index = arr.indexOf(optionId)
  if (index === -1) {
    answer.value = [...arr, optionId]
  } else {
    answer.value = arr.filter(id => id !== optionId)
  }
}

async function handleSubmit() {
  if (!content.value.trim()) {
    error.value = '请输入题目内容'
    return
  }

  if (needsOptions.value && !answer.value) {
    error.value = '请选择正确答案'
    return
  }

  saving.value = true
  error.value = ''

  try {
    const data = {
      subject_id: subjectId.value,
      type: type.value,
      content: content.value.trim(),
      options: needsOptions.value ? options.value : null,
      answer: answer.value,
      explanation: explanation.value.trim() || null
    }

    if (isEdit.value && questionId.value) {
      await api.put(`/api/questions/${questionId.value}`, data)
    } else {
      await api.post('/api/questions', data)
    }

    router.push(`/subjects/${subjectId.value}`)
  } catch (e: any) {
    error.value = e.response?.data?.detail || '保存失败，请重试'
  } finally {
    saving.value = false
  }
}

function goBack() {
  router.back()
}
</script>

<template>
  <div class="min-h-screen bg-[var(--bg-secondary)]">
    <!-- Header -->
    <header class="bg-white border-b border-[var(--border-color)] sticky top-0 z-10">
      <div class="max-w-2xl mx-auto px-4 h-16 flex items-center gap-4">
        <button
          @click="goBack"
          class="w-10 h-10 rounded-xl hover:bg-[var(--bg-secondary)] flex items-center justify-center transition-all"
        >
          <svg class="w-5 h-5 text-[var(--text-secondary)]" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 19l-7-7 7-7" />
          </svg>
        </button>
        <h1 class="text-lg font-semibold text-[var(--text-primary)]">
          {{ isEdit ? '编辑题目' : '添加题目' }}
        </h1>
      </div>
    </header>

    <!-- Main -->
    <main class="max-w-2xl mx-auto px-4 py-8">
      <div v-if="loading" class="bg-white rounded-2xl p-8 animate-pulse">
        <div class="h-6 bg-[var(--bg-secondary)] rounded w-1/4 mb-6"></div>
        <div class="h-32 bg-[var(--bg-secondary)] rounded mb-6"></div>
        <div class="h-12 bg-[var(--bg-secondary)] rounded"></div>
      </div>

      <form v-else @submit.prevent="handleSubmit" class="bg-white rounded-2xl border border-[var(--border-color)] p-8 space-y-6">
        <!-- Type -->
        <div>
          <label class="block text-sm font-medium text-[var(--text-secondary)] mb-3">题目类型</label>
          <div class="flex flex-wrap gap-2">
            <button
              v-for="opt in typeOptions"
              :key="opt.value"
              type="button"
              @click="type = opt.value as QuestionType; handleTypeChange()"
              :class="[
                'px-4 py-2 rounded-lg text-sm font-medium transition-all',
                type === opt.value
                  ? 'bg-[var(--accent-color)] text-white'
                  : 'bg-[var(--bg-secondary)] text-[var(--text-secondary)] hover:bg-[var(--bg-tertiary)]'
              ]"
            >
              {{ opt.label }}
            </button>
          </div>
        </div>

        <!-- Content -->
        <div>
          <label class="block text-sm font-medium text-[var(--text-secondary)] mb-2">题目内容 *</label>
          <textarea
            v-model="content"
            placeholder="请输入题目内容..."
            rows="4"
            class="w-full px-4 py-3 rounded-xl border border-[var(--border-color)] bg-white text-[var(--text-primary)] placeholder:text-[var(--text-tertiary)] focus:outline-none focus:border-[var(--accent-color)] focus:ring-2 focus:ring-[var(--accent-color)]/10 transition-all resize-none"
          />
        </div>

        <!-- Options (for choice questions) -->
        <div v-if="needsOptions">
          <label class="block text-sm font-medium text-[var(--text-secondary)] mb-3">选项</label>
          <div class="space-y-3">
            <div
              v-for="option in options"
              :key="option.id"
              class="flex items-center gap-3"
            >
              <!-- Answer selector -->
              <button
                v-if="type === 'single' || type === 'boolean'"
                type="button"
                @click="answer = option.id"
                :class="[
                  'w-8 h-8 rounded-full border-2 flex items-center justify-center transition-all',
                  answer === option.id
                    ? 'border-[var(--success-color)] bg-[var(--success-color)] text-white'
                    : 'border-[var(--border-color)] hover:border-[var(--border-hover)]'
                ]"
              >
                <svg v-if="answer === option.id" class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7" />
                </svg>
              </button>
              <button
                v-else-if="type === 'multiple'"
                type="button"
                @click="toggleMultipleAnswer(option.id)"
                :class="[
                  'w-8 h-8 rounded-lg border-2 flex items-center justify-center transition-all',
                  (answer as string[]).includes(option.id)
                    ? 'border-[var(--success-color)] bg-[var(--success-color)] text-white'
                    : 'border-[var(--border-color)] hover:border-[var(--border-hover)]'
                ]"
              >
                <svg v-if="(answer as string[]).includes(option.id)" class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7" />
                </svg>
              </button>

              <!-- Option label -->
              <span class="w-8 h-8 rounded-lg bg-[var(--bg-secondary)] flex items-center justify-center text-sm font-medium text-[var(--text-secondary)]">
                {{ option.id }}
              </span>

              <!-- Option text -->
              <input
                v-model="option.text"
                type="text"
                :placeholder="`选项 ${option.id}`"
                :disabled="type === 'boolean'"
                class="flex-1 px-4 py-2.5 rounded-xl border border-[var(--border-color)] bg-white text-[var(--text-primary)] placeholder:text-[var(--text-tertiary)] focus:outline-none focus:border-[var(--accent-color)] focus:ring-2 focus:ring-[var(--accent-color)]/10 transition-all disabled:bg-[var(--bg-secondary)]"
              />
            </div>
          </div>
          <p class="text-xs text-[var(--text-tertiary)] mt-2">
            点击左侧按钮标记正确答案
          </p>
        </div>

        <!-- Answer (for fill/essay) -->
        <div v-if="!needsOptions">
          <label class="block text-sm font-medium text-[var(--text-secondary)] mb-2">参考答案</label>
          <textarea
            v-model="answer as string"
            :placeholder="type === 'fill' ? '请输入正确答案' : '请输入参考答案...'"
            :rows="type === 'essay' ? 4 : 2"
            class="w-full px-4 py-3 rounded-xl border border-[var(--border-color)] bg-white text-[var(--text-primary)] placeholder:text-[var(--text-tertiary)] focus:outline-none focus:border-[var(--accent-color)] focus:ring-2 focus:ring-[var(--accent-color)]/10 transition-all resize-none"
          />
        </div>

        <!-- Explanation -->
        <div>
          <label class="block text-sm font-medium text-[var(--text-secondary)] mb-2">答案解析（可选）</label>
          <textarea
            v-model="explanation"
            placeholder="解释为什么这是正确答案..."
            rows="3"
            class="w-full px-4 py-3 rounded-xl border border-[var(--border-color)] bg-white text-[var(--text-primary)] placeholder:text-[var(--text-tertiary)] focus:outline-none focus:border-[var(--accent-color)] focus:ring-2 focus:ring-[var(--accent-color)]/10 transition-all resize-none"
          />
        </div>

        <!-- Error -->
        <div v-if="error" class="p-3 rounded-lg bg-red-50 text-[var(--error-color)] text-sm">
          {{ error }}
        </div>

        <!-- Actions -->
        <div class="flex gap-3 pt-2">
          <button
            type="button"
            @click="goBack"
            class="flex-1 py-3 rounded-xl border border-[var(--border-color)] text-[var(--text-secondary)] font-medium hover:bg-[var(--bg-secondary)] transition-all"
          >
            取消
          </button>
          <button
            type="submit"
            :disabled="saving"
            class="flex-1 py-3 rounded-xl bg-[var(--accent-color)] text-white font-medium hover:bg-[var(--accent-hover)] disabled:opacity-50 disabled:cursor-not-allowed transition-all"
          >
            {{ saving ? '保存中...' : '保存' }}
          </button>
        </div>
      </form>
    </main>
  </div>
</template>
