# 🧪 LabSync

**A Python Desktop Application for Automated Medical Lab Results Extraction and Professional PDF Reporting.**

تطبيق سطح مكتب احترافي يساعد معامل التحاليل الطبية على استقبال المرضى وطلبات التحاليل، واستخراج نتائج الفحوصات من صور ومطبوعات أجهزة المختبر باستخدام تقنيات OCR، وتحويلها إلى تقارير PDF منظمة وجاهزة للطباعة.

---

## ✨ Key Features

### 🔍 1. Intelligent OCR Extraction
- استخراج نتائج التحاليل تلقائيًا من صور وتقارير أجهزة المختبر.
- دعم الصور (JPG/PNG/BMP/WEBP/TIF) وملفات PDF النصية أو المصوّرة (سكانر) وملفات TXT.
- قراءة أعمدة ملفات TXT حتى للأسماء القصيرة (pH / Na / K / BE / A) والقيم السالبة مثل AaDO2.
- قالب «غازات الدم (ABG)» مضبوط على رموز ومدى جهاز ST-200SC BG ANALYZER (pH, pCO2, pO2, cHCO3[p], cTCO2[p], Hct, SO2, Hb, Na, K, iCa, nCa, TCa, pO2%, BE, A, AaDO2, a/A, pH[TC], pCO2[TC], pO2[TC]).
- معالجة الصور وتحسين جودتها باستخدام OpenCV وEasyOCR.
- دعم عدة محاولات للاستخراج لتحسين دقة القراءة، مع إمكانية تحديد عدد المحاولات.
- خيار تصحيح ميل الصورة (Deskew).
- تقييم ثقة OCR والتنبيه إلى القيم التي تحتاج إلى مراجعة.
- التوقف التلقائي عند اكتمال استخراج النتائج.

### 🧩 2. Dynamic Template Management
- إنشاء وتعديل وحذف قوالب التحاليل.
- تحديد إحداثيات استخراج كل تحليل.
- تخصيص الوحدات والمدى المرجعي والأسعار.
- حفظ القوالب تلقائيًا في `templates_config.json`.
- تحديث القوالب من الملفات المحفوظة دون فقدان النتائج المدخلة.
- زر «سجل التحاليل» أعلى زر «إضافة تعليق» في صفحة تسجيل النتائج، وتُضاف التحاليل من نافذة السجل مباشرة، وجدول التحاليل يتمدد ليعرض أكبر عدد ممكن.

### 📄 3. Professional PDF Reports
- إنشاء تقارير طبية منظمة باستخدام ReportLab.
- دعم اللغتين العربية والإنجليزية.
- تمييز النتائج غير الطبيعية.
- عرض الوحدات والمدى المرجعي.
- إضافة توقيع المستخدم واسم مدير المعمل.
- إنشاء فواتير تتضمن أسعار التحاليل والإجمالي تلقائيًا.

### 🖨️ 4. PDF Preview & Direct Printing
- معاينة التقارير داخل التطبيق قبل الحفظ.
- الطباعة المباشرة على طابعات Windows.
- طباعة النتائج أو الفواتير أو كليهما.

