from flask import g, request, jsonify, current_app
from functools import wraps
import jwt # pyright: ignore[reportMissingImports]
from app.models import _get_field

def load_authenticated_identity():
    auth_header = request.headers.get("Authorization", "")
    parts = auth_header.split(" ")
    if len(parts) != 2 or parts[0] != "Bearer":
        return None, None, ("Missing or invalid Authorization header", None)
    token = parts[1]
    try:
        payload = jwt.decode(
            token,
            current_app.config["JWT_SECRET"],
            algorithms=["HS256"],
        )
    except jwt.ExpiredSignatureError:
        return None, None, ("Token has expired", "invalid_token")
    except jwt.PyJWTError:
        return None, None, ("Invalid token", "invalid_token")
    user_id = payload.get("sub")
    role = payload.get("role")
    if not isinstance(user_id, (str, int)):
        return None, None, ("Invalid user in token", "invalid_token")
    try:
        user_id = int(user_id)
    except (TypeError, ValueError):
        return None, None, ("Invalid user in token", "invalid_token")
    return user_id, role, None


def auth_error_response(message, error_code):
    challenge = 'Bearer realm="recipe-box-api"'
    if error_code:
        challenge += (
            f', error="{error_code}", error_description="{message}"'
        )
    response = jsonify({"error": message})
    response.status_code = 401
    response.headers["WWW-Authenticate"] = challenge
    return response


def can_modify_recipe(user_id, role, recipe):
    is_admin = (role == "admin")
    is_owner = (_get_field(recipe, "owner_id") == user_id)
    return is_admin or is_owner


def require_auth(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        user_id, role, error = load_authenticated_identity()
        if error:
            return auth_error_response(*error)
        g.current_user_id = user_id
        g.current_user_role = role
        return f(*args, **kwargs)
    return wrapper
