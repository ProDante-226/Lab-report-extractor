import json
import os
import re
import shutil
import sys
import tempfile
import threading
from datetime import datetime
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

# في وضع windowed (exe بدون نافذة أوامر) لا يوجد stdout، وEasyOCR يطبع تقدم التحميل فيحدث خطأ
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w")

import arabic_reshaper
import customtkinter as ctk
import fitz  # PyMuPDF
from bidi.algorithm import get_display
from PIL import Image, ImageOps, ImageTk
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

try:
    import win32api
    import win32print

    HAS_WIN32_PRINT = True
except ImportError:
    HAS_WIN32_PRINT = False

from lab_database import LabDatabase
from lab_ocr import (
    LOW_CONFIDENCE,
    build_candidate_names,
    extract_value,
    fix_decimal,
    run_ocr_for_tests,
    suspicious_note,
)
from lab_values import (
    REF_RE,
    canon,
    format_value,
    is_numeric_entry,
    is_zero_value,
    limit_decimals,
    limit_ref_decimals,
    normalize_digits,
    normalize_ref,
    split_ref,
    to_number,
)


# ============================================================
# الإعدادات العامة
# ============================================================
if getattr(sys, "frozen", False):
    BASE_DIR = os.path.dirname(sys.executable)  # مجلد ملف exe (تُحفظ بجانبه الإعدادات)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def resource_path(name: str) -> str:
    """مسار ملف مدمج داخل البرنامج (يعمل من الكود ومن exe)."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, name)


# النوافذ الفرعية المفتوحة (معاينة PDF / الطابعة / استعراض الصورة): تُصغَّر وتُستعاد مع النافذة الرئيسية
CHILD_WINDOWS: list = []


def register_child_window(win):
    CHILD_WINDOWS.append(win)

    def _on_destroy(event, w=win):
        if event.widget is w and w in CHILD_WINDOWS:
            CHILD_WINDOWS.remove(w)

    win.bind("<Destroy>", _on_destroy, add="+")


def set_window_icon(win, delay: int = 300):
    """customtkinter يضع أيقونته الافتراضية بعد إنشاء النافذة، لذلك نضبط أيقونتنا بعد تأخير بسيط."""
    def _apply():
        try:
            win.iconbitmap(resource_path("icon.ico"))
        except Exception:
            pass

    win.after(delay, _apply)


CONFIG_FILE = os.path.join(BASE_DIR, "templates_config.json")
DEFAULT_DB_FILE = os.path.join(BASE_DIR, "lab_results.db")

# واجهة البرنامج: ويندوز (Tk) يشكّل العربية ويضبط اتجاهها تلقائيًا، لذلك الافتراضي False.
# إذا ظهرت الحروف العربية منفصلة أو معكوسة في الواجهة غيّرها إلى True.
GUI_RESHAPE = False
UI_FONT = "Tahoma"  # خط يدعم العربية جيدًا في ويندوز

def resolve_db_path(config_data: dict = None) -> str:
    """مسار قاعدة البيانات من الإعدادات (يمكن أن يكون على شبكة/مجلد مشترك)، أو الافتراضي بجانب البرنامج."""
    configured = ""
    if isinstance(config_data, dict):
        configured = str(config_data.get("db_path") or "").strip()
    if configured:
        # مسارات الشبكة/المطلقة تُستخدم كما هي؛ النسبية تُحل نسبة لمجلد البرنامج
        if os.path.isabs(configured) or configured.startswith(("\\\\", "//")):
            return os.path.normpath(configured)
        return os.path.normpath(os.path.join(BASE_DIR, configured))
    return os.path.normpath(DEFAULT_DB_FILE)

# خطوط PDF (تُجرَّب بالترتيب). يمكنك وضع خط عربي بجانب البرنامج داخل مجلد fonts
FONT_REGULAR_CANDIDATES = [
    r"C:\Windows\Fonts\arial.ttf",
    r"C:\Windows\Fonts\tahoma.ttf",
    r"C:\Windows\Fonts\segoeui.ttf",
    os.path.join(BASE_DIR, "fonts", "Regular.ttf"),
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]
FONT_BOLD_CANDIDATES = [
    r"C:\Windows\Fonts\arialbd.ttf",
    r"C:\Windows\Fonts\tahomabd.ttf",
    r"C:\Windows\Fonts\segoeuib.ttf",
    os.path.join(BASE_DIR, "fonts", "Bold.ttf"),
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]
LOGO_FILE = os.path.join(BASE_DIR, "logo.png")  # شعار اختياري يظهر في منتصف الترويسة
PDF_FONT = "Helvetica"
PDF_FONT_BOLD = "Helvetica-Bold"
PDF_FONT_OK = False


# ============================================================
# دعم العربية
# ============================================================
def has_arabic(text: str) -> bool:
    return bool(re.search(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]", text or ""))


def shape_ar(text: str) -> str:
    """وصل الحروف العربية + ترتيب الاتجاه البصري (RTL) مع بقاء الإنجليزي والأرقام سليمة."""
    if not text or not has_arabic(text):
        return text or ""
    return get_display(arabic_reshaper.reshape(text))


def T(text: str) -> str:
    """نص للواجهة الرسومية."""
    return shape_ar(text) if GUI_RESHAPE else text


def F(size: int = 13, bold: bool = False) -> ctk.CTkFont:
    return ctk.CTkFont(family=UI_FONT, size=size, weight="bold" if bold else "normal")


def register_pdf_fonts() -> bool:
    """تسجيل خط عادي وعريض يدعمان العربية واللاتينية معًا."""
    global PDF_FONT, PDF_FONT_BOLD, PDF_FONT_OK
    if PDF_FONT_OK:
        return True

    reg_path = next((p for p in FONT_REGULAR_CANDIDATES if os.path.exists(p)), None)
    if not reg_path:
        return False
    bold_path = next((p for p in FONT_BOLD_CANDIDATES if os.path.exists(p)), reg_path)

    try:
        pdfmetrics.registerFont(TTFont("LabRegular", reg_path))
        pdfmetrics.registerFont(TTFont("LabBold", bold_path))
        PDF_FONT, PDF_FONT_BOLD = "LabRegular", "LabBold"
        PDF_FONT_OK = True
    except Exception:
        return False
    return True


SERIF_FONTS = {
    (False, False): "Times-Roman",
    (True, False): "Times-Bold",
    (False, True): "Times-Italic",
    (True, True): "Times-BoldItalic",
}


def draw_text(c, x, y, text, align="left", size=9.5, bold=False, max_w=None,
              serif=False, italic=False, underline=False, color=None):
    """رسم نص (عربي/إنجليزي/مختلط). النص العربي يستخدم دائمًا الخط العربي المسجل،
    والإنجليزي يستخدم Times عند serif=True. يدعم القص حسب العرض والتسطير واللون."""
    if text is None or text == "":
        return
    text = str(text)
    arabic = has_arabic(text) and PDF_FONT_OK
    if serif and not arabic:
        font = SERIF_FONTS[(bold, italic)]
    else:
        font = PDF_FONT_BOLD if bold else PDF_FONT

    def render(t):
        return shape_ar(t) if arabic else t

    shown = text
    if max_w:
        while len(shown) > 1 and stringWidth(render(shown), font, size) > max_w:
            shown = shown[:-1]
        if shown != text:
            shown = shown.rstrip() + "..."

    rendered = render(shown)
    c.setFillColor(color or colors.black)
    c.setFont(font, size)
    if align == "right":
        c.drawRightString(x, y, rendered)
    elif align == "center":
        c.drawCentredString(x, y, rendered)
    else:
        c.drawString(x, y, rendered)

    if underline:
        w = stringWidth(rendered, font, size)
        x0 = x - w if align == "right" else x - w / 2 if align == "center" else x
        c.setStrokeColor(color or colors.black)
        c.setLineWidth(0.6)
        c.line(x0, y - 1.3, x0 + w, y - 1.3)


# ============================================================
# القوالب
# ============================================================
# ملاحظة: لا تُفرض منازل عشرية على النتائج المستخرجة، لأن التقريب قد يغيّر القيمة الطبية.


DEFAULTS_VERSION = 4  # رفع الرقم يضيف القوالب الافتراضية الجديدة مرة واحدة دون المساس بقوالبك

# قوالب تعود تلقائيًا عند كل تشغيل إن كانت محذوفة (قوالبك الخاصة وقالب ABG لا يتأثران)
ALWAYS_RESTORE = ["صورة الدم الكاملة (CBC)", "كيمياء الدم (Chemistry)", "السيولة (Coagulation)"]
# True = إرجاع هذه القوالب الثلاثة لحالتها الأصلية في كل تشغيل (يلغي تعديلاتك عليها)
FORCE_RESET_DEFAULTS = False

DEFAULT_CONFIG = {
    "active_template": "صورة الدم الكاملة (CBC)",
    "templates": {
        "صورة الدم الكاملة (CBC)": [
            {"name": "RBCs", "ref": "3.80 - 4.80", "ref_male": "4.50 - 5.50", "unit": "10^6/uL"},
            {"name": "Hemoglobin (Hb) (EDTA)", "ref": "12.0 - 15.0", "ref_male": "13.0 - 17.0", "unit": "g/dL"},
            {"name": "Hct", "ref": "36.0 - 46.0", "ref_male": "40.0 - 50.0", "unit": "%"},
            {"name": "MCV", "ref": "83.0 - 91.0", "unit": "fL"},
            {"name": "MCH", "ref": "27.0 - 32.0", "unit": "pg"},
            {"name": "MCHC", "ref": "31.5 - 34.5", "unit": "g/dL"},
            {"name": "RDW-CV", "ref": "11.6 - 14.0", "unit": "%"},
            {"name": "TLC (EDTA)", "ref": "4.0 - 11.0", "unit": "10^3/uL"},
            {"name": "Platelets (PLT) (EDTA)", "ref": "150.000 - 400.000", "unit": "/cmm"},
            {"name": "Neutrophils%", "ref": "40.00 - 80", "unit": "%"},
            {"name": "Lymphocytes%", "ref": "20.00 - 40", "unit": "%"},
            {"name": "Eosinophils%", "ref": "1.00 - 6.0", "unit": "%"},
            {"name": "Basophils%", "ref": "1.00 - 2.0", "unit": "%"},
            {"name": "Monocyte%", "ref": "2.00 - 10.0", "unit": "%"},
            {"name": "Neutrophils#", "ref": "2.00 - 7.00", "unit": "x10^3/ul"},
            {"name": "Lymphocytes#", "ref": "1.00 - 3.00", "unit": "x10^3/ul"},
            {"name": "Eosinophils#", "ref": "0.02 - 0.50", "unit": "x10^3/ul"},
            {"name": "Basophils#", "ref": "0.02 - 0.10", "unit": "x10^3/ul"},
            {"name": "Monocyte#", "ref": "0.20 - 1.00", "unit": "x10^3/ul"},
        ],
        "كيمياء الدم (Chemistry)": [
            {"name": "ALT (Serum)", "ref": "Up to 50", "unit": "U/L"},
            {"name": "AST (Serum)", "ref": "Up to 40", "unit": "U/L"},
            {"name": "Albumin(Serum)", "ref": "3.5 - 5.0", "unit": "g/dl"},
            {"name": "Creatinine (Serum)", "ref": "0.60 - 1.40", "unit": "mg/dL"},
            {"name": "Sodium (Na+)(Serum)", "ref": "136.0 - 148.0", "unit": "mmol/L"},
            {"name": "Potassium(K+)(Serum)", "ref": "3.5 - 5.2", "unit": "mmol/L"},
            {"name": "Calcium (Total) (Serum)", "ref": "8.00 - 10.20", "unit": "mg/dL"},
            {"name": "CalciumIonized(Ca++)(Serum)", "ref": "1.10 - 1.30", "unit": "mmol/l"},
            {"name": "Uric Acid(Serum)", "ref": "2.6 - 6.0", "ref_male": "3.5 - 7.2", "unit": "mg/dL"},
            {"name": "Urea(Serum)", "ref": "14.0 - 50.0", "unit": "mg/dL"},
            {"name": "Bilirubin Total (Serum)", "ref": "0.10 - 1.20", "unit": "mg/dL"},
            {"name": "Bilirubin Direct (Serum)", "ref": "Up to 0.30", "unit": "mg/dL"},
        ],
        "غازات الدم (ABG)": [
            {"name": "pH", "ref": "7.35 - 7.45", "unit": ""},
            {"name": "pCO2", "ref": "35.0 - 45.0", "unit": "mmHg"},
            {"name": "sO2", "ref": "Equal or more than 95", "unit": "%"},
            {"name": "Sodium (Na+)", "ref": "", "unit": "mmol/L"},
            {"name": "Ca (Ionized)", "ref": "", "unit": "mmol/L"},
            {"name": "Potassium (K+)", "ref": "", "unit": ""},
            {"name": "Hct", "ref": "", "unit": "%"},
            {"name": "cHCO3- ABG", "ref": "23.0 - 26.0", "unit": "mmol/L"},
            {"name": "ctCO2", "ref": "", "unit": "mmol/L"},
            {"name": "Base deficit", "ref": "", "unit": "mmol/L"},
            {"name": "BE (ecf)", "ref": "", "unit": "mmol/L"},
            {"name": "pO2", "ref": "80.0 - 105.0", "unit": "mmHg"},
            {"name": "Hemoglobin", "ref": "", "unit": "g/dL"},
            {"name": "GLU", "ref": "", "unit": "mg/dL"},
            {"name": "Lac", "ref": "", "unit": ""},
        ],
        "السيولة (Coagulation)": [
            {"name": "Control", "ref": "", "unit": "Sec"},
            {"name": "Prothrombin Time", "ref": "10.0 - 14.3", "unit": "Sec"},
            {"name": "Prothrombin Concentration", "ref": "70 - 120", "unit": "%"},
            {"name": "INR", "ref": "Therapeutic Range 1.3", "unit": ""},
            {"name": "PTT", "ref": "25 - 45", "unit": ""},
        ],
    },
}


CBC_TEMPLATE_NAME = "صورة الدم الكاملة (CBC)"

# تحاليل شاشة جهاز العدّ الدموي (الاسم والوحدة كما تظهر على الجهاز؛ الرفرنس رينج فارغ ليُكمَّل يدويًا)
# كل عنصر: (اسم التحليل الذي يُدرج بعده، بيانات التحليل). المرتكز None = في نهاية القائمة
CBC_EXTRAS = [
    ("MCHC", {"name": "RDW-SD", "ref": "", "unit": "fL"}),
    ("Platelets (PLT) (EDTA)", {"name": "PDW", "ref": "", "unit": "fL"}),
    ("PDW", {"name": "MPV", "ref": "", "unit": "fL"}),
    ("MPV", {"name": "P-LCR", "ref": "", "unit": "%"}),
    ("P-LCR", {"name": "PCT", "ref": "", "unit": "%"}),
    (None, {"name": "IG#", "ref": "", "unit": "10^3/uL"}),
    (None, {"name": "IG%", "ref": "", "unit": "%"}),
]


def load_saved_config() -> dict:
    data = None
    corrupt = False
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, dict) and isinstance(loaded.get("templates"), dict) and loaded["templates"]:
                data = loaded
            else:
                corrupt = True
        except Exception:
            corrupt = True

    # ملف تالف: نحتفظ بنسخة منه بدل الكتابة فوقه بصمت، ثم نبدأ بالقوالب الافتراضية
    if corrupt:
        try:
            backup = f"{CONFIG_FILE}.corrupt-{datetime.now():%Y%m%d-%H%M%S}.json"
            os.replace(CONFIG_FILE, backup)
        except Exception:
            pass

    if data is None:
        data = json.loads(json.dumps(DEFAULT_CONFIG))
        data["defaults_version"] = DEFAULTS_VERSION
        return data

    changed = False

    # إضافة القوالب الافتراضية الجديدة مرة واحدة فقط (مثل ABG)
    if data.get("defaults_version") != DEFAULTS_VERSION:
        for name, items in DEFAULT_CONFIG["templates"].items():
            data["templates"].setdefault(name, json.loads(json.dumps(items)))
        # إضافة تحاليل الجهاز الجديدة لقالب CBC الحالي دون المساس بباقي تعديلاتك
        if CBC_TEMPLATE_NAME in data["templates"]:
            add_missing_tests(data["templates"][CBC_TEMPLATE_NAME], CBC_EXTRAS)
        # إضافة قيم الرفرنس للذكور إلى قوالبك المحفوظة (للتحاليل التي تختلف بين الجنسين فقط)
        for tpl_name, default_items in DEFAULT_CONFIG["templates"].items():
            if tpl_name in data["templates"]:
                merge_male_refs(data["templates"][tpl_name], default_items)
        data["defaults_version"] = DEFAULTS_VERSION
        changed = True

    # إعادة القوالب الأساسية الثلاثة إن كانت محذوفة (أو تصفيرها إن فُعّل FORCE_RESET_DEFAULTS)
    for name in ALWAYS_RESTORE:
        if FORCE_RESET_DEFAULTS or name not in data["templates"]:
            data["templates"][name] = json.loads(json.dumps(DEFAULT_CONFIG["templates"][name]))
            changed = True

    if changed:
        try:
            save_config_to_disk(data)
        except Exception:
            pass
    return data


def save_config_to_disk(config_data: dict):
    """كتابة ذرّية: تُكتب نسخة مؤقتة أولًا ثم تُستبدل الأصل، فلا يبقى ملف تالف إذا انقطع الحفظ."""
    tmp_path = CONFIG_FILE + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(config_data, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp_path, CONFIG_FILE)


def add_missing_tests(items: list, extras: list) -> bool:
    """يضيف التحاليل الناقصة بعد المرتكز المحدد (أو في النهاية) دون تغيير الموجود. يرجع True إن أضاف شيئًا."""
    existing = {canon(i.get("name", "")) for i in items}
    added = False
    for anchor, item in extras:
        if canon(item["name"]) in existing:
            continue
        pos = len(items)
        if anchor:
            for idx, it in enumerate(items):
                if canon(it.get("name", "")) == canon(anchor):
                    pos = idx + 1
                    break
        items.insert(pos, dict(item))
        existing.add(canon(item["name"]))
        added = True
    return added


def merge_male_refs(items: list, default_items: list) -> None:
    """يضيف ref_male الافتراضي للتحاليل الموجودة التي لا تملك هذا الحقل، دون تغيير أي شيء آخر."""
    by_name = {canon(i.get("name", "")): i for i in items}
    for d in default_items:
        male = d.get("ref_male", "").strip()
        u = by_name.get(canon(d.get("name", "")))
        if male and u is not None and "ref_male" not in u:
            u["ref_male"] = male


# القالب الافتراضي لصورة الدم يشمل تحاليل الجهاز الإضافية (للتثبيت الجديد وللإرجاع التلقائي)
add_missing_tests(DEFAULT_CONFIG["templates"][CBC_TEMPLATE_NAME], CBC_EXTRAS)


# ============================================================
# توليد ملف PDF
# ============================================================
def flag_for(value: str, ref: str) -> str:
    """L إذا كانت النتيجة أقل من المدى المرجعي و H إذا كانت أعلى، وإلا فارغ.
    يدعم: 3.5 - 5.0 ، Up to 50 ، Equal or more than 95 ، >= 95"""
    ref = (ref or "").strip()
    try:
        v = float(str(value).replace(",", "."))
    except ValueError:
        return ""
    try:
        parts = split_ref(ref)
        if parts:
            lo, hi = float(parts[0]), float(parts[1])
            return "L" if v < lo else "H" if v > hi else ""
        m = re.match(r"(?i)^up\s*to\s*([\d.]+)$", ref)
        if m:
            return "H" if v > float(m.group(1)) else ""
        m = re.match(r"(?i)^(?:equal\s*or\s*)?(?:more|greater)\s*than\s*([\d.]+)$", ref) or \
            re.match(r"^[>≥]=?\s*([\d.]+)$", ref)
        if m:
            return "L" if v < float(m.group(1)) else ""
    except ValueError:
        pass
    return ""


def report_title(template_name: str) -> str:
    low = template_name.lower()
    if "cbc" in low:
        return "Complete Blood Count (CBC)"
    if "chem" in low or "كيمياء" in template_name:
        return "Clinical Chemistry Report"
    if "blood gas" in low or "abg" in low or "غازات" in template_name:
        return "Arterial Blood Gases (ABG) (Heparin)"
    if "coag" in low or "سيولة" in template_name:
        return "Blood Coagulation Test"
    return template_name


def split_report_rows(rows):
    """التحاليل التي تنتهي بـ % تذهب لقسم Differential، وما ينتهي بـ # يُقرن بنظيره في عمود Absolute."""
    main, pct, absd = [], [], {}
    for r in rows:
        n = r[0].strip()
        if n.endswith("%"):
            pct.append(r)
        elif n.endswith("#"):
            absd[canon(n[:-1])] = r
        else:
            main.append(r)
    pairs = [(r, absd.pop(canon(r[0].strip()[:-1]), None)) for r in pct]
    pairs += [(None, r) for r in absd.values()]
    return main, pairs


