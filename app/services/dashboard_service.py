from collections import Counter
from app.supabase_client import get_supabase

def get_dashboard_summary(event_id):
    sb = get_supabase()
    participants = sb.table("participants").select("*").eq("event_id", event_id).execute().data
    travel_plans = sb.table("travel_plans").select("*").eq("event_id", event_id).execute().data
    status_updates = sb.table("status_updates").select("*").eq("event_id", event_id).execute().data
    carpool_groups = sb.table("carpool_groups").select("*").eq("event_id", event_id).execute().data

    attendance = Counter(p.get("attendance_status", "not_responded") for p in participants)
    cities = Counter((p.get("current_city") or "Unknown") for p in participants)
    travel_modes = Counter(tp.get("travel_mode", "not_decided") for tp in travel_plans)
    statuses = Counter(s.get("status") for s in status_updates)

    pending_responses = [p for p in participants if p.get("attendance_status") == "not_responded"]
    need_carpool = [tp for tp in travel_plans if tp.get("travel_mode") == "need_carpool"]

    return {
        "total_registered": len(participants),
        "attendance": dict(attendance),
        "city_summary": dict(cities),
        "travel_modes": dict(travel_modes),
        "arrival_statuses": dict(statuses),
        "pending_responses": pending_responses,
        "need_carpool": need_carpool,
        "carpool_groups": carpool_groups,
    }