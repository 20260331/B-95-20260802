from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
from app.database import get_db
from app.models import User, Subject, Question, PracticeRecord
from app.schemas import PracticeStart, PracticeSubmit, PracticeResult, PracticeQuestionsResponse, PracticeAnswerResult
from app.auth import get_current_user

router = APIRouter(prefix="/api/practice", tags=["practice"])


@router.post("/start", response_model=PracticeQuestionsResponse)
def start_practice(
    data: PracticeStart,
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
    
    # Get all questions for this subject
    questions = db.query(Question).filter(
        Question.subject_id == data.subject_id
    ).order_by(Question.created_at).all()
    
    if not questions:
        raise HTTPException(status_code=400, detail="该科目没有题目")
    
    return PracticeQuestionsResponse(questions=questions)


@router.post("/submit", response_model=PracticeResult)
def submit_practice(
    data: PracticeSubmit,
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
    
    # Get questions
    question_ids = [a.question_id for a in data.answers]
    questions = db.query(Question).filter(
        Question.id.in_(question_ids),
        Question.subject_id == data.subject_id
    ).all()
    question_map = {q.id: q for q in questions}
    
    # Grade answers
    details: List[PracticeAnswerResult] = []
    correct_count = 0
    
    for answer_item in data.answers:
        question = question_map.get(answer_item.question_id)
        if not question:
            continue
        
        # Check if answer is correct
        is_correct = False
        correct_answer = question.answer
        user_answer = answer_item.user_answer
        
        if isinstance(correct_answer, list) and isinstance(user_answer, list):
            # Multiple choice - check if arrays match
            is_correct = set(correct_answer) == set(user_answer)
        elif isinstance(correct_answer, str) and isinstance(user_answer, str):
            # Single choice, boolean, fill, essay
            is_correct = correct_answer.strip().lower() == user_answer.strip().lower()
        else:
            is_correct = str(correct_answer) == str(user_answer)
        
        if is_correct:
            correct_count += 1
        
        details.append(PracticeAnswerResult(
            question_id=answer_item.question_id,
            user_answer=user_answer,
            is_correct=is_correct
        ))
    
    # Save practice record
    record = PracticeRecord(
        user_id=current_user.id,
        subject_id=data.subject_id,
        total_count=len(details),
        correct_count=correct_count,
        answers=[d.model_dump() for d in details]
    )
    db.add(record)
    db.commit()
    
    return PracticeResult(
        correct_count=correct_count,
        total_count=len(details),
        details=details
    )


@router.get("/history")
def get_practice_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    records = db.query(PracticeRecord).filter(
        PracticeRecord.user_id == current_user.id
    ).order_by(PracticeRecord.created_at.desc()).limit(50).all()
    
    return [
        {
            "id": r.id,
            "subject_id": r.subject_id,
            "total_count": r.total_count,
            "correct_count": r.correct_count,
            "accuracy": r.accuracy,
            "created_at": r.created_at
        }
        for r in records
    ]
