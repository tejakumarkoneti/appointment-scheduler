# app/main.py
from fastapi import FastAPI, UploadFile, File, HTTPException
from pydantic import BaseModel
from typing import Optional, Dict, Any
from PIL import Image
import io, re, os
import pytesseract
from pytesseract import Output  # ✅ ADD THIS LINE
from pyngrok import ngrok  # ✅ add this import



from dateparser.search import search_dates
import dateparser
from datetime import datetime
from zoneinfo import ZoneInfo

app = FastAPI(title="Appointment Scheduler Assistant")

KZ = "Asia/Kolkata"

# --- Pydantic request/response models ---
class TextRequest(BaseModel):
    text: str

class OCRResult(BaseModel):
    raw_text: str
    confidence: float

class EntitiesResult(BaseModel):
    entities: Dict[str, Optional[str]]
    entities_confidence: float

class NormalizationResult(BaseModel):
    normalized: Dict[str, str]
    normalization_confidence: float

class FinalResult(BaseModel):
    appointment: Dict[str, Any]
    status: str

# --- Helpers ---
def ocr_image_bytes(image_bytes: bytes):
    img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    data = pytesseract.image_to_data(img, output_type=Output.DICT)
    words = []
    confs = []
    for txt, conf in zip(data.get("text", []), data.get("conf", [])):
        if txt and txt.strip():
            words.append(txt)
            try:
                c = float(conf)
            except Exception:
                c = -1.0
            if c >= 0:
                confs.append(c)
    raw_text = " ".join(words).strip()
    if confs:
        confidence = sum(confs) / len(confs) / 100.0  # scale 0-1
    else:
        confidence = 0.0
    return raw_text, round(confidence, 2)

def extract_entities(raw_text: str):
    txt = raw_text.strip()
    lower = txt.lower()
    date_phrase = None
    time_phrase = None
    department = None

    # 1) Try dateparser search_dates (robust for phrases like "next Friday", "tomorrow", "on 25th Sep")
    settings = {"PREFER_DATES_FROM": "future"}
    search = search_dates(txt, settings=settings)
    parsed_dt = None
    if search:
        # choose the earliest found (first)
        date_phrase = search[0][0]
        parsed_dt = search[0][1]
        # If parsed dt has a time component != 00:00, extract
        if parsed_dt.hour or parsed_dt.minute:
            time_phrase = parsed_dt.strftime("%I:%M%p").lstrip("0").lower()

    # 2) Also look for explicit time tokens with regex (e.g., "3pm", "3:30 pm", "at 15:00")
    if not time_phrase:
        m = re.search(r'(\b\d{1,2}(:\d{2})?\s*(am|pm)\b)', lower)
        if m:
            time_phrase = m.group(1)

    # 3) Department (simple keyword lookup and simple patterns)
    departments = ["dentist", "dermatology", "cardiologist", "physio", "optometrist", "dentistry"]
    for d in departments:
        if re.search(r'\b' + re.escape(d) + r'\b', lower):
            department = d
            break
    # fallback: patterns like "book <dept>"
    if not department:
        m = re.search(r'book\s+([a-zA-Z]+)', lower)
        if m:
            candidate = m.group(1)
            # if candidate is meaningful (not 'appointment' etc.)
            if candidate not in ("appointment", "meeting", "a", "an", "the"):
                department = candidate

    # entities confidence heuristics
    score = 0.2
    if date_phrase or parsed_dt:
        score += 0.35
    if time_phrase:
        score += 0.25
    if department:
        score += 0.2
    entities_confidence = round(min(score, 0.99), 2)

    entities = {
        "date_phrase": date_phrase,
        "time_phrase": time_phrase,
        "department": department
    }
    return entities, entities_confidence, parsed_dt

