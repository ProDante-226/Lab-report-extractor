# -*- coding: utf-8 -*-
"""خط استخراج نتائج التحاليل من الصور (OCR).

وحدة مستقلة عن الواجهة: تُجهّز الصورة، تقرأ النصوص والصناديق عبر EasyOCR،
وتستخرج القيمة المجاورة لاسم كل تحليل بنفس منطق النسخة الأصلية
(بما في ذلك تصحيح موضع الفاصلة العشرية عند ضياعها).

تحسينات هذه النسخة (التواقيع والقواعد القديمة محفوظة كما هي):
  1) مطابقة الاسم على مستوى "الكلمات" لا الصندوق الكامل: تعمل مع صندوق يضم اسمًا وقيمة ووحدة معًا.
  2) مطابقة متدرجة: تطابق تام (كالأصل) ← تصحيح التباس الحروف (0/O و1/l/I و5/S) ← تطابق تقريبي حذر.
  3) فصل القيمة الملتصقة بالوحدة أو بعلامة H/L (38.2mmHg ، 17.9H) وبالاسم (pH7.41).
  4) دمج النقطة العشرية المفصولة (7 + .41 بدل قراءة 7 خطأ).
  5) دمج نتائج المحاولات: كل تحليل يأخذ أفضل قراءة له عبر كل المحاولات بدل محاولة واحدة فقط.
  6) محاولة ثانية بإعدادات كشف أكثر حساسية، وقلب ألوان الصور الداكنة (شاشات الأجهزة) تلقائيًا.
  7) مرادفات أكثر لأسماء الأجهزة الشائعة (CBC / كيمياء / سيولة / غازات الدم).
"""

import math
import os
import re
import sys
import tempfile
import threading

# تأجيل تحميل المحرك الثقيل (EasyOCR + PyTorch + OpenCV) حتى أول عملية قراءة،
# حتى لا تتأخر واجهة البرنامج عند الإقلاع على الأجهزة الضعيفة.
cv2 = None
np = None
easyocr = None


def _ensure_engine():
    """تحميل cv2/numpy/EasyOCR عند الحاجة فقط (يوفّر ثواني من زمن الإقلاع)."""
    global cv2, np, easyocr
    if easyocr is not None:
        return
    import cv2 as _cv2
    import numpy as _np
    import easyocr as _easyocr

    cv2, np, easyocr = _cv2, _np, _easyocr


from lab_values import (
    INTEGER_TESTS,
    NO_DECIMALS,
    canon,
    split_ref,
)
# المرادفات وأسماء البحث في ملف خفيف مستقل حتى لا تحتاج الواجهة تحميل OCR كامل
from lab_names import SYNONYMS, _SKIP_GROUPS, build_candidate_names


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
# OCR والاستخراج
# ============================================================
NUM_RE = re.compile(r"^[<>+-]?\d+(?:[.,]\d+)?$")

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

AUTO_INVERT_DARK = True          # قلب ألوان الصور التي نصها فاتح على خلفية داكنة (شاشات الأجهزة)
PHOTO_MODE = True                # صور الكاميرا الكبيرة (> PHOTO_MIN_SIDE) تُنعَّم أفقيًا وتُصغَّر بالمتوسط (يذيب خطوط المويريه)
PHOTO_MIN_SIDE = 3000
PHOTO_STRONG = (2.2, 2300.0)     # (سيجما أفقية، الضلع الأطول المستهدف): المحاولات 1 و3
PHOTO_LIGHT = (1.2, 4000.0)      # للمحاولات 2 و4 (تنويع بدل تكرار نفس المعالجة: دقة أعلى للنصوص الكبيرة)
ENABLE_RECOVERY_PROFILE = True   # المحاولة الثانية تستخدم إعدادات كشف أكثر حساسية (False = نفس إعدادات الأصل)
RECOVERY_READTEXT = {"text_threshold": 0.6, "low_text": 0.3, "width_ths": 0.4}
MAX_PHRASE_TOKENS = 8            # أقصى عدد كلمات لاسم تحليل
FUZZY_MIN_LEN = 6                # التطابق التقريبي لا يعمل على الأسماء الأقصر من هذا (يمنع MCH ≈ MCHC)
MERGE_CONF_MARGIN = 0.15         # لاستبدال قيمة محاولة سابقة يجب أن تتفوق ثقة الجديدة بهذا الهامش


def get_reader():
    global READER
    if READER is None:
        _ensure_engine()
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


def _is_light_text_on_dark(gray) -> bool:
    """خلفية داكنة غالبة (الوسيط منخفض) مع نسبة بكسلات ساطعة بعيدة عنها = نص فاتح.
    الصورة الضعيفة الإضاءة لورقة عادية لا تُقلب لأن نصها أغمق من خلفيتها لا أفتح."""
    try:
        sample = gray[::4, ::4] if gray.size > 400_000 else gray
        med = float(np.median(sample))
        p97 = float(np.percentile(sample, 97))
        return med < 90 and (p97 - med) > 70
    except Exception:
        return False


