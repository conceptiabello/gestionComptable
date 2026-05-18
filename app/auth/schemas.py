from pydantic import BaseModel, EmailStr, Field
from typing import Optional, Literal


class SignUpRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6)
    first_name: str
    last_name: str
    phone: Optional[str] = None
    user_type: str

    activity_type: Optional[str] = None
    legal_form: Optional[str] = None
    wants_accountant_support: Optional[Literal["yes", "no"]] = "no"
    accountant_id: Optional[str] = None


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    new_password: str = Field(min_length=6)
    confirm_password: str = Field(min_length=6)


class AuthResponse(BaseModel):
    message: str