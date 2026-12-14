# -*- coding: utf-8 -*-
"""وحدة التحاليل: طبقة وسيطة فوق tests_catalog.py.

كل تحليل ينتمي إلى وحدة (Hematology / Chemistry / ...)، ونوعه إما:
- single: تحليل فردي يُضاف إلى سجل الوحدة.
- panel: مجموعة تحاليل تُحفظ في سجل مستقل تحت وحدتها.
"""
from __future__ import annotations

import re
from typing import Any

from tests_catalog import LAB_CATALOG

UNIT_NAMES: list[str] = list(LAB_CATALOG.keys())

_LEGACY_UNITS = {
    "صورة الدم الكاملة (CBC)": "Hematology",
    "كيمياء الدم (Chemistry)": "Chemistry",
    "السيولة (Coagulation)": "Coagulation",
    "غازات الدم (ABG)": "Chemistry",
    "الفيروسات (Virology)": "Virology",
    "المزارع والحساسية (Culture & Sensitivity)": "Bacteriology",
    "تحليل البول (Urine Analysis)": "Microbiology",
    "الأورام والهرمونات (Tumors & Hormones)": "Hormones&Tumers",
}

# أسماء القوالب القديمة التي تقابل مجموعة جديدة معروفة.
_LEGACY_PANELS = {
    "صورة الدم الكاملة (CBC)": "Complete Blood Picture (CBC)",
    "غازات الدم (ABG)": "ABG Blood Gases",
    "تحليل البول (Urine Analysis)": "Complete Urine Analysis",
}

_LEGACY_PANELS_BY_CANON = {}
_LEGACY_UNITS_BY_CANON = {}

_UNIT_REPORT_TITLES = {
    "Hematology": "Hematology Report",
    "Chemistry": "Clinical Chemistry Report",
    "Virology": "Virology Report",
    "Coagulation": "Blood Coagulation Test",
    "Bacteriology": "Culture & Sensitivity Report",
    "Pathology": "Pathology Report",
    "Serology": "Serology Report",
    "Hormones&Tumers": "Tumors & Hormones Report",
    "Imm.Histo": "Immunohistochemistry Report",
    "Immunology2": "Immunology Report",
    "Microbiology": "Microbiology Report",
    "Mol.Biology": "Molecular Biology Report",
    "Other": "Laboratory Report",
}


def canon(value: str) -> str:
    """تطبيع بسيط للأسماء العربية/الإنجليزية للمقارنة."""
    text = str(value or "").strip().casefold()
    text = re.sub(r"[\s\u0640]+", " ", text)
    for old, new in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ى", "ي"), ("ة", "ه")):
        text = text.replace(old, new)
    return text.strip()


_UNIT_BY_CANON = {canon(name): name for name in UNIT_NAMES}
_LEGACY_PANELS_BY_CANON = {canon(old): target for old, target in _LEGACY_PANELS.items()}
_LEGACY_UNITS_BY_CANON = {canon(old): unit for old, unit in _LEGACY_UNITS.items()}
_PANEL_INDEX: dict[str, tuple[str, dict[str, Any]]] = {}
_SINGLE_INDEX: dict[str, list[tuple[str, dict[str, Any]]]] = {}

for _unit in UNIT_NAMES:
    _section = LAB_CATALOG.get(_unit) or {}
    for _entry in _section.get("panel") or []:
        _name = str(_entry.get("name") or "").strip()
        if _name:
            _PANEL_INDEX[canon(_name)] = (_unit, _entry)
    for _entry in _section.get("single") or []:
        _name = str(_entry.get("name") or "").strip()
        if _name:
            _SINGLE_INDEX.setdefault(canon(_name), []).append((_unit, _entry))


