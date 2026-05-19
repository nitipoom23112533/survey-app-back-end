import os
import shutil
from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from typing import List
from app.core.database import get_db
from app.core.config import settings
from app.models.job import Job
from app.services.pipeline import run_pipeline

router = APIRouter()


@router.post("/upload")
async def upload_files(background_tasks: BackgroundTasks,files: List[UploadFile] = File(...),db: Session = Depends(get_db),):
    """รับ PDF files หลายไฟล์ สร้าง job แล้วเริ่ม pipeline ใน background"""
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    os.makedirs(settings.OUTPUT_DIR, exist_ok=True)

    # สร้าง job record
    job = Job(
        total_files=len(files),
        file_names=[f.filename for f in files],
        status="pending",
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    # บันทึก PDF ลง disk
    job_upload_dir = os.path.join(settings.UPLOAD_DIR, job.id)
    os.makedirs(job_upload_dir, exist_ok=True)

    saved_paths = []
    for upload in files:
        dest = os.path.join(job_upload_dir, upload.filename)
        with open(dest, "wb") as f:
            shutil.copyfileobj(upload.file, f)
        saved_paths.append(dest)

    # รัน pipeline ใน background (ใช้ BackgroundTasks สำหรับ dev)
    # production → เปลี่ยนเป็น celery_task.delay(job.id, saved_paths)
    background_tasks.add_task(run_pipeline, job.id, saved_paths)

    return {"job_id": job.id, "total_files": len(files)}


@router.get("/{job_id}/status")
def get_status(job_id: str, db: Session = Depends(get_db)):
    """Poll สถานะ job — frontend เรียกทุก 2 วินาที"""
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    progress = 0
    if job.total_files > 0:
        progress = int((job.processed_files / job.total_files) * 100)

    return {
        "job_id": job.id,
        "status": job.status,
        "progress": progress,
        "processed_files": job.processed_files,
        "total_files": job.total_files,
        "current_file": job.current_file,
        "log_messages": job.log_messages or [],
        "result_preview": job.result_preview or [],
        "error_message": job.error_message,
    }


@router.get("/{job_id}/download")
def download_excel(job_id: str, db: Session = Depends(get_db)):
    """Download Excel file เมื่อ job เสร็จ"""
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.status != "done":
        raise HTTPException(status_code=400, detail="Job not finished yet")
    if not os.path.exists(job.output_path):
        raise HTTPException(status_code=404, detail="Output file not found")

    return FileResponse(
        path=job.output_path,
        filename=f"survey_results_{job_id[:8]}.xlsx",
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