class ReportCanvas(canvas.Canvas):
    """كانفس يرسم التذييل (Printing Date / Page x of y / Signature) بعد معرفة عدد الصفحات."""

    def __init__(self, *args, footer=None, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_pages = []
        self._footer = footer or {}

    def showPage(self):
        self._saved_pages.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._saved_pages)
        for i, state in enumerate(self._saved_pages, 1):
            self.__dict__.update(state)
            self._draw_footer(i, total)
            super().showPage()
        super().save()

    def _draw_footer(self, i, total):
        w, _h = A4
        mx = 14 * mm
        uw = w - 2 * mx
        ink = colors.HexColor("#1A1A1A")
        draw_text(self, mx, 24 * mm, f"Printing Date : {self._footer.get('printed', '')}",
                  serif=True, bold=True, size=10, color=ink)
        draw_text(self, mx + 0.45 * uw, 24 * mm, f"Page {i} of {total}", align="center",
                  serif=True, bold=True, size=10, color=ink)
        if i == total:
            right = mx + 0.93 * uw
            # خانة توقيع منشئ السجل (اسم المستخدم المسجل)
            draw_text(self, right, 42 * mm, "Signature", align="right",
                      serif=True, bold=True, size=11, color=ink)
            operator = self._footer.get("operator", "")
            if operator:
                draw_text(self, right, 37 * mm, operator, align="right",
                          serif=True, size=10, color=ink)
            # في الجه المقابل: مدير المعمل والاسم المكتوب في بيانات المريض
            if "lab_manager" in self._footer:
                draw_text(self, mx, 42 * mm, "مدير المعمل", serif=True, bold=True, size=11, color=ink)
                lab_manager = self._footer.get("lab_manager", "")
                if lab_manager:
                    draw_text(self, mx, 37 * mm, lab_manager, serif=True, size=10, color=ink)


def generate_cbc_pdf(output_path: str, data: dict, template_title: str, test_rows: list[tuple[str, str, str, str]]):
    register_pdf_fonts()
    width, height = A4
    margin_x = 14 * mm
    usable_w = width - 2 * margin_x
    row_h = 7.8 * mm
    diff_row_h = 7.4 * mm
    diff_head_h = 12.5 * mm
    bottom_limit = 50 * mm

    ink = colors.HexColor("#1A1A1A")
    gray = colors.HexColor("#555555")
    line_col = colors.HexColor("#8A8A8A")

    def X(f):  # موضع أفقي كنسبة من عرض الجدول
        return margin_x + f / 0.97 * usable_w

    c = ReportCanvas(output_path, pagesize=A4, footer={
        "printed": datetime.now().strftime("%d/%m/%Y %H:%M"),
        "operator": (data.get("operator_name") or "").strip(),
        "lab_manager": (data.get("lab_manager") or "").strip(),
    })
    title = report_title(template_title)
    # القيم الصفرية تُتجاهل في العرض والطباعة (حتى في السجلات القديمة)
    test_rows = [r for r in test_rows if not is_zero_value(r[1])]
    main_rows, diff_pairs = split_report_rows(test_rows)
    has_abs = any(r is not None for _l, r in diff_pairs)

    # ---------------- الصفحة الأولى: الترويسة وبيانات المريض ----------------
    def first_page_header():
        top_y = height - 14 * mm
        step = 6.2 * mm

        draw_text(c, margin_x, top_y, "Arab Republic Of Egypt", size=11, color=ink)
        draw_text(c, margin_x, top_y - step, "General Authority Of Healthcare", size=11, color=ink)
        draw_text(c, margin_x, top_y - 2 * step, "Aswan Oncology Center", size=11, color=ink)

        if PDF_FONT_OK:
            right = margin_x + usable_w
            draw_text(c, right, top_y, "جمهورية مصر العربية", align="right", size=11, color=ink)
            draw_text(c, right, top_y - step, "الهيئة العامة للرعاية الصحية", align="right", size=11, color=ink)
            draw_text(c, right, top_y - 2 * step, "مركز أورام أسوان", align="right", size=11, color=ink)

        if os.path.exists(LOGO_FILE):
            try:
                c.drawImage(LOGO_FILE, width / 2 - 11 * mm, top_y - 17 * mm, 22 * mm, 22 * mm,
                            preserveAspectRatio=True, mask="auto")
            except Exception:
                pass

        c.setStrokeColor(line_col)
        c.setLineWidth(0.5)
        c.line(margin_x, top_y - 21 * mm, margin_x + usable_w, top_y - 21 * mm)

        def g(key):
            return (data.get(key) or "").strip()

        age_raw = g("age")
        age_txt = f"{age_raw or '-'}Y" if (not age_raw or age_raw.isdigit()) else age_raw

        def field(label_x, colon_x, value_x, y, label, value, max_w=None):
            draw_text(c, label_x, y, label, size=10.5, color=ink)
            draw_text(c, colon_x, y, ":", size=10.5, color=ink)
            draw_text(c, value_x, y, value or "-", size=10.5, color=ink, max_w=max_w)

        y0 = top_y - 29 * mm
        rs = 6.4 * mm
        name_w = X(0.50) - X(0.19) - 2 * mm
        field(X(0.0), X(0.172), X(0.185), y0, "Patient Name", g("patient_name"), name_w)
        field(X(0.0), X(0.172), X(0.185), y0 - rs, "Patient No", g("patient_no"))
        field(X(0.0), X(0.172), X(0.185), y0 - 2 * rs, "Sex", g("sex"), X(0.30) - X(0.185))
        field(X(0.315), X(0.37), X(0.382), y0 - 2 * rs, "Age", age_txt, X(0.52) - X(0.382))
        field(X(0.0), X(0.172), X(0.185), y0 - 3 * rs, "Location", g("location"), name_w)

        right_w = X(0.97) - X(0.73)
        field(X(0.52), X(0.715), X(0.73), y0, "Lab No.", g("lab_no"), right_w)
        field(X(0.52), X(0.715), X(0.73), y0 - rs, "National ID", g("national_id"), right_w)
        field(X(0.52), X(0.715), X(0.73), y0 - 2 * rs, "Referring Doctor", g("doctor"), right_w)

        c.setStrokeColor(line_col)
        c.line(margin_x, top_y - 53 * mm, margin_x + usable_w, top_y - 53 * mm)

        draw_text(c, width / 2, top_y - 62 * mm, title, align="center", serif=True, bold=True,
                  italic=True, underline=True, size=15, color=ink)
        return top_y - 67 * mm

    def continuation_page():
        c.showPage()
        draw_text(c, width / 2, height - 16 * mm, f"{title} (continued)", align="center", serif=True,
                  bold=True, italic=True, underline=True, size=12.5, color=ink)
        return height - 22 * mm

    # ---------------- الجدول الرئيسي ----------------
    def table_header(y_top):
        h = 6.6 * mm
        c.setStrokeColor(line_col)
        c.setLineWidth(0.6)
        c.setFillColor(colors.HexColor("#F4F4F4"))
        c.rect(margin_x, y_top - h, usable_w, h, stroke=1, fill=1)
        ty = y_top - h + 2 * mm
        draw_text(c, X(0.0) + 1 * mm, ty, "Parameter", size=8.5, color=ink)
        draw_text(c, X(0.40), ty, "Result", align="center", size=8.5, color=ink)
        draw_text(c, X(0.614), ty, "Unit", align="center", size=8.5, color=ink)
        draw_text(c, X(0.83), ty, "Ref. Range", align="center", size=8.5, color=ink)
        return y_top - h - 1.5 * mm

    def draw_main_row(base, name, val, ref, unit):
        draw_text(c, X(0.0), base, name, serif=True, size=11, color=ink, max_w=X(0.335) - X(0.0))
        draw_text(c, X(0.40), base, val, align="center", serif=True, bold=True, size=11, color=ink)
        fl = flag_for(val, ref)
        if fl:
            draw_text(c, X(0.53), base, fl, align="center", serif=True, size=10.5, color=gray)
        draw_text(c, X(0.614), base, unit, align="center", serif=True, size=11, color=ink, max_w=X(0.70) - X(0.53))
        parts = split_ref(ref)
        if parts:
            draw_text(c, X(0.722), base, "(", serif=True, size=11, color=gray)
            draw_text(c, X(0.77), base, parts[0], align="center", serif=True, size=11, color=gray)
            draw_text(c, X(0.832), base, "-", align="center", serif=True, size=11, color=gray)
            draw_text(c, X(0.885), base, parts[1], align="center", serif=True, size=11, color=gray)
            draw_text(c, X(0.935), base, ")", serif=True, size=11, color=gray)
        elif ref:
            draw_text(c, X(0.722), base, ref, serif=True, size=10.5, color=gray, max_w=X(0.97) - X(0.722))

    # ---------------- قسم Differential ----------------
    def diff_header(y_top):
        c.setStrokeColor(line_col)
        c.setLineWidth(0.6)
        c.setFillColor(colors.white)
        c.rect(margin_x, y_top - diff_head_h, usable_w, diff_head_h, stroke=1, fill=0)
        draw_text(c, X(0.0) + 1 * mm, y_top - 5 * mm, "Differential Leucocytic Count :", serif=True, bold=True,
                  italic=True, underline=True, size=11.5, color=ink)
        l2 = y_top - 10.5 * mm
        draw_text(c, X(0.28), l2, "Percentage", align="center", serif=True, bold=True, size=10.5, color=ink)
        if has_abs:
            draw_text(c, X(0.77), y_top - 4.5 * mm, "Absolute Values /uL", align="center", serif=True,
                      bold=True, italic=True, size=10.5, color=ink)
            draw_text(c, X(0.625), l2, "Results", align="center", serif=True, bold=True, size=10.5, color=ink)
            draw_text(c, X(0.847), l2, "Ref. Range", align="center", serif=True, bold=True, size=10.5, color=ink)
        return y_top - diff_head_h - 1.5 * mm

    def draw_diff_row(base, left, right):
        name_src = left or right
        draw_text(c, X(0.0) + 1 * mm, base, name_src[0], serif=True, bold=True, size=11, color=ink,
                  max_w=X(0.205) - X(0.0))
        if left:
            _n, val, ref, unit = left
            draw_text(c, X(0.25), base, val, align="center", serif=True, bold=True, size=11, color=ink)
            draw_text(c, X(0.31), base, unit or "%", align="center", serif=True, size=11, color=ink)
            parts = split_ref(ref)
            txt = f"({parts[0]} - {parts[1]})" if parts else (ref or "")
            draw_text(c, X(0.35), base, txt, serif=True, size=11, color=gray, max_w=X(0.54) - X(0.35))
        if right:
            _n, val, ref, unit = right
            draw_text(c, X(0.586), base, val, align="center", serif=True, bold=True, size=11, color=ink)
            draw_text(c, X(0.70), base, unit or "-", align="center", serif=True, size=11, color=ink,
                      max_w=X(0.77) - X(0.63))
            parts = split_ref(ref)
            if parts:
                draw_text(c, X(0.827), base, parts[0], align="center", serif=True, size=11, color=gray)
                draw_text(c, X(0.877), base, "-", align="center", serif=True, size=11, color=gray)
                draw_text(c, X(0.945), base, parts[1], align="center", serif=True, size=11, color=gray)
            elif ref:
                draw_text(c, X(0.80), base, ref, serif=True, size=10.5, color=gray, max_w=X(0.97) - X(0.80))

    # ---------------- التدفق ----------------
    y = first_page_header()

    if main_rows:
        y = table_header(y)
        for name, val, ref, unit in main_rows:
            if y - row_h < bottom_limit:
                y = table_header(continuation_page())
            draw_main_row(y - row_h + 2.6 * mm, name, val, ref, unit or "")
            y -= row_h

    if diff_pairs:
        y -= 4 * mm
        if y - (diff_head_h + diff_row_h) < bottom_limit:
            y = continuation_page()
        y = diff_header(y)
        for left, right in diff_pairs:
            if y - diff_row_h < bottom_limit:
                y = diff_header(continuation_page())
            draw_diff_row(y - diff_row_h + 2.4 * mm, left, right)
            y -= diff_row_h

    c.showPage()
    c.save()


def generate_invoice_pdf(output_path: str, data: dict, template_title: str, test_rows: list):
    """فاتورة تحاليل مبسطة (صفحة مستقلة) تُدمج مع التقرير حسب نوع الطباعة.
    تعرض بيانات المريض والحساب الذي أنشأ السجل وقائمة التحاليل مع السعر والإجمالي."""
    register_pdf_fonts()
    width, height = A4
    margin_x = 14 * mm
    usable_w = width - 2 * margin_x
    ink = colors.HexColor("#1A1A1A")
    gray = colors.HexColor("#555555")
    line_col = colors.HexColor("#8A8A8A")

    def g(key):
        return (data.get(key) or "").strip()

    def cx(f):
        return margin_x + f * usable_w

    c = ReportCanvas(output_path, pagesize=A4, footer={"printed": datetime.now().strftime("%d/%m/%Y %H:%M")})

    top = height - 18 * mm
    draw_text(c, width / 2, top, "Invoice", align="center", serif=True, bold=True, size=20, color=ink)
    draw_text(c, width / 2, top - 8 * mm, "فاتورة تحاليل", align="center", size=14, color=ink)

    right = margin_x + usable_w
    draw_text(c, margin_x, top - 20 * mm, "Aswan Oncology Center", size=11, color=ink)
    draw_text(c, margin_x, top - 26 * mm, "General Authority Of Healthcare", size=10, color=gray)

    created = g("created_at")[:10].replace("-", "/") or datetime.now().strftime("%d/%m/%Y")
    draw_text(c, right, top - 20 * mm, f"Invoice No: {g('invoice_no') or '-'}", align="right", size=11, color=ink)
    draw_text(c, right, top - 26 * mm, f"Date: {created}", align="right", size=11, color=ink)
    draw_text(c, right, top - 32 * mm, f"By: {g('operator_name') or '-'}", align="right", size=11, color=ink)
    if g("operator_info"):
        draw_text(c, right, top - 38 * mm, f"Details: {g('operator_info')}", align="right", size=10, color=gray)

    c.setStrokeColor(line_col)
    c.setLineWidth(0.6)
    c.line(margin_x, top - 42 * mm, right, top - 42 * mm)

    y = top - 50 * mm
    draw_text(c, margin_x, y, f"Patient Name: {g('patient_name') or '-'}", size=11, color=ink)
    draw_text(c, margin_x, y - 6 * mm, f"Patient No: {g('patient_no') or '-'}", size=11, color=ink)
    draw_text(c, margin_x, y - 12 * mm, f"National ID: {g('national_id') or '-'}", size=11, color=ink)
    draw_text(c, cx(0.55), y, f"Sex: {g('sex') or '-'}", size=11, color=ink)
    draw_text(c, cx(0.55), y - 6 * mm, f"Age: {g('age') or '-'}", size=11, color=ink)
    draw_text(c, cx(0.55), y - 12 * mm, f"Phone/Location: {g('location') or '-'}", size=11, color=ink)

    ty = y - 22 * mm
    header_h = 8 * mm
    draw_text(c, width / 2, ty + 2 * mm, "Test List", align="center", serif=True, bold=True, size=12, color=ink)
    c.setFillColor(colors.HexColor("#F4F4F4"))
    c.setStrokeColor(line_col)
    c.setLineWidth(0.6)
    c.rect(margin_x, ty - header_h, usable_w, header_h, stroke=1, fill=1)
    draw_text(c, margin_x + 2 * mm, ty - header_h + 2.6 * mm, "Test", size=9.5, color=ink)
    draw_text(c, cx(0.62), ty - header_h + 2.6 * mm, "Unit", align="center", size=9.5, color=ink)
    draw_text(c, cx(0.84), ty - header_h + 2.6 * mm, "Price", align="center", size=9.5, color=ink)

    row_h = 7.5 * mm
    yy = ty - header_h
    bottom_limit = 42 * mm
    total_value = 0.0
    total_found = False
    for row in test_rows:
        name, value, ref, unit, price = (list(row) + ["", "", "", "", ""])[:5]
        try:
            total_value += float(str(price).replace(",", "").strip())
            total_found = True
        except (TypeError, ValueError):
            pass
        if yy - row_h < bottom_limit:
            c.showPage()
            yy = height - 25 * mm
        draw_text(c, margin_x + 2 * mm, yy - row_h + 2.6 * mm, name, size=10, color=ink,
                  max_w=cx(0.58) - margin_x)
        draw_text(c, cx(0.62), yy - row_h + 2.6 * mm, unit or "", align="center", size=10, color=ink,
                  max_w=cx(0.78) - cx(0.62))
        draw_text(c, cx(0.84), yy - row_h + 2.6 * mm, str(price or ""), align="center", size=10, color=ink)
        c.setStrokeColor(colors.HexColor("#DDDDDD"))
        c.setLineWidth(0.3)
        c.line(margin_x, yy - row_h, right, yy - row_h)
        yy -= row_h

    if total_found:
        draw_text(c, right, yy - 4 * mm, f"Total: {total_value:g}", align="right", bold=True,
                  size=11, color=ink)

    draw_text(c, right, 30 * mm, "Signature: ____________________", align="right", size=10.5, color=gray)

    c.showPage()
    c.save()


