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