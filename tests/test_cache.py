def test_second_public_list_skips_the_database(client, count_queries):
    """Test that the second call to list public recipes uses the cache and does not hit the database."""
    # Make an anonymous GET /recipes and keep the response for later comparison
    response1 = client.get("/recipes")
    # Make a second anaonymous GET /recipes, count the number of queries, and keep the response for later comparison.
    with count_queries() as seen:
        response2 = client.get("/recipes")
    # Assert that both responses contain the same JSON data
    assert response1.get_json() == response2.get_json()
    # Assert how many queries were seen during the second request. If the cache is working, there should be no queries.
    assert len(seen) == 0

def test_signed_in_lists_are_not_shared(client, login):
    """Test that signed-in users do not share the same cache as anonymous users."""
    # Log in as ann and keep the headers for later use
    headers = login("ann")
    # As ann, POST /recipes with a private recipe using required field from validate_recipe_payload_for_create and create_recipe.
    recipe_data = {
        "title": "Ann's Private Recipe",
        "ingredients": "Secret ingredients",
        "instructions": "Secret instructions",
        "servings": 2,
        "is_public": 0,
    }
    response = client.post("/recipes", json=recipe_data, headers=headers)
    # As ann, GET /recipes and assert that her title is in the list.
    response = client.get("/recipes", headers=headers)
    assert any(r["title"] == "Ann's Private Recipe" for r in response.get_json())
    # With no headers (anonymous), GET /recipes and assert that ann's title is not in the list.
    response = client.get("/recipes")
    assert all(r["title"] != "Ann's Private Recipe" for r in response.get_json())

def titles(client):
    """Helper function to get the list of recipe titles from an anonymous GET /recipes."""
    response = client.get("/recipes")
    return [r["title"] for r in response.get_json()] # Return a list of titles from the JSON response

def test_writes_refresh_the_public_list(client, login):
    """Test that POST /recipes (with a new recipe called "Toast"), PATCH /recipes/<id> (with title="Rye Toast", is_public=0, is_public=1), and DELETE /recipes/<id> refresh the public list cache."""
    # Log in as ann and keep the headers for later use
    headers = login("ann")
    # Call titles(client) and assert that "Toast" is not in the list.
    assert "Toast" not in titles(client)
    # As ann, POST /recipes with a new recipe called "Toast" using required field from validate_recipe_payload_for_create and create_recipe. 
    recipe_data = {
        "title": "Toast",
        "ingredients": "Bread",
        "instructions": "Toast the bread",
        "servings": 1,
        "is_public": 1,
    }
    response = client.post("/recipes", json=recipe_data, headers=headers)
    recipe_id = response.get_json()["id"] # Keep the recipe ID for later use
    # Call titles(client) and assert that "Toast" is now in the list.
    assert "Toast" in titles(client)
    # As ann, PATCH /recipes/<id> with title="Rye Toast"
    patch_data = {
        "title": "Rye Toast",
    }
    response = client.patch(f"/recipes/{recipe_id}", json=patch_data, headers=headers)
    # Call titles(client) and assert that "Rye Toast" is now in the list
    assert "Rye Toast" in titles(client)
    # As ann, PATCH /recipes/<id> with is_public=0
    patch_data = {
        "is_public": 0,
    }
    response = client.patch(f"/recipes/{recipe_id}", json=patch_data, headers=headers)
    # Call titles(client) and assert that "Rye Toast" is no longer in the list
    assert "Rye Toast" not in titles(client)
    # As ann, PATCH /recipes/<id> with is_public=1
    patch_data = {
        "is_public": 1,
    }
    response = client.patch(f"/recipes/{recipe_id}", json=patch_data, headers=headers)
    # Call titles(client) and assert that "Rye Toast" is now in the list
    assert "Rye Toast" in titles(client)
    # As ann, DELETE /recipes/<id>
    response = client.delete(f"/recipes/{recipe_id}", headers=headers)
    # Call titles(client) and assert that "Rye Toast" is no longer in the list
    assert "Rye Toast" not in titles(client)
