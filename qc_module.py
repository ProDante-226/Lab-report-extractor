# -*- coding: utf-8 -*-
"""ضبط الجودة الداخلي: Westgard و Levey-Jennings والمخالفات (ISO 15189 - البند 7.3.7)."""
import csv, os, sqlite3, statistics as st
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog
from datetime import datetime
from lab_names import build_candidate_names
from lab_values import canon
import customtkinter as ctk

RULES = ("1-2s", "1-3s", "2-2s", "R-4s", "4-1s", "10x")

def evaluate(run, history, enabled=RULES):
    """run={level: z}؛ history=[(level, z)] الأقدم أولًا. يعيد (الحالة، القواعد المخالفة)."""
    hits = set()
    everything = [z for _, z in history] + list(run.values())
    for level, z in run.items():
        own = [v for l, v in history if l == level] + [z]
        if abs(z) > 3: hits.add("1-3s")
        if abs(z) > 2: hits.add("1-2s")
        for series in (own, everything):
            for name, n, limit in (("2-2s", 2, 2), ("4-1s", 4, 1), ("10x", 10, 0)):
                last = series[-n:]
                if len(last) == n and (all(v > limit for v in last) or all(v < -limit for v in last)):
                    hits.add(name)
    zs = list(run.values())
    if len(zs) > 1 and max(zs) > 2 and min(zs) < -2: hits.add("R-4s")
    hits &= set(enabled) | {"1-2s"}
    status = "مرفوض" if hits - {"1-2s"} else "تحذير" if hits else "مقبول"
    return status, sorted(hits)

SCHEMA = """
CREATE TABLE IF NOT EXISTS tests(id INTEGER PRIMARY KEY, device TEXT, name TEXT, unit TEXT, tea REAL, rules TEXT, UNIQUE(device,name));
CREATE TABLE IF NOT EXISTS lots(id INTEGER PRIMARY KEY, test_id INT, level TEXT, lot TEXT, expiry TEXT, mean REAL, sd REAL, target REAL, active INT DEFAULT 1);
CREATE TABLE IF NOT EXISTS runs(id INTEGER PRIMARY KEY, test_id INT, at TEXT, user TEXT, status TEXT, rules TEXT, cancelled TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS results(id INTEGER PRIMARY KEY, run_id INT, lot_id INT, value REAL, z REAL);
CREATE TABLE IF NOT EXISTS violations(run_id INTEGER PRIMARY KEY, cause TEXT, action TEXT, rerun TEXT, impact TEXT, closed_by TEXT, closed_at TEXT);
CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, at TEXT, user TEXT, action TEXT);
"""

def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def ui_font():
    """Tahoma يدعم العربية؛ خط CTk الافتراضي لا يدعمها فيقلب ويندوز ترتيب الكلمات."""
    return ctk.CTkFont(family="Tahoma", size=13)

