# -*- coding: utf-8 -*-
"""نافذة طباعة أكواد الوحدات (Tkinter عادي — سريعة وبدون معاينة للباركود).

تُفتح من صفحة التسجيل، وتُملأ تلقائيًا ببيانات المريض ووحدات طلبه.
كل وحدة لها كود (رقم معمل) مستقل، ويُعاد طباعة نفس الكود عند إعادة الطباعة.
الملصق يُرسم عند الطباعة فقط، فالنافذة تفتح فورًا دون تأخير.
"""

import os
import tkinter as tk
from tkinter import ttk

import lab_barcode as BC

VIRTUAL_PRINTER_HINTS = ("pdf", "onenote", "anydesk", "xps", "fax")

FONT = ("Arial", 12)
FONT_BOLD = ("Arial", 13, "bold")
FONT_TITLE = ("Arial", 14, "bold")
FONT_CODE = ("Consolas", 15, "bold")


def _is_virtual_printer(name: str) -> bool:
    key = str(name or "").casefold()
    return any(hint in key for hint in VIRTUAL_PRINTER_HINTS)


class BarcodeLabelWindow(tk.Toplevel):
    """طباعة ملصقات الباركود: كود مستقل لكل وحدة/مجموعة في الطلب."""

    def __init__(
        self,
        master,
        *,
        patient: dict,
        groups: list,
        codes: dict = None,
        printed_gids=None,
        on_codes_changed=None,
        code_allocator=None,
        on_label_printed=None,
        on_status=None,
        on_close=None,
        tr=None,
    ):
        super().__init__(master)
        self.tr = tr or (lambda text: text)
        self.patient = dict(patient or {})
        self.groups = [dict(g) for g in (groups or [])]
        self.codes = dict(codes or {})
        self._printed_gids = set(printed_gids or [])
        self.on_codes_changed = on_codes_changed
        self.code_allocator = code_allocator
        self.on_label_printed = on_label_printed
        self.on_status = on_status
        self.on_close_cb = on_close

        self.last_generated_code = ""
        self._patient_payload_cache = ""
        self.label_mm = BC.label_size()
        self.printers = BC.printer_names()
        self.printer_name = self._initial_printer()
        # لا نسأل الطابعة عن دقتها هنا (قد يستغرق ثوانٍ طويلة في الطابعات الشبكية)
        self.dpi = BC.saved_printer_dpi(self.printer_name) or BC.DEFAULT_DPI
        self._dpi_ready_for = ""

        self.title(self.tr("طباعة كود التحاليل"))
        self.minsize(720, 520)
        try:
            self.iconbitmap(os.path.join(BC.app_dir(), "icon.ico"))
        except Exception:
            pass

        self._build_ui()
        self._load_patient_fields()
        self._refresh_units_combo()
        self._center_over_master(master)

        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.bind("<Escape>", lambda _e: self._on_close())
        self.bind("<F5>", lambda _e: self.print_current())

    # ---------- بيانات أولية ----------
    def _initial_printer(self) -> str:
        if not self.printers:
            return ""
        try:
            saved = str(BC.load_settings().get("printer") or "").strip()
        except Exception:
            saved = ""
        if saved in self.printers and not _is_virtual_printer(saved):
            return saved
        for name in self.printers:
            if not _is_virtual_printer(name):
                return name
        if saved in self.printers:
            return saved
        try:
            default = BC.default_printer()
        except Exception:
            default = ""
        return default if default in self.printers else self.printers[0]

    def _center_over_master(self, master):
        width, height = 880, 610
        try:
            self.update_idletasks()
            px, py = master.winfo_rootx(), master.winfo_rooty()
            pw, ph = master.winfo_width(), master.winfo_height()
            x = px + max(0, (pw - width) // 2)
            y = py + max(0, (ph - height) // 2)
            self.geometry(f"{width}x{height}+{x}+{y}")
        except Exception:
            self.geometry(f"{width}x{height}")

    # ---------- الواجهة ----------
    def _build_ui(self):
        outer = ttk.Frame(self, padding=12)
        outer.pack(fill="both", expand=True)
        outer.columnconfigure(0, weight=1, uniform="cols")
        outer.columnconfigure(1, weight=1, uniform="cols")
        outer.rowconfigure(0, weight=1)

        self.name_var = tk.StringVar()
        self.center_var = tk.StringVar()
        self.number_var = tk.StringVar()
        self.flag_var = tk.StringVar(value="H")
        self.sample_var = tk.StringVar()
        self.unit_var = tk.StringVar()
        self.printer_var = tk.StringVar()
        self.label_w_var = tk.StringVar(value=f"{self.label_mm[0]:g}")
        self.label_h_var = tk.StringVar(value=f"{self.label_mm[1]:g}")
        self.bar_w_var = tk.DoubleVar(value=5)
        self.bar_h_var = tk.DoubleVar(value=158)

        self._build_patient_frame(outer)
        self._build_print_frame(outer)

        self.lbl_status = tk.Label(
            outer, text="", font=FONT, anchor="e", justify="right",
            wraplength=800, fg="#0b5ed7",
        )
        self.lbl_status.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(10, 0))

        self.number_var.trace_add("write", lambda *_a: self._reset_patient_payload())
        self._show_printer_notice()

    def _build_patient_frame(self, parent):
        frame = ttk.LabelFrame(parent, text=self.tr("بيانات المريض والوحدة"), padding=10)
        frame.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        frame.columnconfigure(1, weight=1)

        def add_row(row, title, widget):
            tk.Label(frame, text=title, font=FONT, anchor="e").grid(
                row=row, column=0, sticky="e", padx=(0, 8), pady=4
            )
            widget.grid(row=row, column=1, sticky="ew", pady=4)
            return widget

        add_row(0, self.tr("اسم المريض"),
                ttk.Entry(frame, textvariable=self.name_var, justify="right", font=FONT))
        add_row(1, self.tr("المركز / الجهة"),
                ttk.Entry(frame, textvariable=self.center_var, justify="right", font=FONT))
        add_row(2, self.tr("رقم المريض"),
                ttk.Entry(frame, textvariable=self.number_var, justify="right", font=FONT))
        add_row(3, self.tr("العلامة داخل المربع"),
                ttk.Entry(frame, textvariable=self.flag_var, justify="center",
                          font=FONT, width=8))

        self.unit_combo = ttk.Combobox(
            frame, textvariable=self.unit_var, values=[""], state="readonly",
            font=FONT, justify="right",
        )
        self.unit_combo.bind("<<ComboboxSelected>>", self._on_unit_change)
        add_row(4, self.tr("الوحدة / المجموعة"), self.unit_combo)
        tk.Label(
            frame, text=self.tr("لكل وحدة كود مستقل برقم معمل خاص بها"),
            font=("Arial", 10), fg="#666666", anchor="e",
        ).grid(row=5, column=0, columnspan=2, sticky="e")

        self.sample_row = ttk.Frame(frame)
        self.sample_row.grid(row=6, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        tk.Label(self.sample_row, text=self.tr("نوع العينة"), font=FONT).pack(side="left")
        tk.Label(
            self.sample_row, textvariable=self.sample_var, font=FONT_BOLD,
            fg="#0b5ed7",
        ).pack(side="left", padx=6)

        self.lbl_code = tk.Label(
            frame, text=self.tr("كود الوحدة: ---"), font=FONT_CODE,
            fg="#0b5ed7", anchor="e",
        )
        self.lbl_code.grid(row=7, column=0, columnspan=2, sticky="ew", pady=(14, 0))

    def _build_print_frame(self, parent):
        frame = ttk.LabelFrame(parent, text=self.tr("الطباعة وإعدادات الملصق"), padding=10)
        frame.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        frame.columnconfigure(1, weight=1)

        def add_row(row, title, widget):
            tk.Label(frame, text=title, font=FONT, anchor="e").grid(
                row=row, column=0, sticky="e", padx=(0, 8), pady=4
            )
            widget.grid(row=row, column=1, sticky="ew", pady=4)
            return widget

        values = self.printers or [self.tr("لا توجد طابعات")]
        self.printer_var.set(self.printer_name or values[0])
        self.printer_combo = ttk.Combobox(
            frame, textvariable=self.printer_var, values=values,
            state="readonly", font=FONT, justify="right",
        )
        self.printer_combo.bind("<<ComboboxSelected>>", self._on_printer_change)
        add_row(0, self.tr("الطابعة"), self.printer_combo)

        size_row = ttk.Frame(frame)
        size_row.columnconfigure(1, weight=1)
        size_row.columnconfigure(3, weight=1)
        tk.Label(size_row, text=self.tr("عرض (مم)"), font=FONT).grid(
            row=0, column=0, padx=(0, 4)
        )
        width_entry = ttk.Entry(
            size_row, textvariable=self.label_w_var, justify="center", width=6, font=FONT,
        )
        width_entry.grid(row=0, column=1, sticky="ew")
        tk.Label(size_row, text=self.tr("طول (مم)"), font=FONT).grid(
            row=0, column=2, padx=(10, 4)
        )
        height_entry = ttk.Entry(
            size_row, textvariable=self.label_h_var, justify="center", width=6, font=FONT,
        )
        height_entry.grid(row=0, column=3, sticky="ew")
        for entry in (width_entry, height_entry):
            entry.bind("<FocusOut>", self._on_size_change)
            entry.bind("<Return>", self._on_size_change)
        add_row(1, self.tr("مقاس الملصق"), size_row)

        self._add_scale_row(frame, 2, self.tr("عرض الباركود"), self.bar_w_var, 2, 5)
        self._add_scale_row(frame, 3, self.tr("ارتفاع الباركود"), self.bar_h_var, 60, 170)

        buttons = ttk.Frame(frame)
        buttons.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        buttons.columnconfigure(0, weight=1)
        buttons.columnconfigure(1, weight=1)

        ttk.Button(
            buttons, text=self.tr("طباعة كود الوحدة"), command=self.print_current,
        ).grid(row=0, column=0, sticky="ew", padx=(0, 4), pady=3)
        ttk.Button(
            buttons, text=self.tr("طباعة كل الوحدات"), command=self.print_all,
        ).grid(row=0, column=1, sticky="ew", padx=(4, 0), pady=3)
        ttk.Button(
            buttons, text=self.tr("طباعة ملصق بيانات المريض"),
            command=self.print_patient_label,
        ).grid(row=1, column=0, columnspan=2, sticky="ew", pady=3)
        ttk.Button(
            buttons, text=self.tr("حفظ الملصق كصورة PNG"), command=self.save_label_png,
        ).grid(row=2, column=0, columnspan=2, sticky="ew", pady=3)

        self.include_patient = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            frame,
            text=self.tr("طباعة ملصق بيانات المريض مع كل الوحدات"),
            variable=self.include_patient,
        ).grid(row=5, column=0, columnspan=2, sticky="e", pady=(8, 0))

        tk.Label(
            frame,
            text=self.tr("F5 = طباعة الوحدة الحالية، Esc = إغلاق"),
            font=("Arial", 10), fg="#666666", anchor="e",
        ).grid(row=6, column=0, columnspan=2, sticky="ew", pady=(8, 0))

    def _add_scale_row(self, frame, row, title, var, low, high):
        tk.Label(frame, text=title, font=FONT, anchor="e").grid(
            row=row, column=0, sticky="e", padx=(0, 8), pady=4
        )
        scale = tk.Scale(
            frame, variable=var, from_=low, to=high, orient="horizontal",
            resolution=1 if high > 20 else 0.5, showvalue=True,
            length=180, font=("Arial", 10),
        )
        scale.grid(row=row, column=1, sticky="ew", pady=4)

    # ---------- البيانات ----------
    def _load_patient_fields(self):
        self.name_var.set(str(self.patient.get("patient_name") or ""))
        self.center_var.set(str(self.patient.get("location") or ""))
        self.number_var.set(str(self.patient.get("patient_no") or ""))
        self.flag_var.set("H")

    def _unit_titles(self) -> list:
        return [
            str(g.get("title") or "")
            for g in self.groups
            if str(g.get("title") or "")
        ]

    def _group_by_title(self, title: str):
        key = str(title or "").strip()
        for group in self.groups:
            if str(group.get("title") or "").strip() == key:
                return group
        return None

    def _current_group(self):
        return self._group_by_title(self.unit_var.get())

    def _refresh_units_combo(self):
        titles = self._unit_titles() or [""]
        self.unit_combo.configure(values=titles)
        if self.unit_var.get() not in titles:
            self.unit_var.set(titles[0])
        self._on_unit_change()

    def _update_code_label(self):
        group = self._current_group()
        if group is None:
            self.lbl_code.configure(text=self.tr("كود الوحدة: ---"))
            return
        gid = group.get("gid")
        code = str(self.codes.get(gid) or "").strip()
        if code:
            state = self.tr("مطبوع") if gid in self._printed_gids else self.tr("جاهز للطباعة")
        else:
            code = "---"
            state = self.tr("يُخصَّص عند الطباعة")
        self.last_generated_code = "" if code == "---" else code
        self.lbl_code.configure(text=self.tr(f"كود الوحدة: {code} ({state})"))

    def _allocate_code_for(self, group) -> str:
        """تخصيص كود فريد للمجموعة عبر قاعدة البيانات (وليس عدادًا محليًا فقط)."""
        gid = group.get("gid")
        code = str(self.codes.get(gid) or "").strip()
        if code:
            return code
        if callable(self.code_allocator):
            try:
                code = str(
                    self.code_allocator(reserved=set(self.codes.values())) or ""
                ).strip()
            except Exception as exc:
                raise RuntimeError(f"تعذر تخصيص كود باركود فريد: {exc}") from exc
            if not code:
                raise RuntimeError("تعذر تخصيص كود باركود فريد (قاعدة البيانات مشغولة).")
        else:
            code = BC.next_code(consume=True)
        self.codes[gid] = code
        self._notify_codes()
        return code

    # ---------- الأحداث ----------
    def _on_unit_change(self, _event=None):
        group = self._current_group()
        if group is not None:
            self.sample_var.set(BC.sample_type(group.get("title", "")))
        self._update_code_label()

    def _on_printer_change(self, _event=None):
        choice = self.printer_var.get()
        self.printer_name = "" if choice not in self.printers else choice
        self.dpi = BC.saved_printer_dpi(self.printer_name) or BC.DEFAULT_DPI
        self._dpi_ready_for = ""
        self._save_settings()
        self._show_printer_notice()

    def _on_size_change(self, _event=None):
        width, height = self.label_mm
        try:
            new_w = float(self.label_w_var.get())
            new_h = float(self.label_h_var.get())
        except (TypeError, ValueError):
            new_w = new_h = None
        if new_w and new_h and 20 <= new_w <= 110 and 10 <= new_h <= 80:
            width, height = new_w, new_h
        self.label_mm = (width, height)
        self.label_w_var.set(f"{width:g}")
        self.label_h_var.set(f"{height:g}")
        self._save_settings()

    def _show_printer_notice(self):
        if not self.printer_name:
            self._status(self.tr("تنبيه: لا توجد طابعة متاحة للطباعة."), "#dc2626")
        elif _is_virtual_printer(self.printer_name):
            self._status(
                self.tr("تنبيه: الطابعة المختارة طابعة ملفات PDF وستطلب حفظ ملف."),
                "#b45309",
            )
        else:
            self._status("")

    def _save_settings(self):
        try:
            BC.save_settings(
                {
                    "width_mm": self.label_mm[0],
                    "height_mm": self.label_mm[1],
                    "printer": self.printer_name,
                }
            )
        except Exception:
            pass

    # ---------- الطباعة ----------
    def _render_label(self, group, code: str, use_current_fields: bool = True):
        title = str((group or {}).get("title") or "").strip()
        unit = str((group or {}).get("unit") or title).strip()
        sample = (
            self.sample_var.get().strip()
            if use_current_fields
            else BC.sample_type(title)
        )
        tests = (group or {}).get("tests") or []
        if isinstance(tests, str):
            tests = [tests]
        return BC.render_label(
            name=self.name_var.get().strip(),
            patient_no=self.number_var.get().strip(),
            code=code,
            unit=unit,
            sample=sample,
            center=self.center_var.get().strip(),
            flag=self.flag_var.get().strip(),
            width_mm=self.label_mm[0],
            height_mm=self.label_mm[1],
            dpi=self.dpi,
            module=float(self.bar_w_var.get()),
            bar_height=float(self.bar_h_var.get()),
            tests=tests,
        )

    def _notify_codes(self):
        if callable(self.on_codes_changed):
            try:
                self.on_codes_changed(dict(self.codes))
            except Exception:
                pass

    def _status(self, text: str, color: str = "#0b5ed7"):
        try:
            self.lbl_status.configure(text=text, fg=color)
        except Exception:
            pass
        if text and callable(self.on_status):
            try:
                self.on_status(text)
            except Exception:
                pass

    def _ensure_dpi(self):
        """معرفة دقة الطابعة عند الطباعة فقط، مع تخزينها لتفادي البطء لاحقًا."""
        if self._dpi_ready_for == self.printer_name and self.printer_name:
            return
        if not self.printer_name:
            return
        self._status(self.tr("جارٍ تجهيز الطابعة..."), "#0b5ed7")
        try:
            self.update_idletasks()
        except Exception:
            pass
        self.dpi = BC.cached_printer_dpi(self.printer_name)
        self._dpi_ready_for = self.printer_name

    def _print_group(self, group, use_current_fields: bool):
        gid = group.get("gid")
        code = self._allocate_code_for(group)
        self._ensure_dpi()
        img = self._render_label(group, code, use_current_fields=use_current_fields)
        try:
            self.configure(cursor="watch")
            self.update_idletasks()
        except Exception:
            pass
        try:
            BC.print_image(img, self.printer_name)
        finally:
            try:
                self.configure(cursor="")
            except Exception:
                pass
        self._printed_gids.add(gid)
        if callable(self.on_label_printed):
            try:
                self.on_label_printed(gid, code)
            except Exception:
                pass
        return code

    # ---------- ملصق بيانات المريض ----------
    def _reset_patient_payload(self):
        self._patient_payload_cache = ""

    def _patient_payload(self) -> str:
        """نص باركود بطاقة المريض (رقم الملف + الوقت)؛ ثابت داخل نفس النافذة."""
        if not self._patient_payload_cache:
            self._patient_payload_cache = BC.patient_barcode_payload(
                self.number_var.get().strip(), self.name_var.get().strip()
            )
        return self._patient_payload_cache

    def _send_patient_label(self) -> str:
        self._ensure_dpi()
        payload = self._patient_payload()
        img = BC.render_patient_label(
            name=self.name_var.get().strip(),
            patient_no=self.number_var.get().strip(),
            center=self.center_var.get().strip(),
            payload=payload,
            width_mm=self.label_mm[0],
            height_mm=self.label_mm[1],
            dpi=self.dpi,
            module=float(self.bar_w_var.get()),
            bar_height=float(self.bar_h_var.get()),
        )
        try:
            self.configure(cursor="watch")
            self.update_idletasks()
        except Exception:
            pass
        try:
            BC.print_image(img, self.printer_name)
        finally:
            try:
                self.configure(cursor="")
            except Exception:
                pass
        return payload

    def print_patient_label(self):
        """طباعة ملصق واحد يحمل بيانات المريض والوقت مع باركود."""
        if not self.printer_name:
            self._status(self.tr("لا توجد طابعة متاحة."), "#dc2626")
            return
        try:
            payload = self._send_patient_label()
        except Exception as exc:
            self._status(self.tr(f"خطأ في طباعة ملصق المريض: {exc}"), "#dc2626")
            return
        self._status(
            self.tr(f"تم إرسال ملصق بيانات المريض ({payload}) إلى {self.printer_name}"),
            "#15803d",
        )

    def print_current(self):
        group = self._current_group()
        if group is None:
            self._status(self.tr("لا توجد وحدة مختارة للطباعة."), "#dc2626")
            return
        if not self.printer_name:
            self._status(self.tr("لا توجد طابعة متاحة."), "#dc2626")
            return
        try:
            code = self._print_group(group, use_current_fields=True)
        except Exception as exc:
            self._status(self.tr(f"خطأ في الطباعة: {exc}"), "#dc2626")
            return
        title = str(group.get("title") or "")
        self._update_code_label()
        self._status(
            self.tr(f"تم إرسال كود {title} ({code}) إلى {self.printer_name}"),
            "#15803d",
        )

    def print_all(self):
        if not self.groups:
            self._status(self.tr("لا توجد وحدات في الطلب."), "#dc2626")
            return
        if not self.printer_name:
            self._status(self.tr("لا توجد طابعة متاحة."), "#dc2626")
            return
        printed, errors = [], []
        if self.include_patient.get():
            try:
                payload = self._send_patient_label()
                printed.append((self.tr("بيانات المريض"), payload))
            except Exception as exc:
                errors.append(f"{self.tr('بيانات المريض')}: {exc}")
        for group in self.groups:
            title = str(group.get("title") or "")
            try:
                code = self._print_group(group, use_current_fields=False)
                printed.append((title, code))
            except Exception as exc:
                errors.append(f"{title}: {exc}")
        self._update_code_label()
        if printed:
            summary = " | ".join(f"{title}: {code}" for title, code in printed)
            self._status(
                self.tr(f"تمت طباعة {len(printed)} كود — {summary}"), "#15803d"
            )
        if errors:
            self._status(
                self.tr("تعذر طباعة: " + " / ".join(errors)), "#dc2626"
            )

    def save_label_png(self):
        group = self._current_group()
        if group is None:
            self._status(self.tr("لا توجد وحدة مختارة للحفظ."), "#dc2626")
            return
        try:
            code = self._allocate_code_for(group)
            img = self._render_label(group, code, use_current_fields=True)
            filename = BC.save_label_png(img, code)
        except Exception as exc:
            self._status(self.tr(f"تعذر الحفظ: {exc}"), "#dc2626")
            return
        self._status(self.tr(f"تم الحفظ: {filename}"), "#15803d")

    # ---------- تحديث البيانات عند إعادة الفتح ----------
    def refresh_data(self, patient: dict, groups: list, codes: dict = None,
                     printed_gids=None):
        self.patient = dict(patient or {})
        self.groups = [dict(g) for g in (groups or [])]
        if codes is not None:
            self.codes = dict(codes)
        if printed_gids is not None:
            self._printed_gids = set(printed_gids)
        self._load_patient_fields()
        self._refresh_units_combo()

    def _on_close(self):
        self._notify_codes()
        try:
            BC.release_printers()
        except Exception:
            pass
        if callable(self.on_close_cb):
            try:
                self.on_close_cb()
            except Exception:
                pass
        self.destroy()
