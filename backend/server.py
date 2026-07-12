from dotenv import load_dotenv
from pathlib import Path
import os
ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

from fastapi import FastAPI, APIRouter, HTTPException, Request, Response, Depends, UploadFile, File, Form
from fastapi.responses import StreamingResponse, JSONResponse, FileResponse
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel, Field, EmailStr, constr
from typing import Optional, List
from datetime import datetime, timezone, timedelta
import bcrypt
import jwt as pyjwt
import uuid
import json
import logging
import asyncio
import re
import io
import aiofiles
from pypdf import PdfReader

UPLOAD_DIR = ROOT_DIR / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)
MAX_UPLOAD_MB = 15
ALLOWED_MIME = {
    "application/pdf",
    "image/jpeg", "image/jpg", "image/png", "image/webp", "image/gif",
    "text/plain",
}

# ------------------------------------------------------------------
# App & DB
# ------------------------------------------------------------------
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

app = FastAPI(title="PARIS Compliance AI")
api = APIRouter(prefix="/api")

JWT_SECRET = os.environ['JWT_SECRET']
JWT_ALGO = "HS256"

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("paris")

# ------------------------------------------------------------------
# Auth helpers
# ------------------------------------------------------------------
def hash_password(pw: str) -> str:
    return bcrypt.hashpw(pw.encode(), bcrypt.gensalt()).decode()

def verify_password(pw: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(pw.encode(), hashed.encode())
    except Exception:
        return False

def create_token(user_id: str, email: str, ttl_minutes: int = 60 * 24) -> str:
    payload = {
        "sub": user_id,
        "email": email,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=ttl_minutes),
        "type": "access",
    }
    return pyjwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGO)

async def get_current_user(request: Request) -> dict:
    token = request.cookies.get("access_token")
    if not token:
        auth = request.headers.get("Authorization", "")
        if auth.startswith("Bearer "):
            token = auth[7:]
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        payload = pyjwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGO])
    except pyjwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except pyjwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")
    user = await db.users.find_one({"id": payload["sub"]}, {"_id": 0, "password_hash": 0})
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return user

# ------------------------------------------------------------------
# Models
# ------------------------------------------------------------------
class RegisterIn(BaseModel):
    email: EmailStr
    password: str
    name: str
    role: str = "captain"  # fleet_manager, captain, compliance_officer

class LoginIn(BaseModel):
    email: EmailStr
    password: str

class ChatIn(BaseModel):
    message: str
    session_id: Optional[str] = None
    ship_id: Optional[str] = None

class ReportIn(BaseModel):
    ship_id: str
    inspection_type: str = "PSC"  # PSC, Flag, Class, Internal
    port: Optional[str] = None
    inspector: Optional[str] = None
    report_text: str

class ShipIn(BaseModel):
    name: str
    imo: str
    type: str
    flag: str
    lat: float
    lng: float
    status: str = "underway"

# ------------------------------------------------------------------
# Auth endpoints
# ------------------------------------------------------------------
def set_auth_cookie(response: Response, token: str):
    response.set_cookie(
        key="access_token",
        value=token,
        httponly=True,
        secure=False,
        samesite="lax",
        max_age=60 * 60 * 24,
        path="/",
    )

