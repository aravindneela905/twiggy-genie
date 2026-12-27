"""Authentication and profile API schemas."""

import re
from decimal import Decimal
from typing import Annotated

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.models.entities import DietaryPreference

EmailValue = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=320)]
PasswordValue = Annotated[str, StringConstraints(min_length=8, max_length=256)]
CityValue = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
AddressValue = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]


def _email(value: str) -> str:
    normalized = value.strip().casefold()
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", normalized):
        raise ValueError("A valid email address is required")
    return normalized


def _allergens(values: list[str]) -> list[str]:
    normalized = [value.strip().casefold() for value in values]
    if any(not value or len(value) > 80 for value in normalized):
        raise ValueError("Allergens must be non-empty strings of at most 80 characters")
    return list(dict.fromkeys(normalized))


class SignupRequest(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    email: EmailValue
    password: PasswordValue
    city: CityValue
    delivery_address: AddressValue = Field(validation_alias=AliasChoices("delivery_address", "address"))
    dietary_preference: DietaryPreference
    allergens: list[str] = Field(default_factory=list)
    default_budget_inr: Decimal | None = Field(default=None, ge=0, max_digits=10, decimal_places=2)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return _email(value)

    @field_validator("allergens")
    @classmethod
    def normalize_allergens(cls, values: list[str]) -> list[str]:
        return _allergens(values)


class LoginRequest(BaseModel):
    email: EmailValue
    password: PasswordValue

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return _email(value)


class EvaluationTokenRequest(BaseModel):
    diet: DietaryPreference
    allergens: list[str] = Field(default_factory=list)
    city: CityValue
    budget: Decimal = Field(ge=0, max_digits=10, decimal_places=2)

    @field_validator("allergens")
    @classmethod
    def normalize_allergens(cls, values: list[str]) -> list[str]:
        return _allergens(values)


class ProfileUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)] | None = None
    delivery_address: AddressValue | None = None
    city: CityValue | None = None
    dietary_preference: DietaryPreference | None = None
    allergens: list[str] | None = None
    default_budget_inr: Decimal | None = Field(default=None, ge=0, max_digits=10, decimal_places=2)

    @field_validator("allergens")
    @classmethod
    def normalize_allergens(cls, values: list[str] | None) -> list[str] | None:
        return _allergens(values) if values is not None else None


class ProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: str
    name: str
    email: str
    delivery_address: str | None
    city: str | None
    dietary_preference: DietaryPreference
    allergens: list[str]
    default_budget_inr: Decimal | None


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: ProfileResponse


class EvaluationTokenResponse(BaseModel):
    token: str
