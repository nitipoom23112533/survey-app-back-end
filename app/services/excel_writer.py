import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from datetime import datetime


HEADER_FILL = PatternFill("solid", fgColor="1a1a1a")
OCR_FILL    = PatternFill("solid", fgColor="FFF8E7")
HEADER_FONT = Font(color="FFFFFF", bold=True, size=11)
BORDER_SIDE = Side(style="thin", color="DDDDDD")
THIN_BORDER = Border(
    left=BORDER_SIDE, right=BORDER_SIDE,
    top=BORDER_SIDE,  bottom=BORDER_SIDE,
)


def write_excel(
    rows: list[dict],
    output_path: str,
    structured_fields: list[dict],
    handwritten_fields: list[dict],
    add_confidence: bool = True,
) -> str:
    """
    rows: list ของ dict ที่ merge structured + ocr แล้ว
    structured_fields / handwritten_fields: schema จาก surveys.py
    คืน path ของไฟล์ที่สร้าง
    """
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Survey Results"

    # ── สร้าง header row ──
    headers = ["respondent_id", "source_file"]
    col_types = {"respondent_id": "text", "source_file": "text"}

    for f in structured_fields:
        headers.append(f["id"])
        col_types[f["id"]] = f["type"]

    for f in handwritten_fields:
        headers.append(f["id"])
        col_types[f["id"]] = "handwritten"
        if add_confidence:
            conf_col = f"{f['id']}_confidence"
            headers.append(conf_col)
            col_types[conf_col] = "confidence"

    ws.append(headers)

    # Style header row
    for col_idx, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = THIN_BORDER

    ws.row_dimensions[1].height = 28

    # ── เขียน data rows ──
    for row_idx, row in enumerate(rows, 2):
        for col_idx, col_name in enumerate(headers, 1):
            value = row.get(col_name, "")
            cell = ws.cell(row=row_idx, column=col_idx, value=value)
            cell.border = THIN_BORDER
            cell.alignment = Alignment(vertical="top", wrap_text=True)

            # ไฮไลต์ช่อง OCR เป็นสีเหลืองอ่อน
            if col_types.get(col_name) == "handwritten":
                cell.fill = OCR_FILL

            # สี confidence
            if col_types.get(col_name) == "confidence":
                if str(value).lower() == "high":
                    cell.font = Font(color="276221")
                elif str(value).lower() == "low":
                    cell.font = Font(color="9B3535")

        ws.row_dimensions[row_idx].height = 40

    # ── ปรับ column width ──
    for col_idx, col_name in enumerate(headers, 1):
        col_type = col_types.get(col_name, "text")
        if col_type == "handwritten":
            width = 40
        elif col_type in ("text", "choice"):
            width = 20
        elif col_type == "confidence":
            width = 12
        else:
            width = 14
        ws.column_dimensions[get_column_letter(col_idx)].width = width

    # ── Sheet 2: metadata ──
    meta_ws = wb.create_sheet("Info")
    meta_ws.append(["Generated at", datetime.now().strftime("%Y-%m-%d %H:%M:%S")])
    meta_ws.append(["Total respondents", len(rows)])
    meta_ws.append(["OCR fields", sum(1 for t in col_types.values() if t == "handwritten")])
    meta_ws.append(["Model", "claude-sonnet-4-20250514"])
    meta_ws.append(["Note", "Yellow cells = transcribed by Claude Vision"])

    wb.save(output_path)
    return output_path
