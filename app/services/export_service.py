import pandas as pd
from io import BytesIO
from flask import send_file
from app.supabase_client import get_supabase

def _privacy_safe_participant_rows(rows):
    safe_rows = []
    for r in rows:
        safe_rows.append({
            "id": r.get("id"),
            "full_name": r["full_name"] if r.get("show_name") else "",
            "mobile_number": r["mobile_number"] if r.get("show_phone") else "",
            "email": r["email"] if r.get("show_email") else "",
            "batch_or_group": r.get("batch_or_group"),
            "current_city": r.get("current_city"),
            "attendance_status": r.get("attendance_status"),
            "profile_status": r.get("profile_status"),
            "allow_contact": r.get("allow_contact"),
            "created_at": r.get("created_at"),
        })
    return safe_rows

def export_participants_csv(event_id):
    sb = get_supabase()
    rows = sb.table("participants").select("*").eq("event_id", event_id).execute().data
    df = pd.DataFrame(_privacy_safe_participant_rows(rows))
    output = BytesIO()
    df.to_csv(output, index=False)
    output.seek(0)
    return send_file(output, mimetype="text/csv", as_attachment=True, download_name="participants.csv")

def export_participants_xlsx(event_id):
    sb = get_supabase()
    rows = sb.table("participants").select("*").eq("event_id", event_id).execute().data
    df = pd.DataFrame(_privacy_safe_participant_rows(rows))
    output = BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Participants")
    output.seek(0)
    return send_file(
        output,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name="participants.xlsx",
    )