### 🗄️ 5. Patient Database Management
- حفظ بيانات المرضى والنتائج باستخدام SQLite.
- البحث باستخدام اسم المريض أو الرقم القومي أو رقم المريض أو رقم الفاتورة أو التاريخ.
- عرض نتائج اليوم أو الشهر أو جميع السجلات.
- النقر المزدوج على السجل في «سجل البيانات»: الطلبات بلا نتائج والنتائج المحفوظة تلقائيًا تُفتح في صفحة تسجيل/تعديل التحاليل؛ أما النتائج غير المطبوعة والمطبوعة فتُفتح في معاينة الطباعة.
- ألوان حالة السجل في سجل البيانات: بلا لون لطلب بلا نتائج، بني للنتائج المسجلة يدويًا («غير مطبوع»)، **أحمر فاتح للنتائج المحفوظة تلقائيًا فقط («محفوظة»)**، وأزرق للسجل الذي تمت طباعته («مطبوع»)، مع عمود «الحالة» يوضّح ذلك نصيًا.
- عند النقر المزدوج على نتيجة «محفوظة» تلقائيًا تُفتح للمراجعة/التعديل؛ وبعد حفظها يدويًا تصبح «غير مطبوع» (بني)، وعند طباعتها تصبح «مطبوع» (أزرق).
- فلتر «عرض النتائج» في سجل البيانات: المحفوظة (المسجلة تلقائيًا)، المطبوعة، غير المطبوعة، غير المسجلة (بلا نتائج)، أو الكل، ويعمل مع فلتر القالب والتاريخ.
- البرنامج يفتح بحجمه الطبيعي دون تكبير تلقائي عند بدء التشغيل.
- خطوط عرضية فاصلة بين سجلات المرضى المختلفين لتسهيل القراءة.
- تحديد عدة تحاليل بمربعات اختيار وحذفها دفعة واحدة من طلب المريض، وتفريغ الطلب وبيانات المريض يدويًا أو تلقائيًا بعد الحفظ لبدء مريض جديد.
- يلزم تسجيل الدخول بحساب مستخدم لحفظ أو بدء تسجيل بيانات المريض لتوثيق الحساب.
- تعديل النتائج المحفوظة دون التأثير على بقية التحاليل.
- عرض السجل الطبي السابق للمريض، مع إخفاء الطلبات التي لم تُحفظ لها نتائج.
- عند فتح «سجل المريض» قبل الحفظ تظهر النتائج المكتوبة الآن كعمود «الحالية (غير محفوظة)» بجانب التواريخ المحفوظة للمقارنة السريعة.
- تلوين قيم النتائج في جدول المقارنة بثلاث حالات: أعلى من الرفرنس، أعلى جدًا، وأقل من الرفرنس.
- تمرير جدول نتائج سجل المريض بعجلة الفأرة من أي مكان في النافذة.
- تحديد وطباعة أو حذف عدة سجلات دفعة واحدة.
- دعم استخدام قاعدة بيانات مشتركة عبر مجلد شبكة أو مسار مشترك.

### 🧪 6. Sample Cycle & Device QC
- صفحة «تسجيل بيانات المريض» لاستقبال المريض وإضافة طلبات التحاليل، مع اختيار النوع ذكر/أنثى بضغطة واحدة مثل صفحة «تسجيل النتائج».
- إضافة أكثر من قالب (كيمياء، صورة دم، سيولة...) لنفس المريض كمجموعات مستقلة.
- يُضاف القالب إلى جدول الطلب مطويًا (مغلقًا) افتراضيًا للحفاظ على اختصار الجدول، ويُفتح بالنقر على سهم القالب لعرض تحاليله.
- لا يُضاف القالب نفسه أكثر من مرة في صفحة التسجيل؛ عند اختياره مجددًا يتم تحديد مجموعته الموجودة.
- إضافة أو حذف تحاليل داخل القالب لمريض بعينه دون تعديل القالب الأصلي.
- زر «سجل التحاليل» داخل صفحة التسجيل يضيف التحليل المختار إلى القالب المحدد من داخل نافذة السجل، مع اختيار القالب بجانب خانة البحث مباشرة، وليس إلى قائمة صفحة «تسجيل النتائج».
- إذا كان القالب المختار موجودًا بالفعل في جدول الطلب، يُضاف التحليل إلى مجموعته الحالية بدل إنشاء مجموعة قالب مكررة.
- تعديل قيمة من «سجل البيانات» يفتح صفحة «تسجيل النتائج» على تحاليل القالب نفسه فقط، ويضع النتيجة على التحليل المطابق دون إضافة أو حذف تحاليل في القالب.
- بيانات المريض في صفحة التسجيل مستقلة تمامًا عن بيانات صفحة «تسجيل النتائج»، ولا تتزامن بينهما، لمنع التداخل.
- يمكن تغيير ألوان صفوف سجل البيانات من الثوابت `RESULTS_*` في أعلى ملف `app.py`.
- يمكن تغيير ألوان قيم النتائج الثلاثة من الثوابت `RESULT_HIGH_*` و`RESULT_VERY_HIGH_*` و`RESULT_LOW_*` في أعلى ملف `app.py`.
- حفظ كل قالب كسجل مستقل بنفس رقم المريض، ثم بدء إدخال نتائجه في صفحة «تسجيل النتائج».
- زر «التسجيل التلقائي» للمدير فقط بجانب «استعراض الصورة»: يقرأ ملفات TXT من مجلد تختاره، ويطابق **رقم المريض أو رقم المعمل/العينة كاملًا** (مثل `Sample Test No`) مع الطلبات المسجلة التي بلا نتائج، ثم يقرأ النتائج ويحفظها في السجل المطابق. المطابقة تامة: الرقم `12` لا يطابق `12112` أو `55512`، ويُعتمد الرقم المكتوب في الملف صراحةً على اسم الملف. إذا كان أحد الرقمين فارغًا في السجل يُضاف من الملف، وإذا أشار الرقمان إلى طلبين مختلفين يُتخطى الملف. **إذا وُجدت نتيجة مسبقة محفوظة لنفس الرقم والقالب يُتجاهل الملف ولا تُضاف النتائج مرة أخرى** (ويمكن تسجيل قالب آخر لنفس المريض). تُتخطى الملفات غير المطابقة أو الغامضة وتُسجَّل العملية في سجل التدقيق.
- يُحفظ مسار مجلد التسجيل التلقائي محليًا في `auto_register_folder.json` ويظهر في خانة «مسار صورة التقرير»، كما يُعاد إظهاره عند تفريغ النموذج لبدء مريض جديد. بعد اختيار المجلد مرة واحدة **يبحث البرنامج بداخله تلقائيًا كل 5 دقائق** أثناء العمل (ويُعاد الفحص بعد تسجيل دخول المدير): يسجّل أي نتيجة جديدة تطابق طلبًا مسجلًا بلا نتائج، ويتجاهل الملفات غير المطابقة أو التي لها نتيجة محفوظة مسبقًا دون أي نوافذ أو إزعاج. **يُمسح المسار المحفوظ تلقائيًا عند إغلاق البرنامج** ولا يُستأنف الفحص التلقائي في التشغيل التالي حتى تختار المجلد من جديد.
- صفحة «الجودة» لتسجيل قراءة يومية لكل جهاز ومقارنتها بالمدى المقبول، مع سجل نجاح/رفض محلي في `quality_log.json`.

