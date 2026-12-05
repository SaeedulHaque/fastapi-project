from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app import models, schemas, service
from app.database import get_db
from app.dependencies import (
    Pagination,
    get_current_user,
    get_file_or_404,
    get_student_or_404,
    read_upload,
    require_admin,
    require_role,
)
from app.errors import NotFoundError
from app.uploads import UploadedFile

router = APIRouter(
    prefix="/students",
    tags=["students"],
    dependencies=[Depends(get_current_user)],
    responses={
        401: {"model": schemas.ErrorOut, "description": "Missing or invalid token"},
        404: {"model": schemas.ErrorOut, "description": "Student not found"},
        409: {"model": schemas.ErrorOut, "description": "Email already exists"},
    },
)

# Added to every route that checks a role
FORBIDDEN = {
    403: {"model": schemas.ErrorOut, "description": "Your role is not allowed to do this"}
}


# CREATE (admin only)
@router.post(
    "",
    response_model=schemas.StudentOut,
    status_code=201,
    summary="Create a student",
    dependencies=[Depends(require_admin)],
    responses=FORBIDDEN,
)
async def create_student(
    student: schemas.StudentCreate, db: AsyncSession = Depends(get_db)
):
    """Add a student. **Admin only.** The email is stored in lower case."""
    return await service.create_student(db, student)


# READ: list, with paging and a name search (any logged-in user)
@router.get("", response_model=schemas.StudentPage, summary="List students")
async def list_students(
    page: Pagination = Depends(),
    q: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    """Students in pages. `skip` and `limit` choose the page, and `q` keeps only the names that contain that text."""
    return await service.list_students(db, page.skip, page.limit, q)


# READ: a short list, same table, fewer fields
# (declared before /{student_id}, or "directory" would be read as an id)
@router.get(
    "/directory",
    response_model=list[schemas.StudentSummary],
    summary="List student names",
)
async def student_directory(db: AsyncSession = Depends(get_db)):
    """Every student ordered by name, with only the `id` and `name`."""
    return await service.student_directory(db)


# READ: one
@router.get("/{student_id}", response_model=schemas.StudentOut, summary="Get one student")
async def get_student(student: models.Student = Depends(get_student_or_404)):
    return student


# UPDATE: replace the whole record (admin only)
@router.put(
    "/{student_id}",
    response_model=schemas.StudentOut,
    summary="Replace a student",
    dependencies=[Depends(require_admin)],
    responses=FORBIDDEN,
)
async def replace_student(
    data: schemas.StudentCreate,
    student: models.Student = Depends(get_student_or_404),
    db: AsyncSession = Depends(get_db),
):
    """Replace every field. A field left out is cleared. **Admin only.**"""
    return await service.replace_student(db, student, data)


# UPDATE: change only the fields that were sent (admin or teacher)
@router.patch(
    "/{student_id}",
    response_model=schemas.StudentOut,
    summary="Change some fields of a student",
    dependencies=[Depends(require_role("admin", "teacher"))],
    responses=FORBIDDEN,
)
async def update_student(
    data: schemas.StudentUpdate,
    student: models.Student = Depends(get_student_or_404),
    db: AsyncSession = Depends(get_db),
):
    """Change only the fields in the body. **Admin or teacher.**"""
    return await service.update_student(db, student, data)


# DELETE (admin only)
@router.delete(
    "/{student_id}",
    status_code=204,
    summary="Delete a student",
    dependencies=[Depends(require_admin)],
    responses=FORBIDDEN,
)
async def delete_student(
    student: models.Student = Depends(get_student_or_404),
    db: AsyncSession = Depends(get_db),
):
    """Delete the student and every file they uploaded. **Admin only.**"""
    await service.delete_student(db, student)


# FILES: upload one file for a student (admin or teacher)
@router.post(
    "/{student_id}/files",
    response_model=schemas.StudentFileOut,
    status_code=201,
    summary="Upload a file for a student",
    dependencies=[Depends(require_role("admin", "teacher"))],
    responses={
        **FORBIDDEN,
        413: {"model": schemas.ErrorOut, "description": "File is too large"},
        415: {"model": schemas.ErrorOut, "description": "File type is not allowed"},
    },
)
async def upload_student_file(
    upload: UploadedFile = Depends(read_upload),
    student: models.Student = Depends(get_student_or_404),
    db: AsyncSession = Depends(get_db),
):
    """A PNG, JPEG or PDF of at most 2 MB, sent as a form field called `file`. **Admin or teacher.**"""
    return await service.add_student_file(db, student, upload)


# FILES: delete one (admin only)
@router.delete(
    "/{student_id}/files/{file_id}",
    status_code=204,
    summary="Delete one file",
    dependencies=[Depends(require_admin)],
    responses=FORBIDDEN,
)
async def delete_student_file(
    record: models.StudentFile = Depends(get_file_or_404),
    db: AsyncSession = Depends(get_db),
):
    """Remove the file record and the file itself. **Admin only.**"""
    await service.delete_student_file(db, record)


# FILES: list a student's files (any logged-in user)
@router.get(
    "/{student_id}/files",
    response_model=list[schemas.StudentFileOut],
    summary="List a student's files",
)
async def list_student_files(
    student: models.Student = Depends(get_student_or_404),
    db: AsyncSession = Depends(get_db),
):
    return await service.list_student_files(db, student)


# FILES: download one (any logged-in user)
@router.get(
    "/{student_id}/files/{file_id}",
    response_class=FileResponse,
    summary="Download a file",
    responses={404: {"model": schemas.ErrorOut, "description": "Student or file not found"}},
)
async def download_student_file(record: models.StudentFile = Depends(get_file_or_404)):
    if not await service.file_exists(record):
        raise NotFoundError("File")  # a row without a file on disk
    return FileResponse(
        service.file_path(record),
        media_type=record.content_type,
        filename=record.original_name,
    )
