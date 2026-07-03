from sqlalchemy.orm import Session

from app.models import Task, User
from app.schemas import TaskCreate


def create_task(db: Session, data: TaskCreate, owner: User) -> Task:
    task = Task(
        title=data.title,
        description=data.description,
        owner_id=owner.id,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


def list_tasks(db: Session, user: User) -> list[Task]:
    # BUG 1: ignores owner filter for regular users; returns all tasks in DB.
    _ = user
    return db.query(Task).order_by(Task.id).all()


def get_task(db: Session, task_id: int, user: User) -> Task | None:
    # BUG 1: returns task without enforcing ownership (caller may expose other users' tasks).
    _ = user
    return db.query(Task).filter(Task.id == task_id).first()


def list_all_tasks(db: Session) -> list[Task]:
    return db.query(Task).order_by(Task.id).all()
