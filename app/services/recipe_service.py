from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload
from app.extensions import db, cache
from app.models_orm import Recipe
from app.models import recipe_to_dict
from app.services.review_service import review_summary


class DuplicateTitle(Exception):
    """Raised when a recipe with the same title already exists for the user."""

PUBLIC_RECIPES_KEY = "recipes:public"

RECIPE_FIELDS_ERROR = (
    "Title and ingredients must be non-empty strings; "
    "instructions must be a string"
)

SERVINGS_ERROR = "Servings must be a whole number of 1 or more"


def _recipes():
    """Return a Recipe query with loading options and Recipe.id ordering applied."""
    return Recipe.query.options(selectinload(Recipe.owner)).order_by(Recipe.id) # pyright: ignore[reportArgumentType]

def validate_recipe_payload_for_create(data):
    if (
        not isinstance(data, dict)
        or not isinstance(data.get("title"), str)
        or not isinstance(data.get("ingredients"), str)
        or not isinstance(data.get("instructions", ""), str)
        or not data["title"]
        or not data["ingredients"]
    ):
        return False, RECIPE_FIELDS_ERROR
    if not _valid_servings(data.get("servings", 1)):
        return False, SERVINGS_ERROR
    return True, None

def validate_recipe_payload_for_update(data):
    """
    Validate the data for updating a recipe.
    Returns a tuple (is_valid, error_message, changes_dict)."""
    if not isinstance(data, dict) or not data:
        return False, "A JSON body is required", {}
    changes = {}
    for column in ("title", "ingredients", "instructions"):
        if column in data:
            changes[column] = data[column]
            if not isinstance(data[column], str) or (
                column != "instructions" and not data[column]
            ):
                return False, RECIPE_FIELDS_ERROR, {}
    if "servings" in data:
        if not _valid_servings(data["servings"]):
            return False, SERVINGS_ERROR, {}
        changes["servings"] = data["servings"]
    if "is_public" in data:
        changes["is_public"] = 1 if data["is_public"] else 0
    if not changes:
        return False, "Nothing to update", {}
    return True, None, changes

def create_recipe(data, owner_id):
    recipe = Recipe()
    recipe.title = data["title"]
    recipe.ingredients = data["ingredients"]
    recipe.instructions = data.get("instructions", "")
    recipe.is_public = 1 if data.get("is_public", 1) else 0
    recipe.servings = data.get("servings", 1)
    recipe.owner_id = owner_id
    db.session.add(recipe)
    _commit()
    return recipe

def update_recipe(recipe, changes):
    for column, value in changes.items():
        setattr(recipe, column, value)
    _commit()
    return recipe

def delete_recipe(recipe):
    recipe_id = recipe.id
    db.session.delete(recipe)
    _commit()
    cache.delete_memoized(review_summary, recipe_id)

def get_recipe(recipe_id):
    return db.session.get(Recipe, recipe_id)

@cache.cached(key_prefix=PUBLIC_RECIPES_KEY)
def list_public_recipes():
    return [recipe_to_dict(r) for r in _recipes().filter_by(is_public=1).all()]

def list_all_recipes():
    return _recipes().all()

def list_recipes_visible_to(user_id):
    return _recipes().filter(
        (Recipe.is_public == 1) | (Recipe.owner_id == user_id)
    ).all()

def list_recipes_owned_by(user_id):
    return _recipes().filter(Recipe.owner_id == user_id).all()

def _commit():
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise DuplicateTitle("A recipe with this title already exists for the user.")
    cache.delete(PUBLIC_RECIPES_KEY)

def _valid_servings(value):
    """Return True if value is a whole number of 1 or more, else False."""
    return type(value) is int and value >= 1
