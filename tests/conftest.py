import pytest
from app import create_app

@pytest.fixture()
def app(tmp_path):
    return create_app("testing", {"DATABASE_URL": str(tmp_path / "test.db")})


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def login(client):
    """login("ann") registers ann and returns her auth headers."""
    def _login(name):
        user = {"username": name, "email": f"{name}@example.com", "password": "pw"}
        client.post("/register", json=user)
        token = client.post("/login", json=user).json["token"]
        return {"Authorization": f"Bearer {token}"}
    return _login