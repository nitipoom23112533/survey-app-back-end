import os
from datetime import datetime
from pathlib import Path
from sqlalchemy.orm import Session
from app.core.database import SessionLocal
from app.core.config import settings
from app.models.job import Job
from app.services.pdf_extractor import extract_structured_fields
from app.services.ocr_service import render_page_as_png, transcribe_handwritten
from app.services.excel_writer import write_excel

STRUCTURED_FIELDS = [
    {"id": "name",       "label": "ชื่อ-นามสกุล",         "type": "text"},
    {"id": "department", "label": "แผนก",                  "type": "choice"},
    {"id": "rating",     "label": "ระดับความพึงพอใจ",       "type": "rating"},
    {"id": "tenure",     "label": "อายุงาน (ปี)",           "type": "number"},
]
HANDWRITTEN_FIELDS = [
    {"id": "suggestion", "label": "ข้อเสนอแนะ",            "type": "handwritten"},
    {"id": "problem",    "label": "ปัญหาที่พบ",             "type": "handwritten"},
]


def _add_log(db: Session, job: Job, msg: str, level: str = "info"):
    logs = list(job.log_messages or [])
    logs.append({
        "time": datetime.utcnow().strftime("%H:%M:%S"),
        "msg":  msg,
        "level": level,
    })
    job.log_messages = logs
    db.commit()


def run_pipeline(job_id: str, pdf_paths: list[str]):
    """
    Pipeline หลัก — รันใน background task
    Production: ย้ายมาเป็น Celery task แทน
    """
    db = SessionLocal()
    try:
        job = db.query(Job).filter(Job.id == job_id).first()
        job.status = "processing"
        db.commit()

        _add_log(db, job, f"เริ่ม pipeline — {len(pdf_paths)} ไฟล์")

        all_rows = []
        hw_qids    = [f["id"]    for f in HANDWRITTEN_FIELDS]
        hw_qlabels = [f["label"] for f in HANDWRITTEN_FIELDS]

        for idx, pdf_path in enumerate(pdf_paths):
            filename = Path(pdf_path).name
            respondent_id = Path(pdf_path).stem

            job.current_file = filename
            db.commit()

            # 1. Extract structured fields
            _add_log(db, job, f"[{filename}] pdfplumber: extract text fields")
            try:
                structured = extract_structured_fields(pdf_path)
            except Exception as e:
                _add_log(db, job, f"[{filename}] pdfplumber error: {e}", "error")
                structured = {}

            # 2. Render page → PNG
            _add_log(db, job, f"[{filename}] pdf2image: render page {settings.HANDWRITTEN_PAGE} → PNG")
            try:
                img_bytes = render_page_as_png(pdf_path, settings.HANDWRITTEN_PAGE)
            except Exception as e:
                _add_log(db, job, f"[{filename}] render error: {e}", "error")
                img_bytes = None

            # 3. Claude Vision OCR
            ocr_result = {}
            if img_bytes:
                _add_log(db, job, f"[{filename}] Claude Vision: transcribing {hw_qids}")
                try:
                    ocr_result = transcribe_handwritten(img_bytes, hw_qids, hw_qlabels)
                    _add_log(db, job, f"[{filename}] OCR สำเร็จ", "ok")
                except Exception as e:
                    _add_log(db, job, f"[{filename}] OCR error: {e}", "error")

            # 4. Merge row
            row = {
                "respondent_id": respondent_id,
                "source_file": filename,
                **structured,
                **ocr_result,
                # confidence column (ขยายได้ด้วย logprobs)
                **{f"{qid}_confidence": "high" for qid in hw_qids},
            }
            all_rows.append(row)

            job.processed_files = idx + 1
            db.commit()

        # 5. เขียน Excel
        _add_log(db, job, "openpyxl: เขียน Excel")
        output_path = os.path.join(
            settings.OUTPUT_DIR,
            f"survey_results_{job_id[:8]}.xlsx",
        )
        os.makedirs(settings.OUTPUT_DIR, exist_ok=True)
        write_excel(
            rows=all_rows,
            output_path=output_path,
            structured_fields=STRUCTURED_FIELDS,
            handwritten_fields=HANDWRITTEN_FIELDS,
        )

        # 6. Preview 5 แถวแรกสำหรับ frontend
        job.result_preview = all_rows[:5]
        job.output_path = output_path
        job.status = "done"
        _add_log(db, job, f"เสร็จสิ้น — {len(all_rows)} respondents", "ok")
        db.commit()

    except Exception as e:
        job = db.query(Job).filter(Job.id == job_id).first()
        job.status = "failed"
        job.error_message = str(e)
        _add_log(db, job, f"Pipeline failed: {e}", "error")
        db.commit()
    finally:
        db.close()
