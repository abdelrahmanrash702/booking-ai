from datetime import datetime, timedelta
from db import add_booking, get_connection
from engine.scheduler import start_reminder_scheduler, schedule_booking_reminders

# 1. Start the persistent scheduler
scheduler = start_reminder_scheduler()

# Clean our tables for a fresh test
with get_connection() as conn:
    conn.execute("DELETE FROM bookings")
    conn.execute("DELETE FROM audit_logs")
    conn.execute("DELETE FROM reminders")

now = datetime.now()

# --- TEST A: Standard Booking (48 hours in the future) ---
print("\n--- TEST A: Standard Booking ---")
future_start = now + timedelta(days=2)
future_end = future_start + timedelta(minutes=30)

booking_id_a = add_booking("user_standard", 1, future_start, future_end)
schedule_booking_reminders(booking_id_a, "user_standard", future_start)
print("Standard Booking successfully routed to scheduler.")


# --- TEST B: Last-Minute Booking (3 hours in the future) ---
print("\n--- TEST B: Last-Minute Booking ---")
soon_start = now + timedelta(hours=3)
soon_end = soon_start + timedelta(minutes=30)

booking_id_b = add_booking("user_last_minute", 1, soon_start, soon_end)
schedule_booking_reminders(booking_id_b, "user_last_minute", soon_start)
print("Last-Minute Booking successfully routed to scheduler.")


# --- CHECK AUDIT LOGS ---
print("\n--- AUDIT LOG RESULTS ---")
with get_connection() as conn:
    logs = conn.execute("SELECT customer_id, intent, status, details FROM audit_logs").fetchall()
    for log in logs:
        print(dict(log))

# Shut down after testing
scheduler.shutdown()