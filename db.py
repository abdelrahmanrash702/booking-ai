import sqlite3
from datetime import datetime, date, timedelta
from pathlib import Path

DB_PATH = Path(__file__).parent / "booking.db"


def get_connection():
    """Establish connection to SQLite database."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # Allows accessing columns by name
    return conn


def init_db():
    """Initialize all database tables if they don't exist."""
    with get_connection() as conn:
        # 1. Bookings Table
        conn.execute("""
            CREATE TABLE IF NOT EXISTS bookings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_id TEXT NOT NULL,
                service_id INTEGER NOT NULL,
                start_time TEXT NOT NULL,
                end_time TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('confirmed', 'cancelled', 'completed', 'no_show'))
            )
        """)

        # 2. Audit Logs Table (Phase 2 Stage 9)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_id TEXT NOT NULL,
                intent TEXT,
                raw_message TEXT,
                status TEXT NOT NULL,
                details TEXT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 3. Reminders Table (Phase 3 Stage 1)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS reminders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                booking_id INTEGER NOT NULL,
                reminder_type TEXT NOT NULL CHECK(reminder_type IN ('initial', 'nudge')),
                scheduled_send_time TEXT NOT NULL,
                sent_at TEXT,
                response TEXT CHECK(response IN ('confirmed', 'cancelled', 'no_response')),
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (booking_id) REFERENCES bookings (id)
            )
        """)
        conn.commit()


def add_booking(customer_id: str, service_id: int, start_time: datetime, end_time: datetime, status: str = "confirmed") -> int:
    """Helper to insert a new booking into SQLite."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO bookings (customer_id, service_id, start_time, end_time, status)
            VALUES (?, ?, ?, ?, ?)
        """, (customer_id, service_id, start_time.isoformat(), end_time.isoformat(), status))
        conn.commit()
        return cursor.lastrowid


def get_bookings_for_date(req_date: date) -> list[dict]:
    """Fetch all confirmed bookings for a specific date."""
    start_of_day = datetime.combine(req_date, datetime.min.time()).isoformat()
    end_of_day = datetime.combine(req_date, datetime.max.time()).isoformat()

    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT start_time, end_time FROM bookings
            WHERE status = 'confirmed'
              AND start_time >= ? AND start_time <= ?
        """, (start_of_day, end_of_day))

        rows = cursor.fetchall()
        return [
            {
                "start": datetime.fromisoformat(row["start_time"]),
                "end": datetime.fromisoformat(row["end_time"])
            }
            for row in rows
        ]


def get_user_active_bookings(customer_id: str):
    """Retrieve all confirmed future bookings for a specific customer."""
    now = datetime.now().isoformat()
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT * FROM bookings
            WHERE customer_id = ? 
              AND status = 'confirmed'
              AND start_time >= ?
            ORDER BY start_time ASC
        """, (customer_id, now))
        return cursor.fetchall()


def cancel_booking_by_id(booking_id: int) -> bool:
    """Mark a specific booking as cancelled."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE bookings
            SET status = 'cancelled'
            WHERE id = ?
        """, (booking_id,))
        conn.commit()
        return cursor.rowcount > 0


def confirm_and_create_booking(customer_id: str, service_id: int, start_time: datetime) -> dict:
    """
    CRITICAL STAGE 5 LOGIC: Re-checks availability AT THE MOMENT OF CONFIRMATION.
    Prevents race conditions if two users confirm the same slot simultaneously.
    """
    from engine.availability import is_slot_available, get_service_duration

    req_date = start_time.date()
    req_time = start_time.time()

    # 1. Re-check availability RIGHT NOW
    if not is_slot_available(req_date, req_time, service_id):
        return {
            "success": False,
            "reason": "SLOT_TAKEN",
            "message": "Sorry, that slot was just booked by someone else!"
        }

    # 2. If still free, calculate end time and write to DB
    duration = get_service_duration(service_id)
    end_time = start_time + timedelta(minutes=duration)

    booking_id = add_booking(
        customer_id=customer_id,
        service_id=service_id,
        start_time=start_time,
        end_time=end_time,
        status="confirmed"
    )

    # NEW: Send the booking to the scheduler to evaluate Stage 2 and Stage 3 rules
    from engine.scheduler import schedule_booking_reminders
    schedule_booking_reminders(booking_id, customer_id, start_time)

    return {
        "success": True,
        "booking_id": booking_id,
        "start_time": start_time,
        "end_time": end_time
    }


def log_event(customer_id: str, intent: str, raw_message: str, status: str, details: str = ""):
    """Logs every booking attempt and outcome for analytics & sales evidence."""
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO audit_logs (customer_id, intent, raw_message, status, details)
            VALUES (?, ?, ?, ?, ?)
        """, (customer_id, intent, raw_message, status, details))
        conn.commit()


