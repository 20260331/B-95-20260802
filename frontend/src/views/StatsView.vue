<script setup lang="ts">
import { ref, onMounted, watch } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '@/api'
import { Bar, Doughnut } from 'vue-chartjs'
import { Chart as ChartJS, ArcElement, Tooltip, Legend, CategoryScale, LinearScale, BarElement, Title } from 'chart.js'

ChartJS.register(ArcElement, Tooltip, Legend, CategoryScale, LinearScale, BarElement, Title)

const router = useRouter()

interface SubjectStats {
  subject_id: number
  subject_name: string
  total_practices: number
  total_questions: number
  correct_count: number
  accuracy: number
}

interface OverviewStats {
  total_practices: number
  total_questions: number
  correct_count: number
  overall_accuracy: number
  subjects: SubjectStats[]
}

const loading = ref(true)
const stats = ref<OverviewStats | null>(null)

onMounted(async () => {
  try {
    const response = await api.get('/api/stats/overview')
    stats.value = response.data
  } finally {
    loading.value = false
  }
})

const barChartData = ref({
  labels: [] as string[],
  datasets: [{
    label: '正确率 (%)',
    data: [] as number[],
    backgroundColor: 'rgba(59, 130, 246, 0.8)',
    borderRadius: 8,
    maxBarThickness: 40
  }]
})

const barChartOptions = {
  responsive: true,
  maintainAspectRatio: false,
  plugins: {
    legend: { display: false },
    title: { display: false }
  },
  scales: {
    y: {
      beginAtZero: true,
      max: 100,
      ticks: { stepSize: 20 },
      grid: { color: 'rgba(0,0,0,0.05)' }
    },
    x: {
      grid: { display: false }
    }
  }
}

const doughnutChartData = ref({
  labels: ['正确', '错误'],
  datasets: [{
    data: [0, 0],
    backgroundColor: ['#10B981', '#EF4444'],
    borderWidth: 0
  }]
})

const doughnutChartOptions = {
  responsive: true,
  maintainAspectRatio: false,
  plugins: {
    legend: {
      position: 'bottom' as const,
      labels: { usePointStyle: true, padding: 20 }
    }
  },
  cutout: '70%'
}

// Update chart data when stats loaded
watch(stats, (newStats) => {
  if (newStats) {
    // Bar chart
    barChartData.value = {
      labels: newStats.subjects.map(s => s.subject_name),
      datasets: [{
        label: '正确率 (%)',
        data: newStats.subjects.map(s => s.accuracy),
        backgroundColor: 'rgba(59, 130, 246, 0.8)',
        borderRadius: 8,
        maxBarThickness: 40
      }]
    }
    
    // Doughnut chart
    doughnutChartData.value = {
      labels: ['正确', '错误'],
      datasets: [{
        data: [
          newStats.correct_count,
          newStats.total_questions - newStats.correct_count
        ],
        backgroundColor: ['#10B981', '#EF4444'],
        borderWidth: 0
      }]
    }
  }
}, { immediate: true })

function goBack() {
  router.push('/')
}
</script>

