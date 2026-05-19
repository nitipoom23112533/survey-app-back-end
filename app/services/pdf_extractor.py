import pdfplumber
import re


def extract_structured_fields(pdf_path: str) -> dict:
    """
    ดึง structured fields จาก text layer ของ PDF

    รองรับ 2 แบบ:
    1. AcroForm fields (PDF form ที่พิมพ์ลงช่อง)
    2. Plain text pattern matching (ถ้าไม่มี form fields)
    """
    result = {}

    with pdfplumber.open(pdf_path) as pdf:
        # ลองดึง AcroForm fields ก่อน
        if pdf.doc.catalog.get("AcroForm"):
            result = _extract_acroform(pdf)
        else:
            result = _extract_by_pattern(pdf)

    return result


def _extract_acroform(pdf) -> dict:
    """ดึง field values จาก PDF AcroForm"""
    fields = {}
    for page in pdf.pages:
        for annot in page.annots or []:
            name = annot.get("field_name", "")
            value = annot.get("value", "")
            if name:
                # normalize field name → lowercase, แทน space ด้วย _
                key = re.sub(r"\s+", "_", name.strip().lower())
                fields[key] = str(value).strip()
    return fields


def _extract_by_pattern(pdf) -> dict:
    """
    Parse text ด้วย pattern "Label: Value"
    ปรับ patterns ตาม format ของ survey จริง
    """
    PATTERNS = {
        "name":       [r"ชื่อ[-:\s]+(.+)", r"name[-:\s]+(.+)"],
        "department": [r"แผนก[-:\s]+(.+)", r"department[-:\s]+(.+)"],
        "rating":     [r"ระดับความพึงพอใจ[-:\s]+(\d)", r"satisfaction[-:\s]+(\d)"],
        "tenure":     [r"อายุงาน[-:\s]+([\d.]+)", r"tenure[-:\s]+([\d.]+)"],
    }

    full_text = "\n".join(
        page.extract_text() or "" for page in pdf.pages
    )
    result = {}

    for field_id, patterns in PATTERNS.items():
        for pattern in patterns:
            match = re.search(pattern, full_text, re.IGNORECASE)
            if match:
                result[field_id] = match.group(1).strip()
                break

    return result
