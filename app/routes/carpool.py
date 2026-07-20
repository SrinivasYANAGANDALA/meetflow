from flask import Blueprint, request, render_template, redirect, url_for, flash, current_app
from datetime import datetime
from app.supabase_client import get_supabase, get_admin_supabase

carpool_bp = Blueprint("carpool", __name__)

STATUS_OPEN = "open"
STATUS_FULL = "full"
STATUS_CLOSED = "closed"

REQUEST_PENDING = "pending"
REQUEST_ACCEPTED = "accepted"
REQUEST_REJECTED = "rejected"


def utc_now_iso():
    return datetime.utcnow().isoformat()


def _extract_user(user_resp):
    if isinstance(user_resp, dict):
        return user_resp.get("user") or (user_resp.get("data") or {}).get("user")
    return getattr(user_resp, "user", None)


def get_current_participant_id(supabase, event_id):
    try:
        user_resp = supabase.auth.get_user()
    except Exception as e:
        current_app.logger.debug("Could not get auth user: %s", e)
        return None

    user = _extract_user(user_resp)
    if not user:
        return None

    user_email = (user.get("email") or "").lower() if isinstance(user, dict) else getattr(user, "email", "").lower()
    if not user_email:
        return None

    participant_res = (
        supabase.table("participants")
        .select("id")
        .eq("email", user_email)
        .eq("event_id", event_id)
        .maybe_single()
        .execute()
    )
    participant = getattr(participant_res, "data", None) if participant_res else None
    if participant and participant.get("id"):
        return participant["id"]

    fallback_res = (
        supabase.table("participants")
        .select("id")
        .eq("email", user_email)
        .maybe_single()
        .execute()
    )
    fallback = getattr(fallback_res, "data", None) if fallback_res else None
    return fallback.get("id") if fallback else None


def get_group_by_id(supabase, group_id):
    res = (
        supabase.table("carpool_groups")
        .select("*")
        .eq("id", group_id)
        .maybe_single()
        .execute()
    )
    return getattr(res, "data", None) if res else None


def get_request_by_id(supabase, request_id):
    res = (
        supabase.table("carpool_requests")
        .select("*")
        .eq("id", request_id)
        .maybe_single()
        .execute()
    )
    return getattr(res, "data", None) if res else None


def is_provider(participant_id, group):
    return bool(participant_id and group and participant_id == group.get("driver_participant_id"))


def build_person_view(person, reveal_private=False):
    if not person:
        return None
    return {
        "id": person.get("id"),
        "full_name": person.get("full_name") or "Unknown",
        "email": person.get("email") if reveal_private else None,
        "mobile_number": person.get("mobile_number") if reveal_private else None,
        "current_city": person.get("current_city") if reveal_private else None,
        "batch_or_group": person.get("batch_or_group") if reveal_private else None,
        "show_private": reveal_private,
    }


def refresh_group_status(supabase, group):
    accepted_res = (
        supabase.table("carpool_requests")
        .select("id", count="exact")
        .eq("carpool_group_id", group["id"])
        .eq("status", REQUEST_ACCEPTED)
        .execute()
    )

    accepted_count = getattr(accepted_res, "count", None)
    if accepted_count is None:
        accepted_count = len(getattr(accepted_res, "data", []) or [])

    seats_total = int(group.get("seats_available") or 0)
    remaining = max(seats_total - accepted_count, 0)

    if group.get("status") != STATUS_CLOSED:
        status = STATUS_FULL if remaining <= 0 else STATUS_OPEN
        supabase.table("carpool_groups").update({
            "status": status,
            "updated_at": utc_now_iso(),
        }).eq("id", group["id"]).execute()
        group["status"] = status

    group["remaining_seats"] = remaining
    return group


