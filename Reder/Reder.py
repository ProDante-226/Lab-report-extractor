import argparse
from datetime import datetime
from pathlib import Path
import sys
import time
import traceback

BASE_DIR = Path(
    sys.executable).resolve().parent if getattr(
        sys, "frozen", False) else Path(__file__).resolve().parent
RAW_LOG_PATH = BASE_DIR / "xn350_com10_raw.log"
CRASH_LOG_PATH = BASE_DIR / "xn350_crash.log"

DEFAULT_PORT = "COM10"
BAUDRATE = 9600
TIMEOUT = 0.2

ENQ = b"\x05"
ACK = b"\x06"
NAK = b"\x15"
EOT = b"\x04"
STX = b"\x02"
ETX = b"\x03"
ETB = b"\x17"
CR = b"\x0d"
LF = b"\x0a"


def pause_exit(code: int = 0) -> None:
  try:
    sys.stdout.flush()
    sys.stderr.flush()
  except Exception:
    pass
  try:
    input("\nاضغط Enter لإغلاق النافذة...")
  except EOFError:
    time.sleep(3)
  sys.exit(code)


def write_crash_log(text: str) -> None:
  try:
    with CRASH_LOG_PATH.open("a", encoding="utf-8") as f:
      f.write(f"\n=== {datetime.now().isoformat()} ===\n{text}\n")
  except Exception:
    pass


def log_raw(direction: str, data: bytes) -> None:
  if not data:
    return
  try:
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
    with RAW_LOG_PATH.open("a", encoding="utf-8") as f:
      f.write(f"[{ts}] {direction} HEX={data.hex(' ')} ASCII={data!r}\n")
  except Exception:
    pass


def verify_checksum(frame_body: bytes, cs_bytes: bytes) -> bool:
  if len(cs_bytes) != 2:
    return False
  try:
    expected = sum(frame_body) % 256
    received = int(cs_bytes.decode("ascii"), 16)
    return expected == received
  except Exception:
    return False


def parse_records(records: list[str]) -> None:
  sample_id = "غير معروف"
  results: list[tuple[str, str, str, str]] = []

  for rec in records:
    line = rec.strip("\r\n ")
    if not line:
      continue
    parts = line.split("|")
    rec_type = parts[0]

    if rec_type == "O":
      if len(parts) > 2 and parts[2].strip():
        sample_id = parts[2].strip().split("^")[0]
    elif rec_type == "R":
      test_name = parts[2].strip().split("^")[-1] if len(parts) > 2 else "?"
      val = parts[3].strip() if len(parts) > 3 else ""
      unit = parts[4].strip() if len(parts) > 4 else ""
      flag = parts[6].strip() if len(parts) > 6 else ""
      if test_name or val:
        results.append((test_name, val, unit, flag))

  if results or sample_id != "غير معروف":
    print("\n=== نتيجة مستلمة من Sysmex XN-350 ===")
    print(f"رقم العينة: {sample_id}")
    for name, val, unit, flag in results:
      flag_txt = f" [{flag}]" if flag else ""
      print(f"  {name}: {val} {unit}{flag_txt}".rstrip())
    print("=" * 42)


def choose_port_interactive(
    available_ports: list[tuple[str, str]],
) -> str:
  print("\n[*] المنافذ التسلسلية المتاحة حالياً:")
  if available_ports:
    for dev, desc in available_ports:
      print(f"  - {dev} ({desc})")
  else:
    print("  لا توجد منافذ COM متاحة حالياً.")

  print(
      f"  اكتب رقم المنفذ مباشرة (مثال: 3 لفتح COM3 أو 10 لفتح COM10)، أو"
      f" اكتب الاسم كاملاً مثل COM11، أو اضغط Enter لاستخدام {DEFAULT_PORT}:"
  )
  user_choice = input("> ").strip()

  if not user_choice:
    return DEFAULT_PORT

  if user_choice.isdigit():
    return f"COM{int(user_choice)}"

  port_upper = user_choice.upper()
  if not port_upper.startswith("COM"):
    return f"COM{port_upper}"

  return port_upper


def parse_args() -> argparse.Namespace:
  parser = argparse.ArgumentParser(
      description="قارئ بيانات Sysmex XN-350 عبر منفذ COM"
  )
  parser.add_argument(
      "--port",
      "-p",
      help="اسم المنفذ مثل COM10 أو COM11",
  )
  parser.add_argument(
      "--choose",
      "-c",
      default=True,
      action="store_true",
      help="عرض قائمة المنافذ المتاحة للاختيار منها عند التشغيل",
  )
  return parser.parse_args()


