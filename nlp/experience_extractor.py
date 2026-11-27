import re

from nlp import regex_extractor


ROLE_TERMS = [
    "engineer", "developer", "analyst", "manager", "consultant", "designer",
    "intern", "trainee", "scientist", "administrator", "associate", "specialist",
    "lead", "officer", "executive", "architect",
]
COMPANY_HINT_RE = re.compile(r"\b(pvt|private|ltd|limited|technologies|solutions|systems|services|infotech|software)\b", re.I)
BULLET_RE = re.compile(r"^\s*(?:[-*•–—]|\d+[.)])\s*")


def _clean_line(line: str) -> str:
    return BULLET_RE.sub("", line or "").strip()


def _looks_like_role(line: str) -> bool:
    lowered = (line or "").lower()
    return len(line or "") <= 90 and any(term in lowered for term in ROLE_TERMS)


def _companies_from_entities(org_entities: list, source: str) -> str:
    for entity in org_entities:
        if entity and entity.lower() in (source or "").lower():
            return entity
    return org_entities[0] if org_entities else ""


def _parse_entries(source: str, org_entities: list, default_role: str = "") -> list:
    entries = []
    current = None
    previous_line = ""

    def finalize():
        nonlocal current
        if current and any(value for value in current.values()):
            entries.append(current)
        current = None

    for raw_line in (source or "").splitlines():
        line = _clean_line(raw_line)
        if not line:
            finalize()
            previous_line = ""
            continue

        date_ranges = regex_extractor.find_date_ranges(line)
        if date_ranges and (not current or not current["duration"]):
            finalize()
            current = {
                "job_title": "",
                "company": "",
                "duration": date_ranges[0],
                "responsibilities": [],
            }
            if _looks_like_role(previous_line):
                current["job_title"] = previous_line
            remaining = regex_extractor.DATE_RANGE_RE.sub("", line).strip(" -–—|:")
            if remaining and _looks_like_role(remaining) and not current["job_title"]:
                current["job_title"] = remaining
            if COMPANY_HINT_RE.search(line) and not current["company"]:
                current["company"] = line
            previous_line = line
            continue

        if not current:
            if _looks_like_role(line):
                current = {
                    "job_title": line,
                    "company": "",
                    "duration": "",
                    "responsibilities": [],
                }
            previous_line = line
            continue

        if not current["job_title"] and _looks_like_role(line):
            current["job_title"] = line
        elif not current["company"] and COMPANY_HINT_RE.search(line):
            current["company"] = line
        elif BULLET_RE.search(raw_line) or len(line) > 35:
            current["responsibilities"].append(line)
        elif not current["job_title"] and default_role:
            current["job_title"] = default_role
        previous_line = line

    finalize()

    if org_entities:
        for entry in entries:
            if not entry["company"]:
                entry["company"] = _companies_from_entities(org_entities, source)
    return entries


def extract_experience(text: str, sections: dict = None, org_entities: list = None) -> tuple:
    sections = sections or {}
    source = sections.get("experience") or ""
    org_entities = org_entities or []

    if not source.strip():
        return [], None

    entries = _parse_entries(source, org_entities)
    fresher_keyword = re.search(
        r"\b(fresher|fresh\s+graduate|no\s+(?:work\s+)?experience|entry\s+level)\b",
        source,
        re.I,
    )
    if fresher_keyword and not entries:
        return [], True
    if entries:
        return entries, False
    if fresher_keyword:
        return [], True
    return [], None


def extract_internships(text: str, sections: dict = None, org_entities: list = None) -> list:
    sections = sections or {}
    source = sections.get("internships") or ""
    if not source.strip():
        candidate_lines = [
            line for line in (text or "").splitlines()
            if re.search(r"\bintern(ship)?\b", line, re.I)
        ]
        source = "\n".join(candidate_lines)
    if not source.strip():
        return []
    return _parse_entries(source, org_entities or [], default_role="Intern")
