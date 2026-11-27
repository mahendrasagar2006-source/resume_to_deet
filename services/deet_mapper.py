from services import data_validator


RESUME_TO_DEET_FIELDS = {
    "full_name": "full_name",
    "email": "email_id",
    "mobile": "mobile_number",
    "address": "address",
    "city": "city",
    "state": "state",
    "pincode": "pincode",
    "linkedin": "linkedin_url",
    "github": "github_url",
    "portfolio": "portfolio_url",
}

MANDATORY_FIELDS = ["full_name", "email_id", "mobile_number", "city", "state"]
OPTIONAL_FIELDS = ["address", "pincode", "linkedin_url", "github_url", "portfolio_url"]
SENSITIVE_FIELDS_NOT_GENERATED = [
    "password",
    "otp",
    "gender",
    "date_of_birth",
    "social_category",
    "marital_status",
    "aadhaar_or_other_id",
]


def map_to_deet(profile: dict) -> dict:
    personal = (profile or {}).get("personal_details", {})
    deet_fields = {deet_key: personal.get(resume_key, "") for resume_key, deet_key in RESUME_TO_DEET_FIELDS.items()}
    deet_fields.update(
        {
            "highest_qualification": (profile or {}).get("highest_qualification", ""),
            "education_details": (profile or {}).get("education", []),
            "skills": (profile or {}).get("skills", []),
            "experience_status": "Fresher" if (profile or {}).get("is_fresher") is True else (
                "Experienced" if (profile or {}).get("is_fresher") is False else ""
            ),
            "work_experience": (profile or {}).get("experience", []),
            "projects": (profile or {}).get("projects", []),
            "certifications": (profile or {}).get("certifications", []),
            "internships": (profile or {}).get("internships", []),
            "achievements": (profile or {}).get("achievements", []),
            "languages_known": (profile or {}).get("additional", {}).get("languages_known", []),
            "career_interests": (profile or {}).get("additional", {}).get("career_interests", []),
        }
    )

    missing_mandatory = [field for field in MANDATORY_FIELDS if not deet_fields.get(field)]
    missing_optional = [field for field in OPTIONAL_FIELDS if not deet_fields.get(field)]

    return {
        "deet_fields": deet_fields,
        "missing_mandatory": missing_mandatory,
        "missing_optional": missing_optional,
        "sensitive_fields_not_generated": SENSITIVE_FIELDS_NOT_GENERATED,
        "validation_errors": data_validator.validate_profile(profile or {}),
        "integration_status": "integration_ready_no_official_api_used",
    }
