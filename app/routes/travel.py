from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    session,
)

from app.supabase_client import get_supabase, get_admin_supabase
from app.services.travel_service import upsert_travel_plan, get_travel_plan_by_participant

travel_bp = Blueprint("travel", __name__)


@travel_bp.route("/<int:event_id>", methods=["GET", "POST"])
def travel_form(event_id):

    sb = get_supabase()

    # ----------------------------------------------------
    # Logged in user
    # ----------------------------------------------------
    user_email = session.get("user_email")

    if not user_email:
        flash("Please login first.", "warning")
        return redirect(url_for("auth.login"))

    # ----------------------------------------------------
    # Current participant
    # ----------------------------------------------------
    participant_res = (
        sb.table("participants")
        .select("*")
        .eq("email", user_email)
        .eq("event_id", event_id)
        .maybe_single()
        .execute()
    )

    participant = participant_res.data

    if participant is None:
        flash("You are not registered for this event.", "danger")
        return redirect(url_for("dashboard.dashboard", event_id=event_id))

    participant_id = participant["id"]

    # ----------------------------------------------------
    # Save travel plan
    # ----------------------------------------------------
    if request.method == "POST":

        offer_carpool = request.form.get("offer_carpool") == "on"

        travel_note = request.form.get("travel_note", "").strip()

        if offer_carpool:
            travel_note = (
                f"Offers carpool. {travel_note}"
                if travel_note
                else "Offers carpool."
            )

        payload = {
            "event_id": event_id,
            "participant_id": participant_id,
            "origin_city": request.form["origin_city"],
            "origin_area": request.form.get("origin_area") or None,
            "google_maps_link": request.form.get("google_maps_link") or None,
            "travel_mode": request.form["travel_mode"],
            "departure_date": request.form.get("departure_date") or None,
            "departure_time": request.form.get("departure_time") or None,
            "expected_arrival_date": request.form.get("expected_arrival_date") or None,
            "expected_arrival_time": request.form.get("expected_arrival_time") or None,
            "return_date": request.form.get("return_date") or None,
            "return_time": request.form.get("return_time") or None,
            "people_count": int(request.form.get("people_count") or 1),
            "luggage_count": int(request.form.get("luggage_count") or 0),
            "travel_note": travel_note,
        }

        try:
            upsert_travel_plan(payload)

            flash("Travel plan saved successfully.", "success")

            return redirect(
                url_for(
                    "travel.travel_form",
                    event_id=event_id,
                )
            )

        except Exception as e:
            flash(f"Could not save travel plan: {e}", "danger")

    # ----------------------------------------------------
    # Load current participant's own travel plan
    # ----------------------------------------------------
    travel_plan = None
    offer_carpool = False
    display_note = ""
    try:
        travel_plan = get_travel_plan_by_participant(participant_id, use_admin=True)
        if travel_plan:
            note = travel_plan.get("travel_note") or ""
            if note.startswith("Offers carpool."):
                offer_carpool = True
                if note.startswith("Offers carpool. "):
                    display_note = note[16:]
                else:
                    display_note = ""
            else:
                display_note = note
    except Exception as e:
        print("Error fetching own travel plan:", e)

    # ----------------------------------------------------
    # Load travel plans of OTHER participants
    # ----------------------------------------------------

    try:

        plans_res = (
            get_admin_supabase().table("travel_plans")
            .select("""
                id,
                origin_city,
                origin_area,
                google_maps_link,
                travel_mode,
                departure_date,
                departure_time,
                expected_arrival_date,
                expected_arrival_time,
                return_date,
                return_time,
                people_count,
                luggage_count,
                travel_note,
                created_at,
                participant_id,
                participants!travel_plans_participant_id_fkey(
                    id,
                    full_name,
                    email,
                    mobile_number,
                    current_city,
                    batch_or_group,
                    show_name,
                    show_email,
                    show_phone
                )
            """)
            .eq("event_id", event_id)
            .order("created_at", desc=True)
            .execute()
        )

        travel_plans = plans_res.data or []

        # Map travel mode to readable label
        travel_mode_map = {
            "own_car": "Own Car",
            "need_carpool": "Need Carpool",
            "train": "Train",
            "bus": "Bus",
            "flight": "Flight",
            "taxi": "Taxi",
            "not_decided": "Not Decided"
        }
        for plan in travel_plans:
            plan["travel_mode_display"] = travel_mode_map.get(plan.get("travel_mode"), "Other")

    except Exception as e:

        print("Travel Plan Error:", e)

        travel_plans = []

    return render_template(
        "travel_form.html",
        participant=participant,
        event_id=event_id,
        travel_plans=travel_plans,
        travel_plan=travel_plan,
        display_note=display_note,
        offer_carpool=offer_carpool,
    )