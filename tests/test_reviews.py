import pytest

@pytest.fixture
def soup(client, login):
    """Create a soup object for testing."""
    # Log is as ann
    ann = login("ann")
    # Create a recipe for ann
    body = {
        "title": "Soup",
        "ingredients": "water"
    }
    recipe_id = client.post("/recipes", json=body, headers=ann).json["id"]
    return f"/recipes/{recipe_id}", ann

def test_summary_updates_after_each_review(client, login, soup):
    """Test that the summary updates after every review."""
    url, ann = soup
    # Assert that the summary is initially empty
    assert client.get(f"{url}/reviews").json["average"] is None
    # Post 2 reviews as bob and cat 
    client.post(f"{url}/reviews", json={"stars": 5}, headers=login("bob"))
    client.post(f"{url}/reviews", json={"stars": 2}, headers=login("cat"))
    # Create the summary
    summary = client.get(f"{url}/reviews").json
    # Assert that the summary is correct
    assert (summary["average"], summary["count"]) == (3.5, 2)
    assert [r["user"] for r in summary["reviews"]] == ["bob", "cat"]

def test_second_read_skips_the_reviews_query(client, soup, count_queries):
    """Test that the second read of the summary skips the reviews query."""
    url, _ = soup
   # get the summary once to cache it
    client.get(f"{url}/reviews")
    # get the summary again and count the queries
    with count_queries() as seen:
        client.get(f"{url}/reviews")
    # Assert that the reviews query was not seen
    assert not any("reviews" in sql for sql in seen)

def test_one_review_per_user(client, login, soup):
    """Test that a user can only post one review per recipe."""
    url, _ = soup
    # Log in as bob
    bob = login("bob")
    # Assert that bob can post a review
    assert client.post(f"{url}/reviews", json={"stars": 4}, headers=bob).status_code == 201
    # Assert that bob cannot post another review
    assert client.post(f"{url}/reviews", json={"stars": 1}, headers=bob).status_code == 409

def test_bad_input_and_hidden_recipes(client, login, soup):
    """Test that bad input and hidden recipes are handled correctly."""
    url, ann = soup
    # Log in as bob
    bob = login("bob")
    # assert that bob cannot post a review with bad input for all bad input cases
    for stars in [0, 6, "5", True, None]:
        assert client.post(f"{url}/reviews", json={"stars": stars}, headers=bob).status_code == 400
    # PATCH the recipe to be hidden
    client.patch(url, json={"is_public": 0}, headers=ann)
    # assert that bob cannot see the reviews for a hidden recipe that's not his
    assert client.get(f"{url}/reviews", headers=bob).status_code == 404
    # assert that ann can see the reviews for a hidden recipe that's her own
    assert client.get(f"{url}/reviews", headers=ann).status_code == 200

def test_delete_a_recipe_deletes_its_reviews(client, login, soup):
    """Test that deleting a recipe deletes its reviews."""
    url, ann = soup
    # post a review logged in as bob
    client.post(f"{url}/reviews", json={"stars": 5}, headers=login("bob"))
    # assert that deleting the recipe as ann deletes the review
    assert client.delete(url, headers=ann).status_code == 204

def test_new_recipe_does_not_inherit_cached_reviews(client, login, soup):
    """Test that a new recipe does not inherit cached reviews from another recipe."""
    url, ann = soup
    # post a review logged in as bob
    client.post(f"{url}/reviews", json={"stars": 5}, headers=login("bob"))
    # fill the cache by getting the summary
    client.get(f"{url}/reviews")
    # delete the recipe as ann
    client.delete(url, headers=ann)
    # create a new recipe as ann
    body = {
        "title": "Stew",
        "ingredients": "beans"
    }
    new = client.post("/recipes", json=body, headers=ann).json
    # assert that the new recipe has no reviews
    assert client.get(f"/recipes/{new['id']}/reviews").json["count"] == 0