import json
from datetime import datetime, timedelta
from pathlib import Path
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore
import os
import requests

DB_PATH = Path(__file__).parent.parent / "booking.db"
CONFIG_PATH = Path(__file__).parent.parent / "business_config.json"

jobstores = {
    'default': SQLAlchemyJobStore(url=f'sqlite:///{DB_PATH}')
}

scheduler = BackgroundScheduler(jobstores=jobstores)


def send_initial_reminder_job(booking_id: int, customer_id: str, reminder_id: int):
    """Fired exactly 24h before the appointment."""
    from db import mark_reminder_sent, log_event

    msg = "تذكير بكرة ميعادك! تحب تأكد الحجز ولا في تغيير؟"
    log_event(customer_id, "REMINDER_SENT", msg, "SENT", f"Initial Reminder #{reminder_id}")
    mark_reminder_sent(reminder_id)
    print(f"[SCHEDULER] Sent INITIAL reminder for booking #{booking_id}")


def evaluate_and_send_nudge_job(booking_id: int, customer_id: str, reminder_id: int, start_time_iso: str):
    """Fired 12h before appointment. Evaluates if nudge is still valid."""
    from db import log_event, mark_reminder_sent
    start_time = datetime.fromisoformat(start_time_iso)
    now = datetime.now()

    if start_time - now < timedelta(hours=2):
        log_event(customer_id, "NUDGE_SKIPPED", "Past 2h cutoff", "CUTOFF", f"Nudge #{reminder_id}")
        return

    msg = "عشان نأكد حجزك لسه محتاجين ردك. الميعاد هيتلغي لو مفيش تأكيد."
    log_event(customer_id, "NUDGE_SENT", msg, "NUDGE", f"Nudge Reminder #{reminder_id}")
    mark_reminder_sent(reminder_id)
    print(f"[SCHEDULER] Sent NUDGE for booking #{booking_id}")


def schedule_booking_reminders(booking_id: int, customer_id: str, start_time: datetime):
    """Analyzes the start_time and schedules jobs directly into the SQLite store."""
    from db import create_reminder, log_event
    now = datetime.now()
    lead_time = timedelta(hours=24)

    if start_time - now < lead_time:
        log_event(
            customer_id=customer_id,
            intent="REMINDER_SKIPPED",
            raw_message="Booking too close to start time",
            status="too-late-for-reminder",
            details=f"Booking ID #{booking_id}"
        )
        print(f"[SCHEDULER] Skipped 24h reminder for last-minute booking #{booking_id}")
        return

    initial_time = start_time - lead_time
    rem_initial_id = create_reminder(booking_id, "initial", initial_time)
    scheduler.add_job(
        send_initial_reminder_job,
        trigger='date',
        run_date=initial_time,
        args=[booking_id, customer_id, rem_initial_id],
        id=f'initial_{booking_id}',
        replace_existing=True
    )

    nudge_time = start_time - timedelta(hours=12)
    rem_nudge_id = create_reminder(booking_id, "nudge", nudge_time)
    scheduler.add_job(
        evaluate_and_send_nudge_job,
        trigger='date',
        run_date=nudge_time,
        args=[booking_id, customer_id, rem_nudge_id, start_time.isoformat()],
        id=f'nudge_{booking_id}',
        replace_existing=True
    )
    print(f"[SCHEDULER] Saved persistent jobs for booking #{booking_id}")


def send_daily_owner_summary_job(business_id: int, owner_chat_id: str):
    """
    Phase 4 - Stage 6 & 9: Fired daily to compile and dispatch the operational summary.
    Now actively wired into the Telegram API to push the real message.
    """
    from db import get_owner_daily_summary, log_event

    summary = get_owner_daily_summary(business_id=business_id)

    owner_msg = (
        f"📊 التقرير التلقائي ({summary['date']}):\n"
        f"- الحجوزات المؤكدة: {summary['bookings']}\n"
        f"- تمت بنجاح (مكتمل): {summary['completed']}\n"
        f"- الإلغاءات: {summary['cancellations']}\n"
        f"- الغياب الفعلي: {summary['actual_no_shows']}\n"
        f"- مخاطر الغياب: {summary['no_show_risks']}"
    )

    log_event(
        customer_id=owner_chat_id,
        intent="DAILY_SUMMARY",
        raw_message=owner_msg,
        status="SENT",
        details=f"Summary stats for {summary['date']}"
    )

    # Stage 9: Wire in the real Telegram send
    bot_token = os.getenv("TELEGRAM_BOT_TOKEN")
    if bot_token and owner_chat_id != "OWNER_CHAT_123":
        url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        try:
            response = requests.post(url, json={"chat_id": owner_chat_id, "text": owner_msg})
            response.raise_for_status()
            print(f"[SCHEDULER] Successfully pushed daily summary to Telegram for Biz #{business_id}.")
        except Exception as e:
            print(f"[SCHEDULER] Failed to send Telegram message: {e}")
    else:
        print(f"\n[MOCK TELEGRAM DISPATCH - Token missing or dummy ID used]\n{owner_msg}\n")


def start_reminder_scheduler():
    # Load config to configure daily recurring jobs per business
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        config = json.load(f)

    business_id = config.get("business_id", 1)
    owner_chat_id = config.get("owner_chat_id", "OWNER_CHAT_123")
    send_time_str = config.get("summary_send_time", "20:00")

    # Parse the hour and minute from config
    hour, minute = map(int, send_time_str.split(":"))

    # Stage 6: Schedule the daily owner summary dynamically
    scheduler.add_job(
        send_daily_owner_summary_job,
        trigger='cron',
        hour=hour,
        minute=minute,
        args=[business_id, owner_chat_id],
        id=f'daily_owner_summary_biz_{business_id}',
        replace_existing=True
    )

    scheduler.start()
    print(f"[SCHEDULER] Persistent scheduler started. Daily summary for Biz #{business_id} set for {send_time_str}.")
    return scheduler