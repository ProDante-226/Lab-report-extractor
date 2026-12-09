# -*- coding: utf-8 -*-
"""خط استخراج نتائج التحاليل من الصور (OCR).

وحدة مستقلة عن الواجهة: تُجهّز الصورة، تقرأ النصوص والصناديق عبر EasyOCR،
وتستخرج القيمة المجاورة لاسم كل تحليل بنفس منطق النسخة الأصلية
(بما في ذلك تصحيح موضع الفاصلة العشرية عند ضياعها).
"""

import math
import os
import re
import sys

import cv2
import easyocr

from lab_values import (
    INTEGER_TESTS,
    NO_DECIMALS,
    canon,
    split_ref,
)


# ============================================================
# الإعدادات العامة
# ============================================================
if getattr(sys, "frozen", False):
    _BASE_DIR = os.path.dirname(sys.executable)  # مجلد ملف exe
else:
    _BASE_DIR = os.path.dirname(os.path.abspath(__file__))

MODEL_DIR = os.path.join(_BASE_DIR, "easyocr_models")  # نماذج EasyOCR بجوار البرنامج
READER = None


# ============================================================
# المرادفات
# ============================================================
SYNONYMS = {
    "HGB": ["HGB", "HB", "Hemoglobin", "Haemoglobin"],
    "HB": ["HB", "HGB", "Hemoglobin", "Haemoglobin"],
    "WBC": ["WBC", "TLC", "Leukocytes"],
    "TLC": ["TLC", "WBC", "Leukocytes"],
    "RBC": ["RBC", "RBCs", "Erythrocytes"],
    "RBCS": ["RBCs", "RBC", "Erythrocytes"],
    "PLT": ["PLT", "Platelets", "Platelet"],
    "HCT": ["HCT", "PCV", "Hematocrit"],
    "PH": ["pH", "PH"],
    "PCO2": ["pCO2", "PCO2", "PaCO2"],
    "PO2": ["pO2", "PO2", "PaO2"],
    "HCO3": ["HCO3", "HCO3-", "cHCO3-[p]", "cHCO3[p]", "cHCO3"],
    "SO2": ["sO2", "SO2", "SpO2"],
    "NA": ["Na", "Na+", "Nat"],
    "K": ["K", "K+", "Kt"],
    "ICA": ["iCa", "iCa++", "iCat+"],
    "GLU": ["Glu", "Glucose"],
    "LAC": ["Lac", "Lactate"],
    "HEMOGLOBIN": ["Hb", "HGB", "Hemoglobin"],
    "NEUTROPHILS%": ["NEUT%", "Neutrophils%"],
    "LYMPHOCYTES%": ["LYMPH%", "Lymphocytes%"],
    "EOSINOPHILS%": ["EO%", "Eosinophils%"],
    "BASOPHILS%": ["BASO%", "Basophils%"],
    "MONOCYTE%": ["MONO%", "Monocyte%"],
    "NEUTROPHILS#": ["NEUT#", "Neutrophils#"],
    "LYMPHOCYTES#": ["LYMPH#", "Lymphocytes#"],
    "EOSINOPHILS#": ["EO#", "Eosinophils#"],
    "BASOPHILS#": ["BASO#", "Basophils#"],
    "MONOCYTE#": ["MONO#", "Monocyte#"],
    "CA (IONIZED)": ["iCa++", "iCa", "iCat+", "Ca (Ionized)"],
    "CHCO3- ABG": ["cHCO3-[p]", "cHCO3-", "HCO3"],
    "CTCO2": ["cTCO2[p]", "cTCO2", "TCO2"],
    "BASE DEFICIT": ["BE", "BE-B"],
}


# ============================================================
# OCR والاستخراج
# ============================================================
NUM_RE = re.compile(r"^[<>]?\d+(?:[.,]\d+)?$")

# رموز "لا توجد قيمة": نجوم (***) أو ما يشبهها في قراءة OCR (xxx / ×××)، أو NA / --
STAR_TOKEN_RE = re.compile(r"^(?:[*×✱∗]+|[xX#]{2,})$")
NA_TOKEN_RE = re.compile(r"^(?:N/?A|-{2,})$", re.I)
# نجوم ملتصقة بنهاية صندوق الاسم نفسه (مثل: "HGB ***")
STAR_TAIL_RE = re.compile(r"(?:\s+[*×✱∗]+|[*×✱∗]{2,}|\s+[xX#]{2,})\s*$")