def _imread_any(image_path: str):
    """قراءة الصورة حتى لو كان اسمها عربيًا (cv2.imread يفشل مع المسارات غير الإنجليزية على ويندوز)."""
    if image_path.isascii():
        try:
            img = cv2.imread(image_path)
            if img is not None:
                return img
        except Exception:
            pass
    try:
        data = np.fromfile(image_path, dtype=np.uint8)
        return cv2.imdecode(data, cv2.IMREAD_COLOR) if data.size else None
    except Exception:
        return None


def preprocess_image(image_path: str, rotate_code=None, upscale: bool = False, deskew=None):
    img = _imread_any(image_path)
    if img is None:
        raise ValueError(f"تعذر قراءة الصورة من المسار: {image_path}")
    if rotate_code is not None:
        img = cv2.rotate(img, rotate_code)

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # تصحيح الميل اختياري: يُفعّل من الواجهة عند الحاجة للصور المائلة فقط
    use_deskew = ENABLE_DESKEW if deskew is None else bool(deskew)
    if use_deskew:
        gray = _deskew(gray)

    # شاشات الأجهزة: نص فاتح على خلفية داكنة. EasyOCR أدق مع نص داكن على خلفية فاتحة.
    if AUTO_INVERT_DARK and _is_light_text_on_dark(gray):
        gray = cv2.bitwise_not(gray)

    h, w = gray.shape[:2]
    if PHOTO_MODE and max(h, w) > PHOTO_MIN_SIDE:
        # تصوير شاشة بالكاميرا: شبكة البكسلات تظهر كخطوط رأسية دقيقة (moiré) تُقرأ أرقامًا (1 و7) أو تكسر النقطة العشرية.
        # تنعيم أفقي خفيف ثم تصغير بمتوسط المساحة يذيبها دون أن يضيّع الأرقام.
        sigma, target = PHOTO_LIGHT if upscale else PHOTO_STRONG
        gray = cv2.GaussianBlur(gray, (0, 0), sigmaX=sigma, sigmaY=0.8)
        k = target / float(max(h, w))
        gray = cv2.resize(gray, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    else:
        # تكبير الصور الصغيرة لتحسين قراءة الأرقام (بحد أقصى 3000 بكسل للضلع الأطول)
        scale = min(2.0, 3000.0 / max(h, w)) if upscale else 1.0
        if scale > 1.05:
            gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)

    denoised = cv2.bilateralFilter(gray, 7, 50, 50)
    clahe = cv2.createCLAHE(clipLimit=1.8, tileGridSize=(8, 8))
    return clahe.apply(denoised)


def _readtext(processed, opts=None):
    reader = get_reader()
    if opts:
        try:
            return reader.readtext(processed, detail=1, **opts)
        except TypeError:
            pass  # نسخة EasyOCR لا تدعم أحد الخيارات: نرجع للإعدادات الافتراضية
    return reader.readtext(processed, detail=1)


def ocr_boxes(processed, opts=None) -> list[dict]:
    """قراءة النص مع إحداثيات كل صندوق، وفصل الصندوق الذي يضم اسمًا ورقمًا معًا."""
    items = []
    for bbox, text, conf in _readtext(processed, opts):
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


# ---------- تقسيم الصناديق إلى كلمات (للمطابقة الأدق) ----------
_GLUED_NAME_NUM_RE = re.compile(r"([A-Za-z]{2,}[%#]?)([<>]?\d+[.,]\d+)")
# يُفصل الرقم عن ما يليه فقط إذا كان الباقي وحدة أو Flag معروفة (38.2mmHg ، 12.5g/dL ، 17.9H ، 63.9%)
# وليس أي حروف (1onized = Ionized مشوّهة، وليست رقم 1 + وحدة)
_UNIT_TAIL = (r"(?:[HLhl]{1,2}|%|[A-Za-zµ]{1,6}/[A-Za-zµ0-9^]{1,6}|mm[Hh]g|mmol|mEq|[mnuµp]g|fL|fl|"
              r"[Ss]ec|IU|[Uu]|[Gg]|[mM][Ll]|[dD][Ll]|[uµ][Ll])")
_GLUED_NUM_UNIT_RE = re.compile(r"([<>]?\d+(?:[.,]\d+)?)(" + _UNIT_TAIL + ")")
_CONFUSABLE = str.maketrans({"o": "0", "l": "1", "i": "1", "|": "1", "!": "1", "s": "5"})
_TOKEN_CACHE = {"boxes": None, "n": -1, "tokens": [], "phrases": []}
_TOKEN_LOCK = threading.Lock()


_SPACED_DECIMAL_RE = re.compile(r"(?<=\d)\s*[.,]\s+(?=\d)|(?<=\d)\s+[.,]\s*(?=\d)")


def _collapse_spaced_decimals(text: str) -> str:
    """الخطوط ذات العرض الثابت في شاشات الأجهزة تجعل EasyOCR يقرأ 5.81 هكذا '5. 81' و8.8 هكذا '8 . 8'."""
    return _SPACED_DECIMAL_RE.sub(".", text or "")


def _canon2(s: str) -> str:
    """canon + توحيد الحروف المتشابهة في OCR (0/o ، 1/l/i ، 5/s) للمقارنة المتسامحة."""
    return canon(s).translate(_CONFUSABLE)


