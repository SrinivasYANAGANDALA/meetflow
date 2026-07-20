from app.supabase_client import get_supabase, get_admin_supabase

def _extract_data(res):
    if not res:
        return None
    if isinstance(res, dict):
        return res.get("data")
    return getattr(res, "data", None)


def get_travel_plan_by_participant(participant_id, use_admin=False):
    sb = get_admin_supabase() if use_admin else get_supabase()
    res = sb.table("travel_plans").select("*").eq("participant_id", participant_id).maybe_single().execute()
    return _extract_data(res)

def upsert_travel_plan(payload):
    admin_sb = get_admin_supabase()
    participant_id = payload["participant_id"]
    existing = get_travel_plan_by_participant(participant_id, use_admin=True)

    if existing:
        res = admin_sb.table("travel_plans").update(payload).eq("participant_id", participant_id).select("*").execute()
        data = _extract_data(res)
        return data[0] if isinstance(data, list) and data else data

    res = admin_sb.table("travel_plans").insert(payload).select("*").execute()
    data = _extract_data(res)
    return data[0] if isinstance(data, list) and data else data

def list_travel_plans(event_id):
    sb = get_supabase()
    return sb.table("travel_plans").select("*").eq("event_id", event_id).order("departure_date").order("departure_time").execute().data