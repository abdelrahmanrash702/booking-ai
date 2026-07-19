from pydantic import BaseModel
from typing import Optional, Dict
from schemas.booking import ExtractedRequest

class ConversationState(BaseModel):
    chat_id: str
    current_request: Optional[ExtractedRequest] = None
    last_bot_message: Optional[str] = None

# A simple in-memory database to store state per user
# In production, this would be a Redis or SQL database
user_sessions: Dict[str, ConversationState] = {}