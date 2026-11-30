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
ROLE_RE = re.compile(
    r"\b(?:" + "|".join(term.replace(" ", r"\s+") for term in ROLE_TERMS) + r")\b",
    re.I,
)
ACTION_VERB_RE = re.compile(
    r"^(?:built|developed|deployed|created|implemented|designed|led|managed|worked|responsible"
    r"|assisted|maintained|improved|integrated|tested|automated|collaborated|provided"
    r"|delivered|analyzed|performed|participated|handled|coordinated|supported"
    r"|configured|migrated|optimized|resolved|trained|mentored)\b",
    re.I,
)
BULLET_RE = re.compile(r"^\s*(?:[-*•–—]|\d+[.)])\s*")


def _clean_line(line: str) -> str:
    return BULLET_RE.sub("", line or "").strip()


def _looks_like_role(line: str) -> bool:
    value = _clean_line(line)
    if not value or len(value) > 80 or ACTION_VERB_RE.search(value):
        return False
    words = value.split()
    if not 1 <= len(words) <= 8 or re.search(r"[.!?]$", value):
        return False
    for match in ROLE_RE.finditer(value):
        word_index = len(value[: match.start()].split())
        if word_index <= 3 or word_index >= len(words) - 2:
            return True
    return False


def _looks_like_company(line: str, org_entities: list = None) -> bool:
    value = _clean_line(line)
    if not value or len(value) > 80 or ACTION_VERB_RE.search(value):
        return False
    words = value.split()
    if not 1 <= len(words) <= 8 or re.search(r"[.!?]$", value):
        return False
    if any(entity and entity.lower() in value.lower() for entity in org_entities or []):
        return True
    return bool(
        COMPANY_HINT_RE.search(value)
        or re.search(r"\b(co|llc)\b", value, re.I)
        or re.search(r"\b[A-Z][A-Za-z&.]*\s+(?:Technologies|Solutions|Systems|Labs|Software|Group|Inc)\b", value)
    )


def _companies_from_entities(org_entities: list, source: str) -> str:
    for entity in org_entities:
        if entity and entity.lower() in (source or "").lower():
            return entity
    return ""


def _empty_entry() -> dict:
    return {
        "job_title": "",
        "company": "",
        "duration": "",
        "responsibilities": [],
    }


def _split_header_parts(line: str) -> list:
    value = _clean_line(line)
    parts = [part.strip(" \t:-–—|") for part in re.split(r"\s*[|]\s*", value) if part.strip(" \t:-–—|")]
    if len(parts) == 1:
        parts = [
            part.strip(" \t:-–—|")
            for part in re.split(r"\s+(?:at|@)\s+", value, flags=re.I)
            if part.strip(" \t:-–—|")
        ]
    if len(parts) == 1 and "," in value:
        comma_parts = [part.strip(" \t:-–—|") for part in value.split(",") if part.strip(" \t:-–—|")]
        if any(_looks_like_role(part) for part in comma_parts) and any(
            _looks_like_company(part) for part in comma_parts
        ):
            parts = comma_parts
    return [part for part in parts if part]


def _assign_candidate(entry: dict, line: str, org_entities: list = None) -> None:
    value = (line or "").strip(" \t:-–—|")
    if not value:
        return
    if not entry["job_title"] and _looks_like_role(value):
        entry["job_title"] = value
    elif not entry["company"] and _looks_like_company(value, org_entities):
        entry["company"] = value
    elif (
        not entry["company"]
        and entry["job_title"]
        and len(value) <= 50
        and re.match(r"^[A-Z][A-Za-z&.'\- ]*$", value)
        and not re.search(r"[.!?]$", value)
    ):
        entry["company"] = value
    elif not regex_extractor.find_date_ranges(value):
        entry["responsibilities"].append(value)


def _assign_text(entry: dict, line: str, org_entities: list = None) -> None:
    for part in _split_header_parts(line):
        _assign_candidate(entry, part, org_entities)


def _header_parts(line: str, org_entities: list) -> list:
    parts = _split_header_parts(line)
    if len(parts) > 1 and any(_looks_like_role(part) or _looks_like_company(part, org_entities) for part in parts):
        return parts
    return []


def _is_header_line(line: str, org_entities: list) -> bool:
    value = _clean_line(line)
    if not value or ACTION_VERB_RE.search(value):
        return False
    if _header_parts(value, org_entities):
        return True
    return _looks_like_role(value) or _looks_like_company(value, org_entities)


def _parse_entries(source: str, org_entities: list, default_role: str = "") -> list:
    entries = []
    current = None
    pending = []
    org_entities = org_entities or []

    def finalize() -> None:
        nonlocal current
        if current and any(value for value in current.values()):
            entries.append(current)
        current = None

    def start_with_pending() -> None:
        nonlocal current
        finalize()
        current = _empty_entry()
        for candidate in pending:
            _assign_text(current, candidate, org_entities)
        pending.clear()

    for raw_line in (source or "").splitlines():
        line = _clean_line(raw_line)
        if not line:
            continue

        date_ranges = regex_extractor.find_date_ranges(line)
        if date_ranges:
            if current and current["duration"]:
                finalize()
            if current is None:
                start_with_pending()
            current["duration"] = date_ranges[0]
            remaining = regex_extractor.DATE_RANGE_RE.sub("", line).strip(" \t-–—|:")
            if remaining:
                _assign_text(current, remaining, org_entities)
            continue

        if current is None:
            if _is_header_line(line, org_entities):
                start_with_pending()
                _assign_text(current, line, org_entities)
            else:
                pending.append(line)
            continue

        if not _is_header_line(line, org_entities):
            current["responsibilities"].append(line)
            continue

        if (
            current["job_title"]
            and not current["company"]
            and _looks_like_company(line, org_entities)
        ):
            _assign_text(current, line, org_entities)
            continue

        start_with_pending()
        _assign_text(current, line, org_entities)

    finalize()

    for entry in entries:
        if not entry["job_title"] and default_role:
            entry["job_title"] = default_role
        if not entry["company"]:
            entry["company"] = _companies_from_entities(org_entities, source)
    return entries


def _fallback_experience_source(text: str, sections: dict) -> str:
    if not regex_extractor.find_date_ranges(text or ""):
        return ""
    excluded = set()
    for key in ("education", "skills", "projects", "certifications", "internships"):
        excluded.update(line.strip() for line in sections.get(key, "").splitlines() if line.strip())
    return "\n".join(
        line for line in (text or "").splitlines() if line.strip() not in excluded
    )


def extract_experience(text: str, sections: dict = None, org_entities: list = None) -> tuple:
    sections = sections or {}
    source = sections.get("experience") or _fallback_experience_source(text, sections)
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
        for position in range(index, min(len(lines), index + 6)):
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