# ============================================================
# الطباعة
# ============================================================
def get_installed_printers() -> tuple[list[str], str]:
    if not HAS_WIN32_PRINT:
        return [], ""
    flags = win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS
    names = [info[2] for info in win32print.EnumPrinters(flags)]
    try:
        default_printer = win32print.GetDefaultPrinter()
    except Exception:
        default_printer = names[0] if names else ""
    return names, default_printer


def print_pdf_to_printer(pdf_path: str, printer_name: str):
    if not HAS_WIN32_PRINT:
        raise RuntimeError("حزمة pywin32 غير مثبتة، لا يمكن الوصول لقائمة الطابعات في ويندوز.")
    if not printer_name:
        raise ValueError("يرجى اختيار طابعة من القائمة.")

    # نمرّر الطابعة صراحةً إلى printto ولا نغيّر الطابعة الافتراضية للنظام:
    # تغييرها ثم استعادتها فورًا كان يسبّب إرسال الطباعة للطابعة الخطأ.
    result = win32api.ShellExecute(0, "printto", pdf_path, f'"{printer_name}"', ".", 0)
    if isinstance(result, int) and result <= 32:
        raise RuntimeError(f"تعذر إرسال الملف إلى الطابعة (رمز الخطأ {result}).")


class PrintDialog(ctk.CTkToplevel):
    def __init__(self, parent, pdf_path: str, on_status, on_print_success=None):
        super().__init__(parent)
        self.title(T("طباعة التقرير - اختيار الطابعة"))
        self.geometry("460x220")
        register_child_window(self)  # نافذة غير مانعة: يعمل زر التصغير للبرنامج والنافذة
        set_window_icon(self)
        self.after(100, self.lift)
        self.pdf_path = pdf_path
        self.on_status = on_status
        self.on_print_success = on_print_success

        printers, default_printer = get_installed_printers()

        ctk.CTkLabel(self, text=T("اختر الطابعة المثبتة على جهازك:"), font=F(14, True)).pack(pady=(18, 8))

        if printers:
            self.selected_printer = tk.StringVar(value=default_printer if default_printer in printers else printers[0])
            self.combo = ctk.CTkComboBox(self, values=printers, variable=self.selected_printer, width=360)
            self.combo.pack(pady=8)
        else:
            self.selected_printer = tk.StringVar(value="")
            ctk.CTkLabel(
                self,
                text=T("لم يتم العثور على طابعات أو حزمة pywin32 غير متوفرة."),
                text_color="#E57373",
                font=F(12),
            ).pack(pady=8)

        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(pady=16)

        ctk.CTkButton(
            btn_frame, text=T("طباعة الآن"), fg_color="#1E6F50", hover_color="#15523B",
            width=130, font=F(13, True), command=self._do_print,
        ).pack(side="left", padx=8)

        ctk.CTkButton(
            btn_frame, text=T("إلغاء"), fg_color="#5A626A", hover_color="#43494F",
            width=100, font=F(13), command=self.destroy,
        ).pack(side="left", padx=8)

    def _do_print(self):
        printer_name = self.selected_printer.get().strip()
        try:
            print_pdf_to_printer(self.pdf_path, printer_name)
            # لا نسجّل الطباعة إلا بعد نجاح الإرسال فعليًا
            if callable(self.on_print_success):
                try:
                    self.on_print_success()
                except Exception as exc:
                    self.on_status(f"تعذر تسجيل عملية الطباعة: {exc}")
            self.on_status(f"تم إرسال التقرير إلى الطابعة: {printer_name}")
            messagebox.showinfo(T("تم الإرسال"), T(f"تم إرسال ملف التقرير للطباعة على:\n{printer_name}"), parent=self)
            self.destroy()
        except Exception as exc:
            self.on_status(f"فشل الطباعة: {exc}")
            messagebox.showerror(T("خطأ في الطباعة"), T(str(exc)), parent=self)


# ============================================================
# نافذة معاينة PDF
# ============================================================
class PDFPreviewWindow(ctk.CTkToplevel):
    def __init__(self, parent, pdf_path: str, on_status, on_print_success=None):
        super().__init__(parent)
        self.title(T("استعراض ملف تقرير PDF"))
        self.geometry("740x820")
        register_child_window(self)  # نافذة غير مانعة: يعمل زر التصغير للبرنامج والنافذة
        set_window_icon(self)
        self.after(100, self.lift)
        self._print_dlg = None
        self.pdf_path = pdf_path
        self.on_status = on_status
        self.on_print_success = on_print_success
        self.current_page = 0
        self._ctk_img = None

        self.doc = fitz.open(self.pdf_path)

        toolbar = ctk.CTkFrame(self)
        toolbar.pack(fill="x", padx=14, pady=10)

        ctk.CTkButton(
            toolbar, text=T("حفظ الملف (Save PDF)"), fg_color="#1E6F50", hover_color="#15523B",
            width=150, font=F(12, True), command=self.save_pdf,
        ).pack(side="left", padx=6, pady=6)

        ctk.CTkButton(
            toolbar, text=T("طباعة (Print)"), fg_color="#1F4E78", hover_color="#153754",
            width=130, font=F(12, True), command=self.open_print_dialog,
        ).pack(side="left", padx=6, pady=6)

        ctk.CTkButton(toolbar, text=T("الصفحة التالية ▶"), width=110, font=F(12), command=self.next_page).pack(
            side="right", padx=6, pady=6
        )

        self.page_lbl = ctk.CTkLabel(toolbar, text="", font=F(12, True))
        self.page_lbl.pack(side="right", padx=10)

        ctk.CTkButton(toolbar, text=T("◀ الصفحة السابقة"), width=110, font=F(12), command=self.prev_page).pack(
            side="right", padx=6, pady=6
        )

        self.scroll_area = ctk.CTkScrollableFrame(self)
        self.scroll_area.pack(fill="both", expand=True, padx=14, pady=(0, 14))

        self.preview_lbl = ctk.CTkLabel(self.scroll_area, text="")
        self.preview_lbl.pack(pady=8)

        self.render_page(0)
        self.protocol("WM_DELETE_WINDOW", self.on_close)

    def render_page(self, page_index: int):
        if page_index < 0 or page_index >= len(self.doc):
            return
        self.current_page = page_index
        page = self.doc.load_page(page_index)
        pix = page.get_pixmap(dpi=150)
        pil_img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)

        max_w = 660
        if pil_img.width > max_w:
            ratio = max_w / pil_img.width
            pil_img = pil_img.resize((max_w, int(pil_img.height * ratio)), Image.Resampling.LANCZOS)

        self._ctk_img = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=pil_img.size)
        self.preview_lbl.configure(image=self._ctk_img, text="")
        self.page_lbl.configure(text=T(f"صفحة {self.current_page + 1} من {len(self.doc)}"))

    def prev_page(self):
        if self.current_page > 0:
            self.render_page(self.current_page - 1)

    def next_page(self):
        if self.current_page < len(self.doc) - 1:
            self.render_page(self.current_page + 1)

    def save_pdf(self):
        target_path = filedialog.asksaveasfilename(
            parent=self,
            title="حفظ التقرير بصيغة PDF",
            defaultextension=".pdf",
            initialfile="Lab_Report.pdf",
            filetypes=[("PDF", "*.pdf")],
        )
        if not target_path:
            return
        shutil.copyfile(self.pdf_path, target_path)
        self.on_status(f"تم حفظ نسخة PDF في: {target_path}")
        messagebox.showinfo(T("تم الحفظ"), T(f"تم حفظ الملف بنجاح:\n{target_path}"), parent=self)

    def open_print_dialog(self):
        dlg = self._print_dlg
        try:
            if dlg is not None and dlg.winfo_exists():
                dlg.deiconify()
                dlg.lift()
                return
        except Exception:
            pass
        self._print_dlg = PrintDialog(self, self.pdf_path, self.on_status, self.on_print_success)

    def on_close(self):
        try:
            self.doc.close()
        except Exception:
            pass
        self.destroy()


# ============================================================
# نافذة استعراض الصورة (للمقارنة مع النتائج)
# ============================================================
class ImagePreviewWindow(ctk.CTkToplevel):
    """نافذة غير مانعة (يمكنك العمل في النافذة الرئيسية وهي مفتوحة): تكبير/تصغير بعجلة الفأرة،
    سحب الصورة بالفأرة، ملاءمة، حجم 100%، وتدوير للعرض فقط (لا يؤثر على الاستخراج)."""
    MIN_ZOOM = 0.05

    def __init__(self, parent, image_path: str):
        super().__init__(parent)
        self.title(T("استعراض الصورة"))
        register_child_window(self)  # بدون transient حتى يعمل زر التصغير، وتُصغَّر مع البرنامج
        self.minsize(300, 260)

        w, h = 410, 390  # نصف حجم نافذة المعاينة السابق (820×780)
        try:
            parent.update_idletasks()
            x = parent.winfo_x() + parent.winfo_width() + 6
            if x + w > self.winfo_screenwidth():
                x = max(0, self.winfo_screenwidth() - w)
            self.geometry(f"{w}x{h}+{x}+{max(0, parent.winfo_y())}")
        except Exception:
            self.geometry(f"{w}x{h}")

        try:
            self.after(250, lambda: self.iconbitmap(resource_path("icon.ico")))
        except Exception:
            pass

        self.base_img = None
        self.image_path = ""
        self.zoom = 1.0
        self.fit_mode = True
        self._tk_img = None
        self._ox = self._oy = 0
        self._sw = self._sh = 1
        self._resize_job = None

        toolbar = ctk.CTkFrame(self)
        toolbar.pack(fill="x", padx=6, pady=(6, 3))

        # صفّان للأدوات حتى تبقى كلها ظاهرة داخل النافذة المصغّرة (نصف الحجم)
        tools_row = ctk.CTkFrame(toolbar, fg_color="transparent")
        tools_row.pack(fill="x")
        pin_row = ctk.CTkFrame(toolbar, fg_color="transparent")
        pin_row.pack(fill="x", pady=(2, 0))

        def add_btn(text, cmd, width):
            ctk.CTkButton(tools_row, text=text, width=width, height=26, font=F(12), command=cmd).pack(
                side="left", padx=2, pady=2
            )

        add_btn("＋", lambda: self._zoom_at(1.25), 38)
        add_btn("－", lambda: self._zoom_at(0.8), 38)
        add_btn(T("ملاءمة"), self.fit, 60)
        add_btn("100%", lambda: self._zoom_to(1.0), 54)
        add_btn(T("تدوير ⟳"), self.rotate, 72)

        self._pinned = False
        self.pin_btn = ctk.CTkButton(
            pin_row, text=T("📌 تثبيت فوق الكل"), width=130, height=26, font=F(11, True),
            fg_color="#3B4252", hover_color="#2E3440", command=lambda: self.set_pinned(not self._pinned),
        )
        self.pin_btn.pack(side="left", padx=2, pady=2)

        self.zoom_lbl = ctk.CTkLabel(pin_row, text="", font=F(12, True))
        self.zoom_lbl.pack(side="right", padx=6)

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=6, pady=(0, 6))
        body.grid_rowconfigure(0, weight=1)
        body.grid_columnconfigure(0, weight=1)

        self.canvas = tk.Canvas(body, bg="#1B1B1B", highlightthickness=0, cursor="fleur")
        self.canvas.grid(row=0, column=0, sticky="nsew")
        vbar = ctk.CTkScrollbar(body, orientation="vertical", command=self.canvas.yview)
        vbar.grid(row=0, column=1, sticky="ns")
        hbar = ctk.CTkScrollbar(body, orientation="horizontal", command=self.canvas.xview)
        hbar.grid(row=1, column=0, sticky="ew")
        self.canvas.configure(xscrollcommand=hbar.set, yscrollcommand=vbar.set)

        self.canvas.bind("<ButtonPress-1>", lambda e: self.canvas.scan_mark(e.x, e.y))
        self.canvas.bind("<B1-Motion>", lambda e: self.canvas.scan_dragto(e.x, e.y, gain=1))
        self.canvas.bind("<MouseWheel>", self._on_wheel)
        self.canvas.bind("<Double-Button-1>", lambda _e: self.fit())
        self.canvas.bind("<Configure>", self._on_resize)
        self.bind("<Escape>", lambda _e: self.destroy())

        self.load(image_path)
        self.after(300, lambda: self.set_pinned(True))  # مثبّتة فوق النوافذ افتراضيًا لتبقى ظاهرة أثناء تعديل القيم

    def set_pinned(self, pinned: bool):
        """تثبيت النافذة فوق كل النوافذ (حتى عند النقر على النافذة الرئيسية لتعديل القيم)."""
        self._pinned = pinned
        try:
            self.attributes("-topmost", pinned)
        except Exception:
            pass
        try:
            if pinned:
                self.pin_btn.configure(text=T("📌 مثبّتة فوق الكل"), fg_color="#1E6F50", hover_color="#15523B")
            else:
                self.pin_btn.configure(text=T("📌 تثبيت فوق الكل"), fg_color="#3B4252", hover_color="#2E3440")
        except Exception:
            pass

    # ---------- تحميل وعرض ----------
    def load(self, image_path: str) -> bool:
        try:
            img = ImageOps.exif_transpose(Image.open(image_path))  # نفس اتجاه الصورة الذي يراه OCR
            self.base_img = img.convert("RGB")
        except Exception as exc:
            messagebox.showerror(T("خطأ"), T(f"تعذر فتح الصورة:\n{exc}"), parent=self)
            return False
        self.image_path = image_path
        self.title(T(f"استعراض الصورة - {os.path.basename(image_path)}"))
        self.fit_mode = True
        self.after(80, self.fit)
        return True

    def _render(self):
        if self.base_img is None:
            return
        iw, ih = self.base_img.size
        w, h = max(1, int(iw * self.zoom)), max(1, int(ih * self.zoom))
        if self.zoom < 1:
            img = self.base_img.resize((w, h), Image.Resampling.LANCZOS, reducing_gap=2.0)
        else:
            img = self.base_img.resize((w, h), Image.Resampling.BILINEAR)
        self._tk_img = ImageTk.PhotoImage(img)

        cw, ch = max(self.canvas.winfo_width(), 1), max(self.canvas.winfo_height(), 1)
        self._sw, self._sh = max(w, cw), max(h, ch)
        self._ox, self._oy = (self._sw - w) // 2, (self._sh - h) // 2  # توسيط الصورة إن كانت أصغر من النافذة
        self.canvas.delete("all")
        self.canvas.create_image(self._ox, self._oy, anchor="nw", image=self._tk_img)
        self.canvas.configure(scrollregion=(0, 0, self._sw, self._sh))
        self.zoom_lbl.configure(text=f"{int(self.zoom * 100)}%")

    def fit(self):
        """ملاءمة الصورة كاملة داخل النافذة."""
        if self.base_img is None:
            return
        self.fit_mode = True
        cw, ch = max(self.canvas.winfo_width(), 1), max(self.canvas.winfo_height(), 1)
        iw, ih = self.base_img.size
        self.zoom = min(cw / iw, ch / ih, 1.5)
        self._render()
        self.canvas.xview_moveto(0)
        self.canvas.yview_moveto(0)

    def _max_zoom(self) -> float:
        iw, ih = self.base_img.size
        return max(1.0, min(8.0, 6000.0 / max(iw, ih)))  # حد أقصى لحجم الصورة المكبّرة حفاظًا على الذاكرة

    def _zoom_to(self, new_zoom: float, cx=None, cy=None):
        """تغيير التكبير مع إبقاء النقطة (cx, cy) من النافذة ثابتة تحت المؤشر."""
        if self.base_img is None:
            return
        new_zoom = max(self.MIN_ZOOM, min(self._max_zoom(), new_zoom))
        if cx is None:
            cx = self.canvas.winfo_width() / 2
        if cy is None:
            cy = self.canvas.winfo_height() / 2
        ix = (self.canvas.canvasx(cx) - self._ox) / self.zoom
        iy = (self.canvas.canvasy(cy) - self._oy) / self.zoom
        self.zoom = new_zoom
        self.fit_mode = False
        self._render()
        self.canvas.xview_moveto(max(0.0, (ix * self.zoom + self._ox - cx) / self._sw))
        self.canvas.yview_moveto(max(0.0, (iy * self.zoom + self._oy - cy) / self._sh))

    def _zoom_at(self, factor: float, cx=None, cy=None):
        self._zoom_to(self.zoom * factor, cx, cy)

    def _on_wheel(self, event):
        self._zoom_at(1.15 if event.delta > 0 else 1 / 1.15, event.x, event.y)

    def _on_resize(self, _event):
        if self._resize_job:
            self.after_cancel(self._resize_job)
        self._resize_job = self.after(120, self.fit if self.fit_mode else self._render)

    def rotate(self):
        """تدوير للعرض فقط (لا يغيّر الملف الأصلي ولا نتيجة الاستخراج)."""
        if self.base_img is not None:
            self.base_img = self.base_img.rotate(-90, expand=True)
            self.fit()


# ============================================================
# أدوات مساعدة للسجل (تاريخ / عرض)
# ============================================================
PRINT_TYPE_NAMES = {
    "result_invoice": "نتيجة + فاتورة",
    "result": "نتيجة فقط",
    "invoice": "فاتورة فقط",
}


def normalize_date_input(value: str) -> str:
    """يحوّل تاريخ المستخدم (DD/MM/YYYY أو YYYY-MM-DD) إلى YYYY-MM-DD. يرجع '' إذا كان غير صالح."""
    value = (value or "").strip()
    if not value:
        return ""
    m = re.fullmatch(r"(\d{4})[-/](\d{1,2})[-/](\d{1,2})", value)
    if m:
        y, mo, d = m.groups()
        return f"{int(y):04d}-{int(mo):02d}-{int(d):02d}"
    m = re.fullmatch(r"(\d{1,2})[-/](\d{1,2})[-/](\d{4})", value)
    if m:
        d, mo, y = m.groups()
        return f"{int(y):04d}-{int(mo):02d}-{int(d):02d}"
    return ""


def display_datetime(value: str) -> str:
    try:
        return datetime.strptime(value, "%Y-%m-%d %H:%M:%S").strftime("%d/%m/%Y %H:%M")
    except Exception:
        return value or ""


ORDER_OPTIONS = {
    "الاسم (أبجديًا)": "name",
    "الأحدث أولًا": "newest",
    "الأقدم أولًا": "oldest",
    "رقم المريض": "number",
}

PRINT_TYPE_LABELS = {value: key for key, value in PRINT_TYPE_NAMES.items()}


def build_reports_pdf(output_path: str, records, print_type: str = "result_invoice",
                      template_fallback: str = "") -> None:
    """بناء ملف PDF واحد من عدة سجلات: نتيجة و/أو فاتورة حسب نوع الطباعة، ثم دمجها."""
    parts = []
    tmpdir = tempfile.mkdtemp(prefix="labrep_")
    try:
        for i, rec in enumerate(records):
            template = rec.get("template") or template_fallback or ""
            patient = dict(rec.get("patient") or {})
            patient["created_at"] = rec.get("created_at", "")
            if print_type in ("result_invoice", "result"):
                part = os.path.join(tmpdir, f"{i}_result.pdf")
                result_rows = [tuple(row)[:4] for row in (rec.get("rows") or [])]
                generate_cbc_pdf(part, patient, template, result_rows)
                parts.append(part)
            if print_type in ("result_invoice", "invoice"):
                part = os.path.join(tmpdir, f"{i}_invoice.pdf")
                generate_invoice_pdf(part, patient, template, rec.get("rows") or [])
                parts.append(part)

        if not parts:
            raise ValueError("لا يوجد ما يمكن طباعته.")

        merged = fitz.open()
        try:
            for part in parts:
                src = fitz.open(part)
                try:
                    merged.insert_pdf(src)
                finally:
                    src.close()
            merged.save(output_path)
        finally:
            merged.close()
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


