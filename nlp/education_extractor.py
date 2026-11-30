import re

from nlp import regex_extractor


DEGREE_PATTERNS = [
    ("B.Tech", r"\bB\.?\s*Tech\b|\bBachelor\s+of\s+Technology\b"),
    ("B.E", r"\bB\.?\s*E\.?\b|\bBachelor\s+of\s+Engineering\b"),
    ("BCA", r"\bBCA\b|\bBachelor\s+of\s+Computer\s+Applications\b"),
    ("B.Sc", r"\bB\.?\s*Sc\b|\bBachelor\s+of\s+Science\b"),
    ("B.Com", r"\bB\.?\s*Com\b|\bBachelor\s+of\s+Commerce\b"),
    ("BA", r"\bB\.?\s*A\.?\b|\bBachelor\s+of\s+Arts\b"),
    ("M.Tech", r"\bM\.?\s*Tech\b|\bMaster\s+of\s+Technology\b"),
    ("M.E", r"\bM\.?\s*E\.?\b|\bMaster\s+of\s+Engineering\b"),
    ("MCA", r"\bMCA\b|\bMaster\s+of\s+Computer\s+Applications\b"),
    ("M.Sc", r"\bM\.?\s*Sc\b|\bMaster\s+of\s+Science\b"),
    ("M.Com", r"\bM\.?\s*Com\b|\bMaster\s+of\s+Commerce\b"),
    ("MA", r"\bM\.?\s*A\.?\b|\bMaster\s+of\s+Arts\b"),
    ("MBA", r"\bMBA\b|\bMaster\s+of\s+Business\s+Administration\b"),
    ("PhD", r"\bPh\.?\s*D\b|\bDoctorate\b"),
    ("Diploma", r"\bDiploma\b"),
    ("Class XII", r"\b(?:Class|XII)\s*XII?\b|\b12th\b|\bHSC\b|\bIntermediate\b"),
    ("Class X", r"\bClass\s*X\b|\b10th\b|\bSSC\b|\bHigh\s+School\b"),
]

KNOWN_SPECIALIZATIONS = [
    "Computer Science",
    "Computer Science and Engineering",
    "Information Technology",
    "Electronics and Communication",
    "Electrical Engineering",
    "Mechanical Engineering",
    "Civil Engineering",
    "Data Science",
    "Artificial Intelligence",
    "Machine Learning",
    "Business Administration",
    "Commerce",
    "Arts",
]

COLLEGE_HINT_RE = re.compile(r"\b(college|university|institute|school|academy|board)\b", re.I)
SPECIALIZATION_RE = re.compile(
    r"\b(?:in|branch(?:\s*:)?|speciali[sz]ation(?:\s*:)?)\s+([A-Za-z][A-Za-z &/.\-]{2,60})",
    re.I,
)


def _clean_line(line: str) -> str:
    line = re.sub(r"^[\s•\-*–—]+", "", line or "").strip()
    line = re.sub(r"^(college|university|institute|school|organization|company)\s*[:\-]\s*", "", line, flags=re.I)
    return line.strip(" :-")


def find_degree(line: str) -> str:
    for canonical, pattern in DEGREE_PATTERNS:
        if re.search(pattern, line or "", re.I):
            return canonical
    return ""


def find_specialization(line: str) -> str:
    source = line or ""
    match = SPECIALIZATION_RE.search(source)
    if match:
        value = _clean_line(match.group(1))
        value = re.split(r"\b(?:from|at|college|university|institute|school|year|batch)\b|[,;|]", value, flags=re.I)[0]
        value = value.strip(" .:-")
        if len(value) >= 3:
            return value

    lowered = source.lower()
    for term in sorted(KNOWN_SPECIALIZATIONS, key=len, reverse=True):
        if term.lower() in lowered:
            return term
    return ""


def _clean_institution(line: str) -> str:
    value = re.split(r"\s*[|]\s*", _clean_line(line))[0]
    value = regex_extractor.DATE_RANGE_RE.sub("", value)
    value = re.split(r"\b(?:cgpa|gpa|percentage)\b", value, flags=re.I)[0]
    value = regex_extractor.YEAR_RE.sub("", value)
    value = re.sub(r"\b\d{2,3}(?:\.\d{1,2})?\s*%", "", value)
    value = re.sub(r"\s{2,}", " ", value)
    return value.strip(" \t:-–—,")


def _new_record(degree: str, line: str) -> dict:
    return {
        "qualification": degree,
        "specialization": find_specialization(line),
        "institution": "",
        "graduation_year": "",
        "percentage_or_cgpa": "",
    }


def extract_education(text: str, sections: dict = None, org_entities: list = None) -> list:
    sections = sections or {}
    source = sections.get("education") or text or ""
    org_entities = org_entities or []

    records = []
    current = None
    for raw_line in source.splitlines():
        line = _clean_line(raw_line)
        if not line:
            continue

        degree = find_degree(line)
        if degree:
            if current:
                records.append(current)
            current = _new_record(degree, line)
            years = regex_extractor.find_years(line)
            if years:
                current["graduation_year"] = years[-1]
            cgpa = regex_extractor.find_percentage_or_cgpa(line)
            if cgpa:
                current["percentage_or_cgpa"] = cgpa
            continue

        if not current:
            continue

        if not current["institution"] and COLLEGE_HINT_RE.search(line):
            current["institution"] = _clean_institution(line)
        elif not current["specialization"]:
            specialization = find_specialization(line)
            if specialization:
                current["specialization"] = specialization

        if not current["graduation_year"]:
            years = regex_extractor.find_years(line)
            if years:
                current["graduation_year"] = years[-1]
        if not current["percentage_or_cgpa"]:
            cgpa = regex_extractor.find_percentage_or_cgpa(line)
            if cgpa:
                current["percentage_or_cgpa"] = cgpa

    if current:
        records.append(current)

    college_entities = [
        entity
        for entity in org_entities
        if entity and COLLEGE_HINT_RE.search(entity) and entity.lower() in source.lower()
    ]
    for index, record in enumerate(records):
        if record["institution"] or not college_entities:
            continue
        if len(college_entities) == 1:
            record["institution"] = college_entities[0]
        elif index < len(college_entities):
            record["institution"] = college_entities[index]

    return records


QUALIFICATION_RANK = {
    "PhD": 8,
    "MBA": 7,
    "M.Tech": 6,
    "M.E": 6,
    "MCA": 6,
    "M.Sc": 5,
    "M.Com": 5,
    "MA": 5,
    "B.Tech": 4,
    "B.E": 4,
    "BCA": 4,
    "B.Sc": 3,
    "B.Com": 3,
    "BA": 3,
    "Diploma": 2,
    "Class XII": 1,
    "Class X": 1,
}


def highest_qualification(records: list) -> str:
    ranked = [record.get("qualification", "") for record in records if record.get("qualification")]
    if not ranked:
        return ""
    return max(ranked, key=lambda value: QUALIFICATION_RANK.get(value, 0))
