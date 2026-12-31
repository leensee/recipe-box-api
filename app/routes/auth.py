from flask import Blueprint, jsonify, request
from app.services.auth_services import register_user as register_user_service, authenticate_user
from app.extensions import limiter

auth_bp = Blueprint("auth", __name__)

@auth_bp.post("/register")
@limiter.limit("10 per hour")
def register_user():
    result = register_user_service(request.get_json(silent=True))
    if result["status"] == "invalid_input":
        return jsonify({"error": result["errors"][0]}), 400
    if result["status"] == "conflict":
        return jsonify({"error": result["errors"][0]}), 409
    return jsonify(result["user"]), 201

@auth_bp.post("/login")
@limiter.limit("5 per minute")
def login():
    result = authenticate_user(request.get_json(silent=True))
    if result["status"] == "invalid_input":
        return jsonify({"error": result["errors"][0]}), 400
    if result["status"] == "invalid_credentials":
        return jsonify({"error": result["errors"][0]}), 401
    return jsonify(result["user"]), 200