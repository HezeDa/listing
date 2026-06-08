from fastapi import FastAPI
from contextlib import asynccontextmanager
from database import db
from routes import router

@asynccontextmanager
async def lifespan(app: FastAPI):
    await db.connect()
    yield
    await db.disconnect()

app = FastAPI(lifespan=lifespan)

app.include_router(router)