class QCPage:
    def __init__(self, parent, db_path, get_user, T, shape=str):
        self.shape = shape
        self.T, self.get_user = T, get_user
        self.db = sqlite3.connect(db_path, timeout=30)
        self.db.executescript(SCHEMA)
        self.tabs = ctk.CTkTabview(parent, anchor="ne")
        parent.grid_columnconfigure(0, weight=1); parent.grid_rowconfigure(0, weight=1)
        self.tabs.grid(row=0, column=0, sticky="nsew")
        names = ["الإدخال اليومي", "المخطط", "المخالفات", "التحاليل واللوطات", "القراءات القديمة"]
        daily, chart, viol, setup, self.legacy = [self.tabs.add(T(n)) for n in names]
        self._build_daily(daily); self._build_chart(chart)
        self._build_violations(viol); self._build_setup(setup)
        import qc_extra
        self.extra = qc_extra.Extras(self)
        for name in self.tabs._name_list[:]:  # أول تبويب في أقصى اليمين
            self.tabs.move(0, name)
        self.tabs.set(T(names[0]))
        self.tabs._segmented_button.configure(font=ui_font())
        self.refresh()

    # ---------- أدوات ----------
    def q(self, sql, *args):
        return self.db.execute(sql, args).fetchall()

    def user(self, admin=False):
        u = self.get_user() or {}
        if not u or (admin and u.get("role") != "admin"):
            self.msg("هذه العملية تحتاج دخول المدير." if admin else "سجّل الدخول أولًا.")
            return None
        return u.get("username")

    def msg(self, text):
        messagebox.showinfo(self.T("الجودة"), self.T(text))

    def log(self, user, action):
        self.db.execute("INSERT INTO audit(at,user,action) VALUES(?,?,?)", (now(), user, action))

    def ask(self, text):
        return (simpledialog.askstring(self.T("الجودة"), self.T(text)) or "").strip()

    def combo(self, parent, command):
        box = ctk.CTkComboBox(parent, font=ui_font(), dropdown_font=ui_font(), width=260, state="readonly", values=[], command=lambda _: command())
        box.pack(padx=6, pady=4)
        return box

    def entry(self, parent, label):
        row = ctk.CTkFrame(parent, fg_color="transparent"); row.pack(pady=2)
        e = ctk.CTkEntry(row, font=ui_font(), width=180, justify="right"); e.pack(side="left", padx=6)
        ctk.CTkLabel(row, font=ui_font(), text=self.T(label), width=170, anchor="e").pack(side="left")
        return e

    def button(self, parent, text, command):
        ctk.CTkButton(parent, font=ui_font(), text=self.T(text), command=command).pack(pady=4)

    def table(self, parent, cols):
        tree = ttk.Treeview(parent, columns=cols, show="headings", height=8)
        for c in cols:
            tree.heading(c, text=self.T(c)); tree.column(c, width=110, anchor="e")
        tree["displaycolumns"] = list(reversed(cols))  # العمود الأول جهة اليمين
        tree.pack(fill="both", expand=True, padx=6, pady=6)
        return tree

    def test_id(self, box):
        return self.tests.get(box.get())

    def lots(self, test_id):
        return self.q("SELECT id,level,lot,expiry,mean,sd,target FROM lots WHERE test_id=? AND active=1 ORDER BY level", test_id)

    def refresh(self):
        self.tests = {f"{d} | {n}": i for i, d, n in self.q("SELECT id,device,name FROM tests ORDER BY device,name")}
        for box in (self.d_test, self.c_test, self.s_test):
            box.configure(values=list(self.tests))
        self.show_daily(); self.draw(); self.show_violations(); self.show_lots(); self.extra.refresh()

    # ---------- الإدخال اليومي ----------
    def _build_daily(self, p):
        self.d_test = self.combo(p, self.show_daily)
        self.d_form = ctk.CTkFrame(p, fg_color="transparent"); self.d_form.pack()
        self.button(p, "تقييم وحفظ التشغيلة", self.save_run)
        self.button(p, "استيراد CSV (at,level,value)", self.import_csv)
        self.button(p, "إلغاء تشغيلة محددة (مع السبب)", self.cancel_run)
        self.d_tree = self.table(p, ("رقم", "الوقت", "المستخدم", "القيم", "الحالة", "القواعد"))

    def show_daily(self):
        for w in self.d_form.winfo_children(): w.destroy()
        self.inputs = []
        tid = self.test_id(self.d_test)
        for lot in self.lots(tid):
            self.inputs.append((lot, self.entry(self.d_form, f"مستوى {lot[1]} - لوط {lot[2]}")))
        self.d_tree.delete(*self.d_tree.get_children())
        for rid, at, user, status, rules, cancelled in self.q(
                "SELECT id,at,user,status,rules,cancelled FROM runs WHERE test_id=? ORDER BY id DESC LIMIT 100", tid):
            values = " / ".join(f"{v:g}" for (v,) in self.q("SELECT value FROM results WHERE run_id=?", rid))
            state = "ملغاة: " + cancelled if cancelled else status
            self.d_tree.insert("", "end", values=(rid, at, user, values, self.T(state), rules))

    def save_run(self):
        user, tid = self.user(), self.test_id(self.d_test)
        if not user or not tid: return
        try:
            data = [(lot, float(e.get().replace(",", "."))) for lot, e in self.inputs if e.get().strip()]
        except ValueError:
            return self.msg("القيم يجب أن تكون أرقامًا.")
        if not data: return self.msg("أدخل قيمة واحدة على الأقل.")
        today = now()[:10]
        if any(lot[3] < today for lot, _ in data): return self.msg("لوط الكنترول منتهي الصلاحية.")
        rid, status, hits = self.record(tid, data, user, now())
        self.refresh()
        self.msg(f"{status} {' '.join(hits)}" + (" - لا تُصدر نتائج المرضى قبل معالجة المخالفة." if status == "مرفوض" else ""))

    def record(self, tid, data, user, at):
        zs = {lot[1]: (v - lot[4]) / lot[5] for lot, v in data}
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            history = self.q("SELECT l.level,r.z FROM results r JOIN runs u ON u.id=r.run_id JOIN lots l ON l.id=r.lot_id "
                             "WHERE u.test_id=? AND u.cancelled='' AND u.status!='مرفوض' ORDER BY u.id,l.level", tid)
            enabled = self.q("SELECT rules FROM tests WHERE id=?", tid)[0][0].split(",")
            status, hits = evaluate(zs, history, enabled)
            rid = self.db.execute("INSERT INTO runs(test_id,at,user,status,rules) VALUES(?,?,?,?,?)",
                                  (tid, at, user, status, " ".join(hits))).lastrowid
            for lot, v in data:
                self.db.execute("INSERT INTO results(run_id,lot_id,value,z) VALUES(?,?,?,?)", (rid, lot[0], v, zs[lot[1]]))
            if status == "مرفوض":
                self.db.execute("INSERT INTO violations(run_id) VALUES(?)", (rid,))
            self.log(user, f"تشغيلة {rid}: {status}")
        return rid, status, hits

    def import_csv(self):
        user, tid = self.user(), self.test_id(self.d_test)
        if not user or not tid: return self.msg("اختر التحليل أولًا.")
        path = filedialog.askopenfilename(filetypes=[("CSV", "*.csv")])
        if not path: return
        lots, runs = {l[1]: l for l in self.lots(tid)}, {}
        try:
            with open(path, encoding="utf-8-sig", newline="") as f:
                for row in csv.DictReader(f):
                    at = datetime.strptime(row["at"].strip(), "%Y-%m-%d %H:%M").strftime("%Y-%m-%d %H:%M:%S")
                    lot = lots[row["level"].strip()]
                    if lot[3] < at[:10] or at in runs and lot[1] in runs[at]: raise ValueError("لوط منتهي أو صف مكرر")
                    runs.setdefault(at, {})[lot[1]] = (lot, float(row["value"]))
            last = self.q("SELECT max(at) FROM runs WHERE test_id=? AND cancelled=''", tid)[0][0] or ""
            if runs and min(runs) <= last: raise ValueError("الملف يحتوي تشغيلات أقدم من المسجلة أو مكررة")
        except (KeyError, ValueError, OSError) as exc:
            return self.msg(f"لم يُستورد شيء. راجع الملف: {exc}")
        statuses = [self.record(tid, list(runs[at].values()), user, at)[1] for at in sorted(runs)]
        self.refresh()
        self.msg(f"استورد {len(statuses)} تشغيلة، منها {statuses.count('مرفوض')} مرفوضة.")

    def cancel_run(self):
        user, sel = self.user(admin=True), self.d_tree.selection()
        if not user or not sel: return
        rid = self.d_tree.item(sel[0])["values"][0]
        reason = self.ask("سبب الإلغاء:")
        if not reason: return
        with self.db:
            self.db.execute("UPDATE runs SET cancelled=? WHERE id=?", (reason, rid))
            self.log(user, f"إلغاء تشغيلة {rid}: {reason}")
        self.refresh()

    # ---------- المخطط ----------
    def _build_chart(self, p):
        self.c_test = self.combo(p, self.draw)
        self.button(p, "تقرير الشهر الحالي PDF", self.report)
        self.stats = ctk.CTkLabel(p, font=ui_font(), text=""); self.stats.pack()
        self.canvas = tk.Canvas(p, bg="white", height=420, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda e: self.draw())

    def draw(self):
        c, tid = self.canvas, self.test_id(self.c_test)
        c.delete("all"); lines = []
        lots = self.lots(tid)
        if not lots: return self.stats.configure(text="")
        width, height = max(c.winfo_width(), 700), max(c.winfo_height(), 300)
        band = height / len(lots)
        tea = self.q("SELECT tea FROM tests WHERE id=?", tid)[0][0]
        for i, (lid, level, lot, _, mean, sd, target) in enumerate(lots):
            mid, unit = band * (i + .5), band / 9
            for k in range(-3, 4):
                y = mid - k * unit
                c.create_line(60, y, width - 10, y, fill=("#2e7d32", "#999", "#ef6c00", "#c62828")[abs(k)], dash=() if not k else (4, 3))
                c.create_text(30, y, text=f"{mean + k * sd:g}", font=("Arial", 8))
            rows = self.q("SELECT r.value,r.z,u.status,u.at FROM results r JOIN runs u ON u.id=r.run_id "
                          "WHERE r.lot_id=? AND u.cancelled='' ORDER BY u.id", lid)
            shown = rows[-40:]
            step, prev = (width - 90) / max(len(shown), 1), None
            for n, (_, z, status, at) in enumerate(shown):
                x, y = 70 + n * step, mid - max(-4, min(4, z)) * unit
                if prev: c.create_line(*prev, x, y, fill="#555")
                color = {"مرفوض": "#c62828", "تحذير": "#ef6c00"}.get(status, "#1565c0")
                c.create_oval(x - 4, y - 4, x + 4, y + 4, fill=color, outline="")
                prev = (x, y)
            c.create_text(width - 80, mid - 4 * unit, text=f"Level {level} | Lot {lot}")
            month = [v for v, _, s, at in rows if at[:7] == now()[:7] and s != "مرفوض"]
            if len(month) > 1:
                m = st.mean(month); cv = st.stdev(month) / m * 100 if m else 0
                text = f"L{level}: n={len(month)} Mean={m:.2f} CV={cv:.2f}%"
                if target:
                    bias = (m - target) / target * 100
                    text += f" Bias={bias:.2f}% TE={abs(bias) + 1.65 * cv:.2f}%"
                    if tea and cv: text += f" Sigma={(tea - abs(bias)) / cv:.2f}"
                lines.append(text)
        self.stats.configure(text="\n".join(lines))

    def report(self):
        path = filedialog.asksaveasfilename(defaultextension=".pdf", initialfile=f"QC-{now()[:7]}.pdf")
        if not path: return
        try:
            write_report(self.db, path, now()[:7], self.shape)
        except Exception as exc:
            return self.msg(f"تعذر إنشاء التقرير: {exc}")
        self.msg("تم حفظ التقرير.")

    # ---------- المخالفات ----------
    def _build_violations(self, p):
        self.v_tree = self.table(p, ("رقم", "التحليل", "الوقت", "القواعد", "السبب", "الإجراء", "اعتمدها"))
        self.button(p, "معالجة وإغلاق المخالفة المحددة", self.close_violation)

    def show_violations(self):
        self.v_tree.delete(*self.v_tree.get_children())
        for row in self.q("SELECT u.id,t.name,u.at,u.rules,v.cause,v.action,v.closed_by FROM violations v JOIN runs u ON u.id=v.run_id "
                          "JOIN tests t ON t.id=u.test_id ORDER BY v.closed_at IS NOT NULL, u.id DESC"):
            self.v_tree.insert("", "end", values=[self.T(str(x)) if x else "مفتوحة" for x in row])

    def close_violation(self):
        user, sel = self.user(admin=True), self.v_tree.selection()
        if not user or not sel: return
        rid = self.v_tree.item(sel[0])["values"][0]
        if self.q("SELECT closed_at FROM violations WHERE run_id=?", rid)[0][0]:
            return self.msg("المخالفة مغلقة بالفعل.")
        answers = []
        for question in ("السبب الجذري (بعد فحص الكنترول والكاشف والمعايرة والجهاز):", "الإجراء التصحيحي:",
                         "نتيجة إعادة التشغيل:", "تأثير المشكلة على نتائج المرضى منذ آخر كنترول مقبول:"):
            answers.append(self.ask(question))
            if not answers[-1]: return
        with self.db:
            self.db.execute("UPDATE violations SET cause=?,action=?,rerun=?,impact=?,closed_by=?,closed_at=? WHERE run_id=?",
                            (*answers, user, now(), rid))
            self.log(user, f"إغلاق مخالفة {rid}")
        self.show_violations()

    # ---------- التحاليل واللوطات ----------
    def _build_setup(self, p):
        p = ctk.CTkScrollableFrame(p); p.pack(fill="both", expand=True)
        self.f_test = [self.entry(p, x) for x in ("الجهاز", "اسم التحليل", "الوحدة", "TEa %")]
        checks = ctk.CTkFrame(p, fg_color="transparent"); checks.pack()
        self.rule_vars = {r: tk.BooleanVar(value=True) for r in RULES[1:]}
        for r, var in self.rule_vars.items():
            ctk.CTkCheckBox(checks, font=ui_font(), text=r, variable=var, width=70).pack(side="right")
        self.button(p, "حفظ التحليل", self.add_test)
        self.s_test = self.combo(p, self.show_lots)
        self.f_lot = [self.entry(p, x) for x in ("المستوى", "رقم اللوط", "الانتهاء YYYY-MM-DD", "Mean", "SD", "القيمة المستهدفة (اختياري)")]
        self.button(p, "إضافة لوط", self.add_lot)
        self.l_tree = self.table(p, ("رقم", "المستوى", "اللوط", "الانتهاء", "Mean", "SD", "المستهدف"))
        self.button(p, "اعتماد Mean/SD من بيانات المعمل للوط المحدد", self.adopt)

    def add_test(self):
        user = self.user(admin=True)
        if not user: return
        device, name, unit, tea = [e.get().strip() for e in self.f_test]
        try:
            with self.db:
                self.db.execute("INSERT INTO tests(device,name,unit,tea,rules) VALUES(?,?,?,?,?)",
                                (device or "-", name or None, unit, float(tea or 0),
                                 ",".join(r for r, v in self.rule_vars.items() if v.get())))
                if not name: raise ValueError
                self.log(user, f"إضافة تحليل {device} {name}")
        except (ValueError, sqlite3.IntegrityError):
            return self.msg("تأكد من الاسم وقيمة TEa، وأن التحليل غير مكرر.")
        self.refresh()

    def add_lot(self):
        user, tid = self.user(admin=True), self.test_id(self.s_test)
        if not user or not tid: return
        level, lot, expiry, mean, sd, target = [e.get().strip() for e in self.f_lot]
        try:
            expiry = datetime.strptime(expiry, "%Y-%m-%d").strftime("%Y-%m-%d")
            mean, sd, target = float(mean), float(sd), float(target) if target else None
            if not level or not lot or sd <= 0: raise ValueError
        except ValueError:
            return self.msg("راجع المستوى واللوط والتاريخ و Mean و SD.")
        with self.db:
            self.db.execute("UPDATE lots SET active=0 WHERE test_id=? AND level=?", (tid, level))
            self.db.execute("INSERT INTO lots(test_id,level,lot,expiry,mean,sd,target) VALUES(?,?,?,?,?,?,?)",
                            (tid, level, lot, expiry, mean, sd, target))
            self.log(user, f"لوط {lot} مستوى {level} تحليل {tid}")
        self.refresh()

    def show_lots(self):
        self.l_tree.delete(*self.l_tree.get_children())
        soon = []
        for row in self.lots(self.test_id(self.s_test)):
            self.l_tree.insert("", "end", values=row)
            if (datetime.strptime(row[3], "%Y-%m-%d") - datetime.now()).days < 30: soon.append(row[2])
        if soon: self.msg("لوطات تنتهي خلال 30 يومًا أو انتهت: " + ", ".join(soon))

    def adopt(self):
        user, sel = self.user(admin=True), self.l_tree.selection()
        if not user or not sel: return
        lid = self.l_tree.item(sel[0])["values"][0]
        rows = self.q("SELECT r.value,substr(u.at,1,10) FROM results r JOIN runs u ON u.id=r.run_id "
                      "WHERE r.lot_id=? AND u.cancelled='' AND u.status!='مرفوض'", lid)
        values = [v for v, _ in rows]
        if len({d for _, d in rows}) < 20: return self.msg("المطلوب 20 قيمة على الأقل في 20 يومًا.")
        mean, sd = st.mean(values), st.stdev(values)
        if sd <= 0 or not messagebox.askyesno("QC", f"Mean={mean:.3f}  SD={sd:.3f}"): return
        with self.db:
            old = self.q("SELECT mean,sd FROM lots WHERE id=?", lid)[0]
            self.db.execute("UPDATE lots SET mean=?,sd=? WHERE id=?", (mean, sd, lid))
            self.log(user, f"اعتماد لوط {lid}: {old} -> ({mean:.3f}, {sd:.3f})")
        self.refresh()

