# نايا / Naya

> **منصة دعم آمنة للنساء في مصر لمواجهة الابتزاز الإلكتروني والتحرش الرقمي والديب فيك**
> A privacy-first support platform for women in Egypt facing image-based abuse, cyber-blackmail, digital harassment and deepfakes.

## الصفحات / Pages

| الصفحة | الوصف |
|---|---|
| الرئيسية | ترحيب وروابط سريعة وزر **خروج سريع** (أو Shift+Esc) |
| فحص الصور | كشف تلاعب الوجه بنموذج TruthLens (EfficientNet-B0) + Grad-CAM لكل وجه |
| المساعد | دردشة مباشرة (SSE) مع وكيل دعم: Claude (اختياري) أو وكيل محلي مبني على البيانات الموثقة |
| الحالات الموثقة | 21 حالة مصرية موثقة بمصادرها، بتحذير محتوى وإخفاء اسم الضحية القاصر |
| مكتبة الوعي | 26 مصدر توعية (عربي/إنجليزي) |
| دليل الدعم | 10 جهات دعم مصرية بأرقامها كما وردت في البيانات + تاريخ آخر تحقق |
| الخصوصية | سياسة واضحة |

## Architecture

```
naya/
├── backend/
│   ├── app/
│   │   ├── main.py          # FastAPI: endpoints, upload validation, CORS, rate limits
│   │   ├── agent.py         # Support agent (Claude tool-use loop + deterministic local fallback)
│   │   ├── output_guard.py  # Blocks any phone/e-mail/link that is not in the verified data
│   │   ├── contacts.py      # Contact lines built from support_resources.csv (no hardcoded numbers)
│   │   ├── redaction.py     # Namespaced ids, JSON-safe records, victim-name redaction
│   │   └── limiter.py       # Per-IP rate limiter (env-configurable)
│   ├── data/                # awareness_resources.csv, documented_cases.csv, support_resources.csv, support_category_map.json
│   ├── model/               # truthlens_efficientnet_b0.pth, model_config.json, blaze_face_short_range.tflite
│   ├── inference.py         # TruthLensPredictor
│   ├── recommendation_engine.py / recommend_resources.py
│   ├── tests/
│   ├── Dockerfile, requirements.txt, requirements-dev.txt
├── frontend/                # static SPA (index.html, app.js, style.css) served by nginx
├── integration/             # agent prompt + result schema from the ML package
├── docker-compose.yml
└── .env.example
```

## Quick start (local, without Docker)

```bash
git clone https://github.com/aya125-5/naya.git && cd naya
cp .env.example .env                     # optional: set ANTHROPIC_API_KEY

cd backend
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000     # first start loads the model (~30-60 s)

# second terminal – serve the frontend on 5173 (the page then talks to http://localhost:8000)
cd frontend && python -m http.server 5173
# open http://localhost:5173
```

Allowed dev origins for CORS are in `ALLOWED_ORIGIN` (`5173`, `3000`, `8080` by default).

## Docker

```bash
cp .env.example .env
docker compose up --build
# open http://localhost:8080
```

nginx serves the frontend and proxies `/api` and `/health` to the backend (same origin, SSE unbuffered).
The API port is **not** published by default (uncomment `ports:` in `docker-compose.yml` for debugging).
For production put HTTPS in front (reverse proxy / Cloudflare) and keep `TRUST_PROXY=1` only if the API is reachable exclusively through that proxy.

## Environment variables

| Variable | Default | Description |
|---|---|---|
| `ANTHROPIC_API_KEY` | empty | Enables the Claude agent. Without it the local data-grounded agent answers. |
| `CLAUDE_MODEL` | `claude-sonnet-5-5` | Model used when the key is set |
| `ALLOWED_ORIGIN` | localhost dev origins | Comma-separated CORS origins |
| `TRUST_PROXY` | `0` | `1` = trust `X-Forwarded-For` (only behind your own proxy) |
| `STREAM_DELAY` | `0.015` | Seconds between SSE chunks |
| `ANALYZE_RATE_LIMIT` / `CHAT_RATE_LIMIT` | `10` / `30` | Requests per minute per IP |

## API

| Endpoint | Notes |
|---|---|
| `GET /health` | status, engine/predictor readiness, `agent_mode` (`claude`/`local`) |
| `GET /api/categories` | the 7 categories |
| `GET /api/recommendations?category=` | awareness + cases + support for a category (400 if invalid/empty) |
| `GET /api/cases`, `/api/awareness` `[?category=]` | lists (400 for an invalid category) |
| `GET /api/support` | all organizations |
| `POST /api/analyze` | multipart `file` (jpeg/png/webp, ≤10 MB) + `consent` (**required**, must be true). Returns `overall_verdict`, `max_fake_score`, `faces[]` (with `files_data.face/overlay` data-URIs) |
| `POST /api/agent/chat` | `{messages:[{role,content}], detector_result?}` → `text/event-stream` of `{"delta"}`, `{"consulted":[ids]}`, `[DONE]` |

Records keep the CSV column names (`Case_Summary`, `Contact_Info`, …) plus a namespaced `id`
(`case:C001`, `awareness:R001`, `support:R001`) — `Resource_ID` and `Support_ID` both use `R###`, so always use the namespaced id.

## Tests

```bash
cd backend
# no heavy dependencies (pandas only) – agent, guard, redaction, mocked Claude loop (25 tests)
python -m unittest discover -s tests -p "test_agent_guard_redaction.py" -v
# original recommendation module (7 tests)
python -m unittest discover -s tests -p "test_recommendation_module.py" -v
# full API tests (needs the complete backend install incl. torch; first run loads the model)
pip install -r requirements-dev.txt && python -m pytest tests/test_api_and_agent.py -v
```

## Data, redaction and what the agent may say

* Contacts, numbers, links, organizations and cases come **only** from `backend/data/*.csv`.
  Nothing is hardcoded: updating a CSV updates the UI, the agent and the output guard.
* **Output guard:** every phone number / e-mail / domain in an agent reply must exist in the data (or in the records retrieved in the same turn). Otherwise the reply is regenerated once, then replaced by an answer built directly from the data.
* **C001** names a 16-year-old victim in the source. The name is redacted at the display layer (`redaction.py`) in the API **and** in the agent; the CSV itself is untouched.
  Ideally also fix the CSV so the name never leaves your data folder.
* Legal wording is preserved (`Case_Type`: e.g. “referred to trial” is **not** a conviction).
* The platform shows **no emergency numbers that are not in `support_resources.csv`**. To show police/ambulance numbers, add them to that file with an official source and a `Last_Verified` date.
* Case summaries are English-only in the data (Arabic UI shows them as-is).

## Detector: what it is and is not

EfficientNet-B0 trained on OpenForensics (face-level real/fake), `quick` training run.
On 4,001 faces of the official Val split: accuracy 98.1%, ROC-AUC 0.999, fake recall 97.5%, ~2% inconclusive; accuracy 95% after JPEG-50 + downscale.
**These are in-distribution numbers.** Real blackmail images (AI-generated bodies, edits, filters, heavy compression) are likely harder.
It analyses faces only, never proves authenticity, and Grad-CAM shows where the model looked, not what was edited.
The wording in the UI/agent never says “fake” or “authentic” as a fact, and the verdict never changes the safety advice.

## Privacy & security

| Commitment | Implementation |
|---|---|
| No image storage | analysed in a temp dir that is removed in a `finally`; response `Cache-Control: no-store` |
| No logging of images/filenames/EXIF | none is logged; `source_filename` is dropped from the response |
| Explicit consent | `consent` is a required form field (no default) |
| Upload hardening | content-type + real format check (PIL), 10 MB read cap, 50 MP pixel cap, corrupt file → 400 |
| Rate limiting | per IP; `X-Forwarded-For` trusted only with `TRUST_PROXY=1` |
| No third-party requests | Google Fonts removed (system font stack; self-host Cairo/Inter instructions in `style.css`) |
| CSP | no inline scripts (`script-src 'self'`); handlers are bound with `data-action` |
| Chat | session memory only; payload validated (≤40 messages, ≤4000 chars); client `detector_result` is whitelisted before reaching the model |
| API key | backend env only |
| Quick Exit | every page; Shift+Esc |

## Model file

The checkpoint is 16 MB, so plain git is fine (no Git LFS needed).

## License
Provided for social good and educational purposes. Contact the repository owner for licensing details.

*نايا — صوتك مسموع، وإنتِ مش لوحدك* 💜
