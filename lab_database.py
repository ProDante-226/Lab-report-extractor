# -*- coding: utf-8 -*-
"""قاعدة بيانات SQLite لسجل نتائج التحاليل.

ملف مستقل تمامًا عن الواجهة (app.py) حتى يمكن استخدامه أو اختباره منفردًا.
كل عملية "حفظ النتائج" تُخزّن بيانات المريض + التحاليل ذات القيم في سجل واحد،
مع دعم البحث بالاسم/الرقم وتحديد نطاق تاريخ الحفظ، والاستعراض والحذف.
"""

import base64
import glob
import hashlib
import hmac
import json
import os
import sqlite3
import lab_crypto
import time
from datetime import datetime, timedelta

try:  # فك السجلات القديمة فقط (DPAPI)؛ القاعدة الجديدة تُحفظ كنص عادي مشترك
    import win32crypt
except Exception:  # pragma: no cover - بيئات غير ويندوز
    win32crypt = None

DB_FILENAME = "lab_results.db"
DATE_FMT = "%Y-%m-%d"
DATETIME_FMT = "%Y-%m-%d %H:%M:%S"

# وضع القاعدة المشتركة: تُحفظ البيانات كنص عادي داخل ملف SQLite ليُقرأ من أي جهاز/حساب دون قيود.
# البادئة القديمة تبقى مقبولة عند القراءة فقط، حتى لا تُفقد سجلات قديمة أنشئت قبل هذا التغيير.
ENC_PREFIX = "dpapi1:"
# مفتاح/وصف التشفير القديم: لا تُغيَّر قيمة _ENC_ENTROPY حتى تبقى السجلات القديمة قابلة للفك.
_ENC_ENTROPY = b"LabReport-OCR/patient-data/v1"
_ENC_DESCRIPTION = "LabSync patient data"


class DataProtectionError(RuntimeError):
    """توافقية فقط: لا تُرفع أثناء التشغيل العادي للقاعدة المشتركة غير المشفّرة."""


def _protect_text(text: str) -> str:
    """حفظ النص كما هو (بدون تشفير) لضمان فتح القاعدة من أي جهاز/حساب."""
    return str(text or "")


def _try_unprotect_text(text: str):
    """محاولة فك نص DPAPI قديم. يرجع (ok, value). لا يرفع استثناء."""
    text = str(text or "")
    if text.startswith(lab_crypto.PREFIX):
        try:
            return True, lab_crypto.decrypt(text)
        except Exception:
            return False, text
    if not text.startswith(ENC_PREFIX):
        return True, text
    if win32crypt is None:
        return False, text
    try:
        payload = base64.b64decode(text[len(ENC_PREFIX):].encode("ascii"))
        _desc, data = win32crypt.CryptUnprotectData(payload, _ENC_ENTROPY, None, None, 0)
        return True, data.decode("utf-8")
    except Exception:
        return False, text


def _unprotect_text(text: str) -> str:
    """قراءة النص العادي. السجلات القديمة المشفّرة DPAPI تُفك إن أمكن.
    إذا تعذر الفك (جهاز/حساب آخر) نُرجع فارغًا دون أي خطأ حتى تبقى القاعدة قابلة للفتح بلا قيود."""
    ok, value = _try_unprotect_text(text)
    if ok:
        return value
    return ""

