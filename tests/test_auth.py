from app import security

from conftest import PASSWORD, login, make_user

NEW_USER = {"email": "new@school.test", "password": PASSWORD}


def test_register_makes_a_viewer(client):
    response = client.post("/auth/register", json=NEW_USER)

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "new@school.test"
    assert body["role"] == "viewer"
    assert "password" not in response.text  # neither the password nor its hash is returned


def test_register_sends_the_welcome_email_in_the_background(client, sent_emails):
    client.post("/auth/register", json=NEW_USER)

    assert sent_emails == ["new@school.test"]


def test_register_rejects_a_short_password(client, sent_emails):
    response = client.post("/auth/register", json={"email": "a@school.test", "password": "short"})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
    assert sent_emails == []  # nothing was created, so nothing was sent


def test_register_the_same_email_twice_is_a_conflict(client):
    client.post("/auth/register", json=NEW_USER)
    response = client.post("/auth/register", json=NEW_USER)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "conflict"


def test_login_returns_a_bearer_token(client):
    make_user("teacher@school.test", "teacher")

    response = client.post(
        "/auth/login", data={"username": "teacher@school.test", "password": PASSWORD}
    )

    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    assert response.json()["access_token"]


def test_login_with_a_wrong_password_is_401(client):
    make_user("teacher@school.test", "teacher")

    response = client.post(
        "/auth/login", data={"username": "teacher@school.test", "password": "wrong-password"}
    )

    assert response.status_code == 401
    assert response.json()["error"]["message"] == "Incorrect email or password"


def test_me_needs_a_token(client):
    response = client.get("/auth/me")

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_me_returns_the_logged_in_user(client, viewer):
    response = client.get("/auth/me", headers=viewer)

    assert response.status_code == 200
    assert response.json()["email"] == "viewer@school.test"
    assert response.json()["role"] == "viewer"


def test_a_tampered_token_is_401(client, viewer):
    token = viewer["Authorization"]
    changed = token[:-1] + ("A" if token[-1] != "A" else "B")

    response = client.get("/auth/me", headers={"Authorization": changed})

    assert response.status_code == 401
    assert response.json()["error"]["message"] == "Invalid or expired token"


def test_an_expired_token_is_401(client, monkeypatch):
    make_user("viewer@school.test", "viewer")
    monkeypatch.setattr(security, "ACCESS_TOKEN_EXPIRE_MINUTES", -1)  # tokens are born expired

    headers = login(client, "viewer@school.test")
    response = client.get("/auth/me", headers=headers)

    assert response.status_code == 401
