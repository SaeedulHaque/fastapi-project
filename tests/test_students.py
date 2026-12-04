import pytest

from conftest import ANNA, add_student, headers_for


def test_every_student_route_needs_a_token(client):
    assert client.get("/students").status_code == 401
    assert client.get("/students/1").status_code == 401
    assert client.post("/students", json=ANNA).status_code == 401


@pytest.mark.parametrize("role, expected", [("viewer", 403), ("teacher", 403), ("admin", 201)])
def test_only_an_admin_can_create(client, role, expected):
    headers = headers_for(client, role)

    response = client.post("/students", json=ANNA, headers=headers)

    assert response.status_code == expected


@pytest.mark.parametrize("role, expected", [("viewer", 403), ("teacher", 200), ("admin", 200)])
def test_admin_and_teacher_can_patch(client, admin, role, expected):
    student = add_student(client, admin)
    headers = admin if role == "admin" else headers_for(client, role)

    response = client.patch(f"/students/{student['id']}", json={"age": 15}, headers=headers)

    assert response.status_code == expected


def test_create_then_read_back(client, admin):
    student = add_student(client, admin, email="  ANNA@School.test ")

    assert student["email"] == "anna@school.test"  # the service tidies the spelling

    response = client.get(f"/students/{student['id']}", headers=admin)
    assert response.status_code == 200
    assert response.json() == student


def test_list_pages_and_searches(client, admin):
    for name, email in [("Anna Khan", "a@x.test"), ("Bela Das", "b@x.test"), ("Anil Roy", "c@x.test")]:
        add_student(client, admin, name=name, email=email)

    page = client.get("/students?limit=2", headers=admin).json()
    assert page["total"] == 3
    assert len(page["items"]) == 2

    found = client.get("/students?q=an", headers=admin).json()
    assert found["total"] == 2
    assert {s["name"] for s in found["items"]} == {"Anna Khan", "Anil Roy"}


def test_patch_changes_only_the_fields_sent(client, admin):
    student = add_student(client, admin)

    response = client.patch(f"/students/{student['id']}", json={"age": 15}, headers=admin)

    assert response.json()["age"] == 15
    assert response.json()["name"] == "Anna Khan"


def test_put_replaces_the_whole_record(client, admin):
    student = add_student(client, admin)
    replacement = {"name": "Anna K", "email": "anna@school.test"}

    response = client.put(f"/students/{student['id']}", json=replacement, headers=admin)

    assert response.status_code == 200
    assert response.json()["name"] == "Anna K"
    assert response.json()["age"] is None


def test_delete_then_the_student_is_gone(client, admin):
    student = add_student(client, admin)

    assert client.delete(f"/students/{student['id']}", headers=admin).status_code == 204

    response = client.get(f"/students/{student['id']}", headers=admin)
    assert response.status_code == 404
    assert response.json() == {"error": {"code": "not_found", "message": "Student not found"}}


def test_the_same_email_twice_is_a_conflict(client, admin):
    add_student(client, admin)

    response = client.post("/students", json=ANNA, headers=admin)

    assert response.status_code == 409


def test_a_bad_body_lists_the_fields_that_failed(client, admin):
    response = client.post("/students", json={"name": "A", "email": "a@x.test", "age": 3}, headers=admin)

    assert response.status_code == 422
    fields = {item["field"] for item in response.json()["error"]["fields"]}
    assert fields == {"name", "age"}
