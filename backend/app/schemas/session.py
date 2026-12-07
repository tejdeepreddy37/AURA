from datetime import datetime
from typing import Optional
from pydantic import BaseModel

class SessionCreate(BaseModel):
    pass

class SessionResponse(BaseModel):
    session_id: str
    user_id: Optional[str] = None
    created_at: datetime
    updated_at: datetime
