from datetime import datetime, date, time
from db import log_event, confirm_and_create_booking
from engine.availability import is_slot_available, get_smart_alternatives


def process_user_message(customer_id: str, user_text: str, extracted_data: dict) -> dict:
    """
    Stage 8 Orchestrator:
    1. Reads extraction result (from Phase 1)
    2. Runs availability checks (from Phase 2)
    3. Logs the attempt (Stage 9)
    4. Returns state + friendly Arabic response
    """
    intent = extracted_data.get("intent")

    # --- Intent 1: Booking Request ---
    if intent == "book":
        req_date_str = extracted_data.get("date")  # e.g., "2026-07-25"
        req_time_str = extracted_data.get("time")  # e.g., "17:00"
        service_id = extracted_data.get("service_id", 1)

        req_date = date.fromisoformat(req_date_str)
        req_time = time.fromisoformat(req_time_str)
        target_dt = datetime.combine(req_date, req_time)

        # 1. Check direct availability
        if is_slot_available(req_date, req_time, service_id):
            log_event(customer_id, intent, user_text, "PROPOSED", f"Slot available: {target_dt}")
            return {
                "state": "AWAITING_CONFIRMATION",
                "proposed_slot": target_dt,
                "service_id": service_id,
                "reply": f"تمام! ميعاد يوم {req_date.strftime('%Y-%m-%d')} الساعة {req_time.strftime('%H:%M')} متاح. أكد معايا عشان أحجزهولك فوراً؟"
            }

        # 2. Slot taken -> Get smart alternatives
        alts = get_smart_alternatives(req_date, req_time, service_id)

        if alts["is_req_date_fully_booked"]:
            log_event(customer_id, intent, user_text, "DATE_FULL", f"Requested date {req_date} full")
            first_avail = alts['first_available_overall']
            return {
                "state": "IDLE",
                "reply": f"للأسف اليوم ده مفيش فيه أي مواعيد متبقية. أول ميعاد متاح هيكون يوم {first_avail.strftime('%Y-%m-%d')} الساعة {first_avail.strftime('%H:%M')}. تحب تحجزه؟"
            }
        else:
            log_event(customer_id, intent, user_text, "CONFLICT_PROPOSED", "Proposed same-day / diff-day alternatives")
            same_day = alts['same_date_alt'].strftime('%H:%M') if alts['same_date_alt'] else None
            diff_day = alts['diff_date_alt'].strftime('%Y-%m-%d %H:%M') if alts['diff_date_alt'] else None

            return {
                "state": "AWAITING_CONFIRMATION",
                "reply": f"الميعاد ده للأسف حجزوه. بس عندي متاح نفس اليوم الساعة {same_day}، أو يوم {diff_day}. أنسبلك أنهي واحد؟"
            }

    # --- Intent 2: Confirmation ---
    elif intent == "confirm":
        # Pull proposed slot from session state (passed in real-time)
        proposed_dt = extracted_data.get("proposed_slot")
        service_id = extracted_data.get("service_id", 1)

        result = confirm_and_create_booking(customer_id, service_id, proposed_dt)

        if result["success"]:
            log_event(customer_id, intent, user_text, "CONFIRMED", f"Booking ID #{result['booking_id']}")
            return {
                "state": "IDLE",
                "reply": f"تم حجز ميعادك بنجاح! يوم {proposed_dt.strftime('%Y-%m-%d')} الساعة {proposed_dt.strftime('%H:%M')}. تنورنا!"
            }
        else:
            log_event(customer_id, intent, user_text, "RACE_CONDITION_FAIL", "Slot taken right at confirmation")
            return {
                "state": "IDLE",
                "reply": "للأسف حد تاني سبقك وحجز نفس الميعاد ده في آخر لحظة! تحب أقدملك مواعيد تانية بديلة؟"
            }

    return {"state": "IDLE", "reply": "أهلاً بك! إزاي أقدر أساعدك في حجز ميعادك النهاردة؟"}