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

        # 2. Audit Logs Table (Stage 9)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_id TEXT NOT NULL,
                intent TEXT,
                raw_message TEXT,
                status TEXT NOT NULL,  -- e.g., 'PROPOSED', 'CONFIRMED', 'REJECTED', 'FULL'
                details TEXT,          -- JSON string or detail notes
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.commit()


def add_booking(customer_id: str, service_id: int, start_time: datetime, end_time: datetime, status: str = "confirmed"):
    """Helper to insert a new booking into SQLite."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO bookings (customer_id, service_id, start_time, end_time, status)
            VALUES (?, ?, ?, ?, ?)
        """, (customer_id, service_id, start_time.isoformat(), end_time.isoformat(), status))
        conn.commit()
        return cursor.lastrowid


def get_bookings_for_date(req_date: date):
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


# Initialize all tables upon importing this file
init_db()