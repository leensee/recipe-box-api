def test_create_read_update_delete(client, login):
    """ Test the full CRUD cycle for a recipe with 2 users: ann and bob. """

    # Log in two users, ann and bob, and get their auth headers
    ann_headers = login("ann")
    bob_headers = login("bob")

    # Create a private recipe as ann, should succeed with 201
    recipe_data = {
        "title": "Ann's Private Recipe",
        "ingredients": "Secret ingredients",
        "instructions": "Secret instructions",
        "is_public": False,
    }
    response = client.post("/recipes", json=recipe_data, headers=ann_headers)
    assert response.status_code == 201
    recipe_id = response.json["id"]
    recipe_url = f"/recipes/{recipe_id}"

    # ann tries to create the same recipe again, should fail with 409 (duplicate)
    response = client.post("/recipes", json=recipe_data, headers=ann_headers)
    assert response.status_code == 409

    # ann reads her own recipe, should succeed with 200
    response = client.get(recipe_url, headers=ann_headers)
    assert response.status_code == 200

    # bob tries to read ann's private recipe, should fail with 403
    response = client.get(recipe_url, headers=bob_headers)
    assert response.status_code == 403

    # ann's recipe is not accessible without headers, should fail with 401
    response = client.get(recipe_url)
    assert response.status_code == 401

    # ann updates her own recipe, should succeed with 200
    updated_data = {"title": "Rye Toast"}
    response = client.patch(recipe_url, json=updated_data, headers=ann_headers)
    assert response.status_code == 200
    assert response.json["title"] == "Rye Toast"

    # bob tries to delete ann's recipe, should fail with 403
    response = client.delete(recipe_url, headers=bob_headers)
    assert response.status_code == 403

    # ann deletes her own recipe, should succeed with 204
    response = client.delete(recipe_url, headers=ann_headers)
    assert response.status_code == 204

    # ann tries to read her deleted recipe, should fail with 404
    response = client.get(recipe_url, headers=ann_headers)
    assert response.status_code == 404


def test_username_is_case_insensitive(client, login):
    """Test that usernames are case-insensitive for registration and login."""

    # Log in as "ann" (lowercase), should succeed with 200
    login("ann")

    # Build a login payload with uppercase username "ANN", different email, and password "pw"
    login_payload = {
        "username": "ANN",
        "email": "different@example.com",
        "password": "pw",
    }

    # Attempt to register with the uppercase username, different email, same password payload, should fail with 409 (duplicate)
    response = client.post("/register", json=login_payload)
    assert response.status_code == 409

    # Attempt to log in with the same payload, should succeed with 200
    response = client.post("/login", json=login_payload)
    assert response.status_code == 200


def test_session_survives_a_duplicate(client, login):
    """Test that a duplicate recipe title does not break the session for the user who created the original recipe."""

    # Log in as "ann" and keep her auth headers
    ann_headers = login("ann")

    # Create a recipe with title "Toast" and ingredients "bread" as ann, should succeed with 201
    recipe_data = {
        "title": "Toast",
        "ingredients": "bread",
        "instructions": "Put bread in toaster",
    }
    response = client.post("/recipes", json=recipe_data, headers=ann_headers)
    assert response.status_code == 201

    # Attempt to create another recipe with the same title "Toast" as ann, should fail with 409
    response = client.post("/recipes", json=recipe_data, headers=ann_headers)
    assert response.status_code == 409

    # Check that GET /recipes still works witb no headers, should succeed with 200
    response = client.get("/recipes")
    assert response.status_code == 200