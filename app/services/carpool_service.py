from app.supabase_client import get_supabase

def create_carpool_group(payload):
    sb = get_supabase()
    res = sb.table("carpool_groups").insert(payload).select("*").execute()
    return res.data[0]

def list_carpool_groups(event_id):
    sb = get_supabase()
    return (
        sb.table("carpool_groups")
        .select("*")
        .eq("event_id", event_id)
        .order("departure_date")
        .order("departure_time")
        .execute()
        .data
    )

def get_carpool_group(group_id):
    sb = get_supabase()
    res = sb.table("carpool_groups").select("*").eq("id", group_id).maybe_single().execute()
    return res.data

def count_group_members(group_id):
    sb = get_supabase()
    res = sb.table("carpool_members").select("*").eq("carpool_group_id", group_id).eq("status", "active").execute()
    return len(res.data)

def join_carpool(group_id, participant_id):
    sb = get_supabase()
    existing = (
        sb.table("carpool_members")
        .select("*")
        .eq("carpool_group_id", group_id)
        .eq("participant_id", participant_id)
        .maybe_single()
        .execute()
        .data
    )
    if existing:
        if existing.get("status") != "active":
            res = (
                sb.table("carpool_members")
                .update({"status": "active", "role": "passenger"})
                .eq("id", existing["id"])
                .select("*")
                .execute()
            )
            return res.data[0]
        return existing

    res = sb.table("carpool_members").insert({
        "carpool_group_id": group_id,
        "participant_id": participant_id,
        "role": "passenger",
        "status": "active"
    }).select("*").execute()
    return res.data[0]

def leave_carpool(group_id, participant_id):
    sb = get_supabase()
    res = (
        sb.table("carpool_members")
        .update({"status": "left"})
        .eq("carpool_group_id", group_id)
        .eq("participant_id", participant_id)
        .select("*")
        .execute()
    )
    return res.data