# ============================================================
# نافذة سجل الطباعة
# ============================================================
class PrintLogWindow(ctk.CTkToplevel):
    """يعرض عمليات الطباعة المسجلة (نوع الطباعة + الحساب الذي قام بها)."""

    def __init__(self, parent, db):
        super().__init__(parent)
        self.parent = parent
        self.db = db
        self.title(T("سجل الطباعة"))
        self.geometry("860x480")
        self.minsize(640, 360)
        register_child_window(self)
        set_window_icon(self)
        self.after(100, self.lift)
        self._build_ui()
        self.refresh()
        self.protocol("WM_DELETE_WINDOW", self.on_close)

    def _build_ui(self):
        table_frame = ctk.CTkFrame(self, fg_color="transparent")
        table_frame.pack(fill="both", expand=True, padx=14, pady=14)

        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure(
            "PrintLog.Treeview",
            background="#2B2B2B", fieldbackground="#2B2B2B", foreground="#E6E6E6",
            rowheight=27, borderwidth=0,
        )
        style.configure(
            "PrintLog.Treeview.Heading",
            background="#1F4E78", foreground="#FFFFFF", relief="flat",
            font=("Tahoma", 10, "bold"),
        )
        style.map("PrintLog.Treeview", background=[("selected", "#1E6F50")])

        columns = ("id", "report_id", "patient", "type", "operator", "created")
        headers = {
            "id": "#",
            "report_id": T("رقم السجل"),
            "patient": T("اسم المريض"),
            "type": T("نوع الطباعة"),
            "operator": T("الحساب"),
            "created": T("التاريخ والوقت"),
        }
        widths = {"id": 50, "report_id": 90, "patient": 210, "type": 150, "operator": 150, "created": 160}
        self.tree = ttk.Treeview(table_frame, columns=columns, show="headings",
                                 style="PrintLog.Treeview", selectmode="browse")
        for col in columns:
            self.tree.heading(col, text=headers[col], anchor="center")
            self.tree.column(col, width=widths[col], anchor="w" if col in ("patient", "operator") else "center")
        self.tree.pack(side="left", fill="both", expand=True)

        vsb = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        vsb.pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=vsb.set)

        bottom = ctk.CTkFrame(self, fg_color="transparent")
        bottom.pack(fill="x", padx=14, pady=(4, 12))
        self.count_lbl = ctk.CTkLabel(bottom, text="", font=F(12, True), anchor="w")
        self.count_lbl.pack(side="left", padx=6)
        ctk.CTkButton(bottom, text=T("تحديث"), width=90, font=F(12), command=self.refresh).pack(
            side="right", padx=5
        )
        ctk.CTkButton(bottom, text=T("إغلاق"), width=90, fg_color="#5A6268", hover_color="#43494F",
                      font=F(12), command=self.on_close).pack(side="right", padx=5)

    def refresh(self):
        for iid in self.tree.get_children():
            self.tree.delete(iid)
        try:
            rows = self.db.get_print_log()
        except Exception as exc:
            messagebox.showerror(T("خطأ"), T(f"تعذر قراءة سجل الطباعة:\n{exc}"), parent=self)
            return
        for row in rows:
            self.tree.insert("", "end", values=(
                row.get("id", ""),
                row.get("report_id", ""),
                row.get("patient_name") or "-",
                PRINT_TYPE_NAMES.get(row.get("print_type", ""), row.get("print_type") or "-"),
                row.get("operator_name") or "-",
                display_datetime(row.get("created_at", "")),
            ))
        self.count_lbl.configure(text=T(f"عدد العمليات: {len(rows)}"))

    def on_close(self):
        try:
            if getattr(self.parent, "_print_log_win", None) is self:
                self.parent._print_log_win = None
            elif getattr(self.parent.parent, "_print_log_win", None) is self:
                self.parent.parent._print_log_win = None
        except Exception:
            pass
        self.destroy()


# ============================================================
# نافذة سجل التدقيق
# ============================================================
class AuditLogWindow(ctk.CTkToplevel):
    """يعرض العمليات الحساسة (مثل حذف السجلات) مع الحساب والتاريخ."""

    ACTION_NAMES = {
        "delete": "حذف سجل",
        "login": "دخول ناجح",
        "login_failed": "دخول خاطئ",
        "lockout": "قفل حساب",
        "password_change": "تغيير كلمة مرور",
        "user_create": "إنشاء حساب",
        "user_update": "تعديل حساب",
    }

    def __init__(self, parent, db):
        super().__init__(parent)
        self.parent = parent
        self.db = db
        self.title(T("سجل التدقيق"))
        self.geometry("900x480")
        self.minsize(680, 360)
        register_child_window(self)
        set_window_icon(self)
        self.after(100, self.lift)
        self._build_ui()
        self.refresh()
        self.protocol("WM_DELETE_WINDOW", self.on_close)

    def _build_ui(self):
        table_frame = ctk.CTkFrame(self, fg_color="transparent")
        table_frame.pack(fill="both", expand=True, padx=14, pady=14)

        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure(
            "Audit.Treeview",
            background="#2B2B2B", fieldbackground="#2B2B2B", foreground="#E6E6E6",
            rowheight=27, borderwidth=0,
        )
        style.configure(
            "Audit.Treeview.Heading",
            background="#1F4E78", foreground="#FFFFFF", relief="flat",
            font=("Tahoma", 10, "bold"),
        )
        style.map("Audit.Treeview", background=[("selected", "#1E6F50")])

        columns = ("id", "action", "report_id", "username", "details", "created")
        headers = {
            "id": "#",
            "action": T("العملية"),
            "report_id": T("رقم السجل"),
            "username": T("الحساب"),
            "details": T("التفاصيل"),
            "created": T("التاريخ والوقت"),
        }
        widths = {"id": 50, "action": 110, "report_id": 90, "username": 140,
                  "details": 300, "created": 160}
        self.tree = ttk.Treeview(table_frame, columns=columns, show="headings",
                                 style="Audit.Treeview", selectmode="browse")
        for col in columns:
            self.tree.heading(col, text=headers[col], anchor="center")
            self.tree.column(col, width=widths[col],
                             anchor="w" if col in ("username", "details") else "center")
        self.tree.pack(side="left", fill="both", expand=True)

        vsb = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        vsb.pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=vsb.set)

        bottom = ctk.CTkFrame(self, fg_color="transparent")
        bottom.pack(fill="x", padx=14, pady=(4, 12))
        self.count_lbl = ctk.CTkLabel(bottom, text="", font=F(12, True), anchor="w")
        self.count_lbl.pack(side="left", padx=6)
        ctk.CTkButton(bottom, text=T("تحديث"), width=90, font=F(12), command=self.refresh).pack(
            side="right", padx=5
        )
        ctk.CTkButton(bottom, text=T("إغلاق"), width=90, fg_color="#5A6268", hover_color="#43494F",
                      font=F(12), command=self.on_close).pack(side="right", padx=5)

    def refresh(self):
        for iid in self.tree.get_children():
            self.tree.delete(iid)
        try:
            rows = self.db.get_audit_log()
        except Exception as exc:
            messagebox.showerror(T("خطأ"), T(f"تعذر قراءة سجل التدقيق:\n{exc}"), parent=self)
            return
        for row in rows:
            action = row.get("action", "")
            self.tree.insert("", "end", values=(
                row.get("id", ""),
                T(self.ACTION_NAMES.get(action, action or "-")),
                row.get("report_id", ""),
                row.get("username") or "-",
                row.get("details") or "-",
                display_datetime(row.get("created_at", "")),
            ))
        self.count_lbl.configure(text=T(f"عدد العمليات: {len(rows)}"))

    def on_close(self):
        try:
            if getattr(self.parent, "_audit_log_win", None) is self:
                self.parent._audit_log_win = None
        except Exception:
            pass
        self.destroy()


# ============================================================
# نافذة تسجيل الدخول وإدارة الحسابات
# ============================================================
class LoginWindow(ctk.CTkToplevel):
    """تسجيل الدخول وإنشاء حساب وتعديل الحساب وتغيير كلمة المرور."""

    def __init__(self, parent, db):
        super().__init__(parent)
        self.parent = parent
        self.db = db
        self.title(T("تسجيل الدخول / إدارة الحساب"))
        self.geometry("470x660")
        self.minsize(440, 600)
        register_child_window(self)
        set_window_icon(self)
        self.after(100, self.lift)
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self._build_ui()

    def _entry(self, master, label, show=None, value=""):
        ctk.CTkLabel(master, text=label, font=F(12, True), anchor="w").pack(fill="x", padx=16, pady=(10, 2))
        entry = ctk.CTkEntry(master, font=F(12), show=show)
        entry.pack(fill="x", padx=16)
        if value:
            entry.insert(0, value)
        return entry

    def _build_ui(self):
        tabs = ctk.CTkTabview(self)
        tabs.pack(fill="both", expand=True, padx=12, pady=12)
        login_tab = tabs.add(T("تسجيل الدخول"))
        create_tab = tabs.add(T("إنشاء حساب"))
        edit_tab = tabs.add(T("تعديل حساب"))
        password_tab = tabs.add(T("تغيير كلمة المرور"))

        current = self.parent.current_user or {}

        # ---------- تبويب الدخول ----------
        self.login_status = ctk.CTkLabel(
            login_tab,
            text=T("لا توجد حسابات بعد. استخدم تبويب «إنشاء حساب».")
            if self.db.count_users() == 0 else T("أدخل بيانات الحساب لتسجيل الدخول."),
            font=F(12), wraplength=390, justify="right",
        )
        self.login_status.pack(fill="x", padx=16, pady=(12, 2))
        self.login_user = self._entry(login_tab, T("اسم المستخدم"), value=current.get("username", ""))
        self.login_pass = self._entry(login_tab, T("كلمة المرور"), show="*")
        self.login_pass.bind("<Return>", lambda _e: self.do_login())
        ctk.CTkButton(login_tab, text=T("دخول"), height=36, font=F(13, True),
                      command=self.do_login).pack(fill="x", padx=16, pady=(18, 6))
        if current:
            ctk.CTkButton(login_tab, text=T("تسجيل الخروج من الحساب الحالي"), height=32,
                          font=F(12), fg_color="#8B2635", hover_color="#641B26",
                          command=self.do_logout).pack(fill="x", padx=16, pady=4)

        # ---------- تبويب إنشاء حساب ----------
        self.create_user = self._entry(create_tab, T("اسم المستخدم"))
        self.create_display = self._entry(create_tab, T("الاسم الكامل (اختياري)"))
        self.create_pass = self._entry(create_tab, T("كلمة المرور"), show="*")
        self.create_pass2 = self._entry(create_tab, T("تأكيد كلمة المرور"), show="*")
        ctk.CTkLabel(create_tab, text=T("نوع الحساب"), font=F(12, True),
                     anchor="w").pack(fill="x", padx=16, pady=(10, 2))
        default_role = T("مدير") if self.db.count_users() == 0 else T("مستخدم")
        self.create_role = ctk.CTkOptionMenu(
            create_tab, values=[T("مستخدم"), T("مدير")], font=F(12),
            dropdown_font=F(12), dynamic_resizing=False,
        )
        self.create_role.set(default_role)
        self.create_role.pack(fill="x", padx=16)
        ctk.CTkLabel(create_tab, text=T("أول حساب في البرنامج يصبح مديرًا تلقائيًا."),
                     font=F(11), justify="right", text_color="#A0A0A0",
                     ).pack(fill="x", padx=16, pady=(4, 0))
        ctk.CTkLabel(
            create_tab,
            text=T(f"سياسة كلمة المرور: {self.db.PASSWORD_MIN_LENGTH} أحرف على الأقل، "
                   "ويُقبل الأرقام فقط (مثال: 1234)."),
            font=F(11), wraplength=390, justify="right", text_color="#A0A0A0",
        ).pack(fill="x", padx=16, pady=(6, 0))
        ctk.CTkButton(create_tab, text=T("إنشاء الحساب"), height=36, font=F(13, True),
                      command=self.do_create).pack(fill="x", padx=16, pady=(12, 6))

        # ---------- تبويب تعديل الحساب ----------
        self.edit_user = self._entry(edit_tab, T("اسم المستخدم الحالي"), value=current.get("username", ""))
        self.edit_pass = self._entry(edit_tab, T("كلمة المرور الحالية"), show="*")
        self.edit_new_user = self._entry(edit_tab, T("اسم المستخدم الجديد (اختياري)"))
        self.edit_display = self._entry(edit_tab, T("الاسم الكامل"), value=current.get("display_name", ""))
        ctk.CTkButton(edit_tab, text=T("حفظ التعديلات"), height=36, font=F(13, True),
                      command=self.do_edit).pack(fill="x", padx=16, pady=(18, 6))

        # ---------- تبويب تغيير كلمة المرور ----------
        self.pwd_user = self._entry(password_tab, T("اسم المستخدم"), value=current.get("username", ""))
        self.pwd_old = self._entry(password_tab, T("كلمة المرور الحالية"), show="*")
        self.pwd_new = self._entry(password_tab, T("كلمة المرور الجديدة"), show="*")
        self.pwd_new2 = self._entry(password_tab, T("تأكيد كلمة المرور الجديدة"), show="*")
        ctk.CTkLabel(
            password_tab,
            text=T(f"سياسة كلمة المرور: {self.db.PASSWORD_MIN_LENGTH} أحرف على الأقل، "
                   "ويُقبل الأرقام فقط (مثال: 1234)."),
            font=F(11), wraplength=390, justify="right", text_color="#A0A0A0",
        ).pack(fill="x", padx=16, pady=(6, 0))
        ctk.CTkButton(password_tab, text=T("تغيير كلمة المرور"), height=36, font=F(13, True),
                      command=self.do_change_password).pack(fill="x", padx=16, pady=(12, 6))

        if self.db.count_users() == 0:
            tabs.set(T("إنشاء حساب"))

        ctk.CTkButton(self, text=T("إغلاق"), width=110, height=32, fg_color="#5A6268",
                      hover_color="#43494F", font=F(12), command=self.on_close).pack(pady=(0, 12))

    # ---------- الإجراءات ----------
    def do_login(self):
        user, error = self.db.authenticate(self.login_user.get(), self.login_pass.get())
        if user is None:
            msg = error or "اسم المستخدم أو كلمة المرور غير صحيحة."
            self.login_status.configure(text=T(msg))
            messagebox.showerror(T("تعذر الدخول"), T(msg), parent=self)
            return
        self.parent.apply_login(user)
        messagebox.showinfo(T("تم الدخول"), T(f"مرحبًا {user['username']}"), parent=self)
        self.on_close()

    def do_logout(self):
        if not self.parent.current_user:
            return
        if not messagebox.askyesno(T("تسجيل الخروج"), T("هل تريد تسجيل الخروج من الحساب الحالي؟"), parent=self):
            return
        self.parent.apply_login(None)
        messagebox.showinfo(T("تم الخروج"), T("تم تسجيل الخروج."), parent=self)
        self.on_close()

    def do_create(self):
        if self.create_pass.get() != self.create_pass2.get():
            messagebox.showerror(T("خطأ"), T("كلمتا المرور غير متطابقتين."), parent=self)
            return
        role = "admin" if self.create_role.get() == T("مدير") else "user"
        current = self.parent.current_user or {}
        is_admin = (current.get("role") or "").lower() == "admin"
        if self.db.count_users() == 0:
            role = "admin"  # أول حساب مدير دائمًا
        elif role == "admin" and not is_admin:
            messagebox.showerror(
                T("صلاحية إنشاء حساب"),
                T("إنشاء حساب مدير متاح للمدير فقط. اختر «مستخدم» أو سجّل الدخول كمدير."),
                parent=self,
            )
            return
        try:
            user = self.db.create_user(
                self.create_user.get(), self.create_pass.get(), self.create_display.get(), role=role
            )
        except Exception as exc:
            messagebox.showerror(T("خطأ"), T(str(exc)), parent=self)
            return
        self.parent.apply_login(user)
        role_name = "مدير" if role == "admin" else "مستخدم"
        messagebox.showinfo(T("تم إنشاء الحساب"),
                            T(f"تم إنشاء الحساب ({role_name}) وتسجيل الدخول باسم: {user['username']}"),
                            parent=self)
        self.on_close()

    def do_edit(self):
        try:
            user = self.db.update_user(
                self.edit_user.get(), self.edit_pass.get(),
                new_username=self.edit_new_user.get(), display_name=self.edit_display.get(),
            )
        except Exception as exc:
            messagebox.showerror(T("خطأ"), T(str(exc)), parent=self)
            return
        self.parent.apply_login(user)
        messagebox.showinfo(T("تم التعديل"), T("تم حفظ بيانات الحساب."), parent=self)
        self.on_close()

    def do_change_password(self):
        if self.pwd_new.get() != self.pwd_new2.get():
            messagebox.showerror(T("خطأ"), T("كلمتا المرور الجديدتان غير متطابقتين."), parent=self)
            return
        try:
            self.db.change_password(self.pwd_user.get(), self.pwd_old.get(), self.pwd_new.get())
        except Exception as exc:
            messagebox.showerror(T("خطأ"), T(str(exc)), parent=self)
            return
        messagebox.showinfo(T("تم التغيير"), T("تم تغيير كلمة المرور بنجاح."), parent=self)
        self.on_close()

    def on_close(self):
        try:
            if getattr(self.parent, "_login_win", None) is self:
                self.parent._login_win = None
        except Exception:
            pass
        self.destroy()


