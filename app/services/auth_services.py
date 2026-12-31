from security_utils import hash_password, verify_password, DUMMY_HASH
from sqlalchemy.exc import IntegrityError
from app.extensions import db
from app.models_orm import User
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
        new_user = User()
        new_user.username = username
        new_user.email = email
        new_user.password_hash = password_hash
        db.session.add(new_user)
        db.session.flush()
        new_user_id = new_user.id
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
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
    user = User.query.filter(User.username.collate("NOCASE") == data["username"]).first()
    if user:
        stored_hash = user.password_hash
    else:
        stored_hash = DUMMY_HASH
    password_ok = verify_password(stored_hash, data["password"])
    if not user or not password_ok:    
        return {
                "status": "invalid_credentials",
                "errors": ["Invalid username or password"],
            }
    payload = {
            "sub": str(user.id),
            "role": user.role,
            "exp": datetime.now(timezone.utc) + timedelta(hours=1),
        }
    token = jwt.encode(payload, current_app.config["JWT_SECRET"], algorithm="HS256")
    
    return {
            "status": "authenticated",
            "user": {
                "id": user.id,
                "username": user.username,
                "role": user.role,
                "token": token,
            }
        }
