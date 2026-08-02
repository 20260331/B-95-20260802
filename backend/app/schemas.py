from pydantic import BaseModel
from typing import Optional, List, Union
from datetime import datetime
from enum import Enum


class QuestionType(str, Enum):
    single = "single"
    multiple = "multiple"
    boolean = "boolean"
    fill = "fill"
    essay = "essay"


# Auth schemas
class UserBase(BaseModel):
    username: str


class UserCreate(UserBase):
    password: str


class UserLogin(UserBase):
    password: str


class User(UserBase):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: User


# Subject schemas
class SubjectBase(BaseModel):
    name: str
    description: Optional[str] = None
    icon: Optional[str] = "default"


class SubjectCreate(SubjectBase):
    pass


class SubjectUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    icon: Optional[str] = None


class Subject(SubjectBase):
    id: int
    user_id: int
    question_count: int
    created_at: datetime

    class Config:
        from_attributes = True


# Question schemas
class QuestionOption(BaseModel):
    id: str
    text: str


class QuestionBase(BaseModel):
    type: QuestionType
    content: str
    options: Optional[List[QuestionOption]] = None
    answer: Union[str, List[str]]
    explanation: Optional[str] = None


class QuestionCreate(QuestionBase):
    subject_id: int


class QuestionUpdate(BaseModel):
    type: Optional[QuestionType] = None
    content: Optional[str] = None
    options: Optional[List[QuestionOption]] = None
    answer: Optional[Union[str, List[str]]] = None
    explanation: Optional[str] = None


class Question(QuestionBase):
    id: int
    subject_id: int
    created_at: datetime

    class Config:
        from_attributes = True


# Practice schemas
class PracticeStart(BaseModel):
    subject_id: int


class PracticeAnswerItem(BaseModel):
    question_id: int
    user_answer: Union[str, List[str]]


class PracticeSubmit(BaseModel):
    subject_id: int
    answers: List[PracticeAnswerItem]


class PracticeAnswerResult(BaseModel):
    question_id: int
    user_answer: Union[str, List[str]]
    is_correct: bool


class PracticeResult(BaseModel):
    correct_count: int
    total_count: int
    details: List[PracticeAnswerResult]


class PracticeQuestionsResponse(BaseModel):
    questions: List[Question]


# Stats schemas
class SubjectStats(BaseModel):
    subject_id: int
    subject_name: str
    total_practices: int
    total_questions: int
    correct_count: int
    accuracy: int


class OverviewStats(BaseModel):
    total_practices: int
    total_questions: int
    correct_count: int
    overall_accuracy: int
    subjects: List[SubjectStats]
