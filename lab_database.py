# -*- coding: utf-8 -*-
"""قاعدة بيانات SQLite لسجل نتائج التحاليل.

ملف مستقل تمامًا عن الواجهة (app.py) حتى يمكن استخدامه أو اختباره منفردًا.
كل عملية "حفظ النتائج" تُخزّن بيانات المريض + التحاليل ذات القيم في سجل واحد،
مع دعم البحث بالاسم/الرقم وتحديد نطاق تاريخ الحفظ، والاستعراض والحذف.
"""

import hashlib
import hmac
import os
import sqlite3
from datetime import datetime

DB_FILENAME = "lab_results.db"
DATE_FMT = "%Y-%m-%d"
DATETIME_FMT = "%Y-%m-%d %H:%M:%S"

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
    created_at        TEXT NOT NULL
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
    role          TEXT NOT NULL DEFAULT 'user',
    created_at    TEXT NOT NULL,
    updated_at    TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_users_username ON users(username);
"""


class LabDatabase:
    """واجهة بسيطة للتعامل مع قاعدة بيانات سجل النتائج."""

    def __init__(self, db_path: str):
        self.db_path = db_path
        self._conn = None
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

        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.executescript(_SCHEMA)
        self._migrate(conn)
        conn.commit()
        self._conn = conn
        return conn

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
        }
        for column, ddl in new_columns.items():
            if column not in existing:
                conn.execute(f"ALTER TABLE reports ADD COLUMN {column} {ddl}")

        test_columns = {row[1] for row in conn.execute("PRAGMA table_info(report_tests)").fetchall()}
        if "price" not in test_columns:
            conn.execute("ALTER TABLE report_tests ADD COLUMN price TEXT NOT NULL DEFAULT ''")

    def close(self) -> None:
        if self._conn is not None:
            try:
                self._conn.close()
            finally:
                self._conn = None

    # ------------------------------------------------------------------
    # الحفظ
    # ------------------------------------------------------------------
    def save_report(self, patient: dict, rows, template: str = "", created_at: str = None) -> int:
        """حفظ سجل جديد. rows = [(name, value, ref, unit, price), ...]. يرجع رقم السجل."""
        conn = self.connect()
        created = created_at or datetime.now().strftime(DATETIME_FMT)
        data = {k: str(patient.get(k, "") or "").strip() for k in PATIENT_FIELDS}

        columns = ", ".join(PATIENT_FIELDS) + ", template, created_at"
        placeholders = ", ".join("?" for _ in PATIENT_FIELDS) + ", ?, ?"
        params = [data[k] for k in PATIENT_FIELDS] + [template or "", created]

        tests = []
        for i, row in enumerate(rows or []):
            name, value, ref, unit, price = (list(row) + ["", "", "", "", ""])[:5]
            tests.append(
                (i, str(name or "").strip(), str(value or "").strip(),
                 str(ref or "").strip(), str(unit or "").strip(), str(price or "").strip())
            )

        with conn:
            cur = conn.execute(f"INSERT INTO reports ({columns}) VALUES ({placeholders})", params)
            report_id = int(cur.lastrowid)
            if tests:
                conn.executemany(
                    "INSERT INTO report_tests (report_id, position, name, value, ref, unit, price) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    [(report_id, pos, name, value, ref, unit, price)
                     for pos, name, value, ref, unit, price in tests],
                )
        return report_id

    # ------------------------------------------------------------------
    # البحث والقراءة
    # ------------------------------------------------------------------
    def search(self, name: str = "", number: str = "", date_from: str = "", date_to: str = "",
               query: str = "", order: str = "newest"):
        """بحث بالسجل.
        query: نص موحّد يُبحث به في اسم المريض أو الرقم أو الرقم القومي أو رقم الفاتورة أو رقم المعمل.
        name/number: حقول بحث منفصلة (متوافقة مع الاستخدام القديم).
        date_from/date_to: نطاق تاريخ الحفظ بصيغة YYYY-MM-DD (اختياري).
        order: name | newest | oldest | number."""
        conn = self.connect()
        sql = [
            "SELECT r.*, (SELECT COUNT(*) FROM report_tests t WHERE t.report_id = r.id) AS tests_count",
            "FROM reports r WHERE 1 = 1",
        ]
        args = []

        name = (name or "").strip()
        number = (number or "").strip()
        query = (query or "").strip()
        date_from = (date_from or "").strip()
        date_to = (date_to or "").strip()

        if name:
            sql.append("AND r.patient_name LIKE ?")
            args.append(f"%{name}%")
        if number:
            sql.append("AND (r.patient_no LIKE ? OR r.lab_no LIKE ? OR r.national_id LIKE ? OR r.invoice_no LIKE ?)")
            args.extend([f"%{number}%"] * 4)
        if query:
            like = f"%{query}%"
            sql.append(
                "AND (r.patient_name LIKE ? OR r.patient_no LIKE ? OR r.lab_no LIKE ? "
                "OR r.national_id LIKE ? OR r.invoice_no LIKE ?)"
            )
            args.extend([like] * 5)
        if date_from:
            sql.append("AND date(r.created_at) >= date(?)")
            args.append(date_from)
        if date_to:
            sql.append("AND date(r.created_at) <= date(?)")
            args.append(date_to)

        order_sql = {
            "name": "r.patient_name COLLATE NOCASE ASC, r.id DESC",
            "oldest": "r.id ASC",
            "number": "r.patient_no COLLATE NOCASE ASC, r.id DESC",
        }.get(order, "r.id DESC")
        sql.append(f"ORDER BY {order_sql}")

        result = conn.execute(" ".join(sql), args).fetchall()
        return [dict(r) for r in result]

    def get_report(self, report_id: int):
        """يرجع سجلًا كاملًا: {'patient', 'rows', 'template', 'created_at', 'id'} أو None."""
        conn = self.connect()
        row = conn.execute("SELECT * FROM reports WHERE id = ?", (int(report_id),)).fetchone()
        if row is None:
            return None

        tests = conn.execute(
            "SELECT name, value, ref, unit, price FROM report_tests "
            "WHERE report_id = ? ORDER BY position, id",
            (int(report_id),),
        ).fetchall()

        return {
            "id": row["id"],
            "patient": {k: row[k] for k in PATIENT_FIELDS},
            "rows": [(t["name"], t["value"], t["ref"], t["unit"], t["price"]) for t in tests],
            "template": row["template"],
            "created_at": row["created_at"],
        }

    def count(self) -> int:
        return int(self.connect().execute("SELECT COUNT(*) FROM reports").fetchone()[0])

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
                str(patient_name or "").strip(),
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
        return [dict(r) for r in rows]

    # ------------------------------------------------------------------
    # حسابات المستخدمين (تسجيل الدخول والتوثيق)
    # ------------------------------------------------------------------
    PBKDF2_ROUNDS = 120_000

    @classmethod
    def _hash_password(cls, password: str, salt_hex: str) -> str:
        return hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), cls.PBKDF2_ROUNDS
        ).hex()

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

        if len(username) < 3:
            raise ValueError("اسم المستخدم يجب أن يكون 3 أحرف على الأقل.")
        if len(password) < 4:
            raise ValueError("كلمة المرور يجب أن تكون 4 أحرف على الأقل.")
        if self.get_user(username) is not None:
            raise ValueError("اسم المستخدم مستخدم بالفعل.")

        salt = os.urandom(16).hex()
        pwd_hash = self._hash_password(password, salt)
        now = datetime.now().strftime(DATETIME_FMT)
        conn = self.connect()
        try:
            with conn:
                conn.execute(
                    "INSERT INTO users (username, password_hash, salt, display_name, role, "
                    "created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (username, pwd_hash, salt, display_name, role, now, now),
                )
        except sqlite3.IntegrityError as exc:
            raise ValueError("اسم المستخدم مستخدم بالفعل.") from exc
        return self.get_user(username)

    def verify_user(self, username: str, password: str):
        """يتحقق من بيانات الدخول. يرجع بيانات الحساب أو None."""
        username = (username or "").strip()
        if not username:
            return None
        row = self.connect().execute(
            "SELECT * FROM users WHERE username = ? COLLATE NOCASE", (username,)
        ).fetchone()
        if row is None:
            return None
        expected = row["password_hash"]
        actual = self._hash_password(password or "", row["salt"])
        if not hmac.compare_digest(expected, actual):
            return None
        return self._public_user(row)

    def update_user(self, username: str, current_password: str, new_username: str = None,
                    display_name: str = None):
        """تعديل الحساب بعد التحقق من كلمة المرور الحالية. يرجع بيانات الحساب المحدثة."""
        user = self.verify_user(username, current_password)
        if user is None:
            raise ValueError("اسم المستخدم أو كلمة المرور غير صحيحة.")

        updates, params = [], []
        if new_username is not None:
            new_username = new_username.strip()
            if len(new_username) < 3:
                raise ValueError("اسم المستخدم الجديد يجب أن يكون 3 أحرف على الأقل.")
            if new_username and new_username.lower() != user["username"].lower():
                if self.get_user(new_username) is not None:
                    raise ValueError("اسم المستخدم الجديد مستخدم بالفعل.")
                updates.append("username = ?")
                params.append(new_username)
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
        return self.get_user(new_username or user["username"])

    def change_password(self, username: str, old_password: str, new_password: str) -> bool:
        user = self.verify_user(username, old_password)
        if user is None:
            raise ValueError("اسم المستخدم أو كلمة المرور الحالية غير صحيحة.")
        if len(new_password or "") < 4:
            raise ValueError("كلمة المرور الجديدة يجب أن تكون 4 أحرف على الأقل.")

        salt = os.urandom(16).hex()
        pwd_hash = self._hash_password(new_password, salt)
        conn = self.connect()
        with conn:
            conn.execute(
                "UPDATE users SET password_hash = ?, salt = ?, updated_at = ? WHERE id = ?",
                (pwd_hash, salt, datetime.now().strftime(DATETIME_FMT), user["id"]),
            )
        return True

    # ------------------------------------------------------------------
    # الحذف
    # ------------------------------------------------------------------
    def delete_report(self, report_id: int) -> None:
        conn = self.connect()
        with conn:
            conn.execute("DELETE FROM report_tests WHERE report_id = ?", (int(report_id),))
            conn.execute("DELETE FROM reports WHERE id = ?", (int(report_id),))
