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
    "personal": r"(?:personal\s+(?:details|information)|contact(?:\s+(?:details|information))?|address)",
    "education": r"(?:education(?:al)?(?:\s+qualifications?)?|academic(?:\s+qualifications?)?)",
    "skills": r"(?:technical\s+skills|skills|competencies|technologies)",
    "experience": r"(?:(?:work|professional|employment)\s+experience|experience|career\s+history)",
    "projects": r"projects?",
    "certifications": r"(?:certificates?|certifications?)",
    "internships": r"internships?",
    "achievements": r"(?:achievements?|awards?)",
    "languages": r"languages(?:\s+known)?",
    "career": r"career\s+(?:interests|objective|goals)|interests|objective",
    "summary": r"(?:professional\s+)?summary|profile|about\s+me",
}

INDIAN_STATES = [
    "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh", "Delhi",
    "Goa", "Gujarat", "Haryana", "Himachal Pradesh", "Jharkhand", "Karnataka", "Kerala",
    "Madhya Pradesh", "Maharashtra", "Odisha", "Punjab", "Rajasthan", "Tamil Nadu",
    "Telangana", "Uttar Pradesh", "Uttarakhand", "West Bengal",
]


def detect_sections(text: str) -> dict:
    buckets = {key: [] for key in SECTION_PATTERNS}
    buckets["summary"] = []
    current = "summary"

    for line in (text or "").splitlines():
        stripped = line.strip().strip(":-•").strip()
        normalized = re.sub(r"\s+", " ", stripped.lower())
        matched = None
        if 2 <= len(normalized) <= 60:
            for key, pattern in SECTION_PATTERNS.items():
                if re.fullmatch(pattern, normalized):
                    matched = key
                    break
        if matched:
            current = matched
            continue
        buckets.setdefault(current, []).append(line)

    return {key: "\n".join(lines).strip() for key, lines in buckets.items() if lines}


def _clean_line(line: str) -> str:
    return re.sub(r"^[\s•\-*–—]+", "", line or "").strip()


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
        if candidate.lower() in top_text.lower() and 2 <= len(candidate.split()) <= 5:
            if not re.search(r"[@\d]", candidate):
                return candidate

    for raw_line in top_lines:
        line = _clean_line(raw_line)
        if len(line) > 60 or re.search(r"[@\d:/]", line):
            continue
        if re.search(r"resume|curriculum|vitae|profile|summary|objective", line, re.I):
            continue
        words = line.split()
        if 2 <= len(words) <= 4 and all(re.fullmatch(r"[A-Za-z.']+", word) for word in words):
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


def _extract_city_state(text: str, locations: list) -> tuple:
    city = ""
    state = ""
    state_names = {name.lower(): name for name in INDIAN_STATES}

    for raw_line in (text or "").splitlines()[:25]:
        line = _clean_line(raw_line)
        parts = [part.strip() for part in re.split(r"[,|]", line) if part.strip()]
        for part in parts:
            matched_state = state_names.get(part.lower())
            if matched_state:
                state = matched_state
                break
        if not state:
            continue
        for part in parts:
            lowered = part.lower()
            if lowered in state_names or re.search(r"\d|@|http|board|university|college|road|street", lowered):
                continue
            if re.fullmatch(r"[A-Za-z][A-Za-z .'\-]*", part):
                city = part
                break
        if city:
            break

    if not state:
        lowered = (text or "").lower()
        for name in INDIAN_STATES:
            if re.search(rf"\b{re.escape(name.lower())}\b", lowered):
                state = name
                break

    if not state:
        for location in locations:
            if location.strip().lower() in state_names:
                state = state_names[location.strip().lower()]
                break

    if not city:
        for location in locations:
            if location.strip() and location.strip().lower() != state.lower() and not re.search(r"\d", location):
                city = location.strip()
                break
    return city, state


def _extract_projects(source: str) -> list:
    projects = []
    current = None

    def finalize():
        nonlocal current
        if current and any(value for value in current.values()):
            projects.append(current)
        current = None

    for raw_line in (source or "").splitlines():
        line = _clean_line(raw_line)
        if not line:
            finalize()
            continue
        is_new = bool(re.match(r"^[-*•]\s+", raw_line.strip())) or bool(re.search(r"\bproject\s*[:\-]\s*", line, re.I))
        if is_new:
            finalize()
            value = re.sub(r"\bproject\s*[:\-]\s*", "", line, flags=re.I).strip()
            current = {"name": value, "description": "", "technologies": "", "link": ""}
            continue
        if not current:
            current = {"name": line, "description": "", "technologies": "", "link": ""}
            continue
        url_match = regex_extractor.URL_RE.search(line)
        if url_match:
            current["link"] = url_match.group(0).rstrip(".,;:")
        elif re.search(r"\b(technologies|tech stack|tools)\b", line, re.I):
            current["technologies"] = re.sub(r"^.*?[:\-]\s*", "", line).strip()
        elif len(skill_extractor.extract_skills(line, line)) >= 2:
            current["technologies"] = line
        elif current["description"]:
            current["description"] += " " + line
        else:
            current["description"] = line

    finalize()
    return projects


def _extract_certifications(source: str, locations: list) -> list:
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
        elif locations:
            issuer = locations[0]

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

    emails = regex_extractor.find_emails(text)
    phone = regex_extractor.find_phone(text)
    urls = regex_extractor.find_urls(text)
    pincode = regex_extractor.find_pincode(text)
    full_name = _extract_name(text, sections, persons, uncertain)
    address = _extract_address(text, sections, locations, pincode, uncertain)
    city, state = _extract_city_state(text or "", locations)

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
