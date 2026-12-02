import base64
import io
import os
import shutil
import sys
import tempfile
import threading
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
MODEL_DIR = ROOT / "model"
sys.path.insert(0, str(ROOT))

from recommendation_engine import RecommendationEngine  # noqa: E402
from inference import TruthLensPredictor  # noqa: E402
from app.agent import SupportAgent  # noqa: E402
from app.limiter import analyze_limiter, chat_limiter  # noqa: E402
from app.output_guard import OutputGuard  # noqa: E402
from app.redaction import format_awareness, format_case, format_support  # noqa: E402

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png", "image/webp"}
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}
Image.MAX_IMAGE_PIXELS = 50_000_000  # guards against decompression bombs

app = FastAPI(
    title="Naya API",
    description="Backend API for Naya (نايا) — privacy-first support platform for women in Egypt.",
    version="1.1.0",
)

origins = [o.strip() for o in os.getenv(
    "ALLOWED_ORIGIN", "http://localhost:8080,http://localhost:5173,http://localhost:3000,http://127.0.0.1:8080"
).split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
)

engine: Optional[RecommendationEngine] = None
predictor: Optional[TruthLensPredictor] = None
output_guard: Optional[OutputGuard] = None
agent: Optional[SupportAgent] = None
_predict_lock = threading.Lock()  # Grad-CAM uses forward hooks on a shared model: one analysis at a time


@app.on_event("startup")
def startup_event():
    global engine, predictor, output_guard, agent
    if engine is None:
        engine = RecommendationEngine(DATA_DIR)  # fail loudly if the data is broken
    if predictor is None:
        try:
            predictor = TruthLensPredictor(MODEL_DIR)
        except Exception as e:  # the rest of the platform still works without the detector
            print(f"[startup] Detector unavailable: {type(e).__name__}: {e}", flush=True)
    if output_guard is None:
        output_guard = OutputGuard(engine)
    if agent is None:
        agent = SupportAgent(engine, output_guard)
    print("[startup] Naya API ready", flush=True)


def get_client_ip(request: Request) -> str:
    # X-Forwarded-For is only trusted behind our own reverse proxy (TRUST_PROXY=1), otherwise it can be spoofed.
    if os.getenv("TRUST_PROXY", "0") == "1":
        fwd = request.headers.get("X-Forwarded-For")
        if fwd:
            return fwd.split(",")[0].strip()
    return request.client.host if request.client else "127.0.0.1"


def _require_engine() -> RecommendationEngine:
    if not engine:
        raise HTTPException(503, "Recommendation engine not initialized.")
    return engine


def _resolve_or_400(category: str) -> str:
    eng = _require_engine()
    try:
        return eng.resolve_category(category)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid category '{category}'. Available categories are: {', '.join(eng.get_available_categories())}",
        )


@app.get("/health")
def health():
    return {
        "status": "ok",
        "engine_ready": engine is not None,
        "predictor_ready": predictor is not None,
        "agent_mode": "claude" if (agent and agent.api_key) else "local",
        "model_version": predictor.cfg.get("model_name", "EfficientNet-B0") if predictor else None,
    }


@app.get("/api/categories")
def get_categories():
    return _require_engine().get_available_categories()


@app.get("/api/recommendations")
def get_recommendations(category: str = ""):
    eng = _require_engine()
    if not category.strip():
        raise HTTPException(400, "Category cannot be empty. Available: " + ", ".join(eng.get_available_categories()))
    resolved = _resolve_or_400(category)
    raw = eng.recommend(resolved)
    return {
        "category": resolved,
        "awareness_resources": [format_awareness(r) for r in raw["awareness_resources"]],
        "similar_cases": [format_case(c) for c in raw["similar_cases"]],
        "support_organizations": [format_support(s) for s in raw["support_organizations"]],
    }


@app.get("/api/support")
def get_support_directory():
    return [format_support(r) for r in _require_engine().support_df.to_dict("records")]


@app.get("/api/cases")
def get_cases_directory(category: Optional[str] = None):
    eng = _require_engine()
    if category:
        records = eng.recommend_cases(_resolve_or_400(category)).to_dict("records")
    else:
        records = eng.cases_df.to_dict("records")
    return [format_case(c) for c in records]


@app.get("/api/awareness")
def get_awareness_directory(category: Optional[str] = None):
    eng = _require_engine()
    if category:
        records = eng.recommend_awareness(_resolve_or_400(category)).to_dict("records")
    else:
        records = eng.awareness_df.to_dict("records")
    return [format_awareness(a) for a in records]