# ============================================================
# نافذة سجل النتائج (قاعدة البيانات)
# ============================================================
class ResultsLogWindow(ctk.CTkToplevel):
    """سجل النتائج المحفوظة: يفتح افتراضيًا على نتائج اليوم مع بحث ونطاق تاريخ وترتيب."""

    def __init__(self, parent, db):
        super().__init__(parent)
        self.parent = parent
        self.db = db
        self.title(T("سجل النتائج المحفوظة"))
        self.geometry("1180x720")
        self.minsize(900, 520)
        register_child_window(self)
        set_window_icon(self)
        self.after(100, self.lift)
        self._records: dict = {}
        self._print_log_win = None
        self._audit_log_win = None
        self._build_ui()
        # العرض الافتراضي: نتائج اليوم فقط لتسريع الفتح عند وجود سجلات كثيرة
        today = datetime.now().strftime("%d/%m/%Y")
        self.date_from_var.set(today)
        self.date_to_var.set(today)
        self.refresh()
        self.protocol("WM_DELETE_WINDOW", self.on_close)

    # ---------- بناء الواجهة ----------
    def _build_ui(self):
        top = ctk.CTkFrame(self)
        top.pack(fill="x", padx=14, pady=(14, 6))

        # مسار قاعدة البيانات (للمشاركة بين أجهزة)
        db_row = ctk.CTkFrame(top, fg_color="transparent")
        db_row.pack(fill="x", pady=(2, 6))
        ctk.CTkLabel(db_row, text=T("قاعدة البيانات:"), font=F(12, True)).pack(side="left", padx=(10, 4))
        self.db_path_var = tk.StringVar(value=getattr(self.parent, "get_db_path", lambda: "")())
        db_entry = ctk.CTkEntry(db_row, textvariable=self.db_path_var, font=F(11))
        db_entry.pack(side="left", padx=4, fill="x", expand=True)
        db_entry.bind("<Return>", lambda _e: self.apply_db_path())
        ctk.CTkButton(db_row, text=T("استعراض"), width=80, font=F(12), fg_color="#5A6268",
                      hover_color="#43494F", command=self.browse_db_path).pack(side="left", padx=4)
        ctk.CTkButton(db_row, text=T("ملف جديد/مكان"), width=110, font=F(12), fg_color="#1F4E78",
                      hover_color="#153754", command=self.browse_new_db_path).pack(side="left", padx=4)
        ctk.CTkButton(db_row, text=T("فتح/استخدام"), width=100, font=F(12, True), fg_color="#1E6F50",
                      hover_color="#15523B", command=self.apply_db_path).pack(side="left", padx=4)
        ctk.CTkButton(db_row, text=T("الافتراضي"), width=80, font=F(12), fg_color="#5A6268",
                      hover_color="#43494F", command=self.use_default_db_path).pack(side="left", padx=(4, 10))

        # نطاق التاريخ + أزرار سريعة
        date_row = ctk.CTkFrame(top, fg_color="transparent")
        date_row.pack(fill="x", pady=(2, 4))
        ctk.CTkLabel(date_row, text=T("من تاريخ:"), font=F(12, True)).pack(side="left", padx=(10, 4))
        self.date_from_var = tk.StringVar()
        ctk.CTkEntry(date_row, textvariable=self.date_from_var, width=130, font=F(12),
                     placeholder_text="DD/MM/YYYY").pack(side="left", padx=4)
        ctk.CTkLabel(date_row, text=T("إلى تاريخ:"), font=F(12, True)).pack(side="left", padx=(12, 4))
        self.date_to_var = tk.StringVar()
        ctk.CTkEntry(date_row, textvariable=self.date_to_var, width=130, font=F(12),
                     placeholder_text="DD/MM/YYYY").pack(side="left", padx=4)
        ctk.CTkButton(date_row, text=T("الكل"), width=64, font=F(12), fg_color="#5A6268",
                      hover_color="#43494F", command=self._set_all_dates).pack(side="left", padx=(12, 4))
        ctk.CTkButton(date_row, text=T("هذا الشهر"), width=90, font=F(12, True), fg_color="#8B2635",
                      hover_color="#641B26", command=self._set_this_month).pack(side="left", padx=4)
        ctk.CTkButton(date_row, text=T("اليوم"), width=64, font=F(12, True), fg_color="#1F4E78",
                      hover_color="#153754", command=self._set_today).pack(side="left", padx=4)

        # البحث والترتيب ونوع الطباعة
        filter_row = ctk.CTkFrame(top, fg_color="transparent")
        filter_row.pack(fill="x", pady=4)
        ctk.CTkLabel(filter_row, text=T("بحث:"), font=F(12, True)).pack(side="left", padx=(10, 4))
        self.query_var = tk.StringVar()
        search_entry = ctk.CTkEntry(filter_row, textvariable=self.query_var, width=300, font=F(12),
                                    placeholder_text=T("اسم المريض أو الرقم القومي أو رقم الفاتورة"))
        search_entry.pack(side="left", padx=4)
        search_entry.bind("<Return>", lambda _e: self.refresh())

        ctk.CTkLabel(filter_row, text=T("ترتيب حسب:"), font=F(12, True)).pack(side="left", padx=(16, 4))
        self.order_var = tk.StringVar(value=list(ORDER_OPTIONS.keys())[0])
        ctk.CTkComboBox(filter_row, values=list(ORDER_OPTIONS.keys()), variable=self.order_var,
                        width=155, font=F(12), dropdown_font=F(12),
                        command=lambda _v: self.refresh()).pack(side="left", padx=4)

        ctk.CTkLabel(filter_row, text=T("نوع الطباعة:"), font=F(12, True)).pack(side="left", padx=(16, 4))
        self.print_type_var = tk.StringVar(value=PRINT_TYPE_NAMES["result_invoice"])
        ctk.CTkComboBox(filter_row, values=list(PRINT_TYPE_NAMES.values()),
                        variable=self.print_type_var, width=160, font=F(12),
                        dropdown_font=F(12)).pack(side="left", padx=4)

        # أزرار الإجراءات الجماعية
        action_row = ctk.CTkFrame(top, fg_color="transparent")
        action_row.pack(fill="x", pady=(4, 2))
        ctk.CTkButton(action_row, text=T("تحديث"), width=80, font=F(12, True),
                      command=self.refresh).pack(side="left", padx=(10, 4))
        self.delete_btn = ctk.CTkButton(
            action_row, text=T("حذف المحدد (0)"), width=130, font=F(12, True),
            fg_color="#8B2635", hover_color="#641B26", command=self.delete_selected,
        )
        self.delete_btn.pack(side="left", padx=4)
        self.print_btn = ctk.CTkButton(
            action_row, text=T("طباعة المحدد (0)"), width=140, font=F(12, True),
            fg_color="#8B2635", hover_color="#641B26",
            command=lambda: self.open_selected(print_now=True),
        )
        self.print_btn.pack(side="left", padx=4)
        ctk.CTkButton(action_row, text=T("تحديد الكل"), width=100, font=F(12), fg_color="#1F4E78",
                      hover_color="#153754", command=self.select_all).pack(side="left", padx=4)
        ctk.CTkButton(action_row, text=T("سجل الطباعة"), width=110, font=F(12), fg_color="#5A6268",
                      hover_color="#43494F", command=self.open_print_log).pack(side="left", padx=4)
        ctk.CTkButton(action_row, text=T("سجل التدقيق"), width=110, font=F(12), fg_color="#5A6268",
                      hover_color="#43494F", command=self.open_audit_log).pack(side="left", padx=4)
        ctk.CTkButton(action_row, text=T("نسخة احتياطية"), width=120, font=F(12), fg_color="#1F4E78",
                      hover_color="#153754", command=self.make_backup).pack(side="left", padx=4)
        self.count_lbl = ctk.CTkLabel(action_row, text="", font=F(12, True), anchor="e")
        self.count_lbl.pack(side="right", padx=10)

        # ---------- الجدول ----------
        table_frame = ctk.CTkFrame(self, fg_color="transparent")
        table_frame.pack(fill="both", expand=True, padx=14, pady=6)

        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure(
            "Lab.Treeview",
            background="#2B2B2B", fieldbackground="#2B2B2B", foreground="#E6E6E6",
            rowheight=27, borderwidth=0,
        )
        style.configure(
            "Lab.Treeview.Heading",
            background="#1F4E78", foreground="#FFFFFF", relief="flat",
            font=("Tahoma", 10, "bold"),
        )
        style.map("Lab.Treeview", background=[("selected", "#1E6F50")])

        columns = ("id", "name", "national_id", "invoice", "patient_no", "lab_no",
                   "lab_manager", "created", "operator", "tests")
        headers = {
            "id": "#",
            "name": T("اسم المريض"),
            "national_id": T("الرقم القومي"),
            "invoice": T("رقم الفاتورة"),
            "patient_no": T("رقم المريض"),
            "lab_no": T("رقم المعمل"),
            "lab_manager": T("مدير المعمل"),
            "created": T("تاريخ الحفظ"),
            "operator": T("الحساب"),
            "tests": T("عدد التحاليل"),
        }
        widths = {
            "id": 50, "name": 190, "national_id": 130, "invoice": 110, "patient_no": 100,
            "lab_no": 100, "lab_manager": 130, "created": 135, "operator": 130, "tests": 90,
        }
        self.tree = ttk.Treeview(table_frame, columns=columns, show="headings",
                                 style="Lab.Treeview", selectmode="extended")
        for col in columns:
            self.tree.heading(col, text=headers[col], anchor="center")
            self.tree.column(col, width=widths[col], anchor="w" if col == "name" else "center")

        table_frame.grid_rowconfigure(0, weight=1)
        table_frame.grid_columnconfigure(0, weight=1)
        self.tree.grid(row=0, column=0, sticky="nsew")

        vsb = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        vsb.grid(row=0, column=1, sticky="ns")
        hsb = ttk.Scrollbar(table_frame, orient="horizontal", command=self.tree.xview)
        hsb.grid(row=1, column=0, sticky="ew")
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self.tree.bind("<Double-1>", lambda _e: self.open_selected())
        self.tree.bind("<<TreeviewSelect>>", lambda _e: self._update_selection_buttons())

        # ---------- الأزرار السفلية ----------
        bottom = ctk.CTkFrame(self, fg_color="transparent")
        bottom.pack(fill="x", padx=14, pady=(4, 12))

        ctk.CTkButton(bottom, text=T("إغلاق"), width=90, fg_color="#5A6268",
                      hover_color="#43494F", font=F(12), command=self.on_close).pack(side="right", padx=5)
        ctk.CTkButton(bottom, text=T("عرض التقرير"), width=120, fg_color="#1E6F50",
                      hover_color="#15523B", font=F(12, True),
                      command=self.open_selected).pack(side="right", padx=5)

    # ---------- البحث ----------
    def _set_today(self):
        today = datetime.now().strftime("%d/%m/%Y")
        self.date_from_var.set(today)
        self.date_to_var.set(today)
        self.refresh()

    def _set_this_month(self):
        now = datetime.now()
        self.date_from_var.set(now.replace(day=1).strftime("%d/%m/%Y"))
        self.date_to_var.set(now.strftime("%d/%m/%Y"))
        self.refresh()

    def _set_all_dates(self):
        self.date_from_var.set("")
        self.date_to_var.set("")
        self.refresh()

    def _reset_search(self):
        self.query_var.set("")
        self.date_from_var.set("")
        self.date_to_var.set("")
        self.order_var.set(list(ORDER_OPTIONS.keys())[0])
        self.refresh()

    def refresh(self):
        date_from = normalize_date_input(self.date_from_var.get())
        date_to = normalize_date_input(self.date_to_var.get())
        for raw, norm in ((self.date_from_var.get(), date_from), (self.date_to_var.get(), date_to)):
            if raw.strip() and not norm:
                messagebox.showwarning(T("تنبيه"), T("صيغة التاريخ يجب أن تكون DD/MM/YYYY"), parent=self)
                return
        try:
            records = self.db.search(
                query=self.query_var.get(), date_from=date_from, date_to=date_to,
                order=ORDER_OPTIONS.get(self.order_var.get(), "name"),
            )
        except Exception as exc:
            messagebox.showerror(T("خطأ"), T(f"تعذر قراءة سجل النتائج:\n{exc}"), parent=self)
            return

        for iid in self.tree.get_children():
            self.tree.delete(iid)
        self._records.clear()
        for rec in records:
            iid = str(rec["id"])
            self._records[iid] = rec
            self.tree.insert("", "end", iid=iid, values=(
                rec["id"],
                rec["patient_name"] or "-",
                rec["national_id"] or "-",
                rec["invoice_no"] or "-",
                rec["patient_no"] or "-",
                rec["lab_no"] or "-",
                rec["lab_manager"] or "-",
                display_datetime(rec["created_at"]),
                rec["operator_name"] or "-",
                rec["tests_count"],
            ))
        self.count_lbl.configure(text=T(f"عدد السجلات: {len(records)}"))
        self._update_selection_buttons()

    # ---------- قاعدة البيانات ----------
    def refresh_db_path(self):
        try:
            self.db_path_var.set(self.parent.get_db_path())
        except Exception:
            pass

    def browse_db_path(self):
        path = self.parent.browse_database_path()
        if path:
            self.db_path_var.set(path)

    def browse_new_db_path(self):
        path = self.parent.browse_new_database_path()
        if path:
            self.db_path_var.set(path)

    def use_default_db_path(self):
        self.db_path_var.set(DEFAULT_DB_FILE)
        self.apply_db_path()

    def apply_db_path(self):
        if self.parent.set_database_path(self.db_path_var.get(), show_message=True):
            self.refresh_db_path()
            self.refresh()

    # ---------- الإجراءات ----------
    def _current_user(self):
        return getattr(self.parent, "current_user", None)

    def _is_admin(self) -> bool:
        user = self._current_user()
        return bool(user and (user.get("role") or "").lower() == "admin")

    def _update_selection_buttons(self):
        count = len(self.tree.selection())
        self.delete_btn.configure(
            text=T(f"حذف المحدد ({count})"),
            state="normal" if self._current_user() else "disabled",
        )
        self.print_btn.configure(text=T(f"طباعة المحدد ({count})"))

    def select_all(self):
        children = self.tree.get_children()
        if children:
            self.tree.selection_set(children)
        self._update_selection_buttons()

    def _selected_ids(self):
        return [int(iid) for iid in self.tree.selection() if str(iid).isdigit()]

    def _selected_records(self):
        ids = self._selected_ids()
        if not ids:
            messagebox.showinfo(T("تنبيه"), T("اختر سجلًا واحدًا على الأقل من القائمة أولاً."), parent=self)
            return []
        records = []
        for report_id in ids:
            rec = self.db.get_report(report_id)
            if rec:
                records.append(rec)
        if not records:
            messagebox.showwarning(T("تنبيه"), T("السجلات المحددة لا تحتوي على نتائج."), parent=self)
        return records

    def _print_type_key(self) -> str:
        return PRINT_TYPE_LABELS.get(self.print_type_var.get(), "result_invoice")

    def open_selected(self, print_now: bool = False):
        records = self._selected_records()
        if not records:
            return
        print_type = self._print_type_key()

        old = self.parent._preview_win
        try:
            if old is not None and old.winfo_exists():
                old.on_close()
        except Exception:
            pass
        self.parent._preview_win = None

        def _log_after_print():
            """يُستدعى فقط بعد نجاح إرسال الطباعة، فلا تُسجَّل عمليات أُلغيت أو فشلت."""
            operator = self.parent._collect_patient_data().get("operator_name", "")
            self.db.log_print(
                [(rec["id"], rec["patient"].get("patient_name", "")) for rec in records],
                operator=operator,
                print_type=print_type,
            )
            self.parent.log(
                f"تمت طباعة {len(records)} سجل (نوع الطباعة: {self.print_type_var.get()})."
            )
            try:
                if self._print_log_win is not None and self._print_log_win.winfo_exists():
                    self._print_log_win.refresh()
            except Exception:
                pass

        path = self.parent._ensure_db_preview_path()
        try:
            build_reports_pdf(path, records, print_type, self.parent.current_template_name)
            win = PDFPreviewWindow(
                self.parent, path, self.parent.log,
                on_print_success=_log_after_print if print_now else None,
            )
            self.parent._preview_win = win
        except Exception as exc:
            messagebox.showerror(T("خطأ"), T(f"تعذر إنشاء معاينة السجلات:\n{exc}"), parent=self)
            return

        if print_now:
            win.after(300, win.open_print_dialog)
        else:
            self.parent.log(f"تم فتح معاينة {len(records)} سجل (نوع الطباعة: {self.print_type_var.get()}).")

    def delete_selected(self):
        user = self._current_user()
        if not user:
            messagebox.showerror(
                T("صلاحية الحذف"),
                T("سجّل الدخول أولًا لحذف السجلات."), parent=self,
            )
            return

        ids = self._selected_ids()
        if not ids:
            messagebox.showinfo(T("تنبيه"), T("اختر سجلًا واحدًا على الأقل من القائمة أولاً."), parent=self)
            return
        names = []
        for report_id in ids:
            rec = self._records.get(str(report_id), {})
            names.append(rec.get("patient_name") or rec.get("patient_no") or f"#{report_id}")
        if not messagebox.askyesno(
            T("تأكيد الحذف"),
            T(f"هل تريد حذف {len(ids)} سجل؟\n({', '.join(names)})\n"
              "سيُخفى السجل من القائمة ويبقى في قاعدة البيانات، وتُسجَّل العملية باسمك في سجل التدقيق."),
            parent=self,
        ):
            return
        deleted = 0
        for report_id in ids:
            try:
                if self.db.delete_report(
                    report_id, username=user.get("username", ""), role=user.get("role", "")
                ):
                    deleted += 1
            except PermissionError as exc:
                messagebox.showerror(T("صلاحية الحذف"), T(str(exc)), parent=self)
                break
            except Exception as exc:
                messagebox.showerror(T("خطأ"), T(f"تعذر حذف السجل رقم {report_id}:\n{exc}"), parent=self)
                break
        self.parent.log(f"تم حذف {deleted} سجل من القائمة (حذف منطقي مع تسجيل في التدقيق).")
        self.refresh()

    def make_backup(self):
        try:
            path = self.db.create_backup()
        except Exception as exc:
            messagebox.showerror(T("خطأ"), T(f"تعذر إنشاء النسخة الاحتياطية:\n{exc}"), parent=self)
            return
        self.parent.log(f"نسخة احتياطية جديدة: {path}")
        messagebox.showinfo(T("نسخة احتياطية"), T(f"تم إنشاء نسخة احتياطية بنجاح:\n{path}"), parent=self)

    def open_audit_log(self):
        try:
            if self._audit_log_win is not None and self._audit_log_win.winfo_exists():
                self._audit_log_win.refresh()
                self._audit_log_win.lift()
                return
        except Exception:
            pass
        self._audit_log_win = AuditLogWindow(self, self.db)

    def open_print_log(self):
        try:
            if self._print_log_win is not None and self._print_log_win.winfo_exists():
                self._print_log_win.refresh()
                self._print_log_win.lift()
                return
        except Exception:
            pass
        self._print_log_win = PrintLogWindow(self, self.db)

    def on_close(self):
        for win in (self._print_log_win, self._audit_log_win):
            try:
                if win is not None and win.winfo_exists():
                    win.destroy()
            except Exception:
                pass
        try:
            if self.parent._log_win is self:
                self.parent._log_win = None
        except Exception:
            pass
        self.destroy()