def attach_carpool_details(supabase, groups, current_participant_id=None):
    participant_cache = {}

    def load_participant(participant_id):
        if not participant_id:
            return None
        if participant_id not in participant_cache:
            res = (
                supabase.table("participants")
                .select("id, full_name, mobile_number, email, current_city, batch_or_group")
                .eq("id", participant_id)
                .maybe_single()
                .execute()
            )
            participant_cache[participant_id] = getattr(res, "data", None) if res else None
        return participant_cache[participant_id]

    for group in groups:
        req_res = (
            supabase.table("carpool_requests")
            .select("id, event_id, carpool_group_id, requester_participant_id, status, message, created_at, updated_at, accepted_at, rejected_at")
            .eq("carpool_group_id", group["id"])
            .eq("event_id", group["event_id"])
            .order("created_at", desc=False)
            .execute()
        )
        requests_data = getattr(req_res, "data", []) or []

        current_app.logger.info(
            "carpool group=%s driver=%s viewer=%s requests=%s",
            group["id"],
            group.get("driver_participant_id"),
            current_participant_id,
            len(requests_data),
        )

        accepted_count = sum(1 for r in requests_data if r.get("status") == REQUEST_ACCEPTED)
        seats_total = int(group.get("seats_available") or 0)
        remaining = max(seats_total - accepted_count, 0)

        if group.get("status") != STATUS_CLOSED:
            group["status"] = STATUS_FULL if remaining <= 0 else STATUS_OPEN

        group["remaining_seats"] = remaining
        group["is_provider"] = is_provider(current_participant_id, group)
        group["viewer_has_pending_request"] = any(
            r.get("requester_participant_id") == current_participant_id and r.get("status") == REQUEST_PENDING
            for r in requests_data
        )
        group["viewer_has_accepted_request"] = any(
            r.get("requester_participant_id") == current_participant_id and r.get("status") == REQUEST_ACCEPTED
            for r in requests_data
        )
        group["can_request"] = bool(
            current_participant_id
            and not group["is_provider"]
            and not group["viewer_has_pending_request"]
            and not group["viewer_has_accepted_request"]
            and remaining > 0
            and group["status"] == STATUS_OPEN
        )

        provider = load_participant(group.get("driver_participant_id"))
        group["provider"] = build_person_view(
            provider,
            reveal_private=group["is_provider"] or group["viewer_has_accepted_request"]
        )

        prepared_requests = []
        for req in requests_data:
            requester = load_participant(req.get("requester_participant_id"))
            req["requester"] = build_person_view(requester, reveal_private=group["is_provider"])
            req["is_mine"] = current_participant_id == req.get("requester_participant_id")
            prepared_requests.append(req)

        group["requests"] = prepared_requests

    return groups


@carpool_bp.route("/", methods=["GET"])
def index():
    event_id = request.args.get("event_id")
    if event_id and event_id.isdigit():
        return redirect(url_for("carpool.board", event_id=int(event_id)))
    flash("Event ID is required to view the carpool board.", "warning")
    return redirect(url_for("main.welcome"))


@carpool_bp.route("/board/<int:event_id>", methods=["GET", "POST"])
def board(event_id):
    supabase = get_supabase()
    participant_id = get_current_participant_id(supabase, event_id)

    if request.method == "POST":
        if not participant_id:
            flash("Please join the event first or log in with a participant account.", "danger")
            return redirect(url_for("carpool.board", event_id=event_id))

        try:
            total_seats = max(int(request.form["seats_available"]), 1)
            supabase.table("carpool_groups").insert({
                "event_id": event_id,
                "title": request.form["title"].strip(),
                "origin_city": request.form["origin_city"].strip(),
                "origin_area": (request.form.get("origin_area") or "").strip() or None,
                "driver_participant_id": participant_id,
                "vehicle_type": (request.form.get("vehicle_type") or "").strip() or None,
                "departure_date": request.form["departure_date"],
                "departure_time": request.form["departure_time"],
                "seats_available": total_seats,
                "pickup_notes": (request.form.get("pickup_notes") or "").strip() or None,
                "contact_preference": (request.form.get("contact_preference") or "").strip() or None,
                "location_url": (request.form.get("location_url") or "").strip() or None,
                "status": STATUS_OPEN,
                "created_by": participant_id,
                "updated_at": utc_now_iso(),
            }).execute()

            flash("Carpool offer created successfully.", "success")
        except Exception as e:
            current_app.logger.exception("Error creating carpool offer: %s", e)
            flash(f"Error creating carpool offer: {str(e)}", "danger")

        return redirect(url_for("carpool.board", event_id=event_id))

    # Use admin client for all reads so that RLS does not hide
    # join requests from other participants when the provider views the board.
    admin_sb = get_admin_supabase()
    groups_res = (
        admin_sb.table("carpool_groups")
        .select("*")
        .eq("event_id", event_id)
        .order("created_at", desc=True)
        .execute()
    )
    groups = getattr(groups_res, "data", []) or []
    groups = attach_carpool_details(admin_sb, groups, participant_id)

    return render_template("carpool_board.html", groups=groups, event_id=event_id, current_participant_id=participant_id)


