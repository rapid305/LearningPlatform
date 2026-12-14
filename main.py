from fastapi import FastAPI

from services.auth_service import router

app = FastAPI(title="Learning Platform")
app.include_router(router)


@app.get("/")
async def root():
    return {"message": "Hello World"}
