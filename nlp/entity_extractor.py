import re

import config
from nlp import (
    education_extractor,
    experience_extractor,
    regex_extractor,
    skill_extractor,
    transformer_model,
)


SECTION_PATTERNS = {
    "personal": r"(?:personal(?:\s+(?:details|information|profile))?|contact(?:\s+(?:details|information))?|address)",
    "education": r"(?:education(?:al)?(?:\s+(?:qualifications?|details?|background))?|academic(?:\s+(?:qualifications?|details?|background))?)",
    "skills": r"(?:(?:technical|core|key|computer)?\s*skills|(?:technical\s+)?competenc(?:y|ies)|technologies|tech\s+stack)",
    "experience": r"(?:(?:work|professional|employment|relevant)\s+experience|work\s+history|employment\s+history|experience|career\s+history)",
    "projects": r"(?:(?:personal|academic)?\s*projects?)",
    "certifications": r"(?:certificates?|certifications?|licenses?(?:\s*(?:&|and)\s*certificates?)?)",
    "internships": r"internships?",
    "achievements": r"(?:achievements?|awards?(?:\s*(?:&|and)\s*achievements?)?)",
    "languages": r"languages(?:\s+known)?",
    "career": r"career\s+(?:interests|objective|goals)|interests|objective",
    "summary": r"(?:(?:professional|career)\s+)?summary|profile|about\s+me",
}

SECTION_REGEXES = [(key, re.compile(pattern, re.I)) for key, pattern in SECTION_PATTERNS.items()]

INDIAN_STATES = [
    "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh", "Delhi",
    "Goa", "Gujarat", "Haryana", "Himachal Pradesh", "Jharkhand", "Karnataka", "Kerala",
    "Madhya Pradesh", "Maharashtra", "Odisha", "Punjab", "Rajasthan", "Tamil Nadu",
    "Telangana", "Uttar Pradesh", "Uttarakhand", "West Bengal", "Puducherry",
    "Jammu and Kashmir", "Ladakh", "Chandigarh",
]

STATE_ALIASES = {
    "ts": "Telangana", "ap": "Andhra Pradesh", "mh": "Maharashtra", "ka": "Karnataka",
    "tn": "Tamil Nadu", "up": "Uttar Pradesh", "uk": "Uttarakhand", "dl": "Delhi",
    "pb": "Punjab", "gj": "Gujarat", "wb": "West Bengal", "br": "Bihar", "or": "Odisha",
    "pondicherry": "Puducherry", "j&k": "Jammu and Kashmir", "j and k": "Jammu and Kashmir",
}

STATE_NAMES = {name.lower(): name for name in INDIAN_STATES}
STATE_NAMES.update(STATE_ALIASES)
STATE_LOOKUP_RE = re.compile(
    r"\b(?:" + "|".join(re.escape(name) for name in sorted(STATE_NAMES, key=len, reverse=True)) + r")\b",
    re.I,
)


def _normalize_heading(line: str) -> str:
    value = re.sub(r"[*_`~#>]", "", line or "")
    value = re.sub(r"^[\s•\-–—]+", "", value)
    value = re.sub(r"^(?:\d+[.)]?\s*)", "", value)
    value = re.sub(r"\s+", " ", value).strip(" \t:-–—")
    return value.lower()


def _match_heading(line: str) -> tuple:
    normalized = _normalize_heading(line)
    if not 2 <= len(normalized) <= 80:
        return None, ""
    for key, pattern in SECTION_REGEXES:
        if pattern.fullmatch(normalized):
            return key, ""
        match = pattern.match(normalized)
        if match:
            remainder = normalized[match.end():].strip(" \t:-–—")
            if remainder:
                return key, remainder
    return None, ""


def detect_sections(text: str) -> dict:
    buckets = {key: [] for key in SECTION_PATTERNS}
    current = "summary"

    for line in (text or "").splitlines():
        heading, remainder = _match_heading(line)
        if heading:
            current = heading
            if remainder:
                buckets[current].append(remainder)
            continue
        buckets.setdefault(current, []).append(line)

    return {key: "\n".join(lines).strip() for key, lines in buckets.items() if lines}


def _clean_line(line: str) -> str:
    return re.sub(r"^[\s•\-*–—]+", "", line or "").strip()


def _contact_source(text: str, sections: dict) -> str:
    return sections.get("personal") or "\n".join((text or "").splitlines()[:18])


