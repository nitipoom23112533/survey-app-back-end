from fastapi import APIRouter
from app.core.config import settings

router = APIRouter()


@router.get("/schema")
def get_schema():
    """
    คืน schema ของ survey ที่ระบบรู้จัก
    frontend ใช้ render หัวตาราง preview
    """
    return {
        "structured_fields": [
            {"id": "name",       "label": "ชื่อ-นามสกุล",              "type": "text"},
            {"id": "department", "label": "แผนก",                       "type": "choice"},
            {"id": "rating",     "label": "ระดับความพึงพอใจ (1–5)",      "type": "rating"},
            {"id": "tenure",     "label": "อายุงาน (ปี)",                "type": "number"},
        ],
        "handwritten_fields": [
            {"id": "suggestion", "label": "ข้อเสนอแนะ (ลายมือ)",        "type": "handwritten"},
            {"id": "problem",    "label": "ปัญหาที่พบ (ลายมือ)",         "type": "handwritten"},
        ],
        "handwritten_page": settings.HANDWRITTEN_PAGE,
    }
