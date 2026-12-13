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
RAW_DIR = RESULTS_DIR / "raw"
CRASH_LOG = BASE_DIR / "vidas_crash.log"

DEFAULT_PORT = "COM6"
BAUDRATE = 9600
TIMEOUT = 1.0

ENQ = b"\x05"
ACK = b"\x06"
EOT = b"\x04"
STX = b"\x02"
GS = b"\x1d"


def configure_console() -> None:
  try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
  except Exception:
    pass


def sanitize_case_name(name: str) -> str:
  cleaned = re.sub(r'[\\/*?:"<>|]+', "_", name.strip())
  cleaned = re.sub(r"\s+", " ", cleaned).strip(" .")
  return cleaned or "case"


def choose_port() -> str:
  from serial.tools import list_ports

  ports = list(list_ports.comports())
  print("\nAvailable ports:")
  for p in ports:
    print(f"  - {p.device} ({p.description})")

  val = input(f"Select port number (Enter = {DEFAULT_PORT}): ").strip()
  if not val:
    return DEFAULT_PORT
  if val.isdigit():
    return f"COM{int(val)}"
  upper = val.upper()
  return upper if upper.startswith("COM") else f"COM{upper}"


def split_value_unit(raw_val: str) -> tuple[str, str]:
  """'1.25 uIU/ml' -> ('1.25', 'uIU/ml'), '<0.05 ng/ml' -> ('<0.05', 'ng/ml')"""
  val = raw_val.strip()
  m = re.match(r"^((?:[<>]=?\s*)?-?\d+(?:[.,]\d+)?)\s*(.*)$", val)
  if m:
    return m.group(1).strip(), m.group(2).strip()
  return val, ""


def parse_vidas_frames(frames: list[bytes]) -> list[dict]:
  """Return one dict per case, each with its list of tests."""
  payload = bytearray()
  for frame in frames:
    body = frame[1:] if frame.startswith(STX) else frame
    payload.extend(body.split(GS, 1)[0])

  text = payload.decode("latin1", errors="replace")
  # VIDAS inserts RS every 80 characters, even in the middle of a value,
  # so RS and other control characters are removed and never split a field.
  text = re.sub(r"[\x00-\x1f]", "", text)

  cases: dict[str, dict] = {}
  header: dict[str, str] = {}
  result: dict[str, str] = {}

  def flush() -> None:
    value = result.get("qn", "")
    comment = result.get("ql", "")
    if value or comment:
      name = header.get("ci") or "case"
      case = cases.setdefault(name, {
          "case": sanitize_case_name(name),
          "instrument": header.get("id", ""),
          "test_date": header.get("td", ""),
          "test_time": header.get("tt", ""),
          "tests": [],
      })
      number, unit = split_value_unit(value)
      unit = unit or result.get("y3", "")
      case["tests"].append({
          "test": result.get("rn") or result.get("rt") or "TEST",
          "value": number or "-",
          "comment": comment or "-",
          "unit": unit or "-",
      })
      case["test_date"] = case["test_date"] or header.get("td", "")
      case["test_time"] = case["test_time"] or header.get("tt", "")
    result.clear()

  for token in text.split("|"):
    tok = token.strip()
    if len(tok) < 2:
      continue
    low = tok.lower()
    key, data = low[:2], tok[2:].strip()

    if key == "mt":  # new message: forget the previous patient
      flush()
      header.clear()
    elif key in ("ci", "id", "td", "tt"):
      header[key] = data
    elif key in ("rt", "rn", "qn", "ql"):
      # a repeated field means the next test has started
      if key in result or (key in ("rt", "rn") and ("qn" in result or "ql" in result)):
        flush()
      result[key] = data
    elif key == "y3":  # unit
      result["y3"] = data

  flush()
  return list(cases.values())


def build_report_text(info: dict) -> str:
  lines = [
      f"Case: {info['case']}",
      f"Extracted: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
  ]
  if info["instrument"]:
    lines.append(f"Instrument: {info['instrument']}")
  if info["test_date"] or info["test_time"]:
    lines.append(f"Run Date/Time: {info['test_date']} {info['test_time']}".strip())

  keys = ("test", "value", "comment", "unit")
  titles = ("Test", "Result", "Comment", "Unit")
  widths = [
      max([len(title)] + [len(t[key]) for t in info["tests"]])
      for key, title in zip(keys, titles)
  ]

  def row(cells) -> str:
    return " | ".join(c.ljust(w) for c, w in zip(cells, widths)).rstrip()

  line = "-" * (sum(widths) + 9)
  lines += [line, row(titles), line]
  lines += [row([t[k] for k in keys]) for t in info["tests"]]
  return "\n".join(lines)


def normalize_report_body(report: str) -> str:
  lines = []
  for ln in report.splitlines():
    if ln.startswith("Extracted:") or ln.startswith("Date:"):
      continue
    lines.append(ln.strip())
  return "\n".join(lines).strip()


def save_or_append_report(out_file: Path, report: str) -> str:
  new_body = normalize_report_body(report)

  if not out_file.exists():
    out_file.write_text(report + "\n", encoding="utf-8")
    return "created"

  existing_text = out_file.read_text(encoding="utf-8", errors="replace")
  for block in existing_text.split("=" * 64):
    if block.strip() and normalize_report_body(block) == new_body:
      return "duplicate_skipped"

  separator = "\n\n" + ("=" * 64) + "\n\n"
  with out_file.open("a", encoding="utf-8") as f:
    f.write(separator + report + "\n")
  return "appended"


def save_raw(frames: list[bytes]) -> Path:
  """Keep the exact bytes from the instrument, for troubleshooting."""
  RAW_DIR.mkdir(parents=True, exist_ok=True)
  raw_file = RAW_DIR / f"{datetime.now():%Y%m%d_%H%M%S_%f}.txt"
  raw_file.write_text("\n".join(repr(f) for f in frames), encoding="utf-8")
  return raw_file


def process_message(frames: list[bytes]) -> None:
  raw_file = save_raw(frames)
  cases = parse_vidas_frames(frames)
  if not cases:
    print(f"\nNo results recognised. Raw data: {raw_file}")
    return

  for info in cases:
    report = build_report_text(info)
    out_file = RESULTS_DIR / f"{info['case']}.txt"
    status = save_or_append_report(out_file, report)
    print("\n" + report)
    if status == "created":
      print(f"\nSaved file: {out_file}")
    elif status == "appended":
      print(f"\nAppended new result to: {out_file}")
    else:
      print(f"\nSkipped exact duplicate result: {out_file}")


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
    print(f"Listening on {port}...")
    print(f"Saving results to: {RESULTS_DIR}")
    while True:
      b = ser.read(1)
      if not b:
        continue

      if b == ENQ:
        if not active:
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
          if nxt == GS:
            pkt.extend(ser.read(2))
            if active:
              frames.append(bytes(pkt))
            ser.write(ACK)
            break
      elif b == EOT:
        if active and frames:
          RESULTS_DIR.mkdir(parents=True, exist_ok=True)
          process_message(frames)
        active = False


def main() -> None:
  configure_console()
  try:
    run()
  except KeyboardInterrupt:
    print("\nStopped.")
  except Exception:
    err = traceback.format_exc()
    print(err)
    with CRASH_LOG.open("a", encoding="utf-8") as f:
      f.write(f"\n=== {datetime.now().isoformat()} ===\n{err}\n")
    input("Press Enter to exit...")


if __name__ == "__main__":
  main()