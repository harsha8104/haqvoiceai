import asyncio
import io
import os
import re
import shutil
import subprocess
import tempfile
import time
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from threading import Lock
from uuid import UUID
from zoneinfo import ZoneInfo

import psycopg
from fastapi import FastAPI, File, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field, ValidationError
from pypdf import PdfReader

from agents import DEMO, crew_explain, detect, graph
from knowledge import BY_ID, LANGS, RECORDS, index, local, public, retrieve


@asynccontextmanager
async def lifespan(_app):
    await asyncio.to_thread(index)
    yield


app = FastAPI(title="HaqVoice AI", lifespan=lifespan)
ORIGINS = os.getenv("FRONTEND_ORIGINS", "http://127.0.0.1:3000,http://localhost:3000").split(",")
app.add_middleware(CORSMiddleware, allow_origins=ORIGINS, allow_methods=["GET", "POST", "DELETE"],
                   allow_headers=["Content-Type"])
DATABASE = os.getenv("DATABASE_URL")
SESSIONS = {}
LOCK = Lock()
TTL_SECONDS = 1800
MAX_UPLOAD = 8 * 1024 * 1024
TESSERACT = shutil.which("tesseract")


class Turn(BaseModel):
    session: UUID
    message: str = Field(min_length=1, max_length=2000)
    language: str = "auto"
    consent: bool = False


class Letter(BaseModel):
    language: str = "en"
    name: str = Field("", max_length=200)
    employer: str = Field("", max_length=200)
    place: str = Field("", max_length=200)
    period: str = Field("", max_length=200)
    amount: str = Field("", max_length=100)
    details: str = Field("", max_length=3000)
    contact: str = Field("", max_length=200)
    wage: bool = True


class Speech(BaseModel):
    text: str = Field(min_length=1, max_length=3200)


class Consent(BaseModel):
    session: UUID
    enabled: bool


def language(code):
    return code if code in LANGS else "en"


def saved_session(session, value=None, remove=False):
    if not DATABASE:
        return {}
    try:
        conn = psycopg.connect(DATABASE, connect_timeout=4)
        with conn, conn.cursor() as cur:
            cur.execute("CREATE TABLE IF NOT EXISTS haqvoice_conversations (id uuid PRIMARY KEY, state jsonb NOT NULL, saved_at timestamptz NOT NULL DEFAULT now())")
            if remove:
                cur.execute("DELETE FROM haqvoice_conversations WHERE id = %s", (session,))
            elif value is not None:
                cur.execute("INSERT INTO haqvoice_conversations (id, state) VALUES (%s, %s) ON CONFLICT (id) DO UPDATE SET state = EXCLUDED.state, saved_at = now()", (session, Jsonb(value)))
            else:
                cur.execute("SELECT state FROM haqvoice_conversations WHERE id = %s", (session,))
                matched = cur.fetchone()
                return matched[0] if matched else {}
    except psycopg.Error as exc:
        raise HTTPException(503, "Conversation storage is temporarily unavailable.") from exc
    return {}


def chat(body):
    message = body.message.strip()
    if not message:
        raise HTTPException(422, "Enter a message first.")
    with LOCK:
        now = time.monotonic()
        for key, value in list(SESSIONS.items()):
            if now - value["seen"] > TTL_SECONDS:
                del SESSIONS[key]
        session = SESSIONS.get(body.session)
        if session is None:
            session = saved_session(body.session) if body.consent else {}
        messages = session.get("messages", [])
        state = graph.invoke(dict(text=message, preferred=body.language,
                                  previous=session.get("kind", ""), previous_query=session.get("query", ""),
                                  previous_lang=session.get("lang", "en")))
        reply = dict(text=state["reply"], language=state["lang"], kind=state["kind"], sources=state["sources"])
        new = dict(kind=state["kind"], query=state.get("query", ""), lang=state["lang"], seen=now,
                   messages=(messages + [dict(role="user", text=message), dict(role="assistant", **reply)])[-24:])
        if body.consent and DATABASE:
            saved_session(body.session, new)
        SESSIONS[body.session] = new
        if len(SESSIONS) > 500:
            del SESSIONS[next(iter(SESSIONS))]
    return reply