### 👤 7. User Authentication & Security
- نافذة تسجيل دخول إلزامية عند فتح البرنامج؛ لا يمكن استخدام الواجهة قبل تسجيل الدخول.
- خيار «البقاء متصلاً بالحساب بعد إغلاق البرنامج وفتحه» أسفل زر الدخول، ويُحفظ محليًا في `login_session.json` مع تشفير كلمة المرور بحساب ويندوز (DPAPI).
- إنشاء حسابات للمستخدمين والمديرين.
- تسجيل الدخول وتغيير كلمات المرور وتعديل الحسابات.
- تعيين أول حساب كمدير تلقائيًا.
- تشفير كلمات المرور باستخدام PBKDF2-SHA256.
- قفل الحساب مؤقتًا بعد 5 محاولات دخول فاشلة.
- تسجيل عمليات الدخول والقفل والحذف في سجل التدقيق.
- دعم الحذف المنطقي للسجلات مع الاحتفاظ بسجل العمليات.

### 💾 8. Backup & Data Management
- نسخة احتياطية تلقائية لقاعدة البيانات **كل ساعة** داخل مجلد `backups` في مجلد البرنامج.
- يبدأ عدّاد النسخ من لحظة تشغيل البرنامج، ويُضاف فارق ثابت لكل جهاز (حسب اسمه) حتى لا تنسخ كل الأجهزة في اللحظة نفسها.
- نسخة يومية لملفات المكتبة (القوالب، التحاليل المضافة، سجل الجودة) داخل المجلد نفسه.
- إنشاء نسخ احتياطية يدويًا.
- الاحتفاظ بآخر 72 نسخة ساعية (3 أيام) وآخر 20 نسخة يومية لملفات المكتبة.
- إمكانية اختيار قاعدة بيانات مختلفة من داخل التطبيق.

