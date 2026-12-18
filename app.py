import base64
import json
import logging
import os
import queue
import re
import shutil
import sys
import tempfile
import threading
import time
from datetime import datetime, timedelta
from difflib import SequenceMatcher
from logging.handlers import RotatingFileHandler
import tkinter as tk
from tkinter import filedialog, font as tkfont, messagebox, simpledialog, ttk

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
    import win32con
    import win32gui
    import win32print

    HAS_WIN32_PRINT = True
except ImportError:
    HAS_WIN32_PRINT = False

from lab_database import LabDatabase
import qc_module
from lab_ocr import (
    LOW_CONFIDENCE,
    build_candidate_names,
    extract_value,
    fix_decimal,
    read_text_file,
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
    truncate_decimals,
    to_number,
)
from tests_library import NEW_TEMPLATE_NAMES, template_items
from lab_catalog import (
    UNIT_NAMES,
    can_add_to_sheet,
    catalog_items,
    panel_rows,
    record_group_key,
    record_unit,
    sheet_kind,
    unit_report_title,
)


# ============================================================
# ألوان صفوف سجل البيانات — غيّر قيم الألوان هنا فقط
# ============================================================
RESULTS_PRINTED_BG = "#6E4378"       # خلفية صف النتائج المطبوعة
RESULTS_PRINTED_FG = "#EAF4FF"       # لون نص صف النتائج المطبوعة
RESULTS_ENTERED_BG = "#464955"       # خلفية صف النتائج المسجلة بلا مراجعة
RESULTS_ENTERED_FG = "#FFF3E6"       # لون نص صف النتائج بلا مراجعة
RESULTS_SAVED_BG = "#C56E6E"         # خلفية صف النتائج المسجلة تلقائيًا (أحمر فاتح)
RESULTS_SAVED_FG = "#693939"         # لون نص صف النتائج المسجلة تلقائيًا
RESULTS_ORDER_BG = "#2B2B2B"         # خلفية طلب بلا نتائج
RESULTS_ORDER_FG = "#E6E6E6"         # لون نص طلب بلا نتائج
RESULTS_SEPARATOR_BG = "#24272C"     # خلفية الخط الفاصل بين المرضى
RESULTS_SEPARATOR_FG = "#59616C"     # لون شرطات الخط الفاصل
RESULTS_ENTERED_LEGEND = "#464955"   # لون مفتاح «غير مطبوع» أسفل الجدول
RESULTS_SAVED_LEGEND = "#C56E6E"     # لون مفتاح «مسجلة» أسفل الجدول
RESULTS_PRINTED_LEGEND = "#6E4378"   # لون مفتاح «مطبوع» أسفل الجدول


# ============================================================
# ألوان قيم النتائج في جدول مقارنة «سجل المريض» — غيّر القيم هنا فقط
# ============================================================
RESULT_HIGH_BG = "#D3B37C"        # خلفية النتيجة الأعلى من الرفرنس
RESULT_HIGH_FG = "#1A1025"        # لون نص النتيجة الأعلى من الرفرنس
RESULT_VERY_HIGH_BG = "#C0392B"   # خلفية النتيجة الأعلى جدًا (أعلى من ضعف المدى)
RESULT_VERY_HIGH_FG = "#FFFFFF"   # لون نص النتيجة الأعلى جدًا
RESULT_LOW_BG = "#5489AC"         # خلفية النتيجة الأقل من الرفرنس
RESULT_LOW_FG = "#FFFFFF"         # لون نص النتيجة الأقل من الرفرنس
RESULT_VERY_HIGH_RATIO = 1.0      # حد «أعلى جدًا»: مقدار التجاوز ÷ مدى الرفرنس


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

# اسم البرنامج وإصداره (يظهران في عنوان النافذة والواجهة وسجل التشغيل)
APP_NAME = "LabSync"
APP_VERSION = "1.34"

# ============================================================
# سجل الأخطاء إلى ملف (مهم في نسخة exe بدون نافذة أوامر)
# ============================================================
LOGGER = logging.getLogger("labsync")


def _setup_file_logging() -> logging.Logger:
    """تهيئة سجل دوّار داخل مجلد logs بجانب البرنامج. يتجاهل الفشل بهدوء."""
    if LOGGER.handlers:
        return LOGGER
    LOGGER.setLevel(logging.INFO)
    LOGGER.propagate = False
    try:
        log_dir = os.path.join(BASE_DIR, "logs")
        os.makedirs(log_dir, exist_ok=True)
        handler = RotatingFileHandler(
            os.path.join(log_dir, "labsync.log"),
            maxBytes=2 * 1024 * 1024,
            backupCount=5,
            encoding="utf-8",
        )
        handler.setFormatter(
            logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
        )
        LOGGER.addHandler(handler)
    except Exception:
        pass
    return LOGGER


def _log_uncaught_exception(exc_type, exc, tb):
    """تسجيل أي خطأ غير ملتقط بدل اختفائه في نسخة windowed."""
    try:
        LOGGER.error("Uncaught exception", exc_info=(exc_type, exc, tb))
    except Exception:
        pass


def _log_thread_exception(args):
    try:
        LOGGER.error(
            "Unhandled thread exception (%s)",
            getattr(getattr(args, "thread", None), "name", "?"),
            exc_info=(args.exc_type, args.exc_value, args.exc_traceback),
        )
    except Exception:
        pass


_setup_file_logging()
sys.excepthook = _log_uncaught_exception
try:
    threading.excepthook = _log_thread_exception
except Exception:
    pass

# واجهة البرنامج: ويندوز (Tk) يشكّل العربية ويضبط اتجاهها تلقائيًا، لذلك الافتراضي False.
# إذا ظهرت الحروف العربية منفصلة أو معكوسة في الواجهة غيّرها إلى True.
GUI_RESHAPE = False
UI_FONT = "Tahoma"  # خط يدعم العربية جيدًا في ويندوز

# امتدادات الصور (ملفات PDF/TXT تُقرأ بالاستخراج النصي بدل عرضها كصورة)
IMAGE_FILE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"}

# أرقام المريض / المعمل داخل ملفات أجهزة المختبر النصية (التسجيل التلقائي)
# الملاحظة: نفصل التسمية عن القيمة بمسافات/علامات في نفس السطر فقط، حتى لا تُقرأ
# تسمية السطر التالي (مثل Patient ID الفارغ ثم Name) كرقم.
AUTO_PATIENT_NO_RE = re.compile(
    r"(?<![A-Za-z0-9])(?:pat(?:ient)?[ \t]*(?:no|number|id)|pt[ \t]*(?:no|id)|mrn|"
    r"reg(?:istration)?[ \t]*(?:no|id)|"
    r"رقم[ \t]*المريض|كود[ \t]*المريض)"
    r"[ \t]*[.:=#\-]*[ \t]*([A-Za-z0-9][A-Za-z0-9._/\-]*)",
    re.IGNORECASE,
)

# رقم المعمل/العينة (Sample Test No / Lab No) ويُستخدم للمطابقة عندما يكون رقم المريض فارغًا
AUTO_LAB_NO_RE = re.compile(
    r"(?<![A-Za-z0-9])(?:sample[ \t]*(?:test[ \t]*)?(?:no|number|id)|test[ \t]*(?:no|number|id)|"
    r"lab[ \t]*(?:no|number|id)|accession[ \t]*(?:no|number|id)?|barcode|file[ \t]*(?:no|id)|"
    r"رقم[ \t]*(?:العينة|المعمل|التحليل|الاختبار|الملف))"
    r"[ \t]*[.:=#\-]*[ \t]*([A-Za-z0-9][A-Za-z0-9._/\-]*)",
    re.IGNORECASE,
)

# رقم «الحالة» في ملفات أجهزة CBC رقمي فقط؛ في ملفات أجهزة الغازات تحمل «الحالة»
# اسم الحالة (اسم/رقم ملف) لذلك لا تُعتبر رقم معمل إلا إذا كانت قيمة رقمية.
# وكذلك "Case:" في ملفات أجهزة VIDAS.
AUTO_CASE_NO_RE = re.compile(
    r"(?<![A-Za-z0-9])(?:الحالة|case)[ \t]*(?:no|number|id)?[ \t]*[.:=#\-]*[ \t]*"
    r"(\d[\d._/\-]*)",
    re.IGNORECASE,
)

# تكبير/تصغير الواجهة: يُحفظ محليًا لكل جهاز حتى لا تتأثر إعدادات القوالب المشتركة
UI_ZOOM_DEFAULT = 1.0
UI_ZOOM_MIN = 0.6
UI_ZOOM_MAX = 1.5
UI_ZOOM_STEP = 0.1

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


# قاعدة محلية تُستخدم مؤقتًا إذا تعذّر الوصول لقاعدة البيانات المشتركة (شبكة/مجلد غير متاح)
OFFLINE_DB_FILE = os.path.join(BASE_DIR, "lab_results_offline.db")

# مهلة فحص مجلد قاعدة البيانات (ثوانٍ) حتى لا يتجمد البرنامج إذا انقطعت الشبكة
DB_FOLDER_CHECK_TIMEOUT = 4.0

# النسخ الاحتياطي: نسخة كل ساعة، ويبدأ العدّ من لحظة تشغيل البرنامج (لا من منتصف الليل)
HOURLY_BACKUP_INTERVAL_MS = 60 * 60 * 1000
# الاحتفاظ بآخر 72 نسخة ساعية (3 أيام) لكل ملف؛ يمكن زيادتها أو تقليلها بحسب حجم القاعدة
BACKUP_KEEP = 72

# البحث التلقائي الدوري في مجلد نتائج الأجهزة: كل 5 دقائق
AUTO_SCAN_INTERVAL_MS = 5 * 60 * 1000
# أول فحص بعد الإقلاع (ثم يتكرر كل 5 دقائق)، ويُعاد جدولته بعد تسجيل دخول المدير
AUTO_SCAN_FIRST_MS = 60 * 1000
# مراقبة المجلد: فحص خفيف كل بضع ثوانٍ، وعند ظهور ملف جديد يبدأ المسح والمطابقة فورًا
AUTO_WATCH_MS = 5 * 1000
# نافذة متحركة: الملفات الأقدم من هذا العدد من الساعات (من الآن) لا تُقرأ ولا تُطابَق
AUTO_RECENT_HOURS = 24


def _is_remote_path(path: str) -> bool:
    """هل المسار على شبكة (UNC أو قرص شبكة موصول بحرف)؟"""
    try:
        normalized = os.path.abspath(path)
    except Exception:
        normalized = str(path or "")
    if normalized.startswith(("\\\\", "//")):
        return True
    try:
        drive = os.path.splitdrive(normalized)[0]
        if drive:
            import ctypes

            DRIVE_REMOTE = 4
            return ctypes.windll.kernel32.GetDriveTypeW(drive + "\\") == DRIVE_REMOTE
    except Exception:
        pass
    return False


def _db_folder_state(db_path: str, timeout: float = None) -> str:
    """فحص مجلد قاعدة البيانات بمهلة قصيرة: "exists" أو "missing" أو "timeout"."""
    folder = os.path.dirname(os.path.abspath(db_path)) or "."
    timeout = DB_FOLDER_CHECK_TIMEOUT if timeout is None else timeout
    state = {"done": False, "exists": False}

    def _check():
        try:
            state["exists"] = os.path.isdir(folder)
        except Exception:
            state["exists"] = False
        finally:
            state["done"] = True

    worker = threading.Thread(target=_check, daemon=True)
    worker.start()
    worker.join(timeout)
    if not state["done"]:
        return "timeout"
    return "exists" if state["exists"] else "missing"


def ensure_database_folder(db_path: str) -> bool:
    """يتأكد من توفّر مجلد قاعدة البيانات، وينشئه إن كان محليًا. False = المسار غير متاح."""
    state = _db_folder_state(db_path)
    if state == "exists":
        return True
    if state == "timeout":
        # الشبكة لا تستجيب: لا ننتظر أكثر من المهلة المحددة
        return False
    if _is_remote_path(db_path):
        # لا نحاول إنشاء مجلد على مشاركة شبكة غير متاحة
        return False
    parent = os.path.dirname(os.path.abspath(db_path)) or "."
    try:
        os.makedirs(parent, exist_ok=True)
        return os.path.isdir(parent)
    except Exception:
        return False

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


_FONT_CACHE: dict = {}


def F(size: int = 13, bold: bool = False) -> ctk.CTkFont:
    """خط CTk مشترك من الكاش بدل إنشاء كائن خط جديد لكل عنصر واجهة."""
    key = (size, bool(bold))
    font = _FONT_CACHE.get(key)
    if font is None:
        font = ctk.CTkFont(family=UI_FONT, size=size, weight="bold" if bold else "normal")
        _FONT_CACHE[key] = font
    return font


def FT(size: int = 13, bold: bool = False) -> tuple:
    """خط Tk عادي (بدون كائن CTkFont) لعناصر Tk السريعة."""
    return (UI_FONT, size, "bold" if bold else "normal")


FAST_ROW_BG = "#2B2B2B"


class FastEntry(tk.Entry):
    """خانة إدخال خفيفة بـ Tk العادي تحاكي واجهة CTkEntry المستخدمة في صفوف التحاليل.

    بناء مئات عناصر CustomTkinter (كل منها Canvas وصور) كان يبطئ القوالب الكبيرة،
    بينما tk.Entry يرسم مباشرة عبر Tk بنفس الوظائف: get/insert/delete/bind/validate/placeholder.
    """

    PLACEHOLDER_FG = "#8A8A8A"

    def __init__(self, master=None, placeholder_text: str = "", font=None, width=None,
                 validate=None, validatecommand=None, **kwargs):
        self._placeholder_text = str(placeholder_text or "")
        self._is_focused = False
        self._showing_placeholder = False
        normal_fg = kwargs.pop("fg", "#E6E6E6")

        opts = dict(kwargs)
        if width:
            # عرض Tk بالحروف تقريبًا؛ نحوّل من البكسل المستخدم في CTkEntry
            opts["width"] = max(4, int(width) // 8)
        if font is not None:
            opts["font"] = font
        if validate:
            opts["validate"] = validate
        if validatecommand:
            opts["validatecommand"] = validatecommand
        opts.setdefault("bg", "#343638")
        opts.setdefault("fg", normal_fg)
        opts.setdefault("insertbackground", "#E6E6E6")
        opts.setdefault("relief", "flat")
        opts.setdefault("bd", 0)
        opts.setdefault("highlightthickness", 1)
        opts.setdefault("highlightbackground", "#4A4A4A")
        opts.setdefault("highlightcolor", "#1F6AA5")

        super().__init__(master, **opts)
        self._normal_fg = normal_fg
        self.bind("<FocusIn>", self._on_focus_in, add="+")
        self.bind("<FocusOut>", self._on_focus_out, add="+")
        self._show_placeholder()

    @property
    def _entry(self):
        """توافق مع الكود الذي يصل إلى tk.Entry الداخلي في CTkEntry."""
        return self

    # ---------- النص الوهمي (placeholder) ----------
    def _show_placeholder(self):
        if self._showing_placeholder or not self._placeholder_text or self._is_focused:
            return
        if super().get():
            return
        self._showing_placeholder = True
        super().insert(0, self._placeholder_text)
        self.configure(fg=self.PLACEHOLDER_FG)

    def _hide_placeholder(self):
        if self._showing_placeholder:
            self._showing_placeholder = False
            super().delete(0, "end")
            self.configure(fg=self._normal_fg)

    def _on_focus_in(self, _event=None):
        self._is_focused = True
        self._hide_placeholder()

    def _on_focus_out(self, _event=None):
        self._is_focused = False
        if not super().get():
            self._show_placeholder()

    def _activate_placeholder(self):
        self._is_focused = False
        if not super().get():
            self._show_placeholder()

    # ---------- واجهة متوافقة مع CTkEntry ----------
    def get(self):
        if self._showing_placeholder:
            return ""
        return super().get()

    def insert(self, index, string):
        self._hide_placeholder()
        return super().insert(index, string)

    def delete(self, first, last=None):
        if self._showing_placeholder:
            # حذف النص الوهمي لا يمسّ قيمة حقيقية
            return
        return super().delete(first, last)

    def cget(self, key):
        if key == "placeholder_text":
            return self._placeholder_text
        return super().cget(key)

    def configure(self, cnf=None, **kw):
        if "placeholder_text" in kw:
            self._placeholder_text = str(kw.pop("placeholder_text") or "")
            if not self._is_focused and not super().get():
                self._show_placeholder()
        return super().configure(cnf, **kw)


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


DEFAULTS_VERSION = 7  # رفع الرقم يضيف القوالب/التحاليل الافتراضية الجديدة مرة واحدة دون المساس بقوالبك

# قوالب تعود تلقائيًا عند كل تشغيل إن كانت محذوفة (قوالبك الخاصة وقالب ABG لا يتأثران)
# وتشمل القوالب المضافة: الفيروسات / الأورام والهرمونات / المزارع والحساسية / تحليل البول
ALWAYS_RESTORE = [
    "صورة الدم الكاملة (CBC)",
    "كيمياء الدم (Chemistry)",
    "السيولة (Coagulation)",
    "غازات الدم (ABG)",
] + list(NEW_TEMPLATE_NAMES)
# True = إرجاع هذه القوالب لحالتها الأصلية في كل تشغيل (يلغي تعديلاتك عليها)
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
            {"name": "Urea(Serum)", "ref": "14.0 - 50.0", "unit": "mg/dL"},
            {"name": "Creatinine (Serum)", "ref": "0.60 - 1.40", "unit": "mg/dL"},
            {"name": "Uric Acid(Serum)", "ref": "2.6 - 6.0", "ref_male": "3.5 - 7.2", "unit": "mg/dL"},
            {"name": "ALT (Serum)", "ref": "Up to 50", "unit": "U/L"},
            {"name": "AST (Serum)", "ref": "Up to 40", "unit": "U/L"},
            {"name": "Bilirubin Total (Serum)", "ref": "0.10 - 1.20", "unit": "mg/dL"},
            {"name": "Bilirubin Direct (Serum)", "ref": "Up to 0.30", "unit": "mg/dL"},
            {"name": "Albumin(Serum)", "ref": "3.5 - 5.0", "unit": "g/dl"},
            {"name": "Calcium (Total) (Serum)", "ref": "8.00 - 10.20", "unit": "mg/dL"},
            {"name": "(Na+)(Serum)", "ref": "136.0 - 148.0", "unit": "mmol/L"},
            {"name": "(K+)(Serum)", "ref": "3.5 - 5.2", "unit": "mmol/L"},
            {"name": "(Ca++)(Serum)", "ref": "1.10 - 1.30", "unit": "mmol/l"},
            {"name": 'Phosphorus (P--)', "ref": '2.5 – 4.5', "unit": 'mg/dL'},
            {"name": '(MG)', "ref": '1.7 – 2.4', "unit": 'mg/dL'},
            {"name": 'Random Blood Sugar', "ref": '70 – 140', "unit": 'mg/dL'},
            {"name": 'LDH', "ref": '140 – 280', "unit": 'U/L'},
            {"name": 'CRP', "ref": '< 5.0 (or < 6.0)', "unit": 'mg/L'},
            {"name": 'Triglycerides', "ref": '< 150', "unit": 'mg/dL'},
            {"name": 'Total Cholesterol', "ref": '< 200', "unit": 'mg/dL'},
            {"name": 'LDL Cholesterol', "ref": '< 100 (Optimal)', "unit": 'mg/dL'},
            {"name": 'HDL Cholesterol', "ref": '> 50', "ref_male": '> 40', "unit": 'mg/dL'},
            {"name": '(ALP)', "ref": '40 – 130', "unit": 'U/L'},

        ],
        "غازات الدم (ABG)": [
            # أسماء ورموز جهاز غازات الدم ST-200SC BG ANALYZER كما تظهر في ملفه النصي
            {"name": "pH", "ref": "7.35 - 7.45", "unit": ""},
            {"name": "pCO2", "ref": "35.00 - 45.50", "unit": "mmHg"},
            {"name": "pO2", "ref": "80.00 - 100.0", "unit": "mmHg"},
            {"name": "cHCO3[p]", "ref": "22.00 - 28.00", "unit": "mmol/L"},
            {"name": "cTCO2[p]", "ref": "23.05 - 29.36", "unit": "mmol/L"},
            {"name": "Hct", "ref": "", "unit": "%"},
            {"name": "SO2", "ref": "Equal or more than 95", "unit": "%"},
            {"name": "Hb", "ref": "", "unit": "g/dL"},
            {"name": "Na", "ref": "135.0 - 150.0", "unit": "mmol/L"},
            {"name": "K", "ref": "3.50 - 5.50", "unit": "mmol/L"},
            {"name": "iCa", "ref": "1.10 - 1.35", "unit": "mmol/L"},
            {"name": "nCa", "ref": "", "unit": "mmol/L"},
            {"name": "TCa", "ref": "", "unit": "mmol/L"},
            {"name": "pO2%", "ref": "", "unit": "%"},
            {"name": "BE", "ref": "", "unit": "mmol/L"},
            {"name": "A", "ref": "", "unit": "mmHg"},
            {"name": "AaDO2", "ref": "", "unit": "mmHg"},
            {"name": "a/A", "ref": "", "unit": "%"},
            {"name": "pH[TC]", "ref": "", "unit": ""},
            {"name": "pCO2[TC]", "ref": "", "unit": "mmHg"},
            {"name": "pO2[TC]", "ref": "", "unit": "mmHg"},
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


# القوالب الافتراضية الجديدة (فيروسات / أورام وهرمونات / مزارع وحساسية / تحليل بول)
# تُبنى من مكتبة التحاليل في tests_library.py وتُضاف تلقائيًا عند رفع DEFAULTS_VERSION.
for _new_template_name in NEW_TEMPLATE_NAMES:
    DEFAULT_CONFIG["templates"].setdefault(
        _new_template_name, template_items(_new_template_name)
    )


CBC_TEMPLATE_NAME = "صورة الدم الكاملة (CBC)"
BG_TEMPLATE_NAME = "غازات الدم (ABG)"
# إصدار لوحة غازات الدم: عند تغييره يُحدَّث قالب غازات الدم المحفوظ مرة واحدة ليطابق ملف الجهاز
BG_PANEL_VERSION = 2

# تحاليل شاشة جهاز العدّ الدموي (الاسم والوحدة كما تظهر على الجهاز؛ الرفرنس رينج فارغ ليُكمَّل يدويًا)
# كل عنصر: (اسم التحليل الذي يُدرج بعده، بيانات التحليل). المرتكز None = في نهاية القائمة
CBC_EXTRAS = [
    ("MCHC", {"name": "RDW-SD", "ref": "", "unit": "fL"})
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
        data["bg_panel_version"] = BG_PANEL_VERSION
        return data

    changed = False

    # قالب غازات الدم: نحدّثه مرة واحدة ليطابق رموز ومدى جهاز ST-200SC BG ANALYZER
    # (ملف aeak.txt) مع الحفاظ على باقي القوالب وتعديلاتها.
    if data.get("bg_panel_version") != BG_PANEL_VERSION:
        if BG_TEMPLATE_NAME in data["templates"]:
            data["templates"][BG_TEMPLATE_NAME] = json.loads(
                json.dumps(DEFAULT_CONFIG["templates"][BG_TEMPLATE_NAME])
            )
        data["bg_panel_version"] = BG_PANEL_VERSION
        changed = True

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
        # إعادة أي تحاليل ناقصة في القوالب المضافة (مثل TSH) دون المساس بالتحاليل الموجودة
        for tpl_name in NEW_TEMPLATE_NAMES:
            if tpl_name not in data["templates"]:
                continue
            extras = []
            prev_name = None
            for default_item in DEFAULT_CONFIG["templates"].get(tpl_name, []):
                extras.append((prev_name, json.loads(json.dumps(default_item))))
                prev_name = default_item.get("name")
            add_missing_tests(data["templates"][tpl_name], extras)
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


# ------------------------------------------------------------------
# نصوص ترويسة ورقة الطباعة (قابلة للتعديل من تبويب «واجهة الطباعة» في نافذة الدخول)
# ------------------------------------------------------------------
PRINT_HEADER_DEFAULTS = {
    "en": [
        "Arab Republic Of Egypt",
        "General Authority Of Healthcare",
        "Aswan Oncology Center",
    ],
    "ar": [
        "جمهورية مصر العربية",
        "الهيئة العامة للرعاية الصحية",
        "مركز أورام أسوان",
    ],
}


def _normalize_print_header(raw) -> dict:
    """إرجاع نصوص الترويسة كقائمتين من 3 عناصر، مع القيم الافتراضية لأي عنصر غير محفوظ."""
    result = {
        "en": list(PRINT_HEADER_DEFAULTS["en"]),
        "ar": list(PRINT_HEADER_DEFAULTS["ar"]),
    }
    if isinstance(raw, dict):
        for lang in ("en", "ar"):
            values = raw.get(lang)
            if isinstance(values, (list, tuple)):
                for i in range(3):
                    if i < len(values):
                        result[lang][i] = str(
                            values[i] if values[i] is not None else ""
                        ).strip()
    return result


def load_print_header() -> dict:
    """قراءة نصوص ترويسة الطباعة المعدّلة من ملف الإعدادات، أو الافتراضية إن لم توجد."""
    raw = None
    try:
        if os.path.exists(CONFIG_FILE):
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                cfg = json.load(f)
            if isinstance(cfg, dict):
                raw = cfg.get("print_header")
    except Exception:
        raw = None
    return _normalize_print_header(raw)


def save_print_header(header: dict) -> dict:
    """حفظ نصوص ترويسة الطباعة في ملف الإعدادات دون المساس بباقي القوالب/الإعدادات."""
    normalized = _normalize_print_header(header)
    cfg = None
    try:
        if os.path.exists(CONFIG_FILE):
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, dict) and isinstance(loaded.get("templates"), dict):
                cfg = loaded
    except Exception:
        cfg = None
    if cfg is None:
        cfg = load_saved_config()
    cfg["print_header"] = normalized
    save_config_to_disk(cfg)
    return normalized


# ------------------------------------------------------------------
# جلسة الدخول المحفوظة («البقاء متصلاً»)
# كلمة المرور تُشفَّر بـ DPAPI الخاص بحساب ويندوز الحالي، ولا تُحفظ نصًا صريحًا.
# الملف منفصل عن إعدادات القوالب وعن قاعدة البيانات المشتركة.
# ------------------------------------------------------------------
def login_session_file() -> str:
    return os.path.join(BASE_DIR, "login_session.json")


def _dpapi_protect(text: str) -> str:
    """تشفير نص لحساب ويندوز الحالي وإرجاعه base64."""
    import ctypes
    from ctypes import wintypes

    class DATA_BLOB(ctypes.Structure):
        _fields_ = [
            ("cbData", wintypes.DWORD),
            ("pbData", ctypes.POINTER(ctypes.c_ubyte)),
        ]

    data = str(text or "").encode("utf-8")
    buffer = ctypes.create_string_buffer(data, len(data))
    blob_in = DATA_BLOB(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_ubyte)))
    blob_out = DATA_BLOB()
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    crypt32.CryptProtectData.argtypes = [
        ctypes.POINTER(DATA_BLOB), ctypes.c_wchar_p, ctypes.POINTER(DATA_BLOB),
        ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(DATA_BLOB),
    ]
    crypt32.CryptProtectData.restype = wintypes.BOOL
    if not crypt32.CryptProtectData(
        ctypes.byref(blob_in), None, None, None, None, 0, ctypes.byref(blob_out)
    ):
        raise OSError("تعذر تشفير جلسة الدخول.")
    try:
        protected = ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        kernel32.LocalFree.argtypes = [ctypes.c_void_p]
        kernel32.LocalFree.restype = ctypes.c_void_p
        kernel32.LocalFree(ctypes.cast(blob_out.pbData, ctypes.c_void_p))
    return base64.b64encode(protected).decode("ascii")


def _dpapi_unprotect(token: str) -> str:
    """فك تشفير نص أنشأه حساب ويندوز الحالي عبر DPAPI."""
    import ctypes
    from ctypes import wintypes

    class DATA_BLOB(ctypes.Structure):
        _fields_ = [
            ("cbData", wintypes.DWORD),
            ("pbData", ctypes.POINTER(ctypes.c_ubyte)),
        ]

    raw = base64.b64decode(str(token or "").encode("ascii"))
    buffer = ctypes.create_string_buffer(raw, len(raw))
    blob_in = DATA_BLOB(len(raw), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_ubyte)))
    blob_out = DATA_BLOB()
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    crypt32.CryptUnprotectData.argtypes = [
        ctypes.POINTER(DATA_BLOB), ctypes.POINTER(ctypes.c_wchar_p),
        ctypes.POINTER(DATA_BLOB), ctypes.c_void_p, ctypes.c_void_p,
        wintypes.DWORD, ctypes.POINTER(DATA_BLOB),
    ]
    crypt32.CryptUnprotectData.restype = wintypes.BOOL
    if not crypt32.CryptUnprotectData(
        ctypes.byref(blob_in), None, None, None, None, 0, ctypes.byref(blob_out)
    ):
        raise OSError("تعذر فك تشفير جلسة الدخول.")
    try:
        data = ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        kernel32.LocalFree.argtypes = [ctypes.c_void_p]
        kernel32.LocalFree.restype = ctypes.c_void_p
        kernel32.LocalFree(ctypes.cast(blob_out.pbData, ctypes.c_void_p))
    return data.decode("utf-8")


def save_login_session(username: str, password: str) -> bool:
    """حفظ جلسة «البقاء متصلاً» محليًا. يرجع False إذا تعذر الحفظ."""
    try:
        payload = {
            "username": str(username or "").strip(),
            "password": _dpapi_protect(password or ""),
        }
        path = login_session_file()
        tmp_path = path + ".tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, path)
        return True
    except Exception:
        return False


def load_login_session():
    """قراءة جلسة محفوظة. يرجع dict أو None."""
    try:
        with open(login_session_file(), "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return None
        username = str(data.get("username") or "").strip()
        encrypted = str(data.get("password") or "")
        if not username or not encrypted:
            return None
        return {"username": username, "password": _dpapi_unprotect(encrypted)}
    except Exception:
        return None


def clear_login_session():
    """حذف جلسة الدخول المحفوظة (عند تسجيل الخروج أو فشل التحقق)."""
    try:
        os.remove(login_session_file())
    except OSError:
        pass


# ------------------------------------------------------------------
# تكبير/تصغير الواجهة (Zoom): إعداد محلي منفصل عن قوالب المشاركة
# ------------------------------------------------------------------
def ui_zoom_file() -> str:
    return os.path.join(BASE_DIR, "ui_zoom.json")


def _clamp_ui_zoom(value) -> float:
    try:
        value = float(value)
    except (TypeError, ValueError):
        return UI_ZOOM_DEFAULT
    value = max(UI_ZOOM_MIN, min(UI_ZOOM_MAX, value))
    return round(value, 2)


def load_ui_zoom() -> float:
    """قراءة نسبة التكبير المحفوظة لهذا الجهاز (الافتراضي 100%)."""
    try:
        with open(ui_zoom_file(), "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            return _clamp_ui_zoom(data.get("scale", UI_ZOOM_DEFAULT))
        return _clamp_ui_zoom(data)
    except Exception:
        return UI_ZOOM_DEFAULT


def save_ui_zoom(value: float) -> bool:
    """حفظ نسبة التكبير محليًا (كتابة ذرّية). يرجع False إذا تعذر الحفظ."""
    try:
        path = ui_zoom_file()
        tmp_path = path + ".tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump({"scale": _clamp_ui_zoom(value)}, f, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, path)
        return True
    except Exception:
        return False


# ------------------------------------------------------------------
# مجلد التسجيل التلقائي المحفوظ لهذا الجهاز (للبحث الدوري كل 5 دقائق)
# ------------------------------------------------------------------
def auto_register_folder_file() -> str:
    return os.path.join(BASE_DIR, "auto_register_folder.json")


def load_auto_register_folder() -> str:
    """قراءة مجلد نتائج الأجهزة المحفوظ (فارغ إذا لم يُحدَّد بعد)."""
    try:
        with open(auto_register_folder_file(), "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            return str(data.get("folder") or "").strip()
        return str(data or "").strip()
    except Exception:
        return ""


def save_auto_register_folder(folder: str) -> bool:
    """حفظ مسار مجلد التسجيل التلقائي محليًا (كتابة ذرّية)."""
    try:
        path = auto_register_folder_file()
        tmp_path = path + ".tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump({"folder": str(folder or "").strip()}, f, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, path)
        return True
    except Exception:
        return False


def clear_auto_register_folder() -> None:
    """حذف مسار التسجيل التلقائي المحفوظ (عند إغلاق البرنامج)."""
    try:
        path = auto_register_folder_file()
        if os.path.exists(path):
            os.remove(path)
        tmp_path = path + ".tmp"
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
    except Exception:
        pass




# ------------------------------------------------------------------
# التحاليل المضافة من نافذة «سجل التحاليل» (تُحفظ بجانب البرنامج وتبقى بعد الإغلاق)
# ------------------------------------------------------------------
def custom_library_file() -> str:
    """ملف JSON يحفظ التحاليل الجديدة التي يضيفها المستخدم إلى سجل التحاليل."""
    return os.path.join(BASE_DIR, "tests_library_custom.json")


def load_custom_library_items() -> list:
    """قراءة التحاليل المضافة سابقًا. أي خطأ في الملف يعطي قائمة فارغة دون تعطيل البرنامج."""
    try:
        with open(custom_library_file(), "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return []
    if not isinstance(data, list):
        return []
    items = []
    for it in data:
        if not isinstance(it, dict):
            continue
        name = str(it.get("name") or "").strip()
        if not name:
            continue
        items.append({
            "name": name,
            "ref": str(it.get("ref") or ""),
            "unit": str(it.get("unit") or ""),
        })
    return items


def save_custom_library_items(items: list) -> str:
    """كتابة ذرّية لملف التحاليل المضافة، وإرجاع مساره."""
    path = custom_library_file()
    tmp_path = path + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp_path, path)
    return path


def test_usage_file() -> str:
    """ملف عدّادات استخدام التحاليل (يبقى بجانب البرنامج بعد الإغلاق)."""
    return os.path.join(BASE_DIR, "test_usage.json")


def load_test_usage() -> dict:
    """قراءة عدّادات الاستخدام: اسم موحّد -> عدد مرات الإضافة."""
    try:
        with open(test_usage_file(), "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    counts = {}
    for key, value in data.items():
        try:
            counts[str(key)] = int(value)
        except (TypeError, ValueError):
            continue
    return counts


def save_test_usage(counts: dict) -> None:
    """كتابة ذرّية لملف عدّادات الاستخدام."""
    path = test_usage_file()
    tmp_path = path + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(counts, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp_path, path)


def bump_test_usage(name: str) -> None:
    """زيادة عدّاد تحليل عند إضافته إلى الطلب أو سجل النتائج."""
    key = canon(name)
    if not key:
        return
    try:
        counts = load_test_usage()
        counts[key] = int(counts.get(key, 0)) + 1
        save_test_usage(counts)
    except Exception:
        pass


def sort_library_items(items: list, usage: dict, mode: str) -> list:
    """ترتيب تحاليل سجل التحاليل: أبجديًا أو حسب كثرة الاستخدام (الأكثر أولًا)."""
    ordered = list(items or [])
    if mode == SORT_BY_NAME_LABEL:
        ordered.sort(key=lambda it: canon(it.get("name", "")))
    else:
        counts = usage or {}
        ordered.sort(
            key=lambda it: (
                -int(counts.get(canon(it.get("name", "")), 0)),
                canon(it.get("name", "")),
            )
        )
    return ordered


def filter_library_items(items: list, query: str = "", unit_filter: str = "") -> list:
    """تصفية تحاليل السجل بالبحث والوحدة. «تلقائي (الكل)» و«كل الوحدات» بلا تصفية."""
    q = canon(str(query or "").strip())
    wanted = str(unit_filter or "").strip()
    result = []
    for item in items or []:
        if q and q not in canon(item.get("name", "")):
            continue
        section = str(item.get("section") or "").strip()
        if wanted in UNIT_NAMES and canon(section) != canon(wanted):
            continue
        result.append(item)
    return result


def all_library_items() -> list:
    """تحاليل الكتالوج الجديد (tests_catalog) + التحاليل المضافة، دون تكرار."""
    items = catalog_items()
    seen = {canon(it.get("name", "")) for it in items}
    for raw in load_custom_library_items():
        item = dict(raw)
        key = canon(item.get("name", ""))
        if not key or key in seen:
            continue
        item.setdefault("kind", "single")
        item["section"] = str(item.get("section") or "Other").strip() or "Other"
        item.setdefault("ref", "")
        item.setdefault("ref_male", "")
        item.setdefault("unit", "")
        item.setdefault("price", "")
        items.append(item)
        seen.add(key)
    return items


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
    return unit_report_title(template_name) or str(template_name or "")


def record_display_label(label: str) -> str:
    """اسم السجل للعرض: الوحدة، ومعها اسم المجموعة إن كان سجل مجموعة."""
    unit = record_unit(label)
    kind, value = sheet_kind(label)
    if kind == "panel" and value:
        if unit and canon(unit) != canon(value):
            return f"{unit} — {value}"
        return value
    return unit or str(label or "")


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
    qc_module.warn_open_violations([row[0] for row in test_rows])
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
    comment_title = (data.get("comment_title") or "").strip()
    comment_note = (data.get("comment_note") or "").strip()
    title = report_title(template_title)
    # القيم الصفرية تُتجاهل في العرض والطباعة (حتى في السجلات القديمة)
    test_rows = [r for r in test_rows if not is_zero_value(r[1])]
    main_rows, diff_pairs = split_report_rows(test_rows)
    has_abs = any(r is not None for _l, r in diff_pairs)

    # ---------------- الصفحة الأولى: الترويسة وبيانات المريض ----------------
    print_header = load_print_header()
    header_en = print_header["en"]
    header_ar = print_header["ar"]

    def first_page_header():
        top_y = height - 14 * mm
        step = 6.2 * mm

        draw_text(c, margin_x, top_y, header_en[0], size=11, color=ink)
        draw_text(c, margin_x, top_y - step, header_en[1], size=11, color=ink)
        draw_text(c, margin_x, top_y - 2 * step, header_en[2], size=11, color=ink)

        if PDF_FONT_OK:
            right = margin_x + usable_w
            draw_text(c, right, top_y, header_ar[0], align="right", size=11, color=ink)
            draw_text(c, right, top_y - step, header_ar[1], align="right", size=11, color=ink)
            draw_text(c, right, top_y - 2 * step, header_ar[2], align="right", size=11, color=ink)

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
        # تاريخ ووقت حفظ النتيجة: تحت الطبيب المحوِّل وفي مواجهة Location،
        # داخل نفس المساحة الفارغة حتى لا يتحرك أي جزء من الترويسة.
        field(X(0.52), X(0.715), X(0.73), y0 - 3 * rs, "Save Date",
              display_datetime(g("created_at")), right_w)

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

    # تعليق النتيجة (اختياري) - يظهر أسفل نتيجة التحاليل مباشرة
    if comment_title or comment_note:
        y -= 8 * mm
        if y < bottom_limit + 16 * mm:
            y = continuation_page()
        block_top = y + 2 * mm
        comment_lines = []
        if comment_note:
            for raw_line in str(comment_note).splitlines():
                line = raw_line.rstrip()
                if line.strip():
                    comment_lines.append(line)
                else:
                    comment_lines.append("")
        if not comment_lines and comment_title:
            comment_lines = [""]

        # عنوان/مسمى التعليق
        draw_text(c, margin_x + usable_w, y - 3 * mm, (comment_title or "Comment"), align="right",
                  serif=True, bold=True, size=10.5, color=ink, max_w=usable_w)
        y -= 9 * mm
        # نص التعليق أسفل النتيجة مباشرة
        for line in comment_lines:
            if y < bottom_limit + 8 * mm:
                # إطار بسيط للجزء السابق ثم متابعة بصفحة جديدة
                c.setStrokeColor(line_col)
                c.setLineWidth(0.4)
                c.line(margin_x, block_top, margin_x + usable_w, block_top)
                y = continuation_page()
                block_top = y + 2 * mm
                draw_text(c, margin_x + usable_w, y - 3 * mm, f"{comment_title or 'Comment'} (cont.)",
                          align="right", serif=True, bold=True, size=10.5, color=ink, max_w=usable_w)
                y -= 9 * mm
            if line == "":
                y -= 2.5 * mm
                continue
            draw_text(c, margin_x + usable_w, y, line, align="right",
                      serif=True, size=9.5, color=gray, max_w=usable_w)
            y -= 5.8 * mm
        c.setStrokeColor(line_col)
        c.setLineWidth(0.4)
        c.line(margin_x, block_top, margin_x + usable_w, block_top)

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
    invoice_header_en = load_print_header()["en"]
    draw_text(c, margin_x, top - 20 * mm, invoice_header_en[2], size=11, color=ink)
    draw_text(c, margin_x, top - 26 * mm, invoice_header_en[1], size=10, color=gray)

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


def printer_supports_duplex(printer_name: str) -> bool:
    """هل تدعم الطابعة الطباعة على الوجهين؟ (DC_DUPLEX = 7)"""
    if not HAS_WIN32_PRINT or not printer_name:
        return False
    handle = None
    try:
        handle = win32print.OpenPrinter(printer_name)
        info = win32print.GetPrinter(handle, 2)
        port = info.get("pPortName") or ""
        devmode = info.get("pDevMode")
        return bool(win32print.DeviceCapabilities(printer_name, port, 7, devmode))
    except Exception:
        # عند تعذّر الاستعلام نفضّل محاولة فرض الوجه الواحد لضمان عدم الطباعة على الظهر
        return True
    finally:
        if handle:
            try:
                win32print.ClosePrinter(handle)
            except Exception:
                pass


def _print_pdf_single_sided(pdf_path: str, printer_name: str):
    """طباعة PDF مباشرة عبر GDI مع DEVMODE يفرض الطباعة على وجه واحد (Simplex).

    لا نغيّر إعدادات الطابعة الافتراضية للنظام؛ الـ DEVMODE يُستخدم لهذه المهمة فقط،
    لذلك تُطبع كل صفحة على وجه مستقل ولا تُطبع على ظهر الورقة.
    """
    if not HAS_WIN32_PRINT:
        raise RuntimeError("حزمة pywin32 غير مثبتة، لا يمكن الوصول لقائمة الطابعات في ويندوز.")
    if not os.path.exists(pdf_path):
        raise RuntimeError("ملف PDF المطلوب طباعته غير موجود.")

    try:
        import fitz  # PyMuPDF
        from PIL import ImageWin
    except Exception as exc:
        raise RuntimeError(f"تعذر تحميل مكوّنات الطباعة: {exc}") from exc

    printer_handle = None
    hdc = None
    doc = None
    job_started = False
    try:
        printer_handle = win32print.OpenPrinter(printer_name)
        printer_info = win32print.GetPrinter(printer_handle, 2)
        devmode = printer_info.get("pDevMode")
        if devmode is None:
            raise RuntimeError("تعذر قراءة إعدادات الطابعة (DEVMODE).")

        # فرض وجه واحد + اتجاه عمودي (تقارير A4 عمودية)
        devmode.Duplex = win32con.DMDUP_SIMPLEX
        devmode.Fields = devmode.Fields | win32con.DM_DUPLEX
        devmode.Orientation = win32con.DMORIENT_PORTRAIT
        devmode.Fields = devmode.Fields | win32con.DM_ORIENTATION
        rc = win32print.DocumentProperties(
            0, printer_handle, printer_name, devmode, devmode,
            win32con.DM_IN_BUFFER | win32con.DM_OUT_BUFFER,
        )
        if isinstance(rc, int) and rc < 0:
            raise RuntimeError(f"رفضت الطابعة إعدادات الوجه الواحد (رمز {rc}).")

        hdc = win32gui.CreateDC("WINSPOOL", printer_name, devmode)
        if not hdc:
            raise RuntimeError("تعذر إنشاء سياق الطباعة (Printer DC).")

        printable_w = win32print.GetDeviceCaps(hdc, win32con.HORZRES)
        printable_h = win32print.GetDeviceCaps(hdc, win32con.VERTRES)
        if printable_w <= 0 or printable_h <= 0:
            raise RuntimeError("تعذر قراءة مساحة الطباعة المتاحة من الطابعة.")

        doc = fitz.open(pdf_path)
        if len(doc) == 0:
            raise RuntimeError("ملف PDF لا يحتوي على صفحات.")

        win32print.StartDoc(hdc, (os.path.basename(pdf_path) or APP_NAME, None, None, 0))
        job_started = True
        for page in doc:
            pix = page.get_pixmap(dpi=200, colorspace=fitz.csRGB, alpha=False)
            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            scale = min(printable_w / img.width, printable_h / img.height)
            draw_w = max(1, int(img.width * scale))
            draw_h = max(1, int(img.height * scale))
            x = max(0, (printable_w - draw_w) // 2)
            y = max(0, (printable_h - draw_h) // 2)
            win32print.StartPage(hdc)
            try:
                ImageWin.Dib(img).draw(hdc, (x, y, x + draw_w, y + draw_h))
            finally:
                win32print.EndPage(hdc)
        win32print.EndDoc(hdc)
        job_started = False
    except Exception:
        if job_started and hdc:
            try:
                win32print.AbortDoc(hdc)
            except Exception:
                pass
        raise
    finally:
        if doc is not None:
            try:
                doc.close()
            except Exception:
                pass
        if hdc:
            try:
                win32gui.DeleteDC(hdc)
            except Exception:
                pass
        if printer_handle:
            try:
                win32print.ClosePrinter(printer_handle)
            except Exception:
                pass


def print_pdf_to_printer(pdf_path: str, printer_name: str, prevent_duplex: bool = False):
    if not HAS_WIN32_PRINT:
        raise RuntimeError("حزمة pywin32 غير مثبتة، لا يمكن الوصول لقائمة الطابعات في ويندوز.")
    if not printer_name:
        raise ValueError("يرجى اختيار طابعة من القائمة.")

    # وجه واحد: نطبع مباشرة عبر GDI بـ DEVMODE يمنع Duplex لهذه المهمة فقط.
    # نستخدم هذا المسار فقط إذا كانت الطابعة تدعم الوجهين فعلًا، حتى لا نفقد
    # جودة الطباعة المتجهة على الطابعات التي لا تدعم Duplex أصلًا (PDF/OneNote).
    if prevent_duplex and printer_supports_duplex(printer_name):
        _print_pdf_single_sided(pdf_path, printer_name)
        return

    # نمرّر الطابعة صراحةً إلى printto ولا نغيّر الطابعة الافتراضية للنظام:
    # تغييرها ثم استعادتها فورًا كان يسبّب إرسال الطباعة للطابعة الخطأ.
    result = win32api.ShellExecute(0, "printto", pdf_path, f'"{printer_name}"', ".", 0)
    if isinstance(result, int) and result <= 32:
        raise RuntimeError(f"تعذر إرسال الملف إلى الطابعة (رمز الخطأ {result}).")


class PrintDialog(ctk.CTkToplevel):
    def __init__(self, parent, pdf_path: str, on_status, on_print_success=None):
        super().__init__(parent)
        self.title(T("طباعة التقرير - اختيار الطابعة"))
        self.geometry("480x300")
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

        # خيار منع الطباعة على ظهر الورقة (Duplex) — مفعّل افتراضيًا
        self.prevent_duplex_var = tk.BooleanVar(value=True)
        self.prevent_duplex_switch = ctk.CTkSwitch(
            self,
            text=T("منع الطباعة على ظهر الورقة (وجه واحد فقط)"),
            variable=self.prevent_duplex_var,
            onvalue=True,
            offvalue=False,
            font=F(12, True),
        )
        self.prevent_duplex_switch.pack(pady=(4, 2))
        ctk.CTkLabel(
            self,
            text=T("عند التفعيل تُطبع كل صفحة على وجه مستقل."),
            font=F(10),
            text_color=("#4A4A4A", "#B8B8B8"),
        ).pack(pady=(0, 2))

        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(pady=(10, 8))

        self._printing = False
        self.print_btn = ctk.CTkButton(
            btn_frame, text=T("طباعة الآن"), fg_color="#1E6F50", hover_color="#15523B",
            width=130, font=F(13, True), command=self._do_print,
        )
        self.print_btn.pack(side="left", padx=8)

        ctk.CTkButton(
            btn_frame, text=T("إلغاء"), fg_color="#5A626A", hover_color="#43494F",
            width=100, font=F(13), command=self.destroy,
        ).pack(side="left", padx=8)

    def _do_print(self):
        if self._printing:
            return
        printer_name = self.selected_printer.get().strip()
        prevent_duplex = bool(self.prevent_duplex_var.get())
        self._printing = True
        try:
            self.print_btn.configure(state="disabled", text=T("جارٍ الطباعة..."))
            self.update_idletasks()
            print_pdf_to_printer(self.pdf_path, printer_name, prevent_duplex=prevent_duplex)
            # لا نسجّل الطباعة إلا بعد نجاح الإرسال فعليًا
            if callable(self.on_print_success):
                try:
                    self.on_print_success()
                except Exception as exc:
                    self.on_status(f"تعذر تسجيل عملية الطباعة: {exc}")
            mode = T("وجه واحد") if prevent_duplex else T("حسب إعدادات الطابعة")
            self.on_status(f"تم إرسال التقرير إلى الطابعة: {printer_name} ({mode})")
            messagebox.showinfo(
                T("تم الإرسال"),
                T(f"تم إرسال ملف التقرير للطباعة على:\n{printer_name}\n\nالوضع: {mode}"),
                parent=self,
            )
            self.destroy()
        except Exception as exc:
            self.on_status(f"فشل الطباعة: {exc}")
            messagebox.showerror(T("خطأ في الطباعة"), T(str(exc)), parent=self)
        finally:
            self._printing = False
            try:
                if self.winfo_exists():
                    self.print_btn.configure(state="normal", text=T("طباعة الآن"))
            except Exception:
                pass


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
            initialfile="LabSync.pdf",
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
    "الأحدث أولًا": "newest",
    "الأقدم أولًا": "oldest",
    "الاسم (أبجديًا)": "name",
    "رقم المريض": "number",
}

DEFAULT_ORDER_LABEL = "الأحدث أولًا"
TEMPLATE_FILTER_ALL = "كل الوحدات"
AUTO_ALL_LABEL = "تلقائي (الكل)"
SORT_BY_USAGE_LABEL = "الأكثر استخدامًا"
SORT_BY_NAME_LABEL = "الاسم (أ-ي)"
RESULTS_STATUS_ALL = "الكل"
RESULTS_STATUS_SAVED = "المسجلة"
RESULTS_STATUS_PRINTED = "المطبوعة"
RESULTS_STATUS_UNPRINTED = "غير المطبوعة"
RESULTS_STATUS_UNREGISTERED = "غير المسجلة"

PRINT_TYPE_LABELS = {value: key for key, value in PRINT_TYPE_NAMES.items()}


def build_reports_pdf(output_path: str, records, print_type: str = "result",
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
                # سجلات الطلب قد تحتوي تحاليل بلا نتائج؛ لا نطبع صفوفًا فارغة
                printed_rows = [
                    row for row in (rec.get("rows") or [])
                    if str((list(row) + ["", ""])[1] or "").strip()
                ]
                result_rows = [tuple(row)[:4] for row in printed_rows]
                generate_cbc_pdf(part, patient, template, result_rows)
                parts.append(part)
            if print_type in ("result_invoice", "invoice"):
                part = os.path.join(tmpdir, f"{i}_invoice.pdf")
                invoice_rows = [
                    row for row in (rec.get("rows") or [])
                    if str((list(row) + ["", ""])[1] or "").strip()
                ]
                generate_invoice_pdf(part, patient, template, invoice_rows)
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
        "report_edit": "تعديل نتيجة",
        "register": "تسجيل نتيجة (F10)",
        "auto_register": "تسجيل تلقائي",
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

    def __init__(self, parent, db, modal: bool = False):
        super().__init__(parent)
        self.parent = parent
        self.db = db
        self.modal = bool(modal)
        self._allow_close = False
        self.title(T("تسجيل الدخول / إدارة الحساب"))
        self.geometry("600x720")
        self.minsize(540, 660)
        register_child_window(self)
        set_window_icon(self)
        self.after(100, self.lift)
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self._build_ui()
        if self.modal:
            # نافذة إلزامية عند بدء التشغيل: تمنع التعامل مع البرنامج قبل الدخول
            self.after(120, self._activate_modal)

    def _activate_modal(self):
        try:
            self.transient(self.parent)
            self.grab_set()
            self.lift()
            self.focus_force()
            self.login_pass.focus_set()
        except Exception:
            pass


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
        self.tabs = tabs
        login_tab = tabs.add(T("تسجيل الدخول"))
        create_tab = tabs.add(T("إنشاء حساب"))
        edit_tab = tabs.add(T("تعديل حساب"))
        password_tab = tabs.add(T("تغيير كلمة المرور"))
        print_tab = tabs.add(T("واجهة الطباعة"))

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
        # «البقاء متصلاً»: تُحفظ الجلسة محليًا بعد دخول ناجح وتُستعاد عند التشغيل التالي
        self.remember_login = tk.BooleanVar(value=False)
        try:
            ctk.CTkCheckBox(
                login_tab,
                text=T("البقاء متصلاً بالحساب بعد إغلاق البرنامج وفتحه"),
                variable=self.remember_login,
                font=F(11),
                checkbox_width=20, checkbox_height=20,
            ).pack(fill="x", padx=16, pady=(4, 2))
        except Exception:
            pass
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

        # ---------- تبويب واجهة الطباعة: تعديل نصوص ترويسة ورقة الطباعة ----------
        ctk.CTkLabel(
            print_tab,
            text=T("نصوص ترويسة ورقة الطباعة (تظهر أعلى التقرير). عدّلها ثم اضغط حفظ."),
            font=F(12, True), anchor="e", justify="right", wraplength=500,
        ).pack(fill="x", padx=16, pady=(8, 2))
        header = load_print_header()
        ctk.CTkLabel(
            print_tab, text=T("النصوص العربية (الجهة اليمنى)"),
            font=F(11, True), anchor="e", text_color="#4DA3FF",
        ).pack(fill="x", padx=16, pady=(8, 0))
        self.print_header_ar = []
        for idx, line_label in enumerate((T("السطر الأول"), T("السطر الثاني"), T("السطر الثالث"))):
            self.print_header_ar.append(
                self._entry(print_tab, line_label, value=header["ar"][idx])
            )
        ctk.CTkLabel(
            print_tab, text=T("النصوص الإنجليزية (الجهة اليسرى)"),
            font=F(11, True), anchor="e", text_color="#4DA3FF",
        ).pack(fill="x", padx=16, pady=(8, 0))
        self.print_header_en = []
        for idx, line_label in enumerate((T("السطر الأول"), T("السطر الثاني"), T("السطر الثالث"))):
            self.print_header_en.append(
                self._entry(print_tab, line_label, value=header["en"][idx])
            )
        self.print_header_status = ctk.CTkLabel(
            print_tab, text="", font=F(11), anchor="e", justify="right",
            wraplength=500, text_color="#A0A0A0",
        )
        self.print_header_status.pack(fill="x", padx=16, pady=(2, 0))
        ctk.CTkButton(
            print_tab, text=T("حفظ نصوص واجهة الطباعة"), height=36, font=F(13, True),
            command=self.do_save_print_header,
        ).pack(fill="x", padx=16, pady=(8, 6))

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
        keep = False
        try:
            keep = bool(self.remember_login.get())
        except Exception:
            keep = False
        if keep:
            if not save_login_session(user.get("username", ""), self.login_pass.get()):
                messagebox.showwarning(
                    T("البقاء متصلاً"),
                    T("تم تسجيل الدخول، لكن تعذر حفظ الجلسة على هذا الجهاز."),
                    parent=self,
                )
        else:
            clear_login_session()
        self.parent.apply_login(user)
        messagebox.showinfo(T("تم الدخول"), T(f"مرحبًا {user['username']}"), parent=self)
        self.on_close()

    def do_logout(self):
        if not self.parent.current_user:
            return
        if not messagebox.askyesno(T("تسجيل الخروج"), T("هل تريد تسجيل الخروج من الحساب الحالي؟"), parent=self):
            return
        self._allow_close = True
        self.parent.apply_login(None)
        clear_login_session()
        messagebox.showinfo(T("تم الخروج"), T("تم تسجيل الخروج."), parent=self)
        self.on_close()
        try:
            self.parent.after(150, lambda: self.parent.open_login(modal=True))
        except Exception:
            pass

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

    def _print_header_values(self) -> dict:
        return {
            "ar": [str(e.get() or "").strip() for e in self.print_header_ar],
            "en": [str(e.get() or "").strip() for e in self.print_header_en],
        }

    def do_save_print_header(self):
        """حفظ نصوص ترويسة ورقة الطباعة المعدّلة من تبويب «واجهة الطباعة»."""
        try:
            saved = save_print_header(self._print_header_values())
        except Exception as exc:
            messagebox.showerror(
                T("واجهة الطباعة"),
                T(f"تعذر حفظ نصوص واجهة الطباعة:\n{exc}"),
                parent=self,
            )
            return
        try:
            if isinstance(getattr(self.parent, "config_data", None), dict):
                self.parent.config_data["print_header"] = saved
        except Exception:
            pass
        try:
            self.print_header_status.configure(
                text=T("تم الحفظ — ستظهر النصوص المعدّلة في الطباعة القادمة."),
                text_color="#4ADE80",
            )
        except Exception:
            pass
        messagebox.showinfo(
            T("واجهة الطباعة"),
            T("تم حفظ نصوص واجهة الطباعة، وستُستخدم عند طباعة التقارير."),
            parent=self,
        )

    def on_close(self):
        logged_in = bool((self.parent.current_user or {}).get("username"))
        closing_app = bool(getattr(self.parent, "_closing", False))
        # نافذة الدخول الإلزامية: لا يمكن إغلاقها والمتابعة دون حساب
        if self.modal and not logged_in and not self._allow_close and not closing_app:
            if not messagebox.askyesno(
                T("تسجيل الدخول"),
                T("لا يمكن استخدام البرنامج بدون تسجيل الدخول.\nهل تريد إغلاق البرنامج؟"),
                parent=self,
            ):
                return
        try:
            self.grab_release()
        except Exception:
            pass
        try:
            if getattr(self.parent, "_login_win", None) is self:
                self.parent._login_win = None
            # إغلاق نافذة الدخول دون تسجيل دخول يلغي أي إجراء كان ينتظر الحساب
            if not logged_in:
                self.parent._after_login = None
        except Exception:
            pass
        self.destroy()
        # إغلاق البرنامج من نافذة الدخول الإلزامية
        if self.modal and not logged_in and not self._allow_close and not closing_app:
            try:
                self.parent._on_app_close()
            except Exception:
                try:
                    self.parent.destroy()
                except Exception:
                    pass


# ============================================================
# نافذة سجل المريض (كل النتائج السابقة حسب رقم المريض)
# ============================================================
class PatientHistoryWindow(ctk.CTkToplevel):
    """بيانات المريض ونتائجه السابقة بغض النظر عن تاريخ التحليل."""

    def __init__(self, parent, db, patient_no: str):
        super().__init__(parent)
        self.parent = parent
        self.db = db
        self.patient_no = str(patient_no or "").strip()
        self._records: dict = {}
        self._all_records: list = []
        self._full_cache: dict = {}
        self._preview_win = None
        self._auto_refresh_job = None
        self.title(T("سجل المريض"))
        self.geometry("1180x720")
        self.minsize(900, 520)
        register_child_window(self)
        set_window_icon(self)
        self.after(100, self.lift)
        self._last_db_mtime = None
        self._build_ui()
        # نعرض النافذة أولًا ثم نقرأ السجلات من الشبكة
        self.after(10, self.refresh)
        self._schedule_auto_refresh()
        self.protocol("WM_DELETE_WINDOW", self.on_close)

    # ---------- تحديث تلقائي ----------
    AUTO_REFRESH_MS = 5 * 60 * 1000

    def _schedule_auto_refresh(self):
        try:
            self._auto_refresh_job = self.after(self.AUTO_REFRESH_MS, self._auto_refresh)
        except Exception:
            self._auto_refresh_job = None

    def _db_mtime(self):
        try:
            return os.path.getmtime(self.db.db_path)
        except Exception:
            return None

    def _auto_refresh(self):
        self._auto_refresh_job = None
        try:
            if not self.winfo_viewable() or self.state() == "iconic":
                self._schedule_auto_refresh()
                return
            mtime = self._db_mtime()
            if mtime is not None and mtime == self._last_db_mtime and self._all_records:
                self._schedule_auto_refresh()
                return
            self.refresh()
        except Exception:
            pass
        self._schedule_auto_refresh()

    def _build_ui(self):
        header = ctk.CTkFrame(self)
        header.pack(fill="x", padx=14, pady=(14, 6))
        self.name_lbl = ctk.CTkLabel(
            header, text=T("سجل المريض"), font=F(15, True), anchor="e", justify="right"
        )
        self.name_lbl.pack(fill="x", padx=12, pady=(8, 2))
        self.info_lbl = ctk.CTkLabel(
            header, text="", font=F(12), anchor="e", justify="right", wraplength=980
        )
        self.info_lbl.pack(fill="x", padx=12, pady=(0, 8))

        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure(
            "Patient.Treeview",
            background="#2B2B2B", fieldbackground="#2B2B2B", foreground="#E6E6E6",
            rowheight=27, borderwidth=0,
        )
        style.configure(
            "Patient.Treeview.Heading",
            background="#1F4E78", foreground="#FFFFFF", relief="flat",
            font=("Tahoma", 10, "bold"),
        )
        style.map("Patient.Treeview", background=[("selected", "#1E6F50")])

        filter_row = ctk.CTkFrame(self, fg_color="transparent")
        filter_row.pack(fill="x", padx=14, pady=(0, 6))
        ctk.CTkLabel(
            filter_row, text=T("عرض حسب الوحدة:"), font=F(12, True), anchor="e"
        ).pack(side="left", padx=(6, 4))
        self.template_var = tk.StringVar(value=TEMPLATE_FILTER_ALL)
        self.template_combo = ctk.CTkComboBox(
            filter_row, values=self._template_filter_values(), variable=self.template_var,
            width=240, font=F(12), dropdown_font=F(12),
            command=lambda _v: self.refresh(),
        )
        self.template_combo.pack(side="left", padx=4)

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=14, pady=(0, 6))
        body.grid_rowconfigure(0, weight=1)
        # نسبة ثابتة: جزء النتائج أكبر من قائمة السجلات
        body.grid_columnconfigure(0, weight=2, uniform="patient_split", minsize=250)
        body.grid_columnconfigure(1, weight=5, uniform="patient_split", minsize=450)

        # يسار: قائمة التحاليل السابقة
        hist_frame = ctk.CTkFrame(body, fg_color="transparent")
        hist_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        ctk.CTkLabel(
            hist_frame, text=T("النتائج السابقة (كل التواريخ):"), font=F(12, True), anchor="e"
        ).pack(fill="x", padx=6, pady=(0, 4))

        tree_box = ctk.CTkFrame(hist_frame, fg_color="transparent")
        tree_box.pack(fill="both", expand=True)
        columns = ("id", "created", "template", "patient_no", "tests", "operator")
        headers = {
            "id": "#",
            "created": T("تاريخ التحليل"),
            "template": T("الوحدة"),
            "patient_no": T("رقم المريض"),
            "tests": T("عدد التحاليل"),
            "operator": T("الحساب"),
        }
        widths = {"id": 45, "created": 120, "template": 165, "patient_no": 95, "tests": 75, "operator": 95}
        self.tree = ttk.Treeview(
            tree_box, columns=columns, show="headings", style="Patient.Treeview", selectmode="browse"
        )
        for col in columns:
            self.tree.heading(col, text=headers[col], anchor="center")
            self.tree.column(
                col, width=widths[col], anchor="w" if col in ("template", "operator") else "center"
            )
        tree_box.grid_rowconfigure(0, weight=1)
        tree_box.grid_columnconfigure(0, weight=1)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb = ttk.Scrollbar(tree_box, orient="vertical", command=self.tree.yview)
        vsb.grid(row=0, column=1, sticky="ns")
        hsb = ttk.Scrollbar(tree_box, orient="horizontal", command=self.tree.xview)
        hsb.grid(row=1, column=0, sticky="ew")
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self.tree.bind("<<TreeviewSelect>>", lambda _e: self._show_selected_rows())
        self.tree.bind("<Double-1>", lambda _e: self.preview_selected())

        # يمين: جدول مقارنة نتائج القالب (التحاليل صفوف والتواريخ أعمدة)
        detail_frame = ctk.CTkFrame(body, fg_color="transparent")
        detail_frame.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        self.detail_title = ctk.CTkLabel(
            detail_frame, text=T("مقارنة نتائج الوحدة (الأحدث أولًا):"), font=F(12, True), anchor="e"
        )
        self.detail_title.pack(fill="x", padx=6, pady=(0, 4))
        detail_box = ctk.CTkFrame(detail_frame, fg_color="transparent")
        detail_box.pack(fill="both", expand=True)
        detail_box.grid_rowconfigure(0, weight=0)
        detail_box.grid_rowconfigure(1, weight=1)
        detail_box.grid_columnconfigure(0, weight=1)

        # رأس الأعمدة (التواريخ) في Canvas مستقل وثابت، والصفوف وحدها هي التي تتحرك
        self.compare_header_canvas = tk.Canvas(
            detail_box, bg="#2B2B2B", highlightthickness=0, bd=0,
            height=self.COMPARE_HEADER_H, xscrollincrement=20,
        )
        self.compare_header_canvas.grid(row=0, column=0, sticky="ew")
        self.compare_canvas = tk.Canvas(
            detail_box, bg="#2B2B2B", highlightthickness=0, bd=0,
            xscrollincrement=20, yscrollincrement=20,
        )
        self.compare_canvas.grid(row=1, column=0, sticky="nsew")
        dvsb = ttk.Scrollbar(detail_box, orient="vertical", command=self.compare_canvas.yview)
        dvsb.grid(row=1, column=1, sticky="ns")
        dhsb = ttk.Scrollbar(detail_box, orient="horizontal", command=self._compare_xview)
        dhsb.grid(row=2, column=0, sticky="ew")
        self.compare_canvas.configure(yscrollcommand=dvsb.set, xscrollcommand=dhsb.set)
        self.compare_header_canvas.bind("<MouseWheel>", self._on_compare_wheel)
        self.compare_canvas.bind("<MouseWheel>", self._on_compare_wheel)
        # العجلة فوق أي جزء من النافذة تمرّر جدول النتائج للأسفل/الأعلى
        self.bind("<MouseWheel>", self._on_window_wheel, add="+")

        bottom = ctk.CTkFrame(self, fg_color="transparent")
        bottom.pack(fill="x", padx=14, pady=(0, 12))
        self.count_lbl = ctk.CTkLabel(bottom, text="", font=F(12, True), anchor="w")
        self.count_lbl.pack(side="left", padx=6)
        ctk.CTkButton(
            bottom, text=T("إغلاق"), width=90, font=F(12), fg_color="#5A6268",
            hover_color="#43494F", command=self.on_close,
        ).pack(side="right", padx=5)
        ctk.CTkButton(
            bottom, text=T("تحديث"), width=90, font=F(12), command=self.refresh,
        ).pack(side="right", padx=5)
        ctk.CTkButton(
            bottom, text=T("تعديل النتيجة"), width=120, font=F(12, True), fg_color="#1F4E78",
            hover_color="#153754", command=self.edit_selected,
        ).pack(side="right", padx=5)
        ctk.CTkButton(
            bottom, text=T("عرض / طباعة"), width=120, font=F(12, True), fg_color="#1E6F50",
            hover_color="#15523B", command=self.preview_selected,
        ).pack(side="right", padx=5)

    def _main_app(self):
        parent = getattr(self, "parent", None)
        return getattr(parent, "parent", None) or parent

    def _log(self, message: str):
        try:
            self._main_app().log(message)
        except Exception:
            pass

    def load_patient(self, patient_no: str):
        self.patient_no = str(patient_no or "").strip()
        self.refresh()

    def _template_filter_values(self):
        """قيمة «كل الوحدات» + وحدات كتالوج التحاليل."""
        return [TEMPLATE_FILTER_ALL] + list(UNIT_NAMES)

    def refresh(self):
        try:
            if not self.winfo_exists():
                return
        except Exception:
            return
        # تغيّرت القاعدة (تعديل/حفظ من جهاز آخر): نتخلص من السجلات الكاملة المخزّنة
        mtime = self._db_mtime()
        if mtime is not None and self._last_db_mtime is not None and mtime != self._last_db_mtime:
            self._full_cache.clear()
        prev_id = self._selected_id()
        children = self.tree.get_children()
        if children:
            self.tree.delete(*children)
        try:
            self.compare_canvas.delete("all")
        except Exception:
            pass
        self._records.clear()

        template_filter = (self.template_var.get() or "").strip()
        try:
            options = self._template_filter_values()
            if list(self.template_combo.cget("values")) != options:
                self.template_combo.configure(values=options)
            if template_filter not in options:
                template_filter = TEMPLATE_FILTER_ALL
                self.template_var.set(TEMPLATE_FILTER_ALL)
        except Exception:
            pass

        try:
            all_records = self.db.get_patient_history(self.patient_no)
        except Exception as exc:
            messagebox.showerror(T("خطأ"), T(f"تعذر قراءة سجل المريض:\n{exc}"), parent=self)
            return

        # لا نعرض في سجل المريض إلا السجلات التي حُفظت لها نتائج فعلية
        all_records = [rec for rec in all_records if rec.get("has_results")]

        if not all_records:
            self._all_records = []
            self.name_lbl.configure(text=T(f"سجل المريض: {self.patient_no or '-'}"))
            self.info_lbl.configure(text=T("لا توجد نتائج محفوظة لهذا الرقم."))
            self.count_lbl.configure(text=T("عدد النتائج: 0"))
            return

        # الأحدث إلى الأقدم حسب التاريخ والوقت
        all_records.sort(
            key=lambda rec: (str(rec.get("created_at") or ""), int(rec.get("id") or 0)),
            reverse=True,
        )
        self._all_records = all_records

        latest = all_records[0]
        name = latest.get("patient_name") or "-"
        self.name_lbl.configure(text=T(f"اسم المريض: {name}  |  رقم المريض: {self.patient_no}"))
        details = [
            (T("الرقم القومي"), latest.get("national_id") or "-"),
            (T("العمر"), latest.get("age") or "-"),
            (T("النوع"), latest.get("sex") or "-"),
            (T("الموقع"), latest.get("location") or "-"),
            (T("الطبيب المحوِّل"), latest.get("doctor") or "-"),
            (T("مدير المعمل"), latest.get("lab_manager") or "-"),
        ]
        self.info_lbl.configure(text="   |   ".join(f"{k}: {v}" for k, v in details))

        records = all_records
        if template_filter != TEMPLATE_FILTER_ALL:
            records = [
                rec for rec in all_records
                if record_unit(rec.get("template")) == template_filter
            ]

        for rec in records:
            iid = str(rec["id"])
            self._records[iid] = rec
            self.tree.insert("", "end", iid=iid, values=(
                rec["id"],
                display_datetime(rec["created_at"]),
                record_unit(rec.get("template")) or "-",
                rec.get("patient_no") or "-",
                rec.get("tests_count", 0),
                rec.get("operator_name") or "-",
            ))
        if template_filter != TEMPLATE_FILTER_ALL:
            self.count_lbl.configure(
                text=T(f"عدد النتائج: {len(records)} (من أصل {len(all_records)})")
            )
        else:
            self.count_lbl.configure(text=T(f"عدد النتائج: {len(records)}"))

        target = prev_id if prev_id and str(prev_id) in self._records else None
        if target is None:
            children = self.tree.get_children()
            target = int(children[0]) if children else None
        if target is not None:
            iid = str(target)
            self.tree.selection_set(iid)
            self.tree.focus(iid)
            self.tree.see(iid)
            self._show_selected_rows()
        self._last_db_mtime = self._db_mtime()

    def _selected_id(self):
        selection = self.tree.selection()
        return int(selection[0]) if selection and str(selection[0]).isdigit() else None

    def _selected_record(self):
        report_id = self._selected_id()
        if report_id is None:
            messagebox.showinfo(T("تنبيه"), T("اختر سجلًا من القائمة أولاً."), parent=self)
            return None
        try:
            rec = self.db.get_report(report_id)
        except Exception as exc:
            messagebox.showerror(T("خطأ"), T(f"تعذر قراءة السجل:\n{exc}"), parent=self)
            return None
        if not rec:
            messagebox.showwarning(T("تنبيه"), T("السجل المحدد غير موجود."), parent=self)
        return rec

    @staticmethod
    def _date_header(value, with_time: bool = False) -> str:
        """تاريخ رأس العمود (يوم/شهر/سنة، مع الوقت عند الحاجة للتمييز)."""
        try:
            dt = datetime.strptime(str(value or ""), "%Y-%m-%d %H:%M:%S")
            return dt.strftime("%d/%m/%Y %H:%M" if with_time else "%d/%m/%Y")
        except Exception:
            return str(value or "")

    def _current_entry_values(self, template: str):
        """قيم النتائج المكتوبة الآن في صفحة تسجيل النتائج لنفس المريض والقالب.

        تُعرض كعمود إضافي «الحالية (غير محفوظة)» بجانب السجلات المحفوظة لتسهيل المقارنة
        قبل الحفظ. ترجع (القيم، المراجع، ترتيب الأسماء) أو None إذا لا يوجد ما يُعرض.
        """
        app = self._main_app()
        try:
            current_no = normalize_digits(str(app.patient_no_entry.get() or "").strip()).casefold()
            target_no = normalize_digits(str(self.patient_no or "").strip()).casefold()
        except Exception:
            return None
        if not current_no or current_no != target_no:
            return None
        try:
            current_key = record_group_key(getattr(app, "current_template_name", "") or "")
            target_key = record_group_key(template)
        except Exception:
            current_key = target_key = ""
        if not current_key or current_key != target_key:
            return None

        values, refs, order = {}, {}, []
        for item in list(getattr(app, "test_items", []) or []):
            try:
                name = str(item["name_entry"].get() or "").strip()
                value = str(item["result_entry"].get() or "").strip()
            except Exception:
                continue
            if not name:
                continue
            if name not in order:
                order.append(name)
            try:
                ref = str(item["ref_entry"].get() or "").strip()
            except Exception:
                ref = ""
            if ref and name not in refs:
                refs[name] = ref
            if value:
                try:
                    value = limit_decimals(format_value(value, name, keep=True))
                except Exception:
                    pass
            if value and not is_zero_value(value):
                values[name] = value
        if not values:
            return None
        return values, refs, order

    def _show_selected_rows(self):
        """مقارنة زمنية لكل قالب على حدة: التحاليل صفوف، والتواريخ أعمدة في الأعلى (الأحدث أولًا)."""
        try:
            self.compare_canvas.delete("all")
        except Exception:
            pass
        report_id = self._selected_id()
        if report_id is None:
            return
        try:
            rec = self.db.get_report(report_id)
        except Exception:
            return
        if not rec:
            return

        template = (rec.get("template") or "").strip()
        template_key = record_group_key(template)
        # كل سجلات المريض من نفس الوحدة/المجموعة فقط (عدم خلط الوحدات المختلفة)
        group = [
            r for r in self._all_records
            if record_group_key(r.get("template") or "") == template_key
        ] or [rec]
        # قراءة صفوف التحاليل كاملة لكل سجل في المجموعة (نتائج البحث لا تتضمنها).
        # نستخدم كاشًا داخل النافذة + قراءة دفعة واحدة بدل رحلة شبكة لكل سجل عند كل تحديد.
        rid = int(rec.get("id") or 0)
        if rid:
            self._full_cache[rid] = rec
        missing = []
        for r in group:
            try:
                rid = int(r.get("id") or 0)
            except (TypeError, ValueError):
                continue
            if rid and rid not in self._full_cache:
                missing.append(rid)
        if missing:
            try:
                self._full_cache.update(self.db.get_reports(missing))
            except Exception:
                pass
        full_group = []
        for r in group:
            try:
                rid = int(r.get("id") or 0)
            except (TypeError, ValueError):
                continue
            full = self._full_cache.get(rid)
            if full:
                full_group.append(full)
        group = full_group or [rec]
        group.sort(
            key=lambda r: (str(r.get("created_at") or ""), int(r.get("id") or 0)),
            reverse=True,
        )

        # أسماء التحاليل المستخدمة في هذا القالب (من الأحدث إلى الأقدم)
        names = []
        for r in group:
            for row in r.get("rows") or []:
                if not row:
                    continue
                name = str(row[0] or "").strip()
                if name and name not in names:
                    names.append(name)

        # قيم كل سجل مجمّعة بالاسم + المدى المرجعي المعروض لكل تحليل
        ref_by_name = {}
        value_maps = []
        for r in group:
            values_by_name = {}
            for row in r.get("rows") or []:
                if not row:
                    continue
                name = str(row[0] or "").strip()
                if not name:
                    continue
                if name not in ref_by_name:
                    ref_by_name[name] = row[2] if len(row) > 2 else ""
                value = row[1] if len(row) > 1 else ""
                current = values_by_name.get(name)
                if current is None or (not str(current).strip() and str(value).strip()):
                    values_by_name[name] = value
            value_maps.append(values_by_name)

        # رؤوس الأعمدة: التحليل ثم تاريخ كل سجل (الأحدث أولًا)
        base_labels = [self._date_header(r.get("created_at")) for r in group]
        label_counts = {}
        for label in base_labels:
            label_counts[label] = label_counts.get(label, 0) + 1
        date_labels = [
            self._date_header(r.get("created_at"), with_time=True)
            if label_counts.get(label, 0) > 1 else label
            for r, label in zip(group, base_labels)
        ]

        # إضافة عمود «الحالية (غير محفوظة)» إن كانت هناك نتائج مكتوبة الآن لنفس المريض والقالب
        current = self._current_entry_values(template)
        if current:
            cur_values, cur_refs, cur_order = current
            for name in cur_order:
                if name not in names:
                    names.append(name)
            for name, ref in cur_refs.items():
                ref_by_name.setdefault(name, ref)
            value_maps.insert(0, cur_values)
            date_labels.insert(0, T("الحالية (غير محفوظة)"))

        self._draw_compare_table(names, value_maps, date_labels, ref_by_name)

        try:
            self.detail_title.configure(
                text=T(f"مقارنة نتائج الوحدة: {record_display_label(template) or '-'} (الأحدث أولًا)")
            )
        except Exception:
            pass

    # ---------- رسم جدول المقارنة (خطوط ثابتة بين الأيام) ----------
    COMPARE_TEST_W = 230
    COMPARE_DATE_W = 150
    COMPARE_ROW_H = 28
    COMPARE_HEADER_H = 34

    @staticmethod
    def _fit_text(value, max_width: float, font) -> str:
        text = str(value or "")
        if not text:
            return ""
        try:
            if font is None or font.measure(text) <= max_width:
                return text
            ell = "…"
            while text and font.measure(text + ell) > max_width:
                text = text[:-1]
            return text + ell
        except Exception:
            return text[: max(1, int(max_width) // 7)]

    @staticmethod
    def _numeric_value(value):
        try:
            return float(str(value).replace(",", ".").strip())
        except (TypeError, ValueError):
            return None

    @classmethod
    def _ref_bounds(cls, ref):
        """يرجع (الأدنى، الأعلى) للمدى المرجعي إن كان رقميًا."""
        text = str(ref or "").strip()
        if not text:
            return None
        parts = split_ref(text)
        if parts:
            try:
                return float(parts[0]), float(parts[1])
            except (TypeError, ValueError):
                return None
        m = re.match(r"(?i)^up\s*to\s*([\d.]+)$", text)
        if m:
            try:
                return None, float(m.group(1))
            except ValueError:
                return None
        return None

    @classmethod
    def _high_cell_colors(cls, value, ref):
        """تلوين القيمة بثلاث حالات: أقل من الرفرنس، أعلى منه، أو أعلى جدًا."""
        v = cls._numeric_value(value)
        bounds = cls._ref_bounds(ref)
        if v is None or bounds is None:
            return None, "#E6E6E6"
        lo, hi = bounds
        # أقل من الحد الأدنى للمدى المرجعي
        if lo is not None and v < lo:
            return RESULT_LOW_BG, RESULT_LOW_FG
        # داخل المدى أو بلا حد أعلى
        if hi is None or v <= hi:
            return None, "#E6E6E6"
        if lo is None:
            span = max(abs(hi) * 0.25, 1.0)
        else:
            span = hi - lo
            if span <= 0:
                span = max(abs(hi) * 0.1, 1.0)
        ratio = (v - hi) / span
        # تجاوز كبير لدرجة «أعلى جدًا»
        if ratio > RESULT_VERY_HIGH_RATIO:
            return RESULT_VERY_HIGH_BG, RESULT_VERY_HIGH_FG
        return RESULT_HIGH_BG, RESULT_HIGH_FG

    def _draw_compare_header(self, date_labels, total_w):
        """رأس ثابت (لا يتحرك مع التمرير الرأسي) يحتوي أسماء التحاليل والتواريخ."""
        cv = self.compare_header_canvas
        cv.delete("all")
        header_h = self.COMPARE_HEADER_H
        cv.configure(scrollregion=(0, 0, total_w + 2, header_h))
        cv.create_rectangle(0, 0, total_w, header_h, fill="#1F4E78", outline="")
        cv.create_text(
            10, header_h / 2, text=T("التحليل"), anchor="w", fill="#FFFFFF",
            font=("Tahoma", 10, "bold"),
        )
        for i, label in enumerate(date_labels):
            x0 = self.COMPARE_TEST_W + i * self.COMPARE_DATE_W
            cv.create_text(
                x0 + self.COMPARE_DATE_W / 2, header_h / 2, text=label,
                fill="#FFFFFF", font=("Tahoma", 10, "bold"),
            )
        line_color = "#6B7280"
        for i in range(len(date_labels) + 1):
            x = self.COMPARE_TEST_W + i * self.COMPARE_DATE_W
            cv.create_line(x, 0, x, header_h, fill=line_color)
        cv.create_line(self.COMPARE_TEST_W, 0, self.COMPARE_TEST_W, header_h,
                       fill="#1F4E78", width=2)
        cv.create_rectangle(0, 0, total_w, header_h, outline="#1F4E78")
        cv.xview_moveto(0)

    def _draw_compare_table(self, names, value_maps, date_labels, ref_by_name=None):
        """رسم الصفوف فقط في Canvas متحرك، مع تثبيت رأس الأعمدة في الأعلى."""
        ref_by_name = ref_by_name or {}
        cv = self.compare_canvas
        cv.delete("all")
        test_w = self.COMPARE_TEST_W
        date_w = self.COMPARE_DATE_W
        row_h = self.COMPARE_ROW_H
        days = len(date_labels)
        total_w = test_w + date_w * days
        rows = names or []
        total_h = row_h * max(1, len(rows))
        try:
            cell_font = tkfont.Font(family="Tahoma", size=10)
            head_font = tkfont.Font(family="Tahoma", size=10, weight="bold")
        except Exception:
            cell_font = head_font = None
        cv.configure(scrollregion=(0, 0, total_w + 2, total_h + 2))
        self._draw_compare_header(date_labels, total_w)

        if rows:
            for r, name in enumerate(rows):
                y0 = r * row_h
                if r % 2 == 1:
                    cv.create_rectangle(0, y0, total_w, y0 + row_h, fill="#313131", outline="")
                shown = self._fit_text(name, test_w - 14, cell_font or head_font)
                cv.create_text(
                    10, y0 + row_h / 2, text=shown, anchor="w", fill="#E6E6E6",
                    font=("Tahoma", 10),
                )
                for i in range(days):
                    raw_value = value_maps[i].get(name, "")
                    value = self._fit_text(raw_value, date_w - 10, cell_font)
                    x0 = test_w + i * date_w
                    bg, fg = self._high_cell_colors(raw_value, ref_by_name.get(name, ""))
                    if bg:
                        cv.create_rectangle(
                            x0, y0, x0 + date_w, y0 + row_h, fill=bg, outline=""
                        )
                    cv.create_text(
                        x0 + date_w / 2, y0 + row_h / 2, text=value, fill=fg,
                        font=("Tahoma", 10),
                    )
        else:
            cv.create_text(
                total_w / 2, row_h / 2, text=T("لا توجد نتائج"),
                fill="#9AA0A6", font=("Tahoma", 10),
            )

        # خطوط فاصلة واضحة بين كل يوم وبين الصفوف
        line_color = "#6B7280"
        border_color = "#1F4E78"
        for i in range(days + 1):
            x = test_w + i * date_w
            cv.create_line(x, 0, x, total_h, fill=line_color)
        for r in range(len(rows) + 1):
            y = r * row_h
            cv.create_line(0, y, total_w, y, fill=line_color)
        cv.create_line(test_w, 0, test_w, total_h, fill=border_color, width=2)
        cv.create_rectangle(0, 0, total_w, total_h, outline=border_color)
        cv.xview_moveto(0)
        cv.yview_moveto(0)
        self.compare_header_canvas.xview_moveto(0)

    def _compare_xview(self, *args):
        """تمرير أفقي متزامن بين رأس الجدول وصفوفه."""
        try:
            self.compare_canvas.xview(*args)
            self.compare_header_canvas.xview(*args)
        except Exception:
            pass

    def _on_compare_wheel(self, event):
        try:
            step = -1 if event.delta > 0 else 1
            self.compare_canvas.yview_scroll(step, "units")
        except Exception:
            pass
        return "break"

    def _on_window_wheel(self, event):
        """تمرير جدول النتائج بالعجلة فوق أي جزء من النافذة، مع ترك قائمة السجلات اليسرى تعمل طبيعيًا."""
        try:
            widget_path = str(event.widget)
            tree_path = str(self.tree)
            if widget_path == tree_path or widget_path.startswith(tree_path + "."):
                return None
        except Exception:
            pass
        return self._on_compare_wheel(event)

    def preview_selected(self):
        rec = self._selected_record()
        if not rec or not rec.get("rows"):
            if rec:
                messagebox.showwarning(T("تنبيه"), T("هذا السجل لا يحتوي على نتائج لعرضها."), parent=self)
            return
        app = self._main_app()
        try:
            path = app._ensure_db_preview_path()
            build_reports_pdf(path, [rec], "result", app.current_template_name)
            old = self._preview_win
            if old is not None and old.winfo_exists():
                old.on_close()

            def _log_after_print():
                self.db.log_print(
                    [(rec["id"], rec["patient"].get("patient_name", ""))],
                    operator=(app.current_user or {}).get("username", ""),
                    print_type="result",
                )
                try:
                    plog = getattr(self.parent, "_print_log_win", None)
                    if plog is not None and plog.winfo_exists():
                        plog.refresh()
                except Exception:
                    pass
                self._log(f"تمت طباعة سجل المريض: {rec['patient'].get('patient_name', '')}")

            self._preview_win = PDFPreviewWindow(
                self, path, self._log, on_print_success=_log_after_print
            )
        except Exception as exc:
            messagebox.showerror(T("خطأ"), T(f"تعذر إنشاء معاينة السجل:\n{exc}"), parent=self)

    def edit_selected(self):
        app = self._main_app()
        user = getattr(app, "current_user", None)
        if not user:
            if messagebox.askyesno(
                T("تسجيل الدخول"),
                T("يجب تسجيل الدخول أولاً لتعديل النتائج وتوثيق التعديل.\nهل تريد فتح نافذة تسجيل الدخول الآن؟"),
                parent=self,
            ):
                app.open_login()
            return
        rec = self._selected_record()
        if not rec:
            return
        try:
            app.load_report_for_edit(rec)
            app.deiconify()
            app.lift()
            app.focus_force()
        except Exception as exc:
            messagebox.showerror(T("خطأ"), T(f"تعذر فتح السجل للتعديل:\n{exc}"), parent=self)
            return
        self.on_close()

    def on_close(self):
        if self._auto_refresh_job is not None:
            try:
                self.after_cancel(self._auto_refresh_job)
            except Exception:
                pass
            self._auto_refresh_job = None
        try:
            if getattr(self.parent, "_patient_win", None) is self:
                self.parent._patient_win = None
        except Exception:
            pass
        self.destroy()


# ============================================================
# صفحة سجل البيانات المحفوظة
# ============================================================
class ResultsLogPage(ctk.CTkFrame):
    """صفحة سجل البيانات المحفوظة داخل صفحة تسجيل النتائج: بحث ونطاق تاريخ وترتيب."""

    def __init__(self, master, parent, db):
        super().__init__(master, fg_color="transparent")
        self.parent = parent
        self.db = db
        self._records: dict = {}
        self._checked: set[str] = set()
        self._print_log_win = None
        self._audit_log_win = None
        self._patient_win = None
        self._auto_refresh_job = None
        # أثناء إعادة بناء الجدول نُعطّل مزامنة الاختيار (كانت تسبب بطئًا تربيعيًا)
        self._rebuilding = False
        self._build_ui()
        # العرض الافتراضي: نتائج اليوم فقط لتسريع الفتح عند وجود سجلات كثيرة
        today = datetime.now().strftime("%d/%m/%Y")
        self.date_from_var.set(today)
        self.date_to_var.set(today)
        self._last_db_mtime = None
        # التحميل يتم عند فتح التبويب (من _on_main_tab_changed) لتجنب قراءة الشبكة مرتين
        self._schedule_auto_refresh()

    # ---------- تحديث تلقائي ----------
    AUTO_REFRESH_MS = 5 * 60 * 1000

    def _schedule_auto_refresh(self):
        """تحديث تلقائي لقاعدة البيانات كل خمس دقائق مع الحفاظ على التحديد الحالي."""
        try:
            self._auto_refresh_job = self.after(self.AUTO_REFRESH_MS, self._auto_refresh)
        except Exception:
            self._auto_refresh_job = None

    def _db_mtime(self):
        """وقت آخر تعديل لملف القاعدة (None إذا تعذّرت قراءته)."""
        try:
            return os.path.getmtime(self.db.db_path)
        except Exception:
            return None

    def _auto_refresh(self):
        self._auto_refresh_job = None
        try:
            # لا نُحدّث صفحة مخفية/غير ظاهرة، ولا نعيد البناء إن لم تتغير القاعدة
            if not self.winfo_viewable() or self.winfo_toplevel().state() == "iconic":
                self._schedule_auto_refresh()
                return
            mtime = self._db_mtime()
            if mtime is not None and mtime == self._last_db_mtime and self._records:
                self._schedule_auto_refresh()
                return
            selected = set(self.tree.selection())
            self.refresh()
            keep = tuple(iid for iid in selected if str(iid).isdigit() and self.tree.exists(iid))
            if keep:
                self.tree.selection_set(keep)
                self._sync_checks_to_selection()
        except Exception:
            pass
        self._schedule_auto_refresh()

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
        self.date_from_entry = ctk.CTkEntry(
            date_row, textvariable=self.date_from_var, width=130, font=F(12),
            placeholder_text="DD/MM/YYYY",
        )
        self.date_from_entry.pack(side="left", padx=(2, 4))
        self.date_from_entry.bind("<Return>", lambda _e: self.refresh())
        ctk.CTkLabel(date_row, text=T("إلى تاريخ:"), font=F(12, True)).pack(side="left", padx=(12, 4))
        self.date_prev_btn = ctk.CTkButton(
            date_row, text="◀", width=30, height=28, font=F(11, True),
            fg_color="#1F4E78", hover_color="#153754", corner_radius=6,
            command=lambda: self._shift_filter_dates(-1),
        )
        self.date_prev_btn.pack(side="left", padx=(4, 2))
        self.date_to_var = tk.StringVar()
        self.date_to_entry = ctk.CTkEntry(
            date_row, textvariable=self.date_to_var, width=130, font=F(12),
            placeholder_text="DD/MM/YYYY",
        )
        self.date_to_entry.pack(side="left", padx=(2, 4))
        self.date_to_entry.bind("<Return>", lambda _e: self.refresh())
        self.date_next_btn = ctk.CTkButton(
            date_row, text="▶", width=30, height=28, font=F(11, True),
            fg_color="#1F4E78", hover_color="#153754", corner_radius=6,
            command=lambda: self._shift_filter_dates(1),
        )
        self.date_next_btn.pack(side="left", padx=(2, 8))
        ctk.CTkButton(date_row, text=T("الكل"), width=64, font=F(12), fg_color="#5A6268",
                      hover_color="#43494F", command=self._set_all_dates).pack(side="left", padx=(8, 4))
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
                                    placeholder_text=T("اسم المريض أو رقم المريض"))
        search_entry.pack(side="left", padx=4)
        search_entry.bind("<Return>", lambda _e: self.refresh())

        ctk.CTkLabel(filter_row, text=T("عرض حسب الوحدة:"), font=F(12, True)).pack(side="left", padx=(16, 4))
        self.template_var = tk.StringVar(value=TEMPLATE_FILTER_ALL)
        self.template_combo = ctk.CTkComboBox(
            filter_row, values=self._template_filter_values(), variable=self.template_var,
            width=180, font=F(12), dropdown_font=F(12),
            command=lambda _v: self.refresh(),
        )
        self.template_combo.pack(side="left", padx=4)

        ctk.CTkLabel(filter_row, text=T("عرض النتائج:"), font=F(12, True)).pack(side="left", padx=(16, 4))
        self.status_var = tk.StringVar(value=RESULTS_STATUS_ALL)
        ctk.CTkComboBox(
            filter_row,
            values=[RESULTS_STATUS_ALL, RESULTS_STATUS_SAVED, RESULTS_STATUS_PRINTED,
                    RESULTS_STATUS_UNPRINTED, RESULTS_STATUS_UNREGISTERED],
            variable=self.status_var, width=160, font=F(12), dropdown_font=F(12),
            command=lambda _v: self.refresh(),
        ).pack(side="left", padx=4)

        ctk.CTkLabel(filter_row, text=T("ترتيب حسب:"), font=F(12, True)).pack(side="left", padx=(16, 4))
        self.order_var = tk.StringVar(value=DEFAULT_ORDER_LABEL)
        ctk.CTkComboBox(filter_row, values=list(ORDER_OPTIONS.keys()), variable=self.order_var,
                        width=155, font=F(12), dropdown_font=F(12),
                        command=lambda _v: self.refresh()).pack(side="left", padx=4)

        ctk.CTkLabel(filter_row, text=T("نوع الطباعة:"), font=F(12, True)).pack(side="left", padx=(16, 4))
        self.print_type_var = tk.StringVar(value=PRINT_TYPE_NAMES["result"])
        ctk.CTkComboBox(filter_row, values=list(PRINT_TYPE_NAMES.values()),
                        variable=self.print_type_var, width=160, font=F(12),
                        dropdown_font=F(12)).pack(side="left", padx=4)

        # أزرار الإجراءات الجماعية
        action_row = ctk.CTkFrame(top, fg_color="transparent")
        action_row.pack(fill="x", pady=(4, 2))
        ctk.CTkButton(action_row, text=T("تحديث"), width=80, font=F(12, True),
                      command=self._refresh_and_clear_search).pack(side="left", padx=(10, 4))
        self.delete_btn = ctk.CTkButton(
            action_row, text=T("حذف المحدد (0)"), width=130, font=F(12, True),
            fg_color="#8B2635", hover_color="#641B26", command=self.delete_selected,
        )
        self.delete_btn.pack(side="left", padx=4)
        self.print_btn = ctk.CTkButton(
            action_row, text=T("طباعة المحدد (0)"), width=140, font=F(12, True),
            fg_color="#126E21", hover_color="#641B26",
            command=lambda: self.open_selected(print_now=True),
        )
        self.print_btn.pack(side="left", padx=4)
        self.select_all_btn = ctk.CTkButton(
            action_row, text=T("تحديد الكل"), width=110, font=F(12), fg_color="#1F4E78",
            hover_color="#153754", command=self.select_all,
        )
        self.select_all_btn.pack(side="left", padx=4)
        self.edit_data_btn = ctk.CTkButton(
            action_row, text=T("تعديل البيانات"), width=120, font=F(12, True),
            fg_color="#1F6F78", hover_color="#15525B", command=self.edit_patient_data,
        )
        self.edit_data_btn.pack(side="left", padx=4)
        self.edit_btn = ctk.CTkButton(
            action_row, text=T("تعديل النتيجة"), width=115, font=F(12, True),
            fg_color="#232889", hover_color="#153754", command=self.edit_selected,
        )
        self.edit_btn.pack(side="left", padx=4)
        ctk.CTkButton(action_row, text=T("سجل المريض"), width=110, font=F(12), fg_color="#1E6F2E",
                      hover_color="#279068", command=self.open_patient_record).pack(side="left", padx=4)
        ctk.CTkButton(action_row, text=T("سجل التدقيق"), width=110, font=F(12), fg_color="#5A6268",
                      hover_color="#43494F", command=self.open_audit_log).pack(side="left", padx=4)
        ctk.CTkButton(action_row, text=T("سجل الطباعة"), width=110, font=F(12), fg_color="#5A6268",
                      hover_color="#43494F", command=self.open_print_log).pack(side="left", padx=4)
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

        columns = ("check", "id", "status", "name", "national_id", "template", "patient_no",
                   "lab_no", "lab_manager", "created", "operator", "tests")
        headers = {
            "check": "✓",
            "id": "#",
            "status": T("الحالة"),
            "name": T("اسم المريض"),
            "national_id": T("الرقم القومي"),
            "template": T("الوحدة"),
            "patient_no": T("رقم المريض"),
            "lab_no": T("رقم المعمل"),
            "lab_manager": T("مدير المعمل"),
            "created": T("تاريخ الحفظ"),
            "operator": T("الحساب"),
            "tests": T("عدد التحاليل"),
        }
        widths = {
            "check": 40, "id": 50, "status": 110, "name": 190, "national_id": 130,
            "template": 190, "patient_no": 100, "lab_no": 100, "lab_manager": 130,
            "created": 135, "operator": 130, "tests": 90,
        }
        self.tree = ttk.Treeview(table_frame, columns=columns, show="headings",
                                 style="Lab.Treeview", selectmode="extended")
        for col in columns:
            self.tree.heading(col, text=headers[col], anchor="center")
            self.tree.column(col, width=widths[col], anchor="w" if col == "name" else "center")

        # ألوان حالة السجل: بني = محفوظة بزر الحفظ (غير مطبوعة)، أحمر فاتح = مسجلة
        # (تلقائيًا أو بمفتاح F10)، بنفسجي = مطبوعة، بلا لون = طلب بلا نتائج
        self.tree.tag_configure("entered", background=RESULTS_ENTERED_BG, foreground=RESULTS_ENTERED_FG)
        self.tree.tag_configure("saved", background=RESULTS_SAVED_BG, foreground=RESULTS_SAVED_FG)
        self.tree.tag_configure("printed", background=RESULTS_PRINTED_BG, foreground=RESULTS_PRINTED_FG)
        self.tree.tag_configure("order", background=RESULTS_ORDER_BG, foreground=RESULTS_ORDER_FG)
        self.tree.tag_configure("separator", background=RESULTS_SEPARATOR_BG, foreground=RESULTS_SEPARATOR_FG)

        table_frame.grid_rowconfigure(0, weight=1)
        table_frame.grid_columnconfigure(0, weight=1)
        self.tree.grid(row=0, column=0, sticky="nsew")

        vsb = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        vsb.grid(row=0, column=1, sticky="ns")
        hsb = ttk.Scrollbar(table_frame, orient="horizontal", command=self.tree.xview)
        hsb.grid(row=1, column=0, sticky="ew")
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self.tree.bind("<Double-1>", self._on_tree_double_click)
        self.tree.bind("<<TreeviewSelect>>", self._sync_checks_to_selection)
        self.tree.bind("<Button-1>", self._on_tree_click, add="+")

        # ---------- الأزرار السفلية ----------
        bottom = ctk.CTkFrame(self, fg_color="transparent")
        bottom.pack(fill="x", padx=14, pady=(4, 12))

        ctk.CTkButton(bottom, text=T("رجوع لتسجيل النتائج"), width=130, fg_color="#5A6268",
                      hover_color="#43494F", font=F(12), command=self.on_close).pack(side="right", padx=5)
        ctk.CTkButton(bottom, text=T("عرض التقرير"), width=120, fg_color="#1E6F50",
                      hover_color="#15523B", font=F(12, True),
                      command=self.open_selected).pack(side="right", padx=5)
        # مفتاح ألوان حالة السجلات
        ctk.CTkLabel(bottom, text=T("■ غير مطبوع"), text_color=RESULTS_ENTERED_LEGEND,
                     font=F(11, True)).pack(side="left", padx=(10, 4))
        ctk.CTkLabel(bottom, text=T("■ مسجلة"), text_color=RESULTS_SAVED_LEGEND,
                     font=F(11, True)).pack(side="left", padx=4)
        ctk.CTkLabel(bottom, text=T("■ مطبوع"), text_color=RESULTS_PRINTED_LEGEND,
                     font=F(11, True)).pack(side="left", padx=4)
        ctk.CTkLabel(bottom, text=T("■ طلب بلا نتائج (نقرتان لفتحه)"), text_color="#9AA0A6",
                     font=F(11)).pack(side="left", padx=4)

    # ---------- البحث ----------
    def _set_today(self):
        today = datetime.now().strftime("%d/%m/%Y")
        self.date_from_var.set(today)
        self.date_to_var.set(today)
        self.refresh()

    @staticmethod
    def _shift_date_text(value: str, days: int):
        norm = normalize_date_input(value)
        if not norm:
            return ""
        try:
            day = datetime.strptime(norm, "%Y-%m-%d").date()
        except Exception:
            return ""
        return (day + timedelta(days=days)).strftime("%d/%m/%Y")

    def _shift_filter_dates(self, days: int):
        """تحريك تاريخ «إلى تاريخ» يومًا؛ وإذا كان مساويًا لـ«من تاريخ» يتحرك معه الاثنان."""
        raw_to = self.date_to_var.get().strip()
        norm_to = normalize_date_input(raw_to)
        if raw_to and not norm_to:
            messagebox.showwarning(
                T("تنبيه"), T("صيغة التاريخ يجب أن تكون DD/MM/YYYY"), parent=self
            )
            return
        norm_from = normalize_date_input(self.date_from_var.get().strip())
        same_day = bool(norm_to and norm_from and norm_to == norm_from)
        if not norm_to:
            target = (datetime.now().date() + timedelta(days=days)).strftime("%d/%m/%Y")
            self.date_to_var.set(target)
        else:
            new_to = self._shift_date_text(raw_to, days)
            self.date_to_var.set(new_to)
            if same_day:
                self.date_from_var.set(new_to)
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

    def _refresh_and_clear_search(self):
        """تحديث السجل مع مسح نص البحث."""
        self.query_var.set("")
        self.refresh()

    def _reset_search(self):
        self.query_var.set("")
        self.date_from_var.set("")
        self.date_to_var.set("")
        self.order_var.set(DEFAULT_ORDER_LABEL)
        self.template_var.set(TEMPLATE_FILTER_ALL)
        try:
            self.status_var.set(RESULTS_STATUS_ALL)
        except Exception:
            pass
        self.refresh()

    def _template_filter_values(self):
        """قيمة «كل الوحدات» + وحدات كتالوج التحاليل."""
        return [TEMPLATE_FILTER_ALL] + list(UNIT_NAMES)

    def refresh(self):
        try:
            if not self.winfo_exists():
                return
        except Exception:
            return
        date_from = normalize_date_input(self.date_from_var.get())
        date_to = normalize_date_input(self.date_to_var.get())
        for raw, norm in ((self.date_from_var.get(), date_from), (self.date_to_var.get(), date_to)):
            if raw.strip() and not norm:
                messagebox.showwarning(T("تنبيه"), T("صيغة التاريخ يجب أن تكون DD/MM/YYYY"), parent=self)
                return
        # تحديث خيارات القالب مع الإبقاء على الاختيار الحالي إن وُجد
        template_filter = (self.template_var.get() or "").strip()
        try:
            options = self._template_filter_values()
            if list(self.template_combo.cget("values")) != options:
                self.template_combo.configure(values=options)
            if template_filter not in options:
                template_filter = TEMPLATE_FILTER_ALL
                self.template_var.set(TEMPLATE_FILTER_ALL)
        except Exception:
            pass
        try:
            records = self.db.search(
                query=self.query_var.get(), date_from=date_from, date_to=date_to,
                order=ORDER_OPTIONS.get(self.order_var.get(), "newest"),
            )
        except Exception as exc:
            messagebox.showerror(T("خطأ"), T(f"تعذر قراءة سجل النتائج:\n{exc}"), parent=self)
            return

        try:
            printed_ids = self.db.printed_report_ids()
        except Exception:
            printed_ids = set()
        try:
            saved_ids = self.db.saved_report_ids()
        except Exception:
            saved_ids = set()

        if template_filter and template_filter != TEMPLATE_FILTER_ALL:
            records = [
                rec for rec in records
                if record_unit(rec.get("template")) == template_filter
            ]

        # فلتر حالة النتائج: مسجلة / مطبوعة / غير مطبوعة / بلا نتائج (غير مسجلة) / الكل
        status_filter = ""
        try:
            status_filter = (self.status_var.get() or "").strip()
        except Exception:
            status_filter = RESULTS_STATUS_ALL

        def _status_kind(rec):
            try:
                rid = int(rec["id"])
            except Exception:
                rid = 0
            has_results = bool(rec.get("has_results"))
            if rid in printed_ids:
                return "printed"
            if has_results and rid in saved_ids:
                return "saved"
            return "unprinted" if has_results else "unregistered"

        if status_filter == RESULTS_STATUS_SAVED:
            records = [rec for rec in records if _status_kind(rec) == "saved"]
        elif status_filter == RESULTS_STATUS_PRINTED:
            records = [rec for rec in records if _status_kind(rec) == "printed"]
        elif status_filter == RESULTS_STATUS_UNPRINTED:
            records = [rec for rec in records if _status_kind(rec) == "unprinted"]
        elif status_filter == RESULTS_STATUS_UNREGISTERED:
            records = [rec for rec in records if _status_kind(rec) == "unregistered"]

        # حذف كل الصفوف بأمر واحد، وتعطيل حدث التحديد أثناء البناء:
        # الحذف صفًا صفًا مع ربط <<TreeviewSelect>> كان يجعل التحديث O(N²).
        self._rebuilding = True
        try:
            children = self.tree.get_children()
            if children:
                self.tree.delete(*children)
            self._records.clear()
            self._checked.clear()
            last_patient_key = None
            separator_seq = 0
            for rec in records:
                iid = str(rec["id"])
                # خط عرضي فاصل عند تغيّر المريض لتسهيل تمييز سجلات كل مريض
                try:
                    patient_key = (
                        str(rec.get("patient_no") or "").strip().casefold()
                        or str(rec.get("lab_no") or "").strip().casefold()
                        or str(rec.get("patient_name") or "").strip().casefold()
                        or iid
                    )
                except Exception:
                    patient_key = iid
                if last_patient_key is not None and patient_key != last_patient_key:
                    separator_seq += 1
                    self.tree.insert(
                        "", "end", iid=f"sep{separator_seq}", tags=("separator",),
                        values=(
                            "", "────", "─" * 20, "─" * 40, "─" * 26, "─" * 40,
                            "─" * 22, "─" * 22, "─" * 26, "─" * 26,
                            "─" * 26, "─" * 16,
                        ),
                    )
                last_patient_key = patient_key
                self._records[iid] = rec
                try:
                    report_id = int(rec["id"])
                except Exception:
                    report_id = 0
                # الطباعة لها الأولوية، ثم المسجلة تلقائيًا، ثم المسجلة يدويًا، ثم طلبات بلا نتائج
                if report_id in printed_ids:
                    tags = ("printed",)
                    status_text = T("مطبوع")
                elif rec.get("has_results") and report_id in saved_ids:
                    tags = ("saved",)
                    status_text = T("مسجلة")
                elif rec.get("has_results"):
                    tags = ("entered",)
                    status_text = T("غير مطبوع")
                else:
                    tags = ("order",)
                    status_text = T("بلا نتائج")
                self.tree.insert("", "end", iid=iid, tags=tags, values=(
                    "☐",
                    rec["id"],
                    status_text,
                    rec["patient_name"] or "-",
                    rec["national_id"] or "-",
                    record_unit(rec["template"]) or "-",
                    rec["patient_no"] or "-",
                    rec["lab_no"] or "-",
                    rec["lab_manager"] or "-",
                    display_datetime(rec["created_at"]),
                    rec["operator_name"] or "-",
                    rec["tests_count"],
                ))
        finally:
            self._rebuilding = False
        self.count_lbl.configure(text=T(f"عدد السجلات: {len(records)}"))
        self._sync_checks_to_selection()
        self._last_db_mtime = self._db_mtime()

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
        count = len(self._selected_ids())
        self.delete_btn.configure(
            text=T(f"حذف المحدد ({count})"),
            state="normal" if self._current_user() else "disabled",
        )
        self.print_btn.configure(text=T(f"طباعة المحدد ({count})"))
        # زر «تعديل البيانات» يعمل فقط عند تحديد سجل مريض واحد
        try:
            self.edit_data_btn.configure(state="normal" if count == 1 else "disabled")
        except Exception:
            pass
        try:
            children = [iid for iid in self.tree.get_children() if str(iid).isdigit()]
            all_checked = bool(children) and len(self._checked) >= len(children)
            self.select_all_btn.configure(text=T("إلغاء الكل") if all_checked else T("تحديد الكل"))
        except Exception:
            pass

    def _sync_checks_to_selection(self, _event=None):
        """مزامنة مربعات الاختيار مع السجلات المحددة (المظللة) في الجدول."""
        # أثناء إعادة بناء الجدول لا معنى للمزامنة، وتشغيلها لكل صف محذوف كان يجمّد النافذة
        if getattr(self, "_rebuilding", False):
            return
        try:
            selected = set(self.tree.selection())
        except Exception:
            selected = set()
        self._checked = {iid for iid in selected if str(iid).isdigit()}
        for iid in self.tree.get_children():
            if not str(iid).isdigit():
                continue
            try:
                values = list(self.tree.item(iid, "values"))
                if not values:
                    continue
                glyph = "☑" if iid in selected else "☐"
                if values[0] != glyph:
                    values[0] = glyph
                    self.tree.item(iid, values=values)
            except Exception:
                continue
        self._update_selection_buttons()

    def _on_tree_click(self, event):
        """نقر عمود الاختيار بجانب # يبدّل تحديد السجل ويُظلله."""
        try:
            if self.tree.identify_region(event.x, event.y) != "cell":
                return None
            iid = self.tree.identify_row(event.y)
            if not iid or not str(iid).isdigit():
                # صف فاصل بين المرضى: لا يُحدد ولا يُنقر
                return "break"
            if self.tree.identify_column(event.x) != "#1":
                return None
            self._toggle_check(iid)
            return "break"
        except Exception:
            return None

    def _on_tree_double_click(self, event):
        """نقرتان على السجل:
        - الطلبات بلا نتائج والنتائج المسجلة (تلقائيًا أو بـF10): صفحة تسجيل/تعديل التحاليل.
        - النتائج غير المطبوعة والمطبوعة: معاينة الطباعة."""
        try:
            if self.tree.identify_column(event.x) == "#1":
                return "break"
        except Exception:
            pass
        try:
            iid = self.tree.identify_row(event.y)
        except Exception:
            iid = ""
        if not iid or not str(iid).isdigit():
            return "break"
        rec = self._records.get(str(iid))
        if not rec:
            return "break"
        try:
            saved_ids = self.db.saved_report_ids()
        except Exception:
            saved_ids = set()
        try:
            report_id = int(iid)
        except Exception:
            report_id = 0
        # له نتائج وليس مسجلًا (غير مطبوع) أو مطبوع -> معاينة الطباعة
        if rec.get("has_results") and report_id not in saved_ids:
            try:
                record = self.db.get_reports([report_id]).get(report_id)
            except Exception:
                record = None
            if record:
                self.open_selected(records=[record])
            return "break"
        prompt = (
            T("يجب تسجيل الدخول لفتح السجل وتوثيق أي تعديل.\nهل تريد فتح نافذة تسجيل الدخول الآن؟")
            if rec.get("has_results")
            else T("يجب تسجيل الدخول لتسجيل بيانات المريض وتوثيق الحساب.\nهل تريد فتح نافذة تسجيل الدخول الآن؟")
        )
        if not self.parent._require_login(
            prompt, on_login=lambda: self._open_report_in_home(iid)
        ):
            return "break"
        self._open_report_in_home(iid)
        return "break"

    def _open_report_in_home(self, iid: str):
        """فتح السجل في صفحة تسجيل النتائج لمراجعته/تعديله ثم حفظه بنفس رقم السجل."""
        try:
            if not self.winfo_exists():
                return
            full = self.db.get_report(int(iid))
            if not full:
                return
            self.parent.load_report_for_edit(full)
            try:
                self.parent.deiconify()
                self.parent.lift()
                self.parent.focus_force()
            except Exception:
                pass
        except Exception as exc:
            try:
                messagebox.showerror(
                    T("خطأ"), T(f"تعذر فتح الطلب في صفحة تسجيل النتائج:\n{exc}"), parent=self
                )
            except Exception:
                pass

    def _set_check(self, iid: str, checked: bool):
        if not iid:
            return
        try:
            values = list(self.tree.item(iid, "values"))
        except Exception:
            return
        if not values:
            return
        if checked:
            self._checked.add(iid)
            self.tree.selection_add(iid)
        else:
            self._checked.discard(iid)
            self.tree.selection_remove(iid)
        values[0] = "☑" if checked else "☐"
        self.tree.item(iid, values=values)

    def _toggle_check(self, iid: str):
        self._set_check(iid, iid not in self._checked)
        self._update_selection_buttons()

    def select_all(self):
        children = [iid for iid in self.tree.get_children() if str(iid).isdigit()]
        if not children:
            return
        # إذا كان الكل محددًا بالفعل، فالضغط مرة أخرى يلغي التحديد
        if len(self._checked) < len(children):
            self.tree.selection_set(children)
        else:
            self.tree.selection_remove(*children)
        self._sync_checks_to_selection()

    def _selected_ids(self):
        source = self._checked if self._checked else set(self.tree.selection())
        ids = []
        for iid in self.tree.get_children():
            if iid in source and str(iid).isdigit():
                ids.append(int(iid))
        return ids

    def _selected_records(self):
        ids = self._selected_ids()
        if not ids:
            messagebox.showinfo(T("تنبيه"), T("اختر سجلًا واحدًا على الأقل من القائمة أولاً."), parent=self)
            return []
        try:
            found = self.db.get_reports(ids)
        except Exception as exc:
            messagebox.showerror(T("خطأ"), T(f"تعذر قراءة السجلات المحددة:\n{exc}"), parent=self)
            return []
        records = [found[report_id] for report_id in ids if report_id in found]
        if not records:
            messagebox.showwarning(T("تنبيه"), T("السجلات المحددة لا تحتوي على نتائج."), parent=self)
        return records

    def _one_selected_record(self, full: bool = False):
        ids = self._selected_ids()
        if len(ids) != 1:
            messagebox.showinfo(T("تنبيه"), T("اختر سجلًا واحدًا فقط من القائمة."), parent=self)
            return None
        try:
            rec = self.db.get_report(ids[0]) if full else self._records.get(str(ids[0]))
        except Exception as exc:
            messagebox.showerror(T("خطأ"), T(f"تعذر قراءة السجل:\n{exc}"), parent=self)
            return None
        if not rec:
            messagebox.showwarning(T("تنبيه"), T("السجل المحدد غير موجود أو لا يحتوي على نتائج."), parent=self)
        return rec

    def edit_selected(self):
        """فتح السجل المحدد في صفحة تسجيل البيانات لتعديله ثم حفظه بنفس رقم السجل."""
        user = self._current_user()
        if not user:
            if messagebox.askyesno(
                T("تسجيل الدخول"),
                T("يجب تسجيل الدخول أولاً لتعديل النتائج وتوثيق التعديل.\nهل تريد فتح نافذة تسجيل الدخول الآن؟"),
                parent=self,
            ):
                self.parent.open_login()
            return
        rec = self._one_selected_record(full=True)
        if not rec:
            return
        try:
            # حتى سجل الطلب بلا نتائج يُفتح في صفحة تسجيل النتائج مثل «تعديل النتيجة»
            self.parent.load_report_for_edit(rec)
        except Exception as exc:
            messagebox.showerror(T("خطأ"), T(f"تعذر فتح السجل للتعديل:\n{exc}"), parent=self)
            return
        try:
            self.parent.deiconify()
            self.parent.lift()
            self.parent.focus_force()
        except Exception:
            pass
        self.on_close()

    def edit_patient_data(self):
        """إرجاع طلب المريض المحدد إلى صفحة التسجيل (بيانات المريض + التحاليل المختارة)
        كما لو كان المستخدم في الخطوة بعد الحفظ وقبل التفريغ، لتعديل البيانات ثم الحفظ."""
        rec = self._one_selected_record(full=True)
        if not rec:
            return
        try:
            restored = self.parent.restore_registration_from_record(rec)
        except Exception as exc:
            messagebox.showerror(
                T("خطأ"), T(f"تعذر فتح بيانات المريض في صفحة التسجيل:\n{exc}"), parent=self
            )
            return
        if not restored:
            return
        try:
            self.parent.deiconify()
            self.parent.lift()
            self.parent.focus_force()
        except Exception:
            pass

    def open_patient_record(self):
        """عرض جميع النتائج السابقة للمريض المحدد حسب رقم المريض بغض النظر عن التاريخ."""
        rec = self._one_selected_record()
        if not rec:
            return
        patient_no = str(rec.get("patient_no") or "").strip()
        if not patient_no:
            messagebox.showwarning(
                T("سجل المريض"),
                T("السجل المحدد لا يحتوي على رقم مريض. أدخل رقم المريض أولًا لحفظ السجل."),
                parent=self,
            )
            return
        try:
            if self._patient_win is not None and self._patient_win.winfo_exists():
                self._patient_win.load_patient(patient_no)
                self._patient_win.lift()
                return
        except Exception:
            pass
        self._patient_win = PatientHistoryWindow(self, self.db, patient_no)

    def _print_type_key(self) -> str:
        return PRINT_TYPE_LABELS.get(self.print_type_var.get(), "result")

    def open_selected(self, print_now: bool = False, records=None):
        if records is None:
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
            # تحديث الألوان: السجلات المطبوعة تصبح زرقاء
            try:
                self.after(250, self.refresh)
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
        local_dir = os.path.join(BASE_DIR, "backups")
        try:
            try:
                path = self.db.create_backup(backup_dir=local_dir)
            except Exception:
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
        """العودة إلى صفحة تسجيل النتائج مع إبقاء صفحة سجل البيانات جاهزة."""
        try:
            self.parent.show_home_page()
        except Exception:
            pass


# ============================================================
# التطبيق الرئيسي
# ============================================================
class CBCApp(ctk.CTk):
    def __init__(self):
        # نطبّق مقياس الواجهة المحفوظ قبل إنشاء نافذة Tk نفسها.
        # تطبيقه بعد الإنشاء يجعل customtkinter يقيّد أبعاد النافذة مؤقتًا
        # (600×500) ثم يحرّرها بعد ثانية، وهو ما يظهر كارتجاف/تكبير-تصغير عند الإقلاع.
        zoom = load_ui_zoom()
        try:
            ctk.set_widget_scaling(zoom)
            ctk.set_window_scaling(zoom)
        except Exception:
            zoom = UI_ZOOM_DEFAULT

        super().__init__()

        # نسبة تكبير الواجهة محفوظة محليًا (طُبّقت قبل إنشاء النافذة)
        self._ui_zoom = zoom
        try:
            self._base_tk_scaling = float(self.tk.call("tk", "scaling"))
        except Exception:
            self._base_tk_scaling = 1.0
        try:
            self.tk.call("tk", "scaling", self._base_tk_scaling * self._ui_zoom)
        except Exception:
            pass

        self.title(f"{APP_NAME} {APP_VERSION}")
        self.geometry("1060x900")
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")
        ctk.ThemeManager.theme["CTkFont"]["family"] = UI_FONT  # كل الأزرار والتبويبات والنصوص بخط يدعم العربية

        # customtkinter يستبدل الأيقونة بعد إنشاء النافذة، لذلك نضبطها بعد تأخير بسيط
        try:
            self.after(250, lambda: self.iconbitmap(resource_path("icon.ico")))
        except Exception:
            pass

        self.config_data = load_saved_config()
        # لا قوالب: السجل الحالي يبدأ فارغًا على أول وحدة، وتُختار التحاليل من الكتالوج.
        self.current_unit_name = UNIT_NAMES[0] if UNIT_NAMES else ""
        self.current_template_name = self.current_unit_name

        self.selected_image_path = tk.StringVar(value="")
        self.auto_rotate_var = tk.BooleanVar(value=True)
        self.deskew_var = tk.BooleanVar(value=False)      # تصحيح الميل: معطّل افتراضيًا (أبطأ)
        self.ocr_attempts_var = tk.StringVar(value="4")   # 4 = سلوك النسخة الأصلية، و1 = أسرع
        self.test_items: list[dict] = []
        self.result_cache: dict[str, str] = {}  # للاحتفاظ بالنتائج عند تبديل القالب
        self._last_focus = (None, None)  # (صف التحليل، اسم الحقل) لأسهم الانتقال العمودي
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
        # إذا تعذّر الوصول للقاعدة المشتركة (شبكة مقطوعة/مجلد غير موجود) ننشئ قاعدة محلية
        # بجانب البرنامج ونعمل عليها مؤقتًا حتى يقلع البرنامج، دون تغيير المسار في الإعدادات.
        self.db_path = resolve_db_path(self.config_data)
        self._db_offline_notice = ""
        try:
            self.db = self._open_database_with_fallback()
        except Exception as exc:
            messagebox.showerror(
                T("تعذر فتح قاعدة البيانات"),
                T(f"لم يتم فتح سجل النتائج:\n{exc}\n\nالمسار: {self.db_path}"),
            )
            self.destroy()
            raise SystemExit(1) from exc
        self.current_user = None      # الحساب المسجل الدخول (اسم التوثيق)
        self._login_win = None        # نافذة تسجيل الدخول
        self._after_login = None      # إجراء يُنفّذ بعد نجاح تسجيل الدخول
        self._log_win = None          # صفحة سجل البيانات المحفوظة
        self._library_win = None      # نافذة سجل التحاليل (مكتبة التحاليل)
        self._barcode_win = None      # نافذة طباعة أكواد الباركود للطلب
        self._patient_win = None      # نافذة سجل المريض (من صفحة تسجيل النتائج)
        self._db_preview_path = None  # ملف PDF مؤقت لمعاينة سجل محفوظ
        self._editing_report_id = None  # رقم السجل الجاري تعديله (None = حفظ جديد)
        self._editing_order = False     # السجل المفتوح للتعديل سجل طلب تحاليل (بدون نتائج)
        self._edit_carry_rows = []      # تحاليل السجل غير الموجودة في القالب (تُحفظ دون عرضها)

        # صفحة تسجيل بيانات المريض: طلبات القوالب المتعددة لنفس المريض
        self.reg_entries: dict = {}
        self.order_group_names: dict = {}
        self._order_rows: dict = {}          # gid -> قائمة صفوف التحاليل [{tid, name, ref, unit, price}]
        self._order_saved_ids: dict = {}     # gid مجموعة القالب -> رقم السجل المحفوظ
        self._order_lab_codes: dict = {}     # gid مجموعة قالب/وحدة -> كود الباركود (رقم المعمل)
        self._order_barcode_printed: set = set()  # مجموعات الطلب التي طُبع باركودها
        self._order_seq = 0
        self._order_row_seq = 0
        self._order_selected_rows: set = set()    # أكواد صفوف التحاليل المحددة (نصها أزرق)
        self._order_selected_panels: set = set()  # أكواد المجموعات المحددة (زر المجموعة أزرق)
        self._order_active_unit = ""
        self._order_tab_buttons: dict = {}
        self._order_row_buttons: dict = {}
        self._order_panel_buttons: dict = {}
        self._order_rows_by_tid: dict = {}
        self._order_catalog_buttons: dict = {}
        self._order_focus_gid = ""
        # بحث التحاليل في صفحة التسجيل: اقتراحات أثناء الكتابة
        self._order_search_results: list = []
        self._order_search_corpus = None
        self._order_search_popup = None
        self._order_search_listbox = None
        self._order_search_syncing = False
        self._patient_source = "home"     # آخر صفحة كُتبت فيها بيانات المريض
        self._last_main_tab = None
        self.quality_records: list = []   # قراءات ضبط الجودة (تُحفظ محليًا في JSON)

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
        self._update_record_kind_label()
        self._refresh_user_indicator()

        # مجلد التسجيل التلقائي المحفوظ: يظهر في مسار التقرير ويُفحص تلقائيًا كل 5 دقائق
        self._auto_scan_job = None
        self._auto_scan_running = False
        # فهرس الملفات في الذاكرة فقط: يُمسح عند الإغلاق ويُعاد بناؤه عند الفتح
        self._auto_scan_queue = queue.Queue()
        self._auto_scan_thread = None
        self._auto_scan_texts: dict = {}     # مسار الملف -> (الحجم، وقت التعديل، النص)
        self._auto_scan_signature = None     # (وقت تعديل القاعدة، تاريخ اليوم، بصمة الملفات)
        self._auto_scan_db_mtime = None
        self._auto_scan_records = None
        self._auto_scan_records_date = None
        self.auto_register_folder = load_auto_register_folder()
        self._show_auto_register_folder()
        self._schedule_auto_scan(AUTO_SCAN_FIRST_MS)
        self._start_auto_watch()

        # البرنامج يفتح بحجمه الطبيعي المحفوظ (1060×900) دون تكبير تلقائي،
        # حتى لا ترتجف النافذة بين الحجم الصغير والمكبّر عند بدء التشغيل.

        # لا يمكن استخدام البرنامج قبل تسجيل الدخول: استعادة جلسة محفوظة أو عرض النافذة
        try:
            self.after(250, self._startup_login_check)
        except Exception:
            pass

        if self._db_offline_notice:
            self.log("تحذير: " + " ".join(self._db_offline_notice.split()))
            # نعرض التنبيه بعد ظهور النافذة الرئيسية حتى يبدأ البرنامج حتى لو لم يضغط المستخدم فورًا
            self.after(300, self._show_db_offline_notice)
            try:
                # تذكير دائم في عنوان النافذة بأن العمل جارٍ على قاعدة محلية مؤقتة
                self.title(f"{APP_NAME} {APP_VERSION} - " + T("قاعدة محلية مؤقتة"))
            except Exception:
                pass

        # النسخ الاحتياطي: يبدأ العدّ من لحظة تشغيل البرنامج ثم يتكرر كل ساعة،
        # ويُنفّذ في خيط خلفي داخل مجلد البرنامج (نسخ القاعدة على الشبكة متزامنًا كان يجمّد الإقلاع).
        self._backup_job = None
        self._start_hourly_backup_clock()
        self._start_database_health_check()

        if not register_pdf_fonts():
            self.log("تحذير: لم يتم العثور على خط عربي لملف PDF. ضع خطًا في مجلد fonts باسم Regular.ttf وBold.ttf.")

        self.protocol("WM_DELETE_WINDOW", self._on_app_close)

        # عند تصغير البرنامج تُصغَّر نوافذه الفرعية معه، وتعود عند استعادته
        self.bind("<Unmap>", self._on_main_unmap, add="+")
        self.bind("<Map>", self._on_main_map, add="+")
        # F10 = حفظ النتائج (يعمل من أي خانة إدخال داخل النافذة الرئيسية)
        self.bind("<F10>", self._on_save_shortcut, add="+")
        # تصحيح اختيار الكلمة العربية بالنقر المزدوج (Tk يعكس الترتيب البصري للنص العربي)
        for _cls in ("Entry", "TEntry"):
            try:
                self.bind_class(
                    _cls, "<Double-Button-1>", self._on_arabic_double_click, add="+"
                )
            except Exception:
                pass

    def _open_database_with_fallback(self):
        """فتح قاعدة البيانات المشتركة، أو إنشاء قاعدة محلية بجانب البرنامج إذا تعذّر الوصول إليها."""
        configured = self.db_path
        primary_error = None

        if ensure_database_folder(configured):
            try:
                return LabDatabase(configured)
            except Exception as exc:
                primary_error = exc
        else:
            primary_error = RuntimeError("المسار غير متاح أو لا يستجيب.")

        if primary_error is None:
            primary_error = RuntimeError("تعذر فتح قاعدة البيانات.")

        fallback = os.path.normpath(OFFLINE_DB_FILE)
        if os.path.normcase(os.path.abspath(fallback)) == os.path.normcase(os.path.abspath(configured)):
            raise primary_error

        try:
            db = LabDatabase(fallback)
        except Exception as fallback_exc:
            raise RuntimeError(
                f"تعذر فتح قاعدة البيانات المشتركة ({configured}): {primary_error}\n"
                f"وتعذر أيضًا إنشاء قاعدة محلية بجانب البرنامج ({fallback}): {fallback_exc}"
            ) from fallback_exc

        self.db_path = fallback
        self._db_offline_notice = (
            "تعذر الاتصال بقاعدة البيانات المشتركة:\n"
            f"{configured}\n\n"
            f"السبب: {primary_error}\n\n"
            f"تم إنشاء/فتح قاعدة بيانات محلية بجانب البرنامج:\n{fallback}\n\n"
            "سيبدأ البرنامج الآن، وتُحفظ البيانات الجديدة في القاعدة المحلية.\n"
            "سيُعاد الاتصال بقاعدة البيانات المشتركة تلقائيًا عند إعادة تشغيل البرنامج."
        )
        return db

    def _show_db_offline_notice(self):
        notice = getattr(self, "_db_offline_notice", "")
        if not notice:
            return
        try:
            messagebox.showwarning(
                T("قاعدة بيانات محلية مؤقتة"),
                T(notice),
                parent=self,
            )
        except Exception:
            pass

    def _local_backup_dir(self) -> str:
        """مجلد النسخ الاحتياطي داخل مجلد البرنامج (وليس بجانب قاعدة الشبكة)."""
        return os.path.join(BASE_DIR, "backups")

    def _backup_library_files(self, backup_dir: str = "", keep: int = 20) -> list:
        """نسخة احتياطية يومية لملفات المكتبة (القوالب + التحاليل المضافة + سجل الجودة).

        تُحفظ داخل مجلد البرنامج مرة واحدة يوميًا مع الاحتفاظ بآخر keep نسخة من كل ملف.
        ترجع قائمة الملفات التي أُنشئت الآن.
        """
        target_dir = backup_dir or self._local_backup_dir()
        try:
            os.makedirs(target_dir, exist_ok=True)
        except OSError:
            return []
        today = datetime.now().strftime("%Y%m%d")
        sources = (
            (CONFIG_FILE, "templates_config"),
            (custom_library_file(), "tests_library_custom"),
            (self._quality_log_path(), "quality_log"),
        )
        created = []
        for source, prefix in sources:
            try:
                if not source or not os.path.isfile(source):
                    continue
                existing = [
                    name for name in os.listdir(target_dir)
                    if name.startswith(f"{prefix}-{today}-") and name.endswith(".json")
                ]
                if existing:
                    continue
                stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
                target = os.path.join(target_dir, f"{prefix}-{stamp}.json")
                shutil.copy2(source, target)
                created.append(target)
                backups = sorted(
                    name for name in os.listdir(target_dir)
                    if name.startswith(prefix + "-") and name.endswith(".json")
                )
                for old in backups[:-keep]:
                    try:
                        os.remove(os.path.join(target_dir, old))
                    except OSError:
                        pass
            except OSError:
                continue
        return created

    def _machine_backup_offset_ms(self) -> int:
        """فارق زمني ثابت لكل جهاز حتى لا تنسخ كل الأجهزة في اللحظة نفسها.

        يُحسب من اسم الجهاز (COMPUTERNAME) فيبقى ثابتًا مع كل تشغيل،
        وبذلك تختلف دقيقة النسخ بين الأجهزة دون أي إعداد يدوي.
        المدى: من 0 إلى 9 دقائق تقريبًا.
        """
        name = (os.environ.get("COMPUTERNAME") or "").strip().casefold()
        seed = 0
        for ch in name:
            seed = (seed * 131 + ord(ch)) & 0xFFFFFFFF
        return (seed % 540) * 1000

    def _start_hourly_backup_clock(self):
        """أول نسخة بعد ساعة من تشغيل البرنامج (+ فارق الجهاز)، ثم كل ساعة.

        العدّ يبدأ عند تشغيل البرنامج نفسه، لا عند منتصف الليل،
        فكل برنامج يعمل باك أب في وقت مختلف عن غيره.
        """
        self._schedule_hourly_backup(
            HOURLY_BACKUP_INTERVAL_MS + self._machine_backup_offset_ms()
        )

    def _start_database_health_check(self):
        """فحص سلامة قاعدة البيانات في الخلفية عند الإقلاع (لا يمنع العمل).

        يُسجَّل الناتج في ملف السجل دائمًا، ويظهر في شريط السجل فقط عند وجود مشكلة.
        """

        def _worker():
            try:
                status = self.db.quick_check()
            except Exception as exc:
                status = f"failed: {exc}"
            try:
                LOGGER.info("Database quick_check: %s", status)
            except Exception:
                pass
            if str(status).strip().lower() != "ok":
                self._after_backup(
                    lambda status=status: self.log(f"تحذير: فحص سلامة قاعدة البيانات: {status}")
                )

        threading.Thread(target=_worker, daemon=True).start()

    def _schedule_hourly_backup(self, delay_ms: int = HOURLY_BACKUP_INTERVAL_MS):
        """جدولة النسخة الاحتياطية التالية داخل مجلد البرنامج (كل ساعة)."""
        if getattr(self, "_backup_job", None) is not None:
            try:
                self.after_cancel(self._backup_job)
            except Exception:
                pass
        self._backup_job = None
        try:
            self._backup_job = self.after(int(delay_ms), self._run_hourly_backup)
        except Exception:
            self._backup_job = None

    def _run_hourly_backup(self):
        """تشغيل النسخة الاحتياطية في خيط خلفي حتى لا تتجمد الواجهة أثناء النسخ على الشبكة."""
        self._backup_job = None
        threading.Thread(target=self._hourly_backup_worker, daemon=True).start()

    def _hourly_backup_worker(self):
        local_dir = self._local_backup_dir()
        # 1) نسخة يومية لملفات المكتبة (القوالب/التحاليل/الجودة) — تتغير نادرًا
        try:
            created = self._backup_library_files(local_dir)
            if created:
                names = "، ".join(os.path.basename(path) for path in created)
                self._after_backup(
                    lambda names=names: self.log(f"نسخة احتياطية للمكتبة (مجلد البرنامج): {names}")
                )
        except Exception as exc:
            self._after_backup(
                lambda exc=exc: self.log(f"تعذر إنشاء نسخة احتياطية للمكتبة: {exc}")
            )
        try:
            qc_module.backup(self.db.db_path, local_dir)
        except Exception as exc:
            self._after_backup(lambda exc=exc: self.log(f"تعذر نسخ بيانات الجودة: {exc}"))
        # 2) نسخة ساعية لقاعدة البيانات داخل مجلد البرنامج
        try:
            try:
                path = self.db.auto_backup_standalone(
                    backup_dir=local_dir, keep=BACKUP_KEEP
                )
            except Exception as exc:
                # مجلد البرنامج غير قابل للكتابة: نحاول بجانب قاعدة البيانات
                try:
                    path = self.db.auto_backup_standalone(keep=BACKUP_KEEP)
                except Exception as fallback_exc:
                    self._after_backup(
                        lambda exc=exc, fallback_exc=fallback_exc: self.log(f"تعذر إنشاء النسخة الاحتياطية الساعية: {exc} / {fallback_exc}")
                    )
                    return
                if path:
                    self._after_backup(
                        lambda path=path: self.log(
                            f"تعذر إنشاء النسخة الاحتياطية داخل مجلد البرنامج. "
                            f"تم إنشاؤها بجانب قاعدة البيانات: {path}"
                        )
                    )
            else:
                if path:
                    self._after_backup(
                        lambda path=path: self.log(f"نسخة احتياطية ساعية (مجلد البرنامج): {path}")
                    )
        finally:
            self._after_backup(self._schedule_hourly_backup)

    def _after_backup(self, fn):
        """تنفيذ تحديث واجهة من نتيجة الخيط الخلفي بعد إغلاق النافذة بأمان."""
        try:
            self.after(0, fn)
        except Exception:
            pass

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

    def _maximize_main_window(self):
        """تكبير النافذة الرئيسية عند طلبه (بعد تغيير مقياس الواجهة وهي مكبّرة).

        لا يُستدعى تلقائيًا عند الإقلاع: البرنامج يفتح بحجمه الطبيعي فقط.
        على ويندوز: state("zoomed") في Tk قد يحسب حجمًا أصغر من الشاشة عند تفعيل
        تكبير الواجهة/DPI، لذلك نضبط النافذة على مساحة العمل الفعلية ثم نكبّرها
        عبر ShowWindow(SW_MAXIMIZE)."""
        try:
            self.update_idletasks()
        except Exception:
            pass
        if os.name == "nt":
            try:
                import ctypes
                from ctypes import wintypes

                user32 = ctypes.windll.user32
                hwnd = user32.GetParent(self.winfo_id()) or self.winfo_id()
                if hwnd:
                    work = wintypes.RECT()
                    user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(work), 0)
                    cur = wintypes.RECT()
                    user32.GetWindowRect(hwnd, ctypes.byref(cur))
                    cur_w, cur_h = cur.right - cur.left, cur.bottom - cur.top
                    work_w, work_h = work.right - work.left, work.bottom - work.top
                    # إن كانت النافذة أصغر من مساحة العمل نعيدها لوضعها الطبيعي
                    # ونضبط حجمها أولًا، ثم نكبّرها (المكبّرة تتجاهل MoveWindow).
                    if work_w > 0 and work_h > 0 and (
                        cur_w < work_w * 0.9 or cur_h < work_h * 0.9
                    ):
                        user32.ShowWindow(hwnd, 9)  # SW_RESTORE
                        user32.MoveWindow(
                            hwnd, work.left, work.top, work_w, work_h, True
                        )
                    user32.ShowWindow(hwnd, 3)  # SW_MAXIMIZE
                    return
            except Exception:
                pass
        try:
            self.state("zoomed")
        except Exception:
            try:
                self.geometry(
                    f"{self.winfo_screenwidth()}x{self.winfo_screenheight()}+0+0"
                )
            except Exception:
                pass

    # ---------- تكبير/تصغير الواجهة ----------
    def _zoom_percent_text(self) -> str:
        return f"{int(round(self._ui_zoom * 100))}%"

    def _apply_ui_zoom(self, value, persist: bool = True):
        """تطبيق نسبة التكبير على عناصر CustomTkinter وخطوط Tk ثم حفظها محليًا."""
        target = _clamp_ui_zoom(value)
        if abs(target - self._ui_zoom) < 0.001:
            return
        try:
            ctk.set_widget_scaling(target)
            ctk.set_window_scaling(target)
            self.tk.call("tk", "scaling", self._base_tk_scaling * target)
        except Exception:
            return
        self._ui_zoom = target
        try:
            self.zoom_label.configure(text=self._zoom_percent_text())
        except Exception:
            pass
        if persist:
            save_ui_zoom(target)
        # النافذة الرئيسية تبقى مكبّرة بعد تغيير مقياس النوافذ
        try:
            if self.state() == "zoomed":
                self.after(10, self._maximize_main_window)
        except Exception:
            pass

    def zoom_in(self):
        self._apply_ui_zoom(self._ui_zoom + UI_ZOOM_STEP)

    def zoom_out(self):
        self._apply_ui_zoom(self._ui_zoom - UI_ZOOM_STEP)

    def reset_ui_zoom(self):
        self._apply_ui_zoom(UI_ZOOM_DEFAULT)

    # ---------- بناء الواجهة ----------
    def _build_ui(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=20, pady=(12, 6))

        ctk.CTkLabel(
            header, text=T(f"{APP_NAME}  معمل الأورام "), font=F(20, True)
        ).pack(side="left", expand=True)
        ctk.CTkLabel(
            header, text=f"v{APP_VERSION}", font=F(11), text_color="#8A94A6"
        ).pack(side="left", padx=(0, 8))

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

        # تكبير/تصغير الواجهة (يفيد الشاشات التي يظهر عليها البرنامج أكبر من المعتاد)
        self.zoom_box = ctk.CTkFrame(header, fg_color="transparent")
        self.zoom_box.pack(side="right", padx=(6, 6))
        ctk.CTkButton(
            self.zoom_box, text="-", width=30, height=30, font=F(15, True),
            fg_color="#2B3A4A", hover_color="#1F4E78", command=self.zoom_out,
        ).pack(side="right", padx=1)
        self.zoom_label = ctk.CTkLabel(
            self.zoom_box, text=self._zoom_percent_text(), width=46, font=F(11, True),
            cursor="hand2",
        )
        self.zoom_label.pack(side="right", padx=1)
        ctk.CTkButton(
            self.zoom_box, text="+", width=30, height=30, font=F(15, True),
            fg_color="#2B3A4A", hover_color="#1F4E78", command=self.zoom_in,
        ).pack(side="right", padx=1)
        # نقر مزدوج على النسبة يعيدها إلى 100%
        self.zoom_label.bind("<Double-Button-1>", lambda _e: self.reset_ui_zoom())

        # تبويبات أعلى النافذة (أزرار أوضح وبحجم مناسب)
        self.main_tabs = ctk.CTkTabview(
            self, command=self._on_main_tab_changed,
            segmented_button_font=F(13, True),
        )
        self.main_tabs.pack(fill="both", expand=True, padx=8, pady=(0, 6))
        # ضبط ارتفاع شريط التبويبات (أصغر قليلًا من السابق)
        try:
            self.main_tabs._button_height = 40
            self.main_tabs._segmented_button.configure(height=40, font=F(13, True))
            self.main_tabs._configure_grid()
        except Exception:
            pass
        self.home_tab_name = T("تسجيل النتائج")
        self.register_tab_name = T("التسجيل")
        self.data_tab_name = T("سجل البيانات")
        self.quality_tab_name = T("الجودة")

        # دورة العينة والمريض: التسجيل ثم إدخال النتائج ثم سجل البيانات ثم الجودة
        # (ترتيب الإضافة معكوس ليتوافق مع اتجاه الواجهة العربية من اليمين إلى اليسار)
        self.register_tab = self.main_tabs.add(self.register_tab_name)
        self.home_tab = self.main_tabs.add(self.home_tab_name)
        self.data_tab = self.main_tabs.add(self.data_tab_name)
        self.quality_tab = self.main_tabs.add(self.quality_tab_name)
        try:
            self.main_tabs.set(self.home_tab_name)
        except Exception:
            pass

        # الصورة
        img_frame = ctk.CTkFrame(self.home_tab)
        img_frame.pack(fill="x", padx=20, pady=5)

        ctk.CTkLabel(img_frame, text=T("صورة التقرير:"), font=F(13, True)).grid(
            row=0, column=0, padx=12, pady=8, sticky="w"
        )
        self.path_entry = ctk.CTkEntry(
            img_frame, textvariable=self.selected_image_path, width=450, font=F(12),
            placeholder_text=T("اختر صورة أو ملف PDF/TXT..."),
        )
        self.path_entry.grid(row=0, column=1, padx=6, pady=8)
        ctk.CTkButton(img_frame, text=T("اختيار ملف"), width=110, font=F(12), command=self.browse_image).grid(
            row=0, column=2, padx=(10, 4), pady=8
        )
        ctk.CTkButton(
            img_frame, text=T("استعراض الصورة"), width=125, font=F(12), fg_color="#1E6F50",
            hover_color="#15523B", command=self.open_image_preview,
        ).grid(row=0, column=3, padx=(4, 10), pady=8)
        # يظهر لكل حساب مسجَّل الدخول (يُدار من _refresh_auto_register_button)
        self.auto_register_btn = ctk.CTkButton(
            img_frame, text=T("التسجيل التلقائي"), width=135, font=F(12),
            fg_color="#6A3D9A", hover_color="#4E2A75",
            command=self.auto_register_from_folder,
        )
        self.auto_register_btn.grid(row=0, column=4, padx=(0, 10), pady=8)
        self.auto_register_btn.grid_remove()
        ctk.CTkCheckBox(
            img_frame, text=T("تجربة التدوير تلقائيًا"), font=F(12), variable=self.auto_rotate_var
        ).grid(row=1, column=1, padx=6, pady=(0, 8), sticky="w")
        ctk.CTkCheckBox(
            img_frame, text=T("تصحيح الميل (أبطأ)"), font=F(12), variable=self.deskew_var
        ).grid(row=1, column=2, padx=6, pady=(0, 8), sticky="w")
        attempts_box = ctk.CTkFrame(img_frame, fg_color="transparent")
        attempts_box.grid(row=1, column=3, padx=(4, 10), pady=(0, 8), sticky="e")
        ctk.CTkLabel(
            attempts_box, text=T("عدد المحاولات (2 أسرع، 4 أدق):"), font=F(12)
        ).pack(side="right", padx=(4, 2))
        self.ocr_attempts_menu = ctk.CTkComboBox(
            attempts_box, values=["1", "2", "3", "4"], variable=self.ocr_attempts_var,
            width=64, font=F(12), dropdown_font=F(12), state="readonly",
        )
        self.ocr_attempts_menu.pack(side="right")

        # بيانات المريض
        patient_frame = ctk.CTkFrame(self.home_tab)
        patient_frame.pack(fill="x", padx=20, pady=5)

        ctk.CTkLabel(patient_frame, text=T("بيانات المريض"), font=F(13, True)).grid(
            row=0, column=0, columnspan=5, padx=12, pady=(4, 2), sticky="w"
        )

        self.patient_name_entry = ctk.CTkEntry(patient_frame, placeholder_text=T("اسم المريض"), width=250, font=F(12))
        self.patient_name_entry.grid(row=1, column=0, padx=8, pady=6)
        self.patient_no_entry = ctk.CTkEntry(patient_frame, placeholder_text=T("رقم المريض"), width=150, font=F(12))
        self.patient_no_entry.grid(row=1, column=1, padx=8, pady=6)
        # Enter بعد رقم المريض: جلب بيانات أحدث سجل محفوظ لنفس الرقم تلقائيًا
        self.patient_no_entry.bind("<Return>", self._on_patient_no_enter, add="+")
        # رقم المريض يُكتب بحروف كبيرة دائمًا
        self.patient_no_entry.bind("<KeyRelease>", self._force_upper_patient_no, add="+")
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

        self._comment_title = ""
        self._comment_note = ""
        self.comment_btn = ctk.CTkButton(
            patient_frame, text=T("إضافة تعليق"), width=120, font=F(12),
            fg_color="#01531A", hover_color="#43494F", command=self.open_comment_dialog,
        )
        self.comment_btn.grid(row=2, column=5, padx=8, pady=6, sticky="w")

        # زر سجل التحاليل فوق زر «إضافة تعليق»
        self.home_library_btn = ctk.CTkButton(
            patient_frame, text=T("سجل التحاليل"), width=120, font=F(12),
            fg_color="#1E6F50", hover_color="#15523B", command=self.open_test_library,
        )
        self.home_library_btn.grid(row=1, column=5, padx=8, pady=6, sticky="w")

        # أي كتابة في بيانات المريض هنا تجعل صفحة تسجيل النتائج مصدر المزامنة
        for _entry in self._home_patient_entries().values():
            _entry.bind("<KeyRelease>", lambda _e: self._mark_patient_source("home"), add="+")
            _entry.bind("<<Paste>>", lambda _e: self._mark_patient_source("home"), add="+")

        # الوحدة والتحاليل (بديل نظام القوالب)
        tpl_frame = ctk.CTkFrame(self.home_tab)
        tpl_frame.pack(fill="x", padx=20, pady=5)

        ctk.CTkLabel(tpl_frame, text=T("الوحدة:"), font=F(13, True)).pack(side="left", padx=(12, 6), pady=8)

        self.unit_var = tk.StringVar(value=self.current_unit_name)
        self.unit_combo = ctk.CTkComboBox(
            tpl_frame, values=list(UNIT_NAMES), variable=self.unit_var,
            width=200, font=F(12), dropdown_font=F(12), command=self.on_unit_selected,
        )
        self.unit_combo.pack(side="left", padx=6, pady=8)

        self.record_kind_lbl = ctk.CTkLabel(
            tpl_frame, text="", font=F(11), anchor="e", width=260
        )
        self.record_kind_lbl.pack(side="left", padx=6, pady=8)

        ctk.CTkButton(
            tpl_frame, text=T("اختيار التحاليل"), width=130, font=F(12, True),
            fg_color="#1E6F50", hover_color="#15523B",
            command=lambda: self.open_test_library(),
        ).pack(side="left", padx=4, pady=8)
        ctk.CTkButton(
            tpl_frame, text=T("مسح التحاليل"), width=105, font=F(12), fg_color="#8B2635",
            hover_color="#641B26", command=self.clear_test_rows_only,
        ).pack(side="left", padx=4, pady=8)

        ctk.CTkLabel(tpl_frame, text=T("الجنس:"), font=F(13, True)).pack(side="left", padx=(10, 4), pady=8)
        self.sex_seg = ctk.CTkSegmentedButton(
            tpl_frame, values=[self._sex_label("F"), self._sex_label("M")], font=F(12), width=120,
            command=self._on_sex_selected,
        )
        self.sex_seg.pack(side="left", padx=4, pady=8)
        self.sex_seg.set(self._sex_label(self.current_sex))
        # كتابة (Male / Female / ذكر / انثى) في خانة النوع تضبط الاختيار تلقائيًا
        self.sex_entry.bind("<KeyRelease>", self._sync_sex_from_entry, add="+")

        # قائمة التحاليل: تأخذ المساحة المتبقية لعرض أكبر عدد من التحاليل
        self.tests_scroll = ctk.CTkScrollableFrame(
            self.home_tab,
            height=240,
            label_text=T("التحاليل | النتيجة (تُطبع فقط إذا كانت لها قيمة) | Ref. Range | الوحدة | السعر | الترتيب ▲▼"),
            label_font=F(12, True),
        )
        self.tests_scroll.pack(fill="both", expand=True, padx=20, pady=5)

        # الأزرار الرئيسية: سبعة أزرار متساوية تتوزع على كامل العرض
        actions_frame = ctk.CTkFrame(self.home_tab, fg_color="transparent")
        actions_frame.pack(fill="x", padx=20, pady=6)
        for col in range(7):
            actions_frame.grid_columnconfigure(col, weight=1, uniform="actions")

        self.extract_btn = ctk.CTkButton(
            actions_frame, text=T("1. استخراج المحدد"), height=38, font=F(13, True),
            command=self.start_extraction,
        )
        self.extract_btn.grid(row=0, column=0, sticky="ew", padx=(0, 5))

        self.preview_btn = ctk.CTkButton(
            actions_frame, text=T("2. استعراض الملف"), height=38, fg_color="#1E6F50",
            hover_color="#15523B", font=F(13, True), command=self.preview_pdf,
        )
        self.preview_btn.grid(row=0, column=1, sticky="ew", padx=5)

        ctk.CTkButton(
            actions_frame, text=T("سجل المريض"), height=38, fg_color="#1E6F2E",
            hover_color="#279068", font=F(13, True), command=self.open_current_patient_history,
        ).grid(row=0, column=2, sticky="ew", padx=5)

        self.register_btn = ctk.CTkButton(
            actions_frame, text=T("تسجيل النتيجة"), height=38, fg_color="#73760F",
            hover_color="#0B5A55", font=F(13, True), command=self.register_results,
        )
        self.register_btn.grid(row=0, column=3, sticky="ew", padx=5)

        self.save_btn = ctk.CTkButton(
            actions_frame, text=T("حفظ النتائج"), height=38, fg_color="#1F4E78",
            hover_color="#153754", font=F(13, True), command=self.save_results,
        )
        self.save_btn.grid(row=0, column=4, sticky="ew", padx=5)

        ctk.CTkButton(
            actions_frame, text=T("سجل البيانات"), height=38, fg_color="#5A6268",
            hover_color="#43494F", font=F(13, True), command=self.open_results_log,
        ).grid(row=0, column=5, sticky="ew", padx=5)

        ctk.CTkButton(
            actions_frame, text=T("مسح النتائج"), height=38, fg_color="#8B2635",
            hover_color="#641B26", font=F(13, True), command=self.clear_all_results,
        ).grid(row=0, column=6, sticky="ew", padx=(5, 0))

        # شريط تقدم مصغّر + أزرار نسخ في صف واحد
        bottom_bar = ctk.CTkFrame(self.home_tab, fg_color="transparent")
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

        self.log_box = ctk.CTkTextbox(self.home_tab, height=260, font=F(12), wrap="word")
        self.log_box.pack(fill="both", expand=True, padx=20, pady=(4, 12))
        # محاذاة سطور السجل من اليمين لتناسب النص العربي (tag على الـ Text الداخلي)
        try:
            self.log_box._textbox.tag_configure("rtl", justify="right")
        except Exception:
            pass
        self.log(f"جاهز. {APP_NAME} الإصدار {APP_VERSION}")

        # بناء الصفحتين الجديدتين بعد اكتمال حقول صفحة تسجيل النتائج (لمزامنة بيانات المريض)
        self._build_registration_tab()
        qc_module.attach(self, T, shape_ar)

    # ---------- دورة العينة والمريض: تسجيل بيانات المريض ----------
    def _home_patient_entries(self) -> dict:
        """حقول بيانات المريض في صفحة تسجيل النتائج (لمزامنتها مع صفحة التسجيل)."""
        return {
            "patient_name": self.patient_name_entry,
            "patient_no": self.patient_no_entry,
            "lab_no": self.lab_no_entry,
            "national_id": self.national_id_entry,
            "age": self.age_entry,
            "sex": self.sex_entry,
            "location": self.location_entry,
            "doctor": self.doctor_entry,
            "lab_manager": self.lab_manager_entry,
        }

    @staticmethod
    def _entries_have_text(entries) -> bool:
        for entry in (entries or {}).values():
            try:
                if entry.get().strip():
                    return True
            except Exception:
                continue
        return False

    def _sync_patient_entries(self, src, dst):
        """نسخ بيانات المريض بين صفحتي التسجيل والرئيسية دون المساس بالحقول الأخرى."""
        for key, src_entry in (src or {}).items():
            dst_entry = (dst or {}).get(key)
            if dst_entry is None:
                continue
            try:
                self._set_entry_text(dst_entry, src_entry.get().strip())
            except Exception:
                pass

    def _mark_patient_source(self, source: str):
        self._patient_source = source

    def _on_reg_sex_selected(self, value: str):
        """اختيار النوع في صفحة التسجيل يكتب Male/Female في خانة النوع."""
        key = "M" if value == self._sex_label("M") else "F"
        entry = (self.reg_entries or {}).get("sex")
        if entry is not None:
            self._set_entry_text(entry, "Male" if key == "M" else "Female")
        try:
            self.reg_sex_seg.set(self._sex_label(key))
        except Exception:
            pass
        self._mark_patient_source("register")

    def _sync_reg_sex_from_entry(self, _event=None):
        """مزامنة اختيار النوع في صفحة التسجيل مع نص خانة النوع."""
        entry = (self.reg_entries or {}).get("sex")
        seg = getattr(self, "reg_sex_seg", None)
        if entry is None or seg is None:
            return
        try:
            text = entry.get().strip().lower()
        except Exception:
            return
        if text in {"male", "m", "ذكر", "ذ"}:
            key = "M"
        elif text in {"female", "f", "أنثى", "انثى", "أنثي", "انثي"}:
            key = "F"
        else:
            return
        try:
            seg.set(self._sex_label(key))
        except Exception:
            pass

    def _on_reg_patient_no_enter(self, _event=None):
        """جلب بيانات المريض السابق إلى صفحة التسجيل فقط، دون التأثير على صفحة تسجيل النتائج."""
        entry = (self.reg_entries or {}).get("patient_no")
        if entry is None:
            return
        try:
            patient_no = entry.get().strip().upper()
        except Exception:
            return
        if not patient_no:
            return
        try:
            rec = self.db.find_patient_by_no(patient_no)
        except Exception as exc:
            self.log(f"تعذر البحث عن بيانات المريض: {exc}")
            return
        if not rec:
            self.log(f"لا توجد بيانات سابقة لرقم المريض: {patient_no}")
            return

        fields = (
            ("patient_name", "patient_name"),
            ("lab_no", "lab_no"),
            ("national_id", "national_id"),
            ("age", "age"),
            ("sex", "sex"),
            ("location", "location"),
            ("doctor", "doctor"),
            ("lab_manager", "lab_manager"),
        )
        filled = []
        for entry_key, rec_key in fields:
            target = (self.reg_entries or {}).get(entry_key)
            value = str(rec.get(rec_key) or "").strip()
            if target is not None and value:
                self._set_entry_text(target, value)
                filled.append(entry_key)

        # تحديث اختيار ذكر/أنثى ليطابق البيانات المجلوبة
        self._sync_reg_sex_from_entry()

        name = rec.get("patient_name") or patient_no
        self.log(
            f"تم جلب بيانات المريض السابقة إلى صفحة التسجيل ({name} - رقم {patient_no})"
            + (f" - الحقول: {len(filled)}" if filled else "")
        )

    def _build_registration_tab(self):
        """صفحة استقبال المريض: بيانات المريض + قوالب الطلب وتحاليلها (بدون إدخال نتائج)."""
        outer = ctk.CTkScrollableFrame(self.register_tab, fg_color="transparent")
        outer.pack(fill="both", expand=True, padx=4, pady=4)
        self._register_outer = outer

        ctk.CTkLabel(
            outer,
            text=T("تسجيل بيانات المريض وطلبات التحاليل"),
            font=F(16, True),
            anchor="w",
        ).pack(fill="x", padx=12, pady=(6, 0))
        ctk.CTkLabel(
            outer,
            text=T("تظهر كل تحاليل الوحدة داخل تبويبها؛ انقر على زر التحليل لتحديده (يتحول لون النص إلى الأزرق)، وانقر مرة أخرى لإلغاء التحديد. التحاليل الفردية تُجمع في سجل الوحدة، وكل مجموعة (مثل CBC) تُحفظ كسجل مستقل بنفس بيانات المريض."),
            font=F(11),
            text_color="#9AA0A6",
            anchor="w",
            justify="right",
        ).pack(fill="x", padx=12, pady=(0, 4))

        # بيانات المريض: تخطيط مضغوط مثل صفحة تسجيل النتائج (عرض ثابت لا يمتد بطول الصفحة)
        patient_frame = ctk.CTkFrame(outer)
        patient_frame.pack(fill="x", padx=10, pady=(2, 2))
        ctk.CTkLabel(patient_frame, text=T("بيانات المريض"), font=F(13, True)).grid(
            row=0, column=0, columnspan=5, padx=12, pady=(4, 2), sticky="w"
        )

        def add_patient_entry(key, placeholder, row, col, width=150, colspan=1):
            entry = ctk.CTkEntry(
                patient_frame, placeholder_text=placeholder, width=width, font=F(12)
            )
            entry.grid(row=row, column=col, columnspan=colspan, padx=8, pady=5, sticky="w")
            self.reg_entries[key] = entry
            entry.bind("<KeyRelease>", lambda _e: self._mark_patient_source("register"), add="+")
            entry.bind("<<Paste>>", lambda _e: self._mark_patient_source("register"), add="+")
            return entry

        add_patient_entry("patient_name", T("اسم المريض"), 1, 0, width=250)
        add_patient_entry("patient_no", T("رقم المريض"), 1, 1)
        add_patient_entry("lab_no", T("رقم المعمل Lab No"), 1, 2)
        add_patient_entry("age", T("العمر"), 1, 3, width=100)
        add_patient_entry("sex", T("النوع"), 1, 4, width=100)
        add_patient_entry("location", T("الموقع"), 2, 0, width=250)
        add_patient_entry("doctor", T("الطبيب المحوِّل"), 2, 1)
        add_patient_entry("national_id", T("الرقم القومي"), 2, 2)
        add_patient_entry("lab_manager", T("اسم مدير المعمل"), 2, 3, width=206, colspan=2)

        # اختيار النوع بضغطة واحدة (ذكر/أنثى) كما في صفحة تسجيل النتائج
        self.reg_sex_seg = ctk.CTkSegmentedButton(
            patient_frame, values=[self._sex_label("F"), self._sex_label("M")],
            font=F(12), width=115, command=self._on_reg_sex_selected,
        )
        self.reg_sex_seg.grid(row=1, column=5, padx=8, pady=5, sticky="w")
        self.reg_sex_seg.set(self._sex_label("F"))
        reg_sex_entry = self.reg_entries.get("sex")
        if reg_sex_entry is not None:
            reg_sex_entry.bind("<KeyRelease>", self._sync_reg_sex_from_entry, add="+")
            reg_sex_entry.bind("<FocusOut>", self._sync_reg_sex_from_entry, add="+")

        patient_no = self.reg_entries.get("patient_no")
        if patient_no is not None:
            patient_no.bind("<Return>", self._on_reg_patient_no_enter, add="+")
            patient_no.bind("<KeyRelease>", self._force_upper_patient_no, add="+")

        # بدل قائمة عرض الوحدات: بحث عن تحليل بالاسم مع نتائج مقترحة أثناء الكتابة
        tpl_frame = ctk.CTkFrame(outer)
        tpl_frame.pack(fill="x", padx=10, pady=4)
        ctk.CTkLabel(tpl_frame, text=T("بحث عن تحليل:"), font=F(13, True)).pack(
            side="left", padx=(12, 6), pady=8
        )
        self.reg_unit_var = tk.StringVar(
            value=self.current_unit_name or (UNIT_NAMES[0] if UNIT_NAMES else "")
        )
        self.reg_search_var = tk.StringVar()
        self.reg_search_entry = ctk.CTkEntry(
            tpl_frame,
            textvariable=self.reg_search_var,
            width=300,
            font=F(12),
            placeholder_text=T("اكتب اسم التحليل أو جزءًا منه..."),
        )
        self.reg_search_entry.pack(side="left", padx=6, pady=8)
        self.reg_search_entry.bind(
            "<Down>", lambda _e: self._on_order_search_move(1), add="+"
        )
        self.reg_search_entry.bind(
            "<Up>", lambda _e: self._on_order_search_move(-1), add="+"
        )
        self.reg_search_entry.bind(
            "<Return>", self._on_order_search_enter, add="+"
        )
        self.reg_search_entry.bind(
            "<Escape>", lambda _e: self._hide_order_search_popup(), add="+"
        )
        self.reg_search_var.trace_add("write", lambda *_a: self._on_order_search_changed())
        ctk.CTkButton(
            tpl_frame, text=T("اختيار تحاليل الوحدة"), width=160, height=32,
            font=F(12, True), fg_color="#1E6F50", hover_color="#15523B",
            command=lambda: self.open_test_library(target="register"),
        ).pack(side="left", padx=4, pady=8)
        self.reg_unit_hint_lbl = ctk.CTkLabel(
            tpl_frame,
            text=T("اكتب اسم التحليل لإظهار الاقتراحات، أو تنقّل بين الوحدات من التبويبات داخل الصندوق."),
            font=F(10), anchor="e",
        )
        self.reg_unit_hint_lbl.pack(side="left", padx=(10, 6), pady=8)
        for seq in ("<Button-1>",):
            try:
                self.bind(seq, self._on_order_search_outside_click, add="+")
            except Exception:
                pass
        try:
            self.bind("<Configure>", self._on_order_search_root_configure, add="+")
        except Exception:
            pass

        # مربع الطلب الكبير: تبويبات الوحدات أعلى المربع، وداخل كل صفحة وحدة
        # أزرار التحاليل مرتبة في شبكة (يتغير لون نص الزر إلى الأزرق عند تحديده).
        self.order_box = ctk.CTkFrame(
            outer, fg_color="#1B1F24", corner_radius=8, height=360,
        )
        self.order_box.pack(fill="both", expand=True, padx=10, pady=(6, 4))
        try:
            self.order_box.pack_propagate(False)
        except Exception:
            pass

        self._order_tabs_frame = ctk.CTkFrame(self.order_box, fg_color="transparent")
        self._order_tabs_frame.pack(fill="x", padx=6, pady=(6, 2))

        self._order_content_wrap = ctk.CTkFrame(
            self.order_box, fg_color="#22272E", corner_radius=6,
        )
        self._order_content_wrap.pack(fill="both", expand=True, padx=6, pady=(0, 6))
        self._order_content_wrap.grid_rowconfigure(0, weight=1)
        self._order_content_wrap.grid_columnconfigure(0, weight=1)

        self._order_scroll = ctk.CTkScrollableFrame(
            self._order_content_wrap, fg_color="transparent",
        )
        self._order_scroll.grid(row=0, column=0, sticky="nsew", padx=2, pady=2)

        # أزرار الطلب
        actions = ctk.CTkFrame(outer, fg_color="transparent")
        actions.pack(fill="x", padx=10, pady=(4, 10))
        self.order_status_lbl = ctk.CTkLabel(actions, text="", font=F(11), anchor="w")
        self.order_status_lbl.pack(side="left", padx=6)
        ctk.CTkButton(
            actions, text=T("بدء إدخال النتائج"), width=155, height=34,
            fg_color="#1E6F50", hover_color="#15523B", font=F(12, True),
            command=self.start_results_for_order,
        ).pack(side="right", padx=4)
        ctk.CTkButton(
            actions, text=T("حفظ الطلب"), width=115, height=34,
            fg_color="#1F4E78", hover_color="#153754", font=F(12, True),
            command=self.save_registration_order,
        ).pack(side="right", padx=4)
        ctk.CTkButton(
            actions, text=T("حذف المحدد"), width=110, height=34,
            fg_color="#8B2635", hover_color="#641B26", font=F(12),
            command=self._order_remove_selected,
        ).pack(side="right", padx=4)
        ctk.CTkButton(
            actions, text=T("تفريغ الطلب"), width=105, height=34,
            fg_color="#5A6268", hover_color="#43494F", font=F(12),
            command=self._clear_registration_order,
        ).pack(side="right", padx=4)
        ctk.CTkButton(
            actions, text=T("طباعة كود"), width=110, height=34,
            fg_color="#B45309", hover_color="#8A3F07", font=F(12, True),
            command=self.print_order_barcodes,
        ).pack(side="right", padx=4)

        self._refresh_order_unit_combo()
        self._order_refresh_ui()

    def _refresh_order_unit_combo(self):
        """مزامنة الوحدة النشطة (لم تعد هناك قائمة وحدات علوية؛ التنقل من التبويبات)."""
        try:
            names = list(UNIT_NAMES) or ["Other"]
            active = (
                getattr(self, "_order_active_unit", "")
                or getattr(self, "current_unit_name", "")
                or names[0]
            )
            if active not in names:
                active = names[0]
            self.reg_unit_var.set(active)
        except Exception:
            pass

    def _find_order_group_by_title(self, title: str):
        """إرجاع gid مجموعة الطلب التي تحمل هذا العنوان (وحدة أو مجموعة)."""
        key = canon(str(title or ""))
        if not key:
            return None
        for gid, group_title in list(self.order_group_names.items()):
            if canon(group_title) == key:
                return gid
        return None

    def _order_group_exists(self, gid) -> bool:
        return gid in self.order_group_names and bool(self._order_rows.get(gid))

    def _order_create_group(self, title: str, open_group: bool = False):
        """إنشاء مجموعة جديدة في طلب التسجيل (سجل وحدة أو سجل مجموعة/panel)."""
        self._order_seq += 1
        gid = f"g{self._order_seq}"
        self.order_group_names[gid] = title
        self._order_rows[gid] = []
        return gid

    def _order_group_for_unit(self, unit: str):
        """مجموعة التحاليل الفردية لوحدة معينة (تُنشأ عند الحاجة)."""
        gid = self._find_order_group_by_title(unit)
        if gid:
            return gid
        return self._order_create_group(unit)

    @staticmethod
    def _catalog_item_for_name(name: str) -> dict:
        """العثور على عنصر الكتالوج بالاسم (للمقارنة المتسامحة)."""
        key = canon(name)
        if not key:
            return {}
        for item in all_library_items():
            if canon(item.get("name", "")) == key:
                return dict(item)
        return {}

    # ---------- واجهة صندوق الطلب: تبويبات الوحدات + أزرار التحاليل ----------
    @staticmethod
    def _order_wrap_button_text(text: str, max_chars: int = 28) -> str:
        """تقسيم أسماء التحاليل الطويلة إلى سطرين داخل زر الشبكة."""
        value = " ".join(str(text or "").split())
        if len(value) <= max_chars:
            return value
        lines, current = [], ""
        for word in value.split(" "):
            if not current:
                current = word
            elif len(current) + 1 + len(word) <= max_chars:
                current += " " + word
            else:
                lines.append(current)
                current = word
        if current:
            lines.append(current)
        if len(lines) > 2:
            lines = lines[:2]
            lines[-1] = lines[-1][: max(1, max_chars - 1)].rstrip() + "…"
        return "\n".join(lines)

    def _order_style_item_button(self, btn, selected: bool):
        """تلوين نص زر التحليل بالأزرق عند تحديده (وإعادته للون العادي عند الإلغاء)."""
        if btn is None:
            return
        try:
            if isinstance(btn, ctk.CTkButton):
                btn.configure(
                    text_color=("#4DA3FF" if selected else "#E6E6E6"),
                    border_color=("#4DA3FF" if selected else "#3D4652"),
                    fg_color=("#243B53" if selected else "#2B323B"),
                    hover_color=("#2D4A66" if selected else "#3A4450"),
                )
            else:
                btn.configure(
                    fg=("#4DA3FF" if selected else "#E6E6E6"),
                    activeforeground=("#8CC2FF" if selected else "#FFFFFF"),
                    bg=("#243B53" if selected else "#2B323B"),
                    activebackground=("#2D4A66" if selected else "#3A4450"),
                    highlightbackground=("#4DA3FF" if selected else "#3D4652"),
                    highlightcolor=("#4DA3FF" if selected else "#3D4652"),
                )
        except Exception:
            pass

    def _order_units(self) -> list:
        """كل صفحات الوحدات التي تظهر تبويباتها أعلى صندوق الطلب."""
        return list(UNIT_NAMES) if UNIT_NAMES else ["Other"]

    def _order_is_panel_group(self, gid) -> bool:
        title = str(self.order_group_names.get(gid, "") or "")
        return sheet_kind(title)[0] == "panel"

    def _order_unit_of_group(self, gid) -> str:
        title = str(self.order_group_names.get(gid, "") or "")
        return record_unit(title) or title or "Other"

    def _order_items_for_unit(self, unit: str) -> list:
        """عناصر الوحدة المعروضة: صف لكل تحليل فردي، وزر واحد لكل مجموعة (panel)."""
        items = []
        for gid, title in self.order_group_names.items():
            rows = self._order_rows.get(gid) or []
            if not rows:
                continue
            if self._order_unit_of_group(gid) != unit:
                continue
            if self._order_is_panel_group(gid):
                items.append(("panel", gid, title))
            else:
                for row in rows:
                    items.append(("row", gid, row))
        return items

    def _order_unit_item_count(self, unit: str) -> int:
        return len(self._order_items_for_unit(unit))

    def _order_find_single_row(self, unit: str, name: str):
        """إرجاع (gid، الصف) للتحليل الفردي المحدد داخل مجموعة وحدة معينة."""
        gid = self._find_order_group_by_title(unit)
        if not gid or self._order_is_panel_group(gid):
            return None, None
        key = canon(name)
        if not key:
            return None, None
        for row in self._order_rows.get(gid) or []:
            if canon(row.get("name", "")) == key:
                return gid, row
        return None, None

    def _order_panel_group(self, name: str):
        """إرجاع gid مجموعة (panel) محددة بالاسم إن كانت مضافة للطلب."""
        gid = self._find_order_group_by_title(name)
        if gid and self._order_is_panel_group(gid) and self._order_rows.get(gid):
            return gid
        return None

    def _order_catalog_for_unit(self, unit: str) -> list:
        """كل تحاليل الوحدة (الفردية والمجموعات) لعرضها كأزرار في تبويب الوحدة."""
        items: list = []
        seen: set = set()
        for raw in all_library_items():
            item = dict(raw)
            kind = "panel" if str(item.get("kind") or "single") == "panel" else "single"
            section = str(item.get("section") or "").strip()
            item_unit = section if section in UNIT_NAMES else (record_unit(section) or "Other")
            if item_unit not in UNIT_NAMES:
                item_unit = "Other"
            if item_unit != unit:
                continue
            name = str(item.get("name") or "").strip()
            key = (kind, canon(name))
            if not key[1] or key in seen:
                continue
            seen.add(key)
            item["name"] = name
            item["kind"] = kind
            item["section"] = unit
            items.append((kind, item))
        # إظهار أي تحاليل موجودة في الطلب وليست في سجل التحاليل الحالي (مثل تحليل مخصص حُذف من السجل)
        for gid, title in list(self.order_group_names.items()):
            if not self._order_rows.get(gid) or self._order_unit_of_group(gid) != unit:
                continue
            if self._order_is_panel_group(gid):
                key = ("panel", canon(title))
                if key not in seen:
                    seen.add(key)
                    items.append(("panel", {
                        "name": title, "kind": "panel", "section": unit,
                    }))
            else:
                for row in self._order_rows.get(gid) or []:
                    name = str(row.get("name") or "").strip()
                    key = ("single", canon(name))
                    if not key[1] or key in seen:
                        continue
                    seen.add(key)
                    items.append(("single", {
                        "name": name, "kind": "single", "section": unit,
                        "ref": row.get("ref", ""), "unit": row.get("unit", ""),
                        "price": row.get("price", ""),
                    }))
        # الترتيب الافتراضي عند ظهور الوحدة: الأكثر استخدامًا أولًا، ثم أبجديًا عند التساوي
        usage = load_test_usage()
        items.sort(
            key=lambda pair: (
                -int(usage.get(canon(pair[1].get("name", "")), 0)),
                canon(pair[1].get("name", "")),
            )
        )
        return items

    def _order_has_groups(self) -> bool:
        return any(self._order_rows.get(gid) for gid in self.order_group_names)

    def _order_selected_count(self) -> int:
        valid_tids = {
            row.get("tid") for rows in self._order_rows.values() for row in rows
        }
        valid_rows = len(self._order_selected_rows & valid_tids)
        valid_panels = sum(
            1 for gid in self._order_selected_panels
            if self._order_group_exists(gid) and self._order_is_panel_group(gid)
        )
        return valid_rows + valid_panels

    def _order_select_unit(self, unit: str):
        if unit not in self._order_units():
            return
        self._order_active_unit = unit
        self._order_refresh_ui(preferred_unit=unit)

    # ---------- بحث التحاليل في صفحة التسجيل: اقتراحات أثناء الكتابة ----------
    @staticmethod
    def _order_search_normalize(text: str) -> str:
        """توحيد النص العربي/الإنجليزي لمقارنة أسماء التحاليل المتشابهة."""
        value = str(text or "").lower()
        value = (
            value.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
            .replace("ة", "ه").replace("ى", "ي")
            .replace("ؤ", "و").replace("ئ", "ي")
        )
        value = re.sub(r"[\u064B-\u065F\u0670\u0640]", "", value)
        return " ".join(value.split())

    @classmethod
    def _order_search_compact(cls, text: str) -> str:
        value = cls._order_search_normalize(text)
        return re.sub(r"[^0-9a-z\u0600-\u06FF]+", "", value)

    @classmethod
    def _order_search_text_score(cls, query_norm: str, query_compact: str,
                                 target_norm: str, target_compact: str):
        """درجة تشابه أقل = اقتراح أفضل، أو None إن لم يوجد تشابه."""
        if not query_compact or not target_compact:
            return None
        if query_compact == target_compact:
            return 0
        if target_compact.startswith(query_compact):
            return 2
        query_words = [w for w in query_norm.split() if w]
        target_words = [w for w in target_norm.split() if w]
        if query_words and all(
            any(word.startswith(q_word) for word in target_words)
            for q_word in query_words
        ):
            return 8
        pos = target_compact.find(query_compact)
        if pos >= 0:
            return 20 + min(pos, 30)
        if query_norm and query_norm in target_norm:
            return 18
        # كل حروف البحث موجودة بالترتيب داخل الاسم (اختصار/كتابة جزئية)
        index = 0
        for ch in target_compact:
            if index < len(query_compact) and ch == query_compact[index]:
                index += 1
        if index == len(query_compact):
            extra = max(0, len(target_compact) - len(query_compact))
            return 60 + min(extra, 50)
        # أخطاء إملائية بسيطة في اسم مشابه
        if len(query_compact) >= 4:
            best = SequenceMatcher(None, query_compact, target_compact).ratio()
            for word in target_words:
                if len(word) >= 3:
                    best = max(
                        best, SequenceMatcher(None, query_compact, word).ratio()
                    )
            if best >= 0.55:
                return 120 + int((1.0 - best) * 40)
        return None

    def _order_search_corpus_items(self) -> list:
        """فهرس ثابت لكل تحاليل المكتبة (اختياري/مجموعات) لأجل البحث السريع."""
        cached = getattr(self, "_order_search_corpus", None)
        if cached is not None:
            return cached
        corpus = []
        seen = set()
        for raw in all_library_items():
            item = dict(raw)
            kind = "panel" if str(item.get("kind") or "single") == "panel" else "single"
            section = str(item.get("section") or "").strip()
            unit = section if section in UNIT_NAMES else (record_unit(section) or "Other")
            if unit not in UNIT_NAMES:
                unit = "Other"
            name = str(item.get("name") or "").strip()
            key = (kind, canon(name))
            if not key[1] or key in seen:
                continue
            seen.add(key)
            item["name"] = name
            item["kind"] = kind
            item["section"] = unit
            extra_names = []
            if kind == "panel":
                try:
                    extra_names = [
                        str(row.get("name") or "").strip()
                        for row in panel_rows(name)
                        if str(row.get("name") or "").strip()
                    ]
                except Exception:
                    extra_names = []
            extra_text = " ".join(extra_names)
            corpus.append({
                "kind": kind,
                "item": item,
                "unit": unit,
                "name": name,
                "name_norm": self._order_search_normalize(name),
                "name_compact": self._order_search_compact(name),
                "extra_norm": self._order_search_normalize(extra_text),
                "extra_compact": self._order_search_compact(extra_text),
                "unit_norm": self._order_search_normalize(unit),
                "unit_compact": self._order_search_compact(unit),
            })
        self._order_search_corpus = corpus
        return corpus

    def _order_search_suggestions(self, query: str, limit: int = 10) -> list:
        query_norm = self._order_search_normalize(query)
        query_compact = self._order_search_compact(query)
        if not query_compact:
            return []
        scored = []
        for order, entry in enumerate(self._order_search_corpus_items()):
            score = self._order_search_text_score(
                query_norm, query_compact,
                entry.get("name_norm", ""), entry.get("name_compact", ""),
            )
            if score is None and entry.get("extra_compact"):
                extra_score = self._order_search_text_score(
                    query_norm, query_compact,
                    entry.get("extra_norm", ""), entry.get("extra_compact", ""),
                )
                if extra_score is not None:
                    score = extra_score + 35
            if score is None and entry.get("unit_compact"):
                unit_score = self._order_search_text_score(
                    query_norm, query_compact,
                    entry.get("unit_norm", ""), entry.get("unit_compact", ""),
                )
                if unit_score is not None:
                    score = unit_score + 180
            if score is not None:
                scored.append((score, order, entry))
        scored.sort(key=lambda row: (row[0], row[1]))
        return [dict(entry) for _score, _order, entry in scored[:limit]]

    def _order_search_entry_selected(self, entry: dict) -> bool:
        try:
            if entry.get("kind") == "panel":
                return self._order_panel_group(entry.get("name", "")) is not None
            _gid, row = self._order_find_single_row(
                entry.get("unit", ""), entry.get("name", "")
            )
            return row is not None
        except Exception:
            return False

    def _ensure_order_search_popup(self):
        popup = getattr(self, "_order_search_popup", None)
        try:
            if popup is not None and popup.winfo_exists():
                return popup
        except Exception:
            pass
        parent = getattr(self, "_register_outer", None)
        if parent is None:
            return None
        popup = tk.Frame(
            parent, bg="#1F242B", highlightthickness=1,
            highlightbackground="#4DA3FF", bd=0,
        )
        listbox = tk.Listbox(
            popup, bg="#1F242B", fg="#E6E6E6",
            selectbackground="#1F4E78", selectforeground="#FFFFFF",
            activestyle="none", highlightthickness=0, bd=0,
            font=FT(10), exportselection=False, takefocus=False,
        )
        listbox.pack(fill="both", expand=True)
        listbox.bind("<ButtonRelease-1>", self._on_order_search_click)
        self._order_search_popup = popup
        self._order_search_listbox = listbox
        return popup

    def _hide_order_search_popup(self, _event=None):
        popup = getattr(self, "_order_search_popup", None)
        try:
            if popup is not None and popup.winfo_exists():
                popup.place_forget()
        except Exception:
            pass
        self._order_search_results = []
        return "break" if _event is not None else None

    def _show_order_search_popup(self, results: list):
        popup = self._ensure_order_search_popup()
        listbox = getattr(self, "_order_search_listbox", None)
        entry = getattr(self, "reg_search_entry", None)
        outer = getattr(self, "_register_outer", None)
        if popup is None or listbox is None or entry is None or outer is None:
            return
        listbox.delete(0, "end")
        if not results:
            listbox.insert("end", T("لا توجد نتائج مطابقة"))
            listbox.itemconfig(0, foreground="#8A94A6")
            listbox.configure(height=1, selectmode="browse")
        else:
            for index, item in enumerate(results):
                name = str(item.get("name") or "")
                kind_suffix = f" ({T('مجموعة')})" if item.get("kind") == "panel" else ""
                selected = self._order_search_entry_selected(item)
                mark = "✓ " if selected else ""
                listbox.insert(
                    "end",
                    f" {mark}{name}{kind_suffix}  —  {item.get('unit', '')}",
                )
                listbox.itemconfig(
                    index, foreground=("#4DA3FF" if selected else "#E6E6E6")
                )
            listbox.configure(height=min(10, len(results)), selectmode="browse")
            listbox.selection_clear(0, "end")
            listbox.selection_set(0)
            listbox.activate(0)
        try:
            outer.update_idletasks()
            popup.update_idletasks()
            x = entry.winfo_rootx() - outer.winfo_rootx()
            y = entry.winfo_rooty() - outer.winfo_rooty() + entry.winfo_height() + 2
            width = max(entry.winfo_width(), 520)
            outer_width = outer.winfo_width()
            if outer_width > 200:
                x = max(8, min(x, max(8, outer_width - width - 8)))
            height = popup.winfo_reqheight() + 6
            popup.place(x=x, y=y, width=width, height=height)
            popup.lift()
        except Exception:
            pass

    def _on_order_search_changed(self):
        if getattr(self, "_order_search_syncing", False):
            return
        try:
            query = self.reg_search_var.get().strip()
        except Exception:
            query = ""
        if not query:
            self._hide_order_search_popup()
            return
        self._order_search_results = self._order_search_suggestions(query)
        self._show_order_search_popup(self._order_search_results)

    def _set_order_search_text(self, text: str):
        self._order_search_syncing = True
        try:
            self.reg_search_var.set(text)
        finally:
            self._order_search_syncing = False

    def _on_order_search_move(self, delta: int):
        results = getattr(self, "_order_search_results", [])
        listbox = getattr(self, "_order_search_listbox", None)
        if not results or listbox is None:
            return "break"
        try:
            if not listbox.winfo_ismapped():
                self._show_order_search_popup(results)
        except Exception:
            pass
        count = len(results)
        selection = listbox.curselection()
        index = selection[0] if selection else (0 if delta > 0 else count - 1)
        index = max(0, min(count - 1, index + delta))
        listbox.selection_clear(0, "end")
        listbox.selection_set(index)
        listbox.activate(index)
        listbox.see(index)
        return "break"

    def _on_order_search_click(self, event):
        listbox = getattr(self, "_order_search_listbox", None)
        if listbox is None:
            return "break"
        try:
            index = listbox.nearest(event.y)
        except Exception:
            return "break"
        if 0 <= index < len(getattr(self, "_order_search_results", [])):
            self._order_search_choose(index)
        return "break"

    def _on_order_search_enter(self, _event=None):
        results = getattr(self, "_order_search_results", [])
        listbox = getattr(self, "_order_search_listbox", None)
        if not results or listbox is None:
            return "break"
        selection = listbox.curselection()
        index = selection[0] if selection else 0
        self._order_search_choose(index)
        return "break"

    def _order_search_choose(self, index: int):
        results = getattr(self, "_order_search_results", [])
        if not (0 <= index < len(results)):
            return
        entry = results[index]
        name = str(entry.get("name") or "").strip()
        kind = str(entry.get("kind") or "single")
        unit = str(entry.get("unit") or "").strip()
        item = dict(entry.get("item") or {})
        if not name:
            return
        already_selected = self._order_search_entry_selected(entry)
        self._hide_order_search_popup()
        self._set_order_search_text("")
        if unit and unit != getattr(self, "_order_active_unit", ""):
            self._order_select_unit(unit)
        if not already_selected:
            self._order_toggle_catalog_item(kind, item)
        else:
            try:
                if kind == "panel":
                    self._order_focus_gid = self._order_panel_group(name) or self._order_focus_gid
                else:
                    gid, _row = self._order_find_single_row(unit, name)
                    self._order_focus_gid = gid or self._order_focus_gid
                self.order_status_lbl.configure(
                    text=T(f"التحليل «{name}» محدد بالفعل في طلب وحدة {unit}.")
                )
            except Exception:
                pass
        try:
            button = self._order_catalog_buttons.get((kind, canon(name)))
            if button is not None:
                self.after_idle(lambda btn=button: self._order_scroll_to_button(btn))
        except Exception:
            pass
        try:
            self.reg_search_entry.focus_set()
        except Exception:
            pass

    def _order_scroll_to_button(self, button):
        """تمرير صندوق التحاليل لإظهار زر التحليل المختار من البحث."""
        canvas = getattr(self._order_scroll, "_parent_canvas", None)
        if canvas is None or button is None:
            return
        try:
            if not button.winfo_exists():
                return
            self.update_idletasks()
            bbox = canvas.bbox("all")
            if not bbox:
                return
            view_top = canvas.canvasy(0)
            top = button.winfo_rooty() - canvas.winfo_rooty() + view_top
            bottom = top + button.winfo_height()
            view_height = canvas.winfo_height()
            if view_height <= 1:
                return
            content_height = max(1, bbox[3] - bbox[1])
            if top < view_top:
                canvas.yview_moveto(max(0.0, top / content_height))
            elif bottom > view_top + view_height:
                canvas.yview_moveto(
                    max(0.0, (bottom - view_height) / content_height)
                )
        except Exception:
            pass

    def _on_order_search_outside_click(self, event):
        popup = getattr(self, "_order_search_popup", None)
        try:
            if popup is None or not popup.winfo_exists() or not popup.winfo_ismapped():
                return
        except Exception:
            return
        widget = getattr(event, "widget", None)
        path = str(widget) if widget is not None else ""
        for target in (
            getattr(self, "reg_search_entry", None),
            popup,
            getattr(self, "_order_search_listbox", None),
        ):
            if target is None:
                continue
            try:
                target_path = str(target)
                if widget is target or path == target_path or path.startswith(target_path + "."):
                    return
            except Exception:
                continue
        self._hide_order_search_popup()

    def _on_order_search_root_configure(self, event):
        if getattr(event, "widget", None) is not self:
            return
        self._hide_order_search_popup()

    def _order_tab_label(self, unit: str) -> str:
        count = self._order_unit_item_count(unit)
        return f"{unit} ({count})" if count else unit

    def _order_update_unit_tab_label(self, unit: str):
        btn = self._order_tab_buttons.get(unit)
        if btn is None:
            return
        try:
            btn.configure(text=self._order_tab_label(unit))
        except Exception:
            pass

    def _order_render_tabs(self, units: list, active: str):
        # تُبنى أزرار التبويبات مرة واحدة ثم يُحدَّث شكلها/نصها فقط (بدون إعادة إنشاء)
        if set(self._order_tab_buttons.keys()) != set(units):
            for widget in list(self._order_tabs_frame.winfo_children()):
                try:
                    widget.destroy()
                except Exception:
                    pass
            self._order_tab_buttons = {}
            columns = 5
            for col in range(columns):
                self._order_tabs_frame.grid_columnconfigure(col, weight=1, uniform="order_tab_cols")
            for idx, unit in enumerate(units):
                row, col = divmod(idx, columns)
                btn = ctk.CTkButton(
                    self._order_tabs_frame,
                    text=unit,
                    height=26,
                    corner_radius=4,
                    border_width=1,
                    font=F(9, True),
                    command=lambda u=unit: self._order_select_unit(u),
                )
                btn.grid(row=row, column=col, sticky="ew", padx=2, pady=1)
                self._order_tab_buttons[unit] = btn
        for unit, btn in self._order_tab_buttons.items():
            is_active = unit == active
            try:
                btn.configure(
                    text=self._order_tab_label(unit),
                    border_color=("#4DA3FF" if is_active else "#3D4652"),
                    fg_color=("#1F4E78" if is_active else "#2A3038"),
                    hover_color=("#275F8F" if is_active else "#363E49"),
                    text_color=("#FFFFFF" if is_active else "#C9D1D9"),
                )
            except Exception:
                pass

    def _order_scroll_to_top(self):
        """إرجاع صندوق التحاليل إلى أعلى القائمة عند تغيير الوحدة أو إعادة العرض."""
        canvas = getattr(self._order_scroll, "_parent_canvas", None)
        if canvas is None:
            return
        try:
            canvas.yview_moveto(0.0)
        except Exception:
            pass

        def reset_after_layout():
            try:
                if not canvas.winfo_exists():
                    return
                bbox = canvas.bbox("all")
                if bbox:
                    canvas.configure(scrollregion=bbox)
                canvas.yview_moveto(0.0)
            except Exception:
                pass

        try:
            self.after_idle(reset_after_layout)
        except Exception:
            pass

    def _order_render_content(self, unit: str):
        self._order_scroll_to_top()
        for widget in list(self._order_scroll.winfo_children()):
            try:
                widget.destroy()
            except Exception:
                pass
        self._order_row_buttons = {}
        self._order_panel_buttons = {}
        self._order_rows_by_tid = {}
        self._order_catalog_buttons = {}
        columns = 5
        for col in range(columns):
            self._order_scroll.grid_columnconfigure(col, weight=1, uniform="order_item_cols")
        items = self._order_catalog_for_unit(unit) if unit else []
        if not items:
            ctk.CTkLabel(
                self._order_scroll,
                text=T("لا توجد تحاليل في هذه الوحدة."),
                font=F(12), text_color="#8A94A6", justify="center",
            ).grid(row=0, column=0, columnspan=columns, padx=20, pady=60, sticky="nsew")
            return
        # معرفة التحاليل المختارة حاليًا في الطلب (الفردية داخل مجموعة الوحدة، والمجموعات في مجموعات مستقلة)
        gid_unit = self._find_order_group_by_title(unit)
        unit_rows_by_key: dict = {}
        if gid_unit and not self._order_is_panel_group(gid_unit):
            for test_row in self._order_rows.get(gid_unit) or []:
                unit_rows_by_key[canon(test_row.get("name", ""))] = test_row
        panel_groups_by_key: dict = {}
        for gid, title in list(self.order_group_names.items()):
            if self._order_is_panel_group(gid) and self._order_rows.get(gid):
                panel_groups_by_key[canon(title)] = gid
        for idx, (kind, item) in enumerate(items):
            row, col = divmod(idx, columns)
            name = str(item.get("name") or "").strip()
            key = canon(name)
            gid = None
            tid = None
            if kind == "panel":
                gid = panel_groups_by_key.get(key)
                selected = gid is not None
            else:
                test_row = unit_rows_by_key.get(key)
                selected = test_row is not None
                if test_row is not None:
                    tid = test_row.get("tid")
                    gid = gid_unit
                    self._order_rows_by_tid[tid] = (gid, test_row)
            # نستخدم tk.Button العادي لأنه أخف بكثير من CTkButton عند تحديث عشرات الأزرار
            btn = tk.Button(
                self._order_scroll,
                text=self._order_wrap_button_text(name, max_chars=24),
                font=FT(9, True),
                justify="center",
                anchor="center",
                padx=4, pady=2,
                relief="flat", overrelief="flat", bd=0,
                highlightthickness=1,
                cursor="hand2", takefocus=False,
                command=lambda k=kind, it=dict(item): self._order_toggle_catalog_item(k, it),
            )
            self._order_style_item_button(btn, selected)
            self._order_catalog_buttons[(kind, key)] = btn
            if selected:
                if kind == "panel" and gid:
                    self._order_panel_buttons[gid] = btn
                elif kind == "single" and tid:
                    self._order_row_buttons[tid] = btn
            btn.grid(row=row, column=col, sticky="nsew", padx=2, pady=2)

    def _order_refresh_ui(self, preferred_unit: str = ""):
        if not hasattr(self, "_order_tabs_frame") or not hasattr(self, "_order_scroll"):
            return
        units = self._order_units()
        unit = preferred_unit if preferred_unit in units else getattr(self, "_order_active_unit", "")
        if unit not in units:
            unit = units[0] if units else ""
        self._order_active_unit = unit
        if unit:
            try:
                if self.reg_unit_var.get() != unit:
                    self.reg_unit_var.set(unit)
            except Exception:
                pass
        self._order_render_tabs(units, unit)
        self._order_render_content(unit)

    def _order_toggle_catalog_item(self, kind: str, item: dict):
        """تحديد/إلغاء تحديد زر تحليل من تبويب الوحدة.

        التحديد يعني إضافة التحليل إلى الطلب (نص الزر أزرق)، وإلغاء التحديد يحذفه من الطلب.
        يتم تحديث زر التحليل فقط دون إعادة بناء كل أزرار الوحدة (سريع).
        """
        name = str(item.get("name") or "").strip()
        if not name:
            return
        section = str(item.get("section") or "").strip()
        unit = section if section in UNIT_NAMES else (record_unit(section) or self._order_active_unit)
        if unit not in UNIT_NAMES:
            unit = self._order_active_unit
        key = canon(name)
        btn = self._order_catalog_buttons.get((kind, key))

        def set_status(message):
            try:
                self.order_status_lbl.configure(text=T(message))
            except Exception:
                pass

        if kind == "panel":
            gid = self._order_panel_group(name)
            if gid:
                self._order_drop_group(gid)
                self._order_panel_buttons.pop(gid, None)
                self._order_style_item_button(btn, False)
                self._order_update_unit_tab_label(unit)
                set_status(f"تم إلغاء تحديد المجموعة: {name}")
                return
            add_item = dict(item)
            add_item["kind"] = "panel"
            add_item["section"] = unit
            if self._order_add_catalog_item(add_item, refresh=False):
                pgid = self._order_panel_group(name)
                if pgid:
                    self._order_panel_buttons[pgid] = btn
                self._order_style_item_button(btn, True)
                self._order_update_unit_tab_label(unit)
            return

        gid, test_row = self._order_find_single_row(unit, name)
        if test_row is not None:
            try:
                self._order_rows.get(gid, []).remove(test_row)
            except ValueError:
                pass
            tid = test_row.get("tid")
            self._order_selected_rows.discard(tid)
            self._order_row_buttons.pop(tid, None)
            if not self._order_rows.get(gid):
                self._order_drop_group(gid)
            self._order_style_item_button(btn, False)
            self._order_update_unit_tab_label(unit)
            set_status(f"تم إلغاء تحديد التحليل: {name}")
            return
        add_item = dict(item)
        add_item["kind"] = "single"
        add_item["section"] = unit
        if self._order_add_catalog_item(add_item, refresh=False):
            gid2, added_row = self._order_find_single_row(unit, name)
            if added_row is not None:
                self._order_row_buttons[added_row.get("tid")] = btn
            self._order_style_item_button(btn, True)
            self._order_update_unit_tab_label(unit)

    def _order_add_catalog_item(self, item: dict, refresh: bool = True) -> bool:
        """إضافة تحليل فردي أو مجموعة من كتالوج التحاليل إلى طلب التسجيل.

        الفردي يُضاف إلى سجل وحدته، والمجموعة تُحفظ في رأس مجموعة مستقل.
        """
        name = str(item.get("name") or "").strip()
        if not name:
            return False
        kind = str(item.get("kind") or "single")
        section = str(item.get("section") or "").strip() or self.reg_unit_var.get().strip()
        if section not in UNIT_NAMES:
            section = record_unit(section) or section

        if kind == "panel":
            gid = self._order_panel_group(name) or self._find_order_group_by_title(name)
            if gid:
                if self._order_rows.get(gid):
                    self._order_selected_panels.add(gid)
                self._order_focus_gid = gid
                unit = record_unit(name) or section
                if refresh:
                    self._order_refresh_ui(preferred_unit=unit)
                self.order_status_lbl.configure(
                    text=T(f"المجموعة موجودة بالفعل في الطلب: {name}")
                )
                return False
            rows = panel_rows(name)
            if not rows:
                self.order_status_lbl.configure(
                    text=T(f"لا توجد تحاليل فرعية محفوظة للمجموعة: {name}")
                )
                return False
            gid = self._order_create_group(name)
            for row in rows:
                self._order_insert_test(
                    gid, row.get("name", ""), row.get("ref", ""), row.get("unit", ""), "",
                    selected=False,
                )
            self._order_selected_panels.add(gid)
            self._order_focus_gid = gid
            unit = record_unit(name) or section
            if refresh:
                self._order_refresh_ui(preferred_unit=unit)
            self.order_status_lbl.configure(
                text=T(
                    f"تمت إضافة المجموعة: {name} ({len(rows)} تحليل - وحدة {unit}) "
                    "في سجل مستقل."
                )
            )
            self.log(f"تمت إضافة مجموعة الطلب '{name}' إلى وحدة {unit} ({len(rows)} تحليل).")
            bump_test_usage(name)
            return True

        # تحليل فردي: لا يُضاف أبدًا إلى رأس مجموعة، بل إلى سجل الوحدة.
        gid = self._order_group_for_unit(section)
        existing = {
            canon(row.get("name", "")) for row in (self._order_rows.get(gid) or [])
        }
        if canon(name) in existing:
            self._order_focus_gid = gid
            if refresh:
                self._order_refresh_ui(preferred_unit=self._order_unit_of_group(gid))
            self.order_status_lbl.configure(
                text=T(f"التحليل موجود بالفعل في سجل وحدة {section}: {name}")
            )
            return False
        ref_val = str(item.get("ref") or item.get("ref_male") or "")
        self._order_insert_test(
            gid, name, ref_val, str(item.get("unit") or ""),
            str(item.get("price") or ""),
        )
        self._order_focus_gid = gid
        unit = self._order_unit_of_group(gid)
        if refresh:
            self._order_refresh_ui(preferred_unit=unit)
        self.order_status_lbl.configure(
            text=T(f"تمت إضافة {name} إلى سجل وحدة {unit}.")
        )
        self.log(f"تمت إضافة التحليل '{name}' إلى طلب وحدة {unit}.")
        bump_test_usage(name)
        return True

    def _order_insert_test(self, group_iid, name, ref="", unit="", price="", selected=True):
        name = str(name or "").strip()
        if not name or group_iid not in self._order_rows:
            return
        self._order_row_seq += 1
        row = {
            "tid": f"r{self._order_row_seq}",
            "name": name,
            "ref": str(ref or "").strip(),
            "unit": str(unit or "").strip(),
            "price": str(price or "").strip(),
        }
        self._order_rows[group_iid].append(row)
        if selected:
            self._order_selected_rows.add(row["tid"])

    def _selected_order_group(self):
        active = getattr(self, "_order_active_unit", "")
        # 0) آخر تحليل/مجموعة تم تحديدها من الأزرار
        focus = getattr(self, "_order_focus_gid", "")
        if focus and self._order_group_exists(focus):
            return focus
        # 1) المحدد داخل صفحة الوحدة المعروضة حاليًا
        for entry in self._order_items_for_unit(active):
            if entry[0] == "panel" and entry[1] in self._order_selected_panels:
                return entry[1]
            if entry[0] == "row" and entry[2].get("tid") in self._order_selected_rows:
                return entry[1]
        # 2) أي عنصر محدد في الوحدات الأخرى
        for unit in self._order_units():
            if unit == active:
                continue
            for entry in self._order_items_for_unit(unit):
                if entry[0] == "panel" and entry[1] in self._order_selected_panels:
                    return entry[1]
                if entry[0] == "row" and entry[2].get("tid") in self._order_selected_rows:
                    return entry[1]
        # 3) بدون تحديد: أول مجموعة في الوحدة المعروضة ثم أي مجموعة في الطلب
        for entry in self._order_items_for_unit(active):
            return entry[1]
        for gid in self.order_group_names:
            if self._order_rows.get(gid):
                return gid
        return None

    def _order_rows_for_group(self, gid) -> list:
        rows = []
        for row in self._order_rows.get(gid) or []:
            rows.append((
                row.get("name", ""), "",
                row.get("ref", ""), row.get("unit", ""), row.get("price", ""),
            ))
        return rows

    def _order_groups(self) -> list:
        return [
            (gid, self.order_group_names.get(gid, ""))
            for gid in self.order_group_names
            if self._order_rows.get(gid)
        ]

    def _order_drop_group(self, gid):
        """حذف مجموعة من الطلب مع كل بياناتها المرتبطة (بدون حذف سجلات قاعدة البيانات)."""
        self.order_group_names.pop(gid, None)
        rows = self._order_rows.pop(gid, None) or []
        self._order_saved_ids.pop(gid, None)
        self._order_lab_codes.pop(gid, None)
        self._order_barcode_printed.discard(gid)
        self._order_selected_panels.discard(gid)
        if getattr(self, "_order_focus_gid", "") == gid:
            self._order_focus_gid = ""
        for row in rows:
            self._order_selected_rows.discard(row.get("tid"))

    def _order_find_row(self, tid):
        for gid, rows in self._order_rows.items():
            for row in rows:
                if row.get("tid") == tid:
                    return gid, row
        return None

    def _order_remove_selected(self):
        panel_targets = list(self._order_selected_panels)
        row_targets = list(self._order_selected_rows)
        if not panel_targets and not row_targets:
            messagebox.showwarning(
                T("تنبيه"),
                T("حدد تحليلًا أو أكثر بالنقر على أزراره (يتحول النص إلى الأزرق) ثم اضغط «حذف المحدد»."),
                parent=self,
            )
            return
        removed = 0
        for gid in panel_targets:
            if self._order_group_exists(gid):
                self._order_drop_group(gid)
                removed += 1
            else:
                self._order_selected_panels.discard(gid)
        for tid in row_targets:
            found = self._order_find_row(tid)
            if found is None:
                self._order_selected_rows.discard(tid)
                continue
            gid, row = found
            try:
                self._order_rows.get(gid, []).remove(row)
            except ValueError:
                pass
            self._order_selected_rows.discard(tid)
            removed += 1
        # حذف المجموعات التي فرغت من التحاليل
        for gid in list(self.order_group_names.keys()):
            if not self._order_rows.get(gid):
                self._order_drop_group(gid)
        # تنظيف أي تحديد لمجموعات/صفوف لم تعد موجودة
        self._order_selected_panels &= {
            gid for gid in self.order_group_names if self._order_is_panel_group(gid)
        }
        valid_tids = {
            row.get("tid") for rows in self._order_rows.values() for row in rows
        }
        self._order_selected_rows &= valid_tids
        if getattr(self, "_order_focus_gid", "") and not self._order_group_exists(self._order_focus_gid):
            self._order_focus_gid = ""
        self._order_refresh_ui()
        try:
            self.order_status_lbl.configure(text=T(f"تم حذف {removed} عنصر من الطلب."))
        except Exception:
            pass

    def _reset_registration_order(self, message: str = "", close_barcode: bool = True):
        """تفريغ طلب التحاليل بالكامل مع مسح حالة الحفظ والتحديد."""
        # إغلاق نافذة أكواد الباركود لأن الطلب لم يعد موجودًا
        # (تُبقى مفتوحة إذا اختار المستخدم طباعة الباركود بعد الحفظ)
        if close_barcode:
            try:
                if self._barcode_win is not None and self._barcode_win.winfo_exists():
                    self._barcode_win.destroy()
            except Exception:
                pass
            self._barcode_win = None
        self.order_group_names.clear()
        self._order_rows.clear()
        self._order_saved_ids.clear()
        self._order_lab_codes.clear()
        self._order_barcode_printed.clear()
        self._order_selected_rows.clear()
        self._order_selected_panels.clear()
        self._order_row_buttons.clear()
        self._order_panel_buttons.clear()
        self._order_rows_by_tid.clear()
        self._order_catalog_buttons.clear()
        self._order_focus_gid = ""
        try:
            self._hide_order_search_popup()
            self._set_order_search_text("")
        except Exception:
            pass
        self._order_refresh_ui()
        try:
            self.order_status_lbl.configure(text=T(message))
        except Exception:
            pass

    def _clear_registration_patient(self):
        """مسح بيانات المريض من صفحة التسجيل استعدادًا لمريض جديد."""
        for entry in (self.reg_entries or {}).values():
            try:
                entry.delete(0, "end")
                self._restore_placeholder(entry)
            except Exception:
                pass
        try:
            self.reg_sex_seg.set(self._sex_label("F"))
        except Exception:
            pass
        self._patient_source = "register"

    def _fill_registration_patient(self, patient: dict):
        """ملء حقول بيانات المريض في صفحة التسجيل من قاموس بيانات محفوظ."""
        patient = dict(patient or {})
        for key in (
            "patient_name", "patient_no", "lab_no", "national_id",
            "age", "sex", "location", "doctor", "lab_manager",
        ):
            entry = (self.reg_entries or {}).get(key)
            if entry is None:
                continue
            value = str(patient.get(key) or "").strip()
            try:
                entry.delete(0, "end")
                if value:
                    self._set_entry_text(entry, value)
                else:
                    self._restore_placeholder(entry)
            except Exception:
                pass
        try:
            self._sync_reg_sex_from_entry()
        except Exception:
            pass
        self._patient_source = "register"

    def _records_for_same_order(self, rec: dict) -> list:
        """كل سجلات الطلب المحفوظ معًا (نفس رقم الفاتورة) للسجل المحدد."""
        records = [rec]
        patient = dict(rec.get("patient") or {})
        invoice = str(patient.get("invoice_no") or "").strip()
        patient_no = str(patient.get("patient_no") or "").strip()
        if not invoice or not patient_no:
            return records
        try:
            history = self.db.get_patient_history(patient_no)
        except Exception:
            history = []
        sibling_ids = []
        for row in history:
            if str(row.get("invoice_no") or "").strip() != invoice:
                continue
            try:
                rid = int(row.get("id") or 0)
            except Exception:
                continue
            if rid > 0 and rid not in sibling_ids:
                sibling_ids.append(rid)
        selected_id = int(rec.get("id") or 0)
        if selected_id and selected_id not in sibling_ids:
            sibling_ids.append(selected_id)
        if len(sibling_ids) <= 1:
            return records
        try:
            full_map = self.db.get_reports(sibling_ids)
        except Exception:
            full_map = {}
        ordered = [full_map[rid] for rid in sorted(full_map) if full_map.get(rid)]
        if not ordered:
            return records
        if selected_id and selected_id not in {int(r.get("id") or 0) for r in ordered}:
            ordered.append(rec)
        return ordered

    def restore_registration_from_record(self, rec: dict) -> bool:
        """إرجاع طلب المريض المحفوظ إلى صفحة التسجيل كما بعد الحفظ وقبل التفريغ."""
        if not rec:
            return False
        patient = dict(rec.get("patient") or {})
        if self._order_has_groups():
            if not messagebox.askyesno(
                T("تعديل البيانات"),
                T("يوجد طلب حالي في صفحة التسجيل. هل تريد استبداله بطلب المريض المحدد؟"),
                parent=self,
            ):
                return False
        records = self._records_for_same_order(rec)
        self._reset_registration_order("")
        self._clear_registration_patient()
        self._fill_registration_patient(patient)
        restored_gids = []
        gid_by_record = {}
        for full in records:
            tpl_name = str(full.get("template") or "").strip()
            rows = full.get("rows") or []
            kind, panel_name = sheet_kind(tpl_name)
            if kind == "panel":
                title = panel_name or tpl_name or "Panel"
                existing = self._find_order_group_by_title(title)
                if existing and self._order_is_panel_group(existing):
                    gid = existing
                else:
                    gid = self._order_create_group(title)
                current_names = {
                    canon(r.get("name", "")) for r in (self._order_rows.get(gid) or [])
                }
                for row in rows:
                    vals = (list(row) + ["", "", "", "", ""])[:5]
                    name = str(vals[0] or "").strip()
                    if not name or canon(name) in current_names:
                        continue
                    self._order_insert_test(
                        gid, name, vals[2], vals[3], vals[4], selected=False
                    )
                    current_names.add(canon(name))
                self._order_selected_panels.add(gid)
            else:
                unit = record_unit(tpl_name) or tpl_name or (
                    UNIT_NAMES[0] if UNIT_NAMES else "Other"
                )
                gid = self._order_group_for_unit(unit)
                current_names = {
                    canon(r.get("name", "")) for r in (self._order_rows.get(gid) or [])
                }
                for row in rows:
                    vals = (list(row) + ["", "", "", "", ""])[:5]
                    name = str(vals[0] or "").strip()
                    if not name or canon(name) in current_names:
                        continue
                    self._order_insert_test(gid, name, vals[2], vals[3], vals[4])
                    current_names.add(canon(name))
            rid = int(full.get("id") or 0)
            if rid:
                self._order_saved_ids[gid] = rid
                gid_by_record[rid] = gid
            code = str((full.get("patient") or {}).get("lab_no") or "").strip()
            if code:
                self._order_lab_codes[gid] = code
            restored_gids.append(gid)
        try:
            selected_rid = int(rec.get("id") or 0)
        except Exception:
            selected_rid = 0
        target_gid = gid_by_record.get(selected_rid) or (restored_gids[0] if restored_gids else "")
        self._order_focus_gid = target_gid
        preferred = self._order_unit_of_group(target_gid) if target_gid else (
            UNIT_NAMES[0] if UNIT_NAMES else ""
        )
        self._order_active_unit = preferred
        self._order_refresh_ui(preferred_unit=preferred)
        patient_label = patient.get("patient_name") or patient.get("patient_no") or "-"
        try:
            self.order_status_lbl.configure(
                text=T(f"تم تحميل طلب المريض: {patient_label} — عدّل البيانات ثم اضغط «حفظ الطلب».")
            )
        except Exception:
            pass
        try:
            self.main_tabs.set(self.register_tab_name)
        except Exception:
            pass
        try:
            self._on_main_tab_changed()
        except Exception:
            pass
        self.log(
            f"تم فتح طلب المريض '{patient_label}' في صفحة التسجيل لتعديل البيانات "
            f"({len(restored_gids)} مجموعة/وحدة، السجل رقم {rec.get('id', '-')})."
        )
        return True

    def _clear_registration_order(self):
        if not self._order_has_groups():
            self._reset_registration_order("")
            self._clear_registration_patient()
            messagebox.showinfo(
                T("تفريغ الطلب"),
                T("صندوق التحاليل فارغ بالفعل، وتم تفريغ بيانات المريض."),
                parent=self,
            )
            return
        if not messagebox.askyesno(
            T("تفريغ الطلب"),
            T("هل تريد حذف كل التحاليل وبيانات المريض من النموذج الحالي؟"),
            parent=self,
        ):
            return
        self._reset_registration_order("تم تفريغ الطلب وبيانات المريض.")
        self._clear_registration_patient()

    # ---------- باركود الوحدات: كود مستقل لكل وحدة/مجموعة ----------
    def _barcode_plan_groups(self) -> list:
        """مجموعات الطلب التي تحتوي تحاليل فعلية (وحدة أو مجموعة)."""
        return self._order_groups()

    def _generate_lab_code(self, reserved=None) -> str:
        """حجز كود باركود/رقم معمل فريد مطلقًا من قاعدة البيانات المشتركة.

        الحجز يتم داخل معاملة كتابة فورية (BEGIN IMMEDIATE) في جدول lab_codes،
        لذلك لا يمكن لجهازين أو نافذتين الحصول على الكود نفسه، ولا يُعاد استخدام
        أي كود حتى لو حُذف السجل أو أُعيد إنشاء ملف العداد المحلي.
        """
        try:
            import lab_barcode as barcode_mod
        except Exception as exc:
            self.log(f"تعذر توليد باركود تلقائي (وحدة الباركود غير متاحة): {exc}")
            return ""
        used = {
            str(code).strip() for code in (reserved or []) if str(code).strip()
        }
        prefix = barcode_mod.current_prefix()
        try:
            code = self.db.reserve_lab_code(prefix=prefix, extra_used=used)
        except Exception as exc:
            self.log(f"تعذر حجز كود باركود فريد: {exc}")
            return ""
        # مواءمة العداد المحلي مع آخر رقم محجوز في القاعدة (للتوافق مع أي استخدام قديم)
        try:
            barcode_mod.bump_counter(prefix, barcode_mod.code_seq(code, prefix))
        except Exception:
            pass
        return code

    def _apply_order_lab_codes(self, codes: dict):
        """تحديث أكواد وحدات الطلب بعد الطباعة من نافذة الباركود."""
        if not isinstance(codes, dict):
            return
        for gid, code in codes.items():
            try:
                if self._order_group_exists(gid):
                    self._order_lab_codes[gid] = str(code)
            except Exception:
                continue
        if self._order_lab_codes:
            summary = " | ".join(
                f"{self.order_group_names.get(gid, '-')}: {code}"
                for gid, code in self._order_lab_codes.items()
                if self._order_group_exists(gid)
            )
            try:
                self.order_status_lbl.configure(text=T(f"أكواد الوحدات — {summary}"))
            except Exception:
                pass

    def _on_order_label_printed(self, gid, code: str):
        """تسجيل أن ملصق هذه المجموعة طُبع فعليًا مع حفظ كودها الفريد."""
        text = str(code or "").strip()
        if text:
            self._order_lab_codes[gid] = text
        self._order_barcode_printed.add(gid)

    def _on_barcode_window_closed(self):
        self._barcode_win = None

    def print_order_barcodes(self):
        """فتح واجهة طباعة الملصقات ببيانات المريض ووحدات الطلب الحالية."""
        groups = self._barcode_plan_groups()
        if not groups:
            messagebox.showwarning(
                T("طباعة كود"),
                T("أضف تحليلًا واحدًا على الأقل إلى الطلب أولًا."),
                parent=self,
            )
            return

        patient = self._collect_registration_patient()
        patient["last_test_date"] = self._patient_last_test_date(patient)
        patient_name = str(patient.get("patient_name") or "").strip()
        patient_no = str(patient.get("patient_no") or "").strip()
        if not patient_name:
            messagebox.showwarning(
                T("طباعة كود"),
                T("يجب كتابة اسم المريض قبل طباعة الكود."),
                parent=self,
            )
            try:
                self.reg_entries["patient_name"].focus_set()
            except Exception:
                pass
            return
        if not patient_no:
            messagebox.showwarning(
                T("طباعة كود"),
                T("يجب كتابة رقم المريض قبل طباعة الكود؛ فهو الذي يُطبع على الملصق."),
                parent=self,
            )
            try:
                self.reg_entries["patient_no"].focus_set()
            except Exception:
                pass
            return

        payload = []
        for gid, title in groups:
            if self._order_is_panel_group(gid):
                # المجموعة تُطبع باسمها فقط دون أسماء التحاليل الداخلية
                group_title = str(title or "").strip()
                test_names = [group_title] if group_title else []
            else:
                test_names = [
                    str(row.get("name") or "").strip()
                    for row in (self._order_rows.get(gid) or [])
                    if str(row.get("name") or "").strip()
                ]
            payload.append({
                "gid": gid,
                "title": title,
                "unit": record_unit(title) or title,
                "tests": test_names,
            })
        codes = {
            gid: code for gid, code in self._order_lab_codes.items()
            if self._order_group_exists(gid)
        }
        try:
            from lab_barcode_ui import BarcodeLabelWindow
        except Exception as exc:
            messagebox.showerror(
                T("طباعة كود"),
                T(f"تعذر تحميل واجهة الباركود:\n{exc}"),
                parent=self,
            )
            return

        win = self._barcode_win
        if win is not None:
            try:
                if win.winfo_exists():
                    win.refresh_data(
                        patient, payload, codes,
                        printed_gids=self._order_barcode_printed,
                    )
                    win.deiconify()
                    win.lift()
                    win.focus_force()
                    return
            except Exception:
                self._barcode_win = None
        try:
            self._barcode_win = BarcodeLabelWindow(
                self,
                patient=patient,
                groups=payload,
                codes=codes,
                printed_gids=self._order_barcode_printed,
                code_allocator=self._generate_lab_code,
                on_codes_changed=self._apply_order_lab_codes,
                on_label_printed=self._on_order_label_printed,
                on_status=self.log,
                on_close=self._on_barcode_window_closed,
                tr=T,
            )
        except Exception as exc:
            self._barcode_win = None
            messagebox.showerror(
                T("خطأ"),
                T(f"تعذر فتح واجهة طباعة الباركود:\n{exc}"),
                parent=self,
            )

    def _patient_last_test_date(self, patient: dict) -> str:
        """تاريخ آخر تحليل مسجل لهذا المريض (YYYY-MM-DD) لبطاقة بيانات المريض."""
        try:
            pno = str((patient or {}).get("patient_no") or "").strip()
            records = self.db.get_patient_history(pno) if pno else []
            if not records:
                nid = str((patient or {}).get("national_id") or "").strip()
                if nid:
                    candidates = self.db.search(number=nid, order="newest") or []
                    records = [
                        rec for rec in candidates
                        if str(rec.get("national_id") or "").strip() == nid
                    ]
            if not records:
                return ""
            return str(records[0].get("created_at") or "").strip()[:10]
        except Exception:
            return ""

    def _collect_registration_patient(self) -> dict:
        user = self.current_user or {}

        def val(key):
            entry = self.reg_entries.get(key)
            try:
                return entry.get().strip() if entry is not None else ""
            except Exception:
                return ""

        return {
            "patient_name": val("patient_name"),
            "patient_no": val("patient_no"),
            "lab_no": val("lab_no"),
            "national_id": val("national_id"),
            "age": val("age"),
            "sex": val("sex"),
            "location": val("location"),
            "doctor": val("doctor"),
            "lab_manager": val("lab_manager"),
            "operator_name": user.get("username", ""),
            "operator_info": user.get("display_name", ""),
            "comment_title": "",
            "comment_note": "",
        }

    def _report_has_results(self, report_id) -> bool:
        try:
            rec = self.db.get_report(report_id)
        except Exception:
            return False
        if not rec:
            return False
        return any(str((list(row) + ["", ""])[1] or "").strip() for row in (rec.get("rows") or []))

    def _save_single_order(self, gid, patient=None) -> int:
        """حفظ/تحديث سجل وحدة أو مجموعة واحدة كسجل مستقل، وإرجاع رقم السجل."""
        tpl_name = self.order_group_names.get(gid, "")
        rows = self._order_rows_for_group(gid)
        if not rows:
            raise ValueError("هذا السجل لا يحتوي أي تحليل.")
        patient = patient or self._collect_registration_patient()
        username = (self.current_user or {}).get("username", "")
        rid = self._order_saved_ids.get(gid)

        # رقم المعمل خاص بكل وحدة/مجموعة: كود الباركود المطبوع لها إن وُجد
        existing_lab = ""
        if rid:
            try:
                rec = self.db.get_report(rid)
                existing_lab = str(
                    ((rec or {}).get("patient") or {}).get("lab_no") or ""
                ).strip()
            except Exception:
                existing_lab = ""
        # كود فريد لكل وحدة/مجموعة على حدة، ولا يُشارك بين مجموعات الطلب نفسه
        # ولا مع أي مريض آخر؛ لا يُستخدم رقم المعمل المكتوب يدويًا كباركود مشترك.
        code = str(self._order_lab_codes.get(gid) or "").strip()
        if not code and existing_lab:
            code = existing_lab
        if not code:
            code = self._generate_lab_code(
                reserved=set(self._order_lab_codes.values())
            )
        if not code:
            raise ValueError("تعذر حجز كود باركود فريد لهذا السجل (قاعدة البيانات مشغولة).")
        self._order_lab_codes[gid] = code
        group_patient = dict(patient)
        group_patient["lab_no"] = code

        if rid:
            if self._report_has_results(rid):
                raise ValueError(
                    "هذا السجل يحتوي نتائج مسجلة بالفعل؛ افتحه من سجل البيانات للتعديل."
                )
            self.db.update_report(
                rid, group_patient, rows, tpl_name or "تحاليل إضافية", username=username
            )
            return rid
        # سجل جديد: نولّد رقم فاتورة كما في الحفظ العادي (تحديث السجل يحافظ على فاتورته)
        if not patient.get("invoice_no"):
            patient["invoice_no"] = self._generate_invoice_no()
        group_patient["invoice_no"] = patient["invoice_no"]
        rid = self.db.save_report(
            group_patient, rows, tpl_name or "تحاليل إضافية",
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        )
        self._order_saved_ids[gid] = rid
        return rid

    def save_registration_order(self):
        """حفظ كل سجلات الطلب: سجل مستقل لكل وحدة/مجموعة بنفس بيانات المريض."""
        groups = self._order_groups()
        if not groups:
            messagebox.showwarning(
                T("تنبيه"), T("أضف تحليلًا واحدًا على الأقل إلى طلب المريض أولًا."), parent=self
            )
            return
        patient = self._collect_registration_patient()
        if not patient.get("patient_name"):
            messagebox.showwarning(
                T("تنبيه"), T("يجب كتابة اسم المريض قبل حفظ الطلب."), parent=self
            )
            try:
                self.reg_entries["patient_name"].focus_set()
            except Exception:
                pass
            return
        if not self._require_login(
            T("يجب تسجيل الدخول لحفظ طلب المريض وتوثيق الحساب.\nهل تريد فتح نافذة تسجيل الدخول الآن؟")
        ):
            return

        saved, problems = [], []
        for gid, tpl_name in groups:
            try:
                rid = self._save_single_order(gid, patient=patient)
                saved.append((tpl_name, rid))
            except Exception as exc:
                problems.append(f"{tpl_name or 'سجل'}: {exc}")

        if saved:
            ids = ", ".join(str(rid) for _tpl, rid in saved)
            self.log(
                f"تم حفظ طلب المريض {patient.get('patient_name')} في {len(saved)} سجل: {ids}"
            )
            auto_cleared = not problems
            messagebox.showinfo(
                T("تم حفظ الطلب"),
                T(
                    f"تم حفظ {len(saved)} سجل للمريض بنفس بيانات المريض.\n"
                    f"أرقام السجلات: {ids}\n\n"
                    + (
                        "تم تفريغ الطلب وبيانات المريض تلقائيًا لبدء مريض جديد.\n"
                        "لإدخال النتائج: انقر مرتين على السجل في «سجل البيانات» أو استخدم «تعديل النتيجة»."
                        if auto_cleared else
                        "يمكنك الآن بدء إدخال النتائج أو إصلاح السجلات التي لم تُحفظ."
                    )
                ),
            )
            want_print = False
            if str(patient.get("patient_no") or "").strip():
                want_print = messagebox.askyesno(
                    T("طباعة الباركود"),
                    T("هل تريد طباعة أكواد الباركود وملصق بيانات المريض الآن؟"),
                    parent=self,
                )
            opened_barcode = False
            if want_print:
                # نفتح نافذة الباركود قبل تفريغ الصفحة لأنها تقرأ الطلب الحالي
                self.print_order_barcodes()
                try:
                    opened_barcode = (
                        self._barcode_win is not None
                        and bool(self._barcode_win.winfo_exists())
                    )
                except Exception:
                    opened_barcode = False
            if auto_cleared:
                self._reset_registration_order(
                    "تم حفظ الطلب وتفريغه تلقائيًا لبدء مريض جديد."
                    if not opened_barcode else
                    "تم حفظ الطلب وتفريغه لبدء مريض جديد، ونافذة الباركود مفتوحة للطباعة.",
                    close_barcode=not opened_barcode,
                )
                self._clear_registration_patient()
        if problems:
            messagebox.showwarning(
                T("تنبيه"),
                T("لم يتم حفظ بعض السجلات:\n" + "\n".join(problems)),
                parent=self,
            )
        if saved and self._log_win_alive():
            self._log_win.refresh()

    def start_results_for_order(self):
        """فتح القالب المحدد في صفحة تسجيل النتائج لإدخال نتائجه (مع حفظ الطلب إن لم يُحفظ)."""
        gid = self._selected_order_group()
        if not gid:
            messagebox.showwarning(
                T("تنبيه"), T("اختر تحليلًا من صندوق التحاليل (انقر على زر التحليل ليصبح نصه أزرق) أولًا."), parent=self
            )
            return
        patient = self._collect_registration_patient()
        if not patient.get("patient_name"):
            messagebox.showwarning(
                T("تنبيه"), T("يجب كتابة اسم المريض قبل بدء إدخال النتائج."), parent=self
            )
            try:
                self.reg_entries["patient_name"].focus_set()
            except Exception:
                pass
            return
        if not self._require_login(
            T("يجب تسجيل الدخول لبدء إدخال نتائج المريض وتوثيق الحساب.\nهل تريد فتح نافذة تسجيل الدخول الآن؟")
        ):
            return
        try:
            rid = self._order_saved_ids.get(gid)
            if rid and self._report_has_results(rid):
                # الطلب بدأ إدخال نتائجه سابقًا: نكمل على نفس السجل بدل عمل نسخة جديدة
                rec = self.db.get_report(rid)
            else:
                rid = self._save_single_order(gid, patient=patient)
                rec = self.db.get_report(rid)
            if not rec:
                raise ValueError("تعذر قراءة السجل المحفوظ.")
        except Exception as exc:
            messagebox.showerror(T("خطأ"), T(f"تعذر بدء إدخال النتائج:\n{exc}"), parent=self)
            return

        # بيانات التسجيل تبقى مستقلة؛ صفحة تسجيل النتائج تُملأ من السجل المحفوظ نفسه
        self.load_report_for_edit(rec)
        self.log(
            f"بدء إدخال نتائج طلب '{self.order_group_names.get(gid, '')}' (سجل رقم {rid})."
        )

    # ---------- التسجيل التلقائي من ملفات الأجهزة النصية (لكل الحسابات) ----------
    @staticmethod
    def _clean_patient_key(value: str) -> str:
        return str(value or "").strip().strip(".,:;-_/").casefold()

    @staticmethod
    def _norm_patient_key(value: str) -> str:
        """نسخة بلا فواصل (P-1001 = P1001) للمقارنة المتسامحة فقط عند عدم وجود تطابق حرفي."""
        return re.sub(r"[^a-z0-9]", "", str(value or "").casefold())

    @staticmethod
    def _first_labeled_value(text: str, pattern) -> str:
        """أول قيمة بعد تسمية صريحة (رقم المريض / رقم المعمل) داخل الملف."""
        for match in pattern.finditer(text or ""):
            value = str(match.group(1) or "").strip()
            if value:
                return value
        return ""

    @staticmethod
    def _auto_number_candidates(text: str, filename: str, pattern) -> list:
        """كل الأرقام المحتملة في الملف: تسمية صريحة، ثم اسم الملف وأجزاؤه."""
        candidates = [m.group(1) for m in pattern.finditer(text or "")]
        stem = os.path.splitext(os.path.basename(filename))[0]
        candidates.append(stem)
        parts = re.split(r"[^A-Za-z0-9]+", stem)
        candidates.extend(parts)
        # دمج أجزاء اسم الملف (Result_P-1001_2024 ← P1001)
        for size in (2, 3):
            for i in range(len(parts) - size + 1):
                candidates.append("".join(parts[i:i + size]))
        return candidates

    def _auto_match_key(self, text: str, filename: str, known_keys: set, pattern) -> str:
        """مطابقة رقم (مريض أو معمل) **كاملًا**: التسمية الصريحة أولًا، ثم اسم الملف.
        اسم الملف يُجرَّب أيضًا إذا لم تطابق التسمية الصريحة، لأن أسماء الملفات
        كثيرًا ما تكون رقم المريض أو رقم المعمل.
        لا تُقبل المطابقة الجزئية: الرقم 12 لا يطابق 12112 أو 55512."""
        candidates = self._auto_number_candidates(text, filename, pattern)

        seen = set()
        for candidate in candidates:
            key = self._clean_patient_key(candidate)
            if not key or key in seen:
                continue
            seen.add(key)
            if key in known_keys:
                return key

        # تطابق متسامح مع الفواصل فقط (P-12 = P12)، وبشرط تطابق الرقم كاملًا
        cache = self.__dict__.setdefault("_norm_map_cache", {})
        cached = cache.get(id(known_keys))
        if cached is not None and cached[0] is known_keys:
            norm_map = cached[1]  # نفس مجموعة الأرقام في هذا الفحص: لا نعيد بناء الخريطة لكل ملف
        else:
            norm_map: dict = {}
            for known in known_keys:
                norm = self._norm_patient_key(known)
                if len(norm) >= 2:
                    norm_map.setdefault(norm, set()).add(known)
            if len(cache) > 8:
                cache.clear()
            cache[id(known_keys)] = (known_keys, norm_map)
        for candidate in candidates:
            norm = self._norm_patient_key(candidate)
            matches = norm_map.get(norm) if len(norm) >= 2 else None
            if matches and len(matches) == 1:
                return next(iter(matches))
        return None

    def _pending_orders_for_auto_register(self, records: list = None) -> list:
        """كل السجلات غير المحذوفة التي لا تحتوي أي نتيجة محفوظة."""
        if records is None:
            records = self.db.search(order="newest")
        return [rec for rec in records if not rec.get("has_results")]

    def _completed_index(self, records: list):
        """فهرسة السجلات التي تحتوي نتيجة محفوظة برقم المريض ورقم المعمل."""
        by_patient: dict = {}
        by_lab: dict = {}
        for rec in records or []:
            pkey = self._clean_patient_key(rec.get("patient_no"))
            if pkey:
                by_patient.setdefault(pkey, []).append(rec)
            lkey = self._clean_patient_key(rec.get("lab_no"))
            if lkey:
                by_lab.setdefault(lkey, []).append(rec)
        return by_patient, by_lab

    def _lookup_completed(self, index: dict, values: list) -> list:
        """السجلات المكتملة التي يطابق رقمها أي قيمة (مع تسامح الفواصل)."""
        found = []
        norm_index = None
        icache = self.__dict__.setdefault("_norm_index_cache", {})
        cached = icache.get(id(index))
        if cached is not None and cached[0] is index:
            norm_index = cached[1]  # نفس الفهرس في هذا الفحص: لا نعيد بناءه لكل ملف
        for value in values or []:
            key = self._clean_patient_key(value)
            if not key:
                continue
            if key in index:
                found.extend(index[key])
                continue
            norm = self._norm_patient_key(value)
            if len(norm) < 2:
                continue
            if norm_index is None:
                norm_index = {}
                for known, recs in index.items():
                    known_norm = self._norm_patient_key(known)
                    if len(known_norm) >= 2:
                        norm_index.setdefault(known_norm, []).extend(recs)
                if len(icache) > 8:
                    icache.clear()
                icache[id(index)] = (index, norm_index)
            found.extend(norm_index.get(norm, []))
        seen, unique = set(), []
        for rec in found:
            rid = int(rec.get("id") or 0)
            if rid and rid not in seen:
                seen.add(rid)
                unique.append(rec)
        return unique

    def _previous_result_for(self, rec: dict, patient_key: str, lab_key: str,
                             file_lab_no: str, completed_by_patient: dict,
                             completed_by_lab: dict):
        """هل توجد نتيجة مسبقة محفوظة لنفس الرقم ونفس الوحدة/المجموعة؟
        يرجع (نوع الرقم المطابق، سجل النتيجة السابقة) أو ('', None)."""
        group_key = record_group_key(rec.get("template") or "")
        for done in completed_by_lab.get(lab_key or "", []):
            if record_group_key(done.get("template") or "") == group_key:
                return "رقم المعمل", done
        if not patient_key:
            return "", None
        file_lab = self._clean_patient_key(file_lab_no)
        for done in completed_by_patient.get(patient_key, []):
            if record_group_key(done.get("template") or "") != group_key:
                continue
            done_lab = self._clean_patient_key(done.get("lab_no"))
            # عينة مختلفة لنفس المريض والتحليل: ليست نتيجة مكررة
            if file_lab and done_lab and file_lab != done_lab:
                continue
            return "رقم المريض", done
        return "", None

    @staticmethod
    def _same_registered_values(file_values: dict, done_rows) -> bool:
        """هل قيم الملف مطابقة تمامًا لقيم نتيجة محفوظة؟
        تُستخدم لمنع تكرار نفس النتيجة فقط، لا لمنع عينة جديدة بنفس المريض والقالب."""
        if not file_values:
            return False
        done_values = {}
        for row in done_rows or []:
            try:
                name = str(row[0] or "").strip()
                value = str(row[1] or "").strip()
            except Exception:
                continue
            if name and value:
                done_values[name] = value
        if not done_values:
            return False
        overlap = 0
        for name, value in file_values.items():
            saved = done_values.get(name)
            if saved is None:
                # الملف يضيف تحليلًا غير موجود في النتيجة السابقة: نتيجة أحدث/أكمل
                return False
            if str(value).strip() != str(saved).strip():
                return False
            overlap += 1
        return overlap > 0

    def _auto_folder_start_dir(self) -> str:
        folder = str(getattr(self, "auto_register_folder", "") or "").strip()
        return folder if folder and os.path.isdir(folder) else ""

    def _remember_auto_register_folder(self, folder: str):
        """حفظ مجلد النتائج وإظهاره في خانة مسار صورة التقرير."""
        folder = str(folder or "").strip()
        if not folder:
            return
        self.auto_register_folder = folder
        save_auto_register_folder(folder)
        try:
            self.selected_image_path.set(folder)
        except Exception:
            pass
        self.log(f"مجلد التسجيل التلقائي: {folder}")

    def _show_auto_register_folder(self):
        """عرض مجلد التسجيل التلقائي المحفوظ في خانة مسار التقرير."""
        folder = str(getattr(self, "auto_register_folder", "") or "").strip()
        if not folder:
            return
        try:
            current = self.selected_image_path.get().strip()
            if current and not os.path.isdir(current):
                return  # المستخدم اختار ملف تقرير فعليًا
            self.selected_image_path.set(folder)
        except Exception:
            pass

    def _txt_files_in_folder(self, folder: str) -> list:
        """ملفات TXT داخل المجلد، الأحدث أولًا (عند تكرار ملف لنفس المريض يُعتمد الأحدث)."""
        files = [
            entry.path for entry in os.scandir(folder)
            if entry.is_file() and entry.name.lower().endswith(".txt")
        ]
        try:
            files.sort(key=lambda p: os.path.getmtime(p), reverse=True)
        except OSError:
            pass
        return files

    def auto_register_from_folder(self, folder: str = None):
        """فحص مجلد ملفات TXT في الخلفية، ثم حفظ النتائج بعد تأكيد المدير.
        يُحفظ المجلد ويُفحص تلقائيًا كل 5 دقائق، ولا يتجمد البرنامج أثناء الفحص."""
        user = self.current_user or {}
        if not self._require_login():
            return
        if getattr(self, "_auto_scan_running", False):
            messagebox.showinfo(
                T("التسجيل التلقائي"),
                T("البحث التلقائي الدوري يعمل الآن، حاول بعد قليل."),
                parent=self,
            )
            return

        if not folder:
            initial = self._auto_folder_start_dir()
            dialog_args = {"title": T("اختر مجلد ملفات النتائج النصية")}
            if initial:
                dialog_args["initialdir"] = initial
            folder = filedialog.askdirectory(**dialog_args)
        if not folder:
            return
        self._remember_auto_register_folder(folder)

        # الفحص والمطابقة والقراءة من الشبكة تتم في خيط خلفي واحد يُعاد استخدامه
        self._auto_scan_running = True
        self._set_auto_scan_busy(True)
        self.log(f"التسجيل التلقائي: جارٍ فحص المجلد {folder} ...")
        self._submit_auto_task({
            "kind": "manual_scan",
            "folder": folder,
            "user": dict(user),
        })

    # ---------- خيط الفحص الخلفي (اتصال قاعدة واحد + فهرس ملفات في الذاكرة) ----------
    def _current_db_path(self) -> str:
        try:
            return str(self.db.db_path)
        except Exception:
            return str(getattr(self, "db_path", "") or "")

    def _ensure_auto_scan_worker(self):
        thread = getattr(self, "_auto_scan_thread", None)
        if thread is not None and thread.is_alive():
            return
        self._auto_scan_thread = threading.Thread(
            target=self._auto_scan_loop, name="labsync-auto-scan", daemon=True
        )
        self._auto_scan_thread.start()

    def _submit_auto_task(self, task: dict):
        try:
            self._ensure_auto_scan_worker()
            self._auto_scan_queue.put(task)
        except Exception as exc:
            self._auto_scan_running = False
            self._set_auto_scan_busy(False)
            self.log(f"التسجيل التلقائي: تعذر بدء الفحص - {exc}")

    def _set_auto_scan_busy(self, busy: bool):
        btn = getattr(self, "auto_register_btn", None)
        if btn is None:
            return
        try:
            if busy:
                btn.configure(state="disabled", text=T("جارٍ الفحص..."))
            else:
                btn.configure(state="normal", text=T("التسجيل التلقائي"))
        except Exception:
            pass

    def _scan_folder_infos(self, folder: str) -> list:
        """ملفات TXT مع الحجم ووقت التعديل في قراءة واحدة، الأحدث أولًا."""
        infos = []
        cutoff_ns = int((time.time() - AUTO_RECENT_HOURS * 3600) * 1_000_000_000)
        for entry in os.scandir(folder):
            try:
                if not entry.name.lower().endswith(".txt") or not entry.is_file():
                    continue
                stat = entry.stat()
            except OSError:
                continue
            if max(stat.st_mtime_ns, stat.st_ctime_ns) < cutoff_ns:
                continue  # أقدم من 24 ساعة (تعديلًا وإنشاءً): لا يُقرأ ولا يُخزَّن
            infos.append((entry.path, int(stat.st_size), int(stat.st_mtime_ns)))
        infos.sort(key=lambda item: item[2], reverse=True)
        return infos

    def _auto_scan_snapshot(self, db):
        """سجلات اليوم فقط من الذاكرة ما دام وقت تعديل الملف لم يتغيّر.
        البحث في اليوم الحالي فقط يمنع قراءة كل الأيام مع نمو البيانات."""
        try:
            mtime = os.path.getmtime(db.db_path)
        except Exception:
            mtime = None
        today = datetime.now().strftime("%Y-%m-%d")
        if (
            mtime is not None
            and mtime == getattr(self, "_auto_scan_db_mtime", None)
            and getattr(self, "_auto_scan_records_date", None) == today
            and getattr(self, "_auto_scan_records", None) is not None
        ):
            return mtime, self._auto_scan_records
        records = db.search(date_from=today, order="newest")
        self._auto_scan_db_mtime = mtime
        self._auto_scan_records = records
        self._auto_scan_records_date = today
        return mtime, records

    def _auto_scan_texts_for(self, infos: list) -> dict:
        """نصوص الملفات المقروءة سابقًا: لا نعيد قراءة ملف لم يتغيّر حجمه/وقته.
        الفهرس في الذاكرة فقط ويُمسح عند إغلاق البرنامج ثم يُعاد بناؤه عند الفتح."""
        cache = self._auto_scan_texts
        alive = {path for path, _size, _mtime in infos}
        for path in [p for p in cache if p not in alive]:
            cache.pop(path, None)
        texts = {}
        for path, size, mtime in infos:
            cached = cache.get(path)
            if cached is not None and cached[0] == size and cached[1] == mtime:
                texts[path] = cached[2]
                continue
            try:
                text = read_text_file(path)
            except Exception:
                cache.pop(path, None)
                continue
            cache[path] = (size, mtime, text)
            texts[path] = text
        return texts

    def _auto_scan_loop(self):
        """خيط واحد طوال الجلسة: يعيد استخدام اتصال القاعدة بدل فتحه كل دورة."""
        db = None
        try:
            while True:
                task = self._auto_scan_queue.get()
                if task is None:
                    break
                kind = str(task.get("kind") or "")
                try:
                    current_path = self._current_db_path()
                    if db is None or str(getattr(db, "db_path", "")) != current_path:
                        if db is not None:
                            try:
                                db.close()
                            except Exception:
                                pass
                        # قاعدة مختلفة: لا نستخدم أي ذاكرة من القاعدة السابقة
                        self._auto_scan_db_mtime = None
                        self._auto_scan_records = None
                        self._auto_scan_records_date = None
                        self._auto_scan_signature = None
                        db = LabDatabase(current_path)
                    if kind == "manual_scan":
                        self._auto_scan_manual_step(task, db)
                    elif kind == "manual_apply":
                        self._auto_scan_apply_step(task, db)
                    elif kind == "periodic":
                        self._auto_scan_periodic_step(task, db)
                except Exception as exc:
                    self._post_auto_result({"kind": kind, "error": str(exc)})
        finally:
            if db is not None:
                try:
                    db.close()
                except Exception:
                    pass
            self._auto_scan_thread = None

    def _auto_scan_manual_step(self, task: dict, db):
        folder = str(task.get("folder") or "")
        user = task.get("user") or {}
        try:
            infos = self._scan_folder_infos(folder)
        except OSError as exc:
            self._post_auto_result({
                "kind": "manual_scan",
                "error": f"تعذر قراءة المجلد:\n{exc}",
            })
            return
        if not infos:
            self._post_auto_result({"kind": "manual_scan", "no_files": True})
            return
        try:
            _mtime, records = self._auto_scan_snapshot(db)
            texts = self._auto_scan_texts_for(infos)
            plans, skipped, info = self._build_auto_register_plans(
                [path for path, _size, _mtime in infos],
                db=db, records=records, texts=texts,
            )
        except Exception as exc:
            self._post_auto_result({
                "kind": "manual_scan",
                "error": f"تعذر قراءة سجلات المرضى:\n{exc}",
            })
            return
        self._post_auto_result({
            "kind": "manual_scan",
            "plans": plans,
            "skipped": skipped,
            "info": info,
            "files": len(infos),
            "folder": folder,
            "user": user,
        })

    def _auto_scan_apply_step(self, task: dict, db):
        plans = task.get("plans") or []
        user = task.get("user") or {}
        try:
            saved, errors, updated_ids = db.auto_register_reports(
                plans, str(user.get("username") or "")
            )
        except Exception as exc:
            self._post_auto_result({"kind": "manual_apply", "error": str(exc)})
            return
        # بعد الكتابة نُبطل الذاكرة المؤقتة ليعاد بناء الخطط في الدورة القادمة
        self._auto_scan_signature = None
        self._auto_scan_db_mtime = None
        self._auto_scan_records = None
        self._auto_scan_records_date = None
        self._post_auto_result({
            "kind": "manual_apply",
            "saved": saved,
            "errors": errors,
            "updated_ids": updated_ids,
            "plans": len(plans),
            "skipped": task.get("skipped") or [],
        })

    def _auto_scan_periodic_step(self, task: dict, db):
        folder = str(task.get("folder") or "")
        user = task.get("user") or {}
        try:
            infos = self._scan_folder_infos(folder)
            db_mtime, records = self._auto_scan_snapshot(db)
        except OSError as exc:
            self._post_auto_result({"kind": "periodic", "error": f"تعذر قراءة المجلد {folder} - {exc}"})
            return
        # التاريخ ضمن البصمة: عند منتصف الليل يُعاد الفحص لطلبات اليوم الجديد
        signature = (db_mtime, datetime.now().strftime("%Y-%m-%d"), tuple(infos))
        if signature == getattr(self, "_auto_scan_signature", None):
            self._post_auto_result({"kind": "periodic", "unchanged": True})
            return
        if not infos:
            self._auto_scan_signature = signature
            self._post_auto_result({"kind": "periodic", "no_files": True})
            return
        try:
            texts = self._auto_scan_texts_for(infos)
            plans, skipped, info = self._build_auto_register_plans(
                [path for path, _size, _mtime in infos],
                db=db, records=records, texts=texts,
            )
        except Exception as exc:
            self._post_auto_result({"kind": "periodic", "error": str(exc)})
            return
        saved, errors, updated_ids = 0, [], []
        if plans:
            saved, errors, updated_ids = db.auto_register_reports(
                plans, str(user.get("username") or "")
            )
        if saved or errors:
            # تغيّرت القاعدة: نُعيد بناء الذاكرة في الدورة القادمة
            self._auto_scan_signature = None
            self._auto_scan_db_mtime = None
            self._auto_scan_records = None
            self._auto_scan_records_date = None
        else:
            self._auto_scan_signature = signature
        self._post_auto_result({
            "kind": "periodic",
            "saved": saved,
            "errors": errors,
            "updated_ids": updated_ids,
            "skipped": skipped,
            "info": info,
            "files": len(infos),
            "plans": len(plans),
        })

    def _post_auto_result(self, result: dict):
        try:
            self.after(0, lambda: self._on_auto_scan_result(result))
        except Exception:
            self._auto_scan_running = False

    def _on_auto_scan_result(self, result: dict):
        kind = str(result.get("kind") or "")
        try:
            if kind == "periodic":
                self._finish_auto_scan(result)
            elif kind == "manual_scan":
                self._on_manual_scan_built(result)
            elif kind == "manual_apply":
                self._on_manual_scan_applied(result)
        except Exception:
            # لا نُبقي الزر معطّلًا أو الفحص معلّقًا إذا فشل عرض النتيجة
            self._end_manual_scan()
            LOGGER.exception("Auto-register result handler failed")

    def _end_manual_scan(self):
        self._auto_scan_running = False
        self._set_auto_scan_busy(False)

    def _on_manual_scan_built(self, result: dict):
        # نُبقي _auto_scan_running=True حتى ينتهي التأكيد أو الحفظ،
        # حتى لا تبدأ دورة دورية أثناء نافذة التأكيد.
        if getattr(self, "_closing", False):
            self._end_manual_scan()
            return
        error = result.get("error")
        if error:
            messagebox.showerror(T("خطأ"), T(str(error)), parent=self)
            self._end_manual_scan()
            return
        if result.get("no_files"):
            messagebox.showinfo(
                T("التسجيل التلقائي"),
                T("لا توجد ملفات TXT في المجلد المحدد."),
                parent=self,
            )
            self._end_manual_scan()
            return
        info = str(result.get("info") or "")
        if info == "no_pending":
            messagebox.showinfo(
                T("التسجيل التلقائي"),
                T("لا توجد طلبات مسجلة اليوم بدون نتائج لمطابقتها."),
                parent=self,
            )
            self._end_manual_scan()
            return
        if info == "no_valid_numbers":
            messagebox.showinfo(
                T("التسجيل التلقائي"),
                T("لا توجد طلبات معلقة تحتوي رقم مريض أو رقم معمل صالحًا للمطابقة."),
                parent=self,
            )
            self._end_manual_scan()
            return

        plans = result.get("plans") or []
        skipped = result.get("skipped") or []
        if not plans:
            details = "\n".join(f"- {name}: {reason}" for name, reason in skipped[:8])
            if len(skipped) > 8:
                details += f"\n... و{len(skipped) - 8} ملفات أخرى."
            self.log(f"التسجيل التلقائي: لا يوجد ما يُحفظ (تم تخطي {len(skipped)} ملفًا).")
            for name, reason in skipped[:3]:
                self.log(f"  - {name}: {reason}")
            messagebox.showinfo(
                T("التسجيل التلقائي"),
                T("لم يتم العثور على أي ملف يمكن تسجيله تلقائيًا.") + (f"\n\n{details}" if details else ""),
                parent=self,
            )
            self._end_manual_scan()
            return

        preview = "\n".join(
            f"- {plan['file']} ← {plan['match_display']} ({plan['patient_name'] or '-'}) "
            f"— {plan['template'] or 'بدون وحدة'} — {plan['count']} تحليل"
            for plan in plans[:10]
        )
        if len(plans) > 10:
            preview += f"\n... و{len(plans) - 10} ملفات أخرى."
        extra = f"\n\nتم تخطي {len(skipped)} ملفًا." if skipped else ""
        if not messagebox.askyesno(
            T("التسجيل التلقائي"),
            T(f"سيتم حفظ نتائج {len(plans)} سجلًا في قاعدة البيانات:\n\n{preview}{extra}\n\nهل تريد المتابعة؟"),
            parent=self,
        ):
            self.log("تم إلغاء التسجيل التلقائي قبل الحفظ.")
            self._end_manual_scan()
            return

        self._set_auto_scan_busy(True)
        self._submit_auto_task({
            "kind": "manual_apply",
            "plans": plans,
            "user": result.get("user") or {},
            "folder": result.get("folder") or "",
            "skipped": skipped,
        })

    def _on_manual_scan_applied(self, result: dict):
        self._auto_scan_running = False
        self._set_auto_scan_busy(False)
        if getattr(self, "_closing", False):
            return
        error = result.get("error")
        if error:
            messagebox.showerror(T("خطأ"), T(str(error)), parent=self)
            return
        saved = int(result.get("saved") or 0)
        errors = result.get("errors") or []
        skipped = result.get("skipped") or []
        plans_count = int(result.get("plans") or 0)
        self._invalidate_auto_caches(result.get("updated_ids") or [])
        self._refresh_auto_log_window()
        self.log(
            f"التسجيل التلقائي: حُفظت نتائج {saved} من {plans_count} خطة، "
            f"وتُخطي {len(skipped)} ملفًا."
        )
        for name, message in errors[:3]:
            self.log(f"  ! {name}: {message}")
        summary = f"تم حفظ نتائج {saved} سجلًا تلقائيًا."
        if skipped:
            summary += f"\nتم تخطي {len(skipped)} ملفًا."
        if errors:
            summary += "\n\nأخطاء:\n" + "\n".join(
                f"{name}: {message}" for name, message in errors[:5]
            )
        messagebox.showinfo(T("التسجيل التلقائي"), T(summary), parent=self)

    def _invalidate_auto_caches(self, report_ids):
        """كتابة التسجيل التلقائي تتم من خيط آخر: نُبطل ذاكرة اتصال الواجهة."""
        try:
            self.db.invalidate_report_caches(report_ids or None)
        except Exception:
            pass
        try:
            win = getattr(self, "_patient_win", None)
            if win is not None and win.winfo_exists():
                win.refresh()
        except Exception:
            pass

    def _refresh_auto_log_window(self):
        if self._log_win_alive():
            try:
                self._log_win.refresh()
            except Exception:
                pass

    def _build_auto_register_plans(self, files: list, db=None, records=None, texts=None):
        """حساب خطط المطابقة دون أي نوافذ (تصلح للتشغيل اليدوي والدوري).
        records: نتيجة db.search محفوظة مسبقًا (لتفادي قراءة القاعدة كل دورة).
        texts: نصوص الملفات المقروءة مسبقًا (لتفادي إعادة قراءة الملفات غير المتغيرة).
        يرجع (plans, skipped, info) حيث info = '' أو 'no_pending' أو 'no_valid_numbers'."""
        db = db or self.db
        if records is None:
            try:
                # اليوم الحالي فقط: الطلبات القديمة بلا نتائج لا تُفحص كل مرة
                records = db.search(
                    date_from=datetime.now().strftime("%Y-%m-%d"), order="newest"
                )
            except Exception as exc:
                raise RuntimeError(f"تعذر قراءة سجلات المرضى: {exc}") from exc
        pending = self._pending_orders_for_auto_register(records)
        completed_by_patient, completed_by_lab = self._completed_index(
            [rec for rec in records if rec.get("has_results")]
        )
        if not pending:
            return [], [], "no_pending"

        pending_by_patient: dict = {}
        pending_by_lab: dict = {}
        patient_display: dict = {}
        lab_display: dict = {}
        for rec in pending:
            raw_patient = str(rec.get("patient_no") or "").strip()
            pkey = self._clean_patient_key(raw_patient)
            if pkey:
                pending_by_patient.setdefault(pkey, []).append(rec)
                patient_display.setdefault(pkey, raw_patient)
            raw_lab = str(rec.get("lab_no") or "").strip()
            lkey = self._clean_patient_key(raw_lab)
            if lkey:
                pending_by_lab.setdefault(lkey, []).append(rec)
                lab_display.setdefault(lkey, raw_lab)
        if not pending_by_patient and not pending_by_lab:
            return [], [], "no_valid_numbers"

        known_patient = set(pending_by_patient)
        known_lab = set(pending_by_lab)
        plans, skipped, claimed = [], [], set()
        planned_keys = set()
        for path in files:
            filename = os.path.basename(path)
            if texts is not None and path in texts:
                text = texts[path]
            else:
                try:
                    text = read_text_file(path)
                except Exception as exc:
                    skipped.append((filename, f"تعذر قراءة الملف: {exc}"))
                    continue

            # القيم الصريحة داخل الملف (لإضافتها للحقل الفارغ في السجل بعد المطابقة)
            file_patient_no = self._first_labeled_value(text, AUTO_PATIENT_NO_RE)
            case_no = self._first_labeled_value(text, AUTO_CASE_NO_RE)
            file_lab_no = self._first_labeled_value(text, AUTO_LAB_NO_RE) or case_no
            patient_key = self._auto_match_key(text, path, known_patient, AUTO_PATIENT_NO_RE)
            lab_key = None
            if case_no:
                # رقم «الحالة» الرقمي (CBC) أولًا، ثم رقم المعمل الصريح/اسم الملف
                lab_key = self._auto_match_key(text, path, known_lab, AUTO_CASE_NO_RE)
            if not lab_key:
                lab_key = self._auto_match_key(text, path, known_lab, AUTO_LAB_NO_RE)

            matched_records, matched_labels = [], []
            if patient_key or lab_key:
                # مطابقة بأيٍّ من الرقمين: لا يُشترط أن يشير رقم المريض ورقم المعمل
                # إلى نفس الطلب؛ يكفي أن تتوافق قيمة موجودة في أحدهما.
                by_id: dict = {}
                if patient_key:
                    for rec in pending_by_patient[patient_key]:
                        by_id.setdefault(int(rec.get("id") or 0), rec)
                    matched_labels.append("رقم المريض")
                if lab_key:
                    for rec in pending_by_lab[lab_key]:
                        by_id.setdefault(int(rec.get("id") or 0), rec)
                    if "رقم المعمل" not in matched_labels:
                        matched_labels.append("رقم المعمل")
                matched_records = [
                    rec for report_id, rec in by_id.items() if report_id
                ]
            else:
                # لا يوجد طلب معلق مطابق: هل الرقم يخص نتيجة سبق حفظها؟ إذًا يُتجاهل الملف
                stem = os.path.splitext(filename)[0]
                patient_values = [file_patient_no] if file_patient_no else [stem]
                lab_values = [file_lab_no] if file_lab_no else []
                previous = (
                    self._lookup_completed(completed_by_patient, patient_values)
                    + self._lookup_completed(completed_by_lab, lab_values)
                )
                if previous:
                    reason = (
                        "توجد نتيجة مسبقة محفوظة لنفس رقم المريض أو رقم المعمل "
                        f"(سجل رقم {int(previous[0].get('id') or 0)}) — تم تجاهل الإضافة"
                    )
                else:
                    found = []
                    if file_patient_no:
                        found.append(f"رقم المريض: {file_patient_no}")
                    if file_lab_no:
                        found.append(f"رقم المعمل: {file_lab_no}")
                    extracted = "، ".join(found) if found else "لا يوجد رقم داخل الملف"
                    reason = f"لم يُعثر على طلب مطابق ({extracted})"
                skipped.append((filename, reason))
                continue

            match_display = " + ".join(
                f"{label}: {value}"
                for label, value in (
                    ("رقم المريض", patient_display.get(patient_key, patient_key)),
                    ("رقم المعمل", lab_display.get(lab_key, lab_key)),
                )
                if value
            )

            candidates = []
            all_names = {}
            seen_ids = set()
            for rec in matched_records:
                rid = int(rec.get("id") or 0)
                if not rid or rid in seen_ids:
                    continue
                seen_ids.add(rid)
                # النتيجة السابقة لا تمنع الطلب الآن؛ تُستخدم فقط لرفض نفس القيم تمامًا
                # حتى تُقبل عينة جديدة لنفس المريض والقالب.
                prev_label, prev_rec = self._previous_result_for(
                    rec, patient_key, lab_key, file_lab_no,
                    completed_by_patient, completed_by_lab,
                )
                full = db.get_report(rid)
                if not full:
                    continue
                rows = [
                    tuple((list(row) + ["", "", "", "", ""])[:5])
                    for row in (full.get("rows") or [])
                ]
                candidates.append((rec, full, rows, prev_label, prev_rec))
                for row in rows:
                    name = str(row[0] or "").strip()
                    if name:
                        all_names.setdefault(canon(name), name)
            if not candidates:
                skipped.append((filename, "تعذر قراءة السجل المحفوظ"))
                continue

            try:
                results, _raw, _boxes, _starred, _sources, _confs = run_ocr_for_tests(
                    path, list(all_names.values()), auto_rotate=False, max_attempts=1
                )
            except Exception as exc:
                skipped.append((filename, f"تعذر استخراج النتائج: {exc}"))
                continue

            scored = []
            duplicates = []
            for rec, full, rows, prev_label, prev_rec in candidates:
                new_rows, matched, file_values = [], 0, {}
                for name, value, ref, unit, price in rows:
                    got = str(results.get(name, "") or "").strip()
                    if got:
                        got = truncate_decimals(got)
                        file_values[name] = got
                        new_rows.append((name, got, ref, unit, price))
                        matched += 1
                    else:
                        new_rows.append((name, value, ref, unit, price))
                if prev_label and prev_rec:
                    done_full = db.get_report(int(prev_rec.get("id") or 0)) or {}
                    if self._same_registered_values(
                        file_values, done_full.get("rows") or []
                    ):
                        duplicates.append((rec, prev_label, prev_rec))
                        continue
                ratio = (matched / len(rows)) if rows else 0.0
                scored.append((matched, ratio, rec, full, new_rows))
            if not scored:
                if duplicates:
                    rec, label, done = duplicates[0]
                    skipped.append((
                        filename,
                        "نفس النتيجة محفوظة مسبقًا لنفس "
                        f"{label} (سجل رقم {int(done.get('id') or 0)}) "
                        "— تم تجاهل التكرار",
                    ))
                else:
                    skipped.append((filename, "تعذر قراءة السجل المحفوظ"))
                continue
            scored.sort(
                key=lambda item: (
                    item[0], round(item[1], 4), int(item[2].get("id") or 0)
                ),
                reverse=True,
            )
            best = scored[0]
            if best[0] <= 0:
                reason = (
                    "لم تُعثر على نتائج مطابقة لتحاليل الطلب "
                    f"{int(best[2].get('id') or 0)} "
                    f"({str(best[2].get('template') or 'بدون وحدة')})"
                )
                if duplicates:
                    reason += (
                        f"؛ وتوجد نتيجة سابقة مطابقة (سجل رقم "
                        f"{int(duplicates[0][2].get('id') or 0)})"
                    )
                skipped.append((filename, reason))
                continue
            if len(scored) > 1:
                second = scored[1]
                if (second[0], round(second[1], 4)) == (best[0], round(best[1], 4)):
                    skipped.append((filename, "أكثر من طلب مطابق بنفس الدرجة"))
                    continue

            report_id = int(best[2].get("id") or 0)
            if report_id in claimed:
                skipped.append((filename, "تمت معالجة هذا الطلب من ملف آخر"))
                continue
            # منع إضافة نفس النتيجة أكثر من مرة في نفس التشغيل (سجلات مكررة لنفس الرقم والقالب)
            identity_value = self._clean_patient_key(
                best[2].get("lab_no") or lab_key
                or best[2].get("patient_no") or patient_key
            )
            identity = (
                identity_value,
                record_group_key(best[2].get("template") or ""),
            )
            if identity_value and identity in planned_keys:
                skipped.append((
                    filename,
                    "توجد نتيجة مسبقة محفوظة لنفس الرقم والوحدة/المجموعة — تم تجاهل الإضافة",
                ))
                continue
            claimed.add(report_id)
            if identity_value:
                planned_keys.add(identity)

            # «أضف رقم المريض أو رقم المعمل أيهما موجود»: نُكمل الحقل الفارغ فقط
            # حتى لا نغيّر هوية سجل مسجّل مسبقًا.
            patient_data = dict(best[3].get("patient") or {})
            if file_patient_no and not str(patient_data.get("patient_no") or "").strip():
                patient_data["patient_no"] = file_patient_no
            if file_lab_no and not str(patient_data.get("lab_no") or "").strip():
                patient_data["lab_no"] = file_lab_no

            plans.append({
                "file": filename,
                "path": path,
                "report_id": report_id,
                "matched_by": " + ".join(matched_labels),
                "match_display": match_display,
                "patient_no": str(best[2].get("patient_no") or ""),
                "lab_no": str(best[2].get("lab_no") or ""),
                "patient_name": str(best[2].get("patient_name") or ""),
                "template": str(best[2].get("template") or ""),
                "patient": patient_data,
                "rows": best[4],
                "count": best[0],
            })

        return plans, skipped, ""

    # ---------- الحفظ التلقائي الدوري كل 5 دقائق ----------
    def _start_auto_watch(self):
        """خيط خفيف يراقب مجلد النتائج: ملف جديد أو معدَّل يشغّل المسح نفسه فورًا بدل انتظار الخمس دقائق."""
        thread = getattr(self, "_auto_watch_thread", None)
        if thread is not None and thread.is_alive():
            return
        self._auto_watch_thread = threading.Thread(
            target=self._auto_watch_loop, name="labsync-auto-watch", daemon=True
        )
        self._auto_watch_hit = False
        self._auto_watch_thread.start()
        self.after(2000, self._auto_watch_tick)

    def _auto_watch_loop(self):
        last_folder, last_seen, pending = "", None, False
        while not getattr(self, "_closing", False):
            time.sleep(AUTO_WATCH_MS / 1000)
            try:
                user = self.current_user or {}
                folder = str(getattr(self, "auto_register_folder", "") or "").strip()
                if not user or not folder or not os.path.isdir(folder):
                    last_folder, last_seen, pending = "", None, False
                    continue
                seen = tuple(self._scan_folder_infos(folder))
                if folder != last_folder:
                    # أول قراءة لهذا المجلد: الفحص الدوري يتولاها، نحفظ الحالة فقط
                    last_folder, last_seen, pending = folder, seen, False
                    continue
                if seen != last_seen:
                    # تغيّر شيء: ننتظر دورة واحدة حتى ينتهي الجهاز من كتابة الملف
                    last_seen, pending = seen, True
                    continue
                if pending and not getattr(self, "_auto_scan_running", False) \
                        and not getattr(self, "_extracting", False):
                    pending = False
                    self._auto_watch_hit = True
            except Exception as exc:
                self._auto_watch_error = str(exc)

    def _auto_watch_tick(self):
        """يعمل في خيط الواجهة: إذا رفع المراقب علامة ملف جديد يبدأ المسح والمطابقة فورًا."""
        if getattr(self, "_closing", False):
            return
        try:
            if getattr(self, "_auto_watch_hit", False) \
                    and not getattr(self, "_auto_scan_running", False) \
                    and not getattr(self, "_extracting", False):
                self._auto_watch_hit = False
                self.log("مراقبة المجلد: تم اكتشاف ملف جديد، جارٍ المطابقة...")
                self._auto_scan_signature = None   # نضمن إعادة الحساب حتى لو لم تتغير البصمة
                self._run_periodic_auto_register()
        except Exception:
            LOGGER.exception("Auto-watch tick failed")
        finally:
            try:
                self.after(2000, self._auto_watch_tick)
            except Exception:
                pass

    def _schedule_auto_scan(self, delay_ms: int = AUTO_SCAN_INTERVAL_MS):
        """جدولة البحث الدوري في مجلد التسجيل التلقائي."""
        if getattr(self, "_auto_scan_job", None) is not None:
            try:
                self.after_cancel(self._auto_scan_job)
            except Exception:
                pass
        self._auto_scan_job = None
        try:
            self._auto_scan_job = self.after(delay_ms, self._auto_scan_tick)
        except Exception:
            self._auto_scan_job = None

    def _auto_scan_tick(self):
        self._auto_scan_job = None
        try:
            self._run_periodic_auto_register()
        finally:
            if not getattr(self, "_closing", False):
                self._schedule_auto_scan(AUTO_SCAN_INTERVAL_MS)

    def _run_periodic_auto_register(self):
        """فحص مجلد النتائج في الخلفية: يسجّل ما يطابق طلبًا معلقًا ويتجاهل الباقي."""
        if getattr(self, "_closing", False):
            return
        user = self.current_user or {}
        if not user:
            return
        folder = str(getattr(self, "auto_register_folder", "") or "").strip()
        if not folder or not os.path.isdir(folder):
            return
        if getattr(self, "_auto_scan_running", False) or getattr(self, "_extracting", False):
            return
        self._auto_scan_running = True
        self._submit_auto_task({
            "kind": "periodic",
            "folder": folder,
            "user": dict(user),
        })

    def _finish_auto_scan(self, result: dict):
        """إنهاء دورة الفحص الدوري: ملخص واحد بدل سطر لكل ملف."""
        self._auto_scan_running = False
        self._set_auto_scan_busy(False)
        if getattr(self, "_closing", False):
            return
        if result.get("unchanged") or result.get("no_files"):
            return
        error = result.get("error")
        if error:
            self.log(f"البحث التلقائي الدوري: {error}")
            return
        saved = int(result.get("saved") or 0)
        errors = result.get("errors") or []
        skipped = result.get("skipped") or []
        files = int(result.get("files") or 0)
        self._invalidate_auto_caches(result.get("updated_ids") or [])
        if not (saved or errors or skipped):
            return
        summary = f"البحث التلقائي الدوري: فحص {files} ملفًا، وحُفظت نتائج {saved} سجلًا"
        if skipped:
            summary += f"، وتُخطي {len(skipped)} ملفًا"
        if errors:
            summary += f"، وفشل {len(errors)}"
        self.log(summary + ".")
        for name, reason in skipped[:3]:
            self.log(f"  - {name}: {reason}")
        if len(skipped) > 3:
            self.log(f"  ... و{len(skipped) - 3} ملفات أخرى؛ تُعاد المحاولة عند تغيّرها.")
        for name, message in errors[:3]:
            self.log(f"  ! {name}: {message}")
        self._refresh_auto_log_window()

    # ---------- صفحة الجودة: ضبط جودة الأجهزة ----------
    def _quality_log_path(self) -> str:
        return os.path.join(BASE_DIR, "quality_log.json")

    def _load_quality_records(self) -> list:
        path = self._quality_log_path()
        try:
            with open(path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            return data if isinstance(data, list) else []
        except FileNotFoundError:
            return []
        except Exception as exc:
            self.log(f"تعذر قراءة سجل الجودة: {exc}")
            return []

    def _save_quality_records(self) -> bool:
        path = self._quality_log_path()
        try:
            tmp = path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(self.quality_records, fh, ensure_ascii=False, indent=2)
            os.replace(tmp, path)
            return True
        except Exception as exc:
            messagebox.showerror(T("خطأ"), T(f"تعذر حفظ سجل الجودة:\n{exc}"), parent=self)
            return False

    @staticmethod
    def _quality_status(value, low, high):
        num = to_number(value)
        if num is None:
            return "غير رقمي", ""
        lo = to_number(low) if str(low or "").strip() else None
        hi = to_number(high) if str(high or "").strip() else None
        if lo is None and hi is None:
            return "بدون مدى", ""
        if lo is not None and num < lo:
            return "منخفض", "fail"
        if hi is not None and num > hi:
            return "مرتفع", "fail"
        return "مقبول", "pass"

    def _build_quality_tab(self):
        """صفحة ضبط جودة الأجهزة: تسجيل قراءة يومية ومقارنتها بالمدى المقبول."""
        top = ctk.CTkFrame(self.quality_tab)
        top.pack(fill="x", padx=14, pady=(10, 4))
        ctk.CTkLabel(top, text=T("ضبط جودة الأجهزة (QC)"), font=F(16, True), anchor="w").pack(
            fill="x", padx=10, pady=(6, 0)
        )
        ctk.CTkLabel(
            top,
            text=T("أدخل قراءة الجهاز ومقارنتها بالمدى المقبول. تُحفظ القراءات محليًا في ملف quality_log.json بجانب البرنامج."),
            font=F(11), text_color="#9AA0A6", anchor="w", justify="right",
        ).pack(fill="x", padx=10, pady=(0, 6))

        form = ctk.CTkFrame(self.quality_tab)
        form.pack(fill="x", padx=14, pady=4)
        labels = (
            T("الجهاز"), T("اسم الفحص"), T("القراءة"),
            T("الحد الأدنى"), T("الحد الأعلى"), T("التاريخ"),
        )
        for col, text in enumerate(labels):
            ctk.CTkLabel(form, text=text, font=F(12, True)).grid(
                row=0, column=col, padx=6, pady=(8, 2), sticky="w"
            )
        self.qc_device = ctk.CTkComboBox(
            form,
            values=["CBC", "Chemistry", "Coagulation", "Hormones", "Microbiology"],
            width=150, font=F(12), dropdown_font=F(12),
        )
        self.qc_device.grid(row=1, column=0, padx=6, pady=(0, 8), sticky="ew")
        self.qc_device.set("CBC")
        self.qc_test = ctk.CTkEntry(
            form, width=200, font=F(12), placeholder_text=T("مثال: WBC Control Level 1")
        )
        self.qc_test.grid(row=1, column=1, padx=6, pady=(0, 8))
        self.qc_value = ctk.CTkEntry(form, width=90, font=F(12), placeholder_text=T("القيمة"))
        self.qc_value.grid(row=1, column=2, padx=6, pady=(0, 8))
        self.qc_low = ctk.CTkEntry(form, width=90, font=F(12), placeholder_text="0")
        self.qc_low.grid(row=1, column=3, padx=6, pady=(0, 8))
        self.qc_high = ctk.CTkEntry(form, width=90, font=F(12), placeholder_text="100")
        self.qc_high.grid(row=1, column=4, padx=6, pady=(0, 8))
        self.qc_date = ctk.CTkEntry(form, width=110, font=F(12))
        self.qc_date.grid(row=1, column=5, padx=6, pady=(0, 8))
        self.qc_date.insert(0, datetime.now().strftime("%d/%m/%Y"))
        ctk.CTkButton(
            form, text=T("إضافة قراءة"), width=120, height=32, font=F(12, True),
            command=self.add_quality_reading,
        ).grid(row=1, column=6, padx=(8, 10), pady=(0, 8))
        self.qc_value.bind("<Return>", lambda _e: self.add_quality_reading())

        # شريط أدوات أسفل النموذج (بدل شريط سفلي منفصل حتى لا يُقطع في النوافذ الصغيرة)
        actions = ctk.CTkFrame(form, fg_color="transparent")
        actions.grid(row=2, column=0, columnspan=7, sticky="ew", padx=6, pady=(0, 8))
        actions.grid_columnconfigure(0, weight=1)
        self.qc_count_lbl = ctk.CTkLabel(actions, text="", font=F(12, True), anchor="w")
        self.qc_count_lbl.grid(row=0, column=0, sticky="w")
        ctk.CTkButton(
            actions, text=T("تحديث"), width=90, height=30, font=F(12),
            command=self._refresh_quality_view,
        ).grid(row=0, column=1, padx=4)
        ctk.CTkButton(
            actions, text=T("حذف القراءة المحددة"), width=160, height=30,
            fg_color="#8B2635", hover_color="#641B26", font=F(12),
            command=self.delete_quality_reading,
        ).grid(row=0, column=2, padx=4)

        tree_frame = ctk.CTkFrame(self.quality_tab, fg_color="transparent")
        tree_frame.pack(fill="both", expand=True, padx=14, pady=4)
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure(
            "QC.Treeview",
            background="#2B2B2B", fieldbackground="#2B2B2B", foreground="#E6E6E6",
            rowheight=27, borderwidth=0,
        )
        style.configure(
            "QC.Treeview.Heading",
            background="#1F4E78", foreground="#FFFFFF", relief="flat",
            font=("Tahoma", 10, "bold"),
        )
        style.map("QC.Treeview", background=[("selected", "#1E6F50")])

        columns = ("date", "device", "test", "value", "low", "high", "status", "user")
        headers = {
            "date": T("التاريخ"), "device": T("الجهاز"), "test": T("الفحص"),
            "value": T("القراءة"), "low": T("الحد الأدنى"), "high": T("الحد الأعلى"),
            "status": T("الحالة"), "user": T("الحساب"),
        }
        widths = {
            "date": 110, "device": 130, "test": 220, "value": 90,
            "low": 90, "high": 90, "status": 90, "user": 120,
        }
        self.quality_tree = ttk.Treeview(
            tree_frame, columns=columns, show="headings",
            style="QC.Treeview", selectmode="extended",
        )
        for col in columns:
            self.quality_tree.heading(col, text=headers[col], anchor="center")
            self.quality_tree.column(
                col, width=widths[col], anchor="w" if col == "test" else "center"
            )
        self.quality_tree.tag_configure("pass", background="#1E3B2A", foreground="#D8F5E3")
        self.quality_tree.tag_configure("fail", background="#4A1F28", foreground="#FFE1E6")
        tree_frame.grid_rowconfigure(0, weight=1)
        tree_frame.grid_columnconfigure(0, weight=1)
        self.quality_tree.grid(row=0, column=0, sticky="nsew")
        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self.quality_tree.yview)
        vsb.grid(row=0, column=1, sticky="ns")
        self.quality_tree.configure(yscrollcommand=vsb.set)

        self.quality_records = self._load_quality_records()
        self._refresh_quality_view()

    def add_quality_reading(self):
        device = str(self.qc_device.get() or "").strip()
        test = self.qc_test.get().strip()
        raw_value = self.qc_value.get().strip()
        low = self.qc_low.get().strip()
        high = self.qc_high.get().strip()
        date_text = self.qc_date.get().strip()
        if not device or not test or not raw_value:
            messagebox.showwarning(
                T("تنبيه"), T("اكتب الجهاز واسم الفحص والقراءة أولًا."), parent=self
            )
            return
        date_value = normalize_date_input(date_text) if date_text else ""
        if date_text and not date_value:
            messagebox.showwarning(
                T("تنبيه"), T("صيغة التاريخ غير صحيحة. استخدم DD/MM/YYYY أو YYYY-MM-DD."), parent=self
            )
            return
        date_value = date_value or datetime.now().strftime("%Y-%m-%d")
        status, _tag = self._quality_status(raw_value, low, high)
        user = self.current_user or {}
        self.quality_records.insert(0, {
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "date": date_value,
            "device": device,
            "test": test,
            "value": raw_value,
            "low": low,
            "high": high,
            "status": status,
            "username": user.get("username", ""),
        })
        if not self._save_quality_records():
            self.quality_records.pop(0)
            return
        self._refresh_quality_view()
        self.qc_test.delete(0, "end")
        self.qc_value.delete(0, "end")
        self._restore_placeholder(self.qc_test)
        self._restore_placeholder(self.qc_value)
        self.log(f"تمت إضافة قراءة جودة: {device} / {test} = {raw_value} ({status}).")
        try:
            self.qc_test.focus_set()
        except Exception:
            pass

    def _refresh_quality_view(self):
        if not hasattr(self, "quality_tree"):
            return
        tree = self.quality_tree
        children = tree.get_children()
        if children:
            tree.delete(*children)
        for index, rec in enumerate(self.quality_records):
            computed_status, _computed_tag = self._quality_status(
                rec.get("value"), rec.get("low"), rec.get("high")
            )
            status = rec.get("status") or computed_status
            tag = "pass" if status == "مقبول" else (
                "fail" if status in ("مرتفع", "منخفض") else ""
            )
            tree.insert("", "end", iid=str(index), values=(
                rec.get("date") or "-",
                rec.get("device") or "-",
                rec.get("test") or "-",
                rec.get("value") or "-",
                rec.get("low") or "-",
                rec.get("high") or "-",
                status or "-",
                rec.get("username") or "-",
            ), tags=(tag,) if tag else ())
        passed = sum(
            1 for rec in self.quality_records
            if (rec.get("status") or self._quality_status(
                rec.get("value"), rec.get("low"), rec.get("high"))[0]) == "مقبول"
        )
        failed = sum(
            1 for rec in self.quality_records
            if (rec.get("status") or self._quality_status(
                rec.get("value"), rec.get("low"), rec.get("high"))[0]) in ("مرتفع", "منخفض")
        )
        try:
            self.qc_count_lbl.configure(
                text=T(
                    f"إجمالي القراءات: {len(self.quality_records)} | "
                    f"مقبولة: {passed} | مرفوضة: {failed}"
                )
            )
        except Exception:
            pass

    def delete_quality_reading(self):
        selection = list(self.quality_tree.selection())
        if not selection:
            messagebox.showwarning(T("تنبيه"), T("اختر قراءة لحذفها."), parent=self)
            return
        if not messagebox.askyesno(
            T("تأكيد الحذف"), T(f"هل تريد حذف {len(selection)} قراءة من سجل الجودة؟"), parent=self
        ):
            return
        for iid in sorted((int(i) for i in selection), reverse=True):
            if 0 <= iid < len(self.quality_records):
                del self.quality_records[iid]
        self._save_quality_records()
        self._refresh_quality_view()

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
        self._tests_scroll_to_top()

    def _render_all_rows_in_order(self):
        for item in self.test_items:
            item["frame"].pack_forget()
        for item in self.test_items:
            item["frame"].pack(fill="x", padx=6, pady=3)

    def _tests_scroll_to_top(self):
        """إرجاع قائمة تحاليل صفحة النتائج إلى أعلى القائمة عند تبديل السجل/التحليل."""
        canvas = getattr(self.tests_scroll, "_parent_canvas", None)
        if canvas is None:
            return
        try:
            canvas.yview_moveto(0.0)
        except Exception:
            pass

        def reset_after_layout():
            try:
                if not canvas.winfo_exists():
                    return
                canvas.update_idletasks()
                bbox = canvas.bbox("all")
                if bbox:
                    canvas.configure(scrollregion=bbox)
                canvas.yview_moveto(0.0)
            except Exception:
                pass

        try:
            self.after_idle(reset_after_layout)
        except Exception:
            reset_after_layout()

    def _clamp_tests_scroll(self):
        """تحديث منطقة التمرير بعد حذف الصفوف حتى لا تبقى الصفحة على مساحة فارغة."""
        def apply():
            try:
                canvas = getattr(self.tests_scroll, "_parent_canvas", None)
                if canvas is None or not canvas.winfo_exists():
                    return
                bbox = canvas.bbox("all")
                if not bbox:
                    canvas.yview_moveto(0.0)
                    return
                canvas.configure(scrollregion=bbox)
                content_h = max(0, bbox[3] - bbox[1])
                view_h = canvas.winfo_height()
                if view_h <= 1 or content_h <= view_h:
                    canvas.yview_moveto(0.0)
                    return
                first, _last = canvas.yview()
                max_top = max(0, content_h - view_h)
                if first * content_h > max_top:
                    canvas.yview_moveto(max_top / content_h)
            except Exception:
                pass

        try:
            self.after_idle(apply)
        except Exception:
            apply()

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
        if not self._reset_result_form(ask=True):
            return
        self.log("تم مسح كل النتائج وبيانات المريض.")

    def _reset_result_form(self, ask: bool = False) -> bool:
        """تفريغ النتائج وبيانات المريض مع الإبقاء على صفوف التحاليل الحالية."""
        if ask and not messagebox.askyesno(
            T("مسح النتائج"),
            T("هل تريد مسح كل النتائج الحالية وبيانات المريض؟"),
        ):
            return False

        # مسح نتائج التحاليل
        for it in self.test_items:
            it["result_entry"].delete(0, "end")
        self.result_cache = {}
        self.last_boxes = []
        self.last_text = ""
        self.last_raw_text = ""
        self.ocr_tried = set()
        # مسح وضع التعديل: العملية التالية ستكون سجلًا جديدًا
        if self._editing_report_id is not None:
            self._editing_report_id = None
            self._editing_order = False
            self._edit_carry_rows = []
            try:
                self.save_btn.configure(text=T("حفظ النتائج"))
            except Exception:
                pass

        # مسح بيانات المريض
        patient_entries = (
            self.patient_name_entry,
            self.patient_no_entry,
            self.lab_no_entry,
            self.age_entry,
            self.sex_entry,
            self.location_entry,
            self.doctor_entry,
            self.national_id_entry,
            self.lab_manager_entry,
        )
        for entry in patient_entries:
            entry.delete(0, "end")
        # مسح تعليق النتيجة الحالية
        self._comment_title = ""
        self._comment_note = ""
        try:
            self.comment_btn.configure(text=T("إضافة تعليق"))
        except Exception:
            pass
        if self.current_sex != "F":
            self._set_sex("F", write_entry=False)  # بيانات مريض جديدة: نعود للرفرنس الأساسي

        # مسح الصورة المختارة وإغلاق نافذة استعراضها
        self.selected_image_path.set("")
        # إعادة إظهار مجلد التسجيل التلقائي المحفوظ إن وُجد
        self._show_auto_register_folder()
        if self._image_window_alive():
            self._img_win.destroy()
        self._img_win = None

        # تصفير شريط التقدم
        self._extracting = False
        self._pb_value = 0.0
        self._pb_stage = ""
        self.progress_bar.set(0)
        self.progress_lbl.configure(text="")

        # إعادة النصوص التوضيحية (placeholders) بعد التفريغ
        try:
            self.save_btn.focus_set()
        except Exception:
            pass
        for entry in patient_entries:
            self._restore_placeholder(entry)
        for it in self.test_items:
            self._restore_placeholder(it["result_entry"])
        # بعد إنهاء تعديل سجل: تبقى صفوف السجل/التحاليل الحالية كما هي
        self._update_record_kind_label()
        return True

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

    # ---------- الوحدات والتحاليل (بديل نظام القوالب) ----------
    def _update_record_kind_label(self):
        """عرض نوع السجل الحالي: وحدة تحاليل فردية أو مجموعة."""
        try:
            if not self.test_items:
                text = T("لا توجد تحاليل بعد — اختر من سجل التحاليل")
            else:
                kind, value = sheet_kind(self.current_template_name)
                if kind == "panel":
                    text = T(f"مجموعة: {value}")
                else:
                    text = T(f"وحدة: {value or record_unit(self.current_template_name)}")
            self.record_kind_lbl.configure(text=text)
        except Exception:
            pass

    def on_unit_selected(self, value):
        """اختيار الوحدة المستهدفة للتحاليل الجديدة."""
        value = str(value or "").strip()
        if not value:
            return
        if self.test_items:
            current = record_unit(self.current_template_name)
            if current and canon(current) != canon(value):
                messagebox.showinfo(
                    T("الوحدة"),
                    T(
                        f"السجل الحالي لوحدة {current}. احفظ السجل أو اضغط «مسح التحاليل» "
                        f"قبل الانتقال إلى وحدة {value}."
                    ),
                    parent=self,
                )
                try:
                    self.unit_var.set(current)
                except Exception:
                    pass
                return
        self.current_unit_name = value
        if not self.test_items:
            self.current_template_name = value
        self._update_record_kind_label()

    def clear_test_rows_only(self):
        """مسح تحاليل السجل الحالي دون المساس ببيانات المريض."""
        if not self.test_items:
            return
        if not messagebox.askyesno(
            T("مسح التحاليل"),
            T("هل تريد مسح كل تحاليل السجل الحالي؟\nلن تُمسح بيانات المريض المحفوظة."),
            parent=self,
        ):
            return
        self._clear_test_rows()
        self._edit_carry_rows = []
        self.current_template_name = self.current_unit_name or (
            UNIT_NAMES[0] if UNIT_NAMES else ""
        )
        self._update_record_kind_label()
        self.log("تم مسح تحاليل السجل الحالي.")

    def _add_catalog_item_to_sheet(self, item: dict) -> bool:
        """إضافة تحليل فردي أو مجموعة من كتالوج التحاليل إلى سجل النتائج الحالي."""
        name = str(item.get("name") or "").strip()
        if not name:
            return False
        kind = str(item.get("kind") or "single")
        section = str(item.get("section") or "").strip()

        if kind == "panel":
            if self.test_items:
                _ok, reason = can_add_to_sheet(
                    self.current_template_name, item, bool(self.test_items)
                )
                messagebox.showwarning(
                    T("مجموعة تحاليل"), T(reason or "أنشئ سجلًا جديدًا للمجموعة."),
                    parent=self,
                )
                return False
            rows = panel_rows(name)
            if not rows:
                messagebox.showwarning(
                    T("تنبيه"),
                    T(f"لا توجد تحاليل فرعية محفوظة للمجموعة: {name}"),
                    parent=self,
                )
                return False
            self._clear_test_rows()
            for row in rows:
                self._append_test_item(
                    name=row.get("name", ""),
                    ref_val=row.get("ref", ""),
                    unit_val=row.get("unit", ""),
                    result_val=self._lookup_result(
                        row.get("name", ""), row.get("ref", "")
                    ),
                )
            self.current_template_name = name
            self.current_unit_name = section or record_unit(name) or self.current_unit_name
            try:
                self.unit_var.set(self.current_unit_name)
            except Exception:
                pass
            self._render_all_rows_in_order()
            self._update_record_kind_label()
            self.log(
                f"تمت إضافة المجموعة '{name}' إلى سجل النتائج "
                f"({len(rows)} تحليل - وحدة {record_unit(name) or section})."
            )
            bump_test_usage(name)
            return True

        ok, reason = can_add_to_sheet(
            self.current_template_name, item, bool(self.test_items)
        )
        if not ok:
            messagebox.showwarning(T("تنبيه"), T(reason), parent=self)
            return False
        existing = {canon(it["name_entry"].get()) for it in self.test_items}
        if canon(name) in existing:
            self.log(f"التحليل '{name}' موجود بالفعل في السجل الحالي.")
            return False

        if not self.test_items:
            self.current_template_name = section or name
        self.current_unit_name = section or self.current_unit_name
        try:
            self.unit_var.set(self.current_unit_name)
        except Exception:
            pass
        self._append_test_item(
            name=name,
            ref_val=str(item.get("ref") or ""),
            unit_val=str(item.get("unit") or ""),
            result_val=self._lookup_result(name, str(item.get("ref") or "")),
            ref_male=str(item.get("ref_male") or ""),
            price_val=str(item.get("price") or ""),
        )
        self._render_all_rows_in_order()
        self._update_record_kind_label()
        try:
            new_item = self.test_items[-1]
            new_item["result_entry"].focus_set()
            self._last_focus = (new_item, "result_entry")
            self._scroll_test_row_into_view(new_item)
        except Exception:
            pass
        self.log(
            f"تمت إضافة التحليل '{name}' من سجل التحاليل "
            f"(الوحدة: {section or '-'})."
        )
        bump_test_usage(name)
        return True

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
        row_frame = tk.Frame(self.tests_scroll, bg=FAST_ROW_BG)

        name_entry = FastEntry(row_frame, width=120, font=FT(12), placeholder_text=T("التحليل"))
        name_entry.insert(0, name)
        name_entry.pack(side="left", padx=(8, 4), ipady=2)

        res_entry = FastEntry(
            row_frame, width=120, font=FT(12), placeholder_text=T("النتيجة")
        )
        result_text = limit_decimals(result_val)
        if result_text and not is_zero_value(result_text):
            res_entry.insert(0, result_text)
        res_entry.pack(side="left", padx=4, ipady=2)
        res_entry.bind("<FocusOut>", lambda _e, e=res_entry: self._normalize_result_entry(e), add="+")
        res_entry.bind("<Return>", lambda _e, e=res_entry: self._normalize_result_entry(e), add="+")

        ref_entry = FastEntry(
            row_frame, width=155, font=FT(12), placeholder_text="12.0 - 15.5"
        )
        shown_ref = ref_male if (self.current_sex == "M" and ref_male.strip()) else ref_val
        if shown_ref:
            # خانة الرفرنس تقبل أي نص (رقمي أو وصفي) دون تحقق
            self._insert_entry_text(ref_entry, limit_ref_decimals(shown_ref), bypass_validation=True)
        ref_entry.pack(side="left", padx=4, ipady=2)
        ref_entry.bind("<FocusOut>", lambda _e, e=ref_entry: self._normalize_ref_entry(e), add="+")
        ref_entry.bind("<Return>", lambda _e, e=ref_entry: self._normalize_ref_entry(e), add="+")

        unit_entry = FastEntry(row_frame, width=100, font=FT(12), placeholder_text="Unit")
        if unit_val:
            unit_entry.insert(0, unit_val)
        unit_entry.pack(side="left", padx=4, ipady=2)

        price_entry = FastEntry(
            row_frame, width=90, font=FT(12), placeholder_text=T("السعر"),
            validate="key", validatecommand=self._num_entry_vcmd,
        )
        price_text = limit_decimals(price_val)
        if price_text and to_number(price_text) is not None:
            price_entry.insert(0, price_text)
        price_entry.pack(side="left", padx=4, ipady=2)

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

        # تذكّر آخر حقل مستخدم في الصف لتنتقل الأسهم إلى نفس العمود في التحليل التالي/السابق
        for field_key in ("name_entry", "result_entry", "ref_entry", "unit_entry", "price_entry"):
            try:
                item[field_key].bind(
                    "<FocusIn>",
                    lambda _e, it=item, k=field_key: self._remember_test_focus(it, k),
                    add="+",
                )
            except Exception:
                pass

        # أسهم الكيبورد داخل خانة النتيجة: ▲/▼ تنتقل لنتيجة التحليل الأعلى/الأسفل
        for key_name, key_delta in (("<Up>", -1), ("<Down>", 1)):
            try:
                item["result_entry"].bind(
                    key_name,
                    lambda _e, it=item, d=key_delta: self._move_result_focus(it, d),
                    add="+",
                )
            except Exception:
                pass

        # أزرار Tk عادية بدل CTkButton: نفس الوظيفة برسم أخف بكثير
        tk.Button(
            row_frame, text=T("حذف"), font=FT(10, True), width=6, bg="#8B2635", fg="#FFFFFF",
            activebackground="#641B26", activeforeground="#FFFFFF", relief="flat", bd=0,
            highlightthickness=0, cursor="hand2", command=lambda it=item: self.remove_test_item(it),
        ).pack(side="right", padx=(6, 2), pady=2)
        # ▼/▲ ينقلان صف التحليل نفسه للأسفل/الأعلى (ترتيب التحاليل)
        tk.Button(
            row_frame, text="▼", font=FT(10), width=3, bg="#3B4252", fg="#FFFFFF",
            activebackground="#2E3440", activeforeground="#FFFFFF", relief="flat", bd=0,
            highlightthickness=0, cursor="hand2", command=lambda it=item: self.move_item_down(it),
        ).pack(side="right", padx=2, pady=2)
        tk.Button(
            row_frame, text="▲", font=FT(10), width=3, bg="#3B4252", fg="#FFFFFF",
            activebackground="#2E3440", activeforeground="#FFFFFF", relief="flat", bd=0,
            highlightthickness=0, cursor="hand2", command=lambda it=item: self.move_item_up(it),
        ).pack(side="right", padx=2, pady=2)

        self.test_items.append(item)

    def _move_item(self, item: dict, delta: int):
        """نقل صف التحليل للأعلى/الأسفل مع الحفاظ على القيم والعمود الذي كان عليه التركيز."""
        try:
            idx = self.test_items.index(item)
        except ValueError:
            return
        target = idx + delta
        if target < 0 or target >= len(self.test_items):
            return

        last_item, last_key = getattr(self, "_last_focus", (None, None))
        field_key = last_key if last_item is item else "result_entry"
        if field_key not in {"name_entry", "result_entry", "ref_entry", "unit_entry", "price_entry"}:
            field_key = "result_entry"

        self.test_items[idx], self.test_items[target] = self.test_items[target], self.test_items[idx]
        self._render_all_rows_in_order()

        entry = item.get(field_key) or item.get("result_entry")
        if entry is not None:
            try:
                entry.focus_set()
                inner = getattr(entry, "_entry", None)
                if inner is not None:
                    inner.icursor("end")
            except Exception:
                pass
        self._last_focus = (item, field_key)
        self._scroll_test_row_into_view(item)

    def move_item_up(self, item: dict):
        self._move_item(item, -1)

    def move_item_down(self, item: dict):
        self._move_item(item, 1)

    # ---------- التنقل العمودي بين التحاليل بأسهم الكيبورد ▲ / ▼ ----------
    def _remember_test_focus(self, item: dict, field_key: str):
        self._last_focus = (item, field_key)

    def _move_result_focus(self, item: dict, delta: int):
        """سهم الكيبورد ▲/▼ داخل خانة النتيجة: الانتقال لنتيجة التحليل الأعلى/الأسفل."""
        self._remember_test_focus(item, "result_entry")
        self._focus_relative_test(item, delta)
        return "break"

    def _scroll_test_row_into_view(self, item: dict):
        """تمرير قائمة التحاليل حتى يظهر الصف المحدد."""
        def _do():
            try:
                self.tests_scroll.update_idletasks()
                canvas = getattr(self.tests_scroll, "_parent_canvas", None)
                if canvas is None:
                    return
                bbox = canvas.bbox("all")
                if not bbox:
                    return
                total = max(bbox[3] - bbox[1], 1)
                y = item["frame"].winfo_y()
                canvas.yview_moveto(max(0.0, min(1.0, (y - 20) / total)))
            except Exception:
                pass
        try:
            self.after(10, _do)
        except Exception:
            _do()

    def _focus_relative_test(self, item: dict, delta: int):
        """سهم الكيبورد ▲/▼: الانتقال للتحليل الأعلى/الأسفل مع البقاء في نفس العمود (النتيجة افتراضيًا)."""
        try:
            idx = self.test_items.index(item)
        except ValueError:
            return
        target_idx = idx + delta
        if target_idx < 0 or target_idx >= len(self.test_items):
            return
        last_item, last_key = getattr(self, "_last_focus", (None, None))
        field_key = last_key if last_item is item else "result_entry"
        if field_key not in {"name_entry", "result_entry", "ref_entry", "unit_entry", "price_entry"}:
            field_key = "result_entry"
        target = self.test_items[target_idx]
        entry = target.get(field_key) or target.get("result_entry")
        if entry is None:
            return
        try:
            entry.focus_set()
            inner = getattr(entry, "_entry", None)
            if inner is not None:
                inner.icursor("end")
        except Exception:
            pass
        self._last_focus = (target, field_key)
        self._scroll_test_row_into_view(target)

    # ---------- نافذة سجل التحاليل (مكتبة كل التحاليل) ----------
    def open_test_library(self, target="home"):
        """نافذة تحوي كل التحاليل (الاسم/الرفرنس/الوحدة)؛ الضغط على التحليل يضيفه للقائمة.
        target="register" يضيف التحليل إلى جدول طلب صفحة التسجيل بدل صفحة تسجيل النتائج."""
        target = "register" if str(target).strip().lower() == "register" else "home"
        existing_win = self._library_win
        try:
            if existing_win is not None and existing_win.winfo_exists():
                if getattr(existing_win, "_library_target", "home") == target:
                    existing_win.deiconify()
                    existing_win.lift()
                    return
                # النافذة مفتوحة لصفحة أخرى: نغلقها ونفتحها بالهدف المطلوب
                existing_win.destroy()
                self._library_win = None
        except Exception:
            pass

        win = ctk.CTkToplevel(self)
        self._library_win = win
        win._library_target = target
        win.title(
            T("سجل التحاليل — إضافة إلى طلب التسجيل")
            if target == "register" else T("سجل التحاليل")
        )
        win.geometry("900x640")
        win.minsize(680, 460)
        win.transient(self)
        register_child_window(win)
        set_window_icon(win)

        top = ctk.CTkFrame(win, fg_color="transparent")
        top.pack(fill="x", padx=14, pady=(12, 4))
        ctk.CTkLabel(top, text=T("سجل التحاليل"), font=F(15, True)).pack(side="right", padx=(6, 10))
        search_box = ctk.CTkFrame(top, fg_color="transparent")
        search_box.pack(side="left", padx=6)
        ctk.CTkLabel(
            search_box, text=T(": البحث :"), font=F(12, True)
        ).pack(side="right", padx=(8, 6))
        search_var = tk.StringVar()
        search_entry = ctk.CTkEntry(
            search_box, textvariable=search_var, width=240, font=F(12),
            placeholder_text=T("ابحث باسم التحليل..."),
        )
        search_entry.pack(side="left", padx=(0, 4))

        # فلتر الوحدة بجانب البحث مباشرة
        unit_filter_values = [AUTO_ALL_LABEL, "كل الوحدات"] + list(UNIT_NAMES)
        default_unit = AUTO_ALL_LABEL
        ctk.CTkLabel(
            search_box, text=T("الوحدة:"), font=F(12, True)
        ).pack(side="left", padx=(10, 4))
        lib_unit_var = tk.StringVar(value=default_unit)
        lib_unit_combo = ctk.CTkComboBox(
            search_box, values=unit_filter_values,
            variable=lib_unit_var, width=170, font=F(12), dropdown_font=F(12),
            command=lambda _v: render(),
        )
        lib_unit_combo.pack(side="left", padx=(0, 4))
        win._library_unit_var = lib_unit_var
        win._library_search_box = search_box
        win._library_unit_combo = lib_unit_combo

        # ترتيب القائمة: الأكثر استخدامًا (تلقائي) أو أبجديًا
        ctk.CTkLabel(
            search_box, text=T("ترتيب:"), font=F(12, True)
        ).pack(side="left", padx=(8, 4))
        lib_sort_var = tk.StringVar(value=SORT_BY_USAGE_LABEL)
        lib_sort_combo = ctk.CTkComboBox(
            search_box, values=[SORT_BY_USAGE_LABEL, SORT_BY_NAME_LABEL],
            variable=lib_sort_var, width=140, font=F(12), dropdown_font=F(12),
            command=lambda _v: render(),
        )
        lib_sort_combo.pack(side="left", padx=(0, 4))
        win._library_sort_var = lib_sort_var

        count_lbl = ctk.CTkLabel(top, text="", font=F(11))
        count_lbl.pack(side="left", padx=6)

        # إضافة تحليل جديد بالرفرنس والوحدة مباشرة تحت خانة البحث.
        # عناوين ثابتة فوق كل صندوق بدل النص الباهت (لأنه لا يظهر بشكل موثوق مع Tk العادي).
        add_box = ctk.CTkFrame(win, fg_color="transparent")
        add_box.pack(fill="x", padx=14, pady=(2, 6))
        for col, weight in ((1, 3), (2, 2), (3, 2)):
            add_box.grid_columnconfigure(col, weight=weight)

        ctk.CTkLabel(add_box, text=T("إضافة تحليل:"), font=F(12, True)).grid(
            row=0, column=0, rowspan=2, padx=(8, 12), sticky="e"
        )

        add_fields = (
            ("اسم التحليل", 190),
            ("Ref. Range", 135),
            ("الوحدة", 105),
        )
        add_entries = []
        add_vars = []
        for idx, (header, width) in enumerate(add_fields, start=1):
            ctk.CTkLabel(
                add_box, text=T(header), font=F(11), anchor="w",
                text_color=("#555555", "#B0B0B0"),
            ).grid(row=0, column=idx, padx=4, pady=(0, 2), sticky="w")
            var = tk.StringVar()
            entry = ctk.CTkEntry(add_box, textvariable=var, width=width, font=F(12))
            entry.grid(row=1, column=idx, padx=4, pady=(0, 2), sticky="ew")
            add_entries.append(entry)
            add_vars.append(var)

        add_btn = ctk.CTkButton(
            add_box, text=T("+ إضافة"), width=85, font=F(12, True),
            fg_color="#1E6F50", hover_color="#15523B",
            command=lambda: add_custom(),
        )
        add_btn.grid(row=1, column=4, padx=(6, 4), pady=(0, 2), sticky="w")
        clear_custom_btn = ctk.CTkButton(
            add_box, text=T("مسح التحاليل المضافة"), width=150, font=F(11),
            fg_color="#8B2635", hover_color="#641B26",
            command=lambda: clear_custom(),
        )
        clear_custom_btn.grid(row=1, column=5, padx=(0, 2), pady=(0, 2), sticky="w")

        ctk.CTkLabel(
            win,
            text=T(
                "اكتب اسم التحليل غير الموجود واضغط إضافة ليُحفظ في سجل التحاليل. "
                + (
                    "انقر مرتين على أي تحليل لإضافته إلى سجل وحدته في طلب التسجيل."
                    " التحليل الفردي يُجمع في سجل وحدته، والمجموعة تُحفظ في سجل مستقل."
                    if target == "register" else
                    "انقر مرتين على أي تحليل لإضافته إلى سجل النتائج الحالي."
                    " التحليل الفردي يُجمع في سجل وحدته، والمجموعة تُحفظ في سجل مستقل."
                )
            ),
            font=F(11),
        ).pack(fill="x", padx=18, pady=(0, 4))

        # جدول Tk/ttk بدل مئات عناصر CustomTkinter: يفتح ويُفلتر فورًا
        list_box = ctk.CTkFrame(win, fg_color="transparent")
        list_box.pack(fill="both", expand=True, padx=12, pady=(0, 6))
        list_box.grid_rowconfigure(0, weight=1)
        list_box.grid_columnconfigure(0, weight=1)

        style = ttk.Style(win)
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure(
            "Library.Treeview",
            background="#2B2B2B", fieldbackground="#2B2B2B", foreground="#E6E6E6",
            rowheight=30, borderwidth=0,
        )
        style.configure(
            "Library.Treeview.Heading",
            background="#1F4E78", foreground="#FFFFFF", relief="flat",
            font=("Tahoma", 10, "bold"),
        )
        style.map("Library.Treeview", background=[("selected", "#1E6F50")])

        lib_tree = ttk.Treeview(
            list_box, columns=("name", "kind", "ref", "section", "unit", "usage"),
            show="headings", style="Library.Treeview", selectmode="browse",
        )
        lib_tree.heading("name", text=T("اسم التحليل"), anchor="center")
        lib_tree.heading("kind", text=T("النوع"), anchor="center")
        lib_tree.heading("ref", text=T("المدى المرجعي"), anchor="center")
        lib_tree.heading("section", text=T("الوحدة"), anchor="center")
        lib_tree.heading("unit", text=T("وحدة القياس"), anchor="center")
        lib_tree.heading("usage", text=T("الاستخدام"), anchor="center")
        lib_tree.column("name", width=230, anchor="w")
        lib_tree.column("kind", width=70, anchor="center")
        lib_tree.column("ref", width=250, anchor="w")
        lib_tree.column("section", width=125, anchor="w")
        lib_tree.column("unit", width=80, anchor="center")
        lib_tree.column("usage", width=80, anchor="center")
        lib_tree.grid(row=0, column=0, sticky="nsew")
        lib_vsb = ttk.Scrollbar(list_box, orient="vertical", command=lib_tree.yview)
        lib_vsb.grid(row=0, column=1, sticky="ns")
        lib_tree.configure(yscrollcommand=lib_vsb.set)

        status_lbl = ctk.CTkLabel(win, text="", font=F(11), anchor="e")
        status_lbl.pack(fill="x", padx=18, pady=(0, 8))

        def add_item(lib_item: dict):
            chosen_unit = ""
            try:
                chosen_unit = str(lib_unit_var.get() or "").strip()
            except Exception:
                chosen_unit = ""
            item = dict(lib_item)
            if chosen_unit and chosen_unit != "كل الوحدات":
                if item.get("kind") == "single" and self._catalog_item_for_name(
                    item.get("name", "")
                ):
                    # تحليل كتالوج: تبقى وحدته الأصلية حتى لو اختلف الفلتر
                    pass
                else:
                    item["section"] = chosen_unit
            added = self._add_test_from_library(item, target=target)
            try:
                if added:
                    section = item.get("section") or ""
                    suffix = f" ← {section}" if section else ""
                    status_lbl.configure(
                        text=T(f"تمت الإضافة: {lib_item.get('name', '')}{suffix}")
                    )
                else:
                    status_lbl.configure(text=T(f"موجود بالفعل: {lib_item.get('name', '')}"))
            except Exception:
                pass

        def _select_library_item(name: str) -> bool:
            """تحديد تحليل في الجدول بالاسم وإظهاره."""
            key = canon(name)
            for iid, item in items_by_iid.items():
                if canon(item.get("name", "")) == key:
                    try:
                        lib_tree.selection_set(iid)
                        lib_tree.see(iid)
                    except Exception:
                        pass
                    return True
            return False

        def add_custom():
            """حفظ تحليل جديد غير موجود في مكتبة التحاليل (يبقى بعد إغلاق البرنامج)."""
            name = add_vars[0].get().strip()
            if not name:
                status_lbl.configure(text=T("اكتب اسم التحليل أولًا."))
                add_entries[0].focus_set()
                return
            ref_val = add_vars[1].get().strip()
            unit_val = add_vars[2].get().strip()
            section = ""
            try:
                chosen = str(lib_unit_var.get() or "").strip()
                if chosen in UNIT_NAMES:
                    section = chosen
            except Exception:
                section = ""

            existing = {canon(it.get("name", "")) for it in all_library_items()}
            if canon(name) in existing:
                status_lbl.configure(text=T(f"موجود بالفعل في السجل: {name}"))
                if search_var.get().strip():
                    search_var.set("")
                else:
                    render()
                _select_library_item(name)
                return

            custom = load_custom_library_items()
            custom.append({
                "name": name, "ref": ref_val, "unit": unit_val,
                "kind": "single", "section": section or "Other",
            })
            try:
                save_custom_library_items(custom)
                self._order_search_corpus = None
            except Exception as exc:
                status_lbl.configure(text=T(f"تعذر حفظ التحليل في السجل: {exc}"))
                return

            for var in add_vars:
                var.set("")
            if search_var.get().strip():
                search_var.set("")
            else:
                render()
            _select_library_item(name)
            status_lbl.configure(text=T(f"تمت إضافة {name} إلى سجل التحاليل وحفظه."))
            add_entries[0].focus_set()

        for entry in add_entries:
            entry.bind("<Return>", lambda _e: add_custom(), add="+")

        items_by_iid: dict = {}

        def render(*_args):
            all_items = all_library_items()
            try:
                unit_filter = str(lib_unit_var.get() or "").strip()
            except Exception:
                unit_filter = ""
            items = filter_library_items(all_items, search_var.get(), unit_filter)
            usage = load_test_usage()
            try:
                sort_mode = str(lib_sort_var.get() or "").strip()
            except Exception:
                sort_mode = SORT_BY_USAGE_LABEL
            items = sort_library_items(items, usage, sort_mode)
            count_lbl.configure(text=T(f"{len(items)} تحليل"))
            children = lib_tree.get_children()
            if children:
                lib_tree.delete(*children)
            items_by_iid.clear()
            for idx, lib_item in enumerate(items):
                iid = str(idx)
                ref = lib_item.get("ref", "") or "-"
                male = lib_item.get("ref_male", "")
                ref_text = f"F: {ref}   |   M: {male}" if male else ref
                kind_text = T("مجموعة") if lib_item.get("kind") == "panel" else T("فردي")
                used = int(usage.get(canon(lib_item.get("name", "")), 0))
                lib_tree.insert("", "end", iid=iid, values=(
                    lib_item.get("name", ""),
                    kind_text,
                    ref_text,
                    lib_item.get("section", "") or "-",
                    lib_item.get("unit", "") or "-",
                    used or "-",
                ))
                items_by_iid[iid] = lib_item

        win._library_tree = lib_tree
        win._library_status = status_lbl
        win._library_render = render

        def clear_custom():
            """مسح التحاليل التي أضافها المستخدم إلى السجل (دون المساس بتحاليل المكتبة الأصلية)."""
            custom = load_custom_library_items()
            if not custom:
                status_lbl.configure(text=T("لا توجد تحاليل مضافة لمسحها."))
                return
            if not messagebox.askyesno(
                T("مسح التحاليل المضافة"),
                T(f"هل تريد مسح {len(custom)} تحليلًا مضافًا من سجل التحاليل؟\n"
                  "لن تتأثر تحاليل المكتبة الأصلية."),
                parent=win,
            ):
                return
            try:
                os.remove(custom_library_file())
                self._order_search_corpus = None
            except FileNotFoundError:
                self._order_search_corpus = None
            except Exception as exc:
                status_lbl.configure(text=T(f"تعذر مسح التحاليل المضافة: {exc}"))
                return
            if search_var.get().strip():
                search_var.set("")
            else:
                render()
            status_lbl.configure(text=T("تم مسح التحاليل المضافة من سجل التحاليل."))

        def _on_library_double_click(event):
            """النقر المزدوج على أي تحليل يضيفه إلى القائمة."""
            iid = lib_tree.identify_row(event.y)
            lib_item = items_by_iid.get(iid)
            if lib_item:
                add_item(lib_item)

        lib_tree.bind("<Double-1>", _on_library_double_click)

        search_var.trace_add("write", lambda *_a: render())
        render()
        search_entry.focus_set()

    def _add_library_test_to_order(self, lib_item: dict, template: str = None) -> bool:
        """إضافة تحليل من سجل التحاليل إلى جدول طلب صفحة التسجيل.

        الفردي يُضاف إلى سجل وحدته، والمجموعة تُحفظ في رأس مجموعة مستقل.
        """
        name = str(lib_item.get("name") or "").strip()
        if not name or not hasattr(self, "_order_rows"):
            return False
        item = dict(lib_item)
        if not item.get("kind"):
            item = self._catalog_item_for_name(name) or item
            item.setdefault("name", name)
            item.setdefault("kind", "single")
        if not item.get("section"):
            try:
                item["section"] = str(self.reg_unit_var.get() or "").strip()
            except Exception:
                item["section"] = ""
        return self._order_add_catalog_item(item)

    def _add_test_from_library(self, lib_item: dict, target: str = "home",
                               template: str = None) -> bool:
        """إضافة تحليل من سجل التحاليل إلى سجل النتائج أو طلب التسجيل."""
        if str(target).strip().lower() == "register":
            return self._add_library_test_to_order(lib_item, template=template)
        name = str(lib_item.get("name") or "").strip()
        if not name:
            return False
        item = dict(lib_item)
        if not item.get("kind"):
            resolved = self._catalog_item_for_name(name)
            item = resolved or item
            item.setdefault("name", name)
            item.setdefault("kind", "single")
        return self._add_catalog_item_to_sheet(item)

    def remove_test_item(self, item: dict):
        if item in self.test_items:
            self.test_items.remove(item)
        item["frame"].destroy()
        self._clamp_tests_scroll()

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
            title="اختر صورة أو ملف تقرير",
            filetypes=[
                ("صور وملفات تقارير", "*.jpg *.jpeg *.png *.bmp *.webp *.tif *.tiff *.pdf *.txt"),
                ("Images", "*.jpg *.jpeg *.png *.bmp *.webp *.tif *.tiff"),
                ("PDF", "*.pdf"),
                ("Text", "*.txt"),
                ("All files", "*.*"),
            ],
        )
        if file_path:
            self.selected_image_path.set(file_path)
            self.last_boxes, self.last_text, self.ocr_tried = [], "", set()
            self.log(f"تم اختيار الملف: {file_path}")
            if self._image_window_alive() and self._is_image_file(file_path):
                self._img_win.load(file_path)  # تحديث نافذة الاستعراض المفتوحة بالصورة الجديدة

    @staticmethod
    def _is_image_file(path: str) -> bool:
        return os.path.splitext(str(path or "").lower())[1] in IMAGE_FILE_EXTS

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
        if not self._is_image_file(path):
            messagebox.showinfo(
                T("استعراض الصورة"),
                T("هذا الملف ليس صورة قابلة للعرض.\nملفات PDF/TXT تُستخرج مباشرة عند الضغط على زر الاستخراج."),
                parent=self,
            )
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
            messagebox.showwarning(T("تنبيه"), T("يرجى اختيار ملف صورة أو PDF/TXT صحيح أولاً."))
            return
        if os.path.isdir(img_path):
            # مسار مجلد = تشغيل التسجيل التلقائي للنتائج من ملفات TXT داخله
            self.auto_register_from_folder(img_path)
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
                shown = truncate_decimals(val) if val else ""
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
        # تاريخ ووقت الحفظ يظهر أعلى النتيجة: للسجل المفتوح تاريخه الأصلي،
        # وللمعاينة قبل الحفظ وقت اللحظة الحالية.
        record_created = ""
        editing_id = getattr(self, "_editing_report_id", None)
        if editing_id:
            try:
                record_created = str((self.db.get_report(editing_id) or {}).get("created_at") or "")
            except Exception:
                record_created = ""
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
            # تعليق النتيجة الحالية (يُحفظ مع السجل ويظهر أسفل النتيجة في PDF)
            "comment_title": str(getattr(self, "_comment_title", "") or "").strip(),
            "comment_note": str(getattr(self, "_comment_note", "") or "").strip(),
            "created_at": record_created or datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }

    @staticmethod
    def _set_entry_text(entry, text: str):
        text = str(text or "")
        entry.delete(0, "end")
        if text:
            entry.insert(0, text)

    @staticmethod
    def _restore_placeholder(entry):
        """إظهار النص التوضيحي الخافت داخل الصندوق الفارغ مرة أخرى."""
        try:
            entry._is_focused = False
            entry._activate_placeholder()
        except Exception:
            try:
                entry.configure(placeholder_text=entry.cget("placeholder_text"))
            except Exception:
                pass

    def _force_upper_patient_no(self, _event=None):
        """إبقاء رقم المريض بأحرف كبيرة دائمًا."""
        entry = getattr(_event, "widget", None) or self.patient_no_entry
        try:
            value = entry.get()
        except Exception:
            return
        upper = value.upper()
        if value == upper:
            return
        try:
            pos = entry.index("insert")
        except Exception:
            pos = None
        entry.delete(0, "end")
        if upper:
            entry.insert(0, upper)
        if pos is not None:
            try:
                entry.icursor(pos)
            except Exception:
                pass

    def open_comment_dialog(self):
        """إضافة تعليق/ملاحظة للنتيجة الحالية (يظهر أسفل نتيجة التحليل)."""
        win = ctk.CTkToplevel(self)
        win.title(T("تعليق على النتيجة"))
        # أصغر بنسبة 30% عن الحجم السابق (680x540)
        win.geometry("480x380")
        win.minsize(400, 320)
        win.transient(self)
        try:
            win.grab_set()
        except Exception:
            pass

        container = ctk.CTkFrame(win, fg_color="transparent")
        container.pack(fill="both", expand=True, padx=12, pady=10)

        ctk.CTkLabel(
            container, text=T("عنوان التعليق (اختياري):"), font=F(12, True)
        ).pack(anchor="w", pady=(0, 4))
        title_var = tk.StringVar(value=str(getattr(self, "_comment_title", "") or ""))
        title_entry = ctk.CTkEntry(container, textvariable=title_var, font=F(12), height=32)
        title_entry.pack(fill="x", pady=(0, 8))

        # الأزرار أسفل النافذة أولاً حتى تبقى ظاهرة دائماً
        btns = ctk.CTkFrame(container, fg_color="transparent")
        btns.pack(side="bottom", fill="x", pady=(8, 0))

        ctk.CTkLabel(
            container,
            text=T("الملاحظات / التعليق (يظهر أسفل نتيجة التحليل مباشرة):"),
            font=F(12, True),
        ).pack(anchor="w", pady=(0, 4))

        note_box = ctk.CTkTextbox(container, font=F(12), wrap="word")
        note_box.pack(fill="both", expand=True)
        existing_note = str(getattr(self, "_comment_note", "") or "")
        if existing_note:
            note_box.insert("1.0", existing_note)

        def _refresh_comment_btn():
            has = bool(str(getattr(self, "_comment_title", "") or "").strip() or str(getattr(self, "_comment_note", "") or "").strip())
            try:
                self.comment_btn.configure(text=T("تعديل التعليق") if has else T("إضافة تعليق"))
            except Exception:
                pass

        def _save():
            self._comment_title = title_var.get().strip()
            self._comment_note = note_box.get("1.0", "end").strip()
            _refresh_comment_btn()
            if self._comment_title or self._comment_note:
                self.log("تم حفظ تعليق النتيجة الحالية.")
            else:
                self.log("تم مسح تعليق النتيجة الحالية.")
            win.destroy()

        def _clear():
            title_var.set("")
            note_box.delete("1.0", "end")

        ctk.CTkButton(btns, text=T("حفظ"), width=110, height=34, font=F(12, True), command=_save).pack(side="left")
        ctk.CTkButton(btns, text=T("مسح"), width=110, height=34, font=F(12), fg_color="#8B2635", hover_color="#641B26", command=_clear).pack(side="left", padx=8)
        ctk.CTkButton(btns, text=T("إغلاق"), width=110, height=34, font=F(12), fg_color="#5A6268", hover_color="#43494F", command=win.destroy).pack(side="right")
        title_entry.focus_set()

    def _on_patient_no_enter(self, _event=None):
        """جلب بيانات أحدث سجل لنفس رقم المريض عند الضغط على Enter في خانة الرقم."""
        patient_no = self.patient_no_entry.get().strip().upper()
        if not patient_no:
            return
        try:
            rec = self.db.find_patient_by_no(patient_no)
        except Exception as exc:
            self.log(f"تعذر البحث عن بيانات المريض: {exc}")
            return
        if not rec:
            self.log(f"لا توجد بيانات سابقة لرقم المريض: {patient_no}")
            return

        fields = (
            ("patient_name", self.patient_name_entry),
            ("national_id", self.national_id_entry),
            ("age", self.age_entry),
            ("sex", self.sex_entry),
            ("location", self.location_entry),
            ("doctor", self.doctor_entry),
            ("lab_manager", self.lab_manager_entry),
        )
        filled = []
        for key, entry in fields:
            value = str(rec.get(key) or "").strip()
            if value:
                self._set_entry_text(entry, value)
                filled.append(key)
        # مزامنة اختيار الجنس مع خانة النوع (ذكر/أنثى) لتظهر مديات المرجع الصحيحة
        self._sync_sex_from_entry()

        name = rec.get("patient_name") or patient_no
        self.log(
            f"تم جلب بيانات المريض السابقة ({name} - رقم {patient_no})"
            + (f" - الحقول: {len(filled)}" if filled else "")
        )

    def load_report_for_edit(self, rec: dict):
        """تحميل سجل محفوظ في صفحة تسجيل البيانات لتعديله وحفظه بنفس رقم السجل."""
        if not rec:
            return
        # التعديل يتم في صفحة تسجيل النتائج حتى لو فُتح السجل من تبويب سجل البيانات
        try:
            self.show_home_page()
        except Exception:
            pass
        patient = dict(rec.get("patient") or {})
        self._editing_report_id = int(rec.get("id") or 0) or None

        for key, entry in (
            ("patient_name", self.patient_name_entry),
            ("patient_no", self.patient_no_entry),
            ("lab_no", self.lab_no_entry),
            ("national_id", self.national_id_entry),
            ("age", self.age_entry),
            ("sex", self.sex_entry),
            ("location", self.location_entry),
            ("doctor", self.doctor_entry),
            ("lab_manager", self.lab_manager_entry),
        ):
            self._set_entry_text(entry, patient.get(key, ""))
        self._sync_sex_from_entry()

        # استرجاع تعليق السجل (إن وجد) حتى يظهر في النافذة ويُحفظ عند التعديل
        self._comment_title = str(patient.get("comment_title") or "").strip()
        self._comment_note = str(patient.get("comment_note") or "").strip()
        try:
            has_comment = bool(self._comment_title or self._comment_note)
            self.comment_btn.configure(
                text=T("تعديل التعليق") if has_comment else T("إضافة تعليق")
            )
        except Exception:
            pass

        template = str(rec.get("template") or "").strip()

        saved_rows = []
        for row in rec.get("rows") or []:
            name, value, ref, unit, price = (list(row) + ["", "", "", "", ""])[:5]
            name = str(name or "").strip()
            value = str(value or "").strip()
            if name:
                saved_rows.append((
                    name, value, str(ref or ""),
                    str(unit or ""), str(price or ""),
                ))
        # سجل طلب تحاليل: يحتوي صفوفًا بلا نتائج؛ نعرضها كلها لإدخال النتائج لاحقًا
        self._editing_order = bool(saved_rows) and any(
            not str(r[1]).strip() for r in saved_rows
        )

        self.result_cache = {}
        self.ocr_tried = set()
        self.last_boxes = []
        self.last_text = ""
        self.last_raw_text = ""
        self._last_focus = (None, None)
        self._edit_carry_rows = []

        # بدون قوالب: نعرض صفوف السجل المحفوظة كما هي، ونضع كل النتائج في مكانها.
        self.current_template_name = template or self.current_unit_name
        self.current_unit_name = record_unit(template) or self.current_unit_name
        try:
            self.unit_var.set(self.current_unit_name)
        except Exception:
            pass
        self._clear_test_rows()
        for row in saved_rows:
            self._append_test_item(
                name=row[0], ref_val=row[2], unit_val=row[3],
                result_val=row[1], price_val=row[4],
            )
        self._render_all_rows_in_order()
        self._update_record_kind_label()

        self.save_btn.configure(text=T("حفظ التعديل"))
        label = patient.get("patient_name") or patient.get("patient_no") or f"#{self._editing_report_id}"
        self.log(f"تم فتح السجل رقم {self._editing_report_id} للتعديل ({label}).")

    # ---------- تسجيل الدخول والتوثيق ----------
    def _require_login(self, message: str = "", on_login=None) -> bool:
        """التأكد من وجود حساب مسجل الدخول قبل حفظ أو تسجيل بيانات المريض."""
        user = self.current_user or {}
        if str(user.get("username") or "").strip():
            return True
        if messagebox.askyesno(
            T("تسجيل الدخول"),
            message or T("يجب تسجيل الدخول أولاً لتوثيق الحساب مع بيانات المريض.\nهل تريد فتح نافذة تسجيل الدخول الآن؟"),
            parent=self,
        ):
            self._after_login = on_login if callable(on_login) else None
            self.open_login()
        return False

    def _startup_login_check(self):
        """استعادة جلسة «البقاء متصلاً» أو عرض نافذة الدخول الإلزامية قبل أي استخدام."""
        try:
            session = load_login_session()
        except Exception:
            session = None
        if session:
            try:
                user, _error = self.db.authenticate(
                    session.get("username", ""), session.get("password", ""),
                    record_login=False,
                )
            except Exception:
                user = None
            if user is not None:
                self.apply_login(user)
                self.log("تم استعادة جلسة الدخول المحفوظة.")
                return
            clear_login_session()
        self.open_login(modal=True)

    def open_login(self, modal: bool = False):
        try:
            if self._login_win is not None and self._login_win.winfo_exists():
                self._login_win.deiconify()
                self._login_win.lift()
                return
        except Exception:
            pass
        self._login_win = LoginWindow(self, self.db, modal=modal)

    def apply_login(self, user):
        """تطبيق الحساب المسجل الدخول واستخدامه كاسم توثيق لكل عملية."""
        self.current_user = user
        if not user:
            clear_login_session()
        self._refresh_user_indicator()
        if user:
            label = user.get("display_name") or user.get("username")
            self.log(f"تم تسجيل الدخول: {label} ({user.get('username')}).")
        else:
            self.log("تم تسجيل الخروج.")
        if self._log_win_alive():
            self._log_win.refresh()
        # بعد دخول المدير: فحص سريع للمجلد المحفوظ ثم العودة للدورة كل 5 دقائق
        try:
            if (
                user
                and getattr(self, "auto_register_folder", "")
            ):
                self._schedule_auto_scan(5000)
        except Exception:
            pass
        action = self._after_login
        self._after_login = None
        if user and callable(action):
            try:
                self.after(200, action)
            except Exception:
                pass

    def _refresh_auto_register_button(self):
        """إظهار زر التسجيل التلقائي لكل حساب مسجَّل الدخول."""
        btn = getattr(self, "auto_register_btn", None)
        if btn is None:
            return
        try:
            user = self.current_user or {}
            if user:
                btn.grid()
            else:
                btn.grid_remove()
        except Exception:
            pass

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
        self._refresh_auto_register_button()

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
            clear_login_session()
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
        self.open_login(modal=True)

    @staticmethod
    def _text_starts_rtl(text: str) -> bool:
        """هل اتجاه النص الأساسي من اليمين لليسار؟ (أول حرف قوي)."""
        for ch in text:
            code = ord(ch)
            if (0x0590 <= code <= 0x05FF) or (0x0600 <= code <= 0x06FF) \
                    or (0x0750 <= code <= 0x077F) or (0x08A0 <= code <= 0x08FF) \
                    or (0xFB50 <= code <= 0xFDFF) or (0xFE70 <= code <= 0xFEFF):
                return True
            if ("A" <= ch <= "Z") or ("a" <= ch <= "z"):
                return False
        return False

    @staticmethod
    def _entry_text_block(widget, text):
        """حدود كتلة النص بالبكسل (إحداثيات الخانة) من Tk نفسه.

        Tk يعرض النص العربي من اليمين لليسار لكن خرائط bbox/index تبقى
        بترتيب منطقي من اليسار؛ لذلك نحتاج حدود الكتلة لكي نعكس موضع النقر.
        """
        left = right = None
        if len(text) > 512:
            return None  # نصوص طويلة جدًا: نترك السلوك الافتراضي
        for i in range(len(text)):
            try:
                box = widget.tk.call(widget._w, "bbox", i)
            except Exception:
                continue
            if not box:
                continue
            try:
                x, _y, w, _h = (int(v) for v in box)
            except Exception:
                continue
            if left is None or x < left:
                left = x
            if right is None or x + w > right:
                right = x + w
        if left is None or right is None or right <= left:
            return None
        return left, right

    def _on_arabic_double_click(self, event):
        """تصحيح اختيار الكلمة العربية بالنقر المزدوج.

        Tk يرسم النص العربي وفق الاتجاه الصحيح (يمين ← يسار) لكنه يحوّل
        موضع النقر إلى فهرس منطقي كأن النص من اليسار، فتظهر الكلمة المجاورة
        محددة. نعكس موضع النقر داخل كتلة النص ثم نختار الكلمة عنده.
        """
        widget = getattr(event, "widget", None)
        if widget is None:
            return None
        try:
            text = widget.get()
        except Exception:
            return None
        if not text or not self._text_starts_rtl(text):
            return None  # النص الإنجليزي أو المحايد يبقى لسلوك Tk الافتراضي
        bounds = self._entry_text_block(widget, text)
        if bounds is None:
            return None
        left, right = bounds
        try:
            inner_width = int(widget.winfo_width())
        except Exception:
            inner_width = 0
        # نص أطول من الخانة (سيُمرَّر أفقيًا): نترك السلوك الافتراضي بدل اختيار خاطئ
        if inner_width and (right - left) > inner_width - 2:
            return None
        try:
            x = max(left, min(int(event.x), right - 1))
            idx = int(widget.index("@%d" % (left + right - x)))
        except Exception:
            return None
        idx = max(0, min(len(text), idx))
        # إن وقع النقر على مسافة بين كلمتين ننتقل لأقرب كلمة بدل ترك اختيار Tk المعكوس
        if idx < len(text) and text[idx].isspace():
            nxt = idx
            while nxt < len(text) and text[nxt].isspace():
                nxt += 1
            if nxt < len(text):
                idx = nxt
            else:
                prev = idx
                while prev >= 0 and text[prev].isspace():
                    prev -= 1
                if prev < 0:
                    return None
                idx = prev
        start = idx
        while start > 0 and not text[start - 1].isspace():
            start -= 1
        end = idx
        while end < len(text) and not text[end].isspace():
            end += 1
        if start == end:
            return None
        try:
            widget.selection_range(start, end)
            widget.icursor(end)
        except Exception:
            return None
        return "break"

    def _on_save_shortcut(self, _event=None):
        """اختصار F10: حفظ النتائج من أي مكان في النافذة الرئيسية كـ«مسجلة»."""
        self.save_results(register=True)
        return "break"

    def register_results(self):
        """زر «تسجيل النتيجة»: نفس وظيفة F10 بحفظ النتيجة كمسجّلة في سجل النتائج."""
        self.save_results(register=True)

    def save_results(self, register: bool = False):
        """حفظ بيانات المريض والنتائج الحالية في قاعدة بيانات SQLite.

        register=True (مفتاح F10 أو زر تسجيل النتيجة): تُسجَّل النتيجة فورًا فتصبح «مسجلة».
        register=False (زر الحفظ): تصبح «غير مطبوعة» حتى تُحفظ بـF10 لاحقًا.
        """
        if not self.current_user:
            if messagebox.askyesno(
                T("تسجيل الدخول"),
                T("يجب تسجيل الدخول أولاً لحفظ النتائج وتوثيق الحساب.\nهل تريد فتح نافذة تسجيل الدخول الآن؟"),
            ):
                self.open_login()
            return

        patient = self._collect_patient_data()
        if not str(patient.get("patient_name") or "").strip():
            messagebox.showwarning(
                T("تنبيه"),
                T("يجب كتابة اسم المريض قبل حفظ النتائج."),
                parent=self,
            )
            try:
                self.patient_name_entry.focus_set()
            except Exception:
                pass
            return
        editing_id = self._editing_report_id
        if editing_id is None:
            patient["invoice_no"] = self._generate_invoice_no()

        rows_all = []
        ignored_zero = []
        for it in self.test_items:
            t_name = it["name_entry"].get().strip()
            raw_res = it["result_entry"].get().strip()
            if not t_name:
                continue
            ref_text = limit_ref_decimals(it["ref_entry"].get().strip())
            unit_text = it["unit_entry"].get().strip()
            price_text = limit_decimals(it["price_entry"].get().strip())
            if not raw_res:
                # تحليل بلا نتيجة: يبقى ضمن السجل (يمكن إدخال نتيجته لاحقًا)
                rows_all.append((t_name, "", ref_text, unit_text, price_text))
                continue
            # تنسيق القيمة كالنسخة الأصلية مع الحفاظ على القيم الوصفية، والصفر لا يُحفظ
            formatted = limit_decimals(format_value(raw_res, t_name, keep=True))
            if not formatted:
                continue
            if is_zero_value(formatted):
                it["result_entry"].delete(0, "end")
                ignored_zero.append(t_name)
                continue
            rows_all.append((
                t_name, formatted,
                ref_text,
                unit_text,
                price_text,
            ))

        has_values = any(str(r[1]).strip() for r in rows_all)
        if has_values:
            # السلوك السابق: تُحفظ الصفوف ذات النتائج فقط، إلا في سجل طلب تحاليل
            rows = list(rows_all) if self._editing_order else [
                r for r in rows_all if str(r[1]).strip()
            ]
        else:
            # لا نتائج: يُسمح بحفظ بيانات المريض فقط (سجل «بلا نتائج»)
            if not messagebox.askyesno(
                T("حفظ بلا نتائج"),
                T(
                    "لا توجد نتائج مُدخلة في هذا السجل.\n"
                    "هل تريد حفظ بيانات المريض فقط؟\n"
                    "سيظهر السجل في سجل البيانات بحالة «بلا نتائج» ويمكن إدخال النتائج لاحقًا."
                ),
            ):
                return
            rows = list(rows_all)

        # تحاليل السجل غير المعروضة ضمن القالب تبقى كما هي عند حفظ التعديل (دون إضافتها للقالب)
        if editing_id is not None and getattr(self, "_edit_carry_rows", None):
            present = {canon(str(r[0])) for r in rows}
            for row in self._edit_carry_rows:
                name, value, ref, unit, price = (list(row) + ["", "", "", "", ""])[:5]
                name = str(name or "").strip()
                key = canon(name)
                if not name or key in present:
                    continue
                value = str(value or "").strip()
                if not value and not self._editing_order:
                    continue
                rows.append((
                    name, value, str(ref or ""), str(unit or ""), str(price or "")
                ))
                present.add(key)

        if ignored_zero:
            self.log(f"تم تجاهل النتائج الصفرية: {', '.join(ignored_zero)}")

        try:
            if editing_id is not None:
                self.db.update_report(
                    editing_id, patient, rows, self.current_template_name,
                    username=(self.current_user or {}).get("username", ""),
                )
                report_id = editing_id
            else:
                report_id = self.db.save_report(patient, rows, self.current_template_name)
        except Exception as exc:
            action = "تعديل" if editing_id is not None else "حفظ"
            self.log(f"فشل {action} النتائج في قاعدة البيانات: {exc}")
            messagebox.showerror(T("خطأ"), T(f"تعذر {action} النتائج:\n{exc}"))
            return

        # F10 = «مسجلة» دائمًا (سجل جديد أو تعديل)، وزر الحفظ وحده يجعلها «غير مطبوعة».
        if register:
            try:
                self.db.log_audit(
                    "register", int(report_id),
                    (self.current_user or {}).get("username", ""),
                    "حفظ بمفتاح F10 كنتيجة مسجلة: "
                    + (patient.get("patient_name") or patient.get("patient_no") or "-"),
                )
            except Exception as exc:
                self.log(f"تعذر تسجيل النتيجة كمسجلة في سجل التدقيق: {exc}")

        label = patient["patient_name"] or patient["patient_no"] or patient["lab_no"] or f"#{report_id}"
        operator = patient["operator_name"] or "-"
        if editing_id is not None:
            self.log(f"تم تعديل السجل رقم {report_id} في قاعدة البيانات ({label} - {len(rows)} تحليل - الحساب: {operator}).")
            messagebox.showinfo(
                T("تم التعديل"),
                T(f"تم حفظ تعديل النتيجة بنجاح.\nرقم السجل: {report_id}\nعدد التحاليل: {len(rows)}\nالحساب: {operator}"),
            )
            self._editing_report_id = None
            self._editing_order = False
            try:
                self.save_btn.configure(text=T("حفظ النتائج"))
            except Exception:
                pass
        else:
            self.log(f"تم حفظ النتائج في قاعدة البيانات (سجل رقم {report_id} - {label} - {len(rows)} تحليل - الحساب: {operator}).")
            messagebox.showinfo(
                T("تم الحفظ"),
                T(f"تم حفظ النتائج بنجاح.\nرقم السجل: {report_id}\nعدد التحاليل: {len(rows)}\nالحساب: {operator}"),
            )
        if self._log_win_alive():
            self._log_win.refresh()

        # بعد نجاح الحفظ/التعديل: تفريغ النموذج تلقائيًا استعدادًا لسجل جديد
        # (بعد التعديل نعيد صفوف القالب كاملة حتى لا تتغير القوالب)
        self._reset_result_form(ask=False)
        self.log("تم تفريغ النموذج تلقائيًا استعدادًا لمريض/سجل جديد.")

    def _log_win_alive(self) -> bool:
        try:
            return self._log_win is not None and bool(self._log_win.winfo_exists())
        except Exception:
            return False

    def open_results_log(self):
        """فتح صفحة سجل البيانات المحفوظة داخل التبويب العلوي."""
        page = self._ensure_results_page()
        try:
            self.main_tabs.set(self.data_tab_name)
        except Exception:
            pass
        try:
            page.after(10, page.refresh)
        except Exception:
            pass

    def _on_main_tab_changed(self):
        """التحميل الكسول لسجل البيانات وصفحة الجودة، دون مزامنة بيانات المرضى بين الصفحتين."""
        try:
            self._hide_order_search_popup()
        except Exception:
            pass
        try:
            name = self.main_tabs.get()
        except Exception:
            return
        self._last_main_tab = name
        try:
            if name == self.register_tab_name:
                self._refresh_order_unit_combo()
            elif name == self.data_tab_name:
                page = self._ensure_results_page()
                page.after(10, page.refresh)
            elif name == self.quality_tab_name:
                self._refresh_quality_view()
        except Exception:
            pass

    def _ensure_results_page(self):
        if not self._log_win_alive():
            self._log_win = ResultsLogPage(self.data_tab, self, self.db)
            self._log_win.pack(fill="both", expand=True)
        return self._log_win

    def show_home_page(self):
        try:
            self.main_tabs.set(self.home_tab_name)
        except Exception:
            pass

    def open_current_patient_history(self):
        """عرض سجل المريض الحالي من صفحة تسجيل النتائج حسب رقم المريض."""
        patient_no = self.patient_no_entry.get().strip()
        if not patient_no:
            messagebox.showwarning(
                T("سجل المريض"),
                T("أدخل رقم المريض أولًا لعرض سجله."),
                parent=self,
            )
            try:
                self.patient_no_entry.focus_set()
            except Exception:
                pass
            return
        try:
            if self._patient_win is not None and self._patient_win.winfo_exists():
                self._patient_win.load_patient(patient_no)
                self._patient_win.deiconify()
                self._patient_win.lift()
                return
        except Exception:
            pass
        self._patient_win = PatientHistoryWindow(self, self.db, patient_no)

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
                    operator=operator, print_type="result",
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
        self._closing = True
        if getattr(self, "_backup_job", None) is not None:
            try:
                self.after_cancel(self._backup_job)
            except Exception:
                pass
            self._backup_job = None
        if getattr(self, "_auto_scan_job", None) is not None:
            try:
                self.after_cancel(self._auto_scan_job)
            except Exception:
                pass
            self._auto_scan_job = None
        # إيقاف خيط الفحص التلقائي ومسح فهرس الملفات من الذاكرة:
        # لا يُحفظ الفهرس على القرص، بل يُعاد بناؤه في التشغيل التالي.
        try:
            self._auto_scan_queue.put(None)
        except Exception:
            pass
        self._auto_scan_texts = {}
        self._auto_scan_signature = None
        self._auto_scan_db_mtime = None
        self._auto_scan_records = None
        self._auto_scan_records_date = None
        # مسح مسار التسجيل التلقائي عند إغلاق البرنامج:
        # لا يُستعاد المجلد المحفوظ في التشغيل التالي.
        try:
            self.auto_register_folder = ""
        except Exception:
            pass
        clear_auto_register_folder()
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