def create_reminder(booking_id: int, reminder_type: str, scheduled_send_time: datetime) -> int:
    """Create a scheduled reminder record for a booking."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO reminders (booking_id, reminder_type, scheduled_send_time)
            VALUES (?, ?, ?)
        """, (booking_id, reminder_type, scheduled_send_time.isoformat()))
        conn.commit()
        return cursor.lastrowid


def mark_reminder_sent(reminder_id: int):
    """Mark a reminder as sent with the current timestamp."""
    now = datetime.now().isoformat()
    with get_connection() as conn:
        conn.execute("""
            UPDATE reminders
            SET sent_at = ?
            WHERE id = ?
        """, (now, reminder_id))
        conn.commit()


def update_reminder_response(booking_id: int, response: str):
    """
    Updates the response status ('confirmed', 'cancelled', 'no_response')
    for the most recent reminder sent for a booking.
    """
    with get_connection() as conn:
        conn.execute("""
            UPDATE reminders
            SET response = ?
            WHERE id = (
                SELECT id FROM reminders
                WHERE booking_id = ? AND sent_at IS NOT NULL
                ORDER BY created_at DESC LIMIT 1
            )
        """, (response, booking_id))
        conn.commit()


def get_due_reminders(current_time: datetime):
    """Fetch all pending reminders scheduled to be sent on or before current_time."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT r.id, r.booking_id, r.reminder_type, b.customer_id, b.start_time
            FROM reminders r
            JOIN bookings b ON r.booking_id = b.id
            WHERE r.sent_at IS NULL
              AND r.scheduled_send_time <= ?
              AND b.status = 'confirmed'
        """, (current_time.isoformat(),))
        return cursor.fetchall()


def get_no_show_risk_bookings():
    """
    Derived read-time query: Finds bookings where an initial reminder was sent
    over 4 hours ago but no response was received.
    """
    threshold = (datetime.now() - timedelta(hours=4)).isoformat()
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT r.booking_id, b.customer_id, b.start_time, r.sent_at
            FROM reminders r
            JOIN bookings b ON r.booking_id = b.id
            WHERE r.reminder_type = 'initial'
              AND r.sent_at IS NOT NULL
              AND r.sent_at <= ?
              AND (r.response IS NULL OR r.response = 'no_response')
              AND b.status = 'confirmed'
        """, (threshold,))
        return cursor.fetchall()


def get_owner_daily_summary(business_id: int = 1, target_date: date = None) -> dict:
    """Stage 3: Aggregation Logic (Now tracking completed and actual no-shows)"""
    if target_date is None:
        target_date = date.today()

    start_of_day = datetime.combine(target_date, datetime.min.time()).isoformat()
    end_of_day = datetime.combine(target_date, datetime.max.time()).isoformat()

    with get_connection() as conn:
        cursor = conn.cursor()

        # 1. Count ALL statuses
        cursor.execute("""
            SELECT 
                SUM(CASE WHEN status = 'confirmed' THEN 1 ELSE 0 END) as bookings_count,
                SUM(CASE WHEN status = 'cancelled' THEN 1 ELSE 0 END) as cancellations_count,
                SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END) as completed_count,
                SUM(CASE WHEN status = 'no_show' THEN 1 ELSE 0 END) as no_show_count
            FROM bookings
            WHERE start_time >= ? AND start_time <= ?
        """, (start_of_day, end_of_day))
        row = cursor.fetchone()

        # 2. Count no-show risk flags triggered today
        cursor.execute("""
            SELECT COUNT(*) as risk_count FROM audit_logs
            WHERE intent IN ('NUDGE_SENT', 'NUDGE_SKIPPED')
              AND created_at >= ? AND created_at <= ?
        """, (start_of_day, end_of_day))
        risk_row = cursor.fetchone()

    return {
        "business_id": business_id,
        "date": target_date.isoformat(),
        "bookings": row["bookings_count"] or 0,
        "cancellations": row["cancellations_count"] or 0,
        "completed": row["completed_count"] or 0,
        "actual_no_shows": row["no_show_count"] or 0,
        "no_show_risks": risk_row["risk_count"] or 0
    }


def update_booking_status(booking_id: int, status: str) -> bool:
    """Stage 4: Ground truth update for completed or no_show."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE bookings SET status = ? WHERE id = ?",
            (status, booking_id)
        )
        return cursor.rowcount > 0
init_db()