@api.post("/auth/register")
async def register(payload: RegisterIn, response: Response):
    email = payload.email.lower()
    if await db.users.find_one({"email": email}):
        raise HTTPException(status_code=400, detail="Email already registered")
    user_id = str(uuid.uuid4())
    doc = {
        "id": user_id,
        "email": email,
        "password_hash": hash_password(payload.password),
        "name": payload.name,
        "role": payload.role if payload.role in ("fleet_manager", "captain", "compliance_officer") else "captain",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.users.insert_one(doc)
    token = create_token(user_id, email)
    set_auth_cookie(response, token)
    return {"id": user_id, "email": email, "name": doc["name"], "role": doc["role"], "token": token}

@api.post("/auth/login")
async def login(payload: LoginIn, response: Response):
    email = payload.email.lower()
    user = await db.users.find_one({"email": email})
    if not user or not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    token = create_token(user["id"], email)
    set_auth_cookie(response, token)
    return {
        "id": user["id"], "email": email, "name": user["name"],
        "role": user["role"], "token": token,
    }

@api.post("/auth/logout")
async def logout(response: Response):
    response.delete_cookie("access_token", path="/")
    return {"ok": True}

@api.get("/auth/me")
async def me(user: dict = Depends(get_current_user)):
    return user

# --- Emergent Google OAuth ----------------------------------------
class GoogleSessionIn(BaseModel):
    session_id: constr(strip_whitespace=True, min_length=1)

@api.post("/auth/google/session")
async def google_session(payload: GoogleSessionIn, response: Response):
    """Exchange an Emergent Google Auth session_id for our own JWT.
    Creates the user on first sign-in, updates picture on subsequent sign-ins.
    """
    import httpx
    async with httpx.AsyncClient(timeout=15) as h:
        try:
            r = await h.get(
                "https://demobackend.emergentagent.com/auth/v1/env/oauth/session-data",
                headers={"X-Session-ID": payload.session_id},
            )
        except Exception as e:
            raise HTTPException(status_code=502, detail=f"Emergent auth unreachable: {e}")
    if r.status_code != 200:
        raise HTTPException(status_code=401, detail="Invalid or expired Google session")
    data = r.json()
    email = (data.get("email") or "").lower()
    name = data.get("name") or email.split("@")[0]
    picture = data.get("picture") or ""
    if not email:
        raise HTTPException(status_code=400, detail="Email missing from Google profile")

    user = await db.users.find_one({"email": email})
    if user is None:
        user_id = str(uuid.uuid4())
        user = {
            "id": user_id,
            "email": email,
            "password_hash": "",           # Google users can't log in with password
            "name": name,
            "role": "captain",              # default role for Google sign-ups
            "picture": picture,
            "auth_provider": "google",
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        await db.users.insert_one(user)
    else:
        # keep picture / name fresh
        update = {"picture": picture}
        if not user.get("name"):
            update["name"] = name
        if not user.get("auth_provider"):
            update["auth_provider"] = "google"
        await db.users.update_one({"id": user["id"]}, {"$set": update})
        user.update(update)

    token = create_token(user["id"], email)
    set_auth_cookie(response, token)
    return {
        "id": user["id"], "email": email, "name": user["name"],
        "role": user["role"], "picture": user.get("picture", ""),
        "token": token,
    }

# ------------------------------------------------------------------
# Ships
# ------------------------------------------------------------------
@api.get("/ships")
async def list_ships(user: dict = Depends(get_current_user)):
    ships = await db.ships.find({}, {"_id": 0}).to_list(500)
    # attach live risk from latest reports aggregation
    for s in ships:
        agg = await db.reports.find({"ship_id": s["id"]}, {"_id": 0}).sort("created_at", -1).to_list(50)
        if agg:
            s["risk_score"] = agg[0].get("risk_score", 0)
            s["open_deficiencies"] = sum(len(r.get("deficiencies", [])) for r in agg if not r.get("closed"))
            s["last_inspection"] = agg[0].get("created_at")
        else:
            s.setdefault("risk_score", 0)
            s.setdefault("open_deficiencies", 0)
            s.setdefault("last_inspection", None)
    return ships

@api.get("/ships/{ship_id}")
async def get_ship(ship_id: str, user: dict = Depends(get_current_user)):
    ship = await db.ships.find_one({"id": ship_id}, {"_id": 0})
    if not ship:
        raise HTTPException(status_code=404, detail="Ship not found")
    reports = await db.reports.find({"ship_id": ship_id}, {"_id": 0}).sort("created_at", -1).to_list(100)
    ship["reports"] = reports
    ship["risk_score"] = reports[0]["risk_score"] if reports else 0
    return ship

@api.post("/ships")
async def create_ship(payload: ShipIn, user: dict = Depends(get_current_user)):
    if user["role"] != "fleet_manager":
        raise HTTPException(status_code=403, detail="Only fleet_manager can add ships")
    doc = payload.model_dump()
    doc["id"] = str(uuid.uuid4())
    doc["created_at"] = datetime.now(timezone.utc).isoformat()
    doc["risk_score"] = 0
    doc["open_deficiencies"] = 0
    await db.ships.insert_one(doc)
    doc.pop("_id", None)
    return doc

# ------------------------------------------------------------------
# File Storage
# ------------------------------------------------------------------
async def save_upload(f: UploadFile, owner_id: str, purpose: str, meta: Optional[dict] = None) -> dict:
    """Save an UploadFile to disk and register in db.files. Returns the file doc."""
    contents = await f.read()
    size = len(contents)
    if size == 0:
        raise HTTPException(status_code=400, detail="Empty file")
    if size > MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"File exceeds {MAX_UPLOAD_MB} MB")
    mime = (f.content_type or "application/octet-stream").lower()
    if mime not in ALLOWED_MIME:
        raise HTTPException(status_code=415, detail=f"Unsupported file type: {mime}")

    file_id = str(uuid.uuid4())
    ext = Path(f.filename or "").suffix.lower() or {
        "application/pdf": ".pdf", "image/jpeg": ".jpg", "image/png": ".png",
        "image/webp": ".webp", "image/gif": ".gif", "text/plain": ".txt",
    }.get(mime, "")
    stored_name = f"{file_id}{ext}"
    path = UPLOAD_DIR / stored_name
    async with aiofiles.open(path, "wb") as out:
        await out.write(contents)

    doc = {
        "id": file_id,
        "filename": f.filename or stored_name,
        "stored_name": stored_name,
        "mime": mime,
        "size": size,
        "purpose": purpose,   # report_pdf | ship_photo | deficiency_evidence | certificate | other
        "owner_id": owner_id,
        "url": f"/api/files/{file_id}",
        "meta": meta or {},
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.files.insert_one(doc)
    doc.pop("_id", None)
    return doc

@api.post("/files/upload")
async def upload_file(
    file: UploadFile = File(...),
    purpose: str = Form("other"),
    user: dict = Depends(get_current_user),
):
    return await save_upload(file, user["id"], purpose)

@api.get("/files/{file_id}")
async def serve_file(file_id: str):
    doc = await db.files.find_one({"id": file_id}, {"_id": 0})
    if not doc:
        raise HTTPException(status_code=404, detail="File not found")
    path = UPLOAD_DIR / doc["stored_name"]
    if not path.exists():
        raise HTTPException(status_code=404, detail="File missing on disk")
    return FileResponse(str(path), media_type=doc["mime"], filename=doc["filename"])

@api.get("/files")
async def list_files(user: dict = Depends(get_current_user), purpose: Optional[str] = None):
    q: dict = {}
    if purpose:
        q["purpose"] = purpose
    return await db.files.find(q, {"_id": 0}).sort("created_at", -1).to_list(200)

@api.delete("/files/{file_id}")
async def delete_file(file_id: str, user: dict = Depends(get_current_user)):
    doc = await db.files.find_one({"id": file_id})
    if not doc:
        raise HTTPException(status_code=404, detail="File not found")
    if doc.get("owner_id") != user["id"] and user["role"] != "fleet_manager":
        raise HTTPException(status_code=403, detail="Not authorised to delete")
    try:
        (UPLOAD_DIR / doc["stored_name"]).unlink(missing_ok=True)
    except Exception:
        pass
    await db.files.delete_one({"id": file_id})
    return {"ok": True}

def extract_pdf_text(data: bytes) -> str:
    reader = PdfReader(io.BytesIO(data))
    parts = []
    for page in reader.pages:
        try:
            parts.append(page.extract_text() or "")
        except Exception:
            continue
    return "\n".join(parts).strip()

@api.post("/reports/analyze-pdf")
async def analyze_pdf(
    file: UploadFile = File(...),
    ship_id: str = Form(...),
    inspection_type: str = Form("PSC"),
    port: str = Form(""),
    inspector: str = Form(""),
    user: dict = Depends(get_current_user),
):
    if (file.content_type or "").lower() not in ("application/pdf", "text/plain"):
        raise HTTPException(status_code=415, detail="Only PDF or plain text accepted")
    contents = await file.read()
    if len(contents) > MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"File exceeds {MAX_UPLOAD_MB} MB")

    if file.content_type == "application/pdf":
        try:
            text = extract_pdf_text(contents)
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Could not read PDF: {e}")
    else:
        text = contents.decode("utf-8", errors="ignore")

    if len(text.strip()) < 20:
        raise HTTPException(status_code=400, detail="Could not extract meaningful text from the file")

    ship = await db.ships.find_one({"id": ship_id}, {"_id": 0})
    if not ship:
        raise HTTPException(status_code=404, detail="Ship not found")

    # Save the file
    # rewrap contents into a fresh UploadFile-like save
    file_id = str(uuid.uuid4())
    ext = ".pdf" if file.content_type == "application/pdf" else ".txt"
    stored_name = f"{file_id}{ext}"
    async with aiofiles.open(UPLOAD_DIR / stored_name, "wb") as out:
        await out.write(contents)
    file_doc = {
        "id": file_id, "filename": file.filename or stored_name,
        "stored_name": stored_name, "mime": file.content_type,
        "size": len(contents), "purpose": "report_pdf", "owner_id": user["id"],
        "url": f"/api/files/{file_id}", "meta": {"ship_id": ship_id},
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.files.insert_one(file_doc)

    # AI analyze
    try:
        analysis = await analyze_report_with_ai(text[:15000], ship["name"], inspection_type)
    except Exception as e:
        logger.exception("PDF AI analysis failed")
        raise HTTPException(status_code=502, detail=f"AI analysis failed: {e}")

    doc = {
        "id": str(uuid.uuid4()),
        "ship_id": ship_id,
        "ship_name": ship["name"],
        "inspection_type": inspection_type,
        "port": port or None,
        "inspector": inspector or None,
        "report_text": text[:8000],
        "source_file_id": file_id,
        "source_file_url": f"/api/files/{file_id}",
        "source_filename": file.filename,
        "summary": analysis.get("summary", ""),
        "risk_score": analysis.get("risk_score", 0),
        "risk_level": analysis.get("risk_level", "LOW"),
        "detention_risk": bool(analysis.get("detention_risk", False)),
        "deficiencies": analysis.get("deficiencies", []),
        "recommendations": analysis.get("recommendations", []),
        "closed": False,
        "created_by": user["id"],
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.reports.insert_one(doc)
    doc.pop("_id", None)
    return doc

# Ship photo + certificates ----------------------------------------
@api.post("/ships/{ship_id}/photo")
async def set_ship_photo(
    ship_id: str, file: UploadFile = File(...),
    user: dict = Depends(get_current_user),
):
    ship = await db.ships.find_one({"id": ship_id}, {"_id": 0})
    if not ship:
        raise HTTPException(status_code=404, detail="Ship not found")
    saved = await save_upload(file, user["id"], "ship_photo", {"ship_id": ship_id})
    await db.ships.update_one({"id": ship_id}, {"$set": {"photo_url": saved["url"], "photo_file_id": saved["id"]}})
    return {"ok": True, "photo_url": saved["url"], "file": saved}

@api.post("/ships/{ship_id}/certificates")
async def add_certificate(
    ship_id: str, file: UploadFile = File(...),
    name: str = Form(...),
    user: dict = Depends(get_current_user),
):
    ship = await db.ships.find_one({"id": ship_id}, {"_id": 0})
    if not ship:
        raise HTTPException(status_code=404, detail="Ship not found")
    saved = await save_upload(file, user["id"], "certificate",
                              {"ship_id": ship_id, "name": name})
    cert = {"id": saved["id"], "name": name, "url": saved["url"],
            "filename": saved["filename"], "size": saved["size"],
            "uploaded_at": saved["created_at"]}
    await db.ships.update_one({"id": ship_id}, {"$push": {"certificates": cert}})
    return cert

@api.delete("/ships/{ship_id}/certificates/{cert_id}")
async def remove_certificate(ship_id: str, cert_id: str, user: dict = Depends(get_current_user)):
    await db.ships.update_one({"id": ship_id}, {"$pull": {"certificates": {"id": cert_id}}})
    try:
        f = await db.files.find_one({"id": cert_id})
        if f:
            (UPLOAD_DIR / f["stored_name"]).unlink(missing_ok=True)
            await db.files.delete_one({"id": cert_id})
    except Exception:
        pass
    return {"ok": True}

# Deficiency evidence photo ----------------------------------------
@api.post("/reports/{report_id}/deficiencies/{def_index}/evidence")
async def attach_evidence(
    report_id: str, def_index: int, file: UploadFile = File(...),
    user: dict = Depends(get_current_user),
):
    report = await db.reports.find_one({"id": report_id}, {"_id": 0})
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    defs = report.get("deficiencies", [])
    if def_index < 0 or def_index >= len(defs):
        raise HTTPException(status_code=400, detail="Invalid deficiency index")
    saved = await save_upload(file, user["id"], "deficiency_evidence",
                              {"report_id": report_id, "def_index": def_index})
    ev = {"id": saved["id"], "url": saved["url"], "filename": saved["filename"],
          "mime": saved["mime"], "uploaded_at": saved["created_at"]}
    defs[def_index].setdefault("evidence", []).append(ev)
    await db.reports.update_one({"id": report_id}, {"$set": {"deficiencies": defs}})
    return ev

# ------------------------------------------------------------------
# LLM: Analyze report → structured deficiencies
# ------------------------------------------------------------------
async def analyze_report_with_ai(report_text: str, ship_name: str, inspection_type: str) -> dict:
    from emergentintegrations.llm.chat import LlmChat, UserMessage

    system = (
        "You are a senior maritime compliance officer specialising in SOLAS, MARPOL, ISM, ISPS and "
        "Port State Control (Tokyo & Paris MoU) inspections. Given a raw inspection report, extract "
        "deficiencies as strict JSON. Respond ONLY with valid JSON, no prose, no code fences."
    )
    schema_hint = {
        "summary": "one-paragraph executive summary",
        "risk_score": "integer 0-100 (higher = worse)",
        "risk_level": "LOW | MEDIUM | HIGH | CRITICAL",
        "detention_risk": "boolean",
        "deficiencies": [
            {
                "code": "e.g. 01220 (PSC deficiency code) or N/A",
                "category": "Fire Safety | Life Saving | Navigation | Pollution Prevention | Structural | Crew Certification | ISM | ISPS | Cargo Operations | Other",
                "description": "what was found",
                "severity": "HIGH | MEDIUM | LOW",
                "regulation": "e.g. SOLAS Ch.II-2 Reg.10 or MARPOL Annex I",
                "corrective_action": "concrete step to rectify",
                "deadline_days": "integer suggested days to close",
            }
        ],
        "recommendations": ["actionable next steps for master/company"],
    }
    prompt = (
        f"Ship: {ship_name}\nInspection type: {inspection_type}\n\n"
        f"REPORT TEXT:\n{report_text}\n\n"
        f"Return JSON with this shape (strict):\n{json.dumps(schema_hint)}\n\n"
        "If input is scarce, still infer 2-5 plausible deficiencies typical of the inspection type."
    )
    chat = LlmChat(
        api_key=os.environ['EMERGENT_LLM_KEY'],
        session_id=f"analyze-{uuid.uuid4()}",
        system_message=system,
    ).with_model("anthropic", "claude-sonnet-4-6")

    resp = await chat.send_message(UserMessage(text=prompt))
    text = resp if isinstance(resp, str) else str(resp)
    # strip fences if any
    text = re.sub(r"^```(?:json)?", "", text.strip())
    text = re.sub(r"```$", "", text.strip())
    try:
        data = json.loads(text)
    except Exception:
        # try to extract JSON object substring
        m = re.search(r"\{.*\}", text, re.S)
        if not m:
            raise HTTPException(status_code=502, detail="AI response was not JSON")
        data = json.loads(m.group(0))
    # normalise
    data.setdefault("deficiencies", [])
    data.setdefault("recommendations", [])
    data["risk_score"] = int(data.get("risk_score", 0) or 0)
    return data

# ------------------------------------------------------------------
# Reports
# ------------------------------------------------------------------
@api.post("/reports/analyze")
async def analyze_and_save(payload: ReportIn, user: dict = Depends(get_current_user)):
    ship = await db.ships.find_one({"id": payload.ship_id}, {"_id": 0})
    if not ship:
        raise HTTPException(status_code=404, detail="Ship not found")
    try:
        analysis = await analyze_report_with_ai(
            payload.report_text, ship["name"], payload.inspection_type
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("AI analysis failed")
        raise HTTPException(status_code=502, detail=f"AI analysis failed: {e}")

    doc = {
        "id": str(uuid.uuid4()),
        "ship_id": payload.ship_id,
        "ship_name": ship["name"],
        "inspection_type": payload.inspection_type,
        "port": payload.port,
        "inspector": payload.inspector,
        "report_text": payload.report_text,
        "summary": analysis.get("summary", ""),
        "risk_score": analysis.get("risk_score", 0),
        "risk_level": analysis.get("risk_level", "LOW"),
        "detention_risk": bool(analysis.get("detention_risk", False)),
        "deficiencies": analysis.get("deficiencies", []),
        "recommendations": analysis.get("recommendations", []),
        "closed": False,
        "created_by": user["id"],
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.reports.insert_one(doc)
    doc.pop("_id", None)
    return doc

@api.get("/reports")
async def list_reports(user: dict = Depends(get_current_user), ship_id: Optional[str] = None):
    q = {"ship_id": ship_id} if ship_id else {}
    return await db.reports.find(q, {"_id": 0}).sort("created_at", -1).to_list(200)

@api.get("/reports/{report_id}")
async def get_report(report_id: str, user: dict = Depends(get_current_user)):
    r = await db.reports.find_one({"id": report_id}, {"_id": 0})
    if not r:
        raise HTTPException(status_code=404, detail="Report not found")
    return r

# ------------------------------------------------------------------
# Analytics
# ------------------------------------------------------------------
@api.get("/analytics")
async def analytics(user: dict = Depends(get_current_user)):
    ships = await db.ships.count_documents({})
    reports = await db.reports.find({}, {"_id": 0}).to_list(1000)
    total_reports = len(reports)
    total_defs = sum(len(r.get("deficiencies", [])) for r in reports)
    critical = sum(1 for r in reports if r.get("risk_level") == "CRITICAL")
    detentions = sum(1 for r in reports if r.get("detention_risk"))
    # category breakdown
    cat: dict = {}
    sev: dict = {"HIGH": 0, "MEDIUM": 0, "LOW": 0}
    port_counter: dict = {}
    for r in reports:
        for d in r.get("deficiencies", []):
            c = d.get("category", "Other")
            cat[c] = cat.get(c, 0) + 1
            s = d.get("severity", "LOW")
            sev[s] = sev.get(s, 0) + 1
        if r.get("port"):
            port_counter[r["port"]] = port_counter.get(r["port"], 0) + 1
    # trend: risk score over time by month
    trend: dict = {}
    for r in reports:
        try:
            mkey = r["created_at"][:7]
        except Exception:
            continue
        trend.setdefault(mkey, []).append(r.get("risk_score", 0))
    trend_series = sorted(
        [{"month": k, "avg_risk": round(sum(v) / len(v), 1)} for k, v in trend.items()],
        key=lambda x: x["month"],
    )
    return {
        "total_ships": ships,
        "total_reports": total_reports,
        "total_deficiencies": total_defs,
        "critical_reports": critical,
        "detention_risk_count": detentions,
        "categories": [{"name": k, "count": v} for k, v in sorted(cat.items(), key=lambda x: -x[1])],
        "severity": [{"name": k, "count": v} for k, v in sev.items()],
        "top_ports": sorted(
            [{"port": k, "inspections": v} for k, v in port_counter.items()],
            key=lambda x: -x["inspections"],
        )[:6],
        "risk_trend": trend_series,
    }

# ------------------------------------------------------------------
# Chat assistant
# ------------------------------------------------------------------
CHAT_SYSTEM = (
    "You are PARIS AI, an expert maritime compliance assistant for Fleet Management Ltd. "
    "You know SOLAS, MARPOL, ISM Code, ISPS, MLC 2006, Paris MoU, Tokyo MoU, USCG PSC, "
    "and Class rules (DNV, LR, ABS, BV). You help fleet managers, captains and compliance "
    "officers with practical, actionable answers. Cite the specific regulation (chapter/regulation) "
    "when relevant. Keep responses concise, structured, and professional. Use short bullet lists "
    "over long paragraphs. Never invent regulations you are unsure of."
)

@api.post("/chat")
async def chat_send(payload: ChatIn, user: dict = Depends(get_current_user)):
    from emergentintegrations.llm.chat import LlmChat, UserMessage

    session_id = payload.session_id or str(uuid.uuid4())
    # load history from DB
    prev = await db.chat_messages.find(
        {"session_id": session_id, "user_id": user["id"]}, {"_id": 0}
    ).sort("created_at", 1).to_list(200)

    ship_context = ""
    if payload.ship_id:
        ship = await db.ships.find_one({"id": payload.ship_id}, {"_id": 0})
        if ship:
            reports = await db.reports.find({"ship_id": payload.ship_id}, {"_id": 0}).sort("created_at", -1).to_list(5)
            ship_context = f"\n\nCONTEXT — Ship: {ship['name']} (IMO {ship['imo']}, flag {ship['flag']}). "
            if reports:
                ship_context += f"Latest risk: {reports[0].get('risk_score')} ({reports[0].get('risk_level')}). "
                open_defs = []
                for r in reports:
                    for d in r.get("deficiencies", [])[:5]:
                        open_defs.append(f"- {d.get('category')}: {d.get('description')}")
                if open_defs:
                    ship_context += "Recent deficiencies:\n" + "\n".join(open_defs[:8])

    chat = LlmChat(
        api_key=os.environ['EMERGENT_LLM_KEY'],
        session_id=session_id,
        system_message=CHAT_SYSTEM + ship_context,
    ).with_model("anthropic", "claude-sonnet-4-6")

    # rehydrate history by replaying prior user messages (LlmChat manages its own history in-memory).
    # For simplicity we send a synthesised context of last exchanges in the user prompt.
    hist_context = ""
    if prev:
        last_pairs = prev[-6:]
        hist_context = "\n\nPRIOR CONVERSATION:\n" + "\n".join(
            f"{m['role'].upper()}: {m['content']}" for m in last_pairs
        )

    prompt = payload.message + hist_context
    resp = await chat.send_message(UserMessage(text=prompt))
    answer = resp if isinstance(resp, str) else str(resp)

    now = datetime.now(timezone.utc).isoformat()
    await db.chat_messages.insert_one({
        "session_id": session_id, "user_id": user["id"], "role": "user",
        "content": payload.message, "created_at": now,
    })
    await db.chat_messages.insert_one({
        "session_id": session_id, "user_id": user["id"], "role": "assistant",
        "content": answer, "created_at": now,
    })
    return {"session_id": session_id, "answer": answer}

@api.get("/chat/history")
async def chat_history(session_id: str, user: dict = Depends(get_current_user)):
    msgs = await db.chat_messages.find(
        {"session_id": session_id, "user_id": user["id"]}, {"_id": 0}
    ).sort("created_at", 1).to_list(500)
    return msgs

@api.get("/chat/sessions")
async def chat_sessions(user: dict = Depends(get_current_user)):
    pipeline = [
        {"$match": {"user_id": user["id"]}},
        {"$sort": {"created_at": -1}},
        {"$group": {
            "_id": "$session_id",
            "last_at": {"$first": "$created_at"},
            "last_msg": {"$first": "$content"},
        }},
        {"$sort": {"last_at": -1}},
        {"$limit": 20},
    ]
    out = []
    async for row in db.chat_messages.aggregate(pipeline):
        out.append({"session_id": row["_id"], "last_at": row["last_at"], "last_msg": row["last_msg"][:80]})
    return out

# ------------------------------------------------------------------
# Seeding
# ------------------------------------------------------------------
SAMPLE_SHIPS = [
    {"name": "MV Marine Horizon",  "imo": "9812345", "type": "Container", "flag": "Panama",  "lat": 1.29, "lng": 103.85, "status": "in-port"},
    {"name": "MV Ocean Voyager",   "imo": "9723451", "type": "Bulk Carrier", "flag": "Hong Kong", "lat": 22.32, "lng": 114.17, "status": "underway"},
    {"name": "MV Northern Star",   "imo": "9634567", "type": "Tanker", "flag": "Marshall Is.", "lat": 25.28, "lng": 55.31, "status": "anchor"},
    {"name": "MV Andaman Pride",   "imo": "9545678", "type": "Container", "flag": "Liberia", "lat": 18.94, "lng": 72.83, "status": "underway"},
    {"name": "MV Baltic Wave",     "imo": "9456789", "type": "Ro-Ro", "flag": "Cyprus", "lat": 59.33, "lng": 18.07, "status": "in-port"},
    {"name": "MV Pacific Endeavour","imo": "9367891", "type": "LNG Carrier", "flag": "Bahamas", "lat": 35.68, "lng": 139.65, "status": "underway"},
    {"name": "MV Cape Argos",      "imo": "9278910", "type": "Bulk Carrier", "flag": "Greece", "lat": -33.92, "lng": 18.42, "status": "in-port"},
    {"name": "MV Suez Sentinel",   "imo": "9189234", "type": "Container", "flag": "Panama", "lat": 30.04, "lng": 32.55, "status": "transit"},
]

SAMPLE_REPORT_1 = """PORT STATE CONTROL INSPECTION - PARIS MOU
Vessel: MV Marine Horizon | Port: Singapore | Inspector: L. Tan (MPA)
Findings:
1. Fire dampers in engine room ventilation not maintained - two dampers stuck open.
2. Emergency escape breathing devices (EEBD) - 3 units expired.
3. Oil record book part I - entries not up to date for last 8 days.
4. Life raft hydrostatic release unit - service due date exceeded by 45 days.
5. Nautical publications: BA chart 2 weeks out of correction cycle.
General condition of ship: fair. No detainable items noted at this stage but immediate rectification required for items 1, 2, 4."""

SAMPLE_REPORT_2 = """USCG PSC BOARDING REPORT
Vessel: MV Pacific Endeavour | Port: Tokyo Bay | Inspector: LT J. Ramirez, USCG
Deficiencies:
- ISM: Master's review of SMS not completed within 12 months (last review 14 months ago).
- MARPOL Annex VI: Bunker delivery notes for the last two calls not retained on board.
- SOLAS Ch V: ECDIS software not updated to latest IHO S-63 edition.
- Lifeboat davit brake - excessive wear on brake lining, load test not documented.
- Crew familiarisation: 2 new joiners lack documented familiarisation with LSA/FFA equipment.
Detention considered but lifted after rectification of lifeboat davit brake."""

SAMPLE_ANALYSIS_1 = {
    "summary": "Vessel presents 5 deficiencies of moderate severity. Critical issues around fire safety and LSA maintenance require immediate rectification. No detention issued at present but risk of follow-up escalation is elevated.",
    "risk_score": 58,
    "risk_level": "HIGH",
    "detention_risk": False,
    "deficiencies": [
        {"code": "07110", "category": "Fire Safety", "description": "Two fire dampers in engine room ventilation stuck open, not maintained.", "severity": "HIGH", "regulation": "SOLAS Ch.II-2 Reg.9", "corrective_action": "Overhaul both dampers, verify free operation, log in PMS.", "deadline_days": 7},
        {"code": "09225", "category": "Life Saving", "description": "3x Emergency Escape Breathing Devices expired.", "severity": "HIGH", "regulation": "SOLAS Ch.II-2 Reg.13", "corrective_action": "Replace EEBDs before departure, update LSA inventory.", "deadline_days": 3},
        {"code": "01220", "category": "Pollution Prevention", "description": "Oil Record Book Part I entries missing for last 8 days.", "severity": "MEDIUM", "regulation": "MARPOL Annex I Reg.17", "corrective_action": "Reconstruct entries from ER logs, counter-sign by Master.", "deadline_days": 2},
        {"code": "11101", "category": "Life Saving", "description": "Life raft HRU service overdue by 45 days.", "severity": "HIGH", "regulation": "SOLAS Ch.III Reg.20", "corrective_action": "Landing / servicing at next port, obtain fresh certificate.", "deadline_days": 5},
        {"code": "10111", "category": "Navigation", "description": "BA nautical chart 2 weeks behind correction cycle.", "severity": "LOW", "regulation": "SOLAS Ch.V Reg.27", "corrective_action": "Apply pending NM corrections, record in chart correction log.", "deadline_days": 1},
    ],
    "recommendations": [
        "Conduct fleet-wide LSA/FFA audit within 30 days.",
        "Reinforce Master's oversight of statutory record books.",
        "Schedule internal ISM review before next PSC-heavy port call.",
    ],
}
SAMPLE_ANALYSIS_2 = {
    "summary": "USCG PSC boarding surfaced ISM, MARPOL Annex VI and LSA deficiencies. Lifeboat davit brake initially flagged as detention item, rectified on-spot. Overall risk trending high.",
    "risk_score": 72,
    "risk_level": "CRITICAL",
    "detention_risk": True,
    "deficiencies": [
        {"code": "15150", "category": "ISM", "description": "Master's review of SMS overdue (14 months vs 12 month interval).", "severity": "HIGH", "regulation": "ISM Code Sec.12.2", "corrective_action": "Master to complete SMS review; forward to DPA within 7 days.", "deadline_days": 7},
        {"code": "01340", "category": "Pollution Prevention", "description": "Bunker Delivery Notes for last two bunkering operations missing.", "severity": "MEDIUM", "regulation": "MARPOL Annex VI Reg.18", "corrective_action": "Request duplicates from bunker suppliers; retain 3 years on board.", "deadline_days": 14},
        {"code": "10116", "category": "Navigation", "description": "ECDIS not updated to latest IHO S-63 edition.", "severity": "MEDIUM", "regulation": "SOLAS Ch.V Reg.19", "corrective_action": "Load latest IHO S-63 update at next port; document in ECDIS log.", "deadline_days": 5},
        {"code": "09110", "category": "Life Saving", "description": "Lifeboat davit brake lining worn; load test not documented.", "severity": "HIGH", "regulation": "SOLAS Ch.III Reg.20", "corrective_action": "Replace lining, perform full load test, record in PMS.", "deadline_days": 2},
        {"code": "01102", "category": "Crew Certification", "description": "Two new joiners lack documented LSA/FFA familiarisation.", "severity": "MEDIUM", "regulation": "STCW Reg.I/14", "corrective_action": "Complete familiarisation and drill; log in training matrix.", "deadline_days": 3},
    ],
    "recommendations": [
        "Trigger internal audit before next USCG port call.",
        "Update fleet standing order for SMS annual review timing.",
        "Add ECDIS update to weekly PMS checklist.",
    ],
}

async def seed():
    # indexes
    await db.users.create_index("email", unique=True)
    await db.ships.create_index("id", unique=True)
    await db.reports.create_index("ship_id")
    await db.chat_messages.create_index([("session_id", 1), ("created_at", 1)])

    # admin + demo user
    for email_key, pw_key, name, role in [
        ("ADMIN_EMAIL", "ADMIN_PASSWORD", "Fleet Manager", "fleet_manager"),
        ("DEMO_EMAIL", "DEMO_PASSWORD", "Captain Kapoor", "captain"),
    ]:
        email = os.environ.get(email_key, "").lower()
        pw = os.environ.get(pw_key, "")
        if not email:
            continue
        existing = await db.users.find_one({"email": email})
        if existing is None:
            await db.users.insert_one({
                "id": str(uuid.uuid4()),
                "email": email,
                "password_hash": hash_password(pw),
                "name": name,
                "role": role,
                "created_at": datetime.now(timezone.utc).isoformat(),
            })
        elif not verify_password(pw, existing.get("password_hash", "")):
            await db.users.update_one({"email": email},
                                      {"$set": {"password_hash": hash_password(pw)}})

    # ships
    if await db.ships.count_documents({}) == 0:
        for s in SAMPLE_SHIPS:
            doc = {**s, "id": str(uuid.uuid4()), "created_at": datetime.now(timezone.utc).isoformat()}
            await db.ships.insert_one(doc)

    # seed reports if none — use static fallback (LLM budget may be 0)
    if await db.reports.count_documents({}) == 0:
        ships = await db.ships.find({}, {"_id": 0}).to_list(20)
        ship1 = next((s for s in ships if s["name"] == "MV Marine Horizon"), ships[0] if ships else None)
        ship2 = next((s for s in ships if s["name"] == "MV Pacific Endeavour"), ships[1] if len(ships) > 1 else None)
        pairs = []
        if ship1: pairs.append((ship1, SAMPLE_REPORT_1, "Singapore", "L. Tan (MPA)", SAMPLE_ANALYSIS_1))
        if ship2: pairs.append((ship2, SAMPLE_REPORT_2, "Tokyo Bay", "LT J. Ramirez (USCG)", SAMPLE_ANALYSIS_2))
        for ship, text, port, insp, a in pairs:
            doc = {
                "id": str(uuid.uuid4()),
                "ship_id": ship["id"],
                "ship_name": ship["name"],
                "inspection_type": "PSC",
                "port": port,
                "inspector": insp,
                "report_text": text,
                "summary": a["summary"],
                "risk_score": a["risk_score"],
                "risk_level": a["risk_level"],
                "detention_risk": a["detention_risk"],
                "deficiencies": a["deficiencies"],
                "recommendations": a["recommendations"],
                "closed": False,
                "created_by": "seed",
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
            await db.reports.insert_one(doc)

@app.on_event("startup")
async def on_startup():
    try:
        await seed()
    except Exception as e:
        logger.exception(f"seed error: {e}")

@app.on_event("shutdown")
async def on_shutdown():
    client.close()

# ------------------------------------------------------------------
# Health
# ------------------------------------------------------------------
@api.get("/")
async def root():
    return {"service": "paris-compliance-ai", "status": "ok"}

# mount
app.include_router(api)
app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)
