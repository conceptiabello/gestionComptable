"""Basic tests for auth service (placeholder)."""
from app.auth import service


def test_create_and_get_user():
    u = service.create_user("alice@example.com", "secret")
    assert u["email"] == "alice@example.com"
    found = service.get_user_by_email("alice@example.com")
    assert found is not None
    assert found["id"] == u["id"]
