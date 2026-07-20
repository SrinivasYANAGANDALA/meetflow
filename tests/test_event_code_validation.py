"""Tests for case-sensitive event code validation in the host_event route."""
import unittest
from unittest.mock import patch, MagicMock
from app import create_app


class TestEventCodeValidation(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    # ------------------------------------------------------------------
    # Helper to build a valid host-event form payload
    # ------------------------------------------------------------------
    @staticmethod
    def _form(event_code):
        return {
            "event_name": "Test Event",
            "event_slug": "test-event",
            "event_code": event_code,
            "start_datetime": "2026-08-01T09:00",
            "end_datetime": "2026-08-01T18:00",
        }

    # ------------------------------------------------------------------
    # 1. Duplicate code is rejected (same exact casing)
    # ------------------------------------------------------------------
    @patch("app.routes.event.get_admin_supabase")
    @patch("app.routes.event.render_template")
    def test_duplicate_event_code_is_rejected(self, mock_render, mock_get_admin):
        mock_render.return_value = "rendered"
        mock_admin = MagicMock()
        mock_get_admin.return_value = mock_admin

        # Simulate the DB returning an existing event with the same code.
        mock_admin.table.return_value.select.return_value.eq.return_value \
            .maybe_single.return_value.execute.return_value = MagicMock(data={"id": 99})

        response = self.client.post("/event/host", data=self._form("fav18"))

        # Should re-render the form (not redirect) with a danger flash.
        self.assertEqual(response.status_code, 200)
        mock_render.assert_called_with("host_event.html")

    # ------------------------------------------------------------------
    # 2. fav18 and FAV18 are treated as DIFFERENT codes (both accepted)
    # ------------------------------------------------------------------
    @patch("app.routes.event.get_admin_supabase")
    @patch("app.routes.event.render_template")
    def test_lowercase_and_uppercase_codes_are_distinct(self, mock_render, mock_get_admin):
        mock_render.return_value = "rendered"
        mock_admin = MagicMock()
        mock_get_admin.return_value = mock_admin

        # No duplicate found for either code.
        mock_admin.table.return_value.select.return_value.eq.return_value \
            .maybe_single.return_value.execute.return_value = MagicMock(data=None)
        # Insert succeeds.
        mock_admin.table.return_value.insert.return_value.select.return_value \
            .execute.return_value = MagicMock(data=[{"id": 1, "event_code": "fav18"}])

        self.client.post("/event/host", data=self._form("fav18"))
        mock_render.assert_called_with("event_created.html", event={"id": 1, "event_code": "fav18"})

        # Reset mocks for FAV18
        mock_admin.reset_mock()
        mock_admin.table.return_value.select.return_value.eq.return_value \
            .maybe_single.return_value.execute.return_value = MagicMock(data=None)
        mock_admin.table.return_value.insert.return_value.select.return_value \
            .execute.return_value = MagicMock(data=[{"id": 2, "event_code": "FAV18"}])

        self.client.post("/event/host", data=self._form("FAV18"))
        mock_render.assert_called_with("event_created.html", event={"id": 2, "event_code": "FAV18"})

    # ------------------------------------------------------------------
    # 3. Mixed-case Fav18 is also distinct and accepted
    # ------------------------------------------------------------------
    @patch("app.routes.event.get_admin_supabase")
    @patch("app.routes.event.render_template")
    def test_mixed_case_code_is_accepted(self, mock_render, mock_get_admin):
        mock_render.return_value = "rendered"
        mock_admin = MagicMock()
        mock_get_admin.return_value = mock_admin

        mock_admin.table.return_value.select.return_value.eq.return_value \
            .maybe_single.return_value.execute.return_value = MagicMock(data=None)
        mock_admin.table.return_value.insert.return_value.select.return_value \
            .execute.return_value = MagicMock(data=[{"id": 3, "event_code": "Fav18"}])

        self.client.post("/event/host", data=self._form("Fav18"))
        mock_render.assert_called_with("event_created.html", event={"id": 3, "event_code": "Fav18"})

    # ------------------------------------------------------------------
    # 4. Event code stored exactly as typed (no forced uppercase)
    # ------------------------------------------------------------------
    @patch("app.routes.event.get_admin_supabase")
    @patch("app.routes.event.render_template")
    def test_event_code_preserves_casing(self, mock_render, mock_get_admin):
        mock_render.return_value = "rendered"
        mock_admin = MagicMock()
        mock_get_admin.return_value = mock_admin

        mock_admin.table.return_value.select.return_value.eq.return_value \
            .maybe_single.return_value.execute.return_value = MagicMock(data=None)

        inserted_payload = {"id": 4, "event_code": "MixEd42"}
        mock_admin.table.return_value.insert.return_value.select.return_value \
            .execute.return_value = MagicMock(data=[inserted_payload])

        self.client.post("/event/host", data=self._form("MixEd42"))

        # The rendered template should receive the exact-case code.
        mock_render.assert_called_with("event_created.html", event=inserted_payload)
        rendered_event = mock_render.call_args.kwargs["event"]
        self.assertEqual(rendered_event["event_code"], "MixEd42")


if __name__ == "__main__":
    unittest.main()
