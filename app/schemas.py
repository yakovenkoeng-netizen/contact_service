from dataclasses import field

from pydantic import BaseModel, EmailStr, Field
from typing import Optional


class ContactRequestDto(BaseModel):
    name: str = Field(..., min_length=2, max_length=100, description="Имя отправителя")
    email: EmailStr = Field(..., description="Email для связи")
    phone: Optional[str] = Field(None, max_length=20, description="Телефон (необязательно)")
    message: str = Field(..., min_length=5, description="Текст обращения")

class Config:
    from_attributes = True