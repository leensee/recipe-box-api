from security_utils import hash_password, verify_password, DUMMY_HASH
from app.data.auth_data import get_user_by_username, insert_user
import sqlite3
from datetime import datetime, timedelta, timezone
import jwt # pyright: ignore[reportMissingImports]
from flask import current_app

def _has_text(data, *fields):
    """True if data is a dict and every field is a non-empty string."""
    return isinstance(data, dict) and all(
        isinstance(data.get(field), str) and data[field] for field in fields
    )

def register_user(data):
    if not _has_text(data, "username", "email", "password"):
        return {
            "status": "invalid_input",
            "errors": ["Username, email, and password are required"],
        }
    username = data.get("username")
    email = data.get("email")
    password = data.get("password")
    password_hash = hash_password(password)
    try:
        new_user_id = insert_user(username, email, password_hash)
    except sqlite3.IntegrityError:
        return {
            "status": "conflict",
            "errors": ["Username or email already exists"],
        }
    return {
        "status": "created",
        "user": {
            "id": new_user_id,
            "username": username,
            "email": email,
        }
    }

def authenticate_user(data):
    if not _has_text(data, "username", "password"):
        return {
                "status": "invalid_input",
                "errors": ["Username and password are required"],
            }        
    user = get_user_by_username(data["username"])
    if user:
        stored_hash = user["password_hash"]
    else:
        stored_hash = DUMMY_HASH
    password_ok = verify_password(stored_hash, data["password"])
    if not user or not password_ok:    
        return {
                "status": "invalid_credentials",
                "errors": ["Invalid username or password"],
            }
    payload = {
            "sub": str(user["id"]),
            "role": user["role"],
            "exp": datetime.now(timezone.utc) + timedelta(hours=1),
        }
    token = jwt.encode(payload, current_app.config["JWT_SECRET"], algorithm="HS256")
    
    return {
            "status": "authenticated",
            "user": {
                "id": user["id"],
                "username": user["username"],
                "role": user["role"],
                "token": token,
            }
        }
