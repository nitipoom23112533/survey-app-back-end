import anthropic
import base64
import json
import io
from pdf2image import convert_from_path
from app.core.config import settings


def render_page_as_png(pdf_path: str, page_number: int = 0) -> bytes:
    """
    แปลง PDF page → PNG bytes
    300 dpi คมพอให้อ่านลายมือได้โดยไม่เปลือง token มากเกินไป
    """
    images = convert_from_path(
        pdf_path,
        dpi=settings.RENDER_DPI,
        first_page=page_number + 1,  # pdf2image นับจาก 1
        last_page=page_number + 1,
        fmt="png",
    )
    buf = io.BytesIO()
    images[0].save(buf, format="PNG")
    return buf.getvalue()


def transcribe_handwritten(
    image_bytes: bytes,
    question_ids: list[str],
    question_labels: list[str],
) -> dict:
    """
    ส่ง image เข้า Claude Vision
    คืน dict ของ {question_id: transcribed_text}
    """
    client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)
    image_b64 = base64.standard_b64encode(image_bytes).decode("utf-8")

    # สร้าง expected JSON schema สำหรับบอก Claude
    schema_example = {qid: "..." for qid in question_ids}
    questions_desc = "\n".join(
        f"- {qid}: {label}" for qid, label in zip(question_ids, question_labels)
    )

    response = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=1024,
        system="""You are a transcription assistant for Thai survey forms.
        Your ONLY job is to transcribe handwritten text exactly as written.
        Rules:
        - Do NOT correct spelling, grammar, or word choice
        - Do NOT interpret, summarize, or paraphrase
        - Transcribe Thai and English text as-is
        - If a field is blank, use empty string ""
        - If text is truly unreadable, use "[illegible]"
        - Return ONLY valid JSON, no markdown, no explanation""",
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "image",
                                "source": {
                                    "type": "base64",
                                    "media_type": "image/png",
                                    "data": image_b64,
                                },
                            },
                            {
                                "type": "text",
                                "text": f"""Transcribe the handwritten answers in this survey image.

        Fields to find:
        {questions_desc}

        Return JSON in exactly this format (no other text):
        {json.dumps(schema_example, ensure_ascii=False)}""",
                    },
                ],
            }
        ],
    )

    raw = response.content[0].text.strip()

    # ป้องกัน Claude ใส่ ```json ... ``` มา
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
        raw = raw.strip()

    return json.loads(raw)


def transcribe_handwritten_batch(
    jobs: list[dict],  # list of {respondent_id, image_bytes, question_ids, question_labels}
) -> dict[str, dict]:
    """
    ใช้ Anthropic Batch API สำหรับ volume หลักร้อยไฟล์
    ถูกกว่า 50% และรันพร้อมกัน
    คืน {respondent_id: ocr_result}
    """
    import time
    client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)

    requests = []
    for job in jobs:
        qids = job["question_ids"]
        qlabels = job["question_labels"]
        schema_example = {qid: "..." for qid in qids}
        questions_desc = "\n".join(
            f"- {qid}: {label}" for qid, label in zip(qids, qlabels)
        )
        image_b64 = base64.standard_b64encode(job["image_bytes"]).decode("utf-8")

        requests.append({
            "custom_id": job["respondent_id"],
            "params": {
                "model": "claude-sonnet-4-20250514",
                "max_tokens": 1024,
                "system": "Transcribe handwritten Thai/English text exactly. Return ONLY valid JSON.",
                "messages": [{
                    "role": "user",
                    "content": [
                        {"type": "image", "source": {
                            "type": "base64",
                            "media_type": "image/png",
                            "data": image_b64,
                        }},
                        {"type": "text", "text": (
                            f"Fields:\n{questions_desc}\n\n"
                            f"Return JSON: {json.dumps(schema_example, ensure_ascii=False)}"
                        )},
                    ],
                }],
            },
        })

    batch = client.messages.batches.create(requests=requests)

    # Poll จนเสร็จ (ประมาณ 15–30 นาที)
    while True:
        status = client.messages.batches.retrieve(batch.id)
        if status.processing_status == "ended":
            break
        time.sleep(30)

    # รวบรวมผลลัพธ์
    results = {}
    for result in client.messages.batches.results(batch.id):
        if result.result.type == "succeeded":
            raw = result.result.message.content[0].text.strip()
            if raw.startswith("```"):
                raw = raw.split("```")[1]
                if raw.startswith("json"):
                    raw = raw[4:]
                raw = raw.strip()
            try:
                results[result.custom_id] = json.loads(raw)
            except json.JSONDecodeError:
                results[result.custom_id] = {"error": "parse_failed", "raw": raw}
        else:
            results[result.custom_id] = {"error": result.result.error.type}

    return results
