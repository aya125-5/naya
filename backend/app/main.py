from pathlib import Path
import io, os, tempfile
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from PIL import Image, UnidentifiedImageError
from recommendation_engine import RecommendationEngine
from inference import TruthLensPredictor

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/"data"
MODEL=ROOT/"model"
import sys
sys.path.insert(0,str(ROOT))
app=FastAPI(title="Naya API", version="0.1.0")
origin=os.getenv("ALLOWED_ORIGIN","http://localhost:5173")
app.add_middleware(CORSMiddleware, allow_origins=[origin], allow_methods=["GET","POST"], allow_headers=["Content-Type"])
engine=None
predictor=None
@app.on_event("startup")
def startup():
    global engine,predictor
    engine=RecommendationEngine(DATA)
    predictor=TruthLensPredictor(MODEL)
@app.get("/health")
def health(): return {"status":"ok"}
@app.get("/api/categories")
def categories(): return engine.get_available_categories()
@app.get("/api/recommendations")
def recommendations(category:str):
    try:
        return {"category":engine.resolve_category(category),"awareness_resources":engine.recommend_awareness(category).to_dict("records"),"similar_cases":engine.recommend_cases(category).to_dict("records"),"support_organizations":engine.recommend_support(category).to_dict("records")}
    except ValueError as e: raise HTTPException(400,str(e))
@app.get("/api/support")
def support(): return engine.support_df.to_dict("records")
@app.get("/api/cases")
def cases(): return engine.cases_df.to_dict("records")
@app.get("/api/awareness")
def awareness(): return engine.awareness_df.to_dict("records")
@app.post("/api/analyze")
async def analyze(file:UploadFile=File(...)):
    if file.content_type not in {"image/jpeg","image/png","image/webp"}: raise HTTPException(415,"Upload a JPG, PNG, or WebP image.")
    raw=await file.read()
    if len(raw)>10*1024*1024: raise HTTPException(413,"Image must be 10 MB or smaller.")
    try: image=Image.open(io.BytesIO(raw)); image.verify(); image=Image.open(io.BytesIO(raw))
    except (UnidentifiedImageError, OSError): raise HTTPException(400,"The uploaded file is not a valid image.")
    # Do not persist uploads, filenames, or EXIF. Predictor receives an in-memory image.
    return predictor.analyze(image)
@app.post("/api/agent/chat")
async def chat(payload:dict):
    # Safe fallback until the server-side Claude integration is configured.
    return {"reply":"أنا معاكي. لو فيه تهديد أو ابتزاز، ما تدفعيش وما تبعتيش صور تانية، واحتفظي بالمحادثة والأدلة. تقدري تفتحي دليل الدعم للاطلاع على جهات التواصل الموثقة. خدمة المحادثة الذكية لسه مش مفعّلة."}
