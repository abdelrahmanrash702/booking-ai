from datetime import date, timedelta
from engine.orchestrator import process_user_message
from db import get_connection

# Clean DB tables for test run
with get_connection() as conn:
    conn.execute("DELETE FROM bookings")
    conn.execute("DELETE FROM audit_logs")

tomorrow_str = (date.today() + timedelta(days=1)).isoformat()

# 1. User asks for a booking
mock_extracted_data = {
    "intent": "book",
    "date": tomorrow_str,
    "time": "14:00",
    "service_id": 1
}

print("--- STEP 1: USER REQUEST ---")
response_1 = process_user_message("user_telegram_123", "عايز أحجز بكره الساعة 2", mock_extracted_data)
print("Bot Reply:", response_1["reply"])
print("State:", response_1["state"])

# 2. User confirms the proposed slot
mock_confirm_data = {
    "intent": "confirm",
    "proposed_slot": response_1["proposed_slot"],
    "service_id": 1
}

print("\n--- STEP 2: USER CONFIRMS ---")
response_2 = process_user_message("user_telegram_123", "تمام أكد الميعاد", mock_confirm_data)
print("Bot Reply:", response_2["reply"])
print("State:", response_2["state"])

# 3. Verify audit log database entry
print("\n--- STEP 3: CHECK AUDIT LOGS ---")
with get_connection() as conn:
    logs = conn.execute("SELECT customer_id, intent, status, details FROM audit_logs").fetchall()
    for log in logs:
        print(dict(log))