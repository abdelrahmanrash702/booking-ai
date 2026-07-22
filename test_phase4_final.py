from engine.orchestrator import route_incoming_message
from engine.scheduler import send_daily_owner_summary_job, start_reminder_scheduler

print("--- TEST 1: ON-DEMAND QUERY (Stage 7) ---")
# Simulating the owner asking for the report using the new "/today" command
response = route_incoming_message(
    sender_id="OWNER_CHAT_123",
    user_text="/today",
    extracted_data={}
)
print(response['reply'])

print("\n--- TEST 2: SCHEDULER BOOT & JOB CONFIG (Stage 6) ---")
# 1. Boot the scheduler to ensure it successfully reads "20:00" from the JSON
scheduler = start_reminder_scheduler()

# 2. Manually fire the job function to prove it dynamically fetches today's data
print("\n[Manually triggering the daily scheduled job...]")
send_daily_owner_summary_job(business_id=1, owner_chat_id="OWNER_CHAT_123")

# Shut down the test scheduler cleanly
scheduler.shutdown()