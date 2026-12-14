import json
import os
import sys
from datetime import datetime

import barcode
import customtkinter as ctk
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

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

# ملف العداد بجوار البرنامج
APP_DIR = os.path.dirname(os.path.abspath(sys.argv[0]))
COUNTER_FILE = os.path.join(APP_DIR, "barcode_counter.json")

SEQ_DIGITS = 6                      # YYMM + 10 أرقام = 14 رقم كما في الصورة
LABEL_W, LABEL_H = 720, 400          # أبعاد صورة الملصق بالبكسل
SETTINGS_FILE = os.path.join(APP_DIR, "label_settings.json")

# القالب -> نوع العينة (يمكن تعديله من الواجهة)
TEMPLATES = {
    "CBC": "Edt Bl",
    "Chemistry": "Serum",
    "Coagulation": "Cit Bl",
    "Blood Gas": "Hep Bl",
    "Hormones": "Serum",
}


class PatientBarcodePrinterApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("طباعة باركود التحاليل")
        self.geometry("1040x700")

        self.current_label_img = None
        self.preview_ctk_img = None
        self.last_generated_code = ""

        self.label_mm = self._load_label_size()
        self.printers = self._list_printers()
        self.printer_name = self._load_printer()
        self.dpi = self._printer_dpi()

        self.grid_columnconfigure(0, weight=1, uniform="panels")
        self.grid_columnconfigure(1, weight=1, uniform="panels")
        self.grid_rowconfigure(0, weight=1)

        self._build_left_panel()
        self._build_right_panel()

        self.after(120, self.preview_label)

    # ---------- العداد ----------
    def _load_counter_data(self) -> dict:
        if os.path.exists(COUNTER_FILE):
            try:
                with open(COUNTER_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, dict):
                        return data
            except (json.JSONDecodeError, OSError):
                pass
        return {}

    def _save_counter_data(self, data: dict) -> None:
        tmp_path = COUNTER_FILE + ".tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        os.replace(tmp_path, COUNTER_FILE)  # يمنع تلف الملف عند انقطاع الحفظ

    def _get_yymm_prefix(self) -> str:
        return datetime.now().strftime("%y%m")

    def _next_code(self, consume: bool = False) -> str:
        # لكل سنة/شهر عداد مستقل، فيبدأ من 1 تلقائياً عند تغير الشهر أو السنة
        prefix = self._get_yymm_prefix()
        data = self._load_counter_data()
        next_seq = int(data.get(prefix, 0)) + 1
        if consume:
            data[prefix] = next_seq
            self._save_counter_data(data)
        return f"{prefix}{next_seq:0{SEQ_DIGITS}d}"

    # ---------- النصوص والخطوط ----------
    def _shape(self, text: str) -> str:
        if HAS_ARABIC_SHAPER and any("\u0600" <= ch <= "\u06FF" for ch in text):
            return get_display(arabic_reshaper.reshape(text))
        return text

    def _load_font(self, size: int):
        candidates = [
            "C:/Windows/Fonts/arial.ttf",
            "C:/Windows/Fonts/tahoma.ttf",
            "C:/Windows/Fonts/segoeui.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
        for path in candidates:
            if os.path.exists(path):
                # BASIC يمنع عكس النص العربي مرتين
                return ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.BASIC)
        return ImageFont.load_default()

    def _fit_font(self, draw, text: str, size: int, max_w: int):
        font = self._load_font(size)
        while size > 18 and draw.textlength(text, font=font) > max_w:
            size -= 2
            font = self._load_font(size)
        return font

    # ---------- مقاس الملصق والطابعة ----------
    def _load_label_size(self):
        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            return float(data["width_mm"]), float(data["height_mm"])
        except (OSError, ValueError, KeyError, TypeError):
            return 50.0, 28.0

    def _list_printers(self):
        if not HAS_WIN32:
            return []
        flags = win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS
        return [p[2] for p in win32print.EnumPrinters(flags)]

    def _load_printer(self):
        # الطابعة المحفوظة إن كانت موجودة، وإلا الافتراضية
        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f).get("printer")
            if saved in self.printers:
                return saved
        except (OSError, ValueError, AttributeError):
            pass
        try:
            return win32print.GetDefaultPrinter()
        except Exception:
            return self.printers[0] if self.printers else ""

    def _save_settings(self):
        w, h = self.label_mm
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump({"width_mm": w, "height_mm": h, "printer": self.printer_name}, f, ensure_ascii=False)

    def _on_printer_change(self, choice: str):
        self.printer_name = choice
        self.dpi = self._printer_dpi()
        self._save_settings()
        self.preview_label()

    def _on_size_change(self):
        try:
            w, h = float(self.width_var.get()), float(self.height_var_mm.get())
        except ValueError:
            return
        if not (20 <= w <= 110 and 10 <= h <= 80):
            return  # قيمة غير مكتملة أثناء الكتابة
        self.label_mm = (w, h)
        self._save_settings()
        self.preview_label()

    def _open_printer(self):
        if not HAS_WIN32:
            raise RuntimeError("الطباعة تحتاج: pip install pywin32")
        hdc = win32ui.CreateDC()
        if not self.printer_name:
            raise RuntimeError("لا توجد طابعة مختارة")
        hdc.CreatePrinterDC(self.printer_name)
        return hdc

    def _printer_dpi(self):
        try:
            hdc = self._open_printer()
            dpi = hdc.GetDeviceCaps(88), hdc.GetDeviceCaps(90)
            hdc.DeleteDC()
            return dpi
        except Exception:
            return 203, 203  # دقة أغلب طابعات الملصقات

    def _print_image(self, hdc, img: Image.Image):
        hdc.StartDoc("barcode label")
        hdc.StartPage()
        # رسم بالحجم الفعلي دون أي تكبير من ويندوز
        ImageWin.Dib(img).draw(hdc.GetHandleOutput(), (0, 0, img.width, img.height))
        hdc.EndPage()
        hdc.EndDoc()

    # ---------- الواجهة ----------
    def _build_left_panel(self):
        panel = ctk.CTkScrollableFrame(self, corner_radius=12)
        panel.grid(row=0, column=0, padx=(16, 8), pady=16, sticky="nsew")

        ctk.CTkLabel(panel, text="بيانات المريض والقالب", font=("Arial", 18, "bold")).pack(pady=(12, 6))

        self.name_var = ctk.StringVar(value="امل فاروق محمود ابازيد")
        self.center_var = ctk.StringVar(value="مركز اورام اسوان")
        self.order_var = ctk.StringVar(value="C-20223378")
        self.flag_var = ctk.StringVar(value="H")
        self.tpl_var = ctk.StringVar(value="CBC")
        self.sample_var = ctk.StringVar(value=TEMPLATES["CBC"])

        fields = [
            ("اسم المريض", self.name_var),
            ("اسم المركز / الجهة", self.center_var),
            ("رقم المريض", self.order_var),
            ("العلامة داخل المربع", self.flag_var),
            ("نوع العينة", self.sample_var),
        ]
        for title, var in fields:
            row = ctk.CTkFrame(panel, fg_color="transparent")
            row.pack(pady=3)
            ctk.CTkEntry(row, textvariable=var, width=260, justify="right").pack(side="left", padx=6)
            ctk.CTkLabel(row, text=title, width=130, anchor="e").pack(side="left")

        ctk.CTkComboBox(
            panel, variable=self.tpl_var, values=list(TEMPLATES), width=400,
            command=self._on_template_change,
        ).pack(pady=6)

        # اختيار الطابعة
        self.printer_var = ctk.StringVar(value=self.printer_name)
        row = ctk.CTkFrame(panel, fg_color="transparent")
        row.pack(pady=3)
        ctk.CTkComboBox(
            row, values=self.printers or ["لا توجد طابعات"], width=260,
            state="readonly", command=self._on_printer_change,
            variable=self.printer_var,
        ).pack(side="left", padx=6)
        ctk.CTkLabel(row, text="الطابعة", width=130, anchor="e").pack(side="left")

        # مقاس الملصق المطبوع بالكامل
        self.width_var = ctk.StringVar(value=f"{self.label_mm[0]:g}")
        self.height_var_mm = ctk.StringVar(value=f"{self.label_mm[1]:g}")
        for title, var in [("عرض الملصق (مم)", self.width_var), ("طول الملصق (مم)", self.height_var_mm)]:
            row = ctk.CTkFrame(panel, fg_color="transparent")
            row.pack(pady=3)
            ctk.CTkEntry(row, textvariable=var, width=260, justify="center").pack(side="left", padx=6)
            ctk.CTkLabel(row, text=title, width=130, anchor="e").pack(side="left")
            var.trace_add("write", lambda *_: self._on_size_change())

        # أبعاد الباركود: سمك أرفع خط (بكسل) والارتفاع (بكسل)
        self.module_var = ctk.DoubleVar(value=5)
        self.height_var = ctk.DoubleVar(value=158)
        for title, var, low, high in [
            ("عرض الباركود", self.module_var, 2, 5),
            ("ارتفاع الباركود", self.height_var, 60, 170),
        ]:
            row = ctk.CTkFrame(panel, fg_color="transparent")
            row.pack(pady=3)
            ctk.CTkSlider(
                row, variable=var, from_=low, to=high, number_of_steps=high - low,
                width=260, command=lambda _: self.preview_label(),
            ).pack(side="left", padx=6)
            ctk.CTkLabel(row, text=title, width=130, anchor="e").pack(side="left")

        self.lbl_size = ctk.CTkLabel(panel, text="")
        self.lbl_size.pack()

        self.lbl_next_code = ctk.CTkLabel(
            panel, text="الباركود التالي: ---", font=("Consolas", 14, "bold"), text_color="#38bdf8"
        )
        self.lbl_next_code.pack(pady=4)

        buttons = [
            ("تحديث المعاينة (بدون زيادة العداد)", self.preview_label, "#1f6aa5"),
            ("طباعة وزيادة رقم الباركود", self.print_and_increment, "#d97706"),
            ("حفظ الملصق كصورة PNG", self.save_label_png, "#2b7a78"),
        ]
        for text, command, color in buttons:
            ctk.CTkButton(panel, text=text, command=command, fg_color=color, width=400, height=36).pack(pady=4)

        self.lbl_status = ctk.CTkLabel(panel, text="", font=("Arial", 13), wraplength=420)
        self.lbl_status.pack(pady=6)

        for var in [v for _, v in fields] + [self.tpl_var]:
            var.trace_add("write", lambda *_: self.preview_label())

    def _on_template_change(self, choice: str):
        self.sample_var.set(TEMPLATES.get(choice, ""))

    def _build_right_panel(self):
        panel = ctk.CTkFrame(self, corner_radius=12)
        panel.grid(row=0, column=1, padx=(8, 16), pady=16, sticky="nsew")

        ctk.CTkLabel(panel, text="معاينة الملصق", font=("Arial", 18, "bold")).pack(pady=(16, 10))

        self.preview_container = ctk.CTkFrame(panel, fg_color="#ffffff", corner_radius=8)
        self.preview_container.pack(padx=20, pady=10, fill="both", expand=True)
        self.preview_container.pack_propagate(False)

        self.lbl_preview = ctk.CTkLabel(self.preview_container, text="", text_color="#111111")
        self.lbl_preview.pack(expand=True, fill="both", padx=10, pady=10)

    # ---------- رسم الملصق ----------
    def _render_label(self, code: str) -> Image.Image:
        name = self.name_var.get().strip()
        center = self.center_var.get().strip()
        order = self.order_var.get().strip()
        flag = self.flag_var.get().strip()
        sample = self.sample_var.get().strip()
        tpl = self.tpl_var.get().strip()

        card = Image.new("RGB", (LABEL_W, LABEL_H), "white")
        draw = ImageDraw.Draw(card)
        left, right = 28, 635

        def text(x, y, value, size=34):
            # y = منتصف السطر
            font = self._fit_font(draw, value, size, right - x)
            draw.text((x, y), value, fill="black", font=font, anchor="lm")
            return x + draw.textlength(value, font=font)

        # السطر 1: مربع العلامة + التاريخ والوقت + رقم المريض
        x = left
        if flag:
            draw.rectangle([left, 14, left + 40, 54], outline="black", width=2)
            draw.text((left + 20, 34), flag, fill="black", font=self._load_font(30), anchor="mm")
            x = left + 50
        stamp = datetime.now().strftime("%d-%m (%H:%M)")
        text(x, 34, f"{stamp} - {order}" if order else stamp)

        # السطر 2: نوع العينة - المركز
        prefix = f"{sample}-" if sample and center else sample
        x = text(left, 76, prefix) if prefix else left
        if center:
            text(x, 76, self._shape(center))

        # السطر 3: اسم المريض
        if name:
            text(left, 118, self._shape(name))

        # الباركود: خطوط بعرض بكسلات صحيح لتبقى حادة وقابلة للقراءة
        pattern = barcode.get_barcode_class("code128")(code).build()[0]
        area_x, area_w = 40, 560
        bar_h = round(self.height_var.get())
        bottom = 148 + bar_h
        draw.text((area_x + area_w // 2, bottom + 34), code, fill="black", font=self._load_font(34), anchor="mm")

        # القالب (CBC) رأسياً على يمين الملصق
        if tpl:
            font = self._load_font(28)
            box = draw.textbbox((0, 0), tpl, font=font)
            tag = Image.new("RGB", (box[2] - box[0] + 4, box[3] - box[1] + 4), "white")
            ImageDraw.Draw(tag).text((2 - box[0], 2 - box[1]), tpl, fill="black", font=font)
            card.paste(tag.rotate(-90, expand=True), (660, 40))

        # تحويل الملصق إلى عدد نقاط الطابعة المطابق للمقاس المطلوب
        w = round(self.label_mm[0] / 25.4 * self.dpi[0])
        h = round(self.label_mm[1] / 25.4 * self.dpi[1])
        card = card.resize((w, h), Image.Resampling.LANCZOS)
        card = card.convert("L").point(lambda p: 255 if p > 160 else 0).convert("RGB")

        sx, sy = w / LABEL_W, h / LABEL_H
        n = len(pattern)
        dots = max(1, min(round(self.module_var.get() * sx), int(630 * sx // n)))
        start = max(0, round((area_x + area_w / 2) * sx - dots * n / 2))
        draw = ImageDraw.Draw(card)
        for i, bit in enumerate(pattern):
            if bit == "1":
                x0 = start + i * dots
                draw.rectangle([x0, round(148 * sy), x0 + dots - 1, round(bottom * sy)], fill="black")

        warn = "  ⚠ الخطوط رفيعة جداً، قد لا تُقرأ" if dots < 2 else ""
        self.lbl_size.configure(
            text=f"عرض الباركود: {dots * n * 25.4 / self.dpi[0]:.1f} مم{warn}"
        )
        return card

    def _update_preview_widget(self, img: Image.Image):
        self.current_label_img = img
        self.update_idletasks()
        # winfo يعطي بكسلات فعلية بينما CTkImage يضربها في تكبير الشاشة
        scaling = self.preview_container._get_widget_scaling()
        box_w = max(240, self.preview_container.winfo_width() / scaling - 28)
        box_h = max(140, self.preview_container.winfo_height() / scaling - 28)
        scale = min(box_w / img.width, box_h / img.height)
        size = (max(1, int(img.width * scale)), max(1, int(img.height * scale)))
        self.preview_ctk_img = ctk.CTkImage(light_image=img, dark_image=img, size=size)
        self.lbl_preview.configure(image=self.preview_ctk_img, text="")

    def _save_image(self, img: Image.Image, path: str):
        img.save(path, dpi=self.dpi)

    # ---------- الأوامر ----------
    def preview_label(self):
        try:
            code = self._next_code()
            self.lbl_next_code.configure(text=f"الباركود التالي: {code}")
            self._update_preview_widget(self._render_label(code))
            self.last_generated_code = code
            if HAS_ARABIC_SHAPER:
                self.lbl_status.configure(text=f"معاينة الكود: {code}", text_color="#38bdf8")
            else:
                self.lbl_status.configure(
                    text="ثبّت: pip install arabic-reshaper python-bidi", text_color="#eab308"
                )
        except Exception as exc:
            self.lbl_status.configure(text=f"خطأ في المعاينة: {exc}", text_color="#ef4444")

    def print_and_increment(self):
        try:
            hdc = self._open_printer()  # تأكد من الطابعة قبل زيادة العداد
            try:
                self.dpi = hdc.GetDeviceCaps(88), hdc.GetDeviceCaps(90)
                self._render_label(self._next_code())
                code = self._next_code(consume=True)
                img = self._render_label(code)
                self._update_preview_widget(img)
                self.last_generated_code = code
                self._print_image(hdc, img)
            finally:
                hdc.DeleteDC()

            self.lbl_next_code.configure(text=f"الباركود التالي: {self._next_code()}")
            self.lbl_status.configure(text=f"تم إرسال الباركود {code} إلى {self.printer_name}", text_color="#22c55e")
        except Exception as exc:
            self.lbl_status.configure(text=f"خطأ في الطباعة: {exc}", text_color="#ef4444")

    def save_label_png(self):
        if self.current_label_img is None:
            return
        filename = os.path.join(APP_DIR, f"barcode_{self.last_generated_code}.png")
        self._save_image(self.current_label_img, filename)
        self.lbl_status.configure(text=f"تم الحفظ: {filename}", text_color="#22c55e")


if __name__ == "__main__":
    PatientBarcodePrinterApp().mainloop()