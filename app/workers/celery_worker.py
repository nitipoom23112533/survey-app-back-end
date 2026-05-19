from celery import Celery
from app.core.config import settings

celery_app = Celery(
    "survey_worker",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="Asia/Bangkok",
    task_track_started=True,
    # retry ถ้า Claude API timeout
    task_acks_late=True,
    task_reject_on_worker_lost=True,
)


@celery_app.task(name="process_survey", bind=True, max_retries=3)
def process_survey_task(self, job_id: str, pdf_paths: list[str]):
    """
    Celery task สำหรับ production
    ใช้แทน BackgroundTasks ใน jobs.py
    เปลี่ยน: background_tasks.add_task(run_pipeline, ...) 
         → process_survey_task.delay(job.id, saved_paths)
    """
    from app.services.pipeline import run_pipeline
    try:
        run_pipeline(job_id, pdf_paths)
    except Exception as exc:
        raise self.retry(exc=exc, countdown=30)
