from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from app.database import get_db
from app.models import User, Subject as SubjectModel
from app.schemas import Subject, SubjectCreate, SubjectUpdate
from app.auth import get_current_user

router = APIRouter(prefix="/api/subjects", tags=["subjects"])


@router.get("", response_model=List[Subject])
def list_subjects(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    subjects = db.query(SubjectModel).filter(
        SubjectModel.user_id == current_user.id
    ).order_by(SubjectModel.created_at.desc()).all()
    return subjects


@router.get("/{subject_id}", response_model=Subject)
def get_subject(
    subject_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    subject = db.query(SubjectModel).filter(
        SubjectModel.id == subject_id,
        SubjectModel.user_id == current_user.id
    ).first()
    if not subject:
        raise HTTPException(status_code=404, detail="科目不存在")
    return subject


@router.post("", response_model=Subject)
def create_subject(
    data: SubjectCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    subject = SubjectModel(
        user_id=current_user.id,
        name=data.name,
        description=data.description,
        icon=data.icon or "default"
    )
    db.add(subject)
    db.commit()
    db.refresh(subject)
    return subject


@router.put("/{subject_id}", response_model=Subject)
def update_subject(
    subject_id: int,
    data: SubjectUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    subject = db.query(SubjectModel).filter(
        SubjectModel.id == subject_id,
        SubjectModel.user_id == current_user.id
    ).first()
    if not subject:
        raise HTTPException(status_code=404, detail="科目不存在")
    
    if data.name is not None:
        subject.name = data.name
    if data.description is not None:
        subject.description = data.description
    if data.icon is not None:
        subject.icon = data.icon
    
    db.commit()
    db.refresh(subject)
    return subject


@router.delete("/{subject_id}")
def delete_subject(
    subject_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    subject = db.query(SubjectModel).filter(
        SubjectModel.id == subject_id,
        SubjectModel.user_id == current_user.id
    ).first()
    if not subject:
        raise HTTPException(status_code=404, detail="科目不存在")
    
    db.delete(subject)
    db.commit()
    return {"message": "删除成功"}