def _kind(key: str) -> tuple:
    return ("%" in key, "#" in key)


def _lev(a: str, b: str, limit: int) -> int:
    """مسافة Levenshtein مع قطع مبكر عند تجاوز الحد."""
    if abs(len(a) - len(b)) > limit:
        return limit + 1
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        if min(cur) > limit:
            return limit + 1
        prev = cur
    return prev[-1]


def _split_glued(word: str) -> list[str]:
    """يفصل الكلمة الملتصقة فقط عندما تعجز clean_num عن قراءتها كرقم كامل
    (وهذا يحمي حالات مثل 1O التي تُقرأ 10)."""
    if clean_num(word) is not None:
        return [word]
    m = _GLUED_NAME_NUM_RE.fullmatch(word) or _GLUED_NUM_UNIT_RE.fullmatch(word)
    return [m.group(1), m.group(2)] if m else [word]


def _tokenize(boxes: list[dict]) -> list[dict]:
    """كل صندوق → كلمات بإحداثيات أفقية تقديرية (تناسبًا مع عدد الحروف). first = أول كلمة في الصندوق."""
    toks = []
    for bi, b in enumerate(boxes):
        text = _collapse_spaced_decimals(b["text"])
        n = max(len(text), 1)
        w = b["x1"] - b["x0"]
        first = True
        for m in re.finditer(r"\S+", text):
            sx0 = b["x0"] + w * m.start() / n
            sx1 = b["x0"] + w * m.end() / n
            pieces = _split_glued(m.group())
            if len(pieces) == 2:
                cut = sx0 + (sx1 - sx0) * len(pieces[0]) / (len(pieces[0]) + len(pieces[1]))
                spans = [(sx0, cut), (cut, sx1)]
            else:
                spans = [(sx0, sx1)]
            for piece, (a, c) in zip(pieces, spans):
                toks.append({"text": piece, "x0": a, "x1": c, "yc": b["yc"], "h": b["h"],
                             "conf": float(b.get("conf", 0.0) or 0.0), "box": bi, "first": first,
                             "src": b.get("src", "")})
                first = False
    return toks


def _build_phrases(toks: list[dict]) -> list[dict]:
    """كل عبارة ممكنة لاسم تحليل: تبدأ عند أول كلمة في صندوق وتمتد حتى MAX_PHRASE_TOKENS كلمات في نفس السطر."""
    phrases = []
    for i, t in enumerate(toks):
        if not t["first"] or STAR_TOKEN_RE.fullmatch(t["text"]):
            continue
        tol = max(t["h"], 10)
        parts, has_num = [], False
        for j in range(i, min(len(toks), i + MAX_PHRASE_TOKENS)):
            tj = toks[j]
            if j > i:
                prev = toks[j - 1]
                if abs(tj["yc"] - t["yc"]) > tol * 0.6:
                    break
                if tj["x0"] < prev["x0"]:
                    break
                if tj["box"] != prev["box"] and tj["x0"] - prev["x1"] > tol * 3:
                    break
                if STAR_TOKEN_RE.fullmatch(tj["text"]):
                    break
            parts.append(tj["text"])
            has_num = has_num or clean_num(tj["text"]) is not None
            raw = " ".join(parts)
            phrases.append({"i": i, "j": j, "raw": raw, "key": canon(raw),
                            "key2": _canon2(raw), "has_num": has_num})
    return phrases


def _get_structures(boxes: list[dict]):
    with _TOKEN_LOCK:
        c = _TOKEN_CACHE
        if c["boxes"] is boxes and c["n"] == len(boxes):
            return c["tokens"], c["phrases"]
        toks = _tokenize(boxes)
        phrases = _build_phrases(toks)
        c.update(boxes=boxes, n=len(boxes), tokens=toks, phrases=phrases)
        return toks, phrases


def _find_phrases(level: int, cand: str, phrases: list[dict], others) -> list[dict]:
    """level 0 = تطابق تام كالأصل ، 1 = بعد توحيد الحروف المتشابهة ، 2 = تقريبي (حرف واحد، أو اثنان في الأسماء الطويلة).
    المستويان 1 و2 لا يقبلان عبارة تساوي اسم تحليل آخر في القائمة (others) ولا عبارة فيها أرقام."""
    ck = canon(cand)
    if not ck:
        return []
    if level == 0:
        return [p for p in phrases if p["key"] == ck]
    ck2 = _canon2(cand)
    if level == 1:
        return [p for p in phrases
                if not p["has_num"] and (others is None or p["key"] not in others)
                and p["key"] != ck
                and (p["key2"] == ck2
                     or (p["raw"][:1] in "Il|1!¦" and len(p["raw"]) > 3 and canon(p["raw"][1:]) == ck))]
    if len(ck2) < FUZZY_MIN_LEN and "%" not in ck and "#" not in ck:
        return []
    limit = 1 if len(ck2) < 12 else 2
    scored = []
    for p in phrases:
        k2 = p["key2"]
        pk = p["key"]
        # OCR كثيرًا ما يقرأ علامة % حرفًا (S أو R أو 8) في أسماء NEUTS/LYMPHS/EOR...
        if ck.endswith("%") and pk and pk[-1] in "sr8" and not pk.endswith(("%", "#")):
            pk = pk[:-1] + "%"
        if (p["has_num"] or abs(len(k2) - len(ck2)) > limit or k2[:1] != ck2[:1]
                or _kind(pk) != _kind(ck)
                or (others is not None and p["key"] in others)):
            continue
        d = _lev(k2, ck2, limit)
        if 0 < d <= limit:
            scored.append((d, len(k2), p))
    scored.sort(key=lambda x: (x[0], x[1]))
    return [p for _d, _l, p in scored]