@carpool_bp.route("/request", methods=["POST"])
def request_join():
    public_sb = get_supabase()
    admin_sb = get_admin_supabase()
    event_id = int(request.form["event_id"])
    group_id = int(request.form["group_id"])

    participant_id = get_current_participant_id(public_sb, event_id)
    if not participant_id:
        flash("Please join the event first or log in with a participant account.", "danger")
        return redirect(url_for("carpool.board", event_id=event_id))

    group = get_group_by_id(admin_sb, group_id)
    if not group or group.get("event_id") != event_id:
        flash("Carpool offer not found.", "danger")
        return redirect(url_for("carpool.board", event_id=event_id))

    if is_provider(participant_id, group):
        flash("You cannot request to join your own carpool offer.", "warning")
        return redirect(url_for("carpool.board", event_id=event_id))

    group = refresh_group_status(admin_sb, group)
    if group["status"] == STATUS_FULL:
        flash("This carpool offer is already full.", "warning")
        return redirect(url_for("carpool.board", event_id=event_id))

    existing_res = (
        admin_sb.table("carpool_requests")
        .select("id, status")
        .eq("carpool_group_id", group_id)
        .eq("requester_participant_id", participant_id)
        .in_("status", [REQUEST_PENDING, REQUEST_ACCEPTED])
        .maybe_single()
        .execute()
    )
    existing = getattr(existing_res, "data", None) if existing_res else None
    if existing:
        flash("You already have an active request for this carpool offer.", "warning")
        return redirect(url_for("carpool.board", event_id=event_id))

    try:
        admin_sb.table("carpool_requests").insert({
            "event_id": event_id,
            "carpool_group_id": group_id,
            "requester_participant_id": participant_id,
            "message": (request.form.get("message") or "").strip() or None,
            "status": REQUEST_PENDING,
            "updated_at": utc_now_iso(),
        }).execute()
        flash("Join request sent to the provider.", "success")
    except Exception as e:
        current_app.logger.exception("Error sending request: %s", e)
        flash(f"Error sending request: {str(e)}", "danger")

    return redirect(url_for("carpool.board", event_id=event_id))


@carpool_bp.route("/approve", methods=["POST"])
def approve_request():
    public_sb = get_supabase()
    admin_sb = get_admin_supabase()
    request_id = int(request.form["request_id"])
    req = get_request_by_id(admin_sb, request_id)

    if not req:
        flash("Request not found.", "danger")
        return redirect(request.referrer or url_for("main.welcome"))

    participant_id = get_current_participant_id(public_sb, req["event_id"])
    group = get_group_by_id(admin_sb, req["carpool_group_id"])

    if not group:
        flash("Carpool offer not found.", "danger")
        return redirect(url_for("carpool.board", event_id=req["event_id"]))

    if not is_provider(participant_id, group):
        flash("Only the provider can accept requests for this offer.", "danger")
        return redirect(url_for("carpool.board", event_id=req["event_id"]))

    if req.get("status") != REQUEST_PENDING:
        flash("Only pending requests can be accepted.", "warning")
        return redirect(url_for("carpool.board", event_id=req["event_id"]))

    group = refresh_group_status(admin_sb, group)
    if group["status"] == STATUS_FULL:
        flash("No seats are available for this offer.", "warning")
        return redirect(url_for("carpool.board", event_id=req["event_id"]))

    try:
        now = utc_now_iso()
        admin_sb.table("carpool_requests").update({
            "status": REQUEST_ACCEPTED,
            "accepted_at": now,
            "updated_at": now,
        }).eq("id", request_id).execute()

        refresh_group_status(admin_sb, group)
        flash("Request accepted. Provider details are now visible to the accepted participant.", "success")
    except Exception as e:
        current_app.logger.exception("Error accepting request: %s", e)
        flash(f"Error accepting request: {str(e)}", "danger")

    return redirect(url_for("carpool.board", event_id=req["event_id"]))


