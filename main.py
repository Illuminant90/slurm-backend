from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session

from models import JobRequest, JobResponse
from database import Base, engine, get_db
from db_models import Job
from slurm import submit_job, get_active_jobs, get_job_result


# Создаём таблицы в БД, если они ещё не существуют.
Base.metadata.create_all(bind=engine)

app = FastAPI()


@app.get("/health")
def health_check():
    """Проверка работоспособности Backend."""
    return {"status": "ok"}


@app.post("/jobs", response_model=JobResponse)
def create_job(job: JobRequest, db: Session = Depends(get_db)):
    """
    Принимает Python-код, отправляет его на выполнение в Slurm
    и сохраняет информацию о задании в базе данных.
    """
    # Передаём код и лимит времени в Slurm.
    # В ответ получаем ID задания и путь к его рабочей директории.
    try:
        result = submit_job(
            python_code=job.python_code,
            time_limit=job.time_limit,
        )
    except Exception as error:
        # 502 означает, что Backend не смог взаимодействовать со Slurm.
        raise HTTPException(
            status_code=502,
            detail=f"Slurm submission failed: {error}",
        )

    # Сохраняем информацию о задании, чтобы позже найти его результат.
    db_job = Job(
        job_id=result["job_id"],
        job_name=result["job_name"],
        work_dir=result["work_dir"],
    )

    try:
        db.add(db_job)
        db.commit()
    except Exception:
        # Если сохранение не удалось, отменяем транзакцию БД.
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Job was submitted to Slurm, but could not be saved to database",
        )

    # Возвращаем клиенту информацию о созданном задании.
    return {
        "job_id": result["job_id"],
        "job_name": result["job_name"],
        "status": result["status"],
        "time_limit": job.time_limit or "UNLIMITED",
    }


@app.get("/jobs", response_model=list[JobResponse])
def list_jobs(db: Session = Depends(get_db)):
    """
    Возвращает активные задания, зарегистрированные нашим Backend.
    """
    try:
        # Получаем список активных заданий непосредственно из Slurm.
        slurm_jobs = get_active_jobs()
    except Exception as error:
        raise HTTPException(
            status_code=502,
            detail=f"Could not get jobs from Slurm: {error}",
        )

    # Получаем ID всех заданий, которые ранее сохранил наш Backend.
    # Это позволяет не показывать задания других пользователей кластера.
    known_ids = {
        job_id
        for (job_id,) in db.query(Job.job_id).all()
    }

    # Оставляем из ответа Slurm только известные нашему Backend задания.
    return [
        job for job in slurm_jobs
        if job["job_id"] in known_ids
    ]


@app.get("/jobs/{job_id}/result")
def read_job_result(job_id: str, db: Session = Depends(get_db)):
    """
    Возвращает результат выполнения задания по его ID.
    """
    # Сначала ищем задание в БД, чтобы получить его рабочую директорию.
    job = db.get(Job, job_id)

    if job is None:
        raise HTTPException(
            status_code=404,
            detail="Job not found",
        )

    try:
        # Получаем результат из рабочей директории на Slurm-хосте.
        result = get_job_result(job.work_dir)
    except Exception as error:
        raise HTTPException(
            status_code=502,
            detail=f"Could not get job result: {error}",
        )

    # Задание ещё выполняется или Slurm пока не записал код завершения.
    if result == "NOT_FINISHED":
        raise HTTPException(
            status_code=409,
            detail="Job is not finished yet. Result is unavailable.",
        )

    # Задание завершилось с ошибкой. Возвращаем код завершения процесса.
    if result.startswith("FAILED:"):
        exit_code = result.split(":", 1)[1]
        raise HTTPException(
            status_code=500,
            detail=f"Job finished with error. Exit code: {exit_code}",
        )

    # Задание завершилось, но файл с результатом отсутствует.
    if result == "NO_OUTPUT":
        raise HTTPException(
            status_code=404,
            detail="Output file not found",
        )

    # Если ошибок нет, возвращаем содержимое выходного файла.
    return {
        "job_id": job_id,
        "result": result,
    }
