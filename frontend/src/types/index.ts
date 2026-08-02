// 题目类型
export type QuestionType = 'single' | 'multiple' | 'boolean' | 'fill' | 'essay'

export interface QuestionOption {
  id: string
  text: string
}

export interface Question {
  id: number
  subject_id: number
  type: QuestionType
  content: string
  options: QuestionOption[] | null
  answer: string | string[]
  explanation: string | null
  created_at: string
}

export interface Subject {
  id: number
  user_id: number
  name: string
  description: string | null
  icon: string
  question_count: number
  created_at: string
}

export interface PracticeRecord {
  id: number
  user_id: number
  subject_id: number
  total_count: number
  correct_count: number
  accuracy: number
  created_at: string
}

export interface PracticeAnswer {
  question_id: number
  user_answer: string | string[]
  is_correct: boolean
}

export interface PracticeSession {
  subject_id: number
  questions: Question[]
  currentIndex: number
  answers: Map<number, string | string[]>
}
