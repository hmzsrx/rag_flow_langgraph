from fastapi import FastAPI
from api.routes import router

app = FastAPI(
    title="AI Job Recommendation Agent",
    description="PDF and URL document ingestion API",
    version="0.1.0",
)

app.include_router(router)


@app.get("/")
def home():
    return {
        "message": "Job Recommendation API is running"
    }
