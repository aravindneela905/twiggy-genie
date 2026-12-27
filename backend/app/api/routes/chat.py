
"""Authenticated conversational ordering endpoint."""
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import CurrentUser
from app.core.database import get_db
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.agent.orchestrator import (
    ChatAgent,
    ChatConfigurationError,
    ChatConversationAccessError,
    ChatProviderError,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/chat", tags=["chat"])
chat_agent = ChatAgent()

@router.post("", response_model=ChatResponse)
async def send_chat_message(
    request: ChatRequest,
    user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> ChatResponse:
    if user.profile is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User profile is unavailable",
        )

    try:
        conversation_id = request.conversation_id
        if request.conversation_id is not None:
            conversation_id = chat_agent.restore_conversation(
                db,
                user.id,
                request.conversation_id,
            )

        response = await chat_agent.respond(
            user=user,
            profile=user.profile,
            message=request.message.strip(),
            conversation_id=conversation_id,
        )

        chat_agent.persist_conversation(
            db,
            user.id,
            response.conversation_id,
        )
        return response

    except ChatConversationAccessError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation is not available.",
        ) from None

    except ChatConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from None

    except ChatProviderError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from None


    except Exception:
        logger.exception("Chat request failed")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The assistant is temporarily unavailable. Please try again.",
        ) from None
