from app.supabase_client import get_supabase

def get_event_by_slug(slug):
    sb = get_supabase()
    res = sb.table("events").select("*").eq("event_slug", slug).maybe_single().execute()
    return res.data

def get_event_by_code(code):
    sb = get_supabase()
    res = sb.table("events").select("*").eq("event_code", code).maybe_single().execute()
    return res.data