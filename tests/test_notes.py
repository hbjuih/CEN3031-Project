import pytest
import app as app_module
from io import BytesIO
from pypdf import PdfReader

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


""" Updating Note Tests """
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
      f"/api/notes/{note_id}",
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
    login_response = client.post(
        "/api/login",
        json={"username": "owner", "password": "test-password"},
    )
    assert login_response.status_code == 200
  
    response = client.get(f"/api/notes/{note_id}")
    assert response.status_code == 200
    assert response.get_json()["title"] == "Owner's note"
    assert response.get_json()["content"] == "Test content"


""" Downloading PDF Tests """
def test_owner_can_download_note_as_pdf(client):
    create_and_login(client, "owner")

    response = client.post(
        "/api/notes",
        json={
            "title": "PDF Test Title",
            "content": "PDF test content",
            "is_public": False,
        },
    )
    assert response.status_code == 201
    note_id = response.get_json()["id"]

    response = client.get(f"/api/notes/{note_id}/download")

    assert response.status_code == 200
    assert response.mimetype == "application/pdf"
    assert "attachment" in response.headers["Content-Disposition"]
    reader = PdfReader(BytesIO(response.data))
    pdf_text = "\n".join(page.extract_text() or "" for page in reader.pages)
    
    assert "PDF Test Title" in pdf_text
    assert "PDF test content" in pdf_text
    assert response.data.startswith(b"%PDF")


def test_another_user_cannot_download_private_note(client):
    create_and_login(client, "owner")

    response = client.post(
        "/api/notes",
        json={
            "title": "Private note",
            "content": "Private content",
            "is_public": False,
        },
    )
    assert response.status_code == 201
    note_id = response.get_json()["id"]

    client.post("/api/logout")
    create_and_login(client, "another")

    response = client.get(f"/api/notes/{note_id}/download")

    assert response.status_code == 403


def test_download_missing_note_returns_404(client):
    create_and_login(client, "owner")

    response = client.get("/api/notes/999999/download")

    assert response.status_code == 404


def test_pdf_generation_error_returns_500(client, monkeypatch):
    create_and_login(client, "owner")

    response = client.post(
        "/api/notes",
        json={"title": "Export failure test", "content": "Some content"},
    )
    assert response.status_code == 201
    note_id = response.get_json()["id"]

    def fail_pdf_generation(_title, _content):
        raise RuntimeError("Simulated PDF failure")

    monkeypatch.setattr(app_module, "create_note_PDF", fail_pdf_generation)

    response = client.get(f"/api/notes/{note_id}/download")

    assert response.status_code == 500
    assert response.get_json()["error"] == (
        "Could not export this note. Please try again."
    )