# حقول بيانات المريض التي تُحفظ كما هي في القاعدة
PATIENT_FIELDS = (
    "patient_name",
    "patient_no",
    "lab_no",
    "national_id",
    "invoice_no",
    "age",
    "sex",
    "location",
    "doctor",
    "sampling_date",
    "verification_date",
    "lab_manager",
    "operator_name",
    "operator_info",
    "comment_title",
    "comment_note",
)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS reports (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_name      TEXT NOT NULL DEFAULT '',
    patient_no        TEXT NOT NULL DEFAULT '',
    lab_no            TEXT NOT NULL DEFAULT '',
    national_id       TEXT NOT NULL DEFAULT '',
    invoice_no        TEXT NOT NULL DEFAULT '',
    age               TEXT NOT NULL DEFAULT '',
    sex               TEXT NOT NULL DEFAULT '',
    location          TEXT NOT NULL DEFAULT '',
    doctor            TEXT NOT NULL DEFAULT '',
    sampling_date     TEXT NOT NULL DEFAULT '',
    verification_date TEXT NOT NULL DEFAULT '',
    lab_manager       TEXT NOT NULL DEFAULT '',
    operator_name     TEXT NOT NULL DEFAULT '',
    operator_info     TEXT NOT NULL DEFAULT '',
    template          TEXT NOT NULL DEFAULT '',
    created_at        TEXT NOT NULL,
    deleted_at        TEXT NOT NULL DEFAULT '',
    deleted_by        TEXT NOT NULL DEFAULT '',
    secure_blob       TEXT NOT NULL DEFAULT '',
    tests_count       INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS report_tests (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    report_id INTEGER NOT NULL,
    position  INTEGER NOT NULL DEFAULT 0,
    name      TEXT NOT NULL DEFAULT '',
    value     TEXT NOT NULL DEFAULT '',
    ref       TEXT NOT NULL DEFAULT '',
    unit      TEXT NOT NULL DEFAULT '',
    price     TEXT NOT NULL DEFAULT '',
    FOREIGN KEY (report_id) REFERENCES reports(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_reports_name    ON reports(patient_name);
CREATE INDEX IF NOT EXISTS idx_reports_no      ON reports(patient_no);
CREATE INDEX IF NOT EXISTS idx_reports_lab_no  ON reports(lab_no);
CREATE INDEX IF NOT EXISTS idx_reports_created ON reports(created_at);
CREATE INDEX IF NOT EXISTS idx_tests_report    ON report_tests(report_id);

CREATE TABLE IF NOT EXISTS print_log (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    report_id     INTEGER NOT NULL DEFAULT 0,
    patient_name  TEXT NOT NULL DEFAULT '',
    print_type    TEXT NOT NULL DEFAULT '',
    operator_name TEXT NOT NULL DEFAULT '',
    created_at    TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_print_log_created ON print_log(created_at);

CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    salt          TEXT NOT NULL,
    display_name  TEXT NOT NULL DEFAULT '',
    role            TEXT NOT NULL DEFAULT 'user',
    created_at      TEXT NOT NULL,
    updated_at      TEXT NOT NULL,
    failed_attempts INTEGER NOT NULL DEFAULT 0,
    locked_until    TEXT NOT NULL DEFAULT '',
    pbkdf2_rounds   INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_users_username ON users(username);

CREATE TABLE IF NOT EXISTS audit_log (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    action        TEXT NOT NULL DEFAULT '',
    report_id     INTEGER NOT NULL DEFAULT 0,
    username      TEXT NOT NULL DEFAULT '',
    details       TEXT NOT NULL DEFAULT '',
    created_at    TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_audit_created ON audit_log(created_at);
CREATE INDEX IF NOT EXISTS idx_audit_report ON audit_log(report_id, id);
CREATE INDEX IF NOT EXISTS idx_audit_action_report ON audit_log(action, report_id);
CREATE INDEX IF NOT EXISTS idx_print_log_report ON print_log(report_id);

-- سجل أكواد الباركود المحجوزة: يضمن عدم تكرار أي كود بين الأجهزة أو بعد حذف/إعادة إنشاء العداد
CREATE TABLE IF NOT EXISTS lab_codes (
    code        TEXT PRIMARY KEY,
    created_at  TEXT NOT NULL DEFAULT '',
    report_id   INTEGER NOT NULL DEFAULT 0,
    patient_key TEXT NOT NULL DEFAULT '',
    group_title TEXT NOT NULL DEFAULT ''
);

-- آخر رقم تسلسلي مستخدم لكل بادئة (YYMM) داخل قاعدة البيانات المشتركة
CREATE TABLE IF NOT EXISTS lab_code_seq (
    prefix   TEXT PRIMARY KEY,
    last_seq INTEGER NOT NULL DEFAULT 0
);
"""


class LabDatabase:
    """واجهة بسيطة للتعامل مع قاعدة بيانات سجل النتائج."""

    def __init__(self, db_path: str):
        self.db_path = db_path
        self._conn = None
        self._patient_cache: dict = {}  # ذاكرة مؤقتة لبيانات المرضى المفكوكة (تسريع البحث)
        self._results_cache: dict = {}  # ذاكرة مؤقتة لحالة «هل للسجل نتائج؟» (تسريع القوائم)
        self._templates_cache = None
        self._templates_cache_at = 0.0
        self.connect()

    # ------------------------------------------------------------------
    # الاتصال والتهيئة
    # ------------------------------------------------------------------
    def connect(self) -> sqlite3.Connection:
        if self._conn is not None:
            return self._conn

        parent = os.path.dirname(os.path.abspath(self.db_path))
        if parent and not os.path.isdir(parent):
            os.makedirs(parent, exist_ok=True)

        conn = sqlite3.connect(self.db_path, timeout=30)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA busy_timeout = 30000")
        conn.executescript(_SCHEMA)
        try:
            self._migrate(conn)
            lab_crypto.check(conn)
            self._protect_existing(conn)
            conn.commit()
        except Exception:
            conn.rollback()
            conn.close()
            raise
        self._conn = conn
        return conn

    def set_path(self, db_path: str) -> None:
        """تبديل ملف قاعدة البيانات (للاستخدام مع قاعدة مشتركة على الشبكة/مجلد آخر)."""
        raw_path = str(db_path or "").strip()
        if not raw_path:
            raise ValueError("مسار قاعدة البيانات فارغ.")
        new_path = os.path.abspath(raw_path)
        old_path = self.db_path
        if os.path.normcase(os.path.abspath(old_path)) == os.path.normcase(new_path):
            self.db_path = new_path
            return
        self.close()
        self.db_path = new_path
        self._patient_cache.clear()
        self._results_cache.clear()
        self._templates_cache = None
        try:
            self.connect()
        except Exception:
            # محاولة الرجوع للمسار السابق حتى لا يترك البرنامج بلا قاعدة
            self.close()
            self.db_path = old_path
            try:
                self.connect()
            except Exception:
                pass
            raise

    def quick_check(self, max_errors: int = 1) -> str:
        """فحص سلامة القاعدة عبر اتصال منفصل (آمن للاستدعاء من خيط خلفي)."""
        conn = sqlite3.connect(self.db_path, timeout=30)
        try:
            conn.execute("PRAGMA busy_timeout = 30000")
            row = conn.execute(f"PRAGMA quick_check({int(max_errors)})").fetchone()
            return str(row[0]) if row and row[0] is not None else "unknown"
        finally:
            conn.close()

    @staticmethod
    def _migrate(conn: sqlite3.Connection) -> None:
        """ترقية القواعد القديمة بإضافة الأعمدة الجديدة دون فقدان أي بيانات."""
        existing = {row[1] for row in conn.execute("PRAGMA table_info(reports)").fetchall()}
        new_columns = {
            "national_id": "TEXT NOT NULL DEFAULT ''",
            "invoice_no": "TEXT NOT NULL DEFAULT ''",
            "lab_manager": "TEXT NOT NULL DEFAULT ''",
            "operator_name": "TEXT NOT NULL DEFAULT ''",
            "operator_info": "TEXT NOT NULL DEFAULT ''",
            "deleted_at": "TEXT NOT NULL DEFAULT ''",
            "deleted_by": "TEXT NOT NULL DEFAULT ''",
            "secure_blob": "TEXT NOT NULL DEFAULT ''",
            "tests_count": "INTEGER NOT NULL DEFAULT 0",
            "comment_title": "TEXT NOT NULL DEFAULT ''",
            "comment_note": "TEXT NOT NULL DEFAULT ''",
        }
        for column, ddl in new_columns.items():
            if column not in existing:
                conn.execute(f"ALTER TABLE reports ADD COLUMN {column} {ddl}")

        test_columns = {row[1] for row in conn.execute("PRAGMA table_info(report_tests)").fetchall()}
        if "price" not in test_columns:
            conn.execute("ALTER TABLE report_tests ADD COLUMN price TEXT NOT NULL DEFAULT ''")

        user_columns = {row[1] for row in conn.execute("PRAGMA table_info(users)").fetchall()}
        user_new_columns = {
            "failed_attempts": "INTEGER NOT NULL DEFAULT 0",
            "locked_until": "TEXT NOT NULL DEFAULT ''",
            "pbkdf2_rounds": "INTEGER NOT NULL DEFAULT 0",
        }
        for column, ddl in user_new_columns.items():
            if column not in user_columns:
                conn.execute(f"ALTER TABLE users ADD COLUMN {column} {ddl}")

        # ضمان وجود مدير واحد على الأقل: أول حساب أُنشئ يُرقّى تلقائيًا إلى مدير
        has_admin = conn.execute(
            "SELECT 1 FROM users WHERE role = 'admin' LIMIT 1"
        ).fetchone()
        if has_admin is None:
            first_user = conn.execute(
                "SELECT id FROM users ORDER BY id ASC LIMIT 1"
            ).fetchone()
            if first_user is not None:
                conn.execute("UPDATE users SET role = 'admin' WHERE id = ?", (first_user[0],))

        # ترحيل أكواد الباركود الموجودة مسبقًا إلى سجل الأكواد المحجوزة حتى لا تُعاد مستقبلًا
        existing_codes = conn.execute(
            "SELECT id, lab_no, created_at, patient_no FROM reports WHERE TRIM(lab_no) <> ''"
        ).fetchall()
        for row in existing_codes:
            code = str(row["lab_no"] or "").strip()
            if not code:
                continue
            conn.execute(
                "INSERT OR IGNORE INTO lab_codes "
                "(code, created_at, report_id, patient_key) VALUES (?, ?, ?, ?)",
                (
                    code,
                    str(row["created_at"] or ""),
                    int(row["id"] or 0),
                    str(row["patient_no"] or ""),
                ),
            )

    # ------------------------------------------------------------------
    # توافقية السجلات القديمة (DPAPI) + القاعدة المشتركة غير المشفّرة
    # ------------------------------------------------------------------
    @staticmethod
    def _pack_secure(patient: dict, tests) -> str:
        """تخزين بيانات المريض والتحاليل في كتلة واحدة كنص عادي (قاعدة مشتركة بلا قيود)."""
        payload = {
            "patient": {k: str(patient.get(k, "") or "") for k in PATIENT_FIELDS},
            "tests": [list(row) for row in (tests or [])],
        }
        return lab_crypto.encrypt(json.dumps(payload, ensure_ascii=False))

    @staticmethod
    def _unpack_secure(blob: str):
        if not blob:
            return {}, []
        try:
            payload = json.loads(_unprotect_text(blob))
        except Exception:
            # قاعدة/سجل غير قابل للقراءة على هذا الجهاز: لا نمنع فتح القاعدة.
            return {}, []
        if not isinstance(payload, dict):
            return {}, []
        patient = payload.get("patient") or {}
        tests = [tuple(row) for row in (payload.get("tests") or []) if isinstance(row, (list, tuple))]
        if not isinstance(patient, dict):
            patient = {}
        return patient, tests

    def _try_legacy_patient(self, row):
        """محاولة قراءة حقول المريض القديمة. ترجع (ok, patient) دون تعديل القاعدة."""
        patient = {}
        ok = True
        for field in PATIENT_FIELDS:
            good, value = _try_unprotect_text(row[field] or "")
            if not good:
                ok = False
            patient[field] = value
        return ok, patient

    def _legacy_patient(self, row) -> dict:
        _ok, patient = self._try_legacy_patient(row)
        return patient

    def _patient_from_row(self, row) -> dict:
        """بيانات المريض مع ذاكرة مؤقتة لتسريع البحث المتكرر."""
        report_id = row["id"]
        cached = self._patient_cache.get(report_id)
        if cached is not None:
            return cached
        if (row["secure_blob"] or "").strip():
            patient, _tests = self._unpack_secure(row["secure_blob"])
            patient = {k: patient.get(k, "") for k in PATIENT_FIELDS}
        else:
            patient = self._legacy_patient(row)
        self._patient_cache[report_id] = patient
        return patient

    def _row_has_results(self, row) -> bool:
        """هل يحتوي السجل على أي قيمة نتيجة محفوظة؟ (سجلات الطلب تكون بلا قيم)."""
        report_id = int(row["id"])
        cached = self._results_cache.get(report_id)
        if cached is not None:
            return cached
        blob = (row["secure_blob"] or "").strip()
        if blob:
            _patient, tests = self._unpack_secure(blob)
            value = self._tests_have_results(tests)
        else:
            try:
                found = self.connect().execute(
                    "SELECT 1 FROM report_tests WHERE report_id = ? AND TRIM(value) <> '' LIMIT 1",
                    (report_id,),
                ).fetchone()
                value = bool(found)
            except Exception:
                return False
        self._results_cache[report_id] = value
        return value

    @staticmethod
    def _tests_have_results(tests) -> bool:
        for row in tests or []:
            try:
                if str((list(row) + ["", ""])[1] or "").strip():
                    return True
            except Exception:
                continue
        return False

    def _protect_existing(self, conn: sqlite3.Connection) -> None:
        """ترحيل السجلات القديمة إلى صيغة قاعدة مشتركة غير مشفّرة، مرة واحدة عند الاتصال."""
        rows = conn.execute("SELECT * FROM reports WHERE secure_blob = ''").fetchall()
        blank = ", ".join(f"{field} = ''" for field in PATIENT_FIELDS)
        for row in rows:
            patient_ok, patient = self._try_legacy_patient(row)
            tests = conn.execute(
                "SELECT name, value, ref, unit, price FROM report_tests "
                "WHERE report_id = ? ORDER BY position, id",
                (row["id"],),
            ).fetchall()
            test_rows = []
            tests_ok = True
            for t in tests:
                name_ok, name = _try_unprotect_text(t["name"] or "")
                value_ok, value = _try_unprotect_text(t["value"] or "")
                tests_ok = tests_ok and name_ok and value_ok
                test_rows.append((name, value, t["ref"] or "", t["unit"] or "", t["price"] or ""))

            # سجل قديم مشفّر بحساب/جهاز آخر: لا نلمس صفوفه ولا نحذفها؛ يبقى فتح القاعدة ممكنًا
            # ويمكن ترحيله لاحقًا عند تشغيل البرنامج على الجهاز الأصلي.
            if not patient_ok or not tests_ok:
                continue

            blob = self._pack_secure(patient, test_rows)
            conn.execute(
                f"UPDATE reports SET secure_blob = ?, tests_count = ?, {blank} WHERE id = ?",
                (blob, len(test_rows), row["id"]),
            )
            # لم تعد هناك حاجة لصفوف التحاليل النصية بعد تخزينها داخل الكتلة الموحّدة
            conn.execute("DELETE FROM report_tests WHERE report_id = ?", (row["id"],))

        # تطبيع البادئات القديمة في secure_blob الموجودة إلى نص عادي قابل للقراءة على أي جهاز
        # (فقط إن أمكن فكها هنا؛ لا نلمس سجلات مشفّرة بحساب آخر حتى لا نتلفها)
        encrypted = conn.execute(
            "SELECT id, secure_blob FROM reports WHERE secure_blob LIKE ?",
            (ENC_PREFIX + "%",),
        ).fetchall()
        for row in encrypted:
            ok, plain = _try_unprotect_text(row["secure_blob"])
            if ok and plain:
                conn.execute(
                    "UPDATE reports SET secure_blob = ? WHERE id = ?", (plain, row["id"])
                )

        # تطبيع أسماء المرضى في سجل الطباعة وتفاصيل سجل التدقيق القديمة
        for table, column in (("print_log", "patient_name"), ("audit_log", "details")):
            old_rows = conn.execute(
                f"SELECT id, {column} AS value FROM {table} "
                f"WHERE {column} LIKE ?",
                (ENC_PREFIX + "%",),
            ).fetchall()
            for old in old_rows:
                ok, plain = _try_unprotect_text(old["value"])
                if ok:
                    conn.execute(
                        f"UPDATE {table} SET {column} = ? WHERE id = ?",
                        (plain, old["id"]),
                    )

    def close(self) -> None:
        if self._conn is not None:
            try:
                self._conn.close()
            finally:
                self._conn = None
                self._patient_cache.clear()
                self._results_cache.clear()

    # ------------------------------------------------------------------
    # الحفظ
    # ------------------------------------------------------------------
    def save_report(self, patient: dict, rows, template: str = "", created_at: str = None) -> int:
        """حفظ سجل جديد. rows = [(name, value, ref, unit, price), ...]. يرجع رقم السجل.
        تُخزَّن بيانات المريض والتحاليل في كتلة JSON واحدة قابلة للقراءة من أي جهاز/حساب."""
        conn = self.connect()
        created = created_at or datetime.now().strftime(DATETIME_FMT)
        data = {k: str(patient.get(k, "") or "").strip() for k in PATIENT_FIELDS}

        tests = []
        for row in rows or []:
            name, value, ref, unit, price = (list(row) + ["", "", "", "", ""])[:5]
            tests.append(
                (str(name or "").strip(), str(value or "").strip(),
                 str(ref or "").strip(), str(unit or "").strip(), str(price or "").strip())
            )

        blob = self._pack_secure(data, tests)
        with conn:
            cur = conn.execute(
                "INSERT INTO reports (template, created_at, secure_blob, tests_count, lab_no) "
                "VALUES (?, ?, ?, ?, ?)",
                (template or "", created, blob, len(tests), data.get("lab_no", "")),
            )
            report_id = int(cur.lastrowid)
            self._mark_lab_code_used(
                conn, data.get("lab_no", ""), report_id,
                data.get("patient_no", ""), template or "",
            )
        self._patient_cache[report_id] = data
        self._results_cache[report_id] = self._tests_have_results(tests)
        self._templates_cache = None
        return report_id

    @staticmethod
    def _mark_lab_code_used(conn: sqlite3.Connection, code: str, report_id: int = 0,
                            patient_key: str = "", group_title: str = "") -> None:
        """ربط كود باركود محجوز بالسجل المحفوظ (لا يُلغى الحجز ولا يُعاد استخدام الكود)."""
        text = str(code or "").strip()
        if not text:
            return
        try:
            conn.execute(
                "INSERT INTO lab_codes (code, created_at, report_id, patient_key, group_title) "
                "VALUES (?, ?, ?, ?, ?) "
                "ON CONFLICT(code) DO UPDATE SET "
                "report_id = CASE WHEN lab_codes.report_id = 0 AND excluded.report_id > 0 "
                "THEN excluded.report_id ELSE lab_codes.report_id END",
                (
                    text,
                    datetime.now().strftime(DATETIME_FMT),
                    int(report_id or 0),
                    str(patient_key or "").strip(),
                    str(group_title or "").strip(),
                ),
            )
        except sqlite3.OperationalError:
            # قاعدة قديمة لم تُنشأ فيها جداول الأكواد بعد: نتجاهل الربط فقط دون تعطيل الحفظ
            pass

    def _prepare_update(self, row, patient: dict, rows, template):
        """بيانات التعديل الجاهزة دون كتابة (تُستخدم للحفظ الفردي والمجمّع)."""
        if (row["secure_blob"] or "").strip():
            old_patient, _old_tests = self._unpack_secure(row["secure_blob"])
        else:
            old_patient = self._legacy_patient(row)

        data = {}
        for field in PATIENT_FIELDS:
            value = patient.get(field, old_patient.get(field, ""))
            data[field] = str(value or "").strip()

        # لا تتغير هوية السجل عند التعديل: الفاتورة ومنشئ السجل الأصلي يبقيان كما هما
        for field in ("invoice_no", "operator_name", "operator_info"):
            data[field] = str(old_patient.get(field, "") or "").strip()

        tests = []
        for test_row in rows or []:
            name, value, ref, unit, price = (list(test_row) + ["", "", "", "", ""])[:5]
            tests.append(
                (str(name or "").strip(), str(value or "").strip(),
                 str(ref or "").strip(), str(unit or "").strip(), str(price or "").strip())
            )

        target_template = str(template if template is not None else row["template"] or "")
        return data, tests, target_template

    def _write_update(self, conn: sqlite3.Connection, report_id: int, data: dict,
                      tests, template: str) -> None:
        """كتابة سجل واحد داخل معاملة قائمة."""
        blob = self._pack_secure(data, tests)
        conn.execute(
            "UPDATE reports SET template = ?, secure_blob = ?, tests_count = ?, lab_no = ? "
            "WHERE id = ?",
            (template, blob, len(tests), data.get("lab_no", ""), int(report_id)),
        )
        # تنظيف صفوف الصيغة القديمة إن كانت موجودة
        conn.execute("DELETE FROM report_tests WHERE report_id = ?", (int(report_id),))
        self._mark_lab_code_used(
            conn, data.get("lab_no", ""), int(report_id),
            data.get("patient_no", ""), template or "",
        )

    def update_report(self, report_id: int, patient: dict, rows, template: str = None,
                      username: str = "") -> bool:
        """تعديل سجل موجود مع الحفاظ على رقمه وتاريخه ورقم فاتورته وبيانات منشئه الأصلي."""
        conn = self.connect()
        row = conn.execute(
            "SELECT * FROM reports WHERE id = ? AND deleted_at = ''", (int(report_id),)
        ).fetchone()
        if row is None:
            raise ValueError("السجل المطلوب غير موجود أو محذوف.")

        data, tests, target_template = self._prepare_update(row, patient, rows, template)
        with conn:
            self._write_update(conn, report_id, data, tests, target_template)

        self._patient_cache[int(report_id)] = data
        self._results_cache[int(report_id)] = self._tests_have_results(tests)
        self._templates_cache = None
        actor = str(username or data.get("operator_name") or "").strip()
        self.log_audit(
            "report_edit", int(report_id), actor,
            f"تعديل نتيجة المريض: {data.get('patient_name') or data.get('patient_no') or '-'}",
        )
        return True

    def auto_register_reports(self, plans, username: str = ""):
        """حفظ نتائج التسجيل التلقائي في معاملة واحدة مع سجل تدقيق واحد لكل سجل.

        plans: قائمة عناصر فيها report_id / patient / rows / template / file / match_display.
        يرجع (saved, errors, updated_ids) حيث errors = [(اسم الملف، الرسالة)، ...]."""
        conn = self.connect()
        saved, errors, updated = 0, [], []
        created_at = datetime.now().strftime(DATETIME_FMT)
        with conn:
            for plan in plans or []:
                report_id = int(plan.get("report_id") or 0)
                filename = str(plan.get("file") or "")
                try:
                    row = conn.execute(
                        "SELECT * FROM reports WHERE id = ? AND deleted_at = ''",
                        (report_id,),
                    ).fetchone()
                    if row is None:
                        raise ValueError("السجل غير موجود أو محذوف.")
                    data, tests, template = self._prepare_update(
                        row, plan.get("patient") or {}, plan.get("rows") or [],
                        plan.get("template"),
                    )
                    conn.execute("SAVEPOINT auto_register_plan")
                    try:
                        self._write_update(conn, report_id, data, tests, template)
                        details = (
                            f"تسجيل تلقائي من الملف: {filename or '-'} — "
                            f"{plan.get('match_display') or '-'}"
                        )
                        conn.execute(
                            "INSERT INTO audit_log (action, report_id, username, details, created_at) "
                            "VALUES (?, ?, ?, ?, ?)",
                            ("auto_register", report_id, str(username or "").strip(),
                             _protect_text(details), created_at),
                        )
                        conn.execute("RELEASE SAVEPOINT auto_register_plan")
                    except Exception:
                        conn.execute("ROLLBACK TO SAVEPOINT auto_register_plan")
                        conn.execute("RELEASE SAVEPOINT auto_register_plan")
                        raise
                    updated.append((report_id, data, tests))
                    saved += 1
                except Exception as exc:
                    errors.append((filename, str(exc)))
        for report_id, data, tests in updated:
            self._patient_cache[report_id] = data
            self._results_cache[report_id] = self._tests_have_results(tests)
        if updated:
            self._templates_cache = None
        return saved, errors, [report_id for report_id, _data, _tests in updated]

    def invalidate_report_caches(self, report_ids=None) -> None:
        """إبطال ذاكرة السجلات بعد كتابة تمت من اتصال آخر (مثل التسجيل التلقائي)."""
        if report_ids is None:
            self._patient_cache.clear()
            self._results_cache.clear()
        else:
            for report_id in report_ids:
                try:
                    rid = int(report_id)
                except Exception:
                    continue
                self._patient_cache.pop(rid, None)
                self._results_cache.pop(rid, None)
        self._templates_cache = None

    # ------------------------------------------------------------------
    # البحث والقراءة
    # ------------------------------------------------------------------
    def search(self, name: str = "", number: str = "", date_from: str = "", date_to: str = "",
               query: str = "", order: str = "newest"):
        """بحث بالسجل.
        query: نص موحّد يُبحث به في اسم المريض أو الرقم أو الرقم القومي أو رقم الفاتورة أو رقم المعمل.
        name/number: حقول بحث منفصلة (متوافقة مع الاستخدام القديم).
        date_from/date_to: نطاق تاريخ الحفظ بصيغة YYYY-MM-DD (اختياري).
        order: name | newest | oldest | number.
        ملاحظة: بيانات المرضى داخل كتلة JSON، لذلك تتم التصفية والترتيب داخل بايثون."""
        conn = self.connect()
        sql = [
            "SELECT r.*, (SELECT COUNT(*) FROM report_tests t WHERE t.report_id = r.id) "
            "AS legacy_tests_count",
            "FROM reports r WHERE r.deleted_at = ''",
        ]
        args = []

        name = (name or "").strip()
        number = (number or "").strip()
        query = (query or "").strip()
        date_from = (date_from or "").strip()
        date_to = (date_to or "").strip()

        # مقارنة نصية مباشرة على created_at حتى يستخدم SQLite الفهرس idx_reports_created
        # (استخدام date() حول العمود كان يمنع الفهرس ويجعل «اليوم» يمسح كل السجلات).
        if date_from:
            sql.append("AND r.created_at >= ?")
            args.append(f"{date_from} 00:00:00")
        if date_to:
            sql.append("AND r.created_at <= ?")
            args.append(f"{date_to} 23:59:59")

        result = conn.execute(" ".join(sql), args).fetchall()

        query_key = query.casefold()
        name_key = name.casefold()
        number_key = number.casefold()
        number_fields = ("patient_no", "lab_no", "national_id", "invoice_no")
        # ????? ????? ??????? ???? ??? ??? ?????? ???? ?????? ??? (???? ??? ????/??????/????)
        query_fields = ("patient_name", "patient_no")

        keyed = []
        for row in result:
            patient = self._patient_from_row(row)
            if name_key and name_key not in (patient.get("patient_name") or "").casefold():
                continue
            if number_key and not any(
                number_key in (patient.get(field) or "").casefold() for field in number_fields
            ):
                continue
            if query_key and not any(
                query_key in (patient.get(field) or "").casefold() for field in query_fields
            ):
                continue

            data = dict(row)
            data.update(patient)
            # لا نُبقي الكتلة الكبيرة في نتائج البحث (تُقرأ عند فتح السجل فقط)
            data.pop("secure_blob", None)
            legacy_count = int(data.pop("legacy_tests_count", 0) or 0)
            data["tests_count"] = int(row["tests_count"] or 0) or legacy_count
            data["has_results"] = self._row_has_results(row)

            if order == "name":
                sort_key = ((patient.get("patient_name") or "").casefold(), -int(row["id"]))
            elif order == "number":
                sort_key = ((patient.get("patient_no") or "").casefold(), -int(row["id"]))
            else:
                # الأحدث/الأقدم: الترتيب حسب التاريخ والوقت الفعلي للحفظ
                sort_key = ((row["created_at"] or ""), int(row["id"]))
            keyed.append((sort_key, data))

        keyed.sort(key=lambda item: item[0], reverse=(order == "newest"))
        return [data for _key, data in keyed]

    def lab_no_exists(self, lab_no: str) -> bool:
        """هل رقم المعمل/الباركود مستخدم في سجل آخر غير محذوف؟

        يعتمد على عمود lab_no المفهرس (تُكتب فيه كل السجلات الجديدة).
        """
        key = str(lab_no or "").strip()
        if not key:
            return False
        conn = self.connect()
        row = conn.execute(
            "SELECT 1 FROM reports WHERE deleted_at = '' AND lab_no = ? LIMIT 1",
            (key,),
        ).fetchone()
        return row is not None

    def reserve_lab_code(self, prefix: str = "", min_seq: int = 1, digits: int = 6,
                         extra_used=None) -> str:
        """حجز كود باركود فريد مطلقًا داخل قاعدة البيانات المشتركة.

        يُنفَّذ داخل معاملة كتابة فورية (BEGIN IMMEDIATE) حتى لا يحصل جهازان على
        الكود نفسه، ويُسجَّل الكود في جدول lab_codes الدائم فلا يُعاد استخدامه أبدًا
        حتى لو حُذف السجل أو أُعيد إنشاء ملف العداد المحلي.
        """
        prefix = str(prefix or "").strip() or datetime.now().strftime("%y%m")
        try:
            digits = max(4, int(digits))
        except (TypeError, ValueError):
            digits = 6
        try:
            min_seq = max(1, int(min_seq))
        except (TypeError, ValueError):
            min_seq = 1
        extra = {
            str(code).strip() for code in (extra_used or []) if str(code).strip()
        }
        low = prefix + ("0" * digits)
        high = prefix + ("9" * digits)

        def _max_seq(conn: sqlite3.Connection, sql: str) -> int:
            best = 0
            for row in conn.execute(sql, (low, high)).fetchall():
                text = str(row[0] or "").strip()
                if text.startswith(prefix) and len(text) == len(prefix) + digits:
                    suffix = text[len(prefix):]
                    if suffix.isdigit():
                        best = max(best, int(suffix))
            return best

        conn = sqlite3.connect(self.db_path, timeout=30, isolation_level=None)
        try:
            conn.execute("PRAGMA busy_timeout = 30000")
            for attempt in range(5):
                try:
                    conn.execute("BEGIN IMMEDIATE")
                    max_existing = max(
                        _max_seq(conn, "SELECT code FROM lab_codes WHERE code >= ? AND code <= ?"),
                        _max_seq(conn, "SELECT lab_no FROM reports WHERE lab_no >= ? AND lab_no <= ?"),
                    )
                    row = conn.execute(
                        "SELECT last_seq FROM lab_code_seq WHERE prefix = ?", (prefix,)
                    ).fetchone()
                    last_seq = int(row[0] or 0) if row else 0
                    seq = max(last_seq, min_seq - 1, max_existing)
                    while True:
                        seq += 1
                        code = f"{prefix}{seq:0{digits}d}"
                        if code in extra:
                            continue
                        if conn.execute(
                            "SELECT 1 FROM lab_codes WHERE code = ? LIMIT 1", (code,)
                        ).fetchone():
                            continue
                        if conn.execute(
                            "SELECT 1 FROM reports WHERE TRIM(lab_no) = ? LIMIT 1", (code,)
                        ).fetchone():
                            continue
                        break
                    now = datetime.now().strftime(DATETIME_FMT)
                    conn.execute(
                        "INSERT INTO lab_codes (code, created_at) VALUES (?, ?)", (code, now)
                    )
                    conn.execute(
                        "INSERT INTO lab_code_seq (prefix, last_seq) VALUES (?, ?) "
                        "ON CONFLICT(prefix) DO UPDATE SET last_seq = excluded.last_seq",
                        (prefix, seq),
                    )
                    conn.execute("COMMIT")
                    return code
                except sqlite3.OperationalError as exc:
                    try:
                        conn.execute("ROLLBACK")
                    except Exception:
                        pass
                    message = str(exc).lower()
                    if ("locked" in message or "busy" in message) and attempt < 4:
                        time.sleep(0.05 * (attempt + 1))
                        continue
                    raise
                except Exception:
                    try:
                        conn.execute("ROLLBACK")
                    except Exception:
                        pass
                    raise
            raise RuntimeError("قاعدة البيانات مشغولة، تعذر حجز كود باركود فريد.")
        finally:
            conn.close()

    def list_templates(self):
        """أسماء القوالب الموجودة فعليًا في السجلات غير المحذوفة، مرتبة أبجديًا.

        تُحفظ النتيجة دقيقة واحدة لأن النوافذ تطلبها مرتين عند كل فتح/تحديث،
        مع انتهاء صلاحية قصير ليظهر أي قالب جديد من جهاز آخر.
        """
        now = time.monotonic()
        if self._templates_cache is not None and now - self._templates_cache_at < 60:
            return list(self._templates_cache)
        conn = self.connect()
        rows = conn.execute(
            "SELECT DISTINCT template FROM reports "
            "WHERE deleted_at = '' AND TRIM(template) <> '' "
            "ORDER BY template COLLATE NOCASE ASC"
        ).fetchall()
        self._templates_cache = [str(row[0]) for row in rows]
        self._templates_cache_at = now
        return list(self._templates_cache)

    def get_patient_history(self, patient_no: str):
        """كل سجلات رقم المريض نفسه (بلا تحديد تاريخ)، الأحدث أولًا."""
        key = str(patient_no or "").strip().casefold()
        if not key:
            return []
        records = self.search(number=str(patient_no or "").strip(), order="newest")
        return [
            rec for rec in records
            if str(rec.get("patient_no") or "").strip().casefold() == key
        ]

    def find_patient_by_no(self, patient_no: str):
        """أحدث بيانات مريض محفوظة بنفس رقم المريض، أو None."""
        history = self.get_patient_history(patient_no)
        return history[0] if history else None

    def get_report(self, report_id: int):
        """يرجع سجلًا كاملًا: {'patient', 'rows', 'template', 'created_at', 'id'} أو None."""
        conn = self.connect()
        row = conn.execute(
            "SELECT * FROM reports WHERE id = ? AND deleted_at = ''", (int(report_id),)
        ).fetchone()
        if row is None:
            return None

        if (row["secure_blob"] or "").strip():
            patient, tests = self._unpack_secure(row["secure_blob"])
            patient = {k: patient.get(k, "") for k in PATIENT_FIELDS}
            self._patient_cache[row["id"]] = patient
        else:
            patient = self._legacy_patient(row)
            legacy = conn.execute(
                "SELECT name, value, ref, unit, price FROM report_tests "
                "WHERE report_id = ? ORDER BY position, id",
                (int(report_id),),
            ).fetchall()
            tests = [
                (_unprotect_text(t["name"] or ""), _unprotect_text(t["value"] or ""),
                 t["ref"] or "", t["unit"] or "", t["price"] or "")
                for t in legacy
            ]

        return {
            "id": row["id"],
            "patient": patient,
            "rows": tests,
            "template": row["template"],
            "created_at": row["created_at"],
        }

    def get_reports(self, report_ids):
        """قراءة عدة سجلات كاملة بأمر واحد (بدل رحلة شبكة لكل سجل).

        يرجع قاموسًا {رقم السجل: السجل} بنفس صيغة get_report.
        """
        ids = []
        for rid in report_ids or []:
            try:
                ids.append(int(rid))
            except (TypeError, ValueError):
                continue
        if not ids:
            return {}
        conn = self.connect()
        result = {}
        # تقسيم القائمة إلى دفعات صغيرة لتجنب حدّ المتغيرات في SQLite
        for start in range(0, len(ids), 400):
            chunk = ids[start:start + 400]
            placeholders = ",".join("?" for _ in chunk)
            rows = conn.execute(
                f"SELECT * FROM reports WHERE deleted_at = '' AND id IN ({placeholders})",
                chunk,
            ).fetchall()
            for row in rows:
                if (row["secure_blob"] or "").strip():
                    patient, tests = self._unpack_secure(row["secure_blob"])
                    patient = {k: patient.get(k, "") for k in PATIENT_FIELDS}
                    self._patient_cache[row["id"]] = patient
                else:
                    patient = self._legacy_patient(row)
                    legacy = conn.execute(
                        "SELECT name, value, ref, unit, price FROM report_tests "
                        "WHERE report_id = ? ORDER BY position, id",
                        (int(row["id"]),),
                    ).fetchall()
                    tests = [
                        (_unprotect_text(t["name"] or ""), _unprotect_text(t["value"] or ""),
                         t["ref"] or "", t["unit"] or "", t["price"] or "")
                        for t in legacy
                    ]
                result[int(row["id"])] = {
                    "id": row["id"],
                    "patient": patient,
                    "rows": tests,
                    "template": row["template"],
                    "created_at": row["created_at"],
                }
        return result

    def count(self) -> int:
        return int(self.connect().execute(
            "SELECT COUNT(*) FROM reports WHERE deleted_at = ''"
        ).fetchone()[0])

    # ------------------------------------------------------------------
    # سجل الطباعة
    # ------------------------------------------------------------------
    def log_print(self, reports, operator: str = "", print_type: str = "") -> int:
        """تسجيل عمليات طباعة. reports = [(report_id, patient_name), ...]. يرجع عدد الصفوف المسجلة."""
        items = []
        created = datetime.now().strftime(DATETIME_FMT)
        for report_id, patient_name in reports or []:
            items.append((
                int(report_id or 0),
                _protect_text(str(patient_name or "").strip()),
                str(print_type or "").strip(),
                str(operator or "").strip(),
                created,
            ))
        if not items:
            return 0
        conn = self.connect()
        with conn:
            conn.executemany(
                "INSERT INTO print_log (report_id, patient_name, print_type, operator_name, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                items,
            )
        return len(items)

    def get_print_log(self, limit: int = 500):
        conn = self.connect()
        rows = conn.execute(
            "SELECT * FROM print_log ORDER BY id DESC LIMIT ?", (int(limit),)
        ).fetchall()
        result = []
        for row in rows:
            data = dict(row)
            data["patient_name"] = _unprotect_text(data.get("patient_name") or "")
            result.append(data)
        return result

    def printed_report_ids(self) -> set:
        """أرقام السجلات التي تمت طباعتها بنجاح (من سجل الطباعة المشترك)."""
        try:
            rows = self.connect().execute(
                "SELECT DISTINCT report_id FROM print_log WHERE report_id > 0"
            ).fetchall()
            return {int(row[0]) for row in rows if row[0]}
        except Exception:
            return set()

    def saved_report_ids(self) -> set:
        """أرقام النتائج «المسجلة» (بدون تغيير مخطط القاعدة).

        تُستنتج الحالة من آخر إجراء مسجّل لكل سجل في سجل التدقيق:
        - «auto_register» أو «register» (حفظ بـF10) = مسجلة (أحمر فاتح).
        - أي حفظ/تعديل يدوي بزر الحفظ («report_edit») يجعلها «غير مطبوعة» (بني).
        الطباعة لها الأولوية دائمًا وتظهر «مطبوع» من جدول الطباعة.
        """
        try:
            rows = self.connect().execute(
                "SELECT a.report_id, a.action FROM audit_log a "
                "JOIN (SELECT report_id, MAX(id) AS max_id FROM audit_log "
                "      WHERE report_id > 0 "
                "      AND action IN ('auto_register', 'register', 'report_edit') "
                "      GROUP BY report_id) last ON a.id = last.max_id"
            ).fetchall()
            return {
                int(row[0]) for row in rows
                if row[0] and (row[1] or "") in ("auto_register", "register")
            }
        except Exception:
            return set()

    # ------------------------------------------------------------------
    # حسابات المستخدمين (تسجيل الدخول والتوثيق)
    # ------------------------------------------------------------------
    PBKDF2_ROUNDS = 390_000          # المعيار الحالي، والترقية تلقائية عند أول دخول ناجح
    LEGACY_PBKDF2_ROUNDS = 120_000   # الحسابات القديمة (قبل تخزين عدد الجولات)
    PASSWORD_MIN_LENGTH = 4
    PASSWORD_MAX_LENGTH = 128
    MAX_FAILED_ATTEMPTS = 5
    LOCKOUT_MINUTES = 15
    # اجعلها False لإعادة قصر الحذف على المدير فقط
    ALLOW_USER_DELETE = True

    @classmethod
    def _hash_password(cls, password: str, salt_hex: str, rounds: int = None) -> str:
        return hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex),
            int(rounds or cls.PBKDF2_ROUNDS),
        ).hex()

    @classmethod
    def _validate_password(cls, username: str, password: str) -> None:
        """سياسة مبسّطة لسرعة العمل: 4 أحرف على الأقل، ويُقبل أي مزيج بما في ذلك الأرقام فقط."""
        password = password or ""
        if len(password) < cls.PASSWORD_MIN_LENGTH:
            raise ValueError(f"كلمة المرور يجب أن تكون {cls.PASSWORD_MIN_LENGTH} أحرف على الأقل.")
        if len(password) > cls.PASSWORD_MAX_LENGTH:
            raise ValueError(f"كلمة المرور يجب ألا تتجاوز {cls.PASSWORD_MAX_LENGTH} حرفًا.")

    @staticmethod
    def _public_user(row) -> dict:
        return {
            "id": row["id"],
            "username": row["username"],
            "display_name": row["display_name"],
            "role": row["role"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def count_users(self) -> int:
        return int(self.connect().execute("SELECT COUNT(*) FROM users").fetchone()[0])

    def list_users(self):
        rows = self.connect().execute(
            "SELECT * FROM users ORDER BY username COLLATE NOCASE ASC"
        ).fetchall()
        return [self._public_user(r) for r in rows]

    def get_user(self, username: str):
        username = (username or "").strip()
        if not username:
            return None
        row = self.connect().execute(
            "SELECT * FROM users WHERE username = ? COLLATE NOCASE", (username,)
        ).fetchone()
        return self._public_user(row) if row else None

    def create_user(self, username: str, password: str, display_name: str = "",
                    role: str = "user") -> dict:
        """إنشاء حساب جديد. يرفع ValueError إذا كانت البيانات غير صالحة أو الاسم مستخدمًا."""
        username = (username or "").strip()
        password = password or ""
        display_name = (display_name or "").strip()
        role = (role or "user").strip() or "user"
        # أول حساب في النظام يصبح مديرًا حتى توجد صلاحية حذف واحدة على الأقل
        if role == "user" and self.count_users() == 0:
            role = "admin"

        if len(username) < 3:
            raise ValueError("اسم المستخدم يجب أن يكون 3 أحرف على الأقل.")
        self._validate_password(username, password)
        if self.get_user(username) is not None:
            raise ValueError("اسم المستخدم مستخدم بالفعل.")

        salt = os.urandom(16).hex()
        pwd_hash = self._hash_password(password, salt, self.PBKDF2_ROUNDS)
        now = datetime.now().strftime(DATETIME_FMT)
        conn = self.connect()
        try:
            with conn:
                conn.execute(
                    "INSERT INTO users (username, password_hash, salt, display_name, role, "
                    "created_at, updated_at, pbkdf2_rounds) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (username, pwd_hash, salt, display_name, role, now, now, self.PBKDF2_ROUNDS),
                )
        except sqlite3.IntegrityError as exc:
            raise ValueError("اسم المستخدم مستخدم بالفعل.") from exc
        self.log_audit("user_create", 0, username, f"إنشاء حساب ({role})")
        return self.get_user(username)

    def authenticate(self, username: str, password: str, record_login: bool = True):
        """التحقق من بيانات الدخول مع عدّ المحاولات وقفل الحساب مؤقتًا.
        يرجع (بيانات الحساب أو None، رسالة الخطأ أو '')."""
        username = (username or "").strip()
        if not username:
            return None, "أدخل اسم المستخدم."
        conn = self.connect()
        row = conn.execute(
            "SELECT * FROM users WHERE username = ? COLLATE NOCASE", (username,)
        ).fetchone()
        if row is None:
            return None, "اسم المستخدم أو كلمة المرور غير صحيحة."

        now = datetime.now()
        failed = int(row["failed_attempts"] or 0)
        locked_until = (row["locked_until"] or "").strip()
        if locked_until:
            try:
                until = datetime.strptime(locked_until, DATETIME_FMT)
            except ValueError:
                until = None
            if until and until > now:
                minutes = max(1, int((until - now).total_seconds() + 59) // 60)
                return None, f"الحساب مقفل مؤقتًا. حاول بعد {minutes} دقيقة."
            # انتهى القفل: تصفير العداد قبل المتابعة
            failed = 0
            with conn:
                conn.execute(
                    "UPDATE users SET failed_attempts = 0, locked_until = '' WHERE id = ?",
                    (row["id"],),
                )

        rounds = int(row["pbkdf2_rounds"] or 0) or self.LEGACY_PBKDF2_ROUNDS
        actual = self._hash_password(password or "", row["salt"], rounds)
        if not hmac.compare_digest(row["password_hash"], actual):
            failed += 1
            if failed >= self.MAX_FAILED_ATTEMPTS:
                until = (now + timedelta(minutes=self.LOCKOUT_MINUTES)).strftime(DATETIME_FMT)
                with conn:
                    conn.execute(
                        "UPDATE users SET failed_attempts = 0, locked_until = ? WHERE id = ?",
                        (until, row["id"]),
                    )
                self.log_audit(
                    "lockout", 0, username,
                    f"قفل الحساب {self.LOCKOUT_MINUTES} دقيقة بعد {failed} محاولات دخول خاطئة.",
                )
                return None, (
                    f"تم قفل الحساب مؤقتًا لمدة {self.LOCKOUT_MINUTES} دقيقة بسبب تكرار المحاولات الخاطئة."
                )
            with conn:
                conn.execute(
                    "UPDATE users SET failed_attempts = ? WHERE id = ?", (failed, row["id"])
                )
            self.log_audit(
                "login_failed", 0, username,
                f"محاولة دخول خاطئة ({failed}/{self.MAX_FAILED_ATTEMPTS}).",
            )
            remaining = self.MAX_FAILED_ATTEMPTS - failed
            return None, f"اسم المستخدم أو كلمة المرور غير صحيحة. المحاولات المتبقية: {remaining}."

        # نجاح الدخول: تصفير العدّاد وترقية التشفير القديم تلقائيًا
        updates = ["failed_attempts = 0", "locked_until = ''"]
        params = []
        if rounds != self.PBKDF2_ROUNDS:
            updates.append("password_hash = ?")
            params.append(self._hash_password(password, row["salt"], self.PBKDF2_ROUNDS))
            updates.append("pbkdf2_rounds = ?")
            params.append(self.PBKDF2_ROUNDS)
        updates.append("updated_at = ?")
        params.append(now.strftime(DATETIME_FMT))
        params.append(row["id"])
        with conn:
            conn.execute(f"UPDATE users SET {', '.join(updates)} WHERE id = ?", params)
        if record_login:
            self.log_audit("login", 0, username, "")
        return self._public_user(row), ""

    def verify_user(self, username: str, password: str):
        """يتحقق من بيانات الدخول. يرجع بيانات الحساب أو None (يحترم القفل المؤقت)."""
        user, _error = self.authenticate(username, password, record_login=False)
        return user

    def update_user(self, username: str, current_password: str, new_username: str = None,
                    display_name: str = None):
        """تعديل الحساب بعد التحقق من كلمة المرور الحالية. يرجع بيانات الحساب المحدثة."""
        user, error = self.authenticate(username, current_password, record_login=False)
        if user is None:
            raise ValueError(error or "اسم المستخدم أو كلمة المرور غير صحيحة.")

        updates, params = [], []
        # اسم المستخدم الجديد فارغ = لا تغيير (كان يرفع خطأ ويُفشل تعديل الاسم أو الاسم المعروض)
        if new_username is not None:
            new_username = new_username.strip()
            if new_username and new_username.lower() != user["username"].lower():
                if len(new_username) < 3:
                    raise ValueError("اسم المستخدم الجديد يجب أن يكون 3 أحرف على الأقل.")
                if self.get_user(new_username) is not None:
                    raise ValueError("اسم المستخدم الجديد مستخدم بالفعل.")
                updates.append("username = ?")
                params.append(new_username)
            elif not new_username:
                new_username = None
        if display_name is not None:
            updates.append("display_name = ?")
            params.append(display_name.strip())
        if not updates:
            return user

        updates.append("updated_at = ?")
        params.append(datetime.now().strftime(DATETIME_FMT))
        params.append(user["id"])
        conn = self.connect()
        with conn:
            conn.execute(f"UPDATE users SET {', '.join(updates)} WHERE id = ?", params)
        actor = new_username or user["username"]
        self.log_audit("user_update", 0, actor, "تعديل بيانات الحساب.")
        return self.get_user(actor)

    def change_password(self, username: str, old_password: str, new_password: str) -> bool:
        user, error = self.authenticate(username, old_password, record_login=False)
        if user is None:
            raise ValueError(error or "اسم المستخدم أو كلمة المرور الحالية غير صحيحة.")
        self._validate_password(user["username"], new_password or "")

        salt = os.urandom(16).hex()
        pwd_hash = self._hash_password(new_password, salt, self.PBKDF2_ROUNDS)
        conn = self.connect()
        with conn:
            conn.execute(
                "UPDATE users SET password_hash = ?, salt = ?, pbkdf2_rounds = ?, updated_at = ? "
                "WHERE id = ?",
                (pwd_hash, salt, self.PBKDF2_ROUNDS,
                 datetime.now().strftime(DATETIME_FMT), user["id"]),
            )
        self.log_audit("password_change", 0, user["username"], "")
        return True

    # ------------------------------------------------------------------
    # الحذف (منطقي) والتدقيق
    # ------------------------------------------------------------------
    def log_audit(self, action: str, report_id: int = 0, username: str = "",
                  details: str = "") -> None:
        """تسجيل عملية في سجل التدقيق."""
        conn = self.connect()
        with conn:
            conn.execute(
                "INSERT INTO audit_log (action, report_id, username, details, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (
                    str(action or "").strip(),
                    int(report_id or 0),
                    str(username or "").strip(),
                    _protect_text(str(details or "").strip()),
                    datetime.now().strftime(DATETIME_FMT),
                ),
            )

    def get_audit_log(self, limit: int = 500):
        rows = self.connect().execute(
            "SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (int(limit),)
        ).fetchall()
        result = []
        for row in rows:
            data = dict(row)
            data["details"] = _unprotect_text(data.get("details") or "")
            result.append(data)
        return result

    def delete_report(self, report_id: int, username: str = "", role: str = "user") -> bool:
        """حذف منطقي: يخفي السجل ويبقيه في القاعدة مع تسجيل من حذفه.
        متاح لكل مستخدم مسجّل افتراضيًا (ALLOW_USER_DELETE=True)، ويمكن قصره على المدير.
        يرجع True إذا تم الحذف، وFalse إذا كان السجل غير موجود أو محذوفًا مسبقًا."""
        if not self.ALLOW_USER_DELETE and (role or "").strip().lower() != "admin":
            raise PermissionError("حذف السجلات متاح للمدير فقط.")
        conn = self.connect()
        row = conn.execute(
            "SELECT * FROM reports WHERE id = ?", (int(report_id),)
        ).fetchone()
        if row is None or (row["deleted_at"] or "").strip():
            return False
        patient = self._patient_from_row(row)
        now = datetime.now().strftime(DATETIME_FMT)
        user = str(username or "").strip()
        with conn:
            conn.execute(
                "UPDATE reports SET deleted_at = ?, deleted_by = ? WHERE id = ?",
                (now, user, int(report_id)),
            )
            conn.execute(
                "INSERT INTO audit_log (action, report_id, username, details, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                ("delete", int(report_id), user,
                 _protect_text(f"حذف سجل المريض: {patient.get('patient_name') or '-'}"), now),
            )
        self._patient_cache.pop(int(report_id), None)
        self._results_cache.pop(int(report_id), None)
        self._templates_cache = None
        return True

    # ------------------------------------------------------------------
    # النسخ الاحتياطي
    # ------------------------------------------------------------------
    def _backup_dir(self) -> str:
        base = os.path.dirname(os.path.abspath(self.db_path)) or "."
        return os.path.join(base, "backups")

    def create_backup(self, backup_dir: str = "", keep: int = 20) -> str:
        """نسخة احتياطية متسقة عبر واجهة SQLite backup، مع الاحتفاظ بآخر keep نسخة."""
        src = self.connect()
        target_dir = backup_dir or self._backup_dir()
        os.makedirs(target_dir, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        target = os.path.join(target_dir, f"lab_results-{stamp}.db")
        dst = sqlite3.connect(target)
        try:
            src.backup(dst)
        except Exception:
            # لا نترك ملف نسخة ناقصًا إذا فشل النسخ في المنتصف
            try:
                dst.close()
            except Exception:
                pass
            try:
                os.remove(target)
            except OSError:
                pass
            raise
        else:
            dst.close()
        self._prune_backups(target_dir, keep)
        return target

    def auto_backup(self, keep: int = 20, backup_dir: str = "") -> str:
        """نسخة احتياطية واحدة يوميًا (في المجلد المحدد أو بجانب القاعدة).

        يرجع المسار أو '' إن وُجدت نسخة اليوم بالفعل.
        """
        target_dir = backup_dir or self._backup_dir()
        today = datetime.now().strftime("%Y%m%d")
        if glob.glob(os.path.join(target_dir, f"lab_results-{today}-*.db")):
            return ""
        return self.create_backup(target_dir, keep)

    def auto_backup_standalone(self, keep: int = 20, backup_dir: str = "",
                               min_interval_minutes: int = 0) -> str:
        """نسخة احتياطية عبر اتصال قراءة مستقل (يمكن تشغيلها في خيط خلفي).

        لا تستخدم اتصال الواجهة الحالي، لذا لا تُجمّد البرنامج أثناء نسخ قاعدة على الشبكة.
        min_interval_minutes: لا تُنشئ نسخة إذا كانت أحدث نسخة أحدث من هذه المدة
        (0 = أنشئ نسخة في كل نداء، وهو المستخدم في النسخ الساعي من البرنامج).
        """
        target_dir = backup_dir or self._backup_dir()
        if min_interval_minutes and min_interval_minutes > 0:
            try:
                existing = glob.glob(os.path.join(target_dir, "lab_results-*.db"))
                if existing:
                    newest = max(existing, key=os.path.getmtime)
                    age_minutes = (time.time() - os.path.getmtime(newest)) / 60.0
                    if age_minutes < float(min_interval_minutes):
                        return ""
            except Exception:
                pass
        os.makedirs(target_dir, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        target = os.path.join(target_dir, f"lab_results-{stamp}.db")
        # نكتب إلى ملف مؤقت ثم نتحقق من سلامته ونعيد تسميته،
        # حتى لا يُترك ملف نسخة ناقص إذا توقف البرنامج في منتصف النسخ.
        partial = target + ".tmp"
        src = sqlite3.connect(self.db_path, timeout=30)
        try:
            dst = sqlite3.connect(partial)
            try:
                src.backup(dst)
                check = dst.execute("PRAGMA quick_check").fetchone()
                if not check or str(check[0]).lower() != "ok":
                    raise RuntimeError(f"فشل فحص سلامة النسخة الاحتياطية: {check}")
            finally:
                dst.close()
            os.replace(partial, target)
        except Exception:
            try:
                os.remove(partial)
            except OSError:
                pass
            raise
        finally:
            src.close()
        self._prune_backups(target_dir, keep)
        return target

    @staticmethod
    def _prune_backups(backup_dir: str, keep: int) -> None:
        if not keep or keep <= 0:
            return
        files = sorted(glob.glob(os.path.join(backup_dir, "lab_results-*.db")))
        for old in files[:-keep]:
            try:
                os.remove(old)
            except OSError:
                pass
