import { defineStore } from 'pinia'
import { ref } from 'vue'
import { api } from '@/api'
import type { Subject } from '@/types'

export const useSubjectStore = defineStore('subject', () => {
  const subjects = ref<Subject[]>([])
  const loading = ref(false)

  async function fetchSubjects() {
    loading.value = true
    try {
      const response = await api.get('/api/subjects')
      subjects.value = response.data
    } finally {
      loading.value = false
    }
  }

  async function createSubject(data: { name: string; description?: string; icon?: string }) {
    const response = await api.post('/api/subjects', data)
    subjects.value.push(response.data)
    return response.data
  }

  async function updateSubject(id: number, data: { name?: string; description?: string; icon?: string }) {
    const response = await api.put(`/api/subjects/${id}`, data)
    const index = subjects.value.findIndex(s => s.id === id)
    if (index !== -1) {
      subjects.value[index] = response.data
    }
    return response.data
  }

  async function deleteSubject(id: number) {
    await api.delete(`/api/subjects/${id}`)
    subjects.value = subjects.value.filter(s => s.id !== id)
  }

  return {
    subjects,
    loading,
    fetchSubjects,
    createSubject,
    updateSubject,
    deleteSubject
  }
})