def qc_path(db_path):
    return os.path.join(os.path.dirname(os.path.abspath(db_path)), "qc.db")

def backup(db_path, folder):
    """نسخة يومية من qc.db (تُحدَّث مع كل نسخ ساعي)."""
    if not os.path.exists(qc_path(db_path)): return
    os.makedirs(folder, exist_ok=True)
    src = sqlite3.connect(qc_path(db_path), timeout=30)
    dst = sqlite3.connect(os.path.join(folder, f"qc-{now()[:10]}.db"))
    try:
        src.backup(dst)
    finally:
        dst.close(); src.close()

def write_report(db, path, month, shape):
    from reportlab.pdfgen import canvas
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    font = os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts", "arial.ttf")
    pdfmetrics.registerFont(TTFont("QCArial", font))
    pdf, y = canvas.Canvas(path, pagesize=A4), 800
    def line(text, size=10):
        nonlocal y
        if y < 60:
            pdf.showPage(); y = 800
        pdf.setFont("QCArial", size)
        pdf.drawRightString(560, y, shape(text)); y -= size + 8
    line(f"تقرير ضبط الجودة الشهري {month}", 16)
    like = month + "%"
    rows = db.execute("SELECT t.name,l.level,l.lot,r.value FROM results r JOIN runs u ON u.id=r.run_id "
        "JOIN lots l ON l.id=r.lot_id JOIN tests t ON t.id=u.test_id WHERE u.at LIKE ? AND u.cancelled='' "
        "AND u.status!='مرفوض' ORDER BY t.name,l.level", (like,)).fetchall()
    groups = {}
    for name, level, lot, value in rows:
        groups.setdefault((name, level, lot), []).append(value)
    for (name, level, lot), v in groups.items():
        line(f"{name} - مستوى {level} - لوط {lot}")
        sd = st.stdev(v) if len(v) > 1 else 0
        mean = st.mean(v)
        line(f"n={len(v)}  Mean={mean:.2f}  SD={sd:.2f}  CV={sd / mean * 100 if mean else 0:.2f}%")
    line("المخالفات", 13)
    for row in db.execute("SELECT u.id,t.name,u.rules,v.cause,v.action,v.closed_by FROM violations v JOIN runs u "
            "ON u.id=v.run_id JOIN tests t ON t.id=u.test_id WHERE u.at LIKE ? AND u.cancelled=''", (like,)):
        line(f"{row[0]} | {row[1]} | {row[2]} | " + ("مغلقة" if row[5] else "مفتوحة"))
        if row[5]: line(f"السبب: {row[3]} - الإجراء: {row[4]}")
    y -= 30
    line("توقيع مسؤول الجودة: ....................")
    line("توقيع مدير المعمل: ....................")
    pdf.save()

