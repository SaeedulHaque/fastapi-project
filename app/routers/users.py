from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app import schemas, service
from app.database import get_db
from app.dependencies import require_admin

router = APIRouter(
    prefix="/users",
    tags=["users"],
    dependencies=[Depends(require_admin)],
    responses={
        401: {"model": schemas.ErrorOut, "description": "Missing or invalid token"},
        403: {"model": schemas.ErrorOut, "description": "Admin access required"},
    },
)


# CREATE an account with any role (admin only)
@router.post(
    "",
    response_model=schemas.UserOut,
    status_code=201,
    summary="Create an account with a role",
    responses={409: {"model": schemas.ErrorOut, "description": "Email already exists"}},
)
async def create_account(
    data: schemas.AccountCreate, db: AsyncSession = Depends(get_db)
):
    """Create an account with the role in the body. **Admin only.**"""
    return await service.create_user(db, data.email, data.password, role=data.role)
