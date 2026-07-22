from engine.orchestrator import route_incoming_message
from db import get_connection
from datetime import datetime

def reset_database_for_testing():
    """Wipes bookings to simulate different environments."""
    with get_connection() as conn:
        conn.execute("DELETE FROM bookings")

print("========== STAGE 8 TEST SUITE ==========\n")

# ---------------------------------------------------------
# SCENARIO A: Zero-Booking Day
# ---------------------------------------------------------
print("--- SCENARIO A: Zero-Booking Day ---")
reset_database_for_testing()
response = route_incoming_message("OWNER_CHAT_123", "/today", {})
print(response['reply'])
print("\n")


# ---------------------------------------------------------
# SCENARIO B: Normal Day (Adding mock bookings)
# ---------------------------------------------------------
print("--- SCENARIO B: Normal Day (2 Bookings) ---")
with get_connection() as conn:
    # Booking 101: Scheduled
    conn.execute(
        "INSERT INTO bookings (id, customer_id, service_id, start_time, end_time, status) VALUES (?, ?, ?, ?, ?, ?)",
        (101, "cust_A", 1, datetime.now().isoformat(), datetime.now().isoformat(), "confirmed")
    )
    # Booking 102: Scheduled
    conn.execute(
        "INSERT INTO bookings (id, customer_id, service_id, start_time, end_time, status) VALUES (?, ?, ?, ?, ?, ?)",
        (102, "cust_B", 2, datetime.now().isoformat(), datetime.now().isoformat(), "confirmed")
    )

response = route_incoming_message("OWNER_CHAT_123", "تقرير", {})
print(response['reply'])
print("\n")


# ---------------------------------------------------------
# SCENARIO C: Owner Marking 'completed' vs 'no_show'
# ---------------------------------------------------------
print("--- SCENARIO C: Ground Truth (Completed vs No-Show) ---")
# Owner marks 101 as complete
res_complete = route_incoming_message("OWNER_CHAT_123", "تم 101", {})
print(f"Owner Command: 'تم 101' -> Bot Reply: {res_complete['reply']}")

# Owner marks 102 as no-show
res_noshow = route_incoming_message("OWNER_CHAT_123", "غياب 102", {})
print(f"Owner Command: 'غياب 102' -> Bot Reply: {res_noshow['reply']}")
print("\n")


# ---------------------------------------------------------
# SCENARIO D: On-Demand Query to Verify Updates
# ---------------------------------------------------------
print("--- SCENARIO D: Final On-Demand Verification ---")
response = route_incoming_message("OWNER_CHAT_123", "summary", {})
print(response['reply'])
print("\n==========================================")