_DECIMAL_TAIL_RE = re.compile(r"[.,]?\d{1,3}")


def _is_continuation_tok(o: dict, name_box: int) -> bool:
    """تكملة الاسم: (EDTA) أو (Hb) دائمًا؛ والكلمات Serum/Total/Ionized فقط إذا كانت في صندوق منفصل
    (داخل نفس الصندوق مثل 'Calcium Ionized 1.2' تعني تحليلًا آخر فلا تُتخطى)."""
    s = o["text"].strip()
    if s.startswith("(") or s.endswith(")"):
        return True
    return canon(s) in _SKIP_GROUPS and o["box"] != name_box


_POWER_OF_TEN_RE = re.compile(r"10\d{0,3}")


def _repair_stray_digit(num: str, pieces: list[str], explicit_dot: bool = False):
    """الأجهزة تطبع علامة بعد الرقم (* أو - أو +) وخطًا فاصلًا بين الأعمدة، وEasyOCR يقرؤها أحيانًا رقم 1،
    كما يقرأ النقطة العشرية الصغيرة 1 أحيانًا. نصلح فقط الأنماط البنيوية الواضحة ونخفض الثقة ليراجعها المستخدم:
      - ثلاث منازل عشرية أو أكثر وآخرها 1 (0.041 ← 0.04: النجمة قُرئت 1)
      - جزءان: الأول 3 أرقام فأكثر وينتهي بـ1 والثاني رقم واحد (751 + 7 ← 75.7: النقطة قُرئت 1)
    يرجع (القيمة، سقف الثقة أو None، ملاحظة)."""
    if (not explicit_dot and len(pieces) == 2 and re.fullmatch(r"\d{2,}1", pieces[0])
            and re.fullmatch(r"\d", pieces[1])):
        return f"{pieces[0][:-1]}.{pieces[1]}", 0.45, "النقطة قُرئت 1"
    if not explicit_dot and len(pieces) == 2 and re.fullmatch(r"\d1", pieces[1]):
        return num, 0.5, "آخر رقم قد يكون خط الجدول الفاصل"
    if "." in num:
        whole, dec = num.split(".", 1)
        if len(dec) >= 3:
            if dec.endswith("1"):
                return f"{whole}.{dec[:-1]}", 0.5, "علامة/خط الجدول قُرئ 1"
            return num, 0.4, "منازل عشرية أكثر من المعتاد"
    return num, None, ""


