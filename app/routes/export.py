import pandas as pd
from io import BytesIO
from flask import Blueprint, send_file
from app.supabase_client import get_supabase

export_bp = Blueprint("export", __name__)

@export_bp.route("/participants/<int:event_id>.csv")
def export_participants_csv(event_id):
    sb = get_supabase()
    rows = sb.table("participants").select("*").eq("event_id", event_id).execute().data
    df = pd.DataFrame(rows)
    output = BytesIO()
    df.to_csv(output, index=False)
    output.seek(0)
    return send_file(output, as_attachment=True, download_name="participants.csv", mimetype="text/csv")