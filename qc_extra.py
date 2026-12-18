# -*- coding: utf-8 -*-
"""لوحة المتابعة و EQA والتحقق وعدم اليقين والمعايرة والصيانة، مع بيانات تجريبية."""
import json, math, os, random, statistics as st, tempfile
from datetime import datetime, timedelta
import customtkinter as ctk
import qc_module as Q

def day(offset=0):
    return (datetime.now() + timedelta(days=offset)).strftime("%Y-%m-%d")

def eqa(db, d):
    lab, mean, sd, limit = (float(d[i]) for i in (4, 5, 6, 7))
    sdi, bias = (lab - mean) / sd, (lab - mean) / mean * 100
    return f"SDI={sdi:.2f} Bias={bias:.2f}%", abs(sdi) <= 2 and abs(bias) <= limit, ""

def verify(db, d):
    values = [float(x) for x in d[1].replace("،", ",").split(",") if x.strip()]
    if len(values) < 20: raise ValueError("المطلوب 20 قيمة على الأقل")
    target, max_cv, max_bias = map(float, d[2:5])
    mean = st.mean(values); cv = st.stdev(values) / mean * 100; bias = (mean - target) / target * 100
    return f"n={len(values)} CV={cv:.2f}% Bias={bias:.2f}%", cv <= max_cv and abs(bias) <= max_bias, ""

def uncertainty(db, d):
    values = [v for (v,) in db.execute(
        "SELECT r.value FROM results r JOIN runs u ON u.id=r.run_id JOIN lots l ON l.id=r.lot_id JOIN tests t ON t.id=u.test_id "
        "WHERE t.name=? AND l.level=? AND u.cancelled='' AND u.status!='مرفوض'", (d[0], d[1]))]
    if len(values) < 20: raise ValueError("المطلوب 20 قيمة مقبولة على الأقل لهذا التحليل والمستوى")
    cv = st.stdev(values) / st.mean(values) * 100
    return f"n={len(values)} u(Rw)={cv:.2f}% U(k=2)={2 * math.hypot(cv, float(d[2])):.2f}%", True, ""

def schedule(db, d):
    due = datetime.strptime(d[2], "%Y-%m-%d") + timedelta(days=int(d[3]))
    return "الموعد القادم " + due.strftime("%Y-%m-%d"), True, due.strftime("%Y-%m-%d")

FORMS = {
    "EQA": (("التحليل", "مقدم الخدمة", "الدورة", "العينة", "نتيجة المعمل", "متوسط المجموعة", "SD المجموعة", "حد Bias %"), eqa),
    "التحقق": (("التحليل", "20 قيمة مفصولة بفواصل", "القيمة المستهدفة", "أقصى CV %", "أقصى Bias %"), verify),
    "عدم اليقين": (("التحليل", "المستوى", "u المعاير %"), uncertainty),
    "المعايرة والصيانة": (("الجهاز", "المهمة", "تاريخ التنفيذ YYYY-MM-DD", "تتكرر كل (يوم)"), schedule),
}

def add_record(page, kind, data, user):
    result, ok, due = FORMS[kind][1](page.db, data)
    with page.db:
        page.db.execute("INSERT INTO records(kind,data,result,ok,due,at,user) VALUES(?,?,?,?,?,?,?)",
                        (kind, json.dumps(data, ensure_ascii=False), result, int(ok), due, Q.now(), user))
        page.log(user, f"سجل {kind}: {result}")

