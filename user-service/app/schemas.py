from typing import Annotated, Literal

from pydantic import BaseModel, EmailStr, SecretStr, StringConstraints

Password = Annotated[SecretStr, StringConstraints(min_length=12, max_length=128)]
UserRole = Literal["user", "admin"]


class RegisterRequest(BaseModel):
    email: EmailStr
    password: Password


class LoginRequest(BaseModel):
    email: EmailStr
    password: Password


class UserResponse(BaseModel):
    email: EmailStr
    role: UserRole


class LoginResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"]
    expires_in: int
    user: UserResponse
