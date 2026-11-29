import pytest
import app as app_module


@pytest.fixture
def client(tmp_path, monkeypatch):
    # Creates a temporary database
    test_db = tmp_path / "test_delete_note.db"
    monkeypatch.setattr(app_module, "DATABASE", str(test_db))
    app_module.init_db()

    app_module.app.config.update(
        TESTING=True,
        SECRET_KEY="test-secret",
    )

    with app_module.app.test_client() as client:
        yield client


def create_and_login(client, username):
    response = client.post(
        "/api/signup",
        json={
            "username": username,
            "email": f"{username}@example.com",
            "password": "test.password",
        },
    )
    assert response.status_code == 201

    response = client.post(
        "/api/login",
        json={
            "username": username,
            "password": "test.password",
        },
    )
    assert response.status_code == 200


def create_note(client, title="Test note", content="Note content"):
    response = client.post(
        "/api/notes",
        json={"title": title, "content": content},
    )
    assert response.status_code == 201
    return response.get_json()["id"]


def test_owner_can_delete_note_and_it_is_removed(client):
    create_and_login(client, "owner")
    note_id = create_note(client)

    response = client.delete(f"/api/notes/{note_id}")
    assert response.status_code == 200

    response = client.get(f"/api/notes/{note_id}")
    assert response.status_code == 404

    response = client.get("/api/notes")
    assert response.status_code == 200
    assert all(note["id"] != note_id for note in response.get_json())


def test_another_user_cannot_delete_note(client):
    create_and_login(client, "owner")
    note_id = create_note(client, title="Owner's note")

    client.post("/api/logout")
    create_and_login(client, "other")

    response = client.delete(f"/api/notes/{note_id}")
    assert response.status_code == 403

    client.post("/api/logout")
    create_and_login(client, "owner")

    response = client.get(f"/api/notes/{note_id}")
    assert response.status_code == 200
    assert response.get_json()["title"] == "Owner's note"


def test_logged_out_user_cannot_delete_note(client):
    create_and_login(client, "owner")
    note_id = create_note(client)

    client.post("/api/logout")

    response = client.delete(f"/api/notes/{note_id}")
    assert response.status_code == 401


def test_deleting_nonexistent_note_returns_404(client):
    create_and_login(client, "owner")

    response = client.delete("/api/notes/99999")
    assert response.status_code == 404
