from flask import Blueprint, render_template, request, redirect, url_for, flash
from app.supabase_client import get_supabase, get_admin_supabase

settings_bp = Blueprint("settings", __name__)

@settings_bp.route("/<int:event_id>", methods=["GET", "POST"])
def settings(event_id):
    sb = get_supabase()
    admin_sb = get_admin_supabase()

    event_res = sb.table("events").select("*").eq("id", event_id).maybe_single().execute()
    event = event_res.data
    if not event:
        flash("Event not found.", "danger")
        return redirect(url_for("event.host_event"))

    user_resp = sb.auth.get_user()
    # handle dict or object responses
    if isinstance(user_resp, dict):
        user = user_resp.get("user") or (user_resp.get("data") or {}).get("user")
    else:
        user = getattr(user_resp, "user", None)
    if not user:
        flash("Please log in first.", "warning")
        return redirect(url_for("auth.login"))

    participant_res = (
        sb.table("participants")
        .select("*")
        .eq("event_id", event_id)
        .eq("email", user.email)
        .maybe_single()
        .execute()
    )
    participant = participant_res.data

    if request.method == "POST":
        payload = {
            "event_id": event_id,
            "full_name": request.form.get("full_name", "").strip(),
            "mobile_number": request.form.get("mobile_number", "").strip() or None,
            "current_city": request.form.get("current_city", "").strip() or None,
            "show_name": True if request.form.get("show_name") == "on" else False,
            "show_phone": True if request.form.get("show_phone") == "on" else False,
            "show_email": True if request.form.get("show_email") == "on" else False,
            "show_travel_details": True if request.form.get("show_travel_details") == "on" else False,
            "allow_contact": True if request.form.get("allow_contact") == "on" else False,
        }

        existing = (
            sb.table("participants")
            .select("id")
            .eq("event_id", event_id)
            .eq("email", user.email)
            .maybe_single()
            .execute()
            .data
        )

        if existing:
            admin_sb.table("participants").update(payload).eq("id", existing["id"]).execute()
        else:
            payload.update({
                "email": user.email,
                "attendance_status": "not_responded",
                "profile_status": "completed",
                "role": "participant",
                "batch_or_group": None,
                "password_hash": "managed_by_supabase_auth"
            })
            admin_sb.table("participants").insert(payload).execute()

        flash("Settings saved successfully.", "success")
        return redirect(url_for("settings.settings", event_id=event_id))

    return render_template(
        "settings.html",
        event_id=event_id,
        event=event,
        participant=participant,
        user=user
    )