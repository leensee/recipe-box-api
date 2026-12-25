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
