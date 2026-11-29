"""Onur Oybak — Açılış Anketi (Duygu–Yemek Tercihi) Uç Noktaları"""
from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models.user import SurveyAnswer, SurveyQuestion, User
from app.schemas.survey_blacklist import (
    SurveyAnswerOut,
    SurveyQuestionOut,
    SurveySubmissionRequest,
)
from app.security import get_current_user

router = APIRouter(prefix="/survey", tags=["Anket (Onur)"])


@router.get("/questions", response_model=List[SurveyQuestionOut])
def list_survey_questions(db: Session = Depends(get_db)):
    questions = db.scalars(
        select(SurveyQuestion).order_by(SurveyQuestion.display_order.asc())
    ).all()
    return questions


@router.get("", response_model=List[SurveyAnswerOut])
def get_my_survey_answers(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    answers = db.scalars(
        select(SurveyAnswer)
        .options(joinedload(SurveyAnswer.question))
        .where(SurveyAnswer.user_id == current_user.id)
    ).all()
    return [
        SurveyAnswerOut(
            id=a.id,
            question_id=a.question_id,
            question_text=a.question.question_text if a.question else "",
            mood=a.mood,
            answer_json=a.answer_json,
            updated_at=a.updated_at,
        )
        for a in answers
    ]


@router.post("", response_model=List[SurveyAnswerOut])
def save_survey_answers(
    payload: SurveySubmissionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    for item in payload.answers:
        question = db.get(SurveyQuestion, item.question_id)
        if question is None:
            raise HTTPException(status_code=404, detail=f"Soru bulunamadı: {item.question_id}")

        existing = db.scalar(
            select(SurveyAnswer).where(
                SurveyAnswer.user_id == current_user.id,
                SurveyAnswer.question_id == item.question_id,
            )
        )
        ans_payload = {
            "preferred_categories": item.preferred_categories,
            "avoid_categories": item.avoid_categories,
            "notes": item.notes or "",
        }
        if existing:
            existing.mood = item.mood or question.mood
            existing.answer_json = ans_payload
            existing.updated_at = now
        else:
            db.add(
                SurveyAnswer(
                    user_id=current_user.id,
                    question_id=item.question_id,
                    mood=item.mood or question.mood,
                    answer_json=ans_payload,
                    updated_at=now,
                )
            )

    db.commit()
    return get_my_survey_answers(current_user=current_user, db=db)
