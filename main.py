from fastapi import FastAPI
from models import JobRequest, JobResponse

app = FastAPI()

@app.get("/")
def read_root():
    return {"message": "Slurm Backend is running"}


@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.post("/jobs", response_model=JobResponse)
def create_job(job: JobRequest):
    return {
        "job_id": "123",
        "job_name": "calculation",
        "status": "PENDING",
        "time_limit": job.time_limit or "UNLIMITED"
    }