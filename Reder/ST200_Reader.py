from datetime import datetime
from pathlib import Path
import re
import sys
import time
import traceback

BASE_DIR = (
    Path(sys.executable).resolve().parent
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parent
)
RESULTS_DIR = BASE_DIR / "Results"
CRASH_LOG = BASE_DIR / "st200_crash.log"

DEFAULT_PORT = "COM12"
BAUDRATE = 9600
IDLE_DONE_SECONDS = 1.5

PARAM_NAMES = {
    "pH": "درجة الحموضة في الدم",
    "pCO2": "الضغط الجزئي لثاني أكسيد الكربون",
    "pO2": "الضغط الجزئي للأكسجين",
    "cHCO3[p]": "تركيز البيكربونات المحسوب",
    "cTCO2[p]": "إجمالي ثاني أكسيد الكربون المحسوب",
    "Hct": "نسبة الهيماتوكريت",
    "SO2": "نسبة تشبع الأكسجين",
    "Hb": "الهيموغلوبين",
    "Na": "الصوديوم",
    "K": "البوتاسيوم",
    "iCa": "الكالسيوم المتأين",
    "nCa": "الكالسيوم المتأين المعدّل للـ pH",
    "TCa": "إجمالي الكالسيوم المحسوب",
    "pO2%": "نسبة الأكسجين المحسوبة",
    "BE": "فائض القاعدة في الدم",
    "BE-ECF": "فائض القاعدة في السائل خارج الخلايا",
    "A": "الضغط السنخي للأكسجين",
    "AaDO2": "فرق الضغط السنخي الشرياني للأكسجين",
    "a/A": "نسبة الضغط الشرياني إلى السنخي للأكسجين",
    "pH[TC]": "الحموضة المصححة بالحرارة",
    "pCO2[TC]": "ضغط ثاني أكسيد الكربون المصحح بالحرارة",
    "pO2[TC]": "ضغط الأكسجين المصحح بالحرارة",
}

RESULT_SECTION_HEADERS = (
    "blood gas",
    "hematocrit",
    "electrolytes",
    "calculated parameters",
    "alveolar oxygen",
)


def configure_console() -> None:
  try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
  except Exception:
    pass


def sanitize_filename(name: str) -> str:
  cleaned = re.sub(r'[\\/*?:"<>|]+', "_", name.strip())
  cleaned = re.sub(r"\s+", "_", cleaned).strip(" .")
  return cleaned


def choose_port() -> str:
  from serial.tools import list_ports

  ports = list(list_ports.comports())
  print("\nالمنافذ المتاحة:")
  for p in ports:
    print(f"  - {p.device} ({p.description})")

  val = input(f"اختر رقم المنفذ (Enter = {DEFAULT_PORT}): ").strip()
  if not val:
    return DEFAULT_PORT
  if val.isdigit():
    return f"COM{int(val)}"
  upper = val.upper()
  return upper if upper.startswith("COM") else f"COM{upper}"


def clean_stream_text(raw_bytes: bytes) -> str:
  text = raw_bytes.decode("cp1252", errors="replace")
  text = text.replace("\xf8", "°")
  text = re.sub(r"\x1b[\x00-\x1f]?", "", text)
  text = text.replace("\x0e", "").replace("\x0f", "").replace("\r", "")
  text = "".join(ch for ch in text if ord(ch) != 0xB0)
  return text


def extract_device_case_name(lines: list[str]) -> str:
  for line in lines:
    if line.lower().startswith("name"):
      parts = line.split(":", 1)
      if len(parts) == 2 and parts[1].strip():
        return sanitize_filename(parts[1].strip()) or "case"

  for line in lines:
    if line.lower().startswith("patient id"):
      parts = line.split(":", 1)
      if len(parts) == 2 and parts[1].strip():
        return sanitize_filename(parts[1].strip()) or "case"

  for line in lines:
    if "sample test no" in line.lower():
      parts = line.split(":", 1)
      if len(parts) == 2 and parts[1].strip():
        return f"sample_{sanitize_filename(parts[1].strip())}"

  return "case"


