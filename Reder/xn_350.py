from datetime import datetime
from pathlib import Path
import re
import sys
import traceback

BASE_DIR = (
    Path(sys.executable).resolve().parent
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parent
)
RESULTS_DIR = BASE_DIR / "Results"
CRASH_LOG = BASE_DIR / "xn350_crash.log"

DEFAULT_PORT = "COM11"
BAUDRATE = 9600
TIMEOUT = 1.0

ENQ = b"\x05"
ACK = b"\x06"
EOT = b"\x04"
STX = b"\x02"
ETX = b"\x03"
ETB = b"\x17"
CR = b"\x0d"
LF = b"\x0a"

CBC_NAMES = {
    "WBC": "كريات الدم البيضاء",
    "RBC": "كريات الدم الحمراء",
    "HGB": "الهيموغلوبين",
    "HCT": "الهيماتوكريت",
    "MCV": "متوسط حجم الكرية",
    "MCH": "متوسط هيموغلوبين الكرية",
    "MCHC": "تركيز هيموغلوبين الكرية",
    "PLT": "الصفائح الدموية",
    "NEUT%": "المتعادلة %",
    "LYMPH%": "اللمفاوية %",
    "MONO%": "وحيدة النواة %",
    "EO%": "الحمضية %",
    "BASO%": "القاعدية %",
    "NEUT#": "المتعادلة #",
    "LYMPH#": "اللمفاوية #",
    "MONO#": "وحيدة النواة #",
    "EO#": "الحمضية #",
    "BASO#": "القاعدية #",
    "IG%": "غير الناضجة %",
    "IG#": "غير الناضجة #",
    "RDW-SD": "تباين حجم RBC (SD)",
    "RDW-CV": "تباين حجم RBC (CV)",
    "PDW": "تباين حجم PLT",
    "MPV": "متوسط حجم PLT",
    "P-LCR": "الصفائح الكبيرة %",
    "PCT": "نسبة الصفائح الكلية",
}

FLAGS = {"N": "طبيعي", "L": "منخفض", "H": "مرتفع", "": "-"}


def configure_console() -> None:
  try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
  except Exception:
    pass


def extract_case_name(raw_patient: str, sample_id: str) -> str:
  parts = [p.strip() for p in raw_patient.split("^") if p.strip()]
  case_name = parts[0] if parts else (sample_id.strip() or "case")
  case_name = re.sub(r'[\\/*?:"<>|]+', "_", case_name).strip(" .")
  return case_name or "case"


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


def parse_results(frames: list[bytes]) -> dict:
  data = {"case": "", "results": []}
  records: list[str] = []
  buf_str = ""

  for frame in frames:
    is_etb = ETB in frame
    clean = (
        frame.replace(STX, b"")
        .replace(ETX, b"")
        .replace(ETB, b"")
        .replace(CR, b"")
        .replace(LF, b"")
        .decode("latin1", errors="replace")
        .strip()
    )
    if len(clean) >= 3 and clean[-2:].isalnum():
      clean = clean[:-2]
    if clean and clean[0].isdigit():
      clean = clean[1:]

    buf_str += clean
    if not is_etb:
      if buf_str:
        records.append(buf_str)
        buf_str = ""

  if buf_str:
    records.append(buf_str)

  raw_patient = ""
  sample_id = ""

  for rec in records:
    fields = rec.split("|")
    rtype = fields[0].strip() if fields else ""

    if rtype == "O" and len(fields) > 3:
      sample_id = fields[2].strip()
      raw_patient = fields[3].strip()
    elif rtype == "R" and len(fields) > 6:
      code = next(
          (
              p.strip()
              for p in fields[2].split("^")
              if p.strip() and not p.strip().isdigit()
          ),
          "",
      )
      val = fields[3].strip()
      unit = fields[4].strip()
      flag = fields[6].strip()

      if code in CBC_NAMES and val:
        data["results"].append({
            "code": code,
            "name": CBC_NAMES[code],
            "value": val,
            "unit": unit,
            "status": FLAGS.get(flag, flag),
        })

  data["case"] = extract_case_name(raw_patient, sample_id)
  return data


def build_output_text(data: dict) -> str:
  lines = [
      f"الحالة: {data['case']}",
      f"التاريخ: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
      "-" * 60,
      f"{'التحليل':<10} | {'القيمة':<8} | {'الوحدة':<10} | {'الحالة':<8} | البيان",
      "-" * 60,
  ]
  for r in data["results"]:
    lines.append(
        f"{r['code']:<10} | {r['value']:<8} | {r['unit']:<10} | "
        f"{r['status']:<8} | {r['name']}"
    )
  return "\n".join(lines)


def run() -> None:
  import serial

  RESULTS_DIR.mkdir(parents=True, exist_ok=True)
  port = choose_port()
  frames: list[bytes] = []
  active = False

  with serial.Serial(
      port=port,
      baudrate=BAUDRATE,
      bytesize=serial.EIGHTBITS,
      parity=serial.PARITY_NONE,
      stopbits=serial.STOPBITS_ONE,
      timeout=TIMEOUT,
  ) as ser:
    print(f"جاري الاستماع على {port}...")
    print(f"سيتم حفظ النتائج في المجلد: {RESULTS_DIR}")
    while True:
      b = ser.read(1)
      if not b:
        continue

      if b == ENQ:
        active = True
        frames.clear()
        ser.write(ACK)
      elif b == STX:
        pkt = bytearray(b)
        while True:
          nxt = ser.read(1)
          if not nxt:
            break
          pkt.extend(nxt)
          if nxt in (ETX, ETB):
            pkt.extend(ser.read(4))
            if active:
              frames.append(bytes(pkt))
            ser.write(ACK)
            break
      elif b == EOT:
        if active and frames:
          RESULTS_DIR.mkdir(parents=True, exist_ok=True)
          parsed = parse_results(frames)
          report = build_output_text(parsed)
          out_file = RESULTS_DIR / f"{parsed['case']}.txt"
          out_file.write_text(report + "\n", encoding="utf-8")
          print("\n" + report)
          print(f"\nتم حفظ الملف: {out_file}")
        active = False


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