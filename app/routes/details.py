from flask import Blueprint
from app.services.recipe_service import get_recipe
from app.models import recipe_to_dict
from app.services.partner_service import get_details

details_bp = Blueprint("details", __name__)

@details_bp.get("/recipes/<int:recipe_id>/details")
def get_recipe_details(recipe_id):
    """Return one JSON object that combines the fields from recipe_to_dict(recipe) with the result of partner_service.get_details(recipe_id) or {"error": "Recipe not found"} with status 404 if the recipe doesn't exist or isn't public."""
    recipe = get_recipe(recipe_id)
    if not recipe or (recipe.is_public == 0):
        return {"error": "Recipe not found"}, 404

    recipe_dict = recipe_to_dict(recipe)
    partner_details = get_details(recipe_id)

    combined_details = {**recipe_dict, **partner_details}
    return combined_details