FLAG_MAX_LEN = 2      # نص قصير (H / L / HH) بين الاسم والقيمة يُعدّ عمود Flag ويُتخطى
MAX_VALUE_GAP = 0.45  # أقصى بعد أفقي بين الاسم والقيمة كنسبة من عرض الصورة (يمنع أخذ رقم من جدول آخر)
LOW_CONFIDENCE = 0.55  # أقل من هذه الثقة يُنبَّه المستخدم لمراجعة القيمة (لا تُرفض ولا تُعدَّل)
# تصحيح الميل يستهلك وقتًا ملحوظًا ولا يغيّر النتائج عادةً؛ فعّله فقط عند الحاجة لصور مائلة.
ENABLE_DESKEW = False


def get_reader():
    global READER
    if READER is None:
        os.makedirs(MODEL_DIR, exist_ok=True)
        READER = easyocr.Reader(["en"], gpu=False, model_storage_directory=MODEL_DIR)
    return READER


def _deskew(gray):
    """تصحيح ميل بسيط (±0.5 إلى 15 درجة) اعتمادًا على الخطوط الأفقية الغالبة.
    عند تعذّر تقدير الميل بثقة تُعاد الصورة كما هي."""
    try:
        edges = cv2.Canny(gray, 50, 150, apertureSize=3)
        h, w = gray.shape[:2]
        lines = cv2.HoughLinesP(
            edges, 1, math.pi / 180, threshold=100,
            minLineLength=max(60, w // 8), maxLineGap=20,
        )
        if lines is None:
            return gray
        angles = []
        for x1, y1, x2, y2 in lines.reshape(-1, 4):
            if x2 == x1:
                continue
            ang = math.degrees(math.atan2(y2 - y1, x2 - x1))
            if -15 <= ang <= 15:
                angles.append(ang)
        if len(angles) < 5:
            return gray  # عدد خطوط غير كافٍ: الميل غير موثوق
        angles.sort()
        angle = angles[len(angles) // 2]
        if abs(angle) < 0.7:
            return gray
        matrix = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
        return cv2.warpAffine(
            gray, matrix, (w, h), flags=cv2.INTER_CUBIC,
            borderMode=cv2.BORDER_REPLICATE,
        )
    except Exception:
        return gray


def preprocess_image(image_path: str, rotate_code=None, upscale: bool = False, deskew=None):
    img = cv2.imread(image_path)
    if img is None:
        raise ValueError(f"تعذر قراءة الصورة من المسار: {image_path}")
    if rotate_code is not None:
        img = cv2.rotate(img, rotate_code)

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # تصحيح الميل اختياري: يُفعّل من الواجهة عند الحاجة للصور المائلة فقط
    use_deskew = ENABLE_DESKEW if deskew is None else bool(deskew)
    if use_deskew:
        gray = _deskew(gray)

    # تكبير الصور الصغيرة لتحسين قراءة الأرقام (بحد أقصى 3000 بكسل للضلع الأطول)
    h, w = gray.shape[:2]
    scale = min(2.0, 3000.0 / max(h, w)) if upscale else 1.0
    if scale > 1.05:
        gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)

    denoised = cv2.bilateralFilter(gray, 7, 50, 50)
    clahe = cv2.createCLAHE(clipLimit=1.8, tileGridSize=(8, 8))
    return clahe.apply(denoised)


_SKIP_GROUPS = {"edta", "serum", "plasma", "heparin", "total", "abg", "ecf", "ionized"}


def build_candidate_names(test_name: str) -> list[str]:
    """أسماء البحث عن التحليل في الصورة: الاسم الكامل، ما قبل القوس، ومحتوى الأقواس (Hb)، ثم مرادفاتها."""
    clean = test_name.strip()
    if not clean:
        return []
    bases = [clean]
    pre = re.sub(r"\s*\(.*$", "", clean).strip()
    if len(pre) >= 3 and pre != clean:
        bases.append(pre)
    for grp in re.findall(r"\(([^()]+)\)", clean):
        g = grp.strip()
        if g and canon(g) not in _SKIP_GROUPS:
            bases.append(g)

    syn = {canon(k): v for k, v in SYNONYMS.items()}
    cands, seen = [], set()
    for base in bases:
        for x in [base] + syn.get(canon(base), []):
            k = canon(x)
            if k and k not in seen:
                seen.add(k)
                cands.append(x)
    return cands


def ocr_boxes(processed) -> list[dict]:
    """قراءة النص مع إحداثيات كل صندوق، وفصل الصندوق الذي يضم اسمًا ورقمًا معًا."""
    items = []
    for bbox, text, conf in get_reader().readtext(processed, detail=1):
        xs = [p[0] for p in bbox]
        ys = [p[1] for p in bbox]
        text = text.strip()
        if not text:
            continue
        x0, x1 = min(xs), max(xs)
        yc = (min(ys) + max(ys)) / 2
        hh = max(ys) - min(ys)
        try:
            conf = float(conf)
        except (TypeError, ValueError):
            conf = 0.0

        m = re.fullmatch(r"(.+?)\s+([<>]?\d+[.,]\d+)", text)
        if m:
            mid = (x0 + x1) / 2
            items.append({"text": m.group(1), "x0": x0, "x1": mid, "yc": yc, "h": hh, "conf": conf})
            items.append({"text": m.group(2), "x0": mid, "x1": x1, "yc": yc, "h": hh, "conf": conf})
        else:
            items.append({"text": text, "x0": x0, "x1": x1, "yc": yc, "h": hh, "conf": conf})
    return items


UNIT_RE = re.compile(r"/|%|^(fl|pg|sd)$", re.I)


def clean_num(tok: str):
    """تحويل نص OCR إلى رقم مع تصحيح الأخطاء الشائعة (2| -> 2 ، I49 -> 149). يرجع None إن لم يكن رقمًا."""
    t = tok.strip().replace(",", ".")
    t = t.lstrip("|¦!│")  # خط الجدول الملتصق ببداية الرقم (|97.2) ليس رقمًا
    if not re.search(r"\d", t):
        return None
    t = re.sub(r"(?<=\d)[|Il]+$", "", t)
    t = t.translate(str.maketrans({"I": "1", "l": "1", "|": "1", "O": "0"}))
    return t.lstrip("<>") if NUM_RE.match(t) else None


def _is_name_continuation(t: str) -> bool:
    """تكملة الاسم في صندوق منفصل مثل (EDTA) أو (Hb) أو Serum: تُتخطى ولا تُعدّ نصًا غريبًا."""
    s = t.strip()
    return s.startswith("(") or s.endswith(")") or canon(s) in _SKIP_GROUPS


def _scan_boxes(test_name: str, boxes: list[dict]) -> tuple[str, bool, str, float]:
    """مطابقة كاملة للاسم، ثم قراءة الصف إلى اليمين بشرط أن تكون القيمة في الخانة المجاورة مباشرة:
    - تُتخطى فقط خانة Flag القصيرة (H وL) وتكملة الاسم مثل (EDTA).
    - نجوم أو NA أو وحدة قبل أي رقم، أو نص غريب، أو رقم بعيد جدًا (من جدول آخر) = لا توجد قيمة.
    - دمج رقمين متجاورين فقدت بينهما النقطة (14 + 601 -> 14.601) بشرط ألا يكون الثاني بداية وحدة (10^3/uL).
    يرجع (القيمة، blocked، النص الخام المأخوذ، ثقة OCR للخانتين): blocked=True إذا كان التحليل موجودًا لكن بلا قيمة."""
    page_w = max((o["x1"] for o in boxes), default=0)
    max_gap = MAX_VALUE_GAP * page_w if page_w else float("inf")
    blocked = False

    for cand in build_candidate_names(test_name):
        target = canon(cand)
        for b in boxes:
            raw_text = b["text"]
            name_part = STAR_TAIL_RE.sub("", raw_text)
            if canon(name_part) != target:
                continue
            try:
                name_conf = float(b.get("conf", 0.0) or 0.0)
            except (TypeError, ValueError):
                name_conf = 0.0

            # النجوم ملتصقة بصندوق الاسم نفسه: "HGB ***"
            if name_part != raw_text:
                blocked = True
                continue

            row = sorted(
                (o for o in boxes
                 if o is not b
                 and o["x0"] >= b["x1"] - 5
                 and abs(o["yc"] - b["yc"]) <= max(b["h"], 10) * 0.9),
                key=lambda o: o["x0"],
            )
            for i, o in enumerate(row):
                t = o["text"].strip()
                if STAR_TOKEN_RE.fullmatch(t) or NA_TOKEN_RE.fullmatch(t) or UNIT_RE.search(t):
                    blocked = True  # نجوم / NA / وحدة قبل أي رقم = لا توجد قيمة
                    break
                num = clean_num(t)
                if num is None:
                    if len(t) <= FLAG_MAX_LEN or _is_name_continuation(t):
                        continue  # عمود Flag أو تكملة اسم
                    blocked = True  # نص غريب (نجوم مقروءة خطأ أو اسم تحليل آخر) = الخانة فارغة
                    break
                if o["x0"] - b["x1"] > max_gap:
                    blocked = True  # الرقم بعيد جدًا عن الاسم: غالبًا من جدول آخر في الشاشة
                    break

                raw_used = t
                value_conf = float(o.get("conf", 0.0) or 0.0)
                if "." not in num and i + 1 < len(row):
                    nxt = row[i + 1]
                    n2 = nxt["text"].strip()
                    after = row[i + 2]["text"].strip() if i + 2 < len(row) else ""
                    unit_follows = bool(UNIT_RE.search(after)) or after.startswith("^")
                    if (re.fullmatch(r"\d{1,3}", n2) and not unit_follows
                            and nxt["x0"] - o["x1"] <= max(o["h"], 10) * 1.0):
                        num = f"{num}.{n2}"
                        raw_used = f"{t} + {n2}"
                        try:
                            value_conf = min(value_conf, float(nxt.get("conf", 0.0) or 0.0))
                        except (TypeError, ValueError):
                            pass
                return num, False, raw_used, min(name_conf, value_conf)
    return "", blocked, "", 0.0


def extract_by_boxes(test_name: str, boxes: list[dict]) -> str:
    return _scan_boxes(test_name, boxes)[0]


def extract_legacy(test_name: str, text: str) -> str:
    """الطريقة القديمة كاحتياط: رقم يلي الاسم مباشرة في النص المدمج.
    لا تعبر أي كلمة أو رمز آخر (نجوم، NA، اسم تحليل آخر)، وتسمح فقط بمسافة أو علامة H/L.
    ويقبل z بدل 2 في الاسم (pCOz)."""
    gap = r"(?:[\s:=|<>]|\b[HLhl]{1,2}\b)*"
    for label in build_candidate_names(test_name):
        lab = re.escape(label).replace("2", "[2zZ]")
        pat = rf"(?<![A-Za-z0-9]){lab}(?![A-Za-z0-9]){gap}(\d+(?:[.,]\d+)?)"
        m = re.search(pat, text, flags=re.IGNORECASE)
        if m:
            return m.group(1).replace(",", ".")
    return ""


def extract_value(test_name: str, boxes: list[dict], text: str) -> tuple[str, bool, str, float]:
    """(القيمة، starred، النص الخام، ثقة OCR). إذا وُجد التحليل بلا قيمة (نجوم/NA/خانة فارغة) تكون القيمة فارغة.
    القيمة المأخوذة من النص المدمج (احتياط) تأخذ ثقة محايدة لأنها بلا صناديق."""
    val, blocked, raw, conf = _scan_boxes(test_name, boxes)
    if val or blocked:
        return val, blocked, raw, conf
    legacy = extract_legacy(test_name, text)
    return legacy, False, ("نص مدمج: " + legacy) if legacy else "", (0.6 if legacy else 0.0)


def fix_decimal(val: str, ref: str, name: str = "") -> str:
    """النسخة الأصلية: إذا ضاعت النقطة من الرقم (601 بدل 6.01) نختار موضعها الأقرب لمنتصف المدى المرجعي."""
    if not val or "." in val or not ref or canon(name) in NO_DECIMALS:
        return val
    # الصفائح تُعرض عند الأجهزة كعدد صحيح (مثل 1262 في ارتفاع الصفائح) فلا يُفترض أن نقطتها ضاعت
    if any(canon(c) in INTEGER_TESTS for c in build_candidate_names(name)):
        return val
    nums = re.findall(r"\d+(?:\.\d+)?", ref)
    if len(nums) < 2 or not val.isdigit():
        return val
    lo, hi = float(nums[0]), float(nums[1])
    if lo <= 0 or hi <= 0:
        return val
    mid = (lo + hi) / 2
    digits = val.lstrip("0") or "0"
    cands = []
    for i in range(1, len(digits) + 1):
        txt = digits if i == len(digits) else f"{digits[:i]}.{digits[i:]}"
        if float(txt) > 0:
            cands.append(txt)
    if not cands:
        return val
    return min(cands, key=lambda t: abs(math.log(float(t) / mid)))


def boxes_to_text(boxes: list[dict]) -> str:
    """نص OCR مرتب في أسطر حسب الارتفاع الفعلي للصناديق (يتحمل ميل الصورة)، وبين كل خانتين مسافات."""
    if not boxes:
        return ""
    heights = sorted(b["h"] for b in boxes)
    med = heights[len(heights) // 2] or 10
    lines = []
    for b in sorted(boxes, key=lambda b: b["yc"]):
        if lines and abs(b["yc"] - lines[-1]["y"]) <= med * 0.6:
            lines[-1]["items"].append(b)
            lines[-1]["y"] = sum(i["yc"] for i in lines[-1]["items"]) / len(lines[-1]["items"])
        else:
            lines.append({"y": b["yc"], "items": [b]})
    out = []
    for ln in lines:
        items = sorted(ln["items"], key=lambda b: b["x0"])
        out.append("   ".join(i["text"] for i in items))
    return "\n".join(out)


def suspicious_note(name: str, val: str, ref: str) -> str:
    """تنبيه (دون تعديل القيمة) إذا كانت بعيدة جدًا عن المدى المرجعي، مع اقتراح حذف رقم 1 الزائد من خط الجدول."""
    parts = split_ref(ref)
    if not parts or not val:
        return ""
    try:
        v, lo, hi = float(val), float(parts[0]), float(parts[1])
    except ValueError:
        return ""
    if hi <= 0 or not (v > hi * 1.8 or (lo > 0 and v < lo * 0.4)):
        return ""
    note = f"⚠ {name} = {val} بعيدة جدًا عن المدى ({parts[0]} - {parts[1]}) - راجع الصورة."
    if v > hi * 1.8 and val.startswith("1") and len(val) > 2:
        alt = val[1:]
        try:
            if lo * 0.6 <= float(alt) <= hi * 1.5:
                note += f" ربما القيمة الصحيحة {alt} (رقم 1 زائد من خط الجدول)."
        except ValueError:
            pass
    return note


def run_ocr_for_tests(image_path: str, test_names: list[str], auto_rotate: bool = True,
                      on_progress=None, max_attempts: int = 4, deskew=None):
    """محاولات متدرجة مع إبلاغ عن التقدم: on_progress(بداية، نهاية، نص المرحلة) بنسب من 0 إلى 1.
    max_attempts: أقصى عدد محاولات قراءة (1..4). الافتراضي 4 = سلوك النسخة الأصلية.
    deskew: تفعيل تصحيح الميل لهذه المحاولة (None = قيمة ENABLE_DESKEW العامة).
    يرجع (النتائج، النص الخام، الصناديق، التحاليل بلا قيمة، النص الخام المأخوذ لكل تحليل، ثقة كل تحليل)."""
    def progress(a, b, text):
        if on_progress:
            on_progress(a, b, text)

    progress(0.0, 0.10, "تحميل محرك القراءة...")
    get_reader()

    attempts = [(None, False), (None, True)]
    if auto_rotate:
        attempts += [(cv2.ROTATE_90_CLOCKWISE, False), (cv2.ROTATE_90_CLOCKWISE, True)]
    try:
        limit = int(max_attempts)
    except (TypeError, ValueError):
        limit = 4
    attempts = attempts[:max(1, min(4, limit))]

    total_attempts = len(attempts)
    span = 0.90 / total_attempts
    best = None
    for idx, (rot, up) in enumerate(attempts):
        base = 0.10 + idx * span
        tag = f"المحاولة {idx + 1} من {total_attempts}"

        progress(base, base + span * 0.10, f"{tag}: تجهيز الصورة...")
        processed = preprocess_image(image_path, rotate_code=rot, upscale=up, deskew=deskew)

        progress(base + span * 0.10, base + span * 0.85, f"{tag}: قراءة النص (OCR)...")
        boxes = ocr_boxes(processed)

        progress(base + span * 0.85, base + span, f"{tag}: تحليل النتائج...")
        legacy_text = " ".join(b["text"] for b in boxes)
        results, starred, sources, confs = {}, [], {}, {}
        for name in test_names:
            val, st, raw_tok, conf = extract_value(name, boxes, legacy_text)
            results[name] = val
            sources[name] = raw_tok
            confs[name] = conf
            if st:
                starred.append(name)

        # التحليل الذي وُجد بلا قيمة يُعدّ محسومًا فلا داعي لمحاولات إضافية من أجله
        resolved = sum(1 for n in test_names if results[n] or n in starred)
        if best is None or resolved > best[2]:
            best = (results, boxes_to_text(boxes), resolved, boxes, starred, sources, confs)

        # التوقف المبكر الأصلي: حُسمت كل التحاليل، أو حُسم 60% منها في محاولة غير مدوَّرة
        if resolved == len(test_names):
            break
        if rot is None and resolved >= max(1, int(len(test_names) * 0.6)):
            break
        # لا فائدة من تجربة التدوير إذا كانت المحاولة الأصلية قرأت نصًا كثيرًا
        if rot is None and idx == 1 and len(boxes) > 40:
            break

    progress(1.0, 1.0, "اكتمل الاستخراج")
    return best[0], best[1], best[3], best[4], best[5], best[6]