def parse_st200_text(cleaned_text: str, manual_case_name: str = "") -> dict:
  raw_lines = [ln.strip() for ln in cleaned_text.splitlines()]
  non_empty = [ln for ln in raw_lines if ln and not re.fullmatch(r"-+", ln)]
  device_case = extract_device_case_name(non_empty)
  case_name = (
      sanitize_filename(manual_case_name)
      if manual_case_name.strip()
      else device_case
  )

  header_meta = []
  rows = []
  in_results_section = False

  meta_keys = (
      "st-200",
      "sample test no",
      "date-time",
      "sample type",
      "patient id",
      "name",
      "gender",
      "age",
      "department",
      "hospital name",
      "fio2",
      "pat. temp",
      "tref =",
  )

  for ln in non_empty:
    low = ln.lower()
    if any(low.startswith(k) for k in meta_keys):
      header_meta.append(ln)
      continue

    if any(low.startswith(h) for h in RESULT_SECTION_HEADERS):
      in_results_section = True
      continue

    if low.startswith(("result", "sample mv")):
      continue

    if not in_results_section:
      continue

    m = re.match(
        r"^([A-Za-z0-9_%\[\]/]+)\s+([^\s]+)\s*(.*)$",
        ln,
    )
    if m:
      code = m.group(1).strip()
      val = m.group(2).strip()
      rest = re.sub(r"\s+", " ", m.group(3).strip())
      if code in PARAM_NAMES:
        rows.append({
            "code": code,
            "name": PARAM_NAMES[code],
            "value": val,
            "extra": rest,
        })

  return {
      "case": case_name or "case",
      "device_case": device_case,
      "meta": header_meta,
      "rows": rows,
  }


def format_report(parsed: dict) -> str:
  lines = [
      f"الحالة: {parsed['case']}",
      f"تاريخ الاستخراج: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
      "-" * 68,
  ]
  for m in parsed["meta"]:
    lines.append(m)
  lines.append("-" * 68)
  lines.append(f"{'الرمز':<10} | {'القيمة':<8} | {'التفاصيل':<22} | البيان")
  lines.append("-" * 68)
  for r in parsed["rows"]:
    lines.append(
        f"{r['code']:<10} | {r['value']:<8} | {r['extra']:<22} | {r['name']}"
    )
  return "\n".join(lines)


def run() -> None:
  import serial

  RESULTS_DIR.mkdir(parents=True, exist_ok=True)
  port = choose_port()
  manual_name = input(
      "أدخل اسم الحالة لحفظ الملف (أو اضغط Enter لاستخدام اسم الحالة من الجهاز): "
  ).strip()

  buf = bytearray()
  last_rx_time: float | None = None

  with serial.Serial(
      port=port,
      baudrate=BAUDRATE,
      bytesize=serial.EIGHTBITS,
      parity=serial.PARITY_NONE,
      stopbits=serial.STOPBITS_ONE,
      timeout=0.2,
  ) as ser:
    print(f"جاري الاستماع على {port}...")
    print(f"سيتم حفظ النتائج في المجلد: {RESULTS_DIR}")
    while True:
      chunk = ser.read(256)
      if chunk:
        buf.extend(chunk)
        last_rx_time = time.monotonic()
      elif buf and last_rx_time is not None:
        if (time.monotonic() - last_rx_time) >= IDLE_DONE_SECONDS:
          RESULTS_DIR.mkdir(parents=True, exist_ok=True)
          cleaned = clean_stream_text(bytes(buf))
          parsed = parse_st200_text(cleaned, manual_name)
          report = format_report(parsed)
          out_file = RESULTS_DIR / f"{parsed['case']}.txt"
          out_file.write_text(report + "\n", encoding="utf-8")
          print("\n" + report)
          print(f"\nتم حفظ الملف: {out_file}")
          buf.clear()
          last_rx_time = None


def main() -> None:
  configure_console()
  try:
    run()
  except KeyboardInterrupt:
    print("\nتم الإيقاف.")
  except Exception:
    err = traceback.format_exc()
    print(err)
    with CRASH_LOG.open("a", encoding="utf-8") as f:
      f.write(f"\n=== {datetime.now().isoformat()} ===\n{err}\n")
    input("اضغط Enter للخروج...")


if __name__ == "__main__":
  main()