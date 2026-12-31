from flask import Blueprint, g, jsonify, request

from app.extensions import limiter
from app.middleware import can_modify_recipe, load_authenticated_identity, require_auth
from app.services import recipe_service, review_service

reviews_bp = Blueprint("reviews", __name__)


def _visible_recipe(recipe_id):
    """The recipe if this caller may see it, otherwise None."""
    recipe = recipe_service.get_recipe(recipe_id)
    if recipe is None or recipe.is_public:
        return recipe
    user_id, role, error = load_authenticated_identity()
    if error or not can_modify_recipe(user_id, role, recipe):
        return None
    return recipe


@reviews_bp.get("/recipes/<int:recipe_id>/reviews")
def list_reviews(recipe_id):
    """Returns a summary of reviews for a recipe."""
    if _visible_recipe(recipe_id) is None:
        return jsonify({"error": "Recipe not found"}), 404
    return jsonify(review_service.review_summary(recipe_id))


@reviews_bp.post("/recipes/<int:recipe_id>/reviews")
@limiter.limit("10 per hour")
@require_auth
def add_review(recipe_id):
    if _visible_recipe(recipe_id) is None:
        return jsonify({"error": "Recipe not found"}), 404
    data = request.get_json(silent=True)
    error = review_service.validate_review(data)
    if error:
        return jsonify({"error": error}), 400
    try:
        review = review_service.add_review(recipe_id, g.current_user_id, data)
    except review_service.AlreadyReviewed:
        return jsonify({"error": "You have already reviewed this recipe."}), 409
    return jsonify(review_service.review_to_dict(review)), 201


