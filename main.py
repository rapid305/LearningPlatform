from fastapi import FastAPI

from services.auth_service import router as auth_router
from services.course_service import router as course_router
from services.topic_service import router as topic_router
from services.progress_service import router as progress_router

app = FastAPI(title="Learning Platform")
app.include_router(auth_router)
app.include_router(course_router)
app.include_router(topic_router)
app.include_router(progress_router)


@app.get("/")
async def root():
    return {"message": "Hello World"}
