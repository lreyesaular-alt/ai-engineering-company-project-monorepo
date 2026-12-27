from datetime import datetime, timezone

from pydantic import BaseModel, EmailStr, Field, field_validator


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)

    @field_validator("password")
    @classmethod
    def validate_password_bytes(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password exceeds 72 UTF-8 bytes")
        return value


class UserPublic(BaseModel):
    id: int
    email: str
    is_active: bool
    role: str
    created_at: str


class ProfileCreate(BaseModel):
    name: str
    phone: str | None = None
    address: str | None = None


class ProfilePublic(BaseModel):
    id: int
    user_id: int
    name: str
    phone: str | None = None
    address: str | None = None

class UserUpdate(BaseModel):
    email: EmailStr | None = None
    password: str | None = Field(default=None, min_length=8)
    is_active: bool | None = None
    role: str | None = None
