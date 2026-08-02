from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, JSON, Enum
from sqlalchemy.orm import relationship
from datetime import datetime
import enum
from app.database import Base


class QuestionType(str, enum.Enum):
    single = "single"
    multiple = "multiple"
    boolean = "boolean"
    fill = "fill"
    essay = "essay"


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    subjects = relationship("Subject", back_populates="user", cascade="all, delete-orphan")
    practice_records = relationship("PracticeRecord", back_populates="user", cascade="all, delete-orphan")


class Subject(Base):
    __tablename__ = "subjects"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    name = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)
    icon = Column(String(50), default="default")
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="subjects")
    questions = relationship("Question", back_populates="subject", cascade="all, delete-orphan")
    practice_records = relationship("PracticeRecord", back_populates="subject", cascade="all, delete-orphan")

    @property
    def question_count(self):
        return len(self.questions)


class Question(Base):
    __tablename__ = "questions"

    id = Column(Integer, primary_key=True, index=True)
    subject_id = Column(Integer, ForeignKey("subjects.id"), nullable=False)
    type = Column(Enum(QuestionType), nullable=False)
    content = Column(Text, nullable=False)
    options = Column(JSON, nullable=True)  # For choice questions
    answer = Column(JSON, nullable=False)  # Can be string or array
    explanation = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    subject = relationship("Subject", back_populates="questions")


class PracticeRecord(Base):
    __tablename__ = "practice_records"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    subject_id = Column(Integer, ForeignKey("subjects.id"), nullable=False)
    total_count = Column(Integer, nullable=False)
    correct_count = Column(Integer, nullable=False)
    answers = Column(JSON, nullable=True)  # Detailed answers
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="practice_records")
    subject = relationship("Subject", back_populates="practice_records")

    @property
    def accuracy(self):
        if self.total_count == 0:
            return 0
        return round((self.correct_count / self.total_count) * 100)
