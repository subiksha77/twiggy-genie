"""
AI Agent router – handles chat messages from the frontend.
"""

from typing import List
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.dependencies import get_current_user
from app.services.agent_service import run_agent

router = APIRouter(prefix="/api/agent", tags=["AI Agent"])


class ChatMessage(BaseModel):
    role: str   # "user" or "assistant"
    content: str


class ChatRequest(BaseModel):
    message: str
    history: List[ChatMessage] = []


@router.post("/chat")
def chat(
    payload: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Process a chat message through the Gemini AI agent.
    The agent uses tool calling to interact with the food ordering system.
    """
    # Convert history format
    history = [{"role": msg.role, "content": msg.content} for msg in payload.history]

    result = run_agent(
        message=payload.message,
        history=history,
        db=db,
        user=current_user,
    )

    return {
        "response": result["response"],
        "tool_calls": result["tool_calls"],
        "user_diet": current_user.diet,
        "user_allergens": current_user.allergens or [],
    }
