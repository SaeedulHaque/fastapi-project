from app import schemas, service

ALLOWED = "http://localhost:5500"  # set in conftest.py
STRANGER = "http://evil.example"


def test_every_response_has_a_request_id_and_a_timing(client):
    first = client.get("/")
    second = client.get("/does-not-exist")  # even a 404 passes through the middleware

    assert second.status_code == 404
    assert first.headers["x-request-id"] != second.headers["x-request-id"]
    assert first.headers["x-process-time"].endswith("ms")


def test_a_preflight_from_an_allowed_origin_is_answered(client):
    response = client.options(
        "/students",
        headers={
            "Origin": ALLOWED,
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "authorization",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == ALLOWED
    assert "Authorization" in response.headers["access-control-allow-headers"]


def test_a_preflight_from_another_origin_is_refused(client):
    response = client.options(
        "/students",
        headers={"Origin": STRANGER, "Access-Control-Request-Method": "GET"},
    )

    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers


def test_cors_headers_are_on_error_responses_too(client):
    response = client.get("/students", headers={"Origin": ALLOWED})  # no token, so 401

    assert response.status_code == 401
    assert response.headers["access-control-allow-origin"] == ALLOWED


def test_a_crash_is_a_readable_500_that_the_browser_may_read(client, admin, monkeypatch):
    async def explode(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(service, "list_students", explode)

    response = client.get("/students", headers={**admin, "Origin": ALLOWED})

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert "boom" not in response.text  # the cause stays in the server log
    assert response.headers["access-control-allow-origin"] == ALLOWED
    assert "x-request-id" in response.headers


def test_swagger_and_redoc_pages_are_served(client):
    swagger = client.get("/docs")
    redoc = client.get("/redoc")

    assert swagger.status_code == 200
    assert "swagger-ui" in swagger.text
    assert redoc.status_code == 200
    assert "redoc" in redoc.text


def test_the_openapi_file_describes_the_api(client):
    spec = client.get("/openapi.json").json()

    assert spec["info"]["title"] == "Student API"
    assert {tag["name"] for tag in spec["tags"]} == {"health", "auth", "users", "students"}
    assert "/students/{student_id}/files" in spec["paths"]


def test_routes_that_need_a_login_document_a_401(client):
    spec = client.get("/openapi.json").json()

    for path, method in [("/auth/me", "get"), ("/students", "get"), ("/auth/login", "post")]:
        assert "401" in spec["paths"][path][method]["responses"], path


def test_a_real_422_fits_the_shape_the_docs_promise(client, admin):
    spec = client.get("/openapi.json").json()
    documented = spec["paths"]["/students"]["post"]["responses"]["422"]["content"]
    assert documented["application/json"]["schema"]["$ref"].endswith("ValidationErrorOut")

    real = client.post("/students", json={"name": "A", "email": "a@x.test"}, headers=admin)

    assert real.status_code == 422
    schemas.ValidationErrorOut.model_validate(real.json())  # raises if the shapes differ
