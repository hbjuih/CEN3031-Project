import pytest
import app as app_module

@pytest.fixture
def clients(tmp_path, monkeypatch): 
    test_db = tmp_path / "test_notes.db"
    monkeypatch.setattr(app_module, "DATABASE", str(test_db))
    app_module.init_db()

    app_module.app.config.update(
      TESTING=True,
      SECRET_KEY="test-secret",
    )

    # syntax for older versions of Python
    with app_module.app.test_client() as owner:
      with app_module.app.test_client() as another:
        yield owner, another
        
    ## with  (
      ## app_module.app.test_client() as owner,
      ## app_module.app.test_client() as another,
      ## ):
        ## yield owner, another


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


def create_note(client, title, is_public):
    response = client.post(
      "/api/notes",
      json={
        "title": title,
        "content": "Test content",
        "is_public": is_public,
      },
    )
    assert response.status_code == 201
    return response.get_json()


def test_public_note_can_be_viewed_by_another_user(clients):
    owner, another = clients
    create_and_login(owner, "owner")
    create_and_login(another, "another")

    note = create_note(owner, "Public note", True)
    response = another.get(f"/api/notes/{note['id']}")

    assert response.status_code == 200
    assert response.get_json()["title"] == "Public note"
    assert response.get_json()["is_public"] is True


def test_private_note_cannot_be_viewed_by_another_user(clients):
    owner, another = clients
    create_and_login(owner, "owner")
    create_and_login(another, "another")

    note = create_note(owner, "Private note", False)
    response = another.get(f"/api/notes/{note['id']}")

    assert response.status_code == 403


def test_anonymous_user_can_view_public_but_not_private_note(clients):
    owner, another = clients
    create_and_login(owner, "owner")

    public_note = create_note(owner, "Public note", True)
    private_note = create_note(owner, "Private note", False)

    public_response = another.get(f"/api/notes/{public_note['id']}")
    private_response = another.get(f"/api/notes/{private_note['id']}")

    assert public_response.status_code == 200
    assert private_response.status_code == 403


def test_non_owner_cannot_edit_or_delete_public_note(clients):
    owner, another = clients
    create_and_login(owner, "owner")
    create_and_login(another, "another")

    note = create_note(owner, "Public note", True)

    edit_response = another.put(
        f"/api/notes/{note['id']}",
        json={"title": "Changed title", "content": "Changed content"},
    )
    delete_response = another.delete(f"/api/notes/{note['id']}")

    assert edit_response.status_code == 403
    assert delete_response.status_code == 403


def test_owner_can_change_visibility_and_delete_note(clients):
    owner, another = clients
    create_and_login(owner, "owner")

    note = create_note(owner, "Initially private", False)

    update_response = owner.put(
        f"/api/notes/{note['id']}",
        json={
            "title": "Now public",
            "content": "Updated content",
            "is_public": True,
        },
    )

    assert update_response.status_code == 200
    assert update_response.get_json()["is_public"] is True

    delete_response = owner.delete(f"/api/notes/{note['id']}")
    assert delete_response.status_code == 200
