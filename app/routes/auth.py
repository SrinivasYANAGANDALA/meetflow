import re
import random
from datetime import datetime, timedelta
from app.supabase_client import get_admin_supabase
from flask import Blueprint, render_template, request, redirect, session, url_for, flash, current_app
from werkzeug.security import generate_password_hash, check_password_hash
from supabase_auth.errors import AuthApiError
from app.supabase_client import get_supabase, get_admin_supabase, clear_supabase_session, persist_supabase_session
from flask_mail import Mail, Message

mail = Mail()
auth_bp = Blueprint("auth", __name__)

def validate_password(password: str, confirm_password: str):
    if not password or not confirm_password:
        return "Password and confirm password are required."
    if len(password) < 6:
        return "Password must be at least 6 characters."
    if password != confirm_password:
        return "Passwords do not match."
    return None


def normalize_name(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (value or "").strip().lower())


def is_email(value: str) -> bool:
    value = (value or "").strip().lower()
    return "@" in value and "." in value


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        sb = get_admin_supabase()

        full_name = request.form.get("full_name", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        role = request.form.get("role", "participant").strip()
        event_code = request.form.get("event_code", "").strip()
        current_city = request.form.get("current_city", "").strip() or None
        mobile_number = request.form.get("mobile_number", "").strip() or None
        batch_or_group = request.form.get("batch_or_group", "").strip() or None
        email = request.form.get("email", "").strip().lower()

        if len(full_name) < 2:
            flash("Full name must be at least 2 characters.", "danger")
            return render_template("register.html")

        if not email or "@" not in email or "." not in email:
            flash("Please enter a valid email address.", "danger")
            return render_template("register.html")

        validation_error = validate_password(password, confirm_password)
        if validation_error:
            flash(validation_error, "danger")
            return render_template("register.html")

        try:
            event_id = None
            if event_code:
                event_res = (
                    sb.table("events")
                    .select("id")
                    .eq("event_code", event_code)
                    .maybe_single()
                    .execute()
                )
                event = getattr(event_res, "data", None) if event_res else None
                if event:
                    event_id = event["id"]

            # Only enforce duplicate participant records per event.
            if event_id is not None:
                existing_name = (
                    sb.table("participants")
                    .select("id")
                    .eq("event_id", event_id)
                    .ilike("full_name", full_name)
                    .maybe_single()
                    .execute()
                )
                if getattr(existing_name, "data", None):
                    flash("A user with this full name already exists for this event.", "warning")
                    return render_template("register.html")

                existing_email = (
                    sb.table("participants")
                    .select("id")
                    .eq("event_id", event_id)
                    .eq("email", email)
                    .maybe_single()
                    .execute()
                )
                if getattr(existing_email, "data", None):
                    flash("A user with this email already exists for this event.", "warning")
                    return render_template("register.html")

            # Try to create user in Supabase Auth
            try:
                sb.auth.admin.create_user({
                    "email": email,
                    "password": password,
                    "email_confirm": True,
                    "user_metadata": {
                        "full_name": full_name,
                        "role": role
                    }
                })
            except AuthApiError as auth_err:
                # If email already registered in Supabase auth, we continue to verify the password
                if auth_err.code != "email_exists" and "already been registered" not in str(auth_err).lower():
                    raise auth_err

            # Verify credentials by signing in
            anon_sb = get_supabase()
            anon_sb.auth.sign_in_with_password({"email": email, "password": password})

            payload = {
                "event_id": event_id,
                "full_name": full_name,
                "mobile_number": mobile_number,
                "email": email,
                "password_hash": generate_password_hash(password),
                "batch_or_group": batch_or_group,
                "current_city": current_city,
                "attendance_status": "not_responded",
                "profile_status": "completed",
                "role": role,
                "show_name": True,
                "show_phone": True,
                "show_email": False,
                "show_travel_details": True,
                "allow_contact": True,
            }

            sb.table("participants").insert(payload).execute()
            flash("Registration successful. You can now log in.", "success")
            return redirect(url_for("auth.login"))

        except Exception as e:
            current_app.logger.exception("Registration error: %s", e)
            flash(f"Registration failed: {e}", "danger")
            return render_template("register.html")

    return render_template("register.html")


def find_participant_by_login_id(sb, login_id: str):
    login_id = (login_id or "").strip()
    if not login_id:
        return []

    try:
        if is_email(login_id):
            participant_res = sb.table("participants").select("*").ilike("email", login_id.strip().lower()).execute()
            participants = getattr(participant_res, "data", None) or []
            return participants

        normalized_name = normalize_name(login_id)
        participant_res = sb.table("participants").select("*").execute()
        participants = getattr(participant_res, "data", None) or []

        exact_matches = [
            p for p in participants
            if normalize_name(p.get("full_name")) == normalized_name
        ]
        if exact_matches:
            return exact_matches

        substring_matches = [
            p for p in participants
            if normalized_name in normalize_name(p.get("full_name"))
        ]
        return substring_matches
    except Exception:
        return []


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        sb = get_supabase()
        login_id = request.form.get("login_id", "").strip()
        password = request.form.get("password", "")

        if not login_id:
            flash("Please enter your full name.", "danger")
            return render_template("login.html")

        if not password:
            flash("Password is required.", "danger")
            return render_template("login.html")

        try:
            matching = find_participant_by_login_id(sb, login_id)
            if len(matching) == 0:
                flash("Invalid full name or password.", "danger")
                return render_template("login.html")

            participant = None
            if len(matching) == 1:
                participant = matching[0]
            else:
                emails = [ (p.get("email") or "").strip().lower() for p in matching if p.get("email") ]
                if len(set(emails)) == 1 and emails[0]:
                    participant = matching[0]
                else:
                    flash("Multiple accounts found with that name. Please contact support.", "danger")
                    return render_template("login.html")

            stored_hash = participant.get("password_hash")
            user_email = (participant.get("email") or "").strip().lower()
            supabase_logged_in = False

            if stored_hash == "managed_by_supabase_auth":
                if not user_email:
                    flash("Invalid full name or password.", "danger")
                    return render_template("login.html")
                try:
                    auth_response = sb.auth.sign_in_with_password({"email": user_email, "password": password})
                    persist_supabase_session(auth_response)
                    supabase_logged_in = True
                except AuthApiError as auth_error:
                    current_app.logger.info("Supabase login failed for %s: %s", user_email, auth_error)
                    flash("Invalid full name or password.", "danger")
                    return render_template("login.html")

            elif stored_hash:
                if not check_password_hash(stored_hash, password):
                    flash("Invalid full name or password.", "danger")
                    return render_template("login.html")
                if user_email:
                    try:
                        auth_response = sb.auth.sign_in_with_password({"email": user_email, "password": password})
                        persist_supabase_session(auth_response)
                        supabase_logged_in = True
                    except AuthApiError:
                        current_app.logger.info("Local login succeeded but Supabase session not available for %s", user_email)
            else:
                flash("Invalid full name or password.", "danger")
                return render_template("login.html")

            session["user_id"] = participant["id"]
            session["user_full_name"] = participant["full_name"]
            session["user_email"] = user_email
            session["event_id"] = participant.get("event_id")

            event_id = participant.get("event_id")
            flash("Logged in successfully.", "success")
            if supabase_logged_in and event_id:
                return redirect(url_for("dashboard.dashboard", event_id=event_id))
            return redirect(url_for("profile.profile", event_id=event_id))

        except Exception as e:
            current_app.logger.exception("Login error: %s", e)
            flash("Login failed due to a server error.", "danger")
            return render_template("login.html")

    return render_template("login.html")

@auth_bp.route("/logout")
def logout():
    session.clear()
    clear_supabase_session()
    flash("Logged out.", "success")
    return redirect(url_for("auth.login"))


@auth_bp.route("/me")
def me():
    return {
        "user_id": session.get("user_id"),
        "full_name": session.get("user_full_name"),
        "event_id": session.get("event_id")
    }
def generate_otp():
    return str(random.randint(100000, 999999))

def send_reset_otp_email(email, otp):
    subject = "Your password reset OTP"
    body = f"""
Hello,

Your OTP for password reset is: {otp}

This OTP is valid for 10 minutes.

If you did not request this, please ignore this email.
"""

    msg = Message(
        subject=subject,
        recipients=[email],
        body=body,
        sender=current_app.config.get("MAIL_DEFAULT_SENDER")
    )

    mail.send(msg)
    current_app.logger.info("Reset OTP email sent to %s", email)
@auth_bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()

        if not email:
            flash("Email is required.", "danger")
            return render_template("forgot_password.html")

        sb = get_admin_supabase()
        user_res = (
            sb.table("participants")
            .select("id, email")
            .eq("email", email)
            .maybe_single()
            .execute()
        )

        user = getattr(user_res, "data", None)
        if not user:
            flash("No account found with this email.", "danger")
            return render_template("forgot_password.html")

        otp = generate_otp()
        session["reset_email"] = email
        session["reset_otp"] = otp
        session["otp_expires_at"] = (datetime.utcnow() + timedelta(minutes=10)).isoformat()
        session["otp_verified"] = False

        try:
            send_reset_otp_email(email, otp)
            flash("OTP sent to your email.", "success")
            return redirect(url_for("auth.verify_otp"))
        except Exception as e:
            current_app.logger.exception("Failed to send OTP: %s", e)
            flash("Failed to send OTP. Try again.", "danger")

    return render_template("forgot_password.html")


@auth_bp.route("/verify-otp", methods=["GET", "POST"])
def verify_otp():
    if request.method == "POST":
        entered_otp = request.form.get("otp", "").strip()

        stored_otp = session.get("reset_otp")
        expires_at = session.get("otp_expires_at")

        if not stored_otp or not expires_at:
            flash("OTP session expired. Please request again.", "danger")
            return redirect(url_for("auth.forgot_password"))

        if datetime.utcnow() > datetime.fromisoformat(expires_at):
            session.pop("reset_email", None)
            session.pop("reset_otp", None)
            session.pop("otp_expires_at", None)
            session.pop("otp_verified", None)
            flash("OTP expired. Please request again.", "danger")
            return redirect(url_for("auth.forgot_password"))

        if entered_otp != stored_otp:
            flash("Invalid OTP.", "danger")
            return render_template("verify_otp.html")

        session["otp_verified"] = True
        flash("OTP verified successfully.", "success")
        return redirect(url_for("auth.reset_password"))

    return render_template("verify_otp.html")


@auth_bp.route("/reset-password", methods=["GET", "POST"])
def reset_password():
    if not session.get("otp_verified"):
        flash("Please verify OTP first.", "danger")
        return redirect(url_for("auth.forgot_password"))

    email = session.get("reset_email")

    if request.method == "POST":
        new_password = request.form.get("password") or request.form.get("new_password") or ""
        confirm_password = request.form.get("confirm_password", "")

        if not email:
            flash("Session expired. Please start again.", "danger")
            return redirect(url_for("auth.forgot_password"))

        if not new_password or len(new_password) < 6:
            flash("Password must be at least 6 characters.", "danger")
            return render_template("reset_password.html", email=email)

        if new_password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template("reset_password.html", email=email)

        try:
            sb = get_admin_supabase()
            password_hash = generate_password_hash(new_password)

            sb.table("participants").update({
                "password_hash": password_hash
            }).eq("email", email).execute()

            # Update password in Supabase Auth if the user exists there
            try:
                users = sb.auth.admin.list_users()
                user = next((u for u in users if (u.email or "").strip().lower() == email.strip().lower()), None)
                if user:
                    sb.auth.admin.update_user_by_id(user.id, {"password": new_password})
            except Exception as auth_err:
                current_app.logger.warning("Could not update password in Supabase Auth: %s", auth_err)

            session.pop("reset_email", None)
            session.pop("reset_otp", None)
            session.pop("otp_expires_at", None)
            session.pop("otp_verified", None)

            flash("Password updated successfully.", "success")
            return redirect(url_for("auth.login"))
        except Exception as e:
            current_app.logger.exception("Password reset failed: %s", e)
            flash("Failed to update password.", "danger")

    return render_template("reset_password.html", email=email)