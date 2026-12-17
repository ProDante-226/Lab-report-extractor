# -*- coding: utf-8 -*-
"""توليد وطباعة ملصقات باركود طلبات المعمل (Code 128).

الوحدة الواحدة = ملصق واحد برقم معمل مستقل (باركود فريد)، ويُحفظ الرقم في
سجل المريض الخاص بتلك الوحدة. يعيد استخدام نفس ملف العداد وإعدادات
الطابعة والمقاس المستخدمة في barcode_2.py حتى تبقى الأكواد متسلسلة.
"""

import json
import os
import sys
import threading
from datetime import datetime

import barcode
from PIL import Image, ImageDraw, ImageFont, ImageWin

try:
    import win32print
    import win32ui

    HAS_WIN32 = True
except ImportError:
    HAS_WIN32 = False

try:
    import arabic_reshaper
    from bidi.algorithm import get_display

    HAS_ARABIC_SHAPER = True
except ImportError:
    HAS_ARABIC_SHAPER = False


SEQ_DIGITS = 6                       # YYMM + 6 أرقام = 10 أرقام
LABEL_W, LABEL_H = 720, 400          # أبعاد صورة الملصق قبل التحويل لدقة الطابعة
DEFAULT_LABEL_MM = (50.0, 28.0)      # عرض/طول الملصق الافتراضي
DEFAULT_DPI = (203, 203)             # دقة أغلب طابعات الملصقات
COUNTER_FILE_NAME = "barcode_counter.json"
SETTINGS_FILE_NAME = "label_settings.json"

_lock = threading.Lock()

# نوع العينة لكل وحدة (يمكن تعديله لاحقًا من إعدادات الملصق)
UNIT_SAMPLE_TYPES = {
    "Hematology": "Edt Bl",
    "Chemistry": "Serum",
    "Virology": "Serum",
    "Coagulation": "Cit Bl",
    "Bacteriology": "Sample",
    "Pathology": "Tissue",
    "Serology": "Serum",
    "Hormones&Tumers": "Serum",
    "Imm.Histo": "Tissue",
    "Immunology2": "Serum",
    "Microbiology": "Sample",
    "Mol.Biology": "Plasma",
    "Other": "Sample",
}

# استنتاج نوع العينة من اسم المجموعة (يُفحص بالترتيب: الأخص أولًا)
PANEL_SAMPLE_HINTS = (
    ("urine", "Urine"),
    ("stool", "Stool"),
    ("sputum", "Sputum"),
    ("pleural", "Fluid"),
    ("pericardial", "Fluid"),
    ("ascitic", "Fluid"),
    ("pus", "Pus"),
    ("blood culture", "Blood"),
    ("cbc", "Edt Bl"),
    ("blood picture", "Edt Bl"),
    ("platelet", "Cit Bl"),
    ("tlc", "Edt Bl"),
    ("blood gas", "Hep Bl"),
    ("abg", "Hep Bl"),
    ("ptt", "Cit Bl"),
    ("inr", "Cit Bl"),
    ("sugar", "Serum"),
    ("hiv", "Serum"),
    ("hcv", "Serum"),
    ("hbsag", "Serum"),
    ("ena", "Serum"),
    ("pcr", "Plasma"),
    ("culture", "Sample"),
)


def app_dir(base_dir=None) -> str:
    """مجلد التطبيق الذي تُحفظ بجانبه ملفات العداد والإعدادات."""
    if base_dir:
        return os.path.abspath(base_dir)
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


# ---------- العداد ----------
def _counter_path(base_dir=None) -> str:
    return os.path.join(app_dir(base_dir), COUNTER_FILE_NAME)


def load_counter(base_dir=None) -> dict:
    path = _counter_path(base_dir)
    if not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_counter(data: dict, base_dir=None) -> None:
    path = _counter_path(base_dir)
    folder = os.path.dirname(path)
    if folder and not os.path.isdir(folder):
        os.makedirs(folder, exist_ok=True)
    tmp_path = path + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(tmp_path, path)


