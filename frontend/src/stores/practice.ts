import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { api } from '@/api'
import type { Question, PracticeAnswer } from '@/types'

export const usePracticeStore = defineStore('practice', () => {
  const questions = ref<Question[]>([])
  const currentIndex = ref(0)
  const answers = ref<Map<number, string | string[]>>(new Map())
  const subjectId = ref<number | null>(null)
  const loading = ref(false)

  const currentQuestion = computed(() => questions.value[currentIndex.value])
  const totalQuestions = computed(() => questions.value.length)
  const isFirst = computed(() => currentIndex.value === 0)
  const isLast = computed(() => currentIndex.value === questions.value.length - 1)
  const progress = computed(() => 
    totalQuestions.value > 0 ? ((currentIndex.value + 1) / totalQuestions.value) * 100 : 0
  )

  async function startPractice(id: number) {
    loading.value = true
    subjectId.value = id
    answers.value = new Map()
    currentIndex.value = 0
    try {
      const response = await api.post('/api/practice/start', { subject_id: id })
      questions.value = response.data.questions
    } finally {
      loading.value = false
    }
  }

  function setAnswer(questionId: number, answer: string | string[]) {
    answers.value.set(questionId, answer)
  }

  function goToNext() {
    if (currentIndex.value < questions.value.length - 1) {
      currentIndex.value++
    }
  }

  function goToPrev() {
    if (currentIndex.value > 0) {
      currentIndex.value--
    }
  }

  function goToQuestion(index: number) {
    if (index >= 0 && index < questions.value.length) {
      currentIndex.value = index
    }
  }

  async function submitPractice(): Promise<{ correct_count: number; total_count: number; details: PracticeAnswer[] }> {
    const answersData = Array.from(answers.value.entries()).map(([questionId, userAnswer]) => ({
      question_id: questionId,
      user_answer: userAnswer
    }))

    const response = await api.post('/api/practice/submit', {
      subject_id: subjectId.value,
      answers: answersData
    })

    return response.data
  }

  function reset() {
    questions.value = []
    currentIndex.value = 0
    answers.value = new Map()
    subjectId.value = null
  }

  return {
    questions,
    currentIndex,
    answers,
    subjectId,
    loading,
    currentQuestion,
    totalQuestions,
    isFirst,
    isLast,
    progress,
    startPractice,
    setAnswer,
    goToNext,
    goToPrev,
    goToQuestion,
    submitPractice,
    reset
  }
})
