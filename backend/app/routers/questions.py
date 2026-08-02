from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from app.database import get_db
from app.models import User, Subject, Question as QuestionModel
from app.schemas import Question, QuestionCreate, QuestionUpdate
from app.auth import get_current_user

router = APIRouter(prefix="/api/questions", tags=["questions"])


@router.get("", response_model=List[Question])
def list_questions(
    subject_id: Optional[int] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    query = db.query(QuestionModel).join(Subject).filter(
        Subject.user_id == current_user.id
    )
    
    if subject_id:
        query = query.filter(QuestionModel.subject_id == subject_id)
    
    questions = query.order_by(QuestionModel.created_at.desc()).all()
    return questions


@router.get("/{question_id}", response_model=Question)
def get_question(
    question_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    question = db.query(QuestionModel).join(Subject).filter(
        QuestionModel.id == question_id,
        Subject.user_id == current_user.id
    ).first()
    if not question:
        raise HTTPException(status_code=404, detail="题目不存在")
    return question


@router.post("", response_model=Question)
def create_question(
    data: QuestionCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Verify subject ownership
    subject = db.query(Subject).filter(
        Subject.id == data.subject_id,
        Subject.user_id == current_user.id
    ).first()
    if not subject:
        raise HTTPException(status_code=404, detail="科目不存在")
    
    question = QuestionModel(
        subject_id=data.subject_id,
        type=data.type,
        content=data.content,
        options=[opt.model_dump() for opt in data.options] if data.options else None,
        answer=data.answer,
        explanation=data.explanation
    )
    db.add(question)
    db.commit()
    db.refresh(question)
    return question


@router.put("/{question_id}", response_model=Question)
def update_question(
    question_id: int,
    data: QuestionUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    question = db.query(QuestionModel).join(Subject).filter(
        QuestionModel.id == question_id,
        Subject.user_id == current_user.id
    ).first()
    if not question:
        raise HTTPException(status_code=404, detail="题目不存在")
    
    if data.type is not None:
        question.type = data.type
    if data.content is not None:
        question.content = data.content
    if data.options is not None:
        question.options = [opt.model_dump() for opt in data.options]
    if data.answer is not None:
        question.answer = data.answer
    if data.explanation is not None:
        question.explanation = data.explanation
    
    db.commit()
    db.refresh(question)
    return question


@router.delete("/{question_id}")
def delete_question(
    question_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    question = db.query(QuestionModel).join(Subject).filter(
        QuestionModel.id == question_id,
        Subject.user_id == current_user.id
    ).first()
    if not question:
        raise HTTPException(status_code=404, detail="题目不存在")
    
    db.delete(question)
    db.commit()
    return {"message": "删除成功"}