def _read_value_after(toks: list[dict], ph: dict, page_w: float, integer_ok: bool = False):
    """قراءة الصف إلى اليمين من نهاية الاسم بنفس قواعد الأصل. يرجع ('value', num, raw, conf) أو ('blocked',)
    (نجوم/NA/وحدة/بعيد = نهائي) أو ('foreign',) (نص غريب) أو ('none',)."""
    if STAR_TAIL_RE.search(ph["raw"]):
        return ("blocked",)  # نجوم ملتصقة بالاسم: HGB***
    b = toks[ph["j"]]
    name_conf = min(toks[k]["conf"] for k in range(ph["i"], ph["j"] + 1))
    max_gap = MAX_VALUE_GAP * page_w if page_w else float("inf")
    # الأسماء القصيرة جدًا (Na / K / pH) تُطابق كلمات "NA" كثيرة في الشاشة،
    # فنُقيد المسافة الأفقية حتى لا تُؤخذ قيمة من عمود آخر بعيد.
    # ملفات TXT/PDF النصية أعمدةها متباعدة بمسافات عريضة مقصودة، فنستخدم المسافة العامة
    # حتى لا يُرفض رقم الصف الصحيح (Na ← 128) بحجة أنه بعيد.
    if len(canon(ph["raw"])) <= 2 and b.get("src") != "text":
        max_gap = min(max_gap, max(b["h"], 10) * 6.0)
    tol = max(b["h"], 10) * 0.9
    cands = [
        o for k, o in enumerate(toks)
        if not (ph["i"] <= k <= ph["j"])
        and o["x0"] >= b["x1"] - 5
        and abs(o["yc"] - b["yc"]) <= tol
    ]
    # عمود القيمة هو الأقرب أفقياً للاسم؛ نختار داخله الصف الأقرب رأسياً فقط،
    # حتى لا نأخذ رقم صف مجاور (4.17 بدل 4.62) ولا رقم جدول آخر على اليمين.
    # الاعتماد على الأرقام فقط في اختيار الصف يمنع الوحدة (%) من جذب صف آخر.
    if cands:
        numeric = [o for o in cands
                   if clean_num(o["text"].strip()) is not None
                   or re.fullmatch(r"\d+[.,]", o["text"].strip())]
        pool = numeric or cands
        min_x = min(o["x0"] for o in pool)
        col = [o for o in pool if o["x0"] <= min_x + max(20.0, page_w * 0.01)]
        anchor = min(col, key=lambda o: abs(o["yc"] - b["yc"]))
        row = sorted((o for o in cands
                      if abs(o["yc"] - anchor["yc"]) <= max(6.0, anchor["h"] * 0.6)),
                     key=lambda o: o["x0"])
    else:
        row = []
    for i, o in enumerate(row):
        t = o["text"].strip()
        if STAR_TOKEN_RE.fullmatch(t) or NA_TOKEN_RE.fullmatch(t) or UNIT_RE.search(t):
            return ("blocked",)  # نجوم / NA / وحدة قبل أي رقم = لا توجد قيمة
        num = clean_num(t)
        dot_after = False
        letter_note = ""
        if num is None:
            m = re.fullmatch(r"(\d+)[.,]", t)  # '5.' : رقم تلته نقطة والكسر في الخانة التالية
            if m:
                num, dot_after = m.group(1), True
        if num is None:
            # أرقام قُرئت حروفًا بعد النقطة: 0.AA ← 0.44
            m2 = re.fullmatch(r"(\d+)[.,]([A-Za-z]{1,3})", t)
            if m2:
                frac = m2.group(2).upper().translate(str.maketrans("AOISBZGT", "40158267"))
                if frac.isdigit():
                    num = f"{m2.group(1)}.{frac}"
                    letter_note = "حروف بدل أرقام"
        if num is None:
            # خانة Flag: رمز بلا أرقام (H / L / * / - / +). نص فيه أرقام لا يُعدّ Flag (مثل '5.' المفصولة)
            if (len(t) <= FLAG_MAX_LEN and not re.search(r"\d", t)) or _is_continuation_tok(o, b["box"]):
                continue
            return ("foreign",)  # نص غريب = الخانة فارغة
        if o["x0"] - b["x1"] > max_gap:
            return ("blocked",)  # رقم بعيد جدًا: غالبًا من جدول آخر
        if re.fullmatch(r"0\d+(?:\.\d+)?", num):
            return ("foreign",)  # 040 / 05: صفر بادئ بلا نقطة = قراءة مشوّهة (مثل 040si) لا قيمة

        raw_used = t
        pieces = [num]
        value_conf = o["conf"]
        if letter_note:
            value_conf = min(value_conf, 0.5)
            raw_used = f"{t}  [صُحّح: {letter_note}]"
        if "." not in num and i + 1 < len(row):
            nxt = row[i + 1]
            n2 = nxt["text"].strip()
            after = row[i + 2]["text"].strip() if i + 2 < len(row) else ""
            # الرقم التالي جزء من وحدة مثل 10 + ^3/uL فقط إذا كان قوة 10 يليها وحدة، أو تلاه ^
            unit_follows = after.startswith("^") or (
                bool(_POWER_OF_TEN_RE.fullmatch(n2)) and bool(UNIT_RE.search(after)))
            frag = ""
            if (_DECIMAL_TAIL_RE.fullmatch(n2) and (dot_after or not unit_follows)
                    and nxt["x0"] - o["x1"] <= max(o["h"], 10) * 1.0):
                frag = n2.lstrip(".,")
                raw_used = f"{t} + {n2}"
            elif n2 in (".", ",", "_") and not dot_after:
                # النقطة قُرئت شرطة/سطرًا فاصلًا: 84 _ 7  ← 84.7 (مع تخطي ضوضاء منخفضة الثقة)
                j = i + 2
                while j < len(row) and j <= i + 4:
                    t3 = row[j]["text"].strip()
                    if re.fullmatch(r"\d{1,3}", t3):
                        if row[j]["conf"] < 0.3 and j + 1 < len(row):
                            j += 1  # رقم منخفض الثقة غالبًا ضوضاء/تكرار للحرف نفسه
                            continue
                        if row[j]["x0"] - o["x1"] <= max(o["h"], 10) * 1.8:
                            frag = t3
                            raw_used = f"{t} + {n2} + {t3}"
                        break
                    if not (len(t3) <= 2 and row[j]["conf"] < 0.3):
                        break
                    j += 1
            if frag:
                pieces = [num, frag]
                num = f"{num}.{frag}"
                value_conf = min(value_conf, nxt["conf"])
        num, cap, note = _repair_stray_digit(num, pieces, dot_after)
        if not note and "." not in num and len(num) >= 3 and not integer_ok:
            cap, note = 0.45, "رقم بلا نقطة عشرية (قد تكون النقطة ضاعت)"
        if note:
            fixed = num != ".".join(pieces) and num != "".join(pieces) and cap in (0.45, 0.5) and "ضاعت" not in note
            raw_used += f"  [صُحّح: {note}]" if fixed else f"  [تنبيه: {note}]"
            value_conf = min(value_conf, cap)
        return ("value", num, raw_used, min(name_conf, value_conf))
    return ("none",)


