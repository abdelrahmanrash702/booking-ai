import json
import re
from pathlib import Path
from datetime import datetime, date, time
from db import (
    log_event,
    confirm_and_create_booking,
    get_user_active_bookings,
    cancel_booking_by_id,
    get_owner_daily_summary,
    update_booking_status
)
from engine.availability import is_slot_available, get_smart_alternatives

# Load Business Configuration
CONFIG_PATH = Path(__file__).parent.parent / "business_config.json"
with open(CONFIG_PATH, "r", encoding="utf-8") as f:
    BUSINESS_CONFIG = json.load(f)


def handle_owner_message(owner_id: str, text: str) -> dict:
    """Processes commands coming directly from the Business Owner (Phase 4)."""
    clean_text = text.strip().lower()
    business_id = BUSINESS_CONFIG.get("business_id", 1)

    # --- Stage 4: Ground Truth Loop ---
    match = re.match(r'^(تم|غياب)\s+(\d+)$', clean_text)
    if match:
        action = match.group(1)
        booking_id = int(match.group(2))

        new_status = "completed" if action == "تم" else "no_show"
        success = update_booking_status(booking_id, new_status)

        if success:
            log_event(owner_id, "OWNER_GROUND_TRUTH", text, new_status.upper(), f"Booking #{booking_id}")
            reply_msg = f"✅ تم تسجيل الحجز رقم {booking_id} كـ {'مكتمل' if new_status == 'completed' else 'غياب'}."
            return {"role": "owner", "reply": reply_msg}
        else:
            return {"role": "owner", "reply": f"❌ عفواً، مفيش حجز بالرقم ده ({booking_id})."}

    # --- Stage 3, 5, & 7: Summary Request (On-demand query) ---
    if any(cmd in clean_text for cmd in ["تقرير", "summary", "stats", "/today"]):
        summary = get_owner_daily_summary(business_id=business_id)

        reply = (
            f"👑 أهلاً بك يا فندم! تقرير اليوم ({summary['date']}):\n"
            f"- الحجوزات المؤكدة حالياً: {summary['bookings']}\n"
            f"- تمت بنجاح (مكتمل): {summary['completed']}\n"
            f"- الإلغاءات: {summary['cancellations']}\n"
            f"- الغياب الفعلي: {summary['actual_no_shows']}\n"
            f"- مخاطر الغياب (تم رصدها آلياً): {summary['no_show_risks']}"
        )
        log_event(owner_id, "OWNER_COMMAND_SUMMARY", text, "SUCCESS", f"Business #{business_id}")
        return {"role": "owner", "reply": reply}

    # Default fallback for owner
    log_event(owner_id, "OWNER_COMMAND_UNKNOWN", text, "HANDLED", f"Business #{business_id}")
    return {
        "role": "owner",
        "reply": "أهلاً بك يا فندم! لعرض الإحصائيات اكتب 'تقرير'. لتسجيل حالة حجز، اكتب 'تم [رقم الحجز]' أو 'غياب [رقم الحجز]'."
    }