def run_reader(selected_port: str | None, interactive_choose: bool) -> None:
  try:
    import serial
    from serial.tools import list_ports
  except Exception as exc:
    raise RuntimeError(
        "مكتبة pyserial غير متاحة في البيئة الحالية. ثبّتها بالأمر: python -m"
        " pip install pyserial"
    ) from exc

  ports_info = [(p.device, p.description) for p in list_ports.comports()]
  ports_names = [dev for dev, _ in ports_info]
  print(
      f"[*] المنافذ المتاحة حالياً: {ports_names if ports_names else 'لا يوجد'}"
  )

  if selected_port:
    target_port = selected_port.strip().upper()
  elif interactive_choose:
    target_port = choose_port_interactive(ports_info)
  else:
    target_port = DEFAULT_PORT

  print(f"[*] محاولة فتح {target_port} بسرعة {BAUDRATE} (8N1)...")
  print(f"[*] ملف السجل الخام: {RAW_LOG_PATH}")

  ser = serial.Serial(
      port=target_port,
      baudrate=BAUDRATE,
      bytesize=serial.EIGHTBITS,
      parity=serial.PARITY_NONE,
      stopbits=serial.STOPBITS_ONE,
      timeout=TIMEOUT,
  )

  rx_buf = bytearray()
  plain_buf = bytearray()
  records: list[str] = []
  in_session = False

  print(
      f"[+] تم فتح {target_port} بنجاح. بانتظار بيانات XN-350 (Ctrl+C"
      " للإيقاف)..."
  )

  try:
    while True:
      chunk = ser.read(256)
      if not chunk:
        continue

      log_raw("RX", chunk)
      rx_buf.extend(chunk)
      plain_buf.extend(chunk)

      while LF in plain_buf:
        idx_lf = plain_buf.index(LF)
        raw_line = bytes(plain_buf[: idx_lf + 1])
        del plain_buf[: idx_lf + 1]
        text_line = raw_line.decode("latin1", errors="replace").strip()
        if text_line.startswith(("H|", "P|", "O|", "R|", "L|")):
          parse_records([text_line])

      while rx_buf:
        first_byte = bytes([rx_buf[0]])

        if first_byte == ENQ:
          del rx_buf[0]
          in_session = True
          records.clear()
          ser.write(ACK)
          log_raw("TX", ACK)
          print("[<] استلم ENQ وأرسل ACK")
          continue

        if first_byte == EOT:
          del rx_buf[0]
          print("[<] استلم EOT")
          if records:
            parse_records(records)
            records.clear()
          in_session = False
          continue

        if first_byte != STX:
          del rx_buf[0]
          continue

        end_idx = -1
        for i in range(1, len(rx_buf)):
          if rx_buf[i] in (ETX[0], ETB[0]):
            end_idx = i
            break

        if end_idx == -1 or len(rx_buf) < end_idx + 5:
          break

        cs_bytes = bytes(rx_buf[end_idx + 1 : end_idx + 3])
        crlf_bytes = bytes(rx_buf[end_idx + 3 : end_idx + 5])

        if crlf_bytes != (CR + LF):
          del rx_buf[0]
          continue

        frame_body = bytes(rx_buf[1 : end_idx + 1])
        del rx_buf[: end_idx + 5]

        if verify_checksum(frame_body, cs_bytes):
          if in_session:
            ser.write(ACK)
            log_raw("TX", ACK)
          msg_text = frame_body[1:-1].decode("latin1", errors="replace")
          records.append(msg_text)
        else:
          if in_session:
            ser.write(NAK)
            log_raw("TX", NAK)
          print("[!] خطأ Checksum في إطار ASTM، تم إرسال NAK")
  finally:
    if ser.is_open:
      ser.close()
      print(f"\n[*] تم إغلاق {target_port}.")


def main() -> None:
  try:
    args = parse_args()
    run_reader(args.port, args.choose)
  except KeyboardInterrupt:
    print("\n[!] تم إيقاف البرنامج بواسطة المستخدم.")
  except Exception:
    err_details = traceback.format_exc()
    print("\n[X] حدث خطأ ومنع التشغيل:")
    print(err_details)
    write_crash_log(err_details)
  pause_exit(0)


if __name__ == "__main__":
  main()