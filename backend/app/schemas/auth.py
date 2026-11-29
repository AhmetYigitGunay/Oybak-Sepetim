"""Kimlik Doğrulama ve Kullanıcı Profili Şemaları (Onur Oybak)"""
from datetime import datetime
from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=6, max_length=128)
    full_name: str = Field(..., min_length=2, max_length=150)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class UserProfileResponse(BaseModel):
    id: int
    email: str
    full_name: str
    created_at: datetime
    survey_completed: bool = False
    blacklist_count: int = 0

    model_config = ConfigDict(from_attributes=True)


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserProfileResponse
