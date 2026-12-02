# CHANGES — audit & fixes

Everything below was found by reading the whole repo and fixed. Items marked **[tested]** were run here
(25 agent/guard/redaction tests + 7 module tests pass); **[untested]** needs a run on a machine with torch/fastapi/Docker.

## Critical bugs
1. **Frontend showed empty cards.** Cases/awareness/support pages read fields the API never returns
   (`case_summary`, `title`, `phone`, …) while the API returns CSV names (`Case_Summary`, `Title`, `Contact_Info`, …). Renderers rewritten. [untested in browser; syntax checked]
2. **Detector result never displayed** (frontend read `confidence`, `faces_detected`, `gradcam_base64`; API returns `max_fake_score`, `faces_analyzed`, `faces[].files_data`). Now shows the manipulation score and per-face crop + Grad-CAM. [untested in browser]
3. **Nothing was clickable behind nginx**: the CSP (`script-src 'self'`) blocks the inline `onclick=` handlers used everywhere. Replaced by `data-action` + delegated listeners. [untested in browser]
4. **nginx had no `/api` proxy**, so any non-localhost deployment returned 404 for the API. Added proxy (SSE unbuffered, 11 MB body limit, `X-Forwarded-For` overwritten).
5. **Consent defaulted to true** (`Form(True)`): a request without consent was analysed. Now required.
6. **Claude path did not work**: tools were declared but `tool_use` was never executed, and text was streamed *before* the guard ran. Now: real tool loop → buffer → guard → stream. [tested with a mocked API]
7. **Hardcoded phone numbers** (including `122`, not in the data) in the agent, guard defaults, fallback texts and frontend. All contact lines now come from `support_resources.csv`. [tested]
8. **Output guard missed invented 3-digit numbers** (e.g. 122) and trusted stale defaults. Rewritten: data-derived allowlist + per-turn retrieved records, Arabic digits, spaced mobile formats. [tested]
9. **`/api/cases` could return 500** (NaN in the CSV is not valid JSON). All records now JSON-safe. [tested]
10. **Backend Dockerfile failed** on current Debian (`libgl1-mesa-glx` was removed) and installed the CUDA build of torch. Fixed (`libgl1`, CPU torch, non-root user).

## Security / privacy
* Client `detector_result` (with base64 images, free text) was pasted into the system prompt → whitelisted now.
* Chat payload validated with pydantic; invalid roles/oversize rejected.
* Upload: 10 MB read cap, pixel cap, real-format check, `Cache-Control: no-store`.
* `X-Forwarded-For` was trusted from anyone (rate-limit bypass) → only with `TRUST_PROXY=1`.
* Google Fonts removed (third-party request on every visit); CSP tightened; error text rendered with `textContent`; links restricted to http(s).
* Grad-CAM uses forward hooks on a shared model → analyses are serialized with a lock (concurrent requests would mix activations).
* Redaction now applies to every text field of C001 and also inside the agent (previously only `Case_Summary`).
* Removed a leftover local Windows path / Keras hack from `main.py`.

## Behaviour / wording
* Verdict wording no longer says “Deepfake” / “Authentic”.
* Agent: several categories per turn; a verdict never removes blackmail help; minor detection by age (“عندي 3 رسائل” is no longer a minor); child/mental-health lines only when relevant; no emergency number outside the data.
* Rate limits now honour `ANALYZE_RATE_LIMIT` / `CHAT_RATE_LIMIT` (README claimed it, code hardcoded it).
* `/api/cases` and `/api/awareness` return 400 for an invalid category instead of silently returning everything.
* Chat renders `**bold**` safely and shows “sources consulted”.

## Repo hygiene
* ZIP had the project twice (`naya-main/naya-main` + a partial copy) plus `__pycache__`, `.pytest_cache`, a duplicate `inference.py` and a duplicate `requirements.txt` → cleaned; `.gitignore`, `.dockerignore` added.
* README: removed Git-LFS claims (file is 16 MB), fixed stale numbers (16+ → 26 resources, test counts, dev ports), documented the real behaviour.
* Old API tests asserted Arabic text on `\uXXXX`-escaped SSE bodies and an Arabic reply to an English prompt, so they could not pass; rewritten with an SSE decoder.

## Not changed / open items for you
* `data/*.csv` untouched. **Fix C001 in the CSV too** (the name is still in the source file).
* Case summaries are English only; Arabic translation (machine, flagged for review) is not done.
* Emergency numbers (police/ambulance) are intentionally absent — add them to `support_resources.csv` with a source if you want them shown.
* Self-host Cairo/Inter if you want the original look (instructions at the end of `style.css`).
* Rate limiter is in-memory (single worker). Use Redis if you scale out.
