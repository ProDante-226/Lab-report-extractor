# -*- coding: utf-8 -*-
"""معالجة القيم الطبية والمدى المرجعي.

ملف مستقل عن الواجهة وقاعدة البيانات: يعرض القيم بنفس تنسيق النسخة الأصلية
(منزلة أو منزلتان حسب التحليل) ويحافظ على القيم الوصفية مثل Positive و<0.5 كما هي.
"""

import re

# ---------- ضبط المدخلات الرقمية (النتيجة / السعر / المدى المرجعي) ----------
_ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")

_NUMERIC_ENTRY_RE = re.compile(r"[0-9]*(?:\.[0-9]{0,2})?")
_DASH_CHARS = "‐‑‒–—―−ـ"


def normalize_digits(text: str) -> str:
    """تحويل الأرقام العربية/الفارسية إلى أرقام إنجليزية وتوحيد الفاصلة العشرية."""
    return (str(text or "").translate(_ARABIC_DIGITS)
            .replace("٫", ".").replace("،", "."))


def is_numeric_entry(proposed: str, allow_range: bool = False) -> bool:
    """التحقق أثناء الكتابة: النتيجة/السعر أرقام فقط. المدى المرجعي يقبل أي شيء."""
    if allow_range:
        return True
    return _NUMERIC_ENTRY_RE.fullmatch(normalize_digits(proposed)) is not None


def to_number(text: str):
    """يرجع القيمة الرقمية أو None إذا كان النص غير رقمي."""
    try:
        return float(normalize_digits(text).replace(",", ".").strip())
    except (TypeError, ValueError):
        return None


def is_zero_value(text: str) -> bool:
    """هل القيمة صفر؟ (0 / 0.0 / 0.00) تُتجاهل في العرض والحفظ والطباعة."""
    number = to_number(text)
    return number is not None and number == 0.0


def limit_decimals(text: str, places: int = 2) -> str:
    """تقييد الرقم بمنزلتين عشريتين كحد أقصى مع إزالة الأصفار الزائدة."""
    clean = normalize_digits(text).replace(",", ".").strip()
    if not clean:
        return ""
    number = to_number(clean)
    if number is None:
        return clean
    out = f"{number:.{places}f}"
    if "." in out:
        out = out.rstrip("0").rstrip(".")
    return out or "0"


def truncate_decimals(text: str, places: int = 2) -> str:
    """قصّ الرقم إلى منزلتين عشريتين كحد أقصى دون تقريب (9.589 -> 9.58)."""
    clean = normalize_digits(str(text or "")).replace(",", ".").strip()
    if not clean:
        return ""
    match = re.fullmatch(r"([+-]?)(\d*)(?:\.(\d*))?", clean)
    if not match:
        return clean
    sign, whole, frac = match.group(1), match.group(2), match.group(3) or ""
    if not whole and not frac:
        return clean
    whole = whole.lstrip("0") or "0"
    if frac:
        out = f"{sign}{whole}.{frac[:max(0, int(places))]}"
        return out.rstrip("0").rstrip(".")
    return f"{sign}{whole}"


def normalize_ref(text: str) -> str:
    """يقبل المدى المرجعي أي قيمة؛ ويضبط تلقائيًا الصيغ الرقمية فقط (a - b)."""
    original = str(text or "").strip()
    if not original:
        return ""
    txt = normalize_digits(original)
    txt = txt.replace("،", ".").replace("٫", ".").replace(",", ".")
    for dash in _DASH_CHARS:
        txt = txt.replace(dash, "-")
    txt = re.sub(r"\s+", " ", txt).strip()
    range_match = re.fullmatch(r"([0-9]*\.?[0-9]+)\s*-\s*([0-9]*\.?[0-9]+)", txt)
    if range_match:
        lo = limit_decimals(range_match.group(1))
        hi = limit_decimals(range_match.group(2))
        return f"{lo} - {hi}"
    if re.fullmatch(r"[0-9]*\.?[0-9]*", txt) and re.search(r"[0-9]", txt):
        return limit_decimals(txt)
    # أي نص آخر (مثل Up to 50 أو >= 95 أو Therapeutic Range) يبقى كما هو
    return original


def limit_ref_decimals(ref: str, places: int = 2) -> str:
    """ضبط المدى المرجعي إلى صيغة موحّدة a - b بمنزلتين عشريتين كحد أقصى."""
    normalized = normalize_ref(ref)
    if not normalized:
        return ""
    parts = re.fullmatch(r"([0-9]*\.?[0-9]+)\s*-\s*([0-9]*\.?[0-9]+)", normalized)
    if parts:
        return f"{limit_decimals(parts.group(1), places)} - {limit_decimals(parts.group(2), places)}"
    return normalized


def format_value(raw_val: str, name: str = "", keep: bool = False) -> str:
    """تنسيق القيمة كما في النسخة الأصلية:
    - keep=True: القيمة المكتوبة بمنزلتين عشريتين أو أكثر (مثل 9.58 أو 1.05) تبقى كما هي.
    - تحاليل محددة تُعرض بمنزلة أو منزلتين حسب طبيعتها، والباقي بمنزلة واحدة.
    - القيم الوصفية مثل Positive أو Negative أو <0.5 تُحفظ كما هي.
    """
    cleaned = normalize_digits(str(raw_val or "")).replace(",", ".").strip()
    if not cleaned:
        return ""
    try:
        num = float(cleaned)
    except ValueError:
        return cleaned
    if keep and "." in cleaned and len(cleaned.split(".", 1)[1]) >= 2:
        return cleaned
    key = canon(name)
    if key in NO_DECIMALS:
        return f"{num:.0f}"
    if key in TWO_DECIMALS:
        return f"{num:.2f}"
    return f"{num:.1f}"


# تحاليل تُعرض أعدادًا صحيحة (لا منازل عشرية)
NO_DECIMALS = {"na", "cl"}
# تحاليل تُعرض بمنزلتين عشريتين
TWO_DECIMALS = {
    "ph", "phtc", "k", "ica", "nca", "tca",
    "pct", "ig#",
    "neutrophils#", "lymphocytes#", "monocyte#", "eosinophils#", "basophils#",
    "neut#", "lymph#", "mono#", "eo#", "baso#",
}
# تحاليل أرقامها صحيحة عادةً: لا يُصلَح لها موضع النقطة تلقائيًا
INTEGER_TESTS = {"plt", "platelets", "platelet"}


def canon(s: str) -> str:
    """توحيد الاسم للمقارنة: حروف صغيرة، حذف الرموز، وتصحيح أخطاء OCR الشائعة (z->2 و ;->3)."""
    s = (s or "").lower()
    s = re.sub(r"[\s\[\]\(\)\-_+*.:|,]", "", s)
    return s.replace("z", "2").replace(";", "3")


# ============================================================
# قراءة المدى المرجعي
# ============================================================
REF_RE = re.compile(r"^\(?\s*([\d.]+)\s*[-–]\s*([\d.]+)\s*\)?\.?$")


def split_ref(ref: str):
    m = REF_RE.match((ref or "").strip())
    return (m.group(1), m.group(2)) if m else None
