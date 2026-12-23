"""User profile, address, and preference schemas."""

from typing import Any

from pydantic import BaseModel, Field


class ProfileOut(BaseModel):
    user_id: str
    email: str
    full_name: str
    diet: str
    allergens: list[str]
    default_budget: int
    city: str
    is_eval: bool = False


class ProfileUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, max_length=120)
    diet: str | None = None
    allergens: list[str] | None = None
    default_budget: int | None = Field(default=None, gt=0, le=100000)
    city: str | None = Field(default=None, max_length=60)


class AddressCreateRequest(BaseModel):
    label: str = Field(default="Home", max_length=60)
    line1: str = Field(min_length=3, max_length=255)
    city: str = Field(min_length=2, max_length=60)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)
    is_default: bool = True


class AddressOut(BaseModel):
    id: str
    label: str
    line1: str
    city: str
    lat: float
    lng: float
    is_default: bool


class PreferenceUpsertRequest(BaseModel):
    key: str = Field(min_length=1, max_length=80)
    value: dict[str, Any]


class PreferenceOut(BaseModel):
    key: str
    value: dict[str, Any]