ACTIVE_DB = ""
SHAPE = str

def warn_open_violations(test_names):
    """تحذير فقط عند وجود مخالفة كنترول مفتوحة؛ لا يوقف التقرير أبدًا."""
    try:
        if not ACTIVE_DB or not os.path.exists(ACTIVE_DB): return
        db = sqlite3.connect(ACTIVE_DB, timeout=30)
        try:
            blocked = [n for (n,) in db.execute("SELECT DISTINCT t.name FROM violations v JOIN runs u ON u.id=v.run_id "
                       "JOIN tests t ON t.id=u.test_id WHERE v.closed_at IS NULL AND u.cancelled=''")]
        finally:
            db.close()
        wanted = {canon(c) for name in test_names for c in build_candidate_names(str(name))}
        hit = [n for n in blocked if canon(n) in wanted]
        if hit:
            messagebox.showwarning(SHAPE("تحذير الجودة"), SHAPE("توجد مخالفة كنترول مفتوحة في: " + ", ".join(hit)))
    except Exception as exc:
        print("QC warning check failed:", exc)

def mirror_legacy(page):
    """قلب صفحة القراءات القديمة لتصبح من اليمين إلى اليسار."""
    for frame in page.winfo_children():
        cells = [w for w in frame.winfo_children() if w.winfo_manager() == "grid" and not isinstance(w, (ttk.Treeview, ttk.Scrollbar))]
        last = max((int(w.grid_info()["column"]) for w in cells), default=0)
        for w, col in [(w, int(w.grid_info()["column"])) for w in cells]:
            if last:
                w.grid_configure(column=last - col)
        for w in frame.winfo_children():
            if isinstance(w, ctk.CTkLabel):
                w.configure(anchor="e")
                if w.winfo_manager() == "grid": w.grid_configure(sticky="e")
            elif isinstance(w, ctk.CTkEntry):
                w.configure(justify="right")
            elif isinstance(w, ttk.Treeview):
                w["displaycolumns"] = list(reversed(w["columns"]))
                for c in w["columns"]:
                    w.heading(c, anchor="e"); w.column(c, anchor="e")

def attach(app, T, shape):
    global ACTIVE_DB, SHAPE
    SHAPE = T
    """تركيب الصفحة داخل app.quality_tab مع إبقاء القراءات القديمة."""
    path = ACTIVE_DB = qc_path(app.db.db_path)
    original = app.quality_tab
    app.qc_page = QCPage(original, path, lambda: app.current_user, T, shape)
    app.quality_tab = app.qc_page.legacy
    try:
        app._build_quality_tab()
    finally:
        app.quality_tab = original
    mirror_legacy(app.qc_page.legacy)
