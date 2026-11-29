"""Onur Oybak — Kimlik Doğrulama ve Kullanıcı Profili Uç Noktaları"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import BlacklistItem, SurveyAnswer, User
from app.schemas.auth import AuthTokenResponse, LoginRequest, RegisterRequest, UserProfileResponse
from app.security import create_access_token, get_current_user, hash_password, verify_password

router = APIRouter(tags=["Auth & Profil (Onur)"])


def _build_profile(db: Session, user: User) -> UserProfileResponse:
    ans_count = db.query(SurveyAnswer).filter(SurveyAnswer.user_id == user.id).count()
    bl_count = db.query(BlacklistItem).filter(BlacklistItem.user_id == user.id).count()
    return UserProfileResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        created_at=user.created_at,
        survey_completed=ans_count > 0,
        blacklist_count=bl_count,
    )


@router.post("/auth/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
def register_user(payload: RegisterRequest, db: Session = Depends(get_db)):
    email_norm = payload.email.strip().lower()
    existing = db.scalar(select(User).where(User.email == email_norm))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Bu e-posta adresi ile kayıtlı bir kullanıcı zaten mevcut.",
        )

    user = User(
        email=email_norm,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name.strip(),
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(user.id, user.email)
    return AuthTokenResponse(access_token=token, user=_build_profile(db, user))


@router.post("/auth/login", response_model=AuthTokenResponse)
def login_user(payload: LoginRequest, db: Session = Depends(get_db)):
    email_norm = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == email_norm))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="E-posta adresi veya parola hatalı.",
        )

    token = create_access_token(user.id, user.email)
    return AuthTokenResponse(access_token=token, user=_build_profile(db, user))


@router.get("/users/me", response_model=UserProfileResponse)
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _build_profile(db, current_user)
