"""
Authentication router – registration, login, evaluation token.
"""

import uuid
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.schemas import (
    UserRegister, UserLogin, TokenResponse, UserResponse,
    EvalTokenRequest, EvalTokenResponse
)
from app.security import hash_password, verify_password, create_access_token, ACCESS_TOKEN_EXPIRE_MINUTES
from app.dependencies import get_current_user

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: UserRegister, db: Session = Depends(get_db)):
    """Create a new user account and return an access token."""
    # Check for existing email
    existing = db.query(User).filter(User.email == payload.email).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered.")

    user = User(
        name=payload.name,
        email=payload.email,
        hashed_password=hash_password(payload.password),
        city=payload.city,
        delivery_address=payload.delivery_address,
        diet=payload.diet,
        allergens=payload.allergens,
        default_budget=payload.default_budget,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token({"sub": str(user.id)})
    return TokenResponse(access_token=token, user=UserResponse.model_validate(user))


@router.post("/login", response_model=TokenResponse)
def login(payload: UserLogin, db: Session = Depends(get_db)):
    """Authenticate and return a bearer token."""
    user = db.query(User).filter(User.email == payload.email, User.is_active == True).first()

    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
        )

    token = create_access_token({"sub": str(user.id)})
    return TokenResponse(access_token=token, user=UserResponse.model_validate(user))


@router.post("/logout")
def logout(current_user: User = Depends(get_current_user)):
    """
    Acknowledge logout for authenticated user.
    Tokens are stateless JWTs; clients should discard their stored token.
    """
    return {"message": "Logged out successfully.", "user_id": current_user.id}


@router.get("/me", response_model=UserResponse)
def me(current_user: User = Depends(get_current_user)):
    """Return the authenticated user's profile."""
    return current_user


# ---------------------------------------------------------------------------
# Evaluation Token Endpoint (M1 requirement)
# ---------------------------------------------------------------------------
@router.post("/eval-token", response_model=EvalTokenResponse, tags=["Evaluation"])
def eval_token(
    payload: EvalTokenRequest,
    db: Session = Depends(get_db),
):
    """
    Create a fresh evaluation user and return a bearer token.
    Used by the automated evaluation script – no manual registration needed.

    POST /api/auth/eval-token
    {
        "diet": "veg",
        "allergens": ["peanut"],
        "city": "Bengaluru",
        "budget": 500
    }
    """
    # Create a unique throwaway user for each eval run
    unique_email = f"eval_{uuid.uuid4().hex[:12]}@twiggy-eval.internal"
    unique_password = uuid.uuid4().hex  # random, never used again

    user = User(
        name="Eval User",
        email=unique_email,
        hashed_password=hash_password(unique_password),
        city=payload.city,
        diet=payload.diet,
        allergens=payload.allergens,
        default_budget=payload.budget,
        is_eval_user=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token({"sub": str(user.id)})
    return EvalTokenResponse(token=token)
