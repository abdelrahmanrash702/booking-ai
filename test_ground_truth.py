from engine.orchestrator import route_incoming_message
from db import add_booking, get_connection
from datetime import datetime

# 1. Seed the database with a dummy booking (Booking ID will be 999 for testing)
with get_connection() as conn:
    conn.execute("DELETE FROM bookings")
    # Force insert ID 999
    conn.execute(
        "INSERT INTO bookings (id, customer_id, service_id, start_time, end_time, status) VALUES (?, ?, ?, ?, ?, ?)",
        (999, "customer_xyz", 1, datetime.now().isoformat(), datetime.now().isoformat(), "confirmed")
    )

# 2. Owner marks booking 999 as a No-Show
print("--- OWNER SENDS: 'غياب 999' ---")
response_1 = route_incoming_message(
    sender_id="OWNER_CHAT_123",
    user_text="غياب 999",
    extracted_data={}
)
print(response_1['reply'])

# 3. Owner pulls the daily report
print("\n--- OWNER SENDS: 'تقرير' ---")
response_2 = route_incoming_message(
    sender_id="OWNER_CHAT_123",
    user_text="تقرير",
    extracted_data={}
)
print(response_2['reply'])