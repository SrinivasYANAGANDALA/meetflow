from functools import wraps
from flask import session, redirect, url_for, flash, request

def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not session.get("participant_id"):
            flash("Please register or join the event first.", "warning")
            return redirect(url_for("main.home"))
        return f(*args, **kwargs)
    return wrapper

def event_context_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not session.get("event_id"):
            flash("Event context missing. Please open the event link again.", "danger")
            return redirect(url_for("main.home"))
        return f(*args, **kwargs)
    return wrapper