from fastapi import FastAPI

from app.database import Base, engine
from app.routes import customers, data

app = FastAPI(title="MeterAPI", version="0.1.0")

Base.metadata.create_all(bind=engine)

app.include_router(customers.router)
app.include_router(data.router)


@app.get("/health")
def health():
    return {"status": "ok"}
