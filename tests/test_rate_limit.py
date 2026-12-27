def test_sixth_login_in_a_minute_is_refused(make_app):
    """Tests that the sixth login attempt in a minute is refused using make_app() to create a new app with rate limiting enabled."""
    # Create a new app with RATELIMIT_ENABLED set to True and get a test client from it.
    app = make_app(RATELIMIT_ENABLED=True)
    client = app.test_client()
    # Perform five login attempts with a wrong password, collect the status codes in a list, and assert what they are.
    status_codes = []
    for _ in range(5):
        response = client.post("/login", json={"username": "ann", "password": "wrong"})
        status_codes.append(response.status_code)
    assert status_codes == [401, 401, 401, 401, 401]
    # Send a sixth login attempt with a wrong password and keep the response as a variable called blocked.
    blocked = client.post("/login", json={"username": "ann", "password": "wrong"})
    # Assert that blocked.status_code is 429, it's body is JSON, and that it's Retry-After header is more than 0.
    assert blocked.status_code == 429
    assert blocked.is_json
    assert int(blocked.headers.get("Retry-After")) > 0
    # GET /recipes without auth headers and assert that the response is 200, to show that only the limited routes are affected.
    response = client.get("/recipes")
    assert response.status_code == 200