def _refs(entry: dict) -> tuple[str, str]:
    """(المدى الأساسي/الأنثى، مدى الذكر) من reference_range."""
    rr = dict(entry.get("reference_range") or {})
    general = str(rr.get("general") or rr.get("adult") or "").strip()
    male = str(rr.get("male") or "").strip()
    female = str(rr.get("female") or "").strip()
    if general:
        return general, male or general
    base = female or male or str(rr.get("summary") or "").strip()
    return base, male or base


def library_item(unit: str, entry: dict) -> dict:
    """تحويل عنصر كتالوج إلى عنصر موحّد لسجل التحاليل."""
    name = str(entry.get("name") or "").strip()
    kind = "panel" if str(entry.get("type") or "").lower() == "panel" else "single"
    ref, ref_male = _refs(entry)
    rr = dict(entry.get("reference_range") or {})
    item = {
        "name": name,
        "section": unit,
        "kind": kind,
        "ref": ref,
        "ref_male": ref_male,
        "unit": str(rr.get("unit") or "").strip(),
        "price": "",
    }
    if kind == "panel":
        subtests = (entry.get("panel_breakdown") or {}).get("subtests") or []
        item["subtests_count"] = len(subtests)
        item["summary"] = str(rr.get("summary") or "").strip()
    return item


def catalog_items(unit: str = None) -> list[dict]:
    """كل عناصر الكتالوج، أو عناصر وحدة واحدة."""
    units = [unit] if unit in UNIT_NAMES else list(UNIT_NAMES)
    items: list[dict] = []
    for section in units:
        data = LAB_CATALOG.get(section) or {}
        for entry in data.get("single") or []:
            item = library_item(section, entry)
            if item["name"]:
                items.append(item)
        for entry in data.get("panel") or []:
            item = library_item(section, entry)
            if item["name"]:
                items.append(item)
    return items


def panel_rows(panel_name: str) -> list[dict]:
    """صفوف تحاليل المجموعة (الاسم/المدى/وحدة القياس)."""
    found = _PANEL_INDEX.get(canon(panel_name))
    if not found:
        return []
    _unit, entry = found
    subtests = (entry.get("panel_breakdown") or {}).get("subtests") or []
    rows = []
    for sub in subtests:
        name = str(sub.get("name") or "").strip()
        if not name:
            continue
        rows.append({
            "name": name,
            "ref": str(sub.get("range") or "").strip(),
            "unit": str(sub.get("unit") or "").strip(),
        })
    return rows


def is_panel(name: str) -> bool:
    return canon(name) in _PANEL_INDEX


def panel_unit(panel_name: str) -> str:
    found = _PANEL_INDEX.get(canon(panel_name))
    return found[0] if found else ""


def single_units(name: str) -> list[str]:
    return [unit for unit, _entry in _SINGLE_INDEX.get(canon(name), [])]


def record_unit(label: str) -> str:
    """الوحدة التي ينتمي إليها سجل قديم/جديد (للعرض والفلترة)."""
    text = str(label or "").strip()
    if not text:
        return ""
    key = canon(text)
    if key in _PANEL_INDEX:
        return _PANEL_INDEX[key][0]
    if key in _UNIT_BY_CANON:
        return _UNIT_BY_CANON[key]
    for old, unit in _LEGACY_UNITS.items():
        if canon(old) == key:
            return unit
    legacy_unit = _LEGACY_UNITS_BY_CANON.get(key)
    if legacy_unit:
        return legacy_unit
    low = text.casefold()
    if "cbc" in low or "complete blood" in low:
        return "Hematology"
    if "chem" in low or "كيمياء" in text:
        return "Chemistry"
    if "coag" in low or "سيولة" in text:
        return "Coagulation"
    if "viro" in low or "فيروس" in text:
        return "Virology"
    if "hormon" in low or "tumor" in low or "هرمون" in text or "أورام" in text:
        return "Hormones&Tumers"
    if "culture" in low or "مزارع" in text:
        return "Bacteriology"
    if "urine" in low or "بول" in text:
        return "Microbiology"
    if "abg" in low or "blood gas" in low or "غازات" in text:
        return "Chemistry"
    return text