def _yymm_prefix() -> str:
    return datetime.now().strftime("%y%m")


def peek_next_code(base_dir=None) -> str:
    """الكود التالي دون استهلاكه."""
    prefix = _yymm_prefix()
    data = load_counter(base_dir)
    next_seq = int(data.get(prefix, 0) or 0) + 1
    return f"{prefix}{next_seq:0{SEQ_DIGITS}d}"


def next_code(consume: bool = True, base_dir=None) -> str:
    """كود جديد فريد (YYMM + 6 أرقام). consume=False يعيد المتوقع دون حفظ."""
    with _lock:
        prefix = _yymm_prefix()
        data = load_counter(base_dir)
        next_seq = int(data.get(prefix, 0) or 0) + 1
        if consume:
            data[prefix] = next_seq
            save_counter(data, base_dir)
        return f"{prefix}{next_seq:0{SEQ_DIGITS}d}"


def current_prefix() -> str:
    """بادئة الشهر الحالية (YYMM) المرتبطة بملف العداد."""
    return _yymm_prefix()


def code_seq(code: str, prefix: str = "") -> int:
    """استخراج الرقم التسلسلي من كود الباركود (0 إن لم يكن بالصيغة المتوقعة)."""
    text = str(code or "").strip()
    prefix = str(prefix or "").strip() or _yymm_prefix()
    if text.startswith(prefix):
        suffix = text[len(prefix):]
        if suffix.isdigit():
            return int(suffix)
    return 0


def bump_counter(prefix: str, seq: int, base_dir=None) -> None:
    """رفع العداد المحلي إلى آخر رقم محجوز في قاعدة البيانات حتى لا يقلّ عنه لاحقًا."""
    prefix = str(prefix or "").strip() or _yymm_prefix()
    try:
        seq = int(seq)
    except (TypeError, ValueError):
        return
    if seq <= 0:
        return
    with _lock:
        data = load_counter(base_dir)
        current = int(data.get(prefix, 0) or 0)
        if seq > current:
            data[prefix] = seq
            save_counter(data, base_dir)


# ---------- إعدادات الملصق والطابعة ----------
def _settings_path(base_dir=None) -> str:
    return os.path.join(app_dir(base_dir), SETTINGS_FILE_NAME)