@app.get("/api/config")
def config():
    enabled = bool(os.getenv("OPENAI_API_KEY"))
    return {"cloudVoice": enabled, "save": bool(DATABASE), "crew": enabled and os.getenv("ENABLE_CREW") == "1",
            "ocr": bool(TESSERACT), "demo": DEMO}


@app.get("/api/schemes")
def schemes(lang: str = "en", query: str = ""):
    entries = retrieve(query[:400], "scheme") if query.strip() else [r for r in RECORDS if r["group"] == "scheme"]
    return [public(r, language(lang)) for r in entries]


@app.get("/api/emergency")
def emergency(lang: str = "en"):
    return [public(BY_ID[key], language(lang)) for key in ("erss", "nalsa")]


@app.post("/api/chat")
def chat_endpoint(body: Turn):
    return chat(body)


@app.websocket("/ws/chat")
async def socket(ws: WebSocket):
    origin = ws.headers.get("origin")
    if origin and origin not in ORIGINS:
        await ws.close(1008)
        return
    await ws.accept()
    try:
        while True:
            payload = await ws.receive_text()
            try:
                if len(payload) > 9000:
                    raise ValueError
                await ws.send_json(await asyncio.to_thread(chat, Turn.model_validate_json(payload)))
            except (ValueError, ValidationError):
                await ws.send_json({"error": "Enter a valid message of up to 2,000 characters."})
            except HTTPException as exc:
                await ws.send_json({"error": exc.detail})
    except WebSocketDisconnect:
        return


@app.get("/api/conversations/{session}")
def load(session: UUID):
    return saved_session(session).get("messages", [])


@app.post("/api/consent")
def consent(body: Consent):
    if not DATABASE:
        raise HTTPException(503, "Conversation storage is unavailable.")
    with LOCK:
        if body.enabled:
            state = SESSIONS.get(body.session)
            if state:
                saved_session(body.session, state)
        else:
            saved_session(body.session, remove=True)
    return {"enabled": body.enabled}


@app.delete("/api/conversations/{session}")
def erase(session: UUID):
    with LOCK:
        saved_session(session, remove=True)
        SESSIONS.pop(session, None)
    return {"deleted": True}


