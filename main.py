import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI

from services.auth_service import router as auth_router
from services.course_service import router as course_router
from services.topic_service import router as topic_router
from services.progress_service import router as progress_router
from services.reminder_service import router as reminder_router
from services.reminder_worker import reminder_worker


@asynccontextmanager
async def lifespan(app: FastAPI):
    stop_event = asyncio.Event()
    worker_task = asyncio.create_task(reminder_worker(stop_event))
    yield
    stop_event.set()
    await worker_task


app = FastAPI(title="Learning Platform", lifespan=lifespan)
app.include_router(auth_router)
app.include_router(course_router)
app.include_router(topic_router)
app.include_router(progress_router)
app.include_router(reminder_router)


@app.get("/")
async def root():
    return {"message": "Hello World"}
