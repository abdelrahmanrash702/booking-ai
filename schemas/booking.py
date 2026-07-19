from pydantic import BaseModel, Field
from typing import List, Optional
from enum import Enum

class Intent(str, Enum):
    BOOKING = "booking"
    CANCEL = "cancel"
    RESCHEDULE = "reschedule"
    FAQ = "faq"
    UNCLEAR = "unclear"

class ExtractedRequest(BaseModel):
    intent: Intent
    service: Optional[str] = None
    date: Optional[str] = None
    time: Optional[str] = None
    confidence: float = Field(..., ge=0.0, le=1.0) # Added confidence
    missing_fields: List[str] = []