def _scan_boxes(test_name: str, boxes: list[dict], others=None) -> tuple[str, bool, str, float]:
    """مطابقة الاسم ثم قراءة الصف إلى اليمين بنفس قواعد النسخة الأصلية:
    - تُتخطى فقط خانة Flag القصيرة (H وL) وتكملة الاسم مثل (EDTA).
    - نجوم أو NA أو وحدة قبل أي رقم، أو نص غريب، أو رقم بعيد جدًا (من جدول آخر) = لا توجد قيمة.
    - دمج رقمين متجاورين فقدت بينهما النقطة (14 + 601 -> 14.601 ، 7 + .41 -> 7.41).
    الجديد: المطابقة على مستوى الكلمات وعلى 3 مستويات (تام ← حروف متشابهة ← تقريبي). عند وجود الاسم في مستوى
    لا نصعد للمستوى التالي. يرجع (القيمة، blocked، النص الخام، ثقة OCR): blocked=True إذا كان التحليل موجودًا بلا قيمة."""
    if not boxes:
        return "", False, "", 0.0
    toks, phrases = _get_structures(boxes)
    page_w = max((o["x1"] for o in boxes), default=0)
    blocked = False
    cands = build_candidate_names(test_name)
    keys = {canon(c) for c in cands}
    integer_ok = bool(keys & NO_DECIMALS) or any(k in INTEGER_TESTS for k in keys)

    for level in (0, 1, 2):
        settled = False  # وُجد الاسم وحُسم أمره (نجوم/NA/وحدة أو صف فارغ): لا نصعد لمستوى أوسع
        for cand in cands:
            for ph in _find_phrases(level, cand, phrases, others):
                res = _read_value_after(toks, ph, page_w, integer_ok)
                if res[0] == "value":
                    return res[1], False, res[2], res[3]
                if res[0] == "blocked":
                    blocked = settled = True
                elif res[0] == "foreign":
                    blocked = True  # كالأصل: نص غريب = بلا قيمة، لكن قد يكون الصف لتحليل آخر فنجرّب مستوى أوسع
                else:
                    settled = True
        if settled:
            break
    return "", blocked, "", 0.0


def extract_by_boxes(test_name: str, boxes: list[dict], others=None) -> str:
    return _scan_boxes(test_name, boxes, others)[0]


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


def extract_value(test_name: str, boxes: list[dict], text: str, others=None) -> tuple[str, bool, str, float]:
    """(القيمة، starred، النص الخام، ثقة OCR). إذا وُجد التحليل بلا قيمة (نجوم/NA/خانة فارغة) تكون القيمة فارغة.
    القيمة المأخوذة من النص المدمج (احتياط) تأخذ ثقة محايدة لأنها بلا صناديق.
    others: مفاتيح canon لأسماء التحاليل الأخرى في القالب (تمنع المطابقة التقريبية من خلط تحليلين)."""
    val, blocked, raw, conf = _scan_boxes(test_name, boxes, others)
    if val or blocked:
        return val, blocked, raw, conf
    legacy = extract_legacy(test_name, _collapse_spaced_decimals(text))
    return legacy, False, ("نص مدمج: " + legacy) if legacy else "", (0.6 if legacy else 0.0)


def fix_decimal(val: str, ref: str, name: str = "") -> str:
    """القيمة المقروءة لا تُعدَّل تلقائيًا أبدًا."""
    return val


def suggest_decimal(val: str, ref: str, name: str = "") -> str:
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
    guess = suggest_decimal(val, ref, name)
    if guess != val:
        note += f" أو ربما فُقدت العلامة العشرية ({guess})."
    return note


def _rank(val: str, blocked: bool) -> int:
    return 2 if val else (1 if blocked else 0)


def _merge_state(state: dict, name: str, val: str, blocked: bool, raw: str, conf: float) -> None:
    """يدمج قراءة محاولة جديدة في أفضل قراءة سابقة للتحليل نفسه:
    قيمة > بلا قيمة (نجوم/NA) > لم يُعثر عليه. القيمة لا تستبدل 'بلا قيمة' إلا بثقة معقولة،
    وعند اختلاف قيمتين لا تستبدل القديمة إلا إذا تفوقت ثقة الجديدة بهامش واضح. اتفاق المحاولتين يرفع الثقة."""
    new = {"val": val or "", "blocked": bool(blocked and not val), "raw": raw, "conf": conf}
    cur = state.get(name)
    if cur is None:
        state[name] = new
        return
    r_cur, r_new = _rank(cur["val"], cur["blocked"]), _rank(new["val"], new["blocked"])
    if r_new > r_cur:
        if r_cur == 1 and r_new == 2 and conf < 0.5:
            return
        state[name] = new
    elif r_new == r_cur == 2:
        if new["val"] == cur["val"]:
            cur["conf"] = max(cur["conf"], conf)
        elif conf >= cur["conf"] + MERGE_CONF_MARGIN:
            state[name] = new


