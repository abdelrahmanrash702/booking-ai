import unittest
from datetime import date, time, datetime, timedelta
from engine.availability import is_slot_available, get_available_slots
from db import get_connection

class TestAvailabilityEngine(unittest.TestCase):

    def setUp(self):
        # 1. Clean the database before EVERY test runs so tests don't contaminate each other
        with get_connection() as conn:
            conn.execute("DELETE FROM bookings")

        # 2. Set up dates and services
        self.today = date.today()
        self.past_date = self.today - timedelta(days=1)
        self.future_date = self.today + timedelta(days=1)

        self.general_consult = 1
        self.deep_dive = 2

    # --- Scenario 1: Fully Open Day ---
    def test_fully_open_day(self):
        # A day with zero bookings should return True for a valid time
        self.assertTrue(is_slot_available(self.future_date, time(10, 0), self.general_consult))

        # It should also return a full list of slots (e.g., every 30 mins from 9 to 5)
        slots = get_available_slots(self.future_date, self.general_consult)
        self.assertGreater(len(slots), 10)

        # --- Scenario 2: Request in the Past ---

    def test_past_request(self):
        # Should instantly reject any time yesterday
        self.assertFalse(is_slot_available(self.past_date, time(10, 0), self.general_consult))
        self.assertEqual(get_available_slots(self.past_date, self.general_consult), [])

    # --- Scenario 3: Request on a Closed Day (Friday) ---
    def test_closed_day(self):
        # Assuming Friday (day index 4) closes early or is off, adjust based on your config
        # We will simulate a Friday in the future
        days_ahead = 4 - self.today.weekday()
        if days_ahead <= 0:
            days_ahead += 7
        next_friday = self.today + timedelta(days=days_ahead)

        # A request outside business hours should fail
        self.assertFalse(is_slot_available(next_friday, time(20, 0), self.general_consult))

    # --- Scenario 4: Request exactly at closing time ---
    def test_closing_time_overlap(self):
        # If business closes at 17:00, a 30-min booking at 16:45 shouldn't be allowed
        self.assertFalse(is_slot_available(self.future_date, time(16, 45), self.general_consult))

    # We will add the "Fully Booked", "Partially Booked", and "Back-to-Back" tests
    # once we attach the dummy database in the next step!
    # --- Scenario 5: Overlap / Conflict Test ---
    def test_booking_conflict(self):
        from db import add_booking, get_connection

        # Clean test table first
        with get_connection() as conn:
            conn.execute("DELETE FROM bookings")

        # Book 10:00 AM to 10:30 AM tomorrow
        start = datetime.combine(self.future_date, time(10, 0))
        end = start + timedelta(minutes=30)
        add_booking(customer_id="user_1", service_id=self.general_consult, start_time=start, end_time=end)

        # 10:00 AM should now be UNAVAILABLE
        self.assertFalse(is_slot_available(self.future_date, time(10, 0), self.general_consult))

        # 10:30 AM should still be AVAILABLE (back-to-back booking)
        self.assertTrue(is_slot_available(self.future_date, time(10, 30), self.general_consult))

    # --- Scenario 6: Smart Alternatives Test ---
    def test_smart_alternatives(self):
        from db import add_booking
        from engine.availability import get_smart_alternatives

        # Book 10:00 AM tomorrow
        start = datetime.combine(self.future_date, time(10, 0))
        end = start + timedelta(minutes=30)
        add_booking(customer_id="user_1", service_id=self.general_consult, start_time=start, end_time=end)

        # Ask for alternatives when 10:00 AM is taken
        alts = get_smart_alternatives(self.future_date, time(10, 0), self.general_consult)

        # The day is NOT fully booked (only 10:00 AM is taken)
        self.assertFalse(alts["is_req_date_fully_booked"])

        # Same date alternative should be 09:30 or 10:30 (closest to 10:00)
        self.assertIsNotNone(alts["same_date_alt"])
        self.assertEqual(alts["same_date_alt"].date(), self.future_date)
        self.assertNotEqual(alts["same_date_alt"].time(), time(10, 0))

        # Different date alternative should be EXACTLY 10:00 AM on a future day
        self.assertIsNotNone(alts["diff_date_alt"])
        self.assertEqual(alts["diff_date_alt"].time(), time(10, 0))
        self.assertGreater(alts["diff_date_alt"].date(), self.future_date)

        # --- Scenario 7: Confirmation & Race Condition Test ---
    def test_confirmation_and_cancellation(self):
            from db import confirm_and_create_booking, get_user_active_bookings, cancel_booking_by_id

            target_start = datetime.combine(self.future_date, time(14, 0))
            customer = "user_42"

            # 1. Confirm booking -> Should succeed
            result = confirm_and_create_booking(customer, self.general_consult, target_start)
            self.assertTrue(result["success"])
            booking_id = result["booking_id"]

            # 2. Attempt to confirm the EXACT SAME slot immediately -> Should fail (Race condition check)
            second_attempt = confirm_and_create_booking("user_99", self.general_consult, target_start)
            self.assertFalse(second_attempt["success"])
            self.assertEqual(second_attempt["reason"], "SLOT_TAKEN")

            # 3. Check active bookings for customer -> Should be 1
            active_bookings = get_user_active_bookings(customer)
            self.assertEqual(len(active_bookings), 1)

            # 4. Cancel booking -> Should succeed and free up slot
            cancelled = cancel_booking_by_id(booking_id)
            self.assertTrue(cancelled)

            # 5. Third attempt to book after cancellation -> Should now succeed!
            third_attempt = confirm_and_create_booking("user_99", self.general_consult, target_start)
            self.assertTrue(third_attempt["success"])
if __name__ == '__main__':
    unittest.main()