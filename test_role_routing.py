from engine.orchestrator import route_incoming_message

# 1. Simulate message from CUSTOMER
customer_msg = route_incoming_message(
    sender_id="customer_phone_999",
    user_text="عايز أحجز بكرة الساعة 3",
    extracted_data={"intent": "book", "date": "2026-07-23", "time": "15:00", "service_id": 1}
)
print("--- CUSTOMER ROUTE RESULT ---")
print(f"Role Detected: {customer_msg.get('role')}")
print(f"Reply: {customer_msg.get('reply')}\n")

# 2. Simulate message from BUSINESS OWNER
owner_msg = route_incoming_message(
    sender_id="OWNER_CHAT_123",
    user_text="عايز التقرير",
    extracted_data={}
)
print("--- OWNER ROUTE RESULT ---")
print(f"Role Detected: {owner_msg.get('role')}")
print(f"Reply: {owner_msg.get('reply')}")