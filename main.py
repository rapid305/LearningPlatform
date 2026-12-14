from fastapi import FastAPI

from services.auth_service import router as auth_router
from services.course_service import router as course_router

app = FastAPI(title="Learning Platform")
app.include_router(auth_router)
app.include_router(course_router)


@app.get("/")
async def root():
    return {"message": "Hello World"}