@app.post("/api/complaint")
def letter(form: Letter):
    values = {
        "name": form.name.strip() or "[ … ]", "employer": form.employer.strip() or "[ … ]",
        "place": form.place.strip() or "[ … ]", "period": form.period.strip() or "[ … ]",
        "details": form.details.strip() or "[ … ]",
        "contact": form.contact.strip() or "[ … ]", "date": datetime.now(ZoneInfo("Asia/Kolkata")).date().isoformat(),
    }
    subject = local("Request for payment of outstanding wages", "बकाया वेतन के भुगतान का अनुरोध", "బకాయి జీతం చెల్లించాలనే వినతి") if form.wage else local("Request to review a workplace concern", "कार्यस्थल की समस्या की जाँच का अनुरोध", "పనిస్థల సమస్యను పరిశీలించాలనే వినతి")
    request = local("Please review this matter and help secure any wages found to be due.", "कृपया मामले की जाँच करें और देय पाए गए वेतन का भुगतान कराने में सहायता करें।", "దయచేసి ఈ విషయాన్ని పరిశీలించి, రావాల్సిన జీతం చెల్లించేలా సహాయం చేయండి.") if form.wage else local("Please review the concern described above and tell me what action I can take.", "कृपया ऊपर बताई गई समस्या देखें और मुझे उचित कार्रवाई बताएँ।", "దయచేసి పై సమస్యను పరిశీలించి, నేను ఏ చర్య తీసుకోవాలో తెలియజేయండి.")
    lang = language(form.language)
    amount_due = form.amount.strip() or "[ … ]"
    amount = local("Amount reported due", "बताई गई बकाया राशि", "తెలిపిన బకాయి మొత్తం")[lang] + f": {amount_due}\n" if form.wage else ""
    templates = local(
        "To the Labour Officer,\nWorkplace jurisdiction: {place}\nDate: {date}\n\nSubject: {subject}\n\nDear Sir or Madam,\n\nMy name is {name}. I worked for {employer} at {place}.\nPeriod worked: {period}\n{amount}\nMy account of what happened:\n{details}\n\n{request}\n\nSincerely,\n{name}\nContact: {contact}",
        "सेवा में, श्रम अधिकारी\nकार्यस्थल का क्षेत्र: {place}\nदिनांक: {date}\n\nविषय: {subject}\n\nमहोदय/महोदया,\n\nमेरा नाम {name} है। मैंने {place} में {employer} के लिए काम किया।\nकार्य अवधि: {period}\n{amount}\nघटना का मेरा विवरण:\n{details}\n\n{request}\n\nसादर,\n{name}\nसंपर्क: {contact}",
        "కార్మిక అధికారికి,\nపనిస్థలం పరిధి: {place}\nతేదీ: {date}\n\nవిషయం: {subject}\n\nగౌరవనీయ అధికారికి,\n\nనా పేరు {name}. నేను {place}లో {employer} వద్ద పనిచేశాను.\nపని చేసిన కాలం: {period}\n{amount}\nజరిగిన విషయం నా మాటల్లో:\n{details}\n\n{request}\n\nభవదీయులు,\n{name}\nసంప్రదింపు: {contact}")
    return {"title": subject[lang], "text": templates[lang].format(**values, subject=subject[lang], request=request[lang], amount=amount)}


async def upload_bytes(item):
    try:
        raw = await item.read(MAX_UPLOAD + 1)
    finally:
        await item.close()
    if len(raw) > MAX_UPLOAD:
        raise HTTPException(413, "Use a file smaller than 8 MB.")
    if not raw:
        raise HTTPException(422, "This file is empty.")
    return raw


DOC_TOPICS = [
    (r"salary|wages?|pay|gross|deduction|net|₹|वेतन|कटौती|जमा|జీతం|కోత",
     local("Pay and deductions", "वेतन और कटौती", "జీతం, కోతలు"),
     local("Compare the amount shown here with what you agreed to and what you were paid.", "यह राशि तय वेतन और मिले भुगतान से मिलाएँ।", "ఇక్కడి మొత్తం, ఒప్పుకున్న జీతం, అందిన జీతంతో పోల్చండి.")),
    (r"hours?|shift|overtime|घंटे|पाली|గంటలు|ఓవర్‌టైమ్",
     local("Hours and shifts", "समय और पाली", "పని గంటలు, షిఫ్టులు"),
     local("Check what this line says about your working hours or overtime.", "इसमें काम के घंटे या ओवरटाइम के बारे में लिखी बात देखें।", "పని గంటలు లేదా ఓవర్‌టైమ్ గురించి ఈ పంక్తిలో ఏం ఉందో చూడండి.")),
    (r"deadline|due date|notice|submit|required|last date|नोटिस|अंतिम|నోటీసు|గడువు",
     local("Notices and deadlines", "नोटिस और अंतिम तारीखें", "నోటీసులు, గడువులు"),
     local("Check whether the document asks you to take action or gives a deadline.", "देखें कि कोई कार्रवाई या अंतिम तारीख दी गई है।", "ఏ చర్య తీసుకోవాలో లేదా గడువు ఇచ్చారో చూడండి.")),
]


