import config
from database import db
from extractor.resume_parser import extract_text_from_file
from nlp.entity_extractor import parse_resume_text
from nlp import transformer_model
from services import deet_mapper


def profile_model_status() -> dict:
    return transformer_model.model_status()


def process_resume_file(path: str, original_filename: str, progress_callback=None) -> dict:
    if progress_callback:
        progress_callback(35, "Reading and cleaning resume text.")

    extraction = extract_text_from_file(path)
    if progress_callback:
        progress_callback(60, "Extracting structured profile fields.")

    parsed = parse_resume_text(extraction["text"])
    profile = parsed["profile"]
    if progress_callback:
        progress_callback(85, "Mapping fields to the DEET profile.")

    return {
        "original_filename": original_filename,
        "extraction_method": extraction["method"],
        "text_length": len(extraction["text"]),
        "warnings": extraction["warnings"] + parsed["warnings"],
        "profile": profile,
        "extraction_meta": parsed["extraction_meta"],
        "deet_mapping": deet_mapper.map_to_deet(profile),
    }


def finalize_profile(profile: dict) -> dict:
    return {
        "schema_version": "1.0",
        "target_system": "DEET-compatible jobseeker profile",
        "profile": profile,
        "deet_mapping": deet_mapper.map_to_deet(profile),
        "submission_mode": "manual_verified_continuation",
        "sensitive_fields_not_generated": deet_mapper.SENSITIVE_FIELDS_NOT_GENERATED,
    }


def persist_if_allowed(final_profile: dict, consent: bool) -> bool:
    if not consent or not config.ENABLE_PERSISTENCE:
        return False
    db.save_profile(final_profile)
    return True
