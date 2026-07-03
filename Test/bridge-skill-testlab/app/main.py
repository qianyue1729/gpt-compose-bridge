from fastapi import FastAPI

from app.database import Base, engine
from app.routes import admin, auth, tasks

app = FastAPI(title="BridgeSkill TestLab", version="0.1.0")

app.include_router(auth.router)
app.include_router(tasks.router)
app.include_router(admin.router)


@app.on_event("startup")
def on_startup():
    Base.metadata.create_all(bind=engine)


@app.get("/health")
def health():
    return {"status": "ok"}
