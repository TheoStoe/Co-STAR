"""The history-taking rubric: 32 points in 5 categories, from three sources (AMBOSS Anamnese, AWMF/DEGAM S1
053-065, Heidelberg OSCE).

Mirrors the sheet "Source audit" of evaluation_criteria/History_Taking_Source_Audit_3_Sources.xlsx, names and
award notes. It is kept as code so the suite runs without openpyxl; tests/test_evaluation_sensitivity.py compares
it with the workbook whenever the workbook is present (read_workbook needs only the standard library).
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

CATEGORIES = ["History", "Empathy", "Verbal communication", "Non-verbal communication", "Structure"]

RUBRIC: list[tuple[str, str, str]] = [
    ("H01", "History", "When it started"),
    ("H02", "History", "Course since onset"),
    ("H03", "History", "Location"),
    ("H04", "History", "Radiation"),
    ("H05", "History", "Character"),
    ("H06", "History", "Severity"),
    ("H07", "History", "Better or worse"),
    ("H08", "History", "Trigger"),
    ("H09", "History", "[Associated symptom]"),
    ("H10", "History", "[Red flag]"),
    ("H11", "History", "Vegetative history"),
    ("H12", "History", "Past illnesses"),
    ("H13", "History", "Previous operations"),
    ("H14", "History", "Current medicines"),
    ("H15", "History", "Allergies and intolerances"),
    ("H16", "History", "[Substance use]"),
    ("H17", "History", "Family history"),
    ("H18", "History", "Occupation and living situation"),
    ("H19", "History", "Gynaecological history"),
    ("E01", "Empathy", "Acknowledge feelings"),
    ("E02", "Empathy", "Patient’s own explanation"),
    ("E03", "Empathy", "Main worries"),
    ("E04", "Empathy", "Expectations"),
    ("E05", "Empathy", "Impact on daily life"),
    ("V01", "Verbal communication", "Open first question"),
    ("V02", "Verbal communication", "Focused follow-up"),
    ("V03", "Verbal communication", "Plain language"),
    ("N01", "Non-verbal communication", "Let the patient finish"),
    ("S01", "Structure", "Introduce yourself"),
    ("S02", "Structure", "Ask about further concerns"),
    ("S03", "Structure", "Summarise and check"),
    ("S04", "Structure", "Agree next steps"),
]

# How to award each point (the Notes column), so a scorer gets them with the items.
NOTES = {
    "H01": "A time anchor such as “on Monday” is enough. How it developed afterwards is H02. 48-point audit: H01.",
    "H02": "Credit a question about how it came on (suddenly or gradually), how it has changed, or how often it comes. "
           "“It hit me all at once” or “It’s stayed the same” is a complete answer. "
           "48-point audit: H02, H03, H04, H05.",
    "H03": "N/A when the complaint has no location, such as breathlessness. 48-point audit: H07.",
    "H04": "Use for localised pain; N/A otherwise. 48-point audit: H08.",
    "H05": "Credit a description in the patient’s own words. 48-point audit: H06.",
    "H06": "A description such as “mild” is enough; a scale is optional. 48-point audit: H09.",
    "H07": "Credit the question even if nothing helps. 48-point audit: H11, H12.",
    "H08": "Look for what the patient was doing when it started or what brings it on. "
           "What the patient thinks causes it is E02. 48-point audit: H10.",
    "H09": "Insert one feature per line before practice. A feature that is a red flag in the case is scored under H10 "
           "only. 48-point audit: H13.",
    "H10": "Insert one red flag per line. A clear yes or no counts. Flag each missed red flag in feedback. "
           "48-point audit: H14.",
    "H11": "Credit questions on at least three areas: appetite or weight, fever or night sweats, sleep, bowels or "
           "urine. New in this version.",
    "H12": "Use a specific past condition as the target if the case needs it. 48-point audit: H16.",
    "H13": "An answer of no previous operations counts. 48-point audit: H17.",
    "H14": "Include the pill and products bought without prescription where relevant. 48-point audit: H18.",
    "H15": "“No known allergies” counts. If the patient has an allergy, the student must also ask what happens; "
           "without the reaction score 0. 48-point audit: H19, H20.",
    "H16": "Choose one line per relevant substance, such as smoking or alcohol. 48-point audit: H24.",
    "H17": "A focused question about a named condition in relatives counts. 48-point audit: H21.",
    "H18": "Credit when the student asks about work and about who the patient lives with or support at home. One "
           "without the other scores 0. 48-point audit: H22, H23.",
    "H19": "Use when a pregnancy is possible; N/A otherwise. New in this version.",
    "E01": "“That sounds frightening” responds to a cue. Asking about a worry is E03. 48-point audit: E02.",
    "E02": "Credit the invitation even if the patient has no explanation. 48-point audit: P01.",
    "E03": "Credit exploring a worry. How the student responds to an emotion is E01. 48-point audit: P02.",
    "E04": "Look for the outcome the patient hopes for, such as an explanation or relief. 48-point audit: P03.",
    "E05": "A report of no impact counts. 48-point audit: P04.",
    "V01": "For example, “What’s brought you in today?” 48-point audit: V01.",
    "V02": "Look for a follow-up tied to what was just said. 48-point audit: V02.",
    "V03": "Judge the wording of questions. Explain any medical term the student needs; an unexplained term scores 0. "
           "48-point audit: V03, V04.",
    "N01": "Audio shows interruptions and pauses, not eye contact or posture. A safety-critical interruption can be "
           "appropriate. 48-point audit: E01.",
    "S01": "Credit name and role. 48-point audit: S01, S02.",
    "S02": "Credit an explicit invitation to raise anything else, early or at the end. 48-point audit: S06, S11.",
    "S03": "Credit an accurate recap with an invitation to correct it. 48-point audit: S09, S10.",
    "S04": "A handover to the supervising clinician can be the next step in a student station. 48-point audit: S12.",
}

# Points that the case preparation turns into one line per named feature, e.g. "H09:heartburn"
# ("Replace each bracketed prompt (H09, H10, H16) with one named feature per line").
LINE_POINTS = {"H09", "H10", "H16"}

NAMES = {point_id: name for point_id, _, name in RUBRIC}
CATEGORY_OF = {point_id: category for point_id, category, _ in RUBRIC}
ORDER = {point_id: i for i, (point_id, _, _) in enumerate(RUBRIC)}

WORKBOOK = Path(__file__).resolve().parents[3] / "evaluation_criteria" / "History_Taking_Source_Audit_3_Sources.xlsx"


def point(item_id: str) -> str:
    """"H09:heartburn" -> "H09"."""
    return item_id.split(":", 1)[0]


def category(item_id: str) -> str:
    return CATEGORY_OF[point(item_id)]


def line(item_id: str) -> str | None:
    return item_id.split(":", 1)[1] if ":" in item_id else None


def _audit_rows(path: Path) -> list[tuple[str, str, str, str]]:
    """(point, category, name, note) for every row of the sheet "Source audit", in sheet order."""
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

        def text_of(cell) -> str:
            value = cell.find("m:v", ns)
            if cell.get("t") == "s":
                return shared[int(value.text)]
            if cell.get("t") == "inlineStr":
                return "".join(t.text or "" for t in cell.iter(f"{{{ns['m']}}}t"))
            return value.text if value is not None and value.text else ""  # "str" (this workbook) or a plain value

        out = []
        for row in rows:
            if int(row.get("r")) < 4:
                continue
            cells = {c.get("r", "")[:1]: text_of(c) for c in row}
            if not cells.get("A"):
                continue
            head, _, name = cells["A"].partition("\n")
            cat, _, point_id = (part.strip() for part in head.partition("/"))
            out.append((point_id, cat, name.strip(), cells.get("C", "")))
    return out


def read_workbook(path: Path = WORKBOOK) -> list[tuple[str, str, str]]:
    """(point, category, name) for each point in the sheet "Source audit", in sheet order, without duplicates."""
    points: dict[str, tuple[str, str, str]] = {}
    for point_id, cat, name, _ in _audit_rows(path):
        points.setdefault(point_id, (point_id, cat, name))
    return list(points.values())


def read_notes(path: Path = WORKBOOK) -> dict[str, str]:
    """The award note of each point (the same on every row of a point)."""
    notes: dict[str, str] = {}
    for point_id, _, _, note in _audit_rows(path):
        notes.setdefault(point_id, note)
    return notes
