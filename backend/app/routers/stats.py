from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.database import get_db
from app.models import User, Subject, PracticeRecord
from app.schemas import OverviewStats, SubjectStats
from app.auth import get_current_user

router = APIRouter(prefix="/api/stats", tags=["stats"])


@router.get("/overview", response_model=OverviewStats)
def get_overview_stats(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Get user's subjects
    subjects = db.query(Subject).filter(
        Subject.user_id == current_user.id
    ).all()
    
    subject_stats = []
    total_practices = 0
    total_questions = 0
    total_correct = 0
    
    for subject in subjects:
        # Get practice records for this subject
        records = db.query(PracticeRecord).filter(
            PracticeRecord.user_id == current_user.id,
            PracticeRecord.subject_id == subject.id
        ).all()
        
        practice_count = len(records)
        question_count = sum(r.total_count for r in records)
        correct_count = sum(r.correct_count for r in records)
        
        if practice_count > 0:
            accuracy = round((correct_count / question_count) * 100) if question_count > 0 else 0
            
            subject_stats.append(SubjectStats(
                subject_id=subject.id,
                subject_name=subject.name,
                total_practices=practice_count,
                total_questions=question_count,
                correct_count=correct_count,
                accuracy=accuracy
            ))
            
            total_practices += practice_count
            total_questions += question_count
            total_correct += correct_count
    
    overall_accuracy = round((total_correct / total_questions) * 100) if total_questions > 0 else 0
    
    return OverviewStats(
        total_practices=total_practices,
        total_questions=total_questions,
        correct_count=total_correct,
        overall_accuracy=overall_accuracy,
        subjects=subject_stats
    )


@router.get("/subject/{subject_id}")
def get_subject_stats(
    subject_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Verify subject ownership
    subject = db.query(Subject).filter(
        Subject.id == subject_id,
        Subject.user_id == current_user.id
    ).first()
    
    if not subject:
        return {"error": "科目不存在"}
    
    records = db.query(PracticeRecord).filter(
        PracticeRecord.user_id == current_user.id,
        PracticeRecord.subject_id == subject_id
    ).order_by(PracticeRecord.created_at).all()
    
    return {
        "subject_id": subject.id,
        "subject_name": subject.name,
        "records": [
            {
                "id": r.id,
                "total_count": r.total_count,
                "correct_count": r.correct_count,
                "accuracy": r.accuracy,
                "created_at": r.created_at
            }
            for r in records
        ]
    }
