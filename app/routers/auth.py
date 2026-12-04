from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession

from app import models, notifications, schemas, service
from app.database import get_db
from app.dependencies import get_current_user

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=schemas.UserOut,
    status_code=201,
    summary="Create an account",
    responses={409: {"model": schemas.ErrorOut, "description": "Email already exists"}},
)
async def register(
    data: schemas.UserCreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """Create a **viewer** account. A welcome email is sent after the answer, in the background."""
    # the client never chooses its own role: create_user defaults to "viewer"
    user = await service.create_user(db, data.email, data.password)
    # runs after the 201 has been sent, so the client does not wait for the mail server
    background_tasks.add_task(notifications.send_welcome_email, user.email)
    return user


@router.post(
    "/login",
    response_model=schemas.Token,
    summary="Log in and get a token",
    responses={401: {"model": schemas.ErrorOut, "description": "Incorrect email or password"}},
)
async def login(
    form: OAuth2PasswordRequestForm = Depends(), db: AsyncSession = Depends(get_db)
):
    """Send the email in the `username` field and the password, as a **form** and not as JSON."""
    # the form field is called "username"; in this project it holds the email
    token = await service.login(db, form.username, form.password)
    if token is None:
        raise HTTPException(
            status_code=401,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return {"access_token": token, "token_type": "bearer"}


@router.get(
    "/me",
    response_model=schemas.UserOut,
    summary="Show the logged-in user",
    responses={401: {"model": schemas.ErrorOut, "description": "Missing or invalid token"}},
)
async def read_me(user: models.User = Depends(get_current_user)):
    return user