<template>
  <div class="min-h-screen bg-[var(--bg-secondary)]">
    <!-- Header -->
    <header class="bg-white border-b border-[var(--border-color)] sticky top-0 z-10">
      <div class="max-w-6xl mx-auto px-4 h-16 flex items-center gap-4">
        <button
          @click="goBack"
          class="w-10 h-10 rounded-xl hover:bg-[var(--bg-secondary)] flex items-center justify-center transition-all"
        >
          <svg class="w-5 h-5 text-[var(--text-secondary)]" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 19l-7-7 7-7" />
          </svg>
        </button>
        <h1 class="text-lg font-semibold text-[var(--text-primary)]">学习统计</h1>
      </div>
    </header>

    <!-- Main -->
    <main class="max-w-6xl mx-auto px-4 py-8">
      <!-- Loading -->
      <div v-if="loading" class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
        <div v-for="i in 4" :key="i" class="bg-white rounded-2xl p-6 animate-pulse">
          <div class="h-4 bg-[var(--bg-secondary)] rounded w-1/2 mb-3"></div>
          <div class="h-8 bg-[var(--bg-secondary)] rounded w-1/3"></div>
        </div>
      </div>

      <!-- Empty State -->
      <div v-else-if="!stats || stats.total_practices === 0" class="text-center py-16">
        <div class="w-20 h-20 mx-auto mb-6 rounded-2xl bg-[var(--bg-tertiary)] flex items-center justify-center">
          <svg class="w-10 h-10 text-[var(--text-tertiary)]" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" />
          </svg>
        </div>
        <h3 class="text-lg font-medium text-[var(--text-primary)] mb-2">暂无统计数据</h3>
        <p class="text-[var(--text-secondary)] mb-6">完成一些练习后这里会显示你的学习统计</p>
        <button
          @click="goBack"
          class="px-6 py-2.5 bg-[var(--accent-color)] text-white text-sm font-medium rounded-xl hover:bg-[var(--accent-hover)] transition-all"
        >
          开始练习
        </button>
      </div>

      <template v-else>
        <!-- Overview Cards -->
        <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
          <div class="bg-white rounded-2xl border border-[var(--border-color)] p-6">
            <p class="text-sm text-[var(--text-secondary)] mb-2">练习次数</p>
            <p class="text-3xl font-bold text-[var(--text-primary)]">{{ stats.total_practices }}</p>
          </div>
          <div class="bg-white rounded-2xl border border-[var(--border-color)] p-6">
            <p class="text-sm text-[var(--text-secondary)] mb-2">答题总数</p>
            <p class="text-3xl font-bold text-[var(--text-primary)]">{{ stats.total_questions }}</p>
          </div>
          <div class="bg-white rounded-2xl border border-[var(--border-color)] p-6">
            <p class="text-sm text-[var(--text-secondary)] mb-2">正确题数</p>
            <p class="text-3xl font-bold text-[var(--success-color)]">{{ stats.correct_count }}</p>
          </div>
          <div class="bg-white rounded-2xl border border-[var(--border-color)] p-6">
            <p class="text-sm text-[var(--text-secondary)] mb-2">总正确率</p>
            <p class="text-3xl font-bold text-[var(--accent-color)]">{{ stats.overall_accuracy }}%</p>
          </div>
        </div>

        <!-- Charts -->
        <div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <!-- Bar Chart -->
          <div class="bg-white rounded-2xl border border-[var(--border-color)] p-6">
            <h3 class="text-lg font-semibold text-[var(--text-primary)] mb-6">各科目正确率</h3>
            <div class="h-64">
              <Bar :data="barChartData" :options="barChartOptions" />
            </div>
          </div>

          <!-- Doughnut Chart -->
          <div class="bg-white rounded-2xl border border-[var(--border-color)] p-6">
            <h3 class="text-lg font-semibold text-[var(--text-primary)] mb-6">答题统计</h3>
            <div class="h-64">
              <Doughnut :data="doughnutChartData" :options="doughnutChartOptions" />
            </div>
          </div>
        </div>

        <!-- Subject Details -->
        <div class="mt-8 bg-white rounded-2xl border border-[var(--border-color)] overflow-hidden">
          <div class="p-6 border-b border-[var(--border-color)]">
            <h3 class="text-lg font-semibold text-[var(--text-primary)]">科目详情</h3>
          </div>
          <div class="divide-y divide-[var(--border-color)]">
            <div
              v-for="subject in stats.subjects"
              :key="subject.subject_id"
              class="p-4 flex items-center justify-between"
            >
              <div>
                <p class="font-medium text-[var(--text-primary)]">{{ subject.subject_name }}</p>
                <p class="text-sm text-[var(--text-secondary)]">
                  练习 {{ subject.total_practices }} 次 · 答题 {{ subject.total_questions }} 道
                </p>
              </div>
              <div class="text-right">
                <p class="text-xl font-bold" :class="subject.accuracy >= 60 ? 'text-[var(--success-color)]' : 'text-[var(--error-color)]'">
                  {{ subject.accuracy }}%
                </p>
                <p class="text-xs text-[var(--text-tertiary)]">正确率</p>
              </div>
            </div>
          </div>
        </div>
      </template>
    </main>
  </div>
</template>
