import json
from datetime import datetime, date, time, timedelta
from pathlib import Path
from db import get_bookings_for_date

BASE_DIR = Path(__file__).parent.parent
SERVICES_FILE = BASE_DIR / "config" / "services.json"
SCHEDULES_FILE = BASE_DIR / "config" / "schedules.json"

with open(SERVICES_FILE, "r", encoding="utf-8") as f:
    SERVICES_CONFIG = json.load(f)

with open(SCHEDULES_FILE, "r", encoding="utf-8") as f:
    SCHEDULES_CONFIG = json.load(f)


def get_service_duration(service_id: int) -> int:
    for svc in SERVICES_CONFIG.get("services", []):
        if svc["id"] == service_id:
            return svc["duration_minutes"]
    return 30


def get_business_hours(req_date: date):
    day_of_week = req_date.weekday()
    for hours in SCHEDULES_CONFIG.get("business_hours", []):
        if hours["day_of_week"] == day_of_week:
            open_time = datetime.strptime(hours["open_time"], "%H:%M:%S").time()
            close_time = datetime.strptime(hours["close_time"], "%H:%M:%S").time()
            return open_time, close_time
    return None, None


def is_slot_available(req_date: date, req_time: time, service_id: int) -> bool:
    if req_date < date.today():
        return False

    open_time, close_time = get_business_hours(req_date)
    if not open_time or not close_time:
        return False

    if req_time < open_time:
        return False

    duration_mins = get_service_duration(service_id)
    start_datetime = datetime.combine(req_date, req_time)
    end_datetime = start_datetime + timedelta(minutes=duration_mins)
    close_datetime = datetime.combine(req_date, close_time)

    if end_datetime > close_datetime:
        return False

    # Overlap check against database
    existing_bookings = get_bookings_for_date(req_date)
    for booking in existing_bookings:
        # Check standard interval overlap condition
        if start_datetime < booking["end"] and end_datetime > booking["start"]:
            return False

    return True


def get_smart_alternatives(req_date: date, req_time: time, service_id: int) -> dict:
    """
    Returns structured alternatives:
    1. Same date, different time (closest to requested).
    2. Different date, same time (closest next day).
    3. First available slot overall (if the requested date is totally booked/closed).
    """
    target_dt = datetime.combine(req_date, req_time)

    same_date_alt = None
    diff_date_alt = None
    first_available_overall = None

    # --- 1. Same Date, Different Time ---
    same_day_slots = get_available_slots(req_date, service_id)
    if same_day_slots:
        # Sort by closeness to the requested time
        same_day_slots.sort(key=lambda slot: abs((slot - target_dt).total_seconds()))
        # Grab the first one that ISN'T the requested time
        for slot in same_day_slots:
            if slot != target_dt:
                same_date_alt = slot
                break

    # --- 2. Different Date, Same Time ---
    curr_date = req_date + timedelta(days=1)
    for _ in range(14):  # Look up to 2 weeks ahead
        if is_slot_available(curr_date, req_time, service_id):
            diff_date_alt = datetime.combine(curr_date, req_time)
            break
        curr_date += timedelta(days=1)

    # --- 3. Fully Booked Fallback ---
    # If the requested day is completely wiped out, find the absolute next available slot
    if not same_day_slots:
        curr_date = req_date + timedelta(days=1)
        for _ in range(14):
            slots = get_available_slots(curr_date, service_id)
            if slots:
                first_available_overall = slots[0]
                break
            curr_date += timedelta(days=1)

    return {
        "is_req_date_fully_booked": len(same_day_slots) == 0,
        "same_date_alt": same_date_alt,
        "diff_date_alt": diff_date_alt,
        "first_available_overall": first_available_overall
    }


def get_available_slots(req_date: date, service_id: int) -> list[datetime]:
    if req_date < date.today():
        return []

    open_time, close_time = get_business_hours(req_date)
    if not open_time or not close_time:
        return []

    duration_mins = get_service_duration(service_id)
    slots = []

    current_time = datetime.combine(req_date, open_time)
    close_datetime = datetime.combine(req_date, close_time)
    step = timedelta(minutes=30)

    existing_bookings = get_bookings_for_date(req_date)

    while current_time + timedelta(minutes=duration_mins) <= close_datetime:
        candidate_end = current_time + timedelta(minutes=duration_mins)

        # Check overlap
        is_overlapping = any(
            current_time < b["end"] and candidate_end > b["start"]
            for b in existing_bookings
        )

        if not is_overlapping:
            slots.append(current_time)

        current_time += step

    return slots