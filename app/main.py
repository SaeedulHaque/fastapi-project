import os

from dotenv import load_dotenv
from fastapi import FastAPI

from app import schemas
from app.errors import register_error_handlers
from app.middleware import register_middleware
from app.routers import auth, students, users

load_dotenv()

DESCRIPTION = """
Student records and the files that belong to them.

* **Read** anything once you are logged in.
* **Change** a record with the `teacher` or `admin` role.
* **Create, replace and delete** with the `admin` role.

To try a protected endpoint, press **Authorize** and sign in with your email and password.
"""

TAGS = [
    {"name": "health", "description": "Is the API running?"},
    {"name": "auth", "description": "Register, log in and read your own account."},
    {"name": "users", "description": "Accounts made by an admin, with any role."},
    {"name": "students", "description": "Student records and their uploaded files."},
]

# DOCS_ENABLED=false in .env hides /docs, /redoc and /openapi.json (for a public server).
DOCS_ENABLED = os.getenv("DOCS_ENABLED", "true").lower() == "true"

app = FastAPI(
    title="Student API",
    version="1.0.0",
    description=DESCRIPTION,
    openapi_tags=TAGS,
    docs_url="/docs" if DOCS_ENABLED else None,
    redoc_url="/redoc" if DOCS_ENABLED else None,
    openapi_url="/openapi.json" if DOCS_ENABLED else None,
    # keep the token after a page refresh, and show how long each call took
    swagger_ui_parameters={"persistAuthorization": True, "displayRequestDuration": True},
    # our handler answers 422 in our own shape, so say so instead of FastAPI's default
    responses={
        422: {"model": schemas.ValidationErrorOut, "description": "The request is not valid"}
    },
)

register_error_handlers(app)
register_middleware(app)
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(students.router)


@app.get("/", tags=["health"], summary="Check that the API is running")
def root():
    return {"message": "Student API is running"}