### ⚙️ 9. Additional Features
- يفتح البرنامج مكبّرًا على كامل الشاشة في كل تشغيل.
- أزرار تكبير/تصغير الواجهة (`-` / `+`) أعلى النافذة لتقليل حجم البرنامج على الشاشات التي يظهر عليها أكبر من المعتاد، مع حفظ النسبة محليًا في `ui_zoom.json`. النقر المزدوج على النسبة يعيدها إلى 100%.
- استرجاع بيانات المريض تلقائيًا باستخدام رقم المريض.
- تفريغ حقول الإدخال بعد حفظ النتائج مع الاحتفاظ بالقالب الحالي.
- دعم القيم الرقمية والوصفية دون تعديل تلقائي.
- تجاهل النتائج الصفرية تلقائيًا.
- إنشاء أرقام فواتير تلقائية.
- واجهة مستخدم حديثة وسلسة باستخدام CustomTkinter.

---

## 🛠️ Technologies Used

| Technology | Purpose |
|---|---|
| Python 3.12 | Core Programming Language |
| CustomTkinter | Desktop GUI |
| OpenCV | Image Processing |
| EasyOCR | Optical Character Recognition |
| SQLite | Patient Database |
| ReportLab | PDF Generation |
| PyMuPDF | PDF Preview & Text/Scan Extraction |
| pywin32 | Windows Printing |
| PyInstaller | EXE Packaging |

---

## 📁 Project Structure

```text
Lab-report-extractor/
│
├── app.py
├── lab_database.py
├── lab_ocr.py
├── lab_values.py
│
├── templates_config.json
├── lab_results.db
├── login_session.json        # يُنشأ عند تفعيل «البقاء متصلاً» (جلسة محلية مشفرة)
├── ui_zoom.json              # نسبة تكبير الواجهة المحفوظة لهذا الجهاز
│
├── build.bat
├── installer.iss
├── requirements.txt
│
├── PORTABLE_README.txt
├── .gitignore
└── README.md
```

### Core Modules

- **app.py:** Main application, GUI, and application logic.
- **lab_database.py:** Database management, authentication, and patient records.
- **lab_ocr.py:** Image processing and OCR extraction pipeline.
- **lab_values.py:** Medical values and reference range processing.
- **templates_config.json:** Custom analysis templates and extraction settings.

---

## 🚀 Installation & Setup

### Requirements
- Windows 10/11
- Python 3.12
- Required dependencies listed in `requirements.txt`

### 1. Clone the Repository

```bash
git clone YOUR_REPOSITORY_URL
cd Lab-report-extractor
```

### 2. Create a Virtual Environment

```powershell
python -m venv .venv
```

### 3. Install Dependencies

```powershell
.\.venv\Scripts\pip install -r requirements.txt
```

### 4. Run the Application

```powershell
.\.venv\Scripts\python app.py
```

---

## 📦 Building the Windows Application

The project includes a ready-to-use `build.bat` script for packaging the application.

Run:

```powershell
.\build.bat
```

The build process generates:

| Output | Description |
|---|---|
| `dist\LabSync\` | Standalone application folder |
| `LabSync-Portable.zip` | Portable version |
| `installer\LabSync-Setup.exe` | Windows installer (when `installer.iss` is available) |

**Installer Features:**
- Supports Arabic and English.
- Installs without administrator privileges.
- Creates Start Menu and optional Desktop shortcuts.
- Includes an uninstaller.
- Preserves user data and settings during updates or removal.

The installer uses Inno Setup, which can be downloaded from:

https://jrsoftware.org/isdl.php

---

## 🔐 Security & Important Notes

- Patient records and test results are stored locally in SQLite.
- Database records use a shared, readable JSON-based storage format rather than Windows DPAPI encryption, allowing access across different Windows devices and accounts.
- Passwords are securely hashed using PBKDF2-SHA256.
- Database files and backups contain readable patient information. Restrict access to authorized users.
- Older databases encrypted with Windows DPAPI must first be migrated on their original Windows device/account before being transferred to another device.
- Always maintain regular backups of the database and configuration files.
- The Windows installer is not digitally signed, so Windows SmartScreen may display a warning on first launch.

---

## 📌 Project Goals

The goal of this project is to simplify laboratory workflows by combining:

- Automated medical data extraction.
- Flexible laboratory-specific templates.
- Reliable patient record management.
- Professional medical reporting.
- Efficient printing and backup workflows.

**Lab Report Extractor** brings these processes together in one desktop application, reducing manual data entry and helping organize laboratory reporting.

---

*Built with Python 🐍*