# -*- coding: utf-8 -*-
"""تشفير اختياري لبيانات السجلات: يعمل فقط عند وجود labsync.key بجوار البرنامج.
python lab_crypto.py newkey            إنشاء المفتاح
python lab_crypto.py encrypt PATH.db   تشفير السجلات القديمة (مع نسخة قبل التشفير)
"""
import os, sys, sqlite3

PREFIX = "enc1:"
KEY_FILE = os.path.join(os.path.dirname(os.path.abspath(
    sys.executable if getattr(sys, "frozen", False) else __file__)), "labsync.key")

def _cipher():
    from cryptography.fernet import Fernet
    with open(KEY_FILE, "rb") as f:
        return Fernet(f.read().strip())

def encrypt(text):
    if not os.path.exists(KEY_FILE):
        return text
    return PREFIX + _cipher().encrypt(text.encode("utf-8")).decode("ascii")

def decrypt(text):
    return _cipher().decrypt(text[len(PREFIX):].encode("ascii")).decode("utf-8")

def check(conn):
    """يوقف التشغيل إذا كان المفتاح ناقصًا أو خاطئًا، حتى لا تظهر السجلات فارغة ثم يُكتب فوقها."""
    row = conn.execute("SELECT secure_blob FROM reports WHERE secure_blob LIKE 'enc1:%' ORDER BY id DESC LIMIT 1").fetchone()
    if row:
        try:
            decrypt(row[0])
        except Exception as exc:
            raise RuntimeError(f"قاعدة البيانات مشفرة والمفتاح مفقود أو خاطئ: {KEY_FILE}") from exc

def encrypt_database(path):
    if not os.path.exists(KEY_FILE) or not os.path.exists(path):
        raise SystemExit("المفتاح أو قاعدة البيانات غير موجود.")
    conn = sqlite3.connect(path, timeout=30)
    backup = sqlite3.connect(path + ".before-encrypt", timeout=30)
    if backup.execute("SELECT count(*) FROM sqlite_master").fetchone()[0]:
        raise SystemExit("توجد نسخة before-encrypt سابقة؛ انقلها أولًا.")
    conn.backup(backup); backup.close()
    check(conn)
    count = 0
    with conn:
        conn.execute("BEGIN IMMEDIATE")
        for rid, blob in conn.execute("SELECT id,secure_blob FROM reports").fetchall():
            if not blob or blob.startswith((PREFIX, "dpapi1:")):
                continue
            secret = encrypt(blob)
            assert decrypt(secret) == blob
            conn.execute("UPDATE reports SET secure_blob=? WHERE id=?", (secret, rid))
            count += 1
    conn.close()
    print("تم تشفير", count, "سجل")

if __name__ == "__main__":
    if sys.argv[1:] == ["newkey"]:
        from cryptography.fernet import Fernet
        with open(KEY_FILE, "xb") as f:
            f.write(Fernet.generate_key())
        print("احتفظ بنسخة من المفتاح خارج الجهاز:", KEY_FILE)
    elif len(sys.argv) == 3 and sys.argv[1] == "encrypt":
        encrypt_database(sys.argv[2])
    else:
        print(__doc__)
