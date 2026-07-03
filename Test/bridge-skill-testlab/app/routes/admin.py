from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import require_admin
from app.database import get_db
from app.models import User
from app.schemas import TaskRead
from app.services import task_service

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/tasks", response_model=list[TaskRead])
def admin_list_all_tasks(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    return task_service.list_all_tasks(db)
