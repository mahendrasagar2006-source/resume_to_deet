import re

from nlp import regex_extractor


ROLE_TERMS = [
    "engineer", "developer", "analyst", "manager", "consultant", "designer",
    "intern", "trainee", "scientist", "administrator", "associate", "specialist",
    "lead", "officer", "executive", "architect",
]
COMPANY_HINT_RE = re.compile(
    r"\b(pvt|private|ltd|limited|technologies|solutions|systems|services|infotech|software|inc|corp|corporation|company|group|labs|studio|ventures)\b",
    re.I,
)
BULLET_RE = re.compile(r"^\s*(?:[-*•–—]|\d+[.)])\s*")


def _clean_line(line: str) -> str:
    return BULLET_RE.sub("", line or "").strip()


def _looks_like_role(line: str) -> bool:
    lowered = (line or "").lower()
    return len(line or "") <= 90 and any(term in lowered for term in ROLE_TERMS)


def _looks_like_company(line: str) -> bool:
    return bool(COMPANY_HINT_RE.search(line or "")) or bool(re.search(r"\b(co|llc)\b", line or "", re.I))


def _companies_from_entities(org_entities: list, source: str) -> str:
    for entity in org_entities:
        if entity and entity.lower() in (source or "").lower():
            return entity
    return org_entities[0] if org_entities else ""


def _empty_entry() -> dict:
    return {
        "job_title": "",
        "company": "",
        "duration": "",
        "responsibilities": [],
    }


def _assign_candidate(entry: dict, line: str) -> None:
    if not entry["job_title"] and _looks_like_role(line):
        entry["job_title"] = line
    elif not entry["company"] and _looks_like_company(line):
        entry["company"] = line
    elif line:
        entry["responsibilities"].append(line)


def _assign_text(entry: dict, line: str) -> None:
    parts = [part.strip(" :-") for part in re.split(r"\s*[|]\s*", line or "") if part.strip(" :-")]
    if len(parts) == 1 and "," in line:
        comma_parts = [part.strip(" :-") for part in line.split(",") if part.strip(" :-")]
        if any(_looks_like_role(part) for part in comma_parts) and any(
            _looks_like_company(part) for part in comma_parts
        ):
            parts = comma_parts
    for part in parts:
        _assign_candidate(entry, part)


def _parse_entries(source: str, org_entities: list, default_role: str = "") -> list:
    entries = []
    current = None
    pending = []

    def finalize() -> None:
        nonlocal current
        if current and any(value for value in current.values()):
            entries.append(current)
        current = None

    for raw_line in (source or "").splitlines():
        line = _clean_line(raw_line)
        if not line:
            if current and current["duration"]:
                finalize()
                pending = []
            continue

        date_ranges = regex_extractor.find_date_ranges(line)
        if date_ranges:
            if current and current["duration"]:
                finalize()
            if current is None:
                current = _empty_entry()
                for candidate in pending:
                    _assign_text(current, candidate)
            pending = []
            current["duration"] = date_ranges[0]
            remaining = regex_extractor.DATE_RANGE_RE.sub("", line).strip(" -–—|:")
            if remaining:
                _assign_text(current, remaining)
            continue

        if current is None:
            if _looks_like_role(line) or _looks_like_company(line):
                current = _empty_entry()
                _assign_text(current, line)
            else:
                pending.append(line)
            continue

        if not current["duration"]:
            if current["job_title"] and _looks_like_role(line):
                finalize()
                current = _empty_entry()
                _assign_text(current, line)
            else:
                _assign_text(current, line)
            continue

        if not current["job_title"] and _looks_like_role(line):
            current["job_title"] = line
        elif not current["company"] and _looks_like_company(line):
            current["company"] = line
        elif _looks_like_role(line) or _looks_like_company(line):
            finalize()
            current = _empty_entry()
            _assign_text(current, line)
        else:
            current["responsibilities"].append(line)

    finalize()

    for entry in entries:
        if not entry["job_title"] and default_role:
            entry["job_title"] = default_role
        if not entry["company"]:
            entry["company"] = _companies_from_entities(org_entities, source)
    return entries


def extract_experience(text: str, sections: dict = None, org_entities: list = None) -> tuple:
    sections = sections or {}
    source = sections.get("experience") or ""
    org_entities = org_entities or []

    fresher_keyword = re.search(
        r"\b(fresher|fresh\s+graduate|no\s+(?:work\s+)?experience|entry\s+level)\b",
        source or text or "",
        re.I,
    )
    if not source.strip():
        return [], True if fresher_keyword else None

    entries = _parse_entries(source, org_entities)
    if entries:
        return entries, False
    if fresher_keyword:
        return [], True
    return [], None


def _internship_source(text: str) -> str:
    lines = (text or "").splitlines()
    indices = set()
    for index, line in enumerate(lines):
        if not re.search(r"\bintern(ship)?\b", line, re.I):
            continue
        for position in range(max(0, index - 1), min(len(lines), index + 6)):
            if position > index and not lines[position].strip():
                break
            if lines[position].strip():
                indices.add(position)
    return "\n".join(lines[index] for index in sorted(indices))


def extract_internships(text: str, sections: dict = None, org_entities: list = None) -> list:
    sections = sections or {}
    source = sections.get("internships") or ""
    if not source.strip():
        source = _internship_source(text)
    if not source.strip():
        return []

    entries = _parse_entries(source, org_entities or [], default_role="Intern")
    return [
        {
            "role": entry["job_title"] or "Intern",
            "company": entry["company"],
            "duration": entry["duration"],
            "description": "\n".join(entry["responsibilities"]),
        }
        for entry in entries
    ]
