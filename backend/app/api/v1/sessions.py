from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session as DbSession
from app.core.database import get_db
from app.models.auth import User
from app.core.auth_deps import get_optional_current_user
from app.schemas.session import SessionResponse
from app.services.session_service import SessionService

router = APIRouter()

@router.post("", response_model=SessionResponse)
def create_session(
    db: DbSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user)
):
    user_id = current_user.id if current_user else None
    session = SessionService.create_session(db, user_id=user_id)
    return SessionResponse(
        session_id=session.id,
        user_id=session.user_id,
        created_at=session.created_at,
        updated_at=session.updated_at
    )

@router.get("/{session_id}", response_model=SessionResponse)
def get_session(session_id: str, db: DbSession = Depends(get_db)):
    session = SessionService.get_session(db, session_id)
    return SessionResponse(
        session_id=session.id,
        user_id=session.user_id,
        created_at=session.created_at,
        updated_at=session.updated_at
    )