@carpool_bp.route("/reject", methods=["POST"])
def reject_request():
    public_sb = get_supabase()
    admin_sb = get_admin_supabase()
    request_id = int(request.form["request_id"])
    req = get_request_by_id(admin_sb, request_id)

    if not req:
        flash("Request not found.", "danger")
        return redirect(request.referrer or url_for("main.welcome"))

    group = get_group_by_id(admin_sb, req["carpool_group_id"])
    participant_id = get_current_participant_id(public_sb, req["event_id"])

    if not group:
        flash("Carpool offer not found.", "danger")
        return redirect(url_for("carpool.board", event_id=req["event_id"]))

    if not is_provider(participant_id, group):
        flash("Only the provider can reject requests for this offer.", "danger")
        return redirect(url_for("carpool.board", event_id=req["event_id"]))

    if req.get("status") != REQUEST_PENDING:
        flash("Only pending requests can be rejected.", "warning")
        return redirect(url_for("carpool.board", event_id=req["event_id"]))

    try:
        now = utc_now_iso()
        admin_sb.table("carpool_requests").update({
            "status": REQUEST_REJECTED,
            "rejected_at": now,
            "updated_at": now,
        }).eq("id", request_id).execute()
        flash("Request rejected.", "success")
    except Exception as e:
        current_app.logger.exception("Error rejecting request: %s", e)
        flash(f"Error rejecting request: {str(e)}", "danger")

    return redirect(url_for("carpool.board", event_id=req["event_id"]))


@carpool_bp.route("/offer/update", methods=["POST"])
def update_offer():
    public_sb = get_supabase()
    admin_sb = get_admin_supabase()
    event_id = int(request.form["event_id"])
    group_id = int(request.form["group_id"])

    participant_id = get_current_participant_id(public_sb, event_id)
    if not participant_id:
        flash("Please log in first.", "danger")
        return redirect(url_for("carpool.board", event_id=event_id))

    group = get_group_by_id(admin_sb, group_id)
    if not group or group.get("event_id") != event_id:
        flash("Carpool offer not found.", "danger")
        return redirect(url_for("carpool.board", event_id=event_id))

    if not is_provider(participant_id, group):
        flash("Only the provider can update this carpool offer.", "danger")
        return redirect(url_for("carpool.board", event_id=event_id))

    location_url = (request.form.get("location_url") or "").strip()
    seats_available = max(int(request.form.get("seats_available") or 1), 1)
    status = (request.form.get("status") or STATUS_OPEN).strip().lower()
    if status not in {STATUS_OPEN, STATUS_FULL, STATUS_CLOSED}:
        status = STATUS_OPEN

    try:
        admin_sb.table("carpool_groups").update({
            "seats_available": seats_available,
            "status": status,
            "pickup_notes": (request.form.get("pickup_notes") or "").strip() or group.get("pickup_notes"),
            "contact_preference": (request.form.get("contact_preference") or "").strip() or group.get("contact_preference"),
            "location_url": location_url or None,
            "updated_at": utc_now_iso(),
        }).eq("id", group_id).execute()

        refreshed = get_group_by_id(admin_sb, group_id)
        if refreshed and status != STATUS_CLOSED:
            refresh_group_status(admin_sb, refreshed)

        flash("Carpool offer updated.", "success")
    except Exception as e:
        current_app.logger.exception("Error updating carpool offer: %s", e)
        flash(f"Error updating carpool offer: {str(e)}", "danger")

    return redirect(url_for("carpool.board", event_id=event_id))