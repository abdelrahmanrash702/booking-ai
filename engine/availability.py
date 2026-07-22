import json
from pathlib import Path
from datetime import datetime, date, time, timedelta
from db import get_bookings_for_date

# Load configuration file (Stage 7)
CONFIG_PATH = Path(__file__).parent.parent / "business_config.json"
with open(CONFIG_PATH, "r", encoding="utf-8") as f:
    BUSINESS_CONFIG = json.load(f)


def get_service_duration(service_id: int) -> int:
    """Fetches service duration dynamically from config."""
    services = BUSINESS_CONFIG.get("services", {})
    service = services.get(str(service_id), services.get("1"))
    return service.get("duration_minutes", 30)


def is_slot_available(req_date: date, req_time: time, service_id: int) -> bool:
    """Checks if a requested slot fits working hours and avoids conflicts."""
    duration = get_service_duration(service_id)
    req_start = datetime.combine(req_date, req_time)
    req_end = req_start + timedelta(minutes=duration)

    # Check config working hours
    hours = BUSINESS_CONFIG.get("working_hours", {})
    work_start = time.fromisoformat(hours.get("start", "09:00"))
    work_end = time.fromisoformat(hours.get("end", "17:00"))

    if req_time < work_start or req_end.time() > work_end:
        return False

    # Check existing bookings for overlap
    existing_bookings = get_bookings_for_date(req_date)
    for booking in existing_bookings:
        b_start = booking["start"]
        b_end = booking["end"]
        # Overlap condition
        if max(req_start, b_start) < min(req_end, b_end):
            return False

    return True


def get_smart_alternatives(req_date: date, req_time: time, service_id: int) -> dict:
    """Generates same-day or next-day alternatives if a slot is blocked."""
    duration = get_service_duration(service_id)
    hours = BUSINESS_CONFIG.get("working_hours", {})
    work_start = time.fromisoformat(hours.get("start", "09:00"))
    work_end = time.fromisoformat(hours.get("end", "17:00"))

    existing_bookings = get_bookings_for_date(req_date)

    # Simple alternative scanner across the day
    same_date_alt = None
    curr_time = work_start
    while curr_time < work_end:
        if is_slot_available(req_date, curr_time, service_id):
            same_date_alt = curr_time
            break
        curr_time = (datetime.combine(req_date, curr_time) + timedelta(minutes=duration)).time()

    is_req_date_fully_booked = (same_date_alt is None)

    # Fallback to next day if fully booked
    first_available_overall = None
    diff_date_alt = None
    if is_req_date_fully_booked:
        next_date = req_date + timedelta(days=1)
        # Search next day
        nxt_time = work_start
        while nxt_time < work_end:
            if is_slot_available(next_date, nxt_time, service_id):
                diff_date_alt = datetime.combine(next_date, nxt_time)
                first_available_overall = diff_date_alt
                break
            nxt_time = (datetime.combine(next_date, nxt_time) + timedelta(minutes=duration)).time()

    return {
        "is_req_date_fully_booked": is_req_date_fully_booked,
        "same_date_alt": datetime.combine(req_date, same_date_alt) if same_date_alt else None,
        "diff_date_alt": diff_date_alt,
        "first_available_overall": first_available_overall
    }