VERDICT_TEXT = {
    "likely_fake": (
        "مؤشرات قوية على تلاعب في الوجه",
        "Strong signs of facial manipulation",
        "وجد الفحص مؤشرات قوية على تعديل في ملامح الوجه وفق بيانات تدريب النموذج. هذا فحص استرشادي وليس إثباتًا جنائيًا.",
        "The screening found strong signs of facial manipulation based on the model's training data. This is an advisory aid, not forensic proof.",
    ),
    "likely_real": (
        "لم تُرصد مؤشرات واضحة على تلاعب",
        "No clear signs of manipulation found",
        "لم يجد النموذج مؤشرات واضحة على تلاعب بالوجه. هذا لا يعني أن الموقف آمن ولا أن الصورة سليمة بالكامل؛ الابتزاز جريمة في كل الأحوال.",
        "The model found no clear signs of facial manipulation. This does not mean the situation is safe or the image is fully authentic; blackmail is a crime either way.",
    ),
    "no_face_detected": (
        "لم يتم رصد وجه واضح",
        "No clear face detected",
        "لم يتمكن النموذج من تحديد وجه واضح في الصورة، فلا يمكنه تقييمها. هذا لا يعني أن الصورة سليمة.",
        "The system could not find a clear face, so it cannot assess this image. This does not mean the image is authentic.",
    ),
    "inconclusive": (
        "نتيجة غير حاسمة",
        "Inconclusive result",
        "لم يستطع النموذج الترجيح بدقة كافية. يُنصح بمراجعة متخصص.",
        "The model could not decide with enough confidence. Expert review is recommended.",
    ),
}
DISCLAIMER = ("هذا الفحص استرشادي فقط ولا يُعد إثباتًا جنائيًا. لا يتم حفظ صورتك على الخادم. / "
              "This screening is advisory only and is not forensic proof. Your image is not stored on the server.")


def _run_analysis(image: Image.Image, temp_dir: str) -> Dict[str, Any]:
    with _predict_lock:
        return predictor.analyze(image, out_dir=temp_dir)


@app.post("/api/analyze")
async def analyze_image(request: Request, file: UploadFile = File(...), consent: bool = Form(...)):
    if not consent:
        raise HTTPException(
            400,
            "يجب الموافقة على شروط الاستخدام والخصوصية لإجراء الفحص الاسترشادي. / Consent is required to perform screening analysis.",
        )
    analyze_limiter.check(get_client_ip(request))

    if file.content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(415, "نوع الملف غير مدعوم. يرجى رفع صورة بصيغة JPG أو PNG أو WebP. / Unsupported image format. Please upload JPG, PNG, or WebP.")

    raw = await file.read(MAX_UPLOAD_BYTES + 1)  # never buffer more than the limit
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "حجم الصورة كبير جدًا. الحد الأقصى 10 ميجابايت. / Image must be 10 MB or smaller.")

    try:
        probe = Image.open(io.BytesIO(raw))
        fmt = probe.format
        probe.verify()
        image = Image.open(io.BytesIO(raw))
        image.load()
    except Image.DecompressionBombError:
        raise HTTPException(413, "أبعاد الصورة كبيرة جدًا. / Image dimensions are too large.")
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError):
        raise HTTPException(400, "الملف المرفوع ليس صورة صالحة أو تالف. / The uploaded file is not a valid image.")
    if fmt not in ALLOWED_FORMATS:  # real content must match, not just the declared type
        raise HTTPException(415, "صيغة الصورة غير مدعومة. / Unsupported image format.")
    del raw

    if not predictor:
        raise HTTPException(503, "Detector model is not available.")

    temp_dir = tempfile.mkdtemp(prefix="naya_analysis_")
    try:
        result = await run_in_threadpool(_run_analysis, image, temp_dir)
        for face in result.get("faces", []):
            files_data = {}
            for name, fname in (face.get("files") or {}).items():
                fpath = os.path.join(temp_dir, fname)
                if os.path.exists(fpath):
                    with open(fpath, "rb") as fh:
                        files_data[name] = "data:image/png;base64," + base64.b64encode(fh.read()).decode()
            face["files_data"] = files_data
            face.pop("files", None)
        result.pop("source_filename", None)

        t_ar, t_en, d_ar, d_en = VERDICT_TEXT.get(result.get("overall_verdict"), VERDICT_TEXT["inconclusive"])
        result.update({"verdict_title_ar": t_ar, "verdict_title_en": t_en,
                       "verdict_description_ar": d_ar, "verdict_description_en": d_en,
                       "disclaimer": DISCLAIMER})
        return JSONResponse(result, headers={"Cache-Control": "no-store"})
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)  # uploaded-image derivatives never persist


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)


class ChatPayload(BaseModel):
    messages: List[ChatMessage] = Field(min_length=1, max_length=40)
    detector_result: Optional[Dict[str, Any]] = None


@app.post("/api/agent/chat")
async def chat_with_agent(request: Request, payload: ChatPayload):
    chat_limiter.check(get_client_ip(request))
    if not agent:
        raise HTTPException(503, "Support agent is not available.")
    return StreamingResponse(
        agent.stream_chat([m.model_dump() for m in payload.messages], detector_result=payload.detector_result),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache, no-store", "Connection": "keep-alive", "X-Accel-Buffering": "no"},
    )
