from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app, session
from werkzeug.security import generate_password_hash
from app.supabase_client import get_supabase, get_admin_supabase

profile_bp = Blueprint("profile", __name__)


# support both /profile and /profile/<event_id> to allow dashboard links
@profile_bp.route("/profile", methods=["GET", "POST"]) 
@profile_bp.route("/profile/<int:event_id>", methods=["GET", "POST"])
def profile(event_id=None):
    sb = get_supabase()
    admin_sb = get_admin_supabase()

    # get_user() may return dict or object
    try:
        user_resp = sb.auth.get_user()
    except Exception as e:
        current_app.logger.exception("Error calling get_user(): %s", e)
        user_resp = None

    user = None
    if isinstance(user_resp, dict):
        user = user_resp.get("user") or (user_resp.get("data") or {}).get("user")
    else:
        user = getattr(user_resp, "user", None)

    if not user:
        flash("Please log in first.", "warning")
        return redirect(url_for("auth.login"))

    user_email = user.get("email") if isinstance(user, dict) else getattr(user, "email", None)
    if not user_email:
        user_email = session.get("user_email")

    profile = None
    joined_events = []
    if user_email:
        participants_res = sb.table("participants").select("*").eq("email", user_email).execute()
        participants = getattr(participants_res, "data", None) or []
        if event_id is not None:
            profile = next((p for p in participants if p.get("event_id") == event_id), None)
        else:
            profile = participants[0] if participants else None

        event_ids = [p["event_id"] for p in participants if p.get("event_id")]
        if event_ids:
            events_res = admin_sb.table("events").select("*").in_("id", event_ids).execute()
            events = getattr(events_res, "data", None) or []
            events_by_id = {e["id"]: e for e in events}
            for p in participants:
                event = events_by_id.get(p.get("event_id"))
                if event:
                    joined_events.append({
                        "event_id": p.get("event_id"),
                        "event_name": event.get("event_name"),
                        "event_code": event.get("event_code"),
                        "venue_name": event.get("venue_name"),
                        "attendance_status": p.get("attendance_status"),
                        "role": p.get("role"),
                        "participant_id": p.get("id"),
                        "full_name": p.get("full_name"),
                    })

    if request.method == "POST":
        action = request.form.get("action")
        if action == "update_attendance":
            participant_id = request.form.get("participant_id")
            attendance_status = request.form.get("attendance_status", "").strip()
            selected_event_id = request.form.get("event_id")
            valid_statuses = ["confirmed", "maybe", "not_attending", "not_responded"]
            if not participant_id or attendance_status not in valid_statuses:
                flash("Invalid status update request.", "danger")
                return redirect(url_for("profile.profile", event_id=event_id) if event_id else url_for("profile.profile"))

            try:
                admin_sb.table("participants").update({"attendance_status": attendance_status}).eq("id", int(participant_id)).execute()
                flash("Attendance status updated.", "success")
            except Exception as e:
                current_app.logger.exception("Could not update attendance status: %s", e)
                flash("Could not update attendance status. Try again.", "danger")

            try:
                if selected_event_id and str(int(selected_event_id)) == selected_event_id:
                    return redirect(url_for("profile.profile", event_id=int(selected_event_id)))
            except Exception:
                pass
            return redirect(url_for("profile.profile", event_id=event_id) if event_id else url_for("profile.profile"))

        password = request.form.get("password", "").strip()
        confirm_password = request.form.get("confirm_password", "").strip()
        if password or confirm_password:
            if len(password) < 6:
                flash("Password must be at least 6 characters.", "danger")
                return render_template("profile.html", profile=profile, user=user, event_id=event_id, joined_events=joined_events)
            if password != confirm_password:
                flash("Passwords do not match.", "danger")
                return render_template("profile.html", profile=profile, user=user, event_id=event_id, joined_events=joined_events)

        payload = {
            "event_id": profile.get("event_id") if profile and event_id is None else event_id,
            "full_name": request.form.get("full_name", "").strip(),
            "mobile_number": request.form.get("mobile_number", "").strip() or None,
            "current_city": request.form.get("current_city", "").strip() or None,
            "batch_or_group": request.form.get("batch_or_group", "").strip() or None,
            "show_name": True if request.form.get("show_name") == "on" else False,
            "show_phone": True if request.form.get("show_phone") == "on" else False,
            "show_email": True if request.form.get("show_email") == "on" else False,
            "show_travel_details": True if request.form.get("show_travel_details") == "on" else False,
            "allow_contact": True if request.form.get("allow_contact") == "on" else False,
            "profile_status": "completed",
        }

        password_hash = generate_password_hash(password) if password else None

        try:
            if password and user_email:
                try:
                    sb.auth.update_user({"password": password})
                except Exception as e:
                    current_app.logger.exception("Could not update Supabase password: %s", e)
                    flash("Could not update password at this time.", "danger")
                    return render_template("profile.html", profile=profile, user=user, event_id=event_id, joined_events=joined_events)

            if profile:
                if password_hash and profile.get("password_hash") != "managed_by_supabase_auth":
                    payload["password_hash"] = password_hash
                admin_sb.table("participants").update(payload).eq("id", profile["id"]).execute()
            else:
                payload.update({
                    "email": user_email,
                    "attendance_status": "not_responded",
                    "role": "participant",
                    "password_hash": password_hash if password_hash else "managed_by_supabase_auth",
                })
                admin_sb.table("participants").insert(payload).execute()

            flash("Profile updated.", "success")
            return redirect(url_for("profile.profile", event_id=event_id) if event_id else url_for("profile.profile"))
        except Exception as e:
            current_app.logger.exception("Could not save profile: %s", e)
            flash("Could not save profile. Try again.", "danger")

    return render_template("profile.html", profile=profile, user=user, event_id=event_id, joined_events=joined_events)