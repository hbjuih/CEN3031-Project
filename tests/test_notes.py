import pytest
import app as app_module

@pytest.fixture
def client(tmp_path, monkeypatch): 
    test_db = tmp_path / "test_notes.db"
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
              "password": "test-password",
          },
    )
    assert response.status_code == 201

    response = client.post(
        "/api/login",
        json={
            "username": username,
            "password": "test-password",
        },
    )
    assert response.status_code == 200

def test_owner_can_update_note_and_reopen_it(client):
    create_and_login(client, "owner")

    response = client.post(
      "/api/notes",
      json={
        "title": "Test title",
        "content": "Test content",
        "is_public": False,
      },
    )
    assert response.status_code == 201
    note_id = response.get_json()["id"]
  
    response = client.put(
      f"/api/notes/{note_id]",
      json={
        "title": "Updated title",
        "content": "Updated content",
        "is_public": True,
      },
    )
    assert response.status_code == 200
    assert response.get_json()["title"] == "Updated title"
    assert response.get_json()["content"] == "Updated content"
    assert response.get_json()["is_public"] is True
  
    # Fetch again for dual verification
    response = client.get(f"/api/notes/{note_id}")
    assert response.status_code == 200
    assert response.get_json()["title"] == "Updated title"
    assert response.get_json()["content"] == "Updated content"
    assert response.get_json()["is_public"] is True

def test_logged_out_user_cannot_update_note(client):
    create_and_login(client, "owner")

    response = client.post(
        "/api/notes",
        json={"title": "Owner's note", 
              "content": "Test content"},
    )
    assert response.status_code == 201
    note_id = response.get_json()["id"]

    client.post("/api/logout")

    response = client.put(
        f"/api/notes/{note_id}",
        json={"title": "Changed while logged out", 
              "content": "Changed content"},
    )
    assert response.status_code == 401


def test_update_requires_a_title(client):
    create_and_login(client, "owner")

    response = client.post(
        "/api/notes",
        json={"title": "Test title", 
              "content": "Test content"},
    )
    assert response.status_code == 201
    note_id = response.get_json()["id"]

    response = client.put(
        f"/api/notes/{note_id}",
        json={
          "title": "   ", 
          "content": "Updated content"},
    )
    assert response.status_code == 400

def test_another_user_cannot_update_note(client):
    create_and_login(client, "owner")

    response = client.post(
        "/api/notes",
        json={
          "title": "Owner's note",
          "content": "Test content"},
    )
    assert response.status_code == 201
    note_id = response.get_json()["id"]
  
    client.post("/api/logout")
    create_and_login(client, "another")

    response = client.put(
        f"/api/notes/{note_id}",
        json={
          "title": "Changed by another user", 
          "content": "Changed content",
        },
    )
    assert response.status_code == 403

    #test note remains the same after failure
    client.post("/api/logout")
    create_and_login(client, "owner")
  
    response = client.get(f"/api/notes/{note_id}")
    assert response.status_code == 200
    assert response.get_json()["title"] == "Owner's note"
    assert response.get_json()["content"] == "Test content"
