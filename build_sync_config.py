# -*- coding: utf-8 -*-
"""Build helper (called by build.bat, never imported by the app).

Keeps the shared-database path inside the packaged templates_config.json.
If the project-root config has a db_path, it is copied to dist/LabReport so a
build never ships with an empty/local database path by accident. Template
contents are left untouched (the app upgrades missing templates on first run).
"""
import json
import os
import sys

SRC = "templates_config.json"
DST = os.path.join("dist", "LabReport", "templates_config.json")


def _read_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def main() -> int:
    if not os.path.exists(DST):
        print("[build] packaged config not found, nothing to sync.")
        return 0

    try:
        dst_data = _read_json(DST)
    except Exception as exc:
        print(f"[build] packaged config is not valid JSON: {exc}")
        return 1
    if not isinstance(dst_data, dict):
        print("[build] packaged config is not a JSON object.")
        return 1

    src_data = {}
    if os.path.exists(SRC):
        try:
            src_data = _read_json(SRC)
        except Exception as exc:
            print(f"[build] project config is not valid JSON: {exc}")
            return 1

    db_path = ""
    if isinstance(src_data, dict):
        db_path = str(src_data.get("db_path") or "").strip()

    if not db_path:
        print("[build] project config has no db_path; packaged config kept as is.")
        return 0

    dst_db = str(dst_data.get("db_path") or "").strip()
    if dst_db:
        if dst_db != db_path:
            print("[build] WARNING: packaged config already has a different db_path; kept it.")
            print(f"[build]   packaged: {dst_db}")
            print(f"[build]   project : {db_path}")
        else:
            print("[build] packaged db_path already up to date.")
        return 0

    dst_data["db_path"] = db_path
    tmp = DST + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(dst_data, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, DST)
    print("[build] db_path synced into the packaged config.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
