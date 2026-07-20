from datetime import datetime, time
from typing import Literal
from pydantic import BaseModel

class Service(BaseModel):
    id: int
    name: str
    duration_minutes: int

class BusinessHours(BaseModel):
    day_of_week: int  # 0=Monday
    open_time: time
    close_time: time

class Booking(BaseModel):
    id: int
    customer_id: str
    service_id: int
    start_time: datetime
    end_time: datetime
    status: Literal["confirmed", "cancelled", "completed", "no_show"]