def normalize_datetime(parsed_dt, entities, now_override: Optional[datetime] = None):
    """
    Return normalized {date, time, tz} and a confidence score.
    parsed_dt: datetime returned by search_dates (may be None)
    entities: extracted phrases dict
    """
    tz = KZ
    # Use now in Asia/Kolkata
    now = now_override if now_override else datetime.now(ZoneInfo(KZ))
    normalized = {}
    confidence = 0.0

    if parsed_dt:
        # ensure tz-aware and convert
        if parsed_dt.tzinfo is None:
            # treat as local relative to Asia/Kolkata
            parsed_dt = parsed_dt.replace(tzinfo=ZoneInfo(KZ))
        parsed_dt = parsed_dt.astimezone(ZoneInfo(KZ))
        normalized["date"] = parsed_dt.date().isoformat()
        normalized["time"] = parsed_dt.time().strftime("%H:%M")
        normalized["tz"] = tz
        # confidence up if both date & time present
        confidence = 0.9 if (parsed_dt.hour or parsed_dt.minute) else 0.8
        return normalized, round(confidence, 2)

    # fallback: try combining date_phrase + time_phrase
    comb = " ".join(filter(None, [entities.get("date_phrase") or "", entities.get("time_phrase") or ""]))
    if comb.strip():
        parsed = dateparser.parse(comb, settings={"RELATIVE_BASE": now, "PREFER_DATES_FROM": "future", "RETURN_AS_TIMEZONE_AWARE": True, "TIMEZONE": KZ})
        if parsed:
            parsed = parsed.astimezone(ZoneInfo(KZ))
            normalized["date"] = parsed.date().isoformat()
            normalized["time"] = parsed.time().strftime("%H:%M")
            normalized["tz"] = tz
            confidence = 0.85
            return normalized, round(confidence, 2)

    # last resort: try parsing just time or just date
    if entities.get("date_phrase"):
        parsed = dateparser.parse(entities["date_phrase"], settings={"RELATIVE_BASE": now, "PREFER_DATES_FROM":"future", "TIMEZONE": KZ})
        if parsed:
            normalized["date"] = parsed.date().isoformat()
            normalized["time"] = "00:00"
            normalized["tz"] = tz
            confidence = 0.6
            return normalized, round(confidence, 2)

    # ambiguous
    return {}, 0.0

def map_department(dept_raw: Optional[str]):
    if not dept_raw:
        return None
    mapping = {
        "dentist": "Dentistry",
        "dentistry": "Dentistry",
        "dermatology": "Dermatology",
        "cardiologist": "Cardiology",
        "physio": "Physiotherapy",
        "optometrist": "Optometry"
    }
    key = dept_raw.lower()
    return mapping.get(key, dept_raw.title())

# --- Pipeline endpoint logic ---
GUARDRAIL_THRESHOLDS = {
    "ocr": 0.6,
    "entities": 0.7,
    "normalization": 0.8
}

def run_pipeline(raw_text: str, ocr_conf: float, now_override: Optional[datetime] = None):
    ocr_res = {"raw_text": raw_text, "confidence": round(ocr_conf, 2)}
    entities, entities_conf, parsed_dt = extract_entities(raw_text)
    normalized, normalization_conf = normalize_datetime(parsed_dt, entities, now_override=now_override)

    # If any confidence is too low, return guardrail/clarification
    if ocr_conf < GUARDRAIL_THRESHOLDS["ocr"] or entities_conf < GUARDRAIL_THRESHOLDS["entities"] or normalization_conf < GUARDRAIL_THRESHOLDS["normalization"]:
        return {
            "status": "needs_clarification",
            "message": "Ambiguous date/time or department",
            "ocr": ocr_res,
            "entities": {"entities": entities, "entities_confidence": entities_conf},
            "normalization": {"normalized": normalized, "normalization_confidence": normalization_conf}
        }

    department_norm = map_department(entities.get("department"))
    appointment = {
        "department": department_norm,
        "date": normalized.get("date"),
        "time": normalized.get("time"),
        "tz": normalized.get("tz", KZ)
    }
    return {"appointment": appointment, "status": "ok", "ocr": ocr_res, "entities": {"entities": entities, "entities_confidence": entities_conf}, "normalization": {"normalized": normalized, "normalization_confidence": normalization_conf}}

# --- Routes ---
@app.post("/parse_text")
async def parse_text(body: TextRequest):
    raw_text = body.text
    # For typed text we assume near-perfect OCR
    ocr_conf = 0.99
    result = run_pipeline(raw_text, ocr_conf)
    return result

@app.post("/parse_image")
async def parse_image(image: UploadFile = File(...)):
    contents = await image.read()
    try:
        raw_text, conf = ocr_image_bytes(contents)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"OCR failed: {e}")
    result = run_pipeline(raw_text, conf)
    return result

@app.get("/health")
async def health():
    return {"status": "ok"}


if __name__ == "__main__":
    
    public_url = ngrok.connect(8000)
    print("🚀 Public URL:", public_url)
    
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)