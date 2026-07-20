from flask import Blueprint, render_template, request, flash, current_app
from app.supabase_client import get_supabase

participant_bp = Blueprint("participant", __name__)

ATTENDANCE_VALUES = {
    "confirmed": "confirmed",
    "maybe": "maybe",
    "not_attending": "not_attending",
    "not_responded": "not_responded",
}

@participant_bp.route("/<int:event_id>")
def directory(event_id):
    sb = get_supabase()

    city = (request.args.get("city") or "").strip()
    attendance_status = (request.args.get("attendancestatus") or "").strip()

    query = sb.table("participants").select("*").eq("event_id", event_id)

    if city:
        query = query.ilike("current_city", f"%{city}%")

    if attendance_status and attendance_status != "all":
        status_value = ATTENDANCE_VALUES.get(attendance_status, attendance_status)
        query = query.eq("attendance_status", status_value)

    try:
        res = query.execute()
        participants = getattr(res, "data", []) or []
    except Exception as e:
        current_app.logger.exception("Participant directory filter failed: %s", e)
        flash("Could not load participants.", "danger")
        participants = []

    return render_template(
        "participants.html",
        participants=participants,
        event_id=event_id,
    )
@participant_bp.route("/register", methods=["GET", "POST"])
def register():
    sb = get_supabase()
    from flask import request, flash, redirect, url_for, render_template

    if request.method == "POST":
        try:
            event_id = int(request.form.get("event_id") or 0)
        except Exception:
            event_id = None

        full_name = request.form.get("full_name", "").strip()
        mobile_number = request.form.get("mobile_number") or None
        email = request.form.get("email", "").strip().lower()
        batch_or_group = request.form.get("batch_or_group") or None
        current_city = request.form.get("current_city") or None
        attendance_status = request.form.get("attendance_status") or "not_responded"

        show_name = True if request.form.get("show_name") == "on" or request.form.get("show_name") == "true" else False
        show_phone = True if request.form.get("show_phone") == "on" or request.form.get("show_phone") == "true" else False
        show_email = True if request.form.get("show_email") == "on" or request.form.get("show_email") == "true" else False
        show_travel_details = True if request.form.get("show_travel_details") == "on" or request.form.get("show_travel_details") == "true" else False
        allow_contact = True if request.form.get("allow_contact") == "on" or request.form.get("allow_contact") == "true" else False

        if not full_name or not email:
            flash("Full name and email are required.", "danger")
            return render_template("participant_register.html", event={'id': event_id}, participant=None)

        payload = {
            "event_id": event_id,
            "full_name": full_name,
            "mobile_number": mobile_number,
            "email": email,
            "password_hash": None,
            "batch_or_group": batch_or_group,
            "current_city": current_city,
            "attendance_status": attendance_status,
            "profile_status": "completed",
            "role": "participant",
            "show_name": show_name,
            "show_phone": show_phone,
            "show_email": show_email,
            "show_travel_details": show_travel_details,
            "allow_contact": allow_contact,
        }

        try:
            # if a participant already exists for this email+event, update; else insert new
            existing_same_event = None
            if event_id:
                try:
                    existing_same_event = sb.table("participants").select("*").eq("event_id", event_id).eq("email", email).maybe_single().execute().data
                except Exception:
                    existing_same_event = None

            if existing_same_event:
                sb.table("participants").update(payload).eq("id", existing_same_event.get("id")).execute()
            else:
                sb.table("participants").insert(payload).execute()

            flash("Profile saved.", "success")
            if event_id:
                return redirect(url_for("dashboard.dashboard", event_id=event_id))
            return redirect(url_for("main.welcome"))
        except Exception as e:
            flash(f"Could not save profile: {e}", "danger")
            return render_template("participant_register.html", event={'id': event_id}, participant=None)

    # GET - attempt to prefill from query email or logged-in user
    email = request.args.get("email")
    participant = None
    if not email:
        # try get logged in user's email
        try:
            user_resp = sb.auth.get_user()
            if isinstance(user_resp, dict):
                user = user_resp.get("user") or (user_resp.get("data") or {}).get("user")
            else:
                user = getattr(user_resp, "user", None)
            email = user.get("email") if isinstance(user, dict) else getattr(user, "email", None)
        except Exception:
            email = None

    if email:
        try:
            participant = sb.table("participants").select("*").ilike("email", email).maybe_single().execute().data
        except Exception:
            participant = None

    event_id = request.args.get("event_id")
    return render_template("participant_register.html", event={'id': event_id} if event_id else None, participant=participant)