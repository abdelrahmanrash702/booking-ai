from datetime import date, time
from pydantic import BaseModel

class BusinessOwner(BaseModel):
    business_id: int
    telegram_chat_id: str
    summary_send_time: time = time(20, 0)

class DailySummary(BaseModel):
    business_id: int
    date: date
    bookings_today: int
    cancellations_today: int
    no_show_risks: int
    completed: int = 0