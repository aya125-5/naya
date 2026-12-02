"""Contact lines built ONLY from data/support_resources.csv (never hardcoded numbers)."""
from typing import Optional

# Arabic display labels for the four core organizations. Phone numbers are NOT stored here:
# they always come verbatim from the Contact_Info column.
ARABIC_LABELS = {
    "R001": "مباحث مكافحة جرائم تقنية المعلومات (وزارة الداخلية)",
    "R002": "مكتب شكاوى المرأة (المجلس القومي للمرأة)",
    "R003": "خط نجدة الطفل (المجلس القومي للطفولة والأمومة)",
    "R004": "الأمانة العامة للصحة النفسية وعلاج الإدمان",
}


class ContactBook:
    def __init__(self, engine=None):
        self.df = getattr(engine, "support_df", None)

    def row(self, support_id: str) -> Optional[dict]:
        if self.df is None:
            return None
        sid = str(support_id).replace("support:", "").strip()
        match = self.df[self.df["Support_ID"].astype(str) == sid]
        if match.empty:
            return None
        return {k: (None if v != v else v) for k, v in match.iloc[0].to_dict().items()}  # NaN -> None

    def line(self, support_id: str, is_arabic: bool) -> Optional[str]:
        row = self.row(support_id)
        if not row:
            return None
        sid = str(row.get("Support_ID"))
        name = ARABIC_LABELS.get(sid) if is_arabic else None
        name = name or row.get("Organization_Name") or sid
        contact = (row.get("Contact_Info") or "").strip()
        if not contact:
            return None
        return f"• **{name}**: {contact}"
