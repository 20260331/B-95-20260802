<script setup lang="ts">
import { ref } from 'vue'
import { DialogRoot, DialogPortal, DialogOverlay, DialogContent, DialogTitle, DialogClose } from 'radix-vue'
import { useSubjectStore } from '@/stores/subject'

const open = defineModel<boolean>('open', { default: false })

const emit = defineEmits<{
  (e: 'created'): void
}>()

const subjectStore = useSubjectStore()

const name = ref('')
const description = ref('')
const icon = ref('default')
const loading = ref(false)
const error = ref('')

const iconOptions = [
  { value: 'java', label: 'Java ☕' },
  { value: 'python', label: 'Python 🐍' },
  { value: 'javascript', label: 'JavaScript 💛' },
  { value: 'math', label: '数学 📐' },
  { value: 'physics', label: '物理 ⚛️' },
  { value: 'chemistry', label: '化学 🧪' },
  { value: 'biology', label: '生物 🧬' },
  { value: 'history', label: '历史 📜' },
  { value: 'english', label: '英语 🔤' },
  { value: 'default', label: '其他 📚' }
]

async function handleSubmit() {
  if (!name.value.trim()) {
    error.value = '请输入科目名称'
    return
  }

  loading.value = true
  error.value = ''

  try {
    await subjectStore.createSubject({
      name: name.value.trim(),
      description: description.value.trim() || undefined,
      icon: icon.value
    })
    open.value = false
    emit('created')
    resetForm()
  } catch (e: any) {
    error.value = e.response?.data?.detail || '创建失败，请重试'
  } finally {
    loading.value = false
  }
}

function resetForm() {
  name.value = ''
  description.value = ''
  icon.value = 'default'
  error.value = ''
}
</script>

<template>
  <DialogRoot v-model:open="open">
    <DialogPortal>
      <DialogOverlay class="fixed inset-0 bg-black/30 backdrop-blur-sm z-50" />
      <DialogContent class="fixed left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 w-full max-w-md bg-white rounded-2xl shadow-xl z-50 p-6">
        <DialogTitle class="text-xl font-semibold text-[var(--text-primary)] mb-6">
          添加科目
        </DialogTitle>

        <form @submit.prevent="handleSubmit" class="space-y-4">
          <!-- Name -->
          <div>
            <label class="block text-sm font-medium text-[var(--text-secondary)] mb-2">科目名称 *</label>
            <input
              v-model="name"
              type="text"
              placeholder="例如：Java 基础"
              class="w-full px-4 py-3 rounded-xl border border-[var(--border-color)] bg-white text-[var(--text-primary)] placeholder:text-[var(--text-tertiary)] focus:outline-none focus:border-[var(--accent-color)] focus:ring-2 focus:ring-[var(--accent-color)]/10 transition-all"
            />
          </div>

          <!-- Description -->
          <div>
            <label class="block text-sm font-medium text-[var(--text-secondary)] mb-2">描述（可选）</label>
            <textarea
              v-model="description"
              placeholder="简要描述这个科目..."
              rows="3"
              class="w-full px-4 py-3 rounded-xl border border-[var(--border-color)] bg-white text-[var(--text-primary)] placeholder:text-[var(--text-tertiary)] focus:outline-none focus:border-[var(--accent-color)] focus:ring-2 focus:ring-[var(--accent-color)]/10 transition-all resize-none"
            />
          </div>

          <!-- Icon -->
          <div>
            <label class="block text-sm font-medium text-[var(--text-secondary)] mb-2">图标</label>
            <div class="grid grid-cols-5 gap-2">
              <button
                v-for="opt in iconOptions"
                :key="opt.value"
                type="button"
                @click="icon = opt.value"
                :class="[
                  'p-3 rounded-xl border text-center text-lg transition-all',
                  icon === opt.value 
                    ? 'border-[var(--accent-color)] bg-[var(--accent-color)]/5' 
                    : 'border-[var(--border-color)] hover:border-[var(--border-hover)]'
                ]"
              >
                {{ opt.label.split(' ')[1] }}
              </button>
            </div>
          </div>

          <!-- Error -->
          <div v-if="error" class="p-3 rounded-lg bg-red-50 text-[var(--error-color)] text-sm">
            {{ error }}
          </div>

          <!-- Actions -->
          <div class="flex gap-3 pt-2">
            <DialogClose as-child>
              <button
                type="button"
                class="flex-1 py-3 rounded-xl border border-[var(--border-color)] text-[var(--text-secondary)] font-medium hover:bg-[var(--bg-secondary)] transition-all"
              >
                取消
              </button>
            </DialogClose>
            <button
              type="submit"
              :disabled="loading"
              class="flex-1 py-3 rounded-xl bg-[var(--accent-color)] text-white font-medium hover:bg-[var(--accent-hover)] disabled:opacity-50 disabled:cursor-not-allowed transition-all"
            >
              {{ loading ? '创建中...' : '创建' }}
            </button>
          </div>
        </form>
      </DialogContent>
    </DialogPortal>
  </DialogRoot>
</template>
