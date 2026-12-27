"""Contest evaluation-token endpoint."""

import secrets
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import create_access_token, hash_password
from app.models.entities import User, UserProfile
from app.schemas.auth import EvaluationTokenRequest, EvaluationTokenResponse

router = APIRouter(prefix="/eval", tags=["evaluation"])


@router.post("/token", response_model=EvaluationTokenResponse)
def create_evaluation_token(
    payload: EvaluationTokenRequest,
    db: Annotated[Session, Depends(get_db)],
) -> EvaluationTokenResponse:
    user_id = uuid.uuid4()
    user = User(
        id=user_id,
        email=f"eval-{user_id.hex}@evaluation.twiggy.invalid",
        password_hash=hash_password(secrets.token_urlsafe(32)),
    )
    db.add(user)
    db.add(
        UserProfile(
            user_id=user_id,
            name="Evaluation User",
            delivery_address=None,
            city=payload.city,
            dietary_preference=payload.diet,
            allergens=payload.allergens,
            default_budget_inr=payload.budget,
        )
    )
    db.commit()
    token = create_access_token(user_id)
    return EvaluationTokenResponse(token=token)
