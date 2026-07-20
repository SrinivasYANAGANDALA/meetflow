import unittest
from unittest.mock import patch, MagicMock
from app import create_app
from supabase_auth.errors import AuthApiError

class TestAuthLogic(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    @patch("app.routes.auth.get_supabase")
    @patch("app.routes.auth.get_admin_supabase")
    @patch("app.routes.auth.render_template")
    def test_register_new_user_success(self, mock_render, mock_get_admin, mock_get_anon):
        # Mock render_template
        mock_render.return_value = "dummy template content"

        # Setup mocks
        mock_admin_client = MagicMock()
        mock_anon_client = MagicMock()
        mock_get_admin.return_value = mock_admin_client
        mock_get_anon.return_value = mock_anon_client

        # Mock create_user response
        mock_user = MagicMock()
        mock_user.id = "user_id_123"
        mock_user.email = "newuser@example.com"
        mock_admin_client.auth.admin.create_user.return_value = MagicMock(user=mock_user)

        # Mock sign_in_with_password response
        # Using a plain object/class for mock_session to avoid MagicMock serialization issues
        class DummySession:
            def __init__(self):
                self.access_token = "access_123"
                self.refresh_token = "refresh_123"
        mock_session = DummySession()
        mock_anon_client.auth.sign_in_with_password.return_value = MagicMock(user=mock_user, session=mock_session)

        # Mock events query and participants query
        mock_anon_client.table.return_value.select.return_value.eq.return_value.maybe_single.return_value.execute.return_value = MagicMock(data=None)
        mock_admin_client.table.return_value.select.return_value.eq.return_value.maybe_single.return_value.execute.return_value = MagicMock(data=None)

        # Send post request to /auth/register
        response = self.client.post("/auth/register", data={
            "email": "newuser@example.com",
            "password": "password123",
            "confirm_password": "password123",
            "full_name": "New User",
            "role": "participant",
            "event_code": "EVT123"
        })

        # Assert redirection or success
        self.assertEqual(response.status_code, 302)
        mock_admin_client.auth.admin.create_user.assert_called_once()
        mock_anon_client.auth.sign_in_with_password.assert_called_once_with({
            "email": "newuser@example.com",
            "password": "password123"
        })

    @patch("app.routes.auth.get_supabase")
    @patch("app.routes.auth.get_admin_supabase")
    @patch("app.routes.auth.render_template")
    def test_register_existing_user_correct_password(self, mock_render, mock_get_admin, mock_get_anon):
        # Mock render_template
        mock_render.return_value = "dummy template content"

        # Setup mocks
        mock_admin_client = MagicMock()
        mock_anon_client = MagicMock()
        mock_get_admin.return_value = mock_admin_client
        mock_get_anon.return_value = mock_anon_client

        # Mock create_user to raise email_exists AuthApiError
        mock_admin_client.auth.admin.create_user.side_effect = AuthApiError("already been registered", status=422, code="email_exists")

        # Mock sign_in_with_password response (user logs in with correct password)
        mock_user = MagicMock()
        mock_user.id = "user_id_123"
        mock_user.email = "existing@example.com"
        class DummySession:
            def __init__(self):
                self.access_token = "access_123"
                self.refresh_token = "refresh_123"
        mock_session = DummySession()
        mock_anon_client.auth.sign_in_with_password.return_value = MagicMock(user=mock_user, session=mock_session)

        # Mock events query and participants query
        mock_anon_client.table.return_value.select.return_value.eq.return_value.maybe_single.return_value.execute.return_value = MagicMock(data=None)
        mock_admin_client.table.return_value.select.return_value.eq.return_value.maybe_single.return_value.execute.return_value = MagicMock(data=None)

        # Send post request to /auth/register
        response = self.client.post("/auth/register", data={
            "email": "existing@example.com",
            "password": "password123",
            "confirm_password": "password123",
            "full_name": "Existing User",
            "role": "participant"
        })

        self.assertEqual(response.status_code, 302)
        mock_admin_client.auth.admin.create_user.assert_called_once()
        mock_anon_client.auth.sign_in_with_password.assert_called_once()

    @patch("app.routes.auth.get_supabase")
    @patch("app.routes.auth.get_admin_supabase")
    @patch("app.routes.auth.render_template")
    def test_register_existing_user_wrong_password(self, mock_render, mock_get_admin, mock_get_anon):
        # Mock render_template
        mock_render.return_value = "dummy template content"

        # Setup mocks
        mock_admin_client = MagicMock()
        mock_anon_client = MagicMock()
        mock_get_admin.return_value = mock_admin_client
        mock_get_anon.return_value = mock_anon_client

        # Mock create_user to raise email_exists AuthApiError
        mock_admin_client.auth.admin.create_user.side_effect = AuthApiError("already been registered", status=422, code="email_exists")

        # Mock sign_in_with_password to raise error (wrong password)
        mock_anon_client.auth.sign_in_with_password.side_effect = Exception("invalid credentials")

        # Send post request to /auth/register
        response = self.client.post("/auth/register", data={
            "email": "existing@example.com",
            "password": "wrongpassword",
            "confirm_password": "wrongpassword",
            "full_name": "Existing User",
            "role": "participant"
        })

        self.assertEqual(response.status_code, 200) # Re-renders page
        mock_admin_client.auth.admin.create_user.assert_called_once()
        mock_anon_client.auth.sign_in_with_password.assert_called_once()

if __name__ == "__main__":
    unittest.main()
