from flask import Blueprint, jsonify, request, g
from app.middleware import load_authenticated_identity, auth_error_response, can_modify_recipe, require_auth
from app.models import recipe_to_dict
from app.services import recipe_service as service

recipes_bp = Blueprint("recipes", __name__)

@recipes_bp.get("/recipes")
def list_recipes():
    if "Authorization" not in request.headers:
        rows = service.list_public_recipes()
        return jsonify([recipe_to_dict(r) for r in rows])
    user_id, role, error = load_authenticated_identity()
    if error:
        return auth_error_response(*error)
    if role == "admin":
        rows = service.list_all_recipes()
    else:
        rows = service.list_recipes_visible_to(user_id)
    return jsonify([recipe_to_dict(r) for r in rows])

@recipes_bp.get("/recipes/<int:recipe_id>")
def get_recipe(recipe_id):
    recipe = service.get_recipe(recipe_id)
    if recipe is None:
        return jsonify({"error": "Recipe not found"}), 404
    if recipe.is_public:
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
    ok, error = service.validate_recipe_payload_for_create(data)
    if not ok:
        return jsonify({"error": error}), 400
    try:
        recipe = service.create_recipe(data, user_id)
    except service.DuplicateTitle:
        return jsonify({
            "error": "A recipe with that title already exists"
        }), 409
    return jsonify(recipe_to_dict(recipe)), 201

@recipes_bp.patch("/recipes/<int:recipe_id>")
@require_auth
def update_recipe(recipe_id):
    user_id = g.current_user_id
    role = g.current_user_role
    recipe = service.get_recipe(recipe_id)
    if recipe is None:
        return jsonify({"error": "Recipe not found"}), 404
    if not can_modify_recipe(user_id, role, recipe):
        return jsonify(
            {"error": "You do not have permission to modify this recipe"}
            ), 403
    data = request.get_json(silent=True)
    ok, error, changes = service.validate_recipe_payload_for_update(data)
    if not ok:
        return jsonify({"error": error}), 400
    try:
        service.update_recipe(recipe, changes)
    except service.DuplicateTitle:
        return jsonify({
            "error": "A recipe with that title already exists"
        }), 409
    return jsonify(recipe_to_dict(recipe))

@recipes_bp.delete("/recipes/<int:recipe_id>")
@require_auth
def delete_recipe(recipe_id):
    user_id = g.current_user_id
    role = g.current_user_role
    recipe = service.get_recipe(recipe_id)
    if recipe is None:
        return jsonify({"error": "Recipe not found"}), 404
    if not can_modify_recipe(user_id, role, recipe):
        return jsonify(
            {"error": "You do not have permission to delete this recipe"}
        ), 403
    service.delete_recipe(recipe)
    return "", 204

@recipes_bp.get("/recipes/mine")
@require_auth
def get_mine():
    user_id = g.current_user_id
    rows = service.list_recipes_owned_by(user_id)
    return jsonify([recipe_to_dict(r) for r in rows]) 
