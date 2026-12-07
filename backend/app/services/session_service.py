from datetime import datetime
from sqlalchemy.orm import Session as DbSession
from app.models.session import Session
from app.core.errors import SessionNotFoundError

class SessionService:
    @staticmethod
    def create_session(db: DbSession, user_id: str = None) -> Session:
        session = Session(user_id=user_id)
        db.add(session)
        db.commit()
        db.refresh(session)
        return session

    @staticmethod
    def get_session(db: DbSession, session_id: str) -> Session:
        session = db.query(Session).filter(Session.id == session_id).first()
        if not session:
            raise SessionNotFoundError(session_id)
        return session
