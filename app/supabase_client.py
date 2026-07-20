import os
from flask import session
from dotenv import load_dotenv
from supabase import create_client, Client
from supabase.client import ClientOptions

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_PUBLISHABLE_KEY = os.getenv("SUPABASE_PUBLISHABLE_KEY")
SUPABASE_SECRET_KEY = os.getenv("SUPABASE_SECRET_KEY")


def get_supabase():
    client = create_client(
        SUPABASE_URL,
        SUPABASE_PUBLISHABLE_KEY,
    )

    access_token = session.get("supabase_access_token")
    refresh_token = session.get("supabase_refresh_token")

    if access_token and refresh_token:
        try:
            client.auth.set_session(access_token=access_token, refresh_token=refresh_token)
        except TypeError:
            try:
                client.auth.set_session(access_token, refresh_token)
            except Exception:
                pass

    return client


def persist_supabase_session(response):
    if not response:
        return

    session_obj = None
    if isinstance(response, dict):
        session_obj = response.get("session") or (response.get("data") or {}).get("session") or response.get("data") or {}
    else:
        session_obj = getattr(response, "session", None) or getattr(response, "data", None) or response

    if isinstance(session_obj, dict):
        access_token = session_obj.get("access_token") or session_obj.get("accessToken")
        refresh_token = session_obj.get("refresh_token") or session_obj.get("refreshToken")
    else:
        access_token = getattr(session_obj, "access_token", None) or getattr(session_obj, "accessToken", None)
        refresh_token = getattr(session_obj, "refresh_token", None) or getattr(session_obj, "refreshToken", None)

    if access_token:
        session["supabase_access_token"] = access_token
    if refresh_token:
        session["supabase_refresh_token"] = refresh_token


def clear_supabase_session():
    session.pop("supabase_access_token", None)
    session.pop("supabase_refresh_token", None)


def get_admin_supabase():
    return create_client(
        SUPABASE_URL,
        SUPABASE_SECRET_KEY,
        options=ClientOptions(
            auto_refresh_token=False,
            persist_session=False,
        ),
    )