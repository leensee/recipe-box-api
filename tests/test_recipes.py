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