def load_settings(base_dir=None) -> dict:
    try:
        with open(_settings_path(base_dir), "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_settings(data: dict, base_dir=None) -> None:
    """حفظ إعدادات الملصق (المقاس/الطابعة) مع الإبقاء على القيم الأخرى."""
    path = _settings_path(base_dir)
    with _lock:
        current = load_settings(base_dir)
        current.update({k: v for k, v in (data or {}).items()})
        folder = os.path.dirname(path)
        if folder and not os.path.isdir(folder):
            os.makedirs(folder, exist_ok=True)
        tmp_path = path + ".tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(current, f, indent=2, ensure_ascii=False)
        os.replace(tmp_path, path)


def label_size(base_dir=None) -> tuple:
    data = load_settings(base_dir)
    try:
        width = float(data.get("width_mm", DEFAULT_LABEL_MM[0]))
        height = float(data.get("height_mm", DEFAULT_LABEL_MM[1]))
    except (TypeError, ValueError):
        return DEFAULT_LABEL_MM
    if not (10 <= width <= 200 and 5 <= height <= 200):
        return DEFAULT_LABEL_MM
    return width, height


VIRTUAL_PRINTER_HINTS = ("pdf", "onenote", "anydesk", "xps", "fax")


def is_virtual_printer(name: str) -> bool:
    key = str(name or "").casefold()
    return any(hint in key for hint in VIRTUAL_PRINTER_HINTS)


def printer_names() -> list:
    if not HAS_WIN32:
        return []
    flags = win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS
    try:
        return [info[2] for info in win32print.EnumPrinters(flags)]
    except Exception:
        return []


def select_printer() -> str:
    """اختيار طابعة الملصقات: المحفوظة إن كانت متاحة، ثم أول طابعة حقيقية، ثم الافتراضية."""
    printers = printer_names()
    if not printers:
        return ""
    try:
        saved = str(load_settings().get("printer") or "").strip()
    except Exception:
        saved = ""
    if saved in printers and not is_virtual_printer(saved):
        return saved
    for name in printers:
        if not is_virtual_printer(name):
            return name
    if saved in printers:
        return saved
    try:
        default = default_printer()
    except Exception:
        default = ""
    return default if default in printers else printers[0]


def default_printer() -> str:
    if not HAS_WIN32:
        return ""
    try:
        return win32print.GetDefaultPrinter()
    except Exception:
        return ""


def printing_available() -> bool:
    return HAS_WIN32


# ---------- نصوص وخطوط ----------
def _shape(text: str) -> str:
    if HAS_ARABIC_SHAPER and any("\u0600" <= ch <= "\u06FF" for ch in text):
        return get_display(arabic_reshaper.reshape(text))
    return text


def _load_font(size: int):
    candidates = (
        "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/tahoma.ttf",
        "C:/Windows/Fonts/segoeui.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    )
    for path in candidates:
        if os.path.exists(path):
            try:
                # BASIC يمنع عكس النص العربي مرتين
                return ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.BASIC)
            except Exception:
                continue
    return ImageFont.load_default()


def _fit_font(draw, text: str, size: int, max_w: int, min_size: int = 18):
    font = _load_font(size)
    while size > min_size and draw.textlength(text, font=font) > max_w:
        size -= 2
        font = _load_font(size)
    return font


def sample_type(group_title: str) -> str:
    """نوع العينة المناسب للوحدة أو المجموعة."""
    title = str(group_title or "").strip()
    if not title:
        return "Serum"
    if title in UNIT_SAMPLE_TYPES:
        return UNIT_SAMPLE_TYPES[title]
    key = title.casefold()
    for needle, value in PANEL_SAMPLE_HINTS:
        if needle in key:
            return value
    return "Sample"


def _side_line_metrics(font, size: int) -> tuple:
    """ارتفاع السطر والفجوة بين الأسطر للنص الجانبي الرأسي."""
    try:
        ascent, descent = font.getmetrics()
        line_h = max(1, int(ascent) + int(descent))
    except Exception:
        line_h = max(1, int(size) + 4)
    gap = max(2, int(size) // 6)
    return line_h, gap


def _layout_side_lines(draw, names: list, max_line_w: int, max_block_w: int):
    """توزيع أسماء التحاليل على أسطر رأسية تناسب المساحة الجانبية للملصق."""
    words = []
    for idx, name in enumerate(names):
        parts = str(name or "").strip().split()
        if not parts:
            continue
        if idx < len(names) - 1:
            parts[-1] = parts[-1] + " -"
        words.extend(parts)
    if not words:
        return [], None, 0, 0

    def wrap(font):
        lines, current = [], ""
        for word in words:
            candidate = word if not current else f"{current} {word}"
            if draw.textlength(candidate, font=font) <= max_line_w:
                current = candidate
                continue
            if current:
                lines.append(current)
                current = ""
            if draw.textlength(word, font=font) <= max_line_w:
                current = word
            else:
                buffer = ""
                for ch in word:
                    if buffer and draw.textlength(buffer + ch, font=font) > max_line_w:
                        lines.append(buffer)
                        buffer = ch
                    else:
                        buffer += ch
                current = buffer
        if current:
            lines.append(current)
        return lines

    for size in range(28, 11, -1):
        font = _load_font(size)
        lines = wrap(font)
        line_h, gap = _side_line_metrics(font, size)
        block_w = len(lines) * line_h + max(0, len(lines) - 1) * gap
        if block_w <= max_block_w:
            return lines, font, line_h, gap

    # نص طويل جدًا: أصغر خط مع اقتصار على الأسطر التي تتسع ثم اختصار الباقي
    size = 12
    font = _load_font(size)
    line_h, gap = _side_line_metrics(font, size)
    max_lines = max(1, (max_block_w + gap) // (line_h + gap))
    lines = wrap(font)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        last = lines[-1]
        while last and draw.textlength(last + "…", font=font) > max_line_w:
            last = last[:-1]
        lines[-1] = (last.rstrip() + "…") if last else "…"
    return lines, font, line_h, gap


def _short_unit_tag(unit: str) -> str:
    """اختصار اسم الوحدة عند طوله الزائد على ارتفاع الملصق."""
    text = (
        str(unit or "")
        .replace("Hormones&Tumers", "HORM")
        .replace("Hematology", "HEMA")
        .replace("Chemistry", "CHEM")
        .replace("Coagulation", "COAG")
        .replace("Virology", "VIRO")
        .replace("Bacteriology", "BACT")
        .replace("Pathology", "PATH")
        .replace("Serology", "SERO")
        .replace("Imm.Histo", "IHC")
        .replace("Immunology2", "IMM2")
        .replace("Microbiology", "MICRO")
        .replace("Mol.Biology", "MOL")
        .replace("Other", "OTHER")
    )
    if len(text) > 16:
        text = text[:15].rstrip() + "…"
    return text


# ---------- بيانات المريض في الباركود ----------
def patient_barcode_payload(patient_no: str, name: str = "", when=None) -> str:
    """نص باركود بطاقة المريض: رقم الملف + الوقت (+ الاسم إن كان لاتينيًا).

    Code 128 يقبل الحروف اللاتينية والأرقام فقط، لذا يُهمل الاسم العربي داخل
    الباركود ويُطبع كنص عربي واضح أعلى الملصق.
    """
    stamp = (when or datetime.now()).strftime("%y%m%d%H%M")
    number = "".join(
        ch for ch in str(patient_no or "") if ch.isascii() and ch.isalnum()
    )[:14] or "P"
    latin = "".join(
        ch for ch in str(name or "")
        if ch.isascii() and (ch.isalnum() or ch in " .-_")
    ).strip()
    parts = [number]
    if latin:
        parts.append(latin[:14].replace(" ", "-"))
    parts.append(stamp)
    return "-".join(parts)


def _format_card_date(value: str) -> str:
    """تحويل تاريخ ISO (YYYY-MM-DD...) إلى DD/MM/YYYY لعرضه في بطاقة المريض."""
    text = str(value or "").strip()
    if not text:
        return "-"
    head = text[:10]
    parts = head.split("-")
    if (
        len(parts) == 3
        and len(parts[0]) == 4
        and parts[1].isdigit()
        and parts[2].isdigit()
    ):
        return f"{parts[2]}/{parts[1]}/{parts[0]}"
    return text


def render_patient_label(
    name: str,
    patient_no: str,
    center: str = "",
    payload: str = "",
    national_id: str = "",
    age: str = "",
    sex: str = "",
    doctor: str = "",
    last_test_date: str = "",
    printed_at=None,
    width_mm=None,
    height_mm=None,
    dpi=None,
    module: float = 5.0,
    bar_height: float = 158.0,
) -> Image.Image:
    """ملصق بيانات المريض: بطاقة نصية موسعة بدون باركود.

    يعرض الاسم ورقم المريض والرقم القومي والسن والنوع والجهة والطبيب
    وتاريخ آخر تحليل بدل رسم الباركود. (payload/module/bar_height مُبقاة
    للتوافق مع الاستدعاءات القديمة ولا تُطبع على الملصق.)
    """
    if width_mm is None or height_mm is None:
        width_mm, height_mm = label_size()
    dpi = dpi or DEFAULT_DPI
    try:
        dpi = (int(dpi[0]) or DEFAULT_DPI[0], int(dpi[1]) or DEFAULT_DPI[1])
    except (TypeError, ValueError, IndexError):
        dpi = DEFAULT_DPI

    card = Image.new("RGB", (LABEL_W, LABEL_H), "white")
    draw = ImageDraw.Draw(card)
    left, right = 24, LABEL_W - 24

    def draw_field(x, y, label, value, size=30, max_w=None):
        max_w = max_w or (right - x)
        raw = f"{label}: {str(value or '').strip() or '-'}"
        text = _shape(raw)
        font = _fit_font(draw, text, size, max_w, 18)
        if draw.textlength(text, font=font) > max_w:
            while len(raw) > 1 and draw.textlength(_shape(raw + "…"), font=font) > max_w:
                raw = raw[:-1]
            text = _shape(raw.rstrip() + "…")
        draw.text((x, y), text, fill="black", font=font, anchor="lm")

    # رأس البطاقة: العنوان وتاريخ/وقت الطباعة
    draw.text((left, 38), _shape("بيانات المريض"), fill="black",
              font=_load_font(32), anchor="lm")
    if hasattr(printed_at, "strftime"):
        stamp_text = printed_at.strftime("%d/%m/%Y %H:%M")
    elif str(printed_at or "").strip():
        stamp_text = str(printed_at).strip()
    else:
        stamp_text = datetime.now().strftime("%d/%m/%Y %H:%M")
    if stamp_text:
        draw.text((right, 38), stamp_text, fill="black",
                  font=_load_font(23), anchor="rm")
    draw.line([(left, 68), (right, 68)], fill="black", width=2)

    # الاسم بعرض البطاقة
    draw_field(left, 118, "الاسم", name, size=42, max_w=right - left)
    # رقم المريض والرقم القومي
    draw_field(left, 186, "رقم المريض", patient_no, size=32, max_w=325)
    draw_field(372, 186, "الرقم القومي", national_id, size=32, max_w=324)
    # السن والنوع والجهة/المركز
    draw_field(left, 250, "السن", age, size=30, max_w=125)
    draw_field(165, 250, "النوع", sex, size=30, max_w=135)
    draw_field(325, 250, "الجهة", center, size=30, max_w=371)
    # الطبيب وتاريخ آخر تحليل
    draw_field(left, 314, "الطبيب", doctor, size=30, max_w=325)
    draw_field(372, 314, "آخر تحليل", _format_card_date(last_test_date),
               size=31, max_w=324)
    draw.line([(left, 354), (right, 354)], fill="black", width=1)

    # تحويل الملصق إلى عدد نقاط الطابعة المطابق للمقاس المطلوب
    w = round(float(width_mm) / 25.4 * dpi[0])
    h = round(float(height_mm) / 25.4 * dpi[1])
    card = card.resize((max(1, w), max(1, h)), Image.Resampling.LANCZOS)
    return card.convert("L").point(lambda p: 255 if p > 160 else 0).convert("RGB")


# ---------- الرسم ----------
def render_label(
    name: str,
    patient_no: str,
    code: str,
    unit: str,
    sample: str = "",
    center: str = "",
    flag: str = "H",
    width_mm=None,
    height_mm=None,
    dpi=None,
    module: float = 5.0,
    bar_height: float = 158.0,
    tests=None,
) -> Image.Image:
    """رسم ملصق المريض/الوحدة وإرجاعه كصورة جاهزة للطباعة أو الحفظ.

    tests: أسماء تحاليل المجموعة التي تُكتب رأسياً على يمين الملصق بدل اسم الوحدة.
    """
    if not str(code or "").strip():
        raise ValueError("لا يوجد كود باركود لرسمه.")
    if width_mm is None or height_mm is None:
        width_mm, height_mm = label_size()
    dpi = dpi or DEFAULT_DPI
    try:
        dpi = (int(dpi[0]) or DEFAULT_DPI[0], int(dpi[1]) or DEFAULT_DPI[1])
    except (TypeError, ValueError, IndexError):
        dpi = DEFAULT_DPI

    card = Image.new("RGB", (LABEL_W, LABEL_H), "white")
    draw = ImageDraw.Draw(card)
    left, right = 28, 635

    def text(x, y, value, size=34):
        font = _fit_font(draw, value, size, right - x)
        draw.text((x, y), value, fill="black", font=font, anchor="lm")
        return x + draw.textlength(value, font=font)

    # السطر 1: مربع العلامة + التاريخ والوقت + رقم المريض
    x = left
    if flag:
        draw.rectangle([left, 14, left + 40, 54], outline="black", width=2)
        draw.text((left + 20, 34), flag, fill="black", font=_load_font(30), anchor="mm")
        x = left + 50
    stamp = datetime.now().strftime("%d-%m (%H:%M)")
    number = str(patient_no or "").strip()
    text(x, 34, f"{stamp} - {number}" if number else stamp)

    # السطر 2: نوع العينة - المركز
    sample = str(sample or "").strip()
    center = str(center or "").strip()
    prefix = f"{sample}-" if sample and center else sample
    x = text(left, 76, prefix) if prefix else left
    if center:
        text(x, 76, _shape(center))

    # السطر 3: اسم المريض
    patient_name = str(name or "").strip()
    if patient_name:
        text(left, 118, _shape(patient_name))

    # الباركود: خطوط بعرض بكسلات صحيح لتبقى حادة وقابلة للقراءة
    pattern = barcode.get_barcode_class("code128")(str(code)).build()[0]
    area_x, area_w = 40, 560
    bottom = 148 + float(bar_height)
    code_text = str(code)
    code_font = _fit_font(draw, code_text, 34, area_w)
    draw.text(
        (area_x + area_w // 2, bottom + 34), code_text,
        fill="black", font=code_font, anchor="mm",
    )

    # النص الجانبي رأسياً على يمين الملصق: أسماء تحاليل المجموعة بدل اسم الوحدة
    unit_text = str(unit or "").strip()
    if isinstance(tests, str):
        test_names = [tests.strip()] if tests.strip() else []
    else:
        test_names = [
            str(t or "").strip() for t in (tests or []) if str(t or "").strip()
        ]
    if test_names:
        side_lines, side_font, line_h, gap = _layout_side_lines(
            draw, [_shape(name) for name in test_names], 330, 70
        )
        if side_lines and side_font is not None:
            widths = [draw.textlength(line, font=side_font) for line in side_lines]
            tag_w = max(1, int(max(widths)) + 2)
            tag_h = len(side_lines) * line_h + max(0, len(side_lines) - 1) * gap + 2
            tag = Image.new("RGB", (tag_w, tag_h), "white")
            tdraw = ImageDraw.Draw(tag)
            for idx, line in enumerate(side_lines):
                tdraw.text(
                    (0, idx * (line_h + gap)), line,
                    fill="black", font=side_font, anchor="la",
                )
            rotated = tag.rotate(-90, expand=True)
            side_x = 646 + max(0, (72 - rotated.width) // 2)
            side_y = 36 + max(0, (330 - rotated.height) // 2)
            card.paste(rotated, (side_x, side_y))
    elif unit_text:
        max_tag = LABEL_H - 70
        font = _load_font(28)
        size = 28
        while size > 14 and draw.textlength(unit_text, font=font) > max_tag:
            size -= 2
            font = _load_font(size)
        if draw.textlength(unit_text, font=font) > max_tag:
            unit_text = _short_unit_tag(unit_text)
            font = _load_font(28)
            size = 28
            while size > 12 and draw.textlength(unit_text, font=font) > max_tag:
                size -= 2
                font = _load_font(size)
        box = draw.textbbox((0, 0), unit_text, font=font)
        tag = Image.new("RGB", (box[2] - box[0] + 4, box[3] - box[1] + 4), "white")
        ImageDraw.Draw(tag).text((2 - box[0], 2 - box[1]), unit_text, fill="black", font=font)
        card.paste(tag.rotate(-90, expand=True), (660, 40))

    # تحويل الملصق إلى عدد نقاط الطابعة المطابق للمقاس المطلوب
    w = round(float(width_mm) / 25.4 * dpi[0])
    h = round(float(height_mm) / 25.4 * dpi[1])
    card = card.resize((max(1, w), max(1, h)), Image.Resampling.LANCZOS)
    card = card.convert("L").point(lambda p: 255 if p > 160 else 0).convert("RGB")

    sx, sy = card.width / LABEL_W, card.height / LABEL_H
    n = len(pattern)
    dots = max(1, min(round(float(module) * sx), int(630 * sx // max(1, n))))
    start = max(0, round((area_x + area_w / 2) * sx - dots * n / 2))
    draw = ImageDraw.Draw(card)
    for i, bit in enumerate(pattern):
        if bit == "1":
            x0 = start + i * dots
            draw.rectangle(
                [x0, round(148 * sy), x0 + dots - 1, round(bottom * sy)], fill="black"
            )
    return card


def saved_printer_dpi(printer_name: str, base_dir=None):
    """دقة الطابعة من الإعدادات المحفوظة فقط (سريعة جدًا)، أو None إن لم تُحفظ."""
    if not printer_name:
        return None
    try:
        raw = load_settings(base_dir).get(f"dpi::{printer_name}")
        if isinstance(raw, (list, tuple)) and len(raw) == 2:
            return int(raw[0]) or DEFAULT_DPI[0], int(raw[1]) or DEFAULT_DPI[1]
    except (TypeError, ValueError, OSError):
        pass
    return None


def cached_printer_dpi(printer_name: str, base_dir=None) -> tuple:
    """دقة الطابعة مع تخزينها بعد أول استعلام حتى لا يتكرر بطء الاتصال بها."""
    cached = saved_printer_dpi(printer_name, base_dir)
    if cached:
        return cached
    dpi = printer_dpi(printer_name)
    try:
        save_settings({f"dpi::{printer_name}": [dpi[0], dpi[1]]}, base_dir)
    except Exception:
        pass
    return dpi


# ---------- الطباعة ----------
_dc_cache: dict = {}


def _open_printer_dc(printer_name: str):
    """فتح DC الطابعة مرة واحدة وإعادة استخدامه (اتصال الطابعات الشبكية بطيء)."""
    if not HAS_WIN32:
        raise RuntimeError("الطباعة تحتاج تثبيت pywin32 على الويندوز.")
    if not printer_name:
        raise RuntimeError("لا توجد طابعة مختارة.")
    with _lock:
        hdc = _dc_cache.get(printer_name)
        if hdc is not None:
            return hdc
        hdc = win32ui.CreateDC()
        hdc.CreatePrinterDC(printer_name)
        _dc_cache[printer_name] = hdc
        return hdc


def _drop_printer_dc(printer_name: str) -> None:
    with _lock:
        hdc = _dc_cache.pop(printer_name, None)
    if hdc is not None:
        try:
            hdc.DeleteDC()
        except Exception:
            pass


def release_printers() -> None:
    """إغلاق اتصالات الطابعات المفتوحة (عند إغلاق نافذة الطباعة)."""
    with _lock:
        names = list(_dc_cache)
    for name in names:
        _drop_printer_dc(name)


def printer_dpi(printer_name: str) -> tuple:
    try:
        hdc = _open_printer_dc(printer_name)
        return hdc.GetDeviceCaps(88), hdc.GetDeviceCaps(90)
    except Exception:
        _drop_printer_dc(printer_name)
        return DEFAULT_DPI


def print_image(img: Image.Image, printer_name: str) -> None:
    """إرسال صورة الملصق إلى الطابعة بالحجم الفعلي."""
    hdc = _open_printer_dc(printer_name)
    try:
        hdc.StartDoc("Lab Barcode")
        hdc.StartPage()
        ImageWin.Dib(img).draw(hdc.GetHandleOutput(), (0, 0, img.width, img.height))
        hdc.EndPage()
        hdc.EndDoc()
    except Exception:
        try:
            hdc.AbortDoc()
        except Exception:
            pass
        _drop_printer_dc(printer_name)
        raise


def save_label_png(img: Image.Image, code: str, folder: str = "") -> str:
    """حفظ الملصق كصورة PNG (للمعاينة أو الاستخدام اليدوي)."""
    folder = folder or app_dir()
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"barcode_{code}.png")
    img.save(path, dpi=DEFAULT_DPI)
    return path
