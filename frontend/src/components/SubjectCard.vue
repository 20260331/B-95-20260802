<script setup lang="ts">
import type { Subject } from '@/types'

defineProps<{
  subject: Subject
}>()

const emit = defineEmits<{
  (e: 'click'): void
  (e: 'practice'): void
}>()

const icons: Record<string, string> = {
  java: '☕',
  python: '🐍',
  javascript: '💛',
  math: '📐',
  physics: '⚛️',
  chemistry: '🧪',
  biology: '🧬',
  history: '📜',
  english: '🔤',
  default: '📚'
}

function getIcon(icon: string) {
  return icons[icon.toLowerCase()] || icons.default
}
</script>

<template>
  <div 
    class="bg-white rounded-2xl border border-[var(--border-color)] p-6 cursor-pointer hover:shadow-md hover:border-[var(--border-hover)] hover:-translate-y-0.5 transition-all duration-200 group"
    @click="emit('click')"
  >
    <!-- Icon -->
    <div class="w-14 h-14 rounded-xl bg-[var(--bg-secondary)] flex items-center justify-center text-2xl mb-4 group-hover:scale-105 transition-transform">
      {{ getIcon(subject.icon) }}
    </div>

    <!-- Info -->
    <h3 class="text-lg font-medium text-[var(--text-primary)] mb-1">{{ subject.name }}</h3>
    <p class="text-sm text-[var(--text-secondary)] mb-4 line-clamp-2">
      {{ subject.description || '暂无描述' }}
    </p>

    <!-- Footer -->
    <div class="flex items-center justify-between">
      <span class="text-sm text-[var(--text-tertiary)]">
        {{ subject.question_count }} 道题目
      </span>
      <button
        @click.stop="emit('practice')"
        :disabled="subject.question_count === 0"
        class="px-4 py-2 text-sm font-medium rounded-lg bg-[var(--accent-color)]/10 text-[var(--accent-color)] hover:bg-[var(--accent-color)]/20 disabled:opacity-50 disabled:cursor-not-allowed transition-all"
      >
        开始练习
      </button>
    </div>
  </div>
</template>
