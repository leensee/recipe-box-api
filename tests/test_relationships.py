def test_list_uses_two_queries_however_many_owners(client, login, count_queries):
    """list() should use two queries regardless of how many owners there are."""

    # For each one of ann, bob, and cat, log in and create a recipe. Each recipe has a unique title.
    for name in ["ann", "bob", "cat"]:
        headers = login(name)
        recipe = {"title": f"{name}'s recipe", "ingredients": "stuff", "instructions": "do it"}
        client.post("/recipes", json=recipe, headers=headers)

    # Inside with count_queries() as seen:, GET /recipes with no auth headers.
    with count_queries() as seen:
        response = client.get("/recipes")

    # Assert that the list of owner values is as expected, including seeded recipes.
    owner_values = [recipe["owner"] for recipe in response.json]
    assert owner_values == [None, None, "ann", "bob", "cat"]

    # Assert that len(seen) == 2, meaning two queries were executed.
    assert len(seen) == 2
