import pytest
from app import create_app
from flask_migrate import upgrade
from app.seed import seed_recipes

@pytest.fixture()
def app(tmp_path):
    """Create and configure a new app instance for each test."""
    app = create_app("testing", overrides={"DATABASE_URL": str(tmp_path / "test.db")})
    with app.app_context():
        upgrade()
        seed_recipes()
    return app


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


@pytest.fixture()
def count_queries(app):
    """with count_queries() as seen: ... then chek len(seen)"""
    from contextlib import contextmanager
    from sqlalchemy import event
    from app.extensions import db

    @contextmanager
    def _count():
        seen = []
        def note(conn, cursor, statement, *rest):
            seen.append(statement)
            
        with app.app_context():
            engine = db.engine
        event.listen(engine, "before_cursor_execute", note)
        yield seen
        event.remove(engine, "before_cursor_execute", note)
    return _count