from app.supabase_client import get_supabase

def post_message(payload):
    sb = get_supabase()
    res = sb.table("messages").insert(payload).select("*").execute()
    return res.data[0]

def list_messages(event_id):
    sb = get_supabase()
    return (
        sb.table("messages")
        .select("*")
        .eq("event_id", event_id)
        .eq("is_deleted", False)
        .order("is_pinned", desc=True)
        .order("created_at", desc=True)
        .execute()
        .data
    )

def soft_delete_message(message_id):
    sb = get_supabase()
    res = sb.table("messages").update({"is_deleted": True}).eq("id", message_id).select("*").execute()
    return res.data[0] if res.data else None