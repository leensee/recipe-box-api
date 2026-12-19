from app.data.recipe_data import list_recipes_owned_by_user
from app.models_orm import Recipe

RECIPE_FIELDS_ERROR = (
    "Title and ingredients must be non-empty strings; "
    "instructions must be a string"
)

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
    return True, None

def validate_recipe_payload_for_update(data):
    if not isinstance(data, dict) or not data:
        return False, "A JSON body is required", [], []
    fields, values = [], []
    for column in ("title", "ingredients", "instructions"):
        if column in data:
            value = data[column]
            if not isinstance(value, str) or (
                column != "instructions" and not value
            ):
                return False, RECIPE_FIELDS_ERROR, [], []
            fields.append(f"{column} = ?")
            values.append(value)
    if "is_public" in data:
        fields.append("is_public = ?")
        values.append(1 if data["is_public"] else 0)
    if not fields:
        return False, "Nothing to update", [], []
    return True, None, fields, values

def list_recipes_for_current_user(user_id):
    return Recipe.query.filter_by(owner_id=user_id).order_by(Recipe.id).all()

def list_public_recipes():
    return Recipe.query.filter_by(is_public=1).order_by(Recipe.id).all()

def get_recipe_by_id_orm(recipe_id):
    return Recipe.query.filter_by(id=recipe_id).first()