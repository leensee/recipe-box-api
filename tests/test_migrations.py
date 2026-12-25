import pytest
from flask_migrate import check
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models_orm import Recipe

def test_models_match_migrations(app):
    """Test that the models match the migrations."""
    with app.app_context():
        check() # exits with an error if a migration is missing

def test_database_rejects_an_unknown_owner(app):
    """Test that the database rejects a recipe with an unknown owner_id."""
    with app.app_context(): 
        recipe_data = { # Create a recipe with an unknown owner_id (999)
            "title": "Test Recipe",
            "ingredients": "Test Ingredients",
            "owner_id": 999
        }
        recipe = Recipe(**recipe_data) # Create a Recipe instance with the recipe_data
        db.session.add(recipe) # Add the recipe to the session
        with pytest.raises(IntegrityError): # Assert that an IntegrityError is raised when committing the session
            db.session.commit()
        db.session.rollback() # Rollback the session to avoid leaving the database in an inconsistent state

def test_servings(client, login):
    """Test that the servings field is validated correctly."""
    headers = login("ann") # Get auth headers for user "ann"
    recipe = {   # Create a recipe without servings field
        "title": "Test Recipe",
        "ingredients": "Test Ingredients",
        "instructions": "Test Instructions",
    } 
    response = client.post("/recipes", json=recipe, headers=headers)
    assert response.json["servings"] == 1 # Assert that the default value is 1 when servings is not provided
    recipe_id = response.json["id"] # Store the id of the created recipe for further testing

    """Test that the servings field accepts only whole integers >= 1."""
    bad_values = [0, "2", 1.5, None, True] # Create a list of invalid values for servings
    for value in bad_values: # Iterate over each invalid value
        recipe["servings"] = value
        response = client.post("/recipes", json=recipe, headers=headers)
        assert response.status_code == 400 # Assert that the response status code is 400 (Bad Request) for invalid servings values

    """Test that the servings field is not reset to default(1) when updating another field of a recipe that already has a servings value."""
    patch_servings = {"servings": 6} # Create a patch data with servings value of 6
    response = client.patch(f"/recipes/{recipe_id}", json=patch_servings, headers=headers) # Patch the recipe with the new servings value
    patch_title = {"title": "Updated Recipe"} # Create a patch data with a new title
    response = client.patch(f"/recipes/{recipe_id}", json=patch_title, headers=headers) # Patch the recipe with the new title
    assert response.json["servings"] == 6 # Assert that the servings value remains 6 after updating another field of the recipe