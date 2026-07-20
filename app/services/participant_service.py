from app.supabase_client import get_supabase

def create_participant(payload):
    sb = get_supabase()
    res = sb.table("participants").insert(payload).select("*").execute()
    return res.data[0]

def find_participant_by_email(email):
    sb = get_supabase()
    res = sb.table("participants").select("*").eq("email", email).maybe_single().execute()
    return res.data

def find_participant_by_id(participant_id):
    sb = get_supabase()
    res = sb.table("participants").select("*").eq("id", participant_id).maybe_single().execute()
    return res.data

def update_participant(participant_id, payload):
    sb = get_supabase()
    res = sb.table("participants").update(payload).eq("id", participant_id).select("*").execute()
    return res.data[0] if res.data else None

def list_participants(event_id, filters=None):
    sb = get_supabase()
    q = sb.table("participants").select("*").eq("event_id", event_id)
    if filters:
        if filters.get("city"):
            q = q.ilike("current_city", f"%{filters['city']}%")
        if filters.get("attendance_status"):
            q = q.eq("attendance_status", filters["attendance_status"])
    return q.order("created_at", desc=True).execute().data