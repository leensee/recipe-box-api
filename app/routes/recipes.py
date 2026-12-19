from flask import Blueprint, jsonify, request, g
from app.middleware import load_authenticated_identity, auth_error_response, can_modify_recipe, require_auth
from app.data.recipe_data import get_recipe_by_id, update_recipe_row, insert_recipe, delete_recipe_row, list_public_recipes, list_all_recipes_for_admin, list_recipes_for_user
from app.services.recipe_service import list_recipes_for_current_user, validate_recipe_payload_for_create, validate_recipe_payload_for_update, get_recipe_by_id_orm
from app.models import recipe_to_dict, _get_field
import sqlite3

recipes_bp = Blueprint("recipes", __name__)

@recipes_bp.get("/recipes")
def list_recipes():
    if "Authorization" not in request.headers:
        rows = list_public_recipes()
        return jsonify([recipe_to_dict(r) for r in rows])
    user_id, role, error = load_authenticated_identity()
    if error:
        return auth_error_response(*error)
    if role == "admin":
        rows = list_all_recipes_for_admin()
    else:
        rows = list_recipes_for_user(user_id)
    return jsonify([recipe_to_dict(r) for r in rows])

@recipes_bp.get("/recipes/<int:recipe_id>")
def get_recipe(recipe_id):
    recipe = get_recipe_by_id_orm(recipe_id)
    if recipe is None:
        return jsonify({"error": "Recipe not found"}), 404
    if bool(_get_field(recipe, "is_public")):
        return jsonify(recipe_to_dict(recipe))
    user_id, role, error = load_authenticated_identity()
    if error:
        return auth_error_response(*error)
    if not can_modify_recipe(user_id, role, recipe):
        return jsonify(
            {"error": "You do not have permission to view this recipe"}
        ), 403
    return jsonify(recipe_to_dict(recipe))

@recipes_bp.post("/recipes")
@require_auth
def create_recipe():
    user_id = g.current_user_id
    data = request.get_json(silent=True)
    ok, error = validate_recipe_payload_for_create(data)
    if not ok:
        return jsonify({"error": error}), 400
    try:
        recipe_id = insert_recipe(data, user_id)
    except sqlite3.IntegrityError:
        return jsonify({
            "error": "A recipe with that title already exists"
        }), 409
    recipe = get_recipe_by_id(recipe_id)
    return jsonify(recipe_to_dict(recipe)), 201

@recipes_bp.patch("/recipes/<int:recipe_id>")
@require_auth
def update_recipe(recipe_id):
    user_id = g.current_user_id
    role = g.current_user_role
    recipe = get_recipe_by_id(recipe_id)
    if recipe is None:
        return jsonify({"error": "Recipe not found"}), 404
    if not can_modify_recipe(user_id, role, recipe):
        return jsonify(
            {"error": "You do not have permission to modify this recipe"}
            ), 403
    data = request.get_json(silent=True)
    ok, error, fields, values = validate_recipe_payload_for_update(data)
    if not ok:
        return jsonify({"error": error}), 400
    try:
        update_recipe_row(recipe_id, fields, values)
    except sqlite3.IntegrityError:
        return jsonify({
            "error": "A recipe with that title already exists"
        }), 409
    recipe = get_recipe_by_id(recipe_id)
    return jsonify(recipe_to_dict(recipe))

@recipes_bp.delete("/recipes/<int:recipe_id>")
@require_auth
def delete_recipe(recipe_id):
    user_id = g.current_user_id
    role = g.current_user_role
    recipe = get_recipe_by_id(recipe_id)
    if recipe is None:
        return jsonify({"error": "Recipe not found"}), 404
    if not can_modify_recipe(user_id, role, recipe):
        return jsonify(
            {"error": "You do not have permission to delete this recipe"}
        ), 403
    delete_recipe_row(recipe_id)
    return "", 204

@recipes_bp.get("/recipes/mine")
@require_auth
def get_mine():
    user_id = g.current_user_id
    rows = list_recipes_for_current_user(user_id)
    return jsonify([recipe_to_dict(r) for r in rows]) 
