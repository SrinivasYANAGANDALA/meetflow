import secrets
from flask import Blueprint, render_template, request, redirect, url_for, flash, session, current_app
from app.supabase_client import get_supabase, get_admin_supabase
from supabase_auth.errors import AuthApiError


event_bp = Blueprint("event", __name__)


def generate_event_code():
    return "EVT" + secrets.token_hex(3).upper()


@event_bp.route("/host", methods=["GET", "POST"])
def host_event():
    if request.method == "POST":
        sb = get_admin_supabase()

        event_name = request.form["event_name"].strip()
        event_slug = request.form["event_slug"].strip()
        # Preserve the user's exact casing — event codes are case-sensitive.
        # fav18, FAV18, and Fav18 are treated as distinct codes.
        event_code = (request.form.get("event_code") or generate_event_code()).strip()

        # --- Duplicate event-code check (case-sensitive) ---
        try:
            existing = (
                sb.table("events")
                .select("id")
                .eq("event_code", event_code)
                .maybe_single()
                .execute()
            )
            if getattr(existing, "data", None):
                flash(
                    f"Event code '{event_code}' is already in use. "
                    "Please choose a different code (codes are case-sensitive).",
                    "danger",
                )
                return render_template("host_event.html")
        except Exception as e:
            current_app.logger.exception("Could not validate event code: %s", e)
            flash(f"Could not validate event code: {e}", "danger")
            return render_template("host_event.html")
        # --- End duplicate check ---

        payload = {
            "event_name": event_name,
            "event_slug": event_slug,
            "event_code": event_code,
            "description": request.form.get("description"),
            "venue_name": request.form.get("venue_name"),
            "venue_address": request.form.get("venue_address"),
            "venue_google_map_url": request.form.get("venue_google_map_url"),
            "start_datetime": request.form["start_datetime"],
            "end_datetime": request.form["end_datetime"],
            "created_by": request.form.get("created_by") or None,
            "is_archived": False,
        }

        try:
            res = sb.table("events").insert(payload).select("*").execute()
            event = res.data[0] if res and getattr(res, "data", None) else None

            if not event:
                flash("Event created, but could not read it back.", "warning")
                return render_template("event_created.html", event=payload)

            flash("Event created successfully.", "success")
            return render_template("event_created.html", event=event)

        except Exception as e:
            current_app.logger.exception("Could not create event: %s", e)
            flash(f"Could not create event: {e}", "danger")
            return render_template("host_event.html")

    return render_template("host_event.html")
@event_bp.route("/join", methods=["GET", "POST"])
def join_event():
    if request.method == "POST":
        sb = get_supabase()
        # Preserve exact casing — event codes are case-sensitive.
        event_code = request.form.get("event_code", "").strip()

        if not event_code:
            flash("Please enter an event code.", "warning")
            return render_template("join_event.html")

        try:
            event_res = (
                sb.table("events")
                .select("*")
                .eq("event_code", event_code)
                .execute()
            )

            current_app.logger.info("JOIN CODE ENTERED: %s", event_code)
            current_app.logger.info("JOIN LOOKUP RESPONSE: %s", event_res)
            current_app.logger.info("JOIN LOOKUP DATA: %s", getattr(event_res, "data", None))
            current_app.logger.info("JOIN LOOKUP ERROR: %s", getattr(event_res, "error", None))

            rows = getattr(event_res, "data", None) or []

            if len(rows) == 0:
                flash("Invalid event code.", "danger")
                return render_template("join_event.html")

            if len(rows) > 1:
                flash("Duplicate event codes found. Please contact the host.", "danger")
                return render_template("join_event.html")

            event = rows[0]

            session["join_event_id"] = event["id"]
            session["join_event_code"] = event_code
            return redirect(url_for("event.join_details"))

        except Exception as e:
            current_app.logger.exception("Could not verify event code: %s", e)
            flash(f"Could not verify event code: {e}", "danger")
            return render_template("join_event.html")

    return render_template("join_event.html")