def _entities_by_label(entities: list, labels: set, threshold: float) -> list:
    values = []
    for entity in entities:
        if entity.get("label") in labels and float(entity.get("score", 0.0)) >= threshold:
            word = _clean_line(entity.get("word", ""))
            if word and len(word) <= 100:
                values.append(word)
    return regex_extractor.unique(values)


def _extract_name(text: str, sections: dict, persons: list, uncertain: set) -> str:
    top_lines = [line for line in (text or "").splitlines()[:18] if _clean_line(line)]
    top_text = "\n".join(top_lines)

    for candidate in persons:
        if candidate.lower() in top_text.lower() and 2 <= len(candidate.split()) <= 6:
            if not re.search(r"[@\d]", candidate):
                return candidate

    for raw_line in top_lines:
        line = _clean_line(raw_line)
        if len(line) > 70 or re.search(r"[@\d:/|]", line):
            continue
        if re.search(
            r"resume|curriculum|vitae|profile|summary|objective|contact|email|mobile|phone",
            line,
            re.I,
        ):
            continue
        words = line.split()
        if 2 <= len(words) <= 6 and all(re.fullmatch(r"[A-Za-z][A-Za-z.'\-]*", word) for word in words):
            uncertain.add("personal_details.full_name")
            return line.title() if line.isupper() else line
    return ""


def _extract_address(text: str, sections: dict, locations: list, pincode: str, uncertain: set) -> str:
    source = sections.get("personal") or "\n".join((text or "").splitlines()[:18])
    for raw_line in source.splitlines():
        line = _clean_line(raw_line)
        if not line:
            continue
        if re.search(r"\baddress\b", line, re.I):
            value = re.sub(r"^address\s*[:\-]\s*", "", line, flags=re.I).strip()
            if value:
                return value
        if pincode and pincode in line and len(line) > 6:
            uncertain.add("personal_details.address")
            return line

    if locations:
        uncertain.add("personal_details.address")
        return ", ".join(locations[:3])
    return ""


def _state_from_line(line: str) -> str:
    match = STATE_LOOKUP_RE.search(line or "")
    if not match:
        return ""
    return STATE_NAMES.get(match.group(0).lower(), match.group(0).title())


def _city_from_line(line: str, state: str) -> str:
    parts = [part.strip() for part in re.split(r"[,|/]", line) if part.strip()]
    for part in parts:
        cleaned = STATE_LOOKUP_RE.sub("", part).strip(" \t-–—")
        lowered = cleaned.lower()
        if not cleaned or lowered in STATE_NAMES:
            continue
        if re.search(r"\d|@|http|board|university|college|institute|road|street|nagar|colony", lowered):
            continue
        if re.fullmatch(r"[A-Za-z][A-Za-z .'\-]*", cleaned):
            return cleaned
    return ""


def _extract_city_state(text: str, locations: list, uncertain: set = None) -> tuple:
    uncertain = uncertain if uncertain is not None else set()
    lines = [line for line in (text or "").splitlines()[:25] if _clean_line(line)]

    for raw_line in lines:
        line = _clean_line(raw_line)
        state = _state_from_line(line)
        if not state:
            continue
        city = _city_from_line(line, state)
        if not city:
            pattern = rf"\b([A-Z][A-Za-z .'\-]{{1,30}}?)\s*[,|]?\s*(?:{re.escape(state)}|{STATE_LOOKUP_RE.pattern})\b"
            match = re.search(pattern, line, re.I)
            if match:
                city = match.group(1).strip(" \t,|-")
        if city:
            return city, state
        return "", state

    match = STATE_LOOKUP_RE.search(text or "", re.I)
    if match:
        state = STATE_NAMES.get(match.group(0).lower(), match.group(0).title())
        uncertain.add("personal_details.state")
        city_match = re.search(
            rf"\b([A-Z][A-Za-z .'\-]{{1,30}}?)\s*[,|/]\s*{re.escape(match.group(0))}\b",
            text or "",
            re.I,
        )
        if city_match:
            city = city_match.group(1).strip(" \t,|-")
            uncertain.add("personal_details.city")
        return city, state

    for location in locations:
        lowered = location.strip().lower()
        if lowered in STATE_NAMES:
            uncertain.add("personal_details.state")
            return "", STATE_NAMES[lowered]

    for location in locations:
        location = location.strip()
        if location and not re.search(r"\d", location):
            uncertain.add("personal_details.city")
            return location, ""
    return "", ""


