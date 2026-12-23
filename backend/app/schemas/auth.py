"""Auth and evaluation token schemas."""

from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(default="", max_length=120)
    city: str = Field(default="Bengaluru", max_length=60)
    diet: str = Field(default="nonveg")
    allergens: list[str] = Field(default_factory=list)
    default_budget: int = Field(default=1000, gt=0, le=100000)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    email: str


class EvalTokenRequest(BaseModel):
    """Exact evaluation token contract — no extra fields required."""

    diet: str = "nonveg"
    allergens: list[str] = Field(default_factory=list)
    city: str = "Bengaluru"
    budget: int | None = Field(default=1000, gt=0, le=100000)


class EvalTokenResponse(BaseModel):
    """Exact evaluation token response contract."""

    token: str
