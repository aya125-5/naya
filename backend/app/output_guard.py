"""Output guard: every phone number, e-mail and domain in an agent reply must exist in the
verified data (support_resources.csv, awareness_resources.csv, documented_cases.csv) or in the
records retrieved during the SAME turn. Nothing is hardcoded, so updating the CSVs updates the guard."""
import re
from typing import List, Set, Tuple
from urllib.parse import urlparse

from app.contacts import ContactBook

_ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_URL_RE = re.compile(r"https?://[^\s<>\"')\]]+", re.IGNORECASE)
_EMAIL_RE = re.compile(r"[A-Za-z0-9_.+-]+@[A-Za-z0-9-]+\.[A-Za-z0-9.-]+")
LONG_NUMBER = 7  # digits; numbers this long may differ by a country-code prefix
# Egyptian mobile numbers in any spacing: 01007525600 / +20 100 752 5600 / 0100-752-5600
_MOBILE_RE = re.compile(r"(?<!\d)(?:\+?20[\s-]?|0)1[0-25](?:[\s-]?\d){8}(?!\d)")


def normalize_digits(text: str) -> str:
    return text.translate(_ARABIC_DIGITS)


def _compact_mobile(raw: str) -> str:
    digits = re.sub(r"\D", "", raw)
    return "0" + digits[2:] if digits.startswith("20") and len(digits) == 12 else digits


def extract_digit_runs(text: str) -> List[str]:
    """Contiguous digit runs (>=3) that could be phone numbers. Ignores years, dates, decimals, URLs."""
    t = normalize_digits(text or "")
    t = _URL_RE.sub(" ", t)
    t = _MOBILE_RE.sub(lambda m: " " + _compact_mobile(m.group(0)) + " ", t)
    t = re.sub(r"\d{4}-\d{2}-\d{2}", " ", t)
    t = re.sub(r"\d+[.,٫]\d+", " ", t)
    runs = re.findall(r"\d{3,}", t)
    return [r for r in runs if not (len(r) == 4 and 1900 <= int(r) <= 2100)]


def extract_emails(text: str) -> List[str]:
    return [e.lower().rstrip(".") for e in _EMAIL_RE.findall(text or "")]


def extract_urls(text: str) -> List[str]:
    return [u.rstrip(".,;:") for u in _URL_RE.findall(text or "")]


def domain_of(url: str) -> str:
    host = (urlparse(url).hostname or "").lower()
    return host[4:] if host.startswith("www.") else host


def _phone_ok(p: str, allowed: Set[str]) -> bool:
    if p in allowed:
        return True
    if len(p) >= LONG_NUMBER:  # tolerate +20 / leading-zero differences for long numbers only
        return any(len(a) >= LONG_NUMBER and (p.endswith(a) or a.endswith(p)) for a in allowed)
    return False


class OutputGuard:
    def __init__(self, engine=None):
        self.engine = engine
        self.book = ContactBook(engine)
        self.phones: Set[str] = set()
        self.emails: Set[str] = set()
        self.domains: Set[str] = set()
        self._load()

    def _load(self):
        eng = self.engine
        if eng is None:
            return
        sup = getattr(eng, "support_df", None)
        if sup is not None:
            for v in sup.get("Contact_Info", []):
                self.phones.update(extract_digit_runs(str(v)))
                self.emails.update(extract_emails(str(v)))
        for frame_name, columns in (("support_df", ("Website_URL", "Source_URL")),
                                    ("awareness_df", ("Source_URL",)),
                                    ("cases_df", ("Source_URL",))):
            frame = getattr(eng, frame_name, None)
            if frame is None:
                continue
            for col in columns:
                if col in frame.columns:
                    for v in frame[col].dropna():
                        for u in extract_urls(str(v)):
                            d = domain_of(u)
                            if d:
                                self.domains.add(d)

    def validate_text(self, text: str, extra_text: str = "") -> Tuple[bool, List[str]]:
        """extra_text = JSON/text of the records retrieved this turn (extends the allowed sets)."""
        phones = set(self.phones) | set(extract_digit_runs(extra_text))
        emails = set(self.emails) | set(extract_emails(extra_text))
        domains = set(self.domains) | {domain_of(u) for u in extract_urls(extra_text)}
        violations: List[str] = []
        for p in extract_digit_runs(text):
            if not _phone_ok(p, phones):
                violations.append(f"Unverified number: {p}")
        for e in extract_emails(text):
            if e not in emails:
                violations.append(f"Unverified email: {e}")
        for u in extract_urls(text):
            d = domain_of(u)
            if not any(d == vd or d.endswith("." + vd) for vd in domains if vd):
                violations.append(f"Unverified domain: {u}")
        return len(violations) == 0, violations

    def fallback_text(self, is_arabic: bool = True) -> str:
        ids = ["R001", "R002", "R003", "R004"]
        lines = [l for l in (self.book.line(i, is_arabic) for i in ids) if l]
        body = "\n".join(lines)
        if is_arabic:
            return ("أنا معاكي. عشان تاخدي مساعدة موثوقة، تواصلي مع الجهات الرسمية دي:\n\n" + body +
                    "\n\nتقدري تفتحي **دليل الدعم** في المنصة لمعرفة كل التفاصيل وتاريخ آخر تحقق.")
        return ("I am here with you. For verified help, please contact these official resources:\n\n" + body +
                "\n\nSee the **Support Directory** on Naya for full details and verification dates.")

    def sanitize_or_fallback(self, text: str, is_arabic: bool = True, extra_text: str = "") -> str:
        ok, _ = self.validate_text(text, extra_text)
        return text if ok else self.fallback_text(is_arabic)
