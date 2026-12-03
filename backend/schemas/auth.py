"""
CareTrace – Pydantic schemas for authentication.
"""

import re
from typing import Optional
from pydantic import BaseModel, EmailStr, Field, field_validator


class PatientRegister(BaseModel):
    name: str = Field(min_length=2, max_length=100, description="Full name")
    email: EmailStr = Field(description="Email address (used for login)")
    mobile: Optional[str] = Field(default=None, description="Mobile number (optional)")
    password: str = Field(min_length=8, description="Password (minimum 8 characters)")

    @field_validator("mobile")
    @classmethod
    def validate_mobile(cls, v):
        if v is not None and v.strip():
            cleaned = re.sub(r"[\s\-\(\)]", "", v)
            if not re.match(r"^\+?\d{7,15}$", cleaned):
                raise ValueError("Invalid mobile number format.")
        return v


class PatientLogin(BaseModel):
    email: EmailStr
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    patient_id: str
    name: str


class PatientProfile(BaseModel):
    id: str
    name: str
    email: str
    mobile: Optional[str] = None
    created_at: str