def _looks_like_technologies(line: str) -> bool:
    value = (line or "").strip()
    if re.search(r"\b(technologies|tech stack|tools|skills used)\b", value, re.I):
        return True
    if re.search(r"[.!?]$", value):
        return False
    if re.search(
        r"^(built|developed|deployed|created|implemented|designed|worked|used|using|integrated|automated|managed|led|tested|analyzed|responsible|provided|delivered)\b",
        value,
        re.I,
    ):
        return False
    skills = skill_extractor.extract_skills(value, value)
    if len(skills) >= 2:
        return True
    return "," in value and len(skills) >= 1 and len(value.split(",")) >= 2


def _looks_like_project_title(line: str) -> bool:
    value = (line or "").strip()
    if not value or len(value) > 90 or regex_extractor.URL_RE.search(value):
        return False
    if _looks_like_technologies(value) or re.search(r"[.!?]$", value):
        return False
    return len(value.split()) <= 10


def _extract_projects(source: str) -> list:
    projects = []
    current = None
    pending_blank = False

    def finalize():
        nonlocal current
        if current and any(value for value in current.values()):
            projects.append(current)
        current = None

    for raw_line in (source or "").splitlines():
        line = _clean_line(raw_line)
        if not line:
            pending_blank = True
            continue

        url_match = regex_extractor.URL_RE.search(line)
        if url_match and current:
            current["link"] = url_match.group(0).rstrip(".,;:")
            pending_blank = False
            continue

        if _looks_like_technologies(line) and current:
            current["technologies"] = re.sub(r"^.*?[:\-]\s*", "", line).strip()
            pending_blank = False
            continue

        explicit = bool(re.search(r"\bproject\s*[:\-]\s*", line, re.I))
        bulleted = bool(re.match(r"^[-*•–—]\s+", raw_line.strip()))
        is_new = explicit or (bulleted and not _looks_like_technologies(line) and len(line) <= 100)
        if current and pending_blank and not is_new and _looks_like_project_title(line):
            is_new = True

        if is_new or not current:
            finalize()
            value = re.sub(r"\bproject\s*[:\-]\s*", "", line, flags=re.I).strip()
            current = {"name": value, "description": "", "technologies": "", "link": ""}
            pending_blank = False
            continue

        if current["description"]:
            current["description"] += " " + line
        else:
            current["description"] = line
        pending_blank = False

    finalize()
    return projects


def _extract_certifications(source: str, org_entities: list) -> list:
    certifications = []
    for raw_line in (source or "").splitlines():
        line = _clean_line(raw_line)
        if not line:
            continue
        years = regex_extractor.find_years(line)
        parts = [part.strip() for part in line.split(",") if part.strip()]
        issuer = ""
        issuer_match = re.search(r"\b(?:by|from|issued by)\s+([A-Za-z][A-Za-z0-9 &.\-]{2,60})", line, re.I)
        if issuer_match:
            issuer = issuer_match.group(1).strip()
        elif len(parts) > 1:
            issuer = next(
                (part for part in reversed(parts[:-1]) if not regex_extractor.YEAR_RE.fullmatch(part)),
                "",
            )
        else:
            issuer = next((org for org in org_entities if org.lower() in line.lower()), "")

        if issuer_match or len(parts) == 1:
            name = re.split(r"\b(?:by|from|issued by)\b", line, flags=re.I)[0].strip(" :-")
        else:
            name = parts[0]
        name = regex_extractor.YEAR_RE.sub("", name).strip(" :-")
        certifications.append(
            {
                "name": name,
                "issuer": issuer,
                "year": years[-1] if years else "",
            }
        )
    return certifications


def _extract_achievements(source: str) -> list:
    achievements = []
    for raw_line in (source or "").splitlines():
        line = _clean_line(raw_line)
        if not line:
            continue
        achievements.append({"title": line, "description": ""})
    return achievements


def _extract_simple_list(source: str) -> list:
    values = []
    for raw_line in (source or "").splitlines():
        line = _clean_line(raw_line)
        if not line:
            continue
        values.extend(value.strip() for value in re.split(r"[,;|]", line) if value.strip())
    return regex_extractor.unique(values)


def _status_for(value, uncertain: set, path: str) -> str:
    if path in uncertain:
        return "needs_verification"
    if isinstance(value, (list, dict)):
        return "extracted" if value else "missing"
    return "extracted" if value not in (None, "") else "missing"


