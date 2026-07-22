from datetime import datetime, timedelta
from db import add_booking, get_connection, get_owner_daily_summary, log_event
from engine.scheduler import send_daily_owner_summary_job

# Clean and seed test data for today
with get_connection() as conn:
    conn.execute("DELETE FROM bookings")
    conn.execute("DELETE FROM audit_logs")

now = datetime.now()
today_start = now + timedelta(hours=2)
today_end = today_start + timedelta(minutes=30)

# Add a confirmed booking for today
add_booking("customer_alpha", 1, today_start, today_end, status="confirmed")
# Add a cancellation for today
add_booking("customer_beta", 1, today_start, today_end, status="cancelled")

# Log a dummy risk flag
log_event("customer_alpha", "NUDGE_SENT", "Test nudge", "NUDGE", "Booking ID #1")

# Test summary generation
print("--- TESTING OWNER SUMMARY QUERY ---")
summary = get_owner_daily_summary()
print(summary)

print("\n--- TESTING OWNER SUMMARY JOB DISPATCH ---")
send_daily_owner_summary_job()