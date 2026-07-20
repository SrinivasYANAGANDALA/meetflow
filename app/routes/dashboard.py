from collections import Counter
from io import BytesIO, StringIO
import csv
from flask import Blueprint, render_template, request, flash, redirect, url_for
from app.supabase_client import get_supabase, get_admin_supabase
from app.mail_utils import send_default_mail
import openpyxl
dashboard_bp = Blueprint("dashboard", __name__)

def extract_emails_from_upload(upload_file):
    if not upload_file or not upload_file.filename:
        return []

    filename = upload_file.filename.lower()

    if filename.endswith(".csv"):
        content = upload_file.read().decode("utf-8", errors="ignore")
        reader = csv.DictReader(StringIO(content))
        emails = []
        for row in reader:
            for key, value in row.items():
                if key and key.strip().lower() == "email" and value:
                    emails.append(value.strip().lower())
        return emails

    if filename.endswith(".xlsx") or filename.endswith(".xls"):
        wb = openpyxl.load_workbook(BytesIO(upload_file.read()), data_only=True)
        sheet = wb.active
        rows = list(sheet.iter_rows(values_only=True))
        if not rows:
            return []

        headers = [str(h).strip().lower() if h is not None else "" for h in rows[0]]
        if "email" not in headers:
            return []

        email_index = headers.index("email")
        emails = []
        for row in rows[1:]:
            if row and len(row) > email_index and row[email_index]:
                emails.append(str(row[email_index]).strip().lower())
        return emails

    return []


def build_invitation_mail(event, custom_message):
    venue_name = event.get("venue_name") or "Venue will be shared soon"
    venue_address = event.get("venue_address") or "Address will be shared soon"
    map_url = event.get("venue_google_map_url") or "Not provided"

    return f"""
Hello,

You are warmly invited to join the event: {event['event_name']}.

{custom_message}

Event Details
-------------
Event Name: {event['event_name']}
Event Code: {event['event_code']}
Start: {event.get('start_datetime') or 'Not set'}
End: {event.get('end_datetime') or 'Not set'}
Venue: {venue_name}
Address: {venue_address}
Google Maps: {map_url}

How to Join
-----------
Use this event code while registering or joining:
{event['event_code']}

We look forward to your presence.

Best regards,
MeetFlow Event Team
""".strip()


@dashboard_bp.route("/<int:event_id>", methods=["GET", "POST"])
def dashboard(event_id):
    sb = get_supabase()

    event_res = (
        sb.table("events")
        .select("*")
        .eq("id", event_id)
        .maybe_single()
        .execute()
    )
    event = event_res.data

    if not event:
        flash("Event not found.", "danger")
        return redirect(url_for("event.host_event"))

    participants = (
        sb.table("participants")
        .select("*")
        .eq("event_id", event_id)
        .execute()
        .data or []
    )
    travel_plans = (
        get_admin_supabase().table("travel_plans")
        .select("*")
        .eq("event_id", event_id)
        .execute()
        .data or []
    )
    carpool_groups = (
        sb.table("carpool_groups")
        .select("*")
        .eq("event_id", event_id)
        .execute()
        .data or []
    )
    messages = (
        sb.table("messages")
        .select("*")
        .eq("event_id", event_id)
        .eq("is_deleted", False)
        .order("created_at", desc=True)
        .execute()
        .data or []
    )

    if request.method == "POST":
        action = request.form.get("action", "send_mail")

        if action == "send_mail":
            target = request.form.get("target", "single")
            subject = request.form.get("subject", "").strip()
            body = request.form.get("body", "").strip()
            email = request.form.get("email", "").strip().lower()
            upload_file = request.files.get("bulk_file")

            recipients = []

            if target == "single" and email:
                recipients = [email]

            elif target == "bulk_upload":
                recipients = extract_emails_from_upload(upload_file)

            recipients = list({r for r in recipients if r and "@" in r})

            if not recipients:
                flash("No valid recipient emails found.", "warning")
                return redirect(url_for("dashboard.dashboard", event_id=event_id))

            if not subject:
                subject = f"Invitation: {event['event_name']}"

            full_body = build_invitation_mail(event, body)

            sent_count = 0
            failed_count = 0

            for recipient in recipients:
                try:
                    send_default_mail(
                        subject=subject,
                        recipients=[recipient],
                        body=full_body
                    )
                    sent_count += 1
                except Exception:
                    failed_count += 1

            if sent_count and failed_count == 0:
                flash(f"Invitation sent successfully to {sent_count} recipient(s).", "success")
            elif sent_count and failed_count:
                flash(
                    f"Invitation sent to {sent_count} recipient(s), failed for {failed_count}.",
                    "warning"
                )
            else:
                flash("Failed to send invitations.", "danger")

            return redirect(url_for("dashboard.dashboard", event_id=event_id))

    summary = {
        "total_registered": len(participants),
        "attendance_summary": dict(
            Counter((p.get("attendance_status") or "Unknown").title() for p in participants)
        ),
        "city_summary": dict(
            Counter((p.get("current_city") or "Unknown").title() for p in participants)
        ),
        "travel_mode_summary": dict(
            Counter((t.get("travel_mode") or "Unknown").title() for t in travel_plans)
        ),
        "carpools": len(carpool_groups),
        "messages": len(messages),
        "travel_plans": len(travel_plans),
    }

    nav_links = [
        {"label": "Messages", "url": url_for("message.messages", event_id=event_id)},
        {"label": "Carpool Board", "url": url_for("carpool.board", event_id=event_id)},
        {"label": "Participants", "url": url_for("participant.directory", event_id=event_id)},
        {"label": "Profile", "url": url_for("profile.profile", event_id=event_id)},
        {"label": "Settings", "url": url_for("settings.settings", event_id=event_id)},
        {"label": "Travel Form", "url": url_for("travel.travel_form", event_id=event_id)},
    ]

    return render_template(
        "dashboard.html",
        summary=summary,
        event_id=event_id,
        event=event,
        participants=participants,
        travel_plans=travel_plans,
        carpool_groups=carpool_groups,
        messages=messages,
        nav_links=nav_links,
    )