class Extras:
    def __init__(self, page):
        self.page = page
        page.db.execute("CREATE TABLE IF NOT EXISTS records(id INTEGER PRIMARY KEY, kind TEXT, data TEXT, result TEXT, "
                        "ok INT, due TEXT, at TEXT, user TEXT, action TEXT DEFAULT '')")
        T = page.T
        board = page.tabs.add(T("المتابعة"))
        page.button(board, "تحديث", self.refresh)
        page.button(board, "فتح نسخة تجريبية بأمثلة", self.demo)
        self.board = page.table(board, ("البند", "التفاصيل"))
        self.board.column(self.board["columns"][1], width=520)
        self.trees = {}
        for kind, (labels, _) in FORMS.items():
            box = ctk.CTkScrollableFrame(page.tabs.add(T(kind))); box.pack(fill="both", expand=True)
            entries = [page.entry(box, x) for x in labels]
            page.button(box, "حساب وحفظ", lambda k=kind, e=entries: self.save(k, e))
            tree = self.trees[kind] = page.table(box, ("رقم", "البيانات", "النتيجة", "الحالة", "الإجراء"))
            tree.column(tree["columns"][1], width=300); tree.column(tree["columns"][2], width=240)
            page.button(box, "تسجيل إجراء تصحيحي للسجل الفاشل المحدد", lambda k=kind: self.act(k))

    def save(self, kind, entries):
        user = self.page.user()
        if not user: return
        try:
            add_record(self.page, kind, [e.get().strip() for e in entries], user)
        except (ValueError, ZeroDivisionError, OverflowError) as exc:
            return self.page.msg(f"راجع البيانات: {exc}")
        self.refresh()

    def act(self, kind):
        user, sel = self.page.user(admin=True), self.trees[kind].selection()
        if not user or not sel: return
        rid = self.trees[kind].item(sel[0])["values"][0]
        text = self.page.ask("السبب والإجراء التصحيحي:")
        if not text: return
        with self.page.db:
            self.page.db.execute("UPDATE records SET action=? WHERE id=? AND ok=0 AND action=''", (f"{text} ({user})", rid))
            self.page.log(user, f"إجراء للسجل {rid}")
        self.refresh()

    def refresh(self):
        p, T = self.page, self.page.T
        for kind, tree in self.trees.items():
            tree.delete(*tree.get_children())
            for rid, data, result, ok, action in p.q("SELECT id,data,result,ok,action FROM records WHERE kind=? ORDER BY id DESC", kind):
                tree.insert("", "end", values=(rid, T(" | ".join(json.loads(data))), T(result), T("مقبول" if ok else "فشل"), T(action)))
        self.board.delete(*self.board.get_children())
        def add(item, text):
            self.board.insert("", "end", values=(T(item), T(text)))
        for name, status in p.q("SELECT t.device||' '||t.name, COALESCE((SELECT status FROM runs WHERE test_id=t.id AND cancelled='' "
                                "AND substr(at,1,10)=? ORDER BY id DESC LIMIT 1),'لم يُشغّل') FROM tests t", day()):
            add("كنترول اليوم", f"{name}: {status}")
        for rid, name in p.q("SELECT u.id,t.name FROM violations v JOIN runs u ON u.id=v.run_id JOIN tests t ON t.id=u.test_id "
                             "WHERE v.closed_at IS NULL AND u.cancelled=''"):
            add("مخالفة مفتوحة", f"تشغيلة {rid} - {name}")
        for lot, expiry in p.q("SELECT lot,expiry FROM lots WHERE active=1 AND expiry<=?", day(30)):
            add("لوط قرب الانتهاء", f"{lot} - {expiry}")
        latest = {}
        for data, due in p.q("SELECT data,due FROM records WHERE kind='المعايرة والصيانة' ORDER BY json_extract(data,'$[2]')"):
            latest[tuple(json.loads(data)[:2])] = due
        for (device, task), due in latest.items():
            if due <= day(7): add("متأخرة" if due < day() else "مستحقة قريبًا", f"{device} - {task} - {due}")
        for rid, result in p.q("SELECT id,result FROM records WHERE ok=0 AND action=''"):
            add("فشل بدون إجراء", f"سجل {rid}: {result}")

    def demo(self):
        top = ctk.CTkToplevel(); top.geometry("1100x700"); top.title(self.page.T("نسخة تجريبية - ليست بيانات حقيقية"))
        path = os.path.join(tempfile.mkdtemp(), "qc_demo.db")
        top.page = Q.QCPage(top, path, lambda: {"username": "تجريبي", "role": "admin"}, self.page.T, self.page.shape)
        seed(top.page)

def seed(page):
    """مثال كامل: 25 يومًا، ثم تحذير، ثم مخالفة مغلقة، ثم مخالفة مفتوحة اليوم."""
    user, rnd = "تجريبي", random.Random(7)
    with page.db:
        tid = page.db.execute("INSERT INTO tests(device,name,unit,tea,rules) VALUES('Chem-1','Glucose','mg/dL',10,?)",
                              (",".join(Q.RULES[1:]),)).lastrowid
        lots = {level: (page.db.execute("INSERT INTO lots(test_id,level,lot,expiry,mean,sd,target) VALUES(?,?,?,?,?,?,?)",
                (tid, level, f"DEMO-{level}", day(20 if level == "2" else 200), mean, sd, mean)).lastrowid, mean, sd)
                for level, mean, sd in (("1", 100, 2), ("2", 250, 5))}
    for offset in range(-27, 1):
        z = {"1": rnd.uniform(-.9, .9), "2": rnd.uniform(-.9, .9)}
        if offset == -2: z["1"] = 2.4
        if offset == -1: z["2"] = 3.4
        if offset == 0: z = {"1": 2.3, "2": 2.5}
        data = [(page.lots(tid)[i], round(lots[k][1] + z[k] * lots[k][2], 1)) for i, k in enumerate(("1", "2"))]
        rid, status, _ = page.record(tid, data, user, day(offset) + " 08:00:00")
        if offset == -1:
            with page.db:
                page.db.execute("UPDATE violations SET cause='كاشف قارب على الانتهاء',action='تغيير الكاشف ومعايرة',"
                                "rerun='مقبول',impact='أعيدت عينات اليوم',closed_by=?,closed_at=? WHERE run_id=?", (user, Q.now(), rid))
    for data in (["Glucose", "PT-Demo", "1", "A", "102", "100", "3", "8"], ["Glucose", "PT-Demo", "2", "B", "115", "100", "4", "8"]):
        add_record(page, "EQA", data, user)
    add_record(page, "التحقق", ["Glucose", ",".join(str(100 + i % 5 - 2) for i in range(20)), "100", "3", "4"], user)
    add_record(page, "عدم اليقين", ["Glucose", "1", "1.5"], user)
    add_record(page, "المعايرة والصيانة", ["Chem-1", "معايرة", day(-40), "30"], user)
    add_record(page, "المعايرة والصيانة", ["Chem-1", "صيانة أسبوعية", day(-2), "7"], user)
    page.refresh()
    page.s_test.set("Chem-1 | Glucose"); page.d_test.set("Chem-1 | Glucose"); page.c_test.set("Chem-1 | Glucose")
    page.show_daily(); page.draw(); page.show_lots()
