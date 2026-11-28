"""The atomic history-taking rubric: 48 points in 5 categories.

Mirrors the sheet "Source audit" of evaluation_criteria/History_Taking_Source_Audit_Atomic.xlsx. It is kept as code
so the suite runs without openpyxl; tests/test_evaluation_sensitivity.py compares it with the workbook whenever the
workbook is present (read_workbook needs only the standard library).
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

CATEGORIES = ["History", "Empathy", "Verbal communication", "Structure", "Patient perspective"]

RUBRIC: list[tuple[str, str, str]] = [
    ("H01", "History", "When it started"),
    ("H02", "History", "Course since onset"),
    ("H03", "History", "Sudden or gradual onset"),
    ("H04", "History", "Episode duration"),
    ("H05", "History", "Episode frequency"),
    ("H06", "History", "Symptom quality"),
    ("H07", "History", "Location"),
    ("H08", "History", "Spread"),
    ("H09", "History", "Severity"),
    ("H10", "History", "Triggers"),
    ("H11", "History", "Aggravating factors"),
    ("H12", "History", "Relieving factors"),
    ("H13", "History", "[Associated symptom]"),
    ("H14", "History", "[Warning sign]"),
    ("H15", "History", "Similar past episodes"),
    ("H16", "History", "Past illnesses"),
    ("H17", "History", "Previous surgery"),
    ("H18", "History", "Current medicines"),
    ("H19", "History", "Known allergies"),
    ("H20", "History", "Reaction to allergen"),
    ("H21", "History", "Family medical history"),
    ("H22", "History", "Living situation"),
    ("H23", "History", "Occupation"),
    ("H24", "History", "[Relevant habit]"),
    ("E01", "Empathy", "Let the patient finish"),
    ("E02", "Empathy", "Acknowledge feelings or difficulties"),
    ("E03", "Empathy", "Offer tailored support"),
    ("V01", "Verbal communication", "Open-ended first question"),
    ("V02", "Verbal communication", "Focused follow-up"),
    ("V03", "Verbal communication", "Everyday language"),
    ("V04", "Verbal communication", "Explain medical terms"),
    ("V05", "Verbal communication", "Clarify the patient’s wording"),
    ("S01", "Structure", "Give your name"),
    ("S02", "Structure", "State your student role"),
    ("S03", "Structure", "Confirm patient identity"),
    ("S04", "Structure", "Explain interview purpose"),
    ("S05", "Structure", "Get permission to begin"),
    ("S06", "Structure", "Check for other concerns"),
    ("S07", "Structure", "Agree on priorities"),
    ("S08", "Structure", "Signpost topic changes"),
    ("S09", "Structure", "Summarise key points"),
    ("S10", "Structure", "Invite corrections"),
    ("S11", "Structure", "Invite final questions"),
    ("S12", "Structure", "Explain next steps"),
    ("P01", "Patient perspective", "Patient’s own explanation"),
    ("P02", "Patient perspective", "Main worries"),
    ("P03", "Patient perspective", "Hopes for the visit"),
    ("P04", "Patient perspective", "Impact on daily life"),
]

# Points that the case preparation turns into one line per named feature, e.g. "H13:heartburn"
# ("Replace each bracketed prompt with one named feature per line"; H20 has one line per allergen).
LINE_POINTS = {"H13", "H14", "H20", "H24"}

NAMES = {point_id: name for point_id, _, name in RUBRIC}
CATEGORY_OF = {point_id: category for point_id, category, _ in RUBRIC}
ORDER = {point_id: i for i, (point_id, _, _) in enumerate(RUBRIC)}

WORKBOOK = Path(__file__).resolve().parents[3] / "evaluation_criteria" / "History_Taking_Source_Audit_Atomic.xlsx"


def point(item_id: str) -> str:
    """"H13:heartburn" -> "H13"."""
    return item_id.split(":", 1)[0]


def category(item_id: str) -> str:
    return CATEGORY_OF[point(item_id)]


def line(item_id: str) -> str | None:
    return item_id.split(":", 1)[1] if ":" in item_id else None


def read_workbook(path: Path = WORKBOOK) -> list[tuple[str, str, str]]:
    """(point, category, name) for each point in the sheet "Source audit", in sheet order, without duplicates."""
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
          "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}
    with zipfile.ZipFile(path) as book:
        workbook = ET.fromstring(book.read("xl/workbook.xml"))
        rels = ET.fromstring(book.read("xl/_rels/workbook.xml.rels"))
        targets = {r.get("Id"): r.get("Target") for r in rels}
        sheet = next(s for s in workbook.find("m:sheets", ns) if s.get("name") == "Source audit")
        target = targets[sheet.get(f"{{{ns['r']}}}id")].lstrip("/")
        target = target if target.startswith("xl/") else f"xl/{target}"
        shared = []
        if "xl/sharedStrings.xml" in book.namelist():
            for si in ET.fromstring(book.read("xl/sharedStrings.xml")).findall("m:si", ns):
                shared.append("".join(t.text or "" for t in si.iter(f"{{{ns['m']}}}t")))
        rows = ET.fromstring(book.read(target)).find("m:sheetData", ns)
        points: dict[str, tuple[str, str, str]] = {}
        for row in rows:
            for cell in row:
                if not cell.get("r", "").startswith("A") or int(row.get("r")) < 4:
                    continue
                value = cell.find("m:v", ns)
                if cell.get("t") == "s":
                    text = shared[int(value.text)]
                elif cell.get("t") == "inlineStr":
                    text = "".join(t.text or "" for t in cell.iter(f"{{{ns['m']}}}t"))
                else:  # "str" (how this workbook stores text) or a plain value
                    text = value.text if value is not None else ""
                if not text:
                    continue
                head, _, name = text.partition("\n")
                cat, _, point_id = (part.strip() for part in head.partition("/"))
                points.setdefault(point_id, (point_id, cat, name.strip()))
    return list(points.values())
