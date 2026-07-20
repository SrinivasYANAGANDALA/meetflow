from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from app.supabase_client import get_supabase

message_bp = Blueprint("message", __name__)

@message_bp.route("/<int:event_id>", methods=["GET", "POST"])
def messages(event_id):
    sb = get_supabase()

    # ----------------------------------------------------
    # Get Logged-in Participant
    # ----------------------------------------------------
    user_email = session.get("user_email")

    if not user_email:
        flash("Please log in first.", "warning")
        return redirect(url_for("auth.login"))

    participant_res = (
        sb.table("participants")
        .select("id, full_name")
        .eq("email", user_email)
        .eq("event_id", event_id)
        .maybe_single()
        .execute()
    )

    participant = getattr(participant_res, "data", None)

    if not participant:
        flash("You are not registered for this event.", "danger")
        return redirect(url_for("event.join_event"))

    participant_id = participant["id"]

    # ----------------------------------------------------
    # POST MESSAGE
    # ----------------------------------------------------
    if request.method == "POST":

        payload = {
            "event_id": event_id,
            "posted_by": participant_id,
            "title": request.form.get("title") or None,
            "message_text": request.form["message_text"].strip(),
            "category": request.form["category"],
            "is_pinned": request.form.get("is_pinned") == "on",
            "is_deleted": False,
        }

        try:
            sb.table("messages").insert(payload).execute()
            flash("Message posted successfully.", "success")

        except Exception as e:
            flash(f"Could not post message: {e}", "danger")

        return redirect(url_for("message.messages", event_id=event_id))

    # ----------------------------------------------------
    # GET MESSAGES WITH PARTICIPANT NAME
    # ----------------------------------------------------

    try:

        rows = (
            sb.table("messages")
            .select("""
                *,
                participants!messages_posted_by_fkey(
                    id,
                    full_name
                )
            """)
            .eq("event_id", event_id)
            .eq("is_deleted", False)
            .order("is_pinned", desc=True)
            .order("created_at", desc=True)
            .execute()
            .data
            or []
        )

    except Exception:

        # fallback if the FK name is different
        rows = (
            sb.table("messages")
            .select("*")
            .eq("event_id", event_id)
            .eq("is_deleted", False)
            .order("is_pinned", desc=True)
            .order("created_at", desc=True)
            .execute()
            .data
            or []
        )

        participants = (
            sb.table("participants")
            .select("id, full_name")
            .eq("event_id", event_id)
            .execute()
            .data
            or []
        )

        participant_map = {
            p["id"]: p["full_name"]
            for p in participants
        }

        for msg in rows:
            msg["sender_name"] = participant_map.get(
                msg.get("posted_by"),
                "Unknown User"
            )

    return render_template(
        "messages.html",
        messages=rows,
        event_id=event_id,
        participant=participant,
    )