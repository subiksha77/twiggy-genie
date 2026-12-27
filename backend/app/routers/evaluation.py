"""
Evaluation router.
Provides /api/eval/token (alias for the eval-token auth endpoint).
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import EvalTokenRequest, EvalTokenResponse
from app.routers.auth import eval_token as _eval_token

router = APIRouter(prefix="/api/eval", tags=["Evaluation"])


@router.post("/token", response_model=EvalTokenResponse)
def eval_token_alias(
    payload: EvalTokenRequest,
    db: Session = Depends(get_db),
):
    """
    Official evaluation token endpoint.
    Creates a fresh user and returns a bearer token for automated testing.

    Example:
    POST /api/eval/token
    {
        "diet": "veg",
        "allergens": ["peanut"],
        "city": "Bengaluru",
        "budget": 500
    }
    Returns: {"token": "eyJhbGciOiJIUzI1NiJ9..."}
    """
    return _eval_token(payload, db)