# ============================================================
# التطبيق الرئيسي
# ============================================================
class CBCApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title(T("Lab Extractor"))
        self.geometry("1060x900")
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        # customtkinter يستبدل الأيقونة بعد إنشاء النافذة، لذلك نضبطها بعد تأخير بسيط
        try:
            self.after(250, lambda: self.iconbitmap(resource_path("icon.ico")))
        except Exception:
            pass

        self.config_data = load_saved_config()
        self.current_template_name = self.config_data.get("active_template")
        if self.current_template_name not in self.config_data["templates"]:
            self.current_template_name = next(iter(self.config_data["templates"]))

        self.selected_image_path = tk.StringVar(value="")
        self.auto_rotate_var = tk.BooleanVar(value=True)
        self.deskew_var = tk.BooleanVar(value=False)      # تصحيح الميل: معطّل افتراضيًا (أبطأ)
        self.ocr_attempts_var = tk.StringVar(value="4")   # 4 = سلوك النسخة الأصلية، و1 = أسرع
        self.test_items: list[dict] = []
        self.result_cache: dict[str, str] = {}  # للاحتفاظ بالنتائج عند تبديل القالب
        self.current_sex = "F"  # F = أنثى (الرفرنس الأساسي) ، M = ذكر (ref_male إن وُجد)
        self.last_boxes: list = []   # آخر نتيجة OCR للصورة الحالية (لتعبئة التحاليل المضافة لاحقًا)
        self.last_text = ""
        self.ocr_tried: set[str] = set()
        self.last_raw_text = ""  # آخر نص OCR كامل (للنسخ)
        self._img_win = None     # نافذة استعراض الصورة
        self._preview_win = None  # نافذة معاينة PDF
        self._auto_minimized: list = []
        self._temp_pdf_path = None

        # قاعدة بيانات سجل النتائج (المكتبة في ملف مستقل: lab_database.py)
        # يمكن تغيير مسار القاعدة من نافذة "سجل النتائج" لمشاركة قاعدة واحدة بين أجهزة متعددة.
        self.db_path = resolve_db_path(self.config_data)
        try:
            self.db = LabDatabase(self.db_path)
        except Exception as exc:
            messagebox.showerror(
                T("تعذر فتح قاعدة البيانات"),
                T(f"لم يتم فتح سجل النتائج:\n{exc}\n\nالمسار: {self.db_path}"),
            )
            self.destroy()
            raise SystemExit(1) from exc
        self.current_user = None      # الحساب المسجل الدخول (اسم التوثيق)
        self._login_win = None        # نافذة تسجيل الدخول
        self._log_win = None          # نافذة سجل النتائج
        self._db_preview_path = None  # ملف PDF مؤقت لمعاينة سجل محفوظ

        # حالة شريط التقدم
        self._extracting = False
        self._pb_value = 0.0
        self._pb_cap = 0.0
        self._pb_stage = ""

        # مدخلات رقمية: النتيجة/السعر بحد منزلتين. المدى المرجعي يقبل أي نص بدون تحقق
        # يُسمح بنص «السعر» لأنه نص العنصر الباهت (placeholder) وإلا يمنعه التحقق الرقمي
        self._price_placeholder = T("السعر")
        self._num_entry_vcmd = (
            self.register(lambda p: p == self._price_placeholder or is_numeric_entry(p, False)),
            "%P",
        )

        self._build_ui()
        self.load_template(self.current_template_name)
        self._refresh_user_indicator()

        # نسخة احتياطية تلقائية مرة واحدة يوميًا قبل أي تعديل على السجلات
        try:
            backup_path = self.db.auto_backup()
            if backup_path:
                self.log(f"نسخة احتياطية تلقائية: {backup_path}")
        except Exception as exc:
            self.log(f"تعذر إنشاء النسخة الاحتياطية التلقائية: {exc}")

        if not register_pdf_fonts():
            self.log("تحذير: لم يتم العثور على خط عربي لملف PDF. ضع خطًا في مجلد fonts باسم Regular.ttf وBold.ttf.")

        self.protocol("WM_DELETE_WINDOW", self._on_app_close)

        # عند تصغير البرنامج تُصغَّر نوافذه الفرعية معه، وتعود عند استعادته
        self.bind("<Unmap>", self._on_main_unmap, add="+")
        self.bind("<Map>", self._on_main_map, add="+")

    def _on_main_unmap(self, event):
        if event.widget is not self:
            return
        try:
            minimized = self.state() == "iconic"
        except Exception:
            minimized = False
        if not minimized:
            return
        for w in list(CHILD_WINDOWS):
            try:
                if w.winfo_exists() and w.state() == "normal":
                    w.iconify()
                    self._auto_minimized.append(w)
            except Exception:
                pass

    def _on_main_map(self, event):
        if event.widget is not self:
            return
        for w in self._auto_minimized:
            try:
                if w.winfo_exists():
                    w.deiconify()
            except Exception:
                pass
        self._auto_minimized = []

    # ---------- بناء الواجهة ----------
    def _build_ui(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=20, pady=(12, 6))

        ctk.CTkLabel(
            header, text=T("نظام استخراج التحاليل بالقوالب واستعراض وطباعة PDF"), font=F(20, True)
        ).pack(side="left", expand=True)

        self.login_btn = ctk.CTkButton(
            header, text=T("تسجيل الدخول"), width=120, height=34, font=F(12, True),
            fg_color="#1F4E78", hover_color="#153754", command=self.open_login,
        )
        self.login_btn.pack(side="right", padx=(6, 0))
        self.logout_btn = ctk.CTkButton(
            header, text=T("خروج"), width=70, height=34, font=F(12),
            fg_color="#5A6268", hover_color="#43494F", command=self.logout,
        )
        self.user_label = ctk.CTkLabel(header, text=T("غير مسجل"), font=F(12, True), anchor="e")
        self.user_label.pack(side="right", padx=(6, 6))

        # الصورة
        img_frame = ctk.CTkFrame(self)
        img_frame.pack(fill="x", padx=20, pady=5)

        ctk.CTkLabel(img_frame, text=T("صورة التقرير:"), font=F(13, True)).grid(
            row=0, column=0, padx=12, pady=8, sticky="w"
        )
        self.path_entry = ctk.CTkEntry(
            img_frame, textvariable=self.selected_image_path, width=450, font=F(12),
            placeholder_text=T("اختر ملف صورة..."),
        )
        self.path_entry.grid(row=0, column=1, padx=6, pady=8)
        ctk.CTkButton(img_frame, text=T("اختيار صورة"), width=110, font=F(12), command=self.browse_image).grid(
            row=0, column=2, padx=(10, 4), pady=8
        )
        ctk.CTkButton(
            img_frame, text=T("استعراض الصورة"), width=125, font=F(12), fg_color="#1E6F50",
            hover_color="#15523B", command=self.open_image_preview,
        ).grid(row=0, column=3, padx=(4, 10), pady=8)
        ctk.CTkCheckBox(
            img_frame, text=T("تجربة التدوير تلقائيًا"), font=F(12), variable=self.auto_rotate_var
        ).grid(row=1, column=1, padx=6, pady=(0, 8), sticky="w")
        ctk.CTkCheckBox(
            img_frame, text=T("تصحيح الميل (أبطأ)"), font=F(12), variable=self.deskew_var
        ).grid(row=1, column=2, padx=6, pady=(0, 8), sticky="w")
        attempts_box = ctk.CTkFrame(img_frame, fg_color="transparent")
        attempts_box.grid(row=1, column=3, padx=(4, 10), pady=(0, 8), sticky="e")
        ctk.CTkLabel(attempts_box, text=T("عدد المحاولات:"), font=F(12)).pack(side="right", padx=(4, 2))
        self.ocr_attempts_menu = ctk.CTkComboBox(
            attempts_box, values=["1", "2", "3", "4"], variable=self.ocr_attempts_var,
            width=64, font=F(12), dropdown_font=F(12), state="readonly",
        )
        self.ocr_attempts_menu.pack(side="right")

        # بيانات المريض
        patient_frame = ctk.CTkFrame(self)
        patient_frame.pack(fill="x", padx=20, pady=5)

        ctk.CTkLabel(patient_frame, text=T("بيانات المريض"), font=F(13, True)).grid(
            row=0, column=0, columnspan=5, padx=12, pady=(4, 2), sticky="w"
        )

        self.patient_name_entry = ctk.CTkEntry(patient_frame, placeholder_text=T("اسم المريض"), width=250, font=F(12))
        self.patient_name_entry.grid(row=1, column=0, padx=8, pady=6)
        self.patient_no_entry = ctk.CTkEntry(patient_frame, placeholder_text=T("رقم المريض"), width=150, font=F(12))
        self.patient_no_entry.grid(row=1, column=1, padx=8, pady=6)
        self.lab_no_entry = ctk.CTkEntry(patient_frame, placeholder_text=T("رقم المعمل Lab No"), width=150, font=F(12))
        self.lab_no_entry.grid(row=1, column=2, padx=8, pady=6)
        self.age_entry = ctk.CTkEntry(patient_frame, placeholder_text=T("العمر"), width=100, font=F(12))
        self.age_entry.grid(row=1, column=3, padx=8, pady=6)
        self.sex_entry = ctk.CTkEntry(patient_frame, placeholder_text=T("النوع"), width=100, font=F(12))
        self.sex_entry.grid(row=1, column=4, padx=8, pady=6)

        self.location_entry = ctk.CTkEntry(patient_frame, placeholder_text=T("الموقع"), width=250, font=F(12))
        self.location_entry.grid(row=2, column=0, padx=8, pady=6)
        self.doctor_entry = ctk.CTkEntry(patient_frame, placeholder_text=T("الطبيب المحوِّل"), width=150, font=F(12))
        self.doctor_entry.grid(row=2, column=1, padx=8, pady=6)

        # الرقم القومي بدل تواريخ السحب/الاعتماد، ومدير المعمل بدل رقم الفاتورة
        self.national_id_entry = ctk.CTkEntry(
            patient_frame, placeholder_text=T("الرقم القومي"), width=150, font=F(12)
        )
        self.national_id_entry.grid(row=2, column=2, padx=8, pady=6)
        self.lab_manager_entry = ctk.CTkEntry(
            patient_frame, placeholder_text=T("اسم مدير المعمل"), width=208, font=F(12)
        )
        self.lab_manager_entry.grid(row=2, column=3, columnspan=2, padx=8, pady=6)

        # القوالب
        tpl_frame = ctk.CTkFrame(self)
        tpl_frame.pack(fill="x", padx=20, pady=5)

        ctk.CTkLabel(tpl_frame, text=T("القالب (Template):"), font=F(13, True)).pack(side="left", padx=(12, 6), pady=8)

        self.template_var = tk.StringVar(value=self.current_template_name)
        self.template_combo = ctk.CTkComboBox(
            tpl_frame, values=list(self.config_data["templates"].keys()), variable=self.template_var,
            width=230, font=F(12), dropdown_font=F(12), command=self.on_template_selected,
        )
        self.template_combo.pack(side="left", padx=6, pady=8)

        ctk.CTkButton(tpl_frame, text=T("+ قالب جديد"), width=105, font=F(12), command=self.create_new_template).pack(
            side="left", padx=4, pady=8
        )
        ctk.CTkButton(
            tpl_frame, text=T("حفظ القالب والترتيب"), width=145, font=F(12), fg_color="#1F4E78",
            hover_color="#153754", command=self.save_current_template,
        ).pack(side="left", padx=4, pady=8)
        ctk.CTkButton(
            tpl_frame, text=T("حذف قالب"), width=100, font=F(12), fg_color="#8B2635",
            hover_color="#641B26", command=self.delete_current_template,
        ).pack(side="left", padx=4, pady=8)

        ctk.CTkLabel(tpl_frame, text=T("الجنس:"), font=F(13, True)).pack(side="left", padx=(16, 6), pady=8)
        self.sex_seg = ctk.CTkSegmentedButton(
            tpl_frame, values=[self._sex_label("F"), self._sex_label("M")], font=F(12),
            command=self._on_sex_selected,
        )
        self.sex_seg.pack(side="left", padx=4, pady=8)
        self.sex_seg.set(self._sex_label(self.current_sex))
        # كتابة (Male / Female / ذكر / انثى) في خانة النوع تضبط الاختيار تلقائيًا
        self.sex_entry.bind("<KeyRelease>", self._sync_sex_from_entry, add="+")

        # إضافة تحليل
        add_test_frame = ctk.CTkFrame(self)
        add_test_frame.pack(fill="x", padx=20, pady=5)

        ctk.CTkLabel(add_test_frame, text=T("إضافة تحليل:"), font=F(13, True)).grid(
            row=0, column=0, padx=(12, 6), pady=8, sticky="w"
        )
        self.new_test_entry = ctk.CTkEntry(
            add_test_frame, width=170, font=F(12), placeholder_text=T("اسم التحليل (مثال: HGB)")
        )
        self.new_test_entry.grid(row=0, column=1, padx=4, pady=8)
        self.new_test_entry.bind("<Return>", lambda _e: self.on_add_test_clicked())

        self.new_ref_entry = ctk.CTkEntry(
            add_test_frame, width=170, font=F(12), placeholder_text="12.0 - 15.5"
        )
        self.new_ref_entry.grid(row=0, column=2, padx=4, pady=8)
        self.new_ref_entry.bind("<FocusOut>", lambda _e: self._normalize_ref_entry(self.new_ref_entry), add="+")
        self.new_ref_entry.bind("<Return>", lambda _e: self._normalize_ref_entry(self.new_ref_entry), add="+")

        self.new_unit_entry = ctk.CTkEntry(add_test_frame, width=120, font=F(12), placeholder_text="Unit (g/dL)")
        self.new_unit_entry.grid(row=0, column=3, padx=4, pady=8)

        self.new_price_entry = ctk.CTkEntry(
            add_test_frame, width=110, font=F(12), placeholder_text=T("السعر"),
            validate="key", validatecommand=self._num_entry_vcmd,
        )
        self.new_price_entry.grid(row=0, column=4, padx=4, pady=8)

        ctk.CTkButton(add_test_frame, text=T("+ إضافة"), width=95, font=F(12), command=self.on_add_test_clicked).grid(
            row=0, column=5, padx=8, pady=8
        )

        # قائمة التحاليل
        self.tests_scroll = ctk.CTkScrollableFrame(
            self,
            height=170,
            label_text=T("التحاليل | النتيجة (تُطبع فقط إذا كانت لها قيمة) | Ref. Range | الوحدة | السعر | الترتيب"),
            label_font=F(12, True),
        )
        self.tests_scroll.pack(fill="x", padx=20, pady=5)

        # الأزرار الرئيسية: خمسة أزرار متساوية تتوزع على كامل العرض
        actions_frame = ctk.CTkFrame(self, fg_color="transparent")
        actions_frame.pack(fill="x", padx=20, pady=6)
        for col in range(5):
            actions_frame.grid_columnconfigure(col, weight=1, uniform="actions")

        self.extract_btn = ctk.CTkButton(
            actions_frame, text=T("1. استخراج التحاليل المحددة"), height=38, font=F(13, True),
            command=self.start_extraction,
        )
        self.extract_btn.grid(row=0, column=0, sticky="ew", padx=(0, 5))

        self.preview_btn = ctk.CTkButton(
            actions_frame, text=T("2. استعراض الملف"), height=38, fg_color="#1E6F50",
            hover_color="#15523B", font=F(13, True), command=self.preview_pdf,
        )
        self.preview_btn.grid(row=0, column=1, sticky="ew", padx=5)

        ctk.CTkButton(
            actions_frame, text=T("حفظ النتائج"), height=38, fg_color="#1F4E78",
            hover_color="#153754", font=F(13, True), command=self.save_results,
        ).grid(row=0, column=2, sticky="ew", padx=5)

        ctk.CTkButton(
            actions_frame, text=T("سجل النتائج"), height=38, fg_color="#5A6268",
            hover_color="#43494F", font=F(13, True), command=self.open_results_log,
        ).grid(row=0, column=3, sticky="ew", padx=5)

        ctk.CTkButton(
            actions_frame, text=T("مسح النتائج"), height=38, fg_color="#8B2635",
            hover_color="#641B26", font=F(13, True), command=self.clear_all_results,
        ).grid(row=0, column=4, sticky="ew", padx=(5, 0))

        # شريط تقدم مصغّر + أزرار نسخ في صف واحد
        bottom_bar = ctk.CTkFrame(self, fg_color="transparent")
        bottom_bar.pack(fill="x", padx=20, pady=(0, 2))

        ctk.CTkButton(
            bottom_bar, text=T("نسخ السجل"), width=85, height=26, font=F(11),
            fg_color="#3B4252", hover_color="#2E3440", command=self.copy_log,
        ).pack(side="right", padx=(6, 0))
        ctk.CTkButton(
            bottom_bar, text=T("نسخ نص OCR"), width=100, height=26, font=F(11),
            fg_color="#1F4E78", hover_color="#153754", command=self.copy_ocr_text,
        ).pack(side="right")

        self.progress_lbl = ctk.CTkLabel(bottom_bar, text="", font=F(11), width=230,
                                         anchor="e", justify="right")
        self.progress_lbl.pack(side="left")

        self.progress_bar = ctk.CTkProgressBar(bottom_bar, height=6)
        self.progress_bar.pack(side="left", fill="x", expand=True, padx=(4, 10))
        self.progress_bar.set(0)

        self.log_box = ctk.CTkTextbox(self, height=260, font=F(12), wrap="word")
        self.log_box.pack(fill="both", expand=True, padx=20, pady=(4, 12))
        # محاذاة سطور السجل من اليمين لتناسب النص العربي (tag على الـ Text الداخلي)
        try:
            self.log_box._textbox.tag_configure("rtl", justify="right")
        except Exception:
            pass
        self.log("جاهز.")

    # ---------- أدوات ----------
    def log(self, msg: str):
        try:
            self.log_box.insert("end", msg + "\n", "rtl")
        except Exception:
            self.log_box.insert("end", msg + "\n")
        self.log_box.see("end")

    def _clear_test_rows(self):
        for item in self.test_items:
            item["frame"].destroy()
        self.test_items.clear()

    def _render_all_rows_in_order(self):
        for item in self.test_items:
            item["frame"].pack_forget()
        for item in self.test_items:
            item["frame"].pack(fill="x", padx=6, pady=3)

    def _stash_results(self):
        """حفظ النتائج الحالية في الذاكرة المؤقتة حتى لا تضيع عند تبديل القالب."""
        for it in self.test_items:
            key = canon(it["name_entry"].get())
            if not key:
                continue
            val = limit_decimals(it["result_entry"].get().strip())
            # القيم الفارغة والصفرية لا تُحفظ؛ القيم الوصفية مثل Positive تبقى
            if val and not is_zero_value(val):
                self.result_cache[key] = val
            else:
                self.result_cache.pop(key, None)

    def _lookup_result(self, name: str, ref: str = "") -> str:
        """نتيجة التحليل من الذاكرة (بما فيها المرادفات)، وإلا من آخر OCR للصورة إن كان التحليل جديدًا."""
        for cand in build_candidate_names(name):
            key = canon(cand)
            if key in self.result_cache:
                cached = self.result_cache[key]
                if not is_zero_value(cached):
                    return cached

        main = canon(name)
        if main and self.last_boxes and main not in self.ocr_tried:
            self.ocr_tried.add(main)
            val, _starred, _raw, _conf = extract_value(name, self.last_boxes, self.last_text)
            val = limit_decimals(format_value(fix_decimal(val, ref, name), name)) if val else ""
            if val and not is_zero_value(val):
                self.result_cache[main] = val
                return val
        return ""

    def _autofill_row(self, item: dict):
        """عند تعديل اسم تحليل في القالب: تعبئة نتيجته تلقائيًا إن كانت معروفة."""
        if item not in self.test_items:
            return
        name = item["name_entry"].get().strip()
        if not name or item["result_entry"].get().strip():
            return
        val = self._lookup_result(name, item["ref_entry"].get().strip())
        if val:
            item["result_entry"].insert(0, val)

    def clear_all_results(self):
        if not messagebox.askyesno(
            T("مسح النتائج"),
            T("هل تريد مسح كل النتائج الحالية وبيانات المريض؟"),
        ):
            return

        # مسح نتائج التحاليل
        for it in self.test_items:
            it["result_entry"].delete(0, "end")
        self.result_cache = {}
        self.last_boxes = []
        self.last_text = ""
        self.last_raw_text = ""
        self.ocr_tried = set()

        # مسح بيانات المريض
        for entry in (
            self.patient_name_entry,
            self.patient_no_entry,
            self.lab_no_entry,
            self.age_entry,
            self.sex_entry,
            self.location_entry,
            self.doctor_entry,
            self.national_id_entry,
            self.lab_manager_entry,
        ):
            entry.delete(0, "end")
        if self.current_sex != "F":
            self._set_sex("F", write_entry=False)  # بيانات مريض جديدة: نعود للرفرنس الأساسي

        # مسح الصورة المختارة وإغلاق نافذة استعراضها
        self.selected_image_path.set("")
        if self._image_window_alive():
            self._img_win.destroy()
        self._img_win = None

        # تصفير شريط التقدم
        self._extracting = False
        self._pb_value = 0.0
        self._pb_stage = ""
        self.progress_bar.set(0)
        self.progress_lbl.configure(text="")

        # إعادة التركيز على النافذة حتى تظهر النصوص التوضيحية (placeholders)
        self.focus_set()

        self.log("تم مسح كل النتائج وبيانات المريض.")

    # ---------- القوالب ----------
    # ---------- الجنس والرفرنس رينج ----------
    def _sex_label(self, key: str) -> str:
        return T("ذكر") if key == "M" else T("أنثى")

    def _commit_ref(self, item: dict):
        """حفظ ما في خانة الرفرنس في خانة الجنس الحالي (الذكر لا يُخزَّن منفصلًا إن طابق الأنثى)."""
        txt = item["ref_entry"].get().strip()
        if self.current_sex == "M":
            item["ref_m"] = "" if txt == item["ref_f"].strip() else txt
        else:
            item["ref_f"] = txt

    def _show_ref(self, item: dict):
        txt = item["ref_m"] if (self.current_sex == "M" and item["ref_m"].strip()) else item["ref_f"]
        item["ref_entry"].delete(0, "end")
        if txt:
            # السماح بعرض القيم النصية القديمة (مثل Up to 50) دون كسر التحقق الرقمي للكتابة الجديدة
            self._insert_entry_text(item["ref_entry"], txt, bypass_validation=True)

    def _set_sex(self, sex: str, write_entry: bool = True):
        """تبديل الجنس: تتغير قيم الرفرنس فقط، أما النتائج والأسماء والوحدات فلا تتغير."""
        for it in self.test_items:
            self._commit_ref(it)
        self.current_sex = sex
        for it in self.test_items:
            self._show_ref(it)
        self.sex_seg.set(self._sex_label(sex))
        if write_entry:
            self.sex_entry.delete(0, "end")
            self.sex_entry.insert(0, "Male" if sex == "M" else "Female")
        self.log("تم تطبيق مدى الرفرنس: " + ("ذكر" if sex == "M" else "أنثى"))

    def _on_sex_selected(self, value: str):
        self._set_sex("M" if value == self._sex_label("M") else "F")

    def _sync_sex_from_entry(self, _event=None):
        t = self.sex_entry.get().strip().lower()
        key = None
        if t in {"male", "m", "ذكر", "ذ"}:
            key = "M"
        elif t in {"female", "f", "أنثى", "انثى", "أنثي", "انثي"}:
            key = "F"
        if key and key != self.current_sex:
            self._set_sex(key, write_entry=False)

    def _autosave_current_template(self, next_active: str = None):
        """حفظ تعديلات القالب الحالي (تحاليل/ترتيب/Ref/وحدة) في ملف JSON تلقائيًا."""
        cur = self.current_template_name
        if not self.test_items or cur not in self.config_data["templates"]:
            return
        self.config_data["templates"][cur] = self._collect_current_template_items()
        self.config_data["active_template"] = next_active or cur
        try:
            save_config_to_disk(self.config_data)
        except Exception as exc:
            self.log(f"تعذر الحفظ التلقائي للقالب: {exc}")

    def load_template(self, template_name: str, autosave: bool = True):
        if template_name not in self.config_data["templates"]:
            return
        if autosave:
            self._autosave_current_template(next_active=template_name)
        self._stash_results()
        self.current_template_name = template_name
        self.template_var.set(template_name)
        self._clear_test_rows()

        for cfg in self.config_data["templates"][template_name]:
            name = cfg.get("name", "")
            ref_f = cfg.get("ref", "")
            ref_m = cfg.get("ref_male", "")
            shown_ref = ref_m if (self.current_sex == "M" and ref_m.strip()) else ref_f
            self._append_test_item(
                name=name,
                ref_val=ref_f,
                unit_val=cfg.get("unit", ""),
                result_val=self._lookup_result(name, shown_ref),
                ref_male=ref_m,
                price_val=cfg.get("price", ""),
            )

        self._render_all_rows_in_order()
        self.log(f"تم تفعيل القالب: '{template_name}' ({len(self.test_items)} تحاليل).")

    def on_template_selected(self, selected_name: str):
        self.load_template(selected_name)

    def create_new_template(self):
        new_name = simpledialog.askstring(T("قالب جديد"), T("أدخل اسم القالب الجديد:"), parent=self)
        if not new_name or not new_name.strip():
            return
        clean_name = new_name.strip()
        if clean_name in self.config_data["templates"]:
            messagebox.showwarning(T("تنبيه"), T("هذا القالب موجود بالفعل."))
            return

        self.config_data["templates"][clean_name] = self._collect_current_template_items()
        self.config_data["active_template"] = clean_name
        save_config_to_disk(self.config_data)

        self.template_combo.configure(values=list(self.config_data["templates"].keys()))
        self.load_template(clean_name, autosave=False)
        self.log(f"تم إنشاء وحفظ القالب الجديد: '{clean_name}'")

    def delete_current_template(self):
        templates = self.config_data["templates"]
        if len(templates) <= 1:
            messagebox.showwarning(T("تنبيه"), T("يجب الإبقاء على قالب واحد على الأقل."))
            return

        tpl_to_delete = self.current_template_name
        if not messagebox.askyesno(T("تأكيد الحذف"), T(f"هل أنت متأكد من حذف القالب '{tpl_to_delete}'؟")):
            return

        del templates[tpl_to_delete]
        next_tpl = next(iter(templates.keys()))
        self.config_data["active_template"] = next_tpl
        save_config_to_disk(self.config_data)

        self.template_combo.configure(values=list(templates.keys()))
        self.load_template(next_tpl)
        self.log(f"تم حذف القالب '{tpl_to_delete}' والانتقال إلى '{next_tpl}'.")

    def _collect_current_template_items(self) -> list[dict]:
        items = []
        for it in self.test_items:
            self._commit_ref(it)
            name = it["name_entry"].get().strip()
            if name:
                entry = {"name": name, "ref": limit_ref_decimals(it["ref_f"].strip())}
                if it["ref_m"].strip():
                    entry["ref_male"] = limit_ref_decimals(it["ref_m"].strip())
                entry["unit"] = it["unit_entry"].get().strip()
                entry["price"] = limit_decimals(it["price_entry"].get().strip())
                items.append(entry)
        return items

    def save_current_template(self):
        tpl_name = self.current_template_name
        self.config_data["templates"][tpl_name] = self._collect_current_template_items()
        self.config_data["active_template"] = tpl_name
        try:
            save_config_to_disk(self.config_data)
            self.log(f"تم حفظ التحاليل والترتيب والوحدات والرفرنس رينج للقالب '{tpl_name}'.")
            messagebox.showinfo(T("تم الحفظ"), T(f"تم حفظ إعدادات وترتيب القالب '{tpl_name}' وسيُستعاد تلقائيًا."))
        except Exception as exc:
            self.log(f"فشل حفظ الإعدادات: {exc}")
            messagebox.showerror(T("خطأ"), T(f"تعذر حفظ الإعدادات:\n{exc}"))

    # ---------- صفوف التحاليل ----------
    @staticmethod
    def _normalize_result_entry(entry):
        """مسح القيمة الصفرية، وتنظيف شكل الرقم دون تقريب أو تغيير القيمة."""
        current = entry.get().strip()
        if is_zero_value(current):
            entry.delete(0, "end")
            return
        normalized = limit_decimals(current)
        if normalized != current:
            entry.delete(0, "end")
            if normalized:
                entry.insert(0, normalized)

    @staticmethod
    def _normalize_ref_entry(entry):
        """ضبط خانة المدى المرجعي عند مغادرتها أو الضغط على Enter."""
        current = entry.get().strip()
        normalized = normalize_ref(current)
        if normalized != current:
            CBCApp._insert_entry_text(entry, normalized, bypass_validation=True)

    @staticmethod
    def _insert_entry_text(entry, text: str, bypass_validation: bool = False):
        """إدخال نص في الحقل، مع إمكانية تجاوز التحقق للقيم القديمة غير الرقمية."""
        text = str(text or "")
        if not bypass_validation:
            if text:
                entry.insert(0, text)
            return
        inner = getattr(entry, "_entry", None)
        if inner is None:
            if text:
                entry.insert(0, text)
            return
        old_validate = inner.cget("validate")
        inner.configure(validate="none")
        try:
            entry.delete(0, "end")
            if text:
                entry.insert(0, text)
        finally:
            inner.configure(validate=old_validate)

    def _append_test_item(self, name: str, ref_val: str = "", unit_val: str = "", result_val: str = "",
                          ref_male: str = "", price_val: str = ""):
        row_frame = ctk.CTkFrame(self.tests_scroll)

        name_entry = ctk.CTkEntry(row_frame, width=120, font=F(12), placeholder_text=T("التحليل"))
        name_entry.insert(0, name)
        name_entry.pack(side="left", padx=(8, 4))

        res_entry = ctk.CTkEntry(
            row_frame, width=120, font=F(12), placeholder_text=T("النتيجة")
        )
        result_text = limit_decimals(result_val)
        if result_text and not is_zero_value(result_text):
            res_entry.insert(0, result_text)
        res_entry.pack(side="left", padx=4)
        res_entry.bind("<FocusOut>", lambda _e, e=res_entry: self._normalize_result_entry(e), add="+")
        res_entry.bind("<Return>", lambda _e, e=res_entry: self._normalize_result_entry(e), add="+")

        ref_entry = ctk.CTkEntry(
            row_frame, width=155, font=F(12), placeholder_text="12.0 - 15.5"
        )
        shown_ref = ref_male if (self.current_sex == "M" and ref_male.strip()) else ref_val
        if shown_ref:
            # خانة الرفرنس تقبل أي نص (رقمي أو وصفي) دون تحقق
            self._insert_entry_text(ref_entry, limit_ref_decimals(shown_ref), bypass_validation=True)
        ref_entry.pack(side="left", padx=4)
        ref_entry.bind("<FocusOut>", lambda _e, e=ref_entry: self._normalize_ref_entry(e), add="+")
        ref_entry.bind("<Return>", lambda _e, e=ref_entry: self._normalize_ref_entry(e), add="+")

        unit_entry = ctk.CTkEntry(row_frame, width=100, font=F(12), placeholder_text="Unit")
        if unit_val:
            unit_entry.insert(0, unit_val)
        unit_entry.pack(side="left", padx=4)

        price_entry = ctk.CTkEntry(
            row_frame, width=90, font=F(12), placeholder_text=T("السعر"),
            validate="key", validatecommand=self._num_entry_vcmd,
        )
        price_text = limit_decimals(price_val)
        if price_text and to_number(price_text) is not None:
            price_entry.insert(0, price_text)
        price_entry.pack(side="left", padx=4)

        item = {
            "frame": row_frame,
            "name_entry": name_entry,
            "result_entry": res_entry,
            "ref_entry": ref_entry,
            "ref_f": ref_val or "",      # رفرنس الأنثى / الأساسي
            "ref_m": ref_male or "",     # رفرنس الذكر (فارغ = نفس الأنثى)
            "unit_entry": unit_entry,
            "price_entry": price_entry,
        }

        name_entry.bind("<FocusOut>", lambda _e, it=item: self._autofill_row(it), add="+")
        name_entry.bind("<Return>", lambda _e, it=item: self._autofill_row(it), add="+")

        ctk.CTkButton(
            row_frame, text=T("حذف"), width=55, font=F(12), fg_color="#8B2635", hover_color="#641B26",
            command=lambda it=item: self.remove_test_item(it),
        ).pack(side="right", padx=6)
        ctk.CTkButton(
            row_frame, text="▼", width=36, fg_color="#3B4252", hover_color="#2E3440",
            command=lambda it=item: self.move_item_down(it),
        ).pack(side="right", padx=2)
        ctk.CTkButton(
            row_frame, text="▲", width=36, fg_color="#3B4252", hover_color="#2E3440",
            command=lambda it=item: self.move_item_up(it),
        ).pack(side="right", padx=2)

        self.test_items.append(item)

    def on_add_test_clicked(self):
        raw_names = self.new_test_entry.get().strip()
        if not raw_names:
            return
        ref_val = limit_ref_decimals(self.new_ref_entry.get().strip())
        unit_val = self.new_unit_entry.get().strip()
        price_val = limit_decimals(self.new_price_entry.get().strip())

        for part in [p.strip() for p in re.split(r"[,،\n]+", raw_names) if p.strip()]:
            self._append_test_item(name=part, ref_val=ref_val, unit_val=unit_val,
                                   result_val=self._lookup_result(part, ref_val),
                                   price_val=price_val)

        self._render_all_rows_in_order()
        self.new_test_entry.delete(0, "end")
        self.new_ref_entry.delete(0, "end")
        self.new_unit_entry.delete(0, "end")
        self.new_price_entry.delete(0, "end")

    def move_item_up(self, item: dict):
        idx = self.test_items.index(item)
        if idx > 0:
            self.test_items[idx - 1], self.test_items[idx] = self.test_items[idx], self.test_items[idx - 1]
            self._render_all_rows_in_order()

    def move_item_down(self, item: dict):
        idx = self.test_items.index(item)
        if idx < len(self.test_items) - 1:
            self.test_items[idx + 1], self.test_items[idx] = self.test_items[idx], self.test_items[idx + 1]
            self._render_all_rows_in_order()

    def remove_test_item(self, item: dict):
        if item in self.test_items:
            self.test_items.remove(item)
        item["frame"].destroy()

    # ---------- النسخ ----------
    def _copy_to_clipboard(self, text: str):
        self.clipboard_clear()
        self.clipboard_append(text)
        self.update()

    def copy_ocr_text(self):
        text = self.last_raw_text.strip()
        if not text:
            messagebox.showinfo(T("نسخ نص OCR"), T("لا يوجد نص OCR بعد. نفّذ الاستخراج أولًا."))
            return
        self._copy_to_clipboard(text)
        self.log("تم نسخ نص OCR إلى الحافظة.")

    def copy_log(self):
        text = self.log_box.get("1.0", "end").strip()
        if text:
            self._copy_to_clipboard(text)
            self.log("تم نسخ السجل إلى الحافظة.")

    # ---------- شريط التقدم ----------
    def _set_progress(self, start: float, end: float, text: str):
        """يُستدعى عند بداية كل مرحلة: يضبط الشريط على بداية المرحلة ويحدد سقف التقدم البطيء."""
        self._pb_value = max(self._pb_value, start)
        self._pb_cap = end
        self._pb_stage = text
        self._refresh_progress()

    def _refresh_progress(self):
        self.progress_bar.set(min(self._pb_value, 1.0))
        self.progress_lbl.configure(text=T(f"{int(self._pb_value * 100)}%  -  {self._pb_stage}"))

    def _creep_progress(self):
        """تقدم تدريجي بطيء داخل المرحلة الحالية حتى لا يبدو الشريط متجمدًا أثناء OCR."""
        if not self._extracting:
            return
        target = self._pb_cap * 0.97
        if self._pb_value < target:
            self._pb_value += (target - self._pb_value) * 0.04
            self._refresh_progress()
        self.after(150, self._creep_progress)

    def _finish_progress(self, ok: bool = True):
        self._extracting = False
        if ok:
            self._pb_value = 1.0
            self._pb_stage = "اكتمل الاستخراج"
        else:
            self._pb_stage = "فشل الاستخراج"
        self._refresh_progress()

    # ---------- الاستخراج ----------
    def browse_image(self):
        file_path = filedialog.askopenfilename(
            title="اختر صورة التقرير",
            filetypes=[("Images", "*.jpg *.jpeg *.png *.bmp *.webp"), ("All files", "*.*")],
        )
        if file_path:
            self.selected_image_path.set(file_path)
            self.last_boxes, self.last_text, self.ocr_tried = [], "", set()
            self.log(f"تم اختيار الصورة: {file_path}")
            if self._image_window_alive():
                self._img_win.load(file_path)  # تحديث نافذة الاستعراض المفتوحة بالصورة الجديدة

    def _image_window_alive(self) -> bool:
        try:
            return self._img_win is not None and bool(self._img_win.winfo_exists())
        except Exception:
            return False

    def open_image_preview(self):
        """فتح الصورة المختارة في نافذة مستقلة للمقارنة مع النتائج."""
        path = self.selected_image_path.get().strip()
        if not path or not os.path.exists(path):
            messagebox.showwarning(T("تنبيه"), T("يرجى اختيار ملف صورة صحيح أولاً."))
            return
        if self._image_window_alive():
            self._img_win.load(path)
            self._img_win.deiconify()
            self._img_win.lift()
            return
        self._img_win = ImagePreviewWindow(self, path)

    def start_extraction(self):
        img_path = self.selected_image_path.get().strip()
        if not img_path or not os.path.exists(img_path):
            messagebox.showwarning(T("تنبيه"), T("يرجى اختيار ملف صورة صحيح أولاً."))
            return

        test_names = [it["name_entry"].get().strip() for it in self.test_items if it["name_entry"].get().strip()]
        if not test_names:
            messagebox.showwarning(T("تنبيه"), T("لا توجد أسماء تحاليل محددة للاستخراج."))
            return

        self.extract_btn.configure(state="disabled", text=T("جاري الاستخراج..."))
        self.log(f"جاري استخراج التحاليل: {', '.join(test_names)}...")

        self._extracting = True
        self._pb_value = 0.0
        self._pb_cap = 0.0
        self._set_progress(0.0, 0.10, "بدء الاستخراج...")
        self._creep_progress()

        threading.Thread(
            target=self._extract_worker,
            args=(
                img_path, test_names, self.auto_rotate_var.get(),
                self.deskew_var.get(), self._attempts_value(),
            ),
            daemon=True,
        ).start()

    def _attempts_value(self) -> int:
        try:
            return max(1, min(4, int(str(self.ocr_attempts_var.get()).strip() or "4")))
        except (TypeError, ValueError):
            return 4

    def _extract_worker(self, img_path, test_names, auto_rotate, deskew, max_attempts):
        try:
            results, raw_text, boxes, starred, sources, confs = run_ocr_for_tests(
                img_path, test_names, auto_rotate=auto_rotate,
                max_attempts=max_attempts, deskew=deskew,
                on_progress=lambda a, b, t: self.after(0, self._set_progress, a, b, t),
            )
            self.after(0, self._on_extraction_done, results, raw_text, boxes, starred, sources, confs)
        except Exception as exc:
            self.after(0, self._on_extraction_error, str(exc))

    def _on_extraction_done(self, results: dict, raw_text: str, boxes: list, starred: list,
                            sources: dict, confs: dict | None = None):
        self._finish_progress(ok=True)
        confs = confs or {}

        # صورة جديدة = نتائج جديدة: نمسح الذاكرة القديمة حتى لا تظهر نتائج مريض سابق في قالب آخر
        self.result_cache = {}
        self.last_boxes = boxes
        self.last_text = " ".join(b["text"] for b in boxes)
        self.last_raw_text = raw_text
        self.ocr_tried = {canon(n) for n in results}
        for it in self.test_items:
            t_name = it["name_entry"].get().strip()
            if t_name in results:
                val = results[t_name]
                res_entry = it["result_entry"]
                res_entry.delete(0, "end")
                val = fix_decimal(val, it["ref_entry"].get().strip(), t_name) if val else ""
                shown = limit_decimals(format_value(val, t_name)) if val else ""
                if shown and not is_zero_value(shown):
                    res_entry.insert(0, shown)

        self._stash_results()

        # سطر لكل تحليل: القيمة المأخوذة والنص الخام الذي قرأه OCR (لتشخيص الأخطاء)
        self.log("--- القيمة المأخوذة  ←  النص الخام كما قرأه OCR ---")
        for it in self.test_items:
            t_name = it["name_entry"].get().strip()
            if t_name not in results:
                continue
            shown = it["result_entry"].get().strip()
            if shown:
                self.log(f"  {t_name} = {shown}   ←   '{sources.get(t_name, '')}'")
                note = suspicious_note(t_name, shown, it["ref_entry"].get().strip())
                if note:
                    self.log("  " + note)
                conf = confs.get(t_name, 0.0)
                if conf and conf < LOW_CONFIDENCE:
                    self.log(f"  ⚠ ثقة قراءة منخفضة ({conf:.0%}) - راجع القيمة في الصورة.")
            elif t_name in starred:
                self.log(f"  {t_name} : بدون قيمة (نجوم *** أو NA أو خانة فارغة)")
            else:
                self.log(f"  {t_name} : لم يُعثر عليه")

        self.log("--- نص OCR الكامل (يمكن نسخه بزر نسخ نص OCR) ---")
        self.log(raw_text)
        self.extract_btn.configure(state="normal", text=T("1. استخراج التحاليل المحددة"))

        found = sum(
            1 for v in results.values()
            if (v or "").strip() and not is_zero_value(v)
        )
        msg = f"تم استخراج {found} من {len(results)} تحاليل."
        if starred:
            msg += f"\nبدون قيمة (*** / NA / فارغة): {len(starred)}"
        messagebox.showinfo(T("تم الاستخراج"), T(msg))

    def _on_extraction_error(self, err_msg: str):
        self._finish_progress(ok=False)
        self.log(f"خطأ أثناء الاستخراج: {err_msg}")
        self.extract_btn.configure(state="normal", text=T("1. استخراج التحاليل المحددة"))
        messagebox.showerror(T("خطأ"), T(f"تعذر الاستخراج:\n{err_msg}"))

    # ---------- المعاينة ----------
    def preview_pdf(self):
        if not self.test_items:
            messagebox.showwarning(T("تنبيه"), T("لا توجد تحاليل لعرضها في التقرير."))
            return

        patient_data = self._collect_patient_data()

        rows, skipped_empty, skipped_zero = [], [], []
        for it in self.test_items:
            t_name = it["name_entry"].get().strip()
            if not t_name:
                continue
            raw_res = it["result_entry"].get().strip()
            if not raw_res:
                skipped_empty.append(t_name)
                continue

            # تنسيق القيمة كالنسخة الأصلية مع الحفاظ على القيم الوصفية (<0.5 / Positive)، والصفر يُتجاهل
            formatted = limit_decimals(format_value(raw_res, t_name, keep=True))
            if not formatted:
                skipped_empty.append(t_name)
                continue
            if is_zero_value(formatted):
                it["result_entry"].delete(0, "end")
                skipped_zero.append(t_name)
                continue

            it["result_entry"].delete(0, "end")
            it["result_entry"].insert(0, formatted)
            rows.append((
                t_name, formatted,
                limit_ref_decimals(it["ref_entry"].get().strip()),
                it["unit_entry"].get().strip(),
                limit_decimals(it["price_entry"].get().strip()),
            ))

        if not rows:
            messagebox.showwarning(
                T("لا توجد نتائج للطباعة"),
                T("لم تظهر نتيجة لأي تحليل في القائمة. أدخل نتيجة لتحليل واحد على الأقل لعرضه أو طباعته."),
            )
            return

        if skipped_empty:
            self.log(f"تم استبعاد التحاليل التي ليس لها نتيجة: {', '.join(skipped_empty)}")
        if skipped_zero:
            self.log(f"تم تجاهل النتائج الصفرية: {', '.join(skipped_zero)}")

        if not self._temp_pdf_path:
            tmp = tempfile.NamedTemporaryFile(suffix=".pdf", delete=False)
            self._temp_pdf_path = tmp.name
            tmp.close()

        old = self._preview_win
        try:
            if old is not None and old.winfo_exists():
                old.on_close()  # يغلق ملف PDF المفتوح قبل إعادة كتابته
        except Exception:
            pass
        self._preview_win = None

        try:
            generate_cbc_pdf(self._temp_pdf_path, patient_data, self.current_template_name,
                             [tuple(r[:4]) for r in rows])
            self.log(f"تم تجهيز التقرير ({len(rows)} تحاليل ذات نتائج) وفتح نافذة الاستعراض.")
            self._preview_win = PDFPreviewWindow(self, self._temp_pdf_path, self.log)
        except Exception as exc:
            self.log(f"فشل تجهيز معاينة PDF: {exc}")
            messagebox.showerror(T("خطأ"), T(f"تعذر إنشاء معاينة PDF:\n{exc}"))

    # ---------- قاعدة البيانات: الحفظ والسجل ----------
    @staticmethod
    def _generate_invoice_no() -> str:
        """رقم فاتورة تلقائي مخفي عن الواجهة، يظهر عند طباعة الفاتورة فقط."""
        now = datetime.now()
        return f"INV-{now:%Y%m%d}-{now:%H%M%S}{now.microsecond // 1000:03d}"

    def _collect_patient_data(self) -> dict:
        """بيانات المريض الحالية في شكل قاموس (يُستخدم في الـ PDF والقاعدة)."""
        user = self.current_user or {}
        return {
            "patient_name": self.patient_name_entry.get().strip(),
            "patient_no": self.patient_no_entry.get().strip(),
            "lab_no": self.lab_no_entry.get().strip(),
            "national_id": self.national_id_entry.get().strip(),
            "age": self.age_entry.get().strip(),
            "sex": self.sex_entry.get().strip(),
            "location": self.location_entry.get().strip(),
            "doctor": self.doctor_entry.get().strip(),
            "lab_manager": self.lab_manager_entry.get().strip(),
            "operator_name": user.get("username", ""),
            "operator_info": user.get("display_name", ""),
        }

    # ---------- تسجيل الدخول والتوثيق ----------
    def open_login(self):
        try:
            if self._login_win is not None and self._login_win.winfo_exists():
                self._login_win.deiconify()
                self._login_win.lift()
                return
        except Exception:
            pass
        self._login_win = LoginWindow(self, self.db)

    def apply_login(self, user):
        """تطبيق الحساب المسجل الدخول واستخدامه كاسم توثيق لكل عملية."""
        self.current_user = user
        self._refresh_user_indicator()
        if user:
            label = user.get("display_name") or user.get("username")
            self.log(f"تم تسجيل الدخول: {label} ({user.get('username')}).")
        else:
            self.log("تم تسجيل الخروج.")
        if self._log_win_alive():
            self._log_win.refresh()

    def _refresh_user_indicator(self):
        user = self.current_user
        if user:
            label = user.get("display_name") or user.get("username")
            role = "مدير" if (user.get("role") or "").lower() == "admin" else "مستخدم"
            self.user_label.configure(text=T(f"الحساب: {label} ({role})"))
            self.login_btn.configure(text=T("حسابي"))
            self.logout_btn.pack(side="right", padx=(6, 0))
        else:
            self.user_label.configure(text=T("غير مسجل"))
            self.login_btn.configure(text=T("تسجيل الدخول"))
            try:
                self.logout_btn.pack_forget()
            except Exception:
                pass

    def get_db_path(self) -> str:
        return str(getattr(self.db, "db_path", self.db_path) or self.db_path)

    def set_database_path(self, new_path: str, show_message: bool = True) -> bool:
        """تغيير قاعدة البيانات المستخدمة (يدعم مجلد مشترك/شبكة لمشاركة نفس القاعدة بين أجهزة)."""
        new_path = str(new_path or "").strip().strip('"')
        if not new_path:
            messagebox.showwarning(T("تنبيه"), T("يرجى تحديد مسار قاعدة البيانات."))
            return False
        # السماح باختيار مجلد: نضع ملف القاعدة الافتراضي بداخله
        if os.path.isdir(new_path):
            new_path = os.path.join(new_path, "lab_results.db")
        if os.path.isabs(new_path) or new_path.startswith(("\\\\", "//")):
            new_path = os.path.normpath(new_path)
        else:
            new_path = os.path.normpath(os.path.join(BASE_DIR, new_path))

        current = os.path.normcase(os.path.abspath(self.get_db_path()))
        target = os.path.normcase(os.path.abspath(new_path))
        if current == target:
            self.db_path = self.db.db_path
            self.config_data["db_path"] = self.db_path
            try:
                save_config_to_disk(self.config_data)
            except Exception:
                pass
            if show_message:
                messagebox.showinfo(T("قاعدة البيانات"), T(f"قاعدة البيانات الحالية هي نفسها:\n{self.db_path}"))
            return True

        try:
            self.db.set_path(new_path)
        except Exception as exc:
            messagebox.showerror(
                T("تعذر فتح قاعدة البيانات"),
                T(f"تعذر فتح/إنشاء قاعدة البيانات:\n{exc}\n\nالمسار: {new_path}"),
            )
            return False

        self.db_path = self.db.db_path
        self.config_data["db_path"] = self.db_path
        try:
            save_config_to_disk(self.config_data)
        except Exception as exc:
            messagebox.showwarning(T("تنبيه"), T(f"تم فتح قاعدة البيانات لكن تعذر حفظ الإعداد:\n{exc}"))

        # قاعدة مختلفة قد تحتوي حسابات مختلفة؛ نعيد تسجيل الدخول لتجنب الالتباس
        if self.current_user:
            self.current_user = None
            self._refresh_user_indicator()

        self.log(f"تم استخدام قاعدة البيانات: {self.db_path}")
        if self._log_win_alive():
            try:
                self._log_win.refresh_db_path()
                self._log_win.refresh()
            except Exception:
                pass
        if show_message:
            messagebox.showinfo(
                T("قاعدة البيانات"),
                T(f"تم فتح قاعدة البيانات بنجاح:\n{self.db_path}\n\n"
                  "يمكن لنسخ البرنامج الأخرى استخدام نفس الملف بعد تحديد هذا المسار."),
            )
        return True

    def browse_database_path(self):
        """اختيار ملف قاعدة بيانات موجود أو جديد."""
        initial = self.get_db_path()
        initial_dir = os.path.dirname(initial) if os.path.dirname(initial) else BASE_DIR
        path = filedialog.askopenfilename(
            title=T("اختيار قاعدة بيانات السجل"),
            initialdir=initial_dir,
            initialfile=os.path.basename(initial) or "lab_results.db",
            filetypes=[("SQLite DB", "*.db"), ("All files", "*.*")],
        )
        if not path:
            return ""
        return path

    def browse_new_database_path(self):
        """تحديد مسار ملف قاعدة بيانات (يمكن أن يكون ملفًا جديدًا على جهاز/شبكة)."""
        initial = self.get_db_path()
        initial_dir = os.path.dirname(initial) if os.path.dirname(initial) else BASE_DIR
        path = filedialog.asksaveasfilename(
            title=T("تحديد مكان قاعدة بيانات السجل"),
            initialdir=initial_dir,
            initialfile=os.path.basename(initial) or "lab_results.db",
            defaultextension=".db",
            filetypes=[("SQLite DB", "*.db"), ("All files", "*.*")],
            confirmoverwrite=False,
        )
        if not path:
            return ""
        return path

    def logout(self):
        if not self.current_user:
            return
        if not messagebox.askyesno(
            T("تسجيل الخروج"),
            T("هل تريد تسجيل الخروج من الحساب الحالي؟"),
        ):
            return
        self.apply_login(None)

    def save_results(self):
        """حفظ بيانات المريض والنتائج الحالية في قاعدة بيانات SQLite."""
        if not self.current_user:
            if messagebox.askyesno(
                T("تسجيل الدخول"),
                T("يجب تسجيل الدخول أولاً لحفظ النتائج وتوثيق الحساب.\nهل تريد فتح نافذة تسجيل الدخول الآن؟"),
            ):
                self.open_login()
            return

        if not self.test_items:
            messagebox.showwarning(T("تنبيه"), T("لا توجد تحاليل لحفظها."))
            return

        patient = self._collect_patient_data()
        patient["invoice_no"] = self._generate_invoice_no()
        has_identity = bool(patient["patient_name"] or patient["patient_no"] or patient["lab_no"])
        if not has_identity:
            if not messagebox.askyesno(
                T("حفظ بدون بيانات"),
                T("لم تُدخل اسم المريض أو رقمه أو رقم المعمل. هل تريد الحفظ على أي حال؟"),
            ):
                return

        rows = []
        ignored_zero = []
        for it in self.test_items:
            t_name = it["name_entry"].get().strip()
            raw_res = it["result_entry"].get().strip()
            if not t_name or not raw_res:
                continue
            # تنسيق القيمة كالنسخة الأصلية مع الحفاظ على القيم الوصفية، والصفر لا يُحفظ
            formatted = limit_decimals(format_value(raw_res, t_name, keep=True))
            if not formatted:
                continue
            if is_zero_value(formatted):
                it["result_entry"].delete(0, "end")
                ignored_zero.append(t_name)
                continue
            rows.append((
                t_name, formatted,
                limit_ref_decimals(it["ref_entry"].get().strip()),
                it["unit_entry"].get().strip(),
                limit_decimals(it["price_entry"].get().strip()),
            ))

        if ignored_zero:
            self.log(f"تم تجاهل النتائج الصفرية: {', '.join(ignored_zero)}")

        if not rows:
            messagebox.showwarning(T("لا توجد نتائج"), T("لا يوجد أي تحليل له قيمة لحفظها."))
            return

        try:
            report_id = self.db.save_report(patient, rows, self.current_template_name)
        except Exception as exc:
            self.log(f"فشل حفظ النتائج في قاعدة البيانات: {exc}")
            messagebox.showerror(T("خطأ"), T(f"تعذر حفظ النتائج:\n{exc}"))
            return

        label = patient["patient_name"] or patient["patient_no"] or patient["lab_no"] or f"#{report_id}"
        operator = patient["operator_name"] or "-"
        self.log(f"تم حفظ النتائج في قاعدة البيانات (سجل رقم {report_id} - {label} - {len(rows)} تحليل - الحساب: {operator}).")
        if self._log_win_alive():
            self._log_win.refresh()
        messagebox.showinfo(
            T("تم الحفظ"),
            T(f"تم حفظ النتائج بنجاح.\nرقم السجل: {report_id}\nعدد التحاليل: {len(rows)}\nالحساب: {operator}"),
        )

    def _log_win_alive(self) -> bool:
        try:
            return self._log_win is not None and bool(self._log_win.winfo_exists())
        except Exception:
            return False

    def open_results_log(self):
        """فتح نافذة سجل النتائج المحفوظة في قاعدة البيانات."""
        if self._log_win_alive():
            self._log_win.deiconify()
            self._log_win.lift()
            self._log_win.refresh()
            return
        self._log_win = ResultsLogWindow(self, self.db)

    def _ensure_db_preview_path(self) -> str:
        if not self._db_preview_path:
            tmp = tempfile.NamedTemporaryFile(suffix=".pdf", delete=False)
            self._db_preview_path = tmp.name
            tmp.close()
        return self._db_preview_path

    def open_saved_report(self, report_id: int, print_now: bool = False):
        """توليد تقرير PDF لسجل محفوظ وفتحه في نافذة المعاينة (مع خيار الطباعة)."""
        try:
            record = self.db.get_report(report_id)
        except Exception as exc:
            messagebox.showerror(T("خطأ"), T(f"تعذر قراءة السجل:\n{exc}"))
            return
        if not record or not record["rows"]:
            messagebox.showwarning(T("تنبيه"), T("هذا السجل لا يحتوي على نتائج لعرضها."))
            return

        old = self._preview_win
        try:
            if old is not None and old.winfo_exists():
                old.on_close()  # يغلق ملف PDF المفتوح قبل إعادة كتابته
        except Exception:
            pass
        self._preview_win = None

        def _log_after_print():
            try:
                operator = self._collect_patient_data().get("operator_name", "")
                self.db.log_print(
                    [(record["id"], record["patient"].get("patient_name", ""))],
                    operator=operator, print_type="result_invoice",
                )
                self.log(f"تمت طباعة السجل رقم {record['id']}.")
            except Exception as exc:
                self.log(f"تعذر تسجيل عملية الطباعة: {exc}")

        path = self._ensure_db_preview_path()
        try:
            template = record["template"] or self.current_template_name
            result_rows = [tuple(row)[:4] for row in record["rows"]]
            generate_cbc_pdf(path, record["patient"], template, result_rows)
            win = PDFPreviewWindow(
                self, path, self.log,
                on_print_success=_log_after_print if print_now else None,
            )
            self._preview_win = win
            if print_now:
                win.after(300, win.open_print_dialog)
            self.log(f"تم فتح السجل المحفوظ رقم {report_id} ({record['created_at']}).")
        except Exception as exc:
            self.log(f"فشل فتح السجل المحفوظ: {exc}")
            messagebox.showerror(T("خطأ"), T(f"تعذر إنشاء معاينة السجل:\n{exc}"))

    def _on_app_close(self):
        self._autosave_current_template()
        for w in list(CHILD_WINDOWS):
            try:
                (w.on_close if hasattr(w, "on_close") else w.destroy)()
            except Exception:
                pass
        if self._temp_pdf_path and os.path.exists(self._temp_pdf_path):
            try:
                os.remove(self._temp_pdf_path)
            except Exception:
                pass
        if self._db_preview_path and os.path.exists(self._db_preview_path):
            try:
                os.remove(self._db_preview_path)
            except Exception:
                pass
        try:
            self.db.close()
        except Exception:
            pass
        self.destroy()


if __name__ == "__main__":
    import multiprocessing

    multiprocessing.freeze_support()
    app = CBCApp()
    app.mainloop()