def extract(raw, name):
    suffix = Path(name).suffix.lower()
    if suffix == ".pdf":
        try:
            pdf = PdfReader(io.BytesIO(raw))
            if pdf.is_encrypted:
                raise HTTPException(422, "Unlock the PDF before uploading it.")
            text = "\n".join(page.extract_text() or "" for page in pdf.pages[:15])
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(422, "This PDF could not be opened.") from exc
    elif suffix == ".txt":
        text = raw.decode("utf-8-sig", errors="replace")
    elif suffix in (".jpg", ".jpeg", ".png") and TESSERACT:
        try:
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp, "scan" + suffix)
                path.write_bytes(raw)
                result = subprocess.run([TESSERACT, str(path), "stdout", "-l", os.getenv("OCR_LANGUAGES", "eng+hin+tel")],
                                        capture_output=True, timeout=20, check=True)
                text = result.stdout.decode("utf-8", errors="replace")
        except (subprocess.SubprocessError, OSError) as exc:
            raise HTTPException(422, "Text recognition failed. Try a clearer photo or a text PDF.") from exc
    else:
        raise HTTPException(415, "Use a text PDF or UTF-8 text file. Photo OCR requires Tesseract.")
    if not text.strip():
        raise HTTPException(422, "No text was found. Try a text PDF or upload a page image when OCR is enabled.")
    return text[:24000]


@app.post("/api/document")
async def document(file: UploadFile = File(...), lang: str = "en", cloud: bool = False):
    text = await asyncio.to_thread(extract, await upload_bytes(file), file.filename or "")
    code = detect(text, lang)
    lines = [line.strip()[:350] for line in text.splitlines() if line.strip()]
    topics = []
    for pattern, label, guidance in DOC_TOPICS:
        matched = list(dict.fromkeys(line for line in lines if re.search(pattern, line, re.I)))[:3]
        if matched:
            topics.append(dict(title=label[code], guidance=guidance[code], lines=matched))
    overview = local("I pulled out lines about pay, hours or deadlines when I could find them. Compare them with the original document.", "जहाँ संभव था, वेतन, समय और अंतिम तारीख वाली पंक्तियाँ निकाली हैं। इन्हें मूल दस्तावेज़ से मिलाएँ।", "జీతం, పని గంటలు, గడువులకు సంబంధించిన పంక్తులు దొరికిన చోట చూపిస్తున్నాను. అసలు పత్రంతో పోల్చండి.")[code]
    cloud_failed = False
    if cloud and os.getenv("ENABLE_CREW") == "1" and os.getenv("OPENAI_API_KEY"):
        try:
            overview = await asyncio.wait_for(asyncio.to_thread(crew_explain, [line for item in topics for line in item["lines"]] or lines[:6], code), 30)
        except Exception:
            cloud_failed = True
    return {"language": code, "overview": overview, "topics": topics, "excerpt": "\n".join(lines[:12]), "cloudFailed": cloud_failed}


def provider():
    if not os.getenv("OPENAI_API_KEY"):
        raise HTTPException(503, "Cloud voice is not configured. Try browser voice or type your message.")
    from openai import AsyncOpenAI
    return AsyncOpenAI(timeout=22, max_retries=0)


@app.post("/api/transcribe")
async def transcribe(file: UploadFile = File(...), lang: str = "auto"):
    raw = await upload_bytes(file)
    try:
        async with provider() as client:
            options = {"language": lang} if lang in LANGS else {}
            result = await client.audio.transcriptions.create(model="whisper-1", file=(file.filename or "speech.webm", raw), **options)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(502, "Speech recognition failed. Try again or type your message.") from exc
    return {"text": result.text.strip()}


@app.post("/api/speak")
async def speech(body: Speech):
    try:
        async with provider() as client:
            result = await client.audio.speech.create(model="gpt-4o-mini-tts", voice="coral", input=body.text, response_format="mp3")
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(502, "Cloud audio is unavailable.") from exc
    return Response(result.content, media_type="audio/mpeg", headers={"Cache-Control": "no-store"})