# ------------------------------------------------------------------
# ملفات نصية و PDF (بدون OCR إن كان الملف يحتوي نصًا مدمجًا)
# ------------------------------------------------------------------
def _read_text_file(path: str) -> str:
    """قراءة ملف .txt بترميزات ويندوز الشائعة (UTF-8 / UTF-16 / العربية)."""
    with open(path, "rb") as f:
        raw = f.read()
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        encodings = ("utf-16",)
    elif raw.count(b"\x00") > len(raw) // 4:
        # UTF-16 بلا BOM: بايتات ASCII يصاحبها صفر في كل خانة تقريبًا
        encodings = ("utf-16-le", "utf-16-be", "utf-8-sig", "cp1256")
    else:
        encodings = ("utf-8-sig", "cp1256")
    for enc in encodings:
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1", errors="replace")


def read_text_file(path: str) -> str:
    """واجهة عامة لقراءة TXT (تُستخدم في التسجيل التلقائي أيضًا)."""
    return _read_text_file(path)


def _text_boxes(text: str) -> list[dict]:
    """تحويل نص خام إلى صناديق كلمات بإحداثيات تقديرية، ليعمل نفس منطق الاستخراج.

    المسافة بين الكلمات في الملف النصي أعرض من المسافة داخل الصورة، حتى لا يُدمج رقم
    النتيجة مع أول رقم في المدى المرجعي (250 150 - 450 ← 250.150). نص الملف دقيق ولا
    يحتاج ترميم النقطة العشرية المفقودة كما في الصور.
    """
    boxes = []
    line_h = 18.0
    char_w = 8.0
    space_w = char_w * 3.0
    y = 10.0
    for raw_line in str(text or "").splitlines():
        line = raw_line.expandtabs(4)
        if not line.strip():
            y += line_h
            continue
        # موضع أفقي لكل حرف: المسافات تأخذ عرضًا أكبر من الحروف
        positions = []
        x = 0.0
        for ch in line:
            positions.append(x)
            x += space_w if ch.isspace() else char_w
        for m in re.finditer(r"\S+", line):
            start, end = m.start(), m.end()
            boxes.append({
                "text": m.group(),
                "x0": positions[start],
                "x1": positions[end - 1] + char_w,
                "yc": y,
                "h": line_h,
                "conf": 1.0,
                "src": "text",
            })
        y += line_h
    return boxes


def _pdf_boxes(path: str) -> list[dict]:
    """قراءة PDF: النص المدمج إن وُجد، وإلا تحويل الصفحات إلى صور وقراءتها بـ OCR."""
    try:
        import pymupdf
    except ImportError:  # نسخ PyMuPDF الأقدم تُعرّف الوحدة باسم fitz فقط
        import fitz as pymupdf

    doc = pymupdf.open(path)
    try:
        pages = list(doc)
        if not pages:
            return []

        word_pages = [page.get_text("words") for page in pages]
        total_chars = sum(len(str(w[4])) for words in word_pages for w in words)
        if total_chars >= 20:
            boxes = []
            y_offset = 0.0
            for page, words in zip(pages, word_pages):
                for w in words:
                    try:
                        x0, y0, x1, y1 = float(w[0]), float(w[1]), float(w[2]), float(w[3])
                        word = str(w[4]).strip()
                    except (TypeError, ValueError, IndexError):
                        continue
                    if not word:
                        continue
                    boxes.append({
                        "text": word,
                        "x0": x0,
                        "x1": x1,
                        "yc": (y0 + y1) / 2 + y_offset,
                        "h": max(y1 - y0, 8.0),
                        "conf": 1.0,
                    })
                y_offset += float(page.rect.height) + 40.0
            if boxes:
                return boxes

        # PDF مصوّر (سكانر): نرسم كل صفحة كصورة مؤقتة ثم نقرأها بنفس خط OCR
        get_reader()
        boxes = []
        for page_idx, page in enumerate(pages):
            fd, temp_path = tempfile.mkstemp(suffix=".png")
            os.close(fd)
            try:
                pix = page.get_pixmap(dpi=200, colorspace=pymupdf.csRGB, alpha=False)
                pix.save(temp_path)
                processed = preprocess_image(temp_path)
                page_boxes = ocr_boxes(processed)
            finally:
                try:
                    os.remove(temp_path)
                except OSError:
                    pass
            offset = page_idx * 10000.0
            for box in page_boxes:
                item = dict(box)
                item["yc"] = float(item.get("yc", 0.0)) + offset
                boxes.append(item)
        return boxes
    finally:
        doc.close()


def _extract_results_from_boxes(boxes: list[dict], test_names: list[str]):
    """استخراج كل التحاليل من صناديق نصية جاهزة (ملف txt/pdf) بنفس قواعد الصور."""
    cand_keys = {n: {canon(c) for c in build_candidate_names(n)} for n in test_names}
    others_map = {}
    for n in test_names:
        s = set()
        for m, keys in cand_keys.items():
            if m != n:
                s |= keys
        others_map[n] = s - cand_keys[n]

    raw_text = boxes_to_text(boxes)
    state: dict = {}
    for name in test_names:
        val, st, raw_tok, conf = extract_value(name, boxes, raw_text, others_map.get(name))
        _merge_state(state, name, val, st, raw_tok, conf)

    results = {n: state[n]["val"] for n in test_names}
    starred = [n for n in test_names if state[n]["blocked"]]
    sources = {n: state[n]["raw"] for n in test_names}
    confs = {n: state[n]["conf"] for n in test_names}
    return results, raw_text, boxes, starred, sources, confs