def record_group_key(label: str) -> str:
    """مفتاح مجموعة السجل: سجل المجموعة منفصل عن سجل التحاليل الفردية لنفس الوحدة."""
    text = str(label or "").strip()
    key = canon(text)
    if not key:
        return ""
    if key in _PANEL_INDEX:
        return "panel:" + key
    legacy_panel = _LEGACY_PANELS_BY_CANON.get(key)
    if legacy_panel:
        return "panel:" + canon(legacy_panel)
    low = text.casefold()
    if "cbc" in low or "complete blood" in low:
        return "panel:" + canon("Complete Blood Picture (CBC)")
    if "abg" in low or "blood gas" in low or "غازات" in text:
        return "panel:" + canon("ABG Blood Gases")
    if "urine" in low or "بول" in text:
        return "panel:" + canon("Complete Urine Analysis")
    unit = record_unit(text)
    if unit:
        return "unit:" + canon(unit)
    return "other:" + key


def sheet_kind(label: str) -> tuple[str, str]:
    """نوع السجل الحالي: ('panel', اسم المجموعة) أو ('unit', اسم الوحدة) أو ('', '')."""
    text = str(label or "").strip()
    key = canon(text)
    if not key:
        return "", ""
    if key in _PANEL_INDEX:
        return "panel", _PANEL_INDEX[key][1].get("name") or text
    legacy_panel = _LEGACY_PANELS_BY_CANON.get(key)
    if legacy_panel:
        return "panel", legacy_panel
    group = record_group_key(text)
    if group.startswith("panel:"):
        group_key = group[len("panel:"):]
        found = _PANEL_INDEX.get(group_key)
        if found:
            return "panel", found[1].get("name") or text
        return "panel", text
    if group.startswith("unit:"):
        return "unit", record_unit(text)
    return "", ""


def can_add_to_sheet(sheet_label: str, item: dict, has_rows: bool) -> tuple[bool, str]:
    """هل يمكن إضافة تحليل/مجموعة إلى سجل النتائج الحالي؟

    القاعدة: سجل الوحدة يجمع التحاليل الفردية لنفس الوحدة فقط،
    وسجل المجموعة مستقل ولا تُضاف إليه تحاليل أخرى.
    """
    kind = str(item.get("kind") or "single")
    if not has_rows:
        return True, ""
    current_kind, current_value = sheet_kind(sheet_label)
    if current_kind == "panel":
        return False, (
            "السجل الحالي مجموعة تُحفظ في سجل مستقل، ولا تُضاف إليه تحاليل أخرى. "
            "احفظ السجل أو امسح التحاليل ثم أضف التحليل الجديد."
        )
    if kind == "panel":
        return False, (
            "التحليل المجموعة يُحفظ في سجل مستقل عن التحاليل الفردية. "
            "احفظ السجل الحالي أو امسح التحاليل أولًا."
        )
    if current_kind == "unit":
        section = str(item.get("section") or "").strip()
        if section and current_value and canon(section) != canon(current_value):
            return False, (
                f"السجل الحالي لوحدة {current_value}، والتحليل المختار من وحدة {section}. "
                "احفظ السجل أو امسح التحاليل أولًا."
            )
    return True, ""


def unit_report_title(label: str) -> str:
    """عنوان التقرير المطبوع للسجل حسب وحدته/مجموعته."""
    text = str(label or "").strip()
    if not text:
        return ""
    kind, value = sheet_kind(text)
    if kind == "panel":
        low = text.casefold()
        if "cbc" in low or "complete blood" in low:
            return "Complete Blood Count (CBC)"
        found = _PANEL_INDEX.get(canon(value))
        if found:
            return found[1].get("name") or value
        return value or text
    unit = record_unit(text)
    return _UNIT_REPORT_TITLES.get(unit, text)