def process_user_message(customer_id: str, user_text: str, extracted_data: dict) -> dict:
    """
    Customer Conversation Orchestrator:
    Handles booking, confirmation, cancellations, and reschedules.
    """
    intent = extracted_data.get("intent")

    # --- Case 1: Cancel ---
    if intent == "cancel":
        bookings = get_user_active_bookings(customer_id)
        if not bookings:
            return {
                "state": "IDLE",
                "reply": "معندكش أي مواعيد حالياً عشان نلغيها."
            }

        if len(bookings) == 1:
            booking_id = bookings[0]["id"]
            start_dt = datetime.fromisoformat(bookings[0]["start_time"])

            cancel_booking_by_id(booking_id)
            log_event(customer_id, intent, user_text, "CANCELLED", f"Booking #{booking_id} cancelled")

            return {
                "state": "IDLE",
                "reply": f"تم إلغاء ميعادك يوم {start_dt.strftime('%Y-%m-%d')} الساعة {start_dt.strftime('%H:%M')}. نتمنى نشوفك قريب!"
            }
        else:
            options = "\n".join(
                [f"- ميعاد يوم {datetime.fromisoformat(b['start_time']).strftime('%Y-%m-%d %H:%M')}" for b in bookings])
            return {
                "state": "AWAITING_CANCEL_CHOICE",
                "reply": f"عندك أكتر من ميعاد. تحب تلغي أنهي واحد فيهم؟\n{options}"
            }

    # --- Case 2: Reschedule ---
    elif intent == "reschedule":
        bookings = get_user_active_bookings(customer_id)
        if not bookings:
            return {
                "state": "IDLE",
                "reply": "معندكش مواعيد سابقة عشان نعدلها. تحب نحجز ميعاد جديد؟"
            }

        new_date_str = extracted_data.get("date")
        new_time_str = extracted_data.get("time")

        if not new_date_str or not new_time_str:
            return {
                "state": "IDLE",
                "reply": "تمام، تحب نأجل الميعاد لإمتى بالظبط؟"
            }

        old_booking = bookings[0]
        cancel_booking_by_id(old_booking["id"])
        log_event(customer_id, "CANCEL_FOR_RESCHEDULE", user_text, "CANCELLED",
                  f"Cancelled #{old_booking['id']} for reschedule")

        extracted_data["intent"] = "book"
        return process_user_message(customer_id, user_text, extracted_data)

    # --- Case 3: New Booking Request ---
    elif intent == "book":
        req_date_str = extracted_data.get("date")
        req_time_str = extracted_data.get("time")
        service_id = extracted_data.get("service_id", 1)

        req_date = date.fromisoformat(req_date_str)
        req_time = time.fromisoformat(req_time_str)
        target_dt = datetime.combine(req_date, req_time)

        if is_slot_available(req_date, req_time, service_id):
            log_event(customer_id, intent, user_text, "PROPOSED", f"Slot open: {target_dt}")
            return {
                "state": "AWAITING_CONFIRMATION",
                "proposed_slot": target_dt.isoformat(),
                "service_id": service_id,
                "reply": f"تمام! ميعاد يوم {req_date.strftime('%Y-%m-%d')} الساعة {req_time.strftime('%H:%M')} متاح. تحب نأكد الحجز؟"
            }

        alts = get_smart_alternatives(req_date, req_time, service_id)

        if alts["is_req_date_fully_booked"]:
            log_event(customer_id, intent, user_text, "DATE_FULL", f"Date {req_date} full")
            first_avail = alts["first_available_overall"]
            return {
                "state": "IDLE",
                "reply": f"للأسف اليوم ده مفيش فيه أي مواعيد متبقية. أول ميعاد متاح هيكون يوم {first_avail.strftime('%Y-%m-%d')} الساعة {first_avail.strftime('%H:%M')}. تحب تحجزه؟"
            }
        else:
            log_event(customer_id, intent, user_text, "CONFLICT_PROPOSED", "Alternatives offered")
            same_day = alts['same_date_alt'].strftime('%H:%M') if alts['same_date_alt'] else None
            diff_day = alts['diff_date_alt'].strftime('%Y-%m-%d %H:%M') if alts['diff_date_alt'] else None

            return {
                "state": "AWAITING_CONFIRMATION",
                "reply": f"الميعاد ده للأسف حجزوه. بس عندي متاح نفس اليوم الساعة {same_day}، أو يوم {diff_day}. أنسبلك أنهي واحد؟"
            }

    # --- Case 4: Confirmation Step ---
    elif intent == "confirm":
        proposed_slot_str = extracted_data.get("proposed_slot")
        if not proposed_slot_str:
            return {
                "state": "IDLE",
                "reply": "يا ريت توضحلي الميعاد اللي حابب تحجزه الأول؟"
            }

        proposed_dt = datetime.fromisoformat(proposed_slot_str)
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

    # Default Fallback
    return {
        "state": "IDLE",
        "reply": "أهلاً بك! إزاي أقدر أساعدك في حجز ميعادك النهاردة؟"
    }


def route_incoming_message(sender_id: str, user_text: str, extracted_data: dict) -> dict:
    """
    STAGE 2 ROUTER: Checks whether sender_id is the registered Owner or a Customer.
    Routes customers to process_user_message() and owners to handle_owner_message().
    """
    owner_chat_id = str(BUSINESS_CONFIG.get("owner_chat_id", ""))

    if str(sender_id) == owner_chat_id:
        return handle_owner_message(sender_id, user_text)

    response = process_user_message(sender_id, user_text, extracted_data)
    response["role"] = "customer"
    return response