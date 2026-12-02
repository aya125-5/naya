import math
from typing import Any, Dict

# Display-layer redactions (source CSV is never modified).
# C001: the source names a 16-year-old victim. Her name must never reach the API/UI/agent.
# Pseudonyms explicitly labelled as such in the source (e.g. "Walaa" in C004) are preserved.
MINOR_PLACEHOLDER = "[اسم الضحية القاصر محجوب / Minor victim name redacted]"
REDACTIONS = {
    "C001": [
        ("Passant Khaled", MINOR_PLACEHOLDER),
        ("Passant", MINOR_PLACEHOLDER),
    ]
}
URL_FIELDS = {"Source_URL", "Website_URL"}


def clean_value(v: Any) -> Any:
    """JSON-safe value: NaN/NaT/None -> None, numpy scalars -> python scalars."""
    if v is None:
        return None
    if hasattr(v, "item") and not isinstance(v, (str, bytes)):
        try:
            v = v.item()
        except Exception:
            pass
    if isinstance(v, float) and math.isnan(v):
        return None
    try:  # pandas NA / NaT
        if v != v:
            return None
    except Exception:
        pass
    return v


def clean_record(d: Dict[str, Any]) -> Dict[str, Any]:
    return {k: clean_value(v) for k, v in dict(d).items()}


def redact_text(case_id: str, text: Any) -> Any:
    if not isinstance(text, str):
        return text
    clean_id = str(case_id).replace("case:", "")
    for target, replacement in REDACTIONS.get(clean_id, []):
        text = text.replace(target, replacement)
    return text


def format_case(case_dict: Dict[str, Any]) -> Dict[str, Any]:
    c = clean_record(case_dict)
    case_id = str(c.get("Case_ID") or "").replace("case:", "")
    c["id"] = f"case:{case_id}"
    # Redact EVERY text field except URLs
    for key, value in list(c.items()):
        if key not in URL_FIELDS and isinstance(value, str):
            c[key] = redact_text(case_id, value)

    c["has_trigger_warning"] = True
    c["trigger_warning_ar"] = "تنبيه: تحتوي هذه الحالة على تفاصيل تتعلق بابتزاز أو عنف رقمي."
    c["trigger_warning_en"] = "Trigger warning: This case contains details of digital abuse, blackmail, or harassment."
    if case_id in REDACTIONS:
        c["redaction_notice"] = (
            "تم حجب اسم الضحية القاصر لحماية الخصوصية وفق المعايير الأخلاقية والقانونية. / "
            "Minor victim's name has been redacted at the display layer to protect privacy."
        )
    else:
        c["redaction_notice"] = None
    return c


def format_awareness(awareness_dict: Dict[str, Any]) -> Dict[str, Any]:
    a = clean_record(awareness_dict)
    rid = str(a.get("Resource_ID") or "").replace("awareness:", "")
    a["id"] = f"awareness:{rid}"
    return a


def format_support(support_dict: Dict[str, Any]) -> Dict[str, Any]:
    s = clean_record(support_dict)
    sid = str(s.get("Support_ID") or "").replace("support:", "")
    s["id"] = f"support:{sid}"
    return s