def build_profile(text: str, ner_runner=None) -> dict:
    warnings = []
    uncertain = set()
    sections = detect_sections(text)

    if not config.USE_TRANSFORMER:
        warnings.append("Transformer NER is disabled by configuration; rule-based extraction only.")
        entities = []
    else:
        status = transformer_model.model_status()
        if not status["available"]:
            warnings.append(f"Transformer dependencies unavailable: {status['reason']}")
        try:
            entities = ner_runner(text) if ner_runner else transformer_model.run_ner(text)
        except Exception as exc:
            warnings.append(f"Transformer NER could not run: {exc}")
            entities = []

    threshold = config.NER_CONFIDENCE_THRESHOLD
    persons = _entities_by_label(entities, {"PER", "PERSON"}, threshold)
    organizations = _entities_by_label(entities, {"ORG", "ORGANIZATION"}, threshold)
    locations = _entities_by_label(entities, {"LOC", "LOCATION", "GPE"}, threshold)

    contact_text = _contact_source(text, sections)
    emails = regex_extractor.find_emails(contact_text) or regex_extractor.find_emails(text)
    phones = regex_extractor.find_phones(contact_text) or regex_extractor.find_phones(text)
    phone = regex_extractor.find_preferred_phone(contact_text) or (phones[0] if phones else "")
    contact_urls = regex_extractor.find_urls(contact_text)
    all_urls = regex_extractor.find_urls(text)
    urls = {
        "linkedin": contact_urls["linkedin"] or all_urls["linkedin"],
        "github": contact_urls["github"] or all_urls["github"],
        "portfolio": contact_urls["portfolio"],
    }
    pincode = regex_extractor.find_pincode(contact_text) or regex_extractor.find_pincode(text)
    full_name = _extract_name(contact_text, sections, persons, uncertain)
    address = _extract_address(text, sections, locations, pincode, uncertain)
    city, state = _extract_city_state(contact_text, locations, uncertain)
    if len(emails) > 1:
        uncertain.add("personal_details.email")
    if len(phones) > 1:
        uncertain.add("personal_details.mobile")
    if pincode:
        uncertain.add("personal_details.pincode")

    education = education_extractor.extract_education(text, sections, organizations)
    skills = skill_extractor.extract_skills(text, sections.get("skills", ""))
    experience, is_fresher = experience_extractor.extract_experience(text, sections, organizations)
    internships = experience_extractor.extract_internships(text, sections, organizations)

    profile = {
        "personal_details": {
            "full_name": full_name,
            "email": emails[0] if emails else "",
            "mobile": phone,
            "address": address,
            "city": city,
            "state": state,
            "pincode": pincode,
            "linkedin": urls["linkedin"],
            "github": urls["github"],
            "portfolio": urls["portfolio"],
        },
        "highest_qualification": education_extractor.highest_qualification(education),
        "education": education,
        "skills": skills,
        "skills_by_category": skill_extractor.categorize_skills(skills),
        "experience": experience,
        "projects": _extract_projects(sections.get("projects", "")),
        "certifications": _extract_certifications(sections.get("certifications", ""), organizations),
        "internships": internships,
        "achievements": _extract_achievements(sections.get("achievements", "")),
        "is_fresher": is_fresher,
        "additional": {
            "languages_known": _extract_simple_list(sections.get("languages", "")),
            "career_interests": _extract_simple_list(sections.get("career", "")),
        },
    }

    personal = profile["personal_details"]
    field_status = {
        f"personal_details.{key}": _status_for(value, uncertain, f"personal_details.{key}")
        for key, value in personal.items()
    }
    field_status.update(
        {
            "highest_qualification": _status_for(profile["highest_qualification"], uncertain, "highest_qualification"),
            "education": _status_for(education, uncertain, "education"),
            "skills": _status_for(skills, uncertain, "skills"),
            "experience": _status_for(experience, uncertain, "experience"),
            "projects": _status_for(profile["projects"], uncertain, "projects"),
            "certifications": _status_for(profile["certifications"], uncertain, "certifications"),
            "internships": _status_for(internships, uncertain, "internships"),
            "achievements": _status_for(profile["achievements"], uncertain, "achievements"),
            "is_fresher": _status_for(is_fresher, uncertain, "is_fresher"),
            "additional.languages_known": _status_for(profile["additional"]["languages_known"], uncertain, "additional.languages_known"),
            "additional.career_interests": _status_for(profile["additional"]["career_interests"], uncertain, "additional.career_interests"),
        }
    )

    return {
        "profile": profile,
        "extraction_meta": {
            "field_status": field_status,
            "sections": list(sections),
            "entities": {"person": persons, "organization": organizations, "location": locations},
        },
        "warnings": warnings,
    }


def parse_resume_text(text: str, ner_runner=None) -> dict:
    return build_profile(text or "", ner_runner=ner_runner)