def run_ocr_for_tests(image_path: str, test_names: list[str], auto_rotate: bool = True,
                      on_progress=None, max_attempts: int = 4, deskew=None):
    """محاولات متدرجة مع إبلاغ عن التقدم: on_progress(بداية، نهاية، نص المرحلة) بنسب من 0 إلى 1.
    max_attempts: أقصى عدد محاولات قراءة (1..4). الافتراضي 4 = سلوك النسخة الأصلية.
    deskew: تفعيل تصحيح الميل لهذه المحاولة (None = قيمة ENABLE_DESKEW العامة).
    الجديد: نتائج المحاولات تُدمج لكل تحليل على حدة (الأصل كان يأخذ محاولة واحدة كاملة)، والمحاولة الثانية بإعدادات
    كشف أكثر حساسية، ولا يتوقف البحث عند 60% بل عند حسم كل التحاليل أو بعد المحاولتين غير المدوَّرتين.
    يرجع (النتائج، النص الخام، الصناديق، التحاليل بلا قيمة، النص الخام المأخوذ لكل تحليل، ثقة كل تحليل)."""
    def progress(a, b, text):
        if on_progress:
            on_progress(a, b, text)

    ext = os.path.splitext(str(image_path or "").lower())[1]
    if ext in (".txt", ".pdf"):
        progress(0.0, 0.15, "قراءة الملف...")
        if ext == ".txt":
            boxes = _text_boxes(_read_text_file(image_path))
        else:
            boxes = _pdf_boxes(image_path)
        progress(0.15, 0.95, "تحليل النتائج...")
        result = _extract_results_from_boxes(boxes, test_names)
        progress(1.0, 1.0, "اكتمل الاستخراج")
        return result

    progress(0.0, 0.10, "تحميل محرك القراءة...")
    get_reader()

    recovery = RECOVERY_READTEXT if ENABLE_RECOVERY_PROFILE else None
    attempts = [(None, False, None), (None, True, recovery)]
    if auto_rotate:
        attempts += [(cv2.ROTATE_90_CLOCKWISE, False, None), (cv2.ROTATE_90_CLOCKWISE, True, recovery)]
    try:
        limit = int(max_attempts)
    except (TypeError, ValueError):
        limit = 4
    attempts = attempts[:max(1, min(4, limit))]

    # مفاتيح أسماء كل تحليل: تمنع المطابقة التقريبية من اعتبار صف تحليل آخر في القالب هو هذا التحليل
    cand_keys = {n: {canon(c) for c in build_candidate_names(n)} for n in test_names}
    others_map = {}
    for n in test_names:
        s = set()
        for m, keys in cand_keys.items():
            if m != n:
                s |= keys
        others_map[n] = s - cand_keys[n]

    total_attempts = len(attempts)
    span = 0.90 / total_attempts
    state: dict = {}
    best = None  # (نص خام، صناديق، عدد المحسوم في المحاولة)
    for idx, (rot, up, opts) in enumerate(attempts):
        base = 0.10 + idx * span
        tag = f"المحاولة {idx + 1} من {total_attempts}"

        progress(base, base + span * 0.10, f"{tag}: تجهيز الصورة...")
        processed = preprocess_image(image_path, rotate_code=rot, upscale=up, deskew=deskew)

        progress(base + span * 0.10, base + span * 0.85, f"{tag}: قراءة النص (OCR)...")
        boxes = ocr_boxes(processed, opts)

        progress(base + span * 0.85, base + span, f"{tag}: تحليل النتائج...")
        legacy_text = " ".join(b["text"] for b in boxes)
        attempt_resolved = 0
        for name in test_names:
            val, st, raw_tok, conf = extract_value(name, boxes, legacy_text, others_map.get(name))
            if val or st:
                attempt_resolved += 1
            _merge_state(state, name, val, st, raw_tok, conf)

        if best is None or attempt_resolved > best[2]:
            best = (boxes_to_text(boxes), boxes, attempt_resolved)

        resolved = sum(1 for n in test_names if state[n]["val"] or state[n]["blocked"])
        if resolved == len(test_names):
            break
        # بعد المحاولتين غير المدوَّرتين: لا فائدة من التدوير إذا قُرئ نص كافٍ (قاعدة الأصل)
        if rot is None and idx >= 1:
            if resolved >= max(1, int(len(test_names) * 0.6)) or len(boxes) > 40:
                break

    progress(1.0, 1.0, "اكتمل الاستخراج")
    results = {n: state[n]["val"] for n in test_names}
    starred = [n for n in test_names if state[n]["blocked"]]
    sources = {n: state[n]["raw"] for n in test_names}
    confs = {n: state[n]["conf"] for n in test_names}
    return results, best[0], best[1], starred, sources, confs
