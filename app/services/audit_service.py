import json
from app.supabase_client import get_supabase

def log_audit(event_id, actor_id, action_type, entity_type, entity_id, old_value=None, new_value=None):
    sb = get_supabase()
    payload = {
        "event_id": event_id,
        "actor_participant_id": actor_id,
        "action_type": action_type,
        "entity_type": entity_type,
        "entity_id": str(entity_id),
        "old_value": json.dumps(old_value, default=str) if old_value is not None else None,
        "new_value": json.dumps(new_value, default=str) if new_value is not None else None,
    }
    sb.table("audit_logs").insert(payload).execute()