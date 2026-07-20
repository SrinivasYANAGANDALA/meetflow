from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash

def now_str():
    return datetime.utcnow().isoformat()

def hash_password(raw_password):
    return generate_password_hash(raw_password)

def verify_password(raw_password, hashed_password):
    return check_password_hash(hashed_password, raw_password)

def to_bool(value):
    return str(value).lower() in {"1", "true", "yes", "on"}

def clean_text(value):
    return (value or "").strip()

def safe_get(form, key, default=None):
    value = form.get(key, default)
    return value if value not in ("", None) else default