import pytest

from conftest import login

# EmailStr refuses reserved names such as .test, so these accounts use .com
TEACHER = {"email": "Teacher@School.com", "password": "password123", "role": "teacher"}


def test_an_admin_creates_an_account_with_a_role(client, admin):
    response = client.post("/users", json=TEACHER, headers=admin)

    assert response.status_code == 201
    assert response.json()["email"] == "teacher@school.com"
    assert response.json()["role"] == "teacher"
    assert "password" not in response.text


def test_the_new_account_can_log_in(client, admin):
    client.post("/users", json=TEACHER, headers=admin)

    headers = login(client, "teacher@school.com")

    assert client.get("/auth/me", headers=headers).json()["role"] == "teacher"


def test_the_role_defaults_to_viewer(client, admin):
    response = client.post(
        "/users", json={"email": "v@school.com", "password": "password123"}, headers=admin
    )

    assert response.json()["role"] == "viewer"


def test_users_needs_a_token(client):
    assert client.post("/users", json=TEACHER).status_code == 401


@pytest.mark.parametrize("role", ["viewer", "teacher"])
def test_only_an_admin_can_create_accounts(client, role, request):
    headers = request.getfixturevalue(role)

    assert client.post("/users", json=TEACHER, headers=headers).status_code == 403


@pytest.mark.parametrize(
    "body",
    [
        {**TEACHER, "role": "owner"},
        {**TEACHER, "email": "not-an-email"},
        {**TEACHER, "password": "short"},
    ],
)
def test_a_bad_account_is_422(client, admin, body):
    response = client.post("/users", json=body, headers=admin)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_the_same_email_twice_is_a_conflict(client, admin):
    client.post("/users", json=TEACHER, headers=admin)

    assert client.post("/users", json=TEACHER, headers=admin).status_code == 409
