from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api import jobs, surveys
from app.core.database import create_tables

app = FastAPI(title="Survey PDF → Excel API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(jobs.router, prefix="/api/jobs", tags=["jobs"])
app.include_router(surveys.router, prefix="/api/surveys", tags=["surveys"])


@app.on_event("startup")
async def startup():
    create_tables()


@app.get("/health")
def health():
    return {"status": "ok"}
