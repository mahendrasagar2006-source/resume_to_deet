import re

from nlp import regex_extractor


def validate_email(value: str) -> str:
    value = (value or "").strip()
    if not value:
        return "Email is required."
    if not regex_extractor.EMAIL_RE.fullmatch(value):
        return "Enter a valid email address."
    return ""


def validate_mobile(value: str) -> str:
    value = re.sub(r"[\s\-]", "", value or "")
    if not value:
        return "Mobile number is required."
    if not regex_extractor.PHONE_RE.fullmatch("91" + value if len(value) == 10 else value):
        return "Enter a valid 10-digit mobile number."
    return ""


def validate_pincode(value: str) -> str:
    value = (value or "").strip()
    if value and not re.fullmatch(r"[1-9]\d{5}", value):
        return "PIN code must be 6 digits."
    return ""


def validate_url(value: str, label: str) -> str:
    value = (value or "").strip()
    if value and not re.match(r"^https?://[^\s]+\.[^\s]+", value, re.I):
        return f"Enter a valid {label} URL starting with http:// or https://."
    return ""


def validate_year(value: str) -> str:
    value = (value or "").strip()
    if not value:
        return ""
    if not re.fullmatch(r"(?:19|20)\d{2}", value):
        return "Year must be a 4-digit value such as 2025."
    return ""


def validate_profile(profile: dict) -> list:
    errors = []
    personal = (profile or {}).get("personal_details", {})

    for field, validator in [
        ("email", validate_email),
        ("mobile", validate_mobile),
        ("pincode", validate_pincode),
        ("linkedin", lambda value: validate_url(value, "LinkedIn")),
        ("github", lambda value: validate_url(value, "GitHub")),
        ("portfolio", lambda value: validate_url(value, "portfolio")),
    ]:
        error = validator(personal.get(field, ""))
        if error:
            errors.append(f"Personal Details: {error}")

    for required in ["full_name", "city", "state"]:
        if not str(personal.get(required, "")).strip():
            errors.append(f"Personal Details: {required.replace('_', ' ').title()} is required.")

    for index, education in enumerate((profile or {}).get("education", []), start=1):
        error = validate_year(education.get("graduation_year", ""))
        if error:
            errors.append(f"Education record {index}: {error}")

    for index, certification in enumerate((profile or {}).get("certifications", []), start=1):
        error = validate_year(certification.get("year", ""))
        if error:
            errors.append(f"Certification {index}: {error}")

    if not (profile or {}).get("skills"):
        errors.append("Technical Skills: add at least one skill.")

    return errors
