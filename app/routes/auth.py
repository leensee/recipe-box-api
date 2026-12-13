from flask import Blueprint, jsonify, request
from app.services.auth_services import register_user as register_user_service, authenticate_user

auth_bp = Blueprint("auth", __name__)

@auth_bp.post("/register")
def register_user():
    data = request.get_json(silent=True) or {}
    result = register_user_service(data)
    if result["status"] == "invalid_input":
        return jsonify(result), 400
    if result["status"] == "conflict":
        return jsonify(result), 409
    if result["status"] == "created":
        return jsonify(result), 201
    return jsonify({"status": "error", "message": "Unexpected status"}), 500

@auth_bp.post("/login")
def login():
    data = request.get_json(silent=True)
    result = authenticate_user(data)
    if result["status"] == "invalid_input":
        return jsonify(result), 400
    if result["status"] == "invalid_credentials":
        return jsonify(result), 401
    if result["status"] == "authenticated":
        return jsonify(result), 200
    return jsonify({"status": "error", "message": "Unexpected status"}), 500
