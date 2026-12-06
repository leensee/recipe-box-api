from flask import Blueprint, jsonify, request
from app import JWT_SECRET 
from app.db import get_db
import sqlite3
from security_utils import hash_password, verify_password, DUMMY_HASH
from datetime import datetime, timedelta, timezone
import jwt # pyright: ignore[reportMissingImports]

auth_bp = Blueprint("auth", __name__)

@auth_bp.post("/register")
def register_user():
    data = request.get_json(silent=True)
    if (
        not isinstance(data, dict)
        or not isinstance(data.get("username"), str)
        or not isinstance(data.get("email"), str)
        or not isinstance(data.get("password"), str)
        or not data["username"]
        or not data["email"]
        or not data["password"]
    ):
        return jsonify({
            "error": "Username, email, and password are required"
        }), 400
    db = get_db()

    username = data["username"]
    email = data["email"]
    password = data["password"]

    password_hash = hash_password(password)

    try:
        cursor = db.execute(
            """
            INSERT INTO users (username, email, password_hash)
            VALUES (?, ?, ?)
            """,
            (username, email, password_hash),
        )
        db.commit()
    except sqlite3.IntegrityError:
        return jsonify({"error": "Username or email already exists"}), 409

    new_user_id = cursor.lastrowid

    return jsonify({
        "id": new_user_id,
        "username": username,
        "email": email,
        }), 201


@auth_bp.post("/login")
def login():
    data = request.get_json(silent=True)
    if (
        not isinstance(data, dict)
        or not isinstance(data.get("username"), str)
        or not isinstance(data.get("password"), str)
        or not data["username"]
        or not data["password"]
    ):
        return jsonify({"error": "Username and password are required"}), 400
    username = data["username"]
    password = data["password"]
    db = get_db()
    user = db.execute(
        """
        SELECT id, username, password_hash, role
        FROM users
        WHERE username = ? COLLATE NOCASE
        """,
        (username,),
    ).fetchone()
    if user:
        stored_hash = user["password_hash"]
    else:
        stored_hash = DUMMY_HASH

    password_ok = verify_password(stored_hash, password)

    if not user or not password_ok:
        return jsonify({"error": "Invalid username or password"}), 401

    payload = {
        "sub": str(user["id"]),
        "role": user["role"],
        "exp": datetime.now(timezone.utc) + timedelta(hours=1),
    }
    token = jwt.encode(payload, JWT_SECRET, algorithm="HS256")

    return jsonify({
        "id": user["id"],
        "username": user["username"],
        "role": user["role"],
        "token": token,
    }), 200