@event_bp.route("/join/details", methods=["GET", "POST"])
def join_details():
    event_id = session.get("join_event_id")
    if not event_id:
        flash("Please enter the event code first.", "warning")
        return redirect(url_for("event.join_event"))

    sb = get_supabase()
    admin_sb = get_admin_supabase()

    try:
        event_res = (
            sb.table("events")
            .select("*")
            .eq("id", event_id)
            .maybe_single()
            .execute()
        )
        event = event_res.data if event_res else None

        if not event:
            flash("Event not found.", "danger")
            return redirect(url_for("event.join_event"))

        if request.method == "POST":
            full_name = request.form.get("full_name", "").strip()
            email = request.form.get("email", "").strip().lower()
            mobile_number = request.form.get("mobile_number", "").strip() or None
            batch_or_group = request.form.get("batch_or_group", "").strip() or None
            current_city = request.form.get("current_city", "").strip()
            password = request.form.get("password", "")
            confirm_password = request.form.get("confirm_password", "")
            attendance_status = request.form.get("attendance_status", "confirmed").strip()

            show_name = request.form.get("show_name") is not None
            show_phone = request.form.get("show_phone") is not None
            show_email = request.form.get("show_email") is not None
            show_travel_details = request.form.get("show_travel_details") is not None
            allow_contact = request.form.get("allow_contact") is not None

            if len(full_name) < 2:
                flash("Full name must be at least 2 characters.", "danger")
                return render_template("join_details.html", event=event)

            if "@" not in email or "." not in email:
                flash("Please enter a valid email address.", "danger")
                return render_template("join_details.html", event=event)

            if not current_city:
                flash("Current city is required.", "danger")
                return render_template("join_details.html", event=event)

            if len(current_city) > 100:
                flash("Current city is too long.", "danger")
                return render_template("join_details.html", event=event)

            if mobile_number and len(mobile_number) > 20:
                flash("Mobile number is too long.", "danger")
                return render_template("join_details.html", event=event)

            if batch_or_group and len(batch_or_group) > 100:
                flash("Batch / group is too long.", "danger")
                return render_template("join_details.html", event=event)

            if len(password) < 6:
                flash("Password must be at least 6 characters.", "danger")
                return render_template("join_details.html", event=event)

            if password != confirm_password:
                flash("Passwords do not match.", "danger")
                return render_template("join_details.html", event=event)

            if attendance_status not in ["confirmed", "maybe", "not_attending", "not_responded"]:
                flash("Invalid attendance status.", "danger")
                return render_template("join_details.html", event=event)

            existing = (
                admin_sb.table("participants")
                .select("id")
                .eq("event_id", event["id"])
                .eq("email", email)
                .maybe_single()
                .execute()
            )
            if existing and getattr(existing, "data", None):
                flash("You are already joined with this email for this event.", "warning")
                return render_template("join_details.html", event=event)

            user = None
            session_data = None

            try:
                auth_res = admin_sb.auth.admin.create_user({
                    "email": email,
                    "password": password,
                    "email_confirm": True,
                    "user_metadata": {
                        "full_name": full_name,
                        "role": "participant"
                    }
                })
                user = getattr(auth_res, "user", None)
            except AuthApiError as e:
                # If they already exist in the auth table, check if the password is correct
                if getattr(e, "code", None) == "email_exists" or "already been registered" in str(e).lower():
                    try:
                        auth_response = sb.auth.sign_in_with_password({
                            "email": email,
                            "password": password
                        })
                        user = getattr(auth_response, "user", None)
                        session_data = getattr(auth_response, "session", None)
                    except Exception:
                        flash("This email is already registered. Please enter the correct password to join the event with this account.", "danger")
                        return render_template("join_details.html", event=event)
                else:
                    flash(f"Registration failed: {e.message}", "danger")
                    return render_template("join_details.html", event=event)

            # Sign in to get session if we newly created the user
            if user and not session_data:
                try:
                    auth_response = sb.auth.sign_in_with_password({
                        "email": email,
                        "password": password
                    })
                    session_data = getattr(auth_response, "session", None)
                except Exception as e:
                    current_app.logger.exception("Login after registration failed: %s", e)

            if not user:
                flash("Registration failed. No user was created.", "danger")
                return render_template("join_details.html", event=event)

            if session_data:
                try:
                    session["supabase_access_token"] = session_data.access_token
                    session["supabase_refresh_token"] = session_data.refresh_token
                except Exception:
                    pass

            admin_sb.table("participants").insert({
                "event_id": event["id"],
                "full_name": full_name,
                "mobile_number": mobile_number,
                "email": email,
                "password_hash": "managed_by_supabase_auth",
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
            }).execute()

            session.pop("join_event_id", None)
            session.pop("join_event_code", None)

            flash("Profile saved successfully.", "success")
            return redirect(url_for("event.event_home", event_id=event["id"]))

        return render_template("join_details.html", event=event)

    except Exception as e:
        current_app.logger.exception("Could not load join details: %s", e)
        flash(f"Could not complete signup right now: {e}", "danger")
        return redirect(url_for("event.join_event"))


@event_bp.route("/", methods=["GET"])
def event_home():
    event_id = request.args.get("event_id")
    if not event_id:
        flash("Event not found.", "danger")
        return redirect(url_for("event.host_event"))

    sb = get_supabase()

    try:
        event_res = (
            sb.table("events")
            .select("*")
            .eq("id", event_id)
            .maybe_single()
            .execute()
        )
        event = event_res.data if event_res else None

        if not event:
            flash("Event not found.", "danger")
            return redirect(url_for("event.host_event"))

        host_name = None
        created_by = event.get("created_by")
        if created_by:
            try:
                p = (
                    sb.table("participants")
                    .select("full_name,email")
                    .eq("id", created_by)
                    .maybe_single()
                    .execute()
                )
                pdata = p.data if p else None
                if pdata:
                    host_name = pdata.get("full_name") or pdata.get("email")
            except Exception:
                host_name = None

        agenda = event.get("description") or event.get("agenda") or "No agenda provided."

        return render_template(
            "event_home.html",
            event=event,
            event_id=event_id,
            host_name=host_name,
            agenda=agenda,
        )

    except Exception as e:
        current_app.logger.exception("Could not load event home: %s", e)
        flash(f"Could not load event: {e}", "danger")
        return redirect